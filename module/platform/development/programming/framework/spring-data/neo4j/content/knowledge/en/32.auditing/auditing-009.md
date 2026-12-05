# Distinguishing Last-Modified Metadata from Complete Change History

Spring Data Neo4j (SDN) supports auditing to record who created an entity, who modified it, and when those operations occurred. The `@CreatedBy`, `@CreatedDate`, `@LastModifiedBy`, and `@LastModifiedDate` fields are very useful for admin screens, tracing most recent accountability, and checking update timestamps.

However, auditing metadata on an entity only describes the current creation/modification state. When an entity is updated multiple times, `@LastModifiedBy` and `@LastModifiedDate` are updated to reflect the latest edit; values from previous edits are not automatically kept as a list. If business requirements demand knowing all modified contents, before/after values, who performed each edit, and when each edit happened, the application must design a separate history mechanism such as append-only audit events or revision snapshots. For capturing database-level changes to synchronize systems, consider Neo4j Change Data Capture (CDC) if your edition and configuration support it.

## 1. What Does Auditing Metadata Store?

Spring Data Auditing provides four commonly used annotations:

| Annotation | Meaning | Data Retained on the Entity |
| --- | --- | --- |
| `@CreatedBy` | Principal who created the entity | Creator |
| `@CreatedDate` | Timestamp when the entity was created | Creation timestamp |
| `@LastModifiedBy` | Principal who last modified the entity | Most recent modifier |
| `@LastModifiedDate` | Timestamp when the entity was last modified | Most recent modification timestamp |

For example, a document is created by `alice`, then edited by `bob` and `carol`:

| Operation | Actor | Timestamp |
| --- | --- | --- |
| Create | alice | 09:00 |
| Edit 1 | bob | 10:15 |
| Edit 2 | carol | 14:30 |

After the final edit, the metadata on the node might look like:

```text
createdBy       = "alice"
createdAt       = 09:00
lastModifiedBy  = "carol"
lastModifiedAt  = 14:30
```

The node no longer shows that `bob` edited it at 10:15, which field changed, or what the previous value was. Auditing retains creation and most recent edit metadata; it does not automatically create a new record for each save.

## 2. Configuring Auditing in Spring Data Neo4j

Declare auditing metadata on the entity and enable auditing infrastructure:

```java
import java.time.Instant;

import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.annotation.Version;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Document")
public class Document {

    @Id
    private String documentId;

    @Version
    private Long version;

    private String title;

    private String body;

    @CreatedBy
    private String createdBy;

    @CreatedDate
    private Instant createdAt;

    @LastModifiedBy
    private String lastModifiedBy;

    @LastModifiedDate
    private Instant lastModifiedAt;

    public String getDocumentId() { return documentId; }
    public Long getVersion() { return version; }
    public String getTitle() { return title; }
    public String getBody() { return body; }
    public String getCreatedBy() { return createdBy; }
    public Instant getCreatedAt() { return createdAt; }
    public String getLastModifiedBy() { return lastModifiedBy; }
    public Instant getLastModifiedAt() { return lastModifiedAt; }

    public void rename(String newTitle) {
        this.title = newTitle;
    }
}
```

Because `documentId` is an application-assigned business ID, the entity also uses a `Long` `@Version` field so SDN can distinguish a new object (version `null`) from an already persisted entity. Create a uniqueness constraint for the business ID:

```cypher
CREATE CONSTRAINT document_id_unique IF NOT EXISTS
FOR (d:Document)
REQUIRE d.documentId IS UNIQUE
```

Repository used to read and save entities:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface DocumentRepository extends Neo4jRepository<Document, String> {
}
```

```java
import java.util.Optional;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.domain.AuditorAware;
import org.springframework.data.neo4j.config.EnableNeo4jAuditing;

@Configuration
@EnableNeo4jAuditing(auditorAwareRef = "auditorProvider")
public class Neo4jAuditingConfiguration {

    @Bean
    AuditorAware<String> auditorProvider() {
        return () -> Optional.of("document-service");
    }
}
```

In a real application, `AuditorAware` should retrieve the principal from Spring Security or a trusted request context. The fixed string `document-service` in the example is only an illustrative placeholder. If you only need creation/modification dates without an actor, declaring `AuditorAware` is not required.

Auditing must be explicitly enabled with `@EnableNeo4jAuditing`. The annotations only mark the fields; the auditing infrastructure itself populates values during SDN's persistence lifecycle. If the application updates entities using custom Cypher via `Neo4jClient` or the Driver, do not assume auditing callbacks will run automatically for that statement.

## 3. `@LastModified*` Is Not a Change History

Suppose an entity is updated five times. Auditing does not create five versions of metadata on the node. It overwrites the most recent modification information:

```mermaid
flowchart TD
    A[Document created] --> B[createdBy = alice]
    B --> C[Edit 1: bob]
    C --> D[lastModifiedBy = bob]
    D --> E[Edit 2: carol]
    E --> F[lastModifiedBy = carol]
    F --> G[Node only retains latest edit metadata]
```

Auditing metadata is suitable for answering:

- Who created this document?
- When was this document created?
- Who was the most recent editor?
- When did the most recent edit occur?

It is insufficient for answering:

- Who edited the document in each previous revision?
- Before and after each edit, what values did a field hold?
- How many edits occurred within a given time range?
- Which values has a field transitioned through?
- Who deleted a relationship or a node?

If you need answers to the second group of questions, changes must be stored as dedicated historical data or handled via an appropriate change capture mechanism.

## 4. Distinguishing Auditing, `@Version`, and Full History

These concepts serve different purposes:

| Mechanism | Question Answered | Stores Every Change? |
| --- | --- | --- |
| Auditing metadata | Who created, who last modified, and when? | No |
| `@Version` | Has the entity been updated since I read it? | No; version is merely a revision number for optimistic locking |
| Audit-event log | What operation occurred, by whom, and what changed? | Yes, if the application writes an event per tracked operation |
| Revision snapshot | What was the entity's full state after each save? | Yes, if the application stores a snapshot per revision |
| Neo4j CDC | Which database changes were committed? | Provides a change stream within CDC and transaction log retention limits |

Do not use `@Version` as an audit log. Version `5` indicates the entity went through several updates managed by a version-aware persistence path, but it does not reveal who made the edits, which fields changed, or the contents of earlier versions.

## 5. Storing History with Append-Only Audit-Event Nodes

A direct pattern in a graph is to create a separate history node for each operation:

```mermaid
flowchart LR
    D[Document] -->|HAS_AUDIT_EVENT| E1[AuditEvent v1]
    D -->|HAS_AUDIT_EVENT| E2[AuditEvent v2]
    D -->|HAS_AUDIT_EVENT| E3[AuditEvent v3]
```

Each `AuditEvent` records an action that occurred. Example:

```text
(:Document {
  documentId: "DOC-001",
  title: "System Design",
  lastModifiedBy: "carol",
  lastModifiedAt: ...,
  version: 3
})
  -[:HAS_AUDIT_EVENT]->
(:DocumentAuditEvent {
  eventId: "...",
  eventType: "TITLE_CHANGED",
  actorId: "bob",
  occurredAt: ...,
  entityVersion: 2,
  beforeTitle: "Initial Design",
  afterTitle: "System Design"
})
```

The main node still holds the current state and auditing metadata. Each change creates a new `DocumentAuditEvent` node; older events are not overwritten.

### Designing Audit Event Properties

An event should typically include:

| Property | Purpose |
| --- | --- |
| `eventId` | Unique ID of the event, supporting idempotency |
| `eventType` | Type of action, e.g., `DOCUMENT_CREATED`, `TITLE_CHANGED`, `DOCUMENT_ARCHIVED` |
| `entityId` or relationship to entity | Identifies the modified subject |
| `actorId` | Performing user or service account |
| `occurredAt` | Business timestamp when the action happened |
| `entityVersion` | Entity version after the operation, if versioned |
| `before...` / `after...` | Before and after values of tracked fields |
| `changedFields` | List of changed fields |
| `correlationId` | Links the event to a request or workflow |
| `schemaVersion` | Event structure version to support schema evolution |

In Neo4j, a node property cannot be an arbitrary nested map. For complex before/after data, use clearly named flat properties, child nodes, or serialize the payload to a JSON string if you accept trading off per-field queryability. Do not pass a Java `Map` directly as a node property.

Create a uniqueness constraint for the event ID:

```cypher
CREATE CONSTRAINT document_audit_event_id IF NOT EXISTS
FOR (e:DocumentAuditEvent)
REQUIRE e.eventId IS UNIQUE
```

If the document's business ID does not yet have a constraint, create a separate uniqueness constraint for `Document.documentId`.

## 6. Writing the Entity and Audit Event in the Same Transaction

If history is a mandatory business requirement, update the entity and append the audit event within the same Neo4j transaction. When either operation fails, both must roll back. Example title-renaming service:

```java
import java.util.Objects;

import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class DocumentService {

    private final DocumentRepository documentRepository;
    private final Neo4jClient neo4jClient;

    public DocumentService(
        DocumentRepository documentRepository,
        Neo4jClient neo4jClient
    ) {
        this.documentRepository = documentRepository;
        this.neo4jClient = neo4jClient;
    }

    @Transactional
    public Document rename(
        String documentId,
        String newTitle,
        String actorId,
        String eventId
    ) {
        Document current = documentRepository.findById(documentId)
            .orElseThrow(() -> new IllegalArgumentException("Document not found"));

        String oldTitle = current.getTitle();
        if (Objects.equals(oldTitle, newTitle)) {
            return current;
        }

        current.rename(newTitle);
        Document saved = documentRepository.save(current);

        neo4jClient.query("""
                MATCH (d:Document {documentId: $documentId})
                CREATE (d)-[:HAS_AUDIT_EVENT]->(e:DocumentAuditEvent {
                    eventId: $eventId,
                    eventType: 'TITLE_CHANGED',
                    actorId: $actorId,
                    occurredAt: datetime(),
                    entityVersion: $entityVersion,
                    beforeTitle: $beforeTitle,
                    afterTitle: $afterTitle,
                    changedFields: ['title']
                })
                RETURN e.eventId AS eventId
                """)
            .bind(documentId).to("documentId")
            .bind(eventId).to("eventId")
            .bind(actorId).to("actorId")
            .bind(saved.getVersion()).to("entityVersion")
            .bind(oldTitle).to("beforeTitle")
            .bind(saved.getTitle()).to("afterTitle")
            .fetch()
            .one()
            .orElseThrow(() -> new IllegalStateException("Audit event was not created"));

        return saved;
    }
}
```

Key points in this example:

1. The service reads the current entity and retains the value before modification.
2. `save(current)` updates the entity; if the entity uses `@Version`, SDN checks optimistic locking and returns the new version.
3. `Neo4jClient` creates the event node and the relationship linking it to the document.
4. `@Transactional` spans both the repository and the client, so they must share the same Neo4j `Driver` and transaction manager.
5. If event creation fails, the exception exits the method and rolls back both the document update and the event.

`actorId` in the example must come from a server-verified security context or service identity. Do not accept an arbitrary actor from a request body, because clients could spoof the actor. In a real system, a shared `AuditorAware` or current-actor abstraction can serve both auditing metadata and audit events.

`eventId` should be generated at the command boundary and kept constant across retries of the same command. The uniqueness constraint rejects duplicate event IDs; if you need to support clients retrying requests after a lost response, the service should check whether the idempotency key has already been processed and return the previously recorded result rather than reapplying the change.

The custom query here creates the event node; it does not automatically invoke auditing callbacks for the entity. `documentRepository.save(...)` is the SDN operation that manages auditing metadata, while the custom query only records history. Keep both within the same transaction.

## 7. Reading an Entity's History

Retrieve events ordered by version:

```cypher
MATCH (d:Document {documentId: $documentId})
      -[:HAS_AUDIT_EVENT]->(e:DocumentAuditEvent)
RETURN e.eventId AS eventId,
       e.eventType AS eventType,
       e.actorId AS actorId,
       e.occurredAt AS occurredAt,
       e.entityVersion AS entityVersion,
       e.beforeTitle AS beforeTitle,
       e.afterTitle AS afterTitle,
       e.changedFields AS changedFields
ORDER BY e.entityVersion ASC
```

If each entity update generates exactly one event and version increments sequentially, `entityVersion` provides a reliable order for presenting an entity's history. Timestamps can collide or have varying precision, so do not rely solely on timestamps to order closely spaced changes.

You can fetch the latest edit from the current entity via auditing metadata, while fetching detailed history from event nodes. The two queries serve two distinct needs.

## 8. Delta Audit Events or Revision Snapshots?

There are two common approaches for storing application-level history:

| Strategy | Contents per Record | Advantages | Trade-offs |
| --- | --- | --- | --- |
| Delta/event log | Action and changed fields, including before/after values | Lightweight; easy to answer who changed which field | Reconstructing the full entity requires replaying events in order |
| Revision snapshot | Full capture of entity state after each save | Easy to inspect state at a specific revision | Consumes more storage and may duplicate lots of data |

### Delta Event

Example of an event storing only the changed field:

```text
eventType: "DOCUMENT_RENAMED"
entityVersion: 4
beforeTitle: "Draft"
afterTitle: "Published"
changedFields: ["title"]
```

Delta events fit well when a UI needs a timeline or list of changes. With many fields and data types, define an explicit event schema rather than storing an uncontrolled free-form map.

### Revision Snapshot

Example where each revision stores the full state needed for restoration:

```text
(:Document)-[:HAS_REVISION]->(:DocumentRevision {
  revision: 4,
  capturedAt: ...,
  actorId: "carol",
  title: "Published",
  body: "Full content...",
  status: "PUBLISHED"
})
```

Snapshots fit well when you need to quickly view or restore historical states. Snapshots can be saved on every change or periodically, combining the latest snapshot with subsequent deltas. Clearly define which fields belong in snapshots; avoid storing tokens, passwords, sensitive personal data, or unnecessary payloads.

## 9. Is Event Sourcing the Same as an Audit Log?

An audit log and event sourcing may use similar-looking events, but their goals differ:

- An **audit log** records actions for traceability, compliance, or investigation. The current entity usually remains the primary source for reads/writes.
- **Event sourcing** treats the sequence of domain events as the source of truth; current state is reconstructed by applying events in order.

Do not call a simple audit table event sourcing if the application still updates the current entity independently and the events are insufficient to rebuild state. Event sourcing requires stable event schemas, versioning rules, replay, idempotency, out-of-order event handling, and snapshot strategies.

If the requirement is simply seeing who changed what, append-only audit-event nodes are usually much simpler than full event sourcing.

## 10. Neo4j CDC: Capturing Changes at the Database Level

Neo4j Change Data Capture (CDC) is a database capability that captures node and relationship changes from the transaction log, allowing clients to query or consume change events. CDC is well suited when you need to sync Neo4j to another system, build data pipelines, or process committed changes without adding an audit node per entity.

According to current Neo4j documentation, CDC is available in Neo4j Enterprise Edition and supported Aura tiers such as AuraDB Business Critical and Virtual Dedicated Cloud. CDC was introduced in Neo4j 5.13; it is not enabled or available by default on every edition or Aura tier.

Two primary capture modes:

| Mode | Change Data |
| --- | --- |
| `DIFF` | Added, updated, or deleted properties/labels |
| `FULL` | Full before and after state of modified entities |

CDC defaults to `OFF`. On self-managed Enterprise, a database can be created or configured with `txLogEnrichment`:

```cypher
CREATE DATABASE audit_source IF NOT EXISTS
OPTIONS {txLogEnrichment: "FULL"}
```

Or change the mode for an existing database:

```cypher
ALTER DATABASE audit_source SET OPTION txLogEnrichment "DIFF"
```

Enabling CDC requires appropriate database administration privileges. Switching between `DIFF` and `FULL` alters the event structure; consumers must support the corresponding format.

### Reading Change Events with CDC Procedures

Once CDC is enabled, you can retrieve the current change identifier:

```cypher
CALL db.cdc.current()
```

After a transaction creates or modifies nodes, query changes after the previous identifier:

```cypher
CALL db.cdc.query($previousChangeId)
YIELD id, txId, seq, metadata, event
RETURN id, txId, seq, metadata, event
```

`metadata` contains transaction details such as start/commit timestamps and user/connection information depending on the environment. `event` describes the modified node or relationship, including the operation and before/after state according to the capture mode.

### CDC Does Not Automatically Become Long-Term Audit History

CDC stores data in the transaction log. The ability to re-read changes depends on transaction log retention; once old logs are pruned, consumers can no longer query the lost change events. Therefore:

- Consumers must checkpoint change identifiers and resume safely after restarts.
- Monitor lag and configure retention to match downtime tolerance.
- CDC introduces transaction log write overhead and requires disk capacity planning.
- Changes using direct write paths such as certain import/load commands may bypass the transaction layer and not be captured by CDC.
- CDC is a database-level change stream; it has no inherent knowledge of business semantics like "approve contract" or "transfer ownership".
- `seq` helps distinguish changes within the same transaction, though the order of returned events does not necessarily reflect the exact execution order of operations inside the transaction.

If compliance requires retaining history for years, persist CDC events to durable storage or design a business audit log. Do not rely on transaction log retention as a permanent audit retention policy.

## 11. Comparing the Options

| Criterion | Auditing Metadata | Audit-Event Node | Revision Snapshot | Neo4j CDC |
| --- | --- | --- | --- | --- |
| Who created / last modified | Yes | Can store | Can store | Has transaction metadata depending on configuration |
| History of every edit | No | Yes | Yes | Yes within retention window |
| Before/after values | No | Yes if designed into events | Yes, full snapshot state | Yes via DIFF/FULL |
| Business semantics | Basic metadata | Can describe domain actions | Stores state by revision | Database-level changes |
| Same transaction as entity update | Auditing callback runs during persistence | Can write in same transaction | Can write in same transaction | Captured from transaction log |
| Special edition/tier required | No | No | No | Yes; check edition/tier and version |
| Long-term storage | Current state only | Managed by application | Managed by application | Depends on transaction-log retention if not exported |

Selection guidance:

- Only need to display last editor and timestamp: use auditing metadata.
- Need a timeline of who changed which field: use append-only audit-event nodes.
- Need to view or restore full state at each revision: use revision snapshots.
- Need to synchronize database changes to multiple systems: consider CDC and a dedicated consumer.
- Need to reconstruct state from a stream of domain events: deliberately design event sourcing.

## 12. Application Events, Callbacks, and Outbox

Entity callbacks and application events do not automatically replace audit history:

- `BeforeBindCallback` runs before entity binding; suitable for normalizing or enriching metadata, but does not retain old values unless the application reads and stores them.
- Application events can notify that an action occurred. Listeners running asynchronously or after commit do not automatically share the entity update's transaction.
- If recording an audit event in Neo4j is mandatory, create the event node within the same transaction as the entity update.
- If publishing events to Kafka, webhooks, or external systems, use the outbox pattern or a reliable delivery mechanism. Sending messages directly before commit can emit notifications for changes that later roll back.

An outbox design typically writes an `OutboxEvent` in the same transaction as the entity, after which a worker reads and publishes it; consumers must be idempotent because messages may be redelivered.

## 13. Security and History Quality Considerations

**Audit logs should be append-only.** Restrict edit/delete permissions on events after writing. If historical corrections are needed, append a new compensating event while preserving the prior trail.

**Record actors from trusted sources.** Obtain the actor from a verified security context or service identity. Never trust a client-supplied `actorId`.

**Store only necessary data.** Avoid copying passwords, tokens, sensitive personal data, or large payloads into before/after fields. Store field names and masked values where appropriate.

**Establish a retention policy.** Define event retention duration, archival workflows, legal deletion compliance, and backup handling. Append-only does not mean keeping all data indefinitely regardless of policy.

**Ensure idempotency.** If requests can be retried, use a stable event ID per command or an idempotency key to avoid creating duplicate audit events for the same business operation.

**Preserve ordering.** Use entity version or an application-managed sequence to order events for an entity. Do not assume timestamps can disambiguate nearly simultaneous changes.

**Do not use an audit log in place of optimistic locking.** An audit log shows that a change occurred; `@Version` detects stale updates. A system may need both.

## 14. Testing Auditing and History

An integration test should verify both current metadata and history:

1. Create a document as actor `alice`; verify `createdBy` and `createdAt` are populated.
2. Rename the title as actor `bob`; verify `lastModifiedBy` and `lastModifiedAt` reflect the new edit.
3. Rename the title again as actor `carol`; verify current metadata updates to `carol`.
4. Query `DocumentAuditEvent`; verify both events exist with the right actors and before/after values.
5. Inject a failure during audit event creation; verify the document update also rolls back.
6. Resend the same command/idempotency key; verify no duplicate event is generated.
7. Verify users without permission to read audit history cannot access event nodes.

Expected results after two edits:

| Source | Result |
| --- | --- |
| `Document` node | `createdBy = alice`, `lastModifiedBy = carol` |
| Event 1 | `actorId = bob`, title from `Draft` to `Design` |
| Event 2 | `actorId = carol`, title from `Design` to `Published` |

Tests must run against real Neo4j or Testcontainers to verify transaction rollbacks and mapping. Unit mocking a standalone callback does not prove that audit nodes committed alongside the entity.

## 15. Common Issues

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Only the last editor is visible | Treating `@LastModifiedBy` as if it were history | Add an audit-event log or revision snapshots |
| No before-edit values | Only saving the entity after mutation | Read old values before mutating, or use snapshots/CDC |
| Entity update succeeds but event is missing | Writing event outside the transaction or swallowing exceptions | Write in the same transaction and let failures trigger rollback |
| Duplicate events created on retry | Missing idempotency key / stable event ID | Use a unique event ID and constraint |
| Custom Cypher does not update auditing fields | Bypassing SDN auditing callbacks | Update metadata explicitly or use the SDN persistence path |
| Cannot see older changes via CDC | Transaction log pruned or CDC not enabled | Check mode, retention, and checkpoints; persist events long-term |
| Unknown who performed the change | `AuditorAware` fails to retrieve principal | Configure auditor from security context/service identity |
| Audit event contains sensitive data | Saving unfiltered full payloads | Mask/redact and restrict recorded fields |

## 16. Strategy Selection Checklist

1. Decide whether you only need creation/last-modified metadata or per-change history.
2. Use `@Created*` and `@LastModified*` for current metadata.
3. Use `@Version` separately for optimistic locking; do not treat version as history.
4. If business auditing is required, design an event schema and append-only nodes.
5. Write the entity and audit event in the same Neo4j transaction.
6. Store actor, timestamp, event type, entity version, correlation ID, and necessary before/after values.
7. Create uniqueness constraints for event IDs and business IDs as appropriate.
8. If snapshots are needed, define all included fields and retention policies.
9. Choose CDC only when edition/tier supports it; configure mode, retention, and consumer checkpoints.
10. Test rollback, retries, idempotency, access control, and sensitive data handling.

## Conclusion

Spring Data Auditing answers who created an entity and who last modified it; it does not retain a record of all edits. `@Version` supports optimistic locking rather than serving as an audit trail. When business history is needed, write append-only `AuditEvent` nodes or revision snapshots and commit them alongside the entity in a single Neo4j transaction. When database-level change capture is needed for system integration, Neo4j CDC is a separate option that depends on edition/tier, configuration, and transaction log retention. Choose the right mechanism for the questions your application needs to answer, while protecting actor integrity, sensitive data, ordering, and historical immutability.

## References

- [Spring Data Neo4j 8.1 — Auditing](https://docs.spring.io/spring-data/neo4j/reference/auditing.html)
- [Spring Data Commons — Auditing](https://docs.spring.io/spring-data/commons/reference/auditing.html)
- [Neo4j Change Data Capture — Introduction and supported editions](https://neo4j.com/docs/cdc/current/)
- [Neo4j CDC — Enable CDC and configure DIFF/FULL modes](https://neo4j.com/docs/cdc/current/get-started/self-managed/)
- [Neo4j CDC — Query change events](https://neo4j.com/docs/cdc/current/procedures/)
- [Neo4j CDC — Change event output schema](https://neo4j.com/docs/cdc/current/procedures/output-schema/)
