# Managing Runtime, Database, and Supporting Service Versions

A test may pass on a developer's machine yet fail in CI or staging even though the source code has not changed. Sometimes the root cause lies in the environment: a different runtime version, a database using a different engine or configuration, unapplied migrations, stale cache data, or a supporting service responding differently than in development. If the team does not record and control these components, test results become hard to reproduce and failure analysis goes astray.

Test environment management requires identifying **which components are running, which versions are used, which settings have impact, and how dependent components interact**. Runtimes, databases, and supporting services must be managed as part of the system under test. When they change, the team must evaluate impact, update the baseline, and re-verify the environment before relying on results for decisions.

## 1. Distinguishing Components Within an Environment

A test environment typically spans multiple layers. Each layer has its own lifecycle and identification method; simply recording an environment name like `staging` or `test` is insufficient to reproduce execution conditions.

| Component | What to Manage | Examples of Details to Record |
|---|---|---|
| Runtime | Application execution platform and runtime libraries | JDK/JVM, Node.js, Python, .NET runtime, version, and architecture |
| Build tools and dependencies | Compilation, packaging tools, and application libraries | Maven/Gradle, npm/pnpm, lockfile, package versions |
| Database engine | Database management system and server version | PostgreSQL, MySQL, SQL Server, version, and image digest |
| Database schema | Data structures and migration state | Schema revision, applied migrations, extensions, collation |
| Supporting services | Services called by the application or tests | Redis, message broker, object storage, search engine, email sandbox |
| Connection settings | Endpoints, protocols, timeouts, pools, and auth mechanisms | Internal host, TLS mode, connection pool, retry policy |
| Execution infrastructure | Platform providing resources for components | Container image, OS, architecture, Kubernetes version, or runner |
| Test data | Seeds, fixtures, snapshots, and data states | Dataset revision, fixture version, creation date, and usage scope |

Runtime is not synonymous with the language version written in source code. For example, a Java application can be compiled with one JDK yet run on a different JVM. Similarly, package versions declared in a manifest can differ from actual installed versions if dependencies are unlocked or resolved dynamically during installation.

Database engine version is also not synonymous with schema version. Two environments can run the exact same PostgreSQL version while differing in migrations, extensions, collation, or settings. A test needing specific data and schema can fail even when the engine version matches.

## 2. Managing Runtime Versions

The runtime governs how a program executes. Differences across versions can affect APIs, garbage collection, error handling, security, TLS, Unicode, date/time formatting, performance, and foundational library behavior.

### 2.1. Identifying Runtimes to Pin

Before running tests, identify the runtimes the product supports and the runtime the pipeline actually uses. Details to record include:

- Runtime name and full version, including patch or build when significant.
- Vendor or distribution where distributions differ.
- CPU architecture such as x64 or ARM64.
- Operating system or base image providing the runtime.
- Version used at build time and version used at runtime.
- Runtime options affecting behavior, such as memory limits, timezone, locale, encoding, or JVM flags.

Do not rely on floating aliases like `latest`, `stable`, or an unresolved major version. Those aliases can point to a different version on the next run. Pin exact versions or image digests, and then save the actual resolved version.

For instance, for a Java application, record the JDK used to compile, the JVM running the app, the target bytecode level, and relevant JVM options. For Node.js, record Node and package manager versions; for Python, record the interpreter version and dependency manager; for .NET, distinguish the build SDK from the execution runtime.

### 2.2. Locking Dependencies and Build Tools

Pinning the runtime without locking libraries can still cause two runs to produce different environments. Use the locking mechanism suited to each ecosystem:

- Java: lock plugin and dependency versions in Maven/Gradle; use dependency locking or equivalent where appropriate.
- JavaScript/TypeScript: commit the npm, pnpm, or Yarn lockfile and use install modes that honor the lockfile in CI.
- Python: lock package versions and hashes according to the project's dependency manager.
- .NET: lock the SDK via `global.json` when needed, and manage package versions and package sources.

Do not pin direct libraries alone. Transitive dependencies, build plugins, compilers, and base images can also alter outcomes. When upgrading, record the change set and run tests commensurate with the impact scope.

### 2.3. Verifying the Actual Runtime

Desired configuration must be cross-checked against the running runtime. Check via version commands, process metadata, health endpoints, or application-exposed diagnostics. For example:

```bash
java -version
node --version
python --version
dotnet --info
```

Run only commands relevant to the project stack. In CI, save outputs into run metadata. With containers, record the image reference and digest; with Kubernetes, inspect the running Pod's image rather than checking only the tag in the deployment manifest.

If the application exposes a health or diagnostics endpoint, publish only required version information in controlled environments. Never let public endpoints leak environment variables, internal paths, credentials, or sensitive configuration.

### 2.4. Testing Runtime Changes

When upgrading a runtime, testing must verify more than whether the application starts. Evaluate behaviors susceptible to change:

- Startup, shutdown, and error handling under resource exhaustion.
- TLS connections, certificates, and communication with dependent services.
- Date/time, timezone, locale, encoding, and Unicode handling.
- Library compatibility, reflection, modules, or platform APIs.
- Serialization, data formats, and inter-service communication.
- Memory, CPU, threads, garbage collection, and concurrency limits.
- Logging, metrics, tracing, and shutdown hooks.

Select tests based on stack risks. For example, a JDK upgrade may require unit tests, integration tests, dependency compatibility checks, and representative performance benchmarks. Do not assume every test must run across every runtime if the architecture does not use that runtime.

## 3. Managing Database Versions and State

The database is part of both the execution environment and test data. Manage engine version, schema structure, extensions, configuration, and data together. A successful connection check alone does not prove the database suits the test.

### 3.1. Pinning the Database Engine and Image

Record the database system name, major/minor/patch version as needed, architecture, image or package distribution, and startup settings. With containers, combine an explicit image tag with a digest to pinpoint the exact contents executed.

For example, `postgres:16` only represents a major line and may receive patch updates. When strict reproducibility is required, pin the appropriate patch and record the resolved image digest. Maintain a security update process so version pinning does not become indefinite retention of outdated versions.

Never use an arbitrary database engine version merely because it is pre-installed on a developer machine. Test versions should mirror supported versions or target production versions. When testing upgrades, create a dedicated scenario specifying source version, target version, and pre/post-migration data states.

### 3.2. Distinguishing Engine Version from Schema Revision

Engine version tells you which database software is running. Schema revision tells you which migration updated the data structure. Record both.

Schema elements commonly tracked:

- Tables, columns, data types, indexes, constraints, and triggers.
- Applied, pending, or partially failed migrations.
- Extensions and extension versions.
- Character set, collation, timezone, and data comparison rules.
- Users, roles, and access permissions used by the application.
- Stored procedures, functions, views, and settings affecting queries.

Two environments sharing the same engine version yet differing in schema can produce different results. For instance, case-insensitive search tests can behave differently under different collations; time tests can drift when database or session timezones are inconsistent.

### 3.3. Managing Migrations

Migrations must be stored in source control, strictly ordered or versioned, and queryable for applied status. Pipelines should verify schema state before launching main tests.

A controlled migration workflow includes:

1. Identifying current schema version and target version.
2. Testing new migrations in an environment equivalent to the test environment.
3. Applying migrations using the project's exact tooling and ordering.
4. Verifying migration history and actual structure post-application.
5. Running tests covering data reads/writes, constraints, queries, and affected business flows.
6. Recording migration status in run metadata.

Never edit migrations already applied to shared environments if project workflow treats migrations as immutable. For changes to released schemas, create a new migration moving forward to the desired state. On failure, identify which migrations finished, which failed mid-way, and which recovery steps are supported.

### 3.4. Managing Test Data

Data is part of the baseline. Distinguish:

- **Seed data:** stable foundational data, often shared and primarily read-only.
- **Fixture:** data created for a specific test or group of tests with a clear lifecycle.
- **Snapshot:** point-in-time state copy used to initialize environments or reproduce bugs.
- **Synthetic data:** simulated data generated by rules to test diverse scenarios.
- **Production-derived data:** data originating from production; requires approval, minimization, and anonymization before use.

Each dataset should carry a version or revision, origin, timestamp, usage scope, and restoration method. Never let tests overwrite shared seeds or share mutable records across concurrent workers. When running in parallel, assign dedicated namespaces or data per test run/worker.

Snapshots are not automatically safe or universally reproducible. Record engine version, schema revision, extensions, settings, and snapshot creation steps. If a snapshot holds sensitive data, apply anonymization and access controls prior to sharing.

## 4. Managing Supporting Services

Applications often depend on services beyond the primary database: caches, message brokers, search engines, object storage, email/SMS gateways, identity providers, payment sandboxes, routing services, or partner APIs. These services can destabilize tests if versions, endpoints, data, or states go uncontrolled.

### 4.1. Cataloging Dependencies

For each service, record:

| Field | Question to Answer |
|---|---|
| Name and role | What does the application use this service for? |
| Version or provider | Which release, API version, or sandbox is used? |
| Endpoint and protocol | Which host, port, TLS mode, or protocol is used? |
| Configuration | What are timeouts, retries, pools, topics, queues, namespaces, or quotas? |
| Authentication | Which service account, certificate, or secret reference is used? |
| Data and state | Are dedicated seeds, resets, topics, buckets, or indexes required? |
| Readiness | Which health check or probe verifies readiness? |
| Owner | Which team manages the service and handles incidents? |
| Fallback | When unavailable, are tests blocked, retried, or switched to sandbox/mock? |

This catalog captures real dependencies rather than a bare list of service names. For instance, two services might expose health endpoints yet one returns healthy before its queue accepts messages; readiness checks must align with the behavior tests require.

### 4.2. Pinning Versions and API Contracts

For self-managed services, pin image or package versions and record digests when reproducibility is needed. For external services, record provider, sandbox environment, API version, logical endpoint, and verification timestamp. Never hit live production endpoints in automated tests without explicit authorization and impact controls.

API contracts must be managed alongside request/response schema versions, authentication scopes, error codes, and rate limits. When a service upgrades versions, run contract and integration tests across affected consumers. If a service updates independently, record the exact version the test environment connected to at runtime.

### 4.3. Choosing Real Services, Sandboxes, Mocks, or Stubs

Not every test needs to call an actual external service. Choose integration modes based on objective:

- **Real service in a test environment:** suited for verifying genuine integration, though requiring version, data, cost, and availability management.
- **Provider sandbox:** suited for verifying protocols or integration flows without impacting production; sandbox behavior may differ from live systems.
- **Mock:** test-controlled simulation of behavior and responses, useful for unit tests or error branch testing.
- **Stub/fake:** provides a simplified implementation or fixed responses, useful for repeatable, independent tests.
- **Service virtualization:** simulates a complex service or interaction chain when real environments are unavailable or hard to control.

Mocks and stubs stabilize tests but do not prove real integration works. Maintain a contract/integration test subset calling real services or sandboxes to validate communication boundaries. Conversely, hitting real services for every unit test makes tests slow, hard to reproduce, and vulnerable to external outages.

### 4.4. Managing Queues, Caches, and Storage

Stateful services like Redis, message brokers, and object storage must be isolated per test run or namespace whenever possible.

- Cache: record version, TTL, eviction policy, and how caches are flushed or refreshed prior to tests.
- Message broker: record broker version, topics/queues, partitions or routing, retention, and consumer group isolation.
- Object storage: use dedicated buckets or prefixes, control permissions, and clean up per run resources.
- Search engine: record engine version, index mappings, and reindex status; avoid shared mutable indexes for concurrent write tests.
- Email/SMS sandbox: use simulated mailboxes or recipients, cap sending rates, and purge data per policy.

A basic health check only confirms the service is minimally alive. Tests need functional readiness verification, such as confirming a producer can send and a consumer receives a message, or the app can write and read back an object in a test bucket.

## 5. Modeling Environments with Reproducible Configuration

Environments should be defined via version-controlled configuration such as Docker Compose, Kubernetes manifests, Helm values, or infrastructure-as-code tools. Configuration must capture runtime, database, and supporting service versions, ports, health checks, and secret injection methods.

Illustrative Docker Compose example for a minimal integration environment:

```yaml
services:
  app:
    image: "registry.example.test/order-api:<app-version>@sha256:<app-digest>"
    environment:
      APP_PROFILE: "test"
      DB_HOST: "db"
      DB_PORT: "5432"
      DB_NAME: "orders_test"
      DB_USER: "app_test"
      DB_PASSWORD_FILE: "/run/secrets/db_password"
      CACHE_HOST: "cache"
    depends_on:
      db:
        condition: service_healthy
      cache:
        condition: service_healthy
    secrets:
      - db_password

  db:
    image: "postgres:<pinned-version>@sha256:<db-digest>"
    environment:
      POSTGRES_DB: "orders_test"
      POSTGRES_USER: "app_test"
      POSTGRES_PASSWORD_FILE: "/run/secrets/db_password"
    volumes:
      - db_data:/var/lib/postgresql/data
    secrets:
      - db_password
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app_test -d orders_test"]
      interval: 5s
      timeout: 3s
      retries: 10

  cache:
    image: "redis:<pinned-version>@sha256:<cache-digest>"
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10

volumes:
  db_data:

secrets:
  db_password:
    file: "./secrets/db_password.txt"
```

This structural example illustrates pinning images, health checks, and file-based secret injection. Placeholders such as `<pinned-version>` and `<db-digest>` must be replaced with valid project values; never commit real secrets to the repository. Support for `depends_on` health conditions depends on the Docker Compose version used. If tooling lacks that condition, implement equivalent readiness checks in entrypoints or pipelines.

### 5.1. Using an Environment Manifest

Alongside deployment configuration, generate a secret-free manifest describing actual resolved state:

```yaml
environment:
  id: "integration-test"
  revision: 12
  application:
    build_id: "build-1842"
    artifact_digest: "sha256:<app-digest>"
    profile: "test"
  runtime:
    name: "Java"
    version: "<resolved-runtime-version>"
    image_digest: "sha256:<runtime-image-digest>"
  database:
    engine: "PostgreSQL"
    version: "<resolved-db-version>"
    schema_revision: "2026.12.04"
    extensions:
      - "<extension-name>@<extension-version>"
  dependencies:
    cache: "Redis <resolved-version>"
    message_broker: "<broker-name> <resolved-version>"
    payment: "sandbox-api-v2"
  configuration:
    timezone: "UTC"
    locale: "vi_VN"
    feature_flags:
      new_checkout: true
```

Manifests must reflect actual resolved values, not just intended values from config files. If a runtime or service updates automatically, capture the actual version and digest once the environment boots.

## 6. Checking Readiness Before Running Tests

A running container does not guarantee the application is ready. Databases may still be recovering, migrations may be incomplete, brokers may not have created topics, or the application may still be connecting to dependencies. Teams must distinguish:

- **Liveness:** the process is alive and does not require restart.
- **Readiness:** the component is ready to accept work or serve tests.
- **Dependency readiness:** services and resources needed by tests are ready for the specific objective.

A readiness check sequence may include:

1. Confirming runner and container images match expected versions/digests.
2. Confirming the runtime started and the application runs the right version.
3. Checking database connectivity using the test account.
4. Verifying schema revision and migration history match expectations.
5. Checking required extensions, permissions, collation, and timezone.
6. Verifying caches, brokers, storage, and supporting services needed for tests.
7. Checking the application readiness endpoint and a controlled smoke action.
8. Recording results with timestamps, versions, and evidence in the run manifest.

Readiness checks require timeouts and specific error messages. Avoid infinite retry loops or fixed sleeps without verifying actual state. If conditions fail, mark the environment unready and block dependent tests; never count unexecuted tests as pass or fail.

## 7. Isolating, Refreshing, and Cleaning Up Environments

Tests need predictable data and resources. Use dedicated environments per test run, dedicated databases/schemas, cluster namespaces, or lifecycle-bounded fixtures.

### 7.1. Choosing an Isolation Strategy

| Strategy | Appropriate When | What to Control |
|---|---|---|
| Dedicated environment per test run | Deep integration testing or concurrent runs needed | Provisioning/teardown cost, quotas, and setup duration |
| Dedicated database/schema | Multiple tests need independent data while sharing an engine | Migrations, permissions, connection strings, and cleanup |
| Dedicated namespace | Services support namespaces, topics, buckets, or prefixes | Access permissions, quotas, and TTL |
| Transaction rollback | Tests mutate data within one transaction without committing across services | Out-of-transaction side effects, sequences, and concurrency |
| Read-only shared fixtures | Stable baseline data unmodified by tests | Read-only permissions, versioning, and refresh procedures |

No single strategy fits every test. Choose the lightest isolation level that still preserves test independence and reproducibility.

### 7.2. Controlled Data Refresh

When tests rely on prior data, provide a way to reinitialize state from versioned seeds or snapshots. Refresh workflows must clearly define which data is replaced, who is authorized to run it, and which environments qualify. Never run broad reset or deletion commands on shared environments without verifying scope.

### 7.3. Post-Test Cleanup

Cleanup must be idempotent and delete only resources belonging to the current test run. Use run IDs, namespaces, or ownership tags to avoid removing another worker's data. For ephemeral environments, set TTLs or independent cleanup jobs to handle pipelines cancelled before teardown runs.

Retain artifacts and data needed for investigation per retention policy. Do not drop databases or logs immediately when tests finish if defect analysis is still needed. When preserving snapshots to reproduce defects, record origin, version, and access controls.

## 8. Managing Changes and Detecting Environment Drift

Environment drift occurs when the actual environment diverges from approved configuration or baselines. Drift can happen when someone upgrades packages manually, an image tag mutates, migrations run out-of-band, secrets rotate, feature flags toggle, or a supporting service self-upgrades.

To detect drift:

- Compare desired manifests against actual runtime, image, database, and service states.
- Record image digests and resolved versions rather than tags alone.
- Track migration history and schema revisions.
- Inspect applied configurations, feature flags, and dependency endpoints.
- Restrict manual edits; route environment changes through pull requests or audited workflows.
- Periodically rebuild environments from configuration to catch missing setup steps.
- Trigger alerts when service versions or schemas change unexpectedly.

When drift is detected, assess whether tests executed against the wrong environment. If so, identify the affected window, which results require re-running, and the true baseline. Never retroactively alter manifests to pretend the environment matched from the start; preserve the actual state that produced the results.

### 8.1. Version Upgrade Workflow

When upgrading a runtime, database, or supporting service:

1. Record current version, target version, and upgrade rationale.
2. Check compatibility across application, drivers, ORMs, migration tools, and service consumers.
3. Build a test environment from the new configuration, keeping the old baseline for comparison if needed.
4. Run smoke, contract, integration, regression, and impact-scoped performance tests.
5. Verify data, migrations, backup/restore, or recovery capabilities on database changes.
6. Record results, artifacts, and open issues.
7. Update the shared baseline only after review and risk sign-off complete.

For databases, pay special attention to backward compatibility between older application code and newer schemas during multi-step deployments. For message brokers or service APIs, check consumer/producer compatibility and protocol versions coexisting during transitions.

## 9. Diagnosing Environment Failures vs. Defects

When a test fails, determine whether the fault lies in the application, environment, data, supporting services, or test harness. Never conclude based solely on the first error message.

A useful investigation sequence:

1. Confirm Test Run ID, build, runtime, database engine/schema, and actual service versions.
2. Compare against the approved baseline and check for drift.
3. Review health/readiness, startup logs, connections, migrations, and dependency states.
4. Inspect input data, fixtures, and access permissions.
5. Attempt reproduction using the exact same artifact and environment manifest.
6. If possible, vary one environment factor at a time to isolate the cause.
7. Record conclusions with evidence; if data is insufficient, retain undetermined or blocked status per convention.

Distinction examples:

| Symptom | Investigation Path | Likely Appropriate Classification |
|---|---|---|
| App fails to start due to missing API in new runtime | Check compatibility and dependencies | Application defect if runtime is within supported matrix |
| Database connects but lacks a column from unapplied migration | Check schema revision and migration pipeline | Blocked due to unready environment preconditions |
| Query returns different results due to mismatched collation | Compare database config and product expectations | Config error or defect depending on environment contract |
| Payment sandbox times out while app shows no wrong behavior | Check provider status and timeouts | Blocked or external dependency failure |
| Mock returns data violating current contract | Inspect mock fixtures and API contract | Test/config error; update mock or test |
| App computes wrong total with database and dependencies matching baseline | Reproduce and verify assertions | Failed, eligible to open a product defect |

If a runtime or service version falls within supported scope yet the application fails on it, do not automatically dismiss it as an environment issue. It may be a product compatibility defect. Conversely, if the environment lacks the committed versions for the run, restore the baseline before evaluating functionality.

## 10. Example Manifest and Environment Verification Flow

Suppose the team tests a Java API using PostgreSQL, Redis, and a payment sandbox. Before running regression, the team establishes a baseline:

| Component | Assumed Baseline | Verification Evidence |
|---|---|---|
| Application | Build `build-1842`, recorded artifact digest | Deployment metadata and artifact registry |
| Runtime | Pinned JDK runtime | Runtime diagnostics or image metadata |
| Database | Project-supported PostgreSQL version | Server version and image digest |
| Schema | Migration revision `2026.12.04` | Migration history table |
| Cache | Pinned Redis version | Server info and health check |
| Payment | Sandbox API version `v2` | Endpoint/config metadata and contract check |
| Configuration | Profile `test`, timezone `UTC`, resolved flags | Secret-scrubbed configuration manifest |

After starting the environment, the pipeline runs readiness checks: verifying runtime, database connectivity, schema revision, cache ping, and a safe sandbox action. If all checks pass, the test framework receives the verified configuration and starts execution. If the schema revision mismatches, the pipeline halts database-dependent tests, saves logs, and records environment unready status. Once migrations are applied and re-verified, the team initiates a new execution or attempt per system convention and resumes testing.

This example shows regression results must be tied to actual environment state. A report omitting runtime, schema, and service versions lacks vital context to reproduce defects.

## 11. Common Mistakes and Prevention

| Mistake | Consequence | Prevention |
|---|---|---|
| Using floating runtime aliases like `latest` | Versions shift between runs | Pin versions or digests and record resolved values |
| Recording only database engine version | Misses schema, extension, or collation differences | Record engine, schema revision, and relevant settings |
| Running tests before migrations finish | Tests fail due to unready preconditions | Verify migration history and schema readiness |
| Using real services for every test | Slow, network-dependent, hard-to-reproduce tests | Use mocks/stubs appropriately and keep contract/integration suites separate |
| Using mocks for all integration tests | Misses discrepancies with real services | Maintain tests calling sandboxes or real services in controlled environments |
| Sharing mutable data across workers | Parallel tests interfere with each other | Isolate databases/schemas/namespaces and clean up by ownership |
| Checking only that containers are running | Services may be unready to serve requests | Use functional health/readiness checks |
| Editing environments manually without audit trails | Environment drift and non-reproducible results | Manage config through source control and audit logs |
| Deleting data immediately on test failure | Loses investigative evidence | Retain necessary snapshots/logs per retention policy |
| Treating every startup failure as an env blocker | Misses application compatibility defects | Compare baselines and isolate root cause with evidence |

## 12. Checklist for Managing Runtimes, Databases, and Supporting Services

- [ ] Listed all runtimes, build tools, databases, and supporting services used by tests.
- [ ] Pinned runtimes, dependencies, and images per project conventions.
- [ ] Distinguished build versions from actual runtime execution versions.
- [ ] Recorded database engine version, schema revision, and migration history.
- [ ] Verified required extensions, collation, timezone, roles, and permissions.
- [ ] Versioned test data seeds, fixtures, or snapshots.
- [ ] Recorded versions, logical endpoints, API contracts, and configs of supporting services.
- [ ] Explicitly selected real service, sandbox, mock, stub, or service virtualization per test goal.
- [ ] Isolated data, queues, caches, buckets, and resources across runs.
- [ ] Configured health/readiness checks with timeouts and evidence capture.
- [ ] Generated an environment manifest reflecting actual resolved state.
- [ ] Detected and resolved environment drift before relying on results.
- [ ] Defined version upgrade and compatibility testing procedures.
- [ ] Retained logs, snapshots, and artifacts needed to reproduce failures.
- [ ] Protected secrets and sensitive data across configs, logs, and artifacts.

When runtimes, databases, and supporting services are pinned, verified, and recorded consistently, teams can recreate test environments and distinguish product defects from execution condition failures. This forms the foundation for trustworthy test outcomes, evidence-backed defects, and comparable, traceable CI/CD runs.
