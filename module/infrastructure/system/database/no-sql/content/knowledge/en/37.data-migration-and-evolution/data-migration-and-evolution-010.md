# Running Differential Query Comparisons Between Two Models Without Side Effects

## 1. Context: Migrating Data Before You Are Allowed to Change User-Facing Results

A Java application stores orders in MongoDB. The current model embeds the list of product items directly inside the order document; the new model separates order headers and order items to serve different queries more efficiently.

~~~text
Old model:
orders
  _id = O101
  tenantId = T17
  status = CONFIRMED
  items = [{sku: P1, qty: 2}, {sku: P2, qty: 1}]

New model:
order_headers
  orderId = O101, tenantId = T17, status = CONFIRMED

order_items
  (orderId=O101, lineNo=1, sku=P1, qty=2)
  (orderId=O101, lineNo=2, sku=P2, qty=1)
~~~

The development team has backfilled historical data, enabled the change synchronization pipeline, and wants to verify that the new query returns the same business meaning. However, they cannot immediately switch production `GET /orders/O101` because a discrepancy in status, total amount, or tenant isolation could impact users.

The common solution is **shadow query / differential read**:

1. The existing GET endpoint continues querying the old model and returning results to users.
2. A separate comparison path queries the new model for the same read intent within an allowed load budget.
3. Both results are normalized under the same business contract and then compared.
4. Comparison results are recorded into safe telemetry, **without altering the user response or triggering side effects**.
5. Only after defined criteria are met is a portion of read traffic shifted to the new model.

An important requirement: **Never interpret "read-only" narrowly as merely calling HTTP GET or a database find.** If a shadow request accidentally sends an email, writes to a cache, updates `lastViewedAt`, calculates charges, emits an audit event containing sensitive data, invokes a stored function, or triggers heavy read repair, verification itself can alter the system being measured.

This lesson is part of the **Data Migration and Evolution** chapter of the **Database No SQL** module, focusing on how to safely run comparisons between two models, accurately diagnose divergence root causes, and use evidence to decide cutover.

### Learning Objectives

After this lesson, you can:

- Distinguish shadow read, traffic replay, dual read, dark launch, canary read, and dual write.
- Build a query comparison contract covering inputs, semantics, consistency, projections, sorting, pagination, and error handling.
- Design a **non-interference boundary** so shadow queries neither mutate data nor affect user responses.
- Ensure data across both models is at sufficiently comparable points before measuring divergence.
- Canonicalize document shapes, null/missing states, numeric precision, timestamps, element ordering, and duplicate rows.
- Design a Java shadow-query executor with bounded concurrency, timeouts, sampling, circuit breaking, and zero impact on the response path.
- Measure match/mismatch/inconclusive rates with proper denominators and avoid mistaking eventual lag for migration bugs.
- Use read-only identities, network policies, audits, and deliberate tests to block side effects.
- Analyze scenarios across MongoDB, DynamoDB, Cassandra, Redis, and search read models.
- Establish cutover gates, rollback plans, and runbooks when results diverge.

## 2. First, Define "Two Models"

Two models can represent:

| Scenario | Model A | Model B | What to Verify |
|---|---|---|---|
| Denormalization | Orders with embedded items | Header + items | Order and items are accurate |
| Partition-key migration | tenantId/orderId | tenantId/bucket/orderId | Lookups and range queries work |
| MongoDB → DynamoDB | Document with secondary indexes | Access patterns via PK/SK/GSI | Query contract holds |
| Cassandra table redesign | Wide partitions | Partition bucketing | Result pages have no skips/duplicates |
| Search migration | Elasticsearch index v1 | OpenSearch/index v2 | Equivalent filters, sort, aggregations |
| Cache redesign | Redis key schema v1 | Redis key schema v2 | Acceptable data and TTL semantics |
| Schema evolution | status string, cents int | status enum, Decimal128 | Mapped business values are correct |
| Materialized projection | Source collection | CDC-built read model | Projection eventually converges accurately |

### 2.1. Comparing Models Does Not Mean Comparing Raw Bytes

Document A embeds the items field; B spans two tables. Byte-level equality is impossible even when both represent the exact same order. You need a **canonical business view** so both yield equivalent values.

### 2.2. Comparison Does Not Necessarily Require Identical Latency

The old query takes 40 ms and the new one takes 55 ms while returning the exact same data: that is a semantic match. Performance is a separate dimension that must be observed independently.

### 2.3. Model B May Intentionally Change the Contract

If moving from "all items" to "active items only," a difference may be an **intentional semantic change**, not a bug. Record the contract version and comparison criteria before running.

### 2.4. Never Assume Data Is Already Synchronized

Model B might receive CDC with a 3-second lag. When A has reached version 12 while B is still on version 11, differing results do not prove the mapper is wrong. That is an inconclusive or expected-lag state depending on the test policy.

## 3. How Do Shadow Read, Dual Read, Replay, and Canary Differ?

| Approach | Where User Response Comes From | Uses B Result to Decide Response? | Main Risk |
|---|---|---|---|
| Shadow read | A (baseline) | No | Load, privacy, unintended side effects |
| Dual read with synchronous compare | A or designed logic | Potentially | Increased latency and dependency on B |
| Traffic replay | Outside live requests or offline | No | Replaying non-pure-read operations |
| Canary read | B for a percentage of users | Yes | Users may experience new bugs |
| Dark launch B | A remains authority | No | Consumes B resources and dependencies |
| Dual write | Single mutation writes A and B | N/A | Duplicate side effects, write consistency |

### 3.1. Shadow Read Should Be Off the Main Path

If B times out, the API can still return A's result within the current latency budget. B's timeout is recorded by telemetry rather than turning into a user-facing HTTP 500.

### 3.2. Dual Read Can Sit on the Critical Path

If code waits for both A and B before replying, B becomes an availability and latency dependency. That is no longer a non-intrusive shadow read.

### 3.3. Traffic Replay Must Filter by Semantics

Do not replay `POST /checkout`, `DELETE /orders`, or GET APIs with side effects merely because the HTTP verb is GET. Filter input traces down to **proven read-only query commands**.

### 3.4. Canary Is a Later Stage

Shadow results uncover bugs before canary; however, they cannot fully validate canary behavior once B becomes the response authority—especially timeout handling and user-specific caches. A real canary with rollback is still required.

## 4. The Non-Interference Goal: Shadow Does Not Alter Core Business Behavior

Let A be the primary path and B be the comparison path. For a request r, consider two runs:

- **Without shadow:** A runs alone.
- **With shadow:** A returns the response as usual, while B executes on an isolated branch.

A safety goal is that user-visible outcomes and business effects on path A **do not differ due to B**:

\[
\operatorname{UserOutcome}(A,r,\text{shadow on})
\approx
\operatorname{UserOutcome}(A,r,\text{shadow off})
\]

The approximation symbol reflects that B can introduce extra CPU/network/cache consumption or observability telemetry. We cannot claim the physical system is completely untouched; the goal is **zero business side effects and no material impact on A's SLO**.

### 4.1. Do Not Mutate Authoritative Data

Never execute INSERT/UPDATE/DELETE, stored procedures, or mutating functions as part of comparison; use only documented read operations on B.

### 4.2. Do Not Emit External Side Effects Outside the DB

Never call a Payment Provider, send emails, emit analytics events, produce queue messages, fire webhooks, emit business audit events, or trigger billing when mirroring a request.

### 4.3. Do Not Alter the Response

A shadow mismatch, exception, or timeout must never modify the response body, status code, or headers returned from A to the user. Cutover blocking decisions live in monitoring/operations, not inside the shadow response path.

### 4.4. Do Not Starve A of Resources

Apply bounded concurrency, low priority, separate connection pools, and load shedding so B never exhausts A's threads, CPU, network, or connection pools.

### 4.5. Physical Side Effects May Be Hard to Eliminate Completely

Read queries can warm caches, advance LRU counters, trigger read repair, emit metrics/tracing, or consume billed read capacity. Distinguish **business side effects that must be strictly blocked** from **operational side effects that must be measured, bounded, and intentionally accepted**.

## 5. Shadow Query Architecture Diagram

~~~mermaid
flowchart TD
    U["User GET /orders/O101"] --> API["Java API"]
    API --> A["Read A - authoritative model"]
    A --> RESP["Return response A to user"]
    API -. "sampled request metadata" .-> Q["Bounded shadow queue"]
    Q --> GUARD["Read-only policy + query compiler"]
    GUARD --> B["Read B - candidate model"]
    A -. "safe canonical view" .-> COMP["Comparator"]
    B --> COMP
    COMP --> METRIC["Metrics / safe mismatch samples"]
    B -. "timeout/error" .-> METRIC
    METRIC --> OPS["Migration dashboard and cutover gates"]
~~~

### 5.1. Response Relationship

Response A is returned independently of whether B has finished. If A fails, shadow B must not automatically "rescue the request" during the baseline phase unless the project **has a separately approved fallback requirement**.

### 5.2. Data Carried Into the Shadow Branch

Pass only the necessary query intent, validated authorization context, tenant scope, and correlation token. Do not copy raw HTTP headers (Authorization/cookies), request bodies, or session tokens into the queue.

### 5.3. How Long Should A's Result Be Retained?

For asynchronous comparison, keep a small canonical projection with a short TTL or perform join-by-correlation in a memory-bounded store. Do not ship full PII or long-lived responses into logs just for comparison.

### 5.4. Separation of Responsibilities

One worker can focus on querying B, a comparator handles canonical views, and a metrics aggregator summarizes results. Separating these prevents a failure in B from cascading directly into A.

## 6. Hidden Side Effects in Commands That Look Like Reads

| Path | Possible Side Effect | Mitigation |
|---|---|---|
| API GET /order | Updates `lastViewedAt` | Call the direct data-access read port, not the full controller handler |
| ORM/repository callback | Saves an audit access record | Disable side-effecting callbacks inside the shadow executor |
| Cache-aside | Sets Redis cache / miss marker | Bypass cache writes or use an isolated cache in shadow mode |
| Search endpoint | Emits analytics impression | Call the search read API without tracking triggers |
| DynamoDB/managed NoSQL | Consumes read capacity / billing | Rate limits, cost budgets, tags |
| Cassandra read | Read repair / compaction pressure | Monitor cluster metrics; a read-only role does not block internal maintenance |
| Redis GET | Updates LRU/LFU metadata, lazy expiry | Accept bounded operational effects; do not assume absolute zero effect |
| Data loader | Materializes missing records | Block create-on-read or seed-on-miss |
| GraphQL resolver | N+1 or downstream calls | Query plan allowlist, reject side effects |
| Signed URL / authentication | Token refresh | Never invoke identity flows from shadow context |
| Debug/audit middleware | Logs full payload/PII | Schema allowlist, safe auditing |

### 6.1. A Read-Only Role Is Necessary, Not Sufficient

A database role only blocks mutations disallowed by that role. It does not stop application code from producing to Kafka, writing to Redis via another credential, or sending an email after reading.

### 6.2. HTTP GET Does Not Prove a Pure Read

A GET endpoint might update `lastAccessAt` or emit a recommendation impression. To compare safely, invoke a query port designed to be **pure**, rather than blindly mirroring the entire HTTP request.

### 6.3. GETs Still Consume Resources and Shift Performance

Running millions of parallel comparison queries can slow B and cascade into A if infrastructure is shared. Enforce quotas, budgets, per-tenant sampling, and circuit breaking.

## 7. The "Read-Only End-to-End" Rule

A shadow path is considered compliant only after every component along the path has been verified:

~~~text
Input acquisition -> only permitted metadata
Query compilation -> allowlisted read operation
DB access -> read-only identity / endpoint
Enrichment -> pure computations, no outbound side effects
Comparison -> in-memory normalized values
Telemetry -> aggregates / redacted samples
Error handling -> log category, never mutate source
~~~

### 7.1. Dedicated Account

The shadow executor's identity must be permitted only SELECT/GET/Query/find/read on B as supported by the engine; do not grant admin, PutItem, UpdateItem, delete, index management, or elevated execution privileges.

### 7.2. Network Egress

A dedicated comparison worker can be network-restricted so it can reach only the read target and observability sink, with no route to payment gateways, SMTP, or mutation APIs.

### 7.3. Query Allowlist

Never accept a raw query string from a user and mirror it blindly. Only mirror reviewed query templates such as `getOrderById`, `listOrdersByTenant`, or `searchProductsByFilter`.

### 7.4. Kill Switch

Provide a flag to shut off shadow execution instantly without altering A's response path. Turn it off immediately if B overloads or exhibits unexpected side effects.

### 7.5. Audit and Verification

Log safe metadata about executed query classes, comparator versions, sampling policies, and query counts; avoid logging sensitive raw data verbatim.

## 8. Start From a Query Contract, Not From SQL/NoSQL Code

A business query is defined as:

~~~yaml
queryId: orders.getById.v2
input:
  tenantId: required
  orderId: required
semantics:
  includesCancelled: true
  missingOrder: NOT_FOUND
  itemsOrdering: lineNoAscending
output:
  fields:
    - orderId
    - tenantId
    - status
    - items
    - totalMinor
comparison:
  ignore:
    - internalDocumentVersion
    - migrationTrace
  numericPolicy: exactIntegerMinorUnits
  stalePolicy: requireComparableSourceVersion
~~~

This YAML describes a **project-defined contract**, not a built-in MongoDB/DynamoDB schema.

### 8.1. Inputs Must Include Security Scope

`orderId` alone is insufficient if tenants can share identical IDs. Both A and B must filter by `tenantId` and enforce authorization at the defined layer.

### 8.2. Outputs Are Business Views

A returns embedded items, while B joins header+items; the comparator only needs to compare canonical `OrderView`, not raw documents.

### 8.3. Contracts Are Versioned

If the definition of status `CANCELLED` changes, store `queryId`/`contractVersion` so metrics before and after the change are not conflated as the same check.

### 8.4. Compare Query Semantics, Not Implementation

A might use MongoDB `find`; B might issue DynamoDB `Query` and hydrate items. Equivalence under the same contract is what matters.

## 9. Which Queries Should Be Mirrored?

Prioritize:

1. **Point lookup:** read by key; easy to verify missing/wrong records.
2. **Range query:** query a tenant and time window; requires sort/pagination handling.
3. **Filter query:** by status/category; verifies selectivity and index paths.
4. **Aggregate query:** count, sum, grouped totals; requires understanding precision, time windows, and eventual updates.
5. **Search query:** tokenization, ranking, and refresh semantics; rarely bit-for-bit identical.
6. **Negative lookup:** non-existent keys; very effective at catching extra records in B or broken tenant scoping.

### 9.1. Do Not Mirror Only the Happy Path

A migration might match 99% of hot orders while failing on zero-item orders, cancelled statuses, legacy schemas, or large tenants. Sampling must cover these groups.

### 9.2. Query Shape Matters

A point GET returning 1 row and a list query returning 10,000 rows differ starkly in load, pagination, and comparison rules.

### 9.3. Never Full-Scan a Table Per Shadow Request

A shadow query must follow an intentional access pattern. If B lacks an index and falls back to a full scan, skip and report `UNCOMPARABLE_PLAN` or restrict testing to staging; do not burn production capacity for a match number.

## 10. Baseline, Candidate, and Authoritative Data Source

During the mirroring phase:

~~~text
Model A: current read authority.
Model B: candidate under validation.
Backfill/CDC: keeps B updated from A or common event source.
Comparator: judges semantic equivalence under specified consistency.
~~~

### 10.1. A Is Not Infallible Business Truth

If A originally had a bug and B intentionally fixes it, a discrepancy does not automatically mean B is wrong. Owners must classify divergences using invariants/specifications and document known differences.

### 10.2. Never Let the Comparator Fix Data

The comparator reads and reports. Automatically repairing B's data belongs to a **separate migration writer workflow** with proper authorization, auditing, and tests; never sneak repairs into the shadow branch.

### 10.3. Incomplete Data Does Not Equal a Mismatch

While backfill has not yet reached tenant T17 or while CDC lags, record `NOT_READY`/`INCONCLUSIVE` rather than blaming B for wrong data.

### 10.4. Enforce Cutover Gates Before Making B the Authority

Match rates must be paired with coverage, error/latency SLOs, consistency, security, and rollback readiness. An overall 99.9% match is insufficient if the 0.1% errors concentrate on payments or a major tenant.

## 11. Synchronizing Data Before Comparison: Backfill and CDC

Two models are commonly kept synchronized by:

~~~text
             Historical backfill
Model A ------------------------------> Model B
    |
    +---- CDC / change stream / outbox --> Model B

Live writes continue on Model A.
~~~

### 11.1. Incomplete Backfill

If B does not yet contain data for a partition, every query on that partition may return `NOT_FOUND`. Exclude those cases from the model's semantic mismatch rate and report `BACKFILL_NOT_READY` separately.

### 11.2. Gaps Between Snapshot and CDC

Backfill reading state at `t0` while CDC begins at `t0 + 5 minutes` can miss writes during that window. Capture and replay logs from the exact aligned checkpoint before declaring B populated.

### 11.3. Backfill Overwriting Newer CDC Updates

Suppose Order O101 on A advances to version 8, and CDC updates B to v8. A slow backfill worker then reads an older snapshot v6 and overwrites B back to v6, leaving B persistently diverged. Use version-aware conditional applies, idempotency, and ordering; the comparator must not self-heal this silently.

### 11.4. CDC Duplicates and Out-of-Order Delivery

At-least-once delivery, retries, and failovers can emit duplicate events. Projection B must handle `eventId`, `entityVersion`/source sequence, and prevent stale overwrites.

### 11.5. Track Readiness by Scope

~~~text
backfill_coverage_by_partition
oldest_unprocessed_cdc_age_seconds
source_checkpoint
candidate_applied_checkpoint
candidate_entity_version
~~~

A 99% overall completion rate can easily hide the exact 1% of critical enterprise partitions not yet backfilled.

## 12. Do Not Compare Two Different Points in Time as One Snapshot

A race condition:

~~~text
10:00:00.000  Query A returns Order O101 version=7.
10:00:00.050  A writer commits version=8.
10:00:00.080  CDC applies v8 to B.
10:00:00.100  Shadow query B returns version=8.
~~~

Both A and B were accurate when queried, yet the raw states differ.

### 12.1. Compare at a Single Logical Point

Ideally, both reads use the same snapshot/commit watermark (if supported by engine and architecture), or logic retrieves the matching historical version.

### 12.2. Without a Shared Snapshot

Use `entityVersion`, source offset, applied watermark, and an **eligibility rule**: report a semantic mismatch only when evidence proves both states are comparable.

### 12.3. Bounded Waiting for Convergence

For off-critical-path validation, you can delay comparison until B catches up to the observed source version—provided waiting has a strict bounded deadline and never creates unbounded load.

### 12.4. The Source Keeps Changing

Even as B catches up to v7, A may advance to v9. Observing B at v7 while A is now v9 does not mean B is buggy; the comparator needs A's reference result/version captured at the start or a supported historical snapshot read.

### 12.5. Never Assume Clocks Are Synchronized

Wall-clock times across services do not constitute a distributed consistent snapshot. Prefer source-assigned versions, sequences, or commit tokens that are sufficiently strong within scope.

## 13. Consistency Classes and Interpreting Divergence

| Scenario | A | B | Appropriate Conclusion |
|---|---|---|---|
| Same `sourceVersion` v8, different status | CONFIRMED | CANCELLED | Semantic mismatch to investigate |
| B at version v7 while A is v8 | CONFIRMED | PENDING | STALE / INCONCLUSIVE per contract |
| B has not backfilled partition | FOUND | NOT_FOUND | NOT_READY |
| B at version v8, A at version v7 due to race | PENDING | CONFIRMED | RACE / INCOMPARABLE |
| Same version, different set order | [A,B] | [B,A] | MATCH if contract specifies a set |
| Same version, page missing an item | [A,B] | [A] | MISMATCH if same page contract |
| B times out | FOUND | error | CANDIDATE_ERROR, do not call data mismatch |
| A times out, B FOUND | error | FOUND | BASELINE_ERROR, cannot compare pair normally |
| Both NOT_FOUND, same scope | NOT_FOUND | NOT_FOUND | MATCH per contract |

### 13.1. Read Concern/Consistency Configuration Must Be Recorded

MongoDB read preference/concern, DynamoDB eventually/strongly consistent reads where supported, Cassandra consistency levels, and search refresh intervals can make observed data differ. Never compare "strong A" against "eventual B" and label every difference a bug.

### 13.2. Consistency Policy Is Part of the Query Contract

For example, `listProducts` may tolerate 5s staleness while `getPaymentStatus` requires stricter consistency. Select policies based on business impact rather than one global threshold.

### 13.3. Do Not Mask Mismatches Forever

If B perpetually lags, marking everything `INCONCLUSIVE` produces an artificially clean dashboard. Track stale age and inconclusive ratios alongside freshness SLOs and separate investigation thresholds.

## 14. Response Normalization: Compare Meaning, Not Storage Layout

A canonical business projection:

~~~json
{
  "tenantId": "T17",
  "orderId": "O101",
  "status": "CONFIRMED",
  "totalMinor": 125000,
  "currency": "VND",
  "items": [
    {"lineNo": 1, "sku": "P1", "qty": 2},
    {"lineNo": 2, "sku": "P2", "qty": 1}
  ],
  "sourceVersion": 8
}
~~~

### 14.1. Exclude Storage-Only Metadata From Equality

MongoDB ObjectId, DynamoDB PK/SK prefixes, Cassandra write timestamps, Kafka offsets, `migrationBatchId`, and cache `serializerVersion` may legitimately differ.

### 14.2. Never Ignore Business Fields Improperly

Do not drop `totalMinor`, `status`, `tenantId`, or `currency` simply to boost match rates. Every ignored field needs a rationale, owner, and contract version.

### 14.3. Canonicalization Can Introduce New Bugs

If a normalizer collapses both invalid and valid values into the same null/default, the comparator will miss bugs. Represent `MISSING`, `NULL`, and `INVALID` explicitly so business information is never lost.

### 14.4. Compare a Versioned Canonical Type

Adapters for A and B each translate outputs into the same `CanonicalOrderV2`. The comparator stays decoupled from storage internals, while mappers must be unit tested with fixtures and invariants.

### 14.5. Canonical Contracts Support Field-Level Policies

~~~text
tenantId       exact
orderId        exact
status         mapped-enum-exact
totalMinor     exact integer
updatedAt      version-aware canonical instant
items          ordered by lineNo
tags           set equality
metadata       ignore if storage-only
~~~

## 15. Null, Missing, Empty, and Default Values

In NoSQL, a document can omit a field completely:

~~~json
{"orderId":"O101"}
~~~

which differs from:

~~~json
{"orderId":"O101","couponCode":null}
~~~

and differs from:

~~~json
{"orderId":"O101","couponCode":""}
~~~

### 15.1. Equivalence Must Be Explicitly Defined

If the domain treats missing and null as "no coupon," the contract can normalize both to `Optional.empty`. However, an empty string might represent invalid input rather than equivalence.

### 15.2. Never Default Missing Numerics to 0

Missing `totalMinor` may mean unmigrated data; turning missing into 0 hides severe data loss.

### 15.3. Boolean Fields

Missing `paid=false` differs from `paid=null` meaning payment outcome is unknown. Apply defaults only when the schema contract explicitly affirms them.

### 15.4. Arrays

Missing `items`, `items=null`, and `items=[]` can carry distinct meanings. If the canonical contract defines "no items" as an empty list, verify the corresponding invariants.

### 15.5. Field-Level Mismatch Classification

~~~text
FIELD_MISSING
EXTRA_FIELD
NULL_MISMATCH
DEFAULT_VALUE_MISMATCH
INVALID_ENUM
TYPE_MISMATCH
~~~

Counting by error category distinguishes mapper bugs from backfill lag.

## 16. Ordering: List, Set, or Multiset?

Two results:

~~~text
A: [P1, P2, P2]
B: [P2, P1, P2]
~~~

If the output is an **ordered list**, different ordering is a mismatch. If it is a **multiset** (duplicates allowed, order unimportant), both results are equivalent. If it is a **set**, only `{P1, P2}` matters; however, discarding duplicates can hide a uniqueness violation.

### 16.1. Do Not Arbitrarily Sort Before Comparing

Order items ordered by `lineNo` carry business ordering. Sorting by `sku` can mask a line-order bug. Choose policies matching query semantics.

### 16.2. Queries Without ORDER BY May Not Guarantee Order

MongoDB `find`, DynamoDB `Query`, Cassandra partition order, and search results follow different sorting rules. If an API requires stable ordering, the contract must specify sort keys and tie-breakers explicitly.

### 16.3. Stable Tie-Breakers

Sorting by `createdAt` can encounter multiple records sharing the same timestamp. Adding `orderId` as a tie-breaker keeps pagination consistent when permitted by the business contract.

### 16.4. Duplicates Must Be Measured

Projection B might generate duplicate rows from joins or CDC replays. If the adapter calls `toSet()` before comparing, that bug is masked. Count duplicate keys separately before set-based comparison.

### 16.5. Range Queries Require Clear Boundaries

Time range `[start, end)` or `[start, end]`? If A uses an inclusive end and B an exclusive end, boundary records will mismatch. Contracts must align boundaries.

## 17. Numeric Precision, Type Conversion, and Currency

An example:

~~~text
A.totalMinor = 125000 (int64)
B.total = Decimal128("125000") currency=VND
~~~

These are equivalent only if the contract states both are in VND units. Do not divide by 100 or convert between minor/major units using an assumption applied blindly across all currencies.

### 17.1. Avoid Comparing Money With Arbitrary Double Epsilons

For monetary amounts, use integer minor units or `BigDecimal` plus currency scale. For exchange rates, contracts must specify rounding modes and exact precision.

### 17.2. Decimal128 vs. JSON Double

A converter serializing `Decimal128` through floating point can lose precision. Compare canonical `BigDecimal` or integer minor units rather than post-double outputs.

### 17.3. Numeric Widening

`int32(5)` and `int64(5)` are numerically equal, yet narrowing from `int64` to `int32` that overflows is unacceptable.

### 17.4. NaN/Infinity

Special floating-point values may behave differently across JSON serializers and databases. If disallowed by the domain, flag `INVALID_DATA` instead of attempting equality checks.

### 17.5. Rounding Policy

An aggregate in A using `HALF_UP` vs. B using `HALF_EVEN` can differ by one unit on edge cases. Compare strictly against the defined contract rather than adding "±1 tolerance" to sweep financial discrepancies under the rug.

## 18. Timestamps, Time Zones, and TTL

### 18.1. UTC Instants

~~~text
2026-11-14T08:00:00Z
2026-11-14T15:00:00+07:00
~~~

Both strings denote the exact same instant. Canonicalization should parse to `Instant` and compare at the specified precision.

### 18.2. Precision

One DB stores milliseconds, another nanoseconds. If the contract only guarantees milliseconds, precision can be normalized; if timestamps drive unique ordering, truncation can introduce duplicate/tie collisions.

### 18.3. Who Generated the Timestamp?

Client-generated `createdAt` differs from server commit timestamps. Do not treat raw timestamps interchangeably with `sourceVersion` if clock skew exists.

### 18.4. TTL and Expiration

A holds a record with `expiresAt` 10:00:05, while B's TTL scheduler deletes it earlier or later, causing a temporary mismatch. Pick a semantic boundary: is the record active at reference time, or physically retained in storage?

### 18.5. Soft Delete

A retains `deletedAt`, whereas B omits soft-deleted records. If the query contract is "active orders only," both behaviors can be equivalent; for audit queries requiring deleted records, they differ.

### 18.6. Never Evaluate `now()` Independently in A and B

A filter for "orders in last 15 minutes" compiled at slightly different instants selects different windows. Capture a single `referenceInstant` and pass that exact value to both queries.

## 19. Pagination and Sort: Comparing One Page Is Not Enough

Model A returns page 1:

~~~text
pageSize=3
sort=(createdAt desc, orderId desc)
A page 1: O9, O8, O7
~~~

B returns:

~~~text
B page 1: O9, O8, O6
~~~

Equal item counts settle nothing; you must determine whether B dropped O7, surfaced O6 early due to sort keys/tie-breakers/consistency, or observed a new write between the two reads.

### 19.1. Cursors Are Not Offsets

A uses `offset=20`, while B uses a PK-based cursor. Compare the same semantic window/range; do not pass A's opaque cursor token to B expecting it to work.

### 19.2. Stable Sort and Tie-Breakers

Without a total ordering, two valid queries can return the same records in different positions. Enforce deterministic sort keys before declaring a mismatch.

### 19.3. Tokens Carry Snapshot State

Some pagination tokens encode partition/index checkpoints or snapshot sessions. Never synthesize tokens from client timestamps.

### 19.4. Compare Complete Bounded Results

For list APIs, compare page 1, page 2, and check no-duplicate/no-skip within a capped window. For deep pagination across large sets, run controlled offline partition/scan validation rather than shadowing every request.

### 19.5. An Empty Page May Not Mean End of Data

In some query/scan APIs, a page of filtered results can be empty while still returning a continuation token. An adapter B that treats an empty page as end-of-stream will silently drop items.

### 19.6. Pagination Under Concurrent Writes

If records are inserted or deleted while two engines paginate, offset pagination easily drifts. Mark `INCONCLUSIVE` when snapshot-consistent reads are unavailable, or run offline dataset snapshot comparisons.

## 20. Aggregates: Count, Sum, Distinct, and Windows

A query:

~~~text
COUNT orders WHERE tenantId=T17 AND status=CONFIRMED
SUM totalMinor WHERE createdAt in [t0,t1)
~~~

In practice this may use MongoDB aggregation, DynamoDB app-side aggregation, a Cassandra precomputed table, or search aggregations. Semantics must align.

### 20.1. Source Count vs. Materialized Count

B may be an eventually updated counter projection; temporary divergence from A is expected lag while versions lag behind, not an immediate bug. Persistent divergence at the same watermark requires investigation.

### 20.2. DISTINCT Semantics

Null/missing handling, casing, Unicode normalization, and field types change distinct counts. A search index analyzer might lowercase text differently than the source store.

### 20.3. Numerical Aggregation

Verify matching units, filtering, and rounding. Use `BigDecimal` or wide integer accumulation for money; avoid silent `int32` overflow.

### 20.4. Event Windows

Specify event time vs. processing time, timezone, and late-arriving data policies. A `COUNT` at `t1` cannot be compared with B's aggregate at watermark `t0`.

### 20.5. Approximate Aggregation

If B uses HyperLogLog or approximate distinct counts, exact equality cannot be required. Contracts need statistically justified error bounds, tests on deterministic reference datasets, and guards against systematic bias.

## 21. Designing a Rich Comparison Outcome Taxonomy

Instead of a plain boolean `equal`, use a taxonomy:

~~~text
MATCH
SEMANTIC_MISMATCH
SOURCE_STALE
CANDIDATE_STALE
NOT_BACKFILLED
UNCOMPARABLE_VERSION
INCOMPARABLE_QUERY_CONTRACT
BASELINE_ERROR
CANDIDATE_ERROR
COMPARISON_TIMEOUT
SKIPPED_BY_POLICY
RESOURCE_BUDGET_EXCEEDED
~~~

### 21.1. MATCH Requires Every Qualification

Record `MATCH` only when both reads succeed, consistency eligibility is satisfied, contracts match, and canonical views are genuinely equivalent.

### 21.2. Never Roll INCONCLUSIVE Into MATCH

If B times out and the comparator returns true "so we don't impact users," dashboards will show an illusory 100% match rate.

### 21.3. Candidate Error Differs From Data Mismatch

If B's query times out, that reflects new-model reliability/readiness. There is no data to compare semantically, yet it remains a critical cutover blocker.

### 21.4. Not All Outcomes Are Terminal

Comparisons can be retried at a later checkpoint once B converges. Record attempts and versions so you can tell whether an initial mismatch self-resolved or was deliberately repaired.

### 21.5. Track Severity

A tenant isolation breach or wrong monetary total must carry higher severity than non-functional metadata differences. Never rely on a flat overall error rate as the sole cutover rule.

## 22. Match Rates Must Publish Their Denominator

A workload:

~~~text
10,000 shadow candidates sampled
  8,000 eligible comparable pairs
  7,992 semantic matches
      8 semantic mismatches
  1,200 candidate stale
    500 not backfilled
    300 candidate query errors
~~~

### 22.1. Eligible Match Rate

\[
\mathrm{EligibleMatchRate}=\frac{7992}{8000}=99.9\%.
\]

This measures semantic quality **within the comparable subset**, not the percentage of all requests safe to route to B.

### 22.2. Coverage

\[
\mathrm{ComparableCoverage}=\frac{8000}{10000}=80\%.
\]

The remaining 20% ineligible still requires attention; you cannot call the migration "99.9% complete."

### 22.3. Mismatch Rate

\[
\mathrm{EligibleMismatchRate}=\frac{8}{8000}=0.1\%.
\]

### 22.4. Unready and Error Ratios

\[
\mathrm{CandidateErrorRate}=\frac{300}{10000}=3\%.
\]

Always report denominators, distinguishing sampled requests, eligible pairs, and total live requests. With 1% traffic sampling, these 10,000 samples may represent a subset requiring weighted analysis.

### 22.5. Confidence Is More Than a Point Estimate

A 100% rate over 100 requests does not guarantee 100% across the entire dataset—especially rare unsampled cohorts. Report sample sizes, strata, and confidence intervals/upper bounds aligned with risk targets.

## 23. Sampling: Avoiding Load Amplification and Bias

A shadow service does not need to inspect every request from day one.

### 23.1. Deterministic Sampling by Logical Key

For example, take a stable hash of `tenantId + orderId` and sample 1% of keys. This lets you re-inspect the same keys across runs with less sensitivity to process restarts.

### 23.2. Key-Based vs. Request-Based Sampling

If a hot key receives 10,000 GETs, request-level sampling concentrates on hot keys. Sampling by unique keys yields broader key coverage, though it does not mirror live request frequency distribution. Both measurement schemes may be needed.

### 23.3. Stratified Sampling

Ensure adequate sampling across:

~~~text
tenant tier
record age
record size bucket
status
query shape
country/region (when policy permits)
backfill partition
~~~

Do not attach raw tenant or customer IDs as metric tags. Use controlled-cardinality buckets/cohorts compliant with privacy rules.

### 23.4. Oversampling Edge Cases

Records with missing fields, zero items, deep nested arrays, legacy enums, or near-expiry TTLs appear infrequently yet readily expose migration bugs.

### 23.5. Load-Adaptive Sampling Rates

Ramp gradually 0.1% → 1% → 5% after verifying resource budgets. When B's p99 or throttling rises, automatically scale down or disable shadow; never degrade A just to hit a "5% sample target."

### 23.6. Weighted Reporting

If error-prone cohorts or large tenants are oversampled, raw sample match rates no longer reflect real traffic. Report per-stratum metrics alongside weighted aggregates using known weights rather than mixing them unlabeled.

## 24. Resources: Bounding Time, Concurrency, Memory, and Cost

Shadow requests consume:

~~~text
CPU to normalize A and B
memory to hold bounded result
connection(s) to B
network bandwidth
read capacity / IOPS
telemetry storage
~~~

### 24.1. Bounded Queue

Never make request A wait when the shadow queue is full. Record `SKIPPED_RESOURCE_BUDGET` and return A's response normally.

### 24.2. Bounded Concurrency

Cap in-flight B queries per service, node, and tenant. Otherwise, 5% shadow traffic on a 100,000 QPS system still adds 5,000 extra QPS.

### 24.3. Per-Shadow Deadline

Set a timeout tighter than the worker pool's capacity; a hanging B query must never retain memory or correlation state indefinitely. Client-side cancellation does not always abort server execution immediately; set driver/server query timeouts and monitor real in-flight work.

### 24.4. Result-Size Cap

If a query returns hundreds of megabytes, never retain both complete bodies in the Java heap. Use pagination or canonical row hashing offline, or cap comparison scope.

### 24.5. Cost Budget

DynamoDB RCUs, search query units, Cosmos RUs, MongoDB cluster CPU, Cassandra read repair, and Redis cache misses all carry real cost. Track shadow cost explicitly.

### 24.6. Low Priority and Kill Switch

Where supported, separate pools, nodes, priorities, or queues for B to prevent SLO regressions on production path A.

## 25. Safety Preconditions Before Starting Production Shadow Reads

Before increasing production sampling:

1. The code path provably never invokes mutation handlers.
2. Shadow identity holds zero DB write privileges.
3. Network policy blocks unnecessary side-effecting services.
4. No raw queries, payloads, or PII are logged.
5. Bounded concurrency, queues, timeouts, and result-size caps are active.
6. A hard kill switch and feature-flag rollback are wired up.
7. Telemetry tracks candidate errors, resource consumption, skips, and mismatches.
8. Backfill readiness and CDC watermarks can identify eligible cohorts.
9. Accountable owners are assigned to triage discrepancies.
10. Fault injection has been validated in authorized non-production environments.

### 25.1. Do Not Enable on All Endpoints Blindly

Enable only reviewed query templates; endpoints carrying business side effects must be rejected by the compiler/policy.

### 25.2. Query Plan Review

Query B could devolve into an unindexed table scan. Review `explain`/traces/costs per engine before mirroring at meaningful QPS.

### 25.3. Start With Stable Snapshots

Staging or offline snapshot comparisons expose mapper bugs more cleanly than rapidly changing live A/B pairs; follow with live shadow traffic to uncover production edge cases.

## 26. A Dual-Track Verification Program

### 26.1. Offline Exhaustive/Batch Validation

Read data by selected partition/bucket at a consistent snapshot/checkpoint to check counts, hashes, and business invariants. This covers cold data and rare records without slowing user queries.

### 26.2. Online Sampled Shadow Validation

Mirror real live query intents to catch gaps in access patterns, sort/pagination, caching/consistency, and tenant-specific behaviors.

### 26.3. Why Are Both Needed?

An offline full scan can verify every record count yet miss broken API list sorting. Online shadow traffic can validate hot-key queries while missing 50% of cold historical records.

### 26.4. Never Extrapolate One Track Into the Other

An offline checksum match does not prove B's p99 meets SLOs; a 99.99% online eligible match does not prove retained or legacy records all migrated cleanly.

## 27. Java: Representing an Immutable Query Intent

Instead of cloning an HTTP request or re-invoking a controller, encapsulate **read intent** in a small data type:

~~~java
import java.time.Instant;

public record GetOrderIntent(
        String tenantId,
        String orderId,
        Instant referenceTime,
        String queryContractVersion
) {
    public GetOrderIntent {
        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("tenantId is required");
        }
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("orderId is required");
        }
        if (referenceTime == null) {
            throw new IllegalArgumentException("referenceTime is required");
        }
    }
}
~~~

### 27.1. Never Embed Credentials in Intents

Keep `Authorization` headers, session cookies, AWS tokens, raw access keys, and full JSON payloads out of the record; the shadow executor must carry its own isolated read-only workload identity.

### 27.2. Query Contract Version

Any change to status mapping or null semantics requires bumping the version; otherwise before/after `MATCH` metrics cannot be compared meaningfully.

### 27.3. Reference Time for Filters

Capture a single `Instant` from the primary path for age/TTL predicates and reuse it on B. However, an `Instant` alone does not replace a source-assigned commit version for verifying consistency.

### 27.4. Tenant Scope

B's query compiler must always enforce `tenantId` and authorization scope equivalent to A. API-layer validation alone is insufficient if adapter B has a bug dropping the tenant filter.

## 28. Java: Canonical View and Business Semantics

~~~java
import java.util.List;

public record CanonicalOrderItem(
        int lineNo,
        String sku,
        long quantity
) {}

public record CanonicalOrder(
        String tenantId,
        String orderId,
        String status,
        long totalMinor,
        String currency,
        long sourceVersion,
        List<CanonicalOrderItem> items
) {
    public CanonicalOrder {
        items = List.copyOf(items);
    }
}

public interface OrderQueryReader {
    CanonicalOrder get(GetOrderIntent intent);
}
~~~

### 28.1. CanonicalOrder Is the Comparison Model

This does not need to match the public API DTO. It may differ in metadata or `sourceVersion`, while compared semantic fields must faithfully reflect the contract.

### 28.2. Engine-Specific Adapters

`MongoOldOrderReader` reads the embedded document and converts it; `DynamoNewOrderReader` executes `GetItem`/`Query` and hydrates items; both return `CanonicalOrder`.

### 28.3. Handle NOT_FOUND Explicitly

If a reader returns `null` for `NOT_FOUND`, the comparator must separate:

~~~text
A=null, B=null: MATCH_NOT_FOUND, if same scope/version.
A=object, B=null: MISSING_IN_B (once eligible).
A=null, B=object: EXTRA_IN_B (once eligible).
~~~

Do not skip comparison simply because one or both sides lack an object to compare.

### 28.4. Never Retain Raw Objects With Mutable Lists

A reference view held for asynchronous comparison must be immutable or defensively copied. If a controller mutates A's list after scheduling, the comparator could observe a different state than the user saw.

## 29. Java: Comparator Checking Version Before Values

Minimal illustration, applicable only when both A and B expose a meaningful shared entity `sourceVersion`:

~~~java
import java.util.Objects;

public enum ComparisonOutcome {
    MATCH,
    SEMANTIC_MISMATCH,
    INCOMPARABLE_VERSION
}

public final class OrderComparator {
    public ComparisonOutcome compare(
            CanonicalOrder a,
            CanonicalOrder b
    ) {
        if (a == null || b == null) {
            return a == b
                    ? ComparisonOutcome.MATCH
                    : ComparisonOutcome.SEMANTIC_MISMATCH;
        }

        if (a.sourceVersion() != b.sourceVersion()) {
            return ComparisonOutcome.INCOMPARABLE_VERSION;
        }

        boolean equal = Objects.equals(a.tenantId(), b.tenantId())
                && Objects.equals(a.orderId(), b.orderId())
                && Objects.equals(a.status(), b.status())
                && a.totalMinor() == b.totalMinor()
                && Objects.equals(a.currency(), b.currency())
                && Objects.equals(a.items(), b.items());

        return equal
                ? ComparisonOutcome.MATCH
                : ComparisonOutcome.SEMANTIC_MISMATCH;
    }
}
~~~

### 29.1. Crucial Limitation of This Example

When one side is `NOT_FOUND`, this simple snippet cannot prove **a common comparison point**, so a production comparator must verify readiness/watermarks and visibility before comparing. Missing in B could simply mean backfill is incomplete.

### 29.2. Not All Versions Compare Numerically

In some engines, version tokens are partition-scoped, opaque strings, or vector clocks. In those cases, apply a specialized policy instead of a simple `long` equality check.

### 29.3. Equal Header Versions Do Not Always Imply a Consistent Composite Snapshot

If B hydrates headers and items from non-atomic writes across two tables, `header.sourceVersion = v8` does not prove items are also at v8. Use a projection checkpoint or consistency mechanism ensuring a synchronized canonical view.

### 29.4. The Comparator Never Writes to the Database

`compare` is a pure function over immutable inputs. Persisting mismatch tickets or repairing data belongs to a separate workflow; never smuggle `repository.update()` into the comparator.

## 30. Java: Fail-Isolated Shadow Dispatch With Bounded Queue

Conceptual Java 17+ illustration:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class ShadowOrderService {
    private final OrderQueryReader baseline;
    private final OrderQueryReader candidate;
    private final OrderComparator comparator = new OrderComparator();
    private final ShadowRecorder recorder;

    private final ThreadPoolExecutor shadowPool =
            new ThreadPoolExecutor(
                    2, 4, 30, TimeUnit.SECONDS,
                    new ArrayBlockingQueue<>(256),
                    new ThreadPoolExecutor.AbortPolicy()
            );

    public ShadowOrderService(
            OrderQueryReader baseline,
            OrderQueryReader candidate,
            ShadowRecorder recorder
    ) {
        this.baseline = baseline;
        this.candidate = candidate;
        this.recorder = recorder;
    }

    public CanonicalOrder getOrder(GetOrderIntent intent) {
        // Only A determines the user-visible response.
        CanonicalOrder responseA = baseline.get(intent);

        if (recorder.enabled() && recorder.shouldSample(intent)) {
            try {
                shadowPool.execute(() -> compareLater(intent, responseA));
            } catch (RejectedExecutionException saturated) {
                recorder.skipped("queue_full");
            }
        }
        return responseA;
    }

    private void compareLater(GetOrderIntent intent, CanonicalOrder a) {
        try {
            CanonicalOrder b = candidate.get(intent);
            ComparisonOutcome outcome = comparator.compare(a, b);
            recorder.outcome(intent.queryContractVersion(), outcome.name());
        } catch (RuntimeException candidateError) {
            recorder.outcome(
                    intent.queryContractVersion(), "CANDIDATE_ERROR"
            );
        }
    }

    public void shutdown() {
        shadowPool.shutdown();
    }
}
~~~

This assumes `ShadowRecorder` is an application-defined interface (`enabled`/`shouldSample`/`skipped`/`outcome`), not a standard Java library type. The snippet illustrates architecture only; it omits per-query deadlines, tenant rate limiters, full readiness classification, executor lifecycle hooks, and guarded diagnostics. It also **does not catch severe `Error` types**: never swallow primary-path VM/runtime failures on account of shadowing.

### 30.1. Exceptions From B Must Not Affect A

Failures in B are recorded solely through a safe recorder. If recording itself can throw, callers must isolate it so instrumentation never breaks the main response.

### 30.2. Skip When Queue Is Full

`AbortPolicy` rejects tasks rather than forcing the API request thread to execute B; avoid `CallerRunsPolicy` when the goal is keeping shadow queries off the critical path.

### 30.3. Never Create a Pool Per Request

The pool is a service-scoped lifecycle component managed for clean startup and shutdown. Never spawn unbounded threads or futures per query.

### 30.4. Reader B Must Genuinely Be Read-Only

This Java interface does not prove `candidate.get()` never mutates state. Inside the adapter, enforce read-only credentials, allowlisted queries, timeouts, network egress bounds, and side-effect tests.

### 30.5. A May Return Null

Negative lookups can still be scheduled for comparison. For A's fallback or error paths, enforce an explicit policy and never silently fail over requests from A to B.

## 31. Java: Bounded Deadlines and Cancellation

A shadow executor needs driver-level query timeouts:

~~~text
shadow overall budget: 500 ms
candidate database query timeout: 350 ms
normalization/compare budget: 100 ms
telemetry budget: best effort / nonblocking
~~~

These figures are illustrative and must be tuned per query class, backend capacity, and overhead.

### 31.1. `CompletableFuture.orTimeout` Does Not Cancel Server Queries

A future can complete exceptionally on timeout while the database server continues executing the query if driver/server cancellation was not triggered. Configure driver/statement `maxTime`/timeouts and monitor real server-side in-flight queries.

### 31.2. Bound Result Sizes

If B returns hundreds of thousands of docs, query timeouts alone will not prevent out-of-memory errors during materialization. Enforce page/limit/byte caps and compare incrementally per contract.

### 31.3. Never Couple A's and B's Timeouts

A owns the user-facing API latency SLO; B has an experiment budget. A timeout in B must never extend HTTP timeouts or trigger retries on A.

### 31.4. Do Not Retry B Indefinitely

A timeout in B can be reported as `CANDIDATE_ERROR`. Validation retries may use a bounded budget if justified, but excessive retries skew load and cost.

### 31.5. Never Block on the Recorder

If the telemetry collector is overloaded, shadow workers should drop aggregated events or hold bounded samples per policy rather than letting application queues grow unbounded.

## 32. Java: Deterministic, Privacy-Preserving Sampler

Example hash-based policy:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class ShadowSampler {
    public static boolean include(
            String tenantId, String orderId, int perTenThousand
    ) {
        if (perTenThousand < 0 || perTenThousand > 10_000) {
            throw new IllegalArgumentException("Invalid sampling rate");
        }
        try {
            MessageDigest md = MessageDigest.getInstance("SHA-256");
            byte[] input = (tenantId + "\u0000" + orderId)
                    .getBytes(StandardCharsets.UTF_8);
            byte[] digest = md.digest(input);
            int hash = ((digest[0] & 0xff) << 8) | (digest[1] & 0xff);
            return (hash % 10_000) < perTenThousand;
        } catch (NoSuchAlgorithmException impossibleInStandardJDK) {
            throw new IllegalStateException(impossibleInStandardJDK);
        }
    }
}
~~~

### 32.1. This Sampling Is Not Security Hashing

SHA-256 here buckets keys consistently; do not treat the digest as anonymization for `tenantId`/`orderId`. For predictable IDs, unsalted digests can be brute-forced. Never log raw IDs or digests when policy forbids it.

### 32.2. Limitation of the Modulo Trick

Taking modulo over 16 bits introduces slight distribution skew and correlation if sampling policies change. For rigorous large-scale sampling, use a stable 64-bit hash or policy-keyed HMAC and verify bucket uniformity. This is only a compact illustration.

### 32.3. Stable Sampling Enables Re-Checking

The same key is consistently included or skipped at a given rate, letting you track a cohort across deployments—though heavily read keys can skew request-weighted representativeness.

### 32.4. Strata Are Still Required

If a rare cohort has only 5 records, 1% sampling may select zero of them. Combine deterministic sampling with bucketed/coverage guarantees.

## 33. Java: A Payload-Free Recorder

Example safe telemetry API:

~~~java
public interface ShadowRecorder {
    boolean enabled();
    boolean shouldSample(GetOrderIntent intent);
    void skipped(String reason);
    void outcome(String queryContractVersion, String outcomeClass);
}
~~~

### 33.1. Emit Only Categories and Bounded Dimensions

A Micrometer implementation can record counters tagged by `queryClass`, `contractVersion`, `outcome`, `region`, and `sizeBucket`. Never attach raw `orderId`, `email`, `tenantId`, `payloadDigest`, or raw queries.

### 33.2. Mismatch Samples for Debugging

When specific mismatches require investigation, store record identifiers under an HMAC/lookup token inside a dedicated encrypted store with short retention, RBAC, and auditing—never dump full A/B PII into default centralized logs.

### 33.3. Correlation Across Logs and Traces

`TraceId` links the primary request and the shadow attempt; it does not replace a stable entity/version reference when diagnosing asynchronous comparisons. Never carry authorization headers in trace baggage.

### 33.4. The Recorder Does Not Control Responses

Comparator divergences emit telemetry and evidence only. Canary shifts or rollbacks must be explicit change-management actions with accountable owners.

## 34. MongoDB: Querying Embedded Documents vs. Separate Collections

Suppose A stores:

~~~json
{
  "_id": "O101",
  "tenantId": "T17",
  "status": "CONFIRMED",
  "items": [
    {"lineNo": 1, "sku": "P1", "qty": 2},
    {"lineNo": 2, "sku": "P2", "qty": 1}
  ],
  "version": 8
}
~~~

B stores `order_headers` and `order_items`, sharing `orderId`/`tenantId`.

### 34.1. Reader A

~~~javascript
db.orders.findOne(
  {_id: "O101", tenantId: "T17"},
  {projection: {tenantId: 1, status: 1, items: 1, version: 1}}
)
~~~

### 34.2. Reader B

~~~javascript
const header = db.order_headers.findOne(
  {orderId: "O101", tenantId: "T17"}
)
const items = db.order_items.find(
  {orderId: "O101", tenantId: "T17"}
).sort({lineNo: 1}).toArray()
~~~

This illustrative script is read-only; do not invoke it directly on the hot request path if multi-round-trip item hydration exceeds budget.

### 34.3. Multi-Query Consistency

Reader B might observe header v8 paired with items v7 if CDC updates the two collections non-atomically. A's embedded read sees an atomic single-document version. Use transactions/snapshots/read-model version markers, or classify the pair as `INCOMPARABLE`.

### 34.4. Aggregation Stages Can Write

Never assume all aggregations are read-only: stages like `$out` and `$merge` perform writes and must be banned from the query allowlist. Also guard against JavaScript functions, stored logic, or extensions with unexpected effects.

### 34.5. Connection Isolation

Use a dedicated `MongoClient` with read-only credentials for shadow workers; configure `maxTimeMS`, read preference, and read concern according to contract and query plan. Query B can still generate heavy load even without modifying business documents.

### 34.6. Change Streams and Lag

Change streams keeping B synchronized rely on resume tokens and oplog retention. Mirrored queries must verify whether B has reached the source version/checkpoint rather than treating the mere presence of a change stream as guaranteed freshness.

### 34.7. Mismatch Classification

Keep `missing header`, `missing items`, `duplicate lineNo`, `wrong status`, `wrong tenant`, `wrong total`, `candidate stale`, and `projection join race` as distinct categories to pinpoint where to fix.

## 35. DynamoDB: GetItem, Query, GSI, and Shadow Cost

Suppose A holds items:

~~~text
PK=ORDER#O101
attributes: tenantId, status, totalMinor, version
~~~

B uses a single-table design:

~~~text
PK=TENANT#T17#ORDER#O101
SK=META
PK=TENANT#T17#ORDER#O101
SK=ITEM#0001
PK=TENANT#T17#ORDER#O101
SK=ITEM#0002
~~~

### 35.1. Equivalent Logical Reads

A can call `GetItem` by PK; B issues `Query` on PK to fetch `META` and `ITEM` records and hydrates them into the canonical view. Never expect raw item sets to match 1:1.

### 35.2. GSI Consistency

DynamoDB GSIs use eventual consistency; strongly consistent reads are supported only on base tables/LSIs where permitted by the service, not on GSIs. If A reads the base table strongly consistently while B queries a GSI, model the expected lag explicitly.

### 35.3. Consumed Capacity

Shadow traffic consumes read capacity units, risking throttling or hot partitions that spill into production if capacity is shared. Cap QPS, response bytes, and per-tenant load.

### 35.4. Query Pagination

DynamoDB `Query` can return a `LastEvaluatedKey` requiring continuation calls; neither `Count` nor `ScannedCount` substitutes for exhausting remaining pages. An adapter stopping after page 1 produces false missing-item errors.

### 35.5. Read-Only IAM

Grant the shadow principal strictly `GetItem`/`Query` on required tables/indexes, with no `PutItem`, `UpdateItem`, `DeleteItem`, or `TransactWriteItems`. Scope source and candidate access per tenant policy.

### 35.6. Conditional Writes Belong in Another Pipeline

If B suffers duplicate items or missed events, never call `UpdateItem` inside the shadow branch to "hotfix" it; repair through a separately audited, version-aware migration writer.

### 35.7. Query Result Sizes

A single B query reading many items has a different RCU/latency profile than A fetching one item. Semantic equivalence does not prove B meets cost or latency SLOs.

## 36. Cassandra/ScyllaDB: Partition Keys, Clustering Order, and Paging

Model A:

~~~sql
SELECT * FROM orders_by_customer
WHERE customer_id = ?
LIMIT 20;
~~~

Model B time-buckets partitions:

~~~sql
SELECT * FROM orders_by_customer_month
WHERE customer_id = ? AND order_month = ?
LIMIT 20;
~~~

### 36.1. You Cannot Copy the Query Verbatim and Compare Directly

B must query multiple months and merge/sort/deduplicate to reconstruct A's "top 20 newest orders." Querying only the current month misses orders across month boundaries.

### 36.2. Clustering Order

`ORDER BY` in CQL is constrained by clustering columns and partition semantics. Changing the data model can alter default ordering; contracts must enforce matching stable sort/order rules.

### 36.3. Paging State

Paging state/cursors are tied to a specific query, driver/session, and partition layout. Never pass A's paging token to B. Compare semantic page boundaries and sorted keys instead.

### 36.4. Consistency Levels

Two CQL reads at different CLs can observe different versions. Record CL, serial consistency if LWTs are involved, and replica/region topology; never equate stale reads with mapper bugs.

### 36.5. TTL and Tombstones

Cassandra uses TTLs and tombstones; B may purge expired rows on a different schedule than A. Compare canonical active state rather than physical SSTable presence. Note that reads can trigger read repair or tombstone read amplification, so operational side effects are not strictly zero.

### 36.6. Hot and Wide Partitions

Shadow queries hitting very wide partitions consume significant I/O and inflate p99. Cap partition scans, response sizes, and query budgets while monitoring coordinator saturation.

### 36.7. SELECT Only

Never call `INSERT IF NOT EXISTS` or LWTs merely to check record existence; those are mutations. Shadow identities must have `SELECT`-only permissions on designated keyspaces/tables.

## 37. Redis: Not Every Read-Like Command Is Side-Effect-Free

If a migration changes the Redis key schema:

~~~text
Old: session:T17:U101
New: tenant:T17:session:U101
~~~

### 37.1. GET vs. GETEX/GETDEL

`GET` only reads the logical value, whereas `GETEX` mutates TTL and `GETDEL` **deletes the key**. Never use `GETEX` to "read and refresh TTL" on the shadow path.

### 37.2. Cache-Aside Side Effects

A helper `getSession()` might `SET` a key on miss or slide session expiration. For comparisons, route through a dedicated read-only Redis client command path.

### 37.3. Internal Redis Effects

`GET` can update LRU/LFU eviction metadata and trigger lazy key expiration. That is not "zero operational effect"; bound load and distinguish it from business mutations.

### 37.4. How Should TTL Be Compared?

TTLs count down continuously; requiring identical remaining TTL seconds across two GETs 100 ms apart is brittle. Contracts can compare an absolute `expiresAt` stored under source semantics, or verify "active at reference time" behavior.

### 37.5. Cache Misses

If A holds the key while B has not warmed yet, `NOT_FOUND` on B is a cache coverage gap rather than a canonical data mismatch. Derived caches can define a separate warmup policy, but **the shadow comparator must never write new cache entries**.

### 37.6. Redis Scripts

Never execute `EVAL`/`EVALSHA` in shadow mode unless scripts are proven read-only and restricted by command ACLs. A script named "get status" might still update counters or TTLs.

### 37.7. ACLs and Networking

Use an ACL user allowed only read commands on target key patterns; deny `FLUSH`, `DEL`, `SET`, `EXPIRE`, and admin commands. Verify permission denials in staging.

## 38. Search: Ranking, Analyzers, and Index Refresh

Scenario: Model A and B are Elasticsearch/OpenSearch index v1 and index v2.

### 38.1. Compare the Set of Matching Documents First

When analyzers or ranking rules change, do not demand bit-identical float scores or rankings unless required by product specs. Separate filter/eligibility matching, top-K overlap, and NDCG/ranking metrics.

### 38.2. Eventual Search Visibility

A newly written source document may not yet be visible in one index due to refresh or CDC lag. Before blaming a mismatch, inspect projection watermarks and refresh intervals.

### 38.3. Pagination and Stable Sorting

`search_after` and Point-in-Time (PIT) contexts have engine-specific semantics; never pass index A's opaque token to B. Compare normalized results under identical query parameters and matching PIT contexts where supported.

### 38.4. Total Hits May Be Estimated or Capped

Some search APIs cap or estimate total hits by default. If A reports `10,000+` and B reports an exact `11,234`, do not compare them as exact integers.

### 38.5. Intentional Scoring Changes

If B introduces updated tokenizers, synonyms, lowercase normalization, or boost weights, different top-K ordering may be an intentional improvement. Specify evaluation metrics like `recall@K`, `precision@K`, or offline test-corpus relevance.

### 38.6. Never Mix Search Queries With Index Mutations

Index `refresh`, `reindex`, `update_by_query`, and `delete_by_query` mutate state and have no place in shadow comparisons. Enforce read-only search APIs, client roles, and query allowlists.

### 38.7. User Personalization

Search results may depend on user profiles, locations, or entitlements. Shadow context must carry enough safe state to reproduce filters without forwarding raw auth tokens or sensitive data to unauthorized indexes.

## 39. Multi-Region and Cross-Datacenter Comparison

Suppose a system has:

~~~text
Source A in Region East.
Candidate B in Region West.
CDC replication lag: variable 0-10 seconds.
~~~

### 39.1. Cross-Region Issues

Network RTT, replica placement, active write ownership, and data residency cause differences unrelated to mapper logic. Include region pairs and consistency modes in telemetry.

### 39.2. Data Residency

Never mirror PII or queries into an unauthorized region. If policy forbids B from reading a tenant in another region, skip according to policy instead of attempting workarounds.

### 39.3. Failover Windows

During a region leader failover, the two models may temporarily observe different source watermarks. Tag failover cohorts and pause comparison for unstable queries if necessary.

### 39.4. Cross-Region Bandwidth

Mirroring large result bodies increases both latency/egress costs and exposure across extra network hops. Transmit minimal permitted query intents/summaries rather than shipping raw documents across regions.

### 39.5. Which Authority Does B Follow?

An active-active model resolves conflicts differently than single-primary A. Establish semantic authority and convergence contracts; a "newer timestamp" is not guaranteed to win if clock skew exists.

## 40. Tenant Isolation and Authorization Across Both Adapters

### 40.1. Never Compare Cross-Tenant

If A scopes orders to tenant T17 while B's reader omits the tenant filter, B might return an order belonging to T18 with the same ID; that is a critical severity breach requiring immediate rollout halt, not a mere 0.001% mismatch stat.

### 40.2. Shadow Workers Do Not Need Raw User Credentials

Rather than forwarding user JWTs/cookies, authenticate at the primary API path and pass validated scope inside the query intent; the shadow workload identity holds tightly scoped read permissions.

### 40.3. Authorization Policies Must Match

If `GET` filters orders by user membership, both A and B must enforce identical rules. A comparator checking only raw data equality while missing unauthorized extra rows is dangerous.

### 40.4. Never Log Sensitive Query Parameters

`orderId`, `tenantId`, and PII are request parameters; metric labels must contain only `queryClass`, tenant tier, or cohort. Store detailed mismatch samples solely in encrypted restricted stores.

### 40.5. Canary Security Tests

Proactively test ID collisions across tenants, disabled accounts, deleted resources, ACL changes, and GDPR/retention states in authorized test environments without relying on unauthorized real data.

## 41. Roadmap From Offline Comparison to Canary Cutover

A rollout plan can progress through:

~~~mermaid
flowchart TD
    A["Freeze query contract and security scope"] --> B["Offline dataset/backfill verification"]
    B --> C["Shadow sample 0.1 percent"]
    C --> D["Shadow 1-5 percent with budgets"]
    D --> E["Triage mismatches and close CDC gaps"]
    E --> F{"Readiness gates pass?"}
    F -->|No| B
    F -->|Yes| G["Canary B serves small user cohort"]
    G --> H{"Correctness + latency + error gates pass?"}
    H -->|No| I["Rollback response routing to A"]
    H -->|Yes| J["Increase canary gradually"]
    J --> K["B becomes read authority"]
~~~

### 41.1. Phase 0: Offline Fixtures

Test deterministic canonical datasets covering legacy schemas, missing fields, duplicates, TTL/deletes, high-cardinality tenants, and query boundary cases.

### 41.2. Phase 1: Backfill Completeness

Measure coverage by source partition, entity version, and CDC watermark. Do not mirror at large scale until B's indexes and query plans are verified safe.

### 41.3. Phase 2: Sampled Production Shadow

A still serves 100% of responses; B runs purely for verification. Metrics must separate skipped, not-ready, error, mismatch, and match states.

### 41.4. Phase 3: Canary Serving

A policy-selected cohort of users/tenants reads live responses from B, guarded by a fast rollback flag and canary SLOs. This is no longer pure shadow because B directly affects users.

### 41.5. Phase 4: Gradual Ramp

Track read correctness, latency, cost, p99 by tenant and query class, CDC/backfill lag, retries, and security incidents. Keep A and rollback readiness intact throughout the required horizon.

### 41.6. Phase 5: Retire Model A

Proceed only after write/read paths, rollback horizons, retention, audits, and downstream consumers are transitioned; never delete A the moment B hits 100% GET traffic.

## 42. Dashboard: Account for Every Incomparable Case

Suggested metrics:

~~~text
shadow_candidates_total{query_class}
shadow_selected_total{query_class,cohort}
shadow_skipped_total{reason,query_class}
shadow_outcomes_total{outcome,query_class,contract_version}
shadow_compare_duration_seconds{query_class}
shadow_candidate_query_duration_seconds{query_class}
shadow_candidate_read_errors_total{category,query_class}
shadow_queue_depth
shadow_in_flight
shadow_cdc_lag_seconds
shadow_backfill_coverage_ratio
shadow_record_size_bytes
shadow_candidate_read_capacity
~~~

These metric names are application-instrumented examples; do not assume MongoDB, DynamoDB, or Prometheus emits them automatically.

### 42.1. Do Not Compute Match Rate Over All Samples When Many Are INCONCLUSIVE

For example, 7,992 matches out of 10,000 samples means 79.92% verified match coverage, **not** that 20.08% are semantic bugs. That 20.08% includes not-ready, stale, and error states.

### 42.2. Track Candidate Error Rates Separately

B timeouts or throttling are not semantic mismatches, yet they still block cutover by failing availability or performance SLOs.

### 42.3. Skips Are an Important Signal

If queue saturation skips 60% of requests, match rates on the remaining 40% no longer represent the workload. Track eligible, selected, executed, and completed counts.

### 42.4. Never Mix A and B Latencies Into One p99

Track A live p99, B shadow p99, B canary p99, and end-to-end user latency separately. B in shadow mode sees different cache warmth than B serving live traffic, so shadow latency is directional rather than exact.

### 42.5. Per-Stratum Dashboards

Break down metrics by `queryClass`, tenant tier, record age, size bucket, region, candidate lag bucket, and test phase—without raw IDs.

### 42.6. Change Timelines

Overlay deployments, schema/backfill versions, index builds, CDC worker changes, and feature-flag ramps so divergence spikes correlate directly with operational changes.

## 43. Key Monitoring Formulas

Define:

\[
S=\text{selected shadow intents},\quad
E=\text{eligible comparable pairs},\quad
M=\text{matches},\quad
D=\text{semantic mismatches}.
\]

When \(E=M+D\) under a single contract:

\[
\mathrm{MatchRate}=\frac{M}{E},\quad
\mathrm{MismatchRate}=\frac{D}{E},\quad
\mathrm{Coverage}=\frac{E}{S}.
\]

### 43.1. B Latency Profile

~~~text
Candidate read p50 / p95 / p99
Candidate query error/timeout rate
CDC source-to-candidate watermark lag
Shadow queue wait p99
~~~

### 43.2. Bounded Resource Amplification

\[
\mathrm{ShadowAmplification}=
\frac{\text{B read calls issued}}
{\text{A read calls observed in comparable class}}.
\]

If B requires multiple `GetItem`/`Query` calls to assemble one logical result, distinguish logical shadow query rate from physical DB calls and read capacity consumed.

### 43.3. Sample Coverage vs. Total Population

If you mirror only 1% of live requests, `Coverage = 95%` applies to the **selected subset**, not "95% of all data has migrated." Backfill inventory and offline verification are still required.

### 43.4. Window and Cohort Definitions

Shadow B may finish after A's response was sent and after A's metrics were recorded. Ratio counters inside very short windows can skew due to completion lag; measure by cohort and matured windows where necessary.

### 43.5. Statistical Confidence

With 0 mismatches across n comparable independent samples, an approximate rule of thumb for the upper 95% bound on true mismatch rate is roughly `3/n` under proper independent sampling conditions. Never apply this mechanically when samples repeat the same key or suffer selection bias.

## 44. Runbook: Real Semantic Mismatch Detected

### Step 1 — Do Not Touch the User Response

Keep A as the authority throughout the shadow phase. A mismatch in B must never mutate A or trigger update retries.

### Step 2 — Verify Eligibility

Do both results share the same `queryContractVersion`, tenant scope, `referenceInstant`, and compatible `sourceVersion`/watermark?

### Step 3 — Pinpoint the Mismatch Class

Is it missing/extra items, wrong field, invalid enum, currency precision, sort order, duplicate row, tenant leak, or aggregate difference?

### Step 4 — Preserve Safe Evidence

Record query class, migration version, source/candidate versions, classification reason, and a secure lookup token; restrict raw customer data to access-controlled evidence stores with retention limits.

### Step 5 — Trace the Root Cause

Is the bug inside B's adapter, backfill, CDC projector, query plan, mapping, TTL handling, pagination, indexing, or A's baseline contract?

### Step 6 — Block Rollout for High Severity

Tenant isolation failures, monetary errors, missing orders, and data leaks take top priority and should trigger the kill switch and block cutover gates immediately.

### Step 7 — Fix Through the Authoritative Pipeline

If B is missing data, repair the backfill/CDC writer via audited, version-checked code—**never mutate data from the comparator**.

### Step 8 — Re-Verify

After deploying the fix and allowing CDC to catch up, re-run offline validation on affected partitions plus the shadow cohort, recording results under the new code version.

## 45. Runbook: INCONCLUSIVE Rises While Mismatches Stay Near Zero

### 45.1. Do Not Declare Success

If 50% of selected queries return `CANDIDATE_STALE`, 49.9% `MATCH`, and 0.1% `MISMATCH`, the candidate lacks adequate coverage and freshness. `MatchRate` over eligible pairs looks high, yet the migration is far from ready.

### 45.2. Inspect CDC Lag

Check oldest unprocessed event age, source/candidate checkpoints, consumer errors, backfill/CDC races, failovers, and dead-letter queues.

### 45.3. Inspect Candidate Query Errors

If B is timing out or throttling, `INCONCLUSIVE` may stem from shadow-induced overload rather than stale data.

### 45.4. Audit Comparator Gating

Overly strict gating might mark every version skew as inconclusive even when a stable snapshot comparison is valid; however, never loosen gates artificially just to inflate match rates.

### 45.5. Measure Matured Cohorts

Queries mirrored milliseconds after a write naturally expose B lag. Evaluate after convergence deadlines and per-age buckets to understand true convergence latency.

## 46. Runbook: Shadow Traffic Degrades Production

### 46.1. Detection

~~~text
Shadow sampling rises from 1% to 10%.
DB read capacity consumed doubles.
A API p99 rises from 80ms to 300ms.
Shadow queue depth grows continuously.
~~~

### 46.2. First Response

Throttle down or turn off shadow sampling immediately to restore normal service on A. Never retry B until it matches, as retries amplify load.

### 46.3. Check Shared Infrastructure

Do Candidate B and A share clusters, connection pools, CPU/disk/network, IAM read quotas, caches, or thread pools?

### 46.4. Enforce Bounded Concurrency

Unbounded queues accumulate backlog into OOMs or recovery storms. Lower worker concurrency, tighten queue and result-byte caps, and drop expensive query classes.

### 46.5. After Stabilization

Compare A's p99 before and after disabling shadow; review indexes, statement limits, reserved capacity, or dedicated clusters if needed. Ramp back up only under an approved resource budget.

## 47. Cutover Gates: Conditions Required Simultaneously

A proposed gate checklist (actual thresholds must be approved by business owners):

| Gate | Criteria |
|---|---|
| Data coverage | Backfill covers all required partitions with zero log gaps |
| Consistency | CDC lag stays within freshness SLO |
| Semantic | Zero high-severity mismatches; eligible mismatches within threshold |
| Comparable coverage | Adequate ratio and strata; not masked by INCONCLUSIVE |
| API behavior | Point/range/filter/pagination/search contracts satisfied |
| Tenant security | Zero cross-tenant access; least-privilege roles verified |
| Performance | B p95/p99, error rate, and throughput within targets |
| Cost | Candidate read budget and write amplification acceptable |
| Operations | Dashboards, alerts, runbooks, and rollback tested and ready |
| Recovery | Backups and migration checkpoints match rollback horizon |

### 47.1. Overall Match Percentages Do Not Override Severity Gates

A 99.999% match rate is still unacceptable if the remaining 0.001% lets a user in T17 read an order from T18.

### 47.2. Observe Over a Sufficient Time Window

One hour of traffic may miss batch jobs, monthly reports, rare filters, or TTL transitions. Combine offline sweeps with representative operational cycles.

### 47.3. Record Gate Decisions as Formal Change Records

Document dates, owners, code builds, query contract versions, sample coverage, mismatch/inconclusive evidence, and rollback plans—not merely a dashboard screenshot.

### 47.4. Governed Manual Overrides

Intentional semantic changes may warrant approval despite raw differences; every override requires an accountable owner, documented rationale, and updated tests—without scrubbing mismatches from historical metrics.

## 48. When B Begins Serving Users: Canary and Rollback

### 48.1. Sticky Cohort Routing

Route a consistent set of users/tenants per policy to avoid per-request flip-flopping when consistency or session behavior depends on the backend route.

### 48.2. Monitor Live Serving Responses

Once B acts as authority, B's errors and latency directly hit users; keep fast rollback triggers ready rather than relying solely on historical shadow dashboards.

### 48.3. Rolling Back Read Routing Does Not Roll Back Data

Switching GET traffic back to A can be fast if A remains synchronized and valid. However, once writes have moved to B or sync back to A stopped, rolling back requires another migration plan.

### 48.4. Dual-Write and Shadow Are Distinct Workflows

Shadow reads never write to B. If cutover routes new writes to B, verify dual-write/outbox protocols, idempotency, and reverse sync are designed separately.

### 48.5. Retire A Conditionally

Even at 100% canary, keep backups, retention, rollback horizons, audits, and downstream consumer inventories complete before decommissioning A or halting sync.

## 49. Verifying Non-Interference by Observing Side Effects

An isolated environment test:

~~~text
Given: canonical A and candidate B, no side-effecting dependencies.
When: run N shadow read queries with known intents.
Then:
  business writes A == 0
  business writes B == 0
  payments/emails/webhooks == 0
  cache SET/DEL/EXPIRE commands == 0 (if forbidden by contract)
  user-visible A responses unchanged
  candidate query calls bounded
  metrics classify results, errors and skips
~~~

### 49.1. Permission Enforcement Checks

Assign read-only credentials to B; attempt a deliberate mutation query in test and assert authorization is denied. Never run destructive tests in production.

### 49.2. Spies and Mocks for Downstream Side Effects

In integration tests, replace Payment/SMTP/Kafka publishers with spies and assert zero invocations; block egress to production endpoints.

### 49.3. A/B Interference Testing

Compare A's p95/p99 distribution, CPU, DB read capacity, and error counts with shadow off vs. on under identical offered load—do not stop at asserting HTTP 200.

### 49.4. Failure Injection

Inject B timeouts, connection refused, slow scans, malformed JSON, CDC lag, missing candidate keys, full queues, and unavailable metric collectors; A's responses must stay unchanged.

### 49.5. Categorize Internal Engine Side Effects

Redis `GET` updates LRU accounting and Cassandra reads can trigger read repair. Do not promise invariant physical database bytes when engines perform internal maintenance; ensure zero business mutations and bounded operational overhead.

## 50. Common Mistakes

| Mistake | Why It Is Dangerous | Better Alternative |
|---|---|---|
| Mirroring entire HTTP GETs | GET handlers may update `lastViewedAt`/analytics | Pure query port allowlist |
| Reusing admin DB credentials | Shadow could mutate data | Scoped read-only identity |
| Calling B on the critical path | B timeout slows user response on A | Async bounded dispatch |
| Using `CallerRunsPolicy` when full | Request thread directly runs B | Non-blocking reject-and-skip |
| Blaming CDC lag on mapper bugs | Comparing two different versions | Watermark and eligibility checks |
| Counting stale B as MATCH | Misleading green dashboards | Separate `INCONCLUSIVE` tracking |
| Ignoring all null/missing cases | Hides mapping bugs | Versioned field semantics |
| Blindly sorting all arrays | Masks broken business order | Ordered/set/multiset contract |
| Comparing currency with double | Precision loss or unit errors | `BigDecimal` / integer minor units |
| Copying A's page token to B | Opaque cursors are engine-specific | Semantic windows and tie-breakers |
| Stopping DynamoDB query on empty page | `LastEvaluatedKey` may still exist | Follow continuation tokens |
| Bit-exact search score comparisons | Ranking engines/analyzers differ | Relevance/overlap contracts |
| Using Redis `GETEX` in shadow | Mutates TTL on a read check | Strict `GET`-only path |
| Allowing MongoDB `$merge` aggregations | Executes database writes | Stage allowlist |
| Letting comparator repair B | Causes races and side effects | Separate migration writer |
| Unbounded shadow queues | Causes OOMs and retry storms | Hard queue and QPS caps |
| Logging raw A/B responses | Leaks PII and credentials | Aggregated metrics + restricted samples |
| Sampling only hot keys | Misses legacy and rare records | Stratified + offline checks |
| Cutting over on 99.9% match alone | Can hide a cross-tenant leak | Severity, coverage, and performance gates |
| Turning off source A right after canary | Loses rollback path | Retention and rollback plan |

## 51. Exercise 1 — Designing a Non-Blocking Shadow Flow

An API `GET /orders/O101` currently reads MongoDB model A. Model B is a DynamoDB single-table needing two `Query` calls to build an `OrderView`. Requirement: **users must see no difference even if B times out**.

1. Draw a sequence diagram from HTTP request to returning response A.
2. Specify when B is scheduled and when the user receives A.
3. If B takes 5 seconds and A takes 50 ms, what must response latency depend on?
4. When the shadow queue is full, do you choose reject-and-skip or running B on the request thread? Why?
5. Which read-only IAM actions does B require?
6. How should metrics separate skipped, timed out, match, and mismatch outcomes?

## 52. Exercise 2 — GET With Hidden Side Effects

An existing method:

~~~java
public Order getOrder(String id) {
    Order order = repository.findById(id);
    repository.updateLastViewedAt(id, clock.instant());
    auditPublisher.publish("ORDER_VIEWED", id);
    return order;
}
~~~

1. Why is invoking this method in the shadow path wrong?
2. Propose splitting a pure query interface from interaction/analytics tracking.
3. If A's GET still updates `lastViewedAt` per current business policy, may B do so a second time?
4. If the shadow principal has read-only DB permissions, where will this method fail?
5. If `auditPublisher` still holds publish permissions, will read-only DB credentials stop that side effect?
6. Design an integration test asserting zero `UPDATE`s or audit publications caused by shadow execution.

## 53. Exercise 3 — Null, Missing, and Default

Model A has:

~~~json
{"orderId":"O1", "couponCode":null, "paid":false, "items":[]}
~~~

Model B has:

~~~json
{"orderId":"O1", "paid":null}
~~~

1. Should `couponCode` be considered equivalent or different? State the contract conditions.
2. How can `paid=false` and `paid=null` differ in business meaning?
3. May missing `items` be normalized to an empty list?
4. Design a canonical representation preserving `MISSING`/`NULL` states before applying policies.
5. What risk arises if a normalizer defaults missing `totalMinor` to 0?
6. How do you attach `contractVersion` to metrics when policies change?

## 54. Exercise 4 — Version and CDC Lag

Timeline:

~~~text
10:00:00.000 A returns O101 version 8.
10:00:00.020 A updates O101 to version 9.
10:00:00.050 CDC applies version 9 to B.
10:00:00.080 B returns version 9.
~~~

1. If A and B return different statuses, can you conclude B is buggy?
2. How does a `sourceVersion` help classify the two results?
3. If B is at v7 while A is at v8 under a 2-second freshness policy, what additional markers are needed?
4. If B's header is v8 while embedded items remain v7, is `sourceVersion` on the header alone sufficient?
5. Design an appropriate delayed comparison anchored to a watermark.
6. When should you tag `SEMANTIC_MISMATCH` versus `INCOMPARABLE_VERSION`?

## 55. Exercise 5 — Backfill and CDC Race

A backfill job reads O101 at v4. Before it writes to B, the CDC projector already wrote O101 at v6. Backfill proceeds to overwrite B back to v4.

1. Is this a comparator bug or a migration writer bug?
2. How do conditional upserts on `sourceVersion` prevent regression?
3. When CDC events arrive duplicated and out of order, what idempotency and version handling does B need?
4. If B is missing O101, how do you tell "not backfilled yet" apart from "data loss"?
5. Which metrics reveal that `candidate_applied_version` regressed?
6. May the shadow comparator rewrite O101 back to v6 itself?

## 56. Exercise 6 — Comparing List/Set/Multiset

Results:

~~~text
A: [SKU-A, SKU-B, SKU-B]
B: [SKU-B, SKU-A, SKU-B]
C: [SKU-A, SKU-B]
~~~

1. Are A and B equal under an ordered-list contract?
2. Are A and B equal under a multiset contract?
3. Are A and C equal under a set contract?
4. If duplicates violate business rules, may you normalize into a set before comparing?
5. Order items carry `lineNo`; which policy makes the most sense?
6. Choose a canonical key and deterministic tie-breaker for item ordering.

## 57. Exercise 7 — Pagination After Changing Partition Keys

A returns orders sorted by `(createdAt desc, orderId desc)` using offset pagination. B partitions data by month and returns separate continuation tokens per partition.

1. Why can't you pass A's page token to B?
2. With `pageSize=20`, how must B merge relevant months to produce the top 20?
3. When `createdAt` ties occur, what tie-breaker is required?
4. If one Query page is empty yet returns a non-null continuation token, what must the adapter do?
5. When writes occur between page 1 and page 2, which races cause duplicates or skipped items?
6. Propose an offline frozen-snapshot test paired with an online `INCONCLUSIVE` policy.

## 58. Exercise 8 — Comparing Money With BigDecimal

Model A stores `totalMinor=123456` (currency USD, minor unit=cent); B stores `Decimal128("1234.56")` in major units.

1. Define an appropriate canonical monetary type.
2. Are A and B equivalent after converting according to currency scale?
3. If B stores `1234.559999`, should you apply an `epsilon=0.01` tolerance to pass it?
4. How can differing rounding modes introduce subtle divergence?
5. Why shouldn't float/double be used for monetary equality?
6. For a currency with zero minor decimals, how must the conversion policy change?

## 59. Exercise 9 — Timestamps, TTL, and Soft Delete

Two records:

~~~text
A expiresAt=2026-11-14T08:00:00Z, deletedAt=null.
B expiresAt=2026-11-14T15:00:00+07:00, deletedAt absent.
~~~

1. Do both `expiresAt` values represent the same instant?
2. Under what policy should null and absent `deletedAt` be compared?
3. If one side still retains an expired key physically, is that a semantic mismatch?
4. For queries checking "active at now," why must both queries share one `referenceInstant`?
5. When TTL sweepers run at different speeds, which metric should reflect staleness/lag?
6. Design boundary tests just before and just after expiration.

## 60. Exercise 10 — Calculating Rates Across Multiple Denominators

A shadow run:

~~~text
Selected intents:       20,000
Executed B queries:     18,000
Comparable pairs:       15,000
Matches:                14,970
Semantic mismatches:        30
Not ready / stale:       2,000
Candidate errors:        1,000
Skipped by budget:       2,000
~~~

1. Calculate `EligibleMatchRate`.
2. Calculate `ComparableCoverage` over selected intents.
3. Calculate `CandidateErrorRate` over selected intents.
4. Calculate the budget-skip rate.
5. Why shouldn't `(20,000 - 14,970) / 20,000` be reported as the semantic mismatch rate?
6. If all 30 mismatches are tenant isolation leaks, does a 0.2% rate justify cutover?
7. Which denominators need to be broken down by `queryClass` and tenant tier?

## 61. Exercise 11 — Java Bounded Executor

A system handles 20,000 GET requests/sec and plans to mirror 5%. The shadow executor has 4 threads, a queue of 256, and each B query takes 200 ms on average.

1. Compute the expected shadow attempt rate at 5%.
2. If each thread executes synchronously, roughly how many B queries/sec can 4 threads sustain at 200 ms average latency, ignoring overhead?
3. What happens to the queue when the offered rate exceeds throughput?
4. Why is `CallerRunsPolicy` dangerous to request thread A?
5. Design automatic rate limiting and adaptive sampling backoff.
6. If a B query times out while the server keeps executing, is calling `future.cancel()` enough?
7. List the driver-level timeouts and metrics that must be configured.

## 62. Exercise 12 — MongoDB Aggregations and Side Effects

A developer wants to compare `listOrders` between MongoDB A and collection B:

~~~javascript
db.order_headers.aggregate([
  {$match: {tenantId: "T17"}},
  {$lookup: {from: "order_items", localField: "orderId",
             foreignField: "orderId", as: "items"}},
  {$merge: "comparison_results"}
])
~~~

1. Which stage introduces a side effect?
2. Why isn't every aggregation guaranteed to be read-only?
3. Design a safer stage allowlist for pure queries.
4. Inside `$lookup` on items, what tenant-isolation filter is missing?
5. If headers and items reflect two different versions, which classification applies?
6. If query B returns excessive documents, how should you apply `limit`, `maxTime`, and index reviews?

## 63. Exercise 13 — DynamoDB GSIs and Pagination

A performs strongly consistent base-table `GetItem`; B queries an eventually consistent GSI updated via CDC.

1. Can you request Strongly Consistent Reads on any DynamoDB GSI?
2. When A is `version=9` and B is `version=8`, should that immediately count as a semantic mismatch?
3. If Query B returns `Items=[]` with a non-null `LastEvaluatedKey`, what must the adapter do?
4. If one logical query on B triggers 10 SDK `Query` calls, how is physical read amplification calculated?
5. If B throttling raises A's p99 because they share a thread pool, where was non-interference violated?
6. Design the read-only IAM policy for the shadow principal.

## 64. Exercise 14 — Cassandra Partition Bucketing

A stores `orders_by_customer` partitioned by `customerId`. B migrates to `orders_by_customer_month` partitioned by `customerId + month`.

1. If A's `GET last20` spans orders late in the previous month, will B satisfy the contract by querying only the current month?
2. Which partitions must B merge, and when can it safely stop?
3. What stable sort and tie-breakers are required?
4. What operational side effects can Cassandra read repair and tombstone scanning cause?
5. If consistency levels differ, what should `stale`/`incomparable` metrics capture?
6. How do you measure hot-partition cost during shadow reads?

## 65. Exercise 15 — Redis GET vs. GETEX

A migration changes session keys from `session:U101` to `tenant:T17:session:U101`.

~~~text
A: GET session:U101
B: GETEX tenant:T17:session:U101 EX 1800
~~~

1. Is B still strictly read-only regarding business state?
2. What is the impact on TTL and session expiration?
3. If both commands return identical values, has the comparator proven zero side effects?
4. Which safer read command should replace `GETEX`?
5. Which internal metadata can Redis `GET` still update?
6. Which ACL/command permissions must be denied to the shadow worker?

## 66. Exercise 16 — Search Indexes v1/v2

Index A uses an old tokenizer; B adds new synonyms and boosts. Querying `"wireless earbuds"` returns:

~~~text
A top5 = [P1,P2,P3,P4,P5]
B top5 = [P2,P1,P6,P3,P4]
~~~

1. Is exact list equality the only sensible metric?
2. Compute the intersection of top5 and `overlap@5`.
3. If the contract targets improved relevance, which metrics besides overlap should be evaluated?
4. If B misses P1 due to CDC lag, how should it be classified?
5. If B returns unauthorized products, what severity applies despite high overlap?
6. Which index mappings, analyzers, and refresh policies must be documented in the experiment report?

## 67. Exercise 17 — Tenant Isolation Regression

Tenants T17 and T18 both have `orderId=O101`. A queries with `tenantId=T17`; B's adapter filters only `orderId=O101`.

1. What erroneous data could B return?
2. Why is even a 0.01% overall mismatch rate a stop-the-line event here?
3. How should test fixtures be crafted to catch cross-tenant ID collisions?
4. How should authorization scopes and read-only workload identities be structured?
5. Which fields must be redacted or HMAC'd inside mismatch evidence?
6. May the shadow comparator ever return T18's data as a fallback for T17?

## 68. Exercise 18 — Sampling and Statistical Confidence

A system has 5 million unique keys, where the top 1% of keys receive 50% of GET traffic. You randomly mirror 1% of **requests**, collecting 100,000 comparisons with zero mismatches.

1. Can you assert with certainty that every key matches?
2. Why does request-level random sampling skew heavily toward hot keys?
3. How does sampling by unique key differ from sampling by request?
4. Propose stratified sampling across tenant tiers, data age, record size, and query shape.
5. If 100,000 observations include 90,000 reads of one hot key, does an independent Bernoulli model still apply?
6. Under valid independent sampling with zero mismatches, what 95% upper bound does the `3/n` rule give?
7. How should risk in rare legacy records be reported before an offline full scan completes?

## 69. Exercise 19 — Testing Non-Interference in an Isolated Environment

You need to test a Java shadow comparison service targeting MongoDB and Redis candidates, while production flows also trigger notifications, analytics, and a Payment Provider.

Design a test plan covering:

1. Baseline A responses with shadow disabled.
2. Shadow enabled with B succeeding.
3. Shadow B timeouts and malformed documents.
4. Full shadow queue and unavailable telemetry collector.
5. MongoDB read-only principal denying writes.
6. Redis ACL blocking `SET`/`DEL`/`EXPIRE` and verifying `GETEX` is unused.
7. Spies asserting zero payment, email, or Kafka business events emitted.
8. Network egress policies blocking reachability to side-effecting APIs.
9. Comparing A's p99 latency, CPU, and query capacity with shadow off vs. on under identical load.
10. Kill switch disabling B immediately without changing A's routing.
11. Absence of raw PII or authorization tokens in logs and traces.

## 70. Exercise 20 — Cutover Go / No-Go Decision

A MongoDB → DynamoDB migration has run shadow validation for seven days:

~~~text
Sampled reads:                 1,000,000
Comparable:                     920,000
Matches:                        919,990
Semantic mismatches:                 10
Candidate stale:                50,000
Candidate query errors:         20,000
Skipped by budget:              10,000

Critical mismatch detail:
  8 differences in coupon totalMinor
  2 cross-tenant result leaks

Candidate p99:
  Point GET = 55ms
  List query = 2,000ms

Backfill:
  95% partitions done
  5% legacy partitions not complete
~~~

1. Compute eligible match rate, comparable coverage, candidate error rate, and skip rate.
2. Is a very high eligible match rate sufficient to approve cutover?
3. Can cross-tenant leaks ever be accepted via a statistical threshold?
4. How does the 2,000ms list query p99 impact a potential canary?
5. How does 95% backfill completion affect coverage and readiness?
6. Prioritize remediation order across: tenant filter, monetary mapping, query plan, CDC/backfill, and instrumentation.
7. Which mandatory criteria must pass before starting a canary?
8. Once B reaches 1% canary traffic, propose rollback thresholds and accountable owners.
9. Why shouldn't A be shut down and deleted immediately after a successful 1% canary?
10. Draft a formal decision record template capturing evidence, known gaps, contract versions, risks, and sign-offs.

## 71. Summary: Trustworthy Comparisons Must Never Alter the System Under Test

When evolving NoSQL data models, shadow querying uncovers discrepancies **before users depend on the new model**. Yet its value depends on two independent conditions: **comparisons must reflect true business meaning**, and **measurement must cause zero business side effects or primary-path degradation**.

Key principles:

1. **Compare against a business query contract.** Never expect raw byte equality between MongoDB documents, DynamoDB items, and Cassandra rows when data models differ.
2. **A is the sole response authority during shadow mode.** B errors, timeouts, or mismatches must never alter A's response or trigger mutations.
3. **GET is not automatically pure.** Application handlers can update `lastViewedAt`, emit events, refresh Redis TTLs, or call downstream services; use pure read ports and query allowlists.
4. **Read-only credentials are strong guardrails, not complete protection.** Pair them with network egress blocks, disabled business publishers, and controlled instrumentation.
5. **Absolute zero physical side effects cannot be promised.** Reads still consume capacity, warm caches, or trigger read repair and lazy expiry; measure and bound operational effects.
6. **Verify eligibility before comparing.** Backfill coverage, CDC watermarks, `sourceVersion`, and snapshots prevent false mismatches across staggered states.
7. **INCONCLUSIVE is not MATCH.** Stale candidates, unready partitions, timeouts, queue skips, and incomparable versions must remain visible categories.
8. **Canonicalization requires explicit policies.** Null/missing/defaults, enum mappings, currency precision, timestamps, TTLs, and legacy records all require versioned contracts.
9. **Define list/set/multiset and stable ordering.** Never blindly sort or call `toSet()` when duplicates or order carry business meaning.
10. **Pagination demands aligned semantics.** Offsets, cursors, `LastEvaluatedKey`, `search_after`, and multi-partition merges cannot swap opaque tokens.
11. **Separate semantic correctness from performance.** Accurate B responses can still be too slow, exhaust RCUs, or spill load onto A.
12. **Combine offline and online validation.** Offline snapshot sweeps catch missing cold data; online shadow traffic catches live access patterns and query bugs.
13. **Watch for sampling bias.** Hot keys and large tenants skew traffic; report stratified sampling and transparent coverage instead of one aggregate figure.
14. **Bound every shadow resource.** Queues, concurrency, query timeouts, result bytes, logs, cost, and retries; skip when full rather than running B on request threads.
15. **Keep telemetry free of sensitive payloads.** Emit `queryClass`, outcomes, versions, and cohorts; isolate raw IDs/payloads inside restricted evidence workflows only when authorized.
16. **Assign severity and ownership to mismatches.** Monetary errors, missing orders, and cross-tenant leaks outweigh benign metadata differences.
17. **The comparator never repairs B.** Fix root causes in audited, version-checked backfill or CDC writers.
18. **Feature flags and cutover gates are mandatory.** Match rates must be paired with coverage, lag, security, p99, error rates, cost, and rollback readiness.
19. **Canary is fundamentally different from shadow.** Once B serves user responses, monitor live user-visible metrics, cohort routing, and controlled rollback.
20. **Never retire A prematurely.** Once writes shift or reverse sync stops, read rollback is no longer trivial; maintain source data across the rollback horizon.

Before every shadow ramp or canary step, ask:

> **"Did both queries read comparable states, do they genuinely share the same business meaning, and if Model B is slow, wrong, or missing data, is there any way the comparison path can write data, emit side effects, or impact users on Model A?"**
