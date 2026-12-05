# Capstone: Reviewing Data Accuracy, Security, and Deployment Readiness

This comprehensive lab requires building and reviewing a Spring Data Neo4j application prior to deployment. You will apply your knowledge of node entities, relationship properties, repositories, Cypher, transactions, optimistic locking, auditing, testing, and operations to demonstrate that the graph stores accurate data, users only access authorized scopes, and the system can be monitored and recovered when incidents occur.

The capstone uses a **workspace-based knowledge collaboration platform**. Users belong to one or more workspaces; each workspace contains documents; documents can be tagged. Members hold the role OWNER, EDITOR, or VIEWER. Read/write operations must respect workspace membership.

This lab has formal acceptance criteria. You must submit design documentation, code, tests, and operational evidence. Having an application that merely runs is not enough to declare the system production-ready.

## 1. Objectives and Scope

Upon completion, you must demonstrate the ability to:

1. Model the graph accurately for workspace, membership, document, and tag requirements.
2. Maintain data integrity via stable IDs, uniqueness constraints, validation, and transactions.
3. Enforce authorization on every read/write path, including custom Cypher.
4. Prevent Cypher injection, secret exposure, and cross-tenant access.
5. Handle concurrent updates using optimistic locking or atomic Cypher statements.
6. Test rollbacks, access control, edge-case data, and version conflicts using real Neo4j or Testcontainers.
7. Monitor errors, latency, and capacity; maintain backup/restore and safe release plans.

The capstone scope is a Spring Boot service using imperative Spring Data Neo4j. You may extend it to reactive after completing the mandatory requirements. Pick compatible versions of Spring Boot, SDN, the Neo4j Java Driver, and Neo4j server; state those versions explicitly in the README.

You do not need to build a full web UI. A small REST API, integration tests, and operational documentation are sufficient to evaluate all requirements.

## 2. Business Context

An organization uses the application to manage knowledge documents inside workspaces:

- A User can belong to multiple Workspaces.
- A Workspace has multiple members with distinct roles and statuses.
- A Workspace contains multiple Documents.
- A Document is created by a person and has status DRAFT, PUBLISHED, or ARCHIVED.
- A Document can carry multiple Tags.
- Members may only read documents in workspaces where they hold ACTIVE membership.
- OWNER manages the workspace and members.
- EDITOR creates, edits, tags, and archives documents.
- VIEWER only reads documents.

Multi-tenancy is central. A user can simultaneously be an editor of workspace A and a viewer of workspace B. Never substitute a global role for per-workspace permissions.

## 3. Proposed Graph Model

~~~text
(User)-[:MEMBER_OF {role, status, joinedAt}]->(Workspace)
(Workspace)-[:CONTAINS]->(Document)
(Document)-[:HAS_TAG]->(Tag)
~~~

Nodes and relationships:

| Component | Key properties | Business constraints |
|---|---|---|
| User | id, email, normalizedEmail, displayName, createdAt | id and normalizedEmail unique |
| Workspace | id, slug, name, createdAt | id and slug unique |
| Document | id, title, body, status, createdById, createdAt, updatedAt, version | id unique; title non-blank; version managed by SDN; DELETED is an optional status for soft deletion |
| Tag | id, name, normalizedName | id and normalizedName globally unique in this model |
| MEMBER_OF | role, status, joinedAt | One active membership per user/workspace pair |
| CONTAINS | Optional addedAt | Document belongs to the specified workspace |
| HAS_TAG | Optional addedAt | No duplicate link for the same tag/document |

`createdById` provides a business trail identifying the creator. You can extend with an AUTHORED relationship if author-based graph queries are needed, provided direction and access rules are clearly defined. Never add redundant relationships duplicating data without a concrete use case.

Example domain mapping for membership:

~~~java
import java.time.Instant;

import org.springframework.data.neo4j.core.schema.RelationshipId;
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;

@RelationshipProperties
public class Membership {

    @RelationshipId
    private Long id;

    private String role;
    private String status;
    private Instant joinedAt;

    @TargetNode
    private Workspace workspace;

    // constructors and accessors
}
~~~

User node owning memberships:

~~~java
import java.util.ArrayList;
import java.util.List;

import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;
import org.springframework.data.neo4j.core.schema.Relationship.Direction;

@Node("User")
public class User {

    @Id
    private String id;

    private String email;
    private String normalizedEmail;
    private String displayName;

    @Relationship(type = "MEMBER_OF", direction = Direction.OUTGOING)
    private List<Membership> memberships = new ArrayList<>();

    // constructors and accessors
}
~~~

Document node should carry `@Version` to detect stale updates:

~~~java
import java.time.Instant;

import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.annotation.Version;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Document")
public class Document {

    @Id
    private String id;

    private String title;
    private String body;
    private String status;
    private String createdById;

    @CreatedDate
    private Instant createdAt;

    @LastModifiedDate
    private Instant updatedAt;

    @Version
    private Long version;

    // constructors and accessors
}
~~~

The snippets above form the domain skeleton for implementation. Add constructors, accessors, validation, and relationship mappings per your actual design. Do not expose `version`, `createdById`, or `role` as client-editable fields.

## 4. Defining Per-Workspace Permissions

Establish an explicit permission matrix and enforce it consistently in both services and Cypher:

| Action | OWNER | EDITOR | VIEWER | Non-member |
|---|:---:|:---:|:---:|:---:|
| List documents | Yes | Yes | Yes | No |
| View document details | Yes | Yes | Yes | No |
| Create document | Yes | Yes | No | No |
| Edit title/body | Yes | Yes | No | No |
| Add or remove tags | Yes | Yes | No | No |
| Archive document | Yes | Yes | No | No |
| Add/remove members | Yes | No | No | No |
| Change member role | Yes | No | No | No |
| Delete workspace | Yes | No | No | No |

Memberships have statuses ACTIVE, INVITED, or SUSPENDED. Only ACTIVE allows access. If a user is removed from a workspace or suspended, every subsequent request must be denied even if the client still holds the URL or document ID. Documents may also use status DELETED if choosing a soft-delete policy.

Never trust `userId`, `role`, or `createdById` supplied in the request body. Extract user identity from the authenticated Spring Security principal. The workspace ID from the URL specifies only the target resource; the service must still verify membership in that workspace.

## 5. Designing Schema and Constraints

Create versioned schema migrations and run them before the application accepts traffic. Example constraints for Neo4j supporting this syntax:

~~~cypher
CREATE CONSTRAINT user_id_unique IF NOT EXISTS
FOR (u:User)
REQUIRE u.id IS UNIQUE;

CREATE CONSTRAINT user_email_unique IF NOT EXISTS
FOR (u:User)
REQUIRE u.normalizedEmail IS UNIQUE;

CREATE CONSTRAINT workspace_id_unique IF NOT EXISTS
FOR (w:Workspace)
REQUIRE w.id IS UNIQUE;

CREATE CONSTRAINT workspace_slug_unique IF NOT EXISTS
FOR (w:Workspace)
REQUIRE w.slug IS UNIQUE;

CREATE CONSTRAINT document_id_unique IF NOT EXISTS
FOR (d:Document)
REQUIRE d.id IS UNIQUE;

CREATE CONSTRAINT tag_id_unique IF NOT EXISTS
FOR (t:Tag)
REQUIRE t.id IS UNIQUE;

CREATE CONSTRAINT tag_normalized_name_unique IF NOT EXISTS
FOR (t:Tag)
REQUIRE t.normalizedName IS UNIQUE;

CREATE INDEX document_status_updated_at IF NOT EXISTS
FOR (d:Document)
ON (d.status, d.updatedAt);
~~~

Before adding uniqueness constraints on an existing graph, query for duplicates and clean them up. `IF NOT EXISTS` does not resolve duplicate data. Normalize emails with one canonical rule (trim and lowercase per product policy) and store `normalizedEmail`; do not rely on default collation for case-insensitive email comparisons. Indexes must be chosen based on real queries and confirmed via EXPLAIN/PROFILE.

Neo4j does not automatically enforce every domain relationship invariant. For instance, node uniqueness does not prevent two duplicate MEMBER_OF relationships between the same user and workspace. Verify via audit queries, write idempotent operations, and control transactions. If your Neo4j version/edition supports relationship property uniqueness constraints, consider adding a dedicated membership key; do not assume every edition supports every constraint type.

## 6. Preventing Duplicate Memberships

Adding a member must be idempotent. If the same invitation is processed twice, it must not create two active membership edges.

Illustrative Cypher:

~~~cypher
MATCH (u:User {id: $userId})
MATCH (w:Workspace {id: $workspaceId})
MERGE (u)-[m:MEMBER_OF]->(w)
ON CREATE SET
    m.role = $role,
    m.status = 'ACTIVE',
    m.joinedAt = datetime()
RETURN u.id AS userId, w.id AS workspaceId, m.role AS role;
~~~

`MERGE` reuses a relationship matching the pattern. The example intentionally avoids changing role or status in `ON MATCH`: replaying an invitation must not accidentally reactivate a SUSPENDED membership. Changing roles or reactivating a membership must be a separate operation that verifies OWNER permission and checks valid state transitions.

`MERGE` is not a blanket guarantee of absolute uniqueness under concurrent transactions across all data models. Verify schema uniqueness capabilities, handle conflict errors, and write concurrency integration tests.

If invitation history or multiple memberships over time must be retained, model state and history explicitly rather than reusing one relationship arbitrarily.

For Document creation, use server-generated IDs and uniqueness constraints to prevent two nodes with the same ID. If the API supports retries after timeouts, accept an `Idempotency-Key`, store that key alongside the creation result in a constraint-protected node/request record, and return the previous result when the client resends the same key. Do not rely solely on generating a fresh UUID on each retry, as each retry would create a separate document.

## 7. Enforcing Permissions Directly in Data Access Paths

Authorization is not just a controller check. Every repository query or custom Cypher accessing workspace documents must bind to the actor and membership. If a service checks permissions in one query and executes a write in a separate transaction, membership can change between the two steps.

Example creating a document only when the actor is an active member with role owner or editor:

~~~cypher
MATCH (actor:User {id: $actorId})-[membership:MEMBER_OF]->(workspace:Workspace {id: $workspaceId})
WHERE membership.status = 'ACTIVE'
  AND membership.role IN ['OWNER', 'EDITOR']
WITH DISTINCT workspace
CREATE (document:Document {
    id: $documentId,
    title: $title,
    body: $body,
    status: 'DRAFT',
    createdById: $actorId,
    createdAt: datetime(),
    updatedAt: datetime(),
    version: 0
})
CREATE (workspace)-[:CONTAINS]->(document)
RETURN document.id AS id;
~~~

If membership does not exist, is inactive, or lacks sufficient role, the query returns no ID and creates no document. Map this outcome to the appropriate authorization response—typically 403 Forbidden or 404 Not Found depending on your resource-enumeration prevention policy.

Example repository method using this query:

~~~java
import java.util.Optional;

import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.query.Param;

public interface DocumentCommands extends Repository<Document, String> {

    @Query("""
        MATCH (actor:User {id: $actorId})-[membership:MEMBER_OF]->(workspace:Workspace {id: $workspaceId})
        WHERE membership.status = 'ACTIVE'
          AND membership.role IN ['OWNER', 'EDITOR']
        WITH DISTINCT workspace
        CREATE (document:Document {
            id: $documentId,
            title: $title,
            body: $body,
            status: 'DRAFT',
            createdById: $actorId,
            createdAt: datetime(),
            updatedAt: datetime(),
            version: 0
        })
        CREATE (workspace)-[:CONTAINS]->(document)
        RETURN document.id AS id
        """)
    Optional<String> createForEditor(
        @Param("actorId") String actorId,
        @Param("workspaceId") String workspaceId,
        @Param("documentId") String documentId,
        @Param("title") String title,
        @Param("body") String body
    );
}
~~~

In the service, `actorId` must come from the Spring Security principal. Never accept actor ID from the request body or query parameters. When a use case requires multiple queries, wrap them in the same `@Transactional` boundary and ensure every query enforces the needed permissions.

## 8. Preventing Cross-Workspace Access

Every query reading document details must prove the actor is an active member of the workspace containing that document. Never look up a document by ID alone:

~~~cypher
// Not safe enough for a multi-tenant API:
MATCH (d:Document {id: $documentId})
RETURN d;
~~~

Membership-scoped read query:

~~~cypher
MATCH (actor:User {id: $actorId})-[membership:MEMBER_OF]->(workspace:Workspace {id: $workspaceId})
WHERE membership.status = 'ACTIVE'
MATCH (workspace)-[:CONTAINS]->(document:Document {id: $documentId})
WITH DISTINCT document
WHERE document.status <> 'DELETED'
RETURN document {
    .id,
    .title,
    .body,
    .status,
    .updatedAt,
    .version
} AS document;
~~~

Document listing queries must also anchor on workspace and membership:

~~~cypher
MATCH (actor:User {id: $actorId})-[membership:MEMBER_OF]->(workspace:Workspace {id: $workspaceId})
WHERE membership.status = 'ACTIVE'
MATCH (workspace)-[:CONTAINS]->(document:Document)
WITH DISTINCT workspace, document
WHERE document.status IN ['DRAFT', 'PUBLISHED', 'ARCHIVED']
RETURN document.id AS id,
       document.title AS title,
       document.status AS status,
       document.updatedAt AS updatedAt
ORDER BY document.updatedAt DESC, document.id ASC
LIMIT $pageSize;
~~~

Never treat a client-supplied `workspaceId` as proof of authorization. It only selects the target workspace; the membership query determines whether the actor is permitted.

## 9. Preventing Cypher Injection

Always bind user input as parameters:

~~~java
client.query("""
    MATCH (d:Document {id: $id})
    SET d.title = $title
    RETURN d.id AS id
    """)
    .bind(documentId).to("id")
    .bind(title).to("title")
    .run();
~~~

Never concatenate request strings into Cypher:

~~~java
// Unsafe:
String cypher = "MATCH (d:Document {id: '" + documentId + "'}) RETURN d";
~~~

Parameterizing values does not mean every syntax element can be parameterized. Dynamically selected labels, relationship types, or property names must pass through a code allowlist. For example:

~~~java
String sortProperty = switch (requestedSort) {
    case "title" -> "title";
    case "updatedAt" -> "updatedAt";
    default -> throw new IllegalArgumentException("Unsupported sort field");
};
~~~

Interpolate `sortProperty` only after selecting it from the application's fixed allowlist. Never let clients pass raw label names, relationship types, or `ORDER BY` fragments.

## 10. Separating Authentication, Application Authorization, and Database Privileges

These three defensive layers serve distinct purposes:

- **Authentication** verifies who the caller is, such as a JWT validated by Spring Security.
- **Application authorization** determines what that caller can do within a specific workspace.
- **Database privileges** restrict what operations the Neo4j connection account may execute.

The application's database account should have least-privilege permissions on the permitted database and graph. Never run with an admin/superuser account at runtime. Migration accounts may hold elevated privileges, used solely within controlled deployment pipelines.

Never infer end-user permissions from the fact that the application connects as a single database user across all requests. Neo4j is unaware of the application's JWT principal; the service must enforce authorization through queries and business logic.

## 11. Secret Management and Secure Connections

Never commit passwords, private keys, JWT signing secrets, or Neo4j credentials into the repository.

Minimum requirements:

- Retrieve credentials from a secret manager or securely managed environment.
- Never log connection URIs containing credentials.
- Use TLS when connecting across untrusted networks; verify certificates per environment configuration.
- Rotate credentials on schedule and verify the application picks up new secrets cleanly.
- Use separate databases/roles for dev, test, staging, and production environments.
- Restrict network ingress to the Bolt port, permitting only the application network and authorized operators.
- Never expose Bolt directly to the public internet.

Example configuration referencing environment variables:

~~~yaml
spring:
  neo4j:
    uri: <NEO4J_URI>
    authentication:
      username: <NEO4J_USERNAME>
      password: <SECRET_FROM_SECRET_MANAGER>
~~~

Never store real secret values in committed configuration files. Ensure startup logs do not print passwords or tokens.

## 12. Document Correctness and Optimistic Locking

Two editors can load the same document and edit it nearly simultaneously. Without stale-update detection, the second save can overwrite the first editor's changes.

Use `@Version` on the entity:

~~~java
@Version
private Long version;
~~~

SDN increments `version` on successful saves. If the object carries an outdated version, SDN detects the conflict and throws `OptimisticLockingFailureException`. The API can translate this into `409 Conflict` and ask the client to reload the latest data.

Never increment `version` manually in services. If custom Cypher writes to the document directly, use compare-and-set against the expected version:

~~~cypher
MATCH (actor:User {id: $actorId})-[membership:MEMBER_OF]->(workspace:Workspace {id: $workspaceId})
WHERE membership.status = 'ACTIVE'
  AND membership.role IN ['OWNER', 'EDITOR']
MATCH (workspace)-[:CONTAINS]->(d:Document {id: $documentId})
WHERE d.version = $expectedVersion
WITH DISTINCT d
SET d.title = $title,
    d.body = $body,
    d.version = d.version + 1,
    d.updatedAt = datetime()
RETURN d.version AS version;
~~~

Returning no record means either the document does not exist or the version no longer matches. If the API must distinguish those two cases, perform an authorized check within the same transaction. Never mix a custom query that increments version manually with `repository.save()` on the same object without clearly defining which layer owns version management.

In the custom Cypher example, `version` is updated manually because the statement bypasses SDN's save pipeline. When using `repository.save()` on an entity with `@Version`, let SDN manage `version` and do not run an extra Cypher version increment for the same update.

## 13. Transactions for Multi-Step Operations

Creating a document, linking it to a workspace, and recording a domain event must form one atomic unit. If one step fails, no orphaned document may remain.

Example service:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class DocumentService {

    private final DocumentCommands commands;
    private final AuditWriter auditWriter;
    private final CurrentActor currentActor;

    public DocumentService(
            DocumentCommands commands,
            AuditWriter auditWriter,
            CurrentActor currentActor) {
        this.commands = commands;
        this.auditWriter = auditWriter;
        this.currentActor = currentActor;
    }

    @Transactional
    public String create(
            String workspaceId,
            String documentId,
            String title,
            String body) {

        String actorId = currentActor.requireUserId();

        String createdId = commands.createForEditor(
            actorId, workspaceId, documentId, title, body
        ).orElseThrow(AccessDeniedOrWorkspaceUnavailableException::new);

        auditWriter.recordDocumentCreated(actorId, workspaceId, createdId);
        return createdId;
    }
}
~~~

`AuditWriter` in this example must use the same Spring-managed Neo4j infrastructure to participate in the active transaction. If writing audit events to an external system, that operation will not roll back alongside Neo4j; use a transactional outbox or `AFTER_COMMIT` events.

Avoid calling external payment, email, or HTTP services while holding a graph transaction unless strictly necessary. Keep transactions short and define clearly which operations must be atomic.

## 14. Deletion Control and Relationship Integrity

Do not delete a workspace with a sweeping `DETACH DELETE` without defining a document retention policy. Choose a clear policy:

- Soft-delete the workspace and block all new access.
- Archive documents and remove memberships.
- Hard-delete via an audited, backed-up, and confirmed workflow.

Before deleting or archiving:

1. Verify the actor is an active OWNER.
2. Check dependencies or retention policies.
3. Perform mutations inside a transaction.
4. Record the appropriate audit event.
5. Verify no orphaned relationships remain under your model.

If soft-deleting, apply status filtering consistently across every query. A single query forgetting `status <> 'DELETED'` can resurrect deleted documents.

## 15. Auditing and Operation Trails

Documents should carry `createdAt`, `updatedAt`, `createdById`, and `version`. Add audit logs for critical actions:

- Who created, edited, archived, or restored a document.
- Which workspace and document were affected.
- Timestamp and action type.
- Request/correlation ID to correlate with application logs.

For auditing annotations to work when persisting via repositories/templates, enable auditing in configuration:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.config.EnableNeo4jAuditing;

@Configuration
@EnableNeo4jAuditing
public class Neo4jAuditingConfiguration {
}
~~~

Direct Cypher writes do not trigger auditing callbacks automatically; they must set required timestamps and actor properties inside the query as shown in the document-creation example above.

Never store secrets, tokens, passwords, or sensitive full document bodies in audit logs. Audit trails must suffice for investigation without becoming a secondary sensitive-data store.

If audit records must be immutable to application users, use a database role restricting audit modifications/deletions or forward events to an appropriate append-only logging system. Never rely solely on an `Audit` label to guarantee immutability.

## 16. Mandatory Integration Test Suite

Run tests with Neo4j Testcontainers or Neo4j Test Harness compatible with your application version. Do not use mock repositories to prove Cypher, constraints, transactions, or mapping.

Test categories:

| Category | Scenario | Expected outcome |
|---|---|---|
| Mapping | Save User, Workspace, Membership, and read back | Accurate labels, types, directions, role, and status |
| Constraint | Create two users with the same email | Uniqueness-violating write is rejected |
| Authorization | Viewer attempts to create a document | Rejected; graph unchanged |
| Authorization | Non-member reads a document | Receives no content |
| Tenant isolation | Editor of workspace A guesses a document ID from workspace B | Cannot read or modify it |
| Membership | Suspended member calls API | Rejected immediately on the next request |
| Injection | Title contains a Cypher-like payload | Stored purely as literal data; graph structure unchanged |
| Transaction | Error after creating document but before audit finishes | No partial document or relationship remains |
| Concurrency | Two editors save the same version | One update wins; stale update receives conflict |
| Idempotency | Resend identical membership creation request | No duplicate relationship created |
| Pagination | Create multiple documents with identical timestamps | Deterministic order, no duplicates or skipped items across pages |
| Soft delete | List documents after archiving/soft-deleting | Document does not appear on inappropriate endpoints |

With the `@DataNeo4jTest` slice, remember that the test's imperative transaction may roll back at the end of the test. When testing a service's own transaction boundary, disable the test-managed transaction with `Propagation.NOT_SUPPORTED` and invoke the service through its Spring proxy. For reactive flows, use `ReactiveTransactionManager`/`TransactionalOperator` and `StepVerifier`.

## 17. Matrix-Based Authorization Testing

Create a fixture containing at least:

- User A as OWNER of workspace A.
- User B as EDITOR of workspace A.
- User C as VIEWER of workspace A.
- User D as non-member of workspace A.
- User B simultaneously as VIEWER of workspace B.
- One membership with status SUSPENDED.

Test every actor/action/resource combination. Specifically, verify User B cannot use editor rights in workspace A to edit a document in workspace B. That confused-deputy bug frequently occurs when a service checks only global roles.

For every denied request, assert both the HTTP status and the graph state. Do not assert only the exception; prove no node, property, or relationship was partially written.

## 18. Testing Cypher Injection and Input Validation

Test with inputs containing:

- Single and double quotes.
- Brackets, slashes, and Unicode characters.
- Strings embedding Cypher fragments such as closing quotes followed by `DETACH DELETE`.
- Very long strings exceeding business limits.
- Sort or filter fields outside the allowlist.
- Malformed or blank IDs.

The expected behavior is that data is handled through validation and parameter binding, with no unintended statements executed. Enforce length limits for title/body/tag at the API/domain layers rather than relying solely on the database.

Never run destructive attack strings against a shared database. Run injection tests in an isolated test database, create disposable fixtures, and inspect the graph afterward.

## 19. Pre-Release Data Audit Checks

Write audit queries to catch invalid data:

Documents belonging to no workspace:

~~~cypher
MATCH (d:Document)
WHERE NOT EXISTS {
    MATCH (:Workspace)-[:CONTAINS]->(d)
}
RETURN d.id AS documentId;
~~~

Duplicate memberships between the same user and workspace:

~~~cypher
MATCH (u:User)-[m:MEMBER_OF]->(w:Workspace)
WITH u, w, count(m) AS relationshipCount
WHERE relationshipCount > 1
RETURN u.id AS userId,
       w.id AS workspaceId,
       relationshipCount;
~~~

Documents attached to multiple workspaces when business rules allow only one:

~~~cypher
MATCH (w:Workspace)-[:CONTAINS]->(d:Document)
WITH d, collect(DISTINCT w.id) AS workspaceIds
WHERE size(workspaceIds) > 1
RETURN d.id AS documentId, workspaceIds;
~~~

Documents referencing a non-existent creator:

~~~cypher
MATCH (d:Document)
WHERE d.createdById IS NOT NULL
  AND NOT EXISTS {
      MATCH (:User {id: d.createdById})
  }
RETURN d.id AS documentId, d.createdById AS createdById;
~~~

Orphaned tags no longer referenced:

~~~cypher
MATCH (t:Tag)
WHERE NOT EXISTS {
    MATCH (:Document)-[:HAS_TAG]->(t)
}
RETURN t.id AS tagId, t.name AS name;
~~~

These queries illustrate checks for the chosen model. If business rules allow unattached documents or unused tags, adjust the report rather than flagging valid states as errors. Archive audit outputs with execution timestamps and remediation decisions.

## 20. Performance and Resource Limits

Before release:

- Inspect list/detail queries with `EXPLAIN` and `PROFILE` on production-like data.
- Verify indexes are used for critical predicates.
- Enforce server-side page size limits; never trust client-requested sizes.
- Avoid returning the full graph when an endpoint only needs a DTO.
- Avoid unbounded `collect()` or `collectList()` on large graphs.
- Configure sensible request and query timeouts.
- Review connection pool sizing, acquisition timeouts, and application replica counts.
- Measure p50/p95/p99 latency and memory under both normal and peak load.

Example deterministic pagination with membership enforcement:

~~~cypher
MATCH (actor:User {id: $actorId})-[membership:MEMBER_OF]->(workspace:Workspace {id: $workspaceId})
WHERE membership.status = 'ACTIVE'
MATCH (workspace)-[:CONTAINS]->(d:Document)
WHERE d.status = 'PUBLISHED'
  AND (
      $afterUpdatedAt IS NULL
      OR d.updatedAt < $afterUpdatedAt
      OR (d.updatedAt = $afterUpdatedAt AND d.id > $afterId)
  )
RETURN d.id AS id,
       d.title AS title,
       d.updatedAt AS updatedAt
ORDER BY d.updatedAt DESC, d.id ASC
LIMIT $pageSize;
~~~

This example allows active members to read published documents only. Cursors should be encoded and validated so clients cannot tamper with pagination conditions. Cap `pageSize` on the server and verify permissions before accessing the workspace.

## 21. Observability and Incident Handling

The application must emit structured logs and metrics sufficient to answer:

- Which requests are slow and which endpoints fail most often?
- Which queries consume the most time?
- How many authorization, validation, constraint, or optimistic lock errors occur?
- Does the connection pool frequently exhaust or experience long wait times?
- Are there signs of growing heap, queue depth, or transaction duration?
- Did a new release shift latency or error rates?

Attach a `requestId`/trace ID to logs. Log actor ID and workspace ID when permitted by data policy, but never log tokens, passwords, or sensitive document bodies. Distinguish `401`, `403`/`404`, `409`, `422`, `429`, and `5xx` errors so dashboards do not lump everything together.

Health checks must verify the application can serve requests and reach the database per deployment policy. Readiness should remove an instance from traffic when required dependencies are unavailable; liveness should not restart instances repeatedly over a transient query error.

## 22. Backup, Restore, and Disaster Recovery

A backup is only valuable once a restore has been tested. Operational documentation must specify:

- Backup mechanism suited to the Neo4j version, edition, and deployment topology.
- Backup schedule, retention period, storage location, and owner.
- Backup encryption and access controls.
- RPO (maximum acceptable data loss) and RTO (target recovery time).
- How to restore into an isolated environment to verify integrity.
- Steps to verify application functionality after restore.

Never copy a live running data directory as an ad-hoc backup. Use supported backup tooling for your Neo4j version and follow edition/cluster guidelines. Never commit credentials or backups containing real data into the code repository.

## 23. Schema Migrations and Safe Releases

Schema migrations must be versioned, reviewed, and status-logged. Before migrating:

1. Back up and confirm restore capability.
2. Check for duplicates or data violating constraints.
3. Estimate index/constraint build time.
4. Run the migration on staging with representative data.
5. Verify compatibility between the new schema and older running application versions.

Prefer the expand–contract strategy:

- **Expand:** add new properties/labels/relationships in a way older application instances can still tolerate.
- **Migrate:** backfill data in resumable batches.
- **Switch:** deploy the new application version reading/writing the new schema.
- **Contract:** remove legacy structures only after all old instances and consumers have stopped using them.

Never bundle destructive schema changes and application releases into an irreversible single step. If a migration cannot be rolled back, have a pre-approved forward-fix or restore plan ready.

## 24. Capstone Acceptance Criteria

The capstone passes only when all mandatory criteria below are backed by evidence:

| Code | Criterion | Evidence |
|---|---|---|
| D1 | Domain graph has accurate labels, types, directions, and relationship properties | Entity mappings and integration tests |
| D2 | ID, normalized email, workspace slug, and normalized tag name have uniqueness constraints | Migration Cypher and duplicate tests |
| D3 | No duplicate memberships created on repeated requests | Idempotency test |
| D4 | Documents always belong to workspaces per business rules | Transaction test and audit queries |
| S1 | Every read/write endpoint verifies active membership | Authorization matrix tests |
| S2 | Roles are verified per workspace | Cross-workspace tests |
| S3 | Queries bind parameters; dynamic sort/filter uses allowlists | Code review and injection tests |
| S4 | Secrets absent from source/logs; least-privilege database role | Sample config, secret policy, and role review |
| T1 | Rollback removes all partial changes on business errors | Integration test |
| T2 | Stale updates are detected | Optimistic locking test |
| T3 | API returns consistent errors for conflict/validation/authorization | API tests |
| O1 | Essential health/readiness, logs, and metrics present | Dashboard or sample logs/metrics |
| O2 | Critical queries have measured plans and latencies | EXPLAIN/PROFILE and load test results |
| O3 | Backup/restore runbook and restore evidence exist | Restore drill record |
| R1 | Schema migrations are versioned and rollout-compatible | Migration scripts and release notes |
| R2 | Rollback/forward-fix path and RPO/RTO defined | Deployment runbook |

## 25. Suggested Grading Rubric

| Category | Points |
|---|---:|
| Graph model, IDs, constraints, and integrity | 20 |
| Authorization, tenant isolation, and Cypher safety | 25 |
| Transactions, optimistic locking, and idempotency | 15 |
| Integration tests and testing evidence | 15 |
| Performance, observability, and resource limits | 10 |
| Backup/restore, migrations, and release readiness | 15 |
| **Total** | **100** |

Any of the following is an automatic failing condition regardless of total score:

- A non-member can read documents from another workspace.
- A viewer can create or edit documents.
- A query is vulnerable to injection through user input.
- A failed operation leaves an orphaned document or partial relationship.
- Production credentials are committed to source control.
- No restorable backup exists or there is no recovery plan for a failed migration.

## 26. Deliverables to Submit

Organize capstone deliverables into artifacts:

1. **README:** objectives, technology versions, local/test execution instructions, and architecture diagram.
2. **Domain model:** nodes, relationship properties, ID strategy, and ownership rules.
3. **Schema migrations:** constraints, indexes, and versioned backfill steps.
4. **Application code:** repositories, custom queries, transactional services, security, and API.
5. **Test suite:** mapping, constraints, authorization, injection, rollback, concurrency, and pagination.
6. **Security review:** concise threat model, database privileges, secrets/TLS, and log redaction.
7. **Operations runbook:** health, metrics, backup/restore, migrations, deployment, and incident response.
8. **Release evidence:** test reports, EXPLAIN/PROFILE output, load test results, and acceptance checklist.

## 27. Step-by-Step Execution Plan

1. Draw the graph model and document business invariants.
2. Create schema migrations, constraints, and data fixtures.
3. Implement entities, relationship properties, and repositories.
4. Implement principal authentication and workspace authorization.
5. Write list/detail/create/update queries with parameter binding.
6. Add transactions, auditing, optimistic locking, and idempotency.
7. Write integration tests against a Neo4j test instance.
8. Run audit queries and resolve invalid data.
9. Measure performance, configure limits, and add observability.
10. Practice backup/restore, rehearse release, and finalize the runbook.

Do not proceed to production deployment while release-blocking acceptance criteria remain unsatisfied.

## 28. Self-Assessment Questions

- If a user is suspended while viewing a document screen, how is their next request handled?
- If a client guesses a document ID from another workspace, which query blocks access?
- If two editors save the same version concurrently, how does the API respond and how does the user recover changes?
- If creating a document succeeds but writing the audit record fails, does the graph retain partial state?
- If a request is retried after a timeout, how are duplicate memberships or documents avoided?
- If a Cypher query returns a domain entity missing relationships and the code calls `save()`, what can happen?
- If an index migration fails because of existing duplicates, what is the remediation and release continuation workflow?
- If the latest backup is corrupted, what evidence demonstrates the system can recover?
- Which metrics distinguish a slow query from a connection pool acquisition timeout?
- Which privileges belong to the runtime database user vs. only the migration pipeline?

## 29. Completion Principles

- Every node and relationship has clear business meaning, ownership, and direction.
- Constraints enforce uniqueness; validation and transactions enforce remaining invariants.
- Every query accessing tenant data verifies the actor and membership.
- Clients never dictate actor IDs, roles, or Cypher syntax.
- Transactions are short, atomic, and rollback-tested.
- Concurrent updates are detected or executed via atomic operations.
- Tests run against compatible real Neo4j, not solely mock repositories.
- Logs and metrics suffice to detect failures without leaking sensitive data.
- Backups have been restore-tested; migrations and releases have recovery plans.

A Spring Data Neo4j application is ready for deployment when graph accuracy, access control, resilience, and operational evidence are all verified. This capstone concludes with a release decision grounded in acceptance criteria and test evidence rather than merely seeing the application start up.

## References

- [Spring Data Neo4j – Object Mapping and Schema](https://docs.spring.io/spring-data/neo4j/reference/object-mapping/metadata-based-mapping.html)
- [Spring Data Neo4j – Repository Queries and Custom Cypher](https://docs.spring.io/spring-data/neo4j/reference/appendix/query-creation.html)
- [Spring Data Neo4j – Transactions](https://docs.spring.io/spring-data/neo4j/reference/transactions.html)
- [Spring Data Neo4j – Optimistic Locking and Version Properties](https://docs.spring.io/spring-data/neo4j/reference/object-mapping/metadata-based-mapping.html)
- [Neo4j Cypher Manual – Parameters](https://neo4j.com/docs/cypher-manual/current/syntax/parameters/)
- [Neo4j Operations Manual – Authentication and Authorization](https://neo4j.com/docs/operations-manual/current/authentication-authorization/)
- [Neo4j Operations Manual – Backup and Restore](https://neo4j.com/docs/operations-manual/current/backup-restore/)
- [Neo4j Operations Manual – Monitoring](https://neo4j.com/docs/operations-manual/current/monitoring/)
- [Spring Security – OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html)
