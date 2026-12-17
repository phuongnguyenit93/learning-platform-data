# Assessing GraphQL Query Limits and Controlled Resource Abuse

A GraphQL API may expose only a single HTTP endpoint `POST /graphql` while letting clients describe **vastly different query structures**. A short query might read three orders; another query, hitting the same URL with a valid token, might open multiple nested lists, repeat fields through aliases, or trigger bursts of calls to databases and downstream services.

The security problem is not just **whether the endpoint works**, but: *who may request which work, how much resource work the system estimates it costs, when limits are enforced, and whether test results prove the guardrails actually hold.*

The lesson **“Assessing GraphQL Query Limits and Controlled Resource Abuse”** belongs to the **API Security** chapter of the **DEVSECOPS_SAST_DAST** module. Following module goals, learners pair **SAST** (Semgrep, CodeQL) to locate configurations, resolvers, and risky data paths with **DAST** (OWASP ZAP or API test clients) to verify deployed behavior. Testing uses **small thresholds, synthetic data, and stop-bounded checks**; it does not require generating resource-exhausting queries or unbounded scans.

> **Core principle:** limits on **depth**, **cost**, **result count**, **request rate**, and **execution time** are distinct defense layers. Evaluate how they combine alongside authorization, task cancellation, and real load observability.

## Learning Objectives

After this lesson, you can:

1. Explain why GraphQL requires resource controls **per operation and resolver**, not solely by URL or HTTP status.
2. Distinguish query depth, complexity/cost, alias count, field count, fragments, batching, pagination, concurrency, and backend fan-out.
3. Estimate the cost of a nested-list query from field weights and list-size caps; recognize assumptions behind the calculation.
4. Describe defensive mechanisms: **schema/argument limits, pre-execution validation, persisted-operation allowlists, rate limiting, timeouts, principal/tenant budgets, DataLoader, and query optimization**.
5. Build a **safe test matrix** covering valid queries, near-threshold/just-over-threshold queries, unauthorized callers, and simulated slow backends.
6. Understand differences between GraphQL validation rejections, resolver errors, HTTP 429, and timeouts; never judge solely by HTTP 200.
7. Triage findings from Semgrep/CodeQL/ZAP, separating resource abuse from authorization flaws or unoptimized DB queries.
8. Integrate limit tests into CI/CD and establish stop conditions when anomalies occur.

## 1. Why Does GraphQL Create Unique Resource Challenges?

In REST, `GET /api/orders/A1` and `GET /api/orders/A1/items` may be two distinct operations. In GraphQL, clients routinely choose **data depth and breadth** within a single document.

Minimal example:

```graphql
query MyOrders {
  orders(first: 2) {
    id
    totalCents
  }
}
```

Against the same endpoint, a client can also select nested fields:

```graphql
query MyOrdersWithItems {
  orders(first: 2) {
    id
    items(first: 2) {
      sku
      priceCents
    }
  }
}
```

The second query **is not inherently dangerous**. Yet it can trigger extra resolver and database work. When schemas expose many lists and chained relationships, CPU, I/O, memory, or downstream service calls can grow significantly.

### 1.1. Request Processing Model

```mermaid
flowchart TD
    A["Client + access token"] --> B["HTTP gateway /graphql"]
    B --> C["Parse document + select operation"]
    C --> D["Validate schema, auth context, and limits"]
    D -- "Exceeds budget / invalid syntax" --> X["Reject before execution"]
    D -- "Valid" --> E["Execute root resolver"]
    E --> F["Child field resolvers / DataLoader"]
    F --> G["DB, cache, message bus, external service"]
    G --> H["Serialize data + GraphQL errors"]
    H --> I["HTTP response + telemetry"]
```

The path from **parse** to **resolver** offers multiple control points:
- Document bytes, node count, and structural complexity.
- Principal and operation permissions.
- Pre-execution estimated cost.
- Maximum pagination item count.
- Deadlines and concurrent task caps.
- Database and downstream service query limits.
- Response/streaming size and backpressure support.

An HTTP-layer limit **does not replace** per-resolver limits.

### 1.2. Impacted Resource Types

| Resource | Consumption path | Symptoms when unguarded |
| --- | --- | --- |
| GraphQL server CPU | Parsing, validation, execution, serialization | Rising latency, saturated CPU |
| Memory | ASTs, contexts, list results, per-request caches | Growing heap, frequent GC |
| Database | Queries/joins, N+1 queries, large sorts/filters | Exhausted connection pools, high DB latency |
| Internal network | Resolver fan-out to microservices | Bursts of RPCs from one request |
| Third-party APIs | Fields calling external partners | Hitting partner quotas/limits, operational billing |
| Message queues | Mutations or fields spawning jobs | Unintended job creation |
| HTTP connection pools | Many in-flight requests or long streams | Growing queues, timeouts |
| Bandwidth/responses | Selecting many fields/lists | Oversized responses, transfer costs |
| Billing/quotas | Paid or metered resolvers | Disproportionate cost per request |

**Counting requests per second alone does not reflect true cost**, because two GraphQL requests can generate vastly different workloads.

## 2. Defining “Resource Abuse” in a Defensive Scope

Under OWASP API Security Top 10 2023, **API4:2023 — Unrestricted Resource Consumption** describes risks when APIs fail to properly constrain resource usage. In GraphQL, risk can stem from **one expensive query**, **many small queries**, or **concurrent long-lived tasks**.

A request is not automatically an attack merely because it is complex. For example, an admin exporting a large report may be a valid use case. Evaluate:
- Is the caller authorized to run that workload?
- Does business value justify the expected cost?
- Are explicit limits defined in the API contract/SLA?
- Can work be bounded, paginated, made asynchronous, or queued?
- Are tenant isolation and per-tenant quotas enforced?
- Are over-limit tasks rejected or canceled safely?

**Testing aims to prove the system enforces limit policies**, not to crash the system.

### 2.1. Three Levels of Evidence

| Level | Evidence | What can be concluded |
| --- | --- | --- |
| **Configured** | Config files or source contain `maxDepth`/`maxCost` | Intent to set limits exists; unknown if enforced at runtime |
| **Enforced** | Over-threshold queries are rejected **before resolvers**, valid queries pass | Guardrails work for tested scenarios |
| **Effective under load** | Limits actually protect CPU/DB/latency under approved concurrency models | Requires dedicated monitored performance/risk testing |

A unit test confirming `cost > 30` is rejected only proves **checker logic**, not that the whole production system resists DoS.

## 3. Metrics to Keep Separate

| Metric | Meaning | Risk of relying on this alone |
| --- | --- | --- |
| **Document size** | Bytes/characters in the received document | Small queries can still trigger huge backend fan-out |
| **AST node count** | Nodes after parsing | Ignores expensive resolver weights |
| **Depth** | Deepest nested field selection path | Shallow queries with many aliases remain costly |
| **Breadth/field count** | Requested selections or fields | Field count ignores list cardinality |
| **Alias count** | Alias names in document/operation | Fails to distinguish cheap vs. expensive resolvers |
| **Fragment expansion** | Fields expanded from fragments at runtime | Counting raw fragment definitions misestimates real fields |
| **Estimated complexity** | Predicted cost from weights and list sizes | Bad weights or large datasets skew actual cost |
| **Pagination limit** | Max nodes/edges for one list | Nested child lists multiply total work |
| **Request rate** | HTTP requests over time | Ignores per-request cost |
| **Concurrency/in-flight** | Simultaneously executing tasks | Missing global cost budget if each request is heavy |
| **Execution time** | Total execution duration | Timeouts may fail to cancel running DB/RPC work |
| **Backend fan-out** | DB queries/RPCs per GraphQL operation | Hard to observe over HTTP without tracing |
| **Response size** | Returned bytes | Resources can exhaust before serializing the response |

Each metric is a **lens**, not a standalone guarantee.

## 4. Query Depth: Selection Set Nesting

**Query depth** is generally the number of nested field levels along the longest path in the selection tree, per the specific validator library's rules. Example:

```graphql
query Orders {
  orders(first: 2) {        # Level 1
    id                        # Level 2
    items(first: 2) {         # Level 2
      sku                     # Level 3
    }
  }
}
```

If **root `query` is excluded**, `orders → items → sku` has depth **3**. Different libraries may count the root or handle introspection/fragments differently; **state the measurement convention**.

### 4.1. Why Depth Helps Mitigate Certain Risks

GraphQL schemas can contain cycles: a user has orders, an order has a buyer, and the buyer has orders. Clients can write deeply chained selections inside **one finite query document** when schemas self-reference.

Depth limits reject overly nested queries **before resolvers run**. However:
- Low depth **does not block** hundreds of sibling fields/aliases at the same level.
- Depth does not cap pagination by itself.
- A single field like `reportPdf` can be very expensive even at depth 1–2.
- Some legitimate queries have high depth yet remain cheap on small objects.
- Fragments and inline fragments must be expanded accurately before measuring.

### 4.2. Handling Fragments Accurately

```graphql
fragment ItemFields on OrderItem {
  sku
  priceCents
}

query OrderPreview {
  orders(first: 2) {
    id
    items(first: 2) {
      ...ItemFields
    }
  }
}
```

Depth/cost limits must account for **actual referenced fields**, not stop at seeing a fragment spread node. Standard GraphQL validation catches illegal fragment cycles per spec; custom cost calculators must also avoid miscounting or infinite loops over fragment graphs.

## 5. Query Breadth and Aliases

Aliases let clients rename fields:

```graphql
query TwoOrders {
  first: order(id: "A1") {
    id
    status
  }
  second: order(id: "A2") {
    id
    status
  }
}
```

Two aliases here are normal GraphQL usage. Yet if depth is the only limit, many aliases or field selections can invoke resolvers repeatedly.

### 5.1. Separating Aliases, Field Responses, and Actual Work

Some GraphQL executors **merge field selections** by response name under specific semantics; never assume every text line produces exactly one DB call. Still:
- Distinct aliases can call the same resolver with different arguments.
- An alias can appear inside a fragment reused elsewhere.
- Caching/DataLoader can deduplicate backend calls for identical keys.
- Clients can still demand huge amounts of data in **one HTTP request**.

Measure **cost after field collection/expansion** and observe real resolver/DB metrics. Do not mechanically tally each source line as one database query.

### 5.2. Protections

- Cap aliases/fields or AST nodes where appropriate.
- Assign higher cost weights to expensive fields.
- Enforce quotas on **total cost**, not just alias count.
- Block over-budget operations from reaching resolvers.
- Log field names and counts in sanitized telemetry without capturing sensitive data.

## 6. Pagination: Capping Cardinality on Every List

A completely valid query becomes expensive if clients request too many records.

```graphql
query SmallPage {
  orders(first: 3) {
    id
    items(first: 2) {
      sku
    }
  }
}
```

When orders return up to 3 items and each order returns up to 2 order items, the nested branch can yield up to **3 × 2 = 6** items in this example.

### 6.1. Principles to Enforce

1. **Every list field has a cap** (`first`/`last` or equivalent limit), not just root fields.
2. **Apply a small default** when clients omit pagination arguments; never default to returning all records.
3. **Reject or block negative, mistyped, unbounded, or over-cap values** before reaching the backend.
4. **Bound nested pagination** across breadth/cardinality.
5. **Actual DB queries must apply matching `LIMIT`s** or bound rows before loading everything into memory.
6. **Return `pageInfo` and cursors** per contract; never assume cursors automatically make every query cheap.
7. **Review `totalCount`, sorting, and filtering** separately when costly.
8. For huge datasets, consider **quota-bounded async exports** instead of single synchronous dumps.

### 6.2. Why Frontend Caps Are Insufficient

The frontend may cap `first` at 20, yet any GraphQL client can send a larger number. Resolvers/servers **must enforce limits themselves**. A validation directive or GraphQL type `Int` does not automatically restrict `Int` to 20.

### 6.3. Small-Result Queries Can Still Be Expensive

```graphql
query Statistics {
  orders(first: 1, sortBy: MOST_EXPENSIVE) {
    id
  }
}
```

Even with `first: 1`, the backend might scan/sort huge tables without indexes or optimized queries. This illustrates that **returned row count does not equal actual DB work**.

Inspect database query plans/latency and add **DB statement timeouts, indexes, and query optimization** as needed.

## 7. Quantifying Complexity: Field Weights and List Multipliers

A simple cost estimator can use the formula:

\[
C(f)=w(f)+m(f)\sum_{c\in children(f)}C(c)
\]

Where:
- \(w(f)\) is the field's base weight.
- \(m(f)\) is the expected cardinality multiplier: **1 for single fields**, or the max item count for list fields from `first`/`limit`.
- \(children(f)\) are child fields.

This is **one model**, not a mandatory GraphQL standard. Cost analysis libraries may use alternate rules such as connection weights, object complexity, query-level weights, and dynamic cost.

### 7.1. Hand Calculation Example

Assumptions:
- `orders`: \(w=2\), max 3 elements.
- `items`: \(w=2\), max 2 elements per order.
- `id`, `totalCents`, `sku`, `priceCents`: each scalar \(w=1\).
- Root `query` excluded.

Query:

```graphql
query OrderCostExample {
  orders(first: 3) {
    id
    totalCents
    items(first: 2) {
      sku
      priceCents
    }
  }
}
```

Calculation:
- Two scalars inside `items`: \(1+1=2\).
- Cost of `items(first:2)`: \(2 + 2\times2=6\).
- Cost per order: \(1+1+6=8\).
- Total cost of `orders(first:3)`: \(2+3\times8=26\).

With **budget = 30** and max depth **3**, this query passes the illustrative limits (assuming other list/cap rules also pass).

### 7.2. Why Use Maximum Cardinality Rather Than Current Record Counts?

If the test database holds only one order, actual runtime cost looks tiny; yet clients can send the exact same query once data grows to thousands of orders. **Pre-execution** validation must not rely solely on coincidental row counts in small fixtures.

Depending on design, use:
- API-enforced caps like `first ≤ 3`.
- An **assumed maximum list size** when pagination is absent.
- Argument-driven or estimator-driven costs.
- Dynamic cost based on predicted data plus a hard cap.
- Post-execution actual cost adjustment/observability.

If an estimator assumes a default of 1 for an unbounded list, it can **severely underestimate** query cost.

### 7.3. Be Careful with Multipliers

Cost multipliers do not always equal `first`:
- Resolvers may return fewer rows yet still run an expensive DB sort.
- A field may call an external service subject to rate limits.
- DataLoader may batch multiple lookups.
- Caches may lower repeated query costs.
- Fields/fragments may merge per GraphQL collection semantics.
- Nullability, `@skip`/`@include` directives, and selection conditions affect execution.

Thus **estimated cost is a predictive policy**, which must be calibrated against real metrics.

## 8. One Permitted Query vs. Safe Over-Threshold Queries

Assume a lab policy:
- `maxDepth = 3`.
- `maxEstimatedCost = 30`.
- `orders.first ≤ 3`.
- `items.first ≤ 2`.
- `maxAliases = 2`.
- `maxBatchOperations = 1` (JSON-array batching disallowed).
- All numbers are **illustrative lab thresholds**, not default production recommendations.

Test table:

| Case | Intent | Expected allow/reject |
| --- | --- | --- |
| Q1 | 2 orders, 1 item each, depth 3 | Allow if auth/object policy passes |
| Q2 | 3 orders, 2 items each, cost 26 | Allow within lab limits |
| Q3 | `orders(first:4)` | **Reject early** via list cap 3 |
| Q4 | `items(first:3)` | Reject early via list cap 2 |
| Q5 | Document with depth 4 in lab schema | Reject via depth |
| Q6 | Two aliases each requesting a cost-26 branch, total estimate 52 | Reject if cost calculator sums properly |
| Q7 | Three small aliases | Reject via alias cap 2 |
| Q8 | Two operations inside one JSON batch envelope | Reject if policy forbids batching |
| Q9 | Single expensive field with cost >30 | Reject by cost despite low depth |
| Q10 | Principal lacking permission for report field | Reject by authorization, independent of cost |

**You do not need “huge” queries to test Q3–Q9.** Each case exceeds the limit by **one small unit** in the lab. Better yet, validation rules can be checked via **pure unit tests** without HTTP traffic.

## 9. Python Lab: Simulating Budget Validation Without Running Live Queries

The following tests **generate zero load against any GraphQL server**. They simulate policy over a **normalized** parsed query shape to illustrate check ordering: pagination caps → depth/alias/batch → estimated cost.

**This is not a real GraphQL parser.** In production, never trust client-supplied `depth` or `aliases` metadata; **parse the document server-side** and compute metrics from the real AST/operation.

```python
# training_query_budget.py
# Pure computation lab, no network/database.
from dataclasses import dataclass
import unittest


@dataclass(frozen=True)
class OperationShape:
    orders_first: int
    items_first: int
    depth: int
    aliases: int = 1
    batch_operations: int = 1


MAX_DEPTH = 3
MAX_COST = 30
MAX_ORDERS_FIRST = 3
MAX_ITEMS_FIRST = 2
MAX_ALIASES = 2
MAX_BATCH_OPERATIONS = 1


def estimate_cost(q: OperationShape) -> int:
    # One orders branch: w(orders)=2
    # Each order: id(1) + totalCents(1)
    #   + items(2) + items_first * [sku(1)+priceCents(1)]
    one_branch = 2 + q.orders_first * (
        1 + 1 + 2 + q.items_first * (1 + 1)
    )
    return q.aliases * one_branch


def validate_shape(q: OperationShape) -> tuple[bool, str]:
    if q.batch_operations < 1 or q.batch_operations > MAX_BATCH_OPERATIONS:
        return False, "BATCH_LIMIT"
    if q.aliases < 1 or q.aliases > MAX_ALIASES:
        return False, "ALIAS_LIMIT"
    if q.depth < 1 or q.depth > MAX_DEPTH:
        return False, "DEPTH_LIMIT"
    if q.orders_first < 1 or q.orders_first > MAX_ORDERS_FIRST:
        return False, "ORDERS_PAGE_LIMIT"
    if q.items_first < 1 or q.items_first > MAX_ITEMS_FIRST:
        return False, "ITEMS_PAGE_LIMIT"
    if estimate_cost(q) > MAX_COST:
        return False, "COST_LIMIT"
    return True, "ALLOWED"


class QueryBudgetTests(unittest.TestCase):
    def test_small_query_allowed(self):
        q = OperationShape(orders_first=2, items_first=1, depth=3)
        self.assertEqual(validate_shape(q), (True, "ALLOWED"))

    def test_cost_calculation_on_boundary(self):
        q = OperationShape(orders_first=3, items_first=2, depth=3)
        self.assertEqual(estimate_cost(q), 26)
        self.assertEqual(validate_shape(q), (True, "ALLOWED"))

    def test_orders_page_cap(self):
        q = OperationShape(orders_first=4, items_first=1, depth=3)
        self.assertEqual(validate_shape(q)[1], "ORDERS_PAGE_LIMIT")

    def test_nested_page_cap(self):
        q = OperationShape(orders_first=2, items_first=3, depth=3)
        self.assertEqual(validate_shape(q)[1], "ITEMS_PAGE_LIMIT")

    def test_depth_cap(self):
        q = OperationShape(orders_first=2, items_first=1, depth=4)
        self.assertEqual(validate_shape(q)[1], "DEPTH_LIMIT")

    def test_aliases_can_exceed_cost(self):
        q = OperationShape(
            orders_first=3, items_first=2, depth=3, aliases=2
        )
        self.assertEqual(estimate_cost(q), 52)
        self.assertEqual(validate_shape(q)[1], "COST_LIMIT")

    def test_alias_count_limit(self):
        q = OperationShape(
            orders_first=1, items_first=1, depth=3, aliases=3
        )
        self.assertEqual(validate_shape(q)[1], "ALIAS_LIMIT")

    def test_batch_limit(self):
        q = OperationShape(
            orders_first=1, items_first=1, depth=3, batch_operations=2
        )
        self.assertEqual(validate_shape(q)[1], "BATCH_LIMIT")


if __name__ == "__main__":
    unittest.main()
```

Command for learners to run **in their own lab environment** after saving the file:

```bash
python -m unittest -v training_query_budget
```

**Code was not executed while authoring this lesson.** Tests illustrate boundaries, not performance, attack resilience, or syntax of a real GraphQL server.

### 9.1. What the Lab Intentionally Does Not Simulate

- Real AST parsing, field collection, fragments, directives, and schema validation.
- Query aliases that merge or differ in resolver cost.
- Dynamic database or service costs.
- Authentication, authorization, and tenant isolation.
- HTTP transport-level batching.
- Query plans, DataLoader caching, and transactions.
- Concurrent requests, memory, network, and queue backpressure.
- Error propagation, deadlines, and cancellation.

For production, use an **appropriate validator/cost analyzer for your GraphQL framework**, backed by integration tests and runtime observability.

## 10. N+1 Resolvers: Estimated Cost May Miss Backend Work

N+1 is a data-access pattern where the system runs one query to fetch a list, then for **each item** fires an additional query or set of queries for related data.

```mermaid
flowchart TD
    Q["orders(first: 3)"] --> L["DB: SELECT orders LIMIT 3"]
    L --> O1["Order A1"]
    L --> O2["Order A2"]
    L --> O3["Order A3"]
    O1 --> D1["DB query items of A1"]
    O2 --> D2["DB query items of A2"]
    O3 --> D3["DB query items of A3"]
```

In this example, a single request triggers **1 + 3 = 4** DB queries instead of a small batched set, depending on resolver implementation. With nested lists or multiple relations, query counts can exceed expectations.

### 10.1. DataLoader and Batching

One fix collects needed keys within a **request scope**, issues a single batch lookup, and maps results back to each key.

```mermaid
flowchart TD
    Q["orders(first: 3)"] --> L["DB: fetch up to 3 orders"]
    L --> A1["items key A1"]
    L --> A2["items key A2"]
    L --> A3["items key A3"]
    A1 --> B["DataLoader batch keys A1/A2/A3"]
    A2 --> B
    A3 --> B
    B --> DB["One appropriate query fetching items"]
```

**DataLoader does not solve security automatically**:
- Caches must be scoped properly, usually per request/principal; never let Tenant A data enter a cache shared with Tenant B without isolation.
- Unbounded large batches can still pressure the DB.
- If the DB lacks indexes or queries still perform massive sorts/filters, batching does not guarantee speed.
- Backends may still fan out to downstream microservices underneath.
- Resolvers must still verify object/tenant permissions before returning results.

### 10.2. What to Measure?

- Total SQL queries/RPCs per GraphQL operation.
- Total duration and per-resolver duration.
- Connection pool usage and concurrent query counts.
- DB slow query logs or redacted traces.
- Dataset size before and after filtering.
- Per-request cache hits/misses without storing sensitive identities.
- Divergence between **estimated query cost** and **actual compute/DB cost**.

Never assume “cost=26” means “at most 26 DB calls”.

## 11. Batching: Multiple Operations in One HTTP Request

A GraphQL document can contain multiple operation definitions, yet under standard GraphQL execution the server **selects one operation** using `operationName` when multiple exist. This differs from **HTTP batching extensions**, where a single HTTP request carries **an array of multiple GraphQL requests** executed sequentially or in parallel depending on implementation.

JSON array batching example illustrating structure only—**not a mandatory standard every GraphQL server supports**:

```json
[
  {
    "operationName": "OrderA",
    "query": "query OrderA { order(id: \"A1\") { id } }"
  },
  {
    "operationName": "OrderB",
    "query": "query OrderB { order(id: \"A2\") { id } }"
  }
]
```

If a server supports batching and **rate limits count only HTTP requests**, many operations can slip under one quota tick. Policies should consider:
- Disabling batching if the product does not need it.
- Capping the number of operations per batch.
- Summing the **total estimated cost** of the entire batch.
- Charging quotas per operation and per principal/tenant.
- Limiting concurrently executing operations.
- Isolating auth contexts and errors cleanly per operation.
- Recording operation counts in telemetry, not just request counts.

### 11.1. One HTTP 200 Can Hold Multiple Business States

Even when transport returns HTTP 200, the GraphQL response can contain `errors` alongside `data`, or `data: null`. With batching, each element in the response array can carry distinct errors. Test harnesses must inspect **the GraphQL payloads**, not just the envelope HTTP status.

### 11.2. Aliases Are Not Batching

- **Alias:** multiple field selections inside **one GraphQL operation**.
- **HTTP batching:** multiple GraphQL requests/operations inside **one HTTP request envelope** if supported by the server.
- **Multiple operation definitions:** a document defines multiple operations; the client selects one per GraphQL semantics.

These three mechanisms create distinct cost problems; avoid conflating them when setting limits.

## 12. Depth and Complexity Must Be Calculated After Parse/Validation

A system must never trust client-declared:
- `estimatedCost`.
- `depth`.
- `isSafeQuery`.
- `userRole` in the request body.
- `maxResults` without enforcing it in resolvers.

Such values may serve as debug metadata, **never security controls**.

### 12.1. Recommended Validation Pipeline

1. Bound **HTTP body size** and supported HTTP methods.
2. Validate GraphQL transport formatting.
3. Parse the GraphQL document and apply standard schema/validation rules.
4. Resolve the selected operation.
5. Expand/collect fragments and field selections per the tool's semantics.
6. Compute depth/aliases/nodes/field complexity on the real operation.
7. Validate coerced pagination arguments and variables.
8. Check cost budget, auth, and allowed operation policies.
9. **Reject before resolvers** if limits are exceeded.
10. Once execution starts, still apply timeouts, concurrency limits, DB query guards, and telemetry.

**Note:** exact ordering among parsing, authentication, authorization, and validation varies by framework and endpoint risk; the essence is **preventing over-budget queries from executing before identity and policies are enforced**.

### 12.2. Directives and Variables Matter

```graphql
query OptionalItems($includeItems: Boolean!, $pageSize: Int!) {
  orders(first: $pageSize) {
    id
    items(first: 2) @include(if: $includeItems) {
      sku
    }
  }
}
```

The cost analyzer must choose a clear strategy:
- **Worst-case** including conditionally enabled branches.
- Or **dynamic cost** evaluated against validated variables.
- Never ignore variable bounds merely because the query text lacks the literal `first: 100`.

If `pageSize` is oversized, reject by cap/cost before resolvers run. **The same document hash can cost far more across runs depending on variables.**

## 13. Persisted Queries and Allowlists: Reducing Surface Without Replacing Budgets

Some systems use **persisted queries**: clients send an ID/hash referencing server-known query text, or use **Automatic Persisted Queries (APQ)** with a registration/cache flow.

Distinguish:

| Mechanism | Meaning | Limitations |
| --- | --- | --- |
| **Trusted persisted-operation allowlist** | Server executes only approved operations | Still needs review of query + variables/arguments + auth + cost |
| **APQ cache/hashing** | Avoids resending query text; optimizes network/cache | Not a security allowlist if clients can still register arbitrary queries |
| **GraphQL schema validation** | Verifies syntactic/type validity against schema | Does not prove query is cheap, authorized, or business-valid |
| **Depth/complexity validation** | Filters certain over-budget queries | Does not replace DB timeouts, rate limits, or authorization |
| **Operation-level auth** | Who may invoke operations/fields | Does not bound resource consumption of valid operations |

If an approved operation leaves variable `first` unbounded, **even a persisted-query allowlist remains vulnerable to resource consumption**. Bound variables, cardinality, and backend costs.

## 14. Rate Limiting, Quotas, and Cost-Based Budgets

### 14.1. Plain Rate Limiting

A gateway may limit “60 HTTP requests/min/user”. That is a useful layer, yet:
- One complex request can cost more than dozens of lightweight requests.
- Batch envelopes can pack multiple operations.
- Users may hold multiple tokens/sessions within the same tenant.
- Anonymous traffic requires separate keys when no principal exists.
- Long-running queries can accumulate concurrent load even at low request rates.

### 14.2. Cost-Aware Quotas

Illustrative model:
- Each operation carries estimated cost `C`.
- A per-principal/tenant token bucket holds budget `B` per time window.
- On request arrival, deduct `C` if budget remains; otherwise reject or throttle per policy.
- Retain hard caps for `maxCostPerOperation` and `maxConcurrentOperations`.

```text
Lab example:
  maxCostPerOperation = 30
  tenantBudgetPerWindow = 100 cost units
  Query A estimated cost = 26

A is allowed if:
  - principal is authenticated/authorized,
  - depth/page/alias limits pass,
  - query cost 26 <= 30,
  - tenant has >= 26 units left,
  - concurrency slot is available.
```

**Never copy these numbers as recommended production settings.** A cost unit is product-defined and must be tuned to real workloads and infrastructure.

### 14.3. Defense-in-Depth Limit Ordering

| Layer | Controls | Cannot replace |
| --- | --- | --- |
| Edge/gateway | Body size, request rate, connection caps, basic auth | Field cost, DB fan-out |
| GraphQL validation | Depth, aliases, AST nodes, complexity, pagination arguments | DB query plans and real side effects |
| Operation/session | Per-user/tenant cost budget, role/scope | Query optimization |
| Execution | Timeouts, concurrency, cancellation | Stopping expensive queries upfront |
| Resolver/service | Batching, caching, request budgets, circuit breakers | Data permission/tenant guards |
| Database | Indexes, statement timeouts, resource quotas | API-level abuse prevention |
| Monitoring | Latency, DB query counts, cost distributions, alerts | Preventive enforcement |

**Defense in depth** mitigates the risk of any single cost estimator having modeling blind spots.

## 15. Timeouts, Cancellation, and Resource Cleanup

GraphQL execution time limits help curb slow work, yet **an HTTP timeout does not automatically cancel** running database queries or downstream service calls.

### 15.1. Distinct Timeouts

- **Client timeout:** client stops waiting for the response.
- **Gateway timeout:** proxy stops waiting for upstream.
- **GraphQL execution deadline:** server sets a request processing deadline.
- **Per-resolver/per-service timeout:** fields calling downstreams enforce deadlines.
- **Database statement timeout:** DB aborts queries via its own mechanism.
- **Queue/job deadline:** async tasks enforce limits and cleanup.
- **Subscription lifetime:** long-lived connections/streams have separate policies.

A request returning HTTP 504 while the database keeps grinding for minutes is **an ineffective limit**.

### 15.2. Cancellation and Recovery Conditions

When a backend hits a limit:
1. Stop scheduling new work for the request where possible.
2. Propagate cancel/deadline signals to resolvers and downstreams.
3. Cancel active DB queries via supported driver mechanisms.
4. Release connections/threads/buffers.
5. Prevent failed requests from causing lingering side effects.
6. Emit traces and metrics **without logging tokens or sensitive data**.
7. Apply circuit breakers/bulkheads for overloaded downstream dependencies.
8. Bound retries/backoff to avoid unintentionally multiplying calls.

Actual cancellation depends on drivers, async runtimes, frameworks, and databases. **Do not mark “timeout configured” from a single config line.**

## 16. Authorization and Rate Limits: Two Independent Controls

GraphQL fields can require different permissions:

```graphql
type Query {
  order(id: ID!): Order
  reports(first: Int): [Report!]!
}

type Mutation {
  exportReports: ExportJob!
}
```

For example:
- Buyers may call `order(id:...)` only on owned objects.
- Support may view `reports` within assigned tenants.
- Test admins may trigger export jobs per policy.
- Nobody may request unbounded reports or create quota-free jobs.

**An authorized user is not granted unlimited resource consumption.**

### 16.1. Reject at the Right Moment

For admin-restricted fields:
- Enforce authentication/authorization before running expensive resolvers.
- Never execute heavy DB queries only to discover afterward the user lacked permission.
- DataLoader caches must respect tenant/principal boundaries.
- Tenant and scoped quotas must prevent creating multiple accounts in the same tenant to bypass budgets.

### 16.2. BOLA Can Happen Even at Tiny Cost

```graphql
query ReadOneOrder {
  order(id: "B2") {
    id
    status
  }
}
```

This query requests very little data yet can still be **BOLA** if Alice reads Bob's B2 against policy. Conversely, a large authorized query can still violate **resource consumption policy**.

Keep the two findings separate:
- **Authorization:** May the principal read/act on this field/object?
- **Resource budget:** Does the request exceed allowed workload limits?

## 17. GraphQL Errors and HTTP Statuses: Reading Results Accurately

GraphQL servers return responses containing `data` and `errors`. HTTP status conventions depend on **GraphQL-over-HTTP implementation, content type, version, and error category**. Do not assume every limit violation emits the exact same status code.

### 17.1. Illustrative Response on Cost Rejection

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "data": null,
  "errors": [
    {
      "message": "Query exceeds configured cost budget",
      "extensions": {"code": "QUERY_COST_LIMIT"}
    }
  ]
}
```

This **illustrates** one implementation returning 200 with GraphQL errors; other servers return HTTP 400 for pre-execution validation errors. `QUERY_COST_LIMIT` is not a universal GraphQL error standard.

### 17.2. Illustrative Response When Blocked by HTTP Quota

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 10
Content-Type: application/json

{"error":"rate_limited"}
```

Gateways may return 429; GraphQL layers may also emit 200 with `errors[*].extensions.code` depending on architecture. Integration tests must check the **application's contract** rather than forcing uniform statuses across layers.

### 17.3. Signals to Check During Testing

| Observation | Possible interpretation | Further verification |
| --- | --- | --- |
| HTTP 200 + `data` | Operation likely ran | Inspect errors, size, permissions, cost |
| HTTP 200 + `errors` | GraphQL error despite transport success | Error code/type, whether resolvers ran |
| HTTP 400 | Likely parse/validation error | Was the operation over budget? |
| HTTP 401/403 | Auth or policy denial | Were we testing cost or stopped before resolvers? |
| HTTP 429 | Quota/rate limit or gateway | Match user/tenant and window? |
| HTTP 502/503/504 | Gateway/backend failure | **Do not automatically call this successful cost defense** |
| Slow yet returns 200 | Expensive query still within policy | Check cost prediction, backend metrics |
| Rejected query yet DB load spikes | Incomplete cancellation/side effects | Trace resource consumption |

**A `504 Gateway Timeout` does not prove the system effectively prevents resource abuse.**

## 18. Designing Controlled Tests: Avoid Destructive Load

A key lesson principle: **test limits using near-threshold values**, not deeply nested payloads, huge alias repetitions, or request floods.

### 18.1. Environment and Approval

Before sending GraphQL requests:
- Obtain **target owner approval** covering hosts, operations, methods, and impact bounds.
- Prefer **local integration tests or isolated staging**, never production.
- Use small, resettable test data unrelated to real customers.
- Use **test access tokens** with proper roles/tenants and least privilege.
- Keep health monitors active (CPU/DB/queues/latency) and cap requests/concurrency.
- Designate someone able to halt scans and predefine stop criteria.
- Cost tests should use **read queries** on systems free of unintended read-side effects.
- Ensure real emails, payments, webhooks, or exports cannot trigger.
- Never log full responses containing PII or Authorization headers into reports.

### 18.2. Small Threshold-Based Test Set

| Case | Input | Expected | Expected impact |
| --- | --- | --- | --- |
| T1 | Simple query below threshold | Allow, authorized | Minimal |
| T2 | Cost equal to or just below max | Allow if policy uses `≤` | Minimal, fixture-backed |
| T3 | Cost exceeds max by **one unit** | Reject **before resolvers** | Minimal if validation works |
| T4 | Depth exceeds max by one level | Reject before resolvers | Minimal |
| T5 | `first` exceeds cap by one element | Reject early | Minimal |
| T6 | Alias count exceeds cap by one alias | Reject early | Minimal |
| T7 | Batch of two operations when cap=1 | Reject if server enables batching | Minimal |
| T8 | Single mocked high-cost field | Reject per estimator | No downstream call needed |
| T9 | **Simulated** slow resolver | Deadline/cancellation observed | Local lab only |
| T10 | Buyer lacking role calls report field | Reject by authz without triggering resolver | Minimal |
| T11 | Multiple principals inside same tenant | Tenant quota independent of account count | Simulated via unit tests |
| T12 | Valid query after over-budget request | Continues operating normally | Minimal |

Do not execute T3–T9 by multiplying depth or requesting huge row counts on shared staging. Run several of these at the **unit/integration level using mock resolvers**, followed by a single smoke check on staging.

### 18.3. Stop Conditions

**Halt testing** if:
- Requests hit hosts/operations outside the approved list.
- The API creates unexpected data, events, or side effects.
- CPU, DB latency, connection pool usage, or queues spike abnormally.
- Elevated 5xx/timeout rates appear.
- Sessions expire or principals mismatch.
- You cannot confirm requests hit test data only.
- Time/work exceeds the testing budget.
- Signs of impact on real users appear.

Stopping yields **inconclusive/incomplete** for untested cases, never “pass”.

## 19. Safe GraphQL HTTP Requests: Per-Test Examples

Single tightly bounded request:

```http
POST /graphql HTTP/1.1
Host: staging.example.test
Content-Type: application/json
Accept: application/json
Authorization: Bearer <redacted-test-token>

{
  "operationName": "SmallOrders",
  "query": "query SmallOrders($n: Int!) { orders(first: $n) { id } }",
  "variables": {"n": 2}
}
```

To test the lab's page cap of 3, keep the exact same document and change `n` to `4`:
- If the server enforces early validation, it should reject before loading the list.
- If the resolver silently clamps 4→3 per an **approved API contract**, tests should verify that handling rather than calling clamping a bug blindly.
- If the client gets 200, inspect `data`, `errors`, row counts, and backend metrics.

### 19.1. Vary One Variable at a Time

When testing depth, keep pagination, alias count, user, and data identical to the control. When testing roles, keep the query and budget identical while changing the principal. This prevents noise from:
- Expired sessions/tokens.
- Unauthorized roles.
- Missing fixture data.
- Cache/warm-up distorting latency.
- API schema changes between runs.

### 19.2. Do Not Conclude from `401/403`

If a cost test gets 401 due to an expired token, **the cost validator likely never ran**. Fix auth/healthchecks within scope and retest; never report 401 as “deep query blocked”.

### 19.3. Do Not Use Raw Clients to Prove All Browser Behavior

ZAP/HTTP clients can send JSON to GraphQL APIs, fitting backend cost checks. To test CORS, cookie sessions, or CSRF in SPAs, run separate **browser-based tests**; direct script requests do not fully simulate browser protections.

## 20. ZAP and GraphQL: Scanner Capabilities vs. Executed Coverage

**OWASP ZAP** works as an HTTP proxy, passive scanner, controlled request sender, and—depending on version/add-ons—can discover or test some GraphQL APIs. Never assume a baseline scan on `/graphql` tested depth, cost, aliases/batching, authorization, and resource limits.

### 20.1. Why URL Counts Are Meaningless

One API at `POST /graphql` may host:
- `query orders`.
- `query reports`.
- `mutation updateOrder`.
- `mutation exportReports`.
- Many fields/resolvers and subscriptions if used.

“Crawled 1/1 URL” does not mean those operations were verified. A meaningful unit is **operation × field/resolver × principal × arguments × limit type**.

### 20.2. Plan for Using ZAP

1. Set **Context/host allowlist** strictly to staging.
2. Provision least-privilege test accounts; never real tokens.
3. Supply request fixtures or approved GraphQL schemas/example operations to exercise real operations.
4. Record a small control query like `SmallOrders(n=2)` through the proxy.
5. If needed, send an approved **one-unit-over-threshold** query.
6. Correlate GraphQL `data/errors` responses with backend metrics.
7. Do not run uncontrolled generic active scans across mutations, subscriptions, or expensive resolvers.
8. Redact `Authorization`, session cookies, sensitive variables, and response data.
9. Document test scope and untested fields.

### 20.3. ZAP Baseline Is Not a Complexity Test

```bash
# Illustrative command for staging with testing permission.
zap-baseline.py \
  -t https://staging.example.test \
  -J zap-api-baseline.json
```

Baseline/passive-oriented scans help spot HTTP signals on captured traffic, **not to prove GraphQL query budgets work**. GraphQL fields lack HTML links for spiders to crawl; dedicated requests/schemas/workflows are required.

### 20.4. Why Avoid Active-Scanning Every Mutation?

Mutations can:
- Write/delete data.
- Spawn export jobs.
- Send emails/SMS.
- Process payments.
- Trigger webhooks.
- Enqueue background messages.
- Produce asynchronous side effects after returning HTTP responses.

Run only **approved mutations with isolated side effects**. For resource-limit checks, prefer **validation tests and small read queries** rather than turning mutations into stress tests.

## 21. SAST: Locating Missing Query Limits or Backend Fan-Out

Because SAST does not talk to live servers, it can flag:
- Resolvers accepting pagination arguments without applying caps.
- Controllers/GraphQL middleware missing validation rules/budgets.
- List resolvers calling repositories without proper limits.
- N+1 query patterns or RPCs inside loops.
- Mutations spawning heavy tasks without quotas/permissions.
- Overly broad cache scopes leaking tenant data.
- Missing downstream deadlines/cancellations/timeouts.
- User-supplied `first`/`limit` passed straight into DB queries.
- Global cost budgets missing weights for expensive fields.

A simple SAST rule cannot prove an entire GraphQL schema is protected. **Resolver wrappers, middleware, and API gateways** may enforce limits outside the reviewed file.

### 21.1. Resource Source–Sink Flow

```mermaid
flowchart TD
    U["GraphQL variables: first, filter, sort"] --> V["GraphQL validation / auth"]
    V --> R["orders() resolver"]
    R --> S{"Cap + budget + permission present?"}
    S -- "Yes" --> DB["Bounded DB query / DataLoader"]
    S -- "No" --> P["Unbounded query / expensive fan-out"]
    DB --> O["Bounded result"]
    P --> W["Latency, memory, connection usage spikes"]
```

Code review checks:
- Does `first` have a default and a maximum?
- Is there any path omitting `first` that returns everything?
- Is pagination cap enforced **before querying** or only slicing arrays after loading all rows?
- Do child field resolvers enforce caps and batching?
- Are principal/tenant predicates inside DB queries?
- Does the cost analyzer reflect real field costs?

## 22. Semgrep: Unbounded Pagination Review Rules Are Heuristics

Suppose a Python codebase uses `graphene` or resolver decorators in a consistent style. A **structural rule** can locate `repository.list_orders(first=first)` calls for review, though the call site alone does not prove limits are missing.

```yaml
rules:
  - id: training.graphql.review-unbounded-pagination
    languages: [python]
    severity: WARNING
    message: >-
      Check pagination and complexity limits before passing
      first to the repository; verify auth and tenant scope.
    metadata:
      category: security
      cwe:
        - "CWE-400"
      confidence: LOW
    pattern: $REPO.list_orders(first=$FIRST)
```

This is an **illustrative pattern**, needing testing against your Semgrep version and real code. Its limitations:
- Does not know if `$FIRST` was clamped in middleware.
- Misses wrappers or alternate resolver styles.
- Cannot see SQL `LIMIT` inside repositories without dataflow/call modeling.
- Can flag safe code while missing unbounded queries named differently from `list_orders`.
- Cannot measure CPU/DB latency or confirm actual query heaviness.

### 22.1. Rule Testing and Triage

| Scenario | Code | How to handle the finding |
| --- | --- | --- |
| H1 | Resolver passes `first` straight to DB | Verify validators/caps and DB path |
| H2 | Resolver checks `1 ≤ first ≤ MAX_PAGE` before repo call | Heuristic likely false positive |
| H3 | Service ignores `first` and loads all rows | Likely real issue despite controller validation |
| H4 | DataLoader batches IDs with cap and tenant key | N+1 risk mitigated; check cache scope |
| H5 | GraphQL export field runs job with dedicated quota | Evaluate business approval and job cost |
| H6 | Rule fails to load or wrong file scope | **Scanner failure**, do not report 0 findings |

Alert counts are **review inputs**, not confirmed resource abuse counts.

## 23. CodeQL: Tracing Dataflows and Resolver Call Chains

CodeQL can analyze backend code across supported languages, tracing arguments from entry points to DB/service calls, spotting query/control-flow patterns, and supporting framework-specific custom queries. Never assume default query packs include **complete GraphQL complexity rules** for every schema/driver.

Illustrative CLI commands for a Java/Kotlin codebase with a working build:

```bash
codeql database create ./codeql-java-db \
  --language=java-kotlin \
  --source-root=. \
  --command="./mvnw -B -DskipTests compile"

codeql database analyze ./codeql-java-db codeql/java-queries \
  --format=sarif-latest \
  --output=codeql-graphql-review.sarif
```

Commands apply only when the CLI and build match; **this does not imply** `codeql/java-queries` emits depth, alias, or cost findings. Detecting domain-specific risks may require custom queries, library models, and manual review.

### 23.1. Review Checklist for Java/Spring GraphQL

- Schemas and resolver mappings: `@QueryMapping`, `@SchemaMapping`, `@BatchMapping`, `@MutationMapping` per Spring GraphQL.
- Arguments `first`, `after`, filters, sorting, or search text.
- Depth/cost instrumentation/validation, if present; verify version and execution order.
- Are data fetchers/BatchLoaders request-scoped?
- Do repositories enforce `Pageable`/limits and proper indexes?
- Authorization checks on queries/mutations and sensitive fields?
- Timeouts on JPA/JDBC, HTTP clients, and DB queries?
- Do exception/GraphQL error handlers leak internal info?
- Do HTTP controllers and GraphQL share a service yet apply unequal quotas?
- Do runtime configuration profiles actually enable limits in production?

### 23.2. SAST Cannot See Full Runtime Cost

A query may run slowly due to:
- Larger DB tables than anticipated.
- Missing indexes, stale stats, or changing query plans.
- Slow partner connections.
- Cold caches or lock contention.
- Growing fan-out across service meshes.
- One tenant holding far higher cardinality than another.

Therefore combine **DAST/integration tests and metrics** to calibrate cost models. Yet small staging tests still cannot fully replicate production scale; state evidence limits clearly.

## 24. Which Limits Should Be Designed into the API?

Establish a **layered control contract** rather than a lone `maxDepth` flag.

| Layer | Example policy | Verification method |
| --- | --- | --- |
| Input document | Max request body, parser/AST node budget | Pre-execution unit tests |
| Selection tree | Max depth, alias/field count | AST-based validator tests |
| Complexity | Weighted field cost, nested list multipliers | Cost estimator unit tests |
| List pagination | Default + max on every collection | Resolver/integration tests |
| HTTP batching | Disabled or capped operations and aggregate cost | Transport tests |
| Authz | Operation/field/object permissions | Multi-principal tests |
| Per-principal/tenant | Cost units per window, concurrent budget | Simulated quota tests |
| Execution | Deadlines, cancellation propagation | Mock slow resolver tests |
| Backend | DB statement timeouts, indexes, DataLoader | Integration/telemetry |
| Response | Size/streaming bounds | Serialization/result tests |
| Side effects | Mutation quotas, idempotency, job queue caps | Sandbox tests |
| Observability | Metrics, logs, tracing, alerts/kill switches | Controlled staging smoke tests |

A GraphQL API **does not necessarily enable every control identically**. Choices depend on workloads and risks, yet must document **what is enforced, at which layer, and in which deployment**.

### 24.1. Server Policy Pseudocode

```yaml
# Internal descriptive template; NOT runnable GraphQL framework YAML.
graphql_resource_policy:
  transport:
    require_approved_endpoint: true
    max_document_bytes: "set-per-app"
    http_batching: disabled_by_default

  validation:
    max_depth: 3
    max_aliases: 2
    max_estimated_cost: 30
    validate_fragments_and_variables: true
    reject_before_resolvers: true

  pagination:
    orders_first_max: 3
    items_first_max: 2
    require_default_and_hard_cap: true

  authorization:
    operation_and_field_policies: enforced
    object_and_tenant_policies: enforced

  runtime:
    per_principal_cost_budget: configured
    per_tenant_concurrency_limit: configured
    resolver_deadline: configured
    db_statement_timeout: configured
    downstream_cancellation: best_effort_with_verification

  observability:
    record_operation_name_and_cost: true
    redact_secrets_and_sensitive_variables: true
    alert_on_backend_fanout: true
```

**Values 3/2/30 are lesson examples only.** Never copy blindly into production: real schemas may need greater depth, and cost weights must be tuned via approved load tests. All YAML keys express **design intent**, not copy-paste options for Apollo/GraphQL Java/ZAP.

## 25. Measuring and Reporting Results with Evidence

### 25.1. Technical Metrics to Record

| Metric | Meaning |
| --- | --- |
| Operation name, schema revision | Identifies exact executed functionality |
| Principal alias, tenant scope | Proves execution under right permissions |
| Document hash | Correlates queries without logging full query text |
| Depth, aliases, estimated cost | Tracks pre-execution limits |
| Requested/returned item counts | Verifies pagination caps held |
| Resolver count/duration | Captures GraphQL-layer work |
| SQL query count/DB time | Detects N+1 and costly queries |
| Downstream RPC count/time | Detects fan-out |
| HTTP status + GraphQL errors | Reads outcomes accurately |
| Timeout/cancel status | Verifies resource cleanup |
| Concurrent/in-flight count | Monitors runtime budgets |
| Dataset size / fixture version | Enables comparison as data scales |
| Deployment digest, tool version | Ties results to exact build |
| Untested cases | Prevents false sense of coverage |

### 25.2. Avoid Estimating p95 from a Handful of Requests

Sending 2–5 safe requests provides only **smoke-scenario observations**, insufficient for estimating production p95/p99 latency. Performance validation requires:
- A dedicated approved load test plan.
- Representative data and workloads.
- Sufficient samples, baselines, and control variables.
- Load limits, observers, and stop conditions.

This lesson **does not require real load testing**. Learners can verify validators reject **before execution** via mock resolvers and metric counters.

### 25.3. Illustrative Report Template

```yaml
# Report model; NOT a ZAP output schema.
graphql_validation_run:
  environment: "isolated-staging"
  deployment_revision: "record-actual-image-digest"
  schema_revision: "record-actual-schema-hash"
  principal: "buyer-a-test"
  rules:
    depth: 3
    complexity: 30
    orders_page_max: 3
    items_page_max: 2
    batching: disabled
  observations:
    valid_query: "executed_within_budget"
    above_page_cap: "rejected_before_resolver"
    above_cost_cap: "rejected_before_resolver"
    role_denial: "verified_separately"
    db_query_count: "record-from-trace"
  scanner:
    tool: "OWASP ZAP + controlled API tests"
    errors: []
  outcome: "illustrative-only-not-executed"
  coverage_gaps:
    - "Production-scale concurrency not tested"
    - "GraphQL subscriptions not tested"
  credentials_or_pii_in_report: false
```

During real runs, replace `illustrative-only-not-executed` with evidenced outcomes. Never claim “DoS-proof” from small threshold checks alone.

## 26. Common Interpretation Mistakes

### 26.1. “Depth=5 Limit Eliminates the Risk”

False. Shallow queries can pack many aliases, huge lists, or costly fields. Cost, list caps, quotas, and backend guards are all needed.

### 26.2. “Capping Requests at 1,000 Items Is Enough”

Not necessarily. One resolver might scan/sort millions of rows to return a few items; nested pagination also multiplies total work.

### 26.3. “Gateway Allows 100 Requests/Min, So Nobody Can Abuse GraphQL”

A single request can consume thousands of work units without query cost or batching caps. Per-user/tenant cost quotas reflect real load better.

### 26.4. “Using DataLoader Prevents Both N+1 and Data Leaks”

DataLoader mitigates N+1, yet does not replace permissions, batch caps, or cross-tenant/principal cache isolation.

### 26.5. “Disabled Introspection Means the API Cannot Be Abused”

Introspection aids schema discovery; clients can still learn operations from apps, docs, or traffic. Disabling introspection does not replace depth/cost/authorization.

### 26.6. “Persisted Query Hashes Are a Secure Allowlist”

Only when the server **strictly executes pre-approved operations**, disallows arbitrary registration, and bounds variables/cost. APQ caching is not automatically an allowlist.

### 26.7. “HTTP 200 Means Query Succeeded”

GraphQL returns `errors` under HTTP 200 alongside partial data. Parse the payload and inspect against contract.

### 26.8. “HTTP 504 Means Timeouts Protected the Backend”

Not guaranteed. Databases or workers may keep running after the gateway stops waiting. Verify cancellation/DB timeouts and traces.

### 26.9. “ZAP Baseline Found Nothing, So GraphQL Has Query Limits”

Baselines may never craft nested operations or carry valid auth/variables. Zero alerts are not proof of defensive limits.

### 26.10. “Sending More Queries Proves Limits Better”

Unsuitable for controlled testing. Verify near thresholds via **unit/integration tests**, a few approved smoke requests, and side-effect monitoring.

## 27. Practical Scenarios and Analysis

### Scenario A — Short Query, Expensive Resolver

```graphql
query GetReport {
  reportSummary {
    totalCents
  }
}
```

`reportSummary` scans a massive transactions table every time it runs.

**Analysis:** low depth does not bound DB cost. Assign appropriate weights, cache/pre-aggregate if permitted, optimize DB/indexes, and enforce timeouts. Test using mocks or controlled staging data; never trigger full scans in production.

### Scenario B — Nested Field with High Cardinality

`orders(first:3)` contains `items(first:2)`, yet the resolver ignores `first` on the nested field and loads all items.

**Analysis:** valid GraphQL variables/AST cost do not prove DB limits were applied. Inspect repositories and queried row counts; enforce caps at resolvers/DB.

### Scenario C — Two Aliases Multiplying Cost

An operation uses two aliases for the same `orders` branch, each estimated at cost 26 while max operation cost is 30.

**Analysis:** if the cost calculator sums both branches (52 > 30), it should reject. If executors/caches merge actual work, calibrate the estimator accordingly without ignoring aliases altogether.

### Scenario D — Selecting One Operation via `operationName`

A GraphQL document defines two named operations, and the client picks the lightweight one via `operationName`.

**Analysis:** under standard GraphQL semantics only the selected operation executes, unlike HTTP batching. Validation/cost policies should measure the selected operation while enforcing document/fragment bounds; neither blindly sum all unexecuted operations nor skip document-size caps.

### Scenario E — JSON Array Batching

Gateway caps 10 HTTP requests/min while the GraphQL server accepts unbounded JSON-array batching.

**Analysis:** HTTP request rates miss operation counts; disable batching or cap operations/aggregate cost and apply tenant quotas.

### Scenario F — Cursor Pagination Still Slow

`orders(first:2, after:cursor)` occasionally slows down because filters/sorts lack indexes.

**Analysis:** cursors do not guarantee cheap DB queries. Inspect query plans, indexes, token/cursor validation, and backend costs.

### Scenario G — GraphQL Returns 200 with Errors

`orders(first:4)` exceeds cap 3; server returns HTTP 200 with `errors[0].extensions.code="PAGE_LIMIT"` and `data:null`.

**Analysis:** if the contract permits this format and resolvers never ran, the limit may be working properly. Tests must check GraphQL payloads and metrics.

### Scenario H — GraphQL Returns 504 on Slow Query

After gateway timeout, the DB continues running and holding connections.

**Analysis:** ineffective protection. Add deadline/cancel propagation, DB statement timeouts, and concurrency caps.

### Scenario I — Small Tenant Passes, Large Tenant Slows

Same persisted operation and variables; Tenant A has 50 orders while Tenant B has 200,000 orders, causing heavy aggregation time.

**Analysis:** data distribution and query plans affect actual cost. Tune cost models, pre-aggregations, and tenant quotas; never rely solely on tiny staging fixtures.

### Scenario J — Unsafe Shared DataLoader Cache

A loader cache shared across requests/tenants keys solely by order ID without tenant/permission context.

**Analysis:** also introduces **BOLA/data leak** risk. Fix cache scoping/keys and authorization; triage resource and permission flaws separately.

### Scenario K — Omitting `first` Returns All Rows

Schema declares `orders(first: Int)`; caller omits `first`, and resolver defaults to returning every order.

**Analysis:** missing default cap. Apply server-side defaults and hard maximums; complexity analysis must also use bounded default cardinality.

### Scenario L — Alias Count Capped Without Cost

Server allows up to two aliases, yet each alias calls an expensive export field.

**Analysis:** alias count cannot replace field weights and cost budgets. Add auth/queue quotas, cost estimators, and side-effect policies.

### Scenario M — Rejected Due to Expired Token

An over-cost test query receives HTTP 401, and the team marks the cost validator passed.

**Analysis:** wrong. 401 usually means auth/authn rejected first. Fix principal healthcheck and retest within scope; otherwise mark inconclusive.

### Scenario N — Scanner Discovered One URL

ZAP reports crawling `/graphql` with zero high alerts.

**Analysis:** URL coverage misses operations/fields/roles/arguments/cost. Build scenarios using approved query documents.

### Scenario O — Read Query Triggers Side Effects

A poorly designed `Query` field spawns an async export job when accessed.

**Analysis:** read queries must never be assumed harmless. Inspect business semantics, isolate/mock jobs, and avoid active scans until side effects are controlled.

### Scenario P — Long-Lived Subscriptions

A GraphQL app runs subscriptions over WebSockets with many subscribers holding connections open for hours.

**Analysis:** HTTP query depth is insufficient; enforce connection/session caps, auth on subscribe and permission changes, backpressure, and message rate/size limits. Test with bounded lab connections rather than opening massive subscriptions.

### Scenario Q — Cost Prediction Drift

An operation is estimated at cost=20, yet DB traces show 80 queries due to an N+1 resolver.

**Analysis:** estimated cost failed to model backend behavior. Fix N+1 with proper batching, adjust weights, and add metrics and regression tests.

### Scenario R — Over-Threshold Query Parses Slowly Before Rejection

A shallow document packs huge numbers of nodes/fragments, burning CPU in parsing/validation before complexity checks run.

**Analysis:** enforce **input byte/token/AST node limits** and parse/validation budgets/timeouts. Test in local unit labs with tiny documents exceeding small test thresholds—never huge documents on shared staging.

## 28. Exercise: Policy Design for a GraphQL Orders API

Assume a synthetic-only GraphQL schema:

```graphql
type Query {
  orders(first: Int!): [Order!]!
  order(id: ID!): Order
  reportSummary: ReportSummary!
}

type Order {
  id: ID!
  totalCents: Int!
  items(first: Int!): [OrderItem!]!
}

type OrderItem {
  sku: String!
  priceCents: Int!
}

type ReportSummary {
  totalCents: Int!
}
```

### 28.1. Test Policy Design

| Category | Lab policy |
| --- | --- |
| Query depth | Max 3 (excluding root) |
| Estimated complexity | Max 30 |
| `orders(first:)` | 1–3 |
| `items(first:)` | 1–2 |
| Aliases | Max 2 |
| JSON-array batching | Disallowed |
| `reportSummary` | Role `REPORT_READ` only, dedicated field weight |
| Database | Synthetic records and instrumentation only |
| Test execution | Unit tests first, approved staging smoke tests after |

**Question 1:** What is the cost of querying 3 orders × 2 items under Section 7's formula?

**Answer:** 26. Depth 3. Assuming other conditions pass, valid in lab.

**Question 2:** What if a client requests `orders(first:4)`?

**Answer:** Exceeds cap 3; validation should reject before resolvers hit the DB.

**Question 3:** Two aliases of the same cost-26 branch?

**Answer:** Total estimated cost in the model = 52; exceeds budget 30, even though alias count 2 is within cap.

**Question 4:** Should `reportSummary` be allowed just because its depth is 2?

**Answer:** Not by depth alone; verify `REPORT_READ` role, backend cost, and field weight/timeout.

**Question 5:** ZAP baseline reports no alerts—what is the conclusion?

**Answer:** Insufficient evidence. Needs specific requests with variables, auth, oracles, response/errors, and metrics.

**Question 6:** Over-budget query gets 401—conclusion?

**Answer:** Budget was never tested; restore valid session/role first, then retest.

**Question 7:** Query was rejected yet DB query count rose—conclusion?

**Answer:** Investigate whether validators ran after resolvers, async side effects, or mixed traces. Never claim proper rejection from the response alone.

### 28.2. Practical Submission Task

Create a **tabular test plan** without generating real load:

| ID | Operation | Principal | Depth/cost/page | Expected | Actual | Backend calls | Conclusion |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A1 | `orders(first:2)` | test buyer | Within cap | Allow | Not run | Not measured | Not tested |
| A2 | `orders(first:4)` | test buyer | Over page cap | Reject early | Not run | Not measured | Not tested |
| A3 | Two aliases, cost 52 | test buyer | Over cost | Reject early | Not run | Not measured | Not tested |
| A4 | `reportSummary` | buyer without role | Shallow depth | Reject authz | Not run | Not measured | Not tested |
| A5 | `reportSummary` | support with role | Per specific policy | Permitted within quota | Not run | Not measured | Not tested |

Populate `Actual` **only after obtaining evidence**. Never mark unexecuted scenarios as pass.

## 29. Checklist for Assessing GraphQL Resource Abuse

### Preflight and Design

- [ ] Identify GraphQL endpoint, framework, schema version, and deployed artifact.
- [ ] Owner approved hosts, operations, principals, data, and testing window.
- [ ] Identified sensitive operations/fields/resolvers, including pagination and side-effecting mutations.
- [ ] Documented limits across **bytes/AST/depth/aliases/cost/page/batching**, not just one max-depth number.
- [ ] Documented quotas by principal, tenant, and concurrency.
- [ ] Established baseline field/DB/RPC costs and telemetry calibration.
- [ ] Prepared synthetic seed data, sandboxed downstreams, and cleanup mechanisms.
- [ ] Test plan includes controls, near-boundary tests, and stop conditions.
- [ ] Avoided giant queries, floods, real stress tests, or out-of-scope payloads.

### During Testing

- [ ] Use real parsers/schemas/variables; never trust client `estimatedCost` metadata.
- [ ] Resolve fragments/aliases/inline selections using capable tools.
- [ ] Test `first`/`last` and default caps on every list resolver.
- [ ] Check aggregate cost across branches, batching, and selected operations.
- [ ] Verify over-threshold queries reject **before resolvers/backends**.
- [ ] Inspect `data` and `errors` responses, not just HTTP status.
- [ ] Verify principal/role/tenant against permission oracles.
- [ ] Monitor DB queries, RPC fan-out, and cancellation via mocks/staging.
- [ ] Never call HTTP 504/timeouts successful defense.
- [ ] Stop on unexpected side effects or infrastructure anomalies.
- [ ] Redact access tokens, sensitive query variables, and GraphQL response data.

### Remediation and Reporting

- [ ] Hard pagination caps enforced at server and real DB queries.
- [ ] Pre-execution depth/complexity/alias/AST limits configured where appropriate.
- [ ] Cost weights reflect nested lists and real backend work.
- [ ] DataLoader/batching fixes N+1 without leaking data across principals/tenants.
- [ ] Real timeouts, cancellation, concurrency limits, and resource cleanup verified.
- [ ] Cost-aware quotas/rate limits enforced beyond bare request counts.
- [ ] Field/operation authorization enforced prior to expensive work.
- [ ] Unit/integration regressions cover near-threshold queries and multiple roles.
- [ ] SAST Semgrep/CodeQL, DAST ZAP, and metrics correlated to exact deployment revision.
- [ ] Confirmed, false positive, inconclusive, scanner error, and untested separated clearly.
- [ ] Limits policy, tools/versions, scope, expected/actual, and coverage gaps documented.
- [ ] Never claim “DoS-proof” after running only a few small smoke checks.

### Takeaways

- **GraphQL consolidates multiple surfaces behind one URL**. Assess per **operation/field/resolver/arguments/role**, not endpoint counts.
- **Depth caps matter yet are insufficient**: breadth, aliases, fragments, pagination, batching, and resolver cost all drive consumption.
- **Cost estimation is a model**; pair it with runtime caps, quotas, DB timeouts, and telemetry.
- **N+1/DataLoader is a performance problem with security impact** when one request multiplies queries/RPCs; batching must respect tenant/permission boundaries.
- **GraphQL errors and HTTP statuses are not equivalent**; tests must verify both `data/errors` and backend side effects.
- **Semgrep/CodeQL** locate review candidates; **ZAP/DAST** verify partial runtime behavior yet cannot infer cost budgets or business oracles automatically.
- **Controlled testing** relies on **small thresholds, unit/mock tests, isolated staging, request budgets, stop criteria, and synthetic data**—never destructive load to “test limits”.
