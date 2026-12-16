# Pushing Filtering and Field Selection Closer to the Source

A dataflow pipeline typically reads data from a source, decodes records, filters out unneeded records, selects fields needed for computation, and only then transfers data across the network or to subsequent operators. If filtering and projection sit too far from the source, the system must read, decode, buffer, and transmit far more data than necessary. **Predicate pushdown** moves filtering conditions toward the source; **projection pushdown** asks the source to return only the fields needed.

These two optimizations reduce the volume of data flowing through the pipeline, lowering network traffic, memory pressure, and CPU spent on downstream operators. When a source supports partition pruning, indexes, statistics, or columnar storage, they can also reduce the physical data read. However, pushing operations down to a source is only valid when the source implements the exact same semantics as the pipeline and the connector genuinely supports those operations.

This lesson belongs to the **Graph Optimization** chapter of the **DATAFLOW_PROGRAMMING** module. It explains predicate/projection pushdown, how an optimizer transforms a logical plan, source connector capabilities, residual filters, field dependencies through expressions, semantic limits at joins/aggregates/limits/windows, cost/selectivity, columnar data, and streaming. A Java 17 example builds a small logical plan and pushes filters and projections into the scan when the source supports them.

## 1. Why Move Operations Closer to the Source?

Suppose a source has 10 million events. Each deserialized record takes roughly 1,200 bytes, yet downstream only needs 2 fields and retains only 8% of events.

If the pipeline reads all records and forwards full records over the network:
- Forwarded data is approximately 12 GB.
- 9.2 million records are discarded at a downstream operator.
- CPU, buffers, and network were spent on data that does not contribute to the result.

If the source can filter before sending and return only the required fields, forwarded data drops dramatically. Assuming the two selected fields average 96 bytes total, downstream receives roughly:

\[
10{,}000{,}000 \times 0.08 \times 96
= 76{,}800{,}000 \text{ bytes}
\]

That is about 76.8 MB, far lower than 12 GB in the example. This calculation illustrates bytes transferred; how much physical I/O decreases also depends on storage format, indexes, partition metadata, and source filtering capabilities.

~~~mermaid
flowchart LR
    subgraph Before["Before optimization"]
      A["Source: 10M records<br/>1,200 B/record"] --> B["Deserialize everything"]
      B --> C["Filter: keep 8%"]
      C --> D["Project: keep 2 fields"]
      D --> E["Downstream"]
    end
    subgraph After["After optimization"]
      F["Source scan"] --> G["Filter at source<br/>keep 8%"]
      G --> H["Project at source<br/>2 fields"]
      H --> I["Downstream"]
    end
~~~

The goal is not always to push every operator to the source. The goal is to move operations that **can execute equivalently and beneficially** as close as possible to where data is read.

## 2. What Is Predicate Pushdown?

A predicate is a Boolean expression used to decide whether a record is kept. Predicate pushdown moves this expression into the source scan or connector so the source discards records before passing them to the rest of the graph.

Example initial logical plan:

~~~sql
SELECT event_id, tenant_id
FROM events
WHERE event_type = 'click'
  AND tenant_id = 'tenant-7';
~~~

An unoptimized plan might look like:

~~~mermaid
flowchart TD
    S["Scan events: read all columns, all records"]
    F["Filter event_type='click' AND tenant_id='tenant-7'"]
    P["Project event_id, tenant_id"]
    N["Network / downstream"]
    S --> F --> P --> N
~~~

After pushdown:

~~~mermaid
flowchart TD
    S["Source scan"]
    F["Pushed predicate<br/>event_type='click' AND tenant_id='tenant-7'"]
    P["Pushed projection<br/>event_id, tenant_id"]
    N["Network / downstream"]
    S --> F --> P --> N
~~~

The predicate is sent in the scan request. The connector or storage engine applies the condition and returns only matching rows.

### 2.1. Predicate Forms Commonly Eligible for Pushdown

Depending on the source, the following expressions often have pushdown support:
- Column comparison with a literal: `status = 'active'`.
- Numeric comparisons: `amount >= 100`.
- Ranges: `created_at >= t1 AND created_at < t2`.
- `IS NULL` or `IS NOT NULL`.
- `IN (...)` with a bounded set of values.
- Certain Boolean operations `AND`, `OR`, `NOT`.
- Prefix/range conditions matching an index or partition key.

A connector may support `=`, yet not support regexes, UDFs, or arbitrary casts. The optimizer must query capabilities instead of assuming every predicate can be pushed.

### 2.2. Filter Pushdown Does Not Automatically Reduce Storage Scans

If a Parquet file has row-group statistics, a predicate can skip entire row groups without reading all pages. If the source is a database with an index, the query planner may pick an index scan. If the source is Kafka and the connector filters inside the consumer, the broker still has to transmit messages to the consumer; the main benefit lies in deserialization, downstream operators, and internal networking.

Distinguish between:
- **Source-side filtering:** the connector or storage system applies the condition.
- **Partition pruning:** skipping partitions that cannot contain matching rows.
- **Row-group/page pruning:** skipping data regions using statistics.
- **Executor-side filtering:** the consumer reads records first and then discards them; this is not true pushdown to the source.

## 3. What Is Projection Pushdown?

Projection selects fields or computes expressions from an input field set. Projection pushdown asks the source to read/return only the columns needed downstream.

For example, a query only uses `event_id`, `tenant_id`, and `event_type`, while the schema also includes `payload`, `debug_blob`, `headers`, and `raw_json`:

~~~sql
SELECT event_id, tenant_id
FROM events
WHERE event_type = 'click';
~~~

The source does not necessarily need to decode or transmit `debug_blob` and `raw_json` if the format/connector supports selective column reads.

### 3.1. Columns to Keep Are Not Just Output Columns

The optimizer must analyze all downstream dependencies. A column may not appear in the final output yet still be needed to:
- Evaluate residual filters at the executor.
- Compute join keys.
- Compute grouping keys or aggregates.
- Sort or paginate.
- Compute event-time windows and watermarks.
- Deduplicate by business key.
- Check versions, partitions, or routing.
- Evaluate map/derived expressions.
- Write error logs or dead-letter records per contract.

For example, if the source does not support filtering `event_type = 'click'`, the filter still runs at the executor. In that case, `event_type` must remain in the projection even though the final output does not return that field.

### 3.2. Required-Column Analysis

The optimizer typically walks backward from output to source:
1. Collect fields requested by the output.
2. Find dependencies of projection expressions.
3. Add fields used in residual filters.
4. Add join/group/order/window keys.
5. Continue mapping dependencies through operators.
6. Send the minimal field set the source can return.

This is backward dataflow analysis: tracing from where data is consumed back to where data is produced.

## 4. Combining Predicate and Projection Pushdown

The two optimizations are usually applied together. Predicate determines **which rows** are kept; projection determines **which fields** are kept.

Example:
- The source has 20 columns.
- The filter needs `event_type` and `tenant_id`.
- Output needs `event_id` and `tenant_id`.
- The source supports filtering on `event_type`, `tenant_id` and supports projection.

The connector can evaluate `event_type` and `tenant_id` internally while returning only `event_id` and `tenant_id` to the executor. `event_type` does not need to reach downstream if the filter was completely executed at the source.

If the connector only supports part of the predicate, the remainder becomes a residual filter and its referenced columns must be returned.

| Component | Source fully supports | Source partially supports |
| --- | --- | --- |
| Predicate | Send entire predicate down to scan | Push supported subset, keep residual filter |
| Projection | Return only output columns | Return output columns plus residual-filter columns |
| Correctness | Source semantics must be equivalent | Executor continues applying residual condition |
| Plan | Scan has pushed filters and selected columns | Scan has pushed subset, remaining Filter stays at executor |

## 5. Logical Plan and Physical Plan

Optimizers usually operate on the logical plan before selecting physical execution.

- **Logical plan** describes intent: Scan, Filter, Project, Join, Aggregate.
- **Physical plan** describes execution mechanics: index scan, columnar scan, vectorized filter, hash join, network exchange.
- **Source pushdown request** is the predicate/projection accepted by the connector.

Example:

~~~text
Logical:
Project[event_id, tenant_id]
  Filter[event_type = 'click']
    Scan[events, columns = all]

Optimized logical:
Project[event_id, tenant_id]
  Scan[events,
       pushedFilter = event_type = 'click',
       columns = {event_id, tenant_id}]

Physical:
ColumnarSourceScan(
  predicate = event_type = 'click',
  readColumns = {event_id, tenant_id}
)
~~~

A source may accept a predicate yet the physical engine still chooses a full scan because the table is small or selectivity is low. Pushdown makes the condition available at the source; the cost-based planner decides how the source executes it.

## 6. Connector Capabilities and Residual Filters

Not every source supports the same set of operations. Connectors should explicitly advertise their capabilities.

Example capabilities:
- Filtering on specific columns.
- Operators `=`, `<`, `<=`, `IN`, `IS NULL`.
- Boolean `AND`/`OR`.
- Projection.
- Specific casts or functions.
- Limit/top-N.
- Aggregate pushdown.
- Predicates on partition keys.

### 6.1. Full Pushdown or Partial Pushdown?

Suppose the predicate is:

~~~sql
status = 'active'
AND normalize(email) = 'user@example.com'
~~~

The connector supports comparing `status`, but does not support the `normalize` function. The optimizer can:
1. Push `status = 'active'`.
2. Keep `normalize(email) = ...` as a residual filter.
3. Ask the source to also return `email`.
4. Have the executor evaluate the residual part after receiving rows.

Dropping the residual condition just because part of the predicate was pushed will leak invalid rows into results. Pushing an inequivalent predicate may drop valid rows.

### 6.2. Not Pushing Down Is Also a Valid Decision

Keep the filter at the executor when:
- The connector does not advertise the capability.
- The predicate contains a non-serializable UDF.
- Source semantics differ from runtime semantics.
- The cost of sending the predicate or issuing a remote query outweighs the benefit.
- The predicate depends on state available only after an operator.
- Specific ordering or side effects must be preserved.

The optimizer must preserve correctness first, then optimize performance.

## 7. Semantic Equivalence Before Pushdown

Predicate pushdown is a program transformation. It is valid only when observable results before and after transformation are equivalent under the contract.

### 7.1. Null and Three-Valued Logic

SQL uses three-valued logic: TRUE, FALSE, and UNKNOWN. The condition `column = 10` on NULL evaluates to UNKNOWN; the row is not kept by WHERE.

If a source uses different null semantics—for example, treating NULL as 0 or an empty string—pushdown can change the row set. The optimizer must understand connector semantics and data types.

### 7.2. Casts, Overflow, and Precision

Systems may differ on:
- String-to-number casting.
- Decimal rounding.
- Integer overflow.
- Timestamp comparisons and timezones.
- String collation/case sensitivity.
- NaN and floating-point comparisons.

For instance, `amount > 10.0` can differ when one side uses exact decimals and the other converts to binary floating point. Do not push down unless equivalent comparison semantics are proven or the connector exposes an explicit compatible mode.

### 7.3. Nondeterministic Functions and Side Effects

Functions such as random, current time, or UDFs with side effects should not be moved arbitrarily. If a filter uses `random() < 0.1`, evaluating at the source versus the executor can yield different row sets. If a function emits audit events, pushdown can also alter side-effect counts.

Typically only deterministic, side-effect-free predicates that the optimizer can serialize and the source can evaluate with equivalent semantics should be pushed.

### 7.4. Error Behavior

A cast may throw an error at the executor whereas the source returns NULL, or vice versa. Pushdown can change which records fail, when failures occur, and how the pipeline dead-letters. If error behavior is part of the business contract, keep the evaluation site or use a compatible mode.

## 8. Operator Boundaries Requiring Caution

Some operations do not permit pushing filters past them arbitrarily.

### 8.1. Project and Aliases

With:

~~~sql
SELECT amount * tax_rate AS tax
FROM invoices
WHERE tax > 100;
~~~

A predicate on the alias `tax` must be mapped back to `amount * tax_rate > 100`. Push only if the source supports that expression and the rewrite preserves null, precision, overflow, and error semantics.

### 8.2. Limit and Top-N

With `LIMIT 10`, filtering before limit and filtering after limit can return different results. If the source takes the first 10 rows and the executor filters, only 3 rows may remain; if filtering happens first and then 10 rows are taken, 10 rows may be returned. Operator order must be preserved correctly.

### 8.3. Sort

A filter can sometimes be pushed past a sort because dropping rows before sorting does not alter the relative order of remaining rows. However, when combined with limit/top-N, pagination, or nondeterministic tie-breaking, separate analysis is required.

### 8.4. Aggregate and Group By

A filter on input columns can be pushed before aggregation if it carries WHERE semantics. A filter on aggregate results is HAVING and cannot be turned into WHERE in general.

~~~sql
SELECT tenant_id, COUNT(*)
FROM events
WHERE event_type = 'click'
GROUP BY tenant_id
HAVING COUNT(*) > 100;
~~~

`event_type = 'click'` can be pushed down to the scan. `COUNT(*) > 100` depends on group results and remains a post-aggregate filter, unless the source supports equivalent aggregate/HAVING pushdown.

### 8.5. Join

For an inner join, a filter referencing columns from only one side can usually be pushed to that side. For an outer join, a WHERE filter can eliminate NULL-extended rows and turn outer join behavior into inner-like behavior. Pushing a filter past an outer join requires proving the condition and position remain equivalent.

### 8.6. Window and Event Time

A filter can affect the set of events entering a window. If a predicate drops an event-time field or events required for watermarks/timers, the pipeline may close windows at different times or produce wrong results.

Preserve event-time fields, partition keys, and watermark metadata. Only push a filter before a window when event-time, late-event, and allowed-lateness semantics remain intact.

## 9. Cost, Selectivity, and Filter Ordering

Predicate pushdown can reduce downstream data, yet it does not always reduce total cost.

Factors to consider:
- Selectivity: fraction of rows remaining after filtering.
- Predicate evaluation cost: cost of computing the condition.
- Source scan cost: reading files, indexes, or partitions.
- Network transfer cost.
- Decode/deserialize cost.
- Remote query latency and request overhead.
- Cache locality and vectorization potential.
- Number of source calls or cursor opens required.

Selectivity is commonly expressed as:

\[
selectivity = \frac{rows\_after\_filter}{rows\_before\_filter}
\]

The smaller the selectivity, the more rows the filter removes. However, a complex predicate can cost more CPU than the network saved, especially if the source must call a remote UDF per row.

### 9.1. Choosing Condition Order

In an executor, cheap and highly selective conditions should typically be evaluated early to reduce the rows passing through costlier conditions. However, do not reorder expressions with side effects or that can throw errors if error order is part of the contract.

If a source has an index on `tenant_id`, a tenant predicate can prune scans much more strongly than an `event_type` predicate. The cost model should rely on statistics and physical source capabilities, not merely condition count.

### 9.2. Estimating Benefit

Benefit can be estimated as:

~~~text
benefit =
    downstreamBytesSaved
  + downstreamCpuSaved
  + networkCostSaved
  - sourcePredicateCost
  - remoteCallOverhead
~~~

This is a conceptual model. Real planners need unified cost units or workload-specific weights.

## 10. Practical Example: Filtering Click Events and Selecting Required Fields

Suppose an event source has the schema:

| Column | Role |
| --- | --- |
| `event_id` | Event ID required in output |
| `tenant_id` | Filter and output |
| `event_type` | Filter |
| `event_time` | Used for windowing |
| `payload` | Not needed for this computation |
| `debug_blob` | Not needed |
| `raw_json` | Not needed |

Requirement: count click events per tenant in each minute.

A sensible plan:
1. Source filters `event_type = 'click'` if the connector supports it.
2. Source returns only `tenant_id`, `event_time`, and `event_id` if downstream needs event identity.
3. Executor places records into a tumbling window by `event_time`.
4. Aggregate by tenant.
5. Output counts per window.

Do not drop `event_time` merely because it does not appear in the output table; it is required for window assignment and watermarks. `event_type` can be omitted from returned columns if the source already applied the filter completely.

### 10.1. When the Source Does Not Support the `event_type` Filter

If the source cannot filter:
- The scan must still return `event_type`.
- The executor keeps a residual Filter.
- Projection drops only the other unused fields.
- After filtering, records enter the window operator.

This is still useful projection pushdown even though the predicate could not be pushed.

### 10.2. When the Source Supports Filtering but Not Projection

The source can eliminate rows early while still returning all columns. The pipeline saves downstream CPU and network from fewer rows, though not bytes per row. An optimizer should track each pushdown capability independently.

## 11. Java 17: Simple Logical-Plan Optimizer

The following example illustrates two rules:
- Push a Filter directly above a Scan down to the source when the predicate is deterministic and the connector supports the full expression.
- Propagate required columns from Project backward down to Scan. If Filter remains at the executor, columns referenced by the predicate are retained as well.

This is an illustrative optimizer for a small logical plan consisting of Scan, Filter, and Project. It does not replace a production database or stream processor planner.

~~~java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class PushdownOptimizer {
    sealed interface Expr permits Column, Literal, Eq, GreaterThan, And, IsNotNull {}

    record Column(String name) implements Expr {}
    record Literal(Object value) implements Expr {}
    record Eq(Column column, Literal literal) implements Expr {}
    record GreaterThan(Column column, Literal literal) implements Expr {}
    record And(Expr left, Expr right) implements Expr {}
    record IsNotNull(Column column) implements Expr {}

    sealed interface Plan permits Scan, Filter, Project {}

    record SourceCapabilities(
        boolean projectionPushdown,
        Set<String> filterableColumns,
        Set<String> supportedOperators
    ) {
        SourceCapabilities {
            filterableColumns = Set.copyOf(filterableColumns);
            supportedOperators = Set.copyOf(supportedOperators);
        }

        boolean supports(Expr expression) {
            if (expression instanceof Eq eq) {
                return filterableColumns.contains(eq.column().name())
                    && supportedOperators.contains("EQ");
            }
            if (expression instanceof GreaterThan gt) {
                return filterableColumns.contains(gt.column().name())
                    && supportedOperators.contains("GT");
            }
            if (expression instanceof IsNotNull notNull) {
                return filterableColumns.contains(notNull.column().name())
                    && supportedOperators.contains("IS_NOT_NULL");
            }
            if (expression instanceof And and) {
                return supportedOperators.contains("AND")
                    && supports(and.left())
                    && supports(and.right());
            }
            return false;
        }
    }

    record Scan(
        String source,
        Set<String> availableColumns,
        Set<String> projectedColumns,
        List<Expr> pushedFilters,
        SourceCapabilities capabilities
    ) implements Plan {
        Scan {
            availableColumns = Set.copyOf(availableColumns);
            projectedColumns = Set.copyOf(projectedColumns);
            pushedFilters = List.copyOf(pushedFilters);
        }

        Scan withFilter(Expr filter) {
            List<Expr> next = new ArrayList<>(pushedFilters);
            next.add(filter);
            return new Scan(
                source, availableColumns, projectedColumns, next, capabilities
            );
        }

        Scan withProjection(Set<String> columns) {
            return new Scan(
                source, availableColumns, columns, pushedFilters, capabilities
            );
        }
    }

    record Filter(
        Expr predicate,
        boolean deterministic,
        Plan input
    ) implements Plan {}

    record Project(
        Map<String, Expr> outputs,
        Plan input
    ) implements Plan {
        Project {
            outputs = Map.copyOf(outputs);
        }
    }

    public static Plan optimize(Plan root) {
        Plan filtered = pushFilters(root);
        return pushProjection(filtered);
    }

    private static Plan pushFilters(Plan plan) {
        if (plan instanceof Scan) {
            return plan;
        }

        if (plan instanceof Project project) {
            return new Project(
                project.outputs(),
                pushFilters(project.input())
            );
        }

        Filter filter = (Filter) plan;
        Plan child = pushFilters(filter.input());

        if (child instanceof Scan scan
                && filter.deterministic()
                && scan.capabilities().supports(filter.predicate())) {
            return scan.withFilter(filter.predicate());
        }

        return new Filter(
            filter.predicate(),
            filter.deterministic(),
            child
        );
    }

    private static Plan pushProjection(Plan plan) {
        if (!(plan instanceof Project project)) {
            return plan;
        }

        Set<String> required = new LinkedHashSet<>();
        for (Expr expression : project.outputs().values()) {
            required.addAll(referencedColumns(expression));
        }

        return new Project(
            project.outputs(),
            pruneBelow(project.input(), required)
        );
    }

    private static Plan pruneBelow(Plan plan, Set<String> required) {
        if (plan instanceof Scan scan) {
            if (!scan.capabilities().projectionPushdown()) {
                return scan;
            }

            Set<String> selected = new LinkedHashSet<>(required);
            selected.retainAll(scan.availableColumns());
            return scan.withProjection(selected);
        }

        if (plan instanceof Filter filter) {
            Set<String> childRequired = new LinkedHashSet<>(required);
            childRequired.addAll(referencedColumns(filter.predicate()));

            return new Filter(
                filter.predicate(),
                filter.deterministic(),
                pruneBelow(filter.input(), childRequired)
            );
        }

        Project inner = (Project) plan;
        Map<String, Expr> keptOutputs = new LinkedHashMap<>();
        Set<String> childRequired = new LinkedHashSet<>();

        for (Map.Entry<String, Expr> entry : inner.outputs().entrySet()) {
            if (required.contains(entry.getKey())) {
                keptOutputs.put(entry.getKey(), entry.getValue());
                childRequired.addAll(referencedColumns(entry.getValue()));
            }
        }

        return new Project(
            keptOutputs,
            pruneBelow(inner.input(), childRequired)
        );
    }

    private static Set<String> referencedColumns(Expr expression) {
        Set<String> result = new LinkedHashSet<>();
        collectColumns(expression, result);
        return result;
    }

    private static void collectColumns(Expr expression, Set<String> result) {
        if (expression instanceof Column column) {
            result.add(column.name());
        } else if (expression instanceof Eq eq) {
            result.add(eq.column().name());
        } else if (expression instanceof GreaterThan gt) {
            result.add(gt.column().name());
        } else if (expression instanceof IsNotNull notNull) {
            result.add(notNull.column().name());
        } else if (expression instanceof And and) {
            collectColumns(and.left(), result);
            collectColumns(and.right(), result);
        }
    }

    public static void explain(Plan plan, String indent) {
        if (plan instanceof Scan scan) {
            System.out.println(indent + "Scan[" + scan.source() + "]");
            System.out.println(indent + "  columns=" + scan.projectedColumns());
            System.out.println(indent + "  pushedFilters=" + scan.pushedFilters());
        } else if (plan instanceof Filter filter) {
            System.out.println(indent + "Filter[" + filter.predicate() + "]");
            explain(filter.input(), indent + "  ");
        } else {
            Project project = (Project) plan;
            System.out.println(indent + "Project[" + project.outputs() + "]");
            explain(project.input(), indent + "  ");
        }
    }

    public static void main(String[] args) {
        SourceCapabilities capabilities = new SourceCapabilities(
            true,
            Set.of("event_type", "tenant_id"),
            Set.of("EQ", "AND")
        );

        Scan scan = new Scan(
            "events",
            Set.of(
                "event_id", "tenant_id", "event_type",
                "event_time", "payload", "debug_blob"
            ),
            Set.of(
                "event_id", "tenant_id", "event_type",
                "event_time", "payload", "debug_blob"
            ),
            List.of(),
            capabilities
        );

        Expr predicate = new And(
            new Eq(new Column("event_type"), new Literal("click")),
            new Eq(new Column("tenant_id"), new Literal("tenant-7"))
        );

        Plan logical = new Project(
            Map.of(
                "eventId", new Column("event_id"),
                "tenant", new Column("tenant_id")
            ),
            new Filter(predicate, true, scan)
        );

        System.out.println("Optimized plan:");
        explain(optimize(logical), "");
    }
}
~~~

Summary output:

~~~text
Optimized plan:
Project[{eventId=Column[name=event_id], tenant=Column[name=tenant_id]}]
  Scan[events]
    columns=[event_id, tenant_id]
    pushedFilters=[And[...]]
~~~

### 11.1. Why Is `event_type` Not in the Projected Columns?

In the example, the source fully supports predicates on `event_type` and `tenant_id`. The source can read `event_type` internally to evaluate the filter and then return only `event_id` and `tenant_id`.

If the connector did not support the `event_type` filter, the optimizer would keep Filter at the executor. Then `pruneBelow` would add `event_type` to `required` columns so the executor could evaluate the residual predicate.

### 11.2. Limitations of the Illustrative Optimizer

- Pushes Filter only when it sits directly above Scan after optimizing its child.
- Does not map predicates across aliases or Project expressions.
- Does not split an AND to push supported conjuncts individually.
- Does not model Join, Aggregate, Sort, Limit, or Window.
- `SourceCapabilities` is only an example; real connectors must represent types, null semantics, collation, and function support.
- The example uses immutable records and sets to illustrate plans; a production planner needs a cost model, statistics, schema evolution, and physical planning.

## 12. Pushdown with Columnar Data

In row-oriented storage, reading a row usually brings many fields into memory together. Projection pushdown can reduce deserialization and object allocation without necessarily reducing bytes read from storage.

In columnar storage such as Parquet or ORC:
- Each column is stored separately per row group/stripe.
- Readers can open only the needed column chunks.
- Statistics can prune row groups.
- Dictionaries or min/max metadata can assist predicate pruning.
- Vectorized readers apply filters over batches of data.

Benefits can appear across multiple layers:
1. Fewer physical columns read.
2. Fewer pages decoded.
3. Fewer rows materialized.
4. Fewer bytes over the network.
5. Fewer records reaching downstream operators.

However, if the predicate is not selective or statistics are not strong enough, the source still has to read most of the file.

## 13. Pushdown in Streaming Dataflows

For unbounded streams, sources may be brokers, CDC connectors, sockets, or event APIs. Pushdown capabilities differ from batch sources.

### 13.1. Filter at Source vs. Filter at Operator

A consumer can filter immediately after reading a message. That reduces downstream operator load, but does not necessarily reduce bytes from broker to consumer. Broker-side filtering or source APIs with predicate support are required to cut transfer before the consumer.

Do not label every filter placed near source code as source pushdown. Describe accurately whether it runs at the broker, connector, or executor.

### 13.2. Preserving Runtime Metadata

Projection in streaming must preserve fields needed by the runtime:
- Event timestamp.
- Partition/offset.
- Keys and routing metadata.
- Schema/version.
- Watermark/timer metadata.
- Dedupe keys or sequences.
- Fields used for late-event policies.

Dropping these fields too early can prevent operators from recovering ordering, window assignments, or exactly-once state.

### 13.3. Schema Changes and Dynamic Projection

Schemas can evolve when producers add/remove fields. Projection must define:
- If a required field is missing, fail, default, or return null?
- If a field changes type, can it be cast?
- Are unknown fields ignored?
- Which checkpoint is each schema version tied to?
- Which projection/schema version is used when replaying old events?

Projection pushdown must be compatible with schema evolution and restores.

## 14. Explain Plans and Observing Pushdown

An optimizer should explain which conditions were pushed, which remain residual, and which columns the source returns.

Example explain:

~~~text
Project [event_id, tenant_id]
  Filter [normalize(email) = ...]   -- residual
    SourceScan [events]
      PushedFilter: status = 'active'
      ReadColumns: [event_id, tenant_id, email]
      PrunedColumns: [payload, debug_blob, raw_json]
~~~

Metrics to observe:
- Rows/bytes read by source.
- Rows/bytes returned by source.
- Rows dropped at source.
- Rows dropped by residual filter.
- Columns actually read.
- Network bytes between stages.
- Decode CPU and allocations.
- Pushdown request count/failures.
- Source query latency.
- Partition/row-group pruning ratio.

Compare estimated rows with actual rows to catch stale or wrong statistics. If the optimizer estimates 1% selectivity yet actual is 95%, the plan may perform poorly.

## 15. Testing Correctness and Performance

Pushdown must be verified on both results and resource usage.

| Scenario | What to confirm |
| --- | --- |
| Source-supported predicate | Filter disappears from executor plan and appears in scan |
| Unsupported predicate | Residual filter still remains |
| AND with one unsupported condition | Residual condition is not dropped |
| Column used only for filter | Still read if filter runs at executor |
| Column used only for output | Retained in projection |
| Unused column | Pruned when source supports projection |
| NULL and casts | Result matches unoptimized plan |
| Nondeterministic UDF | Not pushed down with altered semantics |
| Outer join | Row set unchanged from moving filter |
| Limit/Top-N | Preserves order and row count |
| Event-time window | Preserves timestamp and watermark behavior |
| Schema evolution | Projection handles missing/retyped fields per contract |
| Source without projection support | Plan still supplies needed columns to executor |
| Source with index/partition metadata | Confirm actual pruning and physical I/O |

Run differential tests: given the same inputs, execute both the original logical plan and the optimized plan, then compare outputs, error behavior, and side effects per contract. Benchmarks should measure source I/O, network bytes, CPU, memory, and latency; looking solely at total elapsed time can miss new bottlenecks.

## 16. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming every filter can be pushed | Source rejects or alters semantics | Check connector capabilities |
| Dropping residual filter after partial pushdown | Invalid rows leak through | Retain unsupported predicate portion |
| Pruning columns just because they are not in output | Missing fields for filter/join/window | Analyze all required columns |
| Pushing UDFs or random functions | Results and side effects change | Push only equivalent deterministic expressions |
| Ignoring NULL/cast/timezone | Results differ between source and executor | Align semantics or keep residual |
| Pushing filter past outer join arbitrarily | Loses NULL-extended rows | Use join-type-specific rules |
| Pushing limit before filter | Missing qualifying rows | Preserve operator order |
| Thinking consumer-side filter reduces broker network | Misestimates benefits | Distinguish broker, connector, and executor filtering |
| Dropping event timestamps during projection | Wrong windows/watermarks | Keep runtime metadata |
| Measuring rows only, not bytes/I/O | Misses decode and storage costs | Measure source bytes, network, and CPU |
| No differential testing | Optimization bugs hard to catch | Compare outputs/errors between plans |

## 17. Practice Exercises

**Exercise 1 — Required columns.**

Query output requires `event_id` and `tenant_id`; a residual filter uses `event_type`; a window uses `event_time`. The source does not support filtering, yet supports projection. Which columns must be requested?

*Hint:* `event_id`, `tenant_id`, `event_type`, `event_time`.

**Exercise 2 — Partial pushdown.**

The predicate is `status = 'active' AND normalize(email) = 'a@example.com'`. The source only supports comparing `status`. What must remain in the optimized plan?

*Hint:* Push `status = 'active'`; keep `normalize(email) = ...` at the executor and still read column `email`.

**Exercise 3 — At-most-once or exactly-once?**

A consumer commits its offset before updating the database. The worker crashes between the two operations. Which semantics are exhibited?

*Hint:* At-most-once; the record can be lost from database effects.

**Exercise 4 — Duplicate window.**

Database commit succeeds, yet the ACK is not yet recorded by the broker. What happens under at-least-once?

*Hint:* The message may be redelivered. An inbox or idempotent sink is needed to avoid repeating effects.

**Exercise 5 — Outer join.**

Why can a filter on columns from the nullable side of a LEFT JOIN not always be pushed past the join?

*Hint:* A WHERE filter can eliminate NULL-extended rows; moving it can change semantics.

**Exercise 6 — Streaming projection.**

Output does not use `event_time`, yet a window operator needs this timestamp. Can the column be pruned?

*Hint:* Not before window assignment; retain the timestamp until the operator has used it.

**Exercise 7 — Measuring benefit.**

After pushdown, downstream row count drops by 90%, yet source bytes read remain unchanged. Does that mean the optimization failed?

*Hint:* Not necessarily. The filter may execute in the connector after reading the file; it still cuts network/operator work without reducing physical I/O. Define your target and measure at the right layer.

## Conclusion

**Predicate pushdown** moves filtering conditions to the source to reduce the number of rows entering the rest of the graph. **Projection pushdown** moves field-selection requests to the source to reduce the number of columns read, decoded, and transmitted. Combining both reduces network traffic, memory pressure, and downstream CPU; with indexes, partition metadata, or columnar storage, they can also reduce physical I/O.

The optimizer must verify connector capabilities, retain residual filters when the source only supports partial pushdown, analyze all required columns, and preserve null, cast, error, ordering, join, aggregate, window, and side-effect semantics. Explain plans and differential testing show whether pushdown actually occurred and preserved results. Only when correctness is guaranteed and metrics show real benefit is pushing operations closer to the source a valid optimization.
