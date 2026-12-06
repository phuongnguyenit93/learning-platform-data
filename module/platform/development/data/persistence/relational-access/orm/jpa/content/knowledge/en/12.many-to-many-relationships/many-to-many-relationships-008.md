# Evaluating the Cost of Loading and Updating Large Link Sets

In JPA, a **many-to-many** relationship allows two entities to link via an intermediate table. For example, an account can belong to many permission groups, and each permission group can have many accounts. With a few elements, `@ManyToMany` mapping and a `Set` are usually very convenient. However, if an account belongs to tens of thousands of groups, or a group has hundreds of thousands of members, **a seemingly simple collection operation can turn into a heavy data-loading and update operation**.

This lesson in the **Many-to-Many Relationships** chapter focuses on **evaluating the cost of loading and updating large link sets**: identifying hidden queries, estimating data volume and SQL statement counts, understanding dirty checking, choosing queries that fit actual needs, using `@ManyToMany` when appropriate, and transitioning to an association entity or direct SQL once the relationship becomes data that must be managed independently.

## 1. Model and performance problem

Suppose an access-control application consists of:

- `UserAccount`: user.
- `AccessGroup`: permission group.
- `user_group`: join table between users and groups.

A user can belong to many groups; each group can have many users.

```mermaid
erDiagram
    USER_ACCOUNT ||--o{ USER_GROUP : "belongs to"
    ACCESS_GROUP ||--o{ USER_GROUP : "has members"
    USER_ACCOUNT {
        uuid id PK
        varchar login UK
    }
    ACCESS_GROUP {
        uuid id PK
        varchar code UK
    }
    USER_GROUP {
        uuid user_id PK,FK
        uuid group_id PK,FK
    }
```

Illustrative schema in PostgreSQL:

```sql
CREATE TABLE user_account (
    id UUID PRIMARY KEY,
    login VARCHAR(120) NOT NULL UNIQUE
);

CREATE TABLE access_group (
    id UUID PRIMARY KEY,
    code VARCHAR(100) NOT NULL UNIQUE
);

CREATE TABLE user_group (
    user_id UUID NOT NULL REFERENCES user_account(id),
    group_id UUID NOT NULL REFERENCES access_group(id),
    PRIMARY KEY (user_id, group_id)
);

-- Add index when querying by group_id is also frequent.
CREATE INDEX idx_user_group_group_user
    ON user_group(group_id, user_id);
```

The composite primary key of the join table prevents writing two identical links. Index `(user_id, group_id)` serves finding a user's groups; index `(group_id, user_id)` serves finding a group's members. Both access directions are worth considering because many-to-many relationships can be traversed from either side.

### Three scenarios with vastly different costs

| Need | Data actually needed | Risk when done through collection |
|---|---|---|
| Display a user's first 20 groups | 20 paginated results | Loading all 80,000 groups then taking 20 |
| Check whether a user belongs to a group | One boolean result | Initializing all of `user.groups` to call `contains` |
| Add a user to a group | One link to insert | Loading both `user.groups` and `group.members` to sync both collections |

In small systems, the difference may be negligible. For large link sets, it can dictate latency, object allocation volume, connection hold time, transaction duration, and concurrency throughput.

**Starting principle:** evaluate by **number of links processed**, number of materialized entity records, number of SQL statements, volume of returned data, and amount of writes required; do not judge performance from the annotation name alone.

## 2. Common bidirectional `@ManyToMany` mapping

The example below uses Jakarta Persistence and UUIDs assigned by the application prior to persist. A UUID that is already stable from instantiation avoids tying the equality example to database-generated IDs.

File `UserAccount.java`:

```java
package demo;

import jakarta.persistence.*;
import java.util.Collections;
import java.util.HashSet;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;

@Entity
@Table(name = "user_account")
public class UserAccount {

    @Id
    @Column(name = "id", nullable = false, updatable = false)
    private UUID id;

    @Column(name = "login", nullable = false, unique = true, length = 120)
    private String login;

    @ManyToMany(fetch = FetchType.LAZY)
    @JoinTable(
        name = "user_group",
        joinColumns = @JoinColumn(name = "user_id"),
        inverseJoinColumns = @JoinColumn(name = "group_id"),
        uniqueConstraints = @UniqueConstraint(
            name = "uk_user_group",
            columnNames = {"user_id", "group_id"}
        )
    )
    private Set<AccessGroup> groups = new HashSet<>();

    protected UserAccount() {}

    public UserAccount(UUID id, String login) {
        this.id = Objects.requireNonNull(id);
        this.login = Objects.requireNonNull(login);
    }

    public UUID getId() {
        return id;
    }

    public String getLogin() {
        return login;
    }

    public Set<AccessGroup> getGroups() {
        return Collections.unmodifiableSet(groups);
    }

    // Only appropriate when link collection size is manageable.
    public void addGroup(AccessGroup group) {
        Objects.requireNonNull(group);
        if (groups.add(group)) {
            group.addMemberInverse(this);
        }
    }

    public void removeGroup(AccessGroup group) {
        Objects.requireNonNull(group);
        if (groups.remove(group)) {
            group.removeMemberInverse(this);
        }
    }
}
```

File `AccessGroup.java`:

```java
package demo;

import jakarta.persistence.*;
import java.util.Collections;
import java.util.HashSet;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;

@Entity
@Table(name = "access_group")
public class AccessGroup {

    @Id
    @Column(name = "id", nullable = false, updatable = false)
    private UUID id;

    @Column(name = "code", nullable = false, unique = true, length = 100)
    private String code;

    @ManyToMany(mappedBy = "groups", fetch = FetchType.LAZY)
    private Set<UserAccount> members = new HashSet<>();

    protected AccessGroup() {}

    public AccessGroup(UUID id, String code) {
        this.id = Objects.requireNonNull(id);
        this.code = Objects.requireNonNull(code);
    }

    public UUID getId() {
        return id;
    }

    public String getCode() {
        return code;
    }

    public Set<UserAccount> getMembers() {
        return Collections.unmodifiableSet(members);
    }

    void addMemberInverse(UserAccount user) {
        members.add(user);
    }

    void removeMemberInverse(UserAccount user) {
        members.remove(user);
    }
}
```

To keep the example focused on performance, both entities use default object-identity `equals/hashCode`. Hence, these bidirectional helpers fit operations on **the same managed instances within one persistence context**, yet should not be treated as a general solution for all detached/proxy and object-recreation cases. If choosing `Set` with ID-based equality, implement a stable equality policy aligned with ID lifecycles and provider proxies.

### Owning side and inverse side

In this mapping:

- `UserAccount.groups` has `@JoinTable`: **owning side**, governing link changes in the `user_group` table.
- `AccessGroup.members` has `mappedBy = "groups"`: **inverse side**, representing the reverse direction in the object model.
- `mappedBy` specifies the **Java attribute name** on the owning side, not the SQL table name.

If you only modify `group.getMembers()` without modifying `user.groups`, the provider does not necessarily insert or delete SQL links. When bidirectional, helpers keep the object model consistent, yet cause performance issues if both collections are very large.

**Key point:** a parent object and child object do not exist in many-to-many in a lifecycle-ownership sense; both `UserAccount` and `AccessGroup` are independent entities. Do not enable `CascadeType.REMOVE` merely because two entities have a many-to-many relationship: deleting a user does not mean shared groups should be deleted.

## 3. A LAZY collection does not mean cheap access

In Jakarta Persistence, `@ManyToMany` defaults to `LAZY`; we declare it explicitly to signal intent. With LAZY, when loading `UserAccount` via `find`, the provider normally does not load all `groups` right away.

```java
UserAccount user = em.find(UserAccount.class, userId);
// Here group elements do not need to be accessed yet.

for (AccessGroup group : user.getGroups()) {
    System.out.println(group.getCode());
}
```

The loop can **initialize the collection**, loading links and related entities according to the provider's strategy. When the collection has 50,000 elements, the application may have to allocate 50,000 elements/proxies and metadata just to run one loop.

All of the following operations merit checking the actual SQL:

```java
user.getGroups().size();
user.getGroups().isEmpty();
user.getGroups().contains(group);
user.getGroups().iterator();
new ArrayList<>(user.getGroups());
```

Do not assume `size()` only runs `SELECT COUNT(*)` or `contains()` only runs `EXISTS`. They can cause the provider to initialize the entire collection. Hibernate has some collection-specific optimizations depending on version/mapping/API, yet those are not portable JPA guarantees. For very large sets, write queries **tailored to the exact question you need to answer**.

### `LazyInitializationException` is also a signal about work boundaries

Calling an uninitialized lazy collection after closing `EntityManager` can cause Hibernate to throw `LazyInitializationException`. The fix is not always switching every collection to `EAGER`. It is better to determine what data the use case needs and fetch it with a controlled query within an appropriate transaction/persistence context.

## 4. Breaking down the cost of loading large link sets

A single collection load can include:

1. **DB-side cost:** finding join table records, joining to target entity, reading index/data pages, sorting if needed.
2. **Data transfer cost:** sending rows/columns from DB to application over JDBC and the network.
3. **Mapping cost:** instantiating or looking up entities/proxies, populating fields, managing the identity map.
4. **Collection cost:** inserting elements into `Set`/`List` and holding snapshots for change detection.
5. **Application processing cost:** DTO conversion, JSON serialization, Java filtering/sorting.
6. **Transaction and resource cost:** holding connections, memory, and locks longer during heavy work.

Let:

- `N` = number of links to load;
- `B` = average actual data bytes transferred per row;
- `R` = number of round trips to the DB;
- `O` = Java object, collection, and persistence context overhead per element (JVM/provider dependent).

Data transfer cost can be roughly estimated as `N × B`, while Java memory can grow with `N × O`. This **is not an exact latency-prediction formula**, because query plans, caches, networking, row width, and mapping types all affect it.

As a **hypothetical** example, if loading 60,000 rows averaging 64 bytes of returned data per row, the raw returned data alone is already around:

```text
60,000 × 64 = 3,840,000 bytes ≈ 3.84 MB
```

That is just the illustrative payload, **excluding** protocol/JDBC overhead, Java objects, collection backing structures, persistence context snapshots, and related entity data. An endpoint displaying only 20 results wastes work if it pulls all 60,000 links only to take the first 20 elements.

### Is one big query always better than many small queries?

Not always. A single query returning 200,000 rows can consume massive RAM, I/O, and transfer time. Yet 200,000 individual queries would be terrible due to round trips and overhead. Reduce both **unnecessary query round trips** and **unnecessary rows/bytes loaded**, rather than merely minimizing SQL statement count.

## 5. N+1 when accessing multiple link sets

Suppose an admin page displays 100 users along with their groups:

```java
List<UserAccount> users = em.createQuery(
        "SELECT u FROM UserAccount u ORDER BY u.login",
        UserAccount.class
    )
    .setMaxResults(100)
    .getResultList();

for (UserAccount user : users) {
    System.out.println(user.getGroups().size());
}
```

If the provider initializes the collection for each user, it can emit one query fetching 100 users, followed by many queries fetching each user's collection: the **N+1** problem.

Solutions must fit the actual need:

- If only group counts are needed: an aggregate `COUNT` and `GROUP BY` query returning DTOs.
- If names of a few groups are needed: a limited projection query, or a dedicated per-user endpoint.
- If all links are needed and counts are small/bounded: consider batch fetching or targeted fetch joins.
- If tens of thousands of groups must be loaded completely for hundreds of users: rethink the use case; batching would still load an excessive data volume.

Hibernate supports batch fetching settings (`@BatchSize` or `hibernate.default_batch_fetch_size`) to reduce round trips in some cases, yet that is a **provider-specific mechanism** and does not eliminate the total number of rows loaded.

## 6. Fetch join is not a cure-all for every large set

JPQL allows eagerly fetching a collection:

```java
List<UserAccount> users = em.createQuery(
        """
        SELECT DISTINCT u
        FROM UserAccount u
        LEFT JOIN FETCH u.groups
        WHERE u.id = :id
        """,
        UserAccount.class
    )
    .setParameter("id", userId)
    .getResultList();
```

Fetch join is useful when the collection is known to be small enough and the use case genuinely needs all groups. For a user with 80,000 groups, the SQL query can still return tens of thousands of rows; `DISTINCT` in JPQL does not mean the DB only reads one row, because the relationship must be built from joined rows.

### Never apply pagination directly to a collection fetch join

Misleading example:

```java
em.createQuery(
        """
        SELECT u
        FROM UserAccount u
        JOIN FETCH u.groups
        ORDER BY u.login
        """,
        UserAccount.class
    )
    .setMaxResults(20)
    .getResultList();
```

A user with many groups appears on multiple joined rows. Limiting SQL rows does not equal limiting to **20 users with complete collections**. Some providers may fall back to in-memory pagination or emit warnings/errors, loading far more data than expected.

If you need to paginate users, paginate **user IDs** first, then fetch the genuinely needed relationships for the selected users, or fetch DTOs via a dedicated query. If you need to paginate **a user's groups**, never fetch the whole collection and slice it with `subList`.

### Two large collections can multiply rows

If a query simultaneously fetch-joins `u.groups` and `u.roles`, a user with 1,000 groups and 200 roles can produce a Cartesian product of huge intermediate rows. Some Hibernate mappings also restrict fetching multiple bags simultaneously. Avoid building giant object graphs via multiple collection fetch joins; use right-sized queries and appropriate DTOs.

## 7. Reading only the required data with JPQL

### 7.1. Counting groups without loading the collection

```java
Long count = em.createQuery(
        """
        SELECT COUNT(g)
        FROM UserAccount u
        JOIN u.groups g
        WHERE u.id = :userId
        """,
        Long.class
    )
    .setParameter("userId", userId)
    .getSingleResult();
```

This query asks the DB to return the count instead of the application materializing the entire group set to call `size()`. The DB still has to scan/analyze matching index entries; counting is not zero-cost.

### 7.2. Checking whether a member already belongs to a group

```java
Long matches = em.createQuery(
        """
        SELECT COUNT(g)
        FROM UserAccount u
        JOIN u.groups g
        WHERE u.id = :userId AND g.id = :groupId
        """,
        Long.class
    )
    .setParameter("userId", userId)
    .setParameter("groupId", groupId)
    .getSingleResult();

boolean belongsToGroup = matches > 0;
```

In many applications, an `EXISTS` query or a lookup on the join table's primary key index can be more efficient than counting a large set; the query above is easy to write in standard JPQL because the join table is mapped implicitly. Inspect the execution plan to choose when the query runs very frequently.

### 7.3. Paginating groups by user

```java
List<UUID> groupIds = em.createQuery(
        """
        SELECT g.id
        FROM UserAccount u
        JOIN u.groups g
        WHERE u.id = :userId
        ORDER BY g.id
        """,
        UUID.class
    )
    .setParameter("userId", userId)
    .setFirstResult(pageIndex * pageSize)
    .setMaxResults(pageSize)
    .getResultList();
```

This returns only the **IDs** of one page without initializing `user.groups`. If `code` is also needed for display, fetch a DTO projection directly:

```java
public record GroupSummary(UUID id, String code) {}
```

```java
List<GroupSummary> summaries = em.createQuery(
        """
        SELECT new demo.GroupSummary(g.id, g.code)
        FROM UserAccount u
        JOIN u.groups g
        WHERE u.id = :userId
        ORDER BY g.code, g.id
        """,
        GroupSummary.class
    )
    .setParameter("userId", userId)
    .setFirstResult(0)
    .setMaxResults(20)
    .getResultList();
```

`demo.GroupSummary` is a record class in package `demo` used via constructor expression syntax. For very deep pages, offset pagination can perform poorly because the DB must skip many rows. When continuously browsing large group lists, consider **keyset pagination** with deterministic ordering and a tie-breaker key, along with matching indexes.

### 7.4. Returning only display data

When an endpoint only displays group names, create a `DTO` with `id` and `code`. Do not load managed entities just to immediately serialize them to JSON. Avoid serializing an entity with bidirectional relationships directly, as it easily triggers lazy loading, large graphs, or serialization loops.

## 8. Reading directly from the join table via SQL/JDBC

With pure `@ManyToMany`, the `user_group` table is not a separate JPA entity. If you only need existence checks or batch ID processing, direct SQL can clarify the exact data needed.

PostgreSQL example:

```sql
-- Check existence using exact two keys.
SELECT EXISTS (
    SELECT 1
    FROM user_group
    WHERE user_id = :user_id AND group_id = :group_id
);

-- Count a user's links.
SELECT COUNT(*)
FROM user_group
WHERE user_id = :user_id;

-- Fetch a page of links in stable order.
SELECT group_id
FROM user_group
WHERE user_id = :user_id
ORDER BY group_id
LIMIT :page_size OFFSET :offset;
```

The `:user_id` syntax represents a **named parameter** common in `NamedParameterJdbcTemplate` or query libraries, not placeholder syntax executed directly in the PostgreSQL console. With plain JDBC, use `?` and `PreparedStatement`. Note that one DB's SQL is not necessarily portable to other DBs.

These queries can use the `PRIMARY KEY(user_id, group_id)` index. However, if filtering by `group_id` to find all members, evaluate an index in the reverse direction. **Never conclude an index is needed solely from query syntax**: check read/write frequencies and execution plans.

## 9. Update cost when adding or removing links

For small link sets, business code can do:

```java
UserAccount user = em.find(UserAccount.class, userId);
AccessGroup group = em.find(AccessGroup.class, groupId);

user.addGroup(group);
// Flush/commit can emit INSERT into user_group.
```

Or:

```java
user.removeGroup(group);
// Flush/commit can emit DELETE from user_group.
```

From the DB perspective, adding a link only needs one row in the join table; removing a link only deletes one row. Yet at the ORM layer, calling `Set.add` or `Set.remove` on a lazy collection can trigger **initializing the collection before mutating it**, because the provider needs to determine current state, take a snapshot, check duplicates, and synchronize dirty checking.

With the bidirectional helpers in section 2, there is also the cost of updating the inverse collection `group.members`; if a group has hundreds of thousands of members, **a single member attachment can touch an enormous set in memory**.

### Do not deduce SQL from a single line of Java

```java
user.getGroups().add(group);
```

There is no portable guarantee that the provider will generate **exactly one `INSERT`** with no preceding `SELECT`. Behavior depends on mapping, collection type, how the provider tracks snapshots, entity state, and transactions.

With Hibernate, a `Set` with stable identity and proper mapping typically helps the provider pinpoint rows to add/remove more accurately than some bag mappings. Certain uses of unindexed `List` without a link-row identifier can cause the provider to delete/re-create many join table rows. **This is conditional on provider and mapping**; inspect actual SQL rather than relying on blanket rules like "`List` always deletes everything" or "`Set` is always optimal".

## 10. `Set`, `List`, `Bag`, and dirty checking cost

### `Set`

`Set` enforces element uniqueness via `equals/hashCode`. For entities with IDs generated after persist, a `hashCode` implementation that changes when the ID is assigned can break hash collections. For entities with IDs assigned at creation, equality based on an immutable ID is easier to design, though proxies/providers must still be tested.

An advantage of `Set` in some ORMs is cleanly diffing link changes per element. The downside: `add`/`contains` on a lazy collection may read a large set; therefore `Set` does not turn adding to a 100,000-element collection into O(1) across all layers.

### `List` without relational ordering

`List` does not automatically mean the join table stores order. Without `@OrderColumn`, collection order after reload does not necessarily reflect a fixed positional index. In Hibernate, some `List` mappings are handled with bag semantics; update/delete behavior differs from `Set`.

### `List` with `@OrderColumn`

If element order is business data, `@OrderColumn` requires storing position. Inserting or removing near the beginning of a large list can force many rows to update their index, so cost depends on **position shifts**, not just the count of added/removed elements.

**Choice:** use `Set` when the meaning is an unordered unique set; use a model with a position column when order is genuinely important data. Do not switch collection types hoping for speed without checking SQL and equality.

### Snapshots and persistence context

The provider may retain a collection snapshot to compare against new state at flush. With tens of thousands of elements, memory and comparison costs scale with set size. A long transaction holding multiple large collections can consume substantial memory and increase GC time. Calling `clear()` can release managed entities, yet understand that unflushed changes may be lost and objects become detached; never use `clear()` as a blanket fix.

## 11. Batch updates: why not call `add()` in a huge loop?

Suppose you want to grant access to 50,000 accounts in one group:

```java
for (UUID userId : userIds) {
    UserAccount user = em.find(UserAccount.class, userId);
    AccessGroup group = em.getReference(
            AccessGroup.class, groupId);

    user.addGroup(group);
}
```

Costs that can appear:

- 50,000 user lookups without batching or caching.
- Initializing/snapshotting many `user.groups` collections.
- Touching a huge `group.members` set during bidirectional synchronization.
- Holding many entities in the persistence context and consuming lots of memory.
- Emitting many individual SQL statements, even though JDBC batching can reduce round trips.
- Long transactions risking lock contention or costly rollbacks on mid-way failure.

Simply setting `hibernate.jdbc.batch_size` does not solve everything: batching reduces the overhead of sending similar statements, **yet does not eliminate collection loading, entity tracking, and business validation costs**.

Chunking into smaller batches and bounded transactions may be needed. Even more commonly, for very large link volumes, **model the link row as a separate entity** or use **bulk SQL/JDBC** when business rules permit.

## 12. Modeling the join table as a separate entity

When a join table holds millions of links, the link itself is usually a business concept: a membership has `joinedAt`, `role`, `status`, `source`, or who granted it. At that point, an **association entity** like `Membership` is more suitable than direct `@ManyToMany`.

```mermaid
flowchart LR
    U["UserAccount"] -->|"1–N"| M["Membership"]
    G["AccessGroup"] -->|"1–N"| M
    M --> D["joinedAt / role / status"]
```

Example entity:

```java
package demo;

import jakarta.persistence.*;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

@Entity
@Table(
    name = "membership",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_membership_user_group",
        columnNames = {"user_id", "group_id"}
    ),
    indexes = {
        @Index(name = "idx_membership_group_user",
               columnList = "group_id,user_id")
    }
)
public class Membership {

    @Id
    @Column(name = "id", nullable = false, updatable = false)
    private UUID id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "user_id", nullable = false, updatable = false)
    private UserAccount user;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "group_id", nullable = false, updatable = false)
    private AccessGroup group;

    @Column(name = "joined_at", nullable = false, updatable = false)
    private Instant joinedAt;

    protected Membership() {}

    public Membership(UserAccount user, AccessGroup group, Instant joinedAt) {
        this.id = UUID.randomUUID();
        this.user = Objects.requireNonNull(user);
        this.group = Objects.requireNonNull(group);
        this.joinedAt = Objects.requireNonNull(joinedAt);
    }

    public UUID getId() {
        return id;
    }

    public Instant getJoinedAt() {
        return joinedAt;
    }
}
```

Here both `UserAccount` and `AccessGroup` entities are reused as referenced types, yet **when switching to the `Membership` model, you must remove or turn read-only the old `@ManyToMany` mapping if it points to the same join table**. Never let two mechanisms write membership rows without clear ownership rules.

A minimalist design in the new model has `UserAccount` and `AccessGroup` omit large link collections; only `Membership` holds the two `@ManyToOne` associations. We query memberships like ordinary entities, with a dedicated ID, a unique key on the user/group pair, and additional business fields.

### Why does an association entity offer better control?

- Add a membership via `em.persist(membership)` without materializing large collections on either end.
- Delete memberships by ID or bulk query.
- Fetch pages of memberships using row-limited queries.
- Store relationship metadata such as join timestamp or status.
- Apply optimistic locking/validation at the membership level when actually needed.
- Easily write repositories, indexes, filters, and track history per link row.

Example adding a link:

```java
UserAccount user = em.getReference(UserAccount.class, userId);
AccessGroup group = em.getReference(AccessGroup.class, groupId);

Membership membership = new Membership(
        user, group, Instant.now());

em.persist(membership);
```

`getReference` can create a reference without loading all entity attributes, yet **it does not replace existence/permission checks**; database foreign keys and business validation must still be enforced. Non-existence errors may throw at access time or flush/commit, depending on the provider.

### Repository querying memberships page by page

```java
List<Membership> memberships = em.createQuery(
        """
        SELECT m
        FROM Membership m
        WHERE m.user.id = :userId
        ORDER BY m.joinedAt, m.id
        """,
        Membership.class
    )
    .setParameter("userId", userId)
    .setFirstResult(0)
    .setMaxResults(100)
    .getResultList();
```

For lists needing only group codes, use a matching projection instead of loading entire memberships and lazily accessing each row's group. Example:

```java
public record GroupMembershipView(
        UUID groupId, String groupCode, Instant joinedAt) {}
```

```java
List<GroupMembershipView> page = em.createQuery(
        """
        SELECT new demo.GroupMembershipView(
            m.group.id, m.group.code, m.joinedAt)
        FROM Membership m
        WHERE m.user.id = :userId
        ORDER BY m.joinedAt, m.id
        """,
        GroupMembershipView.class
    )
    .setParameter("userId", userId)
    .setMaxResults(100)
    .getResultList();
```

When this is a hot path, add an index compatible with `WHERE user_id` and `ORDER BY joined_at, id`, in addition to the unique index on the user/group pair.

## 13. Bulk INSERT/DELETE when the business only needs join-table changes

If operations mainly consist of batch permission grants or bulk unlinking, direct SQL/JDBC can be used. PostgreSQL example for a `membership` table with application-assigned UUIDs:

```sql
INSERT INTO membership (id, user_id, group_id, joined_at)
VALUES (:id, :user_id, :group_id, :joined_at)
ON CONFLICT (user_id, group_id) DO NOTHING;
```

`ON CONFLICT` is **PostgreSQL** syntax, not portable across all DBs. Place a `(user_id, group_id)` unique constraint so concurrent transactions inserting the same pair do not create duplicate records. `DO NOTHING` makes the operation idempotent at the link-row level, though it can mask data errors if the system must report that the link already existed; that decision belongs to business requirements.

Example bulk-deleting links of a group:

```sql
DELETE FROM membership
WHERE group_id = :group_id
  AND user_id IN (:user_ids);
```

`:user_ids` above denotes a bind list expanded by libraries like `NamedParameterJdbcTemplate`; never concatenate raw user-supplied strings into SQL. For very large ID sets, split batches according to driver/DB parameter limits or use a staging table and set-based SQL.

### What bulk SQL bypasses

Direct SQL can be efficient because it avoids constructing thousands of entities, yet it also **bypasses** several JPA mechanisms:

- Dirty checking of already-managed entities.
- Lifecycle callbacks like `@PreRemove` and `@PostRemove` on entities not operated on row-by-row via the ORM.
- Business checks residing in helpers or services if SQL is invoked independently.
- Optimistic locking `@Version` unless the SQL explicitly checks/updates version conditions.
- Synchronizing already-loaded collections in the current persistence context.

If you have loaded `user.groups` via JPA and then insert/delete via JDBC in the same transaction, the managed collection can become **stale**. Good design cleanly separates bulk paths and ORM paths into appropriate transactions/units of work; when forced to combine them, proactively `flush` pending JPA changes, then `clear` or reload when needed. `clear()` detaches **all** managed entities; never call it blindly while unflushed changes exist.

## 14. Bulk JPQL once `Membership` is an entity

With `Membership` as an entity, bulk JPQL can be used:

```java
int removed = em.createQuery(
        """
        DELETE FROM Membership m
        WHERE m.id IN :ids
        """
    )
    .setParameter("ids", membershipIds)
    .executeUpdate();
```

This must execute inside a transaction. Depending on ID volume and DB, split the list into appropriately sized batches. Before a bulk delete, account for pending JPA changes and existing managed state. Bulk JPQL does not run full lifecycle callbacks and version checks like per-object `em.remove(entity)`; **already-loaded entity state can become stale after a bulk operation**.

Conversely, with a pure `@ManyToMany` mapping, the join table **is not an entity**, so you cannot write JPQL `DELETE FROM user_group` as if `user_group` were an entity name. Direct manipulation of the join table requires native SQL/JDBC or switching to an association entity.

## 15. Indexes, query plans, and write limits

Evaluating many-to-many performance must consider both reads and writes:

| Requirement | Suggested index/design | Cost or trade-off |
|---|---|---|
| Check `(user_id, group_id)` | PK/UNIQUE `(user_id, group_id)` | Prevents duplicates, supports exact lookup |
| Fetch a user's groups | Index starting with `user_id` | Supports filtering; row volume still depends on paging |
| Fetch a group's members | Index starting with `group_id` | Extra index increases write cost and storage |
| Page by `joined_at` | Index `(user_id, joined_at, id)` on membership table | Must be maintained on INSERT/DELETE |
| Delete a very large group | Batch DELETE, check FKs and locks | One giant transaction can hold locks too long |
| Create links in bulk | JDBC batch, staging/merge/upsert per DB | Must protect uniqueness and idempotency |

**Indexes are not free**: every INSERT/DELETE on the join table must update associated indexes. Add an index only when a matching read workload exists and effectiveness has been verified via `EXPLAIN`/`EXPLAIN ANALYZE` and DB statistics.

### Beware of overly large transactions

Deleting 500,000 links in a single transaction can generate huge redo/undo logs, hold locks for a long time, and slow other tasks. Chunking can be considered, though splitting transactions changes atomicity: the system can observe **partially processed** state. Define clear completion criteria, retry mechanisms, and what data may be shown mid-process.

For example, batch-delete by ID keys or stable ID ranges, each batch in its own transaction, then mark the job complete. This suits background jobs that can resume after failures; for business flows requiring all-or-nothing atomicity, use a different strategy and accept the transaction cost.

## 16. Transactions, write contention, and consistency

Suppose two requests concurrently add a user to a group:

1. Request A checks and sees no link yet.
2. Request B also checks and sees no link yet.
3. Both attempt to INSERT.

Existence checks in Java do not solve race conditions. A **unique constraint** on `(user_id, group_id)` is the final barrier protecting data. After one transaction fails with a unique error, you normally must roll back and handle retry/response in a new transaction if the business permits.

### Is optimistic locking on the parent entity enough?

`@Version` on `UserAccount` does not automatically guarantee every join table change increments the version across all providers, mappings, or SQL paths. When permission-granting transactions have strict rules, evaluate concurrency policies directly: unique constraints, row locking, membership versioning, or appropriate DB locks/conditional updates.

### Deleting `UserAccount` or `AccessGroup` entities

Because the join table has FKs, deleting a user/group must handle link rows first or have appropriate `ON DELETE CASCADE`. Distinguish **deleting a link** from **deleting the target entity**: in many-to-many, a permission group may be used by thousands of users. Never cascade remove from a user to shared groups.

### Inverse collections can become stale after direct SQL

After a bulk change, an already-initialized `group.members` or `user.groups` may not reflect the DB until the context is reset/reloaded. Do not serialize or inspect stale collections and conclude the bulk transaction failed; equally, do not skip refreshing when the latest data must be returned.

## 17. Measuring performance systematically

Instead of blindly converting every `@ManyToMany` to JDBC, pinpoint which operations are actually slow and measure both approaches:

1. **Link counts:** distribution of groups per user—mean, p95/p99, extreme outliers; avoid testing only with 5–10 elements.
2. **SQL count:** trace N+1, collection-initialization SELECTs, and INSERT/DELETE statements emitted when mutating collections.
3. **Returned rows and columns:** check whether queries load entire entities when only IDs are needed.
4. **SQL execution plan:** inspect scans, joins, sorts, and indexes with appropriate DB tools.
5. **JVM resources:** heap, allocation rate, GC, persistence context lifetime, and managed entity count.
6. **Transactions:** duration, lock waits, deadlocks, rollbacks, and unique conflicts.
7. **Endpoint/job:** p50/p95/p99 latency, throughput, links processed per second, and error rate under load.
8. **Correctness:** after commit, do results have exact link counts, zero duplicates, and no stale collections in returned data?

Example of a grounded comparison plan:

| Approach | Task | What to monitor |
|---|---|---|
| `user.getGroups().contains(group)` | Check membership | SQL and number of rows initialized |
| JPQL `COUNT` by two IDs | Check membership | Query plan, indexes, and latency |
| `user.addGroup(group)` | Add one link | Pre-read/post-write SQL, heap, snapshot |
| `em.persist(new Membership(...))` | Add one link | Query count, FK/unique checks |
| JDBC batch insert | Add many links | Throughput, locks, round trips, duplicate errors |
| `JOIN FETCH` on user list | Display many groups | Joined row count, memory, pagination |

Run on the **same database engine, production-like data size and distribution, identical transaction boundaries, identical connection pool, and equivalent load**. The table above is a **measurement plan**, not a claim of measured numbers or performance rankings.

### Observability tools

In learning and development environments, enable JPA provider SQL logging with bind parameters when appropriate, while avoiding logging sensitive data. You can use Hibernate statistics, datasource proxies, APM, JDBC metrics, and DB query-plan tools. Hibernate SQL logs show statements; **they do not measure total network cost, CPU/GC, locks, or serialization**.

## 18. Decision matrix

| Scale and need | Option to consider | Reason |
|---|---|---|
| Small link sets, frequent domain-object manipulation | `@ManyToMany` with `Set` and bidirectional helpers | Clear model expression, minimal code |
| Only need counts or existence status | JPQL count/projection or SQL `EXISTS` | Avoids materializing entire collections |
| Paginating large lists | Link-based DTO query and matching indexes | Bounds returned rows and columns |
| Links have metadata, status, or own lifecycle | `Membership` association entity | Manages each link row as independent data |
| Batch adding/deleting tens of thousands of links | JDBC batch/native SQL, or link entity with controlled batching | Reduces collection-tracking overhead |
| Changes involve complex per-membership business rules | Association entity and transactional service | Keeps validation, events, and audit explicit |
| Bulk moving links while app also loads JPA graphs | Separate bulk paths and refresh/clear rules | Avoids stale persistence context state |

**There is no fixed threshold such as "above 1,000 links always drop `@ManyToMany`".** The decision depends on data distribution, operation frequency, ORM mapping, consistency requirements, and actual measurements.

## 19. Common misconceptions

**"`LAZY` guarantees a collection will never be over-loaded."** No. LAZY only defers loading; a single access can initialize the entire large set.

**"`Set.add` is O(1), so adding a relationship is also O(1)."** You cannot extrapolate ORM/DB cost from an in-memory `HashSet`. It may load the collection, take snapshots, and write SQL.

**"`JOIN FETCH` is always the best fix for N+1."** It can reduce round trips yet still produce huge joined row counts and break collection pagination.

**"A join table with no extra fields never needs its own entity."** For bulk updates or independent join-table queries at large scale, an association entity can still help even without business metadata.

**"Enabling batch size is enough."** Batching only improves round trips to a point; it does not fix wrong data scope, oversized collections, or uncontrolled transactions.

**"Removing from the inverse collection makes JPA delete the link row."** With `mappedBy`, changes on the owning side drive link mapping; keep both sides consistent if using a bidirectional model.

**"`CascadeType.REMOVE` cleans up all links safely."** Cascading remove to target entities in many-to-many can delete data shared across many places. Removing a link is different from deleting a group.

**"Checking link existence before insert prevents duplicates."** Not completely under concurrent transactions; unique constraints and error-handling policies are required.

## 20. Practice exercises

### Exercise 1 — Measuring queries when loading collections

Create 100 users, each with 1,000 groups in a test environment. Write two ways to get group count:

- Option A: load the user and call `user.getGroups().size()`.
- Option B: use JPQL `COUNT(g)`.

Observe SELECT count, rows read, duration, and allocated objects. Explain why you should not look at SQL statement count alone.

### Exercise 2 — Finding the cause of N+1

Build a page showing 50 users along with their group counts. Compare iterating `getGroups().size()` against an aggregated DTO query grouped by user ID. Use SQL logs or query statistics to measure round trips and returned rows.

### Exercise 3 — Avoiding invalid fetch join pagination

Write a `JOIN FETCH u.groups` query with `setMaxResults(20)`. Explain why 20 SQL rows do not equal 20 users with complete collections. Redesign using user ID pagination plus a query for the needed group data.

### Exercise 4 — Observing `Set` and `List` INSERT/DELETE behavior

Using the same schema, test a `Set` mapping and an appropriate `List` mapping for your provider. Add/remove a single element, enable SQL logging, and record SELECT/INSERT/DELETE/UPDATE counts. Do not guess results beforehand; note the provider version and mapping.

### Exercise 5 — Switching to an association entity

Create a `Membership` entity with `joinedAt` and a `(user_id, group_id)` unique constraint. Write a service to add a membership, query the first 100 memberships of a user, and delete a membership by ID. Explain the advantages when collections reach hundreds of thousands of elements.

### Exercise 6 — Bulk linking and idempotency

Given a list of 20,000 users to add to a new group, design a batch insert into the membership table, split into DB-appropriate batches, using a unique constraint and retry handling. Resend the same batch to verify link count does not increase.

### Exercise 7 — Inspecting stale state after bulk SQL

Load `user.groups` inside a persistence context. Then execute direct SQL via JDBC to add or remove a link in the same transaction. Observe the Java collection before and after refreshing the context. Explain the roles of `flush`, `clear`, and transactions.

### Exercise 8 — Designing bidirectional indexes

Given `user_group` with PK `(user_id, group_id)`, analyze a query fetching all users of a group. Propose a new index, inspect `EXPLAIN`, and evaluate read gains against index maintenance costs on writes.

## 21. Self-check questions

1. **Why can a `@ManyToMany(fetch = LAZY)` still consume a lot of RAM?** Because once initialized, the collection can load all links and related entities into the persistence context.
2. **Should `size()` be called on a 100,000-element collection to get a count?** Prefer an explicit count query, because `size()` SQL optimization is not portable.
3. **Which side is the owning side in the example?** `UserAccount.groups` with `@JoinTable`; `AccessGroup.members` is the inverse side with `mappedBy`.
4. **Why is collection fetch join combined with pagination dangerous?** One root entity can produce multiple SQL rows, so row limits do not reflect the count of complete entities/collections.
5. **When adding a link, is it guaranteed to issue only a single INSERT?** No. A SELECT to initialize the collection or extra tracking operations may run depending on provider/mapping.
6. **When does a `Membership` association entity make sense?** When link rows must be handled independently, carry metadata, require paginated queries, batching, or have separate permissions/lifecycles.
7. **Does bulk SQL automatically synchronize already-initialized JPA collections?** No. The persistence context can hold stale state; clear synchronization/transaction boundaries are needed.
8. **What is a unique constraint used for during batch inserts?** Preventing two transactions from creating duplicate link pairs even when Java performs existence checks.
9. **Does adding an index always make the system faster?** No. Indexes carry storage and update costs; measure based on workload.
10. **Is there a fixed link-count threshold to abandon `@ManyToMany`?** No. Measure actual set sizes, access patterns, SQL, and resource usage.

**Takeaway:** The cost of large many-to-many relationships comes from **the number of links loaded**, **the entity and collection graphs tracked**, **SQL statement/round-trip counts**, and **write volume against the join table**. `@ManyToMany` is very useful when operating on bounded sets. When you only need counts, existence checks, or a single page of data, query directly for that need. For very large link sets, bulk updates, or relationships with dedicated metadata, consider a **`Membership` association entity**, JDBC/bulk SQL, appropriate indexes, and well-designed transaction boundaries.
