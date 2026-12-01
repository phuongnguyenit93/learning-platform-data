# Connecting Technical Tradeoffs to Business Requirements and Graceful Degradation Plans

## 1. From the CAP Theorem to Product Decisions

In the **CAP and Tradeoffs** chapter, the critical question is not just *"Does the database lean toward consistency (C) or availability (A)?"* but also:

> "When part of a NoSQL system disconnects, slows down, or cannot uphold its normal guarantees, which features must stay strictly accurate, which may continue using stale data, and how will users be informed?"

Suppose an e-commerce platform includes:

- Product catalog and search pages.
- Shopping cart.
- Inventory.
- Order creation and payment.
- Customer profiles.
- Promo codes / vouchers.
- Product recommendations.
- Sales reports.
- Login, authorization, and fraud-prevention systems.

A network partition between two deployment regions can prevent data replicas from seeing each other. If the system tries to keep every feature behaving as in normal times, the risks are:

- Both regions selling **the last remaining unit of inventory**.
- Charging twice for a single purchase intent.
- Redeeming a voucher beyond its usage cap.
- Allowing a user whose access was revoked to perform sensitive actions.
- Two workers creating duplicate orders.
- Falsely notifying a user that a transaction succeeded when commit status is unverified.

Conversely, **shutting down the entire website** just because a search index slowed down can inflict far more product damage than the technical incident warrants.

A responsible design connects four elements:

~~~text
Business requirements
       |
       v
Data invariants + acceptable staleness
       |
       v
Actual guarantees of the NoSQL store / distributed architecture
       |
       v
Controlled graceful degradation modes
       |
       v
Recovery, reconciliation, monitoring, and verification
~~~

**Graceful degradation** is not returning a fake success response at all costs. It is intentionally preserving **safe, valuable functionality** while stepping down service levels where conditions to fulfill the full contract no longer hold.

## 2. What Does CAP Actually Say?

### 2.1. The Three Letters C, A, P

In the context of the CAP theorem:

- **C — Consistency:** typically understood under the *single-copy consistency* or linearizability model: operations observe state equivalent to a single ordered copy, respecting real-time ordering per definition.
- **A — Availability:** every request sent to a non-failing node in the model must eventually receive a non-error response. This is a theoretical definition, **not identical** to a service's 99.9% uptime metric.
- **P — Partition tolerance:** the system operates under conditions where some messages between nodes are dropped or the network splits, even while some nodes remain running.

A common pitfall is thinking **P is an optional toggle switch**. In multi-node systems, network partitions are a risk you must account for. When a partition occurs, the system may have to trade off answering every request against preserving strong consistency guarantees.

### 2.2. An Illustrative Outage

~~~text
                   Before Outage
             Region A <------> Region B
                 K=10             K=10

                    Network Split
             Region A    X       Region B
                 |                    |
           Client A writes K=11  Client B reads/writes K

Two common directions:

Prioritize consistency:
  One side is not allowed to confirm conflicting operations,
  or certain requests must wait/be rejected.

Prioritize availability:
  Both sides keep serving local requests,
  accepting temporary divergence and needing convergence / conflict resolution.
~~~

Never turn this example into "every CP database blocks all reads" or "every AP database writes on both sides." Real behavior depends on **key scope, quorum/leader, consistency level, operation type, and topology**.

### 2.3. CAP Does Not Say You Only Pick Two Fixed Letters

"Pick two out of three" is an easily misunderstood mnemonic. When there is **no partition**, a system can both serve requests and maintain linearizability. When a partition genuinely exists, upholding both C and A under those two strong definitions cannot always be guaranteed for every request.

A product can:

- Permit stale reads while blocking conflicting writes.
- Block payment confirmation while still allowing catalog browsing.
- Use different quorums per operation.
- Switch one region to read-only mode.
- Return `PENDING` instead of `SUCCESS`.
- Halt writes on one specific key while continuing writes on another.
- Serve bounded-staleness caches for non-sensitive data.

Therefore, describe **behavior per access path and business invariant**, instead of labeling an entire product CP or AP.

### 2.4. Consistency in CAP Differs from ACID Consistency

In ACID, **C** means a transaction transitions data from one constraint-satisfying state to another constraint-satisfying state.

In CAP, **C** concerns observable behavior of distributed operations under a consistency model.

The two concepts are related yet **not synonymous**. A database with linearizable single-key reads can still fail to protect a multi-item invariant if the app executes separate, uncoordinated writes.

## 3. Tradeoffs Beyond CAP: PACELC and Real Operations

CAP focuses on **network partitions**. Yet most of the time systems run on relatively healthy networks, where tradeoffs still exist:

- Confirming writes across multiple replicas/regions adds round trips.
- Reading the newest data may require a leader or quorum.
- Reading a nearby replica risks stale data.
- Multi-partition transactions raise coordination and cost.
- Trimming p99 latency sometimes trades away consistency levels or feature scope.

The **PACELC** mental model summarizes:

> If there is a partition (P), weigh Availability vs. Consistency (A/C); Else (E), when there is no partition, weigh Latency vs. Consistency (L/C).

Not every product enforces one choice system-wide. An application can combine choices per use case.

### 3.1. Practical Tradeoff Table

| Choice | Potential Benefit | Potential Cost / Risk |
|---|---|---|
| Read from nearby replica | Low latency, offloads leader | Data lags behind authority |
| Strong read from authority | Fresher view per contract | Higher latency, or rejected if authority unreachable |
| Write needing only local ACK | Faster response | Replication lag, failover/RPO risks per architecture |
| Write waiting on quorum/coordination | Protects ordering/durability within contract | Extra round trips, lower availability under faults |
| Multi-item transaction | Protects broader invariants | Coordination cost, contention, scope limits |
| Asynchronous read model | Fast, scalable queries/search/analytics | Data lag, requires reconciliation |
| Use cache when backend fails | Preserves partial read UX | Staleness and invalidation concerns |
| Reject sensitive ops when unverifiable | Protects correctness and security | Reduces availability for that feature |

Do not treat the benefits in the table as absolute guarantees. Measure on your actual workload and config.

## 4. Start with Business Invariants, Not Database Configs

An **invariant** is a condition that must never be violated in any state the system publishes as valid.

Examples:

- Inventory is never allocated beyond available stock.
- Clicking "Pay" with the same idempotency key never creates two charges.
- Balances and journal entries never drop one leg of a transfer.
- One username belongs to at most one account within the defined scope.
- Users whose access was revoked cannot read sensitive data.
- An order in state `CANCELLED` must never flip to `SHIPPED` from an old callback.
- An expired reservation must never be confirmed as valid.

Those invariants differ sharply from targets like:

- Catalog shows new prices within a few seconds.
- Recommendations may come from yesterday's data.
- Sales reports refresh every minute.
- View counters lag by a few minutes.
- A user editing their profile immediately sees their own update.

The latter are typically **freshness, UX, or SLO** goals—not necessarily requiring system-wide strong transactions.

### 4.1. Classifying by Tolerance for Error

| Tier | Trait | Examples | Default Direction |
|---|---|---|---|
| I0 — Must never violate | Money, permissions, ownership, uniqueness invariants | Debits, inventory holds, ACL revocation | Verify at authority; reject/wait if conditions missing |
| I1 — Must converge under control | Multi-step workflows, eventual by design | Order projections, shipment updates | Pending, outbox, idempotency, reconciliation |
| I2 — May show bounded stale data | Low-sensitivity reads | Product descriptions, public articles | TTL/versioned cache, warn where needed |
| I3 — May temporarily omit/disable | Supporting features | Recommendations, rankings, analytics dashboards | Hide module, simple fallback, return unavailable |

This is a **design taxonomy**, not a universal industry standard. The exact same field can sit in different tiers depending on the action. Product price can come from cache while browsing, yet **checkout price must be confirmed at transaction commit**.

### 4.2. One Data Field, Two Different Requirements

Example `product.price`:

**Catalog page:** may show cached price with an update policy if the contract permits.

**Checkout step:** must apply valid business pricing and promotions—for instance via time-bounded quotes or authoritative verification before committing.

You cannot use "catalog prices can be stale" as an excuse to charge an expired wrong price.

## 5. Define Guarantee Scope Before Choosing Degradation Behavior

A NoSQL database can provide different guarantees by:

1. **One key/document:** atomic updates, CAS/conditional writes.
2. **One logical partition:** scoped operations or transactions.
3. **Multiple items/partitions in a transaction:** dedicated API with limits.
4. **One client session:** read-your-writes or monotonic reads.
5. **One region:** intra-region write ACKs and quorums.
6. **Multiple regions:** replication and conflict resolution.
7. **External read models:** search, caches, vector stores, analytics with separate sync schedules.

Example:

~~~text
Client
  |
  v
Order API
  |
  +--> Orders DB (source of truth)
  |        |
  |        +--> Region B replica
  |
  +--> OrdersByCustomer projection
  |
  +--> Search index
  |
  +--> Analytics warehouse
~~~

A committed transaction in Orders DB does not make all four copies/paths reflect the result at the exact same instant without explicit coordination contracts.

**Degradation modes must follow real access paths**: "GET /orders from source," "GET /orders via projection," and "POST /payments via gateway" do not automatically share one consistency level.

## 6. Turn Business Needs into Testable Technical Contracts

Before picking an implementation, write testable statements.

### 6.1. Overly Vague Requirement Example

> "Orders must be consistent."

That fails to specify:

- No duplicate orders created?
- Customer sees just-created order immediately?
- All regions see it immediately?
- How fast must order search update?
- May order requests be accepted when inventory is unreachable?
- If payment response times out, what status does the order show?

### 6.2. Rewritten as Concrete Contracts

> "One idempotency key creates at most one accepted order."

> "Return `CONFIRMED` only once the authoritative source confirms reservation and order status per protocol."

> "After a successful order creation response, the order-by-ID lookup endpoint provides a read path ensuring the creator sees the newly confirmed version."

> "Customer order lists may lag up to the published freshness SLO; the UI shows a syncing state before the record arrives."

> "When inventory cannot be verified, the endpoint does not confirm stock availability; it rejects or accepts an uncommitted intent if policy allows."

Now every promise is anchored to **data, scope, and behavior when unmet**.

## 7. Three Response Styles When Normal Guarantees Are Lost

### 7.1. Fail Closed

Reject the operation when safety conditions cannot be verified.

Examples:

- Do not capture payment if idempotency/state cannot be verified.
- Do not grant access when mandatory permission checks fail.
- Do not confirm the last ticket when the slot authority is unreachable.
- Do not issue additional quota when remaining quota cannot be verified.

**Benefit:** minimizes invariant violations.

**Tradeoff:** that specific feature becomes unavailable.

### 7.2. Bounded Fail Open

Continue serving despite incomplete information **only when the risk is pre-approved**.

Examples:

- Show cached public articles.
- Substitute popularity rankings for personalized recommendations.
- Serve slightly stale catalog lists within an allowed TTL.
- Allow viewing previously downloaded content offline if offline rights are valid.

Never fail open automatically on **permissions, money, inventory, or risk limits** just to lower HTTP 5xx counts.

### 7.3. Pending / Queued Without Claiming Success

If a request can be safely accepted yet cannot finish immediately, the API can:

- Persist a durable request intent.
- Return `PENDING` or `ACCEPTED`.
- Provide a request ID for tracking.
- Complete once dependencies recover.
- Clearly tell the user it is not yet confirmed.

Example:

~~~json
{
  "requestId": "REQ-1001",
  "status": "PENDING",
  "message": "Request received; order not yet confirmed.",
  "statusUrl": "/api/requests/REQ-1001"
}
~~~

**Critical boundary:** never return `202 Accepted` if the request **has not been stored durably** somewhere recoverable per contract. Keeping it only in pod RAM means a crash breaks the "accepted" promise.

## 8. Service Degradation Levels

An operational approach defines modes per **feature or dependency**, not just one global switch.

| Level | Description | User Behavior |
|---|---|---|
| D0 — Normal | Read/write paths and dependencies meet SLOs | Full functionality |
| D1 — Reduced auxiliary features | Recommendations/analytics slow or failing | Hide side modules, use simple fallbacks |
| D2 — Controlled replica/cache reads | Source slow; qualified caches/replicas healthy | View stale data within allowed bounds |
| D3 — Selective read-only | Cannot verify write correctness | Browse safely; mutation actions locked |
| D4 — Deferred intake | Durable queue available; sync processing blocked | `PENDING` status, progress lookup |
| D5 — Temporary rejection | No valid/durable execution path available | Clear unavailable or retry-later message |

Levels **do not have to move in lockstep**. Payments can sit at D5 while catalog runs at D2 and recommendations at D1.

### 8.1. Modes Must Never Trigger by Gut Feeling

Every mode needs:

- Quantitative triggers or incident conditions;
- Service, region, and tenant scope;
- Permitted data paths;
- Non-negotiable invariants;
- API and UX behavior;
- Maximum duration;
- Authorized operators/automation to toggle;
- Exit / recovery criteria;
- Audit logging.

## 9. Degradation Matrix by Business Feature

| Feature | Must Never Go Wrong | When Critical Dependency Fails | What Can Stay Up |
|---|---|---|---|
| Product catalog | Never leak unauthorized data; never lock wrong final price | Stale cache within TTL for public items | Browse products, images, descriptions |
| Search | Never return items outside ACL | Basic/keyword filter or temporary search error | Simple search |
| Recommendations | Never leak personal data | Turn off personalization; use approved popular list | Rest of page keeps working |
| Cart | Never silently drop user intent | Local draft / queued edit marked unsynced | View and edit draft |
| Inventory | Zero oversells | Refuse reservation confirmation; optional waitlist | View labeled estimated availability |
| Checkout | Never duplicate orders or charges | Read-only/wait; or PENDING with durable intent | Keep cart, view details |
| Payment | Zero double charges; never report paid unverified | UNKNOWN/PENDING, reconcile with provider | View status and reference ID |
| Voucher quota | Never breach policy cap | Temporarily disable new promo applications | Keep standard pricing, retry later |
| User profile | Prevent lost updates / wrong auth reads | Cache non-sensitive fields only; block edits | View permitted fields |
| Authorization | Never allow unauthorized actions | Fail closed on sensitive actions | Public or policy-approved offline access |
| Order tracking | Never fabricate invalid state transitions | Show last known checkpoint | View confirmed progress |
| Analytics | Never present delayed data as live | Display "updated through..." banner | Historical reports |
| Notifications | No uncontrolled wrong/duplicate sends | Idempotent queue and retries | Core app stays usable |

This table is a **design starting point**, not a one-size-fits-all prescription. Financial, healthcare, and safety-critical products often need stricter fail-closed rules.

## 10. Catalog and Search: Degrading While Staying Useful

### 10.1. Catalog Suits Controlled Caching

Fields like names, descriptions, images, and public specs change far less often than payment states.

A read path:

~~~text
GET /products/P100
       |
       v
Cache has freshness metadata?
       |
       +-- yes, fresh enough --> return cached copy
       |
       +-- no -----------------> read Product DB
                                      |
                                      +-- OK --> update cache
                                      |
                                      +-- FAIL --> check stale policy
                                                     |
                                                     +-- allowed --> return labeled stale
                                                     +-- no -------> unavailable
~~~

**Stale policies** belong at the field level, not just the document level. A cached description is fine; `isAvailable` or checkout pricing must not blindly rely on stale cache.

### 10.2. Stale-While-Revalidate

A caching pattern:

- Within **fresh TTL**, return cached data.
- Past fresh TTL yet within **stale window**, return stale copy and trigger async refresh.
- Past stale window, query source or reject per contract.

Illustrative guide:

~~~text
fresh TTL  = 60 seconds
stale TTL  = 10 minutes
~~~

Numbers merely illustrate the pattern, not universal safe defaults.

### 10.3. Data Can Be "Stale" Yet Never "Unauthorized"

If a document switched from public to private, serving stale cache after revocation leaks data. So stale caches for access-controlled content need:

- ACL checks at authority or revocation epochs;
- Clear separation of public vs. restricted content;
- Bypassing cache when permissions cannot be verified;
- High-priority invalidation on permission changes.

Never apply **fail-open** unconditionally across all catalog data.

### 10.4. When the Search Index Fails

Products can:

1. Fall back to basic category/attribute filters if the source supports them efficiently;
2. Disable vector search while keeping keyword search;
3. Serve cached results only if ACLs and freshness permit;
4. Display "Advanced search is temporarily unavailable."

Never turn expensive search queries into **full table scans on the primary NoSQL database** when the index breaks: that fallback can overload the source DB and take down checkout too.

### 10.5. Prevent Fallbacks from Causing Cascading Outages

If search dies and thousands of requests scan the primary DB, CPU/I/O spikes push critical transactions into timeouts.

Enforce bounds on:

- Fallback QPS;
- Max scan/response size;
- Timeouts;
- Per-tenant budgets;
- Cache hit ratios;
- Circuit breakers;
- Load shedding.

"Having a fallback" is not enough; load-test it and **cap its blast radius on shared dependencies**.

## 11. Shopping Cart: Allow Offline Edits Without Pretending Order Placement

A shopping cart represents **purchase intent**, not proof of reserved inventory.

### 11.1. Local Drafts

If the Cart DB cannot accept writes, the app can save:

~~~json
{
  "cartDraftId": "DRAFT-2001",
  "syncState": "LOCAL_ONLY",
  "items": [
    {"productId": "P100", "quantity": 2}
  ]
}
~~~

The UI must distinguish:

- **Saved on device**;
- **Synced to account**;
- **Stock and price verified**;
- **Order placed successfully**.

Those four states are not equivalent.

### 11.2. Sync Conflicts

Suppose a phone adds 2 units while an offline laptop deletes the item. On reconnect, which strategy applies?

- Timestamp LWW?
- Operation-based merge?
- CRDT counter?
- Prompt the user?
- Delete-wins?
- Item-level cart merge?

No default fits all apps. If a user deleted an item intending not to buy it, an additive merge can **re-add** an unwanted product.

### 11.3. Never Treat Cart Quantity as Available Stock

`cart.quantity=2` does not guarantee stock exists. Checkout must validate via an authoritative reservation/transaction per contract.

## 12. Inventory: Classic Case Requiring Fail-Closed Final Commitments

### 12.1. Invariant to Protect

For finite physical goods:

\[
available \geq 0
\]

or more completely:

\[
onHand - reserved - allocated \geq 0
\]

Some businesses allow pre-orders/backorders; in that case, the invariant must reflect that explicit policy rather than assuming every product shares one inventory model.

### 12.2. Conditional Decrement

Suppose the source stores:

~~~json
{
  "productId": "P100",
  "available": 1,
  "version": 12
}
~~~

An atomic conditional update:

~~~text
IF available >= 1:
   available := available - 1
   version := version + 1
ELSE:
   NOT_APPLIED
~~~

If the database confirms success under its authoritative consistency mechanism, the hold is recorded. If quorum/authority is unreachable, **never assume stock remains just because a stale replica shows 1**.

### 12.3. When Inventory Authority Is Unreachable

Business options:

**Temporarily reject checkout:** preserve the cart and ask the user to retry later. Best when overselling is forbidden.

**Accept "pending confirmation" requests:** only with durable queues/intents, clear UI stating no stock is held yet, and no confirmed charges.

**Allow pre-orders/backorders:** only if product policy and fulfillment explicitly support selling beyond stock.

Never create independent "temporary reservations" in two separate regions and treat them as globally binding.

### 12.4. Pre-Allocated Regional Quotas

To keep selling during cross-region disconnects, **pre-allocate independent quotas before faults happen**:

~~~text
Total P100 stock = 100

Region A granted right to sell up to 60
Region B granted right to sell up to 40
~~~

Each region deducts durably from its granted quota; total granted rights never exceed stock.

Benefit: local transactions proceed without per-order cross-region coordination.

Tradeoffs:

- If A sells all 60 while B has 20 left during a split, A cannot tap B's quota.
- Transferring quota requires an atomic, non-duplicating protocol.
- Restocks and returns must reconcile quota vs. physical stock.
- Pre-allocation works poorly for small inventories or unpredictable regional demand.

This is an example of **changing the business model to gain availability while keeping invariants**, not tricking CAP.

### 12.5. Separate Displayed Availability from Commit Availability

You can show "Likely in stock" from cached/indexed estimates, while the confirm button triggers an official reserve step. UI copy must avoid implying stock is held before authoritative confirmation.

## 13. Payments: Timeouts Do Not Mean Failed Transactions

Here a single mistake costs money and customer trust.

### 13.1. Lost-Response Scenario

~~~text
Client                  Payment Service                Provider
   |                           |                          |
   |--- Pay(requestId=R1) ---->|                          |
   |                           |--- charge(R1) ---------->|
   |                           |<-- success --------------|
   |                           X    network timeout       |
   |<-- 504 / unknown ---------|                          |
   |                                                      |
   | User clicks retry?                                   |
~~~

The provider captured funds, yet the service missed or failed to persist the reply.

If the API says "failed, pay again" using a **new request ID**, the user gets charged twice.

### 13.2. Result States to Distinguish

| Status | Meaning | Suitable UI |
|---|---|---|
| `SUCCEEDED` | Proof from provider + source state confirmed per protocol | Show paid |
| `DECLINED` | Provider confirmed rejection; no successful charge | Offer another payment method |
| `PENDING` | Sent/processing; no final verdict yet | Show verifying payment |
| `UNKNOWN` | Response lost; may have committed | Block unconditional new charges |
| `REQUIRES_ACTION` | Provider needs 3DS/auth step | Guide user to next step |

Exact names vary by system. The rule is never converting `UNKNOWN` to `FAILED` without proof.

### 13.3. Idempotency Keys

A payment intent carries a key:

~~~json
{
  "paymentIntentId": "PAY-1001",
  "orderId": "O100",
  "idempotencyKey": "PAY-O100-attempt-1",
  "amountMinor": 250000,
  "currency": "VND",
  "status": "PENDING"
}
~~~

On retry, reuse the key per provider contract to avoid duplicate charges. Reusing the same key with a different payload must reject or follow explicit policy.

**Idempotency keys protect only within the scope implemented by the provider or system.** They do not magically make your DB and payment gateway commit atomically together.

### 13.4. Degrading When the Payment Provider Fails

- Never confirm payment when status is ambiguous.
- Temporarily disable the failing method or switch providers if supported.
- Show users their pending payment and reference ID.
- Reconcile with the provider.
- Hold inventory with a reasonable deadline or release safely once payment is confirmed failed.
- Avoid unbounded queues of charge commands whose retries might duplicate.

"Order awaiting payment verification" beats an unsubstantiated "Paid" message.

## 14. Authentication, Authorization, and Fraud: Never Degrade by Dropping Checks

### 14.1. Permissions Can Change Between Reads

Suppose an admin revokes U42 while Region B holds an older cached ACL:

~~~text
Source:  U42 role=REVOKED, version=12
Cache B: U42 role=ADMIN,   version=11
~~~

If an admin API trusts the stale cache and permits actions, that creates a security breach.

### 14.2. Fail Closed on Sensitive Actions

When the latest permission state cannot be verified per policy:

- Return a temporary error or require re-authentication.
- Block administrative actions.
- Refuse private data if access cannot be proven.
- Never rely on stale caches lacking revocation guarantees.

Some offline cases may be permitted under explicit policy with short-lived scoped tokens for pre-authorized resources. **That must be a pre-approved security decision**, never an improvised fallback.

### 14.3. Separate Identity from Authorization

An identity token does not prove a user **still holds permissions** on a resource right now. Systems may need permission versions, revocation epochs, authoritative checks, or short TTLs.

### 14.4. Fraud Prevention

If the risk-scoring service goes down:

- Throttle or cap high-risk transactions;
- Require step-up verification;
- Route orders to `REVIEW_PENDING`;
- Allow low-risk orders below pre-approved thresholds if policy permits.

Never "turn off all fraud checks" to protect conversion rates without explicit risk budgets and business sign-off.

## 15. User Profiles and Read-Your-Writes

Reading back new state immediately after saving is a core UX expectation.

### 15.1. User Edits Address

~~~text
T0: PATCH /profile/address -> success
T1: GET /profile/address -> old address
~~~

If the API promises **read-your-writes**, that violates the contract.

### 15.2. Solutions

- Re-read from authority/leader after writes.
- Carry session/causal tokens across requests.
- Return the newly committed record in the write response.
- Briefly bypass cache for the just-edited key.
- Wait until read models reach minimum `sourceVersion`.
- Use OCC/ETags to prevent clobbering across concurrent edits on two devices.

### 15.3. Two-Device Cases

RYW on a phone **does not force** a laptop to see it instantly unless they share a session. If instant cross-device sync is needed, pick appropriate cross-session visibility and define latency targets.

## 16. Reporting and Analytics: Accurate Data Cutoffs Beat "Fake Realtime"

Analytics typically runs through a pipeline:

~~~text
OLTP NoSQL -> CDC/Outbox -> Stream -> Warehouse/OLAP -> Dashboard
~~~

Delays come from:

- Broker lag;
- Batch windows;
- Transformations;
- Deduplication / reconciliation;
- Dashboard caching.

### 16.1. Display Watermarks

Instead of writing only:

> "Today's revenue: 50 million."

include metadata:

~~~json
{
  "revenueMinor": 50000000,
  "currency": "VND",
  "completeThrough": "2026-11-14T08:30:00Z",
  "generatedAt": "2026-11-14T08:34:00Z",
  "isPartial": true
}
~~~

The UI can say:

> "Data updated through 08:30 UTC; some recent transactions may not be included yet."

### 16.2. Reports Are Not Payment Ledgers

Never use lagging warehouse totals to authorize refunds or confirm settlements. Use the authoritative ledger/payment state with matching guarantees.

### 16.3. When the Pipeline Stalls

Keep dashboards at their last complete snapshot:

- Display the timestamp/watermark clearly;
- Do not claim live real-time numbers;
- Disable automated actions relying on incomplete data;
- Alert when freshness breaches SLO;
- Escalate if reconciliation uncovers drift.

## 17. Separating Sources of Truth and Read Models

A NoSQL architecture can be structured as:

~~~text
                       Client / API
                            |
                    +-------+--------+
                    |                |
                    v                v
             Command path        Query path
                    |                |
                    v                v
             Source of truth      Search / Cache /
             (Orders, Ledger,     Projection /
              Inventory, ACL)     Analytics
                    |
             CDC / Outbox / Log
                    |
                    +----> Projectors
                    |
                    +----> Region replicas
~~~

Key points:

- **Command path** protects invariants during writes.
- **Query path** optimizes latency/UX and accepts scoped staleness.
- **Event path** bridges source to read models; needs versions, ordering, and retries.
- **Security path** checks permissions against sufficiently trustworthy sources.

Not every command needs one globally strong database, yet every invariant needs a well-defined authority or verification protocol.

## 18. Designing APIs That Are Transparent About Degraded States

### 18.1. Return Success Only When the Contract Actually Completes

Order confirmation example:

~~~http
POST /api/orders
Idempotency-Key: ORDER-REQ-1001
Content-Type: application/json

{
  "cartId": "C100",
  "shippingAddressId": "A42"
}
~~~

If the order commits per contract:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "orderId": "O100",
  "status": "CONFIRMED",
  "version": 4
}
~~~

If only able to queue the request for later processing:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "requestId": "ORDER-REQ-1001",
  "status": "PENDING",
  "orderId": null,
  "message": "Request received, order not yet confirmed.",
  "statusUrl": "/api/order-requests/ORDER-REQ-1001"
}
~~~

If unable to accept durably:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 30
Content-Type: application/json

{
  "code": "ORDER_ACCEPTANCE_UNAVAILABLE",
  "message": "Unable to safely accept orders right now. Please retry."
}
~~~

These are **illustrative contract samples**; HTTP status codes and schemas must stay consistent across your API. `Retry-After` should reflect sensible backoff policy rather than promising exact recovery time.

### 18.2. Intermediate States Differ from Commits

Separate:

~~~text
LOCAL_DRAFT
QUEUED
PENDING_VALIDATION
RESERVED
CONFIRMED
FAILED
CANCELLED
UNKNOWN_NEEDS_RECONCILIATION
~~~

Never collapse all of them into one `success` boolean. Intermediate states have explicit valid transitions and resolution SLAs.

### 18.3. Safe Retries

When a client resends the same `Idempotency-Key` after a timeout:

- Backend may return the previously committed result.
- Or return the ongoing `PENDING` state.
- Or run an idempotent retry per protocol.
- Never create a second order/payment for the same business intent.

Define key retention TTL, tenant/user scoping, and rejection rules if a key is reused with a mismatched payload.

## 19. Circuit Breakers: Stopping Faults Before Everything Collapses

A slow dependency ties up threads and connection pools, triggering cascading outages.

### 19.1. Three Common States

~~~text
             failures exceed threshold
       CLOSED ------------------------> OPEN
         ^                                |
         |                                | after cooldown
         |                                v
         +--------------------------- HALF_OPEN
                probe succeeds / fails
~~~

- **CLOSED:** pass requests through, monitor errors.
- **OPEN:** fail fast or fall back instead of calling the broken dependency.
- **HALF_OPEN:** allow a small number of probe requests to test recovery.

### 19.2. Circuit Breakers Do Not Decide Business Safety

A breaker around Inventory DB must never fall back to "reservation succeeded" when the DB is unreachable. Valid fallbacks are `PENDING` or `503`.

A breaker around Recommendation API can safely fall back to popular items.

**Same resilience pattern, different fallbacks dictated by invariants.**

### 19.3. Classify Errors Accurately

- Timeouts / connection failures;
- Dependency 5xx responses;
- Rate limiting;
- Conflicts / failed conditional checks;
- Business validation errors.

Never count **a legitimate business rejection of a conditional write** as an infrastructure error that trips the circuit breaker. Error classifiers must separate failure categories.

## 20. Timeouts, Retries, Backoff, Hedging, and Duplicate-Effect Risks

### 20.1. Timeouts Are Client Wait Limits

A client timeout does not prove the server did not commit:

~~~text
Client -> DB: Conditional write
DB commits successfully
Response is lost
Client sees TIMEOUT
~~~

Hence retries must rely on idempotency/operation IDs or proper reconciliation.

### 20.2. Exponential Backoff with Jitter

Illustrative policy:

\[
delay_n = \min(maxDelay,\ baseDelay \cdot 2^n) + jitter
\]

Goal: spread out retries when dependencies are overloaded. Enforce limits on:

- Max attempts;
- Total retry budget;
- Request deadline;
- Concurrent retries;
- Per-tenant / per-user QPS;
- Which error types are **retry-eligible**.

Never infinitely retry non-idempotent mutations.

### 20.3. Hedged Requests

Hedging sends a backup request if the first lags, trimming tail latency for **eligible reads**, yet:

- Increases total load;
- Backup replica may hold a different version;
- Unsafe for side-effecting writes without idempotency;
- Must respect read consistency / session tokens;
- Can worsen overload.

"Read from whichever node replies fastest" is not "read from a node fresh enough."

### 20.4. Load Shedding

When resources saturate, dropping **lower-priority** requests early keeps payments and logins safe:

~~~text
Bounded total capacity
       |
       +--> Priority 1: critical commands
       |
       +--> Priority 2: core reads
       |
       +--> Priority 3: search/recommendations
       |
       +--> Priority 4: batch/analytics
~~~

Exact priorities depend on the product. Ensure priority queues do not permanently starve lower-tier users or bypass security/fairness.

## 21. Bulkheads: Isolating Failures Across Features

**Bulkheads** partition resources so one slow dependency cannot starve other features.

Example:

~~~text
                  API Gateway
                      |
        +-------------+--------------+
        |             |              |
        v             v              v
 Checkout pool    Catalog pool    Analytics pool
    30 threads      100 threads      10 threads
        |             |              |
    Inventory      Product DB        Warehouse
~~~

Numbers are illustrative. In async systems, bulkheads are semaphores or concurrency limiters rather than thread pools.

If search slows down:

- Search pool fills up;
- Excess search requests are shed/throttled;
- Checkout pool retains capacity to serve;
- Dedicated search alert fires.

Never let a search fallback scan the source using the Inventory DB's connection pool. When sizing bulkheads, isolate:

- Threads / concurrency;
- Connection pools;
- CPU;
- Memory;
- Queues;
- I/O;
- Per-tenant rate limits;
- Downstream cost budgets.

## 22. Queues and Backpressure: Waiting Responsibly

### 22.1. Queues Smooth Load; They Do Not Create Capacity

If a system processes at most 1,000 commands/sec while 5,000 commands/sec arrive continuously, queues grow at:

\[
queueGrowthRate = arrivalRate - serviceRate
\]

under the corresponding queueing model assumptions.

Here backlog grows by roughly 4,000 commands/sec while the mismatch lasts. You cannot "just queue everything infinitely."

### 22.2. Preconditions for Returning 202 Accepted

- Intent persisted/acked at required durability;
- Idempotent operation ID;
- Safe processing consumer exists;
- SLAs, deadlines, and timeout statuses defined;
- Retry and DLQ policies in place;
- Capacity bounds and backpressure enforced;
- Cancellation policy exists;
- Users have a status lookup path;
- Fallback plan exists if the queue itself rejects writes.

### 22.3. When Backlogs Grow Too Large

Applications can:

- Tighten rate limits;
- Return 429 or 503 per policy;
- Pause batch / low-priority producers;
- Communicate realistic delays **without promising unverified ETAs**;
- Block unnecessary request generation;
- Scale workers if downstream has headroom;
- Avoid adding workers when the bottleneck is a hot partition or lock.

### 22.4. At-Least-Once Delivery and Idempotency

Standard queues may redeliver events after crashes or timeouts. "Queue received the message" does not mean side effects happen once. Use idempotency keys, versions, processed-event logs, or transactional outboxes.

## 23. Outboxes, Sagas, and Reconciliation for Multi-Step Workflows

### 23.1. Why Two Separate Writes Are Insufficient

Order placement flow:

~~~text
1. Reserve inventory
2. Create order
3. Publish event
4. Charge payment
~~~

If step 1 succeeds and step 2 fails, stock is locked with no order. If step 2 succeeds and step 3 fails to publish, read models never learn the order exists.

### 23.2. Transactional Outbox

Where the store supports appropriate transactions:

~~~text
BEGIN
  UPDATE Order state=CREATED
  INSERT Outbox event ORDER_CREATED
COMMIT
~~~

A relay reads the outbox and publishes to the broker. This closes the "DB committed yet event never recorded" window within transaction scope, though relays may publish duplicates—so consumers must be idempotent.

### 23.3. Sagas

Without cross-service transactions, a workflow uses a state machine:

~~~text
REQUESTED
    |
    v
INVENTORY_RESERVED
    |
    v
PAYMENT_PENDING
    |
    +--> PAYMENT_CONFIRMED --> ORDER_CONFIRMED
    |
    +--> PAYMENT_FAILED ---> RELEASE_INVENTORY
    |
    +--> UNKNOWN ----------> RECONCILIATION
~~~

Every transition enforces conditions/versions, operation IDs, and retry semantics. Compensation is **not an instant physical rollback**; it is a separate business action that can itself run and fail independently.

### 23.4. Under Degradation, Sagas Must Still Advance or Halt Safely

If the payment provider fails, never hold inventory forever. Define deadlines and rules:

- How long is the reservation held?
- If payment never confirms, does it release automatically?
- If the provider charged yet the client never got confirmation, when does reconciliation run?
- Can users cancel pending requests?
- How are duplicate releases or double charges prevented?

Degradation modes must include **recovery workflows**, not only initial HTTP responses.

## 24. Versioning, Fencing, and Non-Regressing State

Systems using multiple replicas/read models encounter late callbacks:

~~~text
Event v10: Order CREATED
Event v11: Order PAID
Event v12: Order CANCELLED

Consumer receives v12 before v11.
~~~

If the projector upserts unconditionally, `CANCELLED` gets overwritten by the stale `PAID` event.

### 24.1. Version Guards

Rule:

~~~text
if incoming.version <= current.version:
    ignore
else:
    apply mutation and record version atomically
~~~

Keep version/tombstone markers even after deletion so stale events never resurrect deleted records. If keys can be reused, add generations/epochs.

### 24.2. Fencing Stale Workers

When Worker A's lease expires and Worker B gets a new generation:

~~~text
A token=41
B token=42
~~~

The target resource validates tokens atomically with mutations:

~~~text
ACCEPT write token=42
REJECT write token=41
~~~

Random owner tokens are not fencing tokens because they lack monotonic ordering.

### 24.3. Do Not Confuse Entity Versions with Global Snapshots

`Order.version=12` tracks only that order's version. It does not prove Inventory, Payment, and Search sit at matching points. Global snapshots require separate protocols/checkpoints.

## 25. Multi-Region: Tailor Degradation by Partition Scope

### 25.1. Single-Region Leader / Authority

If one region acts as inventory authority:

- Normally both regions route critical writes to the authority.
- When cross-region links cut, the remote region blocks checkout.
- Catalog and read history keep serving within bounds.
- Local waitlists / durable intents can accept requests if product contracts permit without confirming holds.

Pros: straightforward invariant enforcement. Cons: cross-region latency and lost write availability when links to authority break.

### 25.2. Cross-Region Distributed Quorums

The system needs a consensus threshold to confirm mutations. During partitions:

- The side with quorum proceeds;
- The side without quorum rejects/waits on quorum operations;
- Some reads may still serve under weaker consistency if permitted;
- Failovers may spike latency.

Never advertise "quorum=3 of RF=5" as an atomic transaction guarantee across **all system items**. Scope still applies.

### 25.3. Multi-Master Eventual

Both regions accept writes concurrently and resolve conflicts later. Fits mergeable data with acceptable risk; poorly suited for uniqueness or strict quotas.

For instance, carts merge by rules, whereas unique payment IDs or usernames need an authority or uniqueness workflow.

### 25.4. Pre-Partitioned Write Rights

To keep accepting writes during network splits, pre-allocate **consumable quotas/budgets** per region. Enforcing the global sum at allocation time lets each region spend within its own quota.

Tradeoff: local availability is capped by allocated quota; regions cannot borrow from peers while disconnected.

### 25.5. Transferring Authority After Failures

Failover must never simply do:

~~~text
Primary A unreachable -> promote B immediately
~~~

if A might still be alive accepting writes. You need:

- Leader election / fencing;
- Terms / epochs;
- Quorums or membership control;
- Replication watermark checks;
- Rules rejecting stale primaries;
- Protocols for replaying or resolving uncertain writes.

Failover without fencing risks **split-brain**: two regions both acting as authority.

## 26. RPO, RTO, Consistency, and Durability Are Separate Concepts

### 26.1. Recovery Point Objective (RPO)

RPO measures acceptable data loss during a disaster, typically expressed as a time window or data lag bound.

### 26.2. Recovery Time Objective (RTO)

RTO measures the target time to restore service after an incident.

### 26.3. Do Not Conflate Them

Region A may serve strongly consistent reads on ACKed writes in A before they replicate to B. If A is permanently destroyed, failing over to B can miss recent writes per the replication/durability model.

Conversely, a system with multiple durable copies can still serve **stale reads** from a lagging replica.

| Concept | Question |
|---|---|
| Consistency | Which versions may clients see, and in what order? |
| Atomicity | Do grouped operations commit as a single unit? |
| Durability | Which faults do ACKed mutations survive? |
| Availability | Which requests keep succeeding under faults? |
| Latency | How long do operations take? |
| RPO | How much data can be lost after a disaster? |
| RTO | How long does recovery take? |

When deciding failovers, never look only at a single "database up" indicator.

## 27. Ask About Real Capabilities for Each NoSQL System

### 27.1. DynamoDB

Relevant mechanisms:

- Per-item conditional writes;
- Multi-item transaction APIs within supported scope;
- Strongly consistent reads on supported read paths;
- GSIs with asynchronous update paths;
- Global tables with replication/consistency behavior varying by config/mode.

Sensible degradation:

- When GSIs lag, never treat "not found in index" as "does not exist."
- When conditional inventory writes are unconfirmed, never report reservation success.
- When remote regions lag, route reads appropriately or show syncing status.
- Never assume all global table configurations share identical consistency semantics.

### 27.2. MongoDB

Components to separate:

- Single-document atomic updates;
- Read concern, write concern, read preference;
- Causally consistent sessions;
- Multi-document transactions;
- Replica set failovers;
- Change streams / search projections.

Sensible degradation:

- Profile forms use version/ETag guards against lost updates.
- Order-confirmation decisions never rely on potentially stale secondary reads.
- Lagging search projections do not imply source write failures.
- Never hold DB transactions open across external payment API calls.

### 27.3. Cassandra

Capabilities include:

- Read/write consistency levels per datacenter;
- Regular writes vs. LWTs for conditional writes;
- Anti-entropy repairs;
- Tombstone/TTL semantics;
- Query-driven table modeling.

Sensible degradation:

- Pick CLs for invariants and regional needs, not latency alone.
- When insufficient replicas/consensus exist for LWTs, never confirm unique claims.
- Denormalized multi-table updates need explicit workflows/reconciliation.
- Long-offline nodes need safe repair/rebuild before serving stale data.

### 27.4. Cosmos DB for NoSQL

Offers consistency models including strong, bounded staleness, session, consistent prefix, and eventual, plus transactional batches scoped to a logical partition on supported APIs.

Sensible degradation:

- Preserve session tokens when read-your-writes is required;
- Verify regional / multi-write modes;
- Never treat session consistency as global strong transactions;
- When a replica hasn't reached the session token, wait, reroute, or error per contract—never silently serve stale data while claiming RYW.

### 27.5. Firestore

Provides transactions, preconditions, and consistency under its product model; concurrency modes and SDKs affect locking/retries.

Sensible degradation:

- Never run external side effects inside transaction callbacks.
- Bound retries when transactions abort on contention.
- With offline client caches, distinguish locally persisted edits from server-confirmed state.
- For multi-document invariants, check real transaction boundaries rather than per-doc versions alone.

### 27.6. Redis

Single-key operations run atomically on the server, yet replication, failover, durability, and TTLs carry distinct guarantees.

Sensible degradation:

- Use Redis as a fallback cache for eligible data.
- Never treat Redis caches as authority for ACLs or critical balances.
- Never rely on a standalone `SET NX` lock as an exactly-once payment guarantee.
- When Redis cache fails, avoid slamming the source DB with 100% of queries.

### 27.7. Search / Vector Engines

Search indexes are read models with refresh/ingest lag. Vector similarity adds approximate retrieval, **distinct** from source-data consistency.

Sensible degradation:

- Disable semantic ranking if vector indexes fail;
- Keep keyword/basic search within capacity budgets;
- Re-verify permissions and transactional data at the source;
- Never use ANN/stale index outputs to finalize business preconditions.

Descriptions above are directional; **versions, topologies, APIs, and features evolve**, so production contracts must match the exact deployed system.

## 28. Mode Switching via Feature Flags and Policy Engines

A service might define policies:

~~~yaml
checkout:
  requiredConsistency: authoritative-reservation
  onInventoryUnavailable: reject
  onPaymentUnknown: pending-reconcile

catalog:
  allowStalePublicContent: true
  maxStaleSeconds: 600
  onSearchUnavailable: basic-filter

recommendations:
  onModelUnavailable: popular-public-items

adminActions:
  onAclAuthorityUnavailable: deny
~~~

This is **illustrative policy YAML**, not a config file parsed directly by any engine.

### 28.1. Avoid Uncontrolled Degradation Modes

When toggling modes:

- Audit who or what triggered the switch.
- Enforce flag TTLs for emergency modes.
- Prohibit bypassing permissions or financial commitments.
- Support canary / per-tenant scoping where appropriate.
- Maintain fast rollback paths.
- Link to recovery runbooks.

### 28.2. Decouple Dependency Failures from Whole-Product Modes

A Search API outage need not push the entire product into read-only mode. If inventory is healthy, checkout can keep running.

Conversely, an inventory coordinator outage halts checkout even while the rest of the website renders normally.

## 29. Monitoring: Measure What Users Actually Experience

### 29.1. Infrastructure Metrics

- Replica/region replication lag;
- Quorum timeouts;
- Leader elections / failovers;
- Transaction commits / aborts;
- Database read/write p95/p99;
- Cache hit rates;
- Queue depth and oldest message age;
- Consumer lag;
- Circuit breaker states;
- Load-shed / retry rates;
- Regional error rates.

### 29.2. Business Metrics

- Duplicate reservations or oversell counts;
- Idempotency duplicates prevented;
- Stuck `UNKNOWN` payments;
- `PENDING` orders exceeding deadlines;
- Orders out of sync with inventory;
- ACL revocation latency;
- Source–projection version gaps;
- User read-your-writes failures;
- Stale displays exceeding thresholds;
- Compensation/backfill backlogs.

**Low latency does not prove consistency.** Rare double charges are severe failures even when availability dashboards stay green.

### 29.3. Freshness Lag vs. Hard Guarantees

An eventual consistency system may report:

- p99 projection lag target under 5 seconds.
- Actual p99 fluctuating with load.
- No database-enforced hard upper bound.

That is an **operational SLO**, not a bounded-staleness guarantee.

### 29.4. Per-Feature Error Budgets

A system can tolerate far more recommendations downtime than checkout downtime. Use separate SLOs rather than letting catalog traffic mask frequent checkout rejections.

## 30. Choosing Plans by RTO, RPO, and Impact

### 30.1. Sample Decision Table

| Workflow | Impact if Wrong | Stale Reads Allowed? | When Authority Lost | Recovery Priority |
|---|---|---|---|---|
| Payment ledger | Lost/doubled money | Almost never for money decisions | Pending/reconcile; block confirmation | Very high |
| Inventory reserve | Oversell | Catalog yes, reserve no | Reject / waitlist | High |
| Access management | Data leak / privilege escalation | Strict per policy | Fail closed | Very high |
| Username creation | Duplicate identity | Never allow conflicting global claims | Pause new claims | High |
| Cart draft | Lost UX intent | Yes, with clear sync state | Local draft / queued | Medium |
| Product search | Stale/missing results | Yes, if public and bounded | Bounded fallback | Medium |
| Recommendations | Worse personalization | Yes | Disable module | Low |
| Analytics | Delayed reports | Yes, with update watermark | Show older snapshot | Depends on users |

### 30.2. Classify by Impact, Not Service Name

"User Profile Service" may hold avatars, language settings, shipping addresses, identity records, and permissions. Each field has different staleness consequences.

Classify by **data and action**, not just microservice name.

## 31. Rough Quantitative Analysis

### 31.1. Availability of a Dependency Chain

If a request requires A, B, and C to all work and faults are assumed **independent** with availabilities `a`, `b`, `c`:

\[
P(\text{chain succeeds}) \approx a \times b \times c
\]

Simple example where each mandatory dependency achieves 99.9%:

\[
0.999^3 \approx 0.997003
\]

or roughly **99.7003%**, below 99.9%.

This assumes strict independence and an idealized model; real systems have correlated failures, retries, caches, timeouts, and shared infrastructure.

### 31.2. Why Removing Non-Critical Dependencies Boosts Availability

If Recommendations sit synchronously on checkout, a recommendations outage breaks checkout. Making recommendations optional with a clean fallback removes it from the critical path.

However, **never strip Inventory or Payment Authority off the critical path** because they enforce core invariants.

### 31.3. Sequential Path Latency

Calling three dependencies sequentially yields roughly:

\[
L_{\text{total}} \approx L_A + L_B + L_C + L_{\text{application}}
\]

In reality account for latency distributions, networking, retries, and concurrency. Adding a remote quorum call can push p99 up substantially.

The answer is not always "pick weaker consistency"; consider:

- Co-locating invariants in one aggregate;
- Reducing round trips;
- Using native transactions;
- Separating read and command paths;
- Caching non-sensitive data;
- Moving secondary tasks async;
- Narrowing consensus scope.

### 31.4. Pre-Allocated Quotas

Suppose capacity is 100, with A granted 60 and B granted 40:

\[
allocated_A + allocated_B \leq totalCapacity
\]

With zero duplicate allocations and strict local spending limits, the global invariant holds during cross-region disconnects. The price is stranded quota in one region while another runs dry.

This exemplifies **changing the write-rights model** to reduce real-time coordination needs.

## 32. Degradation Runbooks: Decide Before Incidents Strike

Minimum runbook for a critical dependency:

### 32.1. Detection

- Which metrics breached thresholds?
- Single node, partition, region, or global outage?
- Which read/write paths show consistency errors?
- Have any invariant violations occurred?

### 32.2. Containment

- Throttle or shed pressure-inducing requests.
- Isolate failing regions/dependencies.
- Pin a single authority if supported by design.
- Block stale primaries from writing after leader changes.
- Separate critical traffic from batch/fallback loads.

### 32.3. Mode Switching

- Confirm which features stay up.
- Confirm which operations reject.
- Verify whether durable PENDING intake is active.
- Publish clear user messaging.
- Audit switch timestamps.

### 32.4. Incident Monitoring

- Queue depth and oldest item age;
- Count of pending orders;
- Count of unknown payments;
- Inventory vs. reservation mismatches;
- Cross-region replication lag;
- ACL revocation delay;
- Error budget burn;
- Fallback adherence to policy.

### 32.5. Recovery

- Pick the right authoritative source for reconciliation.
- Identify which mutations committed.
- Replay events respecting versions and idempotency.
- Repair replicas and read models.
- Reconcile payments, inventory, and orders.
- Ramp traffic gradually via canary.
- Disable degradation mode only once exit gates pass.
- Conduct postmortem and update runbooks.

**Restoring availability does not mean data has safely converged.** Never reopen checkout while split-brain or unreconciled ledgers persist.

## 33. Testing Degradation Scenarios

### 33.1. Cross-Region Network Partition

Simulate A and B unable to talk in a controlled environment. Verify:

- Which region retains authority to confirm inventory writes?
- What does the unauthorized region return?
- Does read-only catalog keep working?
- Can both regions confirm the same slot?
- Once healed, how does reconciliation run?

### 33.2. Lost Leader or Quorum

- Do critical commands reject when preconditions fail?
- Do SDK retries cause request storms?
- Does a stale leader keep accepting writes?
- Do fencing/epochs block split-brain?

### 33.3. Search Outage

- Does search fallback overload the primary DB?
- Does stale cache leak content outside ACLs?
- Is checkout protected from shared-pool exhaustion?
- Do recommendations degrade cleanly?

### 33.4. Payment Timeout After Commit

- Provider charges, response drops.
- Client retries with identical idempotency key.
- Zero duplicate charges occur.
- Order enters PENDING/UNKNOWN and reconciles accurately.
- Users are never blindly asked to pay twice.

### 33.5. Queue Backlog

- Producer outpaces consumer severalfold.
- Does load shedding activate?
- When full, does the queue reject instead of faking intake?
- Are DLQs, retries, and backoff working?
- Post-recovery, are duplicates handled safely?

### 33.6. Stale Replicas

- Client edits profile; read in another region hits stale replica.
- Do session tokens propagate properly?
- Does the API honor promised read-your-writes?
- Is there an authority fallback when replicas lag?

### 33.7. Recently Revoked Permissions

- Admin revokes access at source.
- Cache/search still holds old state.
- Sensitive APIs reject per policy.
- Private data is never served from stale cache.

### 33.8. Safety Bounds on Chaos Testing

Never run ad-hoc network partitions, quorum kills, or old snapshot restores in production. Use isolated test environments, synthetic data, clear blast-radius limits, rollback switches, and full observability to verify business invariants.

## 34. Common Mistakes

**"Picking AP means every request must succeed."** False. CAP availability is a formal model property, and APIs may/must return business errors when invariants fail.

**"Picking CP means shutting down the entire website on network faults."** False. You can block critical writes while keeping safe secondary reads online.

**"Without partitions there are no tradeoffs."** False. PACELC highlights ongoing latency/consistency choices.

**"Strong consistency makes all multi-table transactions ACID."** False. Check transaction scope and isolation.

**"Eventual means guaranteed sync within 1 second."** No bound exists unless explicitly guaranteed by the product.

**"Stale caches are always safe."** False for ACLs, sensitive data, checkout prices, quotas, and inventory.

**"Search index misses an item, so it doesn't exist."** False; indexes can lag.

**"Putting checkout in a queue means the order succeeded."** No. Queuing intent does not commit inventory or payment.

**"Return 202 Accepted even while the request sits only in RAM."** Bad practice if the contract promises durable acceptance.

**"Timeout means definitely not charged."** False. It may have committed with a lost reply.

**"A Redis lock guarantees exactly-once payments."** No. You need idempotency and target-resource protection.

**"Both regions confirm a username and LWW fixes it."** False if the contract requires at most one confirmed owner.

**"Reconnecting automatically makes data right."** No. You need conflict resolution, replay, repair, and reconciliation.

**"More retries improve availability."** Not always; retry storms can push the entire system into overload.

**"Falling back to full-scan search is free."** It can crash the source database.

**"A feature flag for degradation is enough; no runbook needed."** False. You need triggers, audits, TTLs, recovery gates, and drills.

**"99.9% uptime means zero invariant violations."** Uptime does not measure business correctness.

**"One consistency level works for all data."** Costs and failure impacts vary by use case.

**"Drop privacy checks to preserve conversion."** Never skip mandatory authorization when authority is down.

**"Reopen traffic as soon as health checks turn green."** Insufficient while backlogs, stale replicas, unknown payments, or split-brain remain.

## 35. Step-by-Step Design Process

### Step 1 — Pick a Concrete User Journey

Example: "Search product → add to cart → place order → pay → track order."

Never design degradation starting from a single database brand name.

### Step 2 — List States and Side Effects

- Product displayed;
- Cart intent;
- Inventory reserved;
- Order created;
- Payment requested;
- Payment confirmed;
- Shipment created;
- Notification sent.

### Step 3 — Write Down Invariants

- Never reserve beyond allowed stock.
- Never create two confirmed orders for one request ID.
- Never confirm payment without proof.
- Never ship invalid orders.
- Never return unauthorized data.

### Step 4 — Choose Authorities and Transaction Boundaries

For each invariant, ask:

- Fits inside one item/partition?
- Conditional write available?
- Appropriate multi-item transaction available?
- Across services, how do sagas/ledgers/outboxes apply?
- Multi-region: single authority or multi-writer?
- Which read models may lag?

### Step 5 — Build the Degradation Matrix

For each dependency failure:

- Fail closed or continue?
- Which caches/replicas allowed?
- Maximum staleness?
- Durable pending path available?
- UX and status codes?
- What must reconcile on recovery?

### Step 6 — Attach SLOs and Risk Budgets

- Checkout correctness;
- Payment duplicate rate;
- Search fallback p95;
- Projection lag p99;
- ACL revocation latency;
- Pending duration;
- RPO/RTO;
- Capacity and errors during degradation.

### Step 7 — Implement Guardrails

- Circuit breakers;
- Timeouts;
- Retry budgets;
- Idempotency;
- Feature flags;
- Load shedding;
- Bulkheads;
- Versioning / fencing;
- Monitoring;
- Auditing.

### Step 8 — Run Game Days

Test partitions, failovers, unknown commits, queue lags, stale caches, and recovery. Inspect both **final converged states** and responses clients observed mid-incident.

## 36. Practice Exercises

### Exercise 1 — Catalog or Payment?

Product DB slows down while cache holds descriptions and prices from 5 minutes ago.

**Question:** Should products still display? Should cached prices be used directly to charge payments?

**Hint:** Partial display is fine if policy permits staleness and access is valid; checkout pricing must be verified via a quote/authority mechanism.

### Exercise 2 — Last Unit of Inventory

Two regions disconnect, each caching `available=1` for the same SKU.

**Question:** May both regions confirm selling the last unit?

**Hint:** Not if overselling is forbidden. You need a single authority, pre-allocated quotas, or partial rejection.

### Exercise 3 — Payment Unknown

Provider charged the card yet the response dropped. The client sees a timeout and wants to click Pay again.

**Question:** Which status should the API return, and what mechanisms are required?

**Hint:** `UNKNOWN`/`PENDING`, idempotency keys, and provider reconciliation; never issue an unconditional second charge.

### Exercise 4 — Search Outage

Search index fails; backend plans to fall back to scanning all 20 million documents.

**Question:** Why is that fallback dangerous?

**Hint:** Primary DB overload, high latency, contention, and checkout disruption. Bound fallbacks or temporarily disable search.

### Exercise 5 — Read-Your-Writes

User edits address successfully, refreshes via cache, and sees the old address.

**Question:** How do you preserve UX without forcing strong consistency across every system query?

**Hint:** Bypass cache for the edited key, use session tokens, read directly from authority, or return the updated record in the write response.

### Exercise 6 — ACL Revocation

Admin revokes access; another region keeps stale ACLs for 30 seconds.

**Question:** If an API reads private data during that window, may it fail open?

**Hint:** For immediate revocation requirements, check the authority/revocation epoch or fail closed.

### Exercise 7 — Pending Queue

Order API returns `202 Accepted` while the message sits only in pod RAM. The pod crashes.

**Question:** What contract failure occurred?

**Hint:** The API confirmed intake without durable persistence; require durable queues/intents or reject.

### Exercise 8 — Quorum and Availability

RF=3, quorum=2, only one replica reachable. A critical write requires quorum.

**Question:** Should you drop to ONE to always return success?

**Hint:** Never automatically. Weigh invariants, stale/conflicting writes, durability, and contracts; reject or use a safe pending path.

### Exercise 9 — Multi-Region Quotas

Total capacity is 100; Region A holds 60 and B holds 40. A sells all 60 while B has 20 left and the network splits.

**Question:** Why must A still stop selling even though global stock remains?

**Hint:** That is the price of pre-allocated write rights; A cannot unilaterally consume B's quota without a safe handoff.

### Exercise 10 — Leader Failover

A stops heartbeating; B is elected leader. A stays alive accepting writes.

**Question:** What prevents split-brain?

**Hint:** Leader terms/epochs, fencing/quorums, and commit-point validation—not health checks alone.

### Exercise 11 — Stale Analytics

Dashboard shows data through 08:30 while labeling it "Live Revenue."

**Question:** What is wrong?

**Hint:** UX promises freshness it cannot guarantee. Add watermarks and explicit lag labels.

### Exercise 12 — Retry Storm

Backend fails for 5 seconds. Every client immediately retries 10 times, multiplying load.

**Question:** Which mitigations apply?

**Hint:** Backoff + jitter, retry budgets, circuit breakers, rate limits, load shedding, and idempotency.

### Exercise 13 — Cross-Service Atomicity

Inventory hold committed; order creation failed.

**Question:** Is an atomic conditional update on inventory enough for the entire workflow?

**Hint:** No. You need multi-item transactions within shared scope or sagas/compensation/reconciliation.

### Exercise 14 — Monotonic Reads

Client sees order status `SHIPPED`, switches regions, and sees old `PAID`.

**Question:** Which guarantee broke, and how do you mitigate it?

**Hint:** Session monotonic reads; use session tokens/version routing or route reads appropriately.

### Exercise 15 — Data Freshness

Service reports "99% of projections update within 2 seconds," while a few lag 1 minute.

**Question:** Is that a 2-second bounded-staleness guarantee?

**Hint:** No. That is a percentile SLO, with no hard bound across all queries.

### Exercise 16 — CAP and Availability Definition

A node returns HTTP 503 for lack of quorum instead of returning stale data.

**Question:** In the CAP model, what is traded off? Can you call the entire system 0% uptime?

**Hint:** Rejecting certain ops protects C; CAP availability differs from product uptime, and other features keep working.

### Exercise 17 — Circuit Breaker on Payments

Provider fails; circuit breaker opens. A developer suggests falling back by saving `paymentStatus=SUCCEEDED` and reconciling later.

**Question:** Why is that unacceptable?

**Hint:** Zero proof of capture. Use `PENDING`/`UNKNOWN` and a verification workflow.

### Exercise 18 — Permission Cache vs. Public Cache

Two caches are both 5 minutes stale: A holds public product photos, B holds admin roles.

**Question:** Should they share one stale policy?

**Hint:** No. Public data can tolerate bounded staleness; sensitive ACLs need strict guards.

### Exercise 19 — Chain Availability Calculation

A request traverses three mandatory independent dependencies, each operating with 0.999 probability at the moment.

**Question:** What is the simple chain probability?

**Hint:** \(0.999^3 \approx 0.997003\). Strict independence rarely holds in real systems.

### Exercise 20 — Recovery Process

Cross-region links are back and HTTP 200 metrics look normal, yet 1,000 `PENDING_PAYMENT` records and 10 minutes of projection lag remain.

**Question:** Should the incident be declared completely over?

**Hint:** Not yet. Reconcile payments, drain backlogs/projections, and verify invariants before confirming convergence and turning off degradation modes.

## 37. Production Readiness Checklist

- [ ] Mapped user journeys and sensitive actions.
- [ ] Documented invariants that must never break.
- [ ] Classified which data may be stale, for how long, and in what context.
- [ ] Defined authority and transaction boundaries per invariant.
- [ ] Understood CAP availability vs. uptime and CAP C vs. ACID C.
- [ ] Analyzed latency/consistency tradeoffs during unpartitioned operation.
- [ ] Separated per-key, per-partition, per-session, and per-region guarantees.
- [ ] Designed per-feature fallbacks rather than one global switch.
- [ ] Verified no fallback skips mandatory money, stock, or permission checks.
- [ ] Equipped pending paths with durable storage, operation IDs, and status APIs.
- [ ] Handled timeouts / unknown commits via idempotency and reconciliation.
- [ ] Added freshness metadata and authorization policies to stale caches.
- [ ] Bounded search fallbacks so they never take down the source DB.
- [ ] Configured circuit breakers and retries to distinguish business conflicts from infra faults.
- [ ] Implemented backpressure, bounded queues, and load shedding.
- [ ] Isolated core commands from auxiliary features via bulkheads.
- [ ] Verified multi-region authority, fencing, failover, and conflict resolution.
- [ ] Agreed on RPO/RTO, latency, and visibility contracts.
- [ ] Ensured APIs/UI never report `SUCCESS` when merely queuing requests.
- [ ] Added watermarks and versions to critical read models.
- [ ] Instrumented metrics for correctness, pending queues, freshness, and compensation.
- [ ] Documented runbooks with triggers, actions, owners, recovery gates, and audits.
- [ ] Rehearsed network partitions, unknown commits, provider outages, and regional failovers.
- [ ] Verified post-recovery reconciliation rather than relying solely on green health checks.

## 38. Summary

The CAP theorem teaches that when a distributed network partitions, a system cannot always maintain **strong CAP-model consistency** while successfully serving every request sent to surviving nodes. Real-world architectural decisions do not stop at CP or AP labels. You must also weigh **latency, durability, transaction scope, regions, read models, recoverability, and operational cost**.

The best plan depends on **the business meaning of the data**:

- For money, permissions, inventory, and uniqueness, prioritize proper authorities, conditional writes, and transactions; when confirmation preconditions are missing, **fail closed or mark pending honestly**.
- For catalogs, public content, search, and recommendations, use **bounded stale caches, simple fallbacks, or disabling auxiliary modules** to preserve useful UX.
- For multi-service workflows, enforce **idempotency, outboxes/sagas, version guards, bounded retries, and reconciliation**; a single lock or write is never enough.
- For multi-region setups, spell out who holds commit authority, which regions may lag, how split-brain is prevented, and how recovery reconciles once links heal.

**Proper graceful degradation is not hiding failures.** It is designing upfront how to keep delivering value without breaking non-negotiable truths—backed by transparent statuses, observability, and verifiable recovery paths.

**Final rule:** decide *what may be stale, what may wait, and what must reject* based on business consequences—only then pick matching consistency levels, database mechanisms, and fallbacks.
