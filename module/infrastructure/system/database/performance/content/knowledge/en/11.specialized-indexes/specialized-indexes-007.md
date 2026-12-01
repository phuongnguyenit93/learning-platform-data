# Indexes for JSON, Spatial Data, and Operator Compatibility Requirements

## Learning Objectives

After this lesson, you will be able to:

- Distinguish general-purpose indexes from specialized indexes and explain why query operators must be compatible with the access method.
- Choose appropriate indexes for JSON when querying by key, scalar value, nested structure, or containment.
- Distinguish GIN, GiST, B-tree, and expression indexes across JSON and spatial data scenarios.
- Understand how spatial indexes filter candidates via bounding boxes before performing exact geometric checks.
- Read execution plans and measure benefits, write costs, storage footprint, and result accuracy after creating an index.

## 1. Why Are Specialized Indexes Needed?

Standard B-tree indexes are highly effective for ordered comparisons such as equality, less-than, greater-than, value ranges, and key-ordered sorting. However, JSON and spatial data have query patterns that differ from simple scalar values.

A JSON column can contain objects, arrays, scalars, and nested structures. An application may look up a key, check whether an object contains specific key/value pairs, or check whether an element appears in an array. A geometry column can hold points, linestrings, or polygons; queries may ask whether two shapes intersect, whether a point lies inside a region, or which shape is closest to a location.

Specialized indexes are designed to support these operations. For example:

- **B-tree** supports comparisons and ordering on scalar values extracted from JSON.
- **GIN** in PostgreSQL can index JSONB components to support certain containment and key-existence checks.
- **GiST** in PostgreSQL/PostGIS supports spatial access strategies based on bounding boxes and geometric operators.
- **R-tree** is a tree structure commonly used for spatial indexes in several DBMSs.
- Other DBMSs may use generated columns, computed columns, spatial indexes, or engine-specific mechanisms.

No single index is optimal for every JSON operator or every spatial operation. You must identify the query expression, operator, data type, and access method supported by your DBMS.

## 2. Start from Query Operators

An index only speeds up queries when the query uses expressions and operators compatible with that index. Two queries reading the same JSON column with two different operations may require two different index types.

| Query Type | Example | Index Direction Usually Considered |
| --- | --- | --- |
| Compare a JSON scalar value | `payload->>'status' = 'PAID'` | B-tree on an expression or generated column |
| Check JSON structural containment | `payload @> '{"status":"PAID"}'` | GIN with a suitable operator class in PostgreSQL |
| Check key existence | `payload ? 'customerId'` | GIN `jsonb_ops` in PostgreSQL |
| Check geometry intersection | `ST_Intersects(geom, area)` | Spatial index such as GiST/PostGIS or DBMS spatial index |
| Find objects inside a region | `ST_Within(geom, area)` or equivalent | Spatial index if the operator supports bounding-box filtering |
| Find nearest objects | `ORDER BY geom <-> point LIMIT n` in PostGIS | GiST with matching KNN operator and supporting version |

This is an initial orientation. Actual index eligibility depends on version, column type, operator class, SRID, expression, and query formulation. Always verify with the execution plan.

## 3. Indexes for JSON: Structure and Query Patterns

JSON fits when data has flexible structure or attributes vary by record type. However, if the application frequently filters or joins on several stable fields, you must decide which fields should be extracted and indexed.

Example events table:

```sql
CREATE TABLE events (
    event_id BIGINT PRIMARY KEY,
    occurred_at TIMESTAMP NOT NULL,
    payload JSONB NOT NULL
);
```

A payload might look like:

```json
{
  "type": "payment",
  "status": "completed",
  "customerId": 4201,
  "attributes": {
    "channel": "mobile",
    "currency": "VND"
  },
  "tags": ["priority", "online"]
}
```

Before creating an index, classify how the application uses the data:

- Which fields are filtered in the majority of queries?
- Which fields need range comparisons or sorting?
- Do queries look for a nested sub-structure or just a scalar?
- Are arrays checked for element membership or do they require order and position?
- Which attributes are stable enough to become relational columns?
- Is the payload large enough that indexing the entire JSON will consume excessive memory and write overhead?

## 4. PostgreSQL JSONB: GIN and Operator Classes

PostgreSQL provides the `jsonb` type along with operators for querying objects and arrays. GIN generally fits when queries need to search for components or sub-structures within JSONB.

### GIN with `jsonb_ops`

`jsonb_ops` is the default GIN operator class for JSONB. It indexes keys and values in a way that supports many operators, including:

- `?` checks whether a top-level key or array element exists.
- `?|` checks whether at least one key/element in a list exists.
- `?&` checks whether all keys/elements in a list exist.
- `@>` checks whether the left JSONB contains the right JSONB structure.
- JSONPath operators supported by the PostgreSQL version.

Creating the index:

```sql
CREATE INDEX ix_events_payload_gin
    ON events USING GIN (payload);
```

Example queries:

```sql
SELECT event_id, occurred_at
FROM events
WHERE payload ? 'customerId';

SELECT event_id
FROM events
WHERE payload @> '{"type":"payment","status":"completed"}'::jsonb;
```

A GIN index can locate candidate sets faster than scanning every JSONB value, though not every JSON access expression is accelerated. Verify that the operator used belongs to the set supported by the operator class.

### GIN with `jsonb_path_ops`

`jsonb_path_ops` is an alternative when the workload primarily uses `@>` containment and supported JSONPath operators. It uses a different index representation that is often smaller and more selective for certain containment workloads.

```sql
CREATE INDEX ix_events_payload_path_gin
    ON events USING GIN (payload jsonb_path_ops);

SELECT event_id
FROM events
WHERE payload @> '{"attributes":{"channel":"mobile"}}'::jsonb;
```

`jsonb_path_ops` does not support key-existence operators such as `?`, `?|`, and `?&`. If queries require those operations, choose `jsonb_ops` or another suitable index. Do not create both GIN indexes just in case; each index increases storage and JSON update overhead.

### JSONPath and Compatible Operators

PostgreSQL supports JSONPath operators such as `@?` and `@@` on JSONB in supporting versions. Some queries can leverage GIN if the expression and operator class match.

```sql
SELECT event_id
FROM events
WHERE payload @? '$.tags[*] ? (@ == "priority")';
```

JSONPath expresses queries flexibly, but not every JSONPath expression is indexed identically. Check the documentation for your exact version and inspect the execution plan on real data.

## 5. B-tree on JSON Scalar Fields

GIN suits component lookups, but queries frequently filtering on a single scalar may be better served by a B-tree on an expression.

Example:

```sql
CREATE INDEX ix_events_customer_id
    ON events ((payload->>'customerId'));

SELECT event_id, occurred_at
FROM events
WHERE payload->>'customerId' = '4201';
```

An expression index must match the query expression. If the index is built on `payload->>'customerId'` while the query uses a different cast or function, the engine may fail to use that index.

If numeric comparison is needed, cast the value consistently to a numeric type:

```sql
CREATE INDEX ix_events_customer_id_num
    ON events (((payload->>'customerId')::BIGINT));

SELECT event_id
FROM events
WHERE (payload->>'customerId')::BIGINT = 4201;
```

This example assumes every indexed value can be cast to `BIGINT`. If a payload has missing values, `NULL`, or invalid strings, the cast can fail during index creation or maintenance. Validate data, use a safe expression where appropriate, or promote critical fields to strongly typed columns.

For queries filtering on scalars, sorting, or ranges such as `customerId >= 4000`, B-tree is generally more suitable than GIN. B-tree can also support `ORDER BY` and range scans on the extracted value.

## 6. Generated Columns and Computed Columns for JSON

If a JSON attribute is used frequently, has a clear data type, and is heavily joined or filtered, consider creating a generated column or computed column. This clarifies the data type and allows creating a standard index on that field.

### MySQL Example

MySQL has a `JSON` type and can create a generated column extracting a JSON path and then index that column:

```sql
ALTER TABLE events
  ADD COLUMN customer_id BIGINT
    GENERATED ALWAYS AS (
      CAST(JSON_UNQUOTE(JSON_EXTRACT(payload, '$.customerId')) AS UNSIGNED)
    ) STORED,
  ADD INDEX ix_events_customer_id (customer_id);
```

Queries should reference the generated column:

```sql
SELECT event_id, occurred_at
FROM events
WHERE customer_id = 4201;
```

The column type must accurately reflect the data. If JSON contains invalid or out-of-range values, conversion may raise errors or yield unexpected values depending on SQL mode and version. Establish input validation rules.

MySQL also provides multi-valued indexing capabilities for certain JSON array queries in supporting versions. Syntax and applicability depend on the version; do not assume a regular scalar index accelerates element membership checks across arrays.

### SQL Server Example

SQL Server can extract scalars from JSON using `JSON_VALUE` and use a computed column to create an index if the expression meets determinism and data-type requirements for the version:

```sql
ALTER TABLE dbo.Events
ADD CustomerId AS TRY_CONVERT(BIGINT, JSON_VALUE(Payload, '$.customerId'));

CREATE INDEX IX_Events_CustomerId
ON dbo.Events(CustomerId);
```

Query using the computed column:

```sql
SELECT EventId, OccurredAt
FROM dbo.Events
WHERE CustomerId = 4201;
```

Computed-column indexing eligibility depends on expression type, collation, connection options, and version. Verify against SQL Server documentation and the actual execution plan. If `TRY_CONVERT` returns `NULL` for malformed data, decide how the business logic should handle those records.

## 7. When Should JSON Attributes Become Relational Columns?

JSON provides flexible storage, yet not every attribute belongs inside a payload.

Consider a dedicated column when an attribute:

- Is filtered or joined frequently across many queries.
- Has a clear data type and stable validation rules.
- Requires `UNIQUE`, `FOREIGN KEY`, or `NOT NULL` constraints.
- Needs frequent sorting, range filtering, or statistics.
- Serves as an identifier key or partitioning dimension.

Keep it in JSON when the attribute is rarely queried, varies by event type, or is handled as a monolithic payload.

For instance, `customer_id` can be a relational column because it joins to the customers table, whereas `device_metadata` can stay in JSON if it only serves display or flexible logging.

Promoting fields to columns changes the schema and write paths; if data is still stored in both JSON and a separate column, maintain a single source of truth and clear synchronization rules. Avoid storing the same value in two places where they can drift out of sync.

## 8. Spatial Indexes and Bounding Boxes

Spatial data typically stores geometries such as `POINT`, `LINESTRING`, or `POLYGON`. Common operations include intersection, containment, inclusion, touch, distance, and nearest-neighbor search.

Spatial indexes generally do not index whole geometries the way a B-tree orders a scalar. A structure such as R-tree or GiST organizes bounding boxes to rapidly eliminate most objects that cannot possibly match.

A bounding box is the minimum axis-aligned rectangle enclosing a geometry. If the bounding boxes of two objects do not intersect, the two geometries definitely do not intersect. If the bounding boxes intersect, the geometries may intersect or merely have overlapping bounds; an exact geometric check is required.

<escape>General processing flow:</escape>

```text
Spatial predicate
        |
        v
Find potentially matching bounding boxes
        |
        v
Candidate set (may include false positives)
        |
        v
Exact geometric verification
        |
        v
Final result
```

Because of this candidate-filtering stage, an execution plan may show a bounding-box condition or index recheck before applying the exact predicate. This is normal behavior for many spatial indexes.

## 9. PostgreSQL/PostGIS: GiST for Spatial Data

PostGIS adds geometric types and spatial functions to PostgreSQL. A GiST index is the standard choice for geometry columns:

```sql
CREATE INDEX ix_places_geom
    ON places USING GIST (geom);
```

Query finding places intersecting a region:

```sql
SELECT place_id, name
FROM places
WHERE ST_Intersects(
    geom,
    ST_MakeEnvelope(105.75, 21.00, 105.90, 21.10, 4326)
);
```

`ST_Intersects` is one of the spatial predicates that can leverage the index via bounding-box filtering under compatible conditions. PostGIS then performs exact verification on candidates to eliminate false positives.

### Distinguishing `geometry` and `geography`

`geometry` represents coordinates in a planar reference system or declared coordinate system. Distances and areas are computed in the units of that coordinate system. `geography` is better suited for certain calculations on Earth's surface, but carries different cost characteristics and operator sets.

SRID (Spatial Reference System Identifier) defines the coordinate reference system. Two geometries must share a compatible coordinate system for comparisons to be meaningful.

- `ST_SetSRID` attaches SRID metadata without transforming coordinate values.
- `ST_Transform` converts coordinates from one reference system to another.

Never use `ST_SetSRID` in place of a coordinate transformation. If the wrong SRID is assigned, queries can return wrong results even while still using the index.

### Finding Nearest Neighbors

PostGIS supports the `<->` KNN operator with GiST indexes for supported cases and data types:

```sql
SELECT place_id, name
FROM places
ORDER BY geom <-> ST_SetSRID(ST_MakePoint(105.85, 21.03), 4326)
LIMIT 10;
```

This pattern finds nearest candidates using the geometry type's distance operator. If business rules require exact geographic distance in meters on Earth's surface, choose the appropriate `geometry`/`geography` type and operation, and verify SRID, units, and KNN support in your PostGIS version.

## 10. Spatial Indexes in Other DBMSs

Products differ in implementation:

| DBMS | Common Mechanism | What to Verify |
| --- | --- | --- |
| MySQL InnoDB | R-tree-based spatial index for spatial data types | Geometry column, SRID, `NOT NULL` requirement, and version limits; operators must support spatial indexes |
| SQL Server | Spatial index using tessellation grids to divide space into cells | `geometry`/`geography`, tessellation scheme, bounding box, and supported predicates |
| Oracle Spatial | Spatial index usually based on R-tree or configured mechanisms | Metadata, dimensions, SRID, geometry type, and Spatial operators used |

Do not copy PostGIS syntax or assumptions to another DBMS. Use the target product's spatial index tooling, confirm SRIDs, and read execution plans for your exact version.

## 11. Spatial Predicates and Index Usage Conditions

Spatial operators express distinct semantics. An index can support preliminary filtering for certain predicates, though not all.

| Need | Example Predicate | Design Question |
| --- | --- | --- |
| Do two shapes intersect? | `ST_Intersects(a, b)` | Can the index filter candidate bounding boxes? |
| Does shape A contain shape B? | `ST_Contains(a, b)` | Is argument order semantically right and does the DBMS support an index-aware predicate? |
| Is point inside region? | `ST_Within(point, polygon)` | Do geometries share an SRID and can the predicate use the spatial index? |
| Do shapes touch at boundary? | `ST_Touches(a, b)` | Is an exact predicate step applied after bounding-box filtering? |
| Nearest neighbor | KNN or distance function | Can it use index-assisted ordering or must it compute distances for many objects? |

In some DBMSs, writing `ST_Distance(geom, query_geom) < radius` may not utilize the index as effectively as a predicate designed for index filtering. You may need an explicit bounding-box filter or a distance-aware function. In PostGIS, `ST_DWithin` is usually preferred for queries within a fixed distance because it can leverage the index.

Example:

```sql
SELECT place_id, name
FROM places
WHERE ST_DWithin(
    geom::geography,
    ST_SetSRID(ST_MakePoint(105.85, 21.03), 4326)::geography,
    1000
);
```

This example assumes `geom` holds longitude/latitude coordinates in a matching SRID. `1000` is the distance in meters when using `geography`. Verify actual data, SRID, and column types; casting inside the query can affect index usage if the index was built on a different type. Consider an expression index on the `geography` cast or storing a dedicated `geography` column if the workload demands it.

## 12. Combining JSON Indexes and Relational Indexes

A table may contain JSON while still needing relational indexes for timestamps, tenants, or primary keys. Multiple indexes can support different parts of a query, though the optimizer decides whether to combine them.

PostgreSQL example:

```sql
CREATE INDEX ix_events_occurred_at
    ON events (occurred_at);

CREATE INDEX ix_events_payload_gin
    ON events USING GIN (payload jsonb_path_ops);

SELECT event_id
FROM events
WHERE occurred_at >= TIMESTAMP '2026-01-01 00:00:00'
  AND payload @> '{"type":"payment"}'::jsonb;
```

PostgreSQL may consider a bitmap combination across compatible indexes, though combination is not guaranteed. If the time predicate eliminates most rows, the B-tree alone may suffice; if JSON containment is highly selective, GIN may be the main path; if both help, a bitmap plan can reduce rows read.

If a JSON scalar field is used together with tenant and timestamp in most queries, a generated column or expression index can allow building a composite B-tree. Design around common query patterns rather than creating a separate index for every optional condition.

## 13. Costs and Limitations of Specialized Indexes

Specialized indexes can be large and expensive to maintain:

- GIN can store many entries for a single JSON row, especially when payloads have many keys and array elements.
- Updating a small portion of a JSON document can still require updating many GIN entries.
- Some GIN configurations use a pending list to batch updates; flushing the pending list can cause latency jitter if not managed properly.
- Spatial indexes must maintain bounding-box structures as geometries change; complex geometries or wide bounding boxes increase candidate counts.
- Expression indexes or generated columns must evaluate expressions on insert or update.
- Multiple indexes increase disk usage, buffer cache footprint, write logging, and maintenance windows.

Selectivity and data quality matter greatly. If most JSON documents share the same status value, an index on that status may be less useful than expected. If most polygons have huge overlapping bounding boxes, a spatial index can return many candidates and require frequent exact geometric checks.

Specialized indexes also do not replace data normalization when relationships and constraints must be enforced. If an application frequently joins a customer ID stored inside JSON against a customers table, a typed relational column with a foreign key may be easier to govern.

## 14. Reading Execution Plans and Measuring Effectiveness

To verify an index is actually used and delivers benefits, collect:

- Index access method and operator class.
- Estimated row count and actual row count.
- Candidate count after bounding-box or GIN filtering and final count after exact recheck if reported by the tool.
- Logical reads, physical reads, buffer hits/reads, CPU, and elapsed time.
- Index size, growth rate, and write overhead when updating JSON/geometries.
- p50/p95/p99, throughput, and error rate under a representative workload.

### Checking JSON in PostgreSQL

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT event_id
FROM events
WHERE payload @> '{"type":"payment"}'::jsonb;
```

Check whether the plan uses `Bitmap Index Scan`/`Bitmap Heap Scan` or a suitable GIN access path. Inspect actual rows, buffers, duration, and rechecks if present. For scalar queries using an expression index, verify the query expression matches the index expression.

### Checking Spatial Queries in PostGIS

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT place_id
FROM places
WHERE ST_Intersects(
    geom,
    ST_MakeEnvelope(105.75, 21.00, 105.90, 21.10, 4326)
);
```

Verify the GiST index is used to filter candidates, check rows removed during recheck, and inspect buffer reads. If most bounding boxes overlap, the spatial index may lack selectivity; evaluate geometry distribution and query region size.

`EXPLAIN ANALYZE` executes the query. Run it in an appropriate environment and be mindful of the cost of heavy queries; do not enable detailed profiling on production traffic without considering overhead.

## 15. Workflow for Choosing and Deploying Specialized Indexes

1. **Collect workload data.** Identify JSON or spatial queries with high frequency, high latency, or heavy read cost.
2. **Classify operators.** Explicitly note containment, key existence, scalar equality/range, spatial intersection, containment, distance, or nearest-neighbor.
3. **Verify data types and DBMS.** Check JSON/JSONB, geometry/geography, SRID, version, and operator classes.
4. **Select access method.** Weigh GIN, B-tree expression, generated/computed column, GiST, R-tree, or product-specific spatial index.
5. **Check compatibility.** Ensure query expressions and operators can use the index; check casts, collation, SRID, and parameter types.
6. **Build a test index.** Use data with production-like distribution, JSON sizes, and geometries.
7. **Inspect execution plans.** Confirm index scan/filter/recheck, candidate rows, buffers, and estimates.
8. **Measure before/after.** Compare latency, throughput, CPU, I/O, index size, and `INSERT`/`UPDATE`/`DELETE` overhead.
9. **Verify correctness.** Compare result sets against an unindexed query or reference calculation; pay special attention to SRID, geometric boundaries, and malformed JSON.
10. **Monitor operations.** Watch index bloat, GIN pending lists, spatial index maintenance, data distribution shifts, and plan regressions.

## 16. Common Mistakes

- **Using GIN for every JSON query.** Scalar equality or range queries may fit a B-tree on an expression or generated column better.
- **Choosing the wrong operator class.** `jsonb_path_ops` does not support key-existence operators such as `?`, `?|`, or `?&`.
- **Assuming every JSONPath expression is accelerated.** Only supported operators and expression shapes can leverage the index.
- **Queries not matching the index expression.** Differences in casts, functions, or JSON paths can prevent an expression index from being used.
- **Indexing the entire payload without weighing cost.** Large JSON documents with many keys make GIN indexes huge and expensive to update.
- **Using a spatial index while ignoring SRID.** A wrong coordinate reference system can yield incorrect results even when the plan uses the index.
- **Treating bounding boxes as exact geometric results.** Bounding boxes only filter candidates; exact predicates are still required.
- **Using `ST_SetSRID` to convert coordinates.** It only tags SRID metadata without transforming coordinates; use `ST_Transform` to change reference systems.
- **Forcing index scans for every query.** A sequential scan can be cheaper when selectivity is low or candidate counts are high.
- **Measuring only `SELECT`.** GIN, spatial indexes, and expression indexes increase write, logging, and maintenance costs.

## 17. Pre-Deployment Checklist

- [ ] Classified queries by JSON scalar, containment, key existence, or spatial operation.
- [ ] Identified compatible operators and operator class/access method.
- [ ] Considered B-tree expression or generated/computed column for frequently used scalars.
- [ ] Selected `jsonb_ops` vs. `jsonb_path_ops` according to actual operators if using PostgreSQL.
- [ ] Verified JSON data types and validation rules align with the index expression.
- [ ] Verified geometry columns have the correct SRID matching query geometries.
- [ ] Distinguished bounding-box candidate filtering from exact geometric checks.
- [ ] Confirmed via execution plan that the index is used and candidate counts are reasonable.
- [ ] Measured p95/p99, throughput, CPU, I/O, index size, and write costs.
- [ ] Verified result accuracy on boundary data and edge cases.
- [ ] Defined post-deployment maintenance and monitoring policies.

## Conclusion

Indexes for JSON and spatial data must be chosen according to the operators an application actually uses. For JSON, GIN suits certain component or containment lookups, while B-tree on an expression or generated/computed column usually suits scalar equality, ranges, and sorting. For spatial data, GiST, R-tree, or engine-specific spatial indexes typically use bounding boxes to filter candidates before exact geometric checks. Confirm data types, operator classes, SRIDs, and query expressions, inspect execution plans, and measure both read benefits and write, storage, and maintenance costs on a representative workload.
