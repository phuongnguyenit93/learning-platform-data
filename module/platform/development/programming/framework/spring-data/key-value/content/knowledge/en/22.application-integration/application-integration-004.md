# Initial Data Seeding and Avoiding Unintended Duplicate Loads

In the **SPRING_DATA_KEY_VALUE** module, applications store entities by keyspace and ID using `KeyValueTemplate`, repositories, and adapters. On startup, an application may need to create sample data, reference data, or default configurations for other features to use. This data seeding should happen at a clear point in time, be toggleable by environment, and behave safely when repeated.

A key distinction is that `MapKeyValueAdapter` holds data in the process's memory, whereas a persistent backend retains data across restarts. With the Map adapter, data may need to be re-seeded on every JVM startup. With a persistent store, a seeder running on every startup must not accidentally overwrite business changes or create additional records with random IDs.

## 1. Types of Initial Seed Data

Not all data should be loaded the same way:

| Data Type | Example | Appropriate Strategy |
|---|---|---|
| Demo/test data | Sample customers, illustrative products | Enable only in development or test profiles |
| Reference data | Status catalogs, transaction types, region codes | Seed with stable IDs, create only missing entries, or manage with migrations |
| Default configuration | Thresholds, initial system options | Create defaults when absent; allow administrators to modify them later |
| Real business data | Customers, orders, transaction history | Do not auto-seed like demo data; use controlled import/migration processes |
| Rebuildable cache data | Aggregated results, lookup caches | Reload from source of truth or warm the cache on demand |

Before writing a seeder, determine which category the data belongs to, who owns it, whether it is allowed to change after creation, and whether the system must preserve it across restarts.

## 2. Choosing the Right Time to Seed Data

In Spring Boot applications, two commonly used extension points are `ApplicationRunner` and `CommandLineRunner`. Both run after the Spring application context is initialized and before the application signals that it is fully ready.

| Mechanism | Timing | When Appropriate |
|---|---|---|
| `ApplicationRunner` | During startup runner execution, receives parsed `ApplicationArguments` | Data seeding that must finish during the startup flow |
| `CommandLineRunner` | Same runner phase, receives the string array of command-line arguments | Startup tasks that need to read raw command-line arguments directly |
| `ApplicationReadyEvent` | Once Spring Boot has published the application-ready notification | Optional tasks that should start after the application transitions to ready |
| `@PostConstruct` | During bean initialization | Simple internal initialization that does not depend on the entire application being ready |

For data that must be present before business requests are served, `ApplicationRunner` is usually the clearest choice. If seeding fails and the data is required for the application to function, letting the exception propagate can fail startup so the error is caught immediately.

Do not register the same seeder on both `ApplicationRunner` and `ApplicationReadyEvent`, or it may run twice during a single startup. Pick one entry point and control it via configuration.

## 3. Creating a Seeder with ApplicationRunner

Example entity and repository:

```java
@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String name;
    private String status;

    protected Customer() {
    }

    public Customer(String id, String name, String status) {
        this.id = id;
        this.name = name;
        this.status = status;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public String getStatus() {
        return status;
    }
}

public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {
}
```

Seeder implementing `ApplicationRunner`:

```java
@Component
@Profile("local")
@ConditionalOnProperty(
        prefix = "app.seed.customers",
        name = "enabled",
        havingValue = "true"
)
public class CustomerDataInitializer implements ApplicationRunner {

    private final CustomerRepository customerRepository;

    public CustomerDataInitializer(CustomerRepository customerRepository) {
        this.customerRepository = customerRepository;
    }

    @Override
    public void run(ApplicationArguments args) {
        seedIfMissing("seed-customer-001", "Lan Nguyen", "ACTIVE");
        seedIfMissing("seed-customer-002", "Minh Tran", "ACTIVE");
        seedIfMissing("seed-customer-003", "Hoa Le", "SUSPENDED");
    }

    private void seedIfMissing(String id, String name, String status) {
        if (!customerRepository.existsById(id)) {
            customerRepository.save(new Customer(id, name, status));
        }
    }
}
```

This example uses two layers of protection:

- `@Profile("local")` registers the seeder only when the `local` profile is active.
- `@ConditionalOnProperty` creates the bean only when the property is explicitly enabled.

If the application does not use Spring Boot, you can create an initialization bean using an appropriate Spring Framework lifecycle callback or call the seeding service from a startup coordinator component. Avoid putting heavy import logic inside a bean constructor.

## 4. Toggling Seeders by Environment

You can set the property in `application-local.yml`:

```yaml
app:
  seed:
    customers:
      enabled: true
```

In default or production configuration, omit the property or set it to `false`:

```yaml
app:
  seed:
    customers:
      enabled: false
```

When running the application with the `local` profile, the seeder is created only if the `enabled` property equals `true`. In production, profiles and properties should be configured explicitly according to the deployment process.

Never enable demo data in production just to avoid an empty screen. Demo data can pollute reports, corrupt real customer records, or create unauthorized accounts.

## 5. Why Seeders Must Be Idempotent

An idempotent operation can be executed multiple times without altering the final outcome in unintended ways. Seeders typically run every time the application starts; therefore, if each run generates new IDs, data will accumulate across restarts.

Unsafe example:

```java
void seed() {
    customerRepository.save(new Customer(
            UUID.randomUUID().toString(),
            "Lan Nguyen",
            "ACTIVE"
    ));
}
```

Every execution generates a new ID. With a persistent backend, each restart creates another duplicate sample customer.

Use stable IDs for seed data instead:

```java
private void seedIfMissing(String id, String name, String status) {
    if (customerRepository.findById(id).isEmpty()) {
        customerRepository.save(new Customer(id, name, status));
    }
}
```

When using the same keyspace and ID, KeyValue writes generally target the same logical slot. Stable IDs let the seeder recognize the same data item across runs. Checking for existence before saving avoids overwriting values edited by users in single-process startup scenarios.

## 6. Distinguishing Create-if-Missing from Upsert

These two strategies have different meanings:

| Strategy | Behavior | When Appropriate |
|---|---|---|
| Create-if-missing | Create only if the ID does not yet exist; preserve existing entries | Reference data or default configurations that may be edited |
| Upsert/refresh | Rewrite seed data on every run, potentially overwriting current values | Immutable sample data or data managed entirely by source code |
| Versioned migration | Apply changes by version, recording executed migrations | Reference data with change history requiring controlled updates |

For example, `save` with an existing ID may replace the current value depending on adapter semantics. Therefore, do not call `saveAll(seedData)` on every startup if your goal is only to add missing entries. Clearly specify whether the seeder has permission to overwrite existing data.

If reference data needs updates as application versions change, use versioned migrations or an explicit update procedure. Do not silently turn every startup into an overwriting sync.

## 7. Limitations of existsById Followed by save

The following snippet is easy to read and often sufficient for a single-threaded seeder in a single JVM:

```java
if (!customerRepository.existsById(id)) {
    customerRepository.save(customer);
}
```

However, the two calls are two separate operations. If two instances share a backend and run the seeder concurrently, both can simultaneously observe that the ID does not exist and both write. If the backend uses upsert semantics, one write may overwrite the other; with complex data, races or partial state can occur.

To guarantee uniqueness when multiple instances start concurrently, you need an operation the backend executes atomically, such as:

- A unique constraint or insert-if-absent.
- Conditional write / compare-and-set.
- Appropriate transactions and locking.
- A migration runner or distributed lock with clear guarantees.

The local Map adapter does not provide a shared create-if-unique operation across JVMs. If each instance has its own Map, its seeded data is also separate.

## 8. Key Differences Between the Map Adapter and Persistent Stores

### With MapKeyValueAdapter

The Map adapter keeps data in process memory. When a new JVM starts and creates a fresh adapter, the Map typically starts empty. Thus, the seeder may need to run on every startup to recreate reference or demo data.

This is not a duplicate load into the same persistent store: the old data vanished with the previous process. Still, if the adapter stays alive within the same process or the context restarts while sharing the same adapter, stable IDs and create-if-missing remain useful.

### With a Persistent Backend

Data survives restarts, so the seeder will see entries created in previous runs. Without existence checks or migration tracking, the seeder can overwrite data or create duplicate entries if IDs are not stable.

### With Multiple Instances

If multiple instances share a backend, each instance may run its runners. Protect seeding with a shared coordination mechanism, or design the seeder so inserts are idempotent and atomic in the backend. A marker in a local Map cannot coordinate across instances.

## 9. Separating Seed Data from User-Created Business Data

Adopt a recognizable ID convention for seed data, such as `seed-customer-001`, or place it in a separate keyspace if the domain model permits. This helps you:

- Identify sample records when inspecting data.
- Avoid ID collisions with user-created data.
- Clean up demo data easily in development environments.
- Apply separate permission or retention policies if needed.

Never call `deleteAll()` to wipe data before seeding if the repository points to a keyspace containing real data. `deleteAll()` can erase user data as well. If you need to reset a demo environment, restrict the cleanup to namespaces or IDs owned by the seeder and enable it only in appropriate profiles.

## 10. Loading Data from Resource Files

When seed datasets are large or need editing without recompiling Java code, you can place files in `src/main/resources` and read them via Spring's `Resource` abstraction. Example with JSON and Jackson:

```java
@Component
@Profile("local")
@ConditionalOnProperty(
        prefix = "app.seed.customers",
        name = "enabled",
        havingValue = "true"
)
public class CustomerFileInitializer implements ApplicationRunner {

    private final CustomerRepository repository;
    private final ObjectMapper objectMapper;
    private final Resource seedFile;

    public CustomerFileInitializer(
            CustomerRepository repository,
            ObjectMapper objectMapper,
            ResourceLoader resourceLoader) {
        this.repository = repository;
        this.objectMapper = objectMapper;
        this.seedFile = resourceLoader.getResource(
                "classpath:seed/customers.json");
    }

    @Override
    public void run(ApplicationArguments args) throws IOException {
        try (InputStream input = seedFile.getInputStream()) {
            List<CustomerSeed> rows = objectMapper.readValue(
                    input,
                    new TypeReference<List<CustomerSeed>>() {}
            );

            for (CustomerSeed row : rows) {
                if (!repository.existsById(row.id())) {
                    repository.save(new Customer(
                            row.id(), row.name(), row.status()));
                }
            }
        }
    }
}

record CustomerSeed(String id, String name, String status) {
}
```

The snippet requires the corresponding Jackson, Spring Resource, and Java I/O imports. If using CSV, prefer a CSV parser library over `String.split(",")`, as data can contain quoted commas, newlines, or escape sequences.

Seed files should be checked for schema, encoding, duplicate IDs, and required fields before writing. For large datasets, read in batches and control batch size instead of loading the entire file onto the heap.

## 11. Validating Data Before Writing

A seeder is also a data ingestion flow. Never assume a seed file is always valid. Check basic preconditions before calling the repository:

```java
private void validate(CustomerSeed row) {
    if (row.id() == null || row.id().isBlank()) {
        throw new IllegalArgumentException("Seed customer id is required");
    }
    if (row.name() == null || row.name().isBlank()) {
        throw new IllegalArgumentException("Seed customer name is required");
    }
}
```

Detect duplicate IDs inside the seed file itself before writing. If the same ID appears twice with different payloads, define clearly which row is valid or abort startup to prevent results from depending on read order.

For relational reference data, verify that referenced records already exist or are loaded beforehand. For instance, load the country catalog before loading customers that depend on those country codes.

## 12. Controlling Execution Order Across Seeders

If multiple independent seeders exist, you can use `@Order` on `ApplicationRunner` beans to specify the order in which runners are invoked:

```java
@Component
@Order(10)
class ReferenceDataInitializer implements ApplicationRunner {
    @Override
    public void run(ApplicationArguments args) {
        // Load reference catalog
    }
}

@Component
@Order(20)
class CustomerDataInitializer implements ApplicationRunner {
    @Override
    public void run(ApplicationArguments args) {
        // Load customers that depend on the reference catalog
    }
}
```

`@Order` governs runner ordering during startup; it is not a transaction mechanism or a general dependency graph. When steps have complex dependencies, a coordinating `ApplicationRunner` that invokes seeders in an explicit sequence is easier to control.

Do not let multiple runners write to the same keyspace without data ownership conventions. Even the right execution order cannot resolve conflicts if two seeders write different values for the same ID.

## 13. Handling Errors During Data Seeding

Before implementing, decide whether a seeder is mandatory or optional:

| Seeder Type | On Failure | Handling Approach |
|---|---|---|
| Mandatory data for application operation | Cannot serve requests properly | Let startup fail and log the cause |
| Optional demo data | Core features still work | Disable the seeder or report errors clearly per environment policy |
| Large data import | May have partially written before failing | Record progress, support retries, and reconcile data |
| Versioned migration | Risk of schema/data left in an intermediate state | Use migration tools and appropriate locking/transaction mechanisms |

Do not catch and swallow exceptions:

```java
try {
    customerRepository.save(customer);
} catch (Exception ignored) {
    // Bad: the application assumes all data was loaded completely
}
```

If a seeder is mandatory, let the error propagate or wrap it in a contextual exception while preserving the cause. If a seeder is optional, log the data identifier, keyspace, and root cause appropriately; do not log sensitive payloads.

## 14. Partial Loads and Re-run Safety

If a seeder writes 100 records and fails on the 60th, the next startup must handle partial state cleanly. Create-if-missing with stable IDs can skip the 59 existing records and proceed to create the missing ones.

However, this is safe only if:

- Each ID always represents the exact same seed record.
- The seeder does not unintentionally overwrite records that were modified.
- Dependent steps are well ordered.
- The backend does not require an atomic transaction across the entire dataset.
- Written records are not left in a half-baked state that the seeder mistakes for complete.

For multi-step migrations, maintain a table or namespace tracking version and status, or use a dedicated migration tool. Record a "completed" marker only after all steps finish under the backend's guarantees. Without transactions, a marker might be written while part of the data remains incomplete or vice versa.

## 15. Seed Versioning and Reference Data Migration

When default data changes across application versions, distinguish among:

- **Initial seed:** creating entries that do not yet exist.
- **Migration:** transforming existing data according to a specific version.
- **Reconciliation:** comparing current data against desired rules and reporting discrepancies.

Example migration metadata:

```text
keyspace: application-seed-metadata
id: reference-data-v2
fields:
  version: 2
  appliedAt: 2026-11-28T10:00:00Z
```

The metadata above is just an illustration of representation; do not rely solely on a marker if updating data and updating the marker are not within the same transaction. A migration needs re-run rules, state checks, and a recovery strategy when mid-flight errors occur.

If reference data is append-only, create-if-missing may suffice. If old data must be modified or removed, the migration should explicitly state which IDs change, before/after values, and how administrator customizations are preserved.

## 16. Transaction Limitations with the Map Adapter

The in-memory Map adapter does not automatically provide multi-entity transactions with rollback like a relational database. If a seeder writes several items and then hits an error, previously written items may still remain in the Map.

Therefore:

- Do not assume `@Transactional` automatically rolls back Map operations.
- Design seeders to be safely re-runnable after partial writes.
- For mandatory data requiring atomic migrations, choose a backend with transactions and a suitable transaction manager.
- If you must delete data on seed failure, delete only IDs created during that specific run and account for races with other writers.

For demo data in a Map, a simple strategy is recreating the entire adapter along with the seed data when initializing the test environment. For persistent data, use migration/versioning rather than wiping the whole keyspace to re-seed.

## 17. Testing Seeders

Seeders should be tested both independently of the application lifecycle and via integration tests against the actual adapter.

### Testing Double Execution

```java
@Test
void seedingTwiceDoesNotCreateAdditionalCustomers() {
    CustomerDataInitializer initializer =
            new CustomerDataInitializer(repository);

    initializer.run(null);
    long firstCount = repository.count();

    initializer.run(null);
    long secondCount = repository.count();

    assertEquals(firstCount, secondCount);
}
```

This example assumes `ApplicationArguments` is unused inside `run` and the repository is configured with isolated fixture data. You can also assert IDs and fields to confirm the second run did not overwrite existing edits.

### Testing Preservation of Existing Data

```java
@Test
void doesNotOverwriteExistingCustomer() {
    repository.save(new Customer(
            "seed-customer-001", "Edited by operator", "SUSPENDED"));

    initializer.run(null);

    Customer actual = repository.findById("seed-customer-001").orElseThrow();
    assertEquals("Edited by operator", actual.getName());
    assertEquals("SUSPENDED", actual.getStatus());
}
```

This test verifies create-if-missing. If the seeder requirement is upsert, expectations differ and overwrite permissions must be explicitly documented.

### Testing Profiles and Properties

Verify that the seeder bean is not created when the profile is not `local` or when `app.seed.customers.enabled=false`. This is essential to prevent sample data from being loaded into unintended environments.

### Integration Testing

Start a Spring context with the Map adapter, enable the profile/property, verify that the runner populates data, and check that the repository reads back the expected IDs. With a persistent backend, test restarts or a fresh context to confirm the seeder skips already existing entries.

## 18. Notes for Multi-Instance Deployments

In a multi-replica environment, every instance may execute `ApplicationRunner`. When sharing a backend, all of them might run the seeder simultaneously. `@Profile` and `@ConditionalOnProperty` only toggle beans via configuration; they do not establish a distributed lock.

Safer alternatives include:

1. Running a migration/seed job as a single deployment job before scaling the application.
2. Using a backend with insert-if-absent or unique constraints so creation is atomic.
3. Using a distributed lock with appropriate leases, timeouts, and fencing when the backend lacks another primitive.
4. Assigning each seed record a stable ID and handling conflicts deliberately.

With the Map adapter, each replica keeps its own Map, so seeding on replica A does not populate replica B. For multiple instances to share data, a shared backend is required, and the seeder must be designed around that backend's semantics.

## 19. When to Use a Seeder vs. a Migration Tool?

| Need | Tool / Strategy |
|---|---|
| Demo data in local environment | `ApplicationRunner` with profile and property |
| Creating a few default values if missing | Idempotent seeder with stable IDs |
| Adding reference data by version | Versioned data migration |
| Changing relational schema structure | Appropriate schema migration tool like Flyway or Liquibase |
| Importing large files with resume capability | Batch import with checkpoints and reconciliation |
| Seeding data across multiple replicas | One-off job or backend atomic operations/locks |
| Building rebuildable caches | Cache warming or lazy loading |

Do not use `ApplicationRunner` as a general-purpose migration system for all data changes. Runners fit simple startup tasks; migrations require version history, ordering control, rollback/recovery, and backend-enforced run-once guarantees.

## 20. Initial Data Seeding Design Checklist

| Question | What to Decide |
|---|---|
| What category is the data? | Demo, reference, configuration, business, or cache |
| When should it load? | `ApplicationRunner`, `CommandLineRunner`, or `ApplicationReadyEvent` |
| Is it enabled in production? | Explicit profile and property; demo data disabled by default |
| Are IDs stable? | Avoid generating a new UUID for the same seed on every run |
| Is behavior create-if-missing or upsert? | Specify clearly whether existing data may be overwritten |
| Is re-running safe? | Double-run test and pre-modified data test |
| Are there multiple instances? | One-off job, unique constraint, atomic insert, or distributed lock |
| Loading large files? | Streaming/batching, validation, and checkpoints |
| Order dependencies? | Explicit orchestrator or `@Order` |
| Can it fail mid-way? | Retries, partial-load recovery, and version markers |
| Does the backend have transactions? | Do not assume Map adapter rolls back multiple operations |
| Should data survive restarts? | Distinguish volatile Map from persistent backends |

## 21. Recommended Implementation Workflow

1. Classify the data to be seeded and identify the source of truth.
2. Pick the right lifecycle hook, usually `ApplicationRunner` for data required before the application is ready.
3. Gate the seeder intentionally with profiles and properties.
4. Use stable IDs and specify create-if-missing, upsert, or migration semantics.
5. Validate all source data before writing whenever possible.
6. For relational data, define loading order and verify references.
7. Design for partial failure handling and safe re-execution.
8. With multiple instances, use atomic/lock mechanisms or a dedicated seed job.
9. Test profiles, repeated runs, existing data, mid-run failures, and restarts.
10. Track counts of created, skipped, updated, and failed records; do not log sensitive payloads.

Initial data seeding is part of the application lifecycle and must be designed as a controlled data ingestion process. With the Map adapter, seed data is typically recreated after a new process starts because heap data is not persistent. With persistent backends, stable IDs and create-if-missing prevent unintended overwrites; with multiple instances, atomic inserts, migration jobs, or backend coordination mechanisms are needed. Keep demo data separate from business data, gate seeders by environment, and test re-run safety before going to production.
