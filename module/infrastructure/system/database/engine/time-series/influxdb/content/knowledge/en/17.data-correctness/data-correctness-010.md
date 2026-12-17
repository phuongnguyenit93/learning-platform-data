# Transaction Boundaries, Consistency, and Read-After-Write Guarantees by Product

> **Chapter:** Data Correctness  
> **Scope:** Clarifying what InfluxDB guarantees when writing a point or a batch; distinguishing atomicity, durability, consistency, and read-after-write visibility; comparing InfluxDB 1.x, 2.x, and 3.x across products, endpoints, and deployment topologies.
>
> **Expected Outcomes:** Interpret write responses accurately; know when a batch can be partially written; understand the impact of WAL, hinted handoff, and replication; design write/read flows with safe retries; and avoid imposing relational database ACID assumptions onto a time-series database.

## 1. Four Concepts to Separate

When an application sends metrics, sensor data, or events to InfluxDB, a successful HTTP response does not automatically answer every question about the data. Distinguish four concepts:

| Concept | Question | Example |
| --- | --- | --- |
| **Atomicity** | If a batch has bad lines, are valid lines written? | Batch of 100 points, 2 points with type errors |
| **Durability** | After server acknowledgement, to what persistent storage was the data written? | WAL synced vs. still buffered in memory |
| **Read-after-write visibility** | After a successful response, can queries see the newly written data? | Write a point then query immediately |
| **Replica consistency** | Do other nodes or query replicas see the same data yet? | Ingest node confirms while query node is catching up on WAL |

These concepts are related but not synonymous:

- All-or-nothing batch processing does not prove data is durable on disk/object store.
- Durable data does not mean every replica has received the data.
- A point may be readable on the ingesting node yet unreadable on another query node.
- HTTP 2xx may only mean the request was queued, depending on the product.

### 1.1. InfluxDB Is Not a General-Purpose Relational Transactional DBMS

InfluxDB is optimized for continuous ingestion, timestamped data, and time-series queries. The line protocol write model and write APIs do not provide multi-statement ACID transaction contracts like a relational database.

Do not design business flows assuming you can:

1. Open a transaction.
2. Write multiple measurements or multiple batches.
3. Read uncommitted changes from another session.
4. Commit everything together or roll back the entire set.

Write APIs are scoped per request/batch; the SQL query API is designed for querying. Request atomicity, where supported, does not extend into a transaction spanning multiple requests, multiple buckets/databases, or multiple services.

If business logic needs an atomic multi-step operation that cannot remain half-done, orchestrate it in the application: record job state, store checkpoints, perform idempotent retries, and publish results only after all steps are verified.

### 1.2. Distinguishing Point, Line, and Batch

In line protocol:

- A **line** describes one point, consisting of measurement/table, tag set, field set, and timestamp.
- A **batch** is typically multiple lines sent in the same HTTP request.
- One request can contain multiple measurements and multiple tag sets.

Example:

~~~text
temperature,device_id=s01,site=hcm value=25.4,quality=1i 1796544000000000000
temperature,device_id=s02,site=hcm value=26.1,quality=1i 1796544000000000000
humidity,device_id=s01,site=hcm value=62.5 1796544000000000000
~~~

These are three lines in the same payload. Whether the server accepts or rejects them depends on the endpoint, product, and partial-write options.

Do not infer that three lines form a business transaction. If the second line fails, the outcome of the first and third lines can differ by product.

---

## 2. Reading Write Responses: HTTP 2xx Alone Is Insufficient

HTTP status codes must be interpreted per API and product:

| Response | Typical Meaning | What to Check |
| --- | --- | --- |
| 204 No Content | Request written successfully per endpoint contract | Does the product write synchronously; was the batch complete |
| 201 Created | Used by some InfluxDB 3 products when a batch is partially written | Read response body to see which lines were rejected |
| 400 Bad Request | Invalid syntax or data; either whole or partial rejection | Response body and partial-write option |
| 422 Unprocessable Entity | InfluxDB 2.x OSS may write valid points and reject bad points | Do not blindly retry the whole batch |
| 401/403 | Invalid authentication or authorization | Token, scope, bucket/database |
| 413 | Payload too large | Split batch and re-verify |
| 429/503 | Rate-limited or temporarily unavailable for writes | Retry with backoff per guidance and headers |

Do not infer atomicity from the status code alone. For example, InfluxDB OSS 2.x can return 422 when part of the points are rejected, while InfluxDB 3 Core's native write endpoint by default can also return 400 after writing valid lines and rejecting bad lines.

A response may include details about failed lines. Applications should record:

- HTTP status.
- Response body.
- Endpoint and server version.
- Application-generated batch identifier.
- Count of sent lines, acknowledged lines, and rejected lines.
- Timestamp precision and target bucket/database.

Without logging this information, retries can create duplicate points or drop valid data already accepted by the server.

---

## 3. InfluxDB 1.x: WAL, Local Writes, and Enterprise Cluster Consistency

### 3.1. InfluxDB 1.x OSS: Single-Node WAL and Cache

InfluxDB 1.x uses the TSM storage engine. On a single node, the typical write path is:

1. Server receives line protocol and validates data.
2. Points are appended to the Write-Ahead Log (WAL).
3. WAL is fsynced to disk.
4. Data is placed in the in-memory cache.
5. Success response is returned to the client.
6. Queries read data by combining cache and TSM files.

The WAL enables recovery of recent points after a process restart. The cache makes new points queryable without waiting for compaction into TSM files.

~~~mermaid
flowchart TD
    A["HTTP /write"] --> B["Parse and validate"]
    B --> C["Append WAL"]
    C --> D["fsync WAL"]
    D --> E["Update cache"]
    E --> F["HTTP success"]
    E --> G["Query cache + TSM"]
    C --> H["Snapshot / compaction"]
    H --> I["TSM files"]
~~~

On a healthy OSS node, a successful write response corresponds to durable WAL persistence and an updated cache. Queries on that node can read the new data from cache.

This does not create a multi-request transaction. It describes the path of a single write request inside the storage engine.

### 3.2. Batches in InfluxDB 1.x Are Not Business Transactions

A multi-line payload can encounter per-point errors, such as:

- Invalid line protocol syntax.
- Invalid timestamp.
- Field type conflict.
- Retention policy violation.
- Configured series/tag limits.

InfluxDB can report partial writes when some points in a batch fail while others were written. If the client sees only a generic error and retries the entire payload, already-written points get sent again.

Handle errors line by line or keep batches small enough to pinpoint exactly what was accepted.

### 3.3. InfluxDB 1.x Enterprise: Consistency Means Confirming Replicas

In an InfluxDB Enterprise v1 cluster, the **consistency** parameter on **/write** specifies how many replicas must acknowledge before the coordinator node returns success.

| Level | Success Condition |
| --- | --- |
| **any** | One node acknowledges, or the write-receiving node queues data into hinted handoff |
| **one** | At least one replica acknowledges; queuing in hinted handoff alone is not enough |
| **quorum** | Majority of replicas acknowledge |
| **all** | All replicas of the shard acknowledge |

Example:

~~~text
POST /write?db=metrics&consistency=quorum
~~~

With replication factor 2, **quorum** equals **all**. With replication factor greater than 2, **quorum** requires a majority of replicas.

This consistency level governs **write acknowledgement** within the cluster. It is not a transaction spanning multiple requests and does not replace understanding how queries route to replicas.

### 3.4. Hinted Handoff Means Write Failure Does Not Guarantee Data Loss

When a replica is unavailable, InfluxDB Enterprise can enqueue writes into hinted handoff to replay when the node recovers.

Consequences:

- With **any**, queuing into hinted handoff can suffice for the coordinator node to return success.
- With **one** or **quorum**, a request may return failure if too few replicas confirmed, yet data can still be written later when hinted handoff replays.
- With **all**, the client receives success only when every replica confirms; if one replica fails, the client may see failure even though some nodes already wrote or queued the data.

Consequently, retrying immediately after any HTTP failure can resend data already accepted by part of the cluster. Clients need idempotency and reconciliation strategies.

### 3.5. Read-After-Write in Enterprise v1

A cluster query is coordinated across nodes holding shard replicas. Under low write consistency such as **one**, one replica may have confirmed while another replica is still receiving data via hinted handoff.

Therefore:

- Queries hitting a replica that received the write can see the new point.
- Queries hitting a lagging replica may not see that point yet.
- Completing hinted handoff converges replicas, but does not turn individual requests into synchronous transactions across all nodes.

If business logic requires immediate reads on all query paths, design and test write consistency, replication factor, query routing, and hinted handoff state together. Do not infer cluster-wide read guarantees solely from a successful write response.

---

## 4. InfluxDB 2.x OSS: Synchronous Writes on TSM

### 4.1. Write API and WAL

InfluxDB OSS 2.x continues using the TSM storage engine. The standard API is:

~~~text
POST /api/v2/write?org=ORG&bucket=BUCKET&precision=ns
~~~

In OSS, the write endpoint processes synchronously. The storage engine writes the WAL, fsyncs, updates cache, and returns the response after data is written. New points are queryable from cache and TSM.

This flow suits applications that write a point or batch and then immediately query on the same instance after a success response.

### 4.2. Partial Writes in InfluxDB OSS 2.x

The API can return:

- **204 No Content:** all data in the request was written.
- **422 Unprocessable Entity:** some or all data was rejected; valid points are still ingested and queryable.

Example batch with two lines:

~~~text
sensor_reading,device_id=s01 temperature_c=25.4 1796544000000000000
sensor_reading,device_id=s02 temperature_c="hot" 1796544000000000000
~~~

Suppose field **temperature_c** is already established as float. The second line sends a string and hits a schema conflict. InfluxDB can write the first line, reject the second line, and return 422 with error details.

**Do not interpret 422 as the entire batch rolling back.** Valid points may already be written and queryable.

### 4.3. What Are the Limits of Read-After-Write on OSS 2.x?

On a single OSS 2.x instance, the write API is synchronous and puts data into WAL/cache before returning success. However, this does not equate to strong transactional isolation across multiple requests or concurrent queries.

InfluxDB design docs also note that the system prioritizes read/write throughput over strong consistency; at very high ingestion rates, queries may not include the very latest data at execution time. Therefore:

- Wait for the write response before issuing queries dependent on newly written data.
- Under heavy ingestion load, test read-after-write under realistic workloads.
- If a query drives a critical decision that cannot be wrong, build verification or state tracking in the application.
- Never treat a query running concurrently with multiple writes as a transactional snapshot across requests.

### 4.4. Updates and Deletes Are Not General Transactional Operations

InfluxDB restricts updates/deletes to optimize an append-heavy data flow. Rewriting points with duplicate identities follows specific field-merge rules; deletes may be handled via tombstones and compaction.

Do not use updates/deletes like transactional SQL statements that can roll back alongside other writes.

---

## 5. InfluxDB Cloud (TSM): 2xx May Only Confirm Queuing

InfluxDB Cloud powered by TSM uses an asynchronous write path:

1. API validates the request.
2. If the request is queued, the API returns HTTP 2xx.
3. The system processes writes asynchronously.
4. Data becomes queryable after a Time To Become Readable (TTBR).

**HTTP 204 does not mean points are immediately queryable.** It means the request was added to the durable write queue.

### 5.1. TTBR Varies by Query Type

Per InfluxDB Cloud TSM documentation:

| Case | Flux | InfluxQL |
| --- | ---: | ---: |
| Existing field | ~1 second | ~1 second |
| New field | ~1 second | Can be ~10–15 minutes |

These figures describe documented behavior, not a fixed SLA for every cluster, time, or load level.

InfluxQL relies on a metadata cache for fields/series. When writing a new field, the metadata cache may not yet be refreshed. Flux does not rely on that metadata cache in the same way.

### 5.2. Preserving Request Ordering

If Cloud TSM must process writes/deletes in the order sent by the application:

1. Wait for the success response of the preceding request.
2. Only then send the next request.
3. If immediate querying is needed, wait for TTBR or poll with backoff.
4. Do not treat a 204 response as completion of data processing.

One request being queued before another does not mean data is readable across every query path.

### 5.3. Distinguishing Cloud TSM from Newer Cloud Products

InfluxDB Cloud powered by TSM and InfluxDB 3 Cloud Serverless/Cloud Dedicated products differ in storage engine, APIs, and semantics. Do not apply Cloud TSM's TTBR behavior to Cloud Serverless or Cloud Dedicated.

Always verify the exact product name in the About/cluster page or endpoint before designing read-after-write checks.

---

## 6. InfluxDB 3 Core: WAL Persistence, Partial Writes, and no_sync

### 6.1. Data Path in Core

InfluxDB 3 Core uses the IOx storage engine. Main write flow:

1. Validate line protocol and buffer data in the in-memory write buffer.
2. Flush WAL to object storage.
3. Move data into the queryable buffer.
4. Periodically persist older data as Parquet.
5. Use caches to accelerate queries over persisted data.

Per documented default configuration, WAL flushes roughly every second. Once WAL persistence finishes, data moves into the queryable buffer for querying.

~~~mermaid
flowchart TD
    A["POST /api/v3/write_lp"] --> B["Validate"]
    B --> C["Write buffer in memory"]
    C --> D["WAL persistence to object store"]
    D --> E["Queryable buffer"]
    E --> F["Query can read recent data"]
    E --> G["Parquet persistence"]
    G --> H["Longer-term storage"]
~~~

What must be separated is when the server acknowledges a request versus when data traverses each stage. The **no_sync** setting determines whether the server waits for WAL persistence before acknowledging.

### 6.2. no_sync=false: Default, Waits for WAL Persistence

With the native endpoint:

~~~text
POST /api/v3/write_lp?db=metrics&no_sync=false
~~~

**no_sync=false** is the default. The server acknowledges writes after the WAL is flushed to object storage. This reduces data loss risk if the process crashes before WAL persistence completes, at the trade-off of higher response latency.

Once WAL persistence completes, data moves to the queryable buffer. When the API returns 204 for a fully accepted batch, write API documentation states that the data in the batch is written and queryable.

### 6.3. no_sync=true: Early Response, Reduced Durability Guarantee

~~~text
POST /api/v3/write_lp?db=metrics&no_sync=true
~~~

With **no_sync=true**, the server can respond before WAL persistence finishes. Data has been validated and entered the WAL path, but lacks the default durability confirmation.

Risks:

- A process or host crash before WAL persistence can lose early-acknowledged data.
- Never treat this early response as a durability guarantee for unrecoverable data.
- Never assume a query immediately following the response will always see the data if persistence/query availability has not finished.

Select **no_sync=true** only when prioritizing throughput/latency over per-request durability guarantees and the application can tolerate or recover from data loss.

### 6.4. accept_partial Controls Native Batch Atomicity

The native **/api/v3/write_lp** endpoint provides the **accept_partial** parameter:

| Value | Behavior |
| --- | --- |
| **true** (default) | Writes valid lines; rejects bad lines; response indicates partial write |
| **false** | If any line has an error, rejects the entire batch and writes nothing |

Example requesting all-or-none in a batch:

~~~text
POST /api/v3/write_lp?db=metrics&accept_partial=false&no_sync=false
~~~

This option prevents partial writes within a batch. However, it applies only to **a single request/batch** on this endpoint. It does not create transactions across multiple HTTP requests, multiple databases, or application-level workflows.

### 6.5. v1/v2 Compatibility APIs in InfluxDB 3 Have Distinct Semantics

InfluxDB 3 Core provides compatibility endpoints:

- **/write** for InfluxDB 1.x clients.
- **/api/v2/write** for InfluxDB 2.x clients.

For these compatibility endpoints, API documentation describes batch behavior different from native v3:

- If any line is invalid, the entire batch is rejected.
- Partial writes are not supported on these compatibility endpoints.
- The **accept_partial** parameter is ignored.
- InfluxDB 1.x style **consistency** parameters are accepted for compatibility but ignored by InfluxDB 3.

Thus, different endpoints on the same InfluxDB 3 Core server can have different batch semantics. Document the exact endpoint used in integration specs and tests.

---

## 7. InfluxDB 3 Enterprise: Ingest Nodes, Query Nodes, and Replication Latency

### 7.1. Separating Ingest and Query Roles

In multi-node Enterprise deployments, roles can be specialized:

- **Ingest node:** receives line protocol and handles writes.
- **Query node:** executes queries and returns data.
- **Compactor node:** handles compaction.
- **Process node:** runs trigger-based plugins.

A write accepted by an ingest node does not mean all query nodes possess the same data instantaneously.

### 7.2. WAL Replication to Query Nodes

Query nodes pull new WAL files from ingest nodes via replication. In current storage engine configuration, **--replication-interval** defaults to 250ms to poll for new WALs.

This is a polling interval, not a guarantee that every point becomes readable after exactly 250ms. Actual lag also depends on:

- Whether the ingest node has flushed the WAL yet.
- Object storage responsiveness.
- Whether the query node is keeping up with the replication queue.
- Whether a node is recovering/catching up after an outage.
- Concurrent ingestion and query loads at that moment.

If queries are load-balanced to a lagging node, queries can return older data relative to the ingesting node.

### 7.3. Cluster Read-After-Write Requires Knowing the Read Path

Suppose a client writes to ingest node A, receives success, and sends a query through a load balancer to query node B.

Two distinct milestones exist:

1. Write confirmed under the ingest endpoint's durability contract.
2. New WAL replicated by query node B and merged into its node buffer.

If B has not caught up, the query may miss the just-written point. When verifying read-after-write:

- Know which ingest node received the request.
- Know which query node served the query.
- Monitor replication/catch-up status.
- Inspect **--replication-interval** and replication queue/concurrency settings.
- Never treat object-store strong read-after-write as proof that all query replicas are synced.

### 7.4. Object-Store Consistency Is a Separate Infrastructure Requirement

InfluxDB 3 Enterprise requires object stores supporting:

- Strong read-after-write: GET immediately after PUT sees the newly written object.
- Strong list-after-write: LIST immediately after PUT sees the new key.
- Conditional PUT-if-not-exists to serialize catalog object creation operations.

These requirements protect the catalog and cluster state. They do not amount to an immediate-read contract for metrics across every query node.

Distinguish two questions:

- **Object store:** can nodes read written catalog/WAL objects?
- **Query replica:** has the query node fetched, merged, and started serving new WAL data?

Object-store guarantees are a prerequisite for proper cluster operation, not a substitute for monitoring WAL replication.

---

## 8. InfluxDB 3 Cloud Serverless and Cloud Dedicated

InfluxDB 3 Cloud products use the generation-3 engine/API; do not conflate their semantics with Cloud TSM.

Cloud Serverless and Cloud Dedicated write API documentation describes per-request synchronous writes:

- **204 No Content:** entire batch ingested.
- A dedicated partial-write response may be returned when configured to ingest valid points and reject invalid ones.
- **400 Bad Request:** entire batch rejected when no valid part exists or the request cannot be accepted.

Cloud Dedicated may return **201 Created** when the cluster permits partial writes and part of the points are written/queryable. Cloud Serverless has corresponding endpoint documentation; inspect the response contract for the exact product and release.

Do not generalize Cloud TSM's 204 behavior to Cloud Serverless/Dedicated, nor assume Core's **no_sync** applies by default to all managed services.

---

## 9. Semantics Matrix by Product

| Product | What Does Write Success Mean? | Partial Batch | Read-After-Write |
| --- | --- | --- | --- |
| InfluxDB 1.x OSS, single node | WAL fsynced and cache updated before success | Partial writes possible | Usually queryable on the ingesting node after success |
| InfluxDB 1.x Enterprise | Depends on any/one/quorum/all and replica ack | Partial writes possible | Lagging replicas / hinted handoff can vary query results |
| InfluxDB 2.x OSS | Synchronous write; 204 when all points written | 422 can mean partial acceptance | Engine places points in cache/WAL; test under very high ingest load |
| InfluxDB Cloud (TSM) | 2xx confirms request queued | Per API and rejected-point response | Eventual consistency; must account for TTBR |
| InfluxDB 3 Core native /api/v3/write_lp | Defaults to waiting for WAL persistence if no_sync=false | accept_partial=true default; false rejects whole batch | After WAL persistence, data enters queryable buffer |
| InfluxDB 3 Core /write or /api/v2/write compatibility | Per compatibility endpoint contract; success returns 204 | Whole batch rejected on any bad line | 204 states data is written and queryable |
| InfluxDB 3 Enterprise cluster | Ingest node confirms per WAL/durability path | Depends on write API | Query nodes may lag due to WAL replication |
| InfluxDB 3 Cloud Serverless/Dedicated | Per managed product write API | Can support partial writes by configuration | Read per product contract, never apply Cloud TSM assumptions |

**How to read this table:** These are semantics documented per product, not a universal latency SLA. Even within the same major version, OSS, Cloud, Enterprise, and compatibility endpoints can differ.

---

## 10. Designing Safe Write/Read Flows

### 10.1. Wait for Responses Before Depending on Newly Written Data

If a subsequent step depends on data from the prior step:

1. Send write.
2. Wait for response.
3. Inspect response body for partial writes or errors.
4. Confirm the specific product performs synchronous writes.
5. Query the exact bucket/database, measurement/table, and time range.
6. If using an eventual service or lagging query replicas, poll with bounded limits and backoff.

Logical flow example:

~~~text
write(batch)
if response indicates complete success:
    query exact series and timestamp
    if point is visible:
        continue
    else:
        wait with bounded backoff
        retry query
else if response indicates partial success:
    inspect rejected lines
    reconcile accepted and rejected points
else:
    classify error before retry
~~~

Do not repeat writes merely because a query does not see the point yet if the endpoint has eventual visibility. Retrying writes can create duplicates or conflicts.

### 10.2. Idempotency on Retries

InfluxDB point identity is defined by measurement/table, tag set, and timestamp. Retrying the same point identity can merge or overwrite fields depending on engine semantics.

For safe retries:

- Keep original timestamps stable across retries.
- Keep tag sets stable.
- Track batch IDs or event IDs at the application layer for reconciliation.
- Distinguish retrying the same event from a brand new event.
- Read response bodies to see which lines were written.
- Never increment timestamps arbitrarily per retry to avoid duplicates.

On TSM versions, rewriting the same point identity merges field sets and newer field values can overwrite old fields. InfluxDB 3 Core must not be used as an upsert mechanism relying on "the later write always wins".

### 10.3. Do Not Retry Entire Partial Batches Without Analysis

Suppose a batch has 100 lines and the server reports 3 bad lines, meaning 97 valid lines were already written.

If you retry all 100 lines:

- The 97 old lines hit the same point identities again.
- The 3 bad lines keep failing if the payload is unfixed.
- Field conflicts or altered data may occur if payloads changed.
- The application loses track of whether the batch actually finished.

Correct workflow:

1. Parse the list of rejected lines.
2. Record state for the 97 accepted lines.
3. Fix the root cause of the 3 bad lines.
4. Resend only the unaccepted portion.
5. Query/reconcile by business identity if needed.

### 10.4. Distinguish Timeouts from Server Rejections

If a client times out before receiving a response, you cannot conclude the server failed to write the data. The request may have reached the server and been processed while the response was lost in transit.

Before retrying:

- Query by point identity if feasible.
- Check the application's batch/event ledger.
- Use stable timestamps/tags/fields for idempotent retries.
- On InfluxDB Enterprise v1, check hinted handoff during cluster outages.
- On InfluxDB 3 Enterprise, check ingest/replication status.

A timeout is an unknown outcome from the client's perspective; it is not synonymous with a server-side write failure.

### 10.5. Do Not Turn Read-After-Write into an Infinite Polling Loop

Applications should enforce:

- Total deadline for verification.
- Exponential/increasing backoff intervals.
- Maximum retry count.
- Metrics measuring time from write success to query visibility.
- Logs recording endpoint, node, bucket/database, timestamp, and errors.

If the deadline expires, return a pending/unknown status or route to a reconciliation workflow. Never generate unbounded query load that worsens existing lag.

---

## 11. Practical Examples by Product

### 11.1. InfluxDB OSS 2.x: Write Then Read

Write one point:

~~~bash
curl --request POST \
  "http://localhost:8086/api/v2/write?org=acme&bucket=factory&precision=ns" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'sensor_temperature,device_id=s01 temperature_c=25.4 1796544000000000000'
~~~

If the response is 204, the OSS write API confirms the request's data was written. Query back the exact time range:

~~~flux
from(bucket: "factory")
    |> range(
        start: 2026-12-06T00:00:00Z,
        stop: 2026-12-07T00:00:00Z,
    )
    |> filter(fn: (r) =>
        r._measurement == "sensor_temperature" and
        r.device_id == "s01" and
        r._field == "temperature_c"
    )
~~~

If 422 is returned, read the body to identify rejected lines; do not assume the batch rolled back.

### 11.2. InfluxDB Cloud TSM: Waiting for TTBR

After `/api/v2/write` returns 204, the request has been queued. An immediate query may not see the point yet.

Applications should separate states:

- **accepted_by_queue:** API accepted the request.
- **visible_to_query:** query has observed the point.
- **reconciled:** application verified all expected points.

Never mark `visible_to_query` based solely on HTTP 204.

### 11.3. InfluxDB 3 Core: Requesting All-or-None for a Batch

~~~bash
curl --request POST \
  "http://localhost:8181/api/v3/write_lp?db=factory&accept_partial=false&no_sync=false&precision=nanosecond" \
  --header "Authorization: Bearer $DATABASE_TOKEN" \
  --header "Content-Type: text/plain" \
  --data-binary 'sensor_temperature,device_id=s01 temperature_c=25.4 1796544000000000000
sensor_temperature,device_id=s02 temperature_c=26.1 1796544000000000000'
~~~

With `accept_partial=false`, if any line errors, the endpoint rejects the entire batch. `no_sync=false` preserves the default wait for WAL persistence.

This provides atomicity for one write batch, not a multi-request transaction.

### 11.4. InfluxDB 3 Core: Intentional Partial Writes

~~~text
POST /api/v3/write_lp?db=factory&accept_partial=true&no_sync=false
~~~

If one line violates schema, valid lines may still be written and the response identifies rejected lines. The client must parse errors, fix that subset, and resend in a controlled manner.

### 11.5. InfluxDB Enterprise v1: Choosing Write Consistency

Example write requesting quorum:

~~~text
POST /write?db=factory&consistency=quorum
~~~

Choose `quorum` when majority-replica confirmation is required. If using `one`, a success response does not prove all replicas have the data. If all replicas must confirm before success, select `all` and accept higher latency/failure rates when a single replica is unavailable.

### 11.6. InfluxDB 3 Enterprise: Checking Query Node Lag

In a multi-node cluster:

1. Send write to the ingest endpoint.
2. Record timestamp and response.
3. Query via load balancer or a specific query node.
4. If data is missing, check replication/catch-up.
5. Never resend the point just because a query node has not received the WAL yet.

The default `--replication-interval` is currently documented as 250ms. This is a polling interval, not a read-after-write SLA.

---

## 12. Testing Atomicity and Read-After-Write

An integration test suite should test each property independently.

### 12.1. Batch Atomicity Test

Build a payload containing:

- Valid line A.
- Valid line B.
- Type-error line C.

Send the payload to your target endpoint/product and record:

| Question | What to Verify |
| --- | --- |
| What is the HTTP status? | 204, 400, 422, or 201 depending on endpoint |
| Does A exist? | Query by identity A |
| Does B exist? | Query by identity B |
| Does C exist? | Confirm rejection |
| Does response pinpoint the bad line? | Save body and line number |

Repeat with all-or-none configuration if supported by the endpoint. Never use tests from one product to draw conclusions about another product's semantics.

### 12.2. Read-After-Write Test

1. Construct a point with a unique test tag/ID and known timestamp.
2. Send write and save response.
3. Immediately after the response, query the exact series and time range.
4. Record the timestamp when the query first observes the point.
5. Repeat enough times to observe the latency distribution.
6. Run under both low and high ingestion load.
7. For clusters, query across multiple nodes/load-balancer paths.

Metrics to collect:

- Write response latency.
- Time to become queryable (TTBR).
- First-attempt query hit rate.
- Maximum latency and p95/p99 percentiles.
- Replication lag/catch-up in clusters.
- Retry counts and unknown-outcome writes due to timeouts.

### 12.3. Crash/Durability Tests Only in Staging/Test Environments

If verifying durability, simulate crash/restart in a test environment:

- Compare default requests against `no_sync=true` requests in InfluxDB 3 Core.
- Verify points after server restart.
- Inspect logs/WAL and request responses.
- Never test by killing production servers or deleting WALs.

A query seeing data before a crash does not prove durable persistence if the endpoint allows early acknowledgement.

---

## 13. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| HTTP 204 always means all replicas are synced | 204 only reflects the endpoint contract; Cloud TSM uses it to confirm queuing |
| A batch is a transaction | A batch is one request's payload; it can be partial depending on the API |
| Write failure means zero data was written | Enterprise v1 hinted handoff or partial writes can leave partial data persisted |
| Queries right after write always see the point | Cloud TSM and query-node replication can introduce latency |
| WAL flush finished means Parquet/TSM compaction finished | WAL durability and compaction are distinct stages |
| `no_sync=true` is a harmless latency optimization | It weakens durability guarantees on write acknowledgement |
| InfluxDB 1.x `consistency=all` works on InfluxDB 3 | InfluxDB 3 compatibility API ignores the consistency parameter |
| `accept_partial=false` creates a system-wide transaction | It controls only one batch on the native v3 write endpoint |
| Retrying the entire batch is always safe | Can resend already-written lines and cause conflicts/duplicates |
| Query node lag means you should immediately rewrite data | Check replication/visibility before retrying |

---

## 14. Decision Guide by Business Requirement

### When High Throughput Is Needed

- Send moderately large batches.
- Deliberately choose partial write vs. all-or-none.
- Use `no_sync=true` only when durability risk is acceptable.
- Monitor rejected points and write queues.
- Separate write latency from read visibility latency.

### When Immediate Verification After Write Is Needed

- Choose a synchronous endpoint appropriate for the product.
- Wait for the response before querying.
- Use matching database/bucket and timestamp precision.
- On Cloud TSM, measure TTBR and poll with backoff.
- On InfluxDB 3 Enterprise, account for query nodes and replication lag.

### When Batches Must Not Be Partially Written

- Use an endpoint with explicit all-or-none behavior.
- InfluxDB 3 Core native endpoint: consider `accept_partial=false`.
- Do not assume `/api/v2/write` in InfluxDB 2.x OSS behaves the same way.
- Do not send multiple independent batches if business logic requires full rollback; orchestrate state in the application.

### When Consistency Across Replicas Is Needed

- InfluxDB Enterprise v1: understand any, one, quorum, all, and hinted handoff.
- InfluxDB 3 Enterprise: understand ingest/query node topology and WAL replication.
- Verify object-store consistency for the InfluxDB 3 Enterprise catalog.
- Measure query-node lag instead of inferring from write responses.

### When Multi-Step Business Transactions Are Needed

Use an application orchestration layer or an appropriate transactional system for business state. InfluxDB stores time-series facts; applications manage workflows, commit states, retries, deduplication, and reconciliation.

---

## 15. Production Checklist

### Transactions and Batches

- [ ] Determined whether the application requires atomicity per point, per batch, or across multi-request workflows.
- [ ] Confirmed whether the endpoint supports partial writes or all-or-none.
- [ ] Checked handling of bad lines and response bodies.
- [ ] Avoided assuming multiple HTTP requests participate in one transaction.
- [ ] Implemented batch IDs or reconciliation mechanisms for retries.

### Durability and Acknowledgements

- [ ] Verified whether write acknowledgement occurs after WAL fsync, WAL object-store persistence, or queuing only.
- [ ] Decided explicitly whether `no_sync=true` is used.
- [ ] Distinguished WAL from TSM/Parquet compaction.
- [ ] Established policies for timeouts and unknown-outcome responses.
- [ ] Never marked data durable solely because the client sent the request.

### Read-After-Write and Replication

- [ ] Identified exact product: OSS, Enterprise, Cloud TSM, or Cloud 3.
- [ ] Identified exact v1/v2/v3 endpoint used.
- [ ] Checked whether queries route to nodes/replicas separate from the ingesting node.
- [ ] Measured TTBR or query-node replication lag.
- [ ] Enforced polling deadlines and backoff.
- [ ] Tested under both low and high ingestion loads.

### Retries and Reconciliation

- [ ] Kept timestamps/tag sets stable across retries.
- [ ] Never blindly retried full partial batches.
- [ ] Distinguished timeouts from server rejections.
- [ ] Logged rejected lines and batch statuses.
- [ ] Established reconciliation workflows for ambiguous outcomes.

**Key Takeaway:** Determine exactly what is confirmed when a write returns. InfluxDB 1.x Enterprise provides replica-based write consistency; InfluxDB 2.x OSS writes synchronously whereas Cloud TSM queues asynchronously; InfluxDB 3 Core offers `accept_partial` and `no_sync`; InfluxDB 3 Enterprise adds WAL replication latency to query nodes. No single transaction/read-after-write guarantee applies uniformly across all products and endpoints.

## Official References

1. [InfluxDB 1.x OSS — TSM storage engine](https://docs.influxdata.com/influxdb/v1/concepts/storage_engine/) — WAL fsync, cache, queries, and compaction.
2. [InfluxDB 1 Enterprise — Write API](https://docs.influxdata.com/enterprise_influxdb/v1/api/write/) — consistency any/one/quorum/all.
3. [InfluxDB 1 Enterprise — Clustering](https://docs.influxdata.com/enterprise_influxdb/v1/concepts/clustering/) — write consistency, hinted handoff, and query replicas.
4. [InfluxDB OSS 2.x — Write API](https://docs.influxdata.com/influxdb/v2/api/write/) — synchronous write differences between OSS and Cloud TSM.
5. [InfluxDB OSS 2.x — Troubleshoot write requests](https://docs.influxdata.com/influxdb/v2/write-data/troubleshoot/) — 204, 422, partial writes, and rejected points.
6. [InfluxDB OSS 2.x — Storage engine](https://docs.influxdata.com/influxdb/v2/reference/internals/storage-engine/) — WAL, fsync, cache, and queryability.
7. [InfluxDB OSS 2.x — Design principles](https://docs.influxdata.com/influxdb/v2/reference/key-concepts/design-principles/) — strong consistency limits, updates/deletes, and duplicate data.
8. [InfluxDB Cloud (TSM) — Time To Become Readable](https://docs.influxdata.com/influxdb/cloud/reference/internals/ttbr/) — queues, eventual consistency, and Flux/InfluxQL delays.
9. [InfluxDB 3 Core — v3 write_lp API](https://docs.influxdata.com/influxdb3/core/write-data/http-api/v3-write-lp/) — accept_partial, no_sync, and WAL acknowledgement.
10. [InfluxDB 3 Core — Write API](https://docs.influxdata.com/influxdb3/core/api/write-data/) — partial writes, compatibility endpoints, and HTTP responses.
11. [InfluxDB 3 Core — Durability internals](https://docs.influxdata.com/influxdb3/core/reference/internals/durability/) — WAL persistence and query availability.
12. [InfluxDB 3 Enterprise — Storage engine configuration](https://docs.influxdata.com/influxdb3/enterprise/reference/storage-engine-config-options/) — replication interval and query-node buffers.
13. [InfluxDB 3 Enterprise — Object storage requirements](https://docs.influxdata.com/influxdb3/enterprise/admin/object-storage/) — strong read-after-write and list-after-write for catalog.
14. [InfluxDB 3 Cloud Serverless — Write API](https://docs.influxdata.com/influxdb3/cloud-serverless/api/write-data/) — responses and partial writes by product.
15. [InfluxDB 3 Cloud Dedicated — Write API](https://docs.influxdata.com/influxdb3/cloud-dedicated/api/data-api/write-data/) — synchronous responses and configurable partial writes.
