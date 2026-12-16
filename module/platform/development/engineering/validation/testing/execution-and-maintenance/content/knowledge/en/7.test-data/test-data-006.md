# Managing Data Expiration, Versioning, and Dependencies

Test data must be managed as a lifecycle-bound component of the test suite. A test case may execute properly yet return varying results if its dataset has been mutated, expired, lacks reference records, or depends on data created by another test. When multiple pipelines run concurrently, sharing data can also trigger overwrites, accidental deletions, or unstable failures.

Test data management must answer three questions: how long data is kept, which exact version was used, and which resources the data depends on. Expiration governs storage and cleanup; versioning enables reproducibility; dependencies govern preparing, executing, and tearing down data in the proper order.

In test operations, these concerns connect to fixtures, seed scripts, data factories, schema migrations, test environments, CI/CD, evidence, and cleanup. A well-governed dataset must have an explicit owner, purpose, usage scope, recreation method, protection rules, and lifecycle status.

## 1. Objectives and Principles of Data Management

The objective is to supply the right data to the right tests in the right environment while ensuring reproducible results and proper disposal once data is no longer needed.

Core principles:

- **Identifiable:** every dataset, fixture, or key record has a stable ID or traceable ID generation rule.
- **Versioned:** explicitly tracks data content, schemas, creation scripts, and related references.
- **Time-bounded:** specifies expiration time or retention duration along with expiration actions.
- **Dependency-aware:** knows which records, services, schemas, or configs data requires prior to use.
- **Reproducible:** data is generated from identified scripts, factories, fixtures, or snapshots.
- **Isolated:** one test run does not alter another run's data beyond permitted scopes.
- **Protected:** real or sensitive data is handled per policy with access and retention limits.
- **Traceable:** test results link to dataset version, seed run, schema version, and Run ID.

Do not treat a CSV file or database snapshot as a complete data management strategy. Metadata must describe source, version, structure, dependencies, owner, TTL, and recovery procedures. Storing data without recording how it was created and its usage conditions leaves teams unable to explain why two runs produced different outcomes.

## 2. Distinguishing Datasets, Fixtures, Seeds, and Test Data Factories

These terms are often used together but serve distinct roles:

| Concept | Role | Example |
|---|---|---|
| Dataset | Identified, versioned data collection with a defined purpose | Regression order dataset |
| Fixture | Prepared data or state for a test or group of tests | One verified customer and one draft order |
| Seed | Process of loading initial data into an environment | Script creating baseline catalogs and test accounts |
| Data factory | Component generating data from parameters or rules | Factory creating orders with specified status and quantity |
| Snapshot | Point-in-time capture of data state | Sanitized database snapshot |
| Reference data | Baseline data shared across many tests | Countries, currencies, product types, code tables |
| Generated data | Data produced while tests run | Synthetic email, order ID, seeded random string |

A dataset may contain multiple fixtures. A seed script may construct a dataset from fixture files and data factories. A snapshot can serve as input for a dataset, though snapshots require their own metadata and expiration rules. Reference data changes less often than transactional data, yet still needs versioning whenever changes can alter test results.

Choose representations according to purpose. Small static fixtures suit unit tests. Data factories suit scenarios needing many variants or per-run unique values. Snapshots fit integration or performance testing when data creation cost is high, provided size, sensitivity, and recoverability are controlled.

## 3. Metadata Model for a Dataset

Every dataset should carry sufficient metadata for others to tell what it is, how it was created, which tests use it, and when it must be refreshed or deleted.

| Field | Purpose |
|---|---|
| Dataset ID | Stable logical identifier |
| Dataset version | Content or data release version |
| Description | Objective and scope of the data |
| Owner | Responsible team or individual |
| Environment scope | Permitted environments for usage |
| Schema version | Compatible data structure version |
| Source | Fixture, factory, snapshot, or processed source |
| Dependencies | Required datasets, reference data, or services |
| Created at | Creation timestamp |
| Expires at / TTL | Usage lifetime or retention deadline |
| Classification | Sensitivity level and protection requirements |
| Cleanup policy | Delete, reset, archive, or controlled renewal |
| Integrity | Checksum, record counts, or integrity checks |

Example dataset manifest:

~~~yaml
apiVersion: testing.example.invalid/v1
kind: TestDataset

metadata:
  id: orders-regression
  version: "4.2.0"
  owner: validation-team
  description: Synthetic dataset for order regression
  classification: synthetic
  created_at: "2026-04-12T09:00:00Z"
  expires_at: "2026-04-19T09:00:00Z"

spec:
  environment_scope:
    - ci
    - integration

  schema_version: "orders-schema-18"

  source:
    type: fixtures-and-factory
    revision: REPLACE_WITH_GIT_COMMIT
    seed_script: seed/orders-regression.yaml

  dependencies:
    - dataset: reference-catalog
      version: "3.1.0"
    - service: identity-test-provider
      contract_version: "2"

  expected:
    customers: 20
    orders: 120

  cleanup:
    policy: delete-after-expiry
    namespace_per_run: true
~~~

This manifest is illustrative; schema, API version, and field names must be defined by your project's tooling. Timestamps in the example are sample data. When using relative TTLs, clarify whether the TTL starts at dataset creation, environment loading, or test run start.

Metadata must not contain credentials or personal data. To reference sensitive sources, use internal IDs or access-controlled URIs. Never store secret values directly inside manifests.

## 4. Data Versioning

Data versioning identifies what exact content was used in a run. If fixture files, seed scripts, or reference data change without bumping the version, historical results become hard to reproduce.

A dataset version should represent a deterministic content set. Teams may adopt versioning conventions such as:

- **Major:** structural or semantic changes breaking compatibility with existing tests.
- **Minor:** adding new data or scenarios while preserving compatibility.
- **Patch:** fixing data or metadata bugs without changing the usage contract.

This convention is only a suggestion; what matters is defining clearly when to increment versions. Whenever data changes in ways observable to tests, publish a new version. Never mutate the content of a version already referenced by release reports or defect investigations.

### 4.1. Logical Versions and Checksums

Dataset IDs and versions help humans reference data. Checksums or content hashes verify exact content used. Store hashes of manifests, fixtures, and seed scripts alongside the Run ID.

Example run metadata:

~~~yaml
run_data:
  dataset_id: orders-regression
  dataset_version: "4.2.0"
  manifest_sha256: REPLACE_WITH_HASH
  seed_revision: REPLACE_WITH_GIT_COMMIT
  schema_version: orders-schema-18
  run_id: RUN-ORDER-042
~~~

When data is generated dynamically by a factory, also record factory version, input parameters, and random seeds. Recording only the dataset version may be insufficient if the factory or generation algorithm changed.

### 4.2. Never Overwrite Published Versions

When updating an older version's data:

1. Copy or branch from the current version.
2. Modify fixtures or seed scripts.
3. Run schema, constraint, and dependent test checks.
4. Bump the version per convention.
5. Record a changelog and rationale.
6. Publish the new version.
7. Retain prior versions per retention policy to reproduce historical runs using them.

Never reuse the same version number for two different contents. For snapshots, assign immutable IDs or checksums so snapshots created with the same name but differing contents remain distinguishable.

## 5. Managing Expiration, TTL, and Retention

Time-to-live (TTL) and retention are related but not synonymous:

- **TTL** defines how long a resource or dataset may exist or remain active for use.
- **Retention** defines how long data or evidence must be preserved before deletion or archival.

For example, an ephemeral pull-request database might have an 8-hour TTL, while test reports and logs from that run are retained for 30 days per CI policy. Standard fixture datasets may stay in the repository much longer because they are reproducible inputs.

Define expiration policies by data type:

| Data type | Suggested expiration policy | Action on expiry |
|---|---|---|
| Per-run generated data | Until tests and evidence collection finish | Delete or reset |
| Ephemeral database/schema | TTL per environment or Run ID | Drop after confirming no consumers remain |
| Fixtures in repository | Tied to version lifecycle and repo policy | Archive old versions when needed |
| Investigation snapshots | Short window with owner and justification | Delete once investigation ends |
| Logs and reports | Per CI or project retention policy | Archive or delete per policy |
| Reference data | Per version and compatibility needs | Release new versions; retain old ones for historical runs |
| Sanitized sensitive data | Per data protection policy | Securely erase or destroy keys per regulations |

Expiration policies require defined rules and owners. Never set one blanket TTL across all data types. Investigation evidence, baseline fixtures, and ephemeral databases serve different retention purposes.

### 5.1. Defining the TTL Start Time

Specify whether TTL is measured from:

- Dataset creation time.
- Environment load time.
- Test run start time.
- Test run end time.
- Owner-approved investigation hold time.

For temporary resources, assign `ExpiresAt` at creation time rather than waiting until the test ends. If a pipeline is cancelled or a runner disconnects, the TTL still allows a sweeper to identify expired resources.

### 5.2. Controlled Extensions

When data must be kept longer, extensions require a reason, owner, new deadline, and audit history. Never extend indefinitely merely because a defect remains open. Keep a minimal snapshot or copy needed for investigation rather than keeping an entire environment alive.

## 6. Dependencies Between Data Entities

Tests rarely use an isolated record. For instance, an order may depend on a customer, address, product, price, inventory, payment method, and tenant. If a reference record is missing, seeding may fail or tests may return wrong results.

Dependencies should be modeled as a directed graph. If A requires B to exist first, represent `B -> A`. When preparing data, create in topological order from dependency-free nodes to dependent nodes. When cleaning up, reverse the order to avoid violating foreign keys or business constraints.

Example:

~~~text
Tenant
  |
  +------> Customer
  |           |
  |           v
  +------> Address
  |           |
  v           v
Product ---> Order
               |
               v
             Payment
~~~

This is a conceptual model. Real systems have more complex graphs with additional edges. Some dependencies are data relationships, while others are external services or configurations.

Common dependency categories:

- **Referential dependency:** foreign keys or referenced records.
- **Business dependency:** a customer must be verified before creating transactions; an order must be pending before approval.
- **Schema dependency:** tables, columns, enums, or migrations must exist before loading fixtures.
- **Environment dependency:** databases, tenants, buckets, or service endpoints must be ready.
- **Identity dependency:** users, roles, groups, or service accounts must be created before assigning permissions.
- **Temporal dependency:** data must have effective dates or states valid at test time.
- **External dependency:** sandboxes or mock services must be ready before tests call them.

## 7. Declaring Dependencies and Seed Ordering

Each dataset or fixture group should declare its dependencies explicitly rather than relying on file order or test execution order.

Example:

~~~yaml
datasets:
  reference-catalog:
    version: "3.1.0"
    depends_on: []

  customer-baseline:
    version: "2.0.0"
    depends_on:
      - reference-catalog

  order-regression:
    version: "4.2.0"
    depends_on:
      - customer-baseline
      - reference-catalog

  payment-regression:
    version: "1.5.0"
    depends_on:
      - order-regression
      - payment-sandbox
~~~

A seed orchestrator should:

1. Read manifests and validate declared dependencies.
2. Detect missing dependencies or incompatible versions.
3. Detect cycles in the graph.
4. Compute a valid preparation order.
5. Verify dependencies are ready before seeding dependent data.
6. Record status and evidence for each group.
7. On cleanup, traverse in reverse order and delete only run-owned resources.

If the graph contains a cycle—such as A requiring B and B requiring A—do not work around it by arbitrarily reordering steps by hand. Split baseline data, introduce an intermediate initial state step, or redesign fixtures to break the cycle.

Not every dependency needs recreation. Shared reference data can be provisioned once and simply version-verified before each run. Manifests must distinguish run-owned dependencies from referenced dependencies.

## 8. Preparing Data via Fixtures and Data Factories

Fixtures suit small, stable scenarios with clear expected results. Data factories suit tests needing unique data, numerous variations, or parameterization.

A fixture should document:

- Purpose-descriptive ID or name.
- Preconditions and dependencies.
- Data contents or generation parameters.
- Version.
- Cleanup rules.
- Consuming test cases or suites.

A data factory should provide:

- Parameterized data creation APIs.
- Valid default values.
- Ability to generate unique IDs per Run ID or test ID.
- Deterministic random seed support when using generated randomness.
- Tracking of created resource IDs.
- Cleanup mechanisms for factory-created data.

Example order creation factory:

~~~python
def create_order(customer_id, product_id, quantity=1, seed=None):
    payload = {
        "customer_id": customer_id,
        "items": [
            {
                "product_id": product_id,
                "quantity": quantity
            }
        ],
        "test_data": True
    }
    return order_api.create(payload)
~~~

This is illustrative code. Production factories must validate responses, record created IDs, and handle errors. Never use one fixed ID across parallel tests if those tests can mutate or delete the record.

For randomly generated data, record both seed and algorithm version. When a test fails, the team must be able to regenerate identical inputs. If exact regeneration is impossible, save sanitized payloads along with necessary metadata.

## 9. Schema Versions and Data Compatibility

Datasets must match the schema used by the application and tests. Schema changes can affect column names, data types, constraints, relationships, and field semantics.

Each run should record:

- Database engine and version.
- Schema version or migration revision.
- Dataset version.
- Seed script revision.
- Application or API contract version.

Before loading data, confirm the schema is at a compatible version. Do not run a new-version seed against an old schema and ignore errors. Likewise, never assume new migrations remain backward-compatible with old fixtures.

When schemas change:

1. Assess which datasets and fixtures are affected.
2. Update seeds or data factories.
3. Publish a new dataset version if contents or contracts changed.
4. Verify migrations and data constraints.
5. Execute dependent tests and relevant regressions.
6. Update dependency metadata and documentation.
7. Retain prior dataset versions as long as needed to reproduce historical runs.

Where feasible, design migrations for transition compatibility: add new fields first, update applications and data, then remove legacy structures once no consumers remain. This gives test suites and environments a controlled migration window.

## 10. Isolating Data Between Test Runs

Shared data lets tests interfere with each other. For example, Test A updates an order status while Test B reads that same order expecting its initial status. Both pass alone; in parallel, results become flaky.

Common isolation mechanisms:

- **Namespace per run:** create dedicated schemas, tenants, or prefixes per Run ID.
- **Fixture per test:** each test creates and cleans up its own records within its lifecycle.
- **Transaction rollback:** run inside a transaction and roll back afterward if all operations stay within that transaction.
- **Database per worker:** each worker gets a dedicated database or schema.
- **Snapshot clone:** create a private copy from an immutable dataset per run.
- **Leases or locks:** serialize concurrent access when resources cannot be cloned.

Not every test can rely on transaction rollback. Some systems write across multiple services, queues, or external APIs outside transactions. In those cases, use isolated namespaces, unique-ID fixtures, or inventory-based cleanup.

When many tests depend on one read-only reference dataset, sharing is safer. Still, enforce immutability and block write permissions at the appropriate layer.

## 11. Parallel Test Data and Determinism

During parallel execution, each test or worker must know precisely which data it owns. IDs can follow a structured format:

~~~text
<environment-id>/<run-id>/<worker-id>/<test-case-id>/<entity-type>
~~~

Logical ID example:

~~~text
ci-17/run-842/worker-03/ORD-CREATE-001/order
~~~

Exact formats vary by system. Never embed secrets or personal data inside IDs. Where length or character limits apply, use hashes or short IDs backed by lookup mappings.

To improve determinism:

- Fix random seeds for tests requiring reproducibility.
- Record timezone and clock policies.
- Use mock clocks for time-dependent tests when appropriate.
- Avoid uncontrolled current dates or mutable external feeds.
- Record reference data versions and feature flags.
- Avoid depending on seed ordering or test ordering beyond declared dependencies.
- Collect IDs of created records for scoped cleanup.

Time-sensitive tests must pay close attention to effective dates, timezones, expiration timestamps, and daylight saving transitions if applicable. Using fixed fixture timestamps or controlled clocks prevents test outcomes from drifting by execution date.

## 12. Data Protection and Data Classification

Test data can contain personally identifiable information, financial details, internal data, or credentials. Before use, define data classification and handling rules.

Preference order:

1. Synthetic data created specifically for testing.
2. Fabricated data matching real structure and statistical distributions.
3. Sanitized or pseudonymized data processed through an approved workflow.
4. Snapshots derived from real data only with justification, access control, and safeguards.

Safeguards to consider:

- Mask or tokenize sensitive fields.
- Strip fields unnecessary for testing.
- Restrict access by role and environment.
- Encrypt data in transit and at rest.
- Never write sensitive data into logs or screenshots.
- Enforce retention limits and policy-based deletion.
- Verify processed data cannot be trivially re-identified when required by protection policies.

Masking must preserve referential consistency when tests link records. For example, the same customer must receive the same pseudonymized ID across related tables. Replacing values independently per table breaks foreign keys and business logic.

Do not assume masked data is automatically safe in all contexts. Evaluate re-identification risk and restrict access to source snapshots.

## 13. Data Refresh, Reset, and Cleanup

These operations serve distinct purposes:

- **Refresh:** update a dataset or snapshot to a new version.
- **Reset:** restore data within a namespace or environment to its initial state.
- **Cleanup:** remove temporary data and resources once no longer needed.
- **Archive:** preserve data copies or metadata for traceability per retention policy.

A refresh/reset workflow should:

1. Identify the dataset, current version, and active consumers.
2. Verify dependency and schema compatibility.
3. Take a snapshot or backup if required.
4. Load the new version into a fresh namespace or execute a controlled migration.
5. Verify record counts, relationships, and data states.
6. Switch consumers to the new version.
7. Keep the old version during transition in case rollback is needed.
8. Delete the old copy once consumers finish and retention expires.

Never reset a shared dataset while other test runs are active. Use locks, dedicated namespaces, or snapshot clones to avoid conflicts. If a reset fails mid-way, mark status `PARTIAL` and block tests from running against unverified datasets.

Cleanup must proceed in reverse dependency order. If payment depends on order, delete payment before order; if order depends on customer and product, delete customer/product only after all run-owned orders have been cleaned up.

## 14. Handling Expired and Orphaned Data

Temporary datasets or fixtures can expire when pipelines are cancelled, workers disconnect, or cleanup fails to execute. Run periodic checks to detect orphaned data.

A TTL sweeper can:

1. List datasets, namespaces, and records with managed metadata.
2. Filter expired items.
3. Inspect Run ID, Environment ID, and pipeline status.
4. Check owners, dependencies, and active leases.
5. Skip data under valid preservation holds or longer retention.
6. Generate a planned cleanup list.
7. Delete or archive per policy.
8. Verify outcomes and write an audit report.

Never delete solely by creation date or name prefix. Inspect metadata and ownership to avoid deleting data belonging to active runs. Datasets lacking metadata or identifiable owners should be queued for review rather than auto-deleted.

Dataset lifecycle states may include:

| State | Meaning |
|---|---|
| DRAFT | Under construction; not yet permitted in mandatory pipelines |
| VALIDATED | Structure and data verified |
| ACTIVE | Approved for use within defined scope |
| DEPRECATED | Not used for new runs; retained for compatibility |
| EXPIRED | Past usage lifetime |
| ARCHIVED | Stored per retention; no longer serving regular tests |
| DELETED | Deleted and verified |

Transition to `DELETED` only after verifying in-scope data and resources are gone. If records remain retained for evidence requirements, reflect that explicitly in status.

## 15. Linking Data to Test Cases and Evidence

Test cases should declare which datasets or fixtures they require. Execution reports must record actual versions and data identifiers used.

A traceability chain may include:

~~~text
Requirement / Risk
       |
       v
Test Case ID
       |
       v
Fixture / Dataset ID + Version
       |
       v
Seed Run / Environment ID
       |
       v
Test Run ID + Attempt
       |
       v
Evidence ID / Defect ID
~~~

Example metadata for a test case:

~~~yaml
test_case:
  id: ORD-CREATE-001
  purpose: Create order with valid data
  data_requirements:
    - dataset: reference-catalog
      version: "3.1.0"
      access: read-only
    - dataset: customer-baseline
      version: "2.0.0"
      fixture: verified-customer
      access: read-only
    - factory: order-factory
      version: "1.4.0"
      output: unique-order-per-test
~~~

This structure is illustrative. Test management tools may store these links in metadata, annotations, or manifests. Regardless of mechanism, reports must reveal what data was used and enable reproducing it.

When a test fails, record related record IDs, dataset version, seed revision, and random seed. Attaching the entire dataset to a defect is unnecessary when a few IDs and targeted evidence suffice. Minimizing attached data lowers leak risk and storage overhead.

## 16. Integrating Data Management into CI/CD

Data management should be an explicit pipeline stage executed before dependent tests run.

Reference flow:

~~~text
Resolve dataset manifest
        |
        v
Validate version and schema compatibility
        |
        v
Resolve dependencies
        |
        v
Provision isolated namespace
        |
        v
Seed reference data
        |
        v
Seed dependent fixtures in order
        |
        v
Verify counts, relations and states
        |
        v
Publish dataset metadata
        |
        v
Run selected tests
        |
        v
Collect evidence
        |
        v
Reset or cleanup run-scoped data
~~~

Operational rules:

- Pin dataset versions and seed revisions in pipelines.
- Validate schema compatibility before seeding.
- Provision dedicated namespaces per run or worker as needed.
- Execute seeds following the dependency graph.
- Block tests if dependencies are unready.
- Record dataset IDs, versions, checksums, and Run IDs.
- Use synthetic data and secret managers.
- Run cleanup by TTL or terminal state.
- Provide fallbacks when seeding or cleanup fails.
- Never allow tests to fetch unversioned datasets from mutable URLs.

For large datasets, create immutable snapshots or caches keyed by dataset version to speed up seeding. Cache keys must include version, schema version, and checksum; never reuse caches if any of those inputs change.

## 17. Example: Order Regression Dataset

Suppose a regression suite tests orders, payments, and inventory. The data requires tenants, customers, addresses, products, inventory, orders, and payments.

| Data group | Version or fixture | Dependencies | Expiration rule |
|---|---|---|---|
| Reference catalog | catalog-v3.1 | None | Retained by version |
| Tenant baseline | tenant-v2.0 | Reference catalog | Tied to environment lifecycle |
| Customer baseline | customer-v2.0 | Tenant baseline | Per Run ID or snapshot |
| Product inventory | inventory-v5.2 | Tenant, catalog | Reset after run |
| Order regression | orders-v4.2 | Customer, product, inventory | Delete after evidence collection |
| Payment fixtures | payment-v1.5 | Order, payment sandbox | Delete after run; keep report |
| Test evidence | Run reports and traces | Run ID, dataset metadata | Per project retention policy |

Preparation sequence:

1. Verify catalog version and schema.
2. Provision dedicated tenant namespace.
3. Load customers and addresses.
4. Load products and inventory.
5. Create orders in required test states.
6. Create payment fixtures or sandbox references.
7. Verify counts and relationships.
8. Record dataset versions and record IDs in run metadata.

Cleanup reverses dependency order: clean up payments, then orders, inventory, namespace-scoped products/customers, and finally reclaim the tenant namespace. Shared catalogs remain untouched.

If tests run in parallel, assign each worker its own namespace or disjoint order set. Never let one worker update inventory that another worker reads unless the test explicitly verifies resource contention.

## 18. Sample Manifest and Data Management Checklist

Start with a simple manifest template like the following:

~~~yaml
dataset:
  id: order-regression
  version: "4.2.0"
  owner: validation-team
  classification: synthetic
  schema_version: orders-schema-18

  source:
    type: fixture-and-factory
    revision: REPLACE_WITH_GIT_COMMIT

  dependencies:
    - id: reference-catalog
      version: "3.1.0"
    - id: customer-baseline
      version: "2.0.0"

  lifecycle:
    ttl: 8h
    cleanup: delete-run-scoped-data
    preserve_on_failure: false

  isolation:
    strategy: namespace-per-run

  validation:
    expected_order_count: 120
    verify_foreign_keys: true
    verify_business_states: true
~~~

Pre-use dataset readiness checklist:

~~~markdown
# Test data readiness checklist

## Identification and versioning
- [ ] Dataset ID and version are defined
- [ ] Manifest, fixture, and seed revisions are recorded
- [ ] Schema version is compatible
- [ ] Checksum or integrity checks are verified

## Dependencies
- [ ] All dependencies are declared
- [ ] No missing dependencies or cycles exist
- [ ] Seed order is determined
- [ ] Required services and identities are ready

## Quality and protection
- [ ] Record counts, relationships, and states pass checks
- [ ] Data matches test objectives
- [ ] Data classification and access permissions are verified
- [ ] Secrets and sensitive data do not appear in fixtures/logs

## Lifecycle
- [ ] TTL and retention are defined
- [ ] Owner and cleanup policy are assigned
- [ ] Namespace or isolation mechanism is ready
- [ ] Data can be reset, recreated, or restored
- [ ] Evidence and metadata will link to Run ID
~~~

Templates should be adapted to your project's tooling and data types. Do not mark a dataset `ACTIVE` merely because the seed script exited; verify integrity, dependencies, and usability by the test runner.

## 19. Monitoring Data Quality and Operations

Metrics that surface data management issues:

- Seed success rate by dataset and environment.
- Data preparation duration by dataset size.
- Count of tests marked `BLOCKED` due to missing or invalid data.
- Count of data mutations outside published versions.
- Percentage of expired datasets not yet cleaned up.
- Count of orphaned records, namespaces, or snapshots.
- Flaky test rate caused by shared or dependent data.
- Percentage of dependencies explicitly declared.
- Percentage of datasets with defined owner, version, TTL, and cleanup policy.
- Dataset recovery time after failed refreshes or migrations.

Periodically review rarely used datasets, old versions, duplicate fixtures, and data with no remaining test consumers. Retire redundant data per retention rules while keeping enough metadata to trace which versions historical Run IDs used.

When a data-related failure occurs, distinguish application defects from seed bugs, fixture bugs, schema mismatches, unready dependencies, and parallel collisions. Capturing before/after data state evidence helps pinpoint the source of change.

## 20. Principles to Uphold

Test data is reproducible when the team knows where it came from, which version and schema it used, what it depends on, how long it is kept, and how it is cleaned up. Every run should record dataset ID, version, seed revision, checksum where available, schema version, random seed, and Run ID.

Dependencies determine preparation and teardown ordering. Expiration determines when data must be refreshed, archived, or deleted. Versioning enables reproducibility and historical comparison. All three must be managed together to prevent stale data, orphaned records, order-dependent tests, and unstable outcomes.

Maintain a traceability chain from **test case → dataset/fixture version → dependency graph → seed run → environment → test run → evidence/defect → cleanup or archive**. When this chain is modeled in metadata and automated in CI/CD, teams prepare data in order, execute tests independently, investigate failures with evidence, and govern data lifecycles effectively.
