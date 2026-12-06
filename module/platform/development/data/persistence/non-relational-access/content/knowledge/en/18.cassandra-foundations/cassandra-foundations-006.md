# Static Data, Collections, and User-Defined Types

A learning platform has many organizations, each owning thousands of courses. Each course has a set of tags, an ordered list of lessons, and display preferences. Meanwhile, the **organization name** or **primary contact** is shared across all courses of that organization. When storing this in Apache Cassandra, three tools are easy to confuse: a **static column** to store partition-level data, a **collection** such as set/list/map to store a group of values, and a **user-defined type (UDT)** to describe a multi-field structure.

These three tools do not create object relationships like an ORM on a relational database. They are **CQL data-modeling choices** with very specific consequences: a static column exists once per partition; collections carry sizing and update costs; and UDTs can be stored as **frozen** or **non-frozen**, determining whether individual fields can be updated independently.

This lesson belongs to the **Cassandra Foundations** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module. Within the track covering Java access to NoSQL document, key-value, wide-column, and graph models via MongoDB, Redis, Cassandra, and Neo4j, this lesson focuses on **Cassandra CQL and Java Driver 4.x**. The goal is not merely knowing syntax, but choosing storage structures that satisfy access patterns, consistency, partition bounds, data lifecycles, and error handling.

After this lesson, you will be able to:

- Distinguish **partition key**, **clustering column**, regular column, and **STATIC column**.
- Explain why a static column belongs to the **entire partition**, not to an individual clustering row.
- Use **set**, **list**, and **map** appropriately for reads/writes, spotting ordering issues, duplicate elements, and concurrent updates.
- Distinguish **frozen collections/UDTs** from non-frozen ones.
- Define **CREATE TYPE**, use **frozen<UDT>** or field-updatable UDTs, and plan schema changes.
- Read and write collections and UDTs in Java using **CqlSession**, **PreparedStatement**, **Row**, and **UdtValue**.
- Control TTL, tombstones, paging, idempotency, and avoid false assumptions about transactions/batches.

## 1. Recap: Partition Is the Most Important Modeling Boundary

In Cassandra, data is organized as **keyspace → table → partition → clustering rows**. The primary key (**PRIMARY KEY**) can consist of two parts:

- **Partition key:** determines the distribution group and identifies the partition.
- **Clustering columns:** determine row ordering and row identity **within the partition**.

Example:

~~~sql
CREATE TABLE course_by_org (
    org_id uuid,
    course_id uuid,
    title text,
    PRIMARY KEY ((org_id), course_id)
);
~~~

In this table, **org_id** is the partition key and **course_id** is the clustering column. All courses sharing the same **org_id** belong to one logical partition; each **course_id** is a distinct clustering row.

~~~mermaid
flowchart TB
    T["course_by_org"] --> P1["Partition org_id = A"]
    T --> P2["Partition org_id = B"]
    P1 --> R1["Row course_id = C1"]
    P1 --> R2["Row course_id = C2"]
    P1 --> R3["Row course_id = C3"]
    P2 --> R4["Row course_id = C4"]
    P2 --> R5["Row course_id = C5"]
~~~

Good design always starts from **the queries to execute**, rather than modeling every relationship and expecting Cassandra to join them automatically. If requests always "list courses by organization," keying on **org_id** can work well. However, if an organization has tens of millions of courses, a single partition holding all of them becomes a **large/hot partition**: you must consider bucketing by time, group, level, or another sharding boundary.

In the sections below, we add **STATIC**, **collections**, and **UDTs** to this same table to examine their exact scopes.

## 2. What Is a Static Column?

A **static column** holds **one logical value shared across all clustering rows in the same partition**. It is not Java's **static** keyword, nor is it a global variable across the entire table.

Suppose organization A has three courses:

~~~text
org_id = A
  org_name = "Academy A"         (shared value)
  course C1: title = "Java"
  course C2: title = "Redis"
  course C3: title = "Cassandra"
~~~

If **org_name** were a regular column, every row would store the organization name and records could drift out of sync. As a static column, Cassandra stores/interprets the value at the partition level, and queries reading rows see the same value for every course in the partition.

| Column kind | Example | Logical scope | What happens on update |
| --- | --- | --- | --- |
| **Partition key** | org_id | Identifies the partition | Cannot be updated in place like a regular column |
| **Clustering column** | course_id | Identifies/orders rows within the partition | Cannot be modified in place like a regular column |
| **Regular column** | title, tags | One clustering row | Only the row matching the full key is affected |
| **Static column** | org_name, org_contact | Entire org_id partition | All rows in the partition observe the new value per chosen consistency |

**Important prerequisite:** static columns belong on tables that have clustering columns. In a table design with no clustering column, declaring STATIC makes no sense and is normally rejected by CQL. Static columns also cannot serve as partition key or clustering key components.

### 2.1. Creating the Keyspace, Type, and Illustrative Table

In a local learning environment, replication factor 1 may be used:

~~~sql
-- Illustrative ONLY for a single-node learning setup.
CREATE KEYSPACE IF NOT EXISTS academy
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};

USE academy;

CREATE TYPE IF NOT EXISTS contact_info (
    contact_name text,
    contact_email text
);

CREATE TABLE IF NOT EXISTS course_by_org (
    org_id uuid,
    course_id uuid,

    org_name text static,
    org_contact frozen<contact_info> static,

    title text,
    tags set<text>,
    lesson_order list<text>,
    preferences map<text, text>,

    PRIMARY KEY ((org_id), course_id)
);
~~~

**Never copy SimpleStrategy RF=1 as a production configuration.** In multi-datacenter clusters, choose a strategy such as **NetworkTopologyStrategy**, replica counts, and consistency levels matching real architecture and fault-tolerance needs.

Both **org_name** and **org_contact** above are STATIC. **tags**, **lesson_order**, and **preferences** belong to each clustering row. **contact_info** is a declared UDT; **frozen<contact_info>** stores the value as a single unit, explained later.

### 2.2. Writing a Static Column Using Only the Partition Key

~~~sql
UPDATE academy.course_by_org
SET org_name = 'Academy A'
WHERE org_id = 11111111-1111-4111-8111-111111111111;
~~~

In this UPDATE, **course_id** is not needed because it writes **only a static column** for the partition. Updating a regular column like **title** or **tags** normally requires supplying the full clustering row key.

Next, insert two courses:

~~~sql
INSERT INTO academy.course_by_org
    (org_id, course_id, title, tags, lesson_order, preferences)
VALUES (
    11111111-1111-4111-8111-111111111111,
    22222222-2222-4222-8222-222222222222,
    'Java with Cassandra',
    {'java', 'cassandra'},
    ['CQL basics', 'Data modeling'],
    {'language': 'vi', 'visibility': 'public'}
);

INSERT INTO academy.course_by_org
    (org_id, course_id, title, tags, lesson_order, preferences)
VALUES (
    11111111-1111-4111-8111-111111111111,
    33333333-3333-4333-8333-333333333333,
    'Redis and caching',
    {'java', 'redis'},
    ['Redis keys', 'Redis TTL'],
    {'language': 'vi'}
);
~~~

Reading the partition:

~~~sql
SELECT org_id, course_id, org_name, title, tags
FROM academy.course_by_org
WHERE org_id = 11111111-1111-4111-8111-111111111111;
~~~

Logically, both course rows expose **org_name = 'Academy A'** even though the static value is not duplicated as two independent regular cells.

~~~text
org_id    course_id    org_name       title
A         C1           Academy A      Java with Cassandra
A         C2           Academy A      Redis and caching
~~~

This is a conceptual table, not literal cqlsh output. Actual row order depends on clustering order—in this example, ordered by **course_id**.

### 2.3. Static Data Can Exist Without Any Clustering Rows

Cassandra can hold static values for a partition even when no regular course rows exist yet. On query, depending on partition contents and version/read semantics, you may receive a row representing a **static-only partition** with null clustering columns. Therefore, **never assume a non-empty SELECT result on a partition with static columns means at least one course exists**.

Similarly, deleting the last course row **does not automatically delete** org_name/org_contact. If business logic deletes an entire organization, handle static data and rows across the defined deletion scope explicitly.

## 3. When Should You Use Static Columns?

**Use STATIC when data truly shares the partition's scope and lifecycle**, and most partition queries need that data.

| Situation | Is STATIC appropriate? | Reason |
| --- | --- | --- |
| Organization name displayed alongside all its courses | Possibly | Value is shared across the org_id partition |
| Individual course title | No | Varies per course_id |
| Dynamically computed, frequently updated course count | Needs care | Static does not auto-compute; concurrent updates and consistency get tricky |
| Shared contact info for the organization | Possibly | Works as a static UDT if sharing the same lifecycle |
| List of all users of a massive organization | Do not cram into a static collection | Risks oversized collections/partitions and contention |
| App-wide configuration shared across all organizations | No | Static is shared within one partition, not table-wide |

**Static is not a cross-table synchronized cache.** If both **course_by_org** and **course_by_category** store org_name, updating one does not automatically update the other. Cassandra encourages query-driven modeling and intentional duplication; the application must define projection sync, idempotent updates, and reconciliation.

### 3.1. Static Columns and Invariants

A static UPDATE is a Cassandra write scoped to one partition key; it does not create a multi-table transaction. If a request updates org_name in Cassandra and also updates MongoDB or a Redis cache, **there is no default cross-engine rollback**. Use outboxes/workflows, post-commit cache invalidation, and operationId-based deduplication.

Do not confuse "every row in a partition sees the same static value" with "every client across every replica immediately reads the same value." Read/write consistency levels, replication, timing, and node failures still govern visibility.

## 4. Collections: Set, List, and Map Solve Three Distinct Needs

Cassandra supports CQL collection types such as **set<T>**, **list<T>**, and **map<K,V>**. They are suited for **small, bounded groups sharing a row's lifecycle**.

| CQL type | Logical meaning | Example | Suitable access/updates |
| --- | --- | --- | --- |
| **set<text>** | Unique elements, no business ordering | Course tags | Add/remove membership |
| **list<text>** | Ordered list, duplicates allowed | Lesson order | Read whole list, controlled append/prepend |
| **map<text,text>** | Key → value, unique map keys | UI preferences | Read/write/delete by key |

These collections are **not unbounded one-to-many relationships** and do not provide free secondary query engines. A collection holding millions of items or facing high-frequency concurrent writes usually belongs in a **separate access-pattern table**.

### 4.1. Set: Unique Membership, No Business Order

Example:

~~~sql
UPDATE academy.course_by_org
SET tags = tags + {'nosql', 'distributed'}
WHERE org_id = 11111111-1111-4111-8111-111111111111
  AND course_id = 22222222-2222-4222-8222-222222222222;
~~~

Removing elements:

~~~sql
UPDATE academy.course_by_org
SET tags = tags - {'distributed'}
WHERE org_id = 11111111-1111-4111-8111-111111111111
  AND course_id = 22222222-2222-4222-8222-222222222222;
~~~

Sets do not preserve a business "insertion order" for tags. If display order matters, store an explicit ordering elsewhere or adjust the model. **Never rely on Set iteration order** when rendering UI or computing data signatures.

Set union or subtraction mutates the row's collection, but does not make a business **read → decide → write** check atomic across concurrent requests. If an update depends on a condition, use conditional mechanisms or redesign the model.

### 4.2. List: Ordered, but Watch Out for Concurrent Appends

~~~sql
UPDATE academy.course_by_org
SET lesson_order = lesson_order + ['Query optimization']
WHERE org_id = 11111111-1111-4111-8111-111111111111
  AND course_id = 22222222-2222-4222-8222-222222222222;
~~~

**Lists** are ordered and allow duplicate elements. However, **append** is not automatically idempotent: if Cassandra applies the element and the response drops, retrying the exact command appends a duplicate. Positional updates or deletes also carry costs and races under concurrent writers.

If the requirement is "lesson three sits at position 3 and can be reordered by multiple authors," a **table keyed by course_id with a position/clustering key** is usually far easier to control than a continuously edited list.

**Do not choose list just because Java uses List.** CQL lists fit short, bounded sequences with compatible update patterns. If you only need membership checks, a set is cleaner.

### 4.3. Map: A Dynamic Named-Field Group, Not a JSON Document

~~~sql
UPDATE academy.course_by_org
SET preferences['theme'] = 'dark'
WHERE org_id = 11111111-1111-4111-8111-111111111111
  AND course_id = 22222222-2222-4222-8222-222222222222;
~~~

Deleting a map entry:

~~~sql
DELETE preferences['theme']
FROM academy.course_by_org
WHERE org_id = 11111111-1111-4111-8111-111111111111
  AND course_id = 22222222-2222-4222-8222-222222222222;
~~~

**Map** suits a bounded set of keys with uniform value types, such as language, theme, or visibility. It **does not replace JSON** with mixed field types, deeply nested objects, or arbitrary attribute querying.

If keys actually represent entities with independent lifecycles—such as **permissionId → permissionDocument**—or grow without bound, consider a dedicated table instead of a giant map.

## 5. How Do Non-Frozen and Frozen Collections Differ?

Cassandra provides **frozen** for collections and certain composite types. Compare the two declarations:

~~~sql
-- Illustrative columns, not added automatically to the sample table.
tags set<text>
settings map<text, text>

tags_snapshot frozen<set<text>>
settings_snapshot frozen<map<text, text>>
~~~

Operationally:

- **Non-frozen collection:** CQL supports element/entry-level updates, such as **tags = tags + {...}** or **preferences['theme'] = 'dark'**.
- **Frozen collection:** the entire collection is treated as **a single value** for storage and updates. Changing its content requires rewriting the **entire collection**, not mutating individual entries like non-frozen.

| Question | Non-frozen | Frozen |
| --- | --- | --- |
| Updating a single map entry | Supported via element syntax per CQL | Cannot update one entry; replaces entire value |
| Adding a single set item | Supported via union operation | Typically replaces whole collection |
| Storage representation | Members/entries handled as cells | Whole value treated as one unit |
| TTL/deletions and tombstones | Can occur per member/cell | Whole value generally shares one TTL/cell |
| Cost on large updates | Lower if editing one entry | Rewrites entire structure, costing bandwidth and CPU |
| Nesting inside another type or key | Subject to syntax/support constraints | Frozen is often required in nested structures |

**Frozen does not mean business-immutable data.** It can still be replaced with a new value; the difference is **update granularity**.

Do not choose frozen blindly assuming it is "faster." If every edit must rewrite a 10,000-entry map, serialization and write amplification can be huge. If a collection is small and rarely updated piecemeal, frozen can be simpler.

## 6. TTL and Tombstones with Collections

Cassandra attaches **TTL** to written data. With non-frozen collections, member/entry values can carry TTL semantics per mutation/cell; with frozen values, the lifecycle generally applies to the entire written value.

Example:

~~~sql
UPDATE academy.course_by_org USING TTL 3600
SET preferences['temporary_banner'] = 'on'
WHERE org_id = 11111111-1111-4111-8111-111111111111
  AND course_id = 22222222-2222-4222-8222-222222222222;
~~~

The newly written entry carries TTL per supported syntax and version; it does not automatically refresh **all** map entries or other row columns. In Cassandra, TTL is not Redis **EXPIRE key**:

- One row can have cells with differing expirations.
- TTL expiration produces deletion markers/tombstones in storage, affecting reads and compaction.
- Repeatedly deleting/rewriting large collections generates many tombstones and storage pressure.
- Never equate "value no longer shows up in queries" with "bytes have been scrubbed from all SSTables and backups."
- If fields must share one lifecycle, write and refresh all related fields together by design.

Keep **collections bounded in size**. If a tag/map/list grows to tens of thousands of items and changes frequently, partial writes/deletes can make partitions and tombstones unmanageable. Use metrics, access-pattern queries, and multi-row layouts when needed.

## 7. UDT: Declaring a Named, Typed Group of Fields

A **User-Defined Type (UDT)** defines a composite type within a keyspace. With:

~~~sql
CREATE TYPE academy.contact_info (
    contact_name text,
    contact_email text
);
~~~

a UDT value has the logical shape:

~~~text
contact_info {
  contact_name  = "Support Team",
  contact_email = "help@example.org"
}
~~~

UDTs are useful for **small, cohesive structures used together**, such as an address, contact info, or parameter bundle. A UDT does not create an independent table, has no primary key of its own, and cannot be queried or joined as a separate entity.

### 7.1. Writing a Frozen UDT into a Static Column

Our **academy.course_by_org** table has:

~~~sql
org_contact frozen<contact_info> static
~~~

Write statement:

~~~sql
UPDATE academy.course_by_org
SET org_contact = {
    contact_name: 'Support Team',
    contact_email: 'help@example.org'
}
WHERE org_id = 11111111-1111-4111-8111-111111111111;
~~~

Because **org_contact** is static, only **org_id** is required. Because its type is **frozen<contact_info>**, changing just the email normally requires rewriting the **entire UDT value**, rather than updating **org_contact.contact_email** alone.

Reading multiple courses in the partition returns the same org_contact per the active consistency level. If contact info actually varies **per course**, declaring it static is the wrong model: make it a regular column or a separate table.

### 7.2. Non-Frozen UDT: Updating Individual Fields Where Supported

Example in another profile table:

~~~sql
CREATE TABLE IF NOT EXISTS academy.user_by_org (
    org_id uuid,
    user_id uuid,
    display_name text,
    contact contact_info,
    PRIMARY KEY ((org_id), user_id)
);
~~~

With a **non-frozen** UDT in the **contact** column, field-level update syntax can be used where supported by CQL/version:

~~~sql
UPDATE academy.user_by_org
SET contact.contact_email = 'new@example.org'
WHERE org_id = 11111111-1111-4111-8111-111111111111
  AND user_id = 44444444-4444-4444-8444-444444444444;
~~~

This modifies the UDT field on **one user row** without automatically altering static **org_contact** in the course table. If shared information is replicated across tables, build explicit synchronization.

### 7.3. Frozen UDT vs. Non-Frozen UDT: How to Choose?

| Requirement | Frozen UDT | Non-frozen UDT |
| --- | --- | --- |
| Small structure, always read/written whole | Usually appropriate | Possible, though unnecessary |
| Frequently updating a single field | Must rewrite the entire UDT | Can update individual fields via CQL |
| Used inside complex collections | Frozen enables cleaner nested representation | Limited depending on CQL/version |
| Used as part of a key where data type allowed | Usually requires frozen | Avoid non-frozen as keys arbitrarily |
| Frequent/hard schema changes | Handle with care | Handle with care too |

**A UDT is not a "directly persisted Java class."** The driver must encode it using the keyspace's CQL type metadata. Renaming a Java record does not change the UDT schema, nor does altering a UDT schema automatically fix every serializer or Java mapper.

## 8. When Should You Avoid UDTs?

Do not use a UDT if the entity has its **own identity, history, lifecycle, or independent queries**. For example:

- A customer can have 5,000 addresses modified and looked up individually: a dedicated **address_by_customer** table is likely better.
- Customers have multiple contacts with separate permissions, statuses, and TTLs: do not stuff all contacts into one large UDT.
- Paginating a list of permissions over time: a partitioned/clustered table beats a huge map/UDT.
- Querying system-wide by contact_email: UDTs do not provide free secondary indexes or search engines.

UDTs fit small **value objects**; collections fit **small groups**; static fits **partition-wide shared attributes**. None of the three replaces query-driven key and table design.

## 9. Java Driver 4.x: Matching Java Types to CQL

With Apache Cassandra Java Driver 4.x (**com.datastax.oss.driver.api.core** package), the application opens **CqlSession** at startup, reuses it across the process lifetime, and closes it at shutdown. Never create a new session per SELECT or per row.

| CQL type | Common Java type | Row getter API |
| --- | --- | --- |
| uuid | java.util.UUID | **getUuid(...)** |
| text/varchar | String | **getString(...)** |
| bigint | long/Long | **getLong(...)** or check null first |
| timestamp | java.time.Instant | **getInstant(...)** |
| set<text> | Set<String> | **getSet(name, String.class)** |
| list<text> | List<String> | **getList(name, String.class)** |
| map<text,text> | Map<String,String> | **getMap(name, String.class, String.class)** |
| UDT | UdtValue | **getUdtValue(name)** |

The driver uses a **codec registry** to translate between CQL and Java types. Out of the box it supports common types; mapping a UDT directly to a custom domain class/record requires a mapper or custom codec tested round-trip.

### 9.1. Querying a Partition and Reading Collections

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

public final class CourseReader {
    private final CqlSession session;
    private final PreparedStatement readByOrg;

    public CourseReader(CqlSession session) {
        this.session = session;
        this.readByOrg = session.prepare("""
            SELECT course_id, org_name, title,
                   tags, lesson_order, preferences
            FROM academy.course_by_org
            WHERE org_id = ?
            """);
    }

    public void printCourses(UUID orgId) {
        ResultSet rs = session.execute(
            readByOrg.bind(orgId).setPageSize(100)
        );

        for (Row row : rs) {
            UUID courseId = row.getUuid("course_id");
            String orgName = row.getString("org_name");
            String title = row.getString("title");
            Set<String> tags = row.getSet("tags", String.class);
            List<String> lessons =
                row.getList("lesson_order", String.class);
            Map<String, String> preferences =
                row.getMap(
                    "preferences", String.class, String.class);

            System.out.println(
                courseId + " / " + orgName + " / " + title);
            System.out.println("tags=" + tags);
            System.out.println("lessons=" + lessons);
            System.out.println("preferences=" + preferences);
        }
    }
}
~~~

**Notes:**

- **readByOrg** filters by the partition key; avoid leaning on **ALLOW FILTERING** for arbitrary queries on an ill-suited table.
- **setPageSize(100)** sets the driver's fetch page size, **not total row count**. The for-each loop can keep fetching subsequent pages as you iterate.
- One partition may hold huge numbers of courses; enforce **row caps, deadlines, and paging in the application layer** rather than iterating unboundedly inside an HTTP request.
- **tags/lesson_order/preferences** may be null if never written; production code must handle null per contract instead of assuming empty collections.
- **org_name** is static; rows in the same partition reflect the same logical value. If a partition contains only static data and zero courses, handle **course_id == null** per business rules without inventing a phantom course.

### 9.2. Partial Collection Write with PreparedStatement

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import java.util.Set;
import java.util.UUID;

public final class CourseTagWriter {
    private final CqlSession session;
    private final PreparedStatement addTag;

    public CourseTagWriter(CqlSession session) {
        this.session = session;
        this.addTag = session.prepare("""
            UPDATE academy.course_by_org
            SET tags = tags + ?
            WHERE org_id = ? AND course_id = ?
            """);
    }

    public void addTag(
            UUID orgId, UUID courseId, String tag) {
        if (tag == null || tag.isBlank()) {
            throw new IllegalArgumentException("Empty tag");
        }
        session.execute(
            addTag.bind(Set.of(tag), orgId, courseId)
        );
    }
}
~~~

This updates the **set** inside one row without reading and rewriting all tags from Java. Still, Cassandra's UPDATE has **upsert semantics**: if the course row does not exist yet, this mutation can materialize a row missing **title**. If the business rule says "only tag an existing course," use appropriate conditional logic or fix the ownership/update workflow.

### 9.3. Writing a Map Entry with PreparedStatement

~~~java
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

PreparedStatement setPreference = session.prepare("""
    UPDATE academy.course_by_org
    SET preferences[?] = ?
    WHERE org_id = ? AND course_id = ?
    """);

session.execute(setPreference.bind(
    "theme", "dark", orgId, courseId));
~~~

In this fragment, **session**, **orgId**, and **courseId** come from an authenticated service/call site. Only allowlisted preference keys should be updated; never persist arbitrary unvalidated HTTP keys/values directly.

## 10. Java Driver 4.x: Creating and Reading UdtValue

The Java Driver represents UDT values using **UdtValue**. Fetch **UserDefinedType** from CqlSession metadata by keyspace and type name, then populate fields with matching types.

~~~java
import com.datastax.oss.driver.api.core.CqlIdentifier;
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.data.UdtValue;
import com.datastax.oss.driver.api.core.type.UserDefinedType;
import java.util.UUID;

public final class OrgContactWriter {
    private final CqlSession session;
    private final UserDefinedType contactType;
    private final PreparedStatement updateContact;

    public OrgContactWriter(CqlSession session) {
        this.session = session;
        this.contactType = session.getMetadata()
            .getKeyspace(CqlIdentifier.fromCql("academy"))
            .flatMap(keyspace -> keyspace.getUserDefinedType(
                CqlIdentifier.fromCql("contact_info")))
            .orElseThrow(() -> new IllegalStateException(
                "Missing UDT academy.contact_info"));

        this.updateContact = session.prepare("""
            UPDATE academy.course_by_org
            SET org_contact = ?
            WHERE org_id = ?
            """);
    }

    public void changeContact(
            UUID orgId, String name, String email) {

        UdtValue value = contactType.newValue()
            .setString("contact_name", name)
            .setString("contact_email", email);

        session.execute(updateContact.bind(value, orgId));
    }
}
~~~

**Why not bind a Java record directly?** Because prepared statements expect a CQL UDT type backed by matching metadata/codecs. **UdtValue** is the driver's standard representation. If you want a **record Contact(String name, String email)**, write a record ↔ UdtValue mapper or use mapper utilities supported by your driver version, backed by round-trip tests.

To read the value:

~~~java
import com.datastax.oss.driver.api.core.cql.Row;
import com.datastax.oss.driver.api.core.data.UdtValue;

// row comes from SELECT org_contact by org_id.
UdtValue value = row.getUdtValue("org_contact");
if (value != null) {
    String name = value.getString("contact_name");
    String email = value.getString("contact_email");
    System.out.println(name + " / " + email);
}
~~~

Never assume a UDT or its fields are always non-null. During migrations, legacy rows may lack a contact or leave newly added fields unset. The driver throws codec errors if types mismatch actual schema.

### 10.1. Writing a Clean Java DTO/Mapper

~~~java
public record Contact(String name, String email) {}

public final class ContactMapper {
    public static Contact fromUdt(UdtValue value) {
        if (value == null) {
            return null;
        }
        return new Contact(
            value.getString("contact_name"),
            value.getString("contact_email")
        );
    }
}
~~~

This is an illustrative fragment; import **UdtValue** and validate email/nulls per business rules in real projects. Separating mappers keeps the domain free of Cassandra driver APIs and clarifies boundaries when moving across Cassandra, MongoDB, Redis, or Neo4j.

## 11. STATIC, Collections, and UDTs Can Combine, but More Is Not Always Better

Returning to **course_by_org**:

~~~text
Partition org_id = org-A:
  STATIC:
    org_name       = "Academy A"
    org_contact    = frozen<contact_info>("Support", "help@example.org")

  clustering row course-1:
    title          = "Java"
    tags           = {"java", "backend"}
    lesson_order   = ["Intro", "Collections"]
    preferences    = {"language":"vi"}

  clustering row course-2:
    title          = "Cassandra"
    tags           = {"nosql"}
    lesson_order   = ["Partition", "CQL"]
    preferences    = {"visibility":"private"}
~~~

This structure works well when **org_id** has a moderate number of courses and most queries read by organization. However, several signals indicate a need to remodel:

- **org-A** has too many courses: partitions become unbalanced and heavy to operate on.
- **lesson_order** grows to thousands of lessons and reorders frequently: a list is no longer suitable.
- **preferences** accumulates hundreds of user-defined dynamic keys: a map turns into an unruly schemaless dump.
- **org_contact** changes on a very different cadence and needs system-wide lookups: a separate **org_by_id** table may be needed.
- The same UDT is embedded across multiple tables requiring synchronized updates: there are no default cross-table transaction triggers.

**Cassandra is a query-modeled data store**, not an unlimited nested-object engine. Collections and UDTs work best for **bounded-size values** tightly coupled to the row or partition being read.

## 12. Write Contention: Do Not Confuse "One CQL Statement" with Business Conditions

Suppose two requests read an old tag set and rewrite **the whole set**:

~~~text
Initial tags = {"java"}

Worker A reads {"java"}
Worker B reads {"java"}
Worker A writes {"java", "cassandra"}
Worker B writes {"java", "redis"}

The result may drop A's or B's addition
because both replaced the entire value from stale state.
~~~

If you only want to add a tag, CQL **tags = tags + {'x'}** is far better than reading, modifying, and overwriting the entire set. Even so, not every member operation guarantees conditional "update if version matches" semantics; when two writers concurrently add/remove the same element or write with differing timestamps, check conflict and consistency semantics.

For **list append**, retrying a request after a write timeout can insert duplicate elements because appending is not naturally idempotent. When updating a frozen UDT, two writers overwriting the whole value can clobber changes made to different fields by the other writer.

### Three Mitigation Strategies

1. **Choose atomic operations at the right granularity:** update a map key, add a set member, or edit one field of a non-frozen UDT where supported.
2. **LWT / conditional updates** when compare-and-set on Cassandra-supported conditions is required; accept coordination cost and inspect **wasApplied()**.
3. **Redesign the table/record:** split each item into its own row with a distinct ID/version and key if frequently edited by concurrent writers.

**LWT is not a general cross-partition SQL transaction.** Nor does **BEGIN BATCH** provide multi-partition isolation or protect arbitrary business invariants. Decide which operations genuinely need transactions and where the source of truth lives.

## 13. BATCH, Timeouts, and Idempotency with Collections

Suppose a service must update org_name and add a tag to a course. That involves two statements:

~~~sql
UPDATE academy.course_by_org
SET org_name = 'Academy A Plus'
WHERE org_id = 11111111-1111-4111-8111-111111111111;

UPDATE academy.course_by_org
SET tags = tags + {'updated'}
WHERE org_id = 11111111-1111-4111-8111-111111111111
  AND course_id = 22222222-2222-4222-8222-222222222222;
~~~

Two independent statements **do not form an all-encompassing Java transaction**. Cassandra **BATCH** has its own semantics and is not a default throughput booster. If business logic demands unified multi-step commit/rollback, re-evaluate atomicity boundaries, conditions, and workflow design.

| Case | What should retry logic do? |
| --- | --- |
| SELECT by partition key hits transient connection error | Bounded retry with deadline and backoff if safe to re-read |
| Writing static org_name with the same value | Potentially value-idempotent, though timestamps/concurrent writers still matter |
| Adding a set element | Set semantics generally prevent duplicates, though timestamp/remove conflicts remain |
| Appending a lesson to a list | Never blindly retry after timeout; can create duplicate entries |
| Setting a map entry to a fixed value | Usually value-idempotent unless racing another writer |
| LWT returns wasApplied=false | Condition unmet result, not a timeout to retry blindly |
| Write timeout | Cannot assume replicas missed the mutation; check idempotency and driver policy |

When a write may have succeeded before the response dropped, repeating a non-idempotent operation with a **new operationId** can trigger double effects. Systems need request identification, deduplication, and reconciliation aligned with business requirements.

## 14. Schema Evolution for UDTs and Collections

One advantage of UDTs is named, typed fields, yet **a UDT schema is still a database schema**. Adding **contact_phone** may require ALTER TYPE as supported by your Cassandra version:

~~~sql
ALTER TYPE academy.contact_info
ADD contact_phone text;
~~~

However, **never run DDL directly as a runtime action inside an HTTP service**. You must:

- Plan migrations, Java driver/codec compatibility, and service rollout ordering.
- Expect older records to have null in the new field; do not require it while legacy readers are still running.
- Understand Cassandra version limits on ALTER TYPE; dropping/renaming/changing field types is not as flexible as refactoring Java classes.
- For frozen UDTs, schema changes can impact codecs, queries, and require rewriting whole values on update.
- For incompatible format shifts, consider a **new type** or **new table** rather than mutating types recklessly in production.
- Watch schema agreement and prepare/codec errors during rolling cluster upgrades.

Collections also require schema governance:

| Change | Risk | Mitigation |
| --- | --- | --- |
| map<text,text> → map<text,int> | Legacy data/codecs incompatible | New table/column, verified backfill |
| list<text> → set<text> | Loses ordering and drops duplicates | Re-evaluate business semantics before migrating |
| frozen<UDT> → non-frozen UDT | Alters update semantics and representation | Verify version support and run tested migration |
| Unbounded tags → tag_by_course table | Changes read/write paths and consistency | Batched migration, dual-read, reconciliation |
| Adding a new UDT field | Legacy readers/mappers may choke | Compatible rollout, null/default handling |
| Changing static column to regular | Changes storage scope | Design new table or partition-by-partition migration |

In multi-NoSQL environments, account for Redis caches and MongoDB/Neo4j projections sharing the same business IDs or contact info; changing a Cassandra UDT does not sync them automatically.

## 15. Indexes, Pagination, and Collection Query Limits

Newcomers often try:

~~~sql
-- Do NOT assume Cassandra supports this query efficiently:
SELECT * FROM academy.course_by_org
WHERE tags CONTAINS 'java';
~~~

This is not the primary access pattern of a table keyed by **org_id**. Cassandra does not provide efficient cluster-wide queries over arbitrary collection values by default; index/SAI support and cost depend on version, configuration, size, and access pattern. **Do not turn on ALLOW FILTERING** to mask a schema misaligned with high-load requirements.

If the business frequently needs "list courses tagged X in organization Y," consider a dedicated query table:

~~~sql
CREATE TABLE IF NOT EXISTS academy.course_by_org_and_tag (
    org_id uuid,
    tag text,
    course_id uuid,
    title text,
    PRIMARY KEY ((org_id, tag), course_id)
);
~~~

Query:

~~~sql
SELECT course_id, title
FROM academy.course_by_org_and_tag
WHERE org_id = 11111111-1111-4111-8111-111111111111
  AND tag = 'java';
~~~

This table enables properly keyed queries, but it is a **denormalized projection that must be actively maintained** whenever courses or tags change. There are no default cascading multi-table transactions keeping projections consistent. Define ownership, idempotency, retry/reconciliation, and partition bounds for the secondary table.

Driver **setPageSize** does not cap a query's total returned rows. When an API wants 50 courses per page, enforce limits in the contract and use paging state with token protection—or keyset pagination on clustering keys where suitable. Paging state is not a business entity ID and is sensitive to query/schema/version changes; never pass unvalidated raw tokens across APIs.

## 16. Monitoring: How Do You Know the Model Is Outgrowing Bounds?

| Signal | Design warning sign |
| --- | --- |
| Partition size by org_id | Large tenant creating a hot/large partition |
| Element count in list/set/map | Collection growing beyond expected bounds |
| Partition SELECT latency | Query returning too many rows, huge pages, or tombstones |
| Tombstone warnings / read failures | TTLs, deletions, or collection rewrites creating pressure |
| Write timeouts / overload | Huge mutations, overloaded replicas, or mismatched consistency |
| LWT contention and p95/p99 | Heavy CAS contention on the same key/partition |
| Codec errors / unknown UDT fields | Schema mismatch with Java driver/mapper |
| Serialization volume | Oversized frozen UDT/collection rewritten too often |
| Partition counts / replica imbalance | Key design, data skew, hot tenants |
| Retry rate and unknown write outcomes | App retrying non-idempotent mutations |

Measure **latency**, **bytes**, **tombstones**, **read/write throughput**, and **partition distribution** under production-like load. A table with a few rows in dev proves nothing about how large collections or static-only partitions behave after years of data.

## 17. Design Checklist Before Using Static, Collections, or UDTs

- Do you know the primary query: which **partition key** it reads, and how many clustering rows?
- Is the static column genuinely **shared across every row in the partition**?
- Does the partition risk unbounded growth for a single tenant?
- Do collections have clear caps on element count, byte size, and update rate?
- Do you need **order** (list), **uniqueness** (set), or **sub-key lookup** (map)?
- Does frozen or non-frozen match your need for **partial updates**?
- Is the UDT truly a **value object**, or an entity needing its own table?
- Could CQL UPDATE **upsert** incomplete rows in any flow?
- Do you need versions/LWT, or are direct mutations safe against lost updates?
- Are retries safe after timeouts, especially with list appends or counters?
- Will TTL cause cells of one object to expire unevenly or pile up tombstones?
- Were schema evolution and driver codecs integration-tested before rollout?
- Do indexes and tag queries genuinely fit the key schema and workload?
- Do Redis/MongoDB/Neo4j projections require sync and reconciliation after updates?

## 18. Testing CQL and Java Driver Behavior

Unit tests on mappers check nulls, validation, and conversions, yet **cannot prove** Cassandra executes static columns, collection mutations, TTLs, or paging properly on a cluster. Write integration tests against an appropriate Cassandra instance/cluster, such as Testcontainers in development.

| Scenario | What to prove |
| --- | --- |
| Two courses sharing org_id | Both reads return the same static org_name |
| Updating static org_name | Needs no course_id and affects only the target partition |
| Two distinct orgs | Static data never leaks across tenants |
| Static-only partition | Reader does not infer a course exists when course_id is null |
| Adding existing item to set | No duplicates created per set semantics |
| Appending same value twice to list | Appears at two positions; never behaves like a set |
| Updating one map entry | Other entries remain intact per mutation semantics |
| Frozen collection | Cannot update single entry like non-frozen |
| Frozen UDT | Round-trip read/write of contact_name/contact_email |
| Non-frozen UDT | Updating one field leaves other fields intact |
| PreparedStatement collections | Row.getSet/getList/getMap match Java types |
| UdtValue mapping | Matches type metadata, nulls, and unset fields |
| Updating non-existent course | Detects upsert / missing title behavior |
| Concurrent state writers | Avoids lost updates via proper mutations/conditions |
| Short TTL | Expiration occurs; tombstones/compaction not assumed instant |
| Schema migration | Old/new readers show no codec or unknown-field errors |
| Read pagination | Page size not confused with LIMIT/total rows |

### 18.1. Sample Test: Two Courses Sharing a Static Column

An integration test can:

1. Generate a unique **orgId** per test and two distinct **courseId**s.
2. UPDATE **org_name** by orgId without courseId.
3. INSERT two courses with full keys and titles.
4. SELECT by orgId and assert exactly two **clustering rows** sharing org_name.
5. Change org_name; re-SELECT under the chosen consistency to confirm both courses see the new value.
6. Create a course for another org and verify its org_name is unaffected.
7. Delete both courses, verify static-only partition behavior per contract, and clean up test data.

To avoid cross-test pollution, use isolated test IDs, scoped cleanup, and never point integration tests at production data.

### 18.2. Sample Java Assertion for Reading Collections

~~~java
import java.util.Set;
import com.datastax.oss.driver.api.core.cql.Row;

// row obtained from an integration test that wrote tags.
Set<String> tags = row.getSet("tags", String.class);
if (tags == null || !tags.contains("cassandra")) {
    throw new AssertionError("Missing cassandra tag");
}
~~~

This is a minimal assertion snippet. A complete test needs a live CqlSession with created keyspace/schema, isolated setup data, and assertions for **list/map/UDT** values plus null/frozen semantics.

## 19. Common Misconceptions

**"STATIC is like a Java static field, shared across the whole table."** False. STATIC belongs to **one partition**, isolated by partition key.

**"A partition with static data must have at least one normal row."** False. Static-only partitions can exist.

**"set<text> preserves tag insertion order."** False. Sets represent unordered business membership.

**"list<text> deduplicates items and retries append safely."** False. Lists allow duplicates; retrying append after timeout can duplicate entries.

**"Maps are good for storing any large JSON object."** No. Maps require fixed key/value types and must stay bounded; a separate table may be better.

**"Frozen means it can never be modified."** False. You can replace the entire value, just not mutate individual fields/entries like non-frozen.

**"UDTs create separate tables with primary keys and relations."** False. UDTs are embedded column value types, not standalone tables/entities.

**"Cassandra UPDATE only modifies existing rows."** False. Cassandra uses upsert semantics; guard invariants and validation on partial updates.

**"Batches turn multiple mutations into a fully isolated SQL transaction."** False. Cassandra BATCH provides no general multi-partition isolation per SQL contracts.

**"Adding a collection column enables free searching by element."** No. Query efficiency depends on partition keys, indexes/SAI, and version; query-specific tables are usually preferred.

**"TTL immediately deletes data from disk."** False. TTL, tombstones, and compaction are distinct stages.

## 20. Scenario Exercises

**Scenario 1 — STATIC scope.** An organization has courses C1 and C2 under the same org_id. If **org_name** is static and updated by org_id, what do queries for both courses see? Do other organizations change?

**Scenario 2 — STATIC on a table without clustering.** A team wants a table with PRIMARY KEY (org_id) and column **org_name static**. Why is this model unsuitable?

**Scenario 3 — Static-only partition.** Code runs SELECT by org_id and gets a result with org_name populated and course_id null. Should this count as a course?

**Scenario 4 — Set.** Course tags are stored in a set. A user adds tag **java** three times. Should three `java` items appear? Is insertion order preserved?

**Scenario 5 — List.** A worker appends a lesson to **lesson_order**; the server writes it, but the response drops. The service blindly retries. What can happen?

**Scenario 6 — Map.** The app only wants to change **preferences['theme']** while keeping other keys intact. Should it update by key or read and rewrite the whole map?

**Scenario 7 — Frozen collection.** Can a **frozen<map<text,text>>** column typically be updated per key using map-entry syntax like non-frozen? How do you change its contents?

**Scenario 8 — Frozen UDT.** **org_contact** stores frozen<contact_info>. A service wants to change only the email. What must it write, and which lost-update hazard arises?

**Scenario 9 — Non-frozen UDT.** Column contact is a non-frozen UDT in user_by_org. How can you update only the contact_email field?

**Scenario 10 — CqlSession.** A Java service opens a new CqlSession for every GET /course request and immediately closes it. What resource and performance issues does that cause?

**Scenario 11 — Row mapping.** A query returns tags as set<text> and preferences as map<text,text>. Which Row getter methods and generic types does Java need?

**Scenario 12 — Partial update.** Code runs UPDATE tags for a non-existent course_id. What state can Cassandra create, and when is that dangerous?

**Scenario 13 — TTL.** Two map entries are written with different TTLs. Can you assume all data in the row expires simultaneously?

**Scenario 14 — Tag queries.** An API searches all courses tagged `java` for org-42 every second. Does querying by org_id and scanning every tags set scale well?

**Scenario 15 — Schema migration.** UDT contact_info gains a phone field while older Java instances are still running. What must be prepared before and after rollout?

**Scenario 16 — Retries and batching.** A team wraps a list append and a static UPDATE in one CQL BATCH and assumes retries are safe and both operations have SQL-like isolation. Which parts of that assumption are wrong?

### Suggested Answers

1. Courses in the same partition see the updated org_name per read/write consistency semantics; other organizations have different partition keys and are unaffected.
2. STATIC shares data across clustering rows; a table without clustering columns lacks a valid scope for STATIC.
3. No. That can be a static-only partition; a null course_id does not represent an existing course.
4. Sets hold unique elements and do not track insertion order like lists; the value represents a single membership.
5. Lists permit duplicates; appends are not necessarily idempotent. Use an operationId/dedup or model lessons as rows with stable IDs.
6. Prefer CQL map-entry updates to avoid clobbering sibling keys; still control concurrent updates and authorization.
7. No. Frozen behaves as a single unit requiring full replacement; consider CAS under concurrent writers.
8. Rewrite the entire frozen UDT including contact_name and the new contact_email. If two workers concurrently edit different fields from stale reads, overwriting the whole value loses updates; use versions/conditions or redesign.
9. With supported non-frozen UDTs, use **UPDATE ... SET contact.contact_email = ? WHERE org_id=? AND user_id=?**.
10. Constant session creation burns connections, metadata/schema discovery, and resources; share a long-lived CqlSession, reuse prepared statements, and close on shutdown.
11. **getSet("tags", String.class)** and **getMap("preferences", String.class, String.class)**; handle null when columns were never written.
12. Cassandra UPDATE upserts, potentially creating a partial row containing only tags without title/metadata. Use conditional writes or explicit create/update flows.
13. No. Non-frozen collections/cells can have independent TTLs; inspect per-mutation write behavior and lifecycles.
14. Scanning thousands of courses per second does not scale for heavy workloads. Consider a **course_by_org_and_tag** table with partition key (org_id, tag) plus sync/reconciliation.
15. Plan version-compatible ALTER TYPE, Java codec/mapper compatibility, null/defaults on legacy rows, schema agreement, tests, rollback, and ordered rollouts.
16. BATCH neither provides general SQL isolation nor makes list append idempotent after timeouts. Classify operations, deadlines, and deduplication explicitly.

## Key Takeaways

**STATIC holds partition-wide shared data; set/list/map are collections with distinct update semantics; a UDT is a structured value object declared in CQL.** Sets fit unique membership, lists fit bounded ordered sequences, and maps fit small key–value pairs; **frozen** turns the structure into an all-or-nothing replacement unit, whereas non-frozen permits partial updates as supported by CQL. In Java, use **CqlSession**, prepared statements, Row.getSet/getList/getMap, and UdtValue strictly aligned with the schema. Never abuse static/collections/UDTs for unbounded data, never confuse BATCH with SQL transactions, and always test TTLs, tombstones, concurrent writes, idempotency, schema evolution, and paging on real Cassandra.
