# Determining Ownership When Data Has Multiple Links

> **Chapter:** Identity and Relationships  
> **Module:** `DATA_PERSISTENCE_FUNDAMENTALS` — understanding durable data persistence principles in Java, from data modeling, schemas, queries, and indexes to transactions, isolation, concurrency, security, schema changes, backups, and performance.

A document uploaded by user An appears in two projects and is attached to a support ticket. Who **owns** that document? The uploader, the first project, the support ticket, or the organization paying for storage? When deleting a project, should the document be deleted? Who can edit, transfer, or decide its retention period?

These questions cannot be answered merely by picking a primary key or adding more foreign keys. When data has multiple links, you must separate **business ownership**, **access permissions**, **reference relationships**, and **lifecycle management responsibility**. Mixing them makes Java applications prone to accidentally deleting shared data, leaking data across tenants, duplicating records, or leaving unclear update authority.

This lesson helps learners:

- Identify the **canonical owner** when a record is referenced by multiple entities.
- Distinguish owner, creator, data steward, authorized users, and linked records.
- Design one-to-many / many-to-many relationships with foreign keys enforcing workspace/tenant boundaries.
- Specify what happens when adding/removing links, deleting parent objects, transferring ownership, and hitting retention limits.
- Enforce permission checks and update links within a concurrency-controlled JDBC transaction.
- Understand why JPA's "owning side" is not synonymous with business data ownership.

## 1. Four Different Questions Behind the Word "Own"

Suppose document `D-101` is created by user `U-7`, belongs to workspace `W-2`, and is linked to project `P-3` and ticket `T-8`.

| Question | Illustrative Answer | Impact on Persistence |
| --- | --- | --- |
| Who is the **business owner**? | Workspace `W-2` | Establishes a single source of truth for where the document belongs and which policies apply |
| **Who created** the document? | User `U-7` | Store `created_by_user_id` for auditability; do not infer current permissions from it |
| **Who can access/edit it?** | Members with an appropriate role, or explicitly shared users | Check permissions at access time; never rely on knowing an ID |
| **Which records are linked?** | `P-3`, `T-8` | Links help locate/display the document, without deciding ownership |
| **Who governs retention/deletion?** | Retention and governance policies of `W-2` | Removing one link does not automatically delete the underlying document |

In many systems, an *owner* can be a user, organization, group, customer, or another domain entity. This example picks **workspace** for illustration because documents can be shared across multiple people and projects. That is a business decision, not a mandatory rule for all models.

Also distinguish **data steward** (person/team responsible for data quality and governance) from an operational owner. Sometimes a steward handles audit requests without being permitted to view sensitive contents directly; responsibilities can be separated by policy.

## 2. Why Can Ownership Not Always Be Inferred from Links?

An appealing yet often flawed design is:

```text
document.id = D-101
document.project_id = P-3
document.ticket_id = T-8
document.created_by = U-7
```

If `project` and `ticket` belong to different workspaces, which workspace owns the document? If a user moves a project, does the document "change owners"? If the support ticket is deleted while a project still uses the document, should the underlying blob/file be deleted?

Fields like `project_id`, `ticket_id`, and `created_by` only describe **relationships or provenance**. A record being *linked* to entity X does not imply X *owns* that record unless the business domain explicitly defines it that way.

Three common mistakes:

1. **Inferring owner from the first link:** link creation order accidentally dictates ownership. Moving that first project unexpectedly transfers data ownership.
2. **Multiple optional owner columns:** a record can carry both `user_owner_id` and `project_owner_id`, or neither, leading to invalid combinations without strong invariants.
3. **Treating the creator as lifelong owner:** when an employee leaves or loses access, organizational records can become inaccessible or get deleted improperly.

Some assets are **truly co-owned**. That case requires explicit rules: each party's rights, who must approve deletion, what happens when one party leaves, who bears costs, and how to guarantee at least one valid owner remains. It cannot be solved by accidentally accumulating multiple foreign keys.

## 3. A Set of Questions to Choose the Canonical Owner

When designing an entity with multiple links, answer in order:

1. **Who has authority to create and accept the data?** Is that the party responsible for deciding long-term existence?
2. **If all links are removed**, does the data still have value and need to exist? If yes, ownership must not depend solely on a removable link.
3. **If a linked object is deleted**, should the record itself be deleted or only the link edge? Specify lifecycle rules explicitly.
4. **Who pays for storage, manages security, and sets retention?** This usually signals the organizational ownership boundary.
5. **If ownership changes**, must permissions transfer and audit/approval occur? If so, ownership transfer is a *dedicated business operation*.
6. **Can one record belong to multiple workspaces simultaneously?** "Shared with another workspace" is usually **access permission**, not necessarily co-ownership.
7. **Can the owner be deleted before the record?** Define how to block deletion, transfer ownership, archive, or delete per policy.

A pragmatic rule is: **store a direct, stable owner on the business entity**, then keep fluctuating links in separate relationship tables. Apply this rule only when the domain genuinely has one canonical owner; for formal co-ownership, model a multi-party ownership structure with its invariants.

```mermaid
flowchart TD
    A["Record linked to multiple objects"] --> B{"One party responsible for lifecycle?"}
    B -- "Yes" --> C["Store canonical owner on the record"]
    C --> D["Store project/ticket/participant in join tables"]
    D --> E["Check access via owner + roles/ACL"]
    B -- "True co-ownership" --> F["Define multiple owners + roles + transfer/delete policies"]
    F --> G["Enforce valid owner count & dispute rules"]
    E --> H["Test delete, transfer, and cross-tenant access"]
    G --> H
```

## 4. Concrete Model: Workspace-Owned Document Linked in Multiple Places

In our end-to-end example:

- **`workspace`** is the business and tenant boundary.
- **`app_user`** is user identity; a person can belong to multiple workspaces.
- **`workspace_member`** stores roles OWNER, EDITOR, or VIEWER per workspace.
- **`document`** has a non-null `owner_workspace_id`; `created_by_user_id` records only the author.
- **`project`** and **`support_ticket`** are two object types contained within a workspace.
- **`document_project_link`** and **`document_ticket_link`** store many-to-many links.

```mermaid
erDiagram
    WORKSPACE ||--o{ DOCUMENT : owns
    WORKSPACE ||--o{ PROJECT : contains
    WORKSPACE ||--o{ SUPPORT_TICKET : contains
    WORKSPACE ||--o{ WORKSPACE_MEMBER : has
    APP_USER ||--o{ WORKSPACE_MEMBER : joins
    APP_USER ||--o{ DOCUMENT : creates
    DOCUMENT ||--o{ DOCUMENT_PROJECT_LINK : links
    PROJECT ||--o{ DOCUMENT_PROJECT_LINK : referenced
    DOCUMENT ||--o{ DOCUMENT_TICKET_LINK : links
    SUPPORT_TICKET ||--o{ DOCUMENT_TICKET_LINK : referenced
```

**Business invariant:** an ordinary document can only link directly to projects/tickets **within the same owner workspace**. Sharing with an external workspace is a separate business flow with explicit grants/ACLs and controlled permissions. This invariant allows SQL to enforce tenant alignment via composite foreign keys.

### Illustrative PostgreSQL Schema

```sql
CREATE TABLE workspace (
    id BIGINT PRIMARY KEY,
    name TEXT NOT NULL
);

CREATE TABLE app_user (
    id BIGINT PRIMARY KEY,
    email TEXT NOT NULL UNIQUE
);

CREATE TABLE workspace_member (
    workspace_id BIGINT NOT NULL REFERENCES workspace(id),
    user_id BIGINT NOT NULL REFERENCES app_user(id),
    role VARCHAR(10) NOT NULL
        CHECK (role IN ('OWNER', 'EDITOR', 'VIEWER')),
    PRIMARY KEY (workspace_id, user_id)
);

CREATE TABLE project (
    id BIGINT PRIMARY KEY,
    workspace_id BIGINT NOT NULL REFERENCES workspace(id),
    name TEXT NOT NULL,
    UNIQUE (id, workspace_id)
);

CREATE TABLE support_ticket (
    id BIGINT PRIMARY KEY,
    workspace_id BIGINT NOT NULL REFERENCES workspace(id),
    title TEXT NOT NULL,
    UNIQUE (id, workspace_id)
);

CREATE TABLE document (
    id UUID PRIMARY KEY,
    owner_workspace_id BIGINT NOT NULL REFERENCES workspace(id),
    created_by_user_id BIGINT NOT NULL REFERENCES app_user(id),
    title TEXT NOT NULL CHECK (length(btrim(title)) BETWEEN 1 AND 240),
    status VARCHAR(12) NOT NULL DEFAULT 'ACTIVE'
        CHECK (status IN ('ACTIVE', 'ARCHIVED', 'DELETED')),
    version BIGINT NOT NULL DEFAULT 0 CHECK (version >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (id, owner_workspace_id)
);

CREATE TABLE document_project_link (
    document_id UUID NOT NULL,
    workspace_id BIGINT NOT NULL,
    project_id BIGINT NOT NULL,
    linked_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (document_id, project_id),
    FOREIGN KEY (document_id, workspace_id)
        REFERENCES document(id, owner_workspace_id)
        ON DELETE CASCADE,
    FOREIGN KEY (project_id, workspace_id)
        REFERENCES project(id, workspace_id)
        ON DELETE CASCADE
);

CREATE TABLE document_ticket_link (
    document_id UUID NOT NULL,
    workspace_id BIGINT NOT NULL,
    ticket_id BIGINT NOT NULL,
    linked_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (document_id, ticket_id),
    FOREIGN KEY (document_id, workspace_id)
        REFERENCES document(id, owner_workspace_id)
        ON DELETE CASCADE,
    FOREIGN KEY (ticket_id, workspace_id)
        REFERENCES support_ticket(id, workspace_id)
        ON DELETE CASCADE
);

CREATE INDEX idx_document_by_workspace
    ON document (owner_workspace_id, created_at DESC, id);

CREATE INDEX idx_project_documents
    ON document_project_link (workspace_id, project_id, document_id);

CREATE INDEX idx_ticket_documents
    ON document_ticket_link (workspace_id, ticket_id, document_id);
```

This schema illustrates PostgreSQL syntax, not a complete production design for every system. Real products also need ID generation, per-document-type permissions, link limits, file/blob metadata, auditing, retention, backups, and migration plans.

**Why include `UNIQUE(id, owner_workspace_id)` when `id` is already the primary key?** PostgreSQL requires the target columns referenced by a composite foreign key to have a unique/primary key or equivalent index. The composite unique key lets the link table prove that its own `workspace_id` matches the document's owner. It adds an index with storage/write cost; if an alternative design uses a composite primary key (`workspace_id`, `id`), re-evaluate APIs and all foreign keys.

**Two foreign keys sharing `workspace_id`** force the document and project/ticket into the same workspace. If a document belongs to W-2 while a project belongs to W-5, no single `workspace_id` in the link table can satisfy both constraints: inserting the link is rejected by the database. Application checks still help return clear errors, while database constraints stop other write paths or concurrency bugs.

`created_by_user_id` intentionally references `app_user` rather than `workspace_member`. A creator can leave a workspace while historical records still need to persist; removing membership must not break or erase document authorship. Ensuring the creator holds an eligible role **at creation time** is enforced by the service inside a transaction.

## 5. Access Permissions Do Not Automatically Follow from Foreign Keys

A foreign key answers "does the target record exist?"; it does not answer "can the caller read it?". Even if a user guesses a UUID, knowing an ID never proves authorization.

A simple access rule set for this example:

| Action | Illustrative Minimum Condition |
| --- | --- |
| View document | Member of owner workspace with a viewing-eligible role; document not deleted |
| Create document | OWNER/EDITOR of workspace with permission to create documents |
| Attach document to project | Permission to edit document **and** permission to link to project, same tenant |
| Unlink from ticket | Permission to edit link; does not automatically delete underlying document |
| Transfer owner | Dedicated ownership-transfer operation, approved by both sides per policy |
| Delete / purge | Appropriate permission, clearing retention, legal hold, and audit rules if applicable |

If individual projects/tickets have their own ACLs, checking workspace membership **alone** is insufficient. For example, a workspace VIEWER might not be permitted to view a confidential project. Add project/ticket-level permission predicates or document visibility policies; the table above covers only the baseline case without child ACLs.

### Safe Query by Owner and Caller Identity

```sql
-- user_id must come from server-authenticated identity,
-- never trusting an arbitrary ID sent by the client.
SELECT d.id, d.title, d.created_at
FROM document AS d
JOIN workspace_member AS m
  ON m.workspace_id = d.owner_workspace_id
WHERE d.id = ?
  AND m.user_id = ?
  AND d.status = 'ACTIVE';
```

Querying by project can also prevent cross-workspace access:

```sql
SELECT d.id, d.title, d.created_at
FROM document_project_link AS link
JOIN document AS d
  ON d.id = link.document_id
 AND d.owner_workspace_id = link.workspace_id
JOIN workspace_member AS m
  ON m.workspace_id = link.workspace_id
WHERE link.workspace_id = ?
  AND link.project_id = ?
  AND m.user_id = ?
  AND d.status = 'ACTIVE'
ORDER BY d.created_at DESC, d.id DESC
LIMIT 50;
```

If a project has its own permission policy, include that predicate before returning results. In large multi-tenant designs, PostgreSQL Row-Level Security (RLS) can provide a supplemental layer of protection; configure connection roles, per-transaction tenant context, and connection pool behavior properly. RLS does not replace understanding business authorization rules.

## 6. Java JDBC: Creating a Document and Linking It in One Transaction

Assume the request is authenticated and `actorUserId` is extracted by the server security layer, never supplied freely by the client. The service must perform **one atomic unit of work**: verify membership permission, create the document with an explicit owner, and link it to a valid project.

Below uses Java 17+ and PostgreSQL JDBC:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.UUID;
import javax.sql.DataSource;

public final class DocumentService {
    private final DataSource dataSource;

    public DocumentService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public UUID createAndAttachToProject(
            UUID documentId,
            long workspaceId,
            long projectId,
            long actorUserId,
            String title) throws SQLException {

        if (documentId == null || workspaceId <= 0 ||
                projectId <= 0 || actorUserId <= 0 ||
                title == null || title.isBlank() || title.length() > 240) {
            throw new IllegalArgumentException("Invalid document request");
        }

        try (Connection conn = dataSource.getConnection()) {
            conn.setAutoCommit(false);
            try {
                // FOR SHARE protects the membership row from role changes/deletes
                // while the transaction relies on creation permission.
                String checkAccess = """
                    SELECT role FROM workspace_member
                    WHERE workspace_id = ? AND user_id = ?
                    FOR SHARE
                    """;
                try (PreparedStatement ps =
                         conn.prepareStatement(checkAccess)) {
                    ps.setLong(1, workspaceId);
                    ps.setLong(2, actorUserId);
                    try (ResultSet rows = ps.executeQuery()) {
                        if (!rows.next()) {
                            throw new SecurityException("Not a member");
                        }
                        String role = rows.getString("role");
                        if (!role.equals("OWNER") && !role.equals("EDITOR")) {
                            throw new SecurityException("Not allowed to edit");
                        }
                    }
                }

                String insertDocument = """
                    INSERT INTO document
                      (id, owner_workspace_id, created_by_user_id, title)
                    VALUES (?, ?, ?, ?)
                    """;
                try (PreparedStatement ps =
                         conn.prepareStatement(insertDocument)) {
                    ps.setObject(1, documentId);
                    ps.setLong(2, workspaceId);
                    ps.setLong(3, actorUserId);
                    ps.setString(4, title);
                    ps.executeUpdate();
                }

                String insertLink = """
                    INSERT INTO document_project_link
                      (document_id, workspace_id, project_id)
                    VALUES (?, ?, ?)
                    """;
                try (PreparedStatement ps =
                         conn.prepareStatement(insertLink)) {
                    ps.setObject(1, documentId);
                    ps.setLong(2, workspaceId);
                    ps.setLong(3, projectId);
                    ps.executeUpdate();
                }

                conn.commit();
                return documentId;
            } catch (SQLException | RuntimeException failure) {
                try {
                    conn.rollback();
                } catch (SQLException rollbackError) {
                    failure.addSuppressed(rollbackError);
                }
                throw failure;
            }
        }
    }
}
```

Key takeaways from this example:

1. `owner_workspace_id` is recorded **directly**, never inferred from the first project.
2. The role check uses a `FOR SHARE` row lock (PostgreSQL-specific) to prevent another transaction from modifying or deleting membership between checking permission and completing the operation. Even stricter immediate revocation rules require system-wide consistency policies.
3. Both `INSERT`s run in the same connection/transaction. If the project does not exist or belongs to another workspace, the composite FK fails the link insert and the entire transaction rolls back; no orphan document is left unintentionally.
4. `PreparedStatement` binds parameters safely, `try-with-resources` closes statements/connections, and rollback errors are preserved via `suppressed` without masking the root cause.
5. `documentId` is supplied stably to support request identification. If a client retries after commit due to a lost HTTP response, add **idempotency**: look up the prior ID, verify actor/owner/payload, and return the previous result. The example does not automatically turn unique conflicts into success.
6. If projects have their own ACLs, check project permissions within **the same transaction**, and consider locking/concurrency rules against permission revocation. The composite FK ensures same-workspace membership, not per-project access authorization.
7. If the document also carries an object-storage file, the JDBC transaction does not span blob uploads/deletes. Track processing state or use an outbox to reconcile and complete changes across both systems.

Another point: if the permission check fails, the code throws `SecurityException`, rolls back, and lets the API layer map it to an appropriate response without leaking sensitive SQL or role details to the client.

## 7. Separating Reference Relationships from Data Lifecycles

Distinguish four seemingly similar operations:

| Operation | What Should Change | What Must Not Be Inferred |
| --- | --- | --- |
| Unlink document from project | Delete the matching `document_project_link` row | Do not delete the underlying document if retention obligations remain |
| Delete project | Delete the project; project-link rows may cascade | The document still belongs to its workspace |
| Delete document | Mark deleted or purge per policy; clean up links and blobs appropriately | Do not delete any project/ticket that ever referenced it |
| Delete workspace | Apply ownership, retention, handoff, and audit workflows | Do not blindly cascade-delete all data immediately |

In the sample schema, `ON DELETE CASCADE` goes **from document/project/ticket to the link rows**, not from project to document. Deleting a project cleans up its **link edges**; document ownership remains untouched. That is a core strength of a many-to-many join table.

If data may require retention for audits, a user choosing "Delete document" can flip `status='DELETED'`, hide it from normal queries, and schedule purging after a grace/retention period. Soft deletion alone does not guarantee safety: define matching policies for backups, logs, search indexes, caches, and object storage. For data requiring immediate erasure, workflows differ; tailor them to actual business and regulatory obligations.

**Do not let history vanish with membership.** An employee leaving a workspace does not mean documents they created transfer ownership or get deleted. `created_by_user_id` serves auditability; if personal-identity erasure rules mandate anonymization, use a workflow separating identifying PII from business records instead of unguarded cascading deletes.

## 8. When Data Truly Must Change Owners

"Adding a document to another project" and "transferring a document to another workspace" carry completely different meanings:

- **Adding a link:** the owner stays the original workspace; only a new edge is created.
- **Sharing:** ownership stays unchanged, while scoped/time-bounded access is granted per policy.
- **Transferring ownership:** changes the entity responsible for lifecycle, permissions, and potentially storage region, encryption, retention, billing, and audit.

With the composite FK above, directly updating `document.owner_workspace_id` while old links remain will be rejected. That is a **data safety guardrail**, not an inconvenience to strip away hastily.

A valid ownership-transfer transaction requires these steps:

1. Verify transfer authority in the source workspace and acceptance authority in the target workspace; check contract rules, retention/legal holds, and file-transfer feasibility.
2. Lock the document row, checking `version` and current owner to prevent two concurrent transfers.
3. Decide the fate of old links: remove them, keep shared copies, or recreate links in the target workspace. In the sample schema, **old links must be deleted or converted** prior to changing owner because of the composite FK.
4. Update owner, increment version, and write audit records in **the same transaction** when all related data resides in one database.
5. If external ACLs, object storage, search indexes, or message brokers are involved, use a stateful/outbox workflow with idempotent retries to complete and reconcile.
6. After commit, invalidate caches and verify users in the source workspace lose unauthorized access while users in the target workspace gain access per policy.

```mermaid
sequenceDiagram
    autonumber
    actor Admin
    participant S as Transfer service
    participant DB as Database
    participant Outbox as Event processor
    Admin->>S: Transfer document from W-2 to W-5
    S->>DB: BEGIN + lock document + verify permissions
    S->>DB: Resolve / remove links belonging to W-2
    S->>DB: UPDATE owner_workspace_id, version
    S->>DB: INSERT audit + outbox event
    S->>DB: COMMIT
    DB-->>S: Transaction confirmed
    S-->>Admin: Transfer result
    Outbox->>DB: Read unprocessed event
    Outbox->>Outbox: Sync ACL/cache/object per policy
```

This is an illustrative logical sequence, **not** a guarantee of cross-system atomicity across object storage and the database. When the document carries physical files in an external store, you may need a `TRANSFERRING` state or ordered permission switching to avoid data leaks mid-flight.

If business rules permit **true co-ownership**, replace the single owner column with a dedicated ownership relation separate from access joins, such as `document_owner(document_id, workspace_id, ownership_role)`. Clearly specify owner count rules, at least one accountable owner, veto/transfer rights, and transaction/constraint enforcement so zero-owner states cannot occur. Merely adding a many-to-many table without stating invariants leaves accountability undefined.

## 9. Concurrency Control When Multiple Links Change

Requests can arrive concurrently:

- Request A attaches document D to project P.
- Request B transfers document D from workspace W-2 to W-5.
- Request C revokes EDITOR permission from the user attaching the link.

If each request checks state in Java and writes afterward, permissions and ownership can change in between (**TOCTOU — time of check to time of use**). To preserve invariants:

- Check permissions and perform writes inside one transaction; use suitable row locks when policy requires permissions not to change before commit.
- Use composite FKs so links always stay within the same workspace.
- Use versions to detect concurrent updates to the document.
- Enforce a consistent lock ordering and bounded retries for deadlocks/serialization failures where appropriate.
- Define clear behavior when ownership changes while a link-attachment request is in flight.

Optimistic locking example:

```sql
UPDATE document
SET title = ?,
    version = version + 1
WHERE id = ?
  AND owner_workspace_id = ?
  AND version = ?;
```

Only when the affected row count equals **1** should the update be treated as successful; **0** can mean the document no longer exists under that owner, ownership transferred, or version changed. Re-read current state and return an outcome appropriate to the business rules. Versioning does not replace role checks.

Adding link rows also needs transactions and unique constraints to prevent duplicate edges. If a retried request hits a `PRIMARY KEY` conflict, never turn every unique error into success blindly: verify the existing link matches the exact document/project pair and intended permissions.

Across multiple Java workers/nodes, database constraints matter far more than in-JVM locks. `synchronized` or `ReentrantLock` only coordinate threads sharing one process, offering no protection across instances; the shared source of truth must enforce integrity.

## 10. In JPA, "Owning Side" Is Not the Business Owner

In Hibernate/JPA, the term **owning side of association** designates the side responsible for updating the **foreign key or join table** when the ORM synchronizes relationships. For example:

```java
@Entity
@Table(name = "document")
class DocumentEntity {
    @Id
    UUID id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "owner_workspace_id", nullable = false)
    WorkspaceEntity ownerWorkspace;
}
```

This snippet maps the FK column on document; here `ownerWorkspace` genuinely aligns with business ownership because the schema was designed that way. However, if you map:

```java
@ManyToMany
@JoinTable(
    name = "document_project_link",
    joinColumns = @JoinColumn(name = "document_id"),
    inverseJoinColumns = @JoinColumn(name = "project_id")
)
Set<ProjectEntity> projects;
```

the JPA side managing the join table **does not mean document owns project, or project owns document**. For link tables carrying `workspace_id`, `linked_at`, creator, or permission policies, a **dedicated link entity** is generally far clearer than a direct `@ManyToMany`. Map the full composite FKs and key rules properly; the `@ManyToMany` snippet above merely illustrates ORM terminology and **is insufficient** to enforce the invariants of our PostgreSQL schema.

Also beware: ORM `CascadeType.REMOVE` or `orphanRemoval=true` can delete entities when removed from a collection. Never enable cascade-deleting shared entities just because a UI unlinks them. ORM behavior must match the lifecycles defined in business rules and the database.

## 11. Multi-Tenant Security and Cross-Link Access Risks

An API might check permissions on the document while forgetting to check permissions on the ticket, or query links by `project_id` without tenant scoping. That is a common vector for **Broken Object Level Authorization (BOLA)**.

Dangerous request example:

```text
POST /documents/{documentId}/projects/{projectId}
{
  "workspaceId": 5
}
```

If the server trusts client-supplied `workspaceId`, merely checks that the document exists, and links it to a guessed project ID, it can leak data or mutate unauthorized records. In our example, you must:

1. Identify the caller from an authenticated session/token.
2. Fetch the document's owner and the project's workspace from trusted storage; never accept client-asserted ownership.
3. Verify both permission to edit the document and permission to link to the project.
4. Rely on composite FKs to block cross-workspace data even if another write path skips checks.
5. Return appropriate errors without leaking existence details of secret documents/tickets via differing error codes.
6. Monitor denied requests without logging sensitive payloads or tokens.

Some scenarios require **cross-tenant sharing**. Model grants explicitly, such as `document_share(document_id, grantee_workspace_id, permission, expires_at)`, and check permissions on every read/write path. An access grant does not automatically make the grantee an owner; the owner still decides retention and revocation terms unless a co-ownership contract specifies otherwise.

Never treat the fact that someone can view a document via a link as proof they may also view all metadata of the project or other users. APIs need projections and field-level/object-level authorization aligned with returned data.

## 12. Performance, Auditing, and Evolvability

A canonical-owner + multiple-link-table model makes queries explicit while adding joins and indexes. Base design on access patterns:

| Query Pattern | Supporting Structure | What to Measure |
| --- | --- | --- |
| List workspace documents by time | `document(owner_workspace_id, created_at, id)` | `EXPLAIN`, pagination, rows per tenant |
| Find project's documents | `document_project_link(workspace_id, project_id, document_id)` | Selectivity, index size, join cost |
| Find ticket's documents | `document_ticket_link(workspace_id, ticket_id, document_id)` | Links per ticket, index scan |
| Find projects a document belongs to | Primary key starting with `document_id` | Links per document, N+1 queries |
| Check membership and role | PK `(workspace_id, user_id)` | Permission check cost, cache invalidation |
| Query ownership-transfer history | Separate audit/outbox by document ID | Retention, log read permissions, traceability |

Do not create dozens of indexes before measuring; every index raises write cost and disk usage. ORM lazy loading can trigger N+1 queries when iterating over documents and accessing project/ticket collections; use projections or controlled fetches per actual query. When link counts grow very large, pagination, batching, per-type link caps, and archiving belong in the design.

**Separate auditing from live relationships.** Link tables answer "where is it attached right now?"; they do not preserve "where was it attached previously?". When business rules require history, record events like `DOCUMENT_LINKED`, `DOCUMENT_UNLINKED`, and `OWNERSHIP_TRANSFERRED` with actor, timestamp, prior/new owner, and request ID. Write audit entries in the same transaction as business data (or via a durable outbox when sending externally) so logs never claim success for rolled-back changes.

**Schema evolution:** if a legacy system inferred ownership from the first project, adding `owner_workspace_id` needs a careful migration plan:

1. Define backfill rules grounded in business logic, never picking an arbitrary link.
2. Identify records linked across multiple workspaces and route them for explicit resolution rather than silently choosing one.
3. Add the new column initially nullable or with an appropriate verification state; backfill in batches and reconcile.
4. Add unique/FK constraints, check for cross-tenant links, and fix violations cleanly.
5. Deploy compatible read/write code, switch all requests to canonical ownership, and enforce `NOT NULL` only once data is valid.
6. Benchmark new queries, test rollback, and verify delete/transfer flows.

Never mass-reassign document ownership merely because one project moved workspaces while the document still serves other projects; that changes the data contract and requires business confirmation.

## 13. Applied Exercises

**Exercise A — Separating owner and links.** An invoice is generated from an order, sent via email, and attached to a support ticket. Who owns the invoice? If the ticket closes or the email is deleted, should the invoice be deleted? Choose the owner based on legal/lifecycle responsibility rather than link count.

**Exercise B — Tenant protection.** Document D belongs to workspace 10, and project P belongs to workspace 20. Explain why two composite FKs sharing `workspace_id` in `document_project_link` render the INSERT invalid even though both document and project exist.

**Exercise C — Deleting a project.** A document is linked to two projects and one ticket. A manager deletes one project. List which rows should be deleted, which remain intact, and how to handle the case where the document is under a legal hold.

**Exercise D — Authorization.** User U is a VIEWER in workspace A, an EDITOR in workspace B, and happens to be the creator of an old document in A. Determine whether U can view/edit that document, and whether `created_by_user_id` counts as a permission grant.

**Exercise E — Concurrent transfer.** While an admin transfers a document from A to B, another worker adds a new link in A. Propose locks/transactions or versioning to prevent cross-tenant links; describe rollback/retry outcomes on conflict.

**Exercise F — JPA.** A `Project` entity marks `mappedBy` on a `@ManyToMany` association. Does that mean the project is not the business owner of the document? Distinguish ORM "owning side" from business ownership rules.

## 14. Pre-Finalization Checklist

- [ ] Clearly define **canonical owner**, creator, grantees, lifecycle steward, and links.
- [ ] Define ownership when **no links exist**, when **multiple links exist**, and when the last link is removed.
- [ ] Never infer access permissions from UUIDs, creator fields, or foreign keys; check permissions against the current principal.
- [ ] Use dedicated join tables for many-to-many links with unique constraints preventing duplicates.
- [ ] Protect tenant boundaries via composite FKs or equivalent constraints, paired with authorization checks.
- [ ] Restrict cascades strictly to edges/entities belonging to the deletion lifecycle; account for retention and legal holds.
- [ ] Model ownership transfers as dedicated operations with source/target checks, transactions, concurrency control, audits, and external-store handling.
- [ ] Use transactions and versions/locks to handle concurrent updates, permission revocations, unlinking, and transfers.
- [ ] Distinguish JPA's owning side from business ownership; audit `CascadeType.REMOVE` and `orphanRemoval`.
- [ ] Include query-driven indexes, legacy data migration plans, BOLA monitoring, auditing, and backup/restore testing.

**Core principle:** reference relationships state **who data is currently linked to**, access control states **who may operate on it**, and canonical ownership states **who is accountable for and governs its lifecycle**. Separating these three and enforcing invariants in both Java and the database keeps multi-linked systems consistent, secure, and evolvable with business needs.
