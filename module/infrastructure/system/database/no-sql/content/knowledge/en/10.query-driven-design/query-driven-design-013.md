# Validating Models with Query Suites and Representative Data

In NoSQL, a data model is not considered sound merely because JSON documents are valid, writes succeed, or queries run fast on a handful of sample records. **Query-driven design** requires validating the model using **the actual queries the application must serve**, on **data matching the expected scale and distribution**, alongside criteria for accuracy, latency, cost, and consistency.

A schema may handle reading one customer wonderfully yet perform terribly when searching orders by status system-wide. A partition key may spread evenly across 100 sample records yet trigger a **hot partition** when one customer generates millions of events. A duplicated view built to accelerate reads may inflate update cost and risk serving stale data.

This lesson presents the workflow **formulate hypothesis → design query suite → generate representative data → run measurements → verify correctness → decide or adjust the model**. Examples use an orders domain with MongoDB for hands-on practice while highlighting principles that apply across other NoSQL models.

## 1. What does "validating the model" actually mean?

Validation is not just running `find` or `SELECT` without errors. The model must satisfy multiple dimensions simultaneously:

| Dimension | Validation question | Signals to measure or verify |
| --- | --- | --- |
| **Correctness** | Does the query return exact business results? | Reference outputs, filter predicates, ordering, null/missing-field handling |
| **Read latency** | Do users receive results fast enough? | p50, p95, p99; timeouts, network delay |
| **Throughput** | How many requests/sec does the system handle at target load? | RPS/QPS, successful requests, queuing |
| **Access efficiency** | How much data is read to return one result? | Documents/keys examined, scans, bytes read |
| **Write cost** | How many places must one mutation update? | Write count, indexes, write amplification, retries |
| **Consistency** | Does derived data keep up with the source of truth? | Sync lag, data drift, versions |
| **Scalability** | Does the model still hold as data and traffic grow? | Document sizes, partition skew, memory and storage |
| **Operability** | Can the model be monitored, debugged, and evolved? | Observability metrics, backfill plan, migration cost |

Scoring well on one dimension does not guarantee overall fit. For example, reading from a **materialized view** can be blazingly fast, yet if every change updates three copies and the system demands immediate consistency, design cost can outweigh benefits.

**Validation relies on business constraints**, not a single "NoSQL performance score".

## 2. Start from query contracts, not from collections

Suppose a *multi-tenant* commerce application has users, orders, and line items. Before designing storage structures, define **the target query workload** and its frequencies.

### 2.1. Sample query suite

| ID | Query or operation | Primary inputs | Output | Illustrative share |
| --- | --- | --- | --- | ---: |
| **Q1** | Fetch **20 newest orders** of one customer in a tenant | `tenantId`, `customerId` | Order ID, created time, status, total | 55% |
| **Q2** | View **details of one order** | `tenantId`, `orderId` | Order header and line items | 20% |
| **Q3** | Fetch **20 oldest PENDING orders** in a tenant | `tenantId`, status | Orders sorted by creation time ascending | 10% |
| **Q4** | Transition order status from PENDING to PAID | `tenantId`, `orderId`, expected status | Update result, new version | 12% |
| **Q5** | Daily revenue report per tenant | Date range, tenant | Eligible total amount and order count | 3% |

Shares in this table **are practice assumptions**, not measurements of a real system. They sum to 100% for visualizing a workload mix. Real systems must measure live traffic, batch schedules, background jobs, read/write ratios, and peak bursts instead of picking neat percentages.

### 2.2. Document the full contract of each query

A title like "get customer orders" is insufficient. For **Q1**, the contract must specify:

- Read strictly within **the current tenant**, preventing cross-tenant leakage.
- Filter an exact **single `customerId`**; return an empty list if nonexistent.
- Sort **`createdAt` descending**, using `_id` descending as a **tie-breaker** when orders share timestamps.
- Limit to 20 orders. Do not return thousands of historical orders.
- Output **order metadata** only; line items are not needed.
- Must reads reflect status updates **immediately after write**, or is a few seconds of lag acceptable?

That last question is vital. Two options may match on order sets yet differ on consistency guarantees. Returning stale data cannot count as equivalent if business rules require immediate *read-your-writes*.

For **Q3**, define precisely whether "oldest" means creation time, time moved to `PENDING`, or processing deadline. If two teams use two different definitions, comparing speeds is meaningless because they return **two different answers**.

### 2.3. Acceptance criteria

For instance, a team might set **hypothetical targets** like:

| Operation | Illustrative target | Inviolable constraint |
| --- | --- | --- |
| Q1 | p95 ≤ 100 ms at target test load | Exact 20 newest orders, zero cross-tenant mix |
| Q2 | p95 ≤ 150 ms | Exact details, accurate total amount |
| Q3 | p95 ≤ 200 ms | Accurate status and ordering |
| Q4 | p95 ≤ 120 ms | No duplicate status transitions, no stale-version reads |
| Q5 | Completes before report deadline | Accurate totals with explicit data cut-off |

These thresholds are **examples of how to write SLOs**, not MongoDB guarantees or universal app recommendations. In real tests, record measurement conditions: tenant count, record count, concurrency, hardware, database config, caching, and network.

## 3. Representative data: what makes tests trustworthy

"Representative data" does not merely mean generating lots of documents. The dataset must capture **characteristics that alter query behavior**.

### 3.1. Data dimensions to understand

| Data dimension | Example | Why it affects the model |
| --- | --- | --- |
| **Cardinality** | 3 tenants, 600 customers, 12,000 orders | Affects dataset and index sizes |
| **Distribution skew** | 1% of customers generate 30% of orders | Can create hot keys/partitions or huge documents/arrays |
| **Time distribution** | Orders spike in peak hours; multi-month history | Affects time indexes and recent-window queries |
| **Document size** | 1–5 lines normal; wholesale orders have 2,000 lines | Affects payload reads, embedding, and doc limits |
| **Filter selectivity** | 5% PENDING, 95% processed | Affects index-filtering efficiency |
| **Read/write ratio** | 8 reads per 1 write, with bursts | Affects indexes and duplicated views |
| **Edge values** | Orders missing customer, null status, duplicate timestamps | Exposes correctness, sort, and pagination bugs |
| **Per-tenant partitioning** | One tenant orders-of-magnitude larger than others | Tests isolation, limits, and load balance |
| **Churn / mutability** | Status flips multiple times per minute | Exposes view sync lag and race conditions |

Uniformly random datasets are usually **inadequate** for systems with power users, huge enterprise tenants, or noisy devices.

### 3.2. Three dataset types to combine

1. **Small functional dataset with known ground truth:** a handful of documents covering empty sets, colliding timestamps, missing records, and multiple tenants. Goal: verify **correctness**.
2. **Medium-scale representative dataset:** matches production ratios, array-length distributions, selectivity, skew, and sizes. Goal: inspect indexes and performance.
3. **Extreme / stress dataset:** largest tenant, one super-hot customer, high-line-count orders, concurrent bursts, and documents nearing engine limits. Goal: uncover **design ceilings**.

Tests using production data must mask or strip sensitive fields, hold proper authorization, and preserve essential statistical traits. Synthetic data built with realistic distributions is ideal when production data cannot leave its environment.

## 4. Two design options to validate head-to-head

Take the same order domain and **source of truth** to isolate the trade-off between fast reads and maintaining derived data.

### Option A: read the orders collection directly

Each order lives in `orders_baseline` with ID, tenant, customer, status, timestamp, total amount, and line items.

~~~json
{
  "_id": "ORD-00000004",
  "tenantId": "T02",
  "customerId": "C001",
  "status": "SHIPPED",
  "createdAt": "2026-10-01T00:04:00Z",
  "totalAmount": 70000,
  "items": [
    { "sku": "SKU-0001", "quantity": 2, "unitPrice": 10000 },
    { "sku": "SKU-0002", "quantity": 1, "unitPrice": 20000 },
    { "sku": "SKU-0003", "quantity": 1, "unitPrice": 30000 }
  ]
}
~~~

Values merely illustrate structure and do not necessarily match every record generated by the seed script below.

Q1 queries:

~~~javascript
db.orders_baseline
  .find({ tenantId: "T02", customerId: "C001" })
  .sort({ createdAt: -1, _id: -1 })
  .limit(20);
~~~

To support this path, the model needs fitting indexes on tenant, customer, and sort keys. Q3 needs a path by **tenant + status + time**. One index does not necessarily optimize both.

### Option B: orders collection + dedicated read model for Q1

Option B still stores **all canonical orders** in `orders_candidate`, identical to A. In addition, it maintains `customer_recent` holding **metadata of the 20 newest orders** per customer within a tenant.

~~~json
{
  "_id": "T02|C001",
  "tenantId": "T02",
  "customerId": "C001",
  "recentOrders": [
    {
      "_id": "ORD-00000004",
      "createdAt": "2026-10-01T00:04:00Z",
      "status": "SHIPPED",
      "totalAmount": 70000
    }
  ]
}
~~~

The array illustrates shape; in practice it holds up to 20 elements. It is a **materialized read model**—a compact copy shaped specifically for Q1's access path.

~~~text
Option A
    ┌─────────────────┐
    │ orders_baseline │
    └────────┬────────┘
             ├── Q1: index (tenant, customer, time)
             ├── Q2: lookup by orderId
             ├── Q3: index (tenant, status, time)
             ├── Q4: single-document update
             └── Q5: multi-order scan/aggregation

Option B
    ┌─────────────────┐       ┌──────────────────┐
    │ orders_candidate│──────▶│ customer_recent  │
    └────────┬────────┘       └─────────┬────────┘
             │                          └── Q1: lookup by _id
             ├── Q2: lookup by orderId
             ├── Q3: index (tenant, status, time)
             ├── Q4: update source + related view
             └── Q5: multi-order scan/aggregation
~~~

Option B **does not serve Q2, Q3, or Q5** from `customer_recent`. The view serves Q1 only. If Q1 dominates the workload, the view may help; if statuses churn constantly, view-sync cost can make B less attractive.

These two options illustrate a key lesson: **a query-driven model is sometimes an auxiliary structure speeding up one read path** in exchange for managing consistency and storage. Never assume denormalization is free.

## 5. Setting up the MongoDB experimental environment

The following examples use `mongosh` and a dedicated database named `nosql_query_validation_lab`. You need permissions to create collections, build indexes, and read stats on a test MongoDB instance.

The script **drops three fixed test collections** before recreating them. Never reuse those collection names for real data, and never run in production.

Dataset details:

- **12,000 orders**, 1–5 line items each.
- **3 tenants**: `T01`, `T02`, `T03`.
- **200 possible customer IDs per tenant**.
- A slice of orders concentrated on **customer `C001`** to simulate a power buyer.
- Timestamps spaced by minute across a synthetic range.
- Reproducible `PENDING`, `PAID`, or `SHIPPED` statuses.

Note: this is **synthetic data with intentional skew**, not yet a substitute for production telemetry. In real systems, tune seeds to observed histograms and cardinalities.

### 5.1. Generate deterministic data without random noise

Run in `mongosh`:

~~~javascript
const lab = db.getSiblingDB("nosql_query_validation_lab");

[
  "orders_baseline",
  "orders_candidate",
  "customer_recent"
].forEach(name => lab.getCollection(name).drop());

const N = 12000;
const orders = [];

for (let i = 1; i <= N; i++) {
  const tenantId = "T" + String((i % 3) + 1).padStart(2, "0");

  // Roughly 1/4 of orders concentrate on C001.
  const customerNo = i % 4 === 0
    ? 1
    : ((i * 37) % 199) + 2;

  const customerId = "C" + String(customerNo).padStart(3, "0");

  const items = Array.from({ length: 1 + (i % 5) }, (_, j) => ({
    sku: "SKU-" + String((i + j * 7) % 1000).padStart(4, "0"),
    quantity: j === 0 ? 2 : 1,
    unitPrice: (j + 1) * 10000
  }));

  const totalAmount = items.reduce(
    (sum, item) => sum + item.quantity * item.unitPrice,
    0
  );

  orders.push({
    _id: "ORD-" + String(i).padStart(8, "0"),
    tenantId,
    customerId,
    status: i % 7 === 0 ? "PENDING"
      : i % 7 === 1 ? "PAID"
      : "SHIPPED",
    createdAt: new Date(Date.UTC(2026, 9, 1) + i * 60000),
    totalAmount,
    items
  });
}

lab.orders_baseline.insertMany(orders);
lab.orders_candidate.insertMany(orders);

print("baseline =", lab.orders_baseline.countDocuments({}));
print("candidate =", lab.orders_candidate.countDocuments({}));
~~~

Both collections are seeded from **the exact same order list**. Expected counts are 12,000 and 12,000 upon success.

Do not conclude Model B is better just yet while both canonical collections match: differences emerge once we **add and maintain `customer_recent`**.

### 5.2. Build the read model for each customer's 20 newest orders

~~~javascript
const groups = new Map();

for (const order of orders) {
  const key = order.tenantId + "|" + order.customerId;

  if (!groups.has(key)) {
    groups.set(key, {
      _id: key,
      tenantId: order.tenantId,
      customerId: order.customerId,
      recentOrders: []
    });
  }

  groups.get(key).recentOrders.push({
    _id: order._id,
    createdAt: order.createdAt,
    status: order.status,
    totalAmount: order.totalAmount
  });
}

const summaries = Array.from(groups.values());

for (const summary of summaries) {
  summary.recentOrders.sort((a, b) =>
    b.createdAt - a.createdAt ||
    b._id.localeCompare(a._id)
  );

  summary.recentOrders = summary.recentOrders.slice(0, 20);
}

if (summaries.length > 0) {
  lab.customer_recent.insertMany(summaries);
}

print("summary documents =", lab.customer_recent.countDocuments({}));
~~~

Building the view here is a **one-time backfill**. In live systems, new orders and status changes must also sync to the view; later sections test write costs and stale-read risks.

The view caps at **20 orders**, preventing unbounded array growth. Even if a customer places 500,000 orders, the view stays size-bounded while the canonical collection holds full history for deep pagination.

### 5.3. Create indexes per the query suite

~~~javascript
for (const name of ["orders_baseline", "orders_candidate"]) {
  const collection = lab.getCollection(name);

  // Q1: filter tenant and customer, sort newest orders first.
  collection.createIndex({
    tenantId: 1,
    customerId: 1,
    createdAt: -1,
    _id: -1
  });

  // Q3: filter tenant + status, fetch oldest orders first.
  collection.createIndex({
    tenantId: 1,
    status: 1,
    createdAt: 1,
    _id: 1
  });
}

// customer_recent already has the default unique index on _id.
~~~

In MongoDB, standard collections carry a default `_id` index. Options A and B get **identical indexes on the orders collections** to avoid unfair comparisons where one side has an index and the other lacks it. Option B pays **extra storage and update cost for `customer_recent`**.

Compound index guidelines:

- Equality-filtered fields (`tenantId`, `customerId`) generally precede sort/range fields.
- Ordering `createdAt: -1, _id: -1` supports deterministic tie-broken sorting.
- An index built for Q1 does not automatically optimize Q3, since Q3 filters by `status` instead of `customerId`.
- Never index every field combination: each index increases write, memory, and disk overhead.

In Cassandra or wide-column stores, the problem is similar yet design focuses on **partition keys, clustering columns, and query-specific tables** rather than expecting secondary indexes to solve everything. Never copy MongoDB syntax directly into wide-column stores.

## 6. Verify Q1 correctness before measuring speed

**Q1:** within tenant `T01`, fetch the 20 newest orders of customer `C001`, returning ID, timestamp, status, and total amount.

### 6.1. Direct read in Option A

~~~javascript
function listRecentFromOrders(tenantId, customerId) {
  return lab.orders_baseline.find(
    { tenantId, customerId },
    { _id: 1, createdAt: 1, status: 1, totalAmount: 1 }
  )
    .sort({ createdAt: -1, _id: -1 })
    .limit(20)
    .toArray();
}

const q1A = listRecentFromOrders("T01", "C001");

print("Q1 A rows =", q1A.length);
~~~

### 6.2. Materialized view read in Option B

~~~javascript
function listRecentFromView(tenantId, customerId) {
  const key = tenantId + "|" + customerId;

  const summary = lab.customer_recent.findOne(
    { _id: key },
    { recentOrders: 1 }
  );

  return summary === null ? [] : summary.recentOrders;
}

const q1B = listRecentFromView("T01", "C001");

print("Q1 B rows =", q1B.length);
~~~

In Option A, the database filters and sorts over the orders collection. In B, it fetches one view document by `_id` and returns the pre-shaped 20-element array.

### 6.3. Compare business results via canonical normalization

Two read paths can return documents with **different key orders** while still being business-equivalent. Normalize fields before comparing rather than comparing raw JSON strings.

~~~javascript
function normalizeRecent(rows) {
  return rows.map(row => ({
    id: row._id,
    createdAt: new Date(row.createdAt).toISOString(),
    status: row.status,
    totalAmount: row.totalAmount
  }));
}

const same = JSON.stringify(normalizeRecent(q1A)) ===
  JSON.stringify(normalizeRecent(q1B));

print("Q1 result equivalent =", same);
~~~

If seeding and view creation succeeded, **expected output is `true`**. Never cite a benchmark whose outputs are wrong to claim a model is faster.

Also test additional cases:

- Regular customer with fewer than 20 orders.
- Very active customer with more than 20 orders.
- Nonexistent customer returning an empty list.
- Another tenant sharing customer ID `C001`, ensuring zero cross-tenant leakage.
- Orders with identical `createdAt`; both models must apply the same `_id` tie-breaker.
- Newly updated status or newly created order: has the view caught up to the source?

For instance, the current seed lacks duplicate timestamps because orders are spaced 1 minute apart. **Supplemental functional tests** should inject deliberate timestamp collisions to prove deterministic sorting.

## 7. Verify Q2: viewing single order details

**Q2:** read order `ORD-00000004` of tenant `T02`, including its line items.

~~~javascript
function loadOrderA(tenantId, orderId) {
  return lab.orders_baseline.findOne({
    _id: orderId,
    tenantId
  });
}

function loadOrderB(tenantId, orderId) {
  return lab.orders_candidate.findOne({
    _id: orderId,
    tenantId
  });
}

const orderA = loadOrderA("T02", "ORD-00000004");
const orderB = loadOrderB("T02", "ORD-00000004");

print("A found =", orderA !== null);
print("B found =", orderB !== null);
print("Same detail =", EJSON.stringify(orderA) === EJSON.stringify(orderB));
~~~

Both canonical collections hold identical data, so right after seeding outputs match. Q2 **gains no read benefit from the view** in Option B: the view holds only metadata of the 20 newest orders, not full `items`.

This proves a read model built for **one query** does not automatically speed up other queries. When totaling Option B's cost, still include the view's storage and sync overhead even though Q2 never touches it.

If `orderId` could collide across tenants, keys must distinguish tenants; in this script `_id` is globally unique across the dataset, while `tenantId` still enforces the access-control boundary.

## 8. Verify Q3: oldest PENDING orders per tenant

**Q3:** fetch the 20 oldest `PENDING` orders in tenant `T01`.

~~~javascript
function pendingOrders(collection) {
  return collection.find(
    {
      tenantId: "T01",
      status: "PENDING"
    },
    {
      _id: 1,
      createdAt: 1,
      status: 1,
      totalAmount: 1
    }
  )
    .sort({ createdAt: 1, _id: 1 })
    .limit(20)
    .toArray();
}

const q3A = pendingOrders(lab.orders_baseline);
const q3B = pendingOrders(lab.orders_candidate);

print(
  "Q3 result equivalent =",
  EJSON.stringify(q3A) === EJSON.stringify(q3B)
);
~~~

Index `{ tenantId: 1, status: 1, createdAt: 1, _id: 1 }` was created for this query. An index only delivers gains when **query predicates and real data statistics** align, so inspect the execution plan rather than assuming speed.

Test both datasets with **very few `PENDING` orders** and datasets where **most orders are `PENDING`**, since status selectivity changes cost. If business needs shift to fetching all `PENDING` orders system-wide rather than per tenant, index and partitioning layouts may also change.

## 9. Verify Q4: fast reads must not sacrifice consistency

**Q4:** transition an order from `PENDING` to `PAID`. In Option A, the change updates one order document; in Option B, status is also duplicated in `customer_recent` if the order sits among the 20 newest.

### 9.1. Conditional update on canonical document

In Option A:

~~~javascript
const updateA = lab.orders_baseline.updateOne(
  {
    _id: "ORD-00000007",
    tenantId: "T02",
    status: "PENDING"
  },
  {
    $set: { status: "PAID" }
  }
);

printjson(updateA);
~~~

Because `7 % 7 = 0`, `ORD-00000007` was seeded as `PENDING`. Because `7 % 3 = 1`, its tenant is `T02`. The filter checks expected status to prevent re-transitioning an already-`PAID` order.

This is a **single-document update**. If you also need status-change history, payment guards, or external event emission, consistency scope expands beyond one update.

### 9.2. With a read model, one change must reflect in two places

Option B must maintain:

~~~text
orders_candidate[ORD-00000007].status
                 |
                 +----> customer_recent[T02|customerId]
                        recentOrders[].status (if order is in top 20)
~~~

Updating only `orders_candidate` lets Q2 and Q3 return the new status while Q1 returns the stale status from the view.

Two main choices, depending on requirements:

- **Tight synchronous sync:** update source and view inside a DBMS-supported transaction, or use a design preserving constraints without two separate records.
- **Eventual consistency:** update source first; emit events/CDC to update the view and document Q1 lag explicitly. Handle retries, out-of-order events, and periodic reconciliation.

The snippet below illustrates a **two-document transaction**. Run it only on MongoDB deployments supporting transactions (such as a replica set); handle transient errors and uncertain commit outcomes using driver retry strategies in production apps.

~~~javascript
const orderId = "ORD-00000007";
const tenantId = "T02";
const customerId = "C" + String((7 * 37) % 199 + 2).padStart(3, "0");
const summaryId = tenantId + "|" + customerId;

const session = lab.getMongo().startSession();

try {
  session.startTransaction();

  const tx = session.getDatabase("nosql_query_validation_lab");

  const result = tx.orders_candidate.updateOne(
    {
      _id: orderId,
      tenantId,
      status: "PENDING"
    },
    {
      $set: { status: "PAID" }
    }
  );

  if (result.matchedCount !== 1) {
    throw new Error("Status already changed or order does not exist");
  }

  // If the order is in the 20 newest, update the copied status.
  // If absent from the view, updateOne makes no changes.
  tx.customer_recent.updateOne(
    { _id: summaryId },
    {
      $set: {
        "recentOrders.$[entry].status": "PAID"
      }
    },
    {
      arrayFilters: [
        { "entry._id": orderId }
      ]
    }
  );

  session.commitTransaction();
} catch (error) {
  session.abortTransaction();
  throw error;
} finally {
  session.endSession();
}
~~~

This merely **illustrates transaction boundaries**, not a complete production transaction module. Orders outside the top 20 do not touch this view; however, if the app maintains other copies, they must enter the sync rules too.

More importantly, **creating a new order** pushes an older order out of the top 20. Updating the view on inserts must maintain sort order, the 20-item cap, and concurrent writes—you cannot simply `$push` unboundedly. That is an ownership cost of Model B that read-only Q1 benchmarks miss completely.

### 9.3. Distinguish correctness by consistency contract

If Q1 must show `PAID` **immediately after Q4 completes**, any test reading a lagging view fails the contract. If the product accepts sync lag under 5 seconds, validation must **measure the sync-lag distribution** and stale-read rate rather than only Q1 speed.

Never compare latency of Model A returning fresh data against Model B returning stale data without explicitly stating that difference.

## 10. Inspecting execution plans: is the index actually used?

Creating an index does not prove queries always use it optimally. In MongoDB, use `explain("executionStats")` to inspect the access path and examined counts.

### Q1 in Option A

~~~javascript
printjson(
  lab.orders_baseline.find(
    { tenantId: "T01", customerId: "C001" },
    { _id: 1, createdAt: 1, status: 1, totalAmount: 1 }
  )
    .sort({ createdAt: -1, _id: -1 })
    .limit(20)
    .explain("executionStats")
);
~~~

### Q1 in Option B

~~~javascript
printjson(
  lab.customer_recent
    .find({ _id: "T01|C001" })
    .explain("executionStats")
);
~~~

### Q3 in both options

~~~javascript
printjson(
  lab.orders_baseline.find({
    tenantId: "T01",
    status: "PENDING"
  })
    .sort({ createdAt: 1, _id: 1 })
    .limit(20)
    .explain("executionStats")
);

printjson(
  lab.orders_candidate.find({
    tenantId: "T01",
    status: "PENDING"
  })
    .sort({ createdAt: 1, _id: 1 })
    .limit(20)
    .explain("executionStats")
);
~~~

Commonly useful fields:

| Metric | Meaning | Proper interpretation |
| --- | --- | --- |
| `nReturned` | Documents returned | Count alone doesn't prove efficiency |
| `totalKeysExamined` | Index entries scanned | An index can still examine too many keys |
| `totalDocsExamined` | Documents fetched/examined | Compare to `nReturned` to spot broad scans |
| `executionTimeMillis` | Time inside `explain` context | Not equal to end-user API latency |
| `winningPlan` | Chosen execution plan | Shape varies by version/engine |
| `SORT` / `COLLSCAN` | Explicit sort stage or collection scan | Inspect data and query to diagnose cause |

A query returning 20 orders while examining 500,000 documents signals **revisiting indexes, field order, partitioning, or data model**. Conversely, low `totalDocsExamined` alone does not guarantee low latency if documents are huge or requests fan out across nodes.

**An execution plan is evidence of how the engine accesses data**, not proof of all production load characteristics.

## 11. Measure end-to-end operation latency instead of a single command

If a business operation needs two reads, benchmarking only the first read skews results. Measure **the full operation producing identical output** and validate its results.

### 11.1. Simple timing helper in mongosh

~~~javascript
function bench(label, operation, keys, rounds = 5) {
  // Warm-up: reduce cold-start bias on initial executions.
  for (const key of keys.slice(0, 20)) operation(key);

  const elapsedMs = [];

  for (let round = 0; round < rounds; round++) {
    const begin = Date.now();

    for (const key of keys) {
      operation(key);
    }

    elapsedMs.push(Date.now() - begin);
  }

  printjson({
    label,
    requestsPerRound: keys.length,
    elapsedMsPerRound: elapsedMs
  });
}

// Key set covers both heavy and typical customers.
const customers = ["C001", "C002", "C015", "C050", "C100", "C200"];

bench(
  "Q1 baseline",
  customerId => listRecentFromOrders("T01", customerId),
  customers,
  5
);

bench(
  "Q1 view",
  customerId => listRecentFromView("T01", customerId),
  customers,
  5
);
~~~

This is an **illustrative measurement pattern**, not a production-grade benchmark:

- `Date.now()` has coarse resolution.
- Calls run **sequentially** inside `mongosh`, simulating zero concurrency.
- 6 customers are far too few to infer full system latency distributions.
- Later rounds may benefit from warm cache left by earlier rounds.
- Milliseconds include JavaScript, shell, and network overhead.

For production validation, drive load from the application tier using properly pooled drivers, **interleave A/B order**, sweep concurrency levels, collect p50/p95/p99, record throughput/error rates, and repeat multiple times.

### 11.2. Why are p95/p99 percentiles needed?

Suppose 99 requests finish in 20 ms, yet the 100th takes 2,000 ms. Averages hide tail slowdowns completely.

Key metrics:

- **p50:** median; half of requests finish no slower than this.
- **p95:** 95% of requests finish no slower than this.
- **p99:** exposes tail behavior, crucial for stability-sensitive APIs.
- **Error / timeout rate:** failed or timed-out requests; never filter out failures to make numbers look prettier.

Standardize percentile calculation (window, interpolation method, per-endpoint aggregation) across runs to keep comparisons valid.

## 12. Verify data size and storage cost

Model B adds a view collection, incurring storage and index costs on top of the canonical collection.

~~~javascript
function collectionSize(name) {
  const stats = lab.getCollection(name).stats();

  return {
    collection: name,
    count: stats.count,
    logicalSizeBytes: stats.size,
    storageSizeBytes: stats.storageSize,
    indexSizeBytes: stats.totalIndexSize
  };
}

printjson(collectionSize("orders_baseline"));
printjson(collectionSize("orders_candidate"));
printjson(collectionSize("customer_recent"));
~~~

When totaling Model B's cost, add **`orders_candidate` + `customer_recent`** and their indexes. `storageSize` also reflects compression, allocation, fragmentation, and storage-engine overhead; never guess disk usage from document count alone.

In distributed systems, also include:

- **Replication factor** and replication traffic.
- Shard/partition balance and data-movement cost.
- Backups, retention, logs, index RAM, and cache footprint.
- Backfill cost when expanding read models or changing schemas.
- Sync compute cost whenever the source changes.

A compact view can pay off if it cuts Q1 CPU and latency sharply, yet "compact" must be confirmed on real distributions—especially when customer metadata grows or tenant counts climb.

## 13. Check distributions: one average query is not enough

In the seeded data, `C001` receives a large share of orders. This intentionally injects **skew** to expose heavy-customer behavior.

### 13.1. Count orders per customer

~~~javascript
printjson(
  lab.orders_baseline.aggregate([
    {
      $group: {
        _id: {
          tenantId: "$tenantId",
          customerId: "$customerId"
        },
        orderCount: { $sum: 1 }
      }
    },
    { $sort: { orderCount: -1 } },
    { $limit: 10 }
  ]).toArray()
);
~~~

Heavy-order customers can cause:

- Q1 baseline needing solid indexes to avoid scanning long histories.
- If **all orders are embedded inside a customer document**, hot-customer documents blow up and suffer contention.
- If `customerId` is a **partition key** in a wide-column store, a few keys concentrate huge data or traffic.
- A read model holding **only 20 orders** does not grow unboundedly with order count, yet updating it for a super-hot customer concentrates writes.

**Distribution skew is a validation requirement**, not merely a statistical quirk. A partitioning scheme that looks balanced on uniform data can skew severely in production.

### 13.2. Simulate and measure across multiple scales

Do not stop at N = 12,000. Plan runs across scaling tiers—such as 10k, 100k, and 1M orders—where test resources permit and growth forecasts warrant.

Never assume latency scales linearly with document count. B-tree indexes, caches, shards, file sizes, concurrency, and skew create **phase transitions** once working sets exceed RAM or a partition turns hot.

Besides total record count, scale individual dimensions independently:

- **Max orders per customer**, keeping total orders fixed.
- **Tenant count** and imbalance between giant and tiny tenants.
- **Line items per order**, testing document/payload ceilings.
- **Dominant status share**, stressing status-filtered indexes.
- **Q4 update rate**, stressing read models under write load.
- **Historical depth**, stressing pagination and time-range queries.

This isolates **root causes of slowdowns** rather than guessing from one aggregate metric.

## 14. Validate concurrent updates and mid-flight failures

A model that works for a single user rarely suffices under concurrent requests.

### 14.1. Scenarios to simulate

| Scenario | Risk |
| --- | --- |
| Two requests flip an order PENDING → PAID simultaneously | Double writes, duplicate events, or double charging |
| A request updates status while view backfills | View overwrites newer state with stale snapshot |
| A new order arrives while updating top 20 | Misordering, lost new order, or exceeding 20 elements |
| Source transaction commits yet client times out | Client retry triggers duplicate actions |
| Consumer receives event v14 before v13 | View regresses to older state |
| Different tenant submits identical order ID | Cross-tenant data corruption if keys lack tenant scope |
| View-sync worker stalls for several minutes | Q1 serves stale data without fallback/staleness policy |

### 14.2. Source-of-truth and versioning model

With an asynchronous read model, enforce rules like:

~~~text
orders_candidate (source of truth)
    |
    +-- write changes with ordered version/sequence
    |
    +-- emit reliable events (outbox/CDC or equivalent)
             |
             v
       projection worker
             |
             +-- apply events idempotently
             +-- ignore stale versions
             +-- update customer_recent
             +-- persist watermark/processing state
~~~

Example event:

~~~json
{
  "eventId": "evt-000001",
  "tenantId": "T02",
  "orderId": "ORD-00000007",
  "sourceVersion": 2,
  "type": "ORDER_STATUS_CHANGED",
  "status": "PAID",
  "occurredAt": "2026-11-14T08:00:00Z"
}
~~~

**No transaction automatically spans every external system and service.** Even when a database supports multi-document transactions, syncing across message brokers, caches, or search indexes still requires retries, idempotency, lag monitoring, and reconciliation.

If the view may lag, **measure lag seconds** and stale-read rate under target load. If the view must reflect updates immediately, validate that guarantee under concurrent writes and failures—not just in a sequential script.

### 14.3. Deletions and historical mutations

When an order is cancelled/deleted or changes `customerId` (if business rules permit), define:

- Does the old customer's view drop the order?
- How is the new customer's view rebuilt?
- When a top-20 order is removed, does the 21st order backfill into top 20?
- Can an earlier backfill run resurrect a deleted order in the view?

Updating one array element does not cover every mutation. Often, **recomputing the top 20 from the source by `customerId`** or using an ordered, rebuildable projection mechanism is simpler and far more reliable.

## 15. Validate pagination and deterministic ordering

Small test sets easily hide pagination bugs, whereas production systems span months of data.

### 15.1. Do not sort by `createdAt` alone

If two orders share `createdAt`, sorting by timestamp alone produces indeterminate order. Add `_id` as tie-breaker:

~~~javascript
lab.orders_baseline.find({
  tenantId: "T01",
  customerId: "C001"
})
  .sort({ createdAt: -1, _id: -1 })
  .limit(20);
~~~

For cursor pagination, pass both (`createdAt`, `_id`) from the final record and filter "older" records cleanly in descending tuple order:

~~~javascript
// lastCreatedAt and lastId taken from the last item of the previous page.
const lastCreatedAt = new Date("2026-10-03T12:00:00Z");
const lastId = "ORD-00003000";

lab.orders_baseline.find({
  tenantId: "T01",
  customerId: "C001",
  $or: [
    { createdAt: { $lt: lastCreatedAt } },
    {
      createdAt: lastCreatedAt,
      _id: { $lt: lastId }
    }
  ]
})
  .sort({ createdAt: -1, _id: -1 })
  .limit(20)
  .toArray();
~~~

These cursor values are **illustrative**, not guaranteed to match a specific seeded page boundary. Real systems construct cursor tokens from returned results and validate their integrity.

### 15.2. Offset vs. keyset pagination

`skip(N)` may walk through huge record counts to reach deep pages. Keyset pagination avoids deep-offset costs in many workloads, yet still must handle concurrent mutations across pages and snapshot expectations.

A view keeping only the 20 newest orders **cannot serve full historical pagination**. You must fall back to the canonical collection; never validate a model on Q1 top-20 alone and assume it also handles multi-million-row history.

## 16. Q5: analytical queries may demand a separate data path

**Q5:** sum revenue of `PAID` and `SHIPPED` orders by day and tenant over a date range.

Example aggregation:

~~~javascript
const start = new Date("2026-10-01T00:00:00Z");
const end = new Date("2026-11-01T00:00:00Z");

lab.orders_baseline.aggregate([
  {
    $match: {
      createdAt: { $gte: start, $lt: end },
      status: { $in: ["PAID", "SHIPPED"] }
    }
  },
  {
    $group: {
      _id: {
        tenantId: "$tenantId",
        day: {
          $dateToString: {
            format: "%Y-%m-%d",
            date: "$createdAt",
            timezone: "UTC"
          }
        }
      },
      orderCount: { $sum: 1 },
      revenue: { $sum: "$totalAmount" }
    }
  },
  { $sort: { "_id.tenantId": 1, "_id.day": 1 } }
]).toArray();
~~~

This query scans/aggregates many orders and **gets zero speedup from `customer_recent`**. Depending on scale, it may need its own index, controlled pre-aggregation, or an OLAP pipeline.

Clarify **revenue definitions**: in real systems, "shipped", "paid", "refunded", and "cancelled" follow strict accounting rules. Benchmarking an accurate query against the wrong revenue rule still fails the application model.

**Never force one collection or one index to optimize every query.** Validation should surface queries whose load profiles differ enough to justify dedicated read models or data stores.

## 17. Wide-column NoSQL case: validating keys and partitions

Although hands-on code used MongoDB, the same validation method applies to Cassandra, Bigtable, and other wide-column engines.

Suppose a table stores device events:

~~~sql
CREATE TABLE readings_by_device_day (
    device_id text,
    event_day date,
    observed_at timestamp,
    event_id uuid,
    value double,
    PRIMARY KEY ((device_id, event_day), observed_at, event_id)
);
~~~

Target query:

~~~sql
SELECT observed_at, value
FROM readings_by_device_day
WHERE device_id = 'sensor-42'
  AND event_day = '2026-11-14'
  AND observed_at >= '2026-11-14T08:00:00Z'
  AND observed_at <  '2026-11-14T09:00:00Z';
~~~

What must be validated?

- **Correctness:** reading count in range, timestamp collision handling, and late-arriving events.
- **Partition size:** rows per device per day, and how big a "hot" device partition gets.
- **Key distribution:** which devices emit far above average?
- **Read path:** how many partitions does a multi-day query touch; are region-wide queries needed?
- **Compaction / tombstones / TTL:** how do history and expirations affect performance?
- **Consistency level and replication:** do reads/writes meet consistency and availability rules?

Partitioning by `deviceId + day` works nicely for "one device's history in one day", yet does not automatically suit "average across all devices over 90 days". If the second query matters, design a separate data path and validate **both**.

The common thread: **the query suite determines the model**, while representative data exposes flawed assumptions about cardinality and skew.

## 18. Designing reproducible load tests

A results table only holds value when others know **what was measured under which conditions**.

### 18.1. Test environment profile

Record:

| Detail | What to document |
| --- | --- |
| Database and version | Exact MongoDB version, storage engine |
| Hardware | CPU, RAM, disk type, network bandwidth |
| Topology | Single node, replica set, sharded cluster |
| Configuration | Read/write concern, connection pools, caches |
| Dataset | Document counts, tenant counts, customer skew, sizes |
| Indexes | Names, fields, key order, and index sizes |
| Workload | Concurrent clients, target RPS, Q1–Q5 mix |
| Environment | Background tasks, index builds, backups, network latency |
| Measurement | Tooling, warm-up time, test duration, repetitions |
| Correctness | Result verification rules and error rates |

If topology or concurrency changes between two runs, latency numbers **are no longer a direct comparison of data models alone**.

### 18.2. Separate test layers

1. **Functional correctness:** A and B match, covering edge cases and updates.
2. **Single-request plan inspection:** `explain` to check indexes, scans, sorts, and data examined.
3. **Read latency under load:** measure Q1/Q2/Q3 across concurrent clients (p50/p95/p99).
4. **Write latency and correctness:** measure Q4, view-sync cost, retries, duplicates/staleness.
5. **Mixed workload:** match Q1–Q5 ratios; avoid read-only benchmarks for write-heavy production apps.
6. **Soak / stress:** sustain load long enough to observe caching, compaction, replication, growth, and errors.
7. **Scale-out / failure:** test hot tenants, node loss, rebalancing, or slow networks if in operational scope.

Never substitute a single `explain` for a load test, and never run load tests without verifying result correctness.

### 18.3. Controlled experiments

To compare A and B, vary **one primary design group** at a time:

~~~text
Experiment 1:
  A = canonical orders + Q1/Q3 indexes
  B = same canonical orders + same indexes + customer_recent
  Question: do Q1 gains justify view storage and update cost?

Experiment 2:
  Hold A fixed
  Swap Q1 index for another design
  Question: how do query plans and index costs change?

Experiment 3:
  Hold schema and indexes fixed
  Increase hot-customer skew
  Question: how do tail latency and contention respond?
~~~

Changing schema, indexes, hardware, dataset size, and connection pools simultaneously makes it impossible to tell **which factor caused the difference**.

## 19. Building a decision table after measurement

After running experiments, fill out a table like this; result cells **must come from observed runs**, never using illustrative numbers as fake observations.

| Criterion | A: canonical collection | B: canonical + recent view | Conclusion to prove |
| --- | --- | --- | --- |
| Q1 p95/p99 | Measured | Measured | Does the view improve latency enough? |
| Q2 latency | Measured | Measured | Are there side effects on other queries? |
| Q3 index scan | Keys/docs examined | Keys/docs examined | Do both options use the right index? |
| Q4 latency | Measured | Measured | How high is the extra write cost? |
| Q1 stale-data rate | Per contract | Per contract | Does it meet consistency rules? |
| Throughput at target load | Measured | Measured | Does mixed traffic pass? |
| Data and index size | Measured | Total including view | How much does storage grow? |
| Hot customer | Measured | Measured | Does concentrated read/write bottleneck? |
| Operational complexity | Description | Description | Backfills, rebuilds, replays, monitoring |

Adopt a **pre-benchmark decision rule**:

- The model must **pass correctness and authorization constraints** first.
- Critical SLOs must pass at expected load, including p95/p99 and error rates.
- Storage, index, and update complexity costs must fit budgets.
- Between two passing options, prefer the **simpler, easier-to-operate** one unless the other yields clear, decisive gains.

Never pick Model B just for shaving a few milliseconds off Q1 on 12,000 orders if both already beat SLOs comfortably while B adds heavy sync complexity. Conversely, if Q1 dominates traffic and A misses its SLO, B is worth investing in provided consistency is handled cleanly.

## 20. Common mistakes when "validating" models

### Testing only on 100 uniformly distributed documents

Tiny datasets hide broad scans, missing indexes, bloated documents, and hot partitions. Test skew, historical depth, and representative traffic.

### Optimizing rare queries while ignoring critical ones

A nightly report does not always deserve equal priority with a Q1 API called thousands of times/sec. Conversely, a heavy nightly report with a strict deadline still needs its own execution path. **Prioritize by impact**, not engineering novelty.

### Assuming an existing index is automatically used

Query planners pick plans from data statistics. Inspect actual plans and keys/docs examined; never infer efficiency from index names.

### Measuring only successful queries and ignoring timeouts

Error rates, retries, timeouts, and dropped requests are part of the result. Account for all requests and document any valid exclusions.

### Comparing two models returning different outputs

B returns 20 newest orders while A returns 100; B drops items while A returns full arrays; or B returns stale statuses. Latency comparisons are **unfair** when output contracts differ.

### Ignoring write and maintenance costs of duplicate data

Read models speed up reads yet bring backfills, dual updates, sync lag, extra indexes, and orphan risks. Never call a model "faster" from read latency alone on a write-heavy app.

### Benchmarking on an idle local machine and extrapolating linearly

Concurrency, cache pressure, networking, partitions, and I/O create totally different bottlenecks. Test under matching load classes and topologies.

### Using one global average instead of hot/cold cohorts

A tenant with 100× normal load can dictate p99. Slice metrics by tenant, customer-size cohort, query type, and selectivity to pinpoint bottlenecks.

### Changing multiple variables at once

Changing schema, indexes, hardware, and data in the same run makes attributing improvements impossible. Run controlled experiments.

### Failing to state consistency guarantees

An eventually consistent materialized view cannot replace canonical reads when business rules demand immediate visibility of edits. Explicitly define and measure **staleness**.

## 21. Practice exercises

### Exercise 1. Redefining Q1

Initial requirement: "customer orders". Rewrite it as a full contract specifying: tenant scope, result limit, deterministic ordering, field list, and post-update consistency level.

**Hint:** e.g., "Within tenant T, return the 20 newest orders of customer C, sorted `createdAt DESC, _id DESC`, fields `id/status/createdAt/totalAmount`, zero cross-tenant leakage; status updates must become visible within the committed threshold."

### Exercise 2. Representative data

Someone tests a model with 10,000 orders where every customer has 50 orders. Production expects 1% of customers to hold 40% of orders. What property is missing from the test?

**Hint:** missing **skew and power-user cohorts**. Uniform data fails to simulate hot keys, oversized arrays, hot partitions, and concentrated query hotspots.

### Exercise 3. Reading executionStats

Suppose a query returns 20 orders yet reports `totalDocsExamined = 100000`. What can you conclude, and what can you not yet conclude?

**Hint:** the query examines far too many documents for 20 results—revisit filters, indexes, and plans. However, you cannot yet determine root cause or real-world latency without full plans, bytes read, load, dataset shape, and environment details.

### Exercise 4. Read-model correctness

Q4 updates the canonical document to `PAID`, yet Q1 reading the view still shows `PENDING`. When is this a bug, and when is it temporarily acceptable?

**Hint:** it is a bug when the contract mandates read-your-writes. It is acceptable when the product specifies eventual consistency and the view catches up within bounds; even then, measure lag and handle late events.

### Exercise 5. Indexing for two queries

One API filters `tenantId + customerId` sorting `createdAt DESC`; another filters `tenantId + status` sorting `createdAt ASC`. Why shouldn't you assume a single compound index optimizes both?

**Hint:** filter fields and sort directions differ, so field order fitting one query will not fit the other. Design candidate indexes per workload and verify execution plans.

### Exercise 6. Model selection decision

Hypothetical measurements show A meets Q1 and Q2 SLOs at low cost; B improves Q1 slightly yet introduces stale-read risks and requires a projection pipeline. Which model should you choose?

**Hint:** if both pass requirements and Q1's small gain does not justify extra risk/cost, simpler A is usually preferable. Final decisions must rest on agreed acceptance criteria and real measurements.

### Exercise 7. Data scaling

When scaling from 12,000 to 12 million orders while holding 200 customers/tenant fixed, what stops representing real systems in most cases?

**Hint:** each customer accumulates unrealistically huge order counts, distorting customer-to-order cardinality ratios. Scale multiple dimensions realistically: tenants, customers, orders-per-customer distribution, historical span, and traffic—not just multiplying one variable `N`.

### Exercise 8. Designing a complete validation suite

Describe an experiment validating two models on Q1/Q4 with normal and hot customers under mixed read/write load. Output must include:

- Correctness metrics and stale-read rate.
- p50/p95/p99 latency and throughput.
- Documents/keys examined for Q1.
- Total data and index storage.
- Load conditions, test duration, and concurrency.
- A decision rule chosen **before seeing results**.

**Hint:** select B only if Q1 gains are decisive, consistency contracts hold, and total costs stay within accepted bounds.

## 22. Repeatable workflow for a new NoSQL model

When tackling a real problem, apply sequentially:

1. **Gather queries:** list read/write requests, filters, sorts, limits, frequencies, and consistency commitments.
2. **Set criteria:** latency/throughput SLOs, data correctness, storage budget, and operational bounds.
3. **Capture distributions:** cardinality, hot-key ratios, payload sizes, churn rates, and growth trends.
4. **Propose model candidates:** canonical structure, embed/reference, partition keys, indexes, and read models for key queries.
5. **Generate representative data:** share one canonical dataset, inject realistic skew, and cover edge cases.
6. **Verify correctness:** identical inputs must yield identical business results, including auth and updates.
7. **Inspect access paths:** execution plans, scans, indexes, read/write counts, and bytes.
8. **Measure realistic loads:** percentile latencies, throughput, errors, concurrency, view costs, and hotspots.
9. **Stress growth and failures:** large volumes, hot tenants, concurrent writes, sync outages, backfills, and retries.
10. **Make evidence-based decisions:** compare against preset criteria, record trade-offs, and set future revisit triggers.

**Core message:** query-driven design does not end when schemas are written. A model is validated only when **a representative query suite runs accurately, meets targets on realistically distributed data, and stays within acceptable cost and risk bounds**. Rely on queries, data, and measurements as evidence—rather than intuition claiming a document layout, index, or partition "must be fast".
