# Managing Schema Changes and Preventing Direct Data Access Outside Boundaries

In the **Data Access Layer** chapter, this lesson focuses on two responsibilities tied closely to data durability: managing database schema changes in a controlled way and protecting the application's data access boundaries. Within the module **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED**, the goal is to organize software with layered architecture, where each layer has clear responsibilities and the data access layer hides concrete storage mechanisms from the rest of the system.

Database schemas evolve continuously as a product grows: adding attributes, changing constraint rules, splitting tables, creating indexes, or migrating legacy data. If changes are applied manually without history or coordination with application versions, development, testing, and production environments can gradually drift apart. At the same time, if controllers, business logic, or other modules open connections and query arbitrary tables directly, storage structure leaks across the entire system. A small schema change can then force many unrelated components to be modified.

After this lesson, you will be able to:

- Manage schemas using versioned migrations stored alongside source code and applied in a controlled manner.
- Plan compatible changes between currently running application versions and new schemas.
- Distinguish schema migrations, data migrations, and business model changes.
- Place queries, mappings, and persistence operations behind data access layer contracts.
- Use database permissions, module structure, and architecture tests to prevent direct access outside boundaries.
- Test migrations, prepare deployments, and handle schema change incidents.

## 1. Why Should Schemas Be Managed Like Part of Source Code?

A schema describes the structure and rules enforced by the database, such as:

- Tables, columns, data types, default values, and `NULL` allowability.
- Primary keys, foreign keys, unique constraints, and check constraints.
- Indexes, views, sequences, triggers, and other auxiliary objects.
- Relationships between data, integrity rules, and certain storage policies.

When an application changes from `customer.name` to storing `first_name` and `last_name` separately, the change is not limited to an SQL statement. It affects existing data, Java code, reporting queries, internal APIs, background jobs, and possibly other applications reading the same database. You need to know which changes have been applied in each environment, their execution order, and which application versions are compatible with that schema.

Managing migrations in the repository ensures every change has history, goes through review, and can be replayed consistently on fresh environments. This turns the schema into a controlled part of software development rather than an asset edited manually on individual databases.

Migrations do not replace backups, monitoring, or release procedures. They provide a way to describe and apply changes; deployment still has to account for live data, system load, table locks, runtime duration, and compatibility.

## 2. Responsibilities of the Data Access Layer

The data access layer is responsible for translating application read/write requests into operations on a concrete storage mechanism. Depending on the system, it may contain:

- Repositories or DAOs executing queries and data updates.
- Adapters implementing ports used by the application layer.
- Mappings between application/business models and persistence entities or records.
- SQL statements, ORM configurations, connections, pagination, and query optimizations.
- Specialized read components, such as query adapters or read models.
- Schema and data migration tools, along with their application processes.

Not every project has to have a single package named `data-access`. A small application can keep repositories inside a business module; a larger system can separate adapters by database or bounded context. What matters is establishing who owns persistence operations and controlling which components may depend on those details.

The presentation layer should not write SQL to read an orders table. The business layer should not know column names or Hibernate configuration. Another module should not directly access this module's internal tables just because the database allows it. Those components should use contracts published by the data owner, such as a use case, repository port, API, or read model designed for sharing.

## 3. Versioned Migrations

A migration is a named, ordered change describing how to transition a schema or data from a prior state to a next state. Tools such as Flyway and Liquibase track migration history, detect already-applied changes, and execute migrations according to configured rules.

With Flyway, SQL-based migrations are typically version-named, for example:

~~~text
src/main/resources/db/migration/
  V001__create_customer_table.sql
  V002__add_customer_status.sql
  V003__create_customer_email_index.sql
~~~

A versioned migration might contain SQL like this:

~~~sql
-- V002__add_customer_status.sql
ALTER TABLE customer
    ADD COLUMN status VARCHAR(20);

UPDATE customer
SET status = 'ACTIVE'
WHERE status IS NULL;

ALTER TABLE customer
    ALTER COLUMN status SET NOT NULL;
~~~

This example illustrates a small change on PostgreSQL; exact syntax and locking impact depend on the database engine. On large tables, adding a column, updating every row, and setting `NOT NULL` in a single migration can cause heavy locking or load. In those cases, break it into safer multi-step deployments instead of applying this example verbatim at every scale.

Key principles:

1. Migrations must be stored in version control and reviewed like source code.
2. Each migration has a stable sequence order and describes a meaningful change.
3. Migrations already applied in shared environments should be treated as immutable. If a fix is needed, create a new migration to move the schema forward to the right state.
4. Do not edit migration history just to make a single environment run; find the root cause of divergence and add a controlled change.
5. Verify the migration tool reports success and schema history records the expected version.

Flyway normally stores history in the `flyway_schema_history` table. Liquibase uses its own changeset tracking mechanism. Avoid having multiple uncoordinated tools or pipelines manage the same schema simultaneously, as they will not understand each other's state.

### Configuring Migration Execution

In a Spring Boot application, Flyway can automatically apply migrations on startup if the dependency and configuration are enabled. Some systems run migrations as a separate step in the release pipeline to control privileges, ordering, and execution timing. Minimal reference configuration:

~~~properties
spring.flyway.enabled=true
spring.flyway.locations=classpath:db/migration
~~~

This is a reference configuration. Running migrations inside every application instance may be unsuitable when multiple instances start concurrently, separate privileged database accounts are needed, or migrations take a long time. In production, many teams separate a migration account with DDL privileges from a runtime account granted only the permissions needed to read/write data.

## 4. Phased Schema and Data Changes

Schema changes can break currently running application versions. For instance, an older version reads the `name` column while the new version wants `display_name`. Dropping `name` before all old instances stop running will break in-flight requests or un-updated instances.

A useful technique is **expand–migrate–contract**:

1. **Expand:** add the new structure in a way still compatible with the current application, such as adding a nullable `display_name` column.
2. **Migrate:** update old data into the new structure; roll out an application version capable of reading/writing during the transition. If needed, temporarily dual-write both columns or read the new column with fallback to the old one.
3. **Contract:** once confirmed that no old version or consumer uses the old column, stop writing the old column and only then drop the old column and compatibility code.

Replacing `customer.name` with `customer.display_name` can be rolled out as follows:

| Phase | Schema | Application |
|---|---|---|
| Initial | Only `name` exists | Old version reads/writes `name`. |
| Expand | Add `display_name`, keep `name` | Old version still runs; new version can dual-write both. |
| Migrate | Both columns exist, data is backfilled | New version prefers `display_name`, falls back if needed. |
| Contract | After all consumers have migrated, drop `name` | New code uses only `display_name`. |

Not every change needs all three phases. Adding an index or adding a brand-new unused table can be simpler. However, when renaming, changing types, dropping columns, replacing keys, or transforming data used by multiple application versions, account for overlapping version lifetimes.

### Backfilling Large Datasets

A full-table `UPDATE` may work on small tables, but on large tables it can trigger long transactions, prolonged locks, heavy transaction logs, and degradation for live queries. Data can be migrated in size-bounded batches, by ascending keys, or by time ranges. A backfill process should:

- Resume from a checkpoint after interruption.
- Handle new records created while backfilling is underway.
- Detect and repair records not yet migrated successfully.
- Report counts, error rates, and execution duration.
- Permit the contract phase only after data and consumers have been verified.

If backfilling is executed by an application job rather than a DDL migration, document clearly which steps run before/after and how completion is verified. Never let dropping old data depend on an unverified assumption.

## 5. Designing Safe Migrations

Migrations can alter structures, move data, or add constraints. Each type carries different risks.

### Adding Columns and Constraints

When adding a required field to a table with existing rows, determine values for legacy records. A safe rollout usually adds the column as nullable, populates values, verifies no missing values remain, and then adds `NOT NULL`. On engines supporting adding constraints without immediately validating all existing rows, that feature can reduce lock duration; follow the documentation for your database engine.

Do not add a dummy default value just to make a migration pass if that value is wrong in business terms. Wrong default data can create SQL-valid rows that carry invalid business meaning in the application.

### Changing Types or Narrowing Data

Before changing `VARCHAR(200)` to `VARCHAR(50)`, measure existing data lengths and decide how to handle values exceeding the limit. Before converting decimals to integers or changing units of measurement, define conversion rules and acceptable precision loss. Never rely on implicit database casting without verifying data meaning.

### Indexes and Unique Constraints

Indexes speed up reads but carry write and storage costs. Before adding an index, identify which queries need it, column order, selectivity, and impact on real workloads. Some databases support concurrent index creation to avoid blocking writes, though that operation often cannot run inside a normal transaction; check your migration tool and database engine requirements.

A unique constraint will fail if existing data already contains duplicates. Before adding the constraint, locate and resolve conflicting rows. Do not delete duplicate records automatically without a defined rule for selecting the authoritative record.

### Foreign Keys and Deleting Data

Foreign keys help enforce valid references. When adding a foreign key to a large table, assess locking impact and strategies for validating legacy data. Behaviors like `ON DELETE CASCADE`, `SET NULL`, or `RESTRICT` carry distinct business meanings; never pick cascade merely because it makes deletion convenient.

Dropping columns or tables is usually far higher risk than adding them. Verify no application, report, job, view, trigger, or consumer still depends on them before removal. When multiple application versions run concurrently, wait out the transition window before contracting.

## 6. Preventing Direct Data Access Outside Boundaries

Suppose a controller executes a query like this:

~~~java
import java.util.Map;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CustomerController {
    private final JdbcTemplate jdbc;

    CustomerController(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @GetMapping("/customers/{id}")
    Map<String, Object> get(@PathVariable UUID id) {
        return jdbc.queryForMap(
                "select id, email from customer where id = ?", id);
    }
}
~~~

This code exposes table names, column names, and JDBC technology to the presentation layer. If the schema changes or storage moves to JPA or another service, the controller has to change. Similar queries tend to multiply across many places, spreading read/write logic, weakening access control, and coupling tests to the database.

The operation can sit behind an application contract and a data adapter:

~~~java
import java.util.Optional;
import java.util.UUID;
import org.springframework.stereotype.Service;

public interface FindCustomer {
    CustomerView execute(UUID customerId);
}

public record CustomerView(UUID id, String email) {}

public interface CustomerReader {
    Optional<CustomerRecord> findById(UUID customerId);
}

@Service
class FindCustomerService implements FindCustomer {
    private final CustomerReader customers;

    FindCustomerService(CustomerReader customers) {
        this.customers = customers;
    }

    @Override
    public CustomerView execute(UUID customerId) {
        var customer = customers.findById(customerId)
                .orElseThrow(CustomerNotFoundException::new);
        return new CustomerView(customer.id(), customer.email());
    }
}
~~~

A JPA or JDBC adapter implements `CustomerReader` and converts stored data into types used by the application layer. The controller simply calls `FindCustomer` and converts `CustomerView` into an HTTP response. Exact class layout may vary, but consumers do not need to know SQL statements or ORM entities.

Not every query must pass through a brand-new interface. If a module is small and an existing repository is already a sensible public boundary, the application layer can use that repository directly. The goal is to stop layers that do not own data from reaching arbitrarily into storage details, not to invent extra indirection for every single statement.

## 7. Controlling Data Ownership and Access Privileges

Source-code boundaries should be reinforced by ownership rules and runtime permissions:

### Schema Ownership

Each module or service should have clear responsibility for the tables it owns. Other modules should not arbitrarily alter the owner's schema. When data is needed, use published APIs, events, read models, or an intentional integration contract.

Some systems share a single database across multiple modules for operational simplicity. That does not mean every module can modify every table. You can partition by schema, database account, or ownership conventions. If multiple modules write to the same table, designate a single owner responsible for its schema, integrity rules, and compatible changes.

### Least-Privilege Database Permissions

The application's runtime account usually only needs read/write permissions on the required tables or schemas. Permissions to create tables, drop tables, alter structures, and manage roles should belong to a dedicated migration account or deployment process. Restricting permissions prevents an application bug from accidentally executing DDL or accessing out-of-scope tables.

Separate database accounts per module or service can help contain blast radius. However, weigh the administrative overhead of managing connections, secrets, and operations. Database permissions are an extra defense layer; they complement rather than replace proper contracts and dependency control in code.

### Package/Module Structure

Access can be restricted using package-private visibility, Java modules, dependency rules, or module conventions. For example, keep JPA entities and repository implementations inside adapter packages and expose only application contracts or services. Architecture tests can detect controllers depending directly on `persistence` or `infra` packages.

Do not rely solely on package names to claim boundaries are enforced. If every class is `public`, any module can import repositories, and every account holds DDL privileges, the boundary exists only on paper. Combine source-code structure, architecture tests, code review, and proper database privileges.

## 8. Sharing Data Between Modules and Systems

A common requirement is Module A needing to read data owned by Module B. Querying B's tables directly looks fast, but couples A to B's schema and release cycle. When B renames a column or splits a table, A can break even when the business contract has not changed.

Common options:

| Sharing approach | When appropriate | Considerations |
|---|---|---|
| Calling the owner's API/application contract | Need behavior or up-to-date data governed by the owning module's rules | Call overhead, latency, and availability coupling. |
| Events and dedicated read models | Consumer needs broad read data or asynchronous updates | Must handle eventual consistency, ordering, and duplicate messages. |
| Published views or reporting queries | Reporting reads where both sides agree on a data contract | Owner must maintain the view and compatibility rules. |
| Direct access to internal tables | Only when explicitly designed and governed | Strong schema coupling; requires clear ownership, permissions, and change policies. |

No single option fits every scenario. What matters is preventing ad-hoc direct access from springing up informally. Define who owns the data, who is responsible for schema changes, what consistency level is required, and how consumers are notified when contracts change.

## 9. Migration Deployment Process

A migration release process can include these steps:

1. Author the new migration alongside code changes and document its impact on schemas, data, locks, and expected runtime.
2. Review SQL and test the migration against a temporary database or integration environment with a matching engine version.
3. Test upgrading from the currently deployed schema version, not only creating a fresh database from scratch.
4. Check representative data, critical queries, and compatibility with both old and new application versions.
5. Prepare backups or recovery plans matched to risk level; define progress monitoring and abort conditions.
6. Run migrations in the planned release order with appropriate privileges and coordination locks to prevent concurrent pipelines from editing the schema.
7. Verify migration history, data integrity, application errors, latency, and database load post-deployment.
8. Execute the contract phase only after confirming no consumer still requires the old schema.

A migration may not roll back safely after transforming data or dropping information. For many changes, a safer recovery path is a forward-fix migration, restoring from backup, or reverting the application to a version compatible with the current schema. Decide the recovery plan ahead of time; never assume every migration can be reversed with a simple `down` script.

### Avoiding Competing Migration Runs

If every application instance runs migrations on startup, the tool needs locking or coordination to keep two processes from executing simultaneously. Even when the tool supports locking, the pipeline must ensure only one release flow is responsible for altering the schema at a time. Long-running migrations should run as a monitored deployment step rather than having multiple instances wait on startup.

## 10. Testing Migrations and Data Boundaries

Testing should cover both that the schema transitions properly and that the application only accesses data through defined boundaries:

| Test type | Focus | Example |
|---|---|---|
| Migration test | Old schema upgrades cleanly | Initialize database at the previous version, apply migration, and verify new tables/columns/constraints. |
| Fresh install test | Schema can be built from scratch | Run all migrations on an empty database. |
| Data migration test | Legacy data transforms accurately | Seed records across diverse edge cases, run backfill, and verify results against rules. |
| Repository integration test | Adapter reads/writes properly on a real database | Persist and query through JPA/JDBC using the same or compatible engine. |
| Architecture test | No out-of-boundary dependencies | Controllers do not import repository/JPA packages; consumer modules do not depend on internal entities. |
| Compatibility test | Transitional application versions still operate | Test the old application against the post-expand schema and the new application during rollout. |

H2 or mocked databases can help for fast feedback, but do not guarantee full compatibility with PostgreSQL, MySQL, or production engines. For migrations relying on engine-specific syntax, types, indexes, or locking, test on the real database engine or a closely compatible environment.

Do not check merely that a migration finishes without error. Verify post-migration data, constraints, indexes, execution time, and key query behavior. For large tables, test with representative data volumes to estimate timing and load; an empty database will not reveal locking or backfill bottlenecks.

## 11. Signs Data Boundaries Are Being Violated

- Controllers or business services inject `JdbcTemplate`, `EntityManager`, or `DataSource` directly to query internal tables.
- Multiple modules share JPA entities or depend on each other's table and column names.
- A single schema change forces edits across multiple controllers or services that do not own the data.
- Migrations are run manually in production without matching history in the repository.
- Runtime accounts hold permissions to create/drop tables even though the application does not need them.
- A migration drops or renames a column in a single release while multiple application versions may still run concurrently.
- Tests only build empty databases without testing upgrades from prior schema versions or validating data after backfills.

When you spot these signs, identify the data owner and where persistence operations belong, then publish appropriate contracts. When schema changes are needed, plan migrations around consumer lifetimes instead of simply editing SQL and deploying in one shot.

## 12. Self-Review Before Changing a Schema

Before merging or releasing a migration, answer:

1. Which objects does the migration change, and which module/service owns them?
2. Does existing data satisfy the new constraints or data types? If not, what are the conversion rules?
3. Can old and new application versions run concurrently during deployment?
4. Can the change be split into expand, migrate, and contract phases?
5. Could the migration cause locks, long transactions, storage growth, or query regressions?
6. Can backfill/migration resume or recover if interrupted partway through?
7. Do the migration account and runtime account have appropriate least-privilege permissions?
8. Are other layers or modules accessing internal schemas directly?
9. Have upgrades from the previous version, fresh installs, and representative data been tested?
10. Are metrics and post-deployment verification criteria defined?

## Conclusion

Managing schemas through versioned migrations gives database changes history, peer review, and consistency across environments. Changes that risk breaking compatibility should roll out in phases, migrate data carefully, and remove old structures only after consumers have moved on. Meanwhile, the data access layer retains ownership of queries, mappings, and storage mechanisms; other layers rely on published contracts instead of reaching arbitrarily into internal tables. Combining migrations, database permissions, module structure, and architecture tests allows schemas to evolve without eroding the application's boundaries.
