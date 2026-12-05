# Organizing Separate Configurations for Development, Testing, and Deployment

## Lesson Objectives

A **Spring Data Couchbase** application can use the exact same Java codebase to run against Couchbase Docker on a developer machine, a dedicated integration-test cluster, and Couchbase Capella in staging/production. However, **connection paths, credentials, buckets, access permissions, sample data, and operational requirements differ**. Putting everything directly into a single `application.yml` makes it all too easy to connect to the wrong database or commit passwords to Git.

Within the **SPRING_DATA_COUCHBASE** module, configuration directly affects how you use **document mapping**, **CouchbaseRepository**, **CouchbaseTemplate**, **SQL++** queries, indexes, TTL, CAS, transactions, and reactive APIs. This lesson in the **Environment** chapter focuses on **how to organize configuration** and verify it across the development, testing, and deployment lifecycle—not on provisioning an entire Couchbase cluster from scratch.

After this lesson, you will be able to:

- Separate **shared configuration**, **Spring Profile configuration**, and **environment-supplied secrets**.
- Design `local`, `test`, `staging`, and `prod` profiles **without building four separate application artifacts**.
- Understand precedence across `application.yml`, `application-{profile}.yml`, environment variables, command-line args, and test configuration sources.
- Use Docker on a developer machine, an isolated integration-test environment, and Capella staging/production without leaking credentials.
- Prevent tests from accidentally accessing or writing to production data; separate unit tests, integration tests, and smoke tests.
- Distinguish **client configuration** from **Server provisioning** (buckets/scopes/collections/indexes/RBAC).
- Verify profiles, endpoints, permissions, data, and indexes before running or deploying the application.

> **Core principle:** One application artifact, with runtime configuration and permissions provisioned separately for each environment. **Profiles are not a security mechanism**: activating the `test` profile does not automatically block production connections if someone supplies the wrong endpoint or credentials.

## 1. Why Separate Environments?

```mermaid
flowchart LR
    SRC["One Spring Boot codebase"]
    BUILD["One versioned artifact<br/>JAR / container image"]
    SRC --> BUILD
    BUILD --> LOCAL["local<br/>Docker Couchbase"]
    BUILD --> TEST["test<br/>Isolated Couchbase"]
    BUILD --> STAGE["staging<br/>Capella staging"]
    BUILD --> PROD["prod<br/>Capella production"]
    C["Per-environment Config +<br/>Secrets + RBAC"]
    C --> LOCAL
    C --> TEST
    C --> STAGE
    C --> PROD
```

| Environment | Goal | Typical Couchbase | Permissions & Data | What Not to Do |
| --- | --- | --- | --- | --- |
| **local** | Rapid development, debugging repositories/templates | Couchbase Server in Docker, can be single-node | Small sample dataset, dedicated lab account | Use production credentials; expose admin ports to the Internet |
| **test** | Automated, repeatable integration testing | Testcontainers or dedicated cluster/bucket | Deterministic seed, dedicated resource names, controlled cleanup | Use a production bucket or share fixed keys across concurrent jobs |
| **staging** | Pre-production testing, migrations/indexes, smoke checks | Capella staging or dedicated self-managed cluster | Production-like RBAC, mock/anonymized data, staging secrets | Edit production indexes to fix staging; use unauthorized real customer data |
| **prod** | Serve real users with HA/monitoring requirements | Capella production or production Couchbase cluster | Secrets from vault, least privilege, backup/DR, observability | Hardcode secrets, auto-delete data, or embed bucket-reset scripts in runtime |

Distinguish two axes:

1. **Spring Profiles** govern application beans and properties (`local`, `test`, `staging`, `prod`).
2. **Couchbase deployment** is a live system with its own networking, users, buckets, scopes, collections, indexes, quotas, and permissions.

Changing `SPRING_PROFILES_ACTIVE` alone does not create a bucket, start the Index Service, or change RBAC on the cluster.

### 1.1. Values That Must Be Separated by Environment

| Config Group | How It Differs | How to Manage |
| --- | --- | --- |
| Connection string | `couchbase://127.0.0.1` on local host; `couchbase://couchbase` on Docker network; `couchbases://...` on Capella | Environment variables or runtime-mounted config/secrets |
| Username/password | Each environment uses its own account; prod never uses Administrator | Secret manager, never stored in the repo |
| Bucket | `training` in local, `it_orders_...` in test, separate staging/prod buckets | `CB_BUCKET_NAME` environment variable or provisioning config |
| Scope/collection | Usually keeps the same domain names, e.g. `commerce.orders`; changed if test isolation needs it | Intentional mapping config, never left on `_default` by accident |
| Indexes | May differ in replica count, partitions, and creation timing | Versioned migrations/provisioning; never created per request |
| TTL/durability/replicas | Lab can stay simple; prod must meet SLAs and topology | Server/collection/mutation policies aligned with infrastructure design |
| Scan consistency, timeouts | Depends on business requirements and environment latency | Measured/metric-backed settings; never inflate timeouts to hide bugs |
| Logs/health/metrics | Local can be verbose; prod restricts sensitive data | Dedicated logging/Actuator and observability config |

## 2. Recommended File Layout in a Spring Boot Project

In the learner's **application project**, organize as:

```text
order-service/
├── build.gradle                        # Spring Boot plugin and BOM
├── gradlew
├── gradlew.bat
├── src/
│   ├── main/
│   │   ├── java/...                    # entities, repositories, services, config
│   │   └── resources/
│   │       ├── application.yml         # SHARED config, no secrets
│   │       ├── application-local.yml   # safe defaults for local lab
│   │       ├── application-staging.yml # non-secret staging overlay
│   │       └── application-prod.yml    # non-secret prod overlay
│   └── test/
│       ├── java/...                    # unit + integration tests
│       └── resources/
│           └── application-test.yml    # only active when test profile is enabled
├── deploy/                             # manifests/Helm/IaC if applicable
└── .gitignore                          # exclude local secrets/.env from Git
```

It is **not mandatory** to have every file; what matters is a clear convention and never duplicating secret-bearing connection details across files. In many systems, staging/prod need only **one** shared `application.yml` while deployment environments inject `CB_*` entirely from outside. Profile-specific files should contain only **intentional differences**.

Spring Boot loads `application.yml` and `application-{profile}.yml` matching active profiles by default. Files under `src/test/resources` exist only on the test classpath and are not packaged as normal runtime resources.

## 3. Shared Configuration in `application.yml`

Example for an `order-service` application using Spring Data Couchbase:

```yaml
# src/main/resources/application.yml
spring:
  application:
    name: order-service
  couchbase:
    connection-string: ${CB_CONNECTION_STRING}
    username: ${CB_USERNAME}
    password: ${CB_PASSWORD}
  data:
    couchbase:
      bucket-name: ${CB_BUCKET_NAME}
```

**Explanation of keys:**

- `spring.couchbase.connection-string`: seed address for the Java SDK to bootstrap/discover the cluster. Do not confuse the seed address with all post-bootstrap nodes/ports.
- `spring.couchbase.username` and `password`: **data** credentials issued to the application, not a Capella Console admin account.
- `spring.data.couchbase.bucket-name`: bucket used by Spring Data Couchbase to create client factories/templates/repositories.
- `${CB_...}` is Spring's placeholder syntax: reads from the runtime environment; if missing with no valid override, config depending on it cannot start. **Never add default passwords like `:admin123`**.

**Why not set `spring.profiles.active: local` in the shared file?** A shared config packaged inside the JAR could accidentally activate the local profile in staging/prod if a deployer forgets to override it. In this lesson, profiles must be chosen **externally** via environment variables, launch arguments, or `@ActiveProfiles` in tests.

> `spring.couchbase.*` and `spring.data.couchbase.bucket-name` are **real properties supported by Spring Boot**. That does not mean Spring Boot automatically reads arbitrary keys like `app.orders.collection`: those only take effect if your code binds them with `@ConfigurationProperties` or a similar binding mechanism.

### 3.1. Where Are Scope and Collection Managed?

In many applications, domain names **stay the same across environments**:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("commerce")
@Collection("orders")
public class Order {
    @Id
    private String id;
    private String status;

    public Order() {}
    public Order(String id, String status) {
        this.id = id;
        this.status = status;
    }
    public String getId() { return id; }
    public String getStatus() { return status; }
}
```

If local/test/staging/prod all have scope `commerce` and collection `orders` **inside separate buckets**, you only need to change `CB_BUCKET_NAME` without duplicating four entity classes.

If scope/collection names truly **must differ by environment**, use a mapping/configuration mechanism supported by your running Spring Data Couchbase version—such as explicit scope/collection selection in repository/`CouchbaseTemplate` configuration. Do not assume adding `app.couchbase.scope` in YAML automatically alters `@Scope("commerce")`. In production design, keeping collection names stable reduces configuration drift.

## 4. Dedicated Configuration for Local: Docker

Create the file:

```yaml
# src/main/resources/application-local.yml
spring:
  config:
    activate:
      on-profile: local
  couchbase:
    connection-string: ${CB_CONNECTION_STRING:couchbase://127.0.0.1}
  data:
    couchbase:
      bucket-name: ${CB_BUCKET_NAME:training}
```

**Important point:** only the endpoint and bucket have convenient lab defaults; `CB_USERNAME` and `CB_PASSWORD` are still **required** from the environment or another secret configuration. The `couchbase://127.0.0.1` default is only valid when Spring Boot runs **on the host machine** and the Couchbase container publishes the matching ports. If Spring Boot runs as a container on the same Docker Compose network, set `CB_CONNECTION_STRING=couchbase://couchbase` to match the service name.

To run the application from Bash/Linux/macOS:

```bash
export SPRING_PROFILES_ACTIVE=local
export CB_USERNAME=training-app
# Supply CB_PASSWORD via a secret manager or a method not logged in shell history.
./gradlew bootRun
```

On Windows PowerShell:

```powershell
$env:SPRING_PROFILES_ACTIVE = "local"
$env:CB_USERNAME = "training-app"
# Configure CB_PASSWORD securely via environment/IDE before running.
.\gradlew.bat bootRun
```

Never commit commands containing real passwords into READMEs, shell scripts, or examples. Alternatively, you can run:

```bash
./gradlew bootRun --args='--spring.profiles.active=local'
```

This is an **alternative** when learners prefer not to export the profile; secrets must still be supplied. For containerized local setups, avoid starting a second Couchbase container while ports `8091/8093/11210` are already occupied.

### 4.1. Docker Compose: Shared Network or Running on Host?

This Compose snippet **describes only the app** once the Couchbase service is already defined in the same project. `mycompany/order-service:dev` is an image **learners must build themselves**, not a prebuilt public image:

```yaml
services:
  app:
    image: mycompany/order-service:dev
    environment:
      SPRING_PROFILES_ACTIVE: local
      CB_CONNECTION_STRING: couchbase://couchbase
      CB_BUCKET_NAME: training
      CB_USERNAME: ${CB_USERNAME:?Set user outside Compose}
      CB_PASSWORD: ${CB_PASSWORD:?Set password outside Compose}
    depends_on:
      - couchbase
```

`depends_on` only controls startup order and **does not guarantee Couchbase has finished Setup New Cluster, bucket readiness, or online indexes**. The app needs bounded startup readiness/retry logic or a separate provisioning/check step.

**Security note:** Even when Compose reads passwords from the environment or `.env`, values can still show up in container/config inspection output readable by anyone with Docker privileges. `.env` is not a secret manager; add `.env` to `.gitignore` and use Docker secrets/Kubernetes Secrets/a secret manager when stronger security is needed. Avoid pasting `docker compose config` output into logs, as it can contain interpolated values.

## 5. Dedicated Configuration for Integration Testing

**Unit tests** can mock repositories and need no Couchbase connection. **Integration tests** must verify real behavior against a bucket/scope/collection/index and seed data; therefore they must use **isolated** resources and never touch production buckets.

### 5.1. Test Profile Reading Dedicated Variables

In `src/test/resources/application-test.yml`:

```yaml
spring:
  config:
    activate:
      on-profile: test
  couchbase:
    connection-string: ${CB_IT_CONNECTION_STRING}
    username: ${CB_IT_USERNAME}
    password: ${CB_IT_PASSWORD}
  data:
    couchbase:
      bucket-name: ${CB_IT_BUCKET_NAME}
```

**Why use the `CB_IT_*` prefix instead of reusing `CB_*`?** If a CI runner already holds deployment variables `CB_CONNECTION_STRING` and `CB_PASSWORD`, integration tests will not accidentally "inherit" them. When `CB_IT_*` is absent, the test must **FAIL before attempting any write**. This is only one risk-reduction layer; you still must separate accounts, networks, and buckets to **truly block production access**.

Example `@ActiveProfiles("test")` on a test class:

```java
package com.example.orders;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

import static org.junit.jupiter.api.Assertions.assertTrue;

@SpringBootTest
@ActiveProfiles("test")
class CouchbaseEnvironmentIT {

    @Value("${spring.data.couchbase.bucket-name}")
    String bucketName;

    @Test
    void neverUseAnUnscopedProductionBucket() {
        assertTrue(
            bucketName.startsWith("it_"),
            "Integration test must use an explicitly isolated it_* bucket"
        );
    }
}
```

**Limitation of this check:** an `it_*` bucket naming convention is not an infrastructure security control. Verify endpoints/users and **IAM/RBAC/network policies** so CI **cannot** access production. A test with a clean bucket name yet admin credentials pointing at production is still dangerous.

When the app uses `@Scope("commerce")` and `@Collection("orders")`, test setup must create **both of those resources** inside the `it_*` bucket. Setting `spring.data.couchbase.bucket-name` does not automatically create scopes, collections, or secondary indexes.

### 5.2. Seed Data, TTL, and Test State

Every integration test run needs clear rules:

- **Seed**: create keys within test scope, e.g. `order::it-1001`, using mock data only.
- **Idempotency**: provisioning scripts should be safe to re-run without overwriting documents outside the test run.
- **Isolation**: do not let parallel CI jobs share the same bucket + keys unless tests are explicitly concurrency-safe; prefer separate buckets/scopes/collections or per-run key prefixes.
- **Cleanup**: delete only test data created by that job; never call `Flush Bucket` or `DROP COLLECTION` on a shared cluster.
- **TTL**: expiry tests must explicitly set document/collection expiry per matching semantics; do not rely on assumed wall-clock timing.
- **CAS**: conflict tests need two CAS versions on the **same test key**, never modifying real orders.
- **SQL++**: create indexes before running derived queries; choose appropriate scan consistency when reading right after mutations.

**Transaction warning:** a single-node Couchbase container with replica = 0 does not represent HA/durability. Transaction/durable-write tests must have topology, metadata collection permissions, and Server/SDK versions supporting the tested feature.

### 5.3. Running Tests by Profile Without Polluting Other Tests

The command below is an example **for learners to run in their own project**:

```bash
./gradlew test --tests "com.example.orders.CouchbaseEnvironmentIT"
```

Because the test declares `@ActiveProfiles("test")`, Spring TestContext activates that profile by design. **Do not rely on `SPRING_PROFILES_ACTIVE=prod` on a CI runner to dictate test profiles**; `@ActiveProfiles` follows its own rules and is declared explicitly on the test. In pipelines, prefer separating **unit test jobs** from **integration test jobs**, and inject `CB_IT_*` only into jobs needing Couchbase.

In practice, create a dedicated Gradle task for integration tests or filter by JUnit `@Tag("integration")`. Exact options depend on your Gradle/JUnit/Boot versions; an `IT` class suffix alone **does not automatically** exclude tests from Gradle's `test` task.

## 6. Automation Option Using Testcontainers

Instead of a shared test cluster, you can let **Testcontainers spin up an ephemeral Couchbase instance per suite**. The goal is a **dynamically created container + bucket/credentials**, followed by programmatically provisioning scopes, collections, indexes, and required seed data.

### 6.1. Two Integration Approaches with Spring Boot

| Approach | Advantage | What to Watch |
| --- | --- | --- |
| Spring Boot Testcontainers **`@ServiceConnection`** | Boot receives `CouchbaseConnectionDetails` from the container without manually wiring each connection property. | Requires `spring-boot-testcontainers` and a supported `CouchbaseContainer` type; bucket/provisioning must still be configured. |
| **`@DynamicPropertySource`** | Supplies connection string, user/password, and bucket from the container via registry; flexible across versions/test layouts. | Keep test/container lifecycles aligned and ensure properties register before context startup. |

**Dependencies:** use the Testcontainers Couchbase module matching your BOM/version—for example, with Testcontainers **2.x**, `org.testcontainers:testcontainers-couchbase` and matching JUnit Jupiter modules. In some Testcontainers 1.x setups, artifact coordinates and package classes differ. **Do not pin a random version** while mixing APIs/packages from another major release; check [Testcontainers Couchbase Module](https://java.testcontainers.org/modules/databases/couchbase/).

In a Spring Boot project with a compatible BOM, an illustrative dependency block:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-couchbase'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.boot:spring-boot-testcontainers'
    // Module names and versions managed by your project's Testcontainers BOM/major line.
    testImplementation 'org.testcontainers:testcontainers-couchbase'
    testImplementation 'org.testcontainers:testcontainers-junit-jupiter'
}
```

The snippet above **assumes a Testcontainers 2.x BOM** is configured to manage versions. If dependencies fail to resolve, pick module names/BOM matching the right major version rather than rushing to hardcode versions on individual artifacts. For other Spring Boot releases, consult official version management docs.

### 6.2. Container Example with `@ServiceConnection`

This is the **container declaration** inside a JUnit test class using Testcontainers 2.x, once the project includes the dependencies above:

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.test.context.ActiveProfiles;
import org.testcontainers.couchbase.BucketDefinition;
import org.testcontainers.couchbase.CouchbaseContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
@SpringBootTest
@ActiveProfiles("testcontainers")
class CouchbaseContainerIT {

    @Container
    @ServiceConnection
    static final CouchbaseContainer couchbase =
        new CouchbaseContainer(
            DockerImageName.parse("couchbase/server:community-8.0.1")
        ).withBucket(new BucketDefinition("it_orders"));

    @Test
    void testWithProvisionedResources() {
        // Set up commerce.orders, seed data, and indexes via a separate
        // provisioning mechanism before running repository/query checks.
    }
}
```

Creating a bucket via `withBucket` **does not automatically** create scope `commerce`, collection `orders`, GSIs, fine-grained RBAC, or seed data. In the example, the test method does not yet contain business checks: add an idempotent provisioner, wait for indexes to become online, and then write assertions.

**Configuration note:** When using `@ServiceConnection`, connection details are supplied via `ConnectionDetails` and **take precedence over** standard connection properties. Therefore, do not write assertions checking `spring.couchbase.connection-string` assuming it is what the client actually uses. Inspect the live cluster and test bucket instead. Because the `test` profile in Section 5 requires `CB_IT_*`, this example intentionally uses a separate `testcontainers` profile. You can create `src/test/resources/application-testcontainers.yml`:

```yaml
spring:
  config:
    activate:
      on-profile: testcontainers
  couchbase:
    # Fallback values for config binding only.
    # @ServiceConnection must provide the real CouchbaseConnectionDetails.
    connection-string: couchbase://127.0.0.1
    username: unused-test-only
    password: unused-test-only
  data:
    couchbase:
      bucket-name: it_orders
```

The `unused-test-only` strings are **not** test cluster passwords, and must never be used to connect to production. If `@ServiceConnection` is not picked up, the test must FAIL rather than silently falling back to real credentials; check Boot/Testcontainers versions, `ConnectionDetails`, and the actual endpoint before performing writes. `CB_IT_CONNECTION_STRING` is not required on this branch because the container supplies connection details.

**Choose one test model at a time:** `application-test.yml` in Section 5 uses an **existing test cluster with `CB_IT_*`**, whereas `@ServiceConnection` here uses a **test-managed container**. Do not mix both without clearly defining the final configuration source.

### 6.3. With `@DynamicPropertySource`

If not using `@ServiceConnection`, you can supply dynamic properties from the container:

```java
@org.springframework.test.context.DynamicPropertySource
static void couchbaseProperties(
        org.springframework.test.context.DynamicPropertyRegistry registry) {
    registry.add("spring.couchbase.connection-string",
                 couchbase::getConnectionString);
    registry.add("spring.couchbase.username",
                 couchbase::getUsername);
    registry.add("spring.couchbase.password",
                 couchbase::getPassword);
    registry.add("spring.data.couchbase.bucket-name",
                 () -> "it_orders");
}
```

This is a **snippet** placed inside a test class that already declares the `couchbase` container, not a standalone Java file. `@DynamicPropertySource` has high precedence in Spring TestContext; it is handy when ports/credentials are only known after Testcontainers starts.

**Resources and speed:** Couchbase Server takes longer to start than an in-memory database. Do not use Testcontainers for every unit test; split suites by goal. When verifying multi-node durability, Capella TLS, or replicas/HA, use a matching test environment—a single-node Community container cannot substitute for that.

Sources: [Spring Boot — Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html), [Testcontainers — Couchbase](https://java.testcontainers.org/modules/databases/couchbase/), [Spring TestContext — `@ActiveProfiles`](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-activeprofiles.html).

## 7. Staging and Production: Same Code, Separate Secrets and Infrastructure

Suppose staging/production use **Couchbase Capella**. The connection string comes from **Connect → SDK**, typically starting with `couchbases://` (TLS). Cluster Access Credentials and IP allowlist/public egress/private networking must be provisioned in infrastructure, not by Spring Profiles.

### 7.1. Staging and Prod Profiles Describe Non-Secret Differences Only

Example `application-staging.yml`:

```yaml
spring:
  config:
    activate:
      on-profile: staging
  couchbase:
    env:
      timeouts:
        connect: ${CB_CONNECT_TIMEOUT:10s}
```

Example `application-prod.yml`:

```yaml
spring:
  config:
    activate:
      on-profile: prod
  couchbase:
    env:
      timeouts:
        connect: ${CB_CONNECT_TIMEOUT:10s}
```

`spring.couchbase.env.timeouts.connect` is a Spring Boot-supported property for tuning connect timeout. **10s is only an illustrative value**; measure and choose it based on your system's latency and SLOs. Avoid arbitrarily raising timeouts when the real cause is DNS, firewall, certificates, or roles.

**Staging and prod do not need different endpoints hardcoded in these two files.** Both inherit `application.yml` and receive `CB_CONNECTION_STRING/CB_USERNAME/CB_PASSWORD/CB_BUCKET_NAME` from two **independent** deployment environments. This lets you package one image for both environments and reduces the risk of committing sensitive hostnames/buckets or secrets to source control.

Example configuration table in the **orchestrator/secret manager**, not content to commit to Git:

| Key | Staging (Example) | Production (Example) |
| --- | --- | --- |
| `SPRING_PROFILES_ACTIVE` | `staging` | `prod` |
| `CB_CONNECTION_STRING` | Capella staging `couchbases://...` string | Capella production `couchbases://...` string |
| `CB_USERNAME` | Staging app user | Dedicated production app user |
| `CB_PASSWORD` | Staging secret | Dedicated production secret |
| `CB_BUCKET_NAME` | `orders_staging` | `orders_prod` |
| Network path | Staging allowed IP/private route | Production allowed IP/private route |

Never place production usernames/passwords in staging variables, and never grant one account permissions across both clusters. When multiple services share a cluster, each service should have its own user/roles scoped to its function.

### 7.2. Capella Connection Prerequisites

Before every deployment:

1. Verify the **actual endpoint** issued by Capella Console; never fabricate hostnames.
2. Use `couchbases://` and a Java SDK with a valid trust chain. Never disable certificate validation.
3. Verify DNS SRV and **IPv4** from the **application runtime environment**; avoid relying on results from a personal laptop.
4. Public endpoints require the public egress/NAT IP in **Allowed IP Addresses** with Active status; or configure private connectivity per the documentation.
5. Issue dedicated **Cluster Access Credentials**; never use a Capella Console account as a data user.
6. Verify bucket/scope/collection, Data/Query/Index, online indexes, and RBAC before accepting traffic.

Sources: [Capella — Connect to Your Cluster](https://docs.couchbase.com/cloud/get-started/connect.html), [Capella — Allowed IP Addresses](https://docs.couchbase.com/cloud/clusters/allow-ip-address.html).

### 7.3. Docker/Kubernetes/CI: Why Never Bake Secrets Into Images?

Images/JARs are **built once** and run across multiple environments. If a password lives inside `application-prod.yml` in the JAR or in a build-time Docker `ARG`/`ENV`, it can leak via image layers/history, registries, logs, or build artifacts. Instead, inject secrets when **starting the container/pod** via a secret manager; restrict secret read access and rotate keys regularly.

One way to mount secrets as **mounted files** in Kubernetes is a config tree. For example, a secret volume contains:

```text
/run/secrets/
  spring.couchbase.username
  spring.couchbase.password
```

In an **alternative configuration approach for containers with mounted secrets**, import:

```yaml
spring:
  config:
    import: "configtree:/run/secrets/"
```

Spring Boot maps filenames to property names, such as `spring.couchbase.password`. This acts as an alternative or override following property source precedence; **you do not necessarily need both `CB_PASSWORD` and a mounted secret for the same value**. For production, omit `optional:` if a **missing secret should fail startup**. Check file permissions, lifetimes, reload/rotation semantics, and interaction with `application.yml` to avoid unexpected overrides.

> `configtree:` is **Spring Boot** syntax, not a Couchbase-specific feature. Never place secret trees inside Git-synced folders or public volumes.

## 8. Understanding Configuration Precedence and Avoiding Accidental Overrides

Spring Boot evaluates **PropertySource** layers in precedence order. Simplified for common sources:

```text
Lower
  application.yml inside JAR
  application-{profile}.yml inside JAR
  application.yml in external config location
  application-{profile}.yml outside JAR
  OS environment variables
  Java system properties (-D...)
  Command-line arguments (--...)
  Test properties / @DynamicPropertySource / @TestPropertySource (during tests)
Higher (subject to source-specific rules)
```

This is a **simplified** model. Spring Boot documentation also covers default properties, JNDI, `SPRING_APPLICATION_JSON`, and special sources; `spring.config.import` placement, profile groups, and test overrides have detailed rules. Consult [Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html) for complex cases.

### 8.1. Example: Who Wins?

Suppose:

- `application.yml` sets `spring.data.couchbase.bucket-name: ${CB_BUCKET_NAME}`.
- `application-local.yml` overrides with `${CB_BUCKET_NAME:training}`.
- The environment sets `CB_BUCKET_NAME=training_alternate`.

Locally, the app uses bucket `training_alternate` because the **environment variable value** resolves inside the placeholder. However, if you pass:

```bash
java -jar order-service.jar --spring.profiles.active=local --spring.data.couchbase.bucket-name=manual_override
```

Then the **command-line argument** takes precedence over file config and selects `manual_override`. This is handy when debugging, yet **dangerous if a pipeline injects unintended arguments**.

### 8.2. Two Common Profile Mistakes

**Mistake 1 — Enabling conflicting profiles simultaneously.**

`SPRING_PROFILES_ACTIVE=local,prod` allows both profile files to load; for the same property, profile order and config location determine the winner. Never rely on "last profile wins" as a safety boundary. In pipelines, allow only **one environment profile** from `local/test/staging/prod`; any extra functional profile must not carry conflicting endpoints/secrets.

**Mistake 2 — Putting `spring.profiles.active` inside a profile-specific file.**

Spring Boot specifies that `spring.profiles.active` and `spring.profiles.default` **must not appear in YAML documents activated by `spring.config.activate.on-profile`** or inside `application-{profile}.yml`. Choose profiles from the environment, command line, or non-profile config. This is a configuration error, not a Couchbase bug.

### 8.3. Multi-Document YAML Configuration

Spring Boot allows a single `application.yml` with documents separated by `---`; a subsequent document can have:

```yaml
spring:
  config:
    activate:
      on-profile: local
  couchbase:
    connection-string: couchbase://127.0.0.1
```

The snippet above is **one profile-specific document**, for illustration only. In multi-environment projects, separate `application-local.yml` files are usually easier to read and review. **Do not** place `spring.profiles.active` inside an activated document, and never copy real passwords across documents.

## 9. Server Configuration and Client Configuration Are Separate Responsibilities

A common architectural mistake is assuming editing `application-prod.yml` automatically adjusts Couchbase Server. In reality:

| What Needs Preparation | Where Does It Live? | Who Should Perform It? |
| --- | --- | --- |
| Connection string, username, password, bucket name | Spring Boot runtime config | Deployment/secret manager |
| Bucket, scope, collection | Couchbase Server/Capella | IaC/provisioning or admin, before the app serves traffic |
| Data Reader/Writer, Query Select, Transaction metadata permissions | Couchbase RBAC | Security/provisioning matching edition and business needs |
| Secondary indexes for `findByStatus`/`@Query` | Couchbase Index Service | Migration/provisioner authorized to create indexes |
| Bucket/collection Max TTL | Server schema | Provisioning and data retention policy |
| Per-document expiry | Mutation option in SDK/Spring Data | Business logic where required |
| CAS/`@Version` | Document metadata/version | SDK, entity mapping, and concurrency logic |
| Durability, replicas, multi-node topology | Server cluster and operation options | Infrastructure + data architecture |
| Scan consistency, timeouts, retries | SDK/Spring Data and business ops | App code/config backed by measurements |
| Backup/restore, HA/DR | Operations platform | DevOps/SRE/DBA |

**Permissions by edition:** Self-managed Couchbase Community Edition may allow only a limited role set; scope/collection-scoped Data Reader/Writer and Query Select roles **typically require Enterprise/Capella**. Across different editions, do not expect identical RBAC; verify docs and actual roles before marking integration tests authorized.

**Index consistency:** A successful KV write does not always make the mutation immediately visible to secondary-index queries. When read-your-own-write is required, configure scan consistency supported by your version/API (e.g., `REQUEST_PLUS` or mutation-token-based mechanisms) instead of adding fixed `sleep` calls in tests.

## 10. Separating Config and Permissions Across Sync, Reactive, and Advanced Features

`spring-boot-starter-data-couchbase` and `spring-boot-starter-data-couchbase-reactive` bring in different abstractions, yet both rely on the Couchbase SDK and cluster configuration. Do not create a `reactive` profile solely because the project uses `Mono`/`Flux`, unless the architecture genuinely requires different beans/config.

| Scenario | What the Environment Must Guarantee |
| --- | --- |
| `findById`/`save`/KV template | Data Service, right scope/collection, matching Data Reader/Writer |
| `findByStatus`/SQL++ template | Query Service, Query Select, matching index, and consistency |
| Key-based reactive repository | Same KV permissions and endpoints; add appropriate cancellation/backpressure tests |
| CAS/optimistic locking | `@Version`/CAS and conflict handling; test concurrent mutations on the same document |
| Session TTL | Bucket/collection policy, per-document expiry; tests with suitable clock/timing checks |
| Durable writes and transactions | Server/SDK support, replicas/quorum/topology, transaction metadata, timeouts, and required roles |

**Do not copy a single-node topology from local to prod.** A Docker lab with replica = 0 can run CRUD, yet proves nothing about fault tolerance or required durability. For transactions or durable writes, run a dedicated suite against a properly provisioned staging cluster.

## 11. Verifying Configuration Before Running or Deploying

### 11.1. GO/NO-GO Matrix

| Gate | Check | Expected |
| --- | --- | --- |
| **C0 — Profile** | Confirm exact active profile; no accidental `local+prod` | Single environment profile matching runtime |
| **C1 — Secret** | All variables/secrets supplied, no password logging; no default passwords | App authenticates with that environment's account |
| **C2 — Endpoint** | `couchbase://` local or `couchbases://` Capella; DNS/TLS/routing valid | SDK bootstraps without error |
| **C3 — Server** | Server version/edition, Data/Query/Index Services, quotas/topology meet needs | No blocking cluster warnings |
| **C4 — Keyspace** | Bucket/scope/collection exist, names do not target wrong environment | App user authorized on target keyspace |
| **C5 — Data/Index** | Isolated fixture, index online, query plan appropriate | KV + SQL++ tested on real paths |
| **C6 — Isolation** | Test jobs lack production secrets, network/RBAC restricted | Impossible to impact prod accidentally |
| **C7 — Advanced** | TTL/CAS/durability/transaction/reactive tests if used | Specialized gates PASS on matching topology |

Do not treat `SpringApplication.run` succeeding as proof of C5–C7. Repositories may not have executed any real queries yet during context startup.

### 11.2. Two Read-Only Checks

Once Spring Boot auto-configures `com.couchbase.client.java.Cluster`, a KV smoke test:

```java
var bucket = cluster.bucket(bucketName);
bucket.waitUntilReady(java.time.Duration.ofSeconds(30));
var orders = bucket.scope("commerce").collection("orders");

var result = orders.exists("order::demo-1001");
System.out.println("KV reachable, seed exists = " + result.exists());
```

**`exists = false`** is not necessarily a connection failure: the seed may simply not be loaded yet. For fixture-based tests, fail the seed step; for production deployments without demo keys, **never use a demo key as a liveness probe**.

Key-based SQL++ check, requiring Query Service and Query Select **without needing a secondary index**:

```java
var rows = cluster.query(
    "SELECT META(o).id AS docId, o.status " +
    "FROM `training`.`commerce`.`orders` AS o " +
    "USE KEYS $docKey",
    com.couchbase.client.java.query.QueryOptions.queryOptions()
        .parameters(
            com.couchbase.client.java.json.JsonObject.create()
                .put("docKey", "order::demo-1001")
        )
).rowsAsObject();

System.out.println("SQL++ rows = " + rows.size());
```

**Note:** the SQL++ string above intentionally uses the lab bucket `training`, not the `bucketName` variable. In staging/test/prod, use the **configured and verified target keyspace** rather than copying the lab query verbatim. If building SQL++ dynamically, never concatenate keyspace names directly from user input; use allowlisted/validated identifiers and pass filter values via query parameters.

### 11.3. Attribute and Index Check

With a properly authorized provisioning/test account:

```sql
SELECT name, state, bucket_id, scope_id, keyspace_id
FROM system:indexes
WHERE name = "idx_orders_status";

EXPLAIN
SELECT META(o).id, o.status
FROM `training`.`commerce`.`orders` AS o
WHERE o.status = "NEW";
```

This is a **lab `training`** query. In staging/prod, check indexes on the right bucket using an authorized observability account; the runtime user does not need read access to `system:indexes`. Avoid creating/dropping indexes on every app startup. If an index is not online yet, halt attribute-query integration tests before they generate a wave of failures.

### 11.4. Health, Logging, and Observability

| Check Type | Do | Avoid |
| --- | --- | --- |
| Liveness | Check whether the app process is still alive | Tying it to a heavy Couchbase query that restarts all pods whenever the DB slows down |
| Readiness | Evaluate minimal dependencies to accept requests | Writing/deleting data or scanning an entire bucket every few seconds |
| CI integration preflight | Deep checks: auth, keyspace, seed, indexes, permissions | Running against production due to a missing test environment |
| Logging | Log active profile, app name, version, error category, and correlation ID | Logging passwords, full secret env vars, tokens, or raw documents with sensitive data |

If using Spring Boot Actuator, inspect Couchbase health indicators for your Boot version and configuration; HTTP 200 on the health endpoint **does not automatically prove** Query Select permissions or online indexes. Tune health detail exposure in production to avoid leaking internal details.

## 12. Process for Promoting Configuration from Local to Staging/Prod

1. **Review code and dependencies:** using the same commit and artifact, verify Spring Boot BOM/Java SDK compatibility with the target Server/Capella.
2. **Provision resources** via IaC/migrations: create buckets, scopes, collections, roles, and indexes; verify quotas/replicas/TTL and index readiness.
3. **Supply endpoints and secrets** from staging runtime; configure Capella Allowed IP/private connectivity and TLS.
4. **Activate the staging profile** and run readiness and integration smoke checks on non-sensitive staging data.
5. **Evaluate schema/index changes** along with latency/consistency targets; avoid copy-pasting local settings directly into prod.
6. **Promote the exact artifact** to prod, supply separate **prod** secrets/endpoints, and never copy `.env` files from developer laptops.
7. **Deploy with observability**: follow your organization's rollout/canary process, monitor error rates/timeouts, and never run destructive migrations automatically on every app startup.
8. **Safe rollback:** rolling back code does not automatically roll back upgraded schemas/indexes/data formats. Maintain backward-compatible migrations, backups, and a dedicated recovery plan.

**Avoid "works on my machine":** local Docker may run single-node without TLS; Capella staging/prod uses TLS, DNS SRV, IP allowlists, multi-node clusters, and fine-grained RBAC. Document these differences in a **deployment contract** instead of hiding them in defaults.

## 13. Common Mistakes

| Symptom | Common Cause | How to Fix |
| --- | --- | --- |
| App runs with `application-local.yml` in production | Active profile hardcoded in shared config or entrypoint. | Never set `spring.profiles.active` in shared files; select profile from deployment and verify on startup. |
| Test profile still hits production bucket | Tests inherit `CB_*`/prod profile or unclear injected config. | Use `CB_IT_*` and isolated test accounts/networks/buckets; guard against prod resources. |
| Two profiles active at once, unexpected endpoint | Last-wins precedence across profiles/config files. | Allow only one environment profile; inspect effective config without printing secrets. |
| Capella TLS handshake fails | Used `couchbase://` instead of `couchbases://`, wrong DNS, or broken trust chain. | Copy endpoint from Capella Connect; check CA/TLS and DNS SRV. |
| Works on Docker host, app container fails to connect | `127.0.0.1` is the app container; post-bootstrap node addresses are unroutable. | Use Docker service DNS and verify network/alternate addresses. |
| Spring Boot reports missing `spring.couchbase.password` | Secret not supplied or mounted file/configtree misconfigured. | Check secret source and file permissions; never add default passwords to Git. |
| `@Scope("commerce")` still writes to another collection | Entity/repository mapping overridden elsewhere or targeting default collection. | Inspect annotations and actual SDK keyspace; do not change only the bucket name. |
| KV PASS, repository `findByStatus` FAIL | Missing Query Select, index offline, Query Service, or `_class` metadata mismatch. | Separate KV/SQL++ gates; inspect actual query and index. |
| Spring Boot `@SpringBootTest` PASS yet integration test FAIL | Context loading does not exercise data operations. | Test with app user, seed data, and live SQL++. |
| Testcontainers fails to create `commerce.orders` | Container creates cluster/bucket, not scope/collection. | Add idempotent keyspace/index provisioning and readiness wait. |
| Testcontainers module fails to resolve | Mixing coordinates/classes between Testcontainers 1.x and 2.x. | Check the BOM and artifacts/modules for the right major version. |
| Production logs expose `CB_PASSWORD` | Printing full env/Compose resolved config or unrestricted actuator env. | Redact, lock down endpoints/logs, and rotate any exposed secret. |
| CI runs integration tests before Couchbase is ready | Container start does not mean cluster/indexes are ready. | Wait for service/keyspace/index readiness with bounded retries. |
| Transaction/durability tests fail on local single node | Lacks replicas/quorum or matching transaction config. | Use a properly provisioned multi-node/staging cluster. |
| App queries right after KV write and misses record | Index consistency/scan lag, not necessarily a connection error. | Choose appropriate consistency; test exact semantics instead of `Thread.sleep`. |

## 14. Self-Assessment Exercises

### Exercise 1 — One Artifact, Four Environments

You have an `application.yml` hardcoding `couchbase://127.0.0.1`, username `Administrator`, and a plaintext password in Git. Propose a new structure.

**Suggested answer:** Use a base `application.yml` with `${CB_CONNECTION_STRING}`, `${CB_USERNAME}`, `${CB_PASSWORD}`, and `${CB_BUCKET_NAME}`; the `local` profile supplies non-secret defaults only for loopback/bucket; `test` uses `CB_IT_*`; staging/prod inject secrets at deployment. Revoke/rotate the password pushed to Git and scrub/mitigate secret exposure from history per organizational policy—amending only the latest commit **does not un-expose an already leaked secret**.

### Exercise 2 — Integration Test Using the Wrong Bucket

A CI runner has `CB_BUCKET_NAME=orders_prod`. A `@SpringBootTest` class uses `@ActiveProfiles("test")` without a test-specific file or bucket override. What can happen?

**Suggested answer:** The test could pick up the prod bucket from base config. Switch to `application-test.yml` requiring `CB_IT_BUCKET_NAME`, add an `it_*` guard, use CI credentials/networks blocked from production, check effective config, and always use mock fixtures.

### Exercise 3 — Staging Needs TLS While Local Does Not

Staging uses Capella; local uses Couchbase Server in Docker. Should you set `spring.couchbase.env.ssl.enabled: false` by default in `application.yml` and expect `couchbases://` to override it?

**Suggested answer:** Avoid setting a default SSL override that can conflict with Capella's scheme. Use `couchbase://` for the non-TLS local lab and `couchbases://` from Capella Console for staging/prod; if custom trust material is needed, configure it explicitly per profile/deployment and verify handshakes. Never disable certificate validation.

### Exercise 4 — Testcontainers Starts, Yet Repository Queries Fail

Testcontainers creates the `it_orders` bucket and Spring Boot injects `Cluster` fine, yet `findByStatus` reports a missing collection or missing index. What should be done?

**Suggested answer:** `withBucket` does not create `commerce.orders` or secondary indexes. Write an idempotent provisioner to create the scope/collection, wait for the online index, and seed data; then run assertions aligned with entity mapping/metadata.

### Exercise 5 — Prod Deployment Has Valid Config Yet Still Times Out

The app uses `couchbases://...`, valid credentials, and active profile `prod`, yet KV still times out. Can you conclude the Spring Profile is broken?

**Suggested answer:** Not yet. Check the public egress IP in Capella's allowlist, DNS SRV/IPv4 from runtime, private routes, TLS trust chain, node topology, ports/services, and SDK diagnostics before changing profile files.

### Exercise 6 — Why Not Create Indexes on Every Pod Startup?

An `order-service` has 20 pods; every pod tries to run `CREATE INDEX` if an index isn't found. What needs to change?

**Suggested answer:** Move index provisioning into a coordinated migration/IaC job with dedicated permissions, and wait for indexes to go online before rolling out. App runtime needs only data permissions and Query Select, never DDL rights. Avoid race conditions and unintended schema changes.

### Exercise 7 — Separating KV and SQL++ Tests

`findById` passes while `findByStatus` fails on Capella staging. Should you mark all connectivity as FAILED?

**Suggested answer:** Mark only **KV READY**; SQL++ needs Query Service, Query Select, indexes, and mapping metadata. Separate the gates, inspect error codes and query plans, and do not alter connection strings solely because a derived query failed.

## 15. Multi-Environment Readiness Checklist

- [ ] One codebase and one artifact can run `local`, `test`, `staging`, and `prod` via external configuration.
- [ ] `application.yml` holds only shared properties and placeholders; no secrets or hardcoded active profiles.
- [ ] `application-{profile}.yml` files are used intentionally with no conflicting profiles activated together.
- [ ] Local has endpoint/bucket defaults **for lab use only**, with uncommitted dedicated credentials.
- [ ] Integration tests use `CB_IT_*`/Testcontainers or isolated environments with no permission to affect production.
- [ ] If using Testcontainers, chose compatible Boot/Testcontainers major versions/modules and provisioned scope/collection/indexes completely.
- [ ] Staging/prod obtain `couchbases://` and credentials from Capella/runtime deployment, with proper TLS/CA, DNS, and Allowed IPs.
- [ ] Buckets, scopes, collections, RBAC, indexes, quotas, TTL, and replicas are managed via provisioning/migrations rather than relying on profiles to create them.
- [ ] Verified KV and SQL++ permissions separately using the application user; never use `Administrator` for runtime.
- [ ] Health/readiness and seed data are decoupled from liveness; never mutate production data for tests.
- [ ] Logging/Actuator/Compose outputs never expose secrets; rotation and audit policies are in place.
- [ ] Verified Spring Boot/Java SDK/Server compatibility per environment and planned safe config/schema rollbacks.

### Official Documentation

1. [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html).
2. [Spring Boot — Profiles](https://docs.spring.io/spring-boot/reference/features/profiles.html).
3. [Spring Boot — Couchbase Support](https://docs.spring.io/spring-boot/reference/data/nosql.html).
4. [Spring Boot — Testcontainers and Service Connections](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html).
5. [Spring Framework — `@ActiveProfiles`](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-activeprofiles.html).
6. [Testcontainers — Couchbase Module](https://java.testcontainers.org/modules/databases/couchbase/).
7. [Couchbase Capella — Connect to Your Cluster](https://docs.couchbase.com/cloud/get-started/connect.html).
8. [Couchbase Capella — Configure Allowed IP Addresses](https://docs.couchbase.com/cloud/clusters/allow-ip-address.html).
9. [Couchbase Server — Roles and Privileges](https://docs.couchbase.com/server/current/learn/security/roles.html).
10. [Spring Data Couchbase — Collection Support](https://docs.spring.io/spring-data/couchbase/reference/couchbase/collections.html).
11. [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html).
12. [Couchbase Java SDK — Managing Connections](https://docs.couchbase.com/java-sdk/current/howtos/managing-connections.html).

**Conclusion:** Organizing configuration by **profiles + externalized sources + separated secrets** allows one Spring Data Couchbase application to run consistently across local Docker, integration tests, and Capella without changing source code. True safety, however, requires **isolated test environments, dedicated credentials/roles, explicit provisioners, and KV/SQL++/index verification**. With that in place, as you learn document mapping, repositories, `CouchbaseTemplate`, TTL/CAS, transactions, or reactive APIs, you can cleanly distinguish environment configuration issues from application logic bugs.
