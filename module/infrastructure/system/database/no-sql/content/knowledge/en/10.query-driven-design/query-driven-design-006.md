# Designing In-Group Ordering and Range Queries

## 1. The problem: knowing the group and fetching an ordered slice

In many NoSQL systems, the most important question is not "which attributes should be stored?", but **which group of records will the application read, in what order, and over what range?**

A monitoring system may ingest millions of device events. Common requirements:

1. Fetch the **20 newest events** for device `D17` of customer `T01`.
2. Fetch events for `D17` from **08:00 to before 09:00** on Nov 14, 2026.
3. Continue fetching the **next page** without duplicating events from the previous page.
4. Fetch events for `D17` across **three days** or list all events for tenant `T01`.

The first two requirements can be very fast when data is grouped and ordered by an appropriate key. However, the fourth requirement may have to touch **multiple groups/partitions**, even though the records are closely related in business meaning.

We will use **group key** for the components identifying a group of records commonly read together, and **order key** for the components defining ordering within the group. These are conceptual design terms, **not universal syntax** across all databases.

~~~text
Group = (tenantId=T01, deviceId=D17, day=2026-11-14)

Records in group ordered by eventTime DESC:

08:59:35  EV009  WARN
08:47:12  EV008  OK
08:30:00  EV007  OK
08:00:04  EV006  WARN
07:59:58  EV005  OK
~~~

If the application asks for "events from 08:00 to before 09:00", an **ordered slice** consisting of EV006–EV009 can be identified. If it only asks for "all WARN events of T01", there is not necessarily a contiguous slice under this key structure.

## 2. Distinguishing group, order, and query range

| Concept | Question | Example |
| --- | --- | --- |
| **Group key** | Which records should sit close together on an access path? | `tenantId + deviceId + day` |
| **Partition key** | To which logical storage area does a distributed system route a data group? | `(T01, D17, 2026-11-14)` in Cassandra |
| **Order key** | What defines record ordering within a group? | `eventTime, eventId` |
| **Range predicate** | From where to where should the slice be read? | `eventTime ≥ 08:00` and `< 09:00` |
| **Sort direction** | Read ascending or descending? | Newest first: `DESC` |
| **Tie-breaker** | When sort values tie, what guarantees deterministic ordering? | `eventId` |
| **Cursor** | After which record does the next read resume? | Last `(eventTime, eventId)` of page |

The benefit of organizing data by group and order is reducing the number of records scanned. Yet it introduces a constraint: **queries are only efficient when search conditions align with the chosen group and order structure**.

### 2.1. In-group sorting is not global sorting

Suppose we have:

~~~text
Group D17:
  08:59, 08:47, 08:30

Group D18:
  08:58, 08:55, 08:20
~~~

Each group is sorted descending by time. However, the system **does not automatically maintain** a tenant-wide list such as:

~~~text
08:59 D17
08:58 D18
08:55 D18
08:47 D17
08:30 D17
08:20 D18
~~~

To fetch "the 20 newest events across the entire tenant", you need a separate access path, or must read multiple groups and **merge** by time. The cost will differ from a single-group query.

### 2.2. Record identifier differs from filter condition

An event may be globally identified by `eventId`; yet APIs typically read by `tenantId`, `deviceId`, and time. Storing solely by `eventId` is great for looking up one event, but insufficient for device history.

NoSQL design commonly needs **multiple access paths** for the same data:

~~~text
eventId                      -> direct lookup of one event
(tenantId, deviceId, day)    -> single-device daily history
(tenantId, status, day)      -> tenant-wide events by status
~~~

Additional access paths may be secondary indexes, query-oriented tables, or separately updated projections. Each option adds write, synchronization, and operational cost.

## 3. Why does key-component order determine queryability?

Suppose an index has lexicographical order over the tuple:

~~~text
(tenantId, deviceId, eventTime, eventId)
~~~

We can visualize the sorted data as:

~~~text
T01 | D17 | 08:00 | E1
T01 | D17 | 08:10 | E2
T01 | D17 | 08:20 | E3
T01 | D18 | 08:05 | E4
T01 | D18 | 08:30 | E5
T02 | D17 | 08:00 | E6
~~~

When **T01 and D17** are known, the relevant rows lie in one contiguous segment. Adding the range **eventTime from 08:00 to before 08:15** leaves only E1 and E2 to read.

Conversely, `tenantId = T01, eventTime from 08:00 to before 08:15` without knowing `deviceId` does not identify a single small segment because data is split by device before time.

### 3.1. Leftmost prefix rule in ordered structures

For order **(A, B, C)**, the leftmost prefixes are:

~~~text
(A)
(A, B)
(A, B, C)
~~~

A common pattern is:

~~~text
Equality conditions: A = x, B = y
Range condition:     C >= lower, C < upper
~~~

Once `A` and `B` are fixed, the range of `C` can be accessed contiguously in stored order. This is why many guides suggest **equality first, range second** when designing compound indexes.

However, understand the scope of this rule:

- For an **ordered compound index** in MongoDB, field order in the index matters greatly.
- For **Cassandra**, partition keys follow specific rules; clustering columns govern row ordering **within a partition**.
- For **DynamoDB**, `Query` requires **the exact partition key value**, then filters on the sort key.
- For a **hashed key–value store**, keys sharing a string prefix do not mean the store indexes them for prefix scans.

You cannot take a rule for B-tree/compound indexes and apply it verbatim to every hashed partition key.

### 3.2. What effect do fields after a range condition have?

Consider the index:

~~~text
(tenantId, deviceId, eventTime, status)
~~~

Query:

~~~text
tenantId = T01
deviceId = D17
eventTime from 08:00 to before 09:00
status = WARN
~~~

The system can locate the right time slice for `T01/D17`, yet records with `status = WARN` **are unlikely to form a small contiguous slice** because `status` comes after the varying time component.

Depending on the engine, `status` may be checked within the index, filtered after reading, or handled via other optimizations. Still, this is not equivalent to an index ordered **(tenantId, deviceId, status, eventTime)**.

If users primarily ask for **"WARN events within one hour"**, putting status before time can be better. If they primarily ask for **"all events within one hour regardless of status"**, placing time before status is usually more natural.

## 4. Designing ascending and descending order

### 4.1. ASC and DESC reflect the primary read operation

Two APIs may require opposite directions:

~~~text
Latest history:          eventTime DESC
Process event sequence:  eventTime ASC
~~~

An ordered index usually supports traversal in one or both directions depending on the engine. For example, **DynamoDB Query** has `ScanIndexForward` to read sort keys ascending/descending; Cassandra has clustering order and corresponding `ORDER BY` rules; MongoDB can use indexes to serve specific sort patterns.

Do not assume "choosing DESC physically writes new data to the front of disk" or "reversing scan direction is free". Physical behavior and reverse-scan cost must be verified per engine.

### 4.2. Sort keys must produce deterministic order

If two events share a timestamp:

~~~text
08:30:00.000  EV100
08:30:00.000  EV101
~~~

Using `eventTime` alone may cause key collisions in some models, or unstable result ordering across pages. Add a unique **tie-breaker**:

~~~text
Sort tuple = (eventTime DESC, eventId DESC)
~~~

Sorting by timestamp then ID establishes a total order *within the group* if IDs are genuinely unique and both fields have consistent comparators.

### 4.3. Event timestamp or ingestion timestamp?

Two timestamps have different meanings:

- **eventTime**: when the event actually occurred at the source.
- **ingestedAt**: when the system received/stored the event.

If a device loses connectivity and sends buffered data later, an event with `eventTime = 08:00` may arrive at 12:00. Sorting by `eventTime` inserts it into past history, whereas sorting by `ingestedAt` reflects arrival order.

Choose based on the business question:

| Need | Preferred timestamp |
| --- | --- |
| Temperature chart by actual timeline | `eventTime` |
| Monitor records newly arriving in the system | `ingestedAt` |
| Detect late-arriving events | Both `eventTime` and `ingestedAt` needed |
| Replay data in recorded ingestion order | `ingestedAt` or log sequence |

If both query modes run frequently, two read paths or two indexes may be needed.

## 5. Choosing range-query boundaries

A robust way to express a time range is:

\[
[t_{start}, t_{end})
\]

Meaning **inclusive** of the start timestamp and **exclusive** of the end timestamp:

~~~text
eventTime >= 2026-11-14T08:00:00Z
eventTime <  2026-11-14T09:00:00Z
~~~

Benefits of half-open intervals:

- Adjacent windows `[08:00, 09:00)` and `[09:00, 10:00)` do not overlap at boundaries.
- No need to guess the "last instant" of a second/minute/day across millisecond, microsecond, or nanosecond precision.
- Easy to roll up by hour, day, or month at the application tier.

Some APIs only offer an **inclusive BETWEEN**, or allow only a single range condition on the sort key. In such cases, convert boundaries to match the key type and DBMS semantics; **do not assume every product accepts `>= from AND < to` inside one key condition**.

### 5.1. Standardize time formats and timezones

Never construct keys with arbitrary local strings:

~~~text
14/11/2026 08:00
2026-11-14 08:00+07
2026-11-14T01:00:00Z
~~~

These three representations may or may not denote the same instant depending on timezone. When lexicographical comparison is needed, use a uniform format such as fixed-width ISO 8601 UTC:

~~~text
2026-11-14T01:00:00.000Z
2026-11-14T02:00:00.000Z
~~~

When all strings share the same UTC format and precision, lexicographical order matches chronological order. Mixing timezones, fractional-second widths, or date formats breaks this. Whenever the engine provides native **timestamp/date** types, prefer them over custom string formatting.

### 5.2. "One day" queries must define the business timezone

"Nov 14, 2026" in UTC differs from "Nov 14, 2026" in Vietnam.

If the application stores UTC timestamps while users pick dates in `Asia/Ho_Chi_Minh`, the API layer must translate properly:

~~~text
Local day 2026-11-14:
  [2026-11-14 00:00+07, 2026-11-15 00:00+07)

Corresponding UTC interval:
  [2026-11-13T17:00:00Z, 2026-11-14T17:00:00Z)
~~~

For timezones with daylight saving transitions, never blindly add a fixed 24 hours to a UTC timestamp and call it the next local day. Compute **the start of the next day in the business timezone**, then convert to UTC.

## 6. Designing by group and time: device telemetry

Consider an event dataset:

~~~json
{
  "tenantId": "T01",
  "deviceId": "D17",
  "eventId": "EV009",
  "eventTime": "2026-11-14T08:59:35.000Z",
  "ingestedAt": "2026-11-14T09:00:02.000Z",
  "status": "WARN",
  "temperature": 39.2
}
~~~

Queries can be tabulated:

| Query | Equality conditions | Range / sort | Priority |
| --- | --- | --- | --- |
| Q1: 20 newest events of D17 | `tenantId`, `deviceId` | `eventTime DESC` | Very high |
| Q2: D17 history in one hour | `tenantId`, `deviceId`, day/bucket | `eventTime` range | Very high |
| Q3: D17 history in one week | `tenantId`, `deviceId` | Multiple day buckets | Medium |
| Q4: all WARN events of T01 today | `tenantId`, `status`, day | `eventTime DESC` | Medium |
| Q5: lookup one event by ID | `eventId` | No sort needed | Low |

A single group `(tenantId, deviceId)` holding all history can grow without bound. Adding a **time bucket** to the group bounds record counts:

~~~text
group = (tenantId, deviceId, eventDayUTC)
order = (eventTime DESC, eventId)
~~~

Consequences:

1. Q2 finds data quickly when the day group is known.
2. Q1 may need to check today and previous days if today has few events.
3. Q3 must read multiple groups and merge results.
4. Q4 needs another query path because data is grouped by device first.

This is an **intentional trade-off**: bounding per-group size and load in exchange for fan-out cost on long-range queries.

## 7. Cassandra: partition key and clustering order

Cassandra explicitly expresses the "group, then sort within group" model. Example:

~~~sql
CREATE TABLE events_by_device_day (
    tenant_id text,
    device_id text,
    event_day date,
    event_time timestamp,
    event_id uuid,
    status text,
    temperature double,
    PRIMARY KEY (
        (tenant_id, device_id, event_day),
        event_time,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    event_time DESC,
    event_id ASC
);
~~~

In the key:

- **(tenant_id, device_id, event_day)** is the **composite partition key**. All three fields together identify one logical partition.
- **event_time** is the first clustering column, used for time ordering.
- **event_id** distinguishes events occurring at the same timestamp.
- **status** and **temperature** are data columns; they do not automatically create a status query path.

### 7.1. Range query inside one partition

~~~sql
SELECT event_time, event_id, status, temperature
FROM events_by_device_day
WHERE tenant_id = 'T01'
  AND device_id = 'D17'
  AND event_day = '2026-11-14'
  AND event_time >= '2026-11-14T08:00:00Z'
  AND event_time <  '2026-11-14T09:00:00Z'
LIMIT 100;
~~~

The query specifies the full partition key and places a range on the first clustering column, matching the table design. `LIMIT` keeps the API from trying to return every event at once.

Requesting the declared ordering:

~~~sql
SELECT event_time, event_id, status
FROM events_by_device_day
WHERE tenant_id = 'T01'
  AND device_id = 'D17'
  AND event_day = '2026-11-14'
ORDER BY event_time DESC, event_id ASC
LIMIT 20;
~~~

In Cassandra, `ORDER BY` on clustering columns has specific rules and requires an appropriate partition key. It cannot be used like an arbitrary relational SQL `ORDER BY` across all partitions.

### 7.2. Why can't part of the partition key be omitted?

This query **is not a designed read path for the table above**:

~~~sql
-- Not an efficient query under the chosen primary key.
SELECT * FROM events_by_device_day
WHERE tenant_id = 'T01'
  AND event_day = '2026-11-14';
~~~

It omits `device_id`, part of the composite partition key. Cassandra needs sufficient key information to locate partitions; you cannot treat a hashed composite partition key like a compound B-tree index that allows skipping a middle field.

If "all tenant events for a day" is needed frequently, consider another table such as `events_by_tenant_day` with appropriate bucketing or an analytics pipeline. Do not add `ALLOW FILTERING` just to make the query run without evaluating broad-read cost.

### 7.3. Querying across multiple partitions

An API wants three consecutive days for `D17`:

~~~text
group (T01, D17, 2026-11-12)
group (T01, D17, 2026-11-13)
group (T01, D17, 2026-11-14)
~~~

The application can read the three partitions and merge by time. If daily ranges do not overlap and newest-first is desired, it can read days from newest to oldest and continue when exhausted; if there is overlap/different timezones or multiple buckets for the same window, merge by actual sort key.

Never assume "partitions with adjacent dates sit next to each other on disk." Cassandra distributes partitions by hash token; consecutive dates do not physically sit adjacent by default.

### 7.4. Partition size and heat

One device producing 2 events/second:

~~~text
2 × 60 × 60 × 24 = 172,800 events/day
~~~

With many columns per event, a daily partition can still grow large. If a gateway emits thousands of events per second, a daily partition can become a hotspot. You can use hourly partitions or add a bucket:

~~~text
(tenantId, deviceId, day, hour)
~~~

In return, querying a whole day touches multiple partitions. Measure against **the largest device and peak load**, not averages. There is no universal safe partition-size threshold across all workloads, versions, and hardware.

### 7.5. Clustering does not replace transactions

Rows in the same partition are convenient to read in a range, yet "sitting in the same group" does not give multi-row updates full RDBMS transaction semantics. If the business requires multiple records to stay mutually consistent, check the write atomicity, batch, lightweight transaction, and recovery guarantees of the specific Cassandra version.

## 8. DynamoDB: equal partition key, conditions on sort key

DynamoDB supports a **partition key + sort key** primary key. Example table serving events by device and day:

~~~text
PK = "TENANT#T01#DEVICE#D17#DAY#2026-11-14"
SK = "EVENT#2026-11-14T08:59:35.000Z#EV009"

Attributes:
  status = WARN
  temperature = 39.2
~~~

Items sharing a `PK` form a **partition-key item collection**; `SK` defines logical ordering among items with the same `PK`. For string sort keys, DynamoDB compares UTF-8 byte order; therefore timestamps must be encoded uniformly.

### 8.1. Querying a range with BETWEEN

Illustrative DynamoDB-style Query request:

~~~json
{
  "TableName": "DeviceEvents",
  "KeyConditionExpression": "PK = :pk AND SK BETWEEN :from AND :to",
  "ExpressionAttributeValues": {
    ":pk": {
      "S": "TENANT#T01#DEVICE#D17#DAY#2026-11-14"
    },
    ":from": {
      "S": "EVENT#2026-11-14T08:00:00.000Z"
    },
    ":to": {
      "S": "EVENT#2026-11-14T08:59:59.999Z#~"
    }
  },
  "ScanIndexForward": false,
  "Limit": 20
}
~~~

Key points:

- **PK = :pk** is required to `Query` a table by its primary partition key.
- **SK BETWEEN ... AND ...** applies one sort-key range condition with **both bounds inclusive**.
- **ScanIndexForward = false** returns matching items in descending `SK` order.
- **Limit** caps items evaluated in one Query pass; with a post-read filter, returned items can be fewer than limit.
- Pagination uses the continuation key returned by the service, not arbitrary offsets.

The upper bound `#~` merely illustrates covering ID suffixes under an assumed key rule. **Do not use this character as a universal "maximum value"**: UTF-8 ordering, valid ID characters, and timestamp precision must be defined accurately. Real systems often choose numeric time keys, month/hour prefixes, or verified canonical bounds.

If only events within a month are needed and `SK` has a regular prefix, another option is:

~~~json
{
  "KeyConditionExpression": "PK = :pk AND begins_with(SK, :prefix)",
  "ExpressionAttributeValues": {
    ":pk": {
      "S": "TENANT#T01#DEVICE#D17#MONTH#2026-11"
    },
    ":prefix": {
      "S": "EVENT#2026-11-14T08:"
    }
  }
}
~~~

In this example, `begins_with` applies **to `SK`**, given a known `PK`. If the table originally used `DAY#2026-11-14` in `PK`, you must pass the exact day `PK`—do not arbitrarily swap in a month `PK` unless storage actually uses monthly buckets.

### 8.2. Cannot Query by partition-key prefix

Suppose:

~~~text
PK = TENANT#T01#DEVICE#D17#DAY#2026-11-14
PK = TENANT#T01#DEVICE#D17#DAY#2026-11-15
~~~

Even though both PKs share a prefix, table `Query` **does not** allow asking "PK starts with `TENANT#T01#DEVICE#D17`" to scan across all days. Queries require a full `PK` value. To read two days, the application must know the specific PKs to query and merge results, or maintain another index/projection.

### 8.3. FilterExpression does not change the access path

If `Query` reads all events in an hour and then applies `FilterExpression` for `status = WARN`, filtering occurs **after items have already been read per key conditions**. Thus it does not save the full read cost that a status GSI or projection could save.

If status queries are very common, an access path could be:

~~~text
GSI-PK = TENANT#T01#STATUS#WARN#DAY#2026-11-14
GSI-SK = EVENT#2026-11-14T08:59:35.000Z#EV009
~~~

In return, GSIs incur storage and update costs; DynamoDB GSIs provide eventually consistent reads, not strongly consistent reads. For critical data, define update expectations and re-verification mechanisms when needed.

### 8.4. An important pagination detail

DynamoDB may cap the payload returned by a single Query by page byte size, even when a large `Limit` is set. Results may include `LastEvaluatedKey`. The application layer must pass that value as `ExclusiveStartKey` on the next identical query.

Never infer "a page returned 20 items so all data has been read" or "a page returned 0 items after filtering so there are no more pages." Only conclude data is exhausted when the API returns no continuation key per service contract.

## 9. MongoDB: compound indexes combining equality, sort, and range

MongoDB can create a **compound index**:

~~~javascript
db.events.createIndex({
  tenantId: 1,
  deviceId: 1,
  eventTime: -1,
  _id: -1
});
~~~

Field order and index directions provide a suitable read path for:

~~~javascript
db.events
  .find({
    tenantId: "T01",
    deviceId: "D17",
    eventTime: {
      $gte: ISODate("2026-11-14T08:00:00Z"),
      $lt: ISODate("2026-11-14T09:00:00Z")
    }
  })
  .sort({ eventTime: -1, _id: -1 })
  .limit(20);
~~~

The first two fields have equality filters, followed by a time range and sorting by **eventTime DESC**. The **_id** field acts as a tie-breaker so events sharing a timestamp still have deterministic order.

### 9.1. One index does not optimize every sort order

With the index above:

| Requirement | Preliminary assessment |
| --- | --- |
| History by tenant + device, newest first | Suitable |
| History by tenant + device within one hour | Suitable |
| All events by tenant, newest first, device unknown | Not directly optimal because `deviceId` in the middle is omitted |
| Events by status, newest first | Needs evaluation of another index or read strategy |
| Single event by `_id` | Served by default `_id` index, not the history index |

In MongoDB, **ESR (Equality, Sort, Range)** is a helpful guideline when ordering compound index fields, not a rigid formula for every query. When a query combines sorts and ranges on different fields, weigh selectivity, range width, and how the index supports sorting. Verify with `explain()` on representative data to inspect index scans, keys/documents examined, and any remaining sort stage.

### 9.2. Keyset pagination with two sort keys

Suppose the first page ends at:

~~~text
eventTime = 2026-11-14T08:30:00Z
_id       = 6736f123456789abcdef0010   (hypothetical ObjectId)
~~~

With order **eventTime DESC, _id DESC**, the next page needs records lexicographically smaller than the page's final tuple:

~~~javascript
const cursorTime = ISODate("2026-11-14T08:30:00Z");
const cursorId = ObjectId("6736f123456789abcdef0010");

db.events.find({
  tenantId: "T01",
  deviceId: "D17",
  $or: [
    { eventTime: { $lt: cursorTime } },
    { eventTime: cursorTime, _id: { $lt: cursorId } }
  ]
})
.sort({ eventTime: -1, _id: -1 })
.limit(20);
~~~

This is **seek/keyset pagination**: fetching records *after* the previous page's final tuple rather than skipping thousands of results with `skip()`. On concurrently mutated datasets, understand that cursors anchor ordering boundaries but **do not automatically create a consistent snapshot across an entire pagination session**.

Queries using `$or` must be checked via execution plans; efficiency depends on the index and optimizer. If records use a different ID type, tie-breaker comparison must match the actual type rather than blindly copying `ObjectId`.

## 10. Redis sorted sets: ordering by score within a group

Redis is a key–value store yet offers the **sorted set (ZSET)** data type: unique **members** each holding a numeric **score**, kept ordered by score. One design assigns one key per device:

~~~text
Key: events:T01:D17

Member  Score (timestamp)
EV006   1000
EV007   2000
EV008   3000
EV009   4000
~~~

Simple scores here illustrate chronological order; production systems can use epoch milliseconds if value range and precision fit.

Illustrative commands:

~~~redis
ZADD events:T01:D17 1000 EV006
ZADD events:T01:D17 2000 EV007
ZADD events:T01:D17 3000 EV008
ZADD events:T01:D17 4000 EV009

ZRANGE events:T01:D17 1500 3500 BYSCORE
~~~

This returns members with scores from **1500 to 3500**, namely EV007 and EV008 per the inserted data. Fetching newest first using modern Redis syntax:

~~~redis
ZRANGE events:T01:D17 +inf -inf BYSCORE REV LIMIT 0 20
~~~

This differs from DynamoDB `Query` or Cassandra clustering:

- Redis key `events:T01:D17` identifies one sorted set.
- **Score** controls ordering within the set.
- Members must be **unique**; re-adding the same member updates its score instead of creating a new entry.
- When multiple members share a score, Redis uses lexicographical order of members per sorted-set semantics.
- Scores are floating-point numbers; check precision. Typical epoch milliseconds fit exactly as integers under the 53-bit limit; epoch nanoseconds around $10^{18}$ cannot be represented with exact integer precision in IEEE-754 double.

Event details might live in separate keys:

~~~text
events:T01:D17                    -> ZSET(score=eventTime, member=eventId)
event:EV009                       -> HASH/JSON holding status, temperature, payload
~~~

Now two structures must stay coordinated: the time index and the event payload. Updating the ZSET without writing the value or vice versa can leave search results pointing to missing data. Design atomic writes/transactions or discrepancy repair per Redis capabilities.

**Do not confuse ZSETs with prefix key scanning.** `SCAN MATCH events:T01:*` iterates key names and does not return a tenant-wide time-ordered history. That query requires maintaining another sorted set/index or fanning out across keys.

## 11. Ordered key–value stores: key encoding and prefix scans

Some ordered key–value stores support **byte-ordered range scans**. Applications can then encode keys as:

~~~text
T01|D17|2026-11-14T08:00:04.000Z|EV006
T01|D17|2026-11-14T08:30:00.000Z|EV007
T01|D17|2026-11-14T08:47:12.000Z|EV008
T01|D17|2026-11-14T08:59:35.000Z|EV009
T01|D18|2026-11-14T08:50:00.000Z|EV010
~~~

With order-preserving encoding and unambiguous delimiters, the read interval can be:

~~~text
start = "T01|D17|2026-11-14T08:00:00.000Z|"
end   = "T01|D17|2026-11-14T09:00:00.000Z|"

read [start, end)
~~~

Reading a contiguous byte range works **only if the engine physically stores/accesses keys in byte order and supports range scans**. Concatenating string prefixes in a hash map or hash-partitioned key–value store does not grant that capability.

### 11.1. Encoding must be collision-free

Concatenating two values without rules:

~~~text
(tenant="AB", device="C") -> "ABC"
(tenant="A", device="BC") -> "ABC"
~~~

Two distinct pairs collide on the same key. Even using `|` can collide if a component itself contains `|`. Escape delimiters, length-prefix fields, or use a tuple encoding that decodes uniquely.

### 11.2. Numeric order differs from string order

If numbers are stored as plain strings:

~~~text
"1", "10", "100", "2"
~~~

Lexicographical order does not match numeric order. For non-negative integers within a bounded range, zero-padding works:

~~~text
"000001", "000002", "000010", "000100"
~~~

Negative numbers, floats, binary keys, and timestamps need proper order-preserving encodings. Never just "prepend a few zeros" without defining the value domain.

### 11.3. Prefix successor is not appending an arbitrary character

If a range API needs an exclusive upper bound for all keys starting with `T01|D17|`, use the **prefix successor** in the engine's byte order. Appending `~`, `z`, or a guessed "max" byte can miss keys containing Unicode or higher byte values. Use the SDK's prefix-range helper or a proven byte-encoding rule.

## 12. Designing groups with time buckets

Bucketing splits a continuous stream into finite groups:

~~~text
No bucket:
  group = (tenantId, deviceId)

Monthly bucket:
  group = (tenantId, deviceId, YYYY-MM)

Daily bucket:
  group = (tenantId, deviceId, YYYY-MM-DD)

Hourly bucket:
  group = (tenantId, deviceId, YYYY-MM-DD-HH)
~~~

### 12.1. Small buckets vs. large buckets

| Design | Benefit | Cost |
| --- | --- | --- |
| By device, no bucket | One group for entire history | Can grow unboundedly, get hot |
| Monthly | Fewer groups for long queries | Huge groups for high-rate devices |
| Daily | Clearer size cap | Multi-day queries fan out |
| Hourly | Fewer records per group | Single-day queries touch many groups |
| Day + shard/hash bucket | Spreads writes for very hot sources | Reads must fetch many shards and merge |

Choose buckets from **actual write rate, record size, retention, typical query window width, and target latency**. There is no universal default "daily" bucket right for every system.

### 12.2. Example group size estimation

Suppose a device emits 5 events/second:

\[
5 \times 60 \times 60 \times 24 = 432{,}000\ \text{events/day}
\]

If each event including metadata and storage overhead averages 500 bytes, rough logical data is:

\[
432{,}000 \times 500 = 216{,}000{,}000\ \text{bytes/day}
\]

This is only an **illustrative estimate**, excluding compression, indexes, tombstones, replication, write amplification, logs, or engine overhead. At this volume, daily partitions warrant careful evaluation; an hourly bucket averages roughly 18,000 events.

The key is inspecting **the largest device** during peak traffic. An oversized group does not only consume disk—it impacts compaction, repair, pagination, and recovery time depending on the product.

### 12.3. Hot groups and large groups are two different problems

- **Large group:** accumulates massive record counts, even if rarely queried today.
- **Hot group:** endures excessive read/write rate at a moment in time, even if small in total size.

Adding daily buckets caps historical size, yet **does not solve** a source writing 100,000 events/second into today's group. You may need sharding, source splitting, key distribution, or infrastructure adjustments. Every solution adds read complexity.

## 13. Range scans in one group vs. queries across groups

### 13.1. Single group

Query:

~~~text
Get events of T01/D17
where eventDay = 2026-11-14
and 08:00 <= eventTime < 09:00
order by eventTime desc
limit 20
~~~

With the right key, this is a bounded **in-group range scan**. The engine locates the group, seeks the start of the slice, and reads sequentially.

### 13.2. Multiple groups

Querying "the 20 newest events of T01 across all 10 devices" needs data from:

~~~text
T01/D01  T01/D02  ...  T01/D10
~~~

One approach is **k-way merge**:

1. Read the head of each descending-ordered stream.
2. Push the top record of each stream into a priority queue ordered by `(eventTime, eventId)`.
3. Pop the globally newest record, then advance the stream that produced it.
4. Stop once 20 records are collected or all streams are exhausted.

~~~mermaid
flowchart TD
    A["Group D01: sorted DESC"] --> M["Merge by (time, ID)"]
    B["Group D02: sorted DESC"] --> M
    C["Group D03: sorted DESC"] --> M
    M --> O["Top 20 newest for tenant"]
~~~

This merges **already-ordered streams**; it does not eliminate the cost of reading too many groups. If a tenant has millions of devices, direct fan-out is unacceptable.

When tenant-wide queries are a primary read path, design a **dedicated projection** grouped by tenant, day, and bucket, or an appropriate analytics pipeline. One index optimized for per-device history does not have to satisfy every other query shape.

### 13.3. Do not sort everything in the application tier

Inefficient approach:

~~~text
Fetch 1,000,000 events for the day
    -> load all into API
    -> sort in RAM
    -> take top 20 events
~~~

Better approach when workload permits:

~~~text
Design proper group + order key
    -> query narrow slice with limit
    -> merge only required streams
    -> return 20 results
~~~

Query-driven data design reduces reads and data transfer, though it can increase indexes/projections. The optimal decision must weigh write and sync costs too.

## 14. Range pagination and cursors

### 14.1. Why is deep OFFSET a problem?

A query like:

~~~text
sort eventTime DESC
skip 100000
take 20
~~~

may need to walk through huge numbers of records before reaching the target page. Not all NoSQL stores even support `OFFSET`; even when supported, deep-page cost rises steeply.

**Cursor/keyset pagination** uses the key of the previous page's final record:

~~~text
Order = eventTime DESC, eventId DESC

Page 1:
  (09:10, E9)
  (09:05, E7)
  (09:00, E5)   <- cursor

Page 2:
  fetch only tuples < (09:00, E5)
~~~

With both components descending, the logical seek condition is:

~~~text
eventTime < lastTime
OR
(eventTime = lastTime AND eventId < lastEventId)
~~~

This comparison is a **logical model**; CQL/DynamoDB/Redis APIs express it differently. Do not blindly copy an `OR` predicate into every engine.

### 14.2. What should a cursor contain?

A cursor for device history might need:

~~~json
{
  "tenantId": "T01",
  "deviceId": "D17",
  "bucket": "2026-11-14",
  "lastEventTime": "2026-11-14T08:30:00.000Z",
  "lastEventId": "EV007",
  "sort": "eventTime_desc_eventId_desc",
  "version": 1
}
~~~

This illustrates **logical contents**, not necessarily raw JSON sent to the client. In real applications, encode and sign cursors to prevent tampering with query controls. Bind cursors to the user's filters/tenant/permissions and give them an appropriate lifetime.

When using native engine pagination such as DynamoDB `LastEvaluatedKey` or Cassandra driver paging state, pass back the engine's exact continuation token and original query parameters. Those tokens are not portable across arbitrary queries or index versions.

### 14.3. Crossing buckets when data runs out

Suppose an API wants the 20 newest events on day 14, yet only 5 exist. The application can:

1. Take the 5 events from day 14.
2. Continue into day 13 until 20 are collected.
3. Repeat into day 12 if needed.
4. Return a cursor recording the active bucket and next position.

If late data arrives for day 14 after the client already moved to day 13, it will not appear in earlier pages. Clarify **pagination semantics under changing data**: do you need a fixed snapshot, near-real-time reading, or tolerance for shifting results?

### 14.4. Inserts/deletes during pagination

Sort-key cursors prevent page-shift bugs caused by offsets, yet do not automatically solve every concurrent mutation:

- A record newer than the cursor arriving after page 1 will not appear in subsequent pages.
- A late-arriving older record may show up on a later page even though it was just written.
- A record deleted before reading the next page disappears from results.
- If a sort key field is updated (e.g., `eventTime` changes), a record can jump across cursor boundaries.

When consistent snapshot reads are required, use the system's snapshot/point-in-time feature or anchor a query cutoff, and define how late arrivals are handled.

## 15. Sorting and range queries with additional fields

Real queries often combine multiple predicates:

~~~text
tenant = T01
device = D17
time ∈ [08:00, 09:00)
status = WARN
temperature >= 38
sort time DESC
~~~

Not every predicate needs to be in the primary key. We can classify them:

| Role | Example fields | Handling to consider |
| --- | --- | --- |
| Group identification | `tenantId`, `deviceId`, `day` | Partition/group key |
| Slice and order | `eventTime`, `eventId` | Sort/clustering/index keys |
| Additional filtering | `status`, `temperature` | Post-retrieval filter, dedicated index, or projection |
| Display | `message`, `payload` | Data fields read with the record |

If the time window is already narrow with at most a few dozen events, filtering `status` and `temperature` after reading is completely reasonable. If the window holds millions of events while only 0.1% are `WARN`, a status-oriented access path may be essential.

**There is no rule that every WHERE condition must be a key.** Balance selectivity, index cost, update overhead, and query frequency.

### 15.1. When to build a secondary index or projection?

Answer:

- What percentage of read traffic does that query represent?
- On the current path, how many records are read on average and at p99 to return 20 results?
- Does the source data mutate frequently?
- Can the projection tolerate a few seconds of lag?
- Do multiple projections need transactional updates?
- How much do storage, reindexing, and recovery costs increase?

Example:

~~~text
Base:
  (tenant, device, day) -> eventTime DESC

Read model:
  (tenant, status, day, bucket) -> eventTime DESC
~~~

If every event is written to both places, define the source of truth, retries, idempotency, and detection of missing projections.

## 16. Key and query design under skewed data

In distributed systems, a partition/group can grow huge or hot due to a few popular keys.

Example:

~~~text
Tenant T01:
  Device D17: 5 events/s
  Device D18: 8 events/s
  Device GATEWAY: 50,000 events/s
~~~

When grouped by device and day, `GATEWAY` produces an order-of-magnitude different load from the rest. Simulate realistic distributions instead of testing only uniform data.

### 16.1. Time buckets and load shards serve different goals

- **Time buckets** bound historical volume within a window.
- **Hash shards/buckets** spread a single ultra-hot key across multiple groups.

A design might be:

~~~text
group = (tenantId, deviceId, day, shardNumber)
order = (eventTime DESC, eventId)
~~~

With `shardNumber = hash(eventId) mod N`, writes spread across `N` groups. Reading device history must query all `N` groups and merge by time. Changing `N` later changes how old data is located; versioning or migration rules are required.

### 16.2. Time-induced key hotspots

If every record derives its date by timezone and all write streams put today's date alone in the partition key:

~~~text
partitionKey = "2026-11-14"
~~~

the entire day's writes concentrate onto one hot partition. Adding source/device components or shard suffixes spreads load, at the cost of complicating full-day queries.

The design goal is finding **the balance between groups read and load per group**, not merely minimizing one of the two.

## 17. Commonly overlooked correctness risks

### 17.1. Timestamp collisions and overwrites

If timestamp alone serves as the sort key and the system requires `(partition, sort)` uniqueness, two events at the same instant can overwrite the same item/row. Include a unique `eventId` in the key or a properly generated sequence.

### 17.2. Late-arriving data

An event created at 08:00 arriving at 12:00 gets inserted back into the 08:00 region. If an application scans "new data with `eventTime` greater than latest watermark" every minute, it skips late events. Use watermarks, wait windows, `ingestedAt` scans, or domain-appropriate event-time processing.

### 17.3. Mutating key values

In many systems, changing a partition key or sort key actually requires **deleting the old record and inserting a new one**, not an in-place attribute edit. If time or group membership can change, design updates and orphan prevention explicitly.

### 17.4. TTL and expired data

When event data uses TTL, indexes may still process deletion markers/tombstones for some time depending on the engine. Querying across expired ranges can carry different costs than querying live data. Time buckets and compaction/retention policies must align with real workloads.

### 17.5. Synchronizing multiple projections

When writing one event to:

~~~text
events_by_device_day
errors_by_tenant_day
events_by_id
~~~

a network hiccup can leave projections out of sync. Use stable IDs, idempotent retry handling, lag monitoring, and reconciliation. Sharing `eventId` across tables does not automatically turn multi-table updates into a cross-system transaction.

### 17.6. Pagination and access control

A cursor must never let a user alter `tenantId` to read another tenant's group. The API must authorize the requested data/group and bind the cursor to the query context. Never treat a cursor as an authorization mechanism.

## 18. Repeatable query-driven design workflow

### Step 1: Write hot queries precisely

Do not just write "find events"—specify:

~~~text
Input:
  tenantId, deviceId, fromInclusive, toExclusive, pageSize

Output:
  events in [fromInclusive, toExclusive)
  order by eventTime DESC, eventId DESC
  pageSize max 20

Latency target:
  measure p95/p99 against largest expected dataset
~~~

State **time precision, timezone, freshness, and authorization** requirements explicitly.

### Step 2: Identify natural groups and their sizes

Which conditions are always known upfront? If tenant and device are always present, they are candidates for the group key. Pick time buckets from retention and actual scale, not guesswork.

### Step 3: Choose order key and tie-breaker

Pick `(eventTime, eventId)` or another read-aligned order. If using encoded strings, ensure timestamps, numbers, and IDs encode stably while preserving order.

### Step 4: Express ranges and check real APIs

Define:

~~~text
Start inclusive
End exclusive
Ascending/descending
Limit
Cursor
~~~

Then map to product capabilities: Cassandra clustering ranges, DynamoDB sort-key conditions, MongoDB compound indexes, Redis ZSET score ranges, or ordered KV range scans.

### Step 5: Analyze off-hot-path queries

If a query spans many groups, are fan-out and merge acceptable? If not, design a separate read path and budget its write/sync cost.

### Step 6: Measure worst-case realistic scenarios

Test:

- Largest group and hottest group.
- Queries over one hour, one day, and multiple months.
- Actual percentage of records matching post-range filters.
- Multi-group merge time.
- Page 1 vs. deep pages.
- Late-arriving documents/events, colliding timestamps, updates/deletes.
- p95/p99 latency, keys/items read, I/O, and operational cost.

### Step 7: Design lifecycle and evolvability

Define how to resize buckets, add indexes, backfill legacy data, version cursors, and monitor projections. Changing key order requires planning data migration and query cutover, not just changing key-generation code.

## 19. Typical design mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Choosing only a unique `eventId` key | Cannot read a device's history quickly | Add read path by tenant/device/time |
| Grouping all tenant events into one partition | Hot/oversized partition | Split by source, time, or bucket |
| Putting `status` after `eventTime` when filtering `status` frequently | Must filter many records inside time range | Consider indexing `status` before time |
| Using timestamp alone as sort key | Colliding timestamps cause overwrites/instability | Append unique ID |
| Treating `BETWEEN` as `[start, end)` | Duplicate records at window boundaries | Adjust bounds to match API semantics |
| Keying by local date yet querying in UTC | Wrong group near day boundaries | Standardize and document timezone |
| Assuming DynamoDB `Query` supports `PK` prefixes | Invalid query / wrong read path | Query each full `PK` or add a read path |
| Using `ALLOW FILTERING` instead of Cassandra keys | Broad reads, unpredictable latency | Remodel by query |
| Using huge `skip` values in MongoDB | Deep pagination becomes expensive | Seek/cursor by sort keys |
| Using Redis `SCAN` for range queries | Scans many keys with no business ordering | Use ZSETs or appropriate group indexes |
| Forgetting late arrivals and mutations during pagination | Missing/duplicate records or incomplete views | Define cursors, watermarks, snapshots |
| Relying on secondary indexes while forgetting sync lag | Stale or incomplete results | Monitor lag, retries, reconciliation |

## 20. Practice exercises

### Exercise 1: Choose key order

An order-management app's most frequent query is:

> Get the 20 newest orders of customer `C08` in tenant `T01`.

Choose among:

~~~text
A. (orderId, tenantId, customerId, createdAt)
B. (tenantId, customerId, createdAt DESC, orderId)
C. (tenantId, createdAt DESC, customerId, orderId)
~~~

**Hint:** For an ordered compound index, **B** usually fits best because it fixes tenant and customer first, then scans time descending; `orderId` breaks timestamp ties deterministically. **A** favors lookups by `orderId`, while **C** fits tenant-wide history better.

### Exercise 2: Spot boundary bugs

Two batches fetch:

~~~text
Batch 1: eventTime BETWEEN 08:00 AND 09:00
Batch 2: eventTime BETWEEN 09:00 AND 10:00
~~~

**Question:** If `BETWEEN` is inclusive on both ends, how many times does an event at exactly 09:00 appear?

**Hint:** It appears in both batches. Use half-open intervals `[08:00, 09:00)` and `[09:00, 10:00)` if the engine/API supports them directly, or adjust bounds properly for the data type.

### Exercise 3: Identify Cassandra partitions

Given:

~~~sql
PRIMARY KEY ((tenant_id, device_id, day), event_time, event_id)
~~~

Four rows:

~~~text
(T01, D17, 2026-11-14, 08:00, E1)
(T01, D17, 2026-11-14, 08:01, E2)
(T01, D17, 2026-11-15, 08:00, E3)
(T01, D18, 2026-11-14, 08:00, E4)
~~~

**Hint:** There are three logical partitions. `E1` and `E2` share one partition; `E3` and `E4` belong to two separate partitions. `event_time` and `event_id` order/distinguish rows within a partition.

### Exercise 4: DynamoDB and sort-key prefixes

Table has:

~~~text
PK = TENANT#T01#DEVICE#D17#DAY#2026-11-14
SK = EVENT#<UTC timestamp>#<eventId>
~~~

**Question:** Can you `Query` all days with `begins_with(PK, "TENANT#T01#DEVICE#D17")`? Can you query hour 08 events via sort-key prefix?

**Hint:** You cannot use a `PK` prefix in a table primary-key `Query`. `Query` requires a complete `PK` value. Given a known `PK`, `begins_with(SK, "EVENT#2026-11-14T08:")` works if `SK` uses a uniform timestamp format.

### Exercise 5: Cursors with timestamp ties

A page shows:

~~~text
09:00 E9
08:30 E8
08:30 E7
08:30 E6
~~~

Sorted by `time DESC, id DESC`. The first page has three rows, ending at **(08:30, E7)**.

**Question:** Where must the next page start to fetch `E6` without repeating `E7`?

**Hint:** Fetch only tuples **smaller than (08:30, E7)** in the defined order—meaning time earlier than `08:30`, or equal time with ID smaller than `E7`. A timestamp-only cursor cannot distinguish `E7` from `E6`.

### Exercise 6: Multi-group fan-out

A system has 1,000 devices in tenant `T01`, each storing events newest-first. An API must return the **50 newest events across the entire tenant**.

**Question:** Why is reading 50 events from each device and sorting not always good? Suggest a solution if this query runs very frequently.

**Hint:** Reading `50 × 1,000 = 50,000` events just to take 50 wastes I/O and network. Bounded merging works, yet 1,000-way fan-out stays expensive. If this is a hot read path, build a time-ordered projection keyed by tenant/day/bucket with a clear sync mechanism.

### Exercise 7: Choosing buckets

Typical devices emit 100 events/day, yet one gateway emits 500,000 events/day. Most queries inspect **the last 60 minutes**.

**Hint:** Consider hourly groups for the gateway or adaptive bucketing per source; measure size/heat and how many groups APIs must read. Do not force every device onto identical buckets if the model and operations support sensible tiering.

### Exercise 8: Late-arriving events

Event `E1` occurs at 08:00 yet arrives at 12:00. A monitoring job reads events with `eventTime > 11:59` every minute.

**Question:** Will `E1` be processed?

**Hint:** No, if the job only advances a monotonically increasing `eventTime` watermark at 11:59. Use the ingestion stream, `ingestedAt`, lateness grace windows, replays, or a dedicated late-event path depending on business needs.

## 21. Conclusion

In query-driven NoSQL design, **in-group ordering** enables fast ordered reads over records sharing an access key. **Range queries** narrow the data read, typically by fixing group/partition components and scanning a sort/clustering slice.

Real-world effectiveness depends on **key order, tie-breaker uniqueness, range bounds, timezones, group size and heat, fan-out count, and pagination design**. Cassandra, DynamoDB, MongoDB, Redis sorted sets, and ordered key–value stores operate under distinct mechanisms; one syntax or prefix rule cannot be applied uniformly to all.

Start from concrete queries and load numbers, pick matching group and order keys, and explicitly decide which secondary queries need extra indexes or projections. A solid structure delivers accurate results at time boundaries, across colliding timestamps, late data, and multi-page reads while keeping read/write costs operationally sustainable.
