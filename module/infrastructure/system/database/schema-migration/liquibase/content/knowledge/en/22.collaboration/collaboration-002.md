# Partitioning Ownership by Business Domain or Component

In a system where multiple teams share a database, letting every team edit the same changelog or run SQL ad hoc easily leads to conflicts. The customer team might add columns, the billing team might add foreign keys, and the reporting team might create views; without clarifying who owns which schema objects and migrations, changes overlap, deployment order becomes unpredictable, and nobody has final accountability when schemas drift across environments.

**Partitioning ownership by business domain or component** means clearly defining which team designs, reviews, releases, and operates which database objects; how teams coordinate when dependencies exist or when modifying the same object; and how migrations merge into an auditable history. This lesson belongs to the **Collaboration** chapter of `DATABASE_SCHEMA_MIGRATION_LIQUIBASE`. The module focuses on managing schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration.

## 1. What Does Ownership in a Database Mean?

Ownership is not just SQL `OWNER` privileges or permission to create tables. In a Liquibase workflow, a domain or component needs clear responsibility over:

- **Data model:** tables, columns, constraints, indexes, views, routines, triggers, and objects within scope.
- **Changelog:** changeset definitions, IDs, authors, paths, preconditions, rollbacks, and dependency relationships.
- **Migration quality:** SQL review, data checks, performance, locking, transactions, idempotency/rerunnability, and recoverability.
- **Release:** deployment order, compatibility with application versions, environments, and CI/CD pipelines.
- **Operations:** incident handling, schema drift, hotfixes, backup/restore, and reconciling history after emergency changes.
- **Contracts with other teams:** specifying which columns/database APIs can be read, written, modified, or deprecated.

A team owning the customer domain may be responsible for the `customer` schema, while the payment team owns the `payment` schema. Yet if payment tables reference customers, both teams must agree on the contract and migration order. Separate ownership **does not eliminate cross-domain dependencies**.

### 1.1. Distinguishing Three Types of Ownership

| Ownership type | Question | Example |
|---|---|---|
| **Business ownership** | Which team decides data meaning and lifecycle? | The customer team defines customer statuses. |
| **Migration code ownership** | Which team edits/reviews changelogs and owns changesets? | CODEOWNERS requires the customer team to review the customer changelog directory. |
| **DBMS privileges** | Which account can read/write or alter actual objects? | The runtime user only has DML; the migration user has necessary DDL privileges. |

These three should reinforce each other but do not have to be assigned to the same person. For example, a business team owns the schema while the DDL deployment account is managed by the database platform team. Separating privileges reduces risk and clarifies accountability during incidents.

## 2. Choosing Boundaries: Business Domain or Technical Component?

There is no single way to split. Choose boundaries that reflect how data is actually owned and changed in practice.

### 2.1. Splitting by Business Domain

A business domain represents a group of related data concepts and rules:

| Domain | Objects potentially owned | Example responsibilities |
|---|---|---|
| Customer | `customer`, `customer_contact`, `customer_status` | Customer lifecycle, contact info, and data rules. |
| Order | `sales_order`, `order_line`, `order_event` | Orders, statuses, and processing history. |
| Payment | `payment`, `payment_attempt`, `refund` | Transactions, refunds, and reconciliation. |
| Inventory | `stock_item`, `warehouse`, `reservation` | Inventory stock and reservations. |
| Reporting | Views/materialized views or read models for reporting | Data read contracts, refreshes, and query performance. |

The advantage is that the team deeply understands the data semantics, makes changes close to business needs, and minimizes coordination overhead for intra-domain changes. The challenge is that cross-domain workflows may need shared data or cross-cutting constraints; a shared table may face competing modification requests from multiple teams; and domains may have different release cadences.

### 2.2. Splitting by Technical Component

A component can be a shared schema, audit, identity, reporting, storage foundation, or database extensions.

| Component | Scope | Notes |
|---|---|---|
| Audit | Log tables, audit triggers, or audit partitions | Must agree on retention and read permissions. |
| Identity | Account tables, roles, and mappings | Avoid letting business services directly alter security structures. |
| Shared reference data | Shared lookup/reference catalogs | Must have an owner deciding values and compatibility policies. |
| Reporting | Views, materialized views, summary tables | Depends on source schemas and refresh schedules. |
| Database platform | Extensions, roles, schemas, tablespaces, configuration | Usually owned by the platform/DBA team. |

Splitting by component fits shared infrastructure functions, though you should avoid turning one database team into a bottleneck for every minor business change. The platform team should own standards, permissions, tooling, and infrastructure objects; domain teams still own their own data models.

### 2.3. Choosing Boundaries by Coupling Level

Ask these questions:

1. Who understands the business rules of the data best?
2. Which team is accountable when the data is wrong?
3. Can changes be released independently?
4. Is the object written directly by multiple services?
5. Which schema dependencies must stay synchronized?
6. Can permissions be enforced at the schema or database account level?

If two teams frequently need to modify the same table, ownership boundaries are poorly drawn or integration contracts are unclear. You may need a single owner for that table, an API/event instead of cross-writes, or to re-partition data along bounded contexts.

## 3. One Owner per Mutable Object

A useful principle is **every database object has one team with final accountability**. Other teams can act as consumers, reviewers, or contributors through the process, but multiple teams should not independently alter the same object.

Example:

~~~text
customer.customer_record       -> Customer team (owner)
payment.payment_record         -> Payment team (owner)
reporting.customer_summary     -> Reporting team (owner)
platform.audit_event           -> Database platform team (owner)
~~~

If `customer_record` resides in the `customer` schema, the Customer team owns structural and data changes to that table. The Reporting team can request an extra field for reports, but must submit the request to the owner; if new data is needed, both teams agree on the contract and rollout schedule. Reporting does not add columns to the source table in its own changelog.

### 3.1. Ownership Does Not Mean Unilateral Decisions

The owner holds final accountability, yet a change may still require:

- **Business reviewer:** confirms semantics and data expectations.
- **Database reviewer:** evaluates SQL, indexes, locks, transactions, and rollbacks.
- **Consumer reviewer:** verifies dependent applications will not break.
- **Platform/DBA:** verifies privileges, operational standards, backups, and infrastructure impact.

Review depth scales with risk. Adding a low-impact nullable column may only need a lightweight review; altering a primary key or dropping a column used by multiple services requires broader coordination.

## 4. Structuring Changelogs by Domain or Component

A repository can organize changelogs by owner:

~~~text
db/
  changelog/
    root.yaml
    customer/
      changelog.yaml
      changes/
        001-create-customer.yaml
        002-add-customer-email.yaml
    order/
      changelog.yaml
      changes/
        001-create-order.yaml
        002-add-order-status.yaml
    payment/
      changelog.yaml
      changes/
        001-create-payment.yaml
    reporting/
      changelog.yaml
      changes/
        001-create-customer-summary-view.sql
    platform/
      changelog.yaml
      changes/
        001-create-audit-schema.yaml
~~~

This is an **illustrative layout**, not a mandatory Liquibase structure. Directory names reflect owners; IDs, authors, and identifying paths must be managed stably.

### 4.1. Root Changelog as the Integration Point

Example `root.yaml`:

~~~yaml
databaseChangeLog:
  - include:
      file: customer/changelog.yaml
      relativeToChangelogFile: true
  - include:
      file: order/changelog.yaml
      relativeToChangelogFile: true
  - include:
      file: payment/changelog.yaml
      relativeToChangelogFile: true
  - include:
      file: reporting/changelog.yaml
      relativeToChangelogFile: true
  - include:
      file: platform/changelog.yaml
      relativeToChangelogFile: true
~~~

The root changelog provides a **single entry point** for a migration run. It tells the pipeline which parts to load; it does not automatically resolve cross-domain dependencies, ownership, or ID conflicts.

The `include` order matters for the order in which changesets are loaded and executed. If Payment needs Customer tables to exist first, the ordering and dependency contract must be designed explicitly. Do not let accidental alphabetical order dictate deployment order.

### 4.2. Include and includeAll

- `include` explicitly specifies a changelog. This is easy to review, controls order, and minimizes surprises.
- `includeAll` loads a directory according to Liquibase's rules. This is convenient for many small files, but requires tight control over naming, ordering, included files, and how new files are added.

When multiple teams commit simultaneously, `includeAll` can cause a new file to enter the root changelog without reviewers noticing the execution order shift. If dependencies are complex or releases require strict control, explicit `include` is usually easier to reason about.

Do not move an already-executed changelog without considering `logicalFilePath`. Changing the identifying path can make Liquibase treat the same changeset as a new one, causing false pending entries or re-execution errors.

### 4.3. Do Not Use Folders as the Only Isolation Mechanism

Two teams with separate folders that share DDL privileges across all schemas can still alter each other's objects. Folders help organize source code and reviews; real boundaries also require:

- Owners explicitly documented in repository policy/docs.
- CODEOWNERS or equivalent review rules.
- Appropriately scoped runtime and migration accounts.
- Schema/database grants limiting change scope.
- CI checks for changelog conventions, naming, and object scope where feasible.

## 5. ID, Author, and Path: Avoiding Collisions When Collaborating

Liquibase identifies changesets by the tuple **ID, author, and changelog identifying path**. When multiple teams work in parallel, reusing an ID does not necessarily collide if the tuple differs, but hard-to-read IDs or unstable identifiers complicate auditing and reviews.

### 5.1. ID and Author Conventions

A clear convention might look like:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: customer-2026-11-19-001
      author: team-customer
      changes:
        - addColumn:
            tableName: customer_record
            columns:
              - column:
                  name: preferred_language
                  type: VARCHAR(20)
~~~

The ID in the example uses a date and sequence to reduce collisions when many people contribute. UUIDs or other conventions can be used; what matters is that the ID is stable and never reused for a different change. `author` should be a team or individual identifier per policy, and should not be changed arbitrarily after deployment.

### 5.2. When Merging Two Branches

Suppose the Customer and Payment branches both add changesets:

~~~text
Branch customer:
  customer/.../001-add-language

Branch payment:
  payment/.../001-add-payment-status
~~~

If each file has its own identifying path, overlapping IDs do not automatically mean the same changeset. However, verify:

- Both files are included in root.
- No duplicate identifying tuples exist.
- Execution order between dependent changesets is defined.
- Two branches did not edit the same underlying changelog file.
- Whether either changelog has already run in any environment before changing a path/ID.

Never edit an already released ID just to resolve a merge conflict; add a new changeset or handle identifiers through a verified plan.

## 6. Cross-Domain Dependencies and Migration Order

Splitting ownership does not mean every domain can deploy independently in all cases. One domain may depend on an object owned by another domain:

~~~text
Customer domain
  customer_record(id)
       |
       | referenced by
       v
Payment domain
  payment_record(customer_id)
       |
       v
Reporting domain
  customer_payment_summary view
~~~

In this example:

- The Customer owner creates and manages `customer_record`.
- The Payment owner creates `payment_record` and a foreign key to Customer if the architecture chooses a database-level FK.
- The Reporting owner creates a view depending on both tables.

### 6.1. Dependency Coordination Rules

1. Consumers must not create or alter objects owned by another owner.
2. The owner provides the contract: schema, types, nullability, semantics, uniqueness, and compatibility rules.
3. Changesets creating source objects must be deployed before dependent objects.
4. Contract-breaking changes require a transition roadmap and consumer confirmation.
5. Source objects are dropped only after all dependencies have migrated away or been removed.

### 6.2. Are Cross-Domain Foreign Keys Always Necessary?

No. Foreign keys let the DBMS enforce referential integrity, but they can introduce deployment coupling between two domains, especially when they belong to independent services/databases. If data is distributed or services own separate databases, a cross-database foreign key may be infeasible or inappropriate.

The decision to use an FK should consider:

- Do both tables genuinely live in the same database and the same operational boundary?
- Can migration ordering and release compatibility be guaranteed?
- Will deletes/archival in the source domain affect the consuming domain?
- Can the contract be enforced via APIs/events and asynchronous checks instead?

Do not add FKs just to make the schema look neat, and do not skip FKs just to avoid coordination if the business requires synchronous integrity guarantees.

### 6.3. Dependencies in the Changelog

Liquibase executes changesets in the order loaded from the changelog after applying filters and conditions. Do not assume Liquibase infers all dependencies purely from SQL or table names. Order your includes, split changelogs, and design preconditions appropriately.

Preconditions like `tableExists` or `columnExists` can halt a migration if a dependency is missing. They act as assumption guards, not a replacement for ordering plans. Using `onFail="MARK_RAN"` to skip missing dependencies can record history as processed while the actual object was never created.

## 7. Separating Privileges at the DBMS Level

A sound collaboration workflow does not rely on code review alone. Database accounts must reflect actual responsibilities.

| Account/role | Typical privileges | Should not have by default |
|---|---|---|
| Application runtime | SELECT/INSERT/UPDATE/DELETE needed by the app. | Broad schema ALTER/DROP privileges. |
| Liquibase migration | DDL and privileges needed to update schemas in scope. | Full server admin privileges if unnecessary. |
| Read-only/reporting | SELECT on allowed views/tables. | DML or DDL privileges. |
| DBA/platform | Infrastructure admin, users, backups, configuration, incidents. | Using personal accounts to run everyday applications. |

Separate schemas can be created per domain with scoped grants:

~~~sql
-- PostgreSQL example; adjust owner/role per actual policy.
CREATE SCHEMA customer AUTHORIZATION customer_owner;
GRANT USAGE ON SCHEMA customer TO customer_app;
GRANT SELECT, INSERT, UPDATE, DELETE
ON ALL TABLES IN SCHEMA customer TO customer_app;
~~~

This example only illustrates privileges; privileges on future objects, default privileges, sequences, and routines must be configured separately if the application requires them. Do not grant DDL privileges to the runtime role just to bypass permission errors during migrations.

### 7.1. One Database, Multiple Schemas, or Multiple Databases?

| Model | Benefits | Trade-offs |
|---|---|---|
| Single shared schema | Easy FKs and joins; single place to manage. | High coupling, hard to restrict privileges by owner. |
| One database, multiple domain schemas | Clearer naming and grant boundaries; intra-database transactions/FKs possible depending on DBMS. | Must manage cross-schema grants, migrations, and dependencies. |
| Separate database per service/domain | Stronger operational and permission isolation. | No standard cross-database transactions/FKs; integration via APIs/events. |

Do not choose a storage topology merely to make changelog directory layout convenient. Boundaries must fit domain logic, workload, consistency needs, backup/restore, security, and operability.

## 8. Owner-Based Changeset Review Workflow

Every schema-changing pull request should include at minimum:

- Owning domain/component and designated reviewers.
- Affected objects and before/after states.
- Business rationale and impacted consumers.
- New changelog/changeset, preconditions, and rollback.
- SQL preview on the target DBMS.
- Transaction behavior, locking, downtime, and data volume assessment.
- Backfill/validation plan if modifying data.
- Compatibility plan for old/new application versions.
- Handling procedure if deployment fails or requires restore.

### 8.1. Risk-Based Review Matrix

| Change | Required owner review | Collaborating teams typically needed |
|---|---|---|
| Add intra-domain nullable column | Domain owner | Consumers if they read the object. |
| Add FK to another domain | Both domain owners | DBA/platform, deployment team. |
| Drop column or breaking type change | Domain owner | All consumers, QA, platform. |
| Add index on large table | Domain owner | DBA/platform and operations team. |
| Modify shared trigger/routine | Component owner | All dependent domains and security reviewer. |
| Change roles/grants/schemas | Platform/DBA | Domain owner and security. |

Review rigor can scale with size, but **the final owner must be identified before merging**.

### 8.2. CODEOWNERS and Path Protection

Example CODEOWNERS rules:

~~~text
/db/changelog/customer/   @team-customer
/db/changelog/order/      @team-order
/db/changelog/payment/    @team-payment
/db/changelog/reporting/  @team-reporting
/db/changelog/platform/   @team-database-platform
/db/changelog/root.yaml   @team-database-platform @team-release
~~~

This is an example of CODEOWNERS syntax; adjust team names for your actual Git platform. CODEOWNERS enforces review requirements but does not replace database permission controls, migration testing, or release approvals.

The root changelog may require platform and release owners because it coordinates global ordering. Domain teams still review the contents of their own changelogs.

## 9. Conflicts When Multiple Teams Modify the Same Object

The hardest scenario is when two teams both need to alter one table or add changesets depending on the same column.

Example:

- Customer wants to make `customer_record.email` nullable to support unverified profiles.
- Marketing wants to add a unique index on `email` because it uses email as a campaign identifier.

Both requirements can conflict: a unique index allows multiple NULLs depending on the DBMS, yet many records without emails or duplicate emails can violate business rules. Two PRs must not be merged independently only to discover the conflict afterward.

### 9.1. Resolution Process

1. Designate the table owner as the coordinator.
2. Document each requirement, data invariant, and consumer.
3. Agree on the final contract: nullable or not, table-wide uniqueness vs. non-null values only, collation/case sensitivity.
4. Design an ordered sequence of changesets, potentially split into expand and contract steps.
5. Consolidate or coordinate PRs to avoid two competing changesets targeting the same object.
6. Test against a representative data snapshot, checking for duplicates/NULLs before adding constraints.
7. Release on a schedule compatible with running application versions.

### 9.2. Do Not Resolve Conflicts by Editing Released Changesets

If a Customer changeset has already run, Marketing should not edit it to add a unique index. Add a new changeset owned by the object owner or an authorized delegate, reviewed by the relevant teams. This keeps Liquibase history clear and ensures rollbacks/investigations remain grounded.

## 10. Sharing Data Without Sharing Schema Modification Rights

A data-consuming team does not necessarily need permission to alter source tables. Several patterns exist:

| Sharing pattern | When appropriate | Responsibilities |
|---|---|---|
| View managed by source owner or reporting owner | Need a stable read contract within the same database. | View owner manages the definition; source owner announces changes. |
| Read model/projection | Need data optimized for specific queries. | Projection team manages its schema and sync pipeline. |
| API/service contract | Another service owns a separate database. | Producer manages data; consumer uses API. |
| Event/CDC | Need asynchronous integration or read-model construction. | Producer manages event schema/versioning; consumer manages its own storage. |
| Replication/read replica | High read demand or reporting workloads. | Platform manages replication; data owner manages contracts. |

Do not let another service directly access and mutate a domain's table simply because they share a database. If cross-writes are truly required, establish an explicit contract and owner approval, and evaluate whether domain boundaries are being violated.

### 10.1. Views Also Have Owners

A reporting view may depend on both Customer and Payment tables. The Reporting team owns the view and the changeset that creates it, but does not own the source tables. When a source column is renamed or removed, the source owner must notify and coordinate prior to rollout.

An expand–migrate–contract approach can be applied:

1. Add the new column alongside the old column.
2. Migrate views and consumers to the new column.
3. Confirm no queries still reference the old column.
4. Drop the old column in a new changeset after owner/consumer confirmation.

## 11. Releases and Multi-Domain Deployment Ordering

The root changelog forms a single deployment stream, yet releases still need to manage cross-team dependencies. A cross-domain change may require:

~~~text
Release R:
  1. Customer: add new nullable column
  2. Payment: add referencing column/compatible logic
  3. Deploy Customer and Payment apps able to read both formats
  4. Backfill data
  5. Reporting: update view
  6. Verify all consumers
  7. Customer: contract, drop old column in a later release
~~~

This is an illustrative schedule; actual sequencing depends on dependencies and rollout strategy. Do not bundle everything into one giant changeset just because it ships in one release. Splitting changesets by step pinpoints exactly what succeeded if an error occurs.

### 11.1. One Owner or One Central Pipeline?

| Model | Characteristics | Suitable when |
|---|---|---|
| **Central migration pipeline** | One pipeline runs the root changelog and orchestrates the entire database. | Shared database requiring global ordering and tight control. |
| **Per-domain pipeline** | Each domain has its own changelog/pipeline, using separate schemas/databases or a defined orchestration mechanism. | Domains are relatively independent and can release separately. |

If multiple independent pipelines run against **one database and the same Liquibase history table**, understand locking behavior and changeset ordering. Locks serialize history table updates, but they do not solve business dependencies or DDL conflicts. Do not let multiple pipelines concurrently modify the same object arbitrarily.

For a shared database, a central pipeline is generally easier to govern; domain teams still own changeset content, while the release/platform team handles integration and execution.

## 12. Accounts and Changelogs Across Multiple Databases

In a database-per-service architecture, each service typically has:

- Its own root changelog.
- Its own `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK` tables.
- Its own migration account.
- Its own release and backup procedures.
- API/event contracts with other services.

Do not use a single migration account with DDL privileges across all databases unnecessarily. If a business workflow requires migrating multiple databases, orchestration must define ordering, retries, and per-database state; never assume a single Liquibase transaction commits atomically across independent databases.

## 13. Handling Hotfixes and Out-of-Band Changes Under Ownership

A DBA hotfix may be necessary to restore service. Once stabilized, the object owner must:

1. Collect the exact SQL, timestamp, ticket, executor, and databases where it was applied.
2. Inspect the actual object across all environments.
3. Decide whether the hotfix is kept or needs remediation.
4. Create a new changeset reflecting the accepted change, or a migration bringing schemas back into alignment.
5. Test starting from both a pre-hotfix database and a post-hotfix database.
6. Reconcile `DATABASECHANGELOG`, schema diffs, and data afterward.

Do not edit previously executed historical changesets to "retroactively insert the hotfix." Do not delete `DATABASECHANGELOG` rows or run `changelogSync` to clean up history without inspecting the schema first.

## 14. Collaboration in CI/CD

An ownership-aware CI/CD workflow can include:

~~~mermaid
flowchart TD
    A[Domain team opens changelog PR] --> B[CODEOWNERS requires owner review]
    B --> C[Check ID/path/include and dependencies]
    C --> D[Liquibase validate + status + SQL preview]
    D --> E[Test on representative DB]
    E --> F[Consumer and platform review if needed]
    F --> G[Merge into release root]
    G --> H[Coordinated migration pipeline]
    H --> I[Verify DATABASECHANGELOG and schema]
    I --> J[Smoke test service and consumers]
~~~

Checks that can be automated:

- New changelog files must sit inside an allowed owner directory.
- ID/author/path do not collide per conventions.
- Child changelogs must be included.
- New changesets do not modify already released content outside policy.
- Root changelog dependency ordering is reviewed.
- `validate`, `status`, and SQL previews run using a pinned Liquibase version.
- Migration tests run against the same DBMS type with representative data.
- Reporting when a changeset affects objects across multiple domains so corresponding reviewers are engaged.

Automation cannot replace business review, lock impact analysis on large tables, or hotfix approvals. CI should surface evidence for reviewers to decide.

## 15. Common Collaboration Pitfalls

| Symptom | Cause | Resolution |
|---|---|---|
| Two teams add columns to the same table concurrently | No single owner or shared contract. | Assign an owner and merge requirements/changesets. |
| Duplicate changeset identifiers | Unclear ID/author/path convention. | Check history and identifiers; create a new ID before releasing. |
| Merged cleanly, but migrations run out of order | Include order or dependencies not reviewed. | Order the root changelog and add appropriate preconditions. |
| One team drops a column another team uses | Consumers not notified or no contract. | Use expand–migrate–contract; verify usage before contracting. |
| Domain pipelines run concurrently on shared DB | No release orchestration; mistaking lock for dependency manager. | Use a coordinated central pipeline or clearly separate databases/ownership. |
| Runtime app can run ALTER TABLE | Over-privileged grants or ORM auto-DDL enabled. | Separate runtime and migration roles; disable auto-DDL in production. |
| Hotfix missing from changelog | No post-hotfix reconciliation process. | Owner records it via a new changeset and re-diffs. |
| Root changelog picks up unexpected files | Uncontrolled `includeAll` usage. | Review filters/ordering; consider explicit `include`. |
| Moving changelog marks old changesets pending | Identifying path changed. | Preserve `logicalFilePath` and check `FILENAME`. |
| Multiple teams edit a shared view | No component owner or dependency contract. | Assign a view owner and coordinate with source table owners. |

## 16. Verified Practice Exercise

**Context:** A system has three domains—Customer, Payment, and Reporting—sharing one PostgreSQL database. Customer owns customer tables, Payment owns payment tables, and Reporting owns summary views.

### Phase A — Partitioning Ownership

1. List tables, views, routines, and schemas belonging to each domain.
2. Assign one final owner to each object.
3. Identify shared objects, consumers, and access privileges.
4. Define ID/author/path conventions and reviewers for each changelog directory.

### Phase B — Organizing Changelogs

1. Create domain-based changelog folders in the lab project.
2. Write child changelogs for Customer, Payment, and Reporting.
3. Create a root changelog using explicit `include`.
4. Order source table creation before dependent tables and views.
5. Run `validate` and inspect the SQL preview on a test PostgreSQL instance.

### Phase C — Simulating a Cross-Domain Conflict

1. Simulate Customer wanting to change email nullability while Reporting relies on email as a dimension.
2. Document the current contract and consumers.
3. Design a backward-compatible change, such as adding columns/logic in parallel before contracting.
4. Require review from both Customer and Reporting owners.
5. Run the migration on a test database seeded with NULLs/duplicates to validate constraint behavior.

### Phase D — Verifying Pipeline and Privileges

1. Use a runtime role with only necessary DML privileges.
2. Use a separate migration role to apply the changelog.
3. Verify that the runtime role cannot accidentally ALTER/DROP objects.
4. Verify that the root changelog loads all changesets in the right order.
5. Re-run the pipeline and reconcile `DATABASECHANGELOG`, schema, views, and the application.

**Passing criteria:** every object has an owner; consumers never alter source objects directly; dependencies are explicit; root changelog integrates in order; runtime/migration privileges are separated; cross-domain changes are reviewed and tested.

## 17. Ownership Design Checklist

- [ ] Every key schema/table/view/routine has an owner with final accountability.
- [ ] Domain/component boundaries reflect data semantics and independent releasability.
- [ ] Consumers and read/write contracts are listed for shared objects.
- [ ] Changelogs are organized by owner with a reviewed root include.
- [ ] ID, author, and filename/logicalFilePath follow stable conventions.
- [ ] Include order and cross-domain dependencies are defined.
- [ ] CODEOWNERS or equivalent review gates protect migration directories.
- [ ] Runtime and migration roles have separated privileges.
- [ ] Shared objects have a clear coordination workflow and owner.
- [ ] Breaking changes use a compatibility path instead of abruptly dropping columns.
- [ ] Out-of-band hotfixes are captured in new changesets after investigation.
- [ ] Pipeline includes validate, status, SQL preview, testing, and post-deploy verification.
- [ ] Multiple pipelines do not compete arbitrarily on the same database/object.
- [ ] Backup/restore and incident procedures exist for high-risk changes.

## 18. Self-Check Questions

1. How do business ownership, changelog ownership, and DBMS privileges differ?
2. When should changelogs be split by domain versus by component?
3. Why does every object need one final owner even when multiple teams use it?
4. What role does the root changelog play when multiple teams develop child changelogs?
5. How do `include` and `includeAll` differ in ordering control?
6. Why does changing the path of an executed changelog require considering `logicalFilePath`?
7. How do you handle dependencies when Payment requires Customer tables?
8. When do cross-domain foreign keys create undesirable coupling?
9. Why does CODEOWNERS not replace DBMS permissions and migration testing?
10. Why should the runtime role not hold broad DDL privileges?
11. When two teams want to modify the same column, who coordinates and what must be agreed upon?
12. How can data be shared without letting consumers directly modify source tables?
13. Why can multiple pipelines running on the same database still cause errors despite Liquibase locking?
14. After a DBA hotfix, what must the owner do to bring the change back into migration history?

## Conclusion

Partitioning ownership by business domain or component makes it clear **who decides structure, who manages changesets, and who owns operations**. Owner-scoped changelogs, explicit root includes, stable identifiers, appropriate DBMS privileges, and cross-domain review workflows create controllable collaboration boundaries. Liquibase provides history tracking and deployment mechanics; teams still must manage dependencies, consumer contracts, permissions, and release ordering. When every object has a clear owner and every change passes through a verified process, `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` supports multi-team development while keeping schemas consistent, traceable, and safe to evolve.
