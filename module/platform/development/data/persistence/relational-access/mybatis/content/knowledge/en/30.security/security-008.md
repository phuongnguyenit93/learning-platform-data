# Limiting Input-Driven Query Depth and Complexity

A query can bind every value with `#{...}` and still consume resources out of control. Inputs can generate thousands of `IN` elements, numerous `OR` groups, overly wide date ranges, deep pagination offsets, or a relationship tree whose node count grows rapidly.

This is distinct from SQL injection. Query structure may be syntactically valid and authorized, yet its cost exceeds service capacity. In MyBatis applications, bounds must span the request contract, SQL construction, execution duration, and result consumption.

The goal is for authorized read requests to have predictable work scopes while requests exceeding published limits are rejected early.

## 1. What constitutes "input-driven complexity"?

| Input | Work that can be amplified |
|---|---|
| Many IDs in `IN` | Bind parameters, SQL size, parse/plan, and data processing |
| Many `OR` branches | Large condition trees and hard-to-optimize plans |
| Deeply nested filters | Parse/validate/render cost and stack overflow risk if recursion is unbounded |
| Many requested relation expansions | Join fan-out, N+1, or sub-query count |
| Wide time ranges | Input rows scanned or aggregated |
| Arbitrary sorting | Sorting large datasets or lacking suitable access paths |
| Large offsets | Scanning and discarding many rows before returning one page |
| Flexible regex/substring search | Search cost dependent on expression and data |
| Tree/graph queries | Node counts growing by breadth, depth, or cycles |
| Unbounded data exports | Network, memory, connection hold time, and serialization |

Never use a single limit like "max 100 rows per page" as a proxy for all costs. A query can aggregate millions of rows before returning 100 results.

## 2. Syntactic limits differ from resource limits

Three requirements must be verified separately:

```text
Safe syntax:
  Values are bound; structure is controlled by the system.

Valid authorization:
  Tenant, records, and fields are within allowed scope.

Acceptable cost:
  Query shape and input data stay within serving budgets.
```

A safely bound ID list can still be too large. An account permitted to read an entire tenant is still not necessarily allowed to run full-history reports on a synchronous request path.

Limits must also never drop authorization conditions. When a filter is invalid or oversized, reject the request; never strip the filter and run a broader query.

## 3. Define a bounded query language

If the API allows flexible filtering, provide only the capabilities genuinely needed:

- Allowed set of fields.
- Operators valid for each field.
- Maximum number of conditions, groups, and depth.
- Maximum value counts per operator and in total.
- Supported sorts and relation expansions.
- Rules for dates/times, nulls, wildcards, and pagination.

Never accept raw `whereSql`, table names, or arbitrary expressions and pass them into `${...}`. Doing so loses syntactic control and prevents the application from estimating work bounds beforehand.

Specialized requests such as `status`, `fromTime`, `toTime`, and `productIds` are usually easier to protect and optimize than a generic filter language. Introduce nested filters only when the use case truly requires them.

## 4. Use multiple independent budgets

A bounding policy may combine:

| Budget | Example limit types |
|---|---|
| Input size | Request bytes, JSON depth, and string lengths |
| Filter tree | Depth, total nodes, children per group |
| Parameters | Items per list and total values to bind |
| Data scope | Time window, mandatory tenant, supported status set |
| Shape | Join/expand count, nesting levels |
| Results | Parent count, child count, response bytes |
| Execution | Timeout, query count, and concurrency limit |
| Rate | Quotas per principal/tenant/use case |

Numeric thresholds must come from workload, data, and application requirements. Illustrative numbers in this article are not safe defaults for every system.

Request limits must apply early enough. If a parser allocates a giant tree before the validator runs, rejecting afterward fails to protect against parsing cost and input memory usage.

## 5. Check depth and node count with bounded traversal

Suppose an API uses a filter tree containing only `AND`/`OR` groups and conditions on defined fields. A structural validation skeleton in Java 17+ might look like:

```java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.List;

public final class FilterBudgetValidator {
    public sealed interface Node permits Group, Leaf {
    }

    public enum GroupOperator { AND, OR }
    public enum Field { STATE, OWNER_ID, CREATED_AT }
    public enum Operator { EQ, IN, GTE, LT }

    public record Group(
        GroupOperator operator,
        List<Node> children
    ) implements Node {
    }

    public record Leaf(
        Field field,
        Operator operator,
        List<String> values
    ) implements Node {
    }

    private record Pending(Node node, int depth) {
    }

    public record Summary(int nodes, int maxDepth, int values) {
    }

    // Illustrative numbers only for an API contract.
    private static final int MAX_DEPTH = 4;
    private static final int MAX_NODES = 40;
    private static final int MAX_CHILDREN = 8;
    private static final int MAX_VALUES_PER_LEAF = 50;
    private static final int MAX_TOTAL_VALUES = 100;
    private static final int MAX_VALUE_LENGTH = 64;

    public static Summary validate(Node root) {
        if (root == null) {
            throw new IllegalArgumentException("Missing filter");
        }

        Deque<Pending> pending = new ArrayDeque<>();
        pending.push(new Pending(root, 1));
        int nodes = 0;
        int maxDepth = 0;
        int values = 0;

        while (!pending.isEmpty()) {
            Pending item = pending.pop();
            nodes++;
            maxDepth = Math.max(maxDepth, item.depth());
            if (nodes > MAX_NODES || item.depth() > MAX_DEPTH) {
                throw new IllegalArgumentException("Filter exceeds budget");
            }

            if (item.node() instanceof Group group) {
                List<Node> children = group.children();
                if (group.operator() == null || children == null
                        || children.isEmpty()
                        || children.size() > MAX_CHILDREN) {
                    throw new IllegalArgumentException("Invalid filter group");
                }
                for (Node child : children) {
                    if (child == null) {
                        throw new IllegalArgumentException("Null node");
                    }
                    pending.push(new Pending(child, item.depth() + 1));
                }
            } else if (item.node() instanceof Leaf leaf) {
                values += validateLeafShape(leaf);
                if (values > MAX_TOTAL_VALUES) {
                    throw new IllegalArgumentException("Too many filter values");
                }
            }
        }

        return new Summary(nodes, maxDepth, values);
    }

    private static int validateLeafShape(Leaf leaf) {
        if (leaf.field() == null || leaf.operator() == null
                || leaf.values() == null || leaf.values().isEmpty()
                || leaf.values().size() > MAX_VALUES_PER_LEAF) {
            throw new IllegalArgumentException("Invalid condition");
        }
        if (leaf.operator() != Operator.IN && leaf.values().size() != 1) {
            throw new IllegalArgumentException("Wrong argument count for operator");
        }
        if (leaf.field() == Field.STATE
                && leaf.operator() != Operator.EQ
                && leaf.operator() != Operator.IN) {
            throw new IllegalArgumentException("Unsupported operator for STATE");
        }
        if (leaf.field() == Field.CREATED_AT
                && leaf.operator() != Operator.GTE
                && leaf.operator() != Operator.LT) {
            throw new IllegalArgumentException("Unsupported operator for CREATED_AT");
        }
        if (leaf.field() == Field.OWNER_ID
                && leaf.operator() != Operator.EQ
                && leaf.operator() != Operator.IN) {
            throw new IllegalArgumentException("Unsupported operator for OWNER_ID");
        }
        for (String value : leaf.values()) {
            if (value == null || value.length() > MAX_VALUE_LENGTH) {
                throw new IllegalArgumentException("Invalid filter value");
            }
        }
        return leaf.values().size();
    }
}
```

This skeleton validates structure and counts. Values still need typed parsing afterward: IDs must match numeric domains, timestamps must match format/conventions, and statuses must belong to the supported set.

Explicit stack traversal avoids call-stack consumption proportional to input depth. Group limits are checked before pushing children onto the stack, and total node count remains capped during traversal.

Inputs must be data trees parsed per contract, not arbitrary mutable object graphs modified concurrently during validation/rendering. After normalization, use an immutable internal structure for SQL construction.

## 6. Small depth alone is insufficient: bound breadth and total size too

A tree of depth 2 can still contain tens of thousands of conditions at the root. A single `IN` condition can also hold hundreds of thousands of values.

Therefore, enforce simultaneously:

```text
Maximum depth
+ total node count
+ children per group
+ values per leaf
+ total value count
+ length per value
```

Do not normalize a giant list before checking its element count. Enforce limits at the parser/request layer and on raw input counts first, then deduplicate to reduce actual bind parameters.

When two lists combine across complex branches or relations, total item count does not capture full cost. Evaluate combinations capable of generating many branches, joins, or large intermediate row sets.

## 7. Complexity scoring is only an auxiliary tool

An API can assign different weights to capabilities:

```text
Estimated score
  = sum of condition weights
  + OR branch cost
  + expanded relation cost
  + special sort/aggregation cost
```

An ID comparison usually behaves differently from an arbitrary substring search on a large text column. However, such a score is an application admission rule, not an exact prediction of database CPU or page reads.

A very large tenant can make a low-node query expensive. Hard limits on structure, data scope, and timeouts must still exist alongside a scoring model.

Avoid making formulas so complex that you cannot explain why a request was rejected. Record score components by category without placing sensitive data in logs.

## 8. Map validated filters to system-owned SQL

For a specialized search API, XML with a constrained shape can be used:

```xml
<select id="searchOrders"
        resultMap="orderListRowMap"
        timeout="3">
  SELECT
    o.id,
    o.order_code,
    o.state,
    o.total_amount,
    o.created_at
  FROM purchase_order o
  WHERE o.tenant_id = #{tenantId}
    AND o.owner_id = #{actorId}
    AND o.created_at &gt;= #{fromTime}
    AND o.created_at &lt; #{toTime}
  <if test="states != null and states.size() > 0">
    AND o.state IN
    <foreach collection="states" item="state"
             open="(" separator="," close=")">
      #{state}
    </foreach>
  </if>
  ORDER BY o.created_at DESC, o.id DESC
  LIMIT #{limit}
</select>
```

The example uses `LIMIT` syntax suited for PostgreSQL. The service must validate time range, `states`, and `limit` before calling the mapper; the timeout value is purely illustrative.

For general filter trees, a renderer/DSL must map field/operator enums to static structures and bind values separately. Never treat node-count validation as sufficient reason to accept a raw `filterSql` string from a client.

Mandatory permission predicates must sit outside optional filter blocks. A user-built filter must never introduce an `OR` branch that disables tenant or ownership checks.

## 9. Limit bind parameter counts both before and after SQL construction

MyBatis `foreach` generates multiple placeholders, and dynamic SQL can emit extra parameters across various sections.

Account for:

- Total input elements across supported lists.
- Fixed parameters such as tenant, actor, timestamps, and limit.
- Values referenced at multiple SQL positions.
- Parameters added by plugins or transformations.

Where needed, inspect `BoundSql.getParameterMappings().size()` in appropriate diagnostic/verification paths to confirm input bounds yield the expected bind count. Place this check at the proper stage if plugins further modify SQL.

The final count must fit well within driver/database capabilities and application budgets, not sit right on the technical ceiling. A statement with a legal bind count can still be too expensive for frequent execution.

Splitting a list across multiple queries does not eliminate cost. It turns one large statement into several statements and still needs budgets for total query count, time, and transactions.

## 10. Constrain time ranges and pagination

A datetime filter should have an explicit contract:

- Is omitting one end of the range allowed?
- `fromTime` must be less than `toTime`.
- What is the maximum span allowed by the use case?
- Are half-open intervals or other boundary rules used?
- What data types and timezones apply?

Never let an omitted start date default to "from the beginning of history" if the query path was designed only for small windows.

For pagination, validate that limit is positive and capped. Offset must be non-negative, arithmetic must not overflow, and a suitable cap must apply. When paging sequentially through ordered data, keyset pagination can replace huge offsets.

Keyset pagination also requires fixed filters/sorts and tie-breaking keys. It does not magically make heavy aggregation queries or unindexed searches cheap.

If full-history reporting is a valid feature, isolate it into a dedicated use case with matching resources and delivery mechanisms rather than quietly loosening list API limits.

## 11. Limit relation expansions and sub-queries

Parameters such as `include=items,payments,history,...` can sharply amplify cost. Define:

| Limit | Purpose |
|---|---|
| Allowed relation list | Do not expose every link in the data model |
| Relations per request | Bound joins/sub-queries |
| Expansion depth | Prevent unbounded nested traversal |
| Children per parent | Avoid a parent with a huge collection |
| Total queries and returned data | Control whole-request amplification |

Joining two one-to-many collections can produce a Cartesian product of intermediate rows. Nested selects can cause N+1 queries, while lazy loading can defer costs until response serialization.

One approach is querying the parent page first and then batch-fetching children within bounded scope and counts. When a relation is large, provide a dedicated paginated endpoint for that relation rather than embedding everything.

Query budgets must be tracked per operation/request properly. Never use a global mutable counter inside a plugin shared across threads.

## 12. Recursive queries must bound depth during expansion

For trees or graphs, capping rows in Java after reading everything does not stop the database from doing heavy recursive work.

The following PostgreSQL example caps depth and avoids revisiting IDs already on the current path:

```sql
WITH RECURSIVE walk AS (
    SELECT
        n.tenant_id,
        n.id,
        n.parent_id,
        1 AS depth,
        ARRAY[n.id] AS path
    FROM tree_node n
    WHERE n.tenant_id = #{tenantId}
      AND n.owner_id = #{actorId}
      AND n.id = #{rootId}

    UNION ALL

    SELECT
        n.tenant_id,
        n.id,
        n.parent_id,
        w.depth + 1,
        w.path || n.id
    FROM tree_node n
    JOIN walk w
      ON n.tenant_id = w.tenant_id
     AND n.parent_id = w.id
    WHERE n.owner_id = #{actorId}
      AND w.depth < #{maxDepth}
      AND NOT (n.id = ANY(w.path))
)
SELECT id, parent_id, depth
FROM walk
ORDER BY depth, id
LIMIT #{maxRows};
```

In XML mappers, `<` in the depth condition must be escaped or placed in appropriate XML syntax. This example assumes traversing only nodes belonging to the current owner; actual tree permission policies must be defined separately.

The root has depth 1. `maxDepth` must be validated by the service to lie within a small permitted range; never trust an arbitrary integer from the request.

More importantly, depth does not bound breadth. A shallow tree where each node has many children can still grow huge. A final `LIMIT`, especially after sorting or other processing, does not guarantee the database only visits `maxRows` nodes.

Combine scope, structural, row-count, and timeout limits; for graphs, also define explicit cycle and path policies.

## 13. `LIMIT`, `fetchSize`, and `RowBounds` serve different roles

| Mechanism | What to understand |
|---|---|
| Vendor SQL `LIMIT`/pagination | Caps output by query position; does not always bound prior work |
| JDBC fetch size | Hint/batching mechanism for fetching rows per driver; not a total row ceiling |
| MyBatis `RowBounds` | Logical limit under MyBatis contract; not pushed down as database SQL pagination by default |
| Cursor | Enables incremental consumption where supported; does not inherently cap duration or row count |
| Response limit | Protects returned payload and serialization; must pair with database-side controls |

A `COUNT`, `GROUP BY`, or top-N sort query can process vast data before emitting a small result. Always inspect execution plans for supported filter branches.

If using cursors to export data, hold sessions/transactions and resources across the actual consumption lifecycle, and close cursors on completion or client disconnect. Do not bound only the time until the mapper returns a cursor object.

## 14. Timeouts are a safety net, not a cost model

MyBatis supports configuring statement timeouts, such as the `timeout` attribute on a select or corresponding defaults. Statement timeout is expressed in seconds and still depends on driver/database enforcement of that contract.

Distinguish:

```text
Waiting for connection from pool
+ building/binding query
+ database execution
+ fetching all results
+ mapping/serialization
= total operation duration
```

A statement timeout does not cover every piece above. Transaction timeouts, network/read timeouts, and request deadlines each have distinct roles.

Canceling a Java task or ending an HTTP response does not prove SQL stopped on the server. Verify driver cancellation behavior and post-error transaction/connection handling under the actual configuration.

Never automatically retry a heavy query immediately on timeout. Retries can multiply the load causing the incident; for writes, idempotency and executed state must also be considered.

## 15. Concurrency and rate limits for expensive use cases

A valid single request does not guarantee thousands of concurrent identical requests remain valid for system load.

You may need:

- Concurrency caps for heavy reports.
- Quotas per actor, tenant, or operation type.
- Bounded queues with bounded wait times.
- Background execution paths for large exports/reports.
- Rejection policies when capacity is exhausted, instead of unbounded queuing.

The connection pool is not the sole place to throttle all kinds of work. If heavy queries occupy all connections, small operations suffer too.

Limits should reflect fairness and measured capacity. Never treat an admin role as justification to disable all resource bounds on shared serving paths.

## 16. A testable request-processing pipeline

An overall flow:

```text
Limit bytes and depth when reading/parsing request
  -> verify identity, tenant, and action permissions
  -> verify allowed fields/operators/sorts/expands
  -> limit depth/nodes/lists/ranges/pages
  -> normalize into typed, stable internal structures
  -> check aggregate budget for the use case
  -> construct system-controlled SQL, bind values
  -> execute with timeouts and concurrency bounds
  -> consume/close results within bounds
  -> emit metrics and appropriate rejection reasons
```

Input errors should return a clear contract, such as "filter too complex" or "time range exceeds limit". Never silently truncate part of a filter tree and return data as if the full request had been honored.

If an API intentionally clamps limits or drops an invalid option, that behavior must be explicitly designed and documented. For permission or filter conditions that could broaden results, rejecting is generally easier to verify than silent fallback.

## 17. Test at boundaries and prove the mapper is not called

Limit checks should cover both at-threshold and over-threshold cases:

| Case | Expected |
|---|---|
| Depth equal to limit | Processed if other conditions are valid |
| Depth one over limit | Rejected before SQL construction/execution |
| Shallow yet very wide tree | Blocked by total node/child count |
| One very long list | Blocked by element count |
| Many small lists with huge total | Blocked by aggregate budget |
| Thousands of duplicate IDs | Blocked by parse/input limits rather than passing via deduplication |
| Unsupported operator for field | Rejected; never drops the condition |
| Missing or overly wide time range | Matches contract behavior |
| Negative or oversized limit/offset | Sends no out-of-range query |
| Invalid permission filter | Never widens into a broad query |

For requests rejected at the validator, assert the mapper was never invoked. This proves limits are enforced before database cost is incurred.

Testing the parser is also important: a validator enforcing depth cannot rescue a recursive parser that already failed before finishing the tree.

## 18. Integration tests with skewed data distributions

Small, uniform datasets easily mask costs. Include scenarios such as:

- One tenant with substantially more rows than other tenants.
- Very common statuses versus rare statuses.
- Deep trees, very wide trees, and cyclic data if the model permits such faults to arise.
- Parents with huge numbers of children.
- Sorting large datasets across supported options.
- Aggregation queries scanning many rows while returning few groups.

Inspect plans, latency, query counts, relevant intermediate row counts, and end-to-end memory. A query under the score threshold still needs review if real data pushes it past budget.

For timeouts/cancellations, verify database-side behavior, transaction status, and connection return to the pool. Do not verify only that Java throws an exception within the expected time.

Run heavy scenarios in controlled test environments rather than treating live serving paths as an unprepared load testbed.

## 19. Observe via structural metrics, never dump entire filters

Useful metrics:

| Metric | Meaning |
|---|---|
| Rejected requests by reason | Which limits are hit most often |
| Depth, node, and total value distributions | Real-world input shapes |
| Statement ID / query branch | Tie cost back to mappers |
| Query counts and returned row counts | Spot N+1 or overly broad results |
| Latency, timeouts, cancellations, errors | Track end-to-end cost |
| Connection/queue wait times | Separate resource contention from SQL time |
| Response bytes and memory | Catch post-database amplification |

Never use individual filter values as metric labels, as that explodes label cardinality and can expose sensitive data. Grouping by use case, filter type, or size buckets is usually better.

Limits need review as data and features evolve. Raising thresholds must be backed by load/plan evidence, not merely because one specific request was rejected.

## 20. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| Used `#{...}`, so the query is harmless | Binding does not bound the work of a valid query |
| Has `LIMIT`, so only that many rows are read | Sort/aggregate/join can process far more before `LIMIT` |
| Limiting depth is enough | Breadth, value counts, and relation counts still matter |
| Fetch size caps total results | It does not limit total returned rows |
| Cursors need no budget | They still hold resources and incur processing/transfer cost |
| Splitting `IN` into multiple queries solves everything | Total query count and duration budgets are still needed |
| Timeout means the database stopped immediately | Depends on driver/database and cancellation mechanics |
| Bad input should drop the filter for usability | Can broaden queries or break constraints |
| Fast on sample data is good enough | Production distributions and scale can differ drastically |

## 21. Practical guiding rules

Enforce bounds upon receiving input, before constructing SQL, and before incurring heavy work. Combine caps on structure, parameter counts, data scope, result shape, and execution instead of placing all hope in a single timeout.

Keep filters to a finite language, bind values, keep mandatory authorization outside optional sections, and reject requests violating the contract. Use representative data alongside execution plans to tune limits, and verify both early rejection and resource cleanup when a query is stopped.