# `list`, `set`, `map`, and Choosing the Right Structure in Spring Data Cassandra

In **Apache Cassandra**, a column can hold a collection of values rather than a single scalar value. CQL provides three common collection types: `list<T>`, `set<T>`, and `map<K, V>`. **Spring Data Cassandra** maps them to Java's `List<T>`, `Set<T>`, and `Map<K, V>`, allowing applications to use entity mapping, repositories, or `CassandraTemplate` just as with other columns.

This lesson belongs to the **Data Types** chapter of the **SPRING_DATA_CASSANDRA** module. The focus goes beyond writing valid CQL syntax: you must know **when a collection is the right structure**, how to update individual elements, the difference between `frozen` and `non-frozen`, size limits, consistency, and when to switch to a query-driven table with partition keys, clustering keys, and paging.

After this lesson, you will be able to select a collection type from concrete business requirements, map it to Java, update it safely, and recognize cases where a collection would hinder queryability or distributed scalability.

## 1. The Three Collection Types and Their Business Semantics

| CQL Type | Java | Characteristics | Suitable Examples |
|---|---|---|---|
| `list<text>` | `List<String>` | Positionally ordered; **allows duplicate** elements | A few onboarding steps displayed in sequence |
| `set<text>` | `Set<String>` | Each value appears at most once; **does not preserve insertion order** | Profile tags, small feature permissions |
| `map<text, boolean>` | `Map<String, Boolean>` | Every key is unique; maps key → value | A few notification channel toggles |

Declaration syntax:

~~~sql
list<text>
set<text>
map<text, boolean>
~~~

Literal syntax:

~~~sql
-- list: square brackets, ordered and duplicates allowed.
['WELCOME', 'VERIFY_EMAIL', 'WELCOME']

-- set: curly braces, values are deduplicated.
{'new', 'vip'}

-- map: curly braces, each key maps to a value.
{'email': true, 'sms': false}
~~~

Ask these three questions before choosing:

1. **Do you need positional order or duplicate elements?** If yes and the set is small, `list` may make sense.
2. **Do you only need to know whether a value is present?** `set` is usually better than `list`.
3. **Do you need to look up a value by a unique key name?** `map` can make sense when the set of keys is small and known.

These examples assume **small, bounded datasets**. Never use a collection to store thousands or millions of events just to "stuff all data for a user into one row."

## 2. Running Example: Customer Preferences

Suppose an application exposes an API:

~~~text
GET /customers/{customerId}/preferences

Returns:
  - A few onboarding steps already shown, in order.
  - Tags attached to the profile.
  - Notification channel on/off settings by channel name.
~~~

Each customer has **one** row keyed by `customer_id`. Because the number of steps, tags, and notification channels is bounded by business rules (e.g., a few dozen values), keeping collections in the same row can be appropriate:

~~~sql
CREATE TABLE customer_preferences_by_id (
    customer_id uuid PRIMARY KEY,
    onboarding_steps list<text>,
    tags set<text>,
    notification_settings map<text, boolean>,
    updated_at timestamp
);
~~~

`customer_id` is the **partition key** as well as the entire primary key. The three collection columns are simply attributes of that row; **they do not help Cassandra route queries by tag or notification channel**.

Inserting a sample row:

~~~sql
INSERT INTO customer_preferences_by_id (
    customer_id,
    onboarding_steps,
    tags,
    notification_settings,
    updated_at
) VALUES (
    8f6e37fa-7af2-47e2-b4be-542e83a83848,
    ['WELCOME', 'VERIFY_EMAIL'],
    {'new', 'beta'},
    {'email': true, 'sms': false},
    '2026-11-25T09:00:00+00:00'
);
~~~

Reading along the proper access path:

~~~sql
SELECT customer_id, onboarding_steps, tags,
       notification_settings, updated_at
FROM customer_preferences_by_id
WHERE customer_id = 8f6e37fa-7af2-47e2-b4be-542e83a83848;
~~~

Cassandra locates the partition via `customer_id` and returns the requested columns. Collection data is decoded into the corresponding Java structures; **multi-row result paging does not paginate elements inside a collection**.

## 3. Mapping Collections from CQL to a Java Entity

Spring Data Cassandra recognizes standard Java collection types. For the table above:

~~~java
package example.preferences;

import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("customer_preferences_by_id")
public class CustomerPreferences {

    @PrimaryKey("customer_id")
    private UUID customerId;

    @Column("onboarding_steps")
    private List<String> onboardingSteps;

    @Column("tags")
    private Set<String> tags;

    @Column("notification_settings")
    private Map<String, Boolean> notificationSettings;

    @Column("updated_at")
    private Instant updatedAt;

    public CustomerPreferences() {}

    public CustomerPreferences(
            UUID customerId,
            List<String> onboardingSteps,
            Set<String> tags,
            Map<String, Boolean> notificationSettings,
            Instant updatedAt) {
        this.customerId = customerId;
        this.onboardingSteps = onboardingSteps;
        this.tags = tags;
        this.notificationSettings = notificationSettings;
        this.updatedAt = updatedAt;
    }

    public UUID getCustomerId() { return customerId; }
    public void setCustomerId(UUID value) { this.customerId = value; }

    public List<String> getOnboardingSteps() { return onboardingSteps; }
    public void setOnboardingSteps(List<String> value) {
        this.onboardingSteps = value;
    }

    public Set<String> getTags() { return tags; }
    public void setTags(Set<String> value) { this.tags = value; }

    public Map<String, Boolean> getNotificationSettings() {
        return notificationSettings;
    }
    public void setNotificationSettings(Map<String, Boolean> value) {
        this.notificationSettings = value;
    }

    public Instant getUpdatedAt() { return updatedAt; }
    public void setUpdatedAt(Instant value) { this.updatedAt = value; }
}
~~~

| Java | CQL | Things to Verify |
|---|---|---|
| `List<String>` | `list<text>` | Element order and allowance of duplicates |
| `Set<String>` | `set<text>` | Uniqueness; iteration order is not insertion order |
| `Map<String, Boolean>` | `map<text, boolean>` | Types of both key and value |
| `UUID` | `uuid` | Used in the partition key |
| `Instant` | `timestamp` | Point on the timeline, independent of display time zone |

Spring Data Cassandra normally infers CQL types from Java types, so **`@CassandraType` is not mandatory** on these three simple fields. When using custom converters, enums, UDTs, or non-default CQL types, you may need `@CassandraType` and must verify the mapping against the actual schema.

Example explicitly specifying a collection type:

~~~java
import org.springframework.data.cassandra.core.mapping.CassandraType;

@CassandraType(
        type = CassandraType.Name.SET,
        typeArguments = CassandraType.Name.TEXT)
private Set<String> tags;
~~~

This is an **alternative declaration** for the entity's `tags` field, not a second field with the same name. When a table already exists, changing a Java annotation **does not automatically migrate the column type** in Cassandra.

## 4. Writing and Reading with Repositories and `CassandraTemplate`

The repository declares key type `UUID` because the table has a single partition key:

~~~java
package example.preferences;

import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface CustomerPreferencesRepository
        extends CassandraRepository<CustomerPreferences, UUID> {
}
~~~

A service can create initial data:

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

// Inside a service with CustomerPreferencesRepository injected:
CustomerPreferences profile = new CustomerPreferences(
        customerId,
        List.of("WELCOME", "VERIFY_EMAIL"),
        Set.of("new", "beta"),
        Map.of("email", true, "sms", false),
        Instant.now()
);

repository.save(profile);
~~~

`customerId` is a UUID whose access rights have been verified in business logic. `List.of`, `Set.of`, and `Map.of` express small initial datasets concisely and create immutable collections in Java. If you later mutate a collection in memory, create a mutable copy or supply a new collection rather than calling `add()` on `List.of(...)`.

Reading one row:

~~~java
Optional<CustomerPreferences> preferences = repository.findById(customerId);
~~~

Via `CassandraTemplate` or `CassandraOperations`:

~~~java
// Inside a service with CassandraOperations injected:
CustomerPreferences preferences =
        operations.selectOneById(customerId, CustomerPreferences.class);
// If no row exists, the result may be null.
~~~

`repository.save(profile)` saves the entity via the mapper; **do not use it as the default way to add a single element to a set or map** when concurrent writers can update the same row. Depending on update mechanics and entity state, saving the entire collection value can overwrite existing entries; mutating individual elements with targeted CQL expresses intent more cleanly.

## 5. Updating `list`: Ordered, but Requires Care

`list` preserves positional order and allows duplicates. CQL supports full replacement, appending, prepending, updating/deleting by index, and removing by value.

~~~sql
-- Replace the entire list with a new value.
UPDATE customer_preferences_by_id
SET onboarding_steps = ['WELCOME', 'VERIFY_EMAIL']
WHERE customer_id = 8f6e37fa-7af2-47e2-b4be-542e83a83848;

-- Append a step to the end of the list.
UPDATE customer_preferences_by_id
SET onboarding_steps = onboarding_steps + ['CHOOSE_PLAN']
WHERE customer_id = 8f6e37fa-7af2-47e2-b4be-542e83a83848;

-- Prepend a step to the beginning of the list.
UPDATE customer_preferences_by_id
SET onboarding_steps = ['START'] + onboarding_steps
WHERE customer_id = 8f6e37fa-7af2-47e2-b4be-542e83a83848;

-- Replace the element at index 0 (0-based indexing).
UPDATE customer_preferences_by_id
SET onboarding_steps[0] = 'INTRO'
WHERE customer_id = 8f6e37fa-7af2-47e2-b4be-542e83a83848;
~~~

These operations differ in cost and semantics:

| Operation | Key Risk |
|---|---|
| Replace entire `list` | Can erase or overwrite changes from concurrent writers |
| Append/prepend | **Not idempotent**: retrying on timeout can insert duplicates |
| Update or delete by index | Some operations require **read-before-write** inside Cassandra |
| Remove all elements by value | May require reading first and generates additional tombstones |

Appending to a `list` **is unsuitable for business logs requiring exactly-once writes** if requests can be retried automatically. For event data, use **one row per event** with a primary key containing a stable event ID.

Example of what to avoid:

~~~text
User sends event E1
  -> application appends E1 to list
  -> Cassandra write succeeds
  -> network times out before client receives response
  -> application retries appending E1
  -> list may contain E1 twice
~~~

Even if the business intentionally permits duplicate items, retry and idempotency must still be designed carefully. Merely switching `List` to `Flux` or making asynchronous calls does not change the underlying behavior of the CQL operation.

## 6. Updating `set`: Adding, Removing, and Uniqueness

`set` models a collection of distinct values, well suited for tags, capability lists, or selections within a bounded domain. CQL:

~~~sql
-- Overwrite the entire set.
UPDATE customer_preferences_by_id
SET tags = {'new', 'beta'}
WHERE customer_id = 8f6e37fa-7af2-47e2-b4be-542e83a83848;

-- Add an element: adding 'vip' again does not create a duplicate.
UPDATE customer_preferences_by_id
SET tags = tags + {'vip'}
WHERE customer_id = 8f6e37fa-7af2-47e2-b4be-542e83a83848;

-- Remove an element.
UPDATE customer_preferences_by_id
SET tags = tags - {'beta'}
WHERE customer_id = 8f6e37fa-7af2-47e2-b4be-542e83a83848;
~~~

In CQL, `set` elements are ordered by the element type's comparator, so **never use a set to represent the user's insertion order**. In Java, `HashSet` and typical `Set` implementations likewise do not preserve insertion order; if display order matters, define an explicit sorting rule.

`tags = tags + {'vip'}` with the same value is generally safer to retry than list append because it does not create duplicate entries. However, **element-level idempotency does not replace business concurrency control**: interleaved additions and removals from multiple writers can still yield unexpected final states depending on mutation timestamps.

## 7. Updating `map`: Individual Keys and Associated Values

`map` stores **key → value** pairs; each key holds at most one value at read time. For example, `notification_settings` tracks three known channels: `email`, `sms`, and `push`.

~~~sql
-- Replace the entire map.
UPDATE customer_preferences_by_id
SET notification_settings = {'email': true, 'sms': false}
WHERE customer_id = 8f6e37fa-7af2-47e2-b4be-542e83a83848;

-- Update a single key's value.
UPDATE customer_preferences_by_id
SET notification_settings['sms'] = true
WHERE customer_id = 8f6e37fa-7af2-47e2-b4be-542e83a83848;

-- Merge multiple key/value entries.
UPDATE customer_preferences_by_id
SET notification_settings =
    notification_settings + {'email': false, 'push': true}
WHERE customer_id = 8f6e37fa-7af2-47e2-b4be-542e83a83848;

-- Delete one key from the map.
DELETE notification_settings['push']
FROM customer_preferences_by_id
WHERE customer_id = 8f6e37fa-7af2-47e2-b4be-542e83a83848;
~~~

A `map` is not a relational child table. When a map key must be **queried independently across many customers** (e.g., "find all customers with `sms = true`"), this structure **does not create a global index on keys/values**. Evaluate the query pattern, index types supported by your Cassandra version, or a separate access table.

In CQL, maps are stored and read sorted by key, without a business-meaningful insertion order like `list`. Normalize keys (`sms`, `SMS`, `Sms`) before writing so you do not inadvertently create distinct entries.

### 7.1. Element-Level Operations from the Java Driver

When you need to update a single entry without rewriting the whole entity, use `CqlSession` with a prepared statement:

~~~java
import java.util.UUID;
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

public class NotificationSettingsWriter {
    private final PreparedStatement statement;
    private final CqlSession session;

    public NotificationSettingsWriter(CqlSession session) {
        this.session = session;
        this.statement = session.prepare(
                "UPDATE customer_preferences_by_id " +
                "SET notification_settings[?] = ? " +
                "WHERE customer_id = ?");
    }

    public void updateChannel(UUID customerId, String channel, boolean enabled) {
        session.execute(statement.bind(channel, enabled, customerId));
    }
}
~~~

This snippet illustrates updating a `map` by key; `CqlSession` should be injected from a lifecycle-managed bean. `channel` values should be validated against allowed channels, `customerId` should undergo authorization checks, and timeouts/consistency should match your environment.

**Spring Data Cassandra repositories and `CassandraTemplate` remain suitable** for CRUD, entity mapping, and key-based queries. When specialized CQL collection updates are needed, parameterized statements are a clean choice rather than concatenating user input into CQL strings.

## 8. How Do `non-frozen` and `frozen` Differ?

By default, collections are stored as **non-frozen** (multi-cell), allowing individual elements to be updated via CQL collection operations. The `frozen` keyword makes Cassandra treat the entire collection value as **a single serialized value** for writes and reads.

~~~sql
CREATE TABLE customer_preferences_snapshot (
    customer_id uuid PRIMARY KEY,
    tags_snapshot frozen<set<text>>,
    settings_snapshot frozen<map<text, boolean>>
);
~~~

| Criterion | Non-frozen | Frozen |
|---|---|---|
| Update behavior | Replace entire collection or update individual elements | **Must replace the entire value** |
| TTL/timestamp | Can apply per added/updated element | Applies to the collection value as a single unit |
| Intended use | Small sets needing per-element add/remove/update | Small, rarely changing snapshots replaced wholesale |
| In primary keys | Regular collections cannot be used directly as keys | Certain `frozen` collections can participate in keys per CQL rules |
| Design limits | Unsuitable for unbounded datasets | Also **unsuitable** for unbounded datasets |

Operating on a frozen map:

~~~sql
-- Valid: replace the entire frozen map value.
UPDATE customer_preferences_snapshot
SET settings_snapshot = {'email': true, 'sms': true}
WHERE customer_id = 8f6e37fa-7af2-47e2-b4be-542e83a83848;

-- Single-element update syntax for non-frozen maps is not allowed:
-- SET settings_snapshot['sms'] = true
~~~

In Spring Data Cassandra, `@Frozen` annotates a collection column declared as frozen:

~~~java
import java.util.Map;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.Frozen;

@Column("settings_snapshot")
@Frozen
private Map<String, Boolean> settingsSnapshot;
~~~

This field belongs to the entity mapped to **`customer_preferences_snapshot`**, not the earlier `customer_preferences_by_id` entity. When a table already exists, adding `@Frozen` in Java **does not alter the CQL schema**; ensure the Java mapping matches the physical schema.

**Do not pick `frozen` simply because it sounds faster.** If requests frequently modify a single key, a non-frozen map is far more convenient. If you always store a snapshot and replace the entire value, `frozen` can fit well. Either way, keep element counts bounded.

## 9. Why Collections Do Not Replace Event Tables

Compare two designs for the requirement: "Fetch the 50 latest events for a device on a given day, then paginate to the next page."

**Error-prone approach:** storing every event in a `list` on the device row:

~~~sql
CREATE TABLE device_event_lists (
    device_id uuid PRIMARY KEY,
    events list<text>
);
~~~

Data can grow continuously every day. Reading `events` must load an ever-expanding collection; **Cassandra does not paginate elements inside a collection like ordinary rows**. Continuously appending to a list also introduces retry duplication, tombstone, and concurrency issues.

**Better approach:** one row per event, partitioned by device and day, clustered by time:

~~~sql
CREATE TABLE events_by_device_day (
    device_id uuid,
    day_bucket date,
    event_time timestamp,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY ((device_id, day_bucket), event_time, event_id)
) WITH CLUSTERING ORDER BY (event_time DESC, event_id ASC);
~~~

Query:

~~~sql
SELECT event_time, event_id, event_type, payload
FROM events_by_device_day
WHERE device_id = 8f6e37fa-7af2-47e2-b4be-542e83a83848
  AND day_bucket = '2026-11-25'
LIMIT 50;
~~~

Advantages of the separate-row design:

- The access path uses a **complete partition key**.
- `event_time` is a clustering column, returning newer events first.
- The driver and Spring Data Cassandra can **paginate across rows** using query paging state.
- `event_id` disambiguates events sharing the same timestamp; keeping the ID stable across retries avoids creating unintended duplicate rows.
- You can refine `day_bucket` to an hourly bucket or add a shard key if real traffic creates hot partitions, after weighing multi-partition read overhead.

**Do not confuse page size with a collection size limit.** Page size only governs the number of CQL rows returned per page; if a single column holds an oversized collection, lowering page size to 1 **will not split that collection into smaller pages**.

## 10. Choosing Collection, Access Table, or Index from Requirements

| Product Requirement | Starting Choice | Why? |
|---|---|---|
| A few unique tags per customer | `set<text>` | Small, order-insensitive, no duplicates allowed |
| A short list of UI steps with order and possible repeats | `list<text>` | Preserves order and allows duplicates |
| Fixed toggles `email/sms/push` by channel name | `map<text, boolean>` | Small key/value structure, updatable per key |
| A rarely changing snapshot of settings | `frozen<map<...>>` | Intentionally replaced as one unit |
| Full user activity history | **Separate table** by user/time bucket | Supports partitioning, clustering, paging, and per-row TTL |
| Finding customers by a specific tag | **Tag-keyed access table** or suitable index | A `set` on the user table does not serve the inverse query automatically |
| Free-form search across many attributes | Search engine/index or analytics store | Not a natural fit for large collections |
| A set of items needing independent updates, permissions, or TTL | **Separate table** | Each item gets its own key, lifecycle, and query path |

A concise decision tree:

~~~mermaid
flowchart TD
    A[Value has multiple elements] --> B{Is element count bounded and small?}
    B -->|No| C[Separate table with partition/clustering and paging]
    B -->|Yes| D{Need independent element queries or pagination?}
    D -->|Yes| C
    D -->|No| E{Need positional order or duplicates?}
    E -->|Yes| F[list]
    E -->|No| G{Need keys mapped to values?}
    G -->|Yes| H[map]
    G -->|No| I[set]
    F --> J[Evaluate retry, concurrency, read-before-write]
    H --> K[Evaluate per-key updates vs frozen snapshot]
    I --> K
    J --> L[Benchmark real sizes and operations]
    K --> L
~~~

**The more important question than syntax:** does the application query by the **row key**, or does it need to search for an element inside a collection across **many rows**? If the latter, design a dedicated read table or evaluate index features supported by your Cassandra version. Adding `findByTagsContains(...)` to a repository does not automatically create an appropriate index.

## 11. Performance, Consistency, and Concurrency

### 11.1. Never Let Collections Grow Unbounded

Cassandra is optimized for partition-key queries, not storing giant lists inside a single logical cell. With oversized collections:

- Read/write payloads and application heap usage grow.
- A single row or collection column can accumulate many cells/tombstones, slowing queries.
- There is no per-element pagination inside a collection.
- `list` has read-before-write operations and non-idempotent append operations.
- You can hit practical limits of the native protocol, driver, or cluster resources long before theoretical data type limits.

**Enforce element count limits in business rules** and measure p95/p99 latency on representative data. Do not assume any size is safe simply because "Cassandra supports collections."

### 11.2. TTL and Tombstones

With non-frozen collections, updating elements in a `map`/`set` can attach a separate TTL to newly added or updated elements. For example:

~~~sql
-- TTL applies only to the map entry updated in this statement.
UPDATE customer_preferences_by_id USING TTL 3600
SET notification_settings['push'] = true
WHERE customer_id = 8f6e37fa-7af2-47e2-b4be-542e83a83848;
~~~

Do not assume the entire `notification_settings` map or the whole row expires after one hour. When deleting elements or when TTLs expire, Cassandra can generate **tombstones**; collections undergoing frequent updates or deletes must be monitored.

With frozen collections, TTL applies to the frozen value as a single unit. If the application needs independent TTLs and separate queries per item, consider a **separate table with one row per item**.

### 11.3. Consistency Levels Are Not Multi-Element Transactions

Levels like `LOCAL_ONE` and `LOCAL_QUORUM` govern replica acknowledgment per operation according to keyspace replication. They **do not turn** an application read-modify-write sequence on a collection into an isolated relational transaction.

Example with two concurrent writers:

~~~text
Writer A reads tags = {'new'}
Writer B reads tags = {'new'}
A saves full tags = {'new', 'vip'}
B saves full tags = {'new', 'beta'}

One change can be overwritten when saving a stale snapshot.
~~~

Where appropriate, instead of `read → Java add → save entity`, use a CQL element-level update:

~~~sql
UPDATE customer_preferences_by_id
SET tags = tags + {'vip'}
WHERE customer_id = ?;
~~~

Even so, element-level updates do not perform business-wide version checks. If the application requires "only update settings when the current version is X," consider **lightweight transactions (LWT)** or an appropriate versioning/command model; LWTs carry higher latency and require verifying compatibility of the specific CQL condition.

### 11.4. Metrics to Monitor

Track:

- Serialized size and element count percentiles per collection, especially the largest rows.
- p50/p95/p99 latency for profile reads by partition key.
- Frequency of list append/prepend, index operations, timeouts, and retries.
- Tombstone scans, compaction activity, memory/GC, and bytes returned from the driver.
- Concurrent operations hitting the same row/partition and rate of competing updates.
- Read/write cost when moving to an access table, including fan-out, paging state, consistency, and replication.

Replacing a blocking repository with a reactive repository **does not reduce** the cost of reading a huge collection. Request concurrency and data storage design must be optimized independently.

## 12. Common Pitfalls and How to Avoid Them

| Mistake | Symptom | Fix |
|---|---|---|
| Using `list` for tags | Duplicate tags, repeated appends on retry | Use `set` when order and duplicates are unwanted |
| Using `set` for action history | Loses ordering/duplicates, hard to paginate | Use an event table keyed by entity and time |
| Using `map` for thousands of independent items | Huge rows, no element pagination | Split into a table with one row per item |
| Calling `save(entity)` to add one tag under concurrent writers | Stale snapshot overwrites newer changes | Use element-level updates or version control |
| Retrying `list = list + [...]` after a timeout | Elements may be appended twice | Use stable IDs and separate event rows when idempotency is needed |
| Using `set` to preserve user-defined order | Display order does not match insertion order | Choose a small `list` or a dedicated model with an order column |
| Updating a single key in a frozen map | CQL rejects single-element updates | Replace the whole map or switch to non-frozen |
| Changing only the Java type annotation | Mismatch with physical schema | Perform a controlled CQL schema migration |
| Querying `WHERE tags CONTAINS ?` without a matching read path | Rejected query or unpredictable cost | Evaluate version-appropriate indexes or a tag-keyed read table |
| Using `LIMIT 20` thinking a `map` is paginated | Still processes the entire `map` value of a row | Bound the map or model items as separate rows |
| Storing `null` inside a collection | Binding/CQL error or unintended semantics | Enforce valid non-null values; represent absence at the business layer |

## 13. Practice Exercises

An e-commerce system has these requirements:

1. Each product has at most 15 `tags`, with no ordering needed.
2. Each customer toggles exactly three channels: `email`, `sms`, `push`.
3. An order holds a few display notes in order, and notes may repeat.
4. Each customer can generate millions of product views; the API needs the 50 most recent views and pagination to the next page.
5. The product team wants to find all products tagged `sale` without knowing product IDs upfront.

**Choose data types and explain the query path:**

| Requirement | Reference Solution |
|---|---|
| 1 | `set<text>` in the product table, capped at 15 values |
| 2 | `map<text, boolean>` in the customer preferences table; normalize keys |
| 3 | `list<text>` if genuinely small and size-bounded; account for retry behavior on append |
| 4 | **Separate table** `views_by_customer_day`, one row per view clustered by time and ID |
| 5 | Access table `products_by_tag` or an index compatible with your Cassandra version and load profile |

Example CQL solving (4):

~~~sql
CREATE TABLE views_by_customer_day (
    customer_id uuid,
    view_day date,
    viewed_at timestamp,
    view_id uuid,
    product_id uuid,
    PRIMARY KEY ((customer_id, view_day), viewed_at, view_id)
) WITH CLUSTERING ORDER BY (viewed_at DESC, view_id ASC);

SELECT viewed_at, view_id, product_id
FROM views_by_customer_day
WHERE customer_id = ?
  AND view_day = ?
LIMIT 50;
~~~

Explain why adding `List<View>` to the customer entity fails to support pagination and time-range filtering cleanly. If a single customer generates excessive daily traffic, propose a smaller bucket strategy and note the trade-off of querying more partitions.

### Self-Check Questions

1. How does CQL `set` differ from `list` regarding duplicates and ordering?
2. Is `UPDATE ... SET list = list + [...]` safe to retry blindly after a timeout? Why or why not?
3. Does `frozen<map<text, boolean>>` allow `SET settings['sms'] = true`?
4. Does `repository.save(entity)` automatically prevent lost updates when two requests modify a collection concurrently?
5. Does `CassandraPageRequest.first(20)` limit a `map` column in one row to 20 entries?
6. Why can't you assume `customer_preferences_by_id` efficiently serves "find all users with tag `vip`"?
7. Does setting a TTL on one non-frozen map entry expire the entire map at once?

**Short Answers:** (1) `set` is unique and ignores insertion order, whereas `list` is positionally ordered and allows duplicates; (2) no, appends can duplicate entries; (3) no, you must replace the entire frozen map; (4) no, concurrency control is still required; (5) no, it paginates rows; (6) the table is partitioned by `customer_id` and has no tag-based read path; (7) no, the TTL applies only to the updated entry.

## 14. Collection Selection Checklist

- [ ] The dataset has a small, well-defined upper bound and does not grow without limit.
- [ ] You have decided whether positional order, duplicates, or key/value mapping is required.
- [ ] `list` is chosen only when order/duplicates are needed, with retry and read-before-write risks assessed.
- [ ] `set` is chosen for unique values without relying on insertion order.
- [ ] `map` is chosen when keys are few, normalized, and update patterns are clear.
- [ ] `frozen` vs non-frozen is aligned across both CQL schema and entity mapping.
- [ ] Java generic types match CQL column types; absent or empty values are handled explicitly.
- [ ] Collections are not used for large histories needing search, sorting, per-item TTL, or per-item paging.
- [ ] Read queries always follow a partition key path; collection-element lookups are evaluated separately.
- [ ] Idempotency, concurrency, TTL/tombstones, and desired consistency levels are defined.
- [ ] Benchmarked on representative data for p95/p99 latency, memory, and collection sizes.

## References

- [Apache Cassandra — CQL Data Types and Collections](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/types.html).
- [Apache Cassandra — Creating Collections](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/collections/collection-create.html).
- [Spring Data Cassandra — Object Mapping](https://docs.spring.io/spring-data/cassandra/reference/object-mapping.html).
- [Spring Data Cassandra — CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html).
- [Spring Data Cassandra — Repository Query Methods](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/query-methods.html).
