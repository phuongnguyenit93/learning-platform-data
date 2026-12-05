# Frozen vs. Non-Frozen in UDTs and Collections

In **Apache Cassandra**, the CQL keyword `frozen` changes how a composite value is stored and updated. The exact same **user-defined type (UDT)**, `set`, `list`, or `map` behaves differently depending on whether it is declared **frozen** or **non-frozen**. When using **Spring Data Cassandra**, this difference directly affects entity mapping, CQL statements issued by repositories or `CassandraTemplate`, partial updates, TTLs, and operational costs.

This lesson belongs to the **Data Types** chapter of the **SPRING_DATA_CASSANDRA** module. Its goal is to explain the storage semantics of both modes, write valid DDL/CQL, choose types based on real queries, and avoid confusing `frozen` with Java object immutability or transactions.

## 1. Why Does Cassandra Distinguish Frozen from Non-Frozen?

Scalar types such as `text`, `uuid`, and `int` normally store a single logical value in a row's column. UDTs and collections contain multiple components:

- **UDT:** an object with predefined named fields, e.g., `address` with `street`, `city`, and `postal_code`.
- **Set:** a collection of unique elements, e.g., tags `{'new', 'vip'}`.
- **Map:** a collection of key/value pairs, e.g., `{'email': 1, 'sms': 0}`.
- **List:** an ordered sequence of elements that may contain duplicates.

Cassandra can manage components inside a UDT/collection as **separate cells** (non-frozen), or serialize the **entire composite value into a single cell** (frozen).

~~~text
non-frozen UDT/collection                 frozen UDT/collection
┌──────────────────────────┐            ┌──────────────────────────┐
│ address.street : cell    │            │ address : one cell       │
│ address.city   : cell    │            │  ├─ street               │
│ address.zip    : cell    │            │  ├─ city                 │
│                          │            │  └─ zip                  │
│ components updatable     │            │ replace entire value     │
└──────────────────────────┘            └──────────────────────────┘
~~~

This is a **conceptual diagram** of how Cassandra handles a composite value, not a byte-level SSTable layout specification. Actual writes remain governed by timestamps, tombstones, consistency levels, and Cassandra's distributed engine.

## 2. Quick Comparison of Both Declarations

| Criterion | Non-Frozen | Frozen |
| --- | --- | --- |
| DDL | `address`, `set<text>`, `map<text, int>` | `frozen<address>`, `frozen<set<text>>`, `frozen<map<text, int>>` |
| Logical storage unit | Multiple components/cells | Entire value in one cell |
| Updating a single UDT field | Possible when type/structure permits | No; must replace the entire UDT |
| Updating a collection element | CQL operations per element/subset available | Must rewrite the entire collection |
| Deleting a single component | Field/element-level delete operations available | Cannot delete an individual component via normal collection/UDT ops |
| Write contention | Components can carry separate timestamps | Concurrent writes replace the entire value |
| TTL/tombstones | Can affect individual cells/components | Affects the cell holding the whole value |
| Best suited for | Values requiring partial edits | Small values typically replaced as one unit |

**Do not interpret `frozen` as "immutable data."** A frozen column can still be overwritten via `UPDATE` or `INSERT`; it simply **cannot have individual inner components updated via element-update syntax**.

Likewise, **non-frozen does not automatically mean more efficient**. It simply offers finer-grained operations, with storage and tombstone costs depending on the workload.

## 3. Creating a UDT and Using the Same Type in Both Modes

Suppose an application manages customer profiles. The billing address `billing_address` changes rarely and is typically replaced **as a whole address**. The shipping address `shipping_address` may be edited field by field, such as changing only the city.

Example creating a keyspace for a learning environment, assuming a real datacenter named `dc1`:

~~~sql
CREATE KEYSPACE IF NOT EXISTS customer_ks
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 1
};

USE customer_ks;

CREATE TYPE IF NOT EXISTS address (
    street      text,
    city        text,
    postal_code text
);

CREATE TABLE IF NOT EXISTS customer_profiles (
    customer_id       uuid PRIMARY KEY,
    billing_address   frozen<address>,
    shipping_address  address,
    labels            set<text>,
    label_snapshot    frozen<set<text>>
);
~~~

In this example:

- `billing_address frozen<address>` is a **frozen UDT**; to change the city, you rewrite the full UDT value.
- `shipping_address address` is a **non-frozen UDT**; the `city` field can be updated individually.
- `labels set<text>` is a **non-frozen set**; elements can be added or removed via CQL operators.
- `label_snapshot frozen<set<text>>` is treated as a single whole value, suitable for reading/writing the entire tag set as a snapshot.

`customer_id` is the example table's partition key; each customer has one row. The address and label columns **do not participate in partition routing**. The datacenter name and RF = 1 above are illustrative; in production, configure replication to match your topology and fault-tolerance requirements.

**Version note:** support for non-frozen UDTs and nested type combinations varies across Cassandra generations. These examples target modern Cassandra versions supporting non-frozen UDTs; always validate DDL on your **exact cluster version** before deploying.

## 4. Updating Frozen and Non-Frozen UDTs

Assume the customer's `customer_id` is the valid UUID `550e8400-e29b-41d4-a716-446655440000`.

### 4.1. Frozen UDT: Replacing the Entire Value

~~~sql
UPDATE customer_ks.customer_profiles
SET billing_address = {
    street: '12 Nguyen Trai',
    city: 'Ha Noi',
    postal_code: '100000'
}
WHERE customer_id = 550e8400-e29b-41d4-a716-446655440000;
~~~

In CQL, this is a **UDT literal** containing the fields of `address`. When replacing a frozen UDT value, supply all components you want to keep; never assume omitted fields are automatically preserved like a patch operation.

Attempt to update only an inner field of a frozen UDT:

~~~sql
-- Do not use this on a frozen<address> column.
UPDATE customer_ks.customer_profiles
SET billing_address.city = 'Da Nang'
WHERE customer_id = 550e8400-e29b-41d4-a716-446655440000;
~~~

Such per-field updates are invalid on frozen UDTs. To change the city, read or assemble the complete address value, update it in the application, and write back the **entire** `billing_address`.

### 4.2. Non-Frozen UDT: Updating a Single Field

~~~sql
UPDATE customer_ks.customer_profiles
SET shipping_address.city = 'Da Nang'
WHERE customer_id = 550e8400-e29b-41d4-a716-446655440000;
~~~

With a non-frozen UDT, Cassandra can update `city` independently without requiring the application to resend `street` or `postal_code`.

If business logic wants to replace the entire shipping address, assigning the full UDT value still works:

~~~sql
UPDATE customer_ks.customer_profiles
SET shipping_address = {
    street: '8 Tran Phu',
    city: 'Da Nang',
    postal_code: '500000'
}
WHERE customer_id = 550e8400-e29b-41d4-a716-446655440000;
~~~

**Important distinction:** "non-frozen supports per-field updates" does not mean every repository `save(entity)` call automatically emits `SET shipping_address.city = ...`. When saving an entity, the converter/template may write the **entire UDT property** depending on API behavior. To target a single field reliably, use explicit update/CQL operations and inspect the generated statements.

## 5. Updating Non-Frozen and Frozen Collections

With non-frozen `set<text>`:

~~~sql
-- Add a new element.
UPDATE customer_ks.customer_profiles
SET labels = labels + {'vip'}
WHERE customer_id = 550e8400-e29b-41d4-a716-446655440000;

-- Remove an existing element.
UPDATE customer_ks.customer_profiles
SET labels = labels - {'trial'}
WHERE customer_id = 550e8400-e29b-41d4-a716-446655440000;
~~~

With `frozen<set<text>>`:

~~~sql
-- Rewrite the entire snapshot tag set.
UPDATE customer_ks.customer_profiles
SET label_snapshot = {'vip', 'newsletter'}
WHERE customer_id = 550e8400-e29b-41d4-a716-446655440000;
~~~

Do not apply non-frozen element add/remove operators to `label_snapshot`. A frozen value is replaced as **one atomic unit**.

Two other common collections:

~~~sql
CREATE TABLE customer_ks.preferences_by_customer (
    customer_id uuid PRIMARY KEY,
    channel_settings map<text, int>,
    recent_actions   list<text>,
    rules_snapshot   frozen<map<text, int>>
);
~~~

With a non-frozen `map`, you can update a single entry:

~~~sql
UPDATE customer_ks.preferences_by_customer
SET channel_settings['email'] = 1
WHERE customer_id = 550e8400-e29b-41d4-a716-446655440000;
~~~

With a non-frozen `list`, element-append syntax exists, yet **a `list` should never serve as an unbounded event history**: positional operations and updates/deletes carry very different costs and write-contention risks from a multi-row table. If you need paginated chronological history, design rows and clustering keys around the query rather than packing everything into a `list`.

### Beware of Concurrent Writes

Suppose two requests concurrently read `label_snapshot = {'new'}` and produce:

~~~text
Request A -> writes {'new', 'vip'}
Request B -> writes {'new', 'newsletter'}
~~~

With a frozen set, both operations **rewrite the entire value**; only one set may survive under Cassandra's conflict resolution, losing the other request's change. With a non-frozen set, individual element additions carry different semantics and avoid **some** full-collection overwrite scenarios, yet you must still account for timestamps, concurrent deletes/writes, and Cassandra consistency. Never assume non-frozen collections provide multi-operation transactions.

## 6. Frozen in Nested Types

CQL also permits nested structures, but you must track **which layer is frozen**.

Typical syntax example:

~~~sql
CREATE TABLE customer_ks.address_books (
    customer_id        uuid PRIMARY KEY,
    address_list       list<frozen<address>>,
    address_book       map<text, frozen<address>>,
    address_book_copy  frozen<map<text, frozen<address>>>
);
~~~

Explanation:

| Column | Outer Layer | Inner Layer | Behavior to Remember |
| --- | --- | --- | --- |
| `address_list` | Non-frozen `list` | Each UDT element is frozen | Supports list collection ops, but cannot update a field inside a UDT element directly |
| `address_book` | Non-frozen `map` | Each entry's UDT value is frozen | Can replace an entry by key; editing a field requires replacing that entry's UDT |
| `address_book_copy` | Entire map is frozen | Inner UDT is frozen | Editing any entry requires replacing the entire map |

In many Cassandra versions, UDTs used as collection elements must be declared as `frozen<address>`. Similarly, nested collections typically require freezing the inner layer; verify your cluster version's CQL constraints rather than guessing from Java generics syntax.

**Practical example:** an address book with a few addresses replaced per entry can use `map<text, frozen<address>>`. If a customer has tens of thousands of addresses or you need to find addresses by city across customers, packing everything into a map is usually the wrong design. Reach for a separate table with partition keys and clustering columns aligned with queries.

## 7. Consequences for TTL, Tombstones, and Storage

In Cassandra, deletions and expired TTLs create deletion markers (**tombstones**) that the engine processes during reads and compaction, depending on conditions and versions.

With **non-frozen** collections or UDTs, components reside in multiple cells, so updates, deletes, or TTLs can affect individual components. With **frozen** types, the entire value is managed as one cell; replacing it gives the **whole value** a fresh lifecycle/timestamp.

Business-level illustrations:

- Non-frozen `labels`: the application can add/remove individual elements; continuous churn still requires monitoring tombstones and cell counts.
- Frozen `label_snapshot`: every new snapshot rewrites the entire set, so network transfer and processing can exceed a tiny single-element mutation.
- Non-frozen `shipping_address`: changing `city` does not force resending other address fields.
- Frozen `billing_address`: updating the address updates one cell holding the entire address.

**There is no universal rule that "frozen always produces fewer tombstones."** Cost depends on operation mix, TTLs, deletes, compaction, full-replacement frequency, payload size, and Cassandra version. Always measure under real workloads.

Additional note: per-cell TTLs versus whole-value assignments can give **components different lifetimes** between the two models. If business logic requires expiring an entire group of values together, `frozen` is easier to reason about; if each component has its own lifecycle, non-frozen offers more flexibility. Before relying on element-level TTLs, test exact CQL syntax and driver/ORM execution on your version.

## 8. Mapping with Spring Data Cassandra

Spring Data Cassandra uses entity mapping to translate between CQL and Java objects. Abbreviated Java example matching `customer_profiles`:

~~~java
import java.util.Set;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.Frozen;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;
import org.springframework.data.cassandra.core.mapping.UserDefinedType;

@UserDefinedType("address")
public class Address {

    private String street;
    private String city;

    @Column("postal_code")
    private String postalCode;

    // Constructor and getters/setters compatible with the converter.
}

@Table("customer_profiles")
public class CustomerProfile {

    @PrimaryKey
    private UUID customerId;

    @Frozen
    @Column("billing_address")
    private Address billingAddress;

    @Column("shipping_address")
    private Address shippingAddress;

    @Column("labels")
    private Set<String> labels;

    @Frozen
    @Column("label_snapshot")
    private Set<String> labelSnapshot;

    // Constructor and getters/setters compatible with the converter.
}
~~~

In this example:

1. `@UserDefinedType("address")` declares the Java type corresponding to CQL UDT `address`.
2. `@Frozen` on `billingAddress` expresses the intent to map to `frozen<address>`.
3. `shippingAddress` maps to the non-frozen UDT in the example DDL.
4. `Set<String>` can represent both `set<text>` and `frozen<set<text>>`; the distinction lives in the **CQL schema and mapping metadata**, not in the Java generic type name.

Annotations and type-resolution details can vary across Spring Data Cassandra versions. The code above is a **mapping illustration**; add constructors, accessors, and round-trip tests matching your library version. Never assume a Java annotation converts an existing non-frozen column to frozen on application startup.

### Do Repositories and `CassandraTemplate` Automatically Emit Component Updates?

A synchronous repository can be declared as:

~~~java
public interface CustomerProfileRepository
        extends CassandraRepository<CustomerProfile, UUID> {
}
~~~

Calling `save(profile)` operates on the mapped entity according to the schema. It is **not** a "partial patch" that detects which inner field of a collection/UDT changed and updates only that component.

When the application needs to update **precisely** one field of a non-frozen UDT or one element of a map/set, issue explicit CQL via the Java Driver or an appropriate `CassandraTemplate` API:

~~~sql
UPDATE customer_ks.customer_profiles
SET shipping_address.city = ?
WHERE customer_id = ?;
~~~

Use **prepared statements and bind variables** for user-supplied values; avoid concatenating strings into CQL. Afterward, read back via the repository or template to confirm converters decode the written UDT shape cleanly.

In reactive code, `ReactiveCassandraRepository` or `ReactiveCassandraTemplate` returns `Mono`/`Flux` respectively, yet **does not change** whether a column is frozen or whether CQL supports component updates.

## 9. Does `frozen` Affect Partition Keys, Consistency, or Paging?

**Not directly.** `frozen` governs how a **composite value** is represented and updated. Cassandra still routes data by **partition key**, orders rows inside each partition by **clustering columns**, and serves queries under the requested replication and consistency level.

Example event table:

~~~sql
CREATE TABLE customer_ks.events_by_customer_day (
    customer_id uuid,
    event_day   date,
    event_time  timestamp,
    event_id    uuid,
    attributes  map<text, text>,
    snapshot    frozen<map<text, text>>,
    PRIMARY KEY ((customer_id, event_day), event_time, event_id)
) WITH CLUSTERING ORDER BY (event_time DESC, event_id DESC);
~~~

Querying by customer/day:

~~~sql
SELECT event_time, event_id, attributes, snapshot
FROM customer_ks.events_by_customer_day
WHERE customer_id = ? AND event_day = ?
LIMIT 50;
~~~

`attributes` and `snapshot` are merely **row data columns**; they do not alter the composite partition key `(customer_id, event_day)` or the clustering order. Making `snapshot` frozen does not enable fast searches for rows containing an arbitrary key/value inside the map.

When filtering by attributes cluster-wide is needed, evaluate **query-driven tables**, version-compatible indexes, or an appropriate search/analytics system. Never default to `ALLOW FILTERING` or oversized collections in place of a sound data model.

Paging via the Cassandra driver or Spring Data reads rows in chunks; it **does not shrink the size of a frozen value** transmitted for each row when that column is selected. If a frozen payload is large and a screen only needs small fields, select explicit columns/projections or split items into separate rows to reduce I/O.

## 10. Choosing Frozen vs. Non-Frozen by Access Pattern

Start from **actual read queries and write operations**:

| Need | Typically Reasonable Choice | Why |
| --- | --- | --- |
| Rarely changing address read/written as one unit | `frozen<address>` | Operates on the whole address; simpler update model |
| Address needing independent city/postal-code edits | Non-frozen UDT `address` | CQL can update individual fields |
| Small tag set with per-tag add/remove | Non-frozen `set<text>` | Element update operators are available |
| Tag set treated as a size-bounded snapshot | `frozen<set<text>>` | Intentionally replaces the whole snapshot |
| Small map frequently updated per entry | Non-frozen `map<text, int>` | Supports per-entry update syntax |
| Small map replaced wholesale per config version | `frozen<map<text, int>>` | Entire value treated as a single unit |
| History of hundreds of thousands of events needing paging | **Multi-row table** with partition/clustering keys | Avoids unbounded collections in a single row |

Ask two questions before choosing:

1. **Does the application write per element or replace the whole group?** If business logic often edits a single field, non-frozen can help; if it replaces snapshots, `frozen` expresses that intent cleanly.
2. **Are composite size and write rate bounded?** An unbounded map/list/set causes latency spikes, bloated cells/partitions, and heavy deserialization memory usage whether frozen or non-frozen.

Avoid assuming one choice is universally "faster." Benchmark with realistic payload sizes, read/write ratios, concurrent updates, and cluster topology.

## 11. Implementation and Migration Pitfalls

| Pitfall | Problem | Resolution |
| --- | --- | --- |
| Thinking `frozen` means immutable data | The **entire value** can still be overwritten with `UPDATE` | Distinguish API/Java immutability from CQL write unit |
| Writing `billing_address.city = ...` on a frozen UDT | CQL rejects per-field updates | Replace the whole UDT or use a non-frozen UDT |
| Running `labels = labels + {...}` on a frozen set | Element-level operators do not apply | Rewrite the entire frozen set |
| Adding `@Frozen` to an entity expecting the cluster column to change | Annotations do not migrate existing tables | Create new columns/tables via migrations within Cassandra constraints |
| Allowing maps/lists/sets to grow unboundedly | Heavy rows/partitions and unpredictable latency | Design multi-row query-driven tables with proper partitioning |
| Thinking a single map-entry update is a cluster-wide transaction | Non-frozen does not provide general transactions | Design explicit consistency and concurrency handling |
| Wrapping every UDT in `frozen<>` just to compile easily | Loses per-field editing capability | Choose by access pattern and test CQL |
| Forgetting `frozen` on nested type layers | DDL may be rejected by your Cassandra version | Verify UDT/collection syntax and driver codecs |

### Switching Frozen/Non-Frozen on a Populated Column

A change such as:

~~~text
shipping_address address
          ↓
shipping_address frozen<address>
~~~

**Must not be treated as just changing a Java annotation.** CQL restricts altering the type of an already-populated column; certain combinations cannot be `ALTER`ed in place and require data migration. A safe approach is typically:

1. Inspect the live schema and identify all readers/writers using the column.
2. Create a new column or table with the target type supported by your Cassandra version.
3. Backfill data in bounded partition batches and verify value equivalence.
4. Switch read/write code while monitoring latency, consistency, and mapping errors.
5. Drop the legacy column/table only after verifying zero active consumers.

Spring Boot's `schema-action: create_if_not_exists` does not synchronize frozen/non-frozen changes on existing tables; `recreate` is also unsafe for production migrations because it risks data loss.

## 12. Self-Check Exercises

**Question 1.** An `address` type has three fields. The application wants to update only `city` without resending `street`. Which column type should you choose?

**Answer:** Non-frozen UDT `address` if supported by your Cassandra version, updated using field-level syntax.

**Question 2.** A `frozen<set<text>>` column currently holds `{'a', 'b'}`. Can you simply run `SET tags = tags + {'c'}`?

**Answer:** Not using non-frozen element-update semantics. You must rewrite the new frozen value, e.g., `{'a', 'b', 'c'}`, and account for concurrent writes.

**Question 3.** Why do `map<text, frozen<address>>` and `frozen<map<text, frozen<address>>>` behave differently?

**Answer:** The first has a non-frozen outer map so individual entries can be replaced; the second freezes **the entire map**, requiring the whole map value to be replaced.

**Question 4.** Can `@Frozen` make an existing Cassandra table automatically alter its schema at startup?

**Answer:** No. Annotations express mapping intent; the physical schema must be managed with proper DDL and migrations.

**Question 5.** A device generates one million events per day. Should you store them all in `frozen<list<event>>` in one row and read with paging?

**Answer:** No. The frozen value becomes huge, cannot be updated element-by-element, and must still be loaded in full whenever that column is read. Design an event table with partition keys and clustering columns, adding time buckets if needed.

---

**Key takeaway:** **non-frozen** lets Cassandra manage UDT/collection components individually and supports certain partial updates; **frozen** treats the composite value as a single cell typically **replaced as a whole**. In Spring Data Cassandra, the CQL schema, Java mapping, repositories, and templates must agree; choose `frozen` based on **read/write patterns, payload size, concurrency, and operational impact**, not merely Java syntax.
