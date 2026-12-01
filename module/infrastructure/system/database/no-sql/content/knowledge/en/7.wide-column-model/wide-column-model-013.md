# Hands-On Lab: Event Data or Access History by Key and Time

A worthwhile experiment with the **wide-column model** must start from the questions the application actually asks: "Fetch the newest events for this user," "Read a device's history over a time interval," or "Display the 20 most recent accesses." When queries always know an **identifying key** and need data ordered by **time**, how you choose the *partition key*, *clustering columns*, and grouping duration (*time bucket*) directly dictates read paths, load distribution, and scalability.

This lesson practices with **Apache Cassandra and CQL**. We will design two ways to store access history, seed synthetic data, run key/time queries, inspect metrics, and analyze trade-offs: large partitions vs. many partitions, reading newest vs. reading many days, correctness under retries, and the cost of an ultra-hot user. Illustrative CQL targets Cassandra versions supporting the presented syntax; interfaces, operational commands, and technical guarantees must be verified against the exact version deployed.

> **Example scope:** access history is technical in nature and uses synthetic data. All load, size, and latency figures in this lesson are **hypothetical or experimental targets**, not Cassandra benchmark results or performance promises. Data creation and deletion commands should only be run in test environments.

## 1. Turning Business Requirements into Storage Questions

Suppose a platform records user access activity. Each event has a tenant, user, occurrence timestamp, event ID, action, resource path, HTTP status code, and processing latency.

A representative record:

~~~json
{
  "tenantId": "t01",
  "userId": "u-hot",
  "eventId": "550e8400-e29b-41d4-a716-446655440001",
  "occurredAt": "2026-11-14T08:20:00Z",
  "action": "VIEW",
  "resourcePath": "/catalog/42",
  "statusCode": 200,
  "latencyMs": 18
}
~~~

Learning requirements must be written as concrete **access patterns**:

| Code | Application Question | Known Inputs | Returned Data | Characteristics |
|---|---|---|---|---|
| Q1 | Get the 20 newest events for a user on a day | `tenantId`, `userId`, UTC date | 20 rows in descending time order | Heavy reads, low latency |
| Q2 | Read a user's events from 09:00 to 10:00 | User key, date, timestamp range | Rows within range | Range read |
| Q3 | View a user's history across seven days | User key, date range | Rows across multiple days, paginated | Multi-group read |
| Q4 | View all HTTP 5xx errors for a tenant | Tenant, time, error status | Error events across many users | Different access path from Q1–Q3 |
| Q5 | Write an event from an API or consumer | Stable event identifier | Exactly one logical event under retries | Continuous write load |
| Q6 | Delete or expire overly old historical data | Retention policy | Expired data no longer accessible per contract | Data lifecycle |

From this table, notice: **Q1–Q3 all locate data by user and time**, whereas Q4 asks across all users in a tenant. A table optimized for Q1 does not automatically serve Q4 efficiently.

Lab objectives include: creating two wide-column models, explaining every component of the primary key, writing reproducible data, reading accurately by order and time range, measuring latency/throughput/storage, and choosing a model backed by evidence.

## 2. Three Design Decisions: Partition, Row, Clustering

Cassandra organizes rows by **partition key**. Rows sharing the same partition key belong to the same logical partition. Inside a partition, **clustering columns** identify and order rows in a declared sequence.

Diagram of a history group:

~~~text
Partition key = (tenant_id=t01, user_id=u-hot, bucket_day=2026-11-14)
┌───────────────────────┬─────────────────────────┬────────┬──────────────┐
│ occurred_at DESC      │ event_id                │ action │ resource     │
├───────────────────────┼─────────────────────────┼────────┼──────────────┤
│ 2026-11-14T08:20:00Z  │ ...001                  │ VIEW   │ /catalog/42  │
│ 2026-11-14T08:15:00Z  │ ...002                  │ LOGIN  │ /login       │
│ 2026-11-14T08:10:00Z  │ ...003                  │ VIEW   │ /home        │
└───────────────────────┴─────────────────────────┴────────┴──────────────┘

Partition key = (tenant_id=t01, user_id=u-hot, bucket_day=2026-11-13)
┌───────────────────────┬─────────────────────────┬────────┬──────────────┐
│ 2026-11-13T23:40:00Z  │ ...010                  │ VIEW   │ /home        │
└───────────────────────┴─────────────────────────┴────────┴──────────────┘
~~~

In CQL syntax:

~~~sql
PRIMARY KEY ((tenant_id, user_id, bucket_day), occurred_at, event_id)
~~~

Meaning of each part:

- `(tenant_id, user_id, bucket_day)` is a **composite partition key**. All three values are needed to pinpoint a partition accurately.
- `occurred_at` and `event_id` are **clustering columns**. They distinguish rows and determine ordering within the partition.
- The full primary key combination identifies a single row. Two writes using the exact same primary key target the same logical row, under Cassandra's update semantics.
- `action`, `resource_path`, `status_code`, and `latency_ms` are **regular columns**: business-meaningful data that do not create primary access paths in this model.

**Pay attention to parentheses:**

~~~sql
-- Partition key is only tenant_id; user_id is a clustering column.
PRIMARY KEY (tenant_id, user_id, occurred_at)

-- Composite partition key consists of tenant_id and user_id.
PRIMARY KEY ((tenant_id, user_id), occurred_at)

-- Composite partition key consists of tenant, user, and day.
PRIMARY KEY ((tenant_id, user_id, bucket_day), occurred_at, event_id)
~~~

These three definitions are not equivalent. Changing parentheses changes how data is grouped, routed, and sized per partition.

## 3. Why Must Time Buckets Be Considered?

An initial design puts **a user's entire history** into one partition:

~~~sql
PRIMARY KEY ((tenant_id, user_id), occurred_at, event_id)
~~~

This is convenient when a query views a user's full history: knowing tenant and user suffices to locate it. Yet for long-lived or prolific users, the partition grows continuously. A single user generating thousands of events/second can also turn one partition or replica group into a hotspot.

An alternative splits by day:

~~~sql
PRIMARY KEY ((tenant_id, user_id, bucket_day), occurred_at, event_id)
~~~

Then single-day queries touch one partition, while multi-day queries touch multiple partitions. In exchange, a partition no longer grows across many years.

| Decision | Unbucketed | Daily | Hourly |
|---|---|---|---|
| Partition key | Tenant + user | Tenant + user + day | Tenant + user + hour |
| Events/partition | Grows with user age | Bounded by daily traffic | Bounded by hourly traffic |
| Viewing last 30 minutes | Usually one partition | Usually one partition, possibly two across midnight | One or two buckets |
| Viewing 7 days | Potentially one huge partition | Roughly 7–8 partitions depending on boundaries | Up to hundreds of partitions |
| Risk | Oversized partition, hot partition | Fan-out on multi-day queries | Many small partitions, higher coordination |

Partition counts on multi-day queries are estimates along interval boundaries. When using half-open `[start, end)` intervals, compute the exact buckets intersecting the range.

For example, a user emitting 2 events/second continuously produces 172,800 events in 24 hours, and over 5 million events in a month. At roughly 300 logical bytes per event, payload alone reaches roughly 52 MB per day before overhead, indexes, and storage structures. This is **only a logical volume estimate**, not exact on-disk bytes or a safety threshold for Cassandra.

**Bucket selection must rely on real distributions:** how many normal users are active, how heavy the hottest user is, how long APIs typically query, and how many partitions each read touches.

## 4. Preparing the Test Cassandra Environment

You can use an existing Cassandra instance in your learning environment. If you need a standalone node, the following Docker command starts a test environment on the default CQL port 9042:

~~~bash
docker run -d --name cassandra-events-lab \
  -p 9042:9042 \
  cassandra:4.1
~~~

Cassandra may take a moment to initialize. Once ready, open `cqlsh` inside the container:

~~~bash
docker exec -it cassandra-events-lab cqlsh
~~~

The `cqlsh` and `nodetool` examples below assume the container is named `cassandra-events-lab`. If using an existing Cassandra installation or organization-managed cluster, substitute the corresponding host address, credentials, and environment name.

A single node only helps learn keyspaces, partitions, and queries. **It does not prove distributed scaling, replication factor greater than one, node fault tolerance, or cross-datacenter latency.** Real failover tests require a dedicated multi-node cluster.

In `cqlsh`, create the lab keyspace:

~~~sql
CREATE KEYSPACE IF NOT EXISTS wide_column_lab
WITH replication = {
  'class': 'SimpleStrategy',
  'replication_factor': 1
};

USE wide_column_lab;
~~~

`SimpleStrategy` and replication factor 1 are solely for single-node examples. Production clusters typically require topology/datacenter-aware replication settings along with defined governance and security rules.

## 5. Creating Two Models to Compare

We create **Table A (unbucketed)** and **Table B (daily bucketed)**. Both tables hold identical fields, allowing us to feed the exact same event set and observe the impact of the partition key.

### 5.1. Table A: History by User, Without Daily Splits

~~~sql
CREATE TABLE IF NOT EXISTS wide_column_lab.events_by_user_all (
    tenant_id text,
    user_id text,
    occurred_at timestamp,
    event_id uuid,
    action text,
    resource_path text,
    status_code int,
    latency_ms int,
    PRIMARY KEY (
        (tenant_id, user_id),
        occurred_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    event_id ASC
);
~~~

All events for a user within a tenant belong to the same partition. It directly serves "get this user's newest events" without needing a date.

### 5.2. Table B: History by User and Day

~~~sql
CREATE TABLE IF NOT EXISTS wide_column_lab.events_by_user_day (
    tenant_id text,
    user_id text,
    bucket_day date,
    occurred_at timestamp,
    event_id uuid,
    action text,
    resource_path text,
    status_code int,
    latency_ms int,
    PRIMARY KEY (
        (tenant_id, user_id, bucket_day),
        occurred_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    event_id ASC
);
~~~

In Table B, `bucket_day` is derived from the UTC date of `occurred_at`. This is an **application convention**: Cassandra does not automatically compute the date from the timestamp on every write. If the system uses a business timezone other than UTC, both writers and readers must apply the exact same rule.

### 5.3. Why Are Two Clustering Columns Needed?

Events can share the same `occurred_at` when timestamp resolution is coarse or multiple requests arrive simultaneously. Using only `occurred_at` as the clustering key gives events with identical timestamps and partition keys the exact same primary key.

Adding `event_id` creates a tie-breaker key:

~~~text
(tenant_id, user_id, bucket_day, occurred_at, event_id)
                   identifies one logical row
~~~

In this experiment, `event_id` is generated **deterministically from the event identifier**, so retrying the same event does not create extra rows. Generating a fresh UUID on every retry creates business-level duplicates even though primary keys remain unique.

`CLUSTERING ORDER BY (occurred_at DESC, event_id ASC)` lets queries fetch the newest events in descending time order. When two events share the same timestamp, `event_id ASC` simply provides deterministic ordering; that UUID order does not necessarily reflect which event actually occurred first.

## 6. Writing Sample Data to Observe Partitions and Ordering

The following statements insert three events on November 14 and one event on November 13 for test user `u-demo`. They write only to **Table B** for illustration and do not collide with the larger dataset generated later.

~~~sql
INSERT INTO wide_column_lab.events_by_user_day
(tenant_id, user_id, bucket_day, occurred_at, event_id,
 action, resource_path, status_code, latency_ms)
VALUES
('t01', 'u-demo', '2026-11-14', '2026-11-14T08:10:00Z',
 550e8400-e29b-41d4-a716-446655440001,
 'VIEW', '/home', 200, 12);

INSERT INTO wide_column_lab.events_by_user_day
(tenant_id, user_id, bucket_day, occurred_at, event_id,
 action, resource_path, status_code, latency_ms)
VALUES
('t01', 'u-demo', '2026-11-14', '2026-11-14T08:15:00Z',
 550e8400-e29b-41d4-a716-446655440002,
 'LOGIN', '/login', 200, 35);

INSERT INTO wide_column_lab.events_by_user_day
(tenant_id, user_id, bucket_day, occurred_at, event_id,
 action, resource_path, status_code, latency_ms)
VALUES
('t01', 'u-demo', '2026-11-14', '2026-11-14T08:20:00Z',
 550e8400-e29b-41d4-a716-446655440003,
 'VIEW', '/catalog/42', 200, 18);

INSERT INTO wide_column_lab.events_by_user_day
(tenant_id, user_id, bucket_day, occurred_at, event_id,
 action, resource_path, status_code, latency_ms)
VALUES
('t01', 'u-demo', '2026-11-13', '2026-11-13T23:40:00Z',
 550e8400-e29b-41d4-a716-446655440010,
 'VIEW', '/home', 200, 22);
~~~

Read all rows **for a single day** with the full partition key:

~~~sql
SELECT occurred_at, event_id, action, resource_path
FROM wide_column_lab.events_by_user_day
WHERE tenant_id = 't01'
  AND user_id = 'u-demo'
  AND bucket_day = '2026-11-14';
~~~

The expected `occurred_at` order is **08:20, 08:15, 08:10** because clustering is declared `DESC`, even though the `INSERT` statements ran in ascending order. The November 13 row lives in a different partition and does not appear in November 14's output.

## 7. Experimenting with Q1: Fetching the N Newest Events by Key

Requirement: display a user's 20 most recent accesses on a day. Table B has a direct access path:

~~~sql
SELECT occurred_at, event_id, action, resource_path, status_code
FROM wide_column_lab.events_by_user_day
WHERE tenant_id = 't01'
  AND user_id = 'u-demo'
  AND bucket_day = '2026-11-14'
LIMIT 20;
~~~

With `u-demo`, the output has three rows newest first. `LIMIT 20` bounds the returned rows; even if the partition holds 10,000 rows, this query requests at most 20 rows along this path.

On Table A, the same user query can be written:

~~~sql
SELECT occurred_at, event_id, action, resource_path, status_code
FROM wide_column_lab.events_by_user_all
WHERE tenant_id = 't01'
  AND user_id = 'u-demo'
LIMIT 20;
~~~

The difference: Table A needs no date, while Table B requires `bucket_day`. You cannot query Table B efficiently with only tenant and user while omitting the date, because separate days create separate partitions.

If an API asks for "the user's 20 newest events **across unbounded dates**," Table B needs logic walking buckets from newest backward within a reasonable range cap. In exchange, Table A has no growth cap on the user's partition.

## 8. Experimenting with Q2: Reading a Timestamp Range Within a Partition

Requirement: view events from 08:12 to before 08:21 on the same day. Apply a range predicate on clustering column `occurred_at`:

~~~sql
SELECT occurred_at, event_id, action, latency_ms
FROM wide_column_lab.events_by_user_day
WHERE tenant_id = 't01'
  AND user_id = 'u-demo'
  AND bucket_day = '2026-11-14'
  AND occurred_at >= '2026-11-14T08:12:00Z'
  AND occurred_at <  '2026-11-14T08:21:00Z';
~~~

Expected result: the **08:20 and 08:15** events; the 08:10 event falls outside the range.

Using half-open intervals `[start, end)` prevents adjacent windows from overlapping on boundaries:

~~~text
[08:00, 09:00) and [09:00, 10:00)
-> an event at exact 09:00 belongs to the second window
-> never double-counted when stitching windows together
~~~

Predicates must match the chosen partition scope. If the real range is 23:50 on Nov 13 to 00:10 on Nov 14, the two tables behave differently:

- Table A can use **one query by user and timestamp range**.
- Table B needs **two queries** against two distinct `bucket_day` partitions, then merges results in order.

This is not a flaw in time bucketing, but **a cost deliberately traded to bound partition size**.

## 9. Experimenting with Q3: Multi-Day Queries and Pagination

One partition holds only one day for one user. A seven-day history API must determine which `bucket_day` values intersect the interval. With half-open intervals, the application algorithm can:

1. Convert `start` and `end` to the same timezone used for bucketing (e.g., UTC).
2. Compute the days intersecting `[start, end)`.
3. For each day, query with **full tenant, user, and `bucket_day`**; bound timestamps on both ends as needed.
4. Merge bucket results by `occurred_at DESC` and `event_id ASC`; apply `limit` at the API layer.
5. Cap maximum days and concurrent sub-requests, track overall latency, and handle per-bucket errors.

~~~mermaid
flowchart TD
    A["GET /users/u42/events?from=...&to=..."] --> B["Compute UTC buckets to read"]
    B --> C["Read day 14 partition"]
    B --> D["Read day 13 partition"]
    B --> E["Read remaining days in range"]
    C --> F["Merge by timestamp and tie-breaker key"]
    D --> F
    E --> F
    F --> G["Limit to 20 results and return next cursor"]
~~~

Pseudocode when data is always bucketed strictly by `occurred_at`:

~~~text
function newestEvents(tenant, user, start, end, limit):
    days = UTC days intersecting [start, end)
    candidates = []
    for day in days (newest to oldest):
        rows = query one partition with time bounds and a bounded page size
        append rows to candidates
        if enough rows exist to determine global top limit:
            stop or continue as required by merge and pagination policy
    sort/merge by occurredAt DESC, eventId ASC
    return first limit rows and a resumable cursor
~~~

In production code, clearly define when enough rows exist to stop and how multi-page reads within each bucket work. When reading partitions in parallel, merge sorted streams while keeping separate pagination state per stream. Reading only one page per bucket assuming it holds all data can miss rows on subsequent pages.

### 9.1. Paging in CQL and Drivers

A multi-row result does not have to be fetched in a single response. Cassandra drivers support **paging via fetch size and paging state**. When using paging state to continue, keep the exact same query, parameters, and predicates; paging state is internal execution state that must not be arbitrarily modified or trusted from unvalidated user input.

In `cqlsh`, you can test pagination with the command:

~~~text
PAGING 10;
~~~

Then execute a `SELECT` returning many rows to observe `cqlsh` fetching subsequent pages. Client `PAGING` helps explore behavior; it does **not** automatically create a safe API cursor for multi-partition history.

For an API, cursors should include a version, tenant/user scope, time interval, current day/bucket, and next position or corresponding paging state. Explicitly define what happens when new events arrive between page calls: data may shift, and you should not assume an immutable snapshot across pages.

## 10. Queries Unsuited to This Table

From `events_by_user_day`, do not expect the following queries to carry the same cost as Q1/Q2:

~~~sql
-- User unknown: full partition key is missing.
SELECT *
FROM wide_column_lab.events_by_user_day
WHERE tenant_id = 't01'
  AND bucket_day = '2026-11-14';

-- status_code known, but partition key is missing.
SELECT *
FROM wide_column_lab.events_by_user_day
WHERE status_code = 500;
~~~

These two expressions are shown for **model analysis**, not as statements to run on large datasets. In Cassandra, they may be rejected for lacking a supported access path; slapping on `ALLOW FILTERING` does not turn them into well-partitioned queries and can trigger massive scans.

Rules for the current table:

| Need | Access Path | Assessment |
|---|---|---|
| One user, one day, newest | One partition + clustering order | Suitable |
| One user, one day, hour window | One partition + clustering range | Suitable |
| One user, many days | Bounded multiple partitions | Needs coordination |
| All users in tenant, newest | No suitable lookup key | Needs a different read model |
| Search by `status_code` system-wide | Not organized by status code | Needs projection/index/analytics engine |
| Long-term stats across all events | Scans many partitions | Usually better suited to an analytics pipeline |

Thus, wide-column experimentation tests **shaped queries**, not whether arbitrary `SELECT` syntax parses.

## 11. Supplementary Model for Q4: HTTP Errors by Tenant and Time

If the product must continuously show the newest 5xx errors across all users of a tenant, consider a second read table containing only error events.

~~~sql
CREATE TABLE IF NOT EXISTS wide_column_lab.errors_by_tenant_day (
    tenant_id text,
    bucket_day date,
    occurred_at timestamp,
    user_id text,
    event_id uuid,
    resource_path text,
    status_code int,
    latency_ms int,
    PRIMARY KEY (
        (tenant_id, bucket_day),
        occurred_at,
        user_id,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    user_id ASC,
    event_id ASC
);
~~~

Read path:

~~~sql
SELECT occurred_at, user_id, resource_path, status_code, latency_ms
FROM wide_column_lab.errors_by_tenant_day
WHERE tenant_id = 't01'
  AND bucket_day = '2026-11-14'
LIMIT 30;
~~~

In this example, the application writes to `errors_by_tenant_day` only on HTTP 5xx events. It avoids asking Cassandra to filter every `status_code` across a user-organized history table.

**New trade-off:** a tenant with massive error volume creates a hot partition in the error summary table. As volume grows, hourly buckets or added shards plus result merging may be needed. Writing one event to two tables also raises questions:

- Which table serves as the canonical data source for reconciliation?
- If writing the user table succeeds while writing the projection fails, how are retries or rebuilds handled?
- If the same event arrives twice, do consumers reuse the same identifier and keys or create duplicates?
- How much lag relative to the main write stream is acceptable for the dashboard?

Writing two separate tables does not automatically provide full multi-document transactional semantics like a relational database. Cassandra batches carry specific guarantees and costs, and should not be used arbitrarily to emulate SQL transactions or speed up multi-partition writes.

## 12. Generating Reproducible Lab Data with Python

Reading three sample events will not reveal scaling issues. We need data with **many normal users and at least one hot user**. The script below loads the same events into both tables A and B, using deterministic UUIDs derived from day and sequence index so runs are repeatable and comparable.

Prerequisites: Cassandra CQL is running, both tables from Section 5 are created, and your Python environment has a compatible driver:

~~~bash
python -m pip install cassandra-driver
~~~

Save the following as `seed_events.py` in your lab directory and run it from a host able to reach port 9042. This is instructional code for the lesson; do not execute or commit this script into the repository.

~~~python
from datetime import date, datetime, time, timedelta, timezone
from uuid import NAMESPACE_URL, uuid5
import random

from cassandra.cluster import Cluster
from cassandra.concurrent import execute_concurrent_with_args

HOSTS = ["127.0.0.1"]
KEYSPACE = "wide_column_lab"

DAYS = 14
ROWS_PER_DAY = 1500
FIRST_DAY = date(2026, 11, 1)
TENANT = "t01"

rng = random.Random(20261114)

cluster = Cluster(HOSTS)
session = cluster.connect(KEYSPACE)

insert_all = session.prepare("""
    INSERT INTO events_by_user_all
      (tenant_id, user_id, occurred_at, event_id, action,
       resource_path, status_code, latency_ms)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
""")

insert_day = session.prepare("""
    INSERT INTO events_by_user_day
      (tenant_id, user_id, bucket_day, occurred_at, event_id,
       action, resource_path, status_code, latency_ms)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
""")

rows_all = []
rows_day = []

try:
    for day_offset in range(DAYS):
        day = FIRST_DAY + timedelta(days=day_offset)
        midnight = datetime.combine(day, time.min, tzinfo=timezone.utc)

        for i in range(ROWS_PER_DAY):
            # Roughly 20% of events go to one hot user.
            user = "u-hot" if rng.random() < 0.20 else (
                f"u-{rng.randrange(100):03d}"
            )

            # Timestamp stays within the exact UTC day bucket.
            seconds = int(i * 86400 / ROWS_PER_DAY)
            occurred_at = midnight + timedelta(seconds=seconds)

            # Same event always gets the same ID, even when re-seeding.
            event_id = uuid5(
                NAMESPACE_URL, f"access:{TENANT}:{day.isoformat()}:{i}"
            )
            action = "LOGIN" if i % 7 == 0 else "VIEW"
            resource_path = f"/catalog/{i % 50}"
            status_code = 500 if i % 97 == 0 else 200
            latency_ms = 8 + (i % 120)

            rows_all.append((
                TENANT, user, occurred_at, event_id, action,
                resource_path, status_code, latency_ms
            ))

            rows_day.append((
                TENANT, user, day, occurred_at, event_id, action,
                resource_path, status_code, latency_ms
            ))

    def write_batch(statement, arguments, label):
        failures = 0
        for success, result in execute_concurrent_with_args(
            session,
            statement,
            arguments,
            concurrency=32,
            raise_on_first_error=False
        ):
            if not success:
                failures += 1
                if failures <= 3:
                    print(f"{label}: write error: {result}")

        print(f"{label}: attempted={len(arguments)}, failures={failures}")
        if failures:
            raise RuntimeError(f"{label}: {failures} writes failed")

    write_batch(insert_all, rows_all, "unbucketed")
    write_batch(insert_day, rows_day, "daily-bucketed")
finally:
    cluster.shutdown()
~~~

By default the script generates `14 × 1,500 = 21,000` logical events, inserting them into **each table** for an identical dataset. That load suffices to observe query structure and partition placement, not to extrapolate high-scale capacity. To study growth, vary `ROWS_PER_DAY`, `DAYS`, and user skew, always recording the seed and parameters.

Run command:

~~~bash
python seed_events.py
~~~

### Why Include a Hot User?

If every user receives nearly equal events, both partitioning strategies look indistinguishable on a small dataset. Sending a larger share of events to `u-hot` concentrates rows and operations onto a handful of larger partitions, giving a basis to measure divergence against normal users.

In the sample script, the hot user receives roughly 20% of events while the remaining 80% spread randomly across 100 users. This ratio is just a test config; production workloads can skew very differently. For every experiment, report **per-user distribution**, not merely total row counts.

### Why Must IDs Stay Deterministic Across Seed Runs?

When re-running the script, `uuid5` with the same name produces the same `event_id`; `occurred_at` and partition keys are also fixed by `day`, `i`, and the seed. Writes therefore target the exact same logical primary key rather than inserting duplicate events with new UUIDs.

This illustrates **single-row idempotent upsert**, not automatic end-to-end exactly-once guarantees for all event pipelines. If the same ID arrives with a modified payload or different write timestamp, business rules are needed to detect and resolve conflicts.

## 13. Reading Data After Seeding

Test on Table B:

~~~sql
-- N newest events for the hot user on day 14.
SELECT occurred_at, event_id, action, resource_path
FROM wide_column_lab.events_by_user_day
WHERE tenant_id = 't01'
  AND user_id = 'u-hot'
  AND bucket_day = '2026-11-14'
LIMIT 20;

-- A specific one-hour window.
SELECT occurred_at, event_id, status_code, latency_ms
FROM wide_column_lab.events_by_user_day
WHERE tenant_id = 't01'
  AND user_id = 'u-hot'
  AND bucket_day = '2026-11-14'
  AND occurred_at >= '2026-11-14T09:00:00Z'
  AND occurred_at <  '2026-11-14T10:00:00Z'
LIMIT 100;
~~~

Test on Table A:

~~~sql
-- Fetch the 20 newest events for the user (date not required).
SELECT occurred_at, event_id, action, resource_path
FROM wide_column_lab.events_by_user_all
WHERE tenant_id = 't01'
  AND user_id = 'u-hot'
LIMIT 20;

-- Read data specifically for day 14 via a range on the clustering key.
SELECT occurred_at, event_id, action, resource_path
FROM wide_column_lab.events_by_user_all
WHERE tenant_id = 't01'
  AND user_id = 'u-hot'
  AND occurred_at >= '2026-11-14T00:00:00Z'
  AND occurred_at <  '2026-11-15T00:00:00Z'
LIMIT 20;
~~~

Visual check: both tables hold the same logical events, yet the same query traverses **different keys and partition counts**. Never run `SELECT COUNT(*)` across giant partitions for production statistics: counting can scan huge numbers of rows rather than reading instant metadata. For the lab, we already know exact seeded row counts, so rely on ingest logs and collected metrics for verification.

## 14. Measuring Latency: From One CQL Command to a Controlled Test

Seeing `SELECT` return rows in a terminal does not prove efficiency. A valid measurement records **end-to-end client latency**, offered load, actual rows returned, error rate, and environment details.

The Python snippet below sequentially measures 200 executions of "20 events for the hot user on day 14" on A and B. It is only a **sequential microbenchmark** to begin observing behavior, not a substitute for concurrent multi-connection production load.

~~~python
from datetime import date, datetime, timezone
from time import perf_counter
from math import ceil

from cassandra.cluster import Cluster

cluster = Cluster(["127.0.0.1"])
session = cluster.connect("wide_column_lab")

q_all = session.prepare("""
    SELECT occurred_at, event_id, action
    FROM events_by_user_all
    WHERE tenant_id = ?
      AND user_id = ?
      AND occurred_at >= ?
      AND occurred_at < ?
    LIMIT 20
""")

q_day = session.prepare("""
    SELECT occurred_at, event_id, action
    FROM events_by_user_day
    WHERE tenant_id = ?
      AND user_id = ?
      AND bucket_day = ?
    LIMIT 20
""")

start = datetime(2026, 11, 14, tzinfo=timezone.utc)
end = datetime(2026, 11, 15, tzinfo=timezone.utc)

def percentile(values, p):
    ordered = sorted(values)
    position = max(0, ceil(len(ordered) * p / 100) - 1)
    return ordered[position]

def measure(label, statement, parameters, iterations=200):
    # Warm-up excluded from measured timings.
    for _ in range(30):
        list(session.execute(statement, parameters))

    latencies_ms = []
    row_count = None

    for _ in range(iterations):
        t0 = perf_counter()
        rows = list(session.execute(statement, parameters))
        latencies_ms.append((perf_counter() - t0) * 1000)
        row_count = len(rows)

    print(
        f"{label}: rows={row_count}, "
        f"p50={percentile(latencies_ms, 50):.2f} ms, "
        f"p95={percentile(latencies_ms, 95):.2f} ms, "
        f"p99={percentile(latencies_ms, 99):.2f} ms"
    )

try:
    measure("all-history", q_all, ("t01", "u-hot", start, end))
    measure("day-bucket", q_day, ("t01", "u-hot", date(2026, 11, 14)))
finally:
    cluster.shutdown()
~~~

Both queries fetch nearly the same day-14 dataset when seeded events and timestamps align; however, their index/partition paths differ. Numbers may look very close because the dataset is still small and fits in memory. That is normal for a small lab environment, not a cue to "inflate numbers to look dramatic."

### Meaning of the Metrics

| Metric | Interpretation |
|---|---|
| `p50` | Roughly half of requests finish at or below this value |
| `p95` / `p99` | Latency tail; critical when queues, hot partitions, or I/O occur |
| Throughput | Operations **actually completed** per second |
| Error rate | Failure ratio, including timeouts and client/server errors |
| Rows returned | Returned row count, confirming queries are truly comparable |
| Bytes transferred | Total request/response bytes, impacting network and serialization |
| CPU, RAM, disk I/O | Reveals operational cost hidden by latency alone |
| Partition size/skew | Distribution of row counts and byte sizes between normal and hot users |

A p95 value means little from only a handful of requests. Collect many samples over sufficient duration at fixed load across multiple runs for stable comparisons. For millions of events, use a load generator supporting fixed-rate pacing, concurrency control, and latency histograms, paired with Cassandra-side telemetry.

## 15. Designing a Three-Tier Experimental Workload

Never change the schema alongside hardware, node count, consistency level, driver, and event volume all at once and blame results on bucketing. Use a controlled-variable experiment matrix.

| Workload | Input Data / Load | What to Measure | Question |
|---|---|---|---|
| W1 — Normal user | Few events/day, Q1/Q2 queries | p95, rows read, throughput | Is there any noticeable difference when partitions stay small? |
| W2 — Hot user | 20–50% of events concentrated on one user | p99, CPU/replica, timeouts, partition skew | Does the unbucketed partition grow too large or hot? |
| W3 — Long history | Queries over 1, 7, 30, 90 days | Partition count, total sub-requests, API latency | What is the fan-out cost of daily buckets? |
| W4 — Concurrent writes | Many clients writing continuously to a few users | Write p95, throughput, error rate | Does load skew create local bottlenecks? |
| W5 — Retention | Windowed TTL/expiration of old data | Tombstones, reads, compaction, disk usage | How does retention affect long-term read paths? |

Within each workload, scale data from small to large while reporting **events/partition** for normal and hot users. Running on a single node only reveals access behavior and cost on that node; it cannot reveal load distribution across multiple replicas or datacenters.

### Sample Experiment Configuration

~~~yaml
experiment: wide-column-access-history
environment:
  database: Apache Cassandra
  topology: one-node-learning
  consistency: ONE
dataset:
  tenantCount: 1
  userCountApprox: 101
  days: 14
  eventsPerDay: 1500
  hotUserEventShare: 0.20
  seed: 20261114
variants:
  A: partition-by-tenant-user
  B: partition-by-tenant-user-day
queryMix:
  latestSingleDay: 0.60
  oneHourRange: 0.25
  sevenDayHistory: 0.15
measure:
  - clientLatencyP50P95P99
  - achievedReadsAndWritesPerSecond
  - errorAndTimeoutCount
  - partitionsReadPerApiRequest
  - requestAndResponseBytes
  - partitionSizeDistribution
  - cpuMemoryDiskNetwork
~~~

This is an experiment plan document, **not a configuration directly runnable by Cassandra or a load generator**. Translate it into scripts/configs for your actual benchmarking tools.

## 16. Reading Metrics Without Confusing Partition Scale and Table Volume

A table with 10 million rows does not necessarily have large partitions if data spreads evenly across vast numbers of partitions. Conversely, a table with only 100,000 rows can still have one huge partition if every row shares one key.

Distinguish five metric layers:

1. **Total table rows / total table size:** indicates overall footprint.
2. **Partition count and per-partition row distribution:** reveals skew, oversized partitions, and hot partitions.
3. **Load per token range / node / replica:** shows how data and traffic distribute physically.
4. **Latency per query type and partitions touched per API call:** shows real user-facing cost.
5. **Compaction, tombstones, read/write latency, and I/O:** reveals side effects of updates and retention.

You can inspect cluster and table info via operational commands in the test environment:

~~~bash
docker exec cassandra-events-lab nodetool status
docker exec cassandra-events-lab nodetool tablestats wide_column_lab.events_by_user_day
docker exec cassandra-events-lab nodetool tablestats wide_column_lab.events_by_user_all
~~~

Output and metric names vary by Cassandra version. Table-level statistics **do not automatically provide a full size histogram of every partition**; spotting outlier partitions requires additional tools or targeted instrumentation. In this lab, use seed logs for the logical distribution and compare against table footprint.

Also measure **network overhead from the application side**. For 90-day history, Table B may issue many small reads and merge them; a fast individual Cassandra query does not guarantee a fast API if the application fires too many sub-requests or transfers oversized payloads.

## 17. Running a Time-Bucket Experiment: Day vs. Hour

When a hot user generates hundreds of thousands of events/day, daily buckets may still be too large. Suppose we test a new table `events_by_user_hour` keyed by:

~~~sql
PRIMARY KEY ((tenant_id, user_id, bucket_hour), occurred_at, event_id)
~~~

Here `bucket_hour` can be text like `2026-11-14T08` or a timestamp truncated to the start of the hour. Pick consistent data types, timezones, and derivation logic across writers and readers; never write local hour strings and read with UTC.

Concrete definition:

~~~sql
CREATE TABLE IF NOT EXISTS wide_column_lab.events_by_user_hour (
    tenant_id text,
    user_id text,
    bucket_hour text,
    occurred_at timestamp,
    event_id uuid,
    action text,
    resource_path text,
    status_code int,
    latency_ms int,
    PRIMARY KEY (
        (tenant_id, user_id, bucket_hour),
        occurred_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    event_id ASC
);
~~~

For a fair comparison, load **the exact same events** into the hourly table using a reproducible script where `bucket_hour` is derived from the UTC event timestamp.

| Bucket Size | User Emitting 3,600 Events/Hour | Reading 24 Hours | Assessment |
|---|---:|---|---|
| Unbucketed | Grows forever with user age | One partition, potentially huge | Minimal fan-out, hard to bound growth |
| Daily | 86,400 events/partition/day | One to two partitions depending on boundaries | Balanced for some workloads |
| Hourly | 3,600 events/partition/hour | Roughly 24–25 partitions depending on boundaries | Smaller partitions, more requests |

Where do those numbers come from? **In this table, 3,600 events/hour corresponds to 1 event/second**, and 86,400 events/day corresponds to that same steady rate. For a user at 10 events/second, row counts scale 10×; for intermittent users, counts are lower. Never pick hourly buckets without knowing row sizes, distributions, and read patterns.

Re-run W2 and W3 on hourly buckets: did the hot user's p99 drop, how much did 24-hour read latency and sub-request count rise, and did the system create too many tiny partitions?

## 18. Late-Arriving Events, Duplicates, and Business Ordering

Access history often has an **event occurrence time** (event time) distinct from **system receipt time** (ingest time). An offline device may upload yesterday's events today. If partitions are bucketed by `occurred_at`, late events must be written to **yesterday's bucket**, not today's receipt bucket.

~~~text
occurredAt  = 2026-11-13T23:59:50Z
receivedAt  = 2026-11-14T09:00:00Z
bucket_day  = 2026-11-13    (from occurredAt UTC)
~~~

That keeps Q1 and Q2 consistent with occurrence time. Yet if an API needs "events **most recently received**," an `occurred_at`-keyed model does not satisfy it directly; another read table keyed by `ingest time` may be needed.

### 18.1. Retries and Idempotency

Consumers may receive the same event twice when delivery succeeds but acknowledgment is lost. If each attempt generates a new `event_id`, both records get stored. If the same event always carries identical `tenant/user/day/occurred_at/event_id`, retries target the same logical row. Still, an event arriving with an altered payload needs explicit rules: overwrite, reject, or version?

An event-system invariant might be:

> A source event with a stable identifier must be counted only once in reports, regardless of consumer retries.

Protecting that invariant across multiple projection tables or aggregators requires dedicated event-identification, upsert/conditional-write, replay, reconciliation, and partial-failure handling mechanisms. A single table's primary key does not solve that entire problem.

### 18.2. Clustering Order Is Not System-Wide Total Ordering

Inside one partition, Cassandra orders rows by the clustering key. This **does not** yield global ordering across all partitions, nor synchronize clocks across multiple devices. If two systems have clock skew, timestamp order can differ from real physical order.

When strict business ordering is needed, define a source sequence, causal ID, version, or suitable merge rule. Never infer workflow correctness merely because a query specifies `ORDER BY occurred_at DESC`.

## 19. Retention, TTL, and Tombstones in Event Data

Access history normally requires a retention policy, such as 30 or 90 days. Cassandra supports data TTL, yet expiration does not mean bytes immediately disappear from every physical file. TTLs and deletes generate **tombstones** under storage/replication mechanics, and heavy tombstone counts can impact queries, compaction, and maintenance.

Example adding a 30-day TTL measured from write time as an illustrative operation:

~~~sql
INSERT INTO wide_column_lab.events_by_user_day
(tenant_id, user_id, bucket_day, occurred_at, event_id,
 action, resource_path, status_code, latency_ms)
VALUES
('t01', 'u-ttl-demo', '2026-11-14', '2026-11-14T09:00:00Z',
 550e8400-e29b-41d4-a716-446655440020,
 'VIEW', '/home', 200, 24)
USING TTL 2592000;
~~~

This sets a TTL of 30 × 24 × 60 × 60 seconds from write time, not "auto-delete when `occurred_at` is older than 30 days." With late-arriving events, those two rules diverge. If policy demands "retain exactly 30 days from event time," the application must compute or manage expiry to match that rule.

Questions to include in experiments:

- With long TTLs and delayed data, how is the expiration deadline computed?
- When a bucket consists mostly of tombstones, are paginated reads still fast?
- After deleting many rows in a partition, how do compaction and disk usage evolve over time?
- Do maintenance windows for repair, backup, and restore align with retention?
- Must canonical raw data be retained longer than display projections?

Never delete millions of rows on a production cluster just to "clean up old data" without measuring impact first. Bucketing and TTL choices must be treated as **data-lifecycle decisions**, not purely query optimizations.

## 20. Consistency and Replication When Reading History

Sharing a partition key helps locate data, yet does not guarantee reads always observe the latest value from every replica. Cassandra is a distributed database with tunable read/write consistency levels; behavior depends on topology, replication factor, consistency level, and node health.

In a single-node lab, consistency level `ONE` is a basic illustration. In multi-replica deployments, specify:

- After the API acknowledges a write, which subsequent reads must see the new event?
- How much lag or temporary omission is acceptable on history pages?
- When a replica fails, must the system favor availability or require multi-replica acknowledgments?
- For how long can replays or projections expose out-of-sync data?
- How are replication lag, repairs, and missing data monitored and recovered?

You cannot infer transactional ordering or strong consistency solely from `CLUSTERING ORDER BY`, `LIMIT`, or sharing a partition. Separately specify **consistency levels** per read/write path along with failure modes.

Real failover tests belong on a multi-node cluster recording exact RF, consistency level, which node failed, when requests timed out, and post-recovery data state. Never extrapolate single-node lab outcomes into conclusions for multi-datacenter topologies.

## 21. Interpreting Hypothetical Results and Making Design Decisions

Suppose an experiment ran on both models A and B with the same large dataset, configuration, and workload. The table below **only illustrates how to report findings**, not actual measured numbers:

| Hypothetical Metric | A: Unbucketed | B: Daily Bucket | Interpretation |
|---|---:|---:|---|
| Q1 p95 — read 20 events of one day | 12 ms | 10 ms | Both meet the hypothetical target |
| Q2 p99 — 1-hour window for hot user | 45 ms | 27 ms | B has an edge under these test conditions |
| Q3 p95 — 30-day history via API | 35 ms | 110 ms | B incurs extra fan-out/merging |
| Partitions read for Q3 | 1 | Up to 30–31 | B reads more groups |
| Max rows/partition | 3,000,000 | 100,000 | B bounds group size by day |
| Write p95 | 18 ms | 17 ms | Negligible gap, repeat measurements |
| Error rate | 0% | 0% | Does not prove zero errors at all loads |

An appropriate conclusion backed by real measurements would be: **for the stated workload and environment**, A saves fan-out on long historical queries; B caps partition size and can perform better on single-day queries, while requiring multi-bucket merge logic. Which model to pick depends on which business requirement carries higher priority.

Never conclude "daily buckets are always faster" or "one partition is always optimal" from an illustrative table. In a real system, data skew, disks, caches, compaction, node counts, and concurrent users can shift results.

### Short Report Template for Each Run

~~~text
Experiment name:
Timestamp and configuration:
Cassandra / driver version:
Topology, RF, consistency level:
Seed and event/user distribution:
Days, total events, hot user ratio:
Schema and buckets:
Query mix:
Offered load / achieved throughput:
p50 / p95 / p99 / timeouts / error rate:
Partitions per request:
Partition sizes and distribution:
CPU / RAM / disk / network:
Conclusions within tested data scope:
Risks and next verification steps:
~~~

A usable conclusion lets someone else **reproduce** and **challenge** it. Without recording measurement context, a gap between 10 ms and 12 ms is insufficient for architectural decisions.

## 22. Monitoring and Troubleshooting in Production

After lab validation, define signals indicating the system is drifting outside tested bounds:

| Situation | Signal | Investigation Action |
|---|---|---|
| Hot user generates excessive events | Rising write p99, high load on one replica/node | Check key distribution, fan-out, bucketing, and hot partitions |
| Multi-day history API slows down | Many sub-requests, high API p95 while individual queries stay fast | Bound time windows, reduce fan-out, adjust buckets/cursor design |
| Rapid data growth | Growing max partition size, disk usage, and compaction | Re-evaluate events/partition, bucket duration, retention |
| Events missing in a projection | Count mismatch between base table and read table | Check retries, idempotency, backlog, replay/reconciliation |
| New query rejected or very slow | Missing partition key, broad filtering/scans | Redesign access pattern, add a matching read table |
| Queries slow down after TTL | Tombstones and read latency climb | Audit expiry policy, compaction, query shape |
| Reading fresh writes behaves unexpectedly | Event does not appear immediately on one read path | Check consistency, replicas, projection lag, and event IDs |

A runbook for "fetching 20 newest events jumped from p95 30 ms to 500 ms" might proceed as:

1. Scope the incident: one tenant, one user, one day, or system-wide? Inspect actual query keys.
2. Correlate **client p95**, error rate, timeouts, and returned rows against Cassandra metrics.
3. Check per-user request distribution, rows/partition, loaded nodes/replicas, and potential hot keys.
4. Inspect bucket sizes, write rates, CPU, disk I/O, compaction, tombstones, network, and backlog.
5. Apply controlled load shedding or tighten read-window limits; if schema changes are needed, roll out a new read-table version with a migration plan.
6. Verify post-mitigation state: latency, error rate, data completeness, and sub-request counts.
7. Document root cause conditions and update lab tests so the next design avoids repeating it.

If access history contains sensitive data, enforce tenant/user authorization at the API layer, scrub unnecessary details from logs, bound retention, and protect backups. Having `tenant_id` in the partition key is a **data-routing trait**, not an authentication or authorization mechanism by itself.

## 23. Advanced Practice Exercises

Use Tables A and B and the lesson's seed script. You do not need a multi-node cluster if the goal is solely learning keys and queries; for topics requiring replication or failover, explicitly note the limitations of a single-node environment.

### Exercise 1 — Querying Along the Right Key Path

Write CQL to:

1. Fetch the 10 newest events for `u-hot` on November 14.
2. Fetch events from 09:00 to before 10:00 for `u-hot`.
3. Fetch events spanning the boundary between November 13 and 14.
4. Explain why `WHERE status_code = 500` is not served directly by `events_by_user_day`.
5. Propose a table/projection serving "the 30 newest HTTP errors for a tenant."

After each item, identify the partition key and clustering range used, or explain why the query must traverse multiple partitions.

### Exercise 2 — Designing Buckets from Numbers

Suppose there are three user tiers:

| Tier | Active Event Rate (events/sec) | Common Read Window |
|---|---:|---|
| Casual | 0.01 | 7 days |
| Active | 1 | 1 day |
| Ultra-hot | 25 | 1 hour |

Assuming 300 logical bytes per event, estimate events and bytes per partition under daily and hourly buckets for each tier. Compare fan-out for a 7-day query. State why a single bucket setting may not fit all tiers, and the risks of adding a shard dimension to the partition key.

### Exercise 3 — Controlled Benchmark

Load identical data into A and B, increasing `ROWS_PER_DAY` and hot-user share across runs. Record:

- p50/p95/p99 of Q1 and Q2 sequentially, then concurrently.
- Actual throughput and error/timeout rates.
- Partitions the API must read for Q3 across 1, 7, and 30 days.
- Table footprint and relevant operational metrics.
- Observations as `u-hot` row counts multiply.

Keep the environment constant during comparisons; document any single change applied in each round.

### Exercise 4 — Late-Arriving and Duplicate Data

Simulate an event with `occurredAt = 2026-11-13T23:55:00Z` received on November 14. State which `bucket_day` it must enter, and how a "recently received events" API differs from a "recently occurred events" API.

Send the same event twice; keep the event ID and timestamp identical on retry, and analyze the result. Then generate a new ID on retry and explain why two rows can appear even though it is one business event.

### Exercise 5 — Choosing Models for New Requirements

Product adds three requirements:

- Find all accesses to `/checkout` within one hour across all users.
- View the 50 newest events for a user across any time window.
- Compute total 5xx errors per minute per tenant.

Decide which requirement can use Table B, which requires querying multiple buckets, and which needs a separate projection or aggregation pipeline. State the impact on writes, consistency, and projection rebuildability after failures.

## 24. Self-Check Questions

1. Why is a row identified by its **full primary key** rather than just `user_id`?
2. What is the difference between `PRIMARY KEY ((tenant_id, user_id), occurred_at)` and `PRIMARY KEY (tenant_id, user_id, occurred_at)`?
3. Why does `CLUSTERING ORDER BY (occurred_at DESC)` help read the newest events within **one partition**, yet does not sort globally across all tenants?
4. If single-day queries are very fast yet a 90-day API is slow, what else must be measured besides single-`SELECT` latency?
5. Why should late-arriving events be bucketed by `occurred_at` when the business requires history by occurrence time?
6. What conditions are required so retrying the same event does not create a second logical row?
7. If one tenant generates most system errors, what risk does `errors_by_tenant_day` face?
8. How does a write-time TTL differ from a policy to "delete 30 days after event time"?
9. In a multi-replica cluster, why is a good partition key insufficient by itself to ensure reads see just-completed writes?
10. What can a single-node benchmark with 21,000 events prove, and what is still missing before deciding a production architecture?

## 25. Takeaways After the Lab

The essence of the wide-column model is turning **key- and time-based access patterns** into predictable data layouts. The `partition key` defines grouping and routing scope; `clustering columns` establish row order within each group; time buckets cap growth for a group while increasing partitions read on long multi-day queries.

When practicing, always follow the same chain of reasoning: **write queries → pick keys → seed representative data → verify results by order and time → measure load/latency → inspect partition distribution → account for operations and late data**. A good result is not merely CQL that runs—it is explaining why the design satisfies Q1–Q3, why Q4 needs a different data path, and what evidence proves read/write costs remain acceptable at scale.
