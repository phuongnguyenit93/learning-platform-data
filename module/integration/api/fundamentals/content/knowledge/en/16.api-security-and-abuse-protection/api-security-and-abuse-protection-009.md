# Protecting Resources Against Expensive Queries and Business-Flow Abuse

## 1. A Valid Request Can Still Cause Harm

Suppose an integration API exposes two features:

- Searching orders with filtering, sorting, and pagination.
- Holding inventory briefly while a customer completes checkout.

Both of the following requests could arrive from a fully authenticated client:

~~~http
GET /v1/orders?limit=100000&sort=customerName&include=items,payments,history HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
POST /v1/inventory-holds HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "sku": "SKU-501",
  "quantity": 1,
  "requestedHoldSeconds": 3600
}
~~~

The search request can force the server to read, sort, join, and serialize massive datasets. The inventory-hold request is syntactically valid and authorized, yet if repeated continuously, it can lock up stock without real purchases, starving legitimate customers.

**Blocking SQL injection or checking access tokens does not solve either risk.** Inputs may be syntactically valid and the caller authorized to call the endpoint, yet **processing cost** or the **frequency of a business behavior** exceeds what the API was designed to support.

This lesson belongs to the chapter **"Protecting APIs Against Untrusted Input and Traffic"** in the **INTEGRATION_API_FUNDAMENTALS** module. Because an API is a **communication contract between systems**, it must specify not only request/response shapes and HTTP codes, but also **resource bounds, business-state rules, quotas, anti-duplication, recovery behavior, and security constraints**.

### After This Lesson, You Will Be Able To

1. Identify requests imposing high CPU, memory, database, bandwidth, or external-service costs.
2. Distinguish **validation**, **rate limiting**, **quotas**, **concurrency caps**, **cost limits**, and **business-flow protection**.
3. Design defenses for search, complex filters, deep pagination, GraphQL queries, exports, and batches.
4. Protect inventory holds, bookings, promotions, OTPs, invitations, and payments from automation or unintended repetition.
5. Handle concurrency, retries, idempotency, `429`, `409`, `412`, `422`, and `503` with accurate semantics.
6. Structure testing, observability, and incident response without harming legitimate users.

## 2. Two Risk Classes: Resource Consumption and Business-Flow Abuse

### 2.1. Expensive Queries

An operation can consume excessive resources by:

- Reading too many rows or fields.
- Sorting on unindexed columns.
- Paginating with very deep offsets.
- Joining many tables or calling many dependent services.
- Evaluating deeply nested filters, searches, or complex expressions.
- Executing GraphQL queries with excessive depth or node counts.
- Returning huge responses, expensive compression/decompression, or heavy serialization.
- Running large-scale export/report aggregations.
- Repeating excessive small requests that accumulate large total cost.

Consequences include **Resource Exhaustion**, elevated latency, higher infrastructure bills, timeouts, and degraded service for other users. In the OWASP API Security Top 10 (2023), this aligns closely with **API4: Unrestricted Resource Consumption**.

### 2.2. Business-Flow Abuse

An action can harm the business even when it uses minimal CPU. Examples:

- Creating repeated **inventory/ticket holds** without ever purchasing.
- Reusing promotional codes beyond policy limits.
- Triggering floods of **SMS/OTP** requests that incur direct vendor costs.
- Mass-creating invitations, trial accounts, or refund requests.
- Executing a "confirm" step without satisfying prior preconditions.
- Repeating payment/order actions after timeouts, causing duplicate side effects.
- Using multiple accounts to evade single-account limits.

This aligns closely with **API6: Unrestricted Access to Sensitive Business Flows** in the OWASP API Security Top 10 (2023). **Category names do not replace concrete domain analysis**: you must identify which economic resource or user experience is under threat.

### 2.3. Both Risk Classes Can Occur Together

| Scenario | Technical Cost | Business Consequence |
| --- | --- | --- |
| Searching millions of orders with heavy filters | High database/CPU/IO load | Other users slow down or fail to load data |
| Holding one unit every second | Each request may be cheap | Inventory locked up with zero real sales |
| Continuous OTP sends | Paid SMS vendor calls | Users harassed, fraud exposure rises |
| Spawning many large reports | CPU, storage, queue saturation | Legitimate users' jobs stuck behind backlog |
| Testing coupon codes repeatedly | Cheap per request | Promo budget drained or internal rules probed |

**Common thread:** a single valid request does not mean the **aggregate behavior** is permitted or cost-acceptable.

## 3. Building a Threat Model from Resources and Business Purpose

You cannot protect every endpoint with one blanket `100 requests/minute` threshold. First model **who calls what, where costs accrue, and what invariants must always hold**.

### 3.1. Resources Needing Protection

| Resource | Why Valuable / Bounded? | Overload Symptoms |
| --- | --- | --- |
| CPU | Parsing, compression, search, crypto, aggregation | High CPU, rising latency |
| RAM | Buffers, intermediate results, caches, jobs | Heavy GC, OOM |
| DB connections | Finite connection pools and transactions | Pool exhaustion, timeouts |
| DB IO / locks | Scans, sorts, joins, row locks | Slow queries, deadlocks, lock waits |
| Network | Large responses, fan-out, uploads | Bandwidth spikes, proxy timeouts |
| Queues / job workers | Bounded job throughput | Growing queue age and retry backlogs |
| External services | SMS, email, payment, geocoding | Monetary charges, partner quotas |
| Business resources | Inventory, booking slots, coupons, allowances | Real customers unable to transact |

Notably, **business resources cannot be measured purely in CPU**. A tiny booking/hold request can lock scarce slots.

### 3.2. Actors to Distinguish

- Unauthenticated vs. authenticated users.
- Legitimate API clients/partners by `client_id`.
- Tenants/organizations sharing infrastructure.
- Accounts exhibiting anomalous behavior.
- Internal jobs, integration services, and SDK/gateway retries.
- Multiple accounts/identities orchestrated by one automation group.

Never assume **authenticated means benign**. Legitimate accounts can be compromised, run buggy scripts, or hit APIs in unexpected ways.

### 3.3. Asking Business-Invariant Questions

For example, in an inventory-hold flow:

1. How many items may each order hold?
2. How many active holds or total units may one user/tenant hold?
3. What percentage of a scarce SKU's stock may be held at once?
4. How long do holds last, and are extensions permitted?
5. Can already-paid orders create extra holds?
6. Do cancellations, timeouts, and retries release/retain state accurately?
7. Can concurrent requests oversell available stock?

For OTPs, invariants differ: messages per interval, per-account/phone/device cost caps, and protection against unbounded re-issuance. **Every flow needs its own threat model.**

## 4. Budget Resources Instead of Counting Requests Alone

Two calls each count as **one request**, yet their costs differ dramatically:

~~~text
GET /v1/orders/ord-501
GET /v1/orders?limit=100&include=items,payments,history
~~~

The first fetches one order by ID. The second fetches a hundred orders, nested relations, and historical records.

### 4.1. Multi-Dimensional Budgets

A contract can bound:

- **Request rate:** calls per interval.
- **Request complexity:** filter clauses, depth, field weights, or element counts.
- **Concurrent operations:** active requests/jobs.
- **Data volume:** returned records, bytes, and pages.
- **Total work:** aggregate cost units per interval per client/tenant.
- **Business quotas:** OTPs, holds, promo redemptions, exports.
- **Deadlines:** maximum execution duration per operation.

No single dimension covers everything. Rate limits stop tiny-request spam yet **fail to stop one massive query**.

### 4.2. Illustrative "Cost Units" Model

Suppose an API defines an estimation model:

~~~text
cost(request) =
    1
  + 1 * pageSize
  + 5 * numberOfExpensiveIncludes
  + 2 * numberOfFilterGroups
~~~

With `pageSize=20`, one expensive relation, and two filter groups:

~~~text
cost = 1 + 20 + 5 + 4 = 30 units
~~~

This is an **illustrative internal model**, not an HTTP standard formula. Real costs must be measured and tuned against query plans, DB behavior, fan-out counts, and data shapes. Never assume an `include` field always costs exactly 5 units.

### 4.3. Controls Before, During, and After Execution

- **Pre-execution:** validate page size, depth, sort/filter allowlists, nesting limits, and quotas.
- **During execution:** enforce timeouts, result/resource caps, concurrency bounds, and query cancellation.
- **Post-execution:** record actual cost metrics, refine models, and spot outliers.
- **Downstream:** bound fan-out and maintain per-dependency budgets.

Never wait until returning the response to check resource limits—by then the damage is already done.

## 5. Bounding Inputs That Cause Query Cost Explosions

### 5.1. Pagination: `limit` and `offset`

Never accept `limit=100000` just because it parses as an integer.

~~~http
GET /v1/orders?limit=50&offset=100 HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

A contract can set:

~~~text
defaultLimit = 20
maxLimit = 100
maxOffset = 10000
~~~

These numbers are examples. The server must ensure `limit` is a positive integer, `offset` is a non-negative integer, neither overflows, and both stay within contracted bounds.

**Very deep offsets** force databases to scan and discard huge numbers of rows before returning a tiny page. For continuous traversal of large datasets, **cursor/keyset pagination** is usually preferable, while still bounding page size, timeouts, and permissions.

### 5.2. Multiple Filters, OR Clauses, and Expensive Sorts

Example:

~~~http
GET /v1/orders?sort=customerDisplayName&status=ACTIVE&include=items,history,paymentSummary HTTP/1.1
Host: api.example.com
~~~

The server should publish:

- Supported **sort keys**.
- Which filters may combine and maximum clause counts.
- Permitted `include` relations and their true costs.
- Bounds on depth, condition groups, and list sizes.
- Query combinations rejected as overly expensive.

Never build SQL by concatenating `sort`, column names, or filters from query params. Use an **allowlist of sortable fields** and parameterized queries while tuning indexes to real workloads.

### 5.3. Full-Text Search and Regular Expressions

Endpoints accepting client-supplied `regex`, wildcards, or query DSLs can explode CPU/IO. Unless genuinely required, restrict searches to **plain search strings** with predictable behavior.

When regex or complex expressions are truly supported:

- Bound pattern length and scanned data scope.
- Choose engines/configs avoiding unbounded execution.
- Enforce timeouts and complexity policies.
- Restrict operators, recursive wildcards, and nesting.
- Avoid exposing internal query-engine details in error messages.

Never equate "valid characters" with **"cheap expression."**

### 5.4. Exports, Batches, Counts, and Aggregates

Flags such as `includeAll=true`, `export=true`, `groupBy=*`, or `countExact=true` can turn a cheap query into a full-table scan.

Separate:

- **List APIs:** small pages, fast responses.
- **Export APIs:** async jobs, dedicated limits, explicit quotas/concurrency.
- **Aggregate/report APIs:** controlled dimensions and bounded ranges.
- **Batch APIs:** capped item and operation counts, explicit partial-failure rules.

Limits belong in the **API contract**, not just hidden database timeouts.

## 6. GraphQL Queries: Controlling Depth and Node Counts

GraphQL lets clients pick fields, yet also enables deep nested traversals. One syntactically valid query can fan out hugely:

~~~graphql
query {
  customers(first: 50) {
    nodes {
      id
      orders(first: 50) {
        nodes {
          id
          items(first: 50) {
            nodes {
              sku
            }
          }
        }
      }
    }
  }
}
~~~

If every level allows 50 items, theoretical traversal volume multiplies rapidly. The lines visible on screen mask total resolver, DB, and downstream work.

### 6.1. Appropriate Defenses

1. **Limit query depth**.
2. **Limit breadth/list sizes** on every list field, not only the root.
3. **Compute weighted complexity**, accounting for expensive resolvers.
4. **Limit aliases, fragment expansion**, and operation counts per policy.
5. Use batching/DataLoader or joined queries to curb **N+1 queries**.
6. Set concurrency, timeouts, and total budgets per caller/tenant.
7. Ensure field-level authorization still runs inside every resolver.

Illustrative budget declarations:

~~~text
maxDepth = 6
maxComplexityUnits = 500
maxListItemsPerField = 100
maxConcurrentRequestsPerTenant = 10
~~~

No single set of numbers fits every GraphQL API; benchmark and publish meaningful limits for clients.

### 6.2. Persisted Queries and Allowlisting

For closed integrations or known client apps, **persisted queries / allowlisted operations** shrink the arbitrary-query surface. However, an allowlisted operation **still needs variable validation**: `first=1000000` or heavy filters can still make it expensive.

### 6.3. Complexity Limits Do Not Replace Authorization

A low-cost GraphQL query still cannot read another tenant's data. Conversely, an admin query with full permissions **still needs resource limits** to protect other users.

## 7. Optimizing the Data Layer and Preventing Uncontrolled Fan-Out

Request limits help, yet cannot substitute for **efficient query design**.

### 7.1. Indexes, Projections, and Sorting

On an orders table, filtering by tenant and status:

~~~sql
SELECT id, created_at, status
FROM orders
WHERE tenant_id = :tenantId
  AND status = :status
ORDER BY created_at DESC, id DESC
LIMIT :limit;
~~~

Tenant/authorization predicates run **inside the query**, never reading the whole table into memory to filter afterward. Select only needed columns rather than `SELECT *`. Choose indexes matching real workloads without assuming one index optimizes every DBMS.

### 7.2. N+1 Queries

If an API fetches 100 orders and fires one DB query per order for line items, query count jumps from a few statements to over 100. Nested relations worsen it further.

Use **batch loading, sensible joins/projections, properly scoped caching**, and bounded `include`s. Track **queries per response** alongside p95/p99 latency to catch regressions.

### 7.3. Fan-Out to Dependent Services

One "order detail" request might call:

~~~text
Orders API
  -> Payment Service
  -> Inventory Service
  -> Shipping Service
  -> Customer Service
~~~

If each downstream service fans out further, cost grows multiplicatively. Apply:

- **Timeouts and deadlines** propagated from the root request downstream.
- **Concurrency caps** per dependency.
- **Bulkheads** so one slow dependency never exhausts the whole worker pool.
- **Circuit breakers** and intentional fallbacks where suitable.
- Caching/projections or trimmed responses when non-essential fields can be omitted.
- Preventing multi-layer retries from multiplying one caller request into many downstream calls.

### 7.4. Caching Helps Performance Yet Adds Risk

Public catalogs or stable aggregates can be cached to shed load. Private-data caches, however, must **partition by permission/tenant** and follow HTTP caching rules. Wrong cache keys leak data, and cache stampedes spike database load.

Never use caching to mask missing authorization or store raw access tokens.

## 8. Rate Limiting: Bounding Frequency, Not All Costs

**Rate limiting** bounds the count or weight of requests an actor may issue per window or sustained pace.

Example policies:

~~~text
GET /v1/orders:
  120 requests / minute / API client

POST /v1/otp/send:
  3 sends / 10 minutes / verified phone
  plus limits per account and caller source
~~~

These numbers are examples only. **OTP thresholds cannot be copied blindly across products** and must balance real users, SMS abuse risk, provider limits, and accessibility.

### 8.1. Common Counting Techniques

| Technique | Key Behavior | Watchouts |
| --- | --- | --- |
| Fixed window counter | Counts per fixed interval | Allows bursts straddling window boundaries |
| Sliding window | Smooths boundary edges | Higher storage/query overhead |
| Token bucket | Allows bounded bursts with steady refill | Requires bucket capacity, refill rate, and sync |
| Leaky bucket / queue pacing | Smooths processing rate | Adds latency; queues must still be bounded |
| Weighted cost limiter | Deducts points per request cost | Needs calibrated cost model and live measurement |

**Token bucket** example:

~~~text
capacity = 20 tokens
refillRate = 2 tokens/second

GET /orders/{id}            cost 1 token
GET /orders?limit=100        cost 8 tokens
POST /reports/export         cost 10 tokens

If bucket lacks sufficient tokens:
    reject / defer per contract
~~~

This is not a standard HTTP formula. It illustrates **charging expensive requests higher weights** rather than treating every call as one unit.

### 8.2. Which Identifier Key?

Limiting by a single dimension is rarely sufficient:

- IPs can group many users behind NAT, offices, or mobile carriers.
- API keys may be shared across many tasks.
- User IDs can be multiplied via bulk account creation.
- Tenants can share budgets across multiple users and services.
- Scarce resources can be targeted by many distinct callers.

You may therefore need **multi-layer** limits: pre-auth IP/source, API client, account, tenant, endpoint, business resource, and global system caps.

**Never treat a single signal like IP as absolute proof of identity**, lest legitimate users behind shared networks get locked out.

### 8.3. Synchronizing Limits Across Instances

Ten app instances each enforcing 100 requests/minute independently admit far above the intended policy. Distributed deployments need **shared limiters**, partitioned quotas, or explicitly bounded approximation tolerances.

Evaluate counter **atomicity**, shared-store round-trip costs, and failure policy (*fail-open* vs. *fail-closed*) per endpoint risk. Never assume one choice suits both catalog browsing and payment creation.

## 9. Quotas, Concurrency Limits, and Rate Limits Do Not Replace One Another

A user sending strictly one request per minute can still launch **60 10-minute jobs** if each call starts a background task. A 1/minute rate limit does not stop active jobs from piling up.

| Mechanism | Protects | Example |
| --- | --- | --- |
| **Rate limit** | Requests per time unit | 60 calls/minute |
| **Quota** | Total budget per period | 100 exports/day |
| **Concurrency limit** | Simultaneous active tasks | Max 2 active exports/tenant |
| **Cost budget** | Aggregate work weight | 5,000 query units/hour |
| **Data-size limit** | Payload/result bytes | Max 10 MB/upload |
| **Execution timeout** | Processing time per call | Max 3 seconds/query |
| **Business cap** | Held/active domain resources | Max 2 active holds/user |

Numbers are illustrative only. Every control needs an **enforcement point**, error code, client guidance, and clear recovery path.

### 9.1. Deadlines and Cancellation

A request cancelled by the client should not hold queries or downstream calls indefinitely when safe to abort. Propagate deadlines end-to-end, support cancellation, and clean up resources on error branches.

However, **dropping an HTTP connection does not automatically roll back committed transactions or cancel background jobs**. Business tasks require explicit state machines and completion/cancellation rules.

### 9.2. Bulkheads and Load Shedding

Near resource saturation, reject excess work early, prioritize critical operations per policy, and insulate essential subsystems.

Example isolation:

~~~text
Pool A: interactive catalog queries
Pool B: background exports/reports
Pool C: order confirmation and payment

Never let exports exhaust workers needed for checkout.
~~~

This is an architectural illustration, not a rule requiring three physical pools in every service. **Controlled load shedding beats admitting everything until cascading timeouts occur.**

## 10. When Work Is Genuinely Expensive: Asynchronous Processing

If generating a report takes minutes, never hold a synchronous HTTP request open indefinitely.

### 10.1. Issuing a Job

~~~http
POST /v1/exports HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Idempotency-Key: export-tenant-a-2026-11
Content-Type: application/json

{
  "reportType": "ORDERS_SUMMARY",
  "dateFrom": "2026-11-01",
  "dateTo": "2026-11-30"
}
~~~

When accepted for processing:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/export-jobs/job-701
Content-Type: application/json
Cache-Control: no-store

{
  "jobId": "job-701",
  "status": "QUEUED",
  "statusUrl": "/v1/export-jobs/job-701"
}
~~~

**`202 Accepted` does not guarantee the job will succeed.** Clients query status per contract.

For reports reading continuously changing data, publish the **consistency guarantee**: does the job read a **snapshot** at start time, up to a fixed watermark, or live state during execution? Snapshots increase read-session or storage overhead and therefore need time and resource bounds. Never mislead clients into thinking a report is an exact point-in-time snapshot if it can mix versions.

~~~http
GET /v1/export-jobs/job-701 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "jobId": "job-701",
  "status": "RUNNING",
  "progressPercent": 45
}
~~~

### 10.2. Protecting Workers and Queues

Background jobs still need:

- Caps on `QUEUED` and `RUNNING` jobs per user/tenant.
- Period quotas, export size caps, and job TTLs.
- Deadlines, cancellation, and intermediate-file cleanup.
- Deduplication when clients retry job creation.
- Rate limits on status polling to prevent a new overload vector.
- Tenant/creator authorization to read status or download results.
- Expiration on output artifacts and download URLs; never expose files out of scope.
- Bounded job retries and dead-letter/escalation handling on failures.

Queues merely **shift cost off the synchronous request path**; without bounded queues, the system still overloads.

### 10.3. `GET` Job Status Is Polling, Not Retrying Job Creation

While a job is `RUNNING`, clients poll status on the published schedule instead of repeatedly `POST`ing `/v1/exports`. Failed jobs should surface **business error codes** so clients know whether to fix inputs or resubmit.

## 11. Protecting Business Flows: State Transitions and Permissions

Rate limiting measures **frequency**, whereas business-flow abuse often exploits **state-transition rules**.

Example inventory-hold and checkout flow:

~~~mermaid
flowchart LR
    C["CART"] -->|"reserve, stock available"| H["HELD"]
    H -->|"confirm, payment succeeded"| P["PURCHASED"]
    H -->|"expired"| E["EXPIRED"]
    H -->|"customer cancels"| X["CANCELLED"]
    C -->|"customer cancels"| X
~~~

These states are simplified for learning. Production designs must model failed payments, pending captures, returns, and compensations.

### 11.1. Never Let Clients Dictate Lifecycle State Directly

A request like:

~~~json
{
  "orderId": "ord-501",
  "status": "PURCHASED"
}
~~~

is not proof of payment. The server must verify **current state, permissions, trusted payment confirmation, and invariants** before transitioning to `PURCHASED`.

Rather than exposing arbitrary `PATCH status`, many APIs define **explicit semantic operations**:

~~~text
POST /v1/orders/{id}/confirmations
POST /v1/inventory-holds
DELETE /v1/inventory-holds/{id}
~~~

These endpoints and states are examples. **There is no rule making `POST` automatically safer than `PATCH`**; what matters is the server verifying transitions and side effects.

### 11.2. Every Transition Needs Preconditions

For `HELD -> PURCHASED`:

- Hold has not expired.
- Order belongs to the right tenant and authorized user.
- Quantities and prices are locked per policy.
- Authoritative payment evidence exists—never trusting client-supplied `paymentSucceeded=true`.
- Transition has not already occurred.
- Inventory cannot go negative or emit duplicate side effects.

**State-machine validation must run on the server**, not merely by hiding a "Confirm" button in the UI.

### 11.3. Detecting Unexpected Behavioral Sequences

One hold request may be valid. Yet 100 holds never converting to purchases on the same SKU within minutes warrants evaluation across:

- Concurrent active holds.
- Hold-to-purchase conversion ratio.
- Cancellations and extensions.
- Frequency by account, tenant, and target resource.
- SKU scarcity.
- Deviation from measured baseline workflows.

There is **no single universal threshold** proving malicious intent. Build investigative workflows, curb false positives, and support legitimate buyers.

## 12. Concurrency and Race Conditions: Limits Must Execute Atomically

A serious bug occurs when the backend executes:

~~~text
1. SELECT available_quantity
2. If available_quantity >= requested_quantity:
3.     UPDATE available_quantity = old_value - requested_quantity
~~~

If two concurrent requests both read stock `1`, both think they reserved it. Checking in application code is simple yet **non-atomic**.

### 12.1. Conditional Update Example

Illustrative SQL pseudocode:

~~~sql
BEGIN;

UPDATE inventory
SET available_quantity = available_quantity - :quantity
WHERE tenant_id = :tenantId
  AND sku = :sku
  AND available_quantity >= :quantity;

-- Verify exactly 1 row updated;
-- otherwise: insufficient stock or item not in authorized scope.
-- Create hold with appropriate identifier/idempotency key within
-- the same transaction boundary or a proven-safe orchestration design.

COMMIT;
~~~

Use transactions, **affected-row checks**, and DBMS-appropriate isolation/concurrency controls. This is conceptual—**not a complete implementation** for multi-warehouse distributed systems.

### 12.2. Quantity Invariants Must Hold Across Retries

Key invariants:

~~~text
availableQuantity >= 0
activeHoldQuantity <= policyLimit
onePaymentIntent -> at most one accepted business effect
couponRedemptions <= couponLimit
userActiveHolds <= activeHoldCap
~~~

Preserving these under concurrency requires **data-layer constraints, transactions, unique constraints, or architectural coordination**, never separate read-then-update calls.

### 12.3. TOCTOU in Workflows

**Time-of-check to time-of-use**: the system checks a condition early and relies on it after state changed. For example, checking `stock > 0` in the cart while confirming minutes later.

Re-read or verify conditions **right at commit time**; never trust stale UI state to commit transactions.

## 13. Idempotency, Replay, and Safe Retries

Order creation, holds, voucher purchases, and payments carry side effects. If a response drops after server commit, clients may retry and duplicate the action.

### 13.1. Using Idempotency Keys Properly

~~~http
POST /v1/inventory-holds HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: hold-intent-501
Content-Type: application/json

{
  "sku": "SKU-501",
  "quantity": 1,
  "requestedHoldSeconds": 300
}
~~~

Contracts must define:

- Key scope: by tenant, principal, endpoint, and operation type.
- One key binds to **one intent and matching payload** per explicit rules.
- Key lifetime and behavior after expiration.
- Handling two concurrent requests sharing a key.
- Replaying prior results or looking up previous operations.
- Rejecting **same key with different payload**.
- Handling "accepted but still in progress" states.

**Having an `Idempotency-Key` header is useless** unless the backend enforces deduplication atomically inside transactions.

### 13.2. Never Use Idempotency to Bypass Quotas

A fresh request with a new idempotency key remains subject to **quotas and active-hold caps**. Conversely, retrying the same intent must not spawn extra holds or double-deduct allowances per contract.

Separate:

~~~text
API attempt:       a single HTTP request
Business intent:   a single hold/order intention
Business effect:   the committed state change
~~~

Count rate limits on HTTP attempts, while counting hold quotas on **business effects** and active state to avoid skew.

### 13.3. `409`/`412` and Update Preconditions

- **`409 Conflict`:** operation incompatible with current business state or conflicting intent.
- **`412 Precondition Failed`:** an HTTP precondition such as `If-Match` no longer holds.
- Both generally require **re-reading state**, not blindly retrying stale payloads.
- Never drop preconditions just to "make requests succeed," lest another party's changes get overwritten.

## 14. Abuse-Prone Flows Beyond E-Commerce

| Flow | Resource / Consequence | Primary Defenses |
| --- | --- | --- |
| **SMS / OTP** | Messaging fees, user harassment | Cooldowns, multi-dimensional quotas, purpose/state binding |
| **Email invitations** | Spam and domain reputation damage | Invite limits, inviter authorization, duplicate prevention |
| **Coupons / promotions** | Promotional budget drain | Atomic redemption locks per user/order/campaign |
| **Inventory / seat holds** | Stock/slot starvation | TTLs, active-hold caps, anti-infinite-renewal, atomic states |
| **Checkout / payment** | Double charges or double deductions | Idempotency, reconciliation, transactions/state machines |
| **Refunds / cancellations** | Financial loss, invalid transactions | Permissions, state guards, attempt limits, auditing |
| **Free trials / signups** | Free-tier resource abuse | Multi-signal anti-automation, fair quotas, verification as needed |
| **Report exports** | CPU, storage, sensitive data | Async jobs, quotas, permissions, expiry, auditing |
| **Public search** | DB/CPU load, scraping | Complexity budgets, pagination, caching, abuse monitoring |

An API often combines **rate limiting** with **business invariants**. For OTPs, beyond IP caps, enforce quotas per purpose, account, and destination phone so distributed IPs cannot flood one number—while avoiding locking out legitimate users behind shared NAT.

### 14.1. Cooldowns Differ from Quotas

- **Cooldown:** minimum wait between two actions on the same target/purpose.
- **Quota:** total actions permitted within a time window.
- **Concurrency / active cap:** simultaneous active actions permitted at once.

For example, one phone number may allow **at most one unexpired code at a time**, paired with a resend cooldown and a daily quota. Each protects a distinct dimension.

### 14.2. Never Leak Scarce Inventory Details via Overly Detailed Errors

Messages like `"This account already holds 997/1000 slots"` or `"coupon exists but belongs to customer X"` leak business intelligence. Return enough detail for clients to act without exposing out-of-scope resource data.

## 15. Defending Against Automation: Behavioral Signals and Risk-Tiered Responses

A client can pass every schema check while coordinating armies of accounts or scripts. WAFs and IP caps **cannot** catch every business-flow exploit.

### 15.1. Signals Worth Considering

- Action velocity over time and per target object.
- Number of accounts/tenants hitting the same scarce resource.
- Ratio of initiated vs. completed transactions.
- Ratio of create → cancel → recreate loops.
- Repeated attempts violating state rules or triggering identical error codes.
- Quota usage, order amounts, and abnormal success ratios.
- Divergence from measured real-user baseline patterns.

**Signals are not absolute proof.** Legitimate users can click rapidly, share corporate IPs, or exhibit sharp seasonal spikes.

### 15.2. Risk-Proportional Responses

~~~text
Normal:
    allow within budget

Near limit:
    throttle bursts / emit quota warnings

Clearly over limit:
    429 + Retry-After when appropriate

Anomalous on sensitive actions:
    require step-up verification / temporary policy restriction

High risk with strong evidence:
    time-bounded block, manual review, or incident handling
~~~

Step-up challenges, MFA, contact verification, or manual review fit sensitive chokepoints, yet **avoid treating every user as suspicious by default**. Support accessibility, appeals, and fairness across networks, IPs, and devices.

### 15.3. Privacy in Anti-Abuse Systems

Behavioral monitoring collects user/device signals. Define purpose, scope, retention, and access controls. **Anti-abuse is not a blank check to log full payloads, run invasive fingerprinting, or retain raw logs forever.**

Use aggregation, pseudonymous identifiers, and structured logging; never log bearer tokens or sensitive data merely for bot detection.

## 16. Trust Boundaries: Gateway, Application, and Database

A multi-layer defense architecture:

~~~mermaid
flowchart TD
    C["Client / partner"] --> G["API Gateway / WAF"]
    G -->|"Authn, coarse size/rate"| A["Application API"]
    A -->|"Schema + cost budget + Authz"| P["Business policy"]
    P -->|"State machine + quota + idempotency"| D["Database / transactional store"]
    P -->|"Job quota + concurrency"| Q["Worker queue"]
    P -->|"Timeouts, bulkheads"| X["External provider"]
    G --> M["Structured monitoring"]
    A --> M
    Q --> M
    D --> M
~~~

### 16.1. What the Gateway Protects

Gateways handle:

- Request size, URI, and header bounds.
- Token validation or early blocking of unauthenticated calls.
- Coarse rate limiting by API key, tenant, or IP/source.
- WAF rules against known exploit signatures.
- TLS, timeouts, and connection caps.

However, gateways generally **lack context to know** whether a voucher was already used, a hold expired, or a tenant holds too many active slots.

### 16.2. What the Application Protects

Applications must:

- Validate inputs, schemas, and filter/sort/include allowlists.
- Compute query cost ahead of execution.
- Enforce object, field, and tenant authorization.
- Enforce business quotas, state rules, and step ordering.
- Enforce concurrency caps, deadlines, and operation side effects.
- Emit consistent HTTP statuses and error codes.

### 16.3. What Databases and Downstreams Protect

DBs enforce transactions, constraints, indexes, and query timeouts. Downstreams need quotas, deadlines, cancellation, and scoped credentials. Limits living solely in single-instance memory fail across replicas and restarts.

**Defense in depth does not mean layers automatically agree:** align limit keys, policies, units, clocks, and failure modes across every component.

## 17. HTTP Status and Error Contracts for Cost and Abuse Errors

Not every blocked call should return **`429`**. Separate **input errors**, **rate limits**, and **business conflicts**.

| Scenario | Usually Appropriate Status | Client Action |
| --- | --- | --- |
| `limit=-1`, wrong field type | **`400 Bad Request`** or `422` per contract | Fix request |
| Syntactically valid query exceeding complexity policy | **`422 Unprocessable Content`** or `400` per contract | Reduce depth/filters/page size |
| Request body too large | **`413 Content Too Large`** | Shrink payload |
| URI too long | **`414 URI Too Long`** | Change transport or shorten query |
| Request rate or period budget exceeded | **`429 Too Many Requests`** | Wait per policy, slow down |
| System temporarily overloaded | **`503 Service Unavailable`** | Bounded retries when safe |
| Hold conflicts with current state | **`409 Conflict`** | Re-read state, decide next step |
| `If-Match` no longer matches | **`412 Precondition Failed`** | Refresh resource version/precondition |
| Business data invalid | **`422 Unprocessable Content`** | Fix values or flow |
| Unauthorized to access resource | **`403 Forbidden`**, or `404` per policy | Do not retry to bypass permissions |
| Export accepted for async work | **`202 Accepted`** | Poll job status, do not re-`POST` |

### 17.1. `429` and `Retry-After`

Example:

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 30
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/rate-limit",
  "title": "Rate limit exceeded",
  "status": 429,
  "code": "RATE_LIMITED",
  "detail": "Reduce request rate and retry after an appropriate wait.",
  "retryable": true
}
~~~

`Retry-After: 30` means **30 seconds**, not milliseconds. The header may also carry an **HTTP-date**. `retryable` is an illustrative extension, not a required member of RFC 9457 Problem Details.

**`Retry-After` does not allow** bypassing permissions, hard quotas, or retrying unsafe `POST`s without deduplication. Clients need deadlines, jittered backoff, duplicate prevention, and clear separation between long-term quotas and short-term rate limits.

### 17.2. Complexity Errors Should Guide Input Fixes

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/query-too-complex",
  "title": "Query exceeds complexity budget",
  "status": 422,
  "code": "QUERY_COMPLEXITY_EXCEEDED",
  "detail": "Reduce query depth, expanded fields, or page size.",
  "constraints": {
    "maxPageSize": 100,
    "maxDepth": 6
  }
}
~~~

Values are public policy examples. Never expose internal SQL details, unauthorized data, or secret abuse-detection heuristics.

### 17.3. Preventing Retry Storms

Upon `429`/`503`, clients must not retry simultaneously across multiple layers. Enforce retry caps, **overall deadlines**, jittered backoff, and—for sensitive `POST`s—idempotency or status reconciliation.

## 18. Designing OpenAPI 3.1 to Publish Limits and Errors

Abbreviated example for **listing orders** and **creating holds**:

~~~yaml
openapi: 3.1.0
info:
  title: Orders and Inventory API
  version: 1.0.0
paths:
  /v1/orders:
    get:
      summary: Query orders with cost limits
      description: >
        Default limit 20, max 100. Sorting allowed only on published
        fields. Queries and traffic are bounded per client/tenant.
      security:
        - ordersOAuth: [orders:read]
      parameters:
        - name: limit
          in: query
          required: false
          schema:
            type: integer
            minimum: 1
            maximum: 100
            default: 20
        - name: sort
          in: query
          required: false
          schema:
            type: string
            enum: [createdAt_desc, createdAt_asc]
      responses:
        "200":
          description: Page of orders within authorized scope
        "400":
          description: Malformed query syntax
        "422":
          description: Query exceeds published bounds
        "429":
          description: Rate/cost limit exceeded
  /v1/inventory-holds:
    post:
      summary: Hold inventory prior to checkout
      description: >
        Enforces active-hold caps, max duration, and idempotency;
        all inventory mutations execute atomically.
      security:
        - ordersOAuth: [inventory:hold]
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema:
            type: string
            minLength: 8
            maxLength: 128
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              additionalProperties: false
              required: [sku, quantity, requestedHoldSeconds]
              properties:
                sku:
                  type: string
                quantity:
                  type: integer
                  minimum: 1
                  maximum: 5
                requestedHoldSeconds:
                  type: integer
                  minimum: 30
                  maximum: 300
      responses:
        "201":
          description: Hold created
        "400":
          description: Malformed request syntax
        "409":
          description: State conflict or mismatched duplicate intent
        "422":
          description: Business rule validation failed
        "429":
          description: Quota or rate exceeded per contract
components:
  securitySchemes:
    ordersOAuth:
      type: oauth2
      flows:
        clientCredentials:
          tokenUrl: https://login.example.net/token
          scopes:
            orders:read: Read orders within authorized scope
            inventory:hold: Create holds per policy
~~~

This is **illustrative OpenAPI**, omitting full response schemas, Problem Details, OAuth scope models, and operational bounds. Stateful rules like **active holds per user** cannot be expressed via `maximum` alone; document them in the contract and enforce them server-side.

**OpenAPI is documentation/schema; it does not implement rate limiters, transactions, access control, or bot protection.**

## 19. Integration Scenario: Reserving Stock for a Distribution Partner

System A (partner) calls System B (inventory platform) to temporarily hold scarce items prior to checkout. Legitimate need: B gives buyers a brief window to pay. Risk: uncompleted holds lock stock away from real buyers.

### 19.1. Illustrative Protection Rules

| Condition | Policy |
| --- | --- |
| Permission | Only partners granted `inventory:hold` within valid tenant |
| Quantity per hold | Max 5 units |
| Hold duration | 30–300 seconds |
| Active holds | Max 2 active holds/user |
| Scarce SKUs | Extra caps per SKU/campaign |
| Rate | Max 10 hold-create requests/minute/client (illustrative) |
| Idempotency | Same intent + same key never creates a second hold |
| Stock contention | Atomic/transactional updates and business constraints |
| Retry after timeout | Look up intent/hold status before deciding |
| Expiration | Clean up state and restore inventory exactly once |
| Monitoring | Hold → purchase conversion, active holds, hold duration |

These numbers are **not general recommendations**; calibrate against legitimate buyer conversion, per-SKU scarcity, and peak seasons.

### 19.2. Valid Request

~~~http
POST /v1/inventory-holds HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Idempotency-Key: hold-intent-501
Content-Type: application/json

{
  "sku": "SKU-501",
  "quantity": 1,
  "requestedHoldSeconds": 300
}
~~~

Illustrative response:

~~~http
HTTP/1.1 201 Created
Location: /v1/inventory-holds/hold-801
Content-Type: application/json
Cache-Control: no-store

{
  "holdId": "hold-801",
  "status": "HELD",
  "expiresAt": "2026-11-27T10:05:00Z"
}
~~~

In this example, the expiration timestamp illustrates formatting rather than being computed from the current wall clock. Production servers must compute `expiresAt` from trusted time and policy.

### 19.3. When the User Already Holds Two Active Holds

The system can return **`409 Conflict`** for a business-state/cap conflict:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/active-hold-limit",
  "title": "Active inventory hold limit reached",
  "status": 409,
  "code": "ACTIVE_HOLD_LIMIT_REACHED",
  "detail": "Complete or cancel existing holds first."
}
~~~

If modeled as a **time-based quota**, `429` can also fit per contract; clearly distinguish **active-state limits** from **request-rate limits**. Never lump every failure under one ambiguous status.

### 19.4. When B Is Overloaded

If B lacks capacity to accept requests:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 10

{
  "type": "https://api.example.com/problems/temporarily-unavailable",
  "title": "Service temporarily unavailable",
  "status": 503,
  "code": "TEMPORARY_OVERLOAD"
}
~~~

Clients execute bounded retries only after ensuring **same-intent deduplication**. Upon `504`/read timeouts where commit status is unknown, **reconcile via idempotency key or business ID** instead of minting new intents blindly.

### 19.5. Reconciling and Releasing Holds

A hold transitions along:

~~~text
HELD -> PURCHASED
HELD -> CANCELLED
HELD -> EXPIRED
~~~

Upon expiration or cancellation, returning stock to inventory must execute **exactly once under control**. If an expiration worker retries an event, it must never double-increment inventory. Use unique event IDs, transactions, conditional state compare-and-set, or outbox/inbox patterns.

**This is why business-flow protection can never live solely in a WAF.**

## 20. Measuring to Tune Limits Without Hurting Real Users

Good protections separate **true abuse impact** from **false positives**.

### 20.1. Resource Metrics

| Metric | Meaning |
| --- | --- |
| Request latency p50/p95/p99 per endpoint | Spots expensive queries and latency tails |
| DB query duration and rows scanned/returned | Finds IO-heavy queries or missing indexes |
| Query complexity units vs. actual CPU time | Validates cost estimation models |
| Concurrent requests/jobs and queue age | Detects capacity saturation |
| Memory / CPU / connection pool usage | Pinpoints bottlenecks |
| `429`/`503` rates and `Retry-After` | Tracks throttling and overload |
| Retry attempts and downstream fan-out | Detects unintentional load amplification |

### 20.2. Business-Flow Metrics

| Metric | Meaning |
| --- | --- |
| Holds created / expired / purchased | Measures conversion and non-buying hold hoarding |
| Aggregated active holds by tenant/SKU | Flags scarce resources being locked |
| OTPs sent / verified and vendor spend | Tracks financial impact and conversion quality |
| Coupon redemption success/failure | Spots fraud or misconfigured rules |
| Idempotency replays / conflicts | Tracks retries and duplicate risks |
| Legitimate users blocked rate | Measures false positives / UX friction |
| Time to recovery and post-incident backlog | Evaluates resilience |

### 20.3. Observability Must Never Leak Secrets

Logs should record **route templates, request IDs, status, error codes, cost buckets, duration, and minimal policy decisions**. Never log raw access tokens, secrets, payment details, request bodies, or filters containing PII.

Metric labels must omit emails, phone numbers, order IDs, or arbitrary URLs to prevent data leaks and cardinality explosions. When abuse correlation needs identifiers, govern purpose, access, and retention strictly.

## 21. Test Matrix: Heavy Queries, Concurrency, and Business Behavior

| Test | Expected Outcome |
| --- | --- |
| `limit=20` within bounds | Returns page scoped by permissions |
| `limit=100000` | Rejected or clamped per contract; no unbounded scans |
| Very deep offset | Rejected or bounded by supported mechanisms |
| Unsupported sort field | Validation error; never concatenated into SQL |
| Deeply nested/over-complexity filter | Blocked before executing expensive queries |
| GraphQL query exceeding depth | Programmatic error; full traversal never executed |
| Query with nested lists and huge `first` | Node count/complexity bounded |
| GraphQL resolvers with N+1 | Query counts observed/bounded; batching optimized |
| High-rate burst of tiny queries | Rate limited by appropriate identity |
| Infrequent ultra-heavy query | Cost budget/timeout still enforces cap |
| Spawning too many concurrent exports | Concurrency/quota blocks or bounded queue applies |
| Client re-`POST`s a `RUNNING` job | Deduplicated by business intent/idempotency |
| Client cancels HTTP mid-write | Does not assume automatic rollback; reconciles cleanly |
| Two requests reserve last inventory unit | Atomic mutation prevents overselling/over-holding |
| Two requests with same idempotency key and payload | Never produces two business effects |
| Same key with different payload | Rejected per anti-duplication policy |
| Hold creation exceeding active cap | Clear business error; cannot bypass via retries |
| Hold expires and expiration event replays | Stock restored strictly once |
| Attempting `PURCHASED` without payment | Server rejects transition |
| Resending OTP too soon | Cooldown and quota enforced |
| Many accounts targeting one SKU | Resource-scoped caps and multi-signal analysis trigger |
| Distinct users behind same NAT | No blanket block solely for sharing an IP |
| Valid token for wrong tenant | Cannot read or consume another tenant's quota |
| Client receives `429` | Honors `Retry-After`/deadlines without retry storms |
| Upstream overloaded | Load shedding/circuit breakers protect pools |
| Limiter store fails | Fail-open/closed policy verified against risk |
| Lowering max page size | Backward-compatibility and error handling tested on older clients |
| Logs/traces on blocked requests | Never echo credentials or sensitive input |
| Legitimate user flagged as anomalous | False-positive mitigation and support path available |

**Never test single requests in isolation.** Many flaws surface only under **concurrent arrivals**, multi-instance execution, worker event retries, or state transitions.

## 22. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| "Valid access token means any request may run." | API permission differs from unlimited resource consumption |
| "100/minute rate limit solves all heavy queries." | One giant query can still exhaust CPU/DB budgets |
| "Syntactically valid queries carry no security risk." | Valid syntax can still exhaust resources |
| "Pagination is always cheap." | Deep offsets and unindexed sorts/filters remain slow |
| "Stopping SQL injection is enough." | Complexity, quotas, and domain rules still need limits |
| "GraphQL returns only requested fields so it's cheap." | Nested resolvers, N+1, and list multipliers can explode |
| "Async queues solve every overload." | Queues also have finite depth and worker costs |
| "Quotas and concurrency limits are identical." | One caps cumulative volume; the other caps simultaneous execution |
| "Every `4xx` should be retried." | `400`/`422` need input fixes; `409` needs state handling; `429` needs waiting |
| "A `429` lets clients retry `POST` without deduplication." | Retries must always remain side-effect safe |
| "A user creates one hold at a time, so no abuse." | Total active concurrent holds cause hoarding |
| "Gateway checks protect coupons and holds." | Requires backend business invariants and transactions |
| "Hiding Confirm in UI protects the state machine." | APIs must enforce transitions server-side |
| "Unrepeated requests need no idempotency." | Network timeouts and retries generate duplicate requests |
| "`Idempotency-Key` bypasses all quotas." | Keys deduplicate intents; they never grant extra quota |
| "Check stock then `UPDATE` is always safe." | Races occur without atomicity/transactions |
| "Per-instance limits equal cluster-wide limits." | Multi-instance setups need distributed coordination |
| "IP blocking is always fair." | NAT and shared networks produce false positives |
| "Bot detection is always right." | Behavioral signals have error rates; need monitoring and appeals |
| "Logging raw bodies helps stop abuse." | Raises privacy and credential-leak risks |
| "`503` means the write did not commit." | Outcome may be unknown; reconciliation is mandatory |

## 23. Self-Check Questions

**Q1.** A client sends strictly one request/minute, yet each carries `limit=100000`. Is rate limiting enough?

**Answer:** No. You need page-size validation, query cost budgets, timeouts, DB/CPU controls, and possibly cursors or async exports.

**Q2.** Why is repeated inventory holding an abuse vector even when each HTTP request is lightweight?

**Answer:** It locks **scarce business inventory**, blocking real buyers. Enforce active-hold caps, TTLs, state transitions, and per-SKU/user/tenant limits.

**Q3.** A GraphQL query has depth 3, yet each level returns up to 1,000 items. Is `maxDepth=5` sufficient?

**Answer:** No. Bound breadth/list sizes, total nodes/complexity, and resolver costs.

**Q4.** A client sent a `POST` to hold inventory and timed out. Should it immediately generate a new idempotency key and resend?

**Answer:** No. The hold may already have committed. Query status and reuse the **same key for the same intent** per contract to avoid duplicates.

**Q5.** Why is `Retry-After` on a `429` not blanket permission to retry every operation?

**Answer:** It only advises wait time; safe retries still depend on deadlines, quotas, idempotency, and business side effects.

**Q6.** Why cap concurrent running exports when a daily quota of 100 exports already exists?

**Answer:** All 100 long exports could launch simultaneously, overwhelming CPUs, workers, and queues. Concurrency caps protect instantaneous load, unlike daily quotas.

**Q7.** Two concurrent requests both read stock `1` and both create holds. What layer failed?

**Answer:** A race condition / TOCTOU broke a business invariant. Use conditional atomic updates, transactions, or proper coordination.

**Q8.** The API returns `422 QUERY_COMPLEXITY_EXCEEDED`. What should the client do?

**Answer:** Reduce filter complexity, page size, or `include`s—or use an approved retrieval mechanism—never infinitely retry the same heavy payload.

**Q9.** A gateway enforces request rates properly, yet OTP spam still hits multiple accounts. What is missing?

**Answer:** Multi-dimensional business-flow controls across accounts, purposes, destinations, costs, and behavioral signals; IP/key rate limits alone fall short.

**Q10.** Should anti-abuse systems store all raw phone numbers, tokens, and payloads for analysis?

**Answer:** Never by default. Apply data minimization, structured logging, privacy protections, retention limits, and strictly justified signals.

## 24. Design and Operations Checklist

- [ ] Inventoried **high-cost endpoints** and **sensitive business flows**.
- [ ] Modeled threats per resource: CPU, DB, network, queues, third-party fees, inventory/slots.
- [ ] Configured **default/max page sizes**, deep-offset caps, or cursors where appropriate.
- [ ] Applied allowlists/complexity rules to filters, sorts, `include`s, search DSLs, and batches.
- [ ] Bounded GraphQL **depth, breadth, complexity, aliases/operations** and addressed N+1 queries.
- [ ] Optimized queries with indexes, projections, batching, and scoped authorization.
- [ ] Deployed multi-layer **rate limits** by principal/client/tenant/source and target resource where needed.
- [ ] Enforced separate **period quotas**, **cost budgets**, and **concurrency limits**.
- [ ] Designed and tested distributed limits across multiple instances.
- [ ] Implemented deadlines, timeouts, cancellation, overload protection, and load shedding.
- [ ] Moved large exports/reports to async jobs with quotas, TTLs, and proper access control.
- [ ] Bounded job queues/polling with controlled retries and artifact cleanup.
- [ ] Enforced server-side **state machines and invariants** on every business flow.
- [ ] Bounded active holds, OTPs, coupons, invites, and payments per domain purpose.
- [ ] Ensured atomic transactions or reliable coordination on stock/reservation/promo mutations.
- [ ] Supported **idempotency or status lookup** on side-effecting `POST`s per contract.
- [ ] Blocked clients from jumping workflow steps via body fields/status overrides.
- [ ] Distinguished `400`/`409`/`412`/`422`/`429`/`503` with programmatic error codes.
- [ ] Documented and tested `Retry-After`, jittered backoff, retry budgets, and deadlines.
- [ ] Treated gateway/WAF as one layer alongside application, DB, and downstream protections.
- [ ] Monitored **resource cost**, behavioral abuse, false positives, and real-user impact.
- [ ] Excluded secrets/sensitive raw payloads from anti-abuse logs with controlled retention.
- [ ] Tested concurrency, races, duplicate intents, key reuse, limiter outages, and multi-tenancy.
- [ ] Assessed **API compatibility** whenever altering quotas, page sizes, job rules, or state machines.
- [ ] Prepared incident playbooks to release stuck resources and assist falsely blocked users.

## 25. Conclusion

**API protection goes far beyond blocking malformed syntax or unauthenticated callers.** A fully valid request can still drain excessive CPU, DB, bandwidth, or external-provider resources. A single valid action can become **business-flow abuse** when automated, repeated, or coordinated across accounts.

Effective defense requires **multi-dimensional limits**: schema and complexity validation; page sizes, query budgets, rate limits, quotas, and concurrency caps; deadlines, bounded queues, and load shedding; plus **state machines, business invariants, atomic transactions, and idempotency**. Gateways, applications, databases, and downstreams must enforce policies consistently while tracking live impact and false positives.

In integration contracts, clearly specify **allowed costs, limits, errors and `Retry-After`, reconciliation methods, transition rules, and recovery flows**. Doing so keeps APIs resilient against untrusted traffic while preserving reliability, performance, and fair access for legitimate users.

**Guiding References:** OWASP API Security Top 10 (2023), specifically **API4: Unrestricted Resource Consumption** and **API6: Unrestricted Access to Sensitive Business Flows**; OWASP Automated Threats to Web Applications; RFC 9110 (*HTTP Semantics*); RFC 6585 (*Additional HTTP Status Codes*, `429`); RFC 9457 (*Problem Details for HTTP APIs*); OpenAPI Specification 3.1. All URIs, thresholds, cost formulas, and policies in this lesson are instructional examples requiring calibration to real systems and risks.
