# Spring Data Neo4j with @Node, @Relationship, and Identity

## 1. Problem Statement: How Are Java Objects Mapped to a Graph?

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java developers work with NoSQL models including MongoDB (document), Redis (key-value), Cassandra (wide-column), and Neo4j (graph). **Spring Data Neo4j (SDN)** provides a model for mapping Java objects to **nodes and relationships** in Neo4j, integrating repositories, Cypher, transactions, and Spring components.

Despite familiar annotations like `@Id` and the repository abstraction, Neo4j **is not JPA with renamed tables**. A Java object can represent a node; a reference field or collection can represent a **directed edge**; a separate class can hold relationship properties. More importantly, you must understand what constitutes a **stable domain identity**, what constitutes a Neo4j internal ID, and **which parts of the graph `save(...)` will modify**.

Our learning platform example contains:

```text
(:User {uid:'u-42', tenantId:'t-7', displayName:'An'})
  -[:FOLLOWS {followedAt: datetime(...)}]->
(:User {uid:'u-51', tenantId:'t-7', displayName:'Bình'})

(:User {uid:'u-51'})-[:AUTHORED]->(:Article {articleId:'a-9'})
(:Article {articleId:'a-9'})-[:TAGGED_WITH]->(:Topic {slug:'neo4j'})
```

The Java application needs to:

- Store User, Article, and Topic with business keys invariant across reads and writes.
- Represent `FOLLOWS`, `AUTHORED`, and `TAGGED_WITH` as directed relationship types.
- Store `followedAt` on the follow edge without **arbitrarily turning the edge into a node**.
- Read a user and required relationships while avoiding accidentally loading millions of neighbors.
- Delete or create a single edge without **rewriting the entire graph**.
- Maintain correctness when two requests create the same node/relationship, when queries find no data, or when retries happen after a timeout.

### 1.1. Learning Objectives

After this lesson, learners will be able to:

1. Explain the roles of `@Node`, `@Id`, `@GeneratedValue`, `@Property`, and `@Relationship`.
2. Distinguish **business ID**, **Neo4j internal ID**, **element ID**, and **relationship identity**.
3. Map a node with one-to-many relationships, `OUTGOING`/`INCOMING` directions, and collections.
4. Use `@RelationshipProperties`, `@TargetNode`, and `@RelationshipId` for edges carrying properties.
5. Design uniqueness constraints/indexes matching the schema and tenant scope.
6. Understand the loaded/saved graph boundary to avoid **unintended edge deletion or creation**.
7. Combine `Neo4jRepository`, `@Query`, `Neo4jClient`, and transactions for appropriate operations.
8. Write integration tests verifying **actual nodes, relationships, edge directions, and identities**, not only Java objects.

### 1.2. API Scope

Examples follow **modern Spring Data Neo4j** style (Spring Data Neo4j 6.x/7.x, Neo4j 5.x or compatible versions) and Java 17+. Specific constructors, auto-configuration, repository queries, additional annotations, and schema constraint capabilities may vary by version. Every project should verify its exact **Spring Boot – Spring Data Neo4j – Neo4j Java Driver – Neo4j Server** version matrix.

Do not mix guides from **legacy Neo4j-OGM** with modern Spring Data Neo4j: metadata, session lifecycles, and entity management mechanics have changed substantially. This lesson uses common types from `org.springframework.data.neo4j.core.schema`; do not apply JPA annotations `@Entity`/`@OneToMany` to map graphs.

## 2. From the Graph Model to the Object Model

Neo4j has three core primitives:

| Neo4j | Example | Java/SDN Equivalent |
|---|---|---|
| Node | `(:User {uid:'u-42'})` | Class annotated with `@Node("User")` |
| Label | `User`, `Article`, `Topic` | Entity label, specified via `@Node` |
| Node property | `uid`, `displayName` | Field/getter, optionally `@Property` |
| Relationship type | `FOLLOWS`, `AUTHORED` | Field annotated with `@Relationship(type=...)` |
| Relationship direction | `(a)-[:FOLLOWS]->(b)` | `Relationship.Direction.OUTGOING` from the owning entity |
| Relationship property | `followedAt`, `role` | Class with `@RelationshipProperties` and `@TargetNode` |
| Domain node ID | `uid = 'u-42'` | Application-assigned `@Id String uid` |
| Mapped relationship ID | Internal edge identity | `@RelationshipId` inside relationship properties |
| Constraint/index | `REQUIRE u.uid IS UNIQUE` | Schema-managed Cypher DDL; annotations do not replace migrations |

```mermaid
flowchart LR
    U1["User u-42"] -->|"FOLLOWS (followedAt)"| U2["User u-51"]
    U2 -->|AUTHORED| A["Article a-9"]
    A -->|TAGGED_WITH| T["Topic neo4j"]
```

**The connected structure stored in the graph does not equal the object shape a REST API should return.** For example, a User may author many articles while an endpoint only needs `displayName`; serializing the entity graph straight to JSON can produce oversized payloads, circular references, or leak out-of-contract properties.

### 2.1. Relationship Direction Is a Domain Decision

Definitions:

```cypher
(follower:User)-[:FOLLOWS]->(followed:User)
(author:User)-[:AUTHORED]->(article:Article)
(article:Article)-[:TAGGED_WITH]->(topic:Topic)
```

In Java, User's `following` field can use `OUTGOING`. A `followers` field (if needed) uses `INCOMING`. Both fields reference `User` yet **do not represent the same direction**. Never flip `INCOMING` merely because a property name resembles a bidirectional JPA association.

### 2.2. Define the Aggregate Before Writing Code

A user might follow thousands of accounts; a popular Topic can hold millions of articles. Never assume:

```text
User -> all followers -> all authors -> all articles -> all topics
```

is a sensible aggregate object to load/modify in one `save`. Define **operational boundaries**:

- Updating a User's name: needs only the User node's properties.
- Following a User: creates one directed edge and metadata.
- Finding two-hop recommendations: dedicated Cypher query, never loading the whole graph into Java.
- Changing an Article's Topics: updates the relevant relationship set while respecting existing edges.

Spring Data Neo4j is convenient for graphs with **clear load/save boundaries**. For arbitrary traversals or supernodes, prefer queries returning **DTOs/projections** over an entity carrying every relationship collection.

## 3. @Node and Application-Assigned Identity

A simple node entity:

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Property;

@Node("User")
public class UserNode {
    @Id
    private String uid;

    private String tenantId;

    @Property("display_name")
    private String displayName;

    protected UserNode() {
        // Constructor for mapping mechanisms where needed.
    }

    public UserNode(String uid, String tenantId, String displayName) {
        if (uid == null || uid.isBlank()
                || tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("Missing user identity");
        }
        this.uid = uid;
        this.tenantId = tenantId;
        this.displayName = displayName;
    }

    public String getUid() { return uid; }
    public String getTenantId() { return tenantId; }
    public String getDisplayName() { return displayName; }
}
```

Here `@Node("User")` declares the label, `@Id` marks the **Java property SDN treats as the entity ID**, and `@Property("display_name")` maps the stored Neo4j property name. When the application assigns `uid = 'u-42'` prior to saving, this is a **stable business ID**, not a Neo4j internal ID.

Expected representation:

```cypher
(:User {
    uid: 'u-42',
    tenantId: 't-7',
    display_name: 'An'
})
```

**Note:** Neo4j is a property graph store; declaring a Java class does not automatically enforce **database-level uniqueness**. If two concurrent requests try to create a User with the same `uid` without a constraint, duplicate data can appear (depending on write patterns/Cypher and concurrency). Enforce appropriate constraints and transactions.

### 3.1. Why Not Rely Implicitly on Class Names as Labels?

`@Node` does not name a collection like MongoDB; it defines the **label** used to match nodes. Renaming a Java class, label, or property field can cause existing Cypher queries and migrations to mismatch:

```cypher
MATCH (u:User {uid: $uid}) RETURN u;
```

If the database stores label `User` while a renamed class matches `Account`, repository queries can return empty as if "data disappeared." Fix the label explicitly in the annotation and manage schema migrations when changing it.

### 3.2. Never Return Entities Directly Over HTTP

APIs should use dedicated DTOs:

```java
record UserSummary(String uid, String displayName) {}

UserSummary toSummary(UserNode user) {
    return new UserSummary(
        user.getUid(), user.getDisplayName());
}
```

If the entity later gains `Set<UserNode> following`, Jackson can traverse deep into the graph, hitting cycles or leaking fields. Separating DTOs prevents unintended coupling between the **persistence contract** and the **HTTP contract**.

## 4. @Id, @GeneratedValue, and Identity Traps

In Spring Data Neo4j, **Java object identity** must not be conflated with Neo4j internal IDs.

### 4.1. Types of IDs to Distinguish

| Type | Example | Key Characteristic |
|---|---|---|
| **Business ID** assigned before save | `uid = 'u-42'`, `articleId = 'a-9'` | Stable for passing across APIs, events, caches, and other stores |
| **Application-generated UUID** | `uid = UUID.randomUUID().toString()` | Created prior to transaction; must be recorded and reused on retries |
| **Neo4j numeric internal ID** | Server-assigned node/relationship ID | Never use as business ID; subject to reuse/change across lifecycles |
| **Neo4j Element ID** | Engine-supplied string ID | Identifies elements per Neo4j version semantics; avoid treating as permanent business ID |
| **SDN Relationship ID** | `@RelationshipId` on relationship properties | Used for edge mapping; distinct from node IDs |
| **Cross-store ID** | `orderId` across MongoDB, Neo4j, Redis | Should be a well-defined logical key, never one store's internal ID |

### 4.2. @GeneratedValue Does Not Mean Permanent Business UUID

Spring Data Neo4j provides `@GeneratedValue` and version-supported ID generators, such as internal-ID or UUID generators. A pattern seen in projects:

```java
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("LegacyImport")
class LegacyImportNode {
    @Id
    @GeneratedValue
    private Long id;

    private String source;
}
```

This snippet **only illustrates automatic ID generation at the mapping layer**; it is not a recommendation to use internal IDs as primary business keys. In recent Neo4j/SDN versions, evaluate internal ID and element ID mechanics against supported APIs; never store or emit internal IDs over a message bus as immutable identity.

A more controllable approach for multi-store systems is **generating a stable UUID prior to writing**:

```java
import java.util.UUID;

String uid = UUID.randomUUID().toString(); // Generated once only.
UserNode user = new UserNode(uid, "t-7", "An");
// If retrying the same create command, reuse the recorded uid;
// never call randomUUID() a second time.
```

`@GeneratedValue` is unnecessary when the application supplies the ID. When using SDN-managed UUID generators, verify the exact generator class and mapping in your **library version**; illustrative code should not rely on generator names that may shift across versions.

### 4.3. Multi-tenancy and Composite Business Keys

In many systems, `userId` is unique only **within a tenant**—for example, both tenant A and tenant B have `userId='42'`. Meanwhile, `@Id` typically binds to **a single class property**, rather than natively expressing a two-field composite identity like JPA `@EmbeddedId`.

Two common approaches:

1. Use a **global UID** as `@Id` and store `tenantId + externalUserId` as business properties, backed by a unique constraint on that pair.
2. Use an **application ID constructed from the tenant+externalUserId tuple** via collision-free encoding in a single ID property, while still keeping the separate business fields for querying.

Example indexes protecting domain keys:

```cypher
CREATE CONSTRAINT user_uid_unique IF NOT EXISTS
FOR (u:User)
REQUIRE u.uid IS UNIQUE;

CREATE CONSTRAINT user_tenant_external_unique IF NOT EXISTS
FOR (u:User)
REQUIRE (u.tenantId, u.externalUserId) IS UNIQUE;
```

The second constraint applies only when the graph actually holds `externalUserId`; the minimal `UserNode` in Section 3 omitted that field. When implementing multi-tenancy, add it to the model/schema and migrate synchronously. Never declare constraints for properties the application does not populate expecting tenant scoping to appear automatically.

### 4.4. Retries Must Never Change the Business ID

Suppose Java sends a CREATE User write to Neo4j and the response drops before the caller receives it:

```text
T1  Application generates uid = 9f... and calls save.
T2  Neo4j may have committed the user.
T3  Network timeout.
T4  Application generates a new UUID and retries -> duplicate user.
```

To prevent duplicates:

- Generate stable IDs **per logical command**, not per execution attempt.
- Keep payload fingerprints/operation IDs when reuse detection is needed.
- Enforce uniqueness constraints on business keys.
- On ambiguous timeouts, read back state by key before deciding to create a new record.
- Never treat `MERGE` as end-to-end exactly-once when side effects span external systems.

## 5. @Relationship: Mapping Directed Edges

Unlike JPA, an SDN relationship field is not merely a foreign key. It represents a **typed, directed edge pattern** in the graph. Let us extend `UserNode` from Section 3 to track followed users.

### 5.1. Outbound Edges from User

Add the following field to `UserNode` from Section 3:

```java
import java.util.HashSet;
import java.util.Set;
import org.springframework.data.neo4j.core.schema.Relationship;

@Relationship(
    type = "FOLLOWS",
    direction = Relationship.Direction.OUTGOING
)
private Set<UserNode> following = new HashSet<>();
```

When `u42.following` contains `u51`, the stored relationship direction is:

```cypher
(:User {uid:'u-42'})-[:FOLLOWS]->(:User {uid:'u-51'})
```

`OUTGOING` runs **from the node declaring the field** (`u-42`) toward the referenced node (`u-51`). Java field name `following` belongs to the object model, while Neo4j stores relationship type `FOLLOWS` from `type = ...`. Renaming the Java field does not require changing the relationship type.

### 5.2. Incoming Is the Relationship Viewed from the Opposite End

If a use case needs to see who follows a user, you can define:

```java
@Relationship(
    type = "FOLLOWS",
    direction = Relationship.Direction.INCOMING
)
private Set<UserNode> followers = new HashSet<>();
```

This matches:

```cypher
(follower:User)-[:FOLLOWS]->(thisUser:User)
```

It is **not mandatory** to map both `following` and `followers` on the same class. Doing so can balloon the bidirectional object graph, create JSON serialization cycles, and complicate saves. Prefer mapping only relationships the aggregate genuinely needs, querying the opposite direction via repository/Cypher DTO projections.

### 5.3. Direction Does Not Depend on Field Names

| Field on User | Annotation | Neo4j Pattern |
|---|---|---|
| `following` | `OUTGOING, "FOLLOWS"` | `(thisUser)-[:FOLLOWS]->(other)` |
| `followers` | `INCOMING, "FOLLOWS"` | `(other)-[:FOLLOWS]->(thisUser)` |
| `authoredArticles` | `OUTGOING, "AUTHORED"` | `(thisUser)-[:AUTHORED]->(article)` |
| `taggedArticles` on Topic | `INCOMING, "TAGGED_WITH"` | `(article)-[:TAGGED_WITH]->(thisTopic)` |

Changing relationship direction in the graph schema requires updating **Cypher queries, annotations, data migrations, and tests**. Changing `"incoming/outgoing"` in Java alone will not flip existing edges in Neo4j.

### 5.4. One-to-One and One-to-Many Relationships

SDN can map single-target fields or target collections:

```java
// One specific author profile (when business rules allow at most one edge).
@Relationship(type = "HAS_PROFILE")
private ProfileNode profile;

// Multiple topics belonging to an article.
@Relationship(type = "TAGGED_WITH")
private Set<TopicNode> topics = new HashSet<>();
```

These are **illustrative fields added to their respective entities**, not standalone complete classes. A single Java reference field does not create a **database uniqueness constraint** restricting a source to one edge of that type; if another writer creates a second edge via Cypher, the graph holds multiple relationships that a single-valued Java field cannot express. Enforce invariants at write paths and transactions.

Likewise, `Set<TopicNode>` does not guarantee uniqueness by business identity if `equals/hashCode` are broken or two entity instances represent the same node. Database constraints, identity rules, and collection management must align.

### 5.5. Relationships That Need Not Be Mapped onto Entities

Suppose an API finds friend suggestions within three hops:

```cypher
MATCH (u:User {uid: $uid})
MATCH p = (u)-[:FOLLOWS*1..3]->(candidate:User)
WHERE candidate.tenantId = $tenantId
  AND all(n IN nodes(p) WHERE n.tenantId = $tenantId)
RETURN candidate.uid AS uid, min(length(p)) AS hopCount
ORDER BY hopCount ASC, uid ASC
LIMIT $limit;
```

You do not need `Set<UserNode> following` to **load three layers of User objects into RAM** just to compute recommendations. A direct query returning `uid/hopCount` has clearer bounds, projections, and performance. Neo4j executes graph queries at the database; SDN entities do not replace Cypher for conditional traversals.

## 6. @RelationshipProperties, @TargetNode, and @RelationshipId

An edge can carry business attributes. For example:

```cypher
(:User {uid:'u-42'})
  -[:FOLLOWS {
      followedAt: datetime('2026-11-29T08:30:00Z'),
      notificationLevel: 'ALL'
    }]->
(:User {uid:'u-51'})
```

Declaring `Set<UserNode> following` suffices to represent **edge existence**, whereas reading/writing edge properties like `followedAt` and `notificationLevel` calls for a relationship-properties class.

### 6.1. Defining a Relationship Properties Class

```java
import java.time.ZonedDateTime;
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.RelationshipId;
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;

@RelationshipProperties
public class FollowLink {
    @RelationshipId
    @GeneratedValue
    private Long id;

    @TargetNode
    private UserNode followed;

    private ZonedDateTime followedAt;

    private String notificationLevel;

    protected FollowLink() {}

    public FollowLink(
            UserNode followed,
            ZonedDateTime followedAt,
            String notificationLevel) {
        if (followed == null) {
            throw new IllegalArgumentException("Target user required");
        }
        this.followed = followed;
        this.followedAt = followedAt;
        this.notificationLevel = notificationLevel;
    }

    public UserNode getFollowed() { return followed; }
    public ZonedDateTime getFollowedAt() { return followedAt; }
    public String getNotificationLevel() { return notificationLevel; }
}
```

Meaning:

- `@RelationshipProperties`: class holding data of an **edge**, not an independent `@Node`.
- `@TargetNode`: specifies the target node the relationship points to.
- `@RelationshipId`: holds SDN's mapping identity for a persisted relationship; commonly paired with `@GeneratedValue` per supported mapping.
- Remaining fields like `followedAt` and `notificationLevel`: relationship properties.
- `Long id` here is a **mapping ID for the edge** and should not be exposed as a durable API/event ID. For edges needing a durable business identity, see Section 9.

**Watch your imports:** `@RelationshipId` is not a node's `@Id`. Never annotate `FollowLink` with `@Node` just to give it an ID; if the relationship genuinely has an independent lifecycle, evaluate a **reified relationship** (intermediate node) as a deliberate domain decision.

### 6.2. Changing the Relationship Field on the Source

On `UserNode`, use **one of the two representations**, never two overlapping `FOLLOWS OUTGOING` fields:

**Variant A — no edge properties needed:**

```java
@Relationship(type = "FOLLOWS", direction = Relationship.Direction.OUTGOING)
private Set<UserNode> following = new HashSet<>();
```

**Variant B — edge properties needed:**

```java
@Relationship(type = "FOLLOWS", direction = Relationship.Direction.OUTGOING)
private Set<FollowLink> following = new HashSet<>();
```

In Variant B, each `FollowLink` holds `@TargetNode UserNode` and its own properties. When saving the graph, the relationship stores those properties. **Never place both A and B on the same entity** to avoid unmanaged dual mappings for the same relationship type.

### 6.3. A Relationship Class Does Not Hold the Source Node

`FollowLink` has `@TargetNode followed`, while **the edge source is the `UserNode` owning the `following` field**. Hence:

```text
UserNode(u-42).following contains FollowLink(target=u-51)
    => (u-42)-[:FOLLOWS { ... }]->(u-51)
```

Do not add an analogous `@SourceNode` to the relationship class; SDN's mapping model resolves the source from the `@Relationship` owner entity.

### 6.4. Multiple Relationships with the Same Type and Target

Structurally, Neo4j permits multiple relationships of the same type between the same two endpoints. For example, two `FOLLOWS` edges from `u-42` to `u-51` can exist if a writer runs `CREATE` twice. If the domain specifies **one user can follow another user at most once**, you must:

1. Define the relationship's business identity, e.g., `(tenantId, followerUid, followedUid)`.
2. Ensure nodes have unique business IDs.
3. Choose suitable `MERGE`/transaction patterns when creating edges; guard against races and consider relationship property constraints if your Neo4j edition/version supports them.
4. Write integration tests with concurrent requests and duplicate retries.

`@RelationshipId` serves **mapping of a persisted edge**, not preventing duplicate semantic `FOLLOWS` edges. Never use internal IDs to detect "A already followed B" on retries.

### 6.5. When Should an Intermediate Node Be Used?

If the relationship has history, workflow states, multiple actors, or needs incoming/outgoing edges of its own, an intermediate node with its own business ID can fit:

```text
(:User)-[:MADE_REQUEST]->(:FollowRequest {requestId, state, createdAt})
(:FollowRequest)-[:TARGETS]->(:User)
```

However, this adds nodes and hops, changing queries, indexes, and lifecycles. For simple `FOLLOWS` with `followedAt`, `@RelationshipProperties` is usually the natural fit.

## 7. Relationship Collections and Graph Lifecycle on Save

A major difference from updating a single MongoDB document by ID is that **SDN may synchronize the aggregate graph's mapped relationships** when calling repository `save(...)`. Mapped relationships, loaded/unloaded state, and how SDN generates save queries all affect what actually gets written.

### 7.1. A Relationship List Is Not "Just a JSON Field"

Example:

```java
UserNode user = repository.findById("u-42").orElseThrow();
// Suppose repository loaded an aggregate whose following
// collection was fully mapped per active query/metadata.
user.getFollowing().clear();
repository.save(user);
```

This is an **illustrative example**: `getFollowing()` exists only if the entity defines the corresponding field/accessor from Section 5 or 6. When a collection represents SDN-managed relationships, clearing it and calling `save` **can delete the corresponding edges in the graph**. Never treat this as "merely modifying a temporary Java collection."

Risk is especially high when:

- A custom `@Query` loads only a **subset** of relationships.
- An API loads the first 10 followers via pagination and saves the entity as if it were the "full state."
- An entity is constructed from an HTTP DTO holding only `uid` and a few properties, then passed to `save`.
- Two requests load the same graph, each edits a different edge subset, and both save stale snapshots.

**Exact semantics** (which edges are loaded, retained, deleted, or preserved) depend on SDN version, mapping context, and query path, so **test against a real database**. The safe rule is **never use a partially loaded entity to overwrite whole-graph state**.

### 7.2. Updating One Property Differs from Saving the Whole Aggregate

To change only display name, use a **targeted Cypher update**:

```cypher
MATCH (u:User {uid: $uid, tenantId: $tenantId})
SET u.display_name = $displayName
RETURN u.uid AS uid;
```

This touches only the target node property without traversing or syncing `FOLLOWS`. It is the right choice when aggregates have many relationships or paginated reads.

Comparison:

| Situation | Common Approach to Consider |
|---|---|
| Creating a small User with no relationships yet | Repository `save` with stable business ID |
| Changing one User property | Targeted Cypher or repository-appropriate update |
| Creating one FOLLOWS relationship | Targeted Cypher with source/target lookup and idempotency rules |
| Updating a property on one edge | Match the exact relationship by business identity and `SET r.property` |
| Saving a small fully loaded aggregate | Repository `save` may fit |
| Graph with thousands/millions of relationships | Never serialize/load/save the full graph; use bounded queries |

### 7.3. Spring Data Neo4j Is Not Identical to JPA Dirty Checking

Do not apply JPA habits mechanically:

```text
JPA: managed entity + mutate field + flush at commit.
Neo4j SDN: object graph + mapping/save queries per SDN API.
```

SDN has its own persistence mapping/state rather than Hibernate's dirty-checking persistence context. Know **exactly which calls write to the database**, transaction lifecycles, and generated queries. Never assume "mutating a Java object field inside a transaction saves automatically" without invoking the proper persistence call.

### 7.4. Cycles When Mapping Bidirectional Relationships

Graphs can contain cycles:

```text
u-42 -> u-51 -> u-90 -> u-42
```

If every `UserNode` holds both `following` and `followers`, automatic serialization or debugging (such as Lombok `@Data` generating `toString`/`equals`/`hashCode` across all fields) can hit infinite recursion or trigger unexpectedly deep saves.

Prefer:

- Basing entity `equals`/`hashCode` on immutable assigned IDs without dereferencing relationship collections.
- Omitting relationship collections from `toString()`.
- Returning DTOs from APIs rather than exposing entities directly.
- Mapping only necessary fields and querying other directions separately.
- Testing load/save on cyclic graphs, high-edge-count graphs, and supernodes.

## 8. Neo4jRepository: Reading and Writing Entities by Key

Spring Data Neo4j provides a repository abstraction for CRUD and derived query methods. It is a good starting point for **entities with small, well-bounded access scopes**, not a complete replacement for Cypher.

### 8.1. Defining a Repository

```java
import java.util.Optional;
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface UserRepository extends Neo4jRepository<UserNode, String> {

    Optional<UserNode> findByUidAndTenantId(
        String uid, String tenantId);
}
```

Here:

- `UserNode` is the entity annotated with `@Node("User")`.
- `String` is the **Java type of the `@Id` property**, not an internal ID type.
- `findById("u-42")` looks up by mapped entity ID.
- Derived method `findByUidAndTenantId` expresses a two-property predicate lookup; performance depends on constraints/indexes and mapping.

With a global business ID, `findById` suits internal administrative operations yet **is insufficient for multi-tenant authorization**. Multi-tenant APIs still need to verify the user belongs to the authorized tenant, e.g., via `findByUidAndTenantId` and principal checks at the application layer.

### 8.2. Creating a User with a Pre-assigned ID

```java
import java.util.UUID;

String uid = UUID.randomUUID().toString();
UserNode entity = new UserNode(uid, tenantId, "An");
UserNode saved = userRepository.save(entity);

if (!uid.equals(saved.getUid())) {
    throw new IllegalStateException("Unexpected identity change");
}
```

The application assigns the ID **before calling save** and must preserve that ID across retries of the logical request. In systems with idempotency keys, the ID can be generated once on command intake and stored with the command ID.

`save(entity)` persists **the entity graph according to active mapping**; it is not a harmless `INSERT IGNORE` nor inherently "create-only if absent." Uniqueness constraints, business state, and concurrent writes still require explicit design.

### 8.3. Repositories May Load Mapped Relationships Too

When `UserNode` declares `following`, SDN queries/mappers may fetch and populate relationships depending on the query, depth/pattern, and configuration. Never assume:

```java
UserNode user = repository.findById(uid).orElseThrow();
```

always fetches strictly one isolated node, nor always fetches **every** edge in the graph. Behavior depends on the repository query, metadata, SDN version, and mapping traversal. For users with many followers or cyclic graphs, inspect generated queries/metrics and consider separate read models.

### 8.4. Derived Queries Are Only a Convenience Layer

Simple lookups like finding a User by `uid` or Article by `articleId` fit derived method names. However, for:

- Finding two/three-hop friends.
- Computing shortest paths.
- Filtering permissions across full paths.
- Counting relationships within timestamp ranges.
- Returning top-N articles by relationship weight/score.

explicit Cypher is clearer and easier to `PROFILE`. **Never pull the whole graph into Java and filter in memory** just to avoid writing `@Query`.

## 9. @Query and the Role of Identity in Cypher

Repositories can use `@Query` for clear graph patterns. Crucially, **node identity in Neo4j remains the business key/constraint**, not internal IDs or row positions.

### 9.1. Querying a Node Scoped by Tenant

```java
import java.util.Optional;
import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface UserLookupRepository
        extends Neo4jRepository<UserNode, String> {

    @Query("""
        MATCH (u:User {uid: $uid, tenantId: $tenantId})
        RETURN u
        """)
    Optional<UserNode> findNode(
        @Param("uid") String uid,
        @Param("tenantId") String tenantId);
}
```

This example **returns only node `u`**, without relationship columns. If `UserNode` has a `following` field, the mapped entity may **not reflect existing FOLLOWS edges**. Never take an entity returned by a node-only query and call `save` to "update one field" without verifying its effect on relationships.

### 9.2. Reading Followed User IDs

When only IDs are needed, a projection query cuts mapping overhead:

```cypher
MATCH (u:User {uid: $uid, tenantId: $tenantId})
MATCH (u)-[:FOLLOWS]->(v:User)
WHERE v.tenantId = $tenantId
RETURN v.uid AS followedUid
ORDER BY followedUid
LIMIT $limit;
```

This avoids constructing `UserNode` instances for each `v` or loading `following` on the root aggregate. When mapping into repository DTOs/projections, **column shapes and aliases must match** what your SDN version expects.

Always parameterize `uid`, `tenantId`, and `limit`. Never concatenate raw user input into Cypher strings, especially for IDs, names, or search terms.

### 9.3. Reading Relationships with Properties

```cypher
MATCH (u:User {uid: $uid, tenantId: $tenantId})
MATCH (u)-[r:FOLLOWS]->(v:User)
WHERE v.tenantId = $tenantId
RETURN v.uid AS followedUid,
       r.followedAt AS followedAt,
       r.notificationLevel AS notificationLevel
ORDER BY followedUid
LIMIT $limit;
```

For read-only list APIs, return a **DTO** rather than `FollowLink` domain objects. Relationship properties classes shine when saving/loading aggregates needing edge fields; direct query projections are lighter for display lists.

### 9.4. Never Use Internal IDs as Cross-Service Keys

Cypher provides functions for Neo4j internal/element IDs, yet they are not permanent business keys:

```cypher
// A business request should look up by a constrained property.
MATCH (u:User {uid: $uid})
RETURN u.uid AS uid;
```

In systems combining MongoDB `orderId`, Redis cache keys, and Cassandra event identities, **pass business IDs** between services. Storing `id(u)`/`elementId(u)` as a long-term external foreign key risks breakage across deletes/recreates, restores, or upgrades. Internal IDs are useful within driver/query internals, not as domain identity.

## 10. Neo4jClient: Targeted Cypher Instead of Saving the Whole Graph

Spring Data Neo4j offers `Neo4jClient` for executing Cypher in Spring style with mapping and transaction integration. It fits when you want to **touch one exact node or relationship** where repository aggregate saves are overly broad.

### 10.1. Updating User Name Without Touching Edges

```java
import org.springframework.data.neo4j.core.Neo4jClient;

final class UserNameWriter {
    private final Neo4jClient neo4jClient;

    UserNameWriter(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    void rename(String tenantId, String uid, String displayName) {
        if (displayName == null || displayName.isBlank()) {
            throw new IllegalArgumentException("Display name required");
        }

        neo4jClient.query("""
            MATCH (u:User {uid: $uid, tenantId: $tenantId})
            SET u.display_name = $displayName
            """)
            .bind(uid).to("uid")
            .bind(tenantId).to("tenantId")
            .bind(displayName).to("displayName")
            .run();
    }
}
```

This updates **one node property** without deleting or rewriting relationships. However, when `MATCH` finds no User, the query modifies nothing; **never mistake silent execution for having updated one node** when the API must distinguish not-found. You can return the matched count:

```cypher
MATCH (u:User {uid: $uid, tenantId: $tenantId})
SET u.display_name = $displayName
RETURN count(u) AS updatedCount;
```

and assert `updatedCount == 1` in Java. For authorization, verify tenant/ownership before and during the update rather than letting callers pass arbitrary UIDs.

### 10.2. Creating One Directed FOLLOWS Edge

```cypher
MATCH (from:User {uid: $fromUid, tenantId: $tenantId})
MATCH (to:User {uid: $toUid, tenantId: $tenantId})
WHERE from <> to
MERGE (from)-[r:FOLLOWS]->(to)
ON CREATE SET r.followedAt = datetime($followedAt),
              r.notificationLevel = 'ALL'
RETURN from.uid AS fromUid, to.uid AS toUid;
```

Strengths of this query:

- Matches both endpoints by **business key** within the same tenant first.
- Never silently creates User nodes when UIDs do not exist.
- `WHERE from <> to` rejects self-follows if disallowed by the domain.
- `MERGE` expresses intent not to create another edge if the pattern exists.
- `ON CREATE` sets metadata only when newly created, avoiding overwriting `followedAt` on retries.

Limitation: **MERGE does not guarantee uniqueness under every race** when concurrent writers run without appropriate constraints/locking. Test concurrency, enforce node uniqueness, apply transaction/idempotency rules by business key, and consider relationship key constraints if your Neo4j edition/version supports them.

### 10.3. Deleting One Edge Without Deleting Nodes

```cypher
MATCH (from:User {uid: $fromUid, tenantId: $tenantId})
MATCH (to:User {uid: $toUid, tenantId: $tenantId})
MATCH (from)-[r:FOLLOWS]->(to)
DELETE r
RETURN count(r) AS removed;
```

`DELETE r` deletes **matched relationships only**, preserving both User nodes. If duplicate `FOLLOWS` edges exist between those two endpoints, this deletes all of them; decide by policy whether unfollow removes all edges or targets a specifically identified relationship.

When "unfollow" must be idempotent, finding zero edges may mean the target state already holds, though you must still separate **User does not exist** from **caller lacks permission** per security contract.

### 10.4. Returning DTOs from Neo4jClient

```java
import java.util.Collection;
import org.springframework.data.neo4j.core.Neo4jClient;

record FollowedUser(String uid, String displayName) {}

final class FollowedUserReader {
    private final Neo4jClient client;

    FollowedUserReader(Neo4jClient client) {
        this.client = client;
    }

    Collection<FollowedUser> findFollowing(
            String tenantId, String uid, long limit) {
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("Invalid limit");
        }
        return client.query("""
            MATCH (u:User {uid: $uid, tenantId: $tenantId})
            MATCH (u)-[:FOLLOWS]->(v:User)
            WHERE v.tenantId = $tenantId
            RETURN v.uid AS uid, v.display_name AS displayName
            ORDER BY uid
            LIMIT $limit
            """)
            .bind(uid).to("uid")
            .bind(tenantId).to("tenantId")
            .bind(limit).to("limit")
            .fetchAs(FollowedUser.class)
            .mappedBy((typeSystem, record) ->
                new FollowedUser(
                    record.get("uid").asString(),
                    record.get("displayName").isNull()
                        ? null
                        : record.get("displayName").asString()))
            .all();
    }
}
```

This maps columns straight to small DTOs without loading `Set<UserNode>` or returning raw `Node` values. Match `Neo4jClient` method/callback signatures to your project's Spring Data Neo4j version; the example shows the imperative stack, not reactive APIs.

### 10.5. Warning Against Mixing Repository Save and Targeted Updates

A transaction/service might:

1. Load a User and relationships.
2. Run direct Cypher to update properties/edges.
3. Call `userRepository.save(user)` with the object loaded **before step 2**.

This risks **overwriting newer state with stale state** or re-syncing relationship collections to an old snapshot. Assign clear ownership per command and enforce versioning/concurrency. If two APIs must combine in one transaction, reload or guard state conditionally.

## 11. Transactions, Optimistic Locking, and Uncertain Outcomes

Neo4j supports transactions for graph operations within the deployed database/topology. Spring Data Neo4j integrates with Spring transaction management so Neo4j writes share a unit of work.

### 11.1. Scoping @Transactional Properly

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.data.neo4j.core.Neo4jClient;

@Service
public class FollowService {
    private final Neo4jClient neo4jClient;

    public FollowService(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    @Transactional
    public boolean follow(
            String tenantId,
            String fromUid,
            String toUid,
            String followedAtIso) {
        if (fromUid.equals(toUid)) {
            throw new IllegalArgumentException("Cannot follow oneself");
        }

        return neo4jClient.query("""
            MATCH (from:User {uid: $fromUid, tenantId: $tenantId})
            MATCH (to:User {uid: $toUid, tenantId: $tenantId})
            WHERE from <> to
            MERGE (from)-[r:FOLLOWS]->(to)
            ON CREATE SET r.followedAt = datetime($followedAt)
            RETURN count(r) AS matched
            """)
            .bind(fromUid).to("fromUid")
            .bind(toUid).to("toUid")
            .bind(tenantId).to("tenantId")
            .bind(followedAtIso).to("followedAt")
            .fetchAs(Boolean.class)
            .mappedBy((typeSystem, record) ->
                record.get("matched").asLong() == 1L)
            .one()
            .orElse(false);
    }
}
```

This transaction **covers Neo4j only**. It assumes IDs and tenant are validated/authorized prior to the service call. `true` means pattern match/merge succeeded at transaction time, not that an email notification or MongoDB record outside Neo4j also wrote.

When `false`, distinguish missing source, missing target, and unauthorized caller per policy. Never leak "User B exists in another tenant" to an unauthorized caller.

### 11.2. Read-Only Transactions

```java
import org.springframework.transaction.annotation.Transactional;

@Transactional(readOnly = true)
public UserSummary readSummary(String tenantId, String uid) {
    UserNode user = userRepository
        .findByUidAndTenantId(uid, tenantId)
        .orElseThrow(() -> new IllegalArgumentException("User not found"));
    return new UserSummary(user.getUid(), user.getDisplayName());
}
```

This illustrative method belongs inside a Spring service with `userRepository` injected. `readOnly=true` signals read-only intent to transaction infrastructure as supported by the framework; never use it instead of database authorization or heavy-query guards.

### 11.3. Optimistic Locking with @Version

When two requests load the same User and update display name, **lost updates** can occur:

```text
T1  A reads name='An', version=4.
T2  B reads name='An', version=4.
T3  A changes name='Anh', saves version=5.
T4  B changes name='Bình', overwrites without checking version.
```

Spring Data supports optimistic locking on supported entities/versions via annotations like:

```java
import org.springframework.data.annotation.Version;

// Add to UserNode when supported by your SDN version:
@Version
private Long version;
```

With SDN-managed repository saves, the version field is checked/incremented per the framework's optimistic locking mechanism; writing against an old version raises a conflict rather than succeeding silently. **Verify API and behavior in your SDN version**; never assume `@Version` guards every write path automatically.

Crucially:

- If **direct Cypher** runs `SET u.display_name = ...` without checking version, it can **bypass repository optimistic locking**.
- If another writer omits updating version, stored versions can fall behind mutations.
- Optimistic locking on one User does not guard invariants across multiple Users, Articles, or external side effects outside Neo4j.
- Versioning is a **concurrency control mechanism**, not an option "to make queries faster."

### 11.4. Conditional Update with Version in Cypher

When a **targeted update** still needs concurrency protection:

```cypher
MATCH (u:User {uid: $uid, tenantId: $tenantId})
WHERE u.version = $expectedVersion
SET u.display_name = $displayName,
    u.version = u.version + 1
RETURN u.uid AS uid, u.version AS newVersion;
```

If zero rows return, either the User does not exist or the version mismatched. Re-read/reconcile to return `NOT_FOUND` or `CONFLICT` appropriately rather than retrying infinitely with stale business intent.

**Apply this pattern only when the version property is managed consistently across all writers.** If SDN uses a specific property name or `@Version` convention, align with it. Correctness breaks if one path increments `u.version` while another updates the node without updating version.

### 11.5. Timeout After Commit and Idempotency

Suppose Neo4j commits a relationship, yet the Java client times out before receiving the ACK:

```text
T1  Java sends FOLLOW(from=u-42,to=u-51,requestId=R42).
T2  Neo4j may have committed FOLLOWS.
T3  Response is lost due to network failure.
T4  Java resends R42.
```

The application **must not conclude "timeout means the edge was not written."** Idempotent operations need stable business keys, proper MATCH/MERGE patterns, constraints, and state lookups. When external side effects exist (notifications, audits, events), use receipts/outbox or deduplicated workflow IDs.

Transaction callbacks retried by the driver/framework can **execute multiple times**; strictly avoid sending emails, calling payment APIs, or incrementing non-idempotent Redis counters **inside retryable callbacks**.

### 11.6. Neo4j Transactions Do Not Cover Other NoSQL Stores

A Spring method running:

```text
Neo4j: MERGE relationship
MongoDB: save Order
Redis: SET cache
Cassandra: INSERT audit event
```

does not automatically form a **distributed ACID transaction** just because of `@Transactional`. The selected transaction manager normally manages one resource; coordinating multiple stores requires orchestration, outbox/sagas, idempotent consumers, and reconciliation anchored at the proper source of truth.

## 12. Uniqueness Constraints and Database-Level Identity

Annotations describe mapping in Java. **Neo4j constraints protect data when multiple writers or direct non-SDN access exist.**

### 12.1. Node Identity Constraints

When global UIDs are stored on User:

```cypher
CREATE CONSTRAINT user_uid_unique IF NOT EXISTS
FOR (u:User)
REQUIRE u.uid IS UNIQUE;
```

For Article and Topic:

```cypher
CREATE CONSTRAINT article_id_unique IF NOT EXISTS
FOR (a:Article)
REQUIRE a.articleId IS UNIQUE;

CREATE CONSTRAINT topic_tenant_slug_unique IF NOT EXISTS
FOR (t:Topic)
REQUIRE (t.tenantId, t.slug) IS UNIQUE;
```

Constraints enforce database uniqueness and provide backing indexes for lookups, yet they **do not guarantee property presence** if properties may be null/omitted. When identity properties must always exist, use existence or node-key constraints supported by your Neo4j edition/version alongside validation.

### 12.2. Why Is Uniqueness Essential with MERGE?

Consider two requests:

```cypher
MERGE (u:User {uid: 'u-42'})
ON CREATE SET u.tenantId = 't-7';
```

Without a uniqueness constraint, concurrent writes or `CREATE` paths can produce multiple nodes sharing the same business UID. `MERGE` **is not a substitute for a unique constraint**. With the constraint in place, a race produces a **conflict/error on one writer**, which must be classified and handled rather than pretending both created distinct identities.

A common anti-fix—"if two nodes are found, take the first"—turns inconsistency into unpredictable behavior and can attach relationships to the wrong node.

### 12.3. Relationship Identity Differs from Node Identity

A graph:

```cypher
(u1)-[r1:FOLLOWS]->(u2)
(u1)-[r2:FOLLOWS]->(u2)
```

can hold two distinct relationships with identical endpoints and type. `@RelationshipId` in `FollowLink` lets SDN identify one mapped edge, **not automatically forbid `r1` and `r2` from coexisting**.

If business rules dictate "at most one relationship per follower–followed pair," options include:

1. Enforcing uniqueness constraints on endpoint node identities.
2. Using clear transaction/`MERGE` patterns tested under concurrency and retries.
3. Adding a relationship key like `followKey` with a relationship uniqueness constraint when supported by your Neo4j edition/version.
4. Cleaning/migrating existing duplicate edges; new constraints do not automatically clean legacy duplicates.

### 12.4. When an Edge Needs Its Own Business ID

An event might reference "membership relationship M42," needing a durable identity across Kafka, Cassandra, and Neo4j. **Never use the internal relationship ID** in events. Instead:

- Store a `membershipId = 'M42'` property on the relationship and enforce uniqueness where supported.
- Or model membership as a node `(:Membership {membershipId:'M42'})` if its lifecycle, states, audit history, and extra edges make it an independent aggregate.

Decide from domain requirements rather than giving every edge a business ID or turning every relationship with properties into a node.

## 13. Property Mapping: Data Types and What Is Not a Document

Neo4j's property model differs from MongoDB documents. A node holds properties, not an arbitrary nested JSON object containing whole sub-structures:

```cypher
(:User {
  uid:'u-42',
  display_name:'An',
  interests:['java', 'graph'],
  createdAt: datetime('2026-11-29T08:00:00Z')
})
```

### 13.1. Common Property Types

| Java / Domain | Common Neo4j Property | Things to Watch |
|---|---|---|
| `String` | String | UTF-8, length limits, normalization, and indexing |
| `long`/`Long` | Integer | Never use internal ID as business key |
| `double`/`Double` | Float | Unsuitable for exact decimal currency |
| `boolean`/`Boolean` | Boolean | Distinguish missing property from `false` |
| `String[]`/supported simple lists | Array/List property | Elements must fit Neo4j property value types |
| `LocalDate` | Date | No time-of-day or offset |
| `LocalDateTime` | LocalDateTime | Contains no timezone |
| `ZonedDateTime` | DateTime | Carries instant/zone per supported representation |
| `BigDecimal` | Do not assume arbitrary native decimal | Define precision-preserving representation |
| Arbitrary nested object graph | Not natively a nested document property | Use nodes+relationships or flattened conversions |

Choose minor currency units or decimal representations per domain. Neo4j lacks MongoDB's BSON type set; storing prices as `Double` merely for mapping convenience risks rounding drift. If exact monetary filtering is needed, consider storing `priceMinorUnits` as `long` and `currency` as `String` (consistent with the source of truth).

### 13.2. @Property Only Renames the Property

```java
@Property("display_name")
private String displayName;
```

This annotation **does not** turn a field into a separate node or relationship. It changes the property mapping name. If the database previously stored `displayName` and new code reads `display_name`, that is a **schema change** requiring migration and rolling-deployment compatibility.

### 13.3. Null Differs from a Default Value

In Neo4j, an absent property behaves differently from an empty string or `0`. Avoid storing:

```text
priceMinorUnits = 0
```

merely because an old node lacked a price. When a value is unknown, decide whether to keep it null/absent, mark `UNKNOWN`, or reject/migrate the data. Entity constructors/validation enforce invariants; mapping annotations alone do not enforce domain rules.

### 13.4. How Should Complex Values Be Mapped?

Given:

```java
record Address(String city, String postalCode) {}
```

options include:

- Flatten into two properties `addressCity` and `addressPostalCode` on User.
- Use SDN-supported composite property mapping/converters **when the structure is simple and uniform**, verifying property names and converters.
- Model `(:Address)` as a node and relationship if addresses have identity, sharing, relational queries, or separate lifecycles.
- Store a JSON string when it is genuinely an opaque payload, recognizing Neo4j will not index/query subfields like MongoDB documents.

**Never mimic MongoDB embedded documents by stuffing arbitrary Java objects into a Neo4j property**; codecs/mappers do not automatically handle arbitrary nested maps and lists of objects.

### 13.5. Temporal Values on Relationships

`FollowLink.followedAt` uses `ZonedDateTime` in our example to align with Neo4j temporal values in modern drivers/mappers. If clients submit text timestamps:

```cypher
SET r.followedAt = datetime($followedAt)
```

validate ISO format/zones per policy. Never treat a zone-less `LocalDateTime` as equivalent to a UTC instant. For cross-service event ordering, rely on stable revisions/sequences rather than JVM clocks alone.

### 13.6. Java Serialization Differs from Persistence Mapping

Three independent layers:

```mermaid
flowchart LR
    A[HTTP JSON / Jackson] --> B[Application DTO/domain]
    B --> C[Spring Data Neo4j @Node/@Relationship]
    C --> D[(Neo4j nodes, edges, properties)]
```

`@JsonIgnore` on a Java class neither replaces authorization nor changes SDN mapping. Nor does `@Relationship` dictate how Jackson renders the graph. Separate DTOs from persistence entities to avoid exposing whole nodes/edges with sensitive fields.

## 14. Indexes, Query Plans, and Modeling Read Paths

`@Id String uid` defines SDN entity identity; **Neo4j query performance and uniqueness** still require proper schema definitions. On graphs with millions of nodes, picking an **indexed anchor node** before expanding relationships is critical.

### 14.1. Indexes for Source Node Lookups

Example:

```cypher
CREATE CONSTRAINT user_uid_unique IF NOT EXISTS
FOR (u:User)
REQUIRE u.uid IS UNIQUE;

CREATE INDEX user_tenant IF NOT EXISTS
FOR (u:User)
ON (u.tenantId);
```

Lookup by ID:

```cypher
MATCH (u:User {uid: $uid, tenantId: $tenantId})
MATCH (u)-[:FOLLOWS]->(other:User)
WHERE other.tenantId = $tenantId
RETURN other.uid AS followedUid
ORDER BY followedUid
LIMIT $limit;
```

Neo4j can use the unique constraint's backing index on `uid` to locate few source nodes, then verify tenant and expand `FOLLOWS`. Still, **having an index does not guarantee a query uses it**: the planner weighs predicates, statistics, cardinality, and runtime. A query filtering only `tenantId` for a huge tenant can still touch vast numbers of nodes despite an index.

### 14.2. PROFILE and EXPLAIN

```cypher
EXPLAIN
MATCH (u:User {uid: $uid, tenantId: $tenantId})
MATCH (u)-[:FOLLOWS]->(other:User)
RETURN other.uid;
```

`EXPLAIN` shows the planned operators without executing data operations. `PROFILE`:

```cypher
PROFILE
MATCH (u:User {uid: $uid, tenantId: $tenantId})
MATCH (u)-[:FOLLOWS]->(other:User)
RETURN other.uid
LIMIT 20;
```

executes the query and reports runtime statistics where supported. Use `PROFILE` only on read queries in authorized environments; it will execute write mutations if given a write query.

Inspect:

| Plan Operator / Concept | What to Observe |
|---|---|
| `NodeUniqueIndexSeek` / index seek | Does the source lookup use a selective key? |
| `NodeByLabelScan` / all nodes scan | Is it scanning unneeded nodes? |
| `Expand(All)` / relationship expansion | How many rows fan out from one source? |
| `VarLengthExpand` | Do variable-length paths have upper bounds and controlled fan-out? |
| `Filter` | Are tenant/status predicates applied only after expensive traversal? |
| `Sort`, `Distinct`, `Aggregation` | Does it materialize many rows just to return a few? |
| DB hits, rows, and memory | Is cost in the anchor lookup or in the traversal? |

A User located via index who has **10 million followers** is still a supernode. An index speeds up locating the root, not turning the entire traversal into O(1). Never assume `LIMIT 20` avoids heavy sorting/filtering prior to the limit.

### 14.3. Querying Relationships Without Loading an Object Graph

To find users within two hops of `u-42`:

```cypher
MATCH (start:User {uid: $uid, tenantId: $tenantId})
MATCH p = (start)-[:FOLLOWS*1..2]->(candidate:User)
WHERE candidate.uid <> $uid
  AND all(n IN nodes(p) WHERE n.tenantId = $tenantId)
RETURN candidate.uid AS candidateUid,
       min(length(p)) AS minHops
ORDER BY minHops, candidateUid
LIMIT $limit;
```

This query requires no two-layer `@Relationship` mapping on the entity for Java to traverse. It processes the graph in Cypher and returns DTOs. If relationship direction, tenant filters, or hop bounds are wrong, "working" SDN entity mapping will not save query correctness.

### 14.4. Creating an Index Does Not Complete a Migration

Before adding a unique constraint:

1. Audit duplicate business keys (if data already exists).
2. Clean identities and normalize property names/types.
3. Deploy version-controlled index/constraint migrations.
4. Verify schema objects are **online** before relying on them.
5. Inspect query plans/latencies before and after migration.

If existing data has duplicate `User.uid` values, creating the unique constraint will fail. Never "fix" duplicates by deleting one node randomly, because relationships may point to both records and require a business-key merge/rewire workflow.

## 15. Multi-tenancy, Access Control, and Graph Scope

A `tenantId` property on User does not automatically enforce **tenant isolation** across graph paths. Suppose:

```cypher
(:User {uid:'u-42', tenantId:'t-7'})
  -[:FOLLOWS]->
(:User {uid:'u-88', tenantId:'t-8'})
```

If policy forbids cross-tenant follows, that edge is **invalid data** even though both nodes have unique UIDs. A query anchored at a `t-7` User without filtering targets can expose a `t-8` node.

### 15.1. Guarding Both Write and Read Paths

When creating edges:

```cypher
MATCH (from:User {uid: $fromUid, tenantId: $tenantId})
MATCH (to:User {uid: $toUid, tenantId: $tenantId})
WHERE from <> to
MERGE (from)-[:FOLLOWS]->(to);
```

The write path links only endpoints in the same tenant when cross-tenant links are prohibited. Every writer, script, and admin tool must **enforce the same invariant**—relying on a single validated service is insufficient.

When reading multiple hops:

```cypher
MATCH (start:User {uid: $uid, tenantId: $tenantId})
MATCH path = (start)-[:FOLLOWS*1..3]->(candidate:User)
WHERE all(n IN nodes(path) WHERE n.tenantId = $tenantId)
RETURN DISTINCT candidate.uid AS uid
LIMIT $limit;
```

The `all(...)` predicate restricts logical results by tenant, though the planner may expand paths before checking predicates. Therefore **prevent cross-tenant edges at write time** rather than relying solely on post-filtering for correctness and performance.

### 15.2. @Id Is Not Authorization

`userRepository.findById(uid)` accepts any valid ID and can retrieve the User regardless of caller permissions. Ensure:

- Principal/tenant verification from trusted auth context.
- Tenant/ownership predicates in queries.
- Restrictions on readable/writable relationship types.
- Authorized projections rather than raw entity-graph serialization.
- Neo4j roles/privileges/network controls matching your edition and deployment.

Never accept an arbitrary `tenantId` from an HTTP client and treat it as proof of access rights.

### 15.3. Sensitive Data on Relationships

An edge `(:User)-[:HAS_ACCESS {scope, grantedBy}]->(:Resource)` can carry authorization metadata. When returning `FollowLink` or `UserNode`, never expose all properties by default.

For access control decisions, never rely on a lagging graph projection when revocations must take **immediate effect**. Use an authoritative source with a strict consistency contract.

### 15.4. Cypher Injection and Dynamic Labels/Types

Right:

```java
client.query("""
    MATCH (u:User {uid: $uid, tenantId: $tenantId})
    RETURN u.display_name AS name
    """)
    .bind(uid).to("uid")
    .bind(tenantId).to("tenantId")
    .fetch()
    .one();
```

Wrong:

```java
// Anti-pattern: concatenating input directly into query.
String query = "MATCH (u:User {uid:'" + uid + "'}) RETURN u";
```

Never concatenate client-supplied labels, relationship types, or unbounded hop counts. For dynamic traversals, pick strictly from verified **query templates/type allowlists**, bounding depth and permissions. Dynamic label/type syntax depends on Neo4j version; do not assume every syntax position supports simple parameter substitution.

## 16. Schema Migration and Mapping Compatibility

Changing `@Node`, `@Property`, `@Id`, or `@Relationship(type=...)` **alters the persistence contract**, not just Java code.

### 16.1. Renaming a Node Property

For example, moving from:

```text
User.displayName
```

to:

```text
User.display_name
```

Recommended steps:

1. Inventory legacy data, writers/readers, and non-SDN Cypher queries.
2. Deploy readers compatible with both old and new names during rolling upgrades.
3. Switch writers to the new representation in a controlled rollout.
4. Backfill old records in small, checkpointed, idempotent batches.
5. Add/swap indexes and constraints on the new property after verifying data.
6. Verify counts, values, tenants, and intact relationships.
7. Remove legacy read fallbacks and old indexes once no writers/consumers depend on them.

Changing `@Property("display_name")` does not make Neo4j rename previously stored properties automatically.

### 16.2. Changing a Node Business ID

If `uid` serves as a key across Redis caches, MongoDB foreign references, Cassandra events, and Neo4j, changing it impacts **the entire system**. Never run `SET u.uid = $newUid` arbitrarily without managing downstream mapping:

- Idempotency receipts/event keys may reference the old UID.
- Graph relationships still point to the node, while consumers tracking the old UID miss it.
- Unique constraints will conflict if the new UID already exists.
- Previously loaded Java entities hold stale identity state.

Good business identities are **immutable**. If users can change handles or display names, keep an immutable internal UID and separate the mutable display/handle property.

### 16.3. Changing Relationship Type or Direction

Changing:

```cypher
(a)-[:FOLLOWS]->(b)
```

to:

```cypher
(b)-[:FOLLOWED_BY]->(a)
```

is never just editing `@Relationship(type=...)`. You must migrate relationship data, update Cypher queries, derived read models, API contracts, and tests. During rolling deployments, maintain dual compatibility to avoid **splitting edges across two types** or having old writers recreate migrated edges.

### 16.4. When Neo4j Is a Projection from Another Store

For example, MongoDB holds authoritative Orders; Neo4j stores:

```text
(:User {uid})-[:PLACED]->(:Order {orderId})
```

Outbox events carry business IDs and revisions; the Neo4j consumer creates nodes/edges by ID and can rebuild from the source if the projection is lost. In this model:

- Never share MongoDB ObjectIds or Neo4j internal IDs arbitrarily as cross-store keys.
- Use a well-defined **external business ID** stable across retries.
- Handle duplicate and out-of-order events so older events never overwrite newer properties/edges.
- Distinguish in the API between "Order missing in source" and "Neo4j projection lagging."
- Never treat a Spring Neo4j transaction as committing MongoDB and graph together.

### 16.5. When Old and New Versions Run Side by Side

Temporarily, deployments may run:

```text
Version A: @Relationship(type="FOLLOWS")
Version B: @Relationship(type="IS_FOLLOWING")
```

If both versions write concurrently, data splits across two relationship types. Follow an expand–migrate–contract plan, monitor edge counts per type, and retire old writers before dropping legacy schema. On large graphs, backfills/rewires can hit supernodes and generate heavy transaction logs; bound batch sizes, timeouts, and run safe migration tooling.

## 17. Testing Spring Data Neo4j: From Objects to the Real Graph

Unit tests on entity constructors and repository interfaces are insufficient. You must prove **Spring Data Neo4j actually writes the expected labels, node properties, relationship types, edge directions, relationship properties, and IDs** against a real Neo4j test instance.

### 17.1. Test Layers

| Layer | Scope | Limitations |
|---|---|---|
| Domain unit tests | Validate UIDs, tenants, nullability, constructors | Do not verify Neo4j mapping |
| Repository/mapping integration tests | `@Node`, `@Id`, `@Property`, `@Relationship`, and raw Cypher verification | Requires Neo4j DB and matching schema |
| Relationship properties tests | `@TargetNode`, `@RelationshipId`, edge properties | Must check direction and duplicates on save |
| Concurrency/transaction tests | Duplicate node creation, optimistic locking, edge merges | Needs concurrent transactions and real race conditions |
| Query plan/performance tests | Index seeks, expansions, supernodes, payloads | Small test graphs do not predict production scale |
| Fault-injection tests | Network timeouts, unknown commit outcomes, driver retries | Needs controlled fault testbed |
| Cross-store workflow tests | Outbox, Redis cache, Cassandra audit | Outside single Neo4j transaction scope |

### 17.2. @DataNeo4jTest Does Not Provision a Neo4j Server Automatically

With the Spring Boot test slice in supporting versions:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.neo4j.DataNeo4jTest;
import org.springframework.data.neo4j.core.Neo4jClient;

@DataNeo4jTest
class UserMappingTest {
    @Autowired UserRepository repository;
    @Autowired Neo4jClient neo4jClient;

    @Test
    void savesAssignedIdAndMappedPropertyName() {
        UserNode entity = new UserNode(
            "test-u-42", "test-tenant", "An");
        repository.save(entity);

        Object storedName = neo4jClient.query("""
            MATCH (u:User {uid:$uid, tenantId:$tenantId})
            RETURN u.display_name AS displayName
            """)
            .bind("test-u-42").to("uid")
            .bind("test-tenant").to("tenantId")
            .fetch().one().orElseThrow()
            .get("displayName");

        org.junit.jupiter.api.Assertions.assertEquals("An", storedName);
    }
}
```

Example illustrates a Spring Boot 3.x test slice. The test requires a **separately provisioned** Neo4j connection/test database (e.g., Testcontainers, Neo4j Test Harness, or a dedicated test instance); `@DataNeo4jTest` **does not spin up a Neo4j cluster on its own**. Never run against production, and isolate/clean up test data per test to prevent cross-test pollution.

If the test database lacks the `User(uid)` unique constraint, saving one User may pass without **proving concurrent duplicate protection**. Apply schema migrations/test setup before running constraint tests.

### 17.3. Verifying Relationship Direction with Cypher

After adding `following` per **Variant A** in Section 6 to `UserNode`:

```java
// Add to UserNode when using Set<UserNode> following:
public void addFollowing(UserNode target) {
    if (target == null) {
        throw new IllegalArgumentException("Target required");
    }
    this.following.add(target);
}
```

An integration test can run:

```java
UserNode u42 = new UserNode("test-u42", "test-tenant", "An");
UserNode u51 = new UserNode("test-u51", "test-tenant", "Bình");

repository.save(u51);
u42.addFollowing(u51);
repository.save(u42);
```

Then **read back the graph using Cypher**, not just the Java collection:

```cypher
MATCH (from:User {uid:'test-u42'})
MATCH (to:User {uid:'test-u51'})
RETURN EXISTS {
  MATCH (from)-[:FOLLOWS]->(to)
} AS correctDirection,
EXISTS {
  MATCH (to)-[:FOLLOWS]->(from)
} AS oppositeDirection;
```

Expect `correctDirection = true` and `oppositeDirection = false` on a clean fixture. Flipping the annotation to `INCOMING` in a separate branch/test demonstrates the contrast. For Variant B (relationship properties), use `FollowLink` and assert `r.followedAt`/`r.notificationLevel` as well as the target.

### 17.4. Verifying Edge Properties

With `Set<FollowLink> following`, instantiate `FollowLink(new UserNode(...), timestamp, "ALL")` and save the source. Afterward, query:

```cypher
MATCH (from:User {uid: $fromUid, tenantId: $tenantId})
      -[r:FOLLOWS]->
      (to:User {uid: $toUid, tenantId: $tenantId})
RETURN count(r) AS relationCount,
       collect(r.notificationLevel) AS levels,
       collect(r.followedAt) AS followedAtValues;
```

Expect **exactly one edge** when the domain forbids duplicates, and matching property values. After updating the link, verify SDN kept the same target and updated the existing edge rather than creating a second edge with a new internal relationship ID.

**Important case:** creating a fresh `FollowLink` with a null `@RelationshipId` to "update an existing edge" can cause the framework to treat it as a brand-new relationship. Mutate the loaded link or run targeted Cypher matching by business identity per your SDN version's mapping contract.

### 17.5. Identity Test Matrix

| Test Case | Behavior to Prove |
|---|---|
| Save User with pre-assigned UID | UID remains unchanged across save/read |
| Two users with same UID under constraint | Prevents two distinct nodes sharing the same business identity |
| Two tenants with identical `externalUserId` | Never confuses tenants via global UID or composite business constraint |
| Change `displayName` | UID and relationships remain intact |
| Delete then recreate by UID | Business semantics defined; old internal ID is not treated as valid |
| Relationship with `@RelationshipId` | Save/reload retains right target and properties |
| Following same endpoints twice | Enforces business uniqueness without accidental duplicates |
| Retry User creation after timeout | Reuses logical UID / operation ID |
| Stale version save with optimistic lock | Raises conflict rather than silently overwriting |
| Targeted Cypher update omitting version | Test demonstrates version guard must be explicit if optimistic locking is desired |

### 17.6. Graph Load/Save Test Matrix

| Test Case | Risk Tested |
|---|---|
| User with 0 followers | No crashes/null cycles; DTO emits no fake edges |
| User with 10,000 followers | Simple requests do not unexpectedly load/save the whole graph |
| User with `FOLLOWS` cycle | Entity serialization does not stack overflow |
| Query returning single User node | Partially loaded entity is not treated as full aggregate on `save` |
| Query returning subset of 10 edges | Saving subset does not wipe unloaded edges |
| Two requests editing different edges | Stale snapshots do not erase each other's updates |
| Deleting one `FOLLOWS` edge | Only target edge disappears; both User nodes remain |
| Changing direction annotation | Test catches inverted direction instead of silently returning empty |
| Invalid cross-tenant edge present | Reads never leak other tenants; writes never create cross-tenant links |
| API DTO from entity with relationships | Never leaks whole graph, internal properties, or internal IDs |

An essential test is **running the exact load → mutate → save flow used in production**, rather than testing one Cypher query and assuming SDN's graph synchronization is safe.

### 17.7. Concurrency and Performance Tests

Run two concurrent transactions:

```text
T1: load User version=3, set displayName='A'.
T2: load User version=3, set displayName='B'.
T1: save -> succeeds version=4.
T2: save -> must detect conflict when optimistic locking is active.
```

For relationships:

```text
T1: FOLLOW u-42 -> u-51.
T2: FOLLOW u-42 -> u-51.
```

When business rules permit one edge, assert **edge count after both commits**, not merely HTTP 200 responses. With `MERGE`, verify concurrency/uniqueness semantics on your actual Neo4j server/edition.

On graphs with supernodes, benchmark `findById`, DTO queries, and aggregate saves separately. Measure p95/p99 latency, loaded node/edge counts, memory, DB hits, and response sizes. Never extrapolate performance for 10 million relationships from a three-node test graph.

## 18. Common Mistakes and How to Fix Them

### 18.1. Mapping/Type and Schema Mistakes

| Situation | Symptom | Remediation |
|---|---|---|
| Entity missing `@Node` with right label | Repository query misses intended graph | Align real labels with mapping/migrations |
| `@Id` stores business UID while query uses internal ID | Wrong or unstable lookups across lifecycles | Query constrained UID property |
| Exposing `@GeneratedValue Long` externally | Identity breaks across recreates/restores | Choose stable business IDs |
| Relying on `@Id` without uniqueness constraint | Concurrent writers create duplicate nodes | Add DDL constraints and concurrency tests |
| Using `@Relationship(INCOMING)` instead of `OUTGOING` | Reads wrong direction or writes inverted edges | Write Cypher fixtures + edge direction tests |
| `FollowLink` missing `@TargetNode` | Broken target mapping | Define standard relationship properties class |
| Confusing `@RelationshipId` with business ID | Exposes non-durable ID in APIs | Store explicit business key property if needed |
| Changing `@Property` without data migration | New property reads null/missing | Expand–migrate–contract |
| Storing nested objects like MongoDB documents | Mapping errors or conversion failures | Flatten, use supported converters, or model nodes+edges |
| Creating constraint on duplicate data | DDL fails | Audit and deduplicate per business rules first |

### 18.2. Graph Save and Concurrency Mistakes

| Situation | Consequence | Remediation |
|---|---|---|
| Saving partially loaded entity | Risk of unintended edge sync/deletion | Use targeted queries or load full managed scope |
| Using client request DTO directly as entity graph to save | Omitted fields/edges misinterpreted | Use command DTOs and use-case-specific writes |
| Mapping unbounded bidirectional following/followers | Object cycles, huge loads, bad serialization | Map one needed direction or query DTOs |
| Lombok `@Data` on graph entities | `equals/hashCode/toString` traverse cyclic relations | Base equality on stable ID; omit graph fields from `toString` |
| Two writers updating stale objects | Lost updates | `@Version` or conditional Cypher with version |
| Cypher bypassing version checks | Repository optimistic locking bypassed | Enforce uniform version policy across all write paths |
| Treating `MERGE` as a unique constraint | Duplicates under races/schema gaps | Proper DB constraints plus retry/conflict tests |
| Minting a new UID on retry after timeout | One logical command creates multiple nodes | Keep UID/operation ID stable |
| Calling external services inside retryable callbacks | Side effects execute multiple times | Outbox/operation receipts and clean transaction boundaries |

### 18.3. Query and Operational Mistakes

| Situation | Consequence | Remediation |
|---|---|---|
| Fetching whole User graph just for `displayName` | Wastes memory, CPU, network | Query/project only needed properties |
| Using `MATCH ... *` with unbounded hops | Path explosion | Bounded traversals and timeouts |
| Assuming source index makes all traversals cheap | Supernodes cause massive expansions | `PROFILE`, bound edges, dedicated read models |
| Filtering tenant only on root node | Traversals leak into other tenants | Enforce tenant invariants on read and write paths |
| Returning raw entities from REST | Cycles, sensitive property exposure | DTO/schema projections |
| Concatenating input into Cypher | Injection and unstable query plans | Parameterization and allowlists |
| Omitting explicit database/session config | Queries hit wrong environment database | Explicit routing/database configuration |
| Testing only with mocked repositories | Misses direction/constraint bugs | Neo4j integration tests |
| Assuming Neo4j transactions cover Redis/MongoDB | Cross-store inconsistency | Source of truth, outbox, sagas |

## 19. Practice Exercises and Self-Check Questions

### Exercise 1 — @Node and Business Identity

Design `UserNode` containing `uid` (global identifier), `tenantId`, `externalUserId`, `displayName`, and `createdAt`.

1. Apply `@Node("User")` and `@Id` on the right property.
2. Map the display name using `@Property("display_name")`.
3. Define uniqueness constraints on `uid` and `(tenantId, externalUserId)`.
4. Write a repository method looking up User by `uid + tenantId`.
5. Prove why Neo4j internal IDs must not serve as external REST IDs.
6. Explain what happens when Java retries creation with a fresh UID after a timeout.

### Exercise 2 — Unidirectional or Bidirectional @Relationship?

Graph contains `(follower)-[:FOLLOWS]->(followed)`.

1. Add `@Relationship(type="FOLLOWS", direction=OUTGOING)` to User.
2. Write a Cypher query verifying direction from A to B.
3. Write a query fetching inbound followers **without** adding an incoming field to the User class.
4. Explain when adding a `followers` field causes object cycles.
5. Test a User with 100,000 inbound followers: why is returning lightweight DTOs preferable to loading the graph?

### Exercise 3 — Relationships with Properties

`FOLLOWS` carries `followedAt` and `notificationLevel`:

1. Create `FollowLink` using `@RelationshipProperties`.
2. Use `@TargetNode` to reference the target User.
3. Add `@RelationshipId` per current SDN mapping.
4. Write an edge and read back `r.followedAt`/`r.notificationLevel` via Cypher.
5. Load the link, update `notificationLevel`, and save; verify no duplicate edge was created.
6. Retry creating an edge between the same user pair; identify how to prevent duplicates.

### Exercise 4 — Repository Save vs. Targeted Cypher

An API only changes `displayName` on a User with 50,000 followers:

1. Implement via repository `findById → setDisplayName → save`.
2. Implement via `Neo4jClient` running only `SET u.display_name`.
3. Compare loaded nodes/edges, Cypher operations, memory, and p99.
4. Create a custom query returning only the User node without relationships; save that object and inspect the effect on edges in your SDN version.
5. Propose rules for when to use repository aggregate save vs. targeted updates.

### Exercise 5 — Optimistic Locking

Two transactions concurrently read User version 5 and update `displayName`:

1. Add `@Version` to `UserNode` per your chosen SDN version.
2. Write a concurrent update test using repository save.
3. Identify the exception or conflict outcome when the second writer submits a stale version.
4. Write Cypher `MATCH ... WHERE u.version=$expectedVersion SET ...`.
5. Explain why a `Neo4jClient SET` ignoring version weakens optimistic locking protection.

### Exercise 6 — Neo4j as a Projection in a Multi-Store System

MongoDB holds authoritative Orders; Neo4j stores the User–Order–Product graph; Redis caches recommendation pages; Cassandra stores audit events.

1. Choose business IDs shared across all four stores without Neo4j internal IDs.
2. Design unique constraints for User, Order, and Product.
3. Design MongoDB outbox events carrying event IDs and revisions.
4. Write a replay-safe Cypher consumer creating nodes/edges by stable keys.
5. If Redis/Neo4j fails after MongoDB commits, describe reconciliation.
6. Why does Spring Data Neo4j's `@Transactional` not commit MongoDB and Cassandra atomically?

### Exercise 7 — Security and Multitenancy

Two Users in different tenants share `externalUserId='42'`:

1. Explain why `@Id String externalUserId` is unsuitable when only unique per tenant.
2. Propose a global UID plus a `(tenantId, externalUserId)` constraint.
3. Write Cypher for `follow` restricting both endpoints to the same tenant.
4. Seed a cross-tenant edge in a dedicated test database; ensure read queries filter the entire path.
5. Explain why `WHERE uid = ...` alone does not prove caller authorization.

### Exercise 8 — Practical Testing

Set up a Neo4j test database (via Testcontainers or Test Harness) and write tests:

1. Save a User then query raw Cypher to check the label and `display_name` property.
2. Create an outbound `FOLLOWS` edge and assert exact direction.
3. Create `FollowLink` with relationship properties, read back, and edit metadata.
4. Run two concurrent User creations with the same UID under a uniqueness constraint.
5. Save a partially loaded entity and inspect unloaded relationships.
6. Run `EXPLAIN`/`PROFILE` on a graph with an indexed source and a supernode.
7. Test idempotent retries and post-mutation timeouts with controlled fault injection.

### Self-Check Questions

1. How does `@Node` differ from JPA's `@Entity` in its data model?
2. Must SDN's `@Id` be a Neo4j internal ID?
3. Why use application-assigned UIDs when sharing IDs across MongoDB, Redis, Cassandra, and Neo4j?
4. Does `@GeneratedValue` always produce a stable business UUID?
5. What does `@Property("display_name")` do, and what does it not do?
6. From which node is `@Relationship(Direction.OUTGOING)` interpreted?
7. When are `@RelationshipProperties` and `@TargetNode` needed?
8. Does `@RelationshipId` guarantee at most one `FOLLOWS` edge between two Users?
9. How does `Set<UserNode> following` differ from `Set<FollowLink> following`?
10. When is an intermediate node for membership/follow requests better than a simple edge?
11. Why can saving a partially loaded entity graph be risky?
12. To update one User property, why might targeted Cypher fit better than saving the whole aggregate?
13. If you use `@Version` and then update a node via Cypher without checking version, what happens?
14. Do `MERGE` and unique constraints serve the exact same role?
15. Does `MATCH (u:User {uid:$uid})` automatically enforce tenant permissions?
16. Why doesn't an index on the starting node guarantee a cheap 3-hop traversal?
17. Why can returning an entity directly over HTTP cause cycles or data leaks?
18. What does `Neo4jClient` offer compared to `Neo4jRepository`?
19. Do mocked repository tests prove relationship directions are persisted properly?
20. When a database query times out, can you conclude the mutation did not commit?
21. Is renaming a label, property, or relationship type merely a Java refactor?
22. How do you handle duplicate or out-of-order events when Neo4j is a projection?

## 20. Implementation Checklist and Conclusion

### 20.1. Design Workflow from Domain to Graph

```mermaid
flowchart TD
    A[Identify queries and business invariants] --> B[Choose node labels and relationship types]
    B --> C[Select stable business IDs and tenant scope]
    C --> D[Create uniqueness constraints and indexes]
    D --> E[Map @Node / @Id / @Property]
    E --> F{Need edge properties?}
    F -->|No| G[@Relationship to target node]
    F -->|Yes| H[@RelationshipProperties + @TargetNode + @RelationshipId]
    G --> I[Define load/save boundaries]
    H --> I
    I --> J[Repository or targeted Cypher/Neo4jClient]
    J --> K[Transactions, versioning, idempotency]
    K --> L[Integration tests on real graph]
    L --> M[EXPLAIN/PROFILE, operations, migrations]
```

### 20.2. Production Readiness Checklist

| Question | Evidence Required |
|---|---|
| Do nodes have durable business IDs? | `@Id`/UID strategy, uniqueness constraints, and retry tests |
| Can tenant identities collide? | Global UIDs or composite business constraints, tenant-scoped queries |
| Are relationship types and directions accurate? | Cypher fixtures verifying `(source)-[:TYPE]->(target)` |
| Do edges carry important properties? | `@RelationshipProperties` + `@TargetNode` + ID mapping/tests |
| How many neighbors can a User have? | Real degree distribution, mapping/traversal bounds |
| Are raw entities kept out of REST responses? | DTOs/projections and authorization tests |
| Are lookup indexes in place? | `SHOW INDEXES`, `EXPLAIN`/`PROFILE`, latency measurements |
| Which edges can repository `save` alter? | Load–mutate–save tests on populated graphs |
| Are optimistic locks/guards enforced? | Concurrent dual-writer version tests, compatible targeted Cypher |
| Can post-timeout retries create duplicates? | Stable operation IDs, node/edge uniqueness, reconciliation |
| How is legacy data handled on schema changes? | Expand–migrate–contract, checkpoints, rollback plans |
| Is the authoritative source in another store? | Outbox/event revisions and projection recovery |
| Are transient vs. permanent errors classified? | Bounded retry policies, metrics, and alerts |
| Are sessions/connections managed properly? | Spring-managed driver/template lifecycles, never per-request |
| Is everything verified against a real DB? | Labels/properties, edge directions, concurrency, and index plans |

### 20.3. Comparing Common Options

| Option | Best When | Risk If Misused |
|---|---|---|
| `Neo4jRepository<UserNode, String>` | Aggregate CRUD with clean mapping on small or bounded graphs | Saving partially loaded graphs may sync relationships unexpectedly |
| `@Query` on repository | Pattern-specific queries integrated with repositories | Returned entities may omit edges; projection mapping mistakes |
| `Neo4jClient` targeted Cypher | Single-field/edge updates, read projections, bounded traversals | Bypasses optimistic locking/versioning unless explicitly guarded |
| Raw Neo4j Java Driver | Low-level control over transactions, sessions, and routing | More boilerplate for mapping, transactions, and resource lifecycles |

No single API fits every use case. **Small aggregates** benefit from repositories; **high-fan-out or frequently mutated relationships** favor targeted queries; deep graph algorithms require `PROFILE` verification on representative data.

### 20.4. Distinguishing Kinds of "Identity"

Common confusions that cause serious bugs:

- `@Id` defines **SDN entity identity**, not cluster-wide uniqueness without database constraints.
- `@GeneratedValue` is an **ID generation mechanism**, not a guarantee of permanence across backups, restores, and environments.
- `@RelationshipId` tracks **mapped edge identity**, not business relationship uniqueness.
- `tenantId` is a **scoping property**, not authentication or authorization.
- `@Version` provides **optimistic concurrency** on supporting write paths, not cross-datastore transactions.
- `@Relationship` defines **edge type/direction**, not merely a Java field serialized inside a node.

### 20.5. Conclusion

**Spring Data Neo4j translates Java models into nodes and relationships, yet graph correctness must be protected across three layers simultaneously: domain, mapping, and database.** Specifically:

1. Use `@Node` for graph entities, `@Id` bound to **stable business identities** wherever possible, and create unique constraints/indexes for lookups.
2. Apply `@Relationship(type, direction)` with the right orientation; when edges need properties, use `@RelationshipProperties`, `@TargetNode`, and `@RelationshipId` in their proper roles.
3. Define **load and save graph boundaries**; never let an incomplete entity replace an entire aggregate.
4. Prefer `Neo4jRepository` for suitable CRUD, and **`Neo4jClient`/Cypher** for single-field/edge updates, graph traversals, and bounded projections.
5. Enforce **concurrency control, versioning, uniqueness, retries, and idempotency**; timeouts never prove a write did not commit.
6. Protect **tenants, access permissions, output DTOs, and resource limits** when expanding relationships.
7. Test against **real graphs** and inspect query plans, not just Java objects; manage schema migrations and downstream consumers whenever changing labels, properties, or types.

In systems combining MongoDB, Redis, Cassandra, and Neo4j, clear business-key contracts connect data across stores **without depending on any database's internal ID**. When Neo4j is a projection, design for rebuilds, deduplication, and explicit lag; when Neo4j is authoritative for part of the graph, enforce schema constraints, transactions, and queries matching those invariants.
