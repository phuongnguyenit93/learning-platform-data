# Auditing Limitations When Data Is Written Outside the Entity Pipeline

## Objectives

After this lesson, you will be able to:

- Explain the operational scope of auditing in Spring Data Neo4j (SDN).
- Recognize why `@CreatedDate`, `@CreatedBy`, `@LastModifiedDate`, and `@LastModifiedBy` do not automatically update when writing via direct Cypher.
- Distinguish entity save operations from custom queries, `Neo4jClient`, Java Driver, and import tools.
- Explicitly add audit metadata in Cypher.
- Use the same transaction for business changes and audit records.
- Manage actors and timestamps consistently across requests, batch jobs, and system tasks.
- Design audit history for data updates and deletions.
- Test different write paths to detect records missing metadata.

## 1. Within What Scope Does SDN Auditing Operate?

Spring Data Neo4j integrates Spring Data Auditing to record who created or modified an entity and when the change occurred. Entities declare metadata using annotations:

- `@CreatedBy`: entity creator.
- `@CreatedDate`: entity creation timestamp.
- `@LastModifiedBy`: most recent entity modifier.
- `@LastModifiedDate`: most recent modification timestamp.

Auditing must be enabled with `@EnableNeo4jAuditing`. For entity save operations via a repository or `Neo4jTemplate`, SDN runs the mapping and auditing pipeline before generating write data. Audit values are attached to the entity before being converted into Cypher parameters.

For example, when calling:

~~~java
documents.save(document);
~~~

SDN recognizes the domain type, determines entity state, applies auditing metadata, converts the entity to write data, and executes Cypher.

The key limitation is that SDN auditing is tied to this entity pipeline. If the application mutates the graph with a hand-written Cypher query, SDN has no entity save operation on which to apply auditing metadata to the affected node or relationship.

## 2. Which Write Paths Do Not Automatically Run Entity Auditing?

The following operations can write data to Neo4j without passing through SDN's entity persistence pipeline:

| Write Path | Automatically Applies Entity Auditing? | Reason |
|---|---|---|
| `repository.save(entity)` | Yes | Entity passes through SDN's persistence pipeline |
| `neo4jTemplate.save(entity)` | Yes | Template saves domain object through mapping infrastructure |
| `Neo4jClient.query(...).run()` | No | Client executes Cypher directly without calling the entity save pipeline |
| `Driver.session().run(...)` | No | Java Driver works directly with Cypher |
| Repository method using `@Query` to `SET`, `CREATE`, `MERGE` | No | Query writes to the graph directly without performing an entity save operation |
| Import via `LOAD CSV` or ETL tools | No | Data is written inside Neo4j or by tools outside SDN |
| Cypher run from Neo4j Browser or admin scripts | No | No Spring `ApplicationContext` is involved |

A custom `@Query` can return nodes for SDN to map into entities. Mapping query results does not equate to saving an entity; auditing annotations do not automatically update metadata for changes made inside that Cypher statement itself.

Similarly, `@Transactional` only manages the transaction boundary. This annotation does not automatically inject `createdAt`, `lastModifiedAt`, or actor into queries.

## 3. Example Entity with Audit Metadata

Suppose an application manages documents:

~~~java
import java.time.Instant;

import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.annotation.Version;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Document")
public class Document {

    @Id
    private String id;

    private String title;

    @CreatedBy
    private String createdBy;

    @CreatedDate
    private Instant createdAt;

    @LastModifiedBy
    private String lastModifiedBy;

    @LastModifiedDate
    private Instant lastModifiedAt;

    @Version
    private Long version;

    protected Document() {
    }

    public Document(String id, String title) {
        this.id = id;
        this.title = title;
    }

    public String getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }

    public String getCreatedBy() {
        return createdBy;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }

    public String getLastModifiedBy() {
        return lastModifiedBy;
    }

    public Instant getLastModifiedAt() {
        return lastModifiedAt;
    }
}
~~~

Enabling auditing:

~~~java
import java.util.Optional;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.domain.AuditorAware;
import org.springframework.data.neo4j.config.EnableNeo4jAuditing;
import org.springframework.security.core.Authentication;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.context.SecurityContextHolder;

@Configuration
@EnableNeo4jAuditing(
    modifyOnCreate = true,
    auditorAwareRef = "auditorAware"
)
public class Neo4jAuditingConfiguration {

    @Bean
    AuditorAware<String> auditorAware() {
        return () -> Optional.ofNullable(
                SecurityContextHolder.getContext().getAuthentication()
            )
            .filter(authentication -> authentication.isAuthenticated()
                && !(authentication instanceof AnonymousAuthenticationToken))
            .map(Authentication::getName);
    }
}
~~~

`modifyOnCreate = true` specifies that modification metadata is also populated when creating an entity. If you only want `createdBy` and `createdAt` recorded on initial creation, configure `modifyOnCreate = false`.

`AuditorAware<String>` supplies the actor for both `@CreatedBy` and `@LastModifiedBy` fields. If the application only records creation and modification dates, there is no need to implement `AuditorAware`.

SDN uses `DateTimeProvider` to get timestamps. The default is the current time; you can configure `dateTimeProviderRef` if the application needs a consistent clock or a mock clock in tests.

Because the example uses a pre-assigned business ID, the entity includes a `@Version` field. With business IDs, SDN needs a version property to distinguish new entities from existing ones; a `null` version indicates a new entity. This field also supports optimistic locking. If using an SDN-generated ID that is `null` before the first save, SDN can recognize a new entity via its ID.

## 4. Why Doesn't Raw Cypher Automatically Know the Actor and Timestamp?

Consider the query:

~~~cypher
MATCH (d:Document {id: $id})
SET d.title = $title
RETURN d
~~~

Cypher only knows the variables passed into the query and the properties specified in `SET`. It does not know:

- Which user in Spring Security authenticated the current request.
- Which actor the application's `AuditorAware` returns.
- How `DateTimeProvider` is configured.
- The `modifyOnCreate` rule of `@EnableNeo4jAuditing`.
- Whether the entity is considered new or existing under Spring Data metadata.

That information belongs to the Spring `ApplicationContext` and entity auditing infrastructure. `Neo4jClient` and the Java Driver do not automatically invoke `AuditorAware` or `DateTimeProvider` when executing Cypher.

Therefore, when writing direct queries, the application must obtain the actor and timestamp at the service layer and pass them as Cypher parameters.

## 5. Recording Audit Metadata Manually in Cypher

A query using `MERGE` can handle both creation and update cases. Place `createdAt` and `createdBy` in the `ON CREATE` branch; update `lastModifiedAt` and `lastModifiedBy` only in the `ON MATCH` branch.

With a business ID key, enforce uniqueness at the database level:

~~~cypher
CREATE CONSTRAINT document_id_unique IF NOT EXISTS
FOR (d:Document)
REQUIRE d.id IS UNIQUE
~~~

~~~cypher
MERGE (d:Document {id: $id})
ON CREATE SET
    d.title = $title,
    d.createdAt = $now,
    d.createdBy = $actor,
    d.lastModifiedAt = $now,
    d.lastModifiedBy = $actor,
    d.version = 0
ON MATCH SET
    d.title = $title,
    d.lastModifiedAt = $now,
    d.lastModifiedBy = $actor,
    d.version = coalesce(d.version, 0) + 1
RETURN d.id AS id
~~~

The rules here:

- Creation: write both creation metadata and modification metadata.
- Update: preserve `createdAt` and `createdBy`.
- Every update: replace `lastModifiedAt` and `lastModifiedBy`.
- The same query can be invoked repeatedly without overwriting initial creation metadata.

Example service using `Neo4jClient`:

~~~java
import java.time.ZonedDateTime;
import java.time.ZoneOffset;

import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class DocumentWriter {

    private final Neo4jClient client;
    private final CurrentActor currentActor;

    public DocumentWriter(
            Neo4jClient client,
            CurrentActor currentActor
    ) {
        this.client = client;
        this.currentActor = currentActor;
    }

    @Transactional
    public String saveDocument(String id, String title) {
        String actor = currentActor.requireActor();
        ZonedDateTime now = ZonedDateTime.now(ZoneOffset.UTC);

        return client.query("""
                MERGE (d:Document {id: $id})
                ON CREATE SET
                    d.title = $title,
                    d.createdAt = $now,
                    d.createdBy = $actor,
                    d.lastModifiedAt = $now,
                    d.lastModifiedBy = $actor,
                    d.version = 0
                ON MATCH SET
                    d.title = $title,
                    d.lastModifiedAt = $now,
                    d.lastModifiedBy = $actor,
                    d.version = coalesce(d.version, 0) + 1
                RETURN d.id AS id
                """)
            .bind(id).to("id")
            .bind(title).to("title")
            .bind(now).to("now")
            .bind(actor).to("actor")
            .fetchAs(String.class)
            .one()
            .orElseThrow();
    }
}
~~~

Define this small abstraction in the application layer:

~~~java
public interface CurrentActor {
    String requireActor();
}
~~~

`CurrentActor` is an application abstraction for retrieving the authenticated principal. For example, it can be implemented on top of Spring Security, but you should never accept an arbitrary actor from a request body and write it straight into audit fields.

The example uses UTC `ZonedDateTime` to pass an explicit timestamp value into Neo4j. The query initializes `version = 0` and increments `version` in the update branch to stay in sync with the entity's `@Version` field. This query does not yet compare an expected version; if full optimistic locking is needed for direct write paths, use the `expectedVersion` check pattern in section 10. If the system chooses to use Cypher's `datetime()`, enforce that rule consistently across all write paths. Avoid having one flow use the application clock and another use the database clock without clearly defining timestamp semantics.

## 6. Separating User Actors and System Actors

Not every write operation comes from an HTTP request. Data can be updated by:

- Scheduled jobs running periodically.
- Batch imports.
- Message consumers.
- Maintenance scripts.
- Synchronization tasks from external systems.

In these flows, `SecurityContextHolder` may have no authentication. `AuditorAware` may return `Optional.empty()` if no principal is found.

Define clear system actors, for example:

| Actor Type | Suggested Audit Value |
|---|---|
| Logged-in user | Stable user ID |
| Batch import | `system:catalog-import` |
| Scheduler | `system:nightly-sync` |
| Message consumer | `service:order-consumer` |
| Operations script | Authenticated operator account |

Use a consistent actor format and store stable IDs rather than mutable display names.

For async flows, messages should carry a correlation ID and authenticated source metadata. Consumers should derive the actor from service identity or trusted metadata rather than blindly trusting an arbitrary actor string sent by a producer.

## 7. Ensuring Business Data and Audits Are Written in the Same Transaction

When a query both updates a node and creates an audit event, execute both within the same transaction. If either part fails, both the business change and the audit event must roll back.

Example updating a `Document` and creating history:

~~~cypher
MATCH (d:Document {id: $id})
SET d.title = $title,
    d.lastModifiedAt = $now,
    d.lastModifiedBy = $actor
CREATE (:DocumentAuditEvent {
    eventId: $eventId,
    documentId: d.id,
    action: 'UPDATED',
    actor: $actor,
    occurredAt: $now,
    changedFields: $changedFields
})
RETURN d.id AS id
~~~

The service can invoke this query inside a `@Transactional` method. If using a `Neo4jClient` configured with the same Driver and transaction infrastructure as SDN, the query can participate in the active Spring transaction.

Points to ensure:

- Generate a unique `eventId` for the audit event.
- Pass the same `$now` and `$actor` to both the node update and the event.
- Create a uniqueness constraint on `DocumentAuditEvent.eventId`.
- If the `Document` is not found, the query does not create an event.
- If business rules require the event and node update to coexist atomically, keep them in the same transaction.

Constraint example:

~~~cypher
CREATE CONSTRAINT document_audit_event_id_unique IF NOT EXISTS
FOR (e:DocumentAuditEvent)
REQUIRE e.eventId IS UNIQUE
~~~

If audit events are forwarded to a message broker or external logging system, consider a transactional outbox. Save the outbox event in the same transaction as the `Document`; a worker publishes the event after commit. Sending a message directly inside the transaction does not roll back the message if Neo4j rolls back.

## 8. Audit Metadata and Audit History Serve Different Purposes

The four common audit annotations only represent current metadata:

| Field | Meaning |
|---|---|
| `createdBy` | Who created the entity |
| `createdAt` | When the entity was created |
| `lastModifiedBy` | Who last modified the entity |
| `lastModifiedAt` | When the entity was last modified |

They do not store a complete history of changes.

If a `Document` is edited 20 times, `lastModifiedBy` and `lastModifiedAt` only show the most recent edit. They do not reveal what the `title` changed from and to across the previous 19 edits.

If full history is needed, create dedicated event nodes:

~~~text
(:Document)-[:HAS_AUDIT_EVENT]->(:DocumentAuditEvent)
~~~

An event can store:

- `eventId`: unique identifier.
- `documentId`: ID of the related document.
- `action`: `CREATED`, `UPDATED`, or `DELETED`.
- `actor`: user or service performing the action.
- `occurredAt`: timestamp when it occurred.
- `changedFields`: list of changed fields.
- `before` and `after`: values to preserve if data policy permits.

For sensitive data, avoid storing full snapshots unnecessarily. Restrict fields, retention periods, and read access to audit history according to security policy.

If relationships also need auditing, apply a similar contract to relationship properties or create dedicated events containing both endpoint IDs, relationship type, actor, and timestamp. Updating relationships via direct Cypher likewise does not trigger auditing on relationship entity properties.

## 9. Handling Delete Operations

When hard-deleting a node, audit metadata stored on that node is deleted too. Therefore, if deletion traceability is needed, create an audit event before deleting the node in the same transaction.

`Created`/`LastModified` annotations do not automatically create `deletedBy`, `deletedAt`, or a tombstone when calling `repository.delete(entity)`. If a deletion trail must be preserved, the application must write a separate event or switch to soft deletes before physical removal according to retention policy.

~~~cypher
MATCH (d:Document {id: $id})
CREATE (:DocumentAuditEvent {
    eventId: $eventId,
    documentId: d.id,
    action: 'DELETED',
    actor: $actor,
    occurredAt: $now
})
DETACH DELETE d
RETURN $eventId AS eventId
~~~

The event retains the document ID and deleter details after the original node is deleted.

If business logic requires recovery or preserving data trails, consider soft deletes:

~~~cypher
MATCH (d:Document {id: $id})
SET d.deleted = true,
    d.deletedAt = $now,
    d.deletedBy = $actor,
    d.lastModifiedAt = $now,
    d.lastModifiedBy = $actor
RETURN d.id AS id
~~~

Soft delete retains the node and audit metadata for querying or restoration per policy. Clearly specify whether business queries must filter out nodes with `deleted = true`.

## 10. Sharing Audit Rules Across Multiple Write Paths

An application may have several paths updating the same node type: repository save, custom `@Query`, `Neo4jClient`, imports, and batch jobs. If each path invents its own field names or timestamp calculation, audit data becomes inconsistent.

Define a shared contract:

| Rule | Standardized Value |
|---|---|
| Actor fields | `createdBy`, `lastModifiedBy` |
| Time fields | `createdAt`, `lastModifiedAt` |
| Timezone | UTC |
| Actor format | Stable user ID or service ID |
| Creation | Write both `created` and `lastModified` |
| Update | Preserve `created`, update `lastModified` |
| Deletion | Audit event or soft delete |
| History | Append-only events when full traceability is required |

You can group queries into a repository fragment or a dedicated service so components do not reimplement audit logic. For external imports, provide an equivalent data contract and Cypher template.

If an operation only goes through `repository.save(entity)`, let SDN auditing do the work. If an operation writes via direct Cypher, pass the actor and timestamp explicitly. Avoid having auditing update an entity while simultaneously assigning the same fields manually in a callback without clear ordering and ownership rules.

Raw Cypher also does not automatically enforce SDN's optimistic locking. If the entity uses `@Version`, custom queries must check the expected version in `MATCH`/`WHERE` and increment version on update; otherwise, a direct write path can bypass the concurrent update detection provided by `repository.save`.

Example update with version check:

~~~cypher
MATCH (d:Document {id: $id, version: $expectedVersion})
SET d.title = $title,
    d.version = d.version + 1,
    d.lastModifiedAt = $now,
    d.lastModifiedBy = $actor
RETURN d.id AS id,
       d.version AS version
~~~

If the query returns no record, either the document does not exist or the version has changed. The service should distinguish the two cases based on business needs and return a conflict error when detecting that data was updated by another transaction.

## 11. Testing Auditing Boundaries Across Write Paths

Test each write path individually to confirm where auditing is automatic and where manual assignment is required.

### Testing Entity Save

With `@EnableNeo4jAuditing`, save a `Document` via the repository and verify the four audit fields are populated as configured:

~~~java
Document saved = documents.save(
    new Document("doc-101", "Graph Basics")
);

assertThat(saved.getCreatedBy()).isEqualTo("alice");
assertThat(saved.getCreatedAt()).isNotNull();
assertThat(saved.getLastModifiedBy()).isEqualTo("alice");
assertThat(saved.getLastModifiedAt()).isNotNull();
~~~

The result depends on `modifyOnCreate`. If `modifyOnCreate = false` is set, do not expect `LastModified` fields to be populated on initial creation.

### Testing That Raw Cypher Does Not Automatically Trigger Auditing

Create a node using `Neo4jClient` without assigning audit fields:

~~~java
client.query("""
        CREATE (:Document {id: $id, title: $title})
        """)
    .bind("doc-raw").to("id")
    .bind("Raw Cypher").to("title")
    .run();
~~~

Read back directly with Cypher and verify audit fields do not appear automatically. This test demonstrates that `Neo4jClient` does not invoke the entity auditing pipeline.

### Testing Raw Cypher with Explicit Audit Assignment

Run the `MERGE` query from section 5 with a fixed actor and timestamp. Then verify:

- First run: `createdBy` and `createdAt` are recorded.
- Subsequent update: `createdBy` and `createdAt` remain unchanged.
- `lastModifiedBy` and `lastModifiedAt` change for the update.
- Repeated queries do not create duplicate `Document` nodes if ID is unique.

### Testing Rollback

Inside a `@Transactional` method, update a `Document` and create a `DocumentAuditEvent`, then intentionally throw an exception. Verify that neither the `Document` update nor the event is committed.

Do not inspect only the returned Java object. Re-read properties and events directly from Neo4j to verify persisted state.

## 12. Common Mistakes

| Symptom | Cause | Resolution |
|---|---|---|
| `@LastModifiedDate` unchanged after custom query | Custom Cypher does not run entity auditing | Assign `lastModifiedAt` inside the query |
| `@CreatedBy` empty during import | Import lacks a Spring Security principal or `AuditorAware` context | Pass an explicit system actor |
| Update query overwrites `createdAt` | Re-assigning creation fields in every branch | Write creation fields only in the creation branch |
| Raw Cypher lacks audit metadata | No entity save lifecycle | Add actor/time parameters and `SET` them |
| `@Transactional` used yet audits remain empty | Transactions do not automatically add metadata | Write audit fields in the query or use entity save |
| Inconsistent `lastModifiedAt` | Different write paths use different clocks or timezones | Use `DateTimeProvider` or a shared UTC rule |
| Audit event exists while node update failed | Event and node were not in the same transaction | Combine them into one transaction |
| Deleting node loses audit | Audit data existed only on the deleted node | Write a separate event or use soft delete |
| Batch job writes empty actor | No user principal present | Use a service/job identifier actor |
| Audit history only shows the last edit | Only storing the four current metadata fields | Create a dedicated event history |

## 13. Practice Exercise

Create an `Article` entity with `createdBy`, `createdAt`, `lastModifiedBy`, and `lastModifiedAt` fields.

Tasks:

1. Enable `@EnableNeo4jAuditing`.
2. Create an `AuditorAware<String>` retrieving the actor from Spring Security.
3. Save an `Article` using a repository and verify metadata is populated.
4. Update the `Article` using a repository and verify modification metadata changes.
5. Write a custom `@Query` using `SET` to update `title`; verify auditing does not run automatically for that query.
6. Rewrite the query by passing `actor` and `now`, then update `lastModifiedBy` and `lastModifiedAt`.
7. Create a batch job using the actor `system:article-import`.
8. Create an `ArticleAuditEvent` in the same transaction as the `Article` update.
9. Write a query that deletes the `Article` while preserving the audit event.
10. Write integration tests for rollback, repeated updates, and deletion.

Self-check questions:

- At what stage in the entity save process does SDN auditing run?
- Why does `Neo4jClient` not automatically invoke `AuditorAware`?
- Does `@Transactional` automatically update `lastModifiedAt`?
- Why does a custom `@Query` writing nodes not automatically apply auditing?
- When updating with `MERGE`, which branch should set `createdAt`?
- How do you audit a batch job that has no logged-in user?
- Why do the four auditing fields not replace an audit history?
- When hard-deleting a node, what must be done to preserve a record of the operation?

## Conclusion

Spring Data Neo4j auditing works alongside the domain entity persistence pipeline. When an application writes to the graph using custom Cypher, `Neo4jClient`, the Java Driver, or import tools, auditing annotations do not automatically update metadata for the affected nodes and relationships. `@Transactional` likewise only manages commit/rollback and does not automatically supply actor or timestamp values.

For write paths outside the entity lifecycle, pass an authenticated actor and timestamp following a consistent policy, and update audit fields directly in Cypher. Preserve `created` metadata on creation, and update only `lastModified` metadata on updates. If a complete history or deletion traceability is needed, record dedicated audit events in the same transaction as the business change.

## References

- [Spring Data Neo4j 8.1.2 FAQ: Auditing entities and configuration](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Spring Data Neo4j: Auditing](https://docs.spring.io/spring-data/neo4j/reference/auditing.html)
- [Spring Data Neo4j: Business ID, new entity detection and @Version](https://docs.spring.io/spring-data/neo4j/reference/object-mapping/mapping-ids.html)
- [Spring Data Commons: Auditing](https://docs.spring.io/spring-data/commons/reference/auditing.html)
- [Spring Data Neo4j: Neo4jClient](https://docs.spring.io/spring-data/neo4j/reference/appendix/neo4j-client.html)
