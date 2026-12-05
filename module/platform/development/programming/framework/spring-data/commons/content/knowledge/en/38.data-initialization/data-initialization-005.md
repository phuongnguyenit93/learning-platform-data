# Limitations of using populators for migrations or production data

Spring Data's repository populator is convenient when you need to load a small sample dataset into repositories. For migrations or production data, requirements also include change history, safe re-runs, concurrency control, error handling, and protecting existing data. A basic populator does not provide all of those mechanisms out of the box.

This lesson belongs to the **Data Initialization** chapter of the **SPRING_DATA_COMMONS** module. The focus is recognizing the scope of loading data via Repository/CRUD, distinguishing fixtures from migrations, and choosing an approach aligned with each store's transaction, mapping, and metadata capabilities.

## 1. What does a populator do?

Basic flow:

```text
JSON or XML resource
    -> ResourceReader converts into Java objects
    -> Identify repository managing the object type
    -> Invoke save operation via RepositoryInvoker
```

Example JSON fixture:

```json
[
  {
    "_class": "com.example.catalog.Category",
    "id": "demo-books",
    "code": "DEMO_BOOKS",
    "name": "Sample Books"
  }
]
```

This assumes the Category domain, ID mapping, and repository are properly configured. `_class` lets the reader resolve the object type; the fixture does not define schemas, indexes, or update policies.

Spring Data describes populators at the repository layer, using JSON or XML instead of tying input data to SQL. See **Repository Populators** in [Spring Data Extensions](https://docs.spring.io/spring-data/commons/reference/repositories/core-extensions.html).

An important characteristic is that data flows through repository operations. This leverages the corresponding mappings, but also pulls in the store's save semantics and lifecycle.

## 2. Distinguishing fixtures, bootstraps, migrations, and imports

| Task | Goal | Key characteristics to consider |
| --- | --- | --- |
| Demo/test fixtures | Have sample data to exercise | Small, reproducible, controlled environment |
| Reference data bootstrap | Establish a few initial system values | Stable keys, already-exists policy, field ownership |
| Migration | Move data/schema from a known state to a new state | Versioning, pre/postconditions, execution history |
| Import or backfill | Load or transform large operational datasets | Batching, checkpoints, retries, error reporting, resumability |

A JSON file does not declare on its own which category it belongs to. The same resource can serve as a fixture or as input to a controlled job, yet the operational requirements of the two cases differ.

Example:

```text
Add 5 dummy categories into a demo database
    -> Suitable for a fixture populator

Transition status across 5 million existing orders
    -> Requires a dedicated migration/backfill process
```

Even a resource name like `initial-data.json` does not turn its contents into "run-once" data.

## 3. Migration mechanisms a basic populator does not supply

A populator does not provide a complete contract for:

- Recording applied change-version history in the database.
- Detecting edited historical resources via stored checksums.
- Locking execution across multiple application instances.
- Deciding how to handle existing records by business key.
- Creating checkpoints to resume an interrupted large import.
- Guaranteeing all resources or multiple stores commit/roll back together.
- Managing schema compatibility between old and new application versions.
- Providing a recovery plan for overwritten fields.

These are limits of the basic mechanism, not a claim that supporting infrastructure cannot be built around it. If the application adds those pieces itself, responsibility for guarantees rests with the application-designed process.

Migration tools exist for dedicated purposes. For example, Flyway stores history, checksums, and change state in a [schema history table](https://documentation.red-gate.com/flyway/flyway-concepts/migrations/flyway-schema-history-table). Liquibase coordinates concurrent execution locks via [DATABASECHANGELOGLOCK](https://docs.liquibase.com/community/user-guide-5-0/what-is-the-database-changelog-lock-table). Do not infer such features from a populator bean being created successfully.

## 4. save does not mean an arbitrarily re-runnable migration

### 4.1. Auto-generated IDs can duplicate sample data

Suppose a fixture omits IDs and the domain uses ID generation:

```text
Startup 1 -> creates Category with a new ID
Startup 2 -> may create another Category with a different ID
```

Without a business key and matching constraints, the same item in a fixture can become multiple records.

The populator does not automatically recognize two objects with the same display name as the same business entity.

### 4.2. Fixed IDs do not guarantee no overwrites

Suppose a fixture has a stable ID:

```text
id   = demo-books
name = Sample Books
```

After the first run, an operator changes name to "Books & Documents". A subsequent load may revert the old value or fail, depending on how the store detects entity state and executes save.

Do not describe save as an instruction that always "inserts if missing, skips if present." It can result in insert, update, merge, or constraint/state errors. IDs, versions, and mappings govern actual behavior.

### 4.3. Checking existence then saving does not solve concurrency

A common idea:

```java
if (!repository.existsByCode(code)) {
    repository.save(category);
}
```

This only illustrates a read-then-write operation, not an atomic guarantee.

Two instances can both read "not found" and then both save. You need unique constraints and store-appropriate write/lock/transaction mechanisms, along with a conflict-handling policy.

Nor should you use `repository.count() == 0` to conclude a specific dataset was properly loaded. The store might already hold unrelated data or a previous run might have finished only partially.

### 4.4. Idempotency must be defined by desired outcome

"Re-running does not create extra rows" is only one aspect. A run can also alter:

```text
lastModifiedAt
version
Emitted events
Outbound notifications
User-edited fields
```

Explicitly specify whether existing data should be skipped, system-owned fields updated, conflicts reported, or a versioned transition applied. The populator does not pick that policy for you.

## 5. Transactions and mid-run failures

### 5.1. Do not assume one resource equals one transaction

In the basic implementation, the populator reads objects from a resource and calls save for each item. There is no transaction guarantee spanning the entire set merely because items sit in the same file.

Suppose the 7th save fails:

```text
save 1 -> succeeds
save 2 -> succeeds
...
save 6 -> succeeds
save 7 -> constraint violation
```

If prior saves committed under the repository/store's own transactions, those six records may remain. Halting startup does not prove the database returned to its pre-load state.

The resource loop and `invokeSave` calls can be seen in [ResourceReaderRepositoryPopulator](https://raw.githubusercontent.com/spring-projects/spring-data-commons/main/src/main/java/org/springframework/data/repository/init/ResourceReaderRepositoryPopulator.java).

### 5.2. Read errors and write errors occur at different times

Distinguish carefully:

| Error | What to consider |
| --- | --- |
| JSON fails to parse | That resource may not yet have produced an object collection to save |
| No repository found for data type | Earlier resources or items may have already been written |
| Saving one item fails | Prior saves may have already committed |
| Later resource fails | Earlier resources may have already completed |
| Post-write events or external calls | A database transaction does not roll back external systems |

Do not claim "JSON failed on a later line so earlier lines must have been saved," because the reader may deserialize the entire resource before the save loop starts. Nor conclude "the file did not finish so no records were saved."

### 5.3. Placing Transactional in the wrong place will not create the desired transaction

Putting `@Transactional` on the `@Bean` method creating the factory does not ensure that transaction wraps the population pass triggered later by the lifecycle.

Transactions must wrap the actual execution operation, use the right transaction manager, and actually be intercepted by Spring's invocation mechanism. Across repositories belonging to multiple stores, also check supported transaction scope.

If full atomicity is needed for a small change, design and verify that transaction. For large imports, you may need chunked commits with checkpoints rather than holding one long transaction over all data.

## 6. Application startup is not system-wide migration history

The populator factory attaches to the configured ApplicationContext's refresh event. The implementation checks the event's context before calling populate; see [AbstractRepositoryPopulatorFactoryBean](https://raw.githubusercontent.com/spring-projects/spring-data-commons/main/src/main/java/org/springframework/data/repository/init/AbstractRepositoryPopulatorFactoryBean.java).

This does not create a durable "migration already ran" marker in the database.

Example with three instances:

```text
Instance A creates context -> may run populator
Instance B creates context -> may run populator
Instance C creates context -> may run populator
```

Contexts in separate processes do not automatically share an in-memory completion flag.

A restart, redeployment, or new context creation also does not know data was already loaded by a prior deployment. If the application needs "apply this change once to the database," it needs change identification and execution coordination at the right scope.

Do not swap the populator for another startup callback and consider the issue solved. An `ApplicationRunner` or another listener still requires the same re-run and concurrency policies if used for production data.

## 7. Repository lifecycle does not replace application services

The populator targets the matching repository; it does not automatically pass through a business service just because one exists.

Comparison:

```text
Typical use case:
Request -> Validation -> Application service -> Repository

Basic populator:
Resource -> Deserialize -> Repository invoker -> Save
```

Consequences to evaluate per application:

- Controller-declared validation is not automatically invoked.
- Authorization rules in a dedicated service are not automatically applied.
- Multi-aggregate steps or external side effects are not automatically coordinated.
- Persistence callbacks, auditing, or listeners may fire depending on store and configuration.
- Side effects, if any, must be accounted for on re-runs.

Do not state absolutely that populators skip all validation: providers, entity lifecycles, or custom repositories may enforce their own checks. What matters is identifying accurately which mechanisms actually execute.

### 7.1. Auditing and versions should not be copied arbitrarily

Fixtures containing createdAt, createdBy, lastModifiedBy, or version may clash with current persistence rules.

Clarify decisions for each field:

| Field | Decision to clarify |
| --- | --- |
| ID | Key managed by data source or store? |
| Business key | What identifies the same item? |
| Version | Managed by provider or part of a dedicated history import? |
| Auditing metadata | Preserve historical data or let current write auditing populate it? |
| User-owned fields | Allowed to be updated by a bootstrap run? |

Data initialization and business-history import are two different contracts. Do not let defaults in a sample file silently dictate production overwrites.

## 8. Example scoping the populator to demo data

With Spring Data Commons 4.0 or higher and compatible Jackson infrastructure, fixture configuration can sit behind an explicitly enabled profile:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.core.io.ClassPathResource;
import org.springframework.core.io.Resource;
import org.springframework.data.repository.init
        .JacksonRepositoryPopulatorFactoryBean;

@Configuration
@Profile("demo-fixtures")
class DemoFixtureConfiguration {

    @Bean
    JacksonRepositoryPopulatorFactoryBean demoPopulator() {
        JacksonRepositoryPopulatorFactoryBean factory =
                new JacksonRepositoryPopulatorFactoryBean();

        factory.setResources(new Resource[] {
                new ClassPathResource(
                        "fixtures/catalog-demo.json")
        });

        return factory;
    }
}
```

This assumes the resource exists, its contents match the domain, the mapper can read the data, and repositories are already configured. The snippet illustrates configuration in the lesson, not a complete production migration pipeline.

`JacksonRepositoryPopulatorFactoryBean` was introduced in Commons 4.0; the API uses Jackson infrastructure matching that generation. See [factory API](https://docs.spring.io/spring-data/commons/reference/api/java/org/springframework/data/repository/init/JacksonRepositoryPopulatorFactoryBean.html).

Older generations have `Jackson2RepositoryPopulatorFactoryBean`. That API was deprecated starting in 4.0 in favor of the new factory; do not mix class names and ObjectMappers across generations without checking version compatibility. See [Jackson2 factory API](https://docs.spring.io/spring-data/commons/reference/4.0/api/java/org/springframework/data/repository/init/Jackson2RepositoryPopulatorFactoryBean.html).

An opt-in profile expresses the configuration's intent. It does not verify on its own that the connected database is a demo database. Deployment systems must still ensure profiles, credentials, and resources match the environment.

Do not enable this profile in production and rely on the word "demo" to assume real data will stay untouched.

## 9. Production data requires an identified process

### 9.1. Schema migrations or small versioned data changes

For appropriate changes, use a migration mechanism managing versions and history. In Spring Boot applications using SQL databases, documentation covers Flyway and Liquibase; see [Database Initialization](https://docs.spring.io/spring-boot/how-to/data-initialization.html).

Choose based on store type and tool capabilities; do not assume a SQL tool directly solves every kind of data store.

Avoid letting multiple independent mechanisms own the same data without explicit ordering: migration creates data, populator overwrites it, and a startup hook updates it yet again.

A versioned change should describe:

```text
Change identifier
Pre-run preconditions
Intended change operations
Post-run verification conditions
Policy when already applied or on conflict
Failure handling
```

Editing an old fixture and redeploying does not tell you which databases received earlier contents. For already-applied changes, manage history and create subsequent changes following your chosen tool's workflow.

### 9.2. Large imports or backfills

A dataset of millions of records must be designed differently from a small fixture collection:

- Read in a manner suited to data volume.
- Split into batches or chunks with commit boundaries.
- Record progress to support resuming.
- Define clear error classification and retry/skip policies.
- Reconcile counts read, modified, and rejected.
- Control impact on live operational workloads.

Spring Batch offers [chunk-oriented processing](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing.html) and execution metadata such as JobExecution, StepExecution, and ExecutionContext in the [batch domain](https://docs.spring.io/spring-batch/reference/domain.html).

Using a batch framework does not automatically solve every business requirement. Readers, writers, transactions, and checkpoints must still be configured for the store and data properties.

Do not treat the populator's save loop as a streaming/bulk pipeline capable of resuming from checkpoints. Drivers or providers may optimize certain writes, yet that is not the same operational contract.

## 10. A controlled reference-data bootstrap plan

Suppose production needs to add system category `BOOKS`, without altering the display name if an operator has edited it.

A plan might look like:

```text
1. Identify BOOKS by a business key with appropriate constraints.
2. Treat this as create-when-missing, without resetting the whole record.
3. Acquire system-wide execution coordination for the change.
4. Check preconditions and perform write via the store mechanism.
5. Verify data meets postconditions.
6. Record the completion status of the change.
```

If `BOOKS` already exists, behavior must follow policy: keep user-owned names intact, supplement allowed system fields, or report a conflict. Do not re-save the entire object from a fixture if doing so resets out-of-scope fields.

If the application builds its own data-change job, metadata may need to include:

| Metadata | Purpose |
| --- | --- |
| Change ID | Identify the logical change |
| Input version/checksum | Know which content was applied |
| Execution state | Distinguish unstarted, running, succeeded, failed |
| Record counts by outcome | Reconcile impact |
| Checkpoint if needed | Resume after interruption |
| Timestamps and error details | Support diagnostics and operations |

This is an illustrative design for a custom process, not fields generated automatically by the default populator.

More importantly, writing data and recording completion status must maintain a consistent relationship. If data committed yet recording "completed" failed, a subsequent run still needs to handle that safely. A custom status table alone is not enough to claim exactly-once semantics.

## 11. Recovery, compatibility, and data sources

### 11.1. Running an old fixture is not a rollback

If a load overwrites names, statuses, or relationships, the prior fixture does not necessarily contain the actual values immediately before the change.

Recovery plans must rely on change design: supported transactions, properly preserved pre-change data, corrective migrations, or defined restore procedures. Do not infer automatic reversal merely from having a JSON file.

Side effects outside the database also need dedicated policies. A database rollback does not retract notifications or actions already completed in external systems.

### 11.2. JSON tied to Java classes carries version coupling

Fixtures reference current class names and domain structures. Changing packages, constructors, ID types, or required fields can prevent older resources from deserializing or saving.

Migrations spanning multiple application versions need a more stable input and operation contract than assuming every current entity can read every historical version's data.

### 11.3. Fixture sources must be controlled

Resources contain type metadata and data headed straight to repositories. Do not treat a populator as a general import gateway accepting arbitrary user payloads and writing them directly.

For imports with external input, establish an explicit input contract, type/field validation, data scope, and write policy. The executing account or process should also hold least-privilege permissions suited to the task.

This directly concerns production writes: trustworthiness of an input source cannot be inferred merely from valid JSON syntax.

## 12. Choosing tools by actual requirements

| Requirement | Approach to evaluate |
| --- | --- |
| Small sample data for demos/tests | Repository populator with clear environment scope |
| Small production reference data | Bootstrap with re-run policy, locking, and appropriate history |
| Versioned schema or data changes | Store-compatible migration tool |
| Large data load/transformation | Import/backfill job with batching, checkpoints, and error control |
| Actions requiring business use cases | Workflow calling services/domain per contract |
| Changes across multiple stores or external systems | Corresponding orchestration and recovery design |

Valuable scenarios to verify include: re-runs, two instances starting concurrently, a mid-set save failure, a malformed subsequent resource, user-edited records, and domain version changes.

The populator handles reading data and passing objects into repositories. Once requirements shift toward migrations or production changes, add an explicit execution and operational contract capable of safeguarding existing data.
