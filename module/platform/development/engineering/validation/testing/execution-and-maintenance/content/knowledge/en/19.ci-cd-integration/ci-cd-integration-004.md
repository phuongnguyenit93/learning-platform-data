# Preparing JDK, Dependencies, Environment, and Data on Runners

A runner is the machine or execution environment for a CI job. It checks out source code, installs or selects a JDK, downloads dependencies, starts required services, prepares data, runs tests, and stores evidence. If these steps are not clearly specified, the exact same commit can pass on a developer's machine yet fail on CI due to differences in JDK, dependencies, timezone, filesystem permissions, service versions, or baseline data.

A reliable runner must provision an environment from verifiable and repeatable configuration. The JDK must have the right version and role; dependencies must be pinned and verified; environment variables and secrets must be supplied under controlled access; databases, brokers, and dependent services must be ready before tests start; fixtures must be deterministic and isolated across jobs. Finally, the runner must collect logs and reports sufficient to explain the outcome.

This lesson focuses on pre-execution preparation in CI/CD. Its scope covers hosted and self-hosted runners, jobs running directly or in containers, JDKs, dependencies, environment configuration, services, test data, workspaces, and artifacts. Examples use Java and Gradle since the JDK is a central focus of this lesson; the same principles apply to Maven and other CI systems.

## Learning Outcomes

After this lesson, learners can:

- Describe runner preparation steps before executing tests.
- Distinguish hosted runners, self-hosted runners, and job containers.
- Select a JDK with the right version, vendor, architecture, and toolchain.
- Verify the JVM running the build versus the JDK used for compiling/testing.
- Manage dependencies, repositories, versions, lockfiles, and caches.
- Provision environment variables and secrets under the least-privilege principle.
- Start databases, brokers, and service containers with health checks.
- Create deterministic fixtures, job-isolated data, and safe cleanup.
- Standardize locale, timezone, encoding, filesystem, and network settings.
- Store logs, reports, and artifacts for failure traceability.
- Investigate discrepancies between developer workstations and CI runners.

## 1. The Runner Is Part of the Test Environment

A runner is not merely where a test command executes. It provides the operating system, CPU, memory, filesystem, network, runtime, build tools, and service access permissions. Any of these factors can affect test outcomes.

A pipeline should explicitly specify the required components:

| Component | Must Specify |
|---|---|
| Runner image | Operating system, image version, CPU architecture |
| JDK | Version, vendor/distribution, architecture, path |
| Build tool | Gradle/Maven version and wrapper |
| Dependencies | Repositories, versions, lock/verification, credentials |
| Environment | Profile, locale, timezone, encoding, endpoints |
| Services | Database, broker, cache, mock servers, and versions |
| Test data | Fixtures, seeds, namespaces, migrations, and cleanup |
| Workspace | Path, write permissions, disk space, and cleanup policy |
| Evidence | Logs, test reports, screenshots, traces, and artifacts |

### 1.1. Hosted Runners vs. Self-Hosted Runners

Hosted runners are typically provisioned by the CI provider for a job and reclaimed afterward. Their advantages are a relatively clean environment, easy scaling, and no machine maintenance burden for the team. However, images may be updated on the provider's schedule; labels like `latest` can point to newer images over time.

Self-hosted runners are managed by the organization. They are useful when specialized hardware, internal network access, licenses, or dedicated devices are required. The team must take responsibility for OS/JDK updates, security patches, disk space, workspace cleanup, secret management, and preventing previous job data from leaking into subsequent jobs.

| Criterion | Hosted Runner | Self-Hosted Runner |
|---|---|---|
| Lifecycle | Typically short-lived and provisioned per job | May persist long-term |
| OS/JDK maintenance | Provider manages most of the image | Operations team manages it |
| Leftover state | Lower if the runner is truly ephemeral | Risk of stale caches, files, and processes |
| Internal network | Depends on service configuration | Can access private networks |
| Control | Constrained by the platform | More flexible, higher operational responsibility |
| Key risks | Image drift and quotas | Drift, leftover data, and host security |

### 1.2. Ephemeral vs. Persistent Runners

Ephemeral runners are created for a single job or execution run and then discarded. This model favors reproducibility because each new job starts from a cleaner state.

Persistent runners are reused. They may retain background processes, temporary files, workspaces, credential helpers, Docker containers, caches, or system configurations from prior jobs. When using persistent runners, establish an explicit reset procedure:

- Clean the workspace scoped to the job's directory.
- Stop processes and containers created by the job.
- Delete test data under the completed run's namespace.
- Remove temporary credentials and secret files.
- Check disk space and old logs.
- Update OS/JDK on a controlled schedule.
- Never allow untrusted jobs to run with access to other jobs' data.

Do not assume a persistent runner has the state of a fresh machine just because CI checked out a new commit.

### 1.3. Pinning the Runner Environment

If a pipeline uses auto-updating runner images or labels, the same workflow can run on different images over time. When high reproducibility is required, pin the image to a specific version—such as a versioned OS label rather than `latest`. For containers, pin the image by specific tag or digest if your image update workflow supports it.

Pinning images reduces unintended changes but does not eliminate the need for security updates. Maintain an image upgrade cadence, run verification tests, and update versions deliberately.

## 2. Preparing and Verifying the JDK

The JDK is a critical part of the Java environment contract. The exact same source code can compile, run tests, or handle Unicode/timezones differently depending on JDK version, vendor, architecture, and JVM options.

### 2.1. Choosing the JDK Version

Start from project requirements:

- Minimum Java version used by the source code.
- JDK versions supported by CI and production environments.
- Versions used to compile, test, and run the build tool.
- Versions required by libraries or plugins.
- Whether a test matrix across multiple JDKs is needed.

If the application supports multiple Java versions, run tests across a JDK matrix. However, designate one standard version for primary builds and clearly distinguish supplementary compatibility jobs.

### 2.2. Distinguishing JAVA_HOME, PATH, and Toolchain

`JAVA_HOME` typically points to the JDK selected for a process or build tool. `PATH` determines which `java` executable is found first. These two values may not point to the same JDK.

Gradle can also run on one JVM while using a different Java toolchain to compile or test. Therefore, simply running `java -version` does not prove that tests are running on the intended JDK.

Useful verification commands:

~~~bash
java -version
javac -version
echo "$JAVA_HOME"
./gradlew --version
~~~

On Windows PowerShell, you can use:

~~~powershell
java -version
javac -version
$env:JAVA_HOME
.\gradlew.bat --version
~~~

Gradle version output shows the JVM running Gradle itself. To confirm the compiler/test JVM, check the toolchain configuration and corresponding task logs.

### 2.3. Declaring a Java Toolchain in Gradle

Declaring a toolchain lets the build require a specific Java version instead of relying on the runner's default JDK:

~~~kotlin
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
~~~

If you need to pin the vendor or implementation, configure them according to project needs and Gradle version. The runner must have the appropriate JDK installed or a trusted provisioning resolver configured. Do not assume the toolchain will auto-download JDKs unless the project has configured a resolver and suitable network access.

Toolchains can be used for compiling and testing. Inspect specific tasks if the project overrides launchers or configures integration tests separately.

### 2.4. Pinning the JVM Running Gradle

The Gradle Wrapper pins the Gradle version, while the JVM running Gradle still depends on environment and configuration. You can control it via `JAVA_HOME`, runner setup, or `org.gradle.java.home` when strictly necessary.

Do not hardcode absolute personal-machine JDK paths into project files. In CI, set `JAVA_HOME` via the JDK setup step or use a portable toolchain across runners.

### 2.5. Vendor, Architecture, and JVM Options

JDK distributions generally conform to the Java specification but can differ in security updates, CA certificates, crypto providers, fonts, or platform support. If the product depends on a specific vendor, test on that exact vendor.

Verify JVM architecture and OS when native libraries are involved:

~~~java
System.out.println(System.getProperty("os.name"));
System.out.println(System.getProperty("os.arch"));
System.out.println(System.getProperty("java.vendor"));
System.out.println(System.getProperty("java.version"));
~~~

Do not leave `JAVA_TOOL_OPTIONS`, `_JAVA_OPTIONS`, or `GRADLE_OPTS` set unintentionally on self-hosted runners. These variables can inject JVM arguments not visible directly in the pipeline definition. When needed, log non-sensitive options for diagnostics while avoiding printing secrets.

## 3. Preparing Build Tools and Dependencies

Builds must use the exact build tool and dependency versions specified. If dependencies can float over time, the same commit can download different versions and yield different results.

### 3.1. Using the Gradle Wrapper or Maven Wrapper

Gradle Wrapper:

~~~bash
./gradlew --version
./gradlew clean test
~~~

Maven Wrapper:

~~~bash
./mvnw --version
./mvnw -B verify
~~~

Wrappers keep the build tool version under project control. CI should invoke the wrapper committed alongside the source rather than an unpinned pre-installed Gradle or Maven on the runner.

On Windows, use `gradlew.bat` or `mvnw.cmd`. Ensure wrapper scripts retain executable permissions on Unix runners and that required wrapper JAR/properties files are committed and verified for integrity per project policy.

### 3.2. Pinning Dependency Versions

Avoid declaring dependencies with dynamic versions such as `latest` or overly broad version ranges in critical test builds. Use exact versions or centralized version management.

With Gradle, you can use:

- Version catalogs to manage versions in one place.
- Dependency locking to record resolved versions.
- Dependency verification to check checksums or signatures per configuration.
- Repository allowlists or content filters to control download sources.

With Maven, use exact versions, `dependencyManagement`, `pluginManagement`, and the Maven Wrapper. Maven does not provide core dependency locking equivalent to Gradle in the same way; if reproducible dependency resolution is required, manage versions, repositories, plugins, and checksums according to project policy.

### 3.3. Repositories and Credentials

Runners may need access to Maven Central, Gradle Plugin Portal, or internal repositories. Prepare:

- Environment-appropriate repository URLs.
- Proxies or mirrors if required by the organization's network.
- Read-only credentials scoped only to necessary artifacts.
- CA certificates and truststores if repositories use internal TLS.
- Timeout/retry policies for dependency downloads.

Never place tokens or passwords directly in `build.gradle`, `pom.xml`, logged command lines, or committed files. Use the CI secret store and environment variables or supported credential providers.

### 3.4. Caching Dependencies

Caching reduces dependency download times but must never become the single source of truth. Cache keys should reflect factors that alter dependencies or compatibility, such as:

- Operating system and architecture.
- Relevant JDK or toolchain.
- Gradle/Maven wrapper version.
- Lockfiles, version catalogs, or build files.
- Repository/verification configuration files.

Do not share writable caches across untrusted jobs if malicious or corrupted artifacts could be injected. Avoid caching build outputs, reports, test databases, or runtime data as if they were immutable dependencies.

A pipeline must be able to build from an empty cache. Periodically running a cold-cache job helps uncover missing dependencies, unreachable repositories, or builds relying on stale machine state.

### 3.5. Offline Builds and Dependency Mirrors

Do not enable offline mode by default on runners unless dependencies are fully provisioned. If the organization must build in restricted networks, maintain a controlled mirror or repository proxy and verify that all dependencies and plugins are present.

Caches and mirrors serve different roles: caches speed up jobs; mirrors provide a governed artifact source. Always know where dependencies come from and which versions/checksums were used.

## 4. Environment Variables and Runtime Configuration

Tests often read configuration from environment variables, system properties, or config files. Runners must supply the right values before the build process starts.

### 4.1. Separating Configuration by Environment

Common values requiring configuration:

| Group | Examples |
|---|---|
| Profile | `test`, `ci`, `integration` |
| Database | JDBC URL, schema, username |
| Messaging | Broker URL, topic/queue |
| Service endpoints | Base URL of API or mock server |
| Locale/timezone | `vi-VN`, `UTC` |
| Encoding | `UTF-8` |
| Feature flags | Toggle features during tests |
| Timeouts | Connect timeout, read timeout, test deadline |
| Namespace | Run ID, worker ID, shard ID |

Do not use production configuration for routine test runs. The CI profile should explicitly specify test services, data, and required feature flags.

### 4.2. Standardizing Locale, Timezone, and Encoding

Locale differences can alter number formatting, dates, decimal separators, and string sorting. Default timezones can shift dates or timestamps. Different default encodings can corrupt non-ASCII files such as Vietnamese text.

A commonly used setup:

~~~bash
export TZ=UTC
export LANG=C.UTF-8
export LC_ALL=C.UTF-8
export JAVA_TOOL_OPTIONS="-Dfile.encoding=UTF-8 -Duser.timezone=UTC"
~~~

Not all Linux images configure the `C.UTF-8` locale identically; verify actual locales on the runner. On Windows, environment and locale configuration differ from Linux. Applications should pass timezone/locale explicitly when business logic depends on them, rather than relying on host defaults.

### 4.3. Profiles and Test Configuration

Set profiles explicitly, such as `SPRING_PROFILES_ACTIVE=ci` or `APP_ENV=ci`, according to the project framework. Do not let the application infer its environment from a hostname or a leftover file on the runner.

Verify loaded config with a smoke check that does not print credentials. If a mandatory variable is missing, fail fast with the missing variable or config name rather than letting business tests fail obscurely later.

### 4.4. Secrets and Least Privilege

Secrets may include database passwords, repository tokens, sandbox API keys, or artifact signing credentials. Apply these practices:

- Retrieve secrets from the CI secret store; never commit them to the repository.
- Grant secrets only to jobs that need them.
- Use short-lived credentials or OIDC when supported by the service.
- Do not pass secrets via command-line arguments that may appear in process lists.
- Do not echo the environment or dump full configuration to logs.
- Redact/mask secrets in exceptions and reports.
- Rotate credentials and revoke them when no longer needed.
- Never supply production secrets to jobs running untrusted code.

Pull requests from forks or untrusted source code must run without sensitive secrets. If integration tests require credentials, use an approval workflow or a tightly scoped sandbox environment.

### 4.5. Preventing Implicit Environment Variables from Affecting Tests

Variables like `HOME`, `PATH`, `JAVA_HOME`, `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY`, `GRADLE_USER_HOME`, and `TMPDIR` can influence builds. Windows has its own variables and path conventions.

When investigating failures, log non-sensitive values that affect behavior. Never dump all environment variables, as they may contain tokens, passwords, or internal details.

## 5. Starting Dependent Services

Integration tests may require a database, Redis, Kafka, RabbitMQ, Elasticsearch, mock server, or internal service. Starting the container is not enough; tests must wait until the service is genuinely ready to accept connections.

### 5.1. Pinning Service Images and Configuration

Declare exact versions for service images, such as PostgreSQL 16.x or Redis 7.x matching what the project has tested. Avoid the `latest` tag in pipelines requiring reproducibility because image contents can change.

Prepare:

- Image and version.
- Ports and network aliases.
- Initialization environment variables.
- Volumes if data persistence is needed.
- Health check or readiness probe.
- CPU/memory limits.
- Post-job cleanup policy.

If tests run inside a job container, the hostname to reach a service container may be its service alias rather than `localhost`. If tests run directly on the runner host, published ports may allow access via `localhost`. Verify your CI platform's network mode.

### 5.2. Readiness Checks Instead of Fixed Sleeps

Do not rely on `sleep 10` as the sole way to wait for a database. Fast machines wait unnecessarily; slow machines may still not be ready.

Use health checks or protocol-level readiness commands:

~~~bash
until pg_isready -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER"; do
  sleep 1
done
~~~

The command above waits until PostgreSQL accepts connections. Afterward, still verify that the database/schema, credentials, and migrations are ready.

Health checks should have an overall timeout. If exceeded, fail the job and retain service logs to diagnose why.

### 5.3. Migrations and Schema

A database service may accept connections before schemas are created. The pipeline should:

1. Start the database.
2. Wait for readiness.
3. Create an isolated database/schema or namespace.
4. Run migrations using the exact application version.
5. Load required fixtures.
6. Run tests.
7. Collect evidence.
8. Clean up the namespace or remove the container.

If a test specifically verifies migrations, do not pre-run migrations in a way that removes the ability to test the initial state. Create a separate empty database for migration tests.

### 5.4. Service Containers and Testcontainers

You can use CI-managed service containers or launch dependencies via Testcontainers. Service containers fit well when the pipeline explicitly manages lifecycles and networking. Testcontainers is useful when tests self-declare image/version and service lifecycles close to the test suite.

When using Testcontainers, the runner needs a Docker daemon or compatible runtime, socket permissions, and proper networking. Self-hosted runners must clean up containers and volumes after jobs and avoid insecurely sharing the Docker daemon across untrusted jobs.

Never start two databases sharing the same name or fixed port when tests run in parallel. Use dynamic ports, separate containers, or isolated namespaces.

### 5.5. External Non-Container Services

If tests call a sandbox or staging service, verify endpoints, DNS, firewalls, certificates, rate limits, and quotas before running. External services may suffer outages or have data modified outside the runner's control.

Tests should distinguish product defects from external environment errors. Log logical endpoints, request IDs, and connection errors without logging secrets or sensitive payloads.

## 6. Preparing Test Data

Test data defines what scenario a test is verifying. Even a clean runner can produce flaky results if it uses unseeded random data, shared data, or leftover records.

### 6.1. Deterministic Fixtures

Fixtures should:

- Have clear structure and business meaning.
- Use fixed values for fields that affect assertions.
- Have dedicated IDs or namespaces.
- Declare necessary relationships and constraints.
- Be versioned alongside tests or generated by versioned scripts.
- Be idempotently reloadable or resettable.

Avoid picking an arbitrary "first record" from a shared database or relying on data created by another test. Each test must create or load the exact data it requires.

### 6.2. Seeds and Random Data

Randomness helps broaden coverage, but it must be reproducible. Record the seed for every run and include it in logs/reports. When a failure occurs, you can re-run with the same seed.

Do not use current wall-clock time as reference data if assertions depend on timestamps. Inject a `Clock` or freeze timestamps. If random IDs are needed, record them in evidence and ensure they cannot collide.

### 6.3. Namespacing by Run, Worker, and Shard

When multiple jobs or shards share a database, namespace by run ID and worker/shard ID:

~~~text
ci_<run-id>_<shard-id>
~~~

Namespaces can be databases, schemas, tenants, key prefixes, queues, or directories. Ensure names comply with service character limits and contain no sensitive data.

Each test should use distinct IDs within its namespace. Avoid truncating entire tables or deleting all records with `status=test` if the environment is shared across jobs.

### 6.4. Loading Data in Dependency Order

Fixtures must respect foreign keys and domain relationships. Typically create parent records before children; during cleanup, delete children before parents or use transactions/cascades per policy.

If data ordering matters, declare explicit ordering in fixtures or queries. Never rely on insertion order or default database return order.

### 6.5. Sensitive Data

Do not copy production data containing personal information or secrets onto runners merely for test convenience. Use synthetic, anonymized, or policy-compliant transformed data. Verify that artifacts and logs do not accidentally contain sensitive data.

If large-scale data testing is required, generate synthetic datasets with realistic scale and distributions. Record the generator version or seed for reproducibility.

### 6.6. Cleanup and Leftover Data

Cleanup must be scoped strictly to resources belonging to the current run. Use namespaces and owner tags to avoid deleting another job's data. On self-hosted runners, run an expiration cleanup task even when jobs are cancelled abruptly.

Do not rely solely on in-test teardown, because processes can be killed before teardown runs. Use TTLs, scheduled cleanup, or orphan-resource janitor jobs.

## 7. Workspace, Filesystem, and Permissions

Builds and tests write files to the workspace, temp directories, Gradle caches, Maven local repositories, reports, and artifact staging paths. Filesystem differences can cause tests to pass on one machine and fail on another.

Verify:

- Does the runner have sufficient disk space and inodes?
- Does the job user have read/write permissions for the right directories?
- Do paths contain spaces or Unicode characters?
- Are there case-sensitivity assumptions?
- Do scripts assume Windows or Unix path separators?
- Do files use CRLF or LF line endings?
- Are symlinks supported and compliant with policy?
- Is a dedicated temp directory created per job?

Do not hardcode personal machine paths. Use workspace paths, temp directories, and CI variables provided by the platform.

### 7.1. File Permissions and Scripts

On Linux/macOS, scripts may require the executable bit. On Windows, commands and quoting follow different rules. Pipelines should invoke wrappers or scripts suited to the active shell.

Do not assume Unix shell commands will run in PowerShell. If a project supports multiple OSes, split scripts per platform or use cross-platform tools.

### 7.2. Clean Workspaces

On persistent runners, a clean checkout does not necessarily delete files outside the repository. Create a dedicated workspace per job or delete only the job's own build/temp directories before running. Never delete shared paths while other jobs may be using them.

Do not wipe the entire Gradle/Maven cache on every job unnecessarily; dependency caches may be retained per policy. Distinguish downloaded dependency caches from build outputs and runtime data.

## 8. Network, Proxy, and Certificates

Runners may need to reach package repositories, container registries, databases, sandbox APIs, or internal services. DNS, proxy, TLS, and firewall failures are frequently mistaken for test failures.

Before running the suite:

- Verify DNS resolution for required hosts.
- Check routing and firewalls from the job's actual network namespace.
- Configure `HTTP_PROXY`/`HTTPS_PROXY`/`NO_PROXY` per environment.
- Install internal CA certificates according to policy.
- Verify system clock accuracy so TLS certificate validation succeeds.
- Check repository/API rate limits and quotas.
- Set explicit connection and response timeouts.

Never disable TLS verification just to make a pipeline pass. If the truststore lacks a CA, install the valid CA or configure a job-specific truststore.

If a service container is only reachable inside the job's network, do not test the endpoint from a different host and assume the test runner can connect.

## 9. Running a Smoke Check Before the Test Suite

Short pre-flight checks fail fast if the runner lacks prerequisites:

1. Print non-sensitive OS, architecture, and JDK versions.
2. Confirm the wrapper and build tool execute properly.
3. Resolve dependencies or run the compile task.
4. Verify the environment profile is loaded.
5. Wait for service health checks.
6. Test database connectivity and confirm schema state.
7. Create and delete a file in the workspace/temp directory.
8. Verify access to the test data namespace.

Example commands for Java/Gradle:

~~~bash
java -version
./gradlew --version
./gradlew clean testClasses
~~~

Smoke checks should be fast and leave no hard-to-clean side effects. If testing database access, use a temporary namespace and delete that exact namespace.

## 10. Example Java and Gradle CI Pipeline

The following example illustrates a GitHub Actions job using Ubuntu, JDK 21, the Gradle Wrapper, and a PostgreSQL service container. This is a reference template; secret names, variables, test tasks, and versions must be adapted to the project. Do not copy this template verbatim if your project uses a different runner, database, or JDK.

~~~yaml
name: Java tests

on:
  pull_request:
  push:
    branches: [main]

jobs:
  test:
    runs-on: ubuntu-24.04
    timeout-minutes: 25

    services:
      postgres:
        image: postgres:16
        env:
          POSTGRES_DB: app_test
          POSTGRES_USER: test_user
          POSTGRES_PASSWORD: test_password
        ports:
          - 5432:5432
        options: >-
          --health-cmd "pg_isready -U test_user -d app_test"
          --health-interval 5s
          --health-timeout 5s
          --health-retries 12

    env:
      SPRING_PROFILES_ACTIVE: ci
      DB_HOST: localhost
      DB_PORT: 5432
      DB_NAME: app_test
      DB_USER: test_user
      DB_PASSWORD: test_password
      TZ: UTC
      LANG: C.UTF-8

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Set up JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - name: Set up Gradle
        uses: gradle/actions/setup-gradle@v4

      - name: Verify toolchain
        run: |
          java -version
          ./gradlew --version

      - name: Compile test sources
        run: ./gradlew clean testClasses

      - name: Run tests
        run: ./gradlew test

      - name: Upload test reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: test-reports
          path: |
            **/build/reports/tests/**
            **/build/test-results/**
          if-no-files-found: warn
~~~

In this example, the PostgreSQL credentials apply only to an ephemeral test service. For shared environments or sensitive data, use a secret store and least-privilege permissions. Pin actions by commit SHA if your organization's supply chain policy requires it. Check compatibility between action versions and runner images during upgrades.

### 10.1. Jobs Running in Containers

If a job runs inside a container, service containers are typically reached via platform-assigned hostname aliases rather than `localhost`. The JDK, CA certificates, locale, shell, and build tools must be present inside the job image.

Build a versioned runner image, update it under change control, and test it before rollout. Avoid installing a slew of `latest` packages in every job if those versions affect test outcomes.

### 10.2. JDK Matrix

If the project supports multiple JDKs, use a matrix to run the same test suite across target versions. Distinguish the primary job using the standard version from compatibility jobs. Ensure dependencies, Gradle/Maven, and plugins are compatible across the entire matrix.

## 11. Collecting Reports and Artifacts

Runners should retain enough evidence for the team to understand which configuration the tests ran under and where failures occurred.

Artifacts typically include:

- JUnit XML or equivalent reports.
- Build logs and test logs.
- Screenshots, videos, or browser traces for UI tests.
- Container/service logs when health checks or integration tests fail.
- Lists of JDK, build tool, and service versions.
- Test seed, run ID, shard ID, and namespace.
- SQL migration version or schema version if applicable.
- Fixture manifest or list of input files.

Upload only necessary artifacts. Apply appropriate retention periods and strip secrets, tokens, passwords, personal data, or sensitive payloads before storing.

### 11.1. Uploading Even When Tests Fail

If the upload step only runs when the job succeeds, evidence from the most important failing runs is lost. Configure uploads with `always` or the platform equivalent, but upload only files actually produced and check for sensitive content.

### 11.2. Distinguishing Caches and Artifacts

Caches speed up subsequent runs and are typically meant for dependencies or regenerable data. Artifacts are outputs of a specific run—such as reports, logs, screenshots, or binaries—to be reviewed or passed to downstream jobs.

Do not use caches to store test evidence. Caches can be overwritten, expire, or lack clear linkage to a specific run.

## 12. Controlling Discrepancies Between Local and CI

When tests pass locally but fail on CI, compare environments layer by layer instead of changing multiple settings at once.

| Layer | Check |
|---|---|
| Source | Commit, submodules, generated sources, and line endings |
| Runner | OS image, architecture, user, shell |
| JDK | Version, vendor, `JAVA_HOME`, toolchain, and JVM options |
| Build | Wrapper version, plugin versions, task graph |
| Dependencies | Resolved versions, repositories, checksums, and caches |
| Environment | Profile, locale, timezone, encoding, env vars |
| Services | Image/version, readiness, networking, credentials |
| Data | Fixture version, seed, namespace, migrations |
| Concurrency | Parallelism, fork count, shared resources |
| Filesystem | Paths, permissions, case sensitivity, temp dir |

Gather comparison data from both environments. Avoid immediately raising timeouts or disabling parallelism before knowing the root cause; those changes may help isolate symptoms but must not become the final fix if the underlying defect remains.

## 13. Common Mistakes

- **Using the runner's default JDK:** the version can change when the image updates.
- **Checking only `java -version`:** the JVM running Gradle can differ from the toolchain used to compile/test.
- **Not using a wrapper:** builds depend on pre-installed host tool versions.
- **Using dynamic dependency versions:** the same commit can resolve different dependencies over time.
- **Treating the cache as the source of truth:** builds fail when starting from an empty cache.
- **Putting credentials in build files or logs:** secrets can leak via the repository or artifacts.
- **Starting a service and using a fixed sleep:** the service may still not be ready, or the job waits unnecessarily.
- **Using the `latest` image tag:** service versions change outside your control.
- **Sharing a database/schema across jobs:** one job's cleanup or fixtures corrupt another job.
- **Loading production data uncontrolled:** risks leaking personal data and creates security exposure.
- **Relying on leftover data on self-hosted runners:** results depend on previous jobs.
- **Not isolating namespaces per run/shard:** parallel tests overwrite each other's data.
- **Cleaning up all shared resources:** one job deletes another job's data.
- **Disabling TLS verification:** masks certificate errors and weakens security.
- **Uploading artifacts only on pass:** loses evidence of failed runs.
- **Printing the entire environment:** logs can expose secrets.
- **Not pinning runner images or lacking an update cadence:** environment drifts or misses security patches.
- **Testing only warm caches:** fails to detect missing dependencies when provisioning fresh environments.

## Runner Preparation Checklist

- [ ] Runner OS, image, architecture, and hosted/self-hosted type are specified.
- [ ] Runners have an appropriate lifecycle and cleanup procedure.
- [ ] JDK version/vendor/architecture match project requirements.
- [ ] `JAVA_HOME`, `PATH`, and Gradle/Maven JVMs are verified.
- [ ] Java toolchain for compile/test is declared and verified.
- [ ] Gradle Wrapper or Maven Wrapper is used.
- [ ] Dependencies and plugins use reproducible versions.
- [ ] Locking/verification or Maven version policies are applied appropriately.
- [ ] Repositories, proxies, CA certificates, and credentials are configured.
- [ ] Cache keys reflect OS, JDK, wrapper, and dependency definitions.
- [ ] Builds can run from an empty cache.
- [ ] Profile, locale, timezone, and encoding are explicitly set.
- [ ] Secrets come from the CI store, follow least privilege, and never appear in logs.
- [ ] Service images are pinned and have readiness/health checks.
- [ ] Database schemas and migrations are created per run/worker.
- [ ] Deterministic fixtures, seeds, and namespaces are recorded.
- [ ] Test data is not shared beyond allowed scopes.
- [ ] Cleanup deletes only the current run's resources and handles orphans.
- [ ] Workspace, temp paths, permissions, and disk space are verified.
- [ ] Network, DNS, proxy, TLS, and quotas are verified.
- [ ] Smoke checks run before the test suite.
- [ ] Test reports, logs, and artifacts are uploaded even on failure.
- [ ] Artifacts are scrubbed of secrets/sensitive data and have proper retention.
- [ ] CI records enough environment versions for traceability.

## Conclusion

Runner preparation is part of reproducible test design. Pinning the JDK and build tools, managing verified dependencies, provisioning scoped configuration and secrets, starting services with readiness checks, creating isolated fixtures, and controlling the workspace ensure the same commit runs consistently across runners. On self-hosted runners, pay special attention to leftover state and cleanup; on container runners, verify the JDK, networking, and service hostnames in the right namespace. Finally, store environment versions, seeds, reports, and sanitized logs so every CI result is explainable and traceable.
