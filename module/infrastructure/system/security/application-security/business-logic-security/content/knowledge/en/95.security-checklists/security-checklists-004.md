# New integration security checklist

## 1. Purpose: protecting business rules across system boundaries

A new integration opens another path for data and commands to enter the system. That path may be a payment API, shipping webhook, customer sync, entitlement service, event queue, or batch import job. Checking only that connections succeed and signatures are valid still lets the application ship goods without payment, record transactions under the wrong organization, or refund multiple times after timeouts.

In **Business Logic Security**, the central question is:

> When another system sends data, receives commands, responds slowly, sends duplicates, or reports inconsistent states, which business rules must still hold?

This checklist helps design and verify a new integration against those rules. It focuses on business invariants, state machines, object-level authorization, transactions, idempotency, and logic attack scenarios. Authenticated connectivity is a prerequisite; every authenticated datum must also have valid semantics for the specific transaction.

### 1.1. When to use the checklist?

- Before integrating a new external partner or internal service.
- When adding webhooks, background jobs, or sync paths capable of changing business state.
- When changing API versions, merchant accounts, tenant models, or retry policies.
- When adding write permissions to a previously read-only integration.
- When reusing an integration for a higher-impact action, such as moving from price lookup to transaction creation.

Each item must be marked with one of three statuses: `[ ]` incomplete, `[x]` backed by evidence, or `N/A — reason and approver`. Do not mark complete solely because partner documentation mentions a capability; verify the actual configuration and behavior your system uses.

## 2. Minimum integration profile

Before choosing technical mechanisms, clearly state what changes the integration is permitted to make.

| Item | What to define |
|---|---|
| Purpose | Collection, refund, fulfillment, entitlement granting, profile sync, or another purpose? |
| Owners | Who owns business rules, operations, and partner communication? |
| Data direction | Outbound commands, inbound webhooks, polling, queue consumption, or batch import? |
| Assets | Which funds, inventory, entitlements, customer records, or limits can be affected? |
| Actors | Which user initiates; which service executes; which tenant and partner account are involved? |
| Authoritative source | Which system determines price, permissions, payment state, and delivery state? |
| Identifiers | How are internal IDs, partner IDs, merchants, environments, and versions mapped? |
| Processing guarantees | What deduplication, outcome lookup, and key retention window does the partner support? |
| Failures | How are timeouts, lost events, out-of-order events, or unknown outcomes resolved? |
| Data and permissions | Which fields, credential scopes, and access durations does the integration need? |
| Limits | Are transaction limits, processing windows, data retention, and support scope agreed upon? |

A minimum diagram should show both outbound and inbound paths:

```text
User
   |
   v
Business API --> Internal DB + outbox --> Worker --> Partner API
                      ^                                |
                      |                                v
               Event processor <-- inbox <-- Webhook
                      ^
                      |
               Active reconciliation
```

The outbox stores outbound command intent in the same transaction as internal data. The inbox stores received events for controlled processing. Neither automatically turns multiple independent systems into a single transaction.

## 3. Running example: order payment and entitlement activation

Suppose a user buys a service plan. The application creates an order, calls a payment partner, and grants service entitlement after confirming funds were collected per the integration contract.

A sample set of invariants:

1. Order price and entitlements are determined on the server, bound to a locked version.
2. Payment transaction belongs to the exact order, tenant, merchant account, and environment.
3. Only a state confirming captured funds qualifies for entitlement; creating a payment session or holding funds is not automatically equivalent to capture.
4. Confirmed amount and currency must match the order policy.
5. One external transaction must not pay for multiple orders against the rules.
6. One order must not receive duplicate grants of the same entitlement due to retries or duplicate webhooks.
7. Canceled, expired, or late-paid orders must follow a defined handling flow.
8. Refund jobs must not exceed captured funds after accounting for already refunded and reserved amounts.

Checklists must clarify assumptions. The example below assumes one order is paid in full by one transaction in one currency. If the product allows underpayment, installments, overpayment, or multiple currencies, use a dedicated allocation model instead of forcing every case into an equality check.

### 3.1. Distinguish identifier types

| Identifier | Meaning | Do not assume it is |
|---|---|---|
| `orderId` | Internal order | Proof of payment |
| `paymentAttemptId` | A single payment attempt | The full history of the order |
| `providerPaymentId` | Partner transaction | Globally unique across all merchants and environments |
| `providerEventId` | A delivered event | Unique ID of the business effect |
| `commandId` | A stable business command | An ID regenerated on every retry |
| `idempotencyKey` | Replay-handling key within retention | Permission to execute the transaction |
| `correlationId` | Observability and tracing link | A data-enforced deduplication constraint |

The same transaction can emit multiple events with different IDs. Thus, deduplicating by `providerEventId` is insufficient to prevent granting the same entitlement twice.

## 4. Trust sources and data contract checklist

- [ ] Categorized every field by authoritative source and intended use.
- [ ] Data from browsers, redirects, or mobile apps never becomes proof of payment on its own.
- [ ] API responses and webhooks are interpreted strictly according to the partner's state semantics.
- [ ] Unknown fields, unfamiliar enums, missing data, and unsupported versions have explicit handling policies.
- [ ] Currency units, precision, rounding, time zones, and expiration interpretation are defined.
- [ ] Data is normalized and validated before being used in business comparisons or calculations.
- [ ] External IDs are mapped within the exact scope of partner, merchant, and environment.
- [ ] Callbacks with valid signatures are still checked for relationship to internal commands.
- [ ] Significant data contract changes are tested before acceptance.
- [ ] When value-creating conditions cannot be verified, the integration does not default to fulfilling, granting access, or paying out.

### 4.1. Sample authoritative source table

| Data | Authoritative source | Required checks |
|---|---|---|
| Price and entitlements | Locked internal catalog or quote | Matching version, actor, and expiration |
| Order owner | Authentication context and internal data | Correct tenant, valid permission |
| Actual collected amount | Verified partner outcome | Matches transaction, merchant, currency, and policy |
| Order state | Internal state machine | Valid state transition from current state |
| Granted entitlements | Entitlement management service | Unique constraint and link to issuing source |
| Notes or external metadata | Reference data | Never used alone to grant access or select tenant |

For example, a callback returning `status=success` might only indicate initiation succeeded. Map states according to the exact contract; never adopt a blanket rule that "success" always means funds were captured.

If a partner returns amounts in minor units, convert according to the integration's currency conventions. Never assume every currency has two decimal places. Money representations need appropriate precision, such as integers in agreed units or decimal types with explicit rounding rules.

## 5. Identity, tenant, and execution permission checklist

An integration holding valid credentials can still be abused to act on behalf of an unauthorized user. In that case, a privileged service executes a command that the initiating actor had no permission to request.

- [ ] Initiator has permission on the exact order, account, customer, or resource.
- [ ] Command creation permission is checked before calling external systems.
- [ ] Workers execute only commands created through valid flows that still satisfy required business conditions.
- [ ] Tenant is not selected solely from arbitrary fields in body, query, headers, or webhook metadata.
- [ ] Tenant-to-merchant and credential mappings are managed on the server.
- [ ] One tenant's credentials are never used to process another tenant's transactions.
- [ ] Endpoints for reading outcomes, retrying, canceling, and refunding also enforce object-level permissions.
- [ ] Integration credentials include only necessary operations; read access does not implicitly include creating or refunding transactions.
- [ ] Flows changing credentials, merchants, and callback endpoints have appropriate administrative authorization.
- [ ] Operations requiring approval check requester separation, matching version, and matching content.
- [ ] Defined how permission revocation affects already-approved vs. unapproved commands.

There is no universal rule that every job must re-check the initiator's current interactive permissions. Some commands are already approved and must finish per business commitment; others must stop when permissions are revoked. Classify clearly, store the basis of approval, and enforce the right policy at execution time.

### 5.1. Bind transactions to the right scope

A mapping may require these fields:

```text
tenantId
provider
environment
merchantAccountId
orderId
paymentAttemptId
providerPaymentId
expectedAmount
currency
orderVersion
```

When receiving a webhook, cross-check it against the mapping established during valid transaction creation. Never read an externally supplied `orderId` alone and update that order.

Unique constraints should reflect the ID scope guaranteed by the partner, such as `(provider, environment, merchantAccountId, providerPaymentId)`. Determine actual scope from the integration contract rather than guessing IDs are globally unique.

## 6. Outbound command checklist

- [ ] Commands are constructed from verified business data and locked versions.
- [ ] Clients cannot arbitrarily select authoritative amounts, statuses, beneficiaries, or merchant accounts.
- [ ] Every command carries a `commandId` that remains stable across retries.
- [ ] Side-effect-affecting fields stay consistent across retries.
- [ ] Defined how to look up an existing command before creating a replacement.
- [ ] Destinations and credentials are chosen from trusted configuration.
- [ ] User-supplied URLs, if required by a feature, enforce destination, redirect, and network access policies.
- [ ] Credentials are never forwarded to unauthorized hosts when following redirects.
- [ ] Timeouts, retries, and rate limits fit both partner capabilities and business rules.
- [ ] Network errors or transient status codes are never treated as proof that the command did not execute.
- [ ] Sensitive outbound data is minimized to what the operation needs.

### 6.1. Lock content after approval

For a refund command, the approval decision should bind to the request and version containing all decision-affecting fields: amount, currency, original transaction, and beneficiary if the business allows choosing a beneficiary.

If these change post-approval, reject the change or require re-approval. A worker seeing only `approved=true` and reading the latest amount from the record could execute an amount that was never approved.

### 6.2. Destination is also part of the trust boundary

If a service accepts arbitrary URLs and issues requests using internal network access or strong credentials, callers can steer the service to unintended targets. Define allowed destinations and verify them per deployment model; do not merely check that a URL starts with a domain string.

Protecting connection paths reinforces business protection: a refund command with the right amount sent to the wrong account or environment is still a wrong command.

## 7. Webhooks and event verification checklist

A cryptographically valid webhook only proves sender identity under the mechanism used. It does not prove which order the transaction belongs to, whether changing the current state is allowed, or whether the amount matches what is due.

- [ ] Webhook authentication is implemented per partner contract, including signed payload and accepted algorithms.
- [ ] If signatures rely on raw bodies, the system preserves exact byte sequences before JSON parsing/mutation.
- [ ] Key IDs, sender accounts, and integration configs map to trusted key sources; never fetch verification keys from arbitrary request-specified URLs.
- [ ] If the protocol uses timestamps and tolerance windows, they are verified strictly per protocol semantics.
- [ ] Replay protection and deduplication exist; timestamps do not replace business-effect constraints.
- [ ] Transaction ID, merchant, environment, amount, and currency match internal commands.
- [ ] Unmapped events do not cause the application to auto-create orders or grant entitlements.
- [ ] Unsupported event types and versions are not interpreted as success.
- [ ] Payload size, format, and endpoint processing cost limits are defined.
- [ ] Durable event receipt is distinguished from completed business processing.
- [ ] Acknowledge receipt per contract only after valid events are persisted or handed to a durable mechanism.
- [ ] Mechanism exists to detect and process received-but-unprocessed events.

### 7.1. Do not confuse different timestamps

An event may contain transaction occurrence time, event creation time, and webhook delivery timestamp. These values are not necessarily equal.

Old business events can be legitimately redelivered. Identify which timestamp is signed, which guards against replay, and which merely describes business timing. Do not reject valid older transactions solely because their occurrence time falls outside the request transmission window.

Conversely, a newly arrived webhook might describe an older state. Arrival order does not prove change order at the partner.

### 7.2. Two deduplication layers to separate

| Layer | Goal | Mechanism example |
|---|---|---|
| Event intake | Avoid creating multiple records for the same event in the same scope | Unique key on partner, account, environment, and event ID |
| Business effect | Avoid granting entitlements or recording funds multiple times for the same basis | Conditional state transition and unique key on business identifier |

An inbox record may be `RECEIVED`, `PROCESSING`, `PROCESSED`, or an error state needing attention. State names depend on the system, but "received" and "applied" must be kept distinct.

If a webhook arrives first, gets saved, and then the worker fails, a redelivery must not turn finding the inbox row into a conclusion that business processing is finished. The system must continue processing the pending row or have a dedicated recovery mechanism.

## 8. State machine and out-of-order events checklist

- [ ] Partner states map clearly to meaningful business states.
- [ ] Payment, order, entitlement, and refund states are separated when they describe distinct lifecycles.
- [ ] Every transition has conditions on source state, transaction, amount, and related version.
- [ ] No API allows clients to directly set states such as `PAID`, `FULFILLED`, or `REFUNDED`.
- [ ] Duplicate outcomes become no-ops when matching the exact same business basis.
- [ ] Older events do not illegally roll back state.
- [ ] Conflicting events are preserved as evidence and routed to a verification workflow.
- [ ] Late payments, double payments, and post-cancellation arrivals are defined.
- [ ] Defined when to actively query the partner instead of trusting a single event directly.
- [ ] Workers creating downstream effects execute only when step conditions remain valid or were locked per policy.

### 8.1. Sample reaction table

| Received data | Internal condition | Sample behavior |
|---|---|---|
| Payment session created | Order awaiting payment | Save reference; do not grant entitlement |
| Funds held, capture unconfirmed | Under separate auth/capture model | Record hold state; do not treat as captured |
| Full funds captured | Matches order, tenant, merchant, currency, version, and order eligible for payment | Record payment; create entitlement intent atomically |
| Same capture result arrives again | Transaction already recorded | Create no additional entitlement |
| Older failure arrives after success | No reversal basis | Do not downgrade to unpaid based solely on arrival order |
| Captured after order canceled | Normal payment flow no longer valid | Record actual captured fact; follow late-payment or reconciliation flow |
| Two different attempts both capture | Order allows single payment only | Record both transactions accurately; handle surplus per policy |
| Refund or reversal | Corresponding capture exists | Apply separate refund or adjustment lifecycle |

Preserve financial truth even when the normal order path can no longer apply. If the partner collected money for a canceled order, merely ignoring the webhook hides real money requiring handling.

Similarly, a refund event should not simply revert payment status to "never paid." Collection and refund history must remain rich enough to reconcile and determine already-granted entitlements.

### 8.2. Races between entitlement granting and order cancellation

If entitlement granting lives in another service, an `OrderPaid` event alone does not resolve races with cancellation commands. A policy is needed for when execution authority is locked:

- Cancellation is accepted only before a specific state transition, checked atomically.
- Or the entitlement service must verify current conditions and reject invalidated commands.
- Or the system permits execution first and revokes via designed compensation rules.

These are product-specific design choices requiring analysis. Adding a status read beforehand while still allowing uncoordinated changes afterward solves nothing.

## 9. Transaction, outbox, and concurrent updates checklist

- [ ] Recording external outcomes, transitioning state, and creating next-step intent have clear transaction boundaries.
- [ ] No gap exists where state updates while the next command is lost if a process stops.
- [ ] Competing workers cannot jointly apply the same transition or consume the same limit.
- [ ] Locking, conditional updates, or version controls match the invariant.
- [ ] Write paths from webhooks, polling, admin APIs, and jobs share the same protections.
- [ ] Marking inbox processed commits atomically with protected local updates.
- [ ] Outbox entries are written in the same transaction as the business changes that produced them.
- [ ] Outbox consumers tolerate duplicate delivery and mid-step crashes.
- [ ] Defined recovery for in-flight jobs when a worker dies or its lease expires.
- [ ] Single-process locks are not treated as sufficient protection across multiple instances.

### 9.1. Illustrative inbox processing flow

This is pseudocode for local updates; it is not complete implementation code:

```text
On receiving webhook:
    authenticate sender via trusted config
    parse and validate envelope
    in intake transaction:
        insert inbox by event ID with unique constraint
        if already exists, keep existing processing state
    return acknowledgement per contract after durable intake

When worker processes inbox:
    in business transaction:
        lock inbox record or use equivalent work-claiming mechanism
        if already PROCESSED: finish, do not re-apply

        read and coordinate locks on business records in consistent order
        check merchant, tenant, transaction mapping, amount, and currency
        evaluate state transition from current state

        if data invalid or conflicting:
            save rejection outcome or reconciliation request
            create no unauthorized business effects
        if new state transition accepted:
            record transaction and new state
            write outbox for downstream effect if needed

        mark inbox processing outcome in the same transaction
```

Any entitlement task in another service happens after this transaction. That task must carry a stable business ID and its own deduplication; marking the inbox `PROCESSED` does not prove the entitlement was granted externally.

If calling the partner for further verification, avoid holding data locks during network waits. Fetch verification first, then enter a transaction to re-check current state and version before applying.

### 9.2. Limits must still be protected atomically

For refunds, a typical invariant is:

```text
refundedAmount + reservedRefundAmount <= capturedAmount
```

Each new command must claim limit in the same atomic scope as creating the command. On success, move reservation to refunded. On definitive failure, release reservation. When outcome is unknown, do not return limit just because the request timed out.

Two commands with different IDs can still jointly exceed the limit if each reads the balance and writes independently. Event deduplication or ID deduplication does not replace protecting cumulative invariants.

## 10. Cross-system idempotency and retry checklist

- [ ] Defined what constitutes a single "business operation" and when a user actually requests a new operation.
- [ ] Idempotency keys have clear scope by tenant, client or actor, operation type, and partner account when needed.
- [ ] Same key binds to same business content; different content is rejected.
- [ ] Keys sent to partners remain stable across retries of the same command.
- [ ] Concurrent requests with the same key are coordinated by data constraints, not merely pre-insert checks.
- [ ] Defined responses when an operation is running, finished, definitively failed, or has unknown outcome.
- [ ] Retries apply only to error classes and timings permitted by contract.
- [ ] Bounded attempts, backoff, and load limits exist; retries do not create thundering herds when partners recover.
- [ ] Internal key retention and partner deduplication TTLs are explicitly documented.
- [ ] Never auto-generate a new key when it is unknown whether the old command produced side effects.
- [ ] Retrieving outcomes by key still checks current authorization.
- [ ] Independent business constraints stop callers from rotating keys to bypass rules.

### 10.1. A dangerous timeout scenario

```text
Application sends refund command R1 with key K1
Partner executes refund
Response is lost
Application generates R2 with key K2
Partner treats R2 as a new command and refunds again
```

Handling must retain command `R1` and its stable identifier. The system looks it up via supported reference or resends with the same key within the partner's commitment window. If no safe mechanism exists to conclude, route to reconciliation rather than guessing it was not executed.

Policy must account for partner key expiration. Resending the same key string after that window may no longer be deduplicated. Never claim indefinite protection merely because the internal database retains the row.

### 10.2. Idempotency does not mean "exactly once"

A common model is at-least-once delivery combined with deduplication at side-effecting points. This requires coordination at every boundary:

| Boundary | What to coordinate |
|---|---|
| Client to API | Key, content fingerprint, permissions, and recorded operation |
| DB to outbox | Send intent and business change in the same transaction |
| Worker to partner | Command ID, stable key, and lookup capability |
| Webhook to inbox | Event ID, durable intake, and processing state |
| Event to entitlement | Entitlement ID and unique creation conditions |

For example, a unique key on `(tenantId, orderId, benefitType)` may fit if each order grants one entitlement of that type. If an order has multiple line items or independently provisioned units, choose an identifier reflecting the exact business unit rather than copying a sample key mechanically.

Request fingerprints should cover normalized effect-bearing fields after valid parsing, such as amount, currency, order, and beneficiary. Fingerprints do not replace permission or limit checks.

## 11. Partial failures, reconciliation, and compensation checklist

- [ ] Distinguished unsent, sent, confirmed success, definitive failure, and unknown-outcome commands.
- [ ] Every failure case has a next action, owner, and review deadline.
- [ ] Queries or reconciliation data sources independent of webhooks exist if required by business.
- [ ] Reconciliation results flow through the same state and invariant checks as other entry points.
- [ ] Polling never directly overwrites a state just updated by a webhook.
- [ ] Defined how long-held funds, inventory, or entitlements are handled.
- [ ] Compensation is an action with its own permissions, conditions, ID, and audit.
- [ ] Reruns or replays do not bypass checks merely because an operator initiated them.
- [ ] Processes exist for unmapped transactions, overpayments, and cross-system discrepancies.

| Scenario | Risk | Behavior to design |
|---|---|---|
| Partner received command but response lost | Recreating the effect | Keep identifier, mark unknown, and query |
| Internal commit done but worker not yet sent | Forgotten intent | Outbox and pending-work recovery mechanism |
| Webhook received but processing errored | Lost business update | Durable inbox, retries, and backlog monitoring |
| Entitlement granted but result save lost | Duplicate grant on rerun | Source ID and deduplication at entitlement service |
| Funds captured but service cannot be provided | Holding funds against policy | Reconciliation and approved compensation |
| Refund timed out | Both double-refunding and prematurely releasing limit | Keep appropriate reservation until conclusive outcome |

Compensation is not an instant rollback of a distributed transaction. A refund can fail, take time, or fail to claw back already-consumed entitlements. Model both the progress and outcome of compensation actions.

When outcome is unknown, the safe action depends on the asset protected: hold limits, pause new entitlement grants, allow lookups, or escalate to manual handling. Store evidence and define resolution paths so "pending" states never sit unowned.

## 12. Credentials, observability, and integration lifecycle checklist

- [ ] Credentials are stored and provisioned only to right components; never placed in client code or logs.
- [ ] Test and live environments are separated by config, accounts, and data as required.
- [ ] Key rotation plans handle in-flight requests and webhooks.
- [ ] Compromised credentials can be revoked while retaining data for reconciliation.
- [ ] Logs link tenant, order, command ID, partner transaction, and event ID.
- [ ] Audits clearly record who created, who approved, which version executed, and which outcome was verified.
- [ ] Never log full tokens, secret signing keys, or unnecessary sensitive data.
- [ ] Metrics exist for invalid webhooks, duplicate events, unknown-outcome commands, backlogs, and reconciliation mismatches.
- [ ] Ability to pause new side effects while still receiving necessary evidence and resolving in-flight transactions.
- [ ] When retiring an integration, accounted for late webhooks, pending commands, reservations, and remaining data obligations.

For example, disabling the worker sending new commands should not mean deleting the inbox or abandoning tracking of already-sent payments. An integration no longer accepting new transactions may still need to process outcomes, refunds, and reconciliation for old ones.

Rate limits and business limits must be kept separate. Requests-per-minute caps control load; rules like "one entitlement per order" or "total refunds cannot exceed captured funds" still need independent constraints.

## 13. Logic attack test scenario matrix

Integration tests must prove business outcomes, not just that endpoints return HTTP success. For each scenario, inspect data, state, reservations, outbound call counts, and actual granted entitlements.

| Scenario | Test action | Observed outcome required |
|---|---|---|
| Spoofed browser result | Alter redirect params to paid | No entitlement granted from browser data |
| Bad signature | Send tampered body or invalid signature | No business updates created |
| Wrong tenant | Use cryptographically valid event mapped to another tenant | Relationship rejected; wrong tenant's order unchanged |
| Wrong merchant or environment | Use transaction from another account or environment | Not accepted as payment for target order |
| Wrong amount or currency | Send result mismatching payment policy | Does not follow paid-in-full path; saved as exception |
| Held not captured | Send status representing authorization only | No entitlement granted under example assumption |
| Skip approval | Call refund execute directly on unapproved request | No outbound command sent |
| Edit post-approval | Change amount or source transaction before worker runs | Unapproved content not executed |
| Duplicate event ID | Send same event multiple times concurrently | Effect not applied again |
| Different event IDs, same outcome | Send two events confirming the same transaction | Only one basis grants the entitlement |
| Out-of-order | Deliver processing state after captured | State does not roll back illegally |
| Webhook and polling race | Run both update paths on same transaction | One state transition and one entitlement intent |
| Capture post-cancel | Receive success after order was canceled | Record actual funds; follow late-payment flow |
| Two attempts both capture | Confirm two transactions for one order | No duplicate grant; surplus tracked |
| Same key, different content | Retry while changing amount or beneficiary | Conflict rejected; no different command under old key |
| Key rotation for business replay | Send multiple keys for an execute-once request | Business constraints still hold |
| Post-effect timeout | Drop response after partner processed | Do not auto-generate new command; query using old ID |
| Post-intake failure | Stop worker after inbox saved | Event recovery resumes; not mistakenly marked done |
| Failure around commit | Stop before or after committing changes and outbox | No state change with lost send intent |
| Expired key | Simulate retry when partner no longer deduplicates | Lookup or exception policy applied |
| Refund limit race | Two individually valid commands exceed captured total | Reserved plus refunded stays within limit |
| Operational rerun | Replay inbox, outbox, or old batches | Never skips authorization or creates duplicate effects |

To test object-level authorization and amount checks, pass authentication successfully in a test environment first and then supply mismatched relationships or invalid business values. If every request is rejected at signature verification, the test only proves the signature layer, not the downstream layers.

### 13.1. Minimum concurrency scenario

For an order not yet granted entitlement:

1. Prepare a captured transaction matching the order completely.
2. Create two events with different IDs reflecting that same outcome.
3. Send them concurrently via two tasks or independent connections; optionally run polling alongside.
4. Wait for workers and entitlement consumers to finish.
5. Verify only one effective state transition and one entitlement per business unit.
6. Verify remaining deliveries are recorded properly without creating extra outbox entries or grant commands.

This test must be paired with unique constraints and designed transaction mechanics. One error-free run does not prove all interleavings are safe.

### 13.2. Properties to verify after every event sequence

```text
No entitlement granted from unverified payment.
Each external transaction binds to exact integration scope and order.
Every state transition is permitted by the state machine.
No duplicate effects beyond replay contract.
Total refunded + reserved does not exceed captured amount.
Unknown outcomes retain identifiers, evidence, and reconciliation path.
Invalid or conflicting events do not destroy history needed for investigation.
```

Generate sequences combining duplicates, reorderings, retries, cancellations, and late outcomes to verify these properties. Prioritize sequences capable of creating money, entitlements, or altering cross-tenant resources.

## 14. Evidence template for a checklist item

| Field | Example |
|---|---|
| Control ID | `INT-PAYMENT-01` |
| Rule | An order grants one entitlement per defined type and unit |
| Contract assumption | Identified which status truly means capture succeeded |
| Data source | Internal payment attempt mapping and verified partner outcome |
| Enforcement point | Outcome application transaction; unique key in entitlement service |
| Entry points | Webhooks, polling, and manual reconciliation |
| Evidence | Two distinct event IDs and polling run concurrently; verified grant count |
| Operational signals | Deduplication conflicts, entitlement backlog, and unknown transactions |
| Owner | Payment business team with entitlement management team |
| Remaining limitations | Deduplication scope and conditions needing exception handling |

Every incomplete item must state impact, owner, and resolution plan. `N/A` items must explain why there is no corresponding effect; for instance, a read-only catalog sync may not need a refund mechanism, yet must still verify price sources if that data is used to sell items.

## 15. Completion criteria for a new integration checklist

- [ ] State contracts, identifiers, data units, and authoritative sources are clear.
- [ ] Initiators and execution services have proper permissions on exact objects, tenants, and partner accounts.
- [ ] Sensitive values are not determined directly from client or external metadata.
- [ ] State transitions and approval rules are enforced across every entry point.
- [ ] Updates involving limits and entitlements are protected against concurrent operations.
- [ ] Retries, idempotency, and replay protection have documented scope and retention windows.
- [ ] Handling exists for duplicate events, out-of-order events, lost responses, and unknown outcomes.
- [ ] Inbox, outbox, and consumers have recovery paths creating no extra effects.
- [ ] Test evidence covers both authentication failures and post-authentication business failures.
- [ ] Observability, reconciliation, pausing, compensation, and discrepancy ownership exist.
- [ ] Considered impact of key rotation, API upgrades, or retiring the integration.
- [ ] Remaining limitations are recorded alongside accountable sign-off decisions.

An integration protects business logic when every piece of data and command crossing system boundaries is bound to the right identity, resource, state, and permitted effect, and retries or partial failures never manufacture unauthorized entitlements.
