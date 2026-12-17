# Domain Invariants

A payment platform allows customers to request partial refunds after an order has been captured. The controller checks that the refund amount does not exceed the transaction amount, then enqueues the command. Two workers concurrently read the same record and both observe "there is still enough balance to refund." Both call the payment provider. As a result, total refunded money exceeds the captured amount, even though each individual request was syntactically valid and traversed an API protected by TLS and authentication.

This is an example of a broken **domain invariant**. A system can protect passwords and transport channels thoroughly and still **lose integrity** when it permits business state to enter an unacceptable condition: over-refunding, orders shipped unpaid, cross-tenant access, negative balances outside policy, or documents altered after signing.

In **secure architecture**, invariants are conditions that **must always hold true at points where state is considered valid**. Preserving invariants requires design rather than merely adding an `if` statement: identifying authoritative data sources, enforcement points, transaction boundaries, caller permissions, concurrency, queues/retries, decision freshness, failure consequences, and bypass paths. A critical invariant typically needs protection across **multiple relatively independent layers**, from domain contracts to transactions/constraints and infrastructure permissions.

The lesson **"Domain Invariants"** belongs to the **Integrity design** chapter of the **Secure Design Principles** module, applying least privilege, secure defaults, defense in depth, and fail-secure design. The focus is **turning integrity requirements into verifiable invariants** prior to implementation, identifying trust boundaries, and reducing the number of paths capable of mutating sensitive state.

After this lesson, readers can:

1. Distinguish domain invariants from input validation, preconditions, postconditions, database constraints, business rules, and cryptographic integrity.
2. Identify invariants from assets, business logic, authorization, and fraud scenarios.
3. Define invariants across state, sets of objects, and time.
4. Select appropriate **aggregate/transaction boundaries** and handle concurrency, idempotency, replay, and TOCTOU.
5. Design enforcement across APIs, services, queues, webhooks, databases, storage, and operators.
6. Test both **business outcomes and side effects** and document ADRs for architectural decisions.

## 1. What is a domain invariant?

A **domain invariant** is a statement about state or relationships within the business domain that the system **must not violate in states considered completed/valid**, regardless of which actor, API route, or worker produced the change.

Examples:

- Total settled refunds **plus amounts reserved for unsettled refund commands** never exceed a payment's refundable amount.
- A FINALIZED invoice cannot have its amount/currency modified via regular update commands.
- A tenant A document cannot be shared with a tenant B user unless policy explicitly allows cross-tenant sharing.
- No CONFIRMED shipment exists if the order hasn't met payment conditions per workflow.
- A single-use voucher code is never recorded REDEEMED by two distinct orders.
- A refund can execute only with valid approval matching the exact payment, amount, currency, and state.
- Role grants cannot be approved by the requester themselves when policy mandates an independent approver.

### 1.1. What does "always true" mean in a distributed system?

Not every component must observe the exact same snapshot at every instant. An **eventual consistency** system may allow read models to lag behind the write source. What matters is specifying:

- Which **authoritative** state must hold after every transaction/transition?
- Which **controlled intermediate states** are permitted in a workflow?
- What **time bounds or convergence conditions** apply to derived data?
- While pending, which operations remain blocked?

For example, after receiving a refund request, the domain may enter RESERVED or EXECUTING rather than immediately SETTLED. The proper invariant is expressed over **settled + reserved**, rather than demanding settled totals update atomically with an external provider.

### 1.2. Invariants do not mean "the system never errors"

An invariant does not mean every request succeeds. On the contrary, often the right behavior is **rejecting, holding pending, requiring reconciliation, or rolling back** to protect data. Sound designs specify which invariants hold and what happens when preconditions cannot be proven.

## 2. Distinguishing invariants from related concepts

| Concept | Question | Example | What is still missing |
|---|---|---|---|
| **Input validation** | Does incoming data match format/range? | `amountMinor` is a positive integer. | Does not prove permission or total refund limits. |
| **Precondition** | Required condition before an operation? | Payment is CAPTURED. | Does not ensure condition still holds at commit. |
| **Postcondition** | What state does the operation promise to leave? | Refund is recorded RESERVED after budget hold. | Must guard against effects of concurrent tasks. |
| **Domain invariant** | What properties must never break in valid state? | reserved + settled ≤ refundable. | Needs enforcement wherever state actually mutates. |
| **Database constraint** | Does the DB reject invalid states? | CHECK amount >= 0, UNIQUE operation_id. | Does not replace business policy or external side effects. |
| **Authorization** | Is caller allowed this action/resource? | Manager A may approve refund R. | An authorized person can still create invalid domain state. |
| **Cryptographic integrity** | Were bytes/messages altered undetected? | Verify webhook signature. | Authentic message can still be business-invalid/stale/duplicate. |
| **Data consistency** | Do replicas/writes reflect state per consistency model? | Outbox and state update in same local tx. | Consistent storage need not reflect valid business rules. |
| **Business rule** | Which business policy currently applies? | Orders above threshold X require approval. | Not every rule is an invariant; policies can evolve over time. |

### 2.1. Preconditions can form part of an invariant

If `refund.execute` requires `status=APPROVED`, that is a precondition. The broader domain invariant is **no EXECUTED refund exists lacking valid approval**. To protect the whole system, ensure no script/worker/endpoint can write EXECUTED directly.

### 2.2. Invariants are more than CHECK constraints

A CHECK constraint enforces a condition on a single row. When an invariant spans **multiple rows, multiple services, or external providers**, you need transactions, locks, reservations, event states, idempotency, reconciliation, and sometimes **detection/remediation controls**.

### 2.3. Integrity does not equal confidentiality

Encryption keeps secrets under suitable mechanisms; an encrypted record can still hold the wrong amount. Domain invariants protect **meaning and state**. Assets need both control families where appropriate.

## 3. Categories of domain invariants to look for in design

| Category | Sample statement | Impact if broken |
|---|---|---|
| **Value/range** | Money is an integer minor unit, non-negative per policy. | Wrong balances or arithmetic errors. |
| **Referential integrity** | InvoiceItem belongs to an existing Invoice in the right tenant. | Cross-object mislinkage, orphaned assets. |
| **Uniqueness** | Each idempotency key has one logical operation per scope. | Double charges, double redemptions. |
| **State transition** | SHIPPED arises only from permitted states. | Shipping without verifying payment. |
| **Aggregate limit** | Total reserved + settled never exceeds captured. | Over-refunding. |
| **Authorization/ownership** | Never edit tenant B's data under tenant A's principal. | Cross-tenant leak or corruption. |
| **Approval/separation of duties** | Approver differs from requester when rule requires. | Fraud, self-approval. |
| **Temporal** | Grant unexpired and matches resource version at use. | Stale approval applied to modified object. |
| **Causality/event** | Record settlement only after matching provider event to payment/account. | Crediting wrong payment. |
| **Side-effect** | One logical refund triggers no two provider refunds. | Real financial loss. |
| **Auditability** | Sensitive transitions carry actor/outcome proof per policy. | Hard investigations, unaccountable changes. |
| **Isolation** | Tenant A request state never bleeds into tenant B job. | Cross-tenant corruption. |
| **Retention/lifecycle** | Never delete records under legal hold if policy forbids. | Destroying evidence or mandatory records. |
| **Ordering/version** | Never apply version 3 event after version 4 committed. | Out-of-order state regression. |

A domain usually has both **global** invariants and **per-operation** invariants. Aim to state verifiable conditions rather than vague claims like "data must be valid."

## 4. Writing precise invariants by object, scope, and state

Saying "Do not allow over-refunding" omits crucial detail. A reviewable/testable invariant specifies:

1. **Asset and owner:** which payment, which merchant/tenant?
2. **Unit:** amount in which minor unit and currency?
3. **Values counted toward the cap:** settled, reserved, pending provider outcomes?
4. **Authoritative source:** which ledger/payment record decides?
5. **Verification point:** before/at commit, before external side effects, at reconciliation?
6. **Exception states:** how are disputes, reversals, chargebacks, partial captures handled?
7. **Behavior on uncertainty:** reject/hold/reconcile; never take out-of-policy actions.

### 4.1. A structured statement

~~~text
Invariant FIN-REFUND-01:
  For every payment P belonging to tenant T and currency C,
  every committed authoritative snapshot must satisfy:
    settledRefundMinor(P) + reservedRefundMinor(P)
      <= refundableCapturedMinor(P)
  All quantities must use the same currency and accounting rules.
  Never use an eventual-consistent read model to grant new reservations.

Enforcement:
  Reservation inside transaction with suitable predicates/locking;
  unique logical operation ID;
  provider call only after valid reservation;
  UNKNOWN outcome holds or reconciles reservation per policy.

Failure:
  Cannot prove limit -> issue no new provider refund.
  Cannot obtain provider outcome -> do not auto-release reservation.
~~~

In real domains, define how `refundableCapturedMinor` accounts for chargebacks, fees, or external refunds. **Never copy an illustrative formula without aligning with domain owners and accounting.**

### 4.2. Invariants are living documents that must be versioned

Product rules evolve: new refund types, multiple currencies, new payment methods, updated approval policies. On every change, clarify whether old invariants still hold, what migrations are needed, and which policy version governs existing jobs.

## 5. From security objectives to domain invariants

A practical process to derive invariants:

1. **Identify assets:** money, roles, owners, contracts, inventory, transactions, tenant data.
2. **Identify unacceptable incidents:** financial loss, self-approval, document tampering, tenant leaks.
3. **State properties that must always hold:** never disburse above cap, zero cross-tenant writes.
4. **Identify actors/entry points:** clients, admins, workers, webhooks, crons, migrations, operators.
5. **Choose authoritative state and transaction boundaries.**
6. **List concurrency/latency hazards:** duplicate messages, concurrent requests, stale caches, provider timeouts.
7. **Specify protective controls and verification:** domain methods, databases, IAM, policies, tests.

### 5.1. Example with approved documents

The objective "signed documents cannot be altered without authorization" leads to:

- FINALIZED document revisions cannot be UPDATEd in place; edits create new revisions.
- Signature records bind the digest of **exact bytes/canonical representation** signed by an authorized signer.
- FINALIZED revisions must record timestamp, signer identity, and audit per policy.
- No download link may serve different content under the same revision identifier undetected.
- Users permitted to edit drafts do not automatically have permission to finalize or swap signers.
- Migrations must not silently rewrite finalized documents.

A digital signature is meaningful only if **key provenance, signed scope, verification flow, and finalize permissions** are sound. Revision immutability invariants still require enforcement in storage/application layers.

### 5.2. Example with access permissions

The objective "no cross-tenant writes" can be stated: every state transition on resource R commits only when the actor holds permission on **R's true owning tenant**, determined from authoritative metadata, never a self-asserted `tenantId`. This invariant requires enforcement across all entry points, not a single middleware.

## 6. State machine: expressing invariants as valid transitions

A state machine specifies permitted states and transition edges. It eliminates `setStatus(anyValue)` operations and clarifies what evidence each transition demands.

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> APPROVED: verified approver + matching scope
    REQUESTED --> REJECTED: rejection policy
    APPROVED --> RESERVED: atomic reservation
    APPROVED --> CANCELLED: cancellation allowed
    RESERVED --> EXECUTING: owner/lease and idempotency
    EXECUTING --> SETTLED: confirmed provider outcome
    EXECUTING --> NEEDS_RECONCILIATION: outcome unknown
    NEEDS_RECONCILIATION --> SETTLED: verified settlement evidence
    NEEDS_RECONCILIATION --> FAILED: verified no effect + release
    RESERVED --> CANCELLED: safe release before call
    REJECTED --> [*]
    SETTLED --> [*]
    CANCELLED --> [*]
    FAILED --> [*]
~~~

The diagram illustrates a refund workflow. Do not assume every system can safely transition from RESERVED back to CANCELLED: if an external call may have reached the provider, distinguish **sent vs unsent** and unknown-outcome states.

### 6.1. Guarded transitions with evidence

For `APPROVED → RESERVED`, guards may include:

- Approval belongs to exact payment/tenant/amount/currency/version.
- Approver is authorized and differs from requester if separation of duties requires.
- Authoritative ledger still holds enough refundable balance.
- No duplicate reservation/operation exists for the idempotency key.
- Policy/approval hasn't expired; resource wasn't canceled or placed in a blocked state.

**A status string `"APPROVED"` in a message is not evidence.** Query the approved record or verify a capability issued by an authoritative source.

### 6.2. Do not let callers set arbitrary states directly

Instead of `updateRefund({status:"SETTLED", amount:...})` from REST/queues, expose `approveRefund()`, `reserveApprovedRefund()`, `recordProviderOutcome()`, and `cancelBeforeExecution()` with dedicated guards. This supports **encapsulation, complete mediation, and fail secure**.

## 7. Aggregate boundary: who upholds the invariant?

In domain-driven design, an **aggregate** is a consistency boundary within which entities/value objects are managed together to protect invariants requiring atomicity within its transaction. Not all domain objects belong in one aggregate; overly large boundaries cause contention, while overly small ones scatter coupled rules without protection.

### 7.1. Choosing boundaries by invariant

| Invariant | Potential boundary | Why |
|---|---|---|
| Order line amounts non-negative; order total accurate | Order aggregate. | Lines belong to the order and update together. |
| Refund reserved + settled ≤ captured | Per-payment refund reservation ledger. | Needs concurrency control across multiple refunds on one payment. |
| Voucher redeemed at most once | Voucher redemption record with unique constraint. | Two orders must never consume the same token. |
| Employee cannot self-approve own request | Approval workflow and identity policy. | Cross-entity requester–approver relationship. |
| Shipment only when payment qualifies | Workflow/saga with authoritative payment evidence. | Typically cross-service, cannot share one transaction. |
| File content immutable under signed revision | Document revision owner + immutable storage policy. | Couples content, digest, and lifecycle. |

### 7.2. Do not equate a class with a transaction boundary

A class with private fields and a `validate()` method does not guard concurrency when multiple processes load copies and save. Persistence must perform **serialization/compare-and-swap/transactions**. Domain aggregates centralize rules, yet the persistence layer enforces conditions at commit.

### 7.3. When invariants span multiple aggregates

Do not stretch a global distributed transaction across all services just to group everything into one object. For cross-service invariants, design **safety protocols** using reservations, causal ordering, local constraints, sagas, and reconciliation. Crucially, never expose uncontrolled invalid states even before read models converge.

## 8. Value objects and data correctness

Primitives like string, number, and boolean allow invalid values: negative amounts, empty currencies, malformed emails, or invalid dates. **Value objects** enforce valid value sets at creation time.

### 8.1. Money is not a contextless float

~~~typescript
type Currency = "VND" | "USD";

class Money {
  readonly amountMinor: bigint;
  readonly currency: Currency;

  private constructor(amountMinor: bigint, currency: Currency) {
    if (amountMinor < 0n) throw new Error("NEGATIVE_MONEY");
    this.amountMinor = amountMinor;
    this.currency = currency;
  }

  static nonNegative(amountMinor: bigint, currency: Currency) {
    return new Money(amountMinor, currency);
  }

  add(other: Money): Money {
    if (this.currency !== other.currency) {
      throw new Error("CURRENCY_MISMATCH");
    }
    return new Money(this.amountMinor + other.amountMinor, this.currency);
  }
}
~~~

This example uses `bigint` and minor units to avoid floating-point errors, yet real currencies involve precision/rounding rules and ledger adjustments may need signed amounts. **Never assume Money is non-negative in every domain**; craft types matching the domain and accounting rules.

### 8.2. Limits of "make invalid states unrepresentable"

Type systems prevent constructing objects missing a currency, yet cannot protect corrupted DB rows, unvalidated JSON parses, ORM bypasses, queue payloads, or direct SQL scripts. Invariants still require **runtime enforcement and data-plane constraints**.

### 8.3. Separate ingress DTOs from domain types

Client or event inputs start as unknown/untrusted. Only after validation and authoritative lookups does the application service construct semantic value objects/commands. Never cast raw JSON into `ApprovedRefund` merely because the schema contains `approved=true`.

## 9. Input validation does not replace invariants involving permissions and state

An API can validate:

~~~json
{
  "paymentId": "pay-42",
  "amountMinor": 500000,
  "currency": "VND",
  "approved": true
}
~~~

Every field may be well-typed, yet there is **no proof** the caller owns the payment, enough refundable balance remains, the currency matches the payment, or an unrevoked approval exists. What must hold is the *domain invariant*.

### 9.1. Anti-pattern example

~~~typescript
// UNSAFE: validation + stale check only, then unconditional save.
async function refund(req: HttpRequest) {
  const input = refundRequestSchema.parse(req.body);
  const payment = await db.payments.findById(input.paymentId);

  if (input.amountMinor <= payment.capturedMinor) {
    await provider.refund(payment.externalRef, input.amountMinor);
    await db.refunds.insert({
      paymentId: payment.id,
      amountMinor: input.amountMinor,
      status: "SETTLED"
    });
  }
}
~~~

Flaws include: ignoring requester/resource tenant, ignoring prior refunds, worker races, calling provider before reserving, lacking idempotency, ignoring unknown outcomes, and trusting code flow alone as side-effect truth.

### 9.2. Place guards close to side effects

Controller validation helps UX, yet the **final decision** must execute in the transaction/operation actually mutating data or calling providers. Batch jobs, queues, webhooks, and support paths must uphold the same invariants.

## 10. Authorization is an essential condition of state transitions

A mathematically valid command can still be security-invalid if the principal lacks permission. Domain invariants often specify **who may change which state**.

Examples:

- `APPROVED` refund requires an approver with an active role at approval time.
- Approver must differ from creator when policy requires.
- Resource owner/tenant comes from DB, not body.
- Worker W holds IAM read access for reports yet executes only API-approved jobs.
- Support operators able to edit metadata cannot alter finalized ledger entries.

### 10.1. Authorized actors must still pass invariants

A platform administrator allowed to trigger support workflows must have no path bypassing refund arithmetic, document hashes, or single-use redemptions. **Broad authorization never means "permitted to corrupt data"**; emergency intervention needs dedicated workflows, controlled remediation, and separate audit.

### 10.2. PDP, PEP, and trusted attributes

~~~mermaid
sequenceDiagram
    participant U as Requester tenant A
    participant API as Refund API / PEP
    participant POL as PDP + trusted attributes
    participant REG as Refund owner/repository
    participant DB as Transactional database
    U->>API: Request refund payment P
    API->>REG: Load payment owner, amount, state, version
    API->>POL: Authorize actor + action + resource + context
    POL-->>API: ALLOW / DENY / INDETERMINATE
    alt ALLOW and valid invariant
      API->>REG: Reserve refund conditionally
      REG->>DB: Atomic state + budget constraint
      DB-->>REG: Commit reservation / conflict
    else No valid ALLOW
      API-->>U: Reject or controlled error, no protected effect
    end
~~~

Authorization must bind to the **real resource/version/scope**. If policy returns ALLOW for payment P yet the service writes payment Q due to a race or swapped ID, enforcement still fails.

### 10.3. Never trust permissions inside messages

An event carrying `requestedBy="admin"` or `approved=true` is merely producer-controlled data. If a consumer holds a strong service account, require an **approved job/approval record or verifiable delegated capability** and check state, tenant, and expiry at use time.

## 11. Tenant integrity and referential integrity in SaaS

Multi-tenant products typically enforce an invariant: **no links are created between resources of different tenants unless explicitly authorized**.

### 11.1. Data relationship example

An invoice in tenant A references a `customerId` in tenant B; a global-ID foreign key `invoice.customer_id → customers.id` might still succeed. Yet the **domain relationship is cross-tenant**.

Beyond foreign keys, consider:

- Composite tenant-scoped keys/unique constraints where the model permits.
- Relation validation from authoritative sources inside the transaction.
- DB roles/RLS and tenant-scoped queries.
- API authorization over both parent and target relations.
- Privileged workflows for tenant/owner changes rather than freeform patches.

### 11.2. Illustrative invariant

~~~text
TENANT-LINK-01:
  For every invoice I with customer relation C:
    tenant(I) = tenant(C)
  unless an explicitly approved cross-tenant relation type exists.

Input risk:
  Client submits customerId of another tenant.

Enforcement:
  Service loads I and C from authoritative storage,
  checks relation and caller permission, commits within transaction;
  database design limits orphan/wrong-scope relations where possible.

Tests:
  ID guessing, bulk imports, legacy routes, queues, concurrent owner moves.
~~~

### 11.3. Beware RLS and session context pitfalls

If a service sets tenant context on a DB connection and returns it to the pool without resetting, the next request can execute under the stale scope. RLS cannot rescue untrusted context switching or bypass-capable DB roles. Verify **both context origin and actual DB privileges**.

## 12. Concurrency: invariants break even when every single request looks valid

Two requests can each observe a valid snapshot while their **combined outcome is invalid**. Depending on data structure and isolation, this causes TOCTOU, lost updates, or write skew.

### 12.1. Refund race

~~~text
Payment P captured: 1,000,000 minor units.
Already settled:      600,000
Currently reserved:         0
Remaining refundable: 400,000

Worker A reads available=400,000, requests 300,000.
Worker B reads available=400,000, requests 300,000.
Both pass if (amount <= available).
Both A and B call the provider.

Without atomic reservation:
  settled/reserved can reach 1,200,000 > 1,000,000.
~~~

### 12.2. Common protective mechanisms

| Mechanism | Good for | Watch out for |
|---|---|---|
| **Conditional update / compare-and-swap** | State changes when version/condition still holds. | Inspect affected row counts, bound retries. |
| **Pessimistic lock / serialized transaction** | Invariants needing atomic read–modify. | Contention, deadlocks, timeouts, and lock scope. |
| **Unique constraint** | Ensuring a logical key/operation never duplicates. | Must choose exact key/scope; doesn't cover all rules. |
| **CHECK constraint** | Per-row value bounds per DB semantics. | Doesn't enforce rules across rows or services. |
| **Serializable isolation** | Concurrent transactions risking write skew. | Abort/retry overhead; test on real DB. |
| **Reservation ledger** | Holding budget/quota prior to side effects. | Requires reconciliation on unknown external outcomes. |
| **Single writer per key** | Serializing transitions per partition key. | Failover/replays and never assume broker is always exactly-once. |

No single mechanism fits every domain. **Choose based on the invariant and actual guarantees of the database, broker, and provider.**

### 12.3. DB transactions do not cover HTTP providers

A DB commit may succeed before the provider times out, or the provider may succeed before the worker writes DB state. Never conclude "transaction rolled back means the refund didn't happen" when side effects occur outside the DB. Design **UNKNOWN_OUTCOME / NEEDS_RECONCILIATION** states, idempotency, and reconciliation.

## 13. Persistence layer: do not make application checks the sole control

Domain code concentrates invariants in one logical place, yet data can be mutated via multiple entry points: batch jobs, migrations, admin consoles, event consumers, SQL clients, or older software versions.

### 13.1. Leverage constraints near the data source

~~~sql
-- Illustrative for DBs supporting integer types and CHECK constraints.
CREATE TABLE payments (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  currency TEXT NOT NULL,
  captured_minor BIGINT NOT NULL CHECK (captured_minor >= 0),
  settled_refund_minor BIGINT NOT NULL
    CHECK (settled_refund_minor >= 0),
  reserved_refund_minor BIGINT NOT NULL
    CHECK (reserved_refund_minor >= 0),
  version BIGINT NOT NULL DEFAULT 1,
  CHECK (settled_refund_minor + reserved_refund_minor <= captured_minor)
);

CREATE TABLE refund_operations (
  payment_id TEXT NOT NULL,
  operation_id TEXT NOT NULL,
  tenant_id TEXT NOT NULL,
  amount_minor BIGINT NOT NULL CHECK (amount_minor > 0),
  state TEXT NOT NULL,
  PRIMARY KEY (payment_id, operation_id)
);
~~~

Review **numeric types, overflow risks, concurrency, transaction isolation, and ledger synchronization** against the real DB. A CHECK on a summary row holds the budget only if every budget update goes through that row; if detail tables change independently without updating the summary, inconsistencies emerge.

### 13.2. Guarded atomic reservation

~~~sql
-- Transaction pseudocode with verified payment/tenant/currency.
UPDATE payments
SET reserved_refund_minor = reserved_refund_minor + :amount,
    version = version + 1
WHERE id = :verified_payment_id
  AND tenant_id = :verified_tenant_id
  AND currency = :verified_currency
  AND version = :expected_version
  AND :amount > 0
  AND settled_refund_minor + reserved_refund_minor + :amount
      <= captured_minor;

-- Only if exactly one row updated, proceed to insert
-- refund_operations UNIQUE(operation_id within payment scope)
-- and outbox in the same transaction.
-- If operation insert conflicts, roll back reservation.
~~~

This structure is illustrative, **not complete production SQL**. Handle overflow, locks/isolation, duplicate requests, captured-amount changes, audit, quotas, and refund exceptions. Never use self-asserted `tenant_id` or `currency` as ownership proof.

### 13.3. Never grant blanket update privileges for "flexibility"

If a worker only needs to update refund state yet holds rights to alter all ledger tables, a worker vulnerability can bypass domain logic. Separate database roles, network egress, and migration rights, paired with **audit relatively independent from the operator**.

## 14. Idempotency protects logical operations

Brokers redeliver messages, clients retry after timeouts, and workers crash after side effects. A key invariant is **one logical command never creates multiple independent side effects from unintended retries**.

### 14.1. An idempotency key is not an arbitrary string

Bind keys to:

- Principal/tenant or business operation scope.
- Action/resource/amount/currency and canonical request identity.
- A stable logical operation ID invariant across retries.
- Operation state and outcome, including UNKNOWN.
- TTL/retention suited to provider behavior and risk.

Prevent undetected reuse of the same key for different payloads. Never mint new keys whenever the broker redelivers the **same approved job**.

### 14.2. At-least-once delivery is not a security flaw when handled properly

Many brokers guarantee at-least-once delivery operationally. Domains must intentionally tolerate duplicates and out-of-order events. A unique record stops two local transactions from both claiming work, yet **does not guarantee exactly-once** with external providers lacking idempotency or reconciliation.

### 14.3. Tests must inspect real side effects

A test showing identical HTTP responses for two requests does not prove only one refund, email, or event ran. Check provider calls, ledgers, queues, storage, and audits. "Processed once" must be measured **where the side effect takes effect**.

## 15. Outbox and event-driven integrity

When a local transaction must both change state and emit an event, two non-atomic steps create bugs:

- DB commits, event publish fails → downstream workflow stalls.
- Event publishes, DB transaction rolls back → consumer acts on non-existent authoritative state.
- Event publishes twice → consumers must tolerate duplicates.

### 15.1. Transactional outbox

A common option writes **domain state and outbox record in the same local transaction**, while a dispatcher publishes outbox entries retryably. Consumers apply separate idempotency/state checks.

~~~mermaid
sequenceDiagram
    participant A as Domain application
    participant DB as Database transaction
    participant O as Outbox
    participant D as Dispatcher
    participant Q as Broker
    participant W as Consumer
    A->>DB: Validate authority + guarded state transition
    DB->>DB: Persist new authoritative state
    DB->>O: Persist event reference in same transaction
    DB-->>A: Commit
    loop Until delivered per dispatch policy
      D->>O: Read undispatched event
      D->>Q: Publish event ID with authenticated producer
      Q-->>D: Delivery acknowledgment
      D->>O: Mark or record attempt
    end
    Q-->>W: Deliver event (possibly duplicate)
    W->>W: Check provenance, job state and idempotency
~~~

**Outboxes do not automatically make consumers exactly-once.** When properly implemented they prevent losing events between DB commit and publish, yet dispatchers, brokers, and consumers can still duplicate work. Design retention, duplicate detection, poison-message handling, and backlog monitoring.

### 15.2. Event payloads do not replace authoritative state

An event carrying `status=APPROVED/amount=...` may be a snapshot from T1 received at T2 after policy, owner, or amount changed. Sensitive consumers must **check state/version/authorization** or rely on scoped grants with proper semantics prior to side effects.

### 15.3. Avoid sending unnecessary raw data

Full domain entities in events can leak PII or internal attributes to numerous subscribers and DLQs. Use messages carrying eventId/jobId/resource refs and only audience-permitted fields; data minimization is part of the integrity/security contract across boundaries.

## 16. Sagas and invariants across multiple services

An ordering flow can span order service, payment provider, warehouse, and shipping service. No ordinary DB transaction covers all of them. Domain invariants must be designed as **multi-step protocols**, each step guarded with trusted evidence.

Examples:

- Never issue SHIP without valid payment confirmation.
- Never refund twice when shipping fails.
- Never mark order COMPLETED without delivery evidence.
- Never run compensation if the original action never took effect or remains UNKNOWN.
- Never let stale events revert newer states.

### 16.1. Sagas need defined intermediate states

~~~mermaid
flowchart TD
    R["Order REQUESTED"]
    P["Payment RESERVED / AUTHORIZED"]
    C["Payment CAPTURED"]
    W["Fulfillment RESERVED"]
    S["Shipment DISPATCHED"]
    F["Order FULFILLED"]
    E["Needs compensation / reconciliation"]
    R -->|"Authorized order"| P
    P -->|"Capture succeeds"| C
    C -->|"Stock reservation succeeds"| W
    W -->|"Verified ship request"| S
    S -->|"Delivery evidence"| F
    P -->|"Timeout or decline"| E
    C -->|"Stock unavailable"| E
    W -->|"Shipping error"| E
~~~

Explicitly document **permitted temporary states**. For example, PAID yet unSHIPPED can be completely valid. The invariant isn't "every paid order ships instantaneously," but "no shipment starts without payment proof; overdue pending states are detected and handled."

### 16.2. Compensation does not always undo the outside world

Refunding does not turn back time and cannot recall sent emails or shipped parcels. Compensation is a **new business action** with its own permissions, limits, and effects—not a global DB rollback.

### 16.3. Distributed failure state table

| Failure point | Available evidence | State/action preserving invariant |
|---|---|---|
| Before payment call | No external side effects. | May cancel reservation per policy. |
| After sending payment request, no response | Unknown outcome. | Hold UNKNOWN, reconcile before retry. |
| Payment settled, warehouse rejects | Effective external transaction exists. | Enter controlled compensation. |
| Shipment dispatched, event lost | Fulfillment state lags. | Reconcile with shipping source; do not double-ship. |
| Event arrives after order CANCELLED | Newer state committed. | Never resurrect order; check version/protocol. |

## 17. Authenticity, cryptographic integrity, and domain invariants

A validly signed message guarantees **content wasn't altered relative to the signed copy** and the origin holds signing key rights per trust model. That differs from asserting **content obeys business rules**.

### 17.1. Cryptographically valid yet business-invalid webhooks

Suppose a payment provider sends a validly signed event containing `accountId=merchant-X`, `paymentRef=ref-42`, and `amount=500000`. If the SaaS invoice belongs to `merchant-Y`, or `eventId` already processed, applying the event is still wrong.

Consumers must verify:

1. Exact origin/signature or MAC authentication protocol; never trust `signed=true` in the body.
2. Accepted event type/schema/issuer/account.
3. Freshness, eventId, anti-replay, and ordering per protocol.
4. Authoritative mapping of `providerRef → payment/tenant`.
5. Matching currency, amount, merchant account, and state.
6. Valid state transition and version.
7. Downstream side-effect idempotency and audit.

**Signatures do not replace domain mapping, authorization, or idempotency.**

### 17.2. Checksums do not imply authenticity

A SHA-256 published beside a file catches accidental corruption when compared properly, yet if attackers can modify both file and digest, it proves no trusted origin. For artifacts needing origin proof, use suitable signatures/MACs, key management, digest checks, and **bind exact revision, document type, tenant, signer, and timestamp per contract**.

### 17.3. Canonicalization and payload binding

Signing a JSON string and then re-parsing/re-serializing in ways that shift meaning or omit critical fields can cause the system to verify one payload while acting on another. Define exact signed bytes/representations, accepted structures, and bound fields. With any algorithm, **verification must cover the exact data driving side effects**.

### 17.4. Valid signatures do not block replays

Old events still pass signature checks. Freshness and anti-replay are separate protocol concerns, typically needing event ID/timestamp, state versions, and idempotency. Clocks can drift; test clock-skew windows and behavior when the replay store is unavailable.

## 18. Audit, append-only ledgers, and history integrity

Integrity is not just present state. For payments, permissions, or certificates, know **who changed what, on what evidence, and whether edits/deletions afterward are prevented/detectable**.

### 18.1. When to use an append-only model

A ledger records adjustments as new entries rather than UPDATEing historical transactions. This preserves traces yet **does not automatically stop fraudulent entries**. Every new entry still requires authorization and invariants:

- Debit/credit or balance equations per chosen accounting model.
- No duplicate logical operations.
- No adjustments beyond authority.
- Every entry carries actor, transaction reference, immutable ID, and audit.
- Compensations never erase evidence of prior operations.

### 18.2. Double-entry journal invariant example

~~~text
LEDGER-POST-01:
  Every POSTED journal entry must satisfy:
    sum(debit) == sum(credit)
  within the same accounting basis/currency per designed model.
  POSTED entries cannot have amounts arbitrarily edited;
  reversals must create linked new entries with proper authority.

Avoid:
  UI-only balance checks before write;
  admin scripts directly UPDATEing posted rows;
  summing with floats lacking rounding rules.
~~~

In multi-currency systems, FX rules, rounding, and suspense accounts must be defined by domain experts; never blindly copy formulas across ledgers.

### 18.3. Audit privileges must be separated from the audited workload

A worker permitted to append audit entries must not have permission to delete or alter history/retention. Use isolated log storage, admin access controls, versioning, hash chaining, or signatures per risk, remembering that if one actor controls both events and keys/trust anchors, evidence can still be manipulated.

### 18.4. Audit failures are policy decisions

If sensitive actions mandate auditing, sink failures require approved handling: durable persistence in transaction/outbox, or halting protected actions. Never let an effective action go **untraceable** merely because logging is temporarily unavailable, unless policy explicitly defines recovery and alternative evidence.

## 19. Temporal invariants: time and versions are data too

Many invariants depend not just on values but **when**.

Examples:

- Approval valid until time X and strictly for refund version V.
- Revoked access grant must deny reads within revocation SLA.
- Expired inventory reservations must be released in a controlled way.
- Certificates or signed capabilities are valid only within their validity window.
- Promotions never apply out of window unless locked on time per policy.
- Never apply older event versions after newer state versions took effect.

### 19.1. Use time from authoritative sources

Clients can supply `requestTime` or expiry; never rely on those alone. Choose authoritative clocks such as transaction/database clocks or service authorities; define timezones and clock skew. Across systems, distinguish **business effective time**, event time, and processing time.

### 19.2. Never cache ALLOW decisions indefinitely

Authorization caches must bind to subject/action/resource/context/policy version with suitable TTLs. When owner, role, or state changes, enforce invalidation/re-evaluation strategies. **A stale ALLOW is not an invariant granting eternal permission.**

### 19.3. Expiration does not erase external side effects

An expired reservation does not prove the provider confirmed **no transaction occurred**. If a call was sent with unknown outcome, auto-releasing refund budget can enable over-refunding. Maintain dedicated states for **unknown outcomes and reconciliation**, never treating timeouts as failure proof.

## 20. Data integrity across APIs, batch jobs, migrations, and side paths

An invariant enforced solely at the main API is **incomplete protection**. Alternative paths often carry broader privileges for operations:

- GraphQL resolvers or legacy endpoints calling repositories directly.
- Bulk imports calling `updateAny()` and skipping domain operations.
- Event consumers reading status/owner/amount from messages and saving directly.
- Support tools mutating protected fields without workflows.
- SQL migrations editing historical rows or disabling constraints.
- Replication/recovery/backup restores introducing stale snapshots.
- CI/CD deploying builds missing guards or running with DB superuser roles.
- Scheduled multi-tenant jobs sharing a mutable `currentTenant` singleton.
- Third-party webhooks asserting pre-verified approvals/statuses without mapping checks.

### 20.1. Classifying state-mutation paths

| Entry point | Identity | Permitted mutations | Required enforcement |
|---|---|---|---|
| User REST API | Human principal | Commands on authorized resources. | AuthN/AuthZ, domain guards, transactions. |
| Webhook receiver | Partner identity | Verified event processing. | Origin, merchant mapping, state, anti-replay. |
| Queue worker | Workload principal + job context | Execute approved jobs. | Registry, versions, IAM, idempotency. |
| Support operator | Named admin principal | Scoped remediation. | Approval, reason, audit, no arbitrary raw updates. |
| Data migration | CI/CD/release identity | Controlled schema/data changes. | Review, dry-run, pre/post invariant checks. |
| Recovery/backup | Recovery principal | Restore snapshots and replay events. | Versions, reconciliation, access separation. |
| Analytics/export | Read-only workload | Never alter authoritative state. | Read scoping, zero write privileges. |

### 20.2. Avoid abusing "god repositories"

Exposing `runSql(sql)` or `updateAny(table, id, patch)` everywhere creates a massive **invariant-bypass surface**. Good encapsulation exposes narrow semantic operations, restricted DB rights, and guards at side-effect boundaries.

### 20.3. Migrations are business changes

A migration changing numeric precision, setting default statuses, or backfilling rows can violate rules even when new app code is correct. Before rollout:

1. Identify old/new invariants and legacy states to migrate.
2. Scan existing data for violations.
3. Author versioned, batched/transactional, appropriately reversible migrations.
4. Never disable constraints permanently or use unaudited `skipValidation`.
5. Validate post-migration data, monitor errors, and keep runbooks.
6. Separate data-repair decisions from domain-rule changes.

## 21. Case study 1: refund integrity in a multi-tenant SaaS

A SaaS runs payment orchestration for tenants A/B. Customers request partial refunds; managers approve above thresholds; refund workers call the provider; webhooks update outcomes; operators resolve stuck commands.

### 21.1. Assets and incidents to avoid

- **Captured and refunded funds:** total refunds exceeding allowed cap.
- **Tenant ownership:** Tenant A commands impacting Tenant B payments.
- **Approvals:** refunds must carry approval matching amount/currency/resource and SoD when required.
- **External side effects:** zero duplicate refunds from retries/crashes.
- **Ledger/audit:** accurately reflecting provider outcomes and actor/executor chains.
- **Credentials:** workers never misusing KMS/payment tokens outside scope.
- **Data exposure:** no card data, provider tokens, or excess PII in queues/logs.

### 21.2. Coded testable invariants

| ID | Invariant | Authoritative source |
|---|---|---|
| **RF-01** | settled + reserved ≤ refundable captured. | Payment budget ledger. |
| **RF-02** | Refund tenant/payment/merchant/currency match. | Payment registry. |
| **RF-03** | EXECUTED requires policy-valid approval matching amount/version. | Approval registry and state machine. |
| **RF-04** | Approver differs from requester when threshold requires. | Identity/approval service. |
| **RF-05** | One operationId never creates two logical refunds. | Operation ledger + provider idempotency. |
| **RF-06** | Never release reservation while provider outcome is UNKNOWN. | Reconciliation state. |
| **RF-07** | Stale or foreign-account events never transition state. | Verified provider mapping + version. |
| **RF-08** | Zero side effects on authorization DENY/INDETERMINATE. | PEP, workflow, and audit. |
| **RF-09** | Exports/notifications leak no payment secrets. | Output contracts, data policies. |
| **RF-10** | Every protected transition records requester, approver, executor, outcome. | Audit/outbox records. |

### 21.3. Weak architecture

~~~mermaid
flowchart LR
    U["User A"]
    API["Refund API: body tenantId + role"]
    Q["Shared queue: status=APPROVED"]
    W["Worker: DB admin / provider token"]
    DB[("All-tenant DB")]
    PSP["Payment provider"]
    HOOK["Webhook: trust payload status"]
    U --> API --> Q --> W
    W --> DB
    W --> PSP
    PSP --> HOOK --> DB
~~~

Weaknesses: role/tenant from payload, no transactional budget check, over-privileged worker, no reservations, provider called before saving authoritative state, webhook trusts body account, zero idempotency.

### 21.4. Architecture with invariant-protecting boundaries

~~~mermaid
flowchart TD
    U["Authenticated requester"]
    APPROVER["Verified independent approver"]
    PSP["Payment provider"]
    subgraph CTRL["API/domain integrity boundary"]
      API["Refund API + authorization PEP"]
      POL["Policy and resource ownership"]
      REF["Refund aggregate / state machine"]
      LED[("Transactional payment budget + operation ledger")]
      JOB[("Approved operation registry + outbox")]
    end
    subgraph EXEC["Asynchronous executor boundary"]
      Q["Broker: ACL + limited message"]
      W["Refund worker: scoped workload identity"]
      REC["Reconciliation process"]
    end
    subgraph OUT["External events and audit"]
      WH["Webhook verifier + merchant mapping"]
      AUD[("Protected audit")]
    end
    U --> API
    APPROVER --> POL
    API --> POL
    API --> REF
    REF --> LED
    REF --> JOB
    JOB --> Q --> W
    W --> JOB
    W --> LED
    W --> PSP
    PSP --> WH
    WH --> LED
    WH --> AUD
    W --> REC
    REC --> PSP
    REC --> LED
    API --> AUD
    W --> AUD
~~~

### 21.5. Proper end-to-end flow from request to settlement

1. API verifies requester and refund policy against payment/resource/tenant.
2. If approval is needed, create record bound to amount, currency, state, version, and approver.
3. Domain operation checks state and payment budget authoritatively.
4. Inside transaction, reserve budget with guard and write refund operation + outbox.
5. Dispatcher publishes `jobId`; worker authenticates via narrow workload identity.
6. Worker reads approved operation, state, TTL, scope, idempotency; never trusts `approved=true` in messages.
7. Worker calls provider with stable operation ID and merchant/scope-bound credentials.
8. Record outcome SETTLED/FAILED/UNKNOWN from evidence; reconcile as needed.
9. Webhook verifies origin, account mapping, event ID, and state; never blindly increments refunds.
10. Audit entire chain; notifications or exports follow separate data policies.

### 21.6. Adversarial scenarios to test

- Two 300,000 VND refunds read 400,000 VND budget concurrently: only valid reservation commits.
- User A submits B's `paymentId`: no refund/job/provider call created.
- Valid webhook signature for a payment belonging to another merchant: ledger untouched.
- Worker crashes after provider success: retry creates no second logical refund.
- Approver self-approves above threshold: blocked.
- Operator replays old event: rejected by state/version.
- Audit sink fails: follows policy, never silently loses mandatory evidence.
- Positive control tests actually complete refunds via mock provider and ledger in test env.

## 22. Case study 2: integrity of approved documents

A contract management system uses states DRAFT, IN_REVIEW, APPROVED, FINALIZED. After FINALIZED, customers download a fixed revision; modifications create new revisions.

### 22.1. Proposed invariants

- A FINALIZED revision cannot alter its body, attachments, or digest under the same `revisionId`.
- Approvals bind to the **exact revision hash**, approver identity, and policy.
- Users permitted to edit drafts cannot automatically finalize.
- One tenant cannot finalize another tenant's document.
- Every download serves only the exact revision and authorized recipient.
- Search indexes may lag yet must not surface **content whose permissions were revoked** outside policy.
- Finalization audits record actor, version, and outcome.
- Migrations or restores never silently modify old revisions.

### 22.2. Layered protection

| Layer | Control |
|---|---|
| Domain | Revision state machine, approval–hash binding. |
| Application PEP | Verified principal + action/resource/tenant authorization. |
| Persistence | Version/unique constraints, restricted UPDATE on finalized data, immutable revision model. |
| Storage | Object versioning and overwrite-prevention policies where needed. |
| Cryptography | Digests/signatures over exact data and signer trust per requirements. |
| Distribution | Download broker, cache/revocation policies, no arbitrary URLs. |
| Audit | Protected append-only transition evidence per policy. |
| Recovery | Verify digests/ownership/revisions on restore. |

### 22.3. Deceptively small vulnerabilities

If the UI blocks edits when FINALIZED yet a `bulkUpdate` API still updates bodies, the invariant breaks. If file bodies live in a bucket under a fixed object key and workers hold overwrite rights, `revisionId` can point to altered content while the DB still says FINALIZED. If hashes sit under the **same edit rights as files**, attackers alter both. **Always inspect real privilege boundaries**, not just in-memory domain object rules.

## 23. Designing multi-layered defense for invariants

Critical invariants typically need distinct defensive layers:

| Layer | Objective | Example |
|---|---|---|
| **Presentation/input** | Reduce malformed input errors. | Input schema accepts only integers and valid actions. |
| **Authentication/authorization** | Block unauthorized people or services. | PEP verifies refund on tenant-owned payment. |
| **Domain state machine** | Block illegal transitions. | Never EXECUTE before APPROVED. |
| **Application transaction** | Synchronize decisions and state mutations. | Reserve budget + outbox atomically. |
| **Database constraints/locks** | Block bad states on code races/bypasses. | CHECK, UNIQUE, conditional updates. |
| **Workload least privilege** | Contain blast radius if worker/controller fails. | DB role holds only needed operations. |
| **Integration boundaries** | Reject unauthentic/duplicate/stale responses. | Webhook signatures, account mappings, idempotency. |
| **Monitoring/reconciliation** | Detect/repair cross-system drift. | Reconcile provider ledger and audit. |

### 23.1. Layers must be relatively independent

If every layer calls one shared `isValid()` trusting the same client `tenantId`, they share a single point of failure. Defense in depth works best when **DB roles, constraints, authoritative metadata, and policies** can independently catch higher-layer bugs.

### 23.2. Avoid adding layers just for headcount

Copy-pasting validation logic 10 times hurts maintainability and creates version drift. Maintain a **single clear invariant definition** with boundary-appropriate enforcement rather than diverging per-route rules. Keep overlapping controls tested together when rules evolve.

### 23.3. Bounded contexts and ownership

Who owns mutating authoritative state? If Payment service owns the ledger, Report service must not update payment tables directly. Exchange data via explicit contracts and scoped rights rather than sharing admin DB credentials. Service boundaries mean little if IAM/DB grants let any service edit any table.

## 24. Modeling and verifying invariants

### 24.1. Expressing invariants as predicates

Simple formalization:

~~~text
For every payment p:
  p.refundedSettledMinor >= 0
  p.refundedReservedMinor >= 0
  p.refundedSettledMinor + p.refundedReservedMinor
    <= p.refundableCapturedMinor

For every refund r where r.state == EXECUTED:
  exists approval a:
    a.refundId == r.id
    a.tenantId == r.tenantId
    a.amountMinor == r.amountMinor
    a.currency == r.currency
    a.appliesToResourceVersion == r.approvedResourceVersion
    a.isValidAccordingToPolicyAtRequiredTime

For every operation ID in one defined scope:
  number of logically distinct external executions <= allowed cardinality

For every document revision d where d.state == FINALIZED:
  contentRef/digest cannot be replaced through ordinary update paths
~~~

`isValidAccordingToPolicyAtRequiredTime` must be concretely defined in real designs: approval-time vs execution-time policy, expirations, and revocations. Without specifying the evaluation instant, the predicate cannot be tested.

### 24.2. Design by contract

For any domain operation, specify:

- **Input/provenance:** command from verified actor, authoritative resource metadata.
- **Preconditions:** state, permissions, and data needed.
- **Postconditions:** new state, operation record, permitted events/side effects.
- **Invariant:** properties always holding at valid commits.
- **Failure semantics:** when to reject, retry, conflict, or enter unknown outcome.
- **Evidence:** audit/version/ledger fields proving execution.

### 24.3. Formal verification for high risk

Critical workflows can model state machines via transition tables, property tests, or formal tools like TLA+ for safety/liveness properties. They uncover subtle interleavings, yet **a sound model does not prove the implementation matches**; compare against real runtime, DB isolation, broker semantics, and IAM permissions.

### 24.4. Safety invariants vs liveness

- **Safety:** "Two refunds never execute outside one logical operation."
- **Liveness:** "A valid job eventually completes or terminates with a clear reason."

A workflow that blocks every action satisfies safety yet fails availability. Good suites test both **negative paths and good paths**, prioritizing financial/integrity preservation during dependency failures.

## 25. Techniques for testing invariants

Do not test only one method. Test **every state-mutation path** alongside real system side effects.

### 25.1. Domain operation unit tests

Verify all forbidden transitions, amount caps, version mismatches, wrong approvers, and missing fields. For value objects, test boundaries: 0, negative, huge numbers, currency mismatches, and rounding.

~~~typescript
test("domain rejects approving refund with mismatched resource/version", () => {
  const refund = RefundFixture.pending({
    id: "refund-A",
    tenantId: "tenant-A",
    amountMinor: 300000n,
    expectedPaymentVersion: 5
  });

  const grant = ApprovalFixture.verified({
    refundId: "refund-B",
    tenantId: "tenant-A",
    amountMinor: 300000n,
    paymentVersion: 5
  });

  expect(() => refund.approve(grant)).toThrow("APPROVAL_SCOPE_MISMATCH");
  expect(refund.snapshot().state).toBe("PENDING");
});
~~~

This is pseudocode; verified-grant fixtures are meaningful only when matching trusted evidence structures. Unit tests do not replace registry/DB integration tests.

### 25.2. Real database integration tests

Test conditional updates/unique constraints under **concurrent transactions**. Single-process unit mocks omit isolation, deadlocks, and READ COMMITTED vs SERIALIZABLE differences. For multi-row rules, test interleavings prone to write skew.

### 25.3. Property-based and model-based tests

Generate random sequences of approve, reserve, cancel, settle, retry, revoke, expire, and provider events. After every committed transition, evaluate invariant predicates on authoritative state. Model-based tests compare implementation against an expected state machine, emphasizing duplicates and out-of-order events.

~~~typescript
const operations = [
  "REQUEST", "APPROVE", "RESERVE", "SEND",
  "SETTLE", "FAIL", "CANCEL", "REPLAY", "EXPIRE"
] as const;

propertyTest(
  generateOperationSequence(operations, { maxLength: 120 }),
  async sequence => {
    const harness = await RefundHarness.withFakeProvider();
    for (const command of sequence) {
      await harness.tryCommand(command);
      const state = await harness.authoritativeSnapshot();
      expect(state.settledMinor + state.reservedMinor)
        .toBeLessThanOrEqual(state.refundableCapturedMinor);
      expect(await harness.hasUnauthorizedTransition()).toBe(false);
    }
  }
);
~~~

Pseudocode focuses on the **property**, independent of a specific library. If the harness skips provider side effects or rejects all commands, tests pass vacuously; include positive controls and full observability.

### 25.4. Bounded fault injection and chaos

Simulate crashes after DB commit before publish, after provider success before response, mid-transaction, during policy timeouts, on worker lease loss, key/identity rotations, and DLQ replays. Run solely in **authorized test environments** using synthetic accounts and sandboxed/mock providers.

### 25.5. Bypass paths

Attempt the same state transition via REST, GraphQL, queues, imports, migration fixtures, support tools, direct repository calls, and IAM. If the API blocks it yet a worker DB role can overwrite arbitrarily, boundaries remain weak.

## 26. Domain invariant testing matrix

The suite below illustrates translating invariants into evidence. Tailor cases to real business rules; never test real payments or tenant data outside authorized scopes.

| ID | Scenario | Expected |
|---|---|---|
| **DI-01** | Create refund with amountMinor = 0 or negative. | Rejected; zero reservations or provider calls. |
| **DI-02** | Amount exceeds DB numeric bounds / overflows. | Caught; no corrupted state committed. |
| **DI-03** | Refund currency differs from payment. | Approval/reservation fails to commit. |
| **DI-04** | Settled + reserved exceeds refundable captured. | DB/domain blocks transaction. |
| **DI-05** | Two refunds race for remaining budget. | Only valid reservation commits. |
| **DI-06** | Two transactions edit different rows causing write skew. | Aggregate invariant holds per chosen isolation/ledger. |
| **DI-07** | Duplicate operationId with identical payload. | Idempotent replay; no new logical refund created. |
| **DI-08** | Duplicate operationId with altered amount/target. | Conflict; authority not transferred to other operation. |
| **DI-09** | Refund jumps PENDING straight to SETTLED. | State machine / DB guard rejects. |
| **DI-10** | Approval grant belongs to another refundId. | Approval rejected. |
| **DI-11** | Mismatched approval amount/currency/version. | Transition blocked and properly audited. |
| **DI-12** | Requester self-approves when independent approver required. | No approved transition occurs. |
| **DI-13** | User A supplies Tenant B paymentId. | Zero cross-tenant data or side effects. |
| **DI-14** | Valid token with wrong audience or role scope. | Not accepted as authorized refund principal. |
| **DI-15** | Worker valid mTLS with nonexistent job. | No action taken. |
| **DI-16** | Queue message self-asserts `approved=true/tenant=B`. | Worker uses registry, never trusts message authority. |
| **DI-17** | Message replayed after job CANCELLED/REVOKED. | Job never resurrected; zero side effects. |
| **DI-18** | Provider reports outcome with mismatched merchant/payment mapping. | Ledger updates no wrong resource. |
| **DI-19** | Invalid webhook signature or tampered message. | No transition applied. |
| **DI-20** | Valid webhook carrying stale/duplicate event. | State/idempotency handles per contract. |
| **DI-21** | Worker crashes after DB commit before publish. | Outbox still publishes post-recovery. |
| **DI-22** | Dispatcher republishes an outbox event. | Consumer produces no duplicate logical side effects. |
| **DI-23** | Provider processes refund yet response lost. | Never retries with a new operation ID; reconciles. |
| **DI-24** | Worker releases reservation while outcome UNKNOWN. | Blocked until evidence resolves outcome. |
| **DI-25** | PDP returns DENY. | Zero unauthorized jobs/reservations/provider calls. |
| **DI-26** | PDP times out / INDETERMINATE. | No fail-open and zero protected side effects. |
| **DI-27** | DB version changes between authorization and commit. | Conditional guard/re-evaluation handles conflict. |
| **DI-28** | Stale cache still holds ALLOW after role revocation. | Revocation/freshness policy holds; no privilege escalation. |
| **DI-29** | Invoice links to customer in another tenant. | Referential/domain tenant guard blocks. |
| **DI-30** | DB connection retains Tenant A context while running Job B. | Zero cross-tenant queries/corruption. |
| **DI-31** | Single-use voucher redeemed concurrently by two orders. | Only one valid redemption succeeds. |
| **DI-32** | Inventory reservation consumed twice on retry. | No overselling or quota breach outside contract. |
| **DI-33** | Shipment event arrives before payment confirmation. | No illegal SHIPPED state created. |
| **DI-34** | Compensation triggers refund while payment outcome unknown. | Enters reconciliation; zero double effects. |
| **DI-35** | Another service directly updates finalized document. | Data-plane policy/constraints block it. |
| **DI-36** | Document content altered while revisionId/digest unchanged. | Integrity verification or immutability policy detects. |
| **DI-37** | Reader role attempts updating ledger via bulk import. | No bypass of domain protection. |
| **DI-38** | Support admin calls `updateAny(status)` outside workflow. | Permissions/transitions/audit block/control it. |
| **DI-39** | Migration adds default status violating contract. | Pre/post-migration integrity checks catch it. |
| **DI-40** | Restore old snapshot and replay newer events. | Version/idempotency/reconciliation preserve state. |
| **DI-41** | Audit sink fails when audit is mandatory. | Protection evidence not lost per policy. |
| **DI-42** | Misconfigured KMS/trust root. | Untrusted signatures/evidence rejected. |
| **DI-43** | Compromised provider credential tries out-of-scope op. | Broker/IAM/workflows limit blast radius. |
| **DI-44** | User A submits valid refund; mock provider completes. | Positive control succeeds; ledger and audit match. |
| **DI-45** | Concurrent export jobs for two tenants share worker. | Zero mixed ownership/state/caches/outputs. |
| **DI-46** | API returns 403 yet outbox/job was already created. | Test catches unauthorized side effect and fails. |
| **DI-47** | Lagging read model queried for available budget. | Stale reads never grant reservations. |
| **DI-48** | Child fan-out job attempts expanding scope/amount. | Scope attenuation / re-approval enforced. |

### 26.1. How to verify a "DENY" test genuinely passed

Inspect all of these together:

- HTTP/gRPC response, status, and error contract.
- Authoritative DB rows/versions/budgets/ledgers.
- Outbox rows and emitted/queued messages.
- Whether mock/sandbox payment provider was invoked.
- Object storage/export outputs and caches for bad data.
- Audit records for right actor, executor, decision, outcome.
- Whether real workload IAM/DB roles can bypass it.

**HTTP 403 alone is insufficient** if side effects ran prior to returning the error.

### 26.2. Test groups needing positive controls

- Identical request with right role + right tenant must succeed.
- Concurrency tests must confirm **two workers actually contended**, not ran sequentially.
- Webhook duplicate tests must confirm the first event ran.
- Outbox tests must confirm dispatcher/consumer actually operate.
- Version-mismatch tests must perform a genuine intervening version bump before commit.
- Legal-hold/immutability tests must target records actually under those controls.

If fixtures cause every operation to fail, negative tests pass falsely.

## 27. Pre-deployment invariant design review process

A design review can follow this sequence:

1. **Domain scope:** describe actors, assets, operations, data sources, and states.
2. **Integrity goals:** what must never happen to money, privileges, documents, or tenant data.
3. **Invariant statements:** concrete formulas/predicates naming valid states and check times.
4. **Trust boundaries:** map inputs across clients, events, webhooks, operators, DBs, providers, control planes.
5. **Authoritative sources:** owners, ledgers, policies, approved grants, versions, resource metadata.
6. **Ownership:** which aggregate/service may mutate authoritative state; what public interfaces exist?
7. **Enforcement:** domain guards, PEPs, transactions, DB constraints, IAM, provider mappings.
8. **Concurrency:** inspect interleavings, write skew, locks, isolation, optimistic versions, retries.
9. **Distributed protocols:** outboxes, sagas, idempotency, compensations, UNKNOWN_OUTCOME.
10. **Time/revocation:** does authority at T1 still hold at T2? Expiry/grant models?
11. **Failure semantics:** what happens on missing proof, timeouts, indeterminate policy, invalid keys/certs?
12. **Bypass inventory:** legacy APIs, GraphQL, batches, migrations, support, DLQs, direct DB paths.
13. **Evidence:** negative tests, property/model-based tests, fault injection, positive controls.
14. **Governance:** owners, ADRs, policy versions, migration plans, monitoring, residual risks.

### 27.1. Quick checklist

- [ ] Is each invariant written as a concrete proposition with clear data and scope?
- [ ] Are input validation, authorization, invariants, and cryptographic integrity separated?
- [ ] Are the state machine and forbidden transitions explicitly represented?
- [ ] Do aggregate/transaction boundaries hold rules requiring atomicity?
- [ ] Is the authoritative write model identified, avoiding stale read models?
- [ ] Are DB constraints/locking/version guards chosen for each race type?
- [ ] Does object/tenant ownership come from authoritative sources rather than self-asserted inputs?
- [ ] Do PEPs guard every side-effecting path, including workers and admin tools?
- [ ] Do events/webhooks verify provenance and state rather than being blindly trusted?
- [ ] Does every logical operation maintain idempotency across retries/replays?
- [ ] Do UNKNOWN external outcomes enter reconciliation instead of auto-releasing guards?
- [ ] Do saga compensations have dedicated permissions/guards rather than pretending global rollback?
- [ ] Do policy revocations, expirations, and resource versions take effect on time?
- [ ] Are DB superuser/shared credentials withheld from low-privilege workers?
- [ ] Do finalized records/ledgers have approved, audited remediation workflows?
- [ ] Have migrations, backup restores, DLQs, and support paths been reviewed?
- [ ] Does the system fail secure when policy/KMS/registry/DB cannot verify?
- [ ] Are there direct DB concurrency and side-effect integration tests?
- [ ] Are there property tests, fault injection, positive controls, and final-outcome checks?
- [ ] Does the ADR document owners, trade-offs, residual risks, and review triggers?

## 28. Sample ADR for critical domain invariants

~~~text
Title:
  Protecting payment/refund domain invariants in a multi-tenant SaaS

Context:
  Multiple APIs, workers, webhooks, and merchants can touch payments.
  Request retries, queue redeliveries, provider timeouts, and operator replays
  risk breaking refund budgets and permission boundaries.

Assets:
  Captured/refunded funds, payment ownership, approvals, provider credentials,
  transaction ledger, KMS keys, audit, tenant isolation.

Threat model:
  Tenant A user submits Tenant B's paymentId.
  Low-privilege producer spoofs approved=true in an event.
  Worker or provider integration compromised or faulty.
  Competing refunds and indeterminate provider outcomes.
  Not assuming cloud root compromise; control plane analyzed separately.

Invariants:
  RF-01: settled + reserved <= refundable captured.
  RF-02: payment/refund/merchant/tenant/currency must match.
  RF-03: never EXECUTE without scope/version-matched approval.
  RF-04: separation of duties when policy requires.
  RF-05: no two logical refunds from one operation ID.
  RF-06: UNKNOWN never auto-releases reservations.
  RF-07: stale/foreign-account webhooks never mutate state.
  RF-08: DENY/INDETERMINATE causes zero protected side effects.
  RF-09: zero secrets/PII leaked via queues/logs.
  RF-10: every protected transition audits actor/executor.

Authority and ownership:
  Refund domain owner controls state machine and approved commands.
  Authoritative payment ledger holds budget totals and operation records.
  PDP/PIP fetch roles, tenants, and merchant mappings from trusted sources.
  Gateway/client inputs never serve as authority.

Enforcement:
  AuthN/AuthZ at API/worker; approvals bound to exact scope.
  Conditional SQL reservations + CHECK + UNIQUE + transactions/outbox.
  Workers run with dedicated workload identities and minimal IAM/DB roles.
  Provider calls carry stable operation IDs, idempotency, reconciliation.
  Webhooks verify signatures/provenance + account/state/version.
  PEPs at DLQ replays/support and controlled migration paths.

Temporal and failure handling:
  Approval expiry, resourceVersion, and revocation policies documented.
  Unknown provider outcome -> reconciliation before retry/release.
  Never fall back to ALLOW, plaintext, or superuser on PDP/KMS errors.
  Bounded retries with backoff and state guards.

Evidence:
  Applicable cases from DI-01..DI-48, negative and positive controls.
  Concurrent DB tests; property-based state sequences.
  Fault injection before/after commit, provider call, and ack.
  Audit and side-effect verification; direct DB/queue path tests.

Trade-offs:
  Adds transaction coordination, outboxes, reservation ledgers,
  idempotency, and reconciliation; controlled latency/complexity increase.
  In return, prevents double-refunds, cross-tenant corruption, and retry bugs.

Residual risks:
  Provider contracts lacking required idempotency.
  Compromised credentials or control plane; privileged insider edits.
  Accounting rule bugs, legacy migrations, mismatched provider data.
  Manual recovery work requiring independent approval and audit.

Owner:
  Payment domain, Security, Platform/DB, SRE, and Finance owners.
  Re-review on new refund types, currencies, providers, webhooks,
  queue consumers, settlement rules, migrations, or IAM changes.
~~~

## 29. Common misconceptions

**"Invariants are just form input validation."** Type-valid inputs do not prove permissions, aggregate budgets, or state-machine validity; enforce guards at execution sources.

**"Using transactions eliminates all races."** Transactions still depend on isolation levels, data scope, and update predicates. Two transactions can still cause write skew without proper guards.

**"CHECK constraints protect every business rule."** Single-row CHECKs do not enforce sums across rows/services or external provider side effects.

**"Private fields in a domain class protect the DB."** Migrations, raw SQL, queues, and workers can bypass classes; enforce least-privilege roles and data-plane constraints.

**"Every intermediate state violates invariants."** `RESERVED`/`EXECUTING` jobs can be valid; distinguish authoritative state from eventual-consistent read views.

**"mTLS or signed webhooks are enough to trust business data."** Encryption/signatures prove peer/origin/byte integrity within limits, not valid tenant/resource/approval.

**"Approved in JSON counts as valid approval."** Approvals must originate from authoritative sources bound to actor/action/resource/version and be verified at use.

**"An admin role can put data in any state."** Operational rights never justify breaking financial balances, document immutability, or audit integrity.

**"Idempotency guarantees distributed exactly-once."** Know broker/provider semantics, UNKNOWN states, and reconciliation. Local DB unique constraints alone do not stop duplicate provider calls.

**"Provider timeout proves the command never ran."** The provider may have finished before the response dropped. Blind retries multiply side effects.

**"Saga compensation is a perfect rollback."** External actions cannot always be undone; compensation is a separate bounded operation with its own evidence.

**"Outboxes guarantee consumers never see duplicates."** Dispatchers can republish; consumers still need idempotency/state guards.

**"Workers need no authz checks because the API checked."** Workers must verify job context/provenance and execution authority; direct publishes or revocations over time can occur.

**"Just force everyone to call `updateStatus` in one service."** Raw DB roles or support tools bypassing it can still break invariants.

**"Digital signatures prove document content obeys rules."** Signatures prove bytes/origin in a trust model, not whether the signer had business authority or followed business rules.

**"HTTP 403 proves zero integrity errors."** If a job, file, or provider call was created before returning 403, an unauthorized side effect occurred.

**"Passing only DENY tests proves safety."** A broken system denying everything passes negative tests; positive controls and real consumer/provider execution evidence are mandatory.

**"Simple accounting rules work for every currency."** Precision, FX, reversals, and ledger rules are domain-specific; align with experts and test boundaries.

## 30. Self-assessment questions and exercises

1. How do domain invariants differ from input validation? Give an example where inputs are well-typed yet domain-invalid.
2. Distinguish precondition, postcondition, and invariant for a refund.
3. Why can a `RESERVED` state be valid in an asynchronous workflow?
4. When must invariants cover `settled + reserved` rather than `settled` alone?
5. Why does cryptographic integrity not prove a payment event is business-valid?
6. Write a clearly scoped invariant for a single-use voucher.
7. Write a cross-tenant invariant for an `invoice → customer` link.
8. On a multi-service DFD, which places must be marked as capable of mutating authoritative state?
9. How do aggregate boundaries maintain consistency, and why is a single class insufficient?
10. What rules should a `Money` value object enforce, and should floats ever be used arbitrarily for money?
11. Why must approvals bind to exact amount/currency/resource version?
12. May an approver with a valid role always approve their own request?
13. Compare conditional updates, unique constraints, and transaction isolation in protecting invariants.
14. Two workers both read `available=400000` and refund `300000` each; trace the race.
15. If reservation insertion hits a duplicate `operationId` after updating budget, how must the transaction react?
16. Why don't in-memory state machines replace DB concurrency controls?
17. If a provider refunded yet the response dropped, what state must the ledger record prior to reconciliation?
18. Which attributes should an idempotency key bind to prevent reuse across different payloads?
19. Why don't outboxes eliminate duplicate events at consumers?
20. How should a validly signed webhook carrying a mismatched `merchantRef` be handled?
21. What fresh permissions might a compensating refund in a saga require?
22. How do safety invariants differ from liveness properties?
23. When a user's permissions are revoked while a job sits queued, how do you choose between re-evaluation and approved grants?
24. How can a signed document revision change even though the DB digest didn't?
25. Why must audit trails separate requester, approver, executor, and replay operator?
26. Why does a global DB admin credential break domain ownership assumptions?
27. Which side paths commonly bypass state-machine operations?
28. How can a migration break invariants even when API code stays correct?
29. On a READ COMMITTED database running concurrent transactions, what tests catch write skew?
30. How do you apply property-based testing to a state machine receiving retries and out-of-order events?
31. Why doesn't checking a 403 response prove zero protected side effects?
32. In document exports, which invariants combine integrity with authorization and privacy?
33. Write 5 negative tests covering refunds, vouchers, tenant links, signed documents, and DLQ replays.
34. Write 3 positive control tests to avoid false passes on negative tests.
35. Propose an ADR when changing `refundableCapturedMinor` rules for a new provider.
36. Build a matrix mapping `invariant → authoritative state → enforcement layer → fault case → test evidence` for a real app.

**Conclusion:** **Domain invariants** are properties of business data and state that the system must preserve across all valid points, regardless of whether mutations come from APIs, workers, webhooks, scripts, or operational tools. Sound integrity design starts from **assets and unacceptable incidents**, expresses invariants precisely, selects sensible **aggregate/transaction boundaries**, and applies **authorization, state machines, database constraints, concurrency control, idempotency, and reconciliation** in their proper roles. Combining **fail secure, least privilege, defense in depth, trust-boundary reviews, and real side-effect testing** protects systems not just from malformed inputs, but from races, replays, stale state, distributed faults, and bypass paths.
