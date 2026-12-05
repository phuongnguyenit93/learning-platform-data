# Knowledge Scope, Prerequisites, and Learning Sequence for Spring Data Cassandra

## 1. Goals and Approach

**Spring Data Cassandra** is the module in the Spring Data ecosystem that helps Java applications access **Apache Cassandra** through entity mapping, repositories, `CassandraTemplate`, and CQL queries. However, writing a repository is not enough to build an application that runs well on Cassandra: **query-driven table design**, choosing **partition keys**, understanding **consistency**, **paging**, and controlling performance determine most of the system's real-world behavior.

This lesson defines what learners need to know, what to prepare, and what order to study in. It serves as a learning roadmap to consult when reading deep-dive lessons or practicing on projects, rather than a complete reference for every API.

After completing the learning path, you should be able to:

1. Explain why Cassandra data modeling starts from **the queries to serve**, rather than normalizing data and relying on `JOIN`s.
2. Design tables with partition keys, clustering columns, and partition sizes suited to read/write demands.
3. Map Cassandra keys and columns to Java entities; use repositories or `CassandraTemplate` appropriately for the scenario.
4. Write, verify, and bound CQL queries; implement paginated reads based on continuation paging state.
5. Interpret how replication, consistency levels, timeouts, and partial failures affect read/write results.
6. Recognize risks such as hot partitions, oversized partitions, tombstones, full-scan queries, and multi-row operations lacking relational transaction guarantees.

## 2. Knowledge Scope

| Knowledge Area | What to Study and Practice | Boundaries to Understand |
| --- | --- | --- |
| Cassandra Architecture | Nodes, clusters, keyspaces, replication, partitions, and token-based data distribution | No need to become a cluster administrator before learning application development |
| Data Modeling | Query-first modeling, partition keys, clustering columns, query-dedicated tables, time bucketing when needed | Cassandra is not optimized for arbitrary `JOIN`s or ad-hoc analytical queries |
| CQL | `CREATE TABLE`, `INSERT`, `UPDATE`, `DELETE`, `SELECT`, `WHERE`, `LIMIT`, TTL, and key-based queries | CQL shares familiar syntax with SQL, yet query rules differ substantially |
| Mapping in Spring | `@Table`, `@PrimaryKey`, composite keys, type conversion, entity lifecycle | Annotations do not replace choosing the right physical data model |
| Data Access | `CassandraRepository`, query methods, `@Query`, `CassandraTemplate`, when to drop down to the driver | Repositories only abstract operations; queries remain subject to Cassandra limits |
| Pagination | Fetch size, paging state, `Slice`/continuation queries, and sequential page handling | Do not treat paging as `OFFSET` or random access to page *n* |
| Consistency | Replication factor, `ONE`, `LOCAL_QUORUM`, latency vs. availability trade-offs, conditional writes when truly needed | Do not assume every operation is strongly consistent or supports multi-row transactions |
| Operations and Performance | Hot partitions, partition size, tombstones, TTL, retries/timeouts, measuring latency and failure behavior | Do not extrapolate performance from a single-node run on a personal machine |
| Testing | Testing mapping/CQL, integration runs against Cassandra, verifying query patterns and data boundaries | Mocking repositories does not prove partition design or valid CQL |

Topics such as cluster-wide internal tuning, multi-region backups, deep infrastructure security, massive-scale streaming, and version-specific Cassandra features belong to extended study. **Reactive Cassandra** can be learned once data modeling and synchronous querying are solid; using reactive does not automatically fix inefficient queries.

### Why Does the Learning Order Matter?

In relational databases, a group of entities is typically normalized first and then combined via queries. With Cassandra, the application should first list the questions it needs to answer, for example: "Fetch a user's 20 newest events on a single day." From that query, you choose the partition key and clustering column order. If the key design is wrong, adding annotations or switching from a repository to a template will not naturally make the query efficient.

```mermaid
flowchart LR
    A[Query and traffic specification] --> B[Choose tables, partition key, clustering]
    B --> C[Write and verify CQL]
    C --> D[Entity mapping and repository/template]
    D --> E[Paging, consistency, and error handling]
    E --> F[Measure, test, and optimize]
    F -->|Real-world feedback| A
```

## 3. Prerequisites

### 3.1. Required

- **Java:** solid grasp of classes, interfaces, generics, collections, `UUID`, `Instant`/`LocalDate`, exceptions, and reading stack traces.
- **Spring and Spring Boot:** understanding dependency injection, beans, `application.yml` configuration, service layers, and separating web and data access layers.
- **Building and running apps:** knowing how to use Maven or Gradle, run tests, read logs, and manage dependencies aligned with project versions.
- **Data fundamentals:** conceptual understanding of records, keys, and indexes, plus reading `SELECT` queries and CRUD operations. Knowing SQL is helpful, provided you actively drop the assumption that every SQL statement translates verbatim to CQL.
- **Test environment:** a JDK matching your chosen Spring Boot/Spring Data version and a Cassandra instance reachable over the CQL port, such as a local setup or test cluster. Know the keyspace name, node addresses, port, local datacenter, and authentication credentials if enabled.

### 3.2. Helpful but Optional

- Familiarity with Docker or spinning up a test Cassandra environment to repeat exercises.
- Familiarity with distributed systems concepts: network partitions, replication, retries, idempotency, and eventual consistency.
- Basic familiarity with `cqlsh`, reading driver logs, and measuring query latency.

**Entry checkpoint:** you can create a runnable Spring Boot app, explain how a service calls a repository, connect to a test Cassandra instance, and execute a simple CQL statement. If not yet there, fill those exact gaps before continuing to mapping.

> **Version note:** configuration property names, APIs, driver versions, and JDK requirements can vary across Spring Boot/Spring Data Cassandra releases. Pick a compatible version set and follow that release line's documentation throughout the exercises. Do not mix configuration snippets from multiple framework generations in one project.

## 4. Running Problem: User Event History

Suppose an application records user events and must serve its primary queries:

1. Record an event with its occurrence timestamp and event type.
2. Fetch at most the 20 newest events **for one user on one day**.
3. Read the next page of the same query without loading the entire history into memory.
4. Retain data for a defined period and monitor performance as traffic grows.

A table designed directly for query #2 might look like:

```sql
CREATE TABLE events_by_user_day (
    user_id uuid,
    event_day date,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY ((user_id, event_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
```

In this example:

- `(user_id, event_day)` is the **composite partition key**: events for the same user on the same day belong to one logical partition.
- `occurred_at` and `event_id` are **clustering columns**: they establish ordering within the partition and distinguish events sharing the same timestamp.
- `event_type` and `payload` are regular data columns; you cannot arbitrarily filter efficiently by them merely because they exist in the table.
- Partitioning by `event_day` is an illustrative **time bucketing** pattern; some applications should bucket by hour, month, or another scheme depending on measured traffic and partition sizes.

Query matching the designed access path:

```sql
SELECT occurred_at, event_id, event_type
FROM events_by_user_day
WHERE user_id = ? AND event_day = ?
LIMIT 20;
```

This query routes directly to the target partition and benefits from clustering order. If the product demands "fetch all events by `event_type` across the entire system", you must **design an additional corresponding access path/table** or choose an analytics tool; never add `ALLOW FILTERING` as a default fix. If multi-day history is needed, the application must define a strategy for querying multiple partitions and merging results.

In Spring Data Cassandra, composite keys are mapped via a dedicated key type (such as `@PrimaryKeyClass` and `@PrimaryKeyColumn`) attached to the entity via `@PrimaryKey`. Repositories generally fit standard CRUD/access paths; `CassandraTemplate` fits cases requiring programmatic query construction or context-specific operation control. **Both use the same table and are bound by the same CQL constraints.** Exact implementation belongs to subsequent hands-on stages.

## 5. Recommended Learning Sequence

Study sequentially, as each stage lays the foundation for the next. You can revisit and refine table designs whenever actual queries or traffic diverge from initial assumptions.

| Stage | Core Focus | Activities and Completion Criteria |
| --- | --- | --- |
| **1. Master Cassandra's model** | Cluster, node, keyspace, replication, partition, differences from RDBMS | Sketch the conceptual path from partition key to distributed data; explain why queries must respect keys |
| **2. Specify queries before schema** | Query-first modeling, cardinality, access patterns, hot partitions, clustering | Write a query list with frequencies, row counts, expected partition sizes, and choose keys per query |
| **3. Core CQL** | Creating keyspace/tables in a test environment, CRUD, TTL, `WHERE` and `ORDER BY` limits | Create the sample table, write data, and run queries supplying full partition keys; explain rejected or costly queries |
| **4. Connect Spring Boot** | Dependencies, Cassandra configuration, session/driver, data type mapping | Boot the app, connect to Cassandra, and save/read an entity using Spring Data APIs |
| **5. Mapping and repositories** | `@Table`, `@PrimaryKey`, composite keys, repositories, derived queries/`@Query` | Accurately map the sample table; distinguish partition and clustering keys in both Java and CQL |
| **6. `CassandraTemplate` and programmatic queries** | Choosing repository vs. template, query criteria, bound parameters, error handling | Write a read/write path with template and verify executed queries align with the schema |
| **7. Paging and consistency** | Fetch size, paging state, `Slice` continuation, replication and consistency levels | Walk multiple pages sequentially, handle page tokens/state safely, explain consistency trade-offs |
| **8. Performance and testing** | Partition size, tombstones/TTL, hot keys, timeouts/retries, integration testing | Test large-data cases, slow queries, and connection errors; explain risks in the current design |
| **9. Capstone exercise** | Combining data model, mapping, querying, paging, and operations | Complete the event-history API with clear acceptance criteria, baseline measurements, and documented design decisions |

### Small-Loop Learning Tip

At each stage, follow the loop: **state read/write need → predict access path → execute on Cassandra → observe results and latency → explain using the partition model**. When encountering errors, check the query pattern and keys before tweaking annotations or increasing timeouts. This binds CQL, Spring Data, and distributed systems knowledge into a cohesive skill.

## 6. Key Decisions to Grasp Before Production Use

### 6.1. Query-Driven Table Design

A Cassandra table typically serves one or a few known query patterns. **Intentional data duplication** across tables serving different queries is standard practice, in exchange for the application managing multi-table writes and non-instantaneous synchronization. Never port a relational schema straight to Cassandra expecting repositories to generate efficient queries automatically.

### 6.2. Partition Keys and Load Distribution

The partition key affects where data is distributed and how much data must be read. A key with very few distinct values can create a **hot partition**; a partition accumulating indefinitely over time can grow too large. For time-series data, consider bucketing and measure real sizes. Overly tiny buckets increase the number of partitions read for multi-day queries: this is a trade-off, with no fixed size right for every application.

### 6.3. Consistency and Partial Failures

Cassandra supports **consistency levels** for read and write operations, such as `ONE` or `LOCAL_QUORUM`. Choices depend on replication, topology, latency, and application needs; stronger consistency generally requires more replicas to respond. Do not generalize that Cassandra always returns the newest data under all conditions. When an operation times out, the client must also never assume the write **definitely failed**: design retries/idempotency and verify business state accordingly. When conditional updates are needed, study lightweight transactions (LWT) and their cost before adopting them.

### 6.4. State-Based Pagination

Cassandra pagination relies on **paging state** from the prior query to continue reading, not on skipping millions of rows arbitrarily via `OFFSET`. Keep the query, parameters, ordering, and page size consistent when using paging state; expose it to clients only through safe mechanisms and treat it as protected data. Do not promise that page 2 is an immutable snapshot of page 1 when new writes occur between reads. Page counts and total row counts may be unavailable or very expensive to compute.

### 6.5. Writes, Deletes, and Data Lifecycle

TTLs expire data automatically but create deletion markers (**tombstones**) that the system must process during reads and compaction. Batches do not equal general-purpose multi-partition transactions; use batches only for clear reasons, never bundling unrelated writes into a giant batch to "go faster". Schema changes and expiration strategies should be tested under production-like load.

## 7. Capstone Practice and Evaluation Criteria

**Assignment:** build a simple Spring Boot application providing operations to record user events and read daily history with pagination. You may expose a REST API if comfortable with Spring Web, or use services and integration tests to focus on data access.

Minimum deliverables:

1. A short document describing **two primary query patterns**, assumed traffic, partition keys, and rationale for clustering order.
2. CQL creating `events_by_user_day` plus sample data for at least two users, multiple days, and multiple events sharing the same `occurred_at`.
3. Java entity and composite key accurately matching the schema; one write path and one read path using a repository or `CassandraTemplate`.
4. Read 20 events at a time and fetch the next page without `OFFSET` or loading all data and slicing in Java.
5. Integration tests against real Cassandra or an equivalent test environment: verify correct user/day scoping, ordering, and page boundaries; test empty results and data inserted during pagination.
6. Document consistency level choices, timeout handling, duplicate prevention on retries, and at least one performance metric (such as query latency at a defined data volume).

**Passing criteria:** the learner can explain *why* the CQL statement executes cleanly under the partition design and identify remaining limitations. Running an API successfully on a few sample rows only proves connectivity; it is not enough to prove the data model holds up in a distributed deployment.

## 8. Self-Check Before Moving On

Try answering without looking back at the examples:

1. Why does `PRIMARY KEY ((user_id, event_day), occurred_at, event_id)` fit the query "a user's events on a given day"?
2. If you need to find all events by `event_type` without knowing `user_id`, how would you adapt the query model?
3. If a user generates millions of events per day, what problem might the current bucket design face?
4. What is the difference between clustering order and sorting all data across partitions?
5. Why can a repository feel like relational CRUD yet still have to obey CQL restrictions?
6. Why is a pagination token not equivalent to a fixed page index?
7. Does a write timeout always mean data was not written? How should retries be handled?

If you cannot answer questions 1–3, review **table and partition-key design** before studying mapping. If unsure about 4–6, review **CQL queries and paging**. If stuck on question 7, prioritize **consistency and failures in distributed systems** before designing critical write flows.

## 9. Next Steps

After this orientation lesson, start with Cassandra's architecture and how queries distribute across partitions, then practice CQL on a real table. Move on to Spring Data repositories and `CassandraTemplate` only once you can explain a query's access path. From there, round out paging, consistency, integration testing, and benchmarking on datasets large enough to expose design limits.
