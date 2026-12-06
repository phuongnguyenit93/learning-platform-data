# Customizing SQL Insert, Update, or Delete and the Responsibility to Preserve Correct State

In Hibernate/JPA, applications typically interact with entities using `persist()`, mutating properties on managed objects, or `remove()`. Hibernate tracks entity state and generates appropriate SQL `INSERT`, `UPDATE`, and `DELETE` statements on flush. This is the preferred path because the ORM can synchronize identifiers, version locks, associations, callbacks, and the persistence context based on mappings.

However, some systems need to **replace the SQL Hibernate emits by default**: soft deleting with `UPDATE` instead of `DELETE`, calling stored procedures, writing extra database-managed audit columns, or adapting to an existing schema with special DML rules. Hibernate provides annotations such as **`@SQLInsert`, `@SQLUpdate`, and `@SQLDelete`** to declare custom SQL statements for entity write operations.

The ability to write custom SQL comes with responsibility: **Hibernate still manages entity lifecycle and state under ORM rules, so your hand-written SQL must uphold those assumptions**. A SQL statement that executes cleanly in the database does not automatically leave in-memory state, optimistic locking, associations, and subsequent reads consistent.

This lesson focuses on use cases, execution mechanics, parameter ordering, affected row counts, soft deletes, state synchronization, and real-world risks when working with Hibernate ORM.

## 1. Where Does Hibernate's Default SQL Come From?

Consider the entity:

~~~java
import jakarta.persistence.*;

@Entity
@Table(name = "catalog_items")
public class CatalogItem {

    @Id
    private Long id;

    @Column(nullable = false)
    private String label;

    protected CatalogItem() {}

    public CatalogItem(Long id, String label) {
        this.id = id;
        this.label = label;
    }

    public void rename(String newLabel) {
        this.label = newLabel;
    }
}
~~~

When using:

~~~java
CatalogItem item = new CatalogItem(10L, "Original");
entityManager.persist(item);
entityManager.flush();
~~~

Hibernate typically sends a statement semantically equivalent to:

~~~sql
INSERT INTO catalog_items (label, id)
VALUES (?, ?);
~~~

When modifying a managed entity:

~~~java
CatalogItem managed = entityManager.find(CatalogItem.class, 10L);
managed.rename("Updated");
entityManager.flush();
~~~

Hibernate may send:

~~~sql
UPDATE catalog_items
SET label = ?
WHERE id = ?;
~~~

When removing:

~~~java
entityManager.remove(managed);
entityManager.flush();
~~~

Hibernate may send:

~~~sql
DELETE FROM catalog_items
WHERE id = ?;
~~~

This is **illustrative SQL**, not a guarantee of column order or exact statement format across versions. Actual SQL depends on metadata, dialect, ID strategy, update configuration, version locks, and related mappings.

Normally, Hibernate is responsible for:

1. Deciding **when** to INSERT, UPDATE, or DELETE.
2. Identifying the entity and persistent properties participating in the operation.
3. Generating SQL matching the schema and dialect.
4. Binding the corresponding JDBC parameters.
5. Executing within the active transaction.
6. Synchronizing entity state, verifying affected row counts, and checking version locks per configuration.

When replacing SQL with a custom statement, most responsibilities from steps 1, 2, 4, 5, and persistence context management **still remain**. You must write SQL that matches the assumptions of those remaining steps.

## 2. Three Hibernate Annotations for Replacing DML

The annotations are imported from Hibernate:

~~~java
import org.hibernate.annotations.SQLInsert;
import org.hibernate.annotations.SQLUpdate;
import org.hibernate.annotations.SQLDelete;
~~~

| Annotation | ORM Operation Attached To | Purpose |
| --- | --- | --- |
| `@SQLInsert` | SQL when Hibernate inserts an entity row | Replaces the default `INSERT` |
| `@SQLUpdate` | SQL when Hibernate updates an entity row | Replaces the default `UPDATE` |
| `@SQLDelete` | SQL when Hibernate deletes an entity row | Replaces the default `DELETE`; can use `UPDATE` for soft delete |

These annotations are **Hibernate features**, not part of the Jakarta Persistence/JPA standard. If you switch providers, the code will have to be replaced or adjusted.

Example illustrating all three syntaxes on a minimal entity with an assigned ID and one persistent field:

~~~java
import jakarta.persistence.*;
import org.hibernate.annotations.SQLDelete;
import org.hibernate.annotations.SQLInsert;
import org.hibernate.annotations.SQLUpdate;

@Entity
@Table(name = "catalog_flags")
@SQLInsert(sql = """
    INSERT INTO catalog_flags (enabled, id)
    VALUES (?, ?)
    """)
@SQLUpdate(sql = """
    UPDATE catalog_flags SET enabled = ?
    WHERE id = ?
    """)
@SQLDelete(sql = """
    DELETE FROM catalog_flags
    WHERE id = ?
    """)
public class CatalogFlag {

    @Id
    private Long id;

    @Column(nullable = false)
    private boolean enabled;

    protected CatalogFlag() {}

    public CatalogFlag(Long id, boolean enabled) {
        this.id = id;
        this.enabled = enabled;
    }

    public void setEnabled(boolean enabled) {
        this.enabled = enabled;
    }
}
~~~

The example intentionally keeps **only two persistent columns: `enabled` and `id`**, with no `@Version` or auto-generated ID, to illustrate parameter concepts. These statements nearly match default SQL, so in a real application **there is no good reason to override DML just to repeat what Hibernate already generates**.

For complex entities, secondary-table setups, database-generated columns, version locks, or generated IDs, the list and order of `?` placeholders can change. Do not copy a minimal example verbatim into complex mappings.

### 2.1. Hibernate Still Decides When to Run SQL

`@SQLUpdate` does not force Hibernate to send an UPDATE when a setter is called. If the entity has no persistent changes or Hibernate does not consider it dirty, the custom SQL **will not run**.

Similarly, `@SQLDelete` is applied when Hibernate executes an entity delete in the proper lifecycle. It does not mean every SQL delete from any source automatically becomes the custom statement.

### 2.2. Annotations Declare Static SQL

The string in `sql = "..."` is declared in the mapping. Entity values are still bound by Hibernate into `?` parameters. Never concatenate user input directly into SQL, and do not treat the annotation as a tool for dynamically altering table names or predicates per request.

If operations must differ by state or request, consider domain methods, services, dedicated parameterized SQL, converters, events, or suitable Hibernate mechanisms rather than stuffing every business branch into static DML SQL.

## 3. Question Mark (`?`) Order Is a Strict Contract

A critical rule of custom SQL: **Hibernate binds parameters in the order dictated by its metadata**, not by the Java field names you expect.

For example:

~~~java
@SQLUpdate(sql = """
    UPDATE catalog_flags SET enabled = ?
    WHERE id = ?
    """)
~~~

The SQL expects the first `?` to receive `enabled` and the second `?` to receive `id`. If mistakenly written as:

~~~sql
UPDATE catalog_flags
SET id = ?
WHERE enabled = ?;
~~~

while Hibernate still binds in the original order, the database may receive wrong types, update wrong rows, or throw errors. **Having the right number of question marks does not make the SQL semantically right.**

In Hibernate custom DML, columns used to locate the row—such as primary keys and optimistic locking columns—have parameter positions prescribed by Hibernate. Other properties also follow ordering based on Hibernate mappings; **do not guess from field declaration order in the class**.

Specifically, when an entity has:

- Composite primary keys (`@EmbeddedId`, `@IdClass`);
- `@Version`;
- Composite/embeddable properties;
- Multiple tables (`@SecondaryTable`);
- Database-generated columns;
- Inheritance or complex associations;

the bind count and order may differ from simple examples. Custom SQL must match the **exact Hibernate version and current mapping**.

### 3.1. Approach During Implementation

Before replacing SQL:

1. Identify the entity mapping, persistent columns, and columns belonging to each table.
2. Observe the SQL Hibernate generates before overriding.
3. Confirm the JDBC bind parameters Hibernate expects for the target operation.
4. Write the custom SQL with matching `?` count, order, and JDBC types.
5. Verify actual results in a test environment with a database/driver matching production.
6. Review the mapping whenever adding columns, `@Version`, or changing ID strategies.

In Hibernate 6, SQL and bind loggers help inspect this:

~~~yaml
logging:
  level:
    org.hibernate.SQL: DEBUG
    org.hibernate.orm.jdbc.bind: TRACE
~~~

Only enable detailed bind logging in appropriate environments as it can log sensitive data. Also note that custom SQL can be harder to reason about from logs than Hibernate-generated SQL; verify the values actually written in the database when needed.

## 4. `@SQLInsert`: Customizing Row Creation

`@SQLInsert` replaces the INSERT emitted by Hibernate for the mapped entity/table. Use cases include:

- Calling a database-mandated stored procedure to write data.
- Compatibility with a legacy schema requiring special SQL expressions on insert.
- A specific reason to embed a SQL transformation.
- Specialized database operations not expressible with standard mappings.

Example of intent:

~~~java
@SQLInsert(sql = """
    INSERT INTO catalog_flags (enabled, id)
    VALUES (?, ?)
    """)
~~~

Here the application still calls `persist()`; Hibernate uses the declared SQL instead of generating its own INSERT.

### 4.1. Auto-Generated IDs Are a Significant Risk

When IDs are generated by the database, such as:

~~~java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
~~~

Hibernate has specific expectations for **retrieving the newly generated key** from the INSERT. A custom INSERT using a stored procedure, `RETURNING`, or another construct must be compatible with Hibernate's ID-retrieval mechanism and the JDBC driver.

Do not arbitrarily add `@SQLInsert` to an `IDENTITY`-based entity assuming Hibernate can always read back the ID afterward. If the goal is merely filling a default value, database defaults, generated-value mappings, or callbacks usually work without replacing the entire INSERT.

### 4.2. Default Columns and Database-Generated Values

Suppose a table has:

~~~sql
created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
~~~

If a custom INSERT **omits** `created_at`, the database may generate the value, yet the managed Java entity might not immediately contain that exact timestamp.

Consider:

- Does Hibernate know the column is database-generated?
- Is there a corresponding generated-value mapping?
- When must the value be read back?
- Is `refresh()` or a follow-up query needed?
- Is the object in the persistence context synchronized with the database after INSERT?

One declarative approach uses Hibernate's `@Generated` annotation for database-generated attributes in supported versions; in other mappings, an explicit fetch of generated values may be required. **A successful INSERT does not mean Java state is already correct.**

### 4.3. Do Not Arbitrarily Turn `@SQLInsert` into an Upsert

A common request: "insert if absent, update if present." Some databases support `INSERT ... ON CONFLICT ...` or `ON DUPLICATE KEY UPDATE`. However, putting an upsert into `@SQLInsert` does not make Hibernate understand that the entity already existed.

Hibernate is still executing **an INSERT operation in the ORM lifecycle**; it has expectations regarding affected row count, identity, version, callbacks, and caches. If the SQL actually updates an existing row or skips insertion, the managed object can diverge from reality.

For business upserts, it is usually better to create a dedicated repository method or native SQL command and explicitly manage persistence context synchronization, keys, and return values; only use `@SQLInsert` for this when you fully understand Hibernate's contract.

## 5. `@SQLUpdate`: Customizing SQL When an Entity Changes

`@SQLUpdate` intercepts the UPDATE Hibernate emits when a managed entity needs to synchronize persistent changes.

Example for an entity with only `id` and `enabled`:

~~~java
@SQLUpdate(sql = """
    UPDATE catalog_flags
    SET enabled = ?
    WHERE id = ?
    """)
~~~

Hibernate still uses dirty checking to decide whether an UPDATE is needed; the annotation only specifies **which SQL statement executes when an UPDATE is scheduled**.

### 5.1. Custom SQL Does Not Replace Dirty Checking

Suppose an entity has:

~~~java
CatalogFlag flag = entityManager.find(CatalogFlag.class, id);
flag.setEnabled(true);
~~~

If `enabled` was already `true`, Hibernate may not detect a persistent change needing an update. Any audit logic placed inside a custom UPDATE **will not run automatically** when no update occurs.

Therefore, using custom SQL to express behavior like "record every time the user clicks the button" even when data hasn't changed is usually unsuitable. That behavior requires an explicit business operation, such as inserting an audit event through a service or dedicated query.

### 5.2. When SQL Updates Additional Columns Outside Java State

For example, a reasonable intent is letting the database update a timestamp:

~~~sql
UPDATE catalog_flags
SET enabled = ?,
    updated_at = CURRENT_TIMESTAMP
WHERE id = ?;
~~~

However, if the entity also maps `updatedAt`, the managed object after flush may **still hold the old value** if Hibernate does not know the column is database-generated.

Depending on configuration, mark the column as generated so Hibernate reads it back, or explicitly call `refresh()` after flush when needed. Do not assume database triggers or `CURRENT_TIMESTAMP` expressions automatically update Java fields.

### 5.3. Non-Updatable Columns and Partial Mappings

If a field declares:

~~~java
@Column(name = "external_code", updatable = false)
private String externalCode;
~~~

Hibernate treats it as a value that should not be written in normal UPDATEs. When writing custom SQL, ensure you **do not accidentally violate** read-only semantics or overwrite fields the application promised never to modify.

Similarly, if an entity has many persistent columns but a custom UPDATE updates only a subset, changes to the remaining fields can be **silently lost**: Hibernate assumes the update succeeded while the SQL failed to persist all modified attributes.

Thus, custom UPDATEs must cover all properties Hibernate expects to synchronize, or else you must intentionally split mappings or adjust the model.

## 6. `@SQLDelete`: Customizing Row Deletion

`@SQLDelete` lets Hibernate execute a different SQL statement when an entity is deleted via the ORM lifecycle. This can be a special DELETE, a stored procedure, or an UPDATE setting a soft-delete flag.

Ordinary example:

~~~java
@SQLDelete(sql = """
    DELETE FROM catalog_flags
    WHERE id = ?
    """)
~~~

There is no benefit when the SQL is identical to the default, but this mechanism becomes useful for **soft deletes**.

### 6.1. Soft Delete: Replacing DELETE with UPDATE

Soft delete means keeping the physical row while marking it hidden from standard business queries:

~~~sql
UPDATE documents
SET deleted = true
WHERE id = ?;
~~~

An illustrative Hibernate 6 mapping:

~~~java
import jakarta.persistence.*;
import org.hibernate.annotations.SQLDelete;
import org.hibernate.annotations.SQLRestriction;

@Entity
@Table(name = "documents")
@SQLDelete(sql = """
    UPDATE documents SET deleted = true
    WHERE id = ?
    """)
@SQLRestriction("deleted = false")
public class Document {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String title;

    @Column(nullable = false)
    private boolean deleted = false;

    protected Document() {}

    public Document(String title) {
        this.title = title;
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }
}
~~~

To avoid complicating bind ordering, this example **omits `@Version`**. Each row has only a single primary key; the custom SQL delete uses one ID parameter.

When the application calls:

~~~java
Document document = entityManager.find(Document.class, id);
entityManager.remove(document);
entityManager.flush();
~~~

Hibernate executes SQL like `UPDATE documents SET deleted = true WHERE id = ?` instead of physically deleting the row. At the same time, `remove()` still **removes the entity from the persistence context** per the JPA lifecycle. You should not keep treating the removed object as a normal managed entity simply because the database retains the row.

### 6.2. `@SQLRestriction` Handles Reads, `@SQLDelete` Handles Writes

If you only have:

~~~java
@SQLDelete(sql = """
    UPDATE documents SET deleted = true WHERE id = ?
    """)
~~~

the delete statement changed to an update, yet other queries **can still read rows where `deleted = true`**. Consequently, older soft-delete implementations had to add filtering conditions to queries.

Hibernate provides `@SQLRestriction("deleted = false")` in versions supporting this annotation to add a static mapping-level filter:

~~~java
@SQLRestriction("deleted = false")
~~~

This condition is a **SQL fragment**, not JPQL, and does not support dynamic parameters like a parameterized Hibernate filter. It typically fits when every read through this entity must exclude deleted rows.

Several important limitations:

- A static condition can make admin screens that need to view deleted rows require a separate intentional access path.
- **Hand-written native SQL** queries do not automatically receive this condition.
- Bulk DML operations take a different path from entity lifecycles.
- Soft-delete logic can also affect associations, cascades, uniqueness, and child-record deletion.

In newer Hibernate versions supporting **`@SoftDelete`** (since Hibernate 6.4), consider built-in support over manually combining `@SQLDelete` and filter predicates. Exact API, scope, and limitations depend on the Hibernate version; do not mix both mechanisms arbitrarily on the same entity.

### 6.3. Soft Delete Does Not Make the Database Treat It as "Deleted"

After `remove()`:

- The row in the database **still exists** with `deleted = true`.
- A filtered Hibernate query will not return that row in normal datasets.
- An unfiltered native query can still find the row.
- Foreign keys from other tables can still reference the row.
- Table-wide `UNIQUE` constraints still treat values in deleted rows as occupied.
- Storage grows over time without a purge/archive policy.

PostgreSQL example when enforcing unique document codes only among non-deleted rows:

~~~sql
CREATE UNIQUE INDEX ux_documents_active_code
ON documents (code)
WHERE deleted = false;
~~~

The **partial unique index** syntax above is PostgreSQL-specific. Uniqueness over active rows must be designed for your business needs and DBMS; `@SQLDelete` does not create that index automatically.

## 7. Checking Affected Row Count: SQL Running Does Not Mean the Operation Succeeded

An `UPDATE ... WHERE id = ?` statement can complete without error while affecting **0 rows**. This can happen when:

- The row was deleted by another transaction.
- The version condition no longer matches.
- A tenant or protective predicate does not match.
- Data was modified earlier.
- The custom SQL has a mistake in its `WHERE` condition.

If Hibernate believes it updated or deleted an existing entity, yet the database changed zero rows, ORM state can become inconsistent.

### 7.1. Row Count Expectation Checks

In Hibernate versions supporting the `verify` attribute on custom DML annotations, you can configure row-count verification expectations:

~~~java
import org.hibernate.jdbc.Expectation;

@SQLDelete(
    sql = "UPDATE documents SET deleted = true WHERE id = ?",
    verify = Expectation.RowCount.class
)
~~~

This configuration instructs Hibernate to check the operation's result via the corresponding expectation. For SQL updating one entity by single key, **1 affected row** is typically expected. When row count mismatches, Hibernate throws an appropriate stale-state/error exception, preventing the application from assuming the update succeeded.

**API details depend on the Hibernate version.** Older versions used the `check` attribute with `ResultCheckStyle`; newer versions use `verify` and `Expectation` classes. Choose syntax matching your project's Hibernate version.

Do not blindly enforce "must be exactly 1 row" for stored procedures or special statements with different row-count semantics. For those operations, define clear expectations/success conditions before writing custom SQL.

### 7.2. Impact on Optimistic Locking

If an entity has:

~~~java
@Version
private long version;
~~~

Hibernate normally includes the version in `WHERE` during updates/deletes to detect concurrent modifications:

~~~sql
UPDATE documents
SET title = ?, version = ?
WHERE id = ? AND version = ?;
~~~

Or:

~~~sql
DELETE FROM documents
WHERE id = ? AND version = ?;
~~~

When replacing DML, you must preserve those semantics. If a custom DELETE only has:

~~~sql
DELETE FROM documents WHERE id = ?;
~~~

it can **drop the version check**, or even mismatch the placeholder count Hibernate expects.

For soft delete on a versioned entity, a design might need logic like:

~~~sql
UPDATE documents
SET deleted = true,
    version = version + 1
WHERE id = ?
  AND version = ?;
~~~

This is an **illustrative SQL pattern explaining the idea**, not a complete annotation snippet to paste into any mapping. You must verify the exact bind order Hibernate requires for ID and version, how Hibernate manages version on delete, and the row-count verification mechanism.

The version condition and row-count check complement each other: `WHERE version = ?` restricts the update to the expected version; row-count verification detects version mismatches.

## 8. Entity State in the Persistence Context After Custom DML

Hibernate maintains a **persistence context** (first-level cache) holding managed entities and snapshots for dirty checking. Custom SQL can change database data in ways Hibernate does not fully observe.

For example, within a transaction:

~~~java
Document doc = entityManager.find(Document.class, documentId);
String original = doc.getTitle();
~~~

Then a custom SQL statement or database trigger changes `title`. The `doc` object **does not auto-update** just because the DB row changed. Calling:

~~~java
Document again = entityManager.find(Document.class, documentId);
~~~

in the same persistence context typically returns **the same managed instance** and may not issue a new query. `title` may still hold the old value.

### 8.1. When Are `flush`, `refresh`, or `clear` Needed?

| Method | Meaning | Note |
| --- | --- | --- |
| `flush()` | Synchronizes pending persistent changes in the context to the DB | Does not automatically populate managed objects with trigger-computed DB values |
| `refresh(entity)` | Reloads the entity's persistent state from the DB | Requires the entity to still be managed and refreshable |
| `clear()` | Detaches all managed entities from the context | Any unflushed changes may be lost from synchronization |
| `detach(entity)` | Detaches a specific entity | The old instance keeps in-memory values but is no longer managed |

If custom SQL alters a column Hibernate is unaware of, you can call `refresh()` after flushing provided the entity is still managed and readable from the DB. If you just called `remove()`, the entity is in the removed state; **do not try to refresh it like a normal managed entity**. When you need to inspect soft-deleted state, use a new transaction or a dedicated query aligned with active filters.

### 8.2. Generated Columns Must Have a Mapping Contract

A more sustainable approach than scattering `refresh()` calls throughout services is explicitly declaring that a column is generated or updated by the database on appropriate events, using features supported by your Hibernate version such as `@Generated`.

For example, if custom SQL updates `last_modified_at` in the database, Hibernate needs a mechanism to re-read it or know that the field no longer holds a Java-assigned value.

Avoid this scenario:

1. Java changes `status`.
2. Custom SQL simultaneously updates `calculated_total`.
3. Hibernate keeps the stale `calculatedTotal`.
4. The service reads from the entity and returns a response with the old value.
5. On the next transaction, the new data appears, causing confusing behavior.

### 8.3. Second-Level Cache and Query Cache

The first-level cache belongs to one `Session`/`EntityManager`. If the application enables **second-level cache** or query cache, changes outside Hibernate's awareness can also make cross-session caches stale.

Custom SQL executed by Hibernate within the entity lifecycle has some coordination with entity actions. However, **do not assume every column, table, or indirect read affected by hand-written SQL will receive accurate cache invalidation**.

Be especially cautious when custom SQL:

- Updates additional tables beyond the table Hibernate thinks it is writing.
- Calls a stored procedure modifying multiple entities.
- Fires triggers updating summary tables.
- Modifies columns marked non-updatable in Hibernate mappings.

In those scenarios, design proper synchronization, cache eviction/refresh, and transactions, or avoid placing broad side effects inside single-entity DML.

## 9. The JPA Lifecycle Still Matters

When calling `persist()`, `remove()`, or mutating a managed entity, Hibernate may still apply:

- Entity state transitions: transient, managed, removed, detached.
- Dirty checking.
- Callbacks such as `@PrePersist`, `@PostPersist`, `@PreUpdate`, `@PostUpdate`, `@PreRemove`, and `@PostRemove` per JPA conditions.
- Association cascades when configured.
- Optimistic locking.
- Transaction and flush handling.

Replacing SQL with `@SQLDelete` **does not mean** soft delete becomes an entity update operation for callback purposes. At the lifecycle layer, Hibernate is processing a `remove(entity)` request even though the SQL is an UPDATE.

For example:

~~~java
@PreRemove
private void beforeRemove() {
    // Callback for the entity remove operation.
}
~~~

With soft delete via `@SQLDelete`, `@PreRemove` remains the appropriate callback because the ORM event is remove. Do not expect `@PreUpdate` to be invoked merely because the actual SQL contains `UPDATE`.

Conversely, SQL executed by database triggers will **not invoke** Java lifecycle callbacks on other entities the trigger happens to update.

### 9.1. Cascades Must Still Reflect Business Logic

Suppose `Order` has `OrderLine` with `cascade = REMOVE`. Deleting `Order` via Hibernate cascades remove operations to `OrderLine`. If only `Order` has `@SQLDelete` while `OrderLine` still uses a real DELETE, the outcome may be:

- `Order` is marked `deleted = true`.
- Order lines are physically deleted, depending on cascade mapping.

This might be desired, or it might destroy historical data you meant to preserve. Therefore, **soft delete must be designed at the aggregate level**, not by slapping an annotation onto one class and calling it done.

### 9.2. Database Cascades Do Not Replace Java Cascades

An `ON DELETE CASCADE` FK is executed by the database upon a physical parent DELETE. If `@SQLDelete` turns the operation into an UPDATE, **the database never receives a parent DELETE**, so standard `ON DELETE CASCADE` FKs do not fire as before.

If the system previously relied on `ON DELETE CASCADE` to clean up children when deleting a parent, switching to soft delete leaves child rows intact. You must account for child filtering/soft-delete strategies, FK constraints, and related queries.

## 10. Native SQL and Bulk DML Take Different Paths

This is an easily overlooked source of bugs: **entity custom SQL does not replace every write path to the table**.

For example:

~~~java
entityManager.createQuery("""
    UPDATE Document d
    SET d.title = :title
    WHERE d.id = :id
    """)
    .setParameter("title", "New title")
    .setParameter("id", id)
    .executeUpdate();
~~~

This is a JPQL **bulk UPDATE**. It operates on sets of rows in the database and does not invoke dirty checking or entity lifecycle hooks like loading an entity and calling a setter. Thus, do not assume the entity's `@SQLUpdate` applies to bulk updates.

Similarly:

~~~java
entityManager.createQuery("""
    DELETE FROM Document d
    WHERE d.id = :id
    """)
    .setParameter("id", id)
    .executeUpdate();
~~~

This is a bulk DELETE; you cannot rely on `@SQLDelete` to automatically convert it into a soft delete like `entityManager.remove(entity)`. When designing soft delete, **control all deletion paths**, including JPQL/HQL bulk deletes, repository batch deletes, and direct SQL from other tools.

Native SQL:

~~~java
entityManager.createNativeQuery("""
    DELETE FROM documents WHERE id = :id
    """)
    .setParameter("id", id)
    .executeUpdate();
~~~

is a statement you write directly. It does not automatically use the entity's `@SQLDelete` annotation.

### 10.1. Bulk DML Can Make Managed Entities Stale

Suppose a `Document` was loaded into the persistence context, and then a bulk UPDATE modified that row. The loaded object may hold stale snapshots.

One handling pattern depending on the use case:

~~~java
entityManager.flush();

int changed = entityManager.createQuery("""
    UPDATE Document d
    SET d.title = :newTitle
    WHERE d.id = :id
    """)
    .setParameter("newTitle", "Updated")
    .setParameter("id", id)
    .executeUpdate();

entityManager.clear();
~~~

`flush()` ensures pending persistent changes are synchronized before the bulk operation. `clear()` detaches stale entities so subsequent reads reload them. However, this affects every managed entity in the context, so place it at sensible business boundaries.

If the system uses soft delete, bulk deletes should be replaced by **bulk updates setting the deleted flag along with appropriate version/tenant predicates**, or a dedicated API rather than arbitrary `DELETE FROM` calls.

## 11. Transactions and Concurrency: Preserving Semantics

Custom DML runs within Hibernate's active transaction. Still, you are responsible for ensuring the SQL **preserves atomicity and success conditions** for the operation.

### 11.1. SQL Must Run in an Appropriate Transaction

When Hibernate runs custom SQL on flush, it joins the session's transaction normally. In Spring, transactions may be managed via `@Transactional`:

~~~java
@Service
public class DocumentService {

    private final EntityManager em;

    public DocumentService(EntityManager em) {
        this.em = em;
    }

    @Transactional
    public void removeDocument(Long id) {
        Document document = em.find(Document.class, id);

        if (document == null) {
            throw new IllegalArgumentException("Document not found");
        }

        em.remove(document);
    }
}
~~~

The application does not call JDBC `commit()` inside the annotation. What matters is that the transaction manager receives an exception when custom SQL fails expectations so it rolls back properly.

### 11.2. Race Conditions During Soft Delete

Two requests can load the same active document concurrently and both delete it. If the SQL is:

~~~sql
UPDATE documents
SET deleted = true
WHERE id = ?;
~~~

both statements may report one affected row because some databases count setting the same value as an updated row. If business logic must detect "already deleted," consider adding a predicate:

~~~sql
UPDATE documents
SET deleted = true
WHERE id = ?
  AND deleted = false;
~~~

Now the second delete affects 0 rows. When using row-count verification expectations, the application must decide whether 0 rows is a **concurrency failure** or an acceptable **idempotent** operation. No single policy fits every business case.

If the entity is versioned, a version predicate may also be needed to detect concurrent edits. Adding extra conditions/placeholders to the annotation must align precisely with how Hibernate binds parameters.

### 11.3. Multi-Tenancy and Data Protection Predicates

In a multi-tenant application, custom SQL containing only:

~~~sql
UPDATE documents SET deleted = true WHERE id = ?;
~~~

may be insufficient if IDs are only unique per tenant or write access must be scoped by `tenant_id`. Tenant predicates, database row-level security, discriminator multi-tenancy, or Hibernate mappings must enforce proper access boundaries.

Check the **exact behavior of custom SQL with your multi-tenancy model**. Do not assume a SELECT filter is automatically injected into static DML statements. Safe designs may need explicit tenant predicates in queries or database-level safeguards independent of Hibernate-generated SQL.

### 11.4. Triggers and Side Effects

If a stored procedure or trigger alters other tables, the transaction may cover those changes, yet Hibernate might not know:

- Which entities need refreshing.
- Which query caches need invalidation.
- Which versions or timestamps changed.
- Which business callbacks were skipped.

Therefore, side effects of custom SQL must be documented and paired with a synchronization strategy. If logic is broad, placing it in an application service or dedicated repository command is often more transparent.

## 12. How Custom SQL Affects the Schema

With Hibernate-generated SQL, mapping metadata serves as the primary guide for columns and JDBC types. With custom DML, the SQL string embeds directly:

- Table and column names.
- Database SQL functions.
- Columns to bind.
- `WHERE` predicates.
- `RETURNING` clauses, stored procedures, or casts if present.

If a migration renames `deleted` to `is_deleted` while the annotation still mentions `deleted`, the code compiles cleanly and **breaks at runtime when DML executes**.

### 12.1. Reduced Portability

PostgreSQL example:

~~~sql
UPDATE documents
SET deleted_at = now()
WHERE id = ?;
~~~

`now()` and other temporal functions are not uniform across all databases. Likewise, `RETURNING`, `ON CONFLICT`, CTEs in DML, or named functions can be dialect-dependent.

If an application supports multiple DB vendors, custom SQL represents an ongoing maintenance cost that must be accepted intentionally. Default DML generated by Hibernate/dialects has the advantage of reducing database-specific SQL dependencies.

### 12.2. Multiple Tables and Secondary Tables

An entity using `@SecondaryTable` or `JOINED` inheritance may write to multiple tables. Custom DML must target the **right table** and respect how Hibernate orders inserts/updates/deletes across tables.

Hibernate versions support a `table` attribute on custom DML annotations to target a specific table. Do not write a `@SQLUpdate` for the primary table and assume it replaces SQL writes to secondary or subtype tables.

Check the mapping and exact API of your project's Hibernate version when overriding individual tables, ensuring foreign keys and operation ordering remain valid.

### 12.3. Association and Collection Tables

Adding/removing elements in a join table or collection table may not go through the owning entity's `@SQLInsert`/`@SQLDelete` as you might expect. Hibernate provides separate mechanisms to customize SQL for collections/join tables in corresponding versions.

For instance, adding an element to `@ManyToMany` inserts a row into the **join table**, not the target entity. When custom SQL is needed there, use the corresponding collection-level mapping annotation rather than mistakenly applying entity-level DML.

## 13. Alternatives That May Fit the Same Requirement Better

Not every deviation from default SQL requires replacing the entire DML statement.

| Requirement | Approach to Consider | Reason |
| --- | --- | --- |
| Simple soft delete | Hibernate `@SoftDelete` if supported, or `@SQLDelete` + filter condition | Write and read behaviors must stay aligned |
| Automatic timestamp updates | Database default/trigger + generated mapping, or callback | No need to replace the entire UPDATE statement |
| Transforming a value before saving | `AttributeConverter` or custom type | Focuses on value mapping |
| Writing only changed columns | Update semantics mapping, `@DynamicUpdate` when appropriate | Keeps Hibernate managing DML |
| Bulk updates | JPQL/HQL bulk DML or native SQL command | Unit of work is a set of rows, not entity lifecycle |
| Calling business stored procedures | Explicit repository/service command or procedure mapping | May need inputs/outputs and broad side effects |
| Adding an audit trail | Domain events, audit tables, triggers, or auditing solution | Audit has a different lifecycle from the main entity |
| Tenant-scoped write control | Transaction/security/row-level security or explicit query predicates | Data protection is a business and security constraint |
| Avoiding UPDATE when unchanged | Hibernate's default dirty checking | No custom SQL required |
| Optimistic locking synchronization | `@Version` and default DML | Hibernate already knows version rules |

Especially for soft delete, choosing a solution that consistently handles **queries, associations, cascades, and bulk operations** matters more than simply turning a DELETE into an UPDATE.

## 14. Example of Business-Level Soft Delete Design

Suppose a document system requires:

1. Regular users only see active documents.
2. Deleting a document preserves history.
3. Admins can view deleted documents to restore them.
4. Code never physically deletes data outside a purge workflow.

Putting `@SQLDelete` and `@SQLRestriction` on the same entity conveniently hides inactive rows, yet **admins also struggle to read deleted rows through the restricted mapping**. One design separates the two access paths:

- The standard entity uses appropriate soft-delete/filter mappings for active business workflows.
- A separate admin repository/read model or DTO query, with explicit authorization checks, reads deleted records.
- Restore commands are explicitly implemented and ensure persistence context state is refreshed.
- Physical purging is an isolated, controlled operation rather than an arbitrary bulk delete on the table.

Illustrative restore via native SQL:

~~~java
@Transactional
public boolean restoreDocument(Long id) {
    int changed = entityManager.createNativeQuery("""
        UPDATE documents
        SET deleted = false
        WHERE id = :id
          AND deleted = true
        """)
        .setParameter("id", id)
        .executeUpdate();

    return changed == 1;
}
~~~

This snippet must sit inside an **admin-authorized service/repository** with an appropriate concurrency policy. If the same transaction previously loaded the document, handle cache/persistence context state to avoid stale data; if mapping restrictions block loading deleted rows, use a dedicated read path.

If your project uses Hibernate `@SoftDelete` and it supports soft delete/restore per requirements, evaluate its actual features and limits before maintaining a custom setup.

### 14.1. Unique Constraints and Restoration

Suppose document codes must be unique among active documents. When document A is soft-deleted, a user creates document B with the same code. Later, an admin wants to restore A.

If the database uses a partial unique index applying only where `deleted = false`, restoring A will **violate the unique constraint** because B is active. This is a business decision: reject restoration, require renaming the code, or run a conflict-resolution workflow.

`@SQLDelete` does not handle these rules; it only replaces the SQL of the delete action.

## 15. What Does "Correct State" Actually Mean?

In this lesson, "preserving correct state" means more than getting the database to accept an UPDATE. Multiple state layers must remain consistent simultaneously:

~~~mermaid
flowchart LR
    A["Domain state<br/>business rules"] --> B["Managed entity<br/>persistence context"]
    B --> C["Custom DML<br/>INSERT / UPDATE / DELETE"]
    C --> D[("Database state")]
    D --> E["Re-reads / cache / queries"]
    E --> A
~~~

| State Layer | What Must Be Right | Example Failure |
| --- | --- | --- |
| Domain | Invariants and lifecycle make sense | A confirmed order still gets lines modified via shortcut SQL |
| Managed entity | Java fields reflect needed data | Trigger updates timestamp, yet entity holds old timestamp |
| JDBC bind | Each `?` receives the right column, type, and position | `id` and `version` bound in swapped order |
| Database | Data, constraints, and affected rows are accurate | Overly broad `WHERE` updates multiple tenants |
| Concurrency | Versions and conflicts are detected | Custom UPDATE omits version check |
| ORM lifecycle | Cascades, callbacks, and state transitions align | Soft-deleting parent unexpectedly hard-deletes children |
| Query and cache | Subsequent reads see sensible data | Deleted rows still appear in native queries |
| Operations | Migrations and logging stay consistent | Column renamed in DB, annotation SQL still outdated |

Ensure these layers share **one clear contract**. The more powerful custom SQL becomes, the more deliberately you must manage what Hibernate can no longer infer automatically.

## 16. Error-Prone Scenarios

### 16.1. SQL UPDATE Missing a Column

An entity has `name` and `price`, while custom SQL updates only `name`. When a user changes `price`, dirty checking schedules an UPDATE and the SQL runs, yet the database never receives the new `price`. Until the transaction ends, the response may show the new price from RAM, while the next request reads the old price.

### 16.2. SQL DELETE Missing Version

An entity has `@Version`, while custom delete filters only by ID. It may bypass concurrency checks or mismatch Hibernate's expected parameter count. Preserve version logic and verify row counts.

### 16.3. Soft Delete Without Query Filtering

`@SQLDelete` turns DELETE into `UPDATE deleted = true`, yet `findAll()` still reads deleted rows without filtering. Soft delete spans **both writes and reads**, not just one annotation.

### 16.4. Inconsistent Soft Delete with Cascades

Soft-deleting a parent entity while cascading physical deletion to child entities. Historical data loses child relations needed for restoration. Design lifecycle policies for the whole aggregate before configuring cascades.

### 16.5. Calling Native SQL Outside ORM Infrastructure

A stored procedure updates rows, yet already-loaded managed entities do not change. In the same transaction, `em.find()` returns the old object. Refresh/clear or avoid holding stale objects.

### 16.6. Using Bulk Delete Through a Repository

A repository method executes a bulk HQL/SQL DELETE and bypasses the entity's custom `@SQLDelete`. The system silently hard-deletes data instead of soft-deleting. Standardize write APIs and inspect actual queries.

### 16.7. Writing Audit in SQL Without Entity Changes

A custom `@SQLUpdate` adds `updated_at = CURRENT_TIMESTAMP`, yet Hibernate skips emitting UPDATE if the entity is not dirty. Do not attach mandatory per-request auditing to an UPDATE that only fires when data changes.

### 16.8. Misinterpreting Affected Row Counts

SQL includes `WHERE deleted = false`; a second delete affects 0 rows. If the application treats "re-deleting" as idempotent success while Hibernate's expectation demands 1 row, an exception occurs. Define clear business success semantics.

## 17. Controlled Process for Implementing Custom DML

When `@SQLInsert`, `@SQLUpdate`, or `@SQLDelete` is truly necessary, proceed in order:

1. **Identify the requirement unmet by default mapping.** Document what extra work the database must do and why.
2. **Determine entity lifecycle.** Is this an entity persist/update/remove or a separate bulk/command operation?
3. **Inspect schema and constraints.** Table/column names, PKs, versions, FKs, tenants, unique constraints, and generated columns.
4. **Verify SQL for your exact Hibernate version.** Count placeholders, bind order, return values, and generated-key retrieval.
5. **Choose success verification.** Row count, returned values, version conflicts, or corresponding expectations.
6. **Choose a state synchronization strategy.** Generated mapping, flush/refresh, clear, cache invalidation, or avoiding stale-object usage in services.
7. **Verify cascades and callbacks.** Behavior for parent/child entities and non-ORM write paths.
8. **Control read paths.** For soft deletes, cover entity queries, native SQL, reports, and admin restoration.
9. **Test concurrency and transactions.** Concurrent deletes/updates, 0 affected rows, locks, and rollbacks.
10. **Manage migrations/rollouts.** Static SQL inside annotations must stay in sync with database schema changes.

A good rule of thumb is to **keep custom SQL as narrow as possible**. When a use case represents a distinct business action, consider a dedicated command/repository method instead of silently replacing SQL for all entity operations.

## 18. Practice Exercises

### Exercise 1 — Diagnosing Soft Delete Missing Filter Conditions

An entity declares:

~~~java
@SQLDelete(sql = "UPDATE notes SET deleted = true WHERE id = ?")
@Entity
class Note {
    @Id Long id;
    boolean deleted;
    String body;
}
~~~

After calling `remove(note)`, users still see the note via another query. Explain why and propose a filtering mechanism appropriate for your Hibernate version. How should admin viewing of deleted notes be designed?

### Exercise 2 — Optimistic Locking

An entity has `@Id Long id` and `@Version long version`. A developer writes:

~~~sql
UPDATE items SET name = ? WHERE id = ?;
~~~

Identify the problems regarding parameters, version conditions, and row counts. Why is observing that the SQL ran without error insufficient to conclude the entity updated properly?

### Exercise 3 — Database Triggers and In-Memory State

A trigger automatically updates `updated_at` when a row is updated. After changing `name` and flushing, the entity still holds the old `updatedAt`. Explain why and name two ways to synchronize that value.

### Exercise 4 — Cascades and Soft Delete

`Order` uses `@SQLDelete` to turn DELETE into `UPDATE deleted = true`. `OrderLine` has cascade REMOVE configured without soft delete. When deleting an Order via Hibernate, how could historical data be affected? Propose a consistent lifecycle rule for the whole aggregate.

### Exercise 5 — Bulk Operations

A repository executes:

~~~java
entityManager.createQuery("""
    DELETE FROM Note n WHERE n.id = :id
    """)
    .setParameter("id", id)
    .executeUpdate();
~~~

Can you assume this runs `Note`'s `@SQLDelete`? When the application requires soft delete, how should the workflow be fixed?

### Exercise 6 — Multi-Tenant Checks

A `documents` table has `id` and `tenant_id`. A custom UPDATE has only `WHERE id = ?`. Describe what can go wrong and what protection layers are needed before production use.

### Answer Guidance

- **Exercise 1:** `@SQLDelete` only changes the write operation; pair with an appropriate filter/`@SQLRestriction` or `@SoftDelete`, and build a separate admin read path.
- **Exercise 2:** Custom DML must match Hibernate's ID/version bind expectations, preserve the version check, and verify affected row counts.
- **Exercise 3:** Database triggers do not automatically update managed objects; use an appropriate generated mapping or flush then refresh while the entity is still managed.
- **Exercise 4:** The soft-deleted parent may retain its physical row while children are physically deleted; define clear history and cascade policies for both.
- **Exercise 5:** Bulk delete does not go through standard entity removal; use an explicit soft-delete API or a supporting Hibernate feature.
- **Exercise 6:** Tenant isolation must be enforced via mappings, transactions, queries, row-level security, and proper constraints rather than assuming SELECT filters inject themselves into static DML.

---

**Takeaway:** `@SQLInsert`, `@SQLUpdate`, and `@SQLDelete` allow replacing write SQL within Hibernate's entity lifecycle. They **do not replace the responsibility to ensure correctness** across IDs, versions, row counts, cascades, callbacks, persistence contexts, caches, constraints, and subsequent queries. Use them for clear requirements, verify the bind contract for your Hibernate version, and choose a state-synchronization strategy matching business behavior.
