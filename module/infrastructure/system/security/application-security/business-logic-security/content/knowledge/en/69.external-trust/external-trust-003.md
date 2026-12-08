# External reference integrity

## 1. Objectives and scope

In the **External Trust** chapter, an external reference is an identifier or link used by an external system to identify an object: a payment ID, refund ID, shipment tracking number, merchant account, invoice, or approval document. External reference integrity means ensuring the system always resolves references to the right object, scope, and business relationship, from ingestion through effect creation.

This lesson belongs to module `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`. The focus is preventing abuse such as using a real transaction to pay for the wrong order, swapping a shipment reference to update the wrong customer, attaching someone else's document to bypass approval, or using duplicate callbacks to generate multiple effects.

After this lesson, you should be able to:

- Distinguish external IDs from authentication evidence, access permissions, and idempotency keys.
- Determine the complete namespace of a reference and bind it to a tenant and internal object.
- Design data and commands so callers cannot rebind references on their own.
- Handle duplicate callbacks, out-of-order arrivals, timeouts, and concurrent changes.
- Test the integrity of reference relationships rather than just string formats.

The providers, IDs, and endpoints below are hypothetical examples. SQL uses PostgreSQL syntax; Java illustrates design, not integration with a specific payment SDK. No additional notes outside the provided module scope are included.

## 2. A genuine payment ID can still be misused

The platform stores two orders:

| Component | Order A | Order B |
| --- | --- | --- |
| Tenant | `SHOP-A` | `SHOP-B` |
| Order | `ORD-A` | `ORD-B` |
| Expected amount | 500,000 VND | 50,000 VND |
| Internal payment attempt | `PAY-A` | `PAY-B` |
| Provider account | `MERCHANT-A` | `MERCHANT-B` |
| External reference | `pay_external_A` | `pay_external_B` |

A user belonging to SHOP-A sends:

```http
POST /orders/ORD-A/payment-confirmations
Authorization: Bearer <user-A-token>
Content-Type: application/json

{
  "providerPaymentRef": "pay_external_B",
  "status": "SUCCESS",
  "amount": 500000,
  "currency": "VND"
}
```

A flawed implementation might immediately trust `status`, or call the provider to verify that `pay_external_B` exists and succeeded and then mark `ORD-A` as paid. Both lack the relationship between the transaction, receiving account, payment attempt, and order.

Even if A supplies a reference to another successful transaction within SHOP-A for the same amount, using it to pay for an additional order is still invalid if business rules do not allow allocating that transaction. Matching tenant, status, and amount alone does not prove the right binding.

Principle of the example: the caller selects an internal payment attempt within their allowed scope; the backend retrieves the reference bound to that attempt. The reference, provider account, expected amount, and relationship to the order must not be replaced by fields in the confirmation request.

CWE-639 describes authorization bypass through user-controlled record keys. Swapping external references can create the same flaw even when identifiers are hard to guess. [Source: MITRE CWE-639](https://cwe.mitre.org/data/definitions/639.html).

## 3. Distinguish reference types

| Type | Purpose | Must not be implicitly inferred |
| --- | --- | --- |
| Provider object ID | Identify a payment, shipment, or invoice | That the sender has permissions on the object |
| Merchant/account reference | Select an account in the provider system | That the request is authorized to choose that account |
| Merchant-set business reference | Reconciliation, display, or search | Uniqueness, immutability, or platform control |
| Event ID | Identify an event per provider contract | That the object has only one event or events always arrive in order |
| Idempotency key | Identify retries of the same command | That it is a payment ID or proof of successful execution |
| Correlation ID | Link logs and traces | Authority to mutate data or business deduplication |
| Reference URL | Locate a document or resource | That the URL is safe for backend access or its content is valid evidence |

A value can appear across multiple channels: browser redirects, webhooks, CSV reports, reconciliation batches, and API responses. Each channel carries different assurance levels. A reference in a browser return URL is not proof of payment success; a signed webhook still needs checking to determine which payment it describes.

Metadata such as `orderId` at the provider may be editable by the merchant or another application. It helps reconciliation but becomes binding evidence only if write permissions, write timing, and protection mechanisms are clearly defined. Do not automatically treat metadata as the source of truth in place of internal mappings.

## 4. Business invariants to protect

| Code | Business invariant | Violation example |
| --- | --- | --- |
| R1 | An external object is identified by its complete namespace | Same ID in sandbox and production collapsed into one |
| R2 | Each binding points to the right tenant, connection, and internal object | SHOP-B's payment bound to SHOP-A's order |
| R3 | A confirmed relationship cannot be changed by ordinary confirmation commands | Swapping payment reference after approver approval |
| R4 | Relationships are created only from permitted evidence and workflows | Browser sends an arbitrary ID to claim ownership |
| R5 | Provider data must match business expectations | Success but wrong amount, currency, or receiving account |
| R6 | State transitions obey the internal state machine | Old callback reverts a cancelled order back to paid |
| R7 | An effect is recorded only as many times as business rules permit | Two distinct events both credit money for one payment |
| R8 | Timeouts and retries do not lose binding reconciliation capability | Creating a second payment because the first responded slowly |
| R9 | Decisions preserve provenance and relationship versions | Editing mapping causes old audits to be read under the new owner |

In a simple model, one provider payment binds to one payment attempt and one order. If the system allows one bank transfer to be allocated across multiple invoices, a dedicated allocation model with total-allocation limits and transactions is required. Do not drop unique constraints and treat every link as valid.

## 5. Namespace: a single string is usually not enough

### 5.1. Build a contextual identifier key

The key in the example is:

```text
(provider, environment, provider_account_ref, object_kind, external_ref)
```

- `provider`: which adapter or provider manages the object.
- `environment`: test, sandbox, or production, taken from the registered connection.
- `provider_account_ref`: the provider account that actually owns the object, including connected accounts if the model uses them.
- `object_kind`: payment, refund, shipment, or another type per adapter contract.
- `external_ref`: the exact ID per provider specification.

Tenant is an internal authorization boundary. Do not add tenant to the unique key if doing so allows the same external payment to be bound again for another tenant. In this example, the external object key is platform-wide unique; tenant is checked via binding and foreign keys.

If one provider account serves multiple tenants, the account does not determine the tenant on its own. Internal mapping to each payment attempt is needed. If a provider guarantees globally unique IDs, a shorter key may be possible, but that guarantee and environment boundary must be documented; do not infer it from observing a few sample IDs.

### 5.2. Preserve ID semantics

Treat external references as opaque strings unless the specification states otherwise. Do not convert to numbers dropping leading zeros, change letter casing, truncate length, or apply Unicode normalization to fix invalid data. Reject whitespace or unsupported characters per contract rather than silently turning one ID into another.

Database collation, cache keys, and application comparators must align with identifier rules. For example, if a provider is case-sensitive, unique constraints and queries must also be case-sensitive. When assembling cache keys, use an unambiguous encoding structure; concatenating strings with an unescaped delimiter can allow two distinct tuples to produce the same key.

If a provider reuses IDs after lifecycle end, the design needs an immutable identifier or protocol-backed generation/epoch. A client-sent timestamp does not resolve ambiguity. Do not reassign an old ID just because the old mapping was deleted from an active table.

## 6. Create bindings server-side

### 6.1. Secure initialization flow

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Application
    participant D as Database
    participant P as Provider
    C->>A: Create payment attempt for internal order
    A->>D: Check permissions, expected snapshot, save intent
    A->>P: Create payment using registered connection
    P-->>A: Provider object ID and result data
    A->>D: Verify and save binding with unique constraint
    A-->>C: Return attempt ID and UI-needed info
    P-->>A: Webhook may arrive before or after saving binding
    A->>D: Save to inbox to process or hold for reconciliation
```

The backend selects the connection based on tenant, contract, and permitted configuration. It stores the internal intent, expected amount/currency, and a stable command ID before sending the command. After receiving a trusted response, the backend checks object type, account, and saves the mapping.

The internal command ID can be sent to the provider in a supported correlation field, but it does not replace binding verification. If a callback arrives before the mapping finishes saving, store the event in an inbox or safe waiting area for reconciliation. Do not grab an arbitrary `orderId` from a callback and create a complete binding.

### 6.2. Separate reference identity from observed status

Once attached, the object-identifying components must remain stable. Provider status, inspection timestamps, and observed data may update with new events. Separating these two groups prevents full-entity updates where a callback accidentally overwrites `tenant_id` or `external_ref`.

If an order changes price after a payment attempt is created, handle according to business rules: cancel/close the old attempt and create a new one, or follow a transparent adjustment workflow. Do not alter the expected amount so an old payment suddenly matches the new order. The snapshot must include the order version or sufficient data to detect changes.

### 6.3. Imports and manual mapping

When importing history from CSV or when customer support needs to fix a mapping, use a dedicated administrative workflow: verify using the right provider account, restrict permissions, check for conflicts, record reason and evidence; apply independent approval if required by business rules.

Do not let the payment confirmation endpoint also accept mapping-change commands. A signature on an import file does not prove every row is bound to the right tenant. If a faulty binding that already produced effects needs fixing, preserve history, mark the binding disputed, and use an adjustment/reconciliation workflow instead of overwriting and losing the trail.

## 7. Data constraints to prevent misbinding and duplicate binding

### 7.1. Tenant-scoped SQL example

The schema below illustrates the binding portion once an external reference is obtained. Intents not yet assigned a reference are stored separately in the initialization flow. Internal IDs use UUIDs; names like `ORD-A` in explanations are readable labels.

```sql
CREATE TABLE orders (
    id uuid PRIMARY KEY,
    tenant_id uuid NOT NULL,
    UNIQUE (id, tenant_id)
);

CREATE TABLE provider_connection (
    id uuid PRIMARY KEY,
    tenant_id uuid NOT NULL,
    provider text COLLATE "C" NOT NULL,
    environment text COLLATE "C" NOT NULL,
    provider_account_ref text COLLATE "C" NOT NULL,
    CHECK (environment IN ('sandbox', 'production')),
    UNIQUE (
        id, tenant_id, provider, environment, provider_account_ref
    )
);

CREATE TABLE payment_attempt (
    id uuid PRIMARY KEY,
    tenant_id uuid NOT NULL,
    order_id uuid NOT NULL,
    connection_id uuid NOT NULL,
    provider text COLLATE "C" NOT NULL,
    environment text COLLATE "C" NOT NULL,
    provider_account_ref text COLLATE "C" NOT NULL,
    object_kind text COLLATE "C" NOT NULL,
    external_ref text COLLATE "C" NOT NULL,
    expected_amount_minor bigint NOT NULL,
    expected_currency varchar(3) NOT NULL,
    state text NOT NULL,
    version bigint NOT NULL DEFAULT 0,

    CHECK (object_kind = 'payment'),
    CHECK (octet_length(external_ref) BETWEEN 1 AND 255),
    CHECK (expected_amount_minor > 0),
    CHECK (expected_currency ~ '^[A-Z]{3}$'),
    CHECK (state IN ('BOUND', 'CAPTURED', 'CANCELLED', 'REVIEW')),
    CHECK (version >= 0),

    FOREIGN KEY (order_id, tenant_id)
        REFERENCES orders (id, tenant_id),
    FOREIGN KEY (
        connection_id, tenant_id, provider,
        environment, provider_account_ref
    ) REFERENCES provider_connection (
        id, tenant_id, provider,
        environment, provider_account_ref
    ),
    UNIQUE (
        provider, environment, provider_account_ref,
        object_kind, external_ref
    )
);
```

Limits such as 255 bytes, positive amounts, and state sets are choices for the example; actual adapters must fit provider specifications. Free orders need a separate workflow instead of sending a payment with an unsupported amount. The currency regex only checks format; a list of supported currencies and minor-unit rules are still required.

In the hypothetical adapter, `payment` is a single canonical object type. If a provider separates payment intents, authorizations, and captures, model the relationships among them; do not record three IDs as three independent sums of money.

The two composite foreign keys prevent an attempt from referencing another tenant's order or connection. The external object unique key intentionally excludes tenant so the same payment cannot be claimed as private property of two tenants. All key components are `NOT NULL` so missing values cannot weaken relationships.

PostgreSQL supports multi-column unique constraints and foreign keys. `CHECK` is unsuitable for expressing conditions that must continuously hold across data in other rows or tables. [Source: PostgreSQL 18 — Constraints](https://www.postgresql.org/docs/18/ddl-constraints.html).

### 7.2. What the schema does not protect on its own

Foreign keys do not prove the object actually exists at the provider, do not verify external ownership, and do not automatically stop someone with SQL privileges from updating the entire binding. The application must restrict writable fields; database accounts, column-level update permissions, or triggers can provide additional protection depending on design.

The `CHECK` on `state` only restricts values; it does not enforce the state machine. Unique keys also do not replace the rule that an order is only credited up to the required amount. If multiple attempts succeed concurrently, the system must lock the order or use an equivalent mechanism to classify overpayments and reconcile, rather than granting benefits twice.

When an insert collides on the unique key, treat it as a valid retry only if the existing row has the same internal binding and same command semantics. Do not use upserts like `DO UPDATE SET order_id = EXCLUDED.order_id`, as that turns a conflict into hijacking the payment.

## 8. Command design and verification in Java

### 8.1. Commands do not accept external references to rebind

The client API can use:

```http
POST /payment-attempts/<internal-attempt-id>/confirm
Authorization: Bearer <access-token>
Idempotency-Key: <command-key>
```

This request asks the backend to check an existing attempt; it does not accept `external_ref`, `provider_account_ref`, `paid=true`, or a client-declared amount to replace server data.

```java
public record ExternalReferenceKey(
    String provider,
    String environment,
    String providerAccountRef,
    String objectKind,
    String externalRef
) {}

public record VerifiedPaymentObservation(
    ExternalReferenceKey key,
    long capturedAmountMinor,
    String currency,
    String providerState,
    Instant observedAt
) {}
```

A record only represents data. The name `VerifiedPaymentObservation` does not create trustworthiness on its own: this object must be constructed inside the adapter after calling the API over an authenticated connection and checking the response, or after an authorized event-verification workflow. Do not deserialize client JSON directly into this record and treat it as verified.

### 8.2. Fetch data outside the transaction, recheck before commit

The pseudocode below illustrates the case where the mapping already exists. Helpers represent design responsibilities, not built-in Java or Spring functions:

```java
PaymentResult confirmPayment(
    Principal principal,
    UUID attemptId,
    String idempotencyKey
) {
    // Query scoped by principal; do not look up by bare attemptId alone.
    var candidate = attempts.requireConfirmableInScope(
        principal, attemptId
    );
    var connection = connections.requireAllowed(
        candidate.connectionId(), principal, "PAYMENT_READ"
    );

    // Endpoint and credentials come from server-side registry.
    var observation = gateway.fetchPayment(
        connection,
        candidate.externalReferenceKey()
    );

    return transactions.required(() -> {
        var current = attempts.lockInScope(principal, attemptId);
        var order = orders.lockInScope(principal, current.orderId());
        policy.requireCurrentPermission(principal, current, order);
        connections.requireStillAllowed(current.connectionId());

        if (current.version() != candidate.version()) {
            throw new ConcurrentModificationException();
        }
        if (!current.externalReferenceKey().equals(observation.key())) {
            throw new ExternalReferenceMismatch();
        }

        policy.requireMatchingPaymentFacts(current, observation);
        var replay = idempotency.findVerifiedReplay(
            principal, current, idempotencyKey
        );
        if (replay.isPresent()) {
            return replay.get();
        }

        stateMachine.requireCaptureTransition(current, order);
        idempotency.claimUnique(principal, current, idempotencyKey);
        var result = accounting.recordCaptureOnce(current, order);
        attempts.markCaptured(current);
        audit.recordCapture(principal, current, observation);
        outbox.recordPaymentConfirmed(current, result);
        idempotency.complete(current, idempotencyKey, result);
        return result;
    });
}
```

`requireMatchingPaymentFacts` verifies the exact namespace, receiving account per provider semantics, accepted captured/succeeded status, and amount and currency against the snapshot. Do not treat authorized or pending statuses as funds captured if business rules require capture. Amounts use minor units per currency; avoid `double` and do not assume every currency has two decimal places.

Fetching the observation before the transaction avoids holding database locks while waiting on the network. After fetching, binding, active permissions, and internal data versions must be rechecked before writing. Lock ordering for attempt and order must be consistent across all related flows to reduce deadlocks. Optimistic locking may be chosen instead of pessimistic locking if it protects the same invariants.

PostgreSQL holds row locks for the scope of a transaction and can encounter deadlocks between inconsistently ordered locking flows. Conflict handling and bounded retries should be designed. [Source: PostgreSQL 18 — Explicit Locking](https://www.postgresql.org/docs/18/explicit-locking.html#LOCKING-ROWS).

### 8.3. Limits of observations and transactions

An internal transaction does not lock provider state. A payment may incur a refund or dispute after the observation; subsequent events and reconciliation are required. `observedAt` helps check freshness per policy, but a timestamp alone does not prove data is the latest.

The pseudocode also assumes connection verification has a status source meeting validity guarantees. If the registry lives in another service or uses a cache, define the staleness window; do not claim immediate revocation just because a helper call exists.

Retries after an initial success must be recognized before re-applying initial state preconditions. Idempotency results are returned only after checking current permissions and command fingerprints. Do not let someone who lost permissions read sensitive results from cache. The case where two distinct attempts pay the same order requires dedicated rules in accounting and orders, not just uniqueness on the external reference.

## 9. Handling incoming references from redirects and webhooks

### 9.1. Browser redirects are only verification signals

A URL like `/checkout/return?paymentRef=...&success=true` is under the browser's control. It can help the UI locate an internal attempt within the current session scope, but the backend must verify permissions and payment evidence server-side before recording anything.

Even signed redirects must bind to the exact attempt, audience/purpose, and expiration per design; a signature does not prove the payment is currently captured. Do not place provider secrets in the browser for the client to self-verify or execute privileged commands.

### 9.2. Webhooks must be resolved using verified context

A suitable ingestion flow:

1. Select the registered endpoint configuration and verify the signature per protocol, including the raw body when required.
2. Determine provider, environment, and account from verified context and the registry; do not allow self-declared fields to override the connection.
3. Verify event type and object type; construct the external object key per the adapter.
4. Look up the existing binding using the complete namespace, then verify tenant and internal relationships.
5. Store in an inbox with a unique key scoped to the event ID guaranteed by the provider; process effects inside a transaction.
6. If a binding is missing or data conflicts, store in a bounded waiting/quarantine state and route to reconciliation instead of guessing the order from metadata.

Acknowledge receipt only once the event needing processing has been durably stored or successfully processed per contract. Do not return success and drop an unmapped event. Waiting areas need bounds on size, retention time, and access so external data cannot consume unbounded resources.

Stripe documentation notes webhooks can be delivered more than once and order of generation is not guaranteed; signature verification also requires the exact payload mandated by the signing scheme. These are traits to read per provider, rather than inferring every provider shares the same mechanism. [Source: Stripe — Webhooks](https://docs.stripe.com/webhooks).

### 9.3. Duplicate events and duplicate effects are two distinct layers

Two deliveries of the same event ID can be deduplicated by the inbox. However, two different event IDs can still both state that the same payment succeeded. Therefore, domain or ledger constraints are also needed so that payment does not generate a second credit, shipment, or entitlement grant.

An illustrative effect key is `(internal_payment_attempt_id, CAPTURE_RECORDED)`. If business rules support multiple captures per payment, the key and ledger model must be per valid capture; do not apply a simplistic constraint that drops real transactions.

Old events must not regress state from processed back to pending. Use sequence/version only when the provider guarantees its semantics and scope; do not treat arrival time or arbitrary timestamps as guaranteed order. When information is insufficient, re-query the API for the exact account or route to reconciliation.

Do not mark an inbox entry completed before the business transaction commits. If a worker dies after committing but before acknowledging the message, redelivery must see the recorded effect and terminate safely.

## 10. References in outbound commands: refunds and approvals

### 10.1. Do not let requests change the refund target

A dangerous command accepts `approvedRefundRequestId` while letting the client also pass `providerPaymentRef` and a new amount. It can retain the approval ID of transaction A while refunding transaction B or altering the amount after approval.

Execution commands should only select an internal refund request. The approval record must bind to meaningful values, such as:

```text
refund_request_id
payment_attempt_id
binding_version
approved_amount_minor
currency
refund_destination_policy
approval_version
```

Upon execution, the backend pulls the external reference and account from the protected binding, checks permissions, approval status, and the approved data fingerprint. If payment, amount, or business target changes, a new request version must be created and re-approved per policy. The requester must not be able to use an integration endpoint to bypass separation of duties.

### 10.2. Preserve amount invariants under concurrency

An illustrative invariant:

```text
refunded_amount + reserved_refund_amount <= captured_amount
```

When two refund requests run concurrently, checking and reserving amounts must be atomic on the related payment/ledger. Do not merely read remaining balance before calling the provider and send two commands exceeding the limit.

A workflow may transition `APPROVED -> SUBMITTING -> SUCCEEDED`, with an `UNKNOWN` branch on timeout and `FAILED_FINAL` when final failure evidence exists. In `UNKNOWN`, preserve the link to the original payment and continue reconciling; do not release the reservation merely because the HTTP client timed out.

Send the provider command with a stable idempotency key bound to the internal refund command, then store the provider refund reference and its link to the original payment. A well-formed refund reference belonging to a different payment must be blocked during result reconciliation.

### 10.3. References that are URLs

If an external party provides a URL to an invoice or approval document, do not treat it as proof of approval simply because its content can be downloaded. Verify provenance, ownership, immutability or digest/version of the document, and its relationship to the internal record.

When the backend must fetch a resource over the network, use a registered endpoint and contract-encoded IDs; do not concatenate or fetch arbitrary client URLs. Redirects, hosts, and attached credentials must obey the adapter's access policy. Receiving data from a familiar provider does not eliminate input validation requirements. [Source: OWASP API10:2023 — Unsafe Consumption of APIs](https://api-security.owasp.org/editions/2023/en/0xaa-unsafe-consumption-of-apis/).

## 11. Idempotency and the gap between two systems

Foreign keys and transactions protect only internal data. Provider calls and database commits do not automatically form a distributed transaction.

| Failure window | Risk | Illustrative handling |
| --- | --- | --- |
| Intent saved, not yet sent to provider | Command dropped | Outbox/worker reads intent and retries |
| Provider created object, response lost | Object created a second time | Use same idempotency key and reconcile on right account |
| Provider reference obtained, binding not yet saved | Callback cannot find mapping | Waiting inbox and restore binding from evidenced intent |
| Binding saved, client missed response | Client creates extra unintended attempts | Internal API idempotency returns same intent/attempt |
| Effect committed, worker not yet acknowledged | Message reprocessed | Unique effect and state machine block repetition |
| Refund command timed out | Refunded twice or wrong funds released | Hold unknown outcome state, lookup/retry per contract |

Idempotency keys, external object IDs, and business references must be stored separately. A command's key must not change merely because a worker restarted or credentials rotated. The command fingerprint should cover operation, internal target object, relevant binding/connection, and data affecting the outcome.

Providers may limit how long idempotency keys are retained. For instance, Stripe API v1 documentation describes potential key pruning after retention and creating a new request when a pruned key is reused. Do not rely on an external key for indefinite deduplication guarantees. [Source: Stripe — Idempotent requests](https://docs.stripe.com/api/idempotent_requests).

Once the safe retry window expires, prefer querying and reconciling using stored evidence instead of generating a new key and resending. If the provider lacks idempotency or sufficiently strong lookup capabilities, do not claim single-effect guarantees via HTTP retries; design must reflect that limit, potentially requiring automatic halting, manual handling, or protocol changes.

## 12. Retention, mapping fixes, and reconciliation

### 12.1. Do not use current data to rewrite history

Retain the binding creation source, timestamp, actor or job, connection/account used, intent ID, mapping version, and minimal observation evidence. If a partner changes receiving accounts, historical payments still belong to the old account; do not bulk-update them to point to the new connection and then refund old transactions using the new connection.

Credentials may rotate while account identity stays unchanged. Reconciliation must select credentials currently permitted to access that historical account; if permission no longer exists, route to an appropriate workflow instead of guessing another account.

When deleting operational data, retain tombstones or ledgers per policy so an old external reference cannot be re-ingested as a new payment. If identifiers must be purged for data-retention compliance, design replacement reconciliation/deduplication mechanisms with explicit assurance boundaries.

### 12.2. Reconciliation must also check relationships

Periodic reconciliation can find unresolved payments, unbound events, duplicate claims, amount discrepancies, or external refunds not matching original payments. Do not compare only daily totals: matching totals can still hide two transactions cross-bound to the wrong orders.

A decision audit record should contain:

```text
actor / job identity
internal order ID and payment attempt ID
tenant ID and connection ID
provider, environment, provider account
external object kind and masked reference if needed
binding version, operation, decision, reason code
observed facts, source event/command ID, correlation ID
```

Do not log tokens, private keys, card data, or full customer payloads to prove verification occurred. Protect logs and reconciliation data according to access controls, sensitivity, and retention windows. Audits for successful decisions must align with the transaction or outbox; rejected events must be persisted via a path not lost simply because a business transaction rolled back.

## 13. Reference abuse test matrix

Testing must inspect responses, mappings, state, ledger, inbox/outbox, and commands actually sent to the provider. An error response is insufficient if the side effect already occurred.

| Scenario | Expectation | Evidence to observe |
| --- | --- | --- |
| Replace external ref with another tenant's payment | Rejected, not rebound | Original mapping and order unchanged |
| Use another payment from same tenant, same amount | Not used for wrong attempt | Attempt–order relationship unchanged |
| Same ID in sandbox and production | Resolved separately | Only right-environment connection used |
| Same ID in two provider accounts | Not merged | Lookup key includes exact account |
| Payment reference sent as refund/shipment reference | Rejected for wrong kind | Kind not altered to bypass unique constraint |
| Two tenants claim same external payment concurrently | Only valid binding created | Unique constraint blocks second binding |
| Provider responds success but wrong amount/currency | Full payment not recorded | Snapshot not altered to match |
| Edit `orderId` metadata at provider | Does not transfer ownership | Server mapping remains link authority |
| Webhook arrives before binding is saved | Held safely for waiting, reconciled later | Order not guessed, event not lost |
| Two deliveries of same event ID | Single logical processing | Inbox deduplicates |
| Two event IDs report same payment succeeded | Single valid capture effect | Ledger/effect key not duplicated |
| Old event arrives after capture | State does not regress | State machine and reconciliation remain accurate |
| Payment created, response timed out | No extra payment created automatically | Retry with same command/key, with lookup |
| Refund timeout then late success callback | No additional refund issued | Reservation and refund ref reconciled |
| Change payment ref or amount after refund approval | Blocked or requires re-approval | Approval fingerprint/version verified |
| Mapping changed while confirmation flow is calling network | Conflict detected | Version rechecked before commit |
| Differing case, leading zeros, or Unicode | Follows provider semantics | Parser, cache, DB consistent |
| Reference URL redirects to another host | Follows adapter policy, no arbitrary credential leak | Network access controls and appropriate logs |
| User loses permission then retries reading idempotency result | No unauthorized data leaked | Current permission checked before returning result |
| Delete old mapping then replay historical callback | Entitlements not granted again | Ledger/tombstone and historical policy remain active |

Concurrency tests need barriers or coordination mechanisms so tasks truly overlap at the claim/write step; sending two requests sequentially does not prove race conditions are blocked. Fault injection should cover errors after provider execution but before local commit, and errors after commit before acknowledgement.

With property-based testing, generate near-identical namespace tuples and verify only the complete key resolves the binding. A useful property: changing any meaningful identifying component must never silently return the old binding, except for explicitly registered and verified aliases.

## 14. Applied exercises

### Exercise 1: Find what is missing in a lookup

A worker uses `findByExternalRef(event.paymentId)` and then marks the order paid. List the missing context, trusted source for each value, and conditions to check before transitioning state.

Hint: besides provider, environment, and account, you need the link to attempt/order, amount, currency, operation permissions, and effect deduplication rules.

### Exercise 2: Design multiple invoices using one bank transfer

The system allows one bank transfer to pay three invoices. Design an allocation table instead of binding the same reference to three independent payment attempts. Write the invariant that total allocations do not exceed received funds and how two concurrent allocations are handled.

### Exercise 3: Fix a mapping after goods have shipped

A payment was bound to the wrong order and triggered a shipment command. Propose how to flag the dispute, preserve audit, prevent further effects, verify the source of funds, and adjust data using a separate command. Explain why updating `order_id` directly is insufficient to repair consequences already incurred.

### Exercise 4: Protect an external approval record

A discount record uses an approved document URL signed in another system. Specify how to bind the document to the order, price version, approver, and expiration. Design scenarios where the document's content is modified or the URL is pointed to another order's document after approval.

## 15. Key takeaways

An external reference is only an identifier within a specific namespace and contract. Integrity requires trusted provenance, correct tenant and object binding, reconciliation with business truth, and mechanisms preventing relationship changes after acceptance.

Unique constraints and foreign keys protect data structure; object-level permissions, approval snapshots, and state machines protect business meaning. Inboxes, outboxes, idempotency, and reconciliation preserve those relationships across retries and gaps between internal systems and providers.
