# Adjusting Internal IDs, elementId, and Business IDs Across Versions

When upgrading Neo4j or Spring Data Neo4j (SDN), how the application identifies a node can change depending on the version. A `Long` `@Id` field generated from an internal ID, a `String` field generated from `elementId`, and a business ID stored as a property are three different kinds of identifiers. They cannot be substituted for one another merely by changing the Java type or converting a numeric value into a string.

The most important issue is the guarantee scope of each ID. Internal IDs and `elementId` are managed by Neo4j to locate graph elements within a transaction's scope. They are not durable keys for APIs, message queues, caches, or external systems. If you need a stable identifier across transactions, restores, database moves, or multiple environments, use an application-managed key: a UUID or a genuinely immutable business key.

This lesson distinguishes `id()`, `elementId()`, and business IDs; explains how SDN maps `@Id`/`@GeneratedValue` across versions; and then establishes a procedure for migrating legacy data to stable IDs without breaking integrations with active consumers.

## Three Types of Identifiers to Distinguish

A graph can have three layers of identifiers at the same time:

| Type | Where Stored | Example | Usage Scope |
|---|---|---|---|
| Internal numeric ID | Neo4j internal metadata | `id(n)` returns a number | Locating a node/relationship in the database, within a transaction |
| Element ID | Neo4j internal metadata | `elementId(n)` returns a string | Locating a graph element within a transaction; opaque |
| Application ID / business ID | Property on a node or relationship | `appId`, `employeeCode` | Application identification, APIs, and integrations if designed to be stable |

Example:

~~~cypher
MATCH (p:Person {employeeCode: $employeeCode})
RETURN id(p) AS internalId,
       elementId(p) AS elementId,
       p.appId AS appId,
       p.employeeCode AS employeeCode;
~~~

In the result, `internalId` and `elementId` are supplied by Neo4j. `appId` and `employeeCode` are application/business properties stored on the node by the system.

Do not infer the ID type solely from its Java data type. A `String` could be a business key, an application-generated UUID, or an internal `elementId` mapped by SDN. Inspect the actual annotations, generator, and schema.

## Internal IDs and the id() Function

Neo4j assigns internal IDs to nodes and relationships. In Cypher, `id(n)` returns the numeric ID. SDN can use this value as the persistence ID for an entity when the `@Id` field is declared as `Long` with `@GeneratedValue`.

Example entity using an internal ID:

~~~java
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    @GeneratedValue
    private Long id;

    private String fullName;

    protected Person() {
    }

    public Person(String fullName) {
        this.fullName = fullName;
    }

    public Long getId() {
        return id;
    }

    public String getFullName() {
        return fullName;
    }
}
~~~

Use the wrapper `Long` rather than primitive `long` so `null` represents an entity without an assigned ID yet. For immutable entities, SDN needs an appropriate setter or wither/constructor to receive the ID after saving.

### Why Not Use Internal IDs as Public IDs?

Internal IDs were not designed to serve as long-term identifiers for domain entities:

- Neo4j may reuse internal IDs after a node or relationship is deleted.
- IDs are only guaranteed unique per graph element type and database within a transaction; a node and a relationship can share the same numeric value.
- Internal IDs are not global keys across databases or across graph element types.
- An old numeric value may point to a different graph element after data deletion/creation.
- Restoring, importing, exporting, or creating a new database does not guarantee preserving the same internal IDs.
- External clients should not depend on how Neo4j allocates or stores IDs.

The `id()` function is deprecated in current Cypher; the documentation recommends `elementId()` for locating graph elements. However, replacing `id()` with `elementId()` does not turn an internal ID into a durable key. Neither is suitable as a long-term public identifier.

Internal IDs can be used in internal queries or within-transaction operations when needed. Do not store them in URLs, tokens, events, message queues, cache keys, reference tables in other systems, or import/export files as long-term keys.

## Element IDs and Changes Starting in Neo4j 5

Neo4j 5 introduced `elementId()`, which returns a string identifier for a node or relationship. In SDN, with Neo4j 5 and later, a `String` field annotated with `@Id @GeneratedValue` maps to `elementId`; a `Long` field continues to represent the internal numeric ID.

Query example:

~~~cypher
MATCH (p:Person)
RETURN elementId(p) AS elementId,
       p.fullName AS fullName;
~~~

`elementId` is an opaque string. Do not parse parts of the string, assume its length or ordering, or build application algorithms around its current format.

Neo4j guarantees element IDs are unique across nodes and relationships across databases within the same DBMS for the duration of a transaction. Outside that transaction's scope, Neo4j does not guarantee the mapping between an element ID and a graph element. Therefore, an element ID read in today's transaction is not a key to be arbitrarily reused in tomorrow's transaction.

### Version and SDN Type Correlation Table

| Context | `@Id @GeneratedValue Long` | `@Id @GeneratedValue String` | Recommendation |
|---|---|---|---|
| Pre-Neo4j 5 | Internal numeric ID | Check the mapping of the running SDN version; do not infer from newer code | Do not expose internal IDs externally |
| Neo4j 5 and SDN supporting element IDs | Internal numeric ID | `elementId` | Use UUID/business ID for long-term references |
| System migrating across multiple versions | Mapping may vary by SDN/Driver/server | Mapping may vary by SDN/Driver/server | Verify server, SDN, and Java Driver together before cutover |

Do not migrate by changing a field from `Long` to `String` and expecting old values to automatically convert into business IDs. A `String` may hold a Neo4j-assigned element ID rather than a string representation of the old numeric ID.

## Application-Generated IDs: UUID or Surrogate Keys

If you need a durable identifier, generate an ID property on the application side or with a generator designed to be unique across all instances. SDN provides `UUIDStringGenerator` to generate string UUIDs.

~~~java
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Property;
import org.springframework.data.neo4j.core.schema.UUIDStringGenerator;

@Node("Person")
public class Person {

    @Id
    @GeneratedValue(UUIDStringGenerator.class)
    @Property("appId")
    private String id;

    private String fullName;

    protected Person() {
    }

    public Person(String fullName) {
        this.fullName = fullName;
    }

    public String getId() {
        return id;
    }
}
~~~

In this example, `id` is the Java field name, while `appId` is the property name in Neo4j. This is a generator-created ID stored as a property on the node, distinct from `elementId`, which is internal metadata.

You must create a uniqueness constraint for the ID property. The `@Id` annotation does not replace schema management:

~~~cypher
CREATE CONSTRAINT person_app_id_unique
IF NOT EXISTS
FOR (p:Person)
REQUIRE p.appId IS UNIQUE;
~~~

UUIDs have a very low collision probability when created by a proper generator, but a uniqueness constraint remains the database-level safeguard. In multi-instance systems, do not use a local `AtomicInteger` or a counter scoped to a single JVM as a global generator; two instances can generate the same value.

If implementing a custom `IdGenerator`, verify uniqueness under concurrency, restarts, scale-out, and retries. A generator that calls the database for a sequence must allocate numbers atomically; do not read the maximum value and add one on the application side.

## Business IDs and Surrogate IDs

A business ID is a key with domain meaning, such as an employee code, order code, or product code. Choose it as `@Id` only if it is genuinely unique, immutable, and has a lifecycle aligned with the entity.

Example using an employee code as a business ID:

~~~java
import org.springframework.data.annotation.Version;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    private String employeeCode;

    private String fullName;

    @Version
    private Long version;

    protected Person() {
    }

    public Person(String employeeCode, String fullName) {
        this.employeeCode = employeeCode;
        this.fullName = fullName;
    }
}
~~~

Create the constraint:

~~~cypher
CREATE CONSTRAINT person_employee_code_unique
IF NOT EXISTS
FOR (p:Person)
REQUIRE p.employeeCode IS UNIQUE;
~~~

When using a business ID as `@Id`, the value already exists as soon as the object is constructed. SDN cannot rely solely on whether the ID is `null` to distinguish a new object from an already-saved object. Therefore, a business ID should be paired with a `@Version` field so SDN can detect persistence state and support optimistic locking.

A `Long` `@Version` field is managed by SDN: its value is initialized on insert and incremented after each update. Do not set or increment the version manually in services. If two transactions edit an entity starting from version `x`, the first write can succeed and advance the version to `x + 1`; the second write with the stale version will receive an `OptimisticLockingFailureException`. When retrying, reload the latest entity and reapply the change rather than merely retrying `save` on the stale object.

### When Should a Business Key Not Be Used as @Id?

Do not use a business key as the primary ID if it can change:

- An email address can change when a user updates their account.
- A phone number can be reassigned to someone else.
- An employee code can change during system migrations or policy updates.
- A product name can be standardized or changed per market.

In such cases, use an immutable UUID as `@Id` and create a separate uniqueness constraint for the business key. The business key can still be used for lookups, while business changes do not alter the node's identity.

Example where tenant and employee code are unique only per tenant:

~~~cypher
CREATE CONSTRAINT person_tenant_employee_unique
IF NOT EXISTS
FOR (p:Person)
REQUIRE (p.tenantId, p.employeeCode) IS UNIQUE;
~~~

Do not assume `employeeCode` is globally unique if it is only unique within a tenant scope.

## Relationship IDs

Relationships also have internal identifiers. In SDN, a class annotated with `@RelationshipProperties` can declare `@RelationshipId` so the framework tracks the relationship when saving an aggregate.

~~~java
import org.springframework.data.neo4j.core.schema.RelationshipId;
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;

@RelationshipProperties
public class Membership {

    @RelationshipId
    private Long internalId;

    private String role;

    @TargetNode
    private Person person;

    public Membership(Person person, String role) {
        this.person = person;
        this.role = role;
    }
}
~~~

`@RelationshipId` serves SDN's persistence mechanism, not a public membership code. If a relationship requires its own business identity (such as a contract, membership, or assignment), store an application-assigned `membershipId` property and design constraints appropriate for your Neo4j version and edition.

Do not use a relationship's internal ID for external system references or business decisions. If you need to find a relationship by a business key, query by that property together with the endpoints/domain conditions.

## Inventory Before Migrating IDs

Before changing mappings, list every place using the old ID:

- Entity fields with `@Id` and `@GeneratedValue`.
- Cypher using `id(n)` or `elementId(n)`.
- REST/GraphQL endpoints returning internal IDs.
- Cache keys, event payloads, message queues, audit logs, and jobs storing IDs.
- Other databases or CSV files referencing nodes by internal ID.
- Java code calling the Driver's `Node.id()` or `Relationship.id()`.
- Integration tests assuming numeric IDs start at 0 or increase sequentially.

Check the count of nodes having the new property, for example:

~~~cypher
MATCH (p:Person)
RETURN count(p) AS totalPeople,
       count(p.appId) AS peopleWithAppId;
~~~

Find nodes still missing the ID:

~~~cypher
MATCH (p:Person)
WHERE p.appId IS NULL
RETURN count(p) AS missingAppId;
~~~

Check for duplicate business keys before creating a constraint:

~~~cypher
MATCH (p:Person)
WHERE p.employeeCode IS NOT NULL
WITH p.employeeCode AS employeeCode, count(*) AS copies
WHERE copies > 1
RETURN employeeCode, copies
ORDER BY copies DESC;
~~~

If there are nodes missing a business key or containing duplicates, resolve them according to business rules first. Do not assign an ID derived from `id(n)` or `elementId(n)` to mask invalid data.

## Migration Strategy from Internal IDs to Application IDs

For a running system, migrating IDs should follow an expand–migrate–contract pattern. The goal is to add a stable ID property, backfill existing data, transition code gradually, and retire the old ID only after all consumers have migrated.

~~~mermaid
flowchart TD
    A["Inventory old ID usage"] --> B["Expand schema: appId + uniqueness constraint"]
    B --> C["Deploy code writing appId for new nodes"]
    C --> D["Backfill old nodes missing appId"]
    D --> E["Verify full ID coverage and no duplicates"]
    E --> F["Switch SDN @Id to appId + @Version"]
    F --> G["Migrate APIs, caches, events, and consumers"]
    G --> H["Stop reading/emitting internal IDs"]
    H --> I["Remove temporary compatibility after observation window"]
~~~

### Phase 1: Expand the Schema

Before creating the constraint, check existing `appId` values to detect duplicates:

~~~cypher
MATCH (p:Person)
WHERE p.appId IS NOT NULL
WITH p.appId AS appId, count(*) AS copies
WHERE copies > 1
RETURN appId, copies;
~~~

Resolve any duplicates before creating the constraint. Then create the uniqueness constraint before backfilling so the database protects new values:

~~~cypher
CREATE CONSTRAINT person_app_id_unique
IF NOT EXISTS
FOR (p:Person)
REQUIRE p.appId IS UNIQUE;
~~~

A unique constraint allows multiple nodes that do not yet have the property; it enforces uniqueness for assigned values. Create the appropriate constraint for each label/entity. If the ID is a composite business key, declare all participating properties properly.

### Phase 2: Deploy Code That Writes the New ID

During the transition, you can keep the internal ID as the SDN mapping key and add `appId` as a regular property. The application generates the new ID for new nodes:

~~~java
import java.util.UUID;
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    @GeneratedValue
    private Long internalId;

    private String appId;

    private String fullName;

    public Person(String fullName) {
        this.appId = UUID.randomUUID().toString();
        this.fullName = fullName;
    }
}
~~~

This is a transitional model. Use it only once all instances creating new nodes have been upgraded to write `appId`. During a rolling deployment, old instances can still create nodes missing the new property; drain old instances or repeat the backfill step until no old writers remain.

### Phase 3: Backfill Existing Nodes

For moderate datasets, you can generate UUIDs for all missing nodes:

~~~cypher
MATCH (p:Person)
WHERE p.appId IS NULL
SET p.appId = randomUUID()
RETURN count(p) AS updated;
~~~

The `WHERE p.appId IS NULL` condition makes the command idempotent so it does not overwrite already-assigned IDs. For large graphs, do not put the entire dataset into a single long transaction. Run a migration job in batches with separate transactions, repeating until no nodes are missing the ID:

~~~cypher
MATCH (p:Person)
WHERE p.appId IS NULL
WITH p
LIMIT $batchSize
SET p.appId = randomUUID()
RETURN count(p) AS updated;
~~~

The migration application loops the query with an appropriate batch size until `updated` equals 0. Monitor transaction duration, memory, write load, and replication lag. Do not increase batch size just to finish faster if doing so impacts live workloads.

If the entity will switch to a business ID with `@Version`, initialize `version` for existing nodes. For example, after verifying no other version rule exists:

~~~cypher
MATCH (p:Person)
WHERE p.version IS NULL
SET p.version = 0
RETURN count(p) AS initializedVersions;
~~~

`version` is a property managed by SDN after cutover. Do not update it manually in everyday application operations.

### Phase 4: Verify Before Cutover

Verify no nodes are still missing the ID:

~~~cypher
MATCH (p:Person)
WHERE p.appId IS NULL
RETURN count(p) AS missing;
~~~

Verify uniqueness:

~~~cypher
MATCH (p:Person)
WITH p.appId AS appId, count(*) AS copies
WHERE appId IS NULL OR copies > 1
RETURN appId, copies;
~~~

Verify the constraint is online:

~~~cypher
SHOW CONSTRAINTS;
~~~

Verify that the total node count and the count of nodes with an ID match. Run read/write tests using the new application version against a data copy before switching production.

### Phase 5: Switch SDN Mapping

Once all nodes have `appId` and legacy code no longer writes new nodes missing the ID, switch the `@Id` field to the new property:

~~~java
@Node("Person")
public class Person {

    @Id
    @Property("appId")
    private String id;

    @Version
    private Long version;

    private String fullName;

    protected Person() {
    }

    public String getId() {
        return id;
    }
}
~~~

If you want SDN to generate IDs for new entities after cutover, you can use `@GeneratedValue(UUIDStringGenerator.class)` instead of pre-assigned IDs while keeping the uniqueness constraint on the corresponding property. Choose one consistent ID provisioning strategy across all writers.

With a business ID as `@Id`, declare `@Version` and the corresponding uniqueness constraint. Ensure every existing node has a valid version before running the new code.

### Phase 6: Migrate Consumers and Retire Old IDs

Update APIs and integrations to emit `appId` or the stable business ID. During a compatibility window, you may accept the old ID to look up a temporary mapping, but do not create new internal ID references.

If external systems store legacy numeric IDs, export a mapping table from a consistent data snapshot before cutover. For example, during a controlled migration window:

~~~cypher
MATCH (p:Person)
RETURN id(p) AS legacyInternalId,
       p.appId AS appId,
       p.employeeCode AS employeeCode;
~~~

Here `id(p)` serves only for a one-time reconciliation against legacy data, not as a new ID design. The mapping is accurate only if the old ID still identifies the right node at snapshot time. If an internal ID was reused after earlier deletions, you cannot reliably deduce which entity an external system's old reference points to; you must reconcile using additional business data.

When exporting mappings for multiple node types or multiple databases, include the label/entity type and database scope. A node's numeric ID can collide with a relationship's numeric ID or a node in another database. To prevent the mapping from changing during export, use a controlled migration window: pause related deletes/creates or export from a consistent snapshot/transaction; avoid splitting legacy ID reads across multiple independent transactions and stitching results together later.

Update references in external databases, caches, queues, webhooks, and URLs to the new ID. Monitor the rate of requests still using the old ID before removing the compatibility layer.

### Phase 7: Contract Schema and Code

After all consumers have migrated:

- Stop returning internal IDs in responses and events.
- Remove fallback code that reads old IDs.
- Remove the internal ID field from the entity if the application no longer needs it.
- Keep the `appId` property and uniqueness constraint.
- Delete temporary mapping tables or legacy ID columns after the compatibility period ends and access logs are checked.
- Update API documentation, data contracts, and runbooks.

Do not delete `appId` just because you changed the Java field; it is the new identifier property stored in the graph.

## Migrating id() to elementId() in Cypher and Driver

If an internal query currently uses `id(p)`, you can change it to `elementId(p)` when the goal is to obtain an element ID within a transaction's scope:

~~~cypher
MATCH (p:Person)
WHERE elementId(p) = $elementId
RETURN p;
~~~

Change the Java parameter to `String` if the query takes an element ID. However, do not replace public APIs with element ID strings and consider the migration complete. If an API requires a stable identifier, query by property:

~~~cypher
MATCH (p:Person {appId: $appId})
RETURN p;
~~~

In the Java Driver, numeric ID APIs such as `Node.id()`/`Relationship.id()` are deprecated in current Driver versions and replaced by `elementId()`. Changing the Driver API only resolves metadata-access compatibility; it does not turn element IDs into public keys. If you need to return an identifier to clients, read the `appId` or business key property from the node.

## Risks of Changing IDs in Distributed Systems

An ID may be used outside the database at different times. Before cutover, check:

| Where ID Is Used | Risk | Action |
|---|---|---|
| REST/GraphQL URLs | Clients store old IDs in bookmarks or links | Provide temporary compatibility endpoints and migrate to `appId` |
| Event/message queues | Old messages arrive after mapping changes | Consumers support event schema/version and look up temporary mapping |
| Caches | Old keys hold wrong or stale data | Version new cache namespaces/keys and invalidate in a controlled manner |
| Other databases | Foreign keys hold internal IDs | Backfill mapping tables and update references |
| Search indexes | Documents store `elementId`/internal ID | Reindex using `appId` |
| Audit logs | Unable to trace old IDs after cutover | Retain legacy mapping table with clear retention period and scope |
| Import/export | Internal IDs change when loaded into another database | Export `appId`/business key alongside the data |
| Multi-database/tenant | Numeric IDs can collide across databases | Use globally unique UUIDs or keys composed of tenant + business key |

Do not assume a UUID alone is sufficient if multiple systems generate IDs concurrently. Every writer must follow the same ID generation rule and the database must have a uniqueness constraint. If an ID is unique only within a tenant, all queries and constraints must include tenant scope.

## Testing ID Migration and Mapping

Tests should verify identity stability, not just that a Java field has a non-null value.

### Testing New and Existing Entities

For UUID IDs:

1. Create a new entity and save it via the repository.
2. Verify an ID is assigned.
3. Reload the entity by ID in a new transaction.
4. Compare the reloaded ID with the original ID.
5. Update a property and save again.
6. Verify the entity still has the same ID.

Assertion example:

~~~java
Person saved = repository.save(new Person("Lan Nguyen"));

String appId = saved.getId();

Person reloaded = repository.findById(appId).orElseThrow();

assertThat(reloaded.getId()).isEqualTo(appId);
~~~

### Testing Business IDs and Optimistic Locking

Create an entity with a business key and `@Version`. After insert, read the SDN-managed version. Load two copies in two separate transactions; save the first copy, then attempt to save the second copy with the stale version. Verify the second write fails with `OptimisticLockingFailureException` and the retry flow reloads the latest version.

Do not test by manually incrementing the version before saving; doing so masks the optimistic locking mechanism.

### Testing Backfilled Data

On a database copy or staging environment:

- Total node counts per label before and after must match.
- Zero nodes remain with `appId IS NULL`.
- Zero duplicate IDs exist.
- Relationship counts and endpoints are unchanged by the ID migration.
- All nodes with a business ID satisfy the uniqueness constraint.
- APIs reading by `appId` return the same entity before and after cutover.
- Legacy consumers are handled during the defined compatibility window.
- Import/export to another database still locates entities by `appId`.

If the migration changes an entity's `@Id`, run integration tests with the exact Neo4j, SDN, and Java Driver versions planned for deployment. Do not test only with mock repositories.

## Common Mistakes

| Mistake | Consequence | How to Handle It |
|---|---|---|
| Changing `Long` to `String` and keeping the rest of the logic | `String` may hold `elementId` rather than a business ID | Choose an explicit generator/property and migrate data |
| Using `elementId()` instead of `id()` and storing it long-term | Reference may no longer point to the same graph element in a later transaction | Use an application ID |
| Using internal IDs in URLs or events | Node deletion and ID reuse can cause misdirected references | Issue `appId`/business keys |
| Generating UUIDs without a uniqueness constraint | Generator bugs or imports can create duplicates | Create the constraint in Neo4j |
| Using a local sequence per JVM | Multiple instances can issue duplicates | Use UUIDs or a centralized, atomic sequence |
| Using a mutable business key as `@Id` | Key changes can break identity and referencing relationships | Use an immutable surrogate ID |
| Business ID without `@Version` | SDN struggles to distinguish new/existing entities and lacks optimistic locking | Add a `Long` version field |
| Manually setting `@Version` in a service | Bypasses SDN version control | Let the framework manage it |
| Running backfill in one huge transaction | Increases locks, memory, transaction logs, and impacts workload | Run batches in separate transactions |
| Non-idempotent backfill | Retries may overwrite already-assigned IDs | Update only nodes missing the property |
| Running backfill before all new writers are deployed | Old instances keep creating nodes without `appId` | Drain old writers or repeat backfill |
| Removing old ID mappings too early | Old clients, events, or jobs cannot find nodes | Maintain compatibility for a measured duration |
| Using `id(n)` to build business IDs | Internal IDs are unstable and reusable | Generate dedicated UUIDs/business IDs |
| Forgetting constraints when switching to property IDs | Two nodes can carry the same `appId` | Create and verify uniqueness constraints |
| Changing only code without backfilling the old graph | Old entities cannot be loaded with the new mapping | Migrate data before cutover |

## ID Migration Checklist

1. List every usage of internal IDs and element IDs in Cypher, Java Driver, APIs, and integrations.
2. Decide whether the new ID is a UUID surrogate or an immutable business key.
3. Create the uniqueness constraint for the new property.
4. Deploy writers capable of assigning the new ID to nodes created after cutover.
5. Backfill old nodes in batches with idempotent transactions.
6. Check for nodes missing IDs, duplicates, and version fields.
7. Switch SDN mapping to the new ID property.
8. Migrate APIs, events, caches, jobs, and external databases to the new ID.
9. Monitor fallbacks and legacy consumers before removing compatibility.
10. Test restore/import on another database to prove the new ID remains stable.
11. Remove internal ID dependencies after all references have migrated.
12. Retain the rollback plan, snapshots, and before/after reconciliation metrics.

When upgrading Neo4j and SDN, treat internal IDs, element IDs, and application IDs as distinct contracts. `id()` and `elementId()` locate graph elements inside the database; only a UUID or business key stored as a property can serve as a durable identifier. Safe migration requires expanding the schema, idempotent backfills, uniqueness constraints, proper version handling, and migrating all consumers before retiring legacy IDs.

Official references:

- [Spring Data Neo4j 8.2 - Handling and provisioning of unique IDs](https://docs.spring.io/spring-data/neo4j/reference/object-mapping/mapping-ids.html)
- [Spring Data Neo4j 8.2 - Metadata-based mapping, @Id and @Version](https://docs.spring.io/spring-data/neo4j/reference/object-mapping/metadata-based-mapping.html)
- [Neo4j Cypher Manual - elementId() and id()](https://neo4j.com/docs/cypher-manual/current/functions/scalar/)
- [Neo4j Java Driver Manual - Data types and mapping](https://neo4j.com/docs/java-manual/current/data-types/)
