# Preparing Docker, Images, Networks, and Credentials on CI Runners

> **Chapter:** CI and Reporting  
> **Module:** VALIDATION_TESTING_SCOPE_INTEGRATION_TEST  
> **Module scope:** Learn to design integration tests that verify real interactions across APIs, services, databases, messaging, and external dependencies. Practice JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build stable CI suites.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **CI runner**, **job process**, **Docker CLI**, **Docker Engine/daemon**, **test JVM**, **Testcontainers**, and test-created containers; pinpoint exactly which component must connect to which.
2. Select an appropriate topology among **jobs running directly on a Linux host**, **jobs running inside a container**, **Docker-in-Docker with TLS**, **remote daemons**, and Kubernetes runners; understand the impact on mapped ports and Testcontainers.
3. Prepare PostgreSQL/Kafka/Redis/HTTP stub images and auxiliary images: **trusted provenance, tags/digests, CPU architecture, pull permissions, caching, rate limits, startup readiness**.
4. Configure networking properly for **host JVM → mapped container port**, **container → container alias**, and **CI job → Docker-in-Docker daemon**, avoiding localhost confusion, DNS errors, wrong host overrides, and firewall blocks.
5. Classify credentials: **registry pull tokens**, **Docker daemon TLS**, **service test secrets**, **cloud credentials/OIDC**, and **CI platform tokens**; enforce least privilege and prevent leaks in logs or artifacts.
6. Build preflight checks and sample pipelines for **JUnit 5, Spring TestContext, PostgreSQL Testcontainers, and Gradle**, producing JUnit/XML reports, artifacts, and security-bounded failure diagnostics.
7. Diagnose common failures such as **Cannot connect to Docker daemon**, **No valid Docker environment**, **pull unauthorized/rate limit**, **DNS/connection refused**, **Ryuk unavailable**, **wrong platform**, **TLS handshake**, and **slow container readiness**.
8. Size runners with adequate CPU/RAM/disk, isolate fixtures, clean up resources, and prevent untrusted pull requests from accessing secrets or overly broad Docker privileges.

## 1. Why does a test PASS locally yet fail to run on CI?

Suppose a Spring Boot project has a test:

~~~text
ReservationController
    → ReservationService @Transactional
    → Real PostgreSQL from Testcontainers
    → HTTP quote fake server over TCP
    → JUnit asserts HTTP response + DB state
~~~

On a laptop, Docker Desktop/Engine is running, the PostgreSQL image is cached, ports map automatically, and the IDE has Java ready. On a fresh CI runner, none of those are **guaranteed by default**:

- The Docker **CLI** may exist while the **daemon does not**, or the job user lacks socket permissions.
- The daemon may live in **another container**; database mapped ports do not necessarily appear on the **job's localhost**.
- The runner cannot pull images because the registry requires tokens, hits pull rate limits, lacks DNS/TLS, or lacks a matching CPU architecture.
- The container starts yet PostgreSQL is **not ready for SQL**; the test hits the port too early.
- Registry credentials leak through **docker login**, debug log lines, or artifacts.
- The job resolves dependencies successfully, yet **`integrationTest` was never configured or invoked**; the pipeline is green without PostgreSQL integration evidence.
- Tests run without enough CPU/RAM/disk, time out intermittently, and get labeled "flaky tests."

**Definition of success in this lesson:** the pipeline genuinely executed the right integration tests, connected to the right dependency containers, verified business assertions against isolated data, emitted test reports, and cleaned up infrastructure properly. A job exit code of 0 **is insufficient** if zero tests ran.

### 1.1. Distinguishing five boundaries

| Boundary | Components | What to verify |
|---|---|---|
| **CI control plane → runner** | GitHub Actions/GitLab/Jenkins and agent | Job scheduled on the right runner with container capability |
| **Job/Test JVM → Docker API** | Docker socket or DOCKER_HOST/TLS | Testcontainers can control the Docker daemon |
| **Docker daemon → registry** | Pull PostgreSQL/Kafka/Ryuk images | Network, authentication, trusted image, architecture |
| **Test JVM → container service** | Host/mapped port/TLS | Java app reaches real DB/broker |
| **Container → container** | Docker network, alias, internal port | Dependency containers communicate when required |

Each boundary has distinct failure modes. **Do not edit a JDBC URL to fix a missing Docker daemon**; likewise, do not tweak the Docker socket when the Java application calls the wrong database port.

### 1.2. Overview diagram

~~~mermaid
flowchart LR
    P[CI pipeline] --> R[Runner / Job process]
    R --> J[JVM: JUnit + Spring TestContext]
    J --> T[Testcontainers Docker client]
    T --> D[Docker Engine / daemon]
    D --> G[OCI registry]
    D --> PG[(PostgreSQL container)]
    D --> K[Kafka container]
    D --> X[Cleanup / resource reaper]
    J -->|mapped host + port| PG
    J -->|bootstrap address| K
    J -->|assert| A[JUnit XML + CI reports]
    G -->|image layers| D
~~~

Testcontainers does not "emulate PostgreSQL inside the JVM"; it orchestrates Docker to run **real PostgreSQL inside a container**. Therefore, tests match between laptop and CI only when **runtime, networking, images, migrations, and dependency behaviors** are prepared compatibly.

## 2. Common runner topologies and their impact on Testcontainers

### 2.1. Linux job running directly on a host with Docker Engine

~~~text
Linux runner host
├─ CI job shell
│  └─ java / Gradle / Testcontainers
├─ Docker Engine
│  └─ /var/run/docker.sock
└─ Containers: PostgreSQL, Kafka, Ryuk...
    └─ mapped ports to host
~~~

Typically the JVM speaks to the Docker API over a Unix socket, and Testcontainers database URLs use the **host + mapped port** reported by the runtime. This is the simplest topology to start with when runner and job are trusted.

**Critical risk:** Access to the host Docker socket usually equates to **very strong administrative privilege over the host**, since containers can be launched with dangerous mounts or capabilities. Never grant socket access to untrusted pull-request code or share long-lived runners holding production secrets.

### 2.2. CI job running inside a container, using the host Docker daemon

~~~text
Runner host:
  Docker Engine
  ├─ CI job container (JDK + Gradle + Testcontainers)
  │    └─ mount /var/run/docker.sock
  └─ PostgreSQL container created by Testcontainers
~~~

Here the JVM runs inside a **job container**, not on the host. The Docker daemon runs on the host; mapped ports may publish onto the host, yet **`localhost` inside the job container** refers to the job container, **not the host**. Depending on runtime/network setup, Testcontainers may need hostname/host-gateway configuration for mapped ports.

Do not assume mounting the socket makes a JDBC URL pointing at `localhost` work. **Use the endpoint returned by Testcontainers and verify the job container can actually route to that host.**

### 2.3. Docker-in-Docker (DinD)

~~~text
CI job container                     DinD service container
┌──────────────────────────┐         ┌──────────────────────┐
│ JDK/Gradle/JUnit         │  TLS    │ Docker daemon        │
│ Testcontainers ──────────┼────────>│ DOCKER_HOST=docker   │
│                          │         │ PostgreSQL container │
└──────────────────────────┘         └──────────────────────┘
        CI service network                    mapped ports
~~~

The job talks to a Docker daemon in a **service container**, typically reachable via DNS alias **`docker`** on TLS port **2376**. In this setup, the **Testcontainers host override** may need to be **`docker`** so the job JVM targets mapped ports published by the service daemon.

DinD imposes its own requirements on runner privileges, certificates, storage, and networking. **Never expose plaintext Docker TCP port 2375 or run privileged runners just to make tests pass** on unisolated infrastructure; use trusted runners with proper TLS and authorization.

### 2.4. Remote daemons, rootless Docker, and Kubernetes

| Topology | Advantages | What must be verified |
|---|---|---|
| Host Docker Engine | Clear setup, broad Testcontainers support | Socket permissions, host isolation |
| Job container + host socket | Consistent JDK/Gradle packaging | Docker host address, root-equivalent risk |
| DinD TLS | Isolated container environment per job | DinD privileges, TLS certs, `docker` DNS, mapped ports |
| Remote Docker daemon | Separates build and Docker hosts | TLS/mTLS, routable mapped ports, firewall, latency |
| Rootless Docker | Restricts certain privileges | Socket path, port restrictions, kernel/network support |
| Kubernetes CI job | Strong scheduling and quotas | Whether a real Docker-compatible runtime exists; network/permissions |

**Having `containerd` on Kubernetes does not mean a Docker API socket exists.** Testcontainers Java requires a Docker-compatible provider supported by its library version and config; do not assume "some container runtime exists" suffices. On Kubernetes, teams generally use pre-operated and pre-tested runner images, sidecars, or remote Docker services.

### 2.5. Topology decision checklist

Before writing CI YAML, answer:

1. Does the JVM run **directly on the runner host or inside a job container**?
2. Where does the Docker daemon run—via Unix socket or TCP/TLS?
3. Through **which daemon's network** do registry image pulls travel?
4. Which hostname does the test JVM use to reach daemon-published mapped ports?
5. Do containers communicate over a **shared Docker network** or need host-mapped endpoints?
6. Is the runner permitted to use privileged mode or a host socket?
7. Could data or credentials leak to untrusted jobs?

Without these answers, CI network failures are nearly indistinguishable from Spring Boot or Testcontainers bugs.

## 3. Docker preflight: verify daemon and permissions before running Gradle

### 3.1. Docker CLI is not enough

Running **`docker --version`** mainly proves the CLI binary is present. It **does not prove the daemon is running**, that the JVM can talk to the Docker API, or that containers can pull images.

Illustrative preflight commands for a Linux runner:

~~~bash
set -eu

java -version
./gradlew --version

docker version
docker info --format 'Server={{.ServerVersion}} OS={{.OSType}} Arch={{.Architecture}}'
docker ps --format '{{.Names}}'
~~~

If `docker info` fails, do not blame PostgreSQL or JUnit yet. Check **Docker socket / `DOCKER_HOST` / TLS client cert / daemon health / runner permissions** first.

**Never** run `env` or `docker info` in a mode that dumps all settings when the runner holds secrets; print only non-sensitive diagnostic fields permitted by policy.

### 3.2. How Testcontainers locates the Docker runtime

Common configuration sources:

- Runner environment's Docker provider (e.g., Unix socket `/var/run/docker.sock` on Linux).
- **`DOCKER_HOST`** indicating where the Docker API listens, e.g., `tcp://docker:2376` in TLS DinD.
- **`DOCKER_TLS_VERIFY`** and **`DOCKER_CERT_PATH`** for TCP/TLS Docker API authentication.
- **`TESTCONTAINERS_HOST_OVERRIDE`** when the job JVM must reach mapped ports via a hostname other than the auto-detected default.

These serve **distinct roles**:

~~~text
DOCKER_HOST                  → Which daemon does Testcontainers control?
DOCKER_TLS_VERIFY/CERT_PATH  → How is the client authenticated/secured for the Docker API?
TESTCONTAINERS_HOST_OVERRIDE → Which host does the JVM target for mapped service ports?
~~~

Never set **`TESTCONTAINERS_HOST_OVERRIDE`** to the database container name or to `localhost` out of habit. Set it only when the topology requires an override and **that address is genuinely routable from the JVM**.

### 3.3. Docker socket permissions on Linux

A familiar error:

~~~text
permission denied while trying to connect
to the Docker daemon socket at unix:///var/run/docker.sock
~~~

This is a **Docker daemon permission error**, not missing JDBC credentials. Options include granting an authorized runner user/group, using a rootless socket, or running a per-job service daemon. Adding a user to the **`docker` group** grants near-root privileges, so apply it only on trusted runners—never as a "quick fix" for untrusted PR code.

### 3.4. Controlled smoke test launching a tiny container

After confirming the daemon, a test runner can verify container launch:

~~~bash
docker run --rm --pull=missing alpine:3.20 \
    sh -c 'echo container-started'
~~~

This example requires registry pull access and platform support. In high-security CI, substitute an **approved private-registry image** pinned by digest; the command needs no privileged permissions.

**Passing `docker run` is only a Docker runtime smoke test.** It does not prove PostgreSQL is ready or Spring TestContext is wired properly.

## 4. Preparing images: provenance, versions, architecture, and pullability

### 4.1. Inventory images by role, not just the app image

A realistic integration suite may require:

| Image | Role | Why it must be managed |
|---|---|---|
| PostgreSQL | Real database for JDBC/transactions/constraints | SQL dialect, migrations, lifecycle |
| Kafka or other broker | Publish/consume and event integration | Bootstrap listeners, broker startup, partition semantics |
| Redis | Cache/session/rate-limit integration | ACLs, persistence, readiness |
| S3-compatible server | Multipart upload/object storage semantics | Test credentials, buckets, cleanup |
| Containerized HTTP test server | External TCP dependency | TLS, service discovery, fault injection |
| Testcontainers helper/resource reaper | Clean up containers/networks post-suite | Docker API permissions, networking, image pull |
| Job image | JDK, Gradle wrapper runtime, Docker CLI if needed | Java version, CA trust, shell, file permissions |

**Do not confuse the job image with service images:** having a JDK in the runner still fails if the PostgreSQL container image cannot be pulled. Conversely, if the daemon pulls PostgreSQL fine while the job image holds only Docker CLI without Java, Gradle cannot run.

### 4.2. Tags do not guarantee immutable contents

Compare:

~~~text
postgres:latest
postgres:16-alpine
postgres@sha256:<approved-digest>
~~~

- **`latest`** can jump major versions unexpectedly, breaking migrations and behavior.
- **Version tags** aid readability, yet registries can reassign a tag's underlying content.
- **Digests** bind to content identity, ideal for reproducibility and supply-chain controls.

The digest placeholder above is illustrative, not a valid digest to copy and run. To pin properly, pull the **digest from a trusted registry**, review license/vulnerabilities/architecture, and update via controlled change management.

Pragmatic choice for lessons:

~~~java
new PostgreSQLContainer<>("postgres:16-alpine");
~~~

This is an **example of pinning a major version**, not a claim that this image fits every environment or is the newest release. Production CI should use approved images/digests rather than bumping tags arbitrarily to work around failures.

### 4.3. Multi-architecture and Docker platforms

Runners may be **`linux/amd64`** or **`linux/arm64`**. Images must publish matching manifests. An amd64-only image may:

- Fail to pull on arm64.
- Run under QEMU emulation if supported by the runtime, suffering slowdowns or altered performance.
- Fail obscurely when internal binaries lack architecture support.

Preflight architecture inspection:

~~~bash
docker info --format '{{.OSType}}/{{.Architecture}}'
docker image inspect postgres:16-alpine \
    --format '{{.Os}}/{{.Architecture}}'
~~~

`inspect` assumes the image already resides on the daemon. If pulling fails, check registry access and manifests. Do not force **`DOCKER_DEFAULT_PLATFORM=linux/amd64`** pipeline-wide just to dodge arm64 failures without validating emulation and performance.

### 4.4. Image provenance, scans, SBOMs, and update policies

A hardened runner should:

1. Pull only from approved registries and digests.
2. Verify provenance/signatures where organizational image-signing policies apply.
3. Scan for vulnerabilities and record time-bounded exceptions.
4. Store SBOMs/build metadata when pipelines track supply chains.
5. Upgrade versions intentionally, running migrations and integration regressions before rollout.
6. Never execute untrusted images on runners holding secrets or privileged Docker sockets.

**Even a pinned tag can harbor vulnerabilities.** Digest pinning aids reproducibility without making an image secure automatically.

### 4.5. Registry authentication and pull rate limits

On fresh runners, concurrent jobs pulling PostgreSQL/Kafka can encounter:

~~~text
toomanyrequests: You have reached your pull rate limit
unauthorized: authentication required
manifest unknown
no matching manifest for linux/arm64
TLS certificate verify failed
~~~

Each error has a distinct root cause. **429 rate limits** call for pull optimization, caching, registry mirrors, or authenticated pulls; **401 unauthorized** requires registry permissions; **manifest unknown** points to name/tag/digest typos; **platform mismatch** requires a matching architecture image; TLS errors require fixing the trust chain.

When using a private mirror, verify the mirrored image **is genuinely compatible** with the expected Testcontainers module; never swap in a behaviorally different image just because it shares a port.

### 4.6. Image caching is not container state caching

**Image layer caches** save pull time. However, **database container state** must not be shared carelessly across integration tests because:

- Fixtures may linger from a prior pipeline.
- Schema migrations may be half-applied.
- Test ordering begins influencing results.
- Kafka topics and consumer offsets may retain stale state.

Prefer clean containers and deliberately seeded fixtures. If suites reuse containers for local developer speed, understand the reuse and cleanup mechanics and **disable reuse by default on shared CI**.

## 5. Networking: understanding the three exact meanings of localhost

### 5.1. Localhost belongs to the calling process's network namespace

On a Linux host-native job:

~~~text
JVM on host → localhost:54327 → Docker-published PostgreSQL port
~~~

In Docker-in-Docker:

~~~text
Job JVM inside container A
  localhost = container A itself

Docker daemon inside service container B (alias docker)
  mapped PostgreSQL port = port published in namespace B

PostgreSQL container C
  localhost = PostgreSQL container C itself
~~~

Thus **`localhost:5432`** inside a Java test does not automatically point to the PostgreSQL container. **Every `localhost` must be interpreted relative to process placement.**

### 5.2. Dynamic mapped ports: never hardcode 5432 on the host

The PostgreSQL container usually listens on **5432 internally**. Docker publishes it to **a dynamic host port** to prevent collisions across parallel tests.

Example:

~~~text
PostgreSQL internal port: 5432
Docker published host port: 32791 (illustrative only)
JDBC URL from Testcontainers:
  jdbc:postgresql://<routable-docker-host>:32791/testdb
~~~

Do not write:

~~~java
String jdbcUrl =
    "jdbc:postgresql://localhost:5432/testdb";
~~~

Instead:

~~~java
String jdbcUrl = postgres.getJdbcUrl();
String user = postgres.getUsername();
String password = postgres.getPassword();
~~~

**`getJdbcUrl`** includes the host and mapped port resolved by Testcontainers; misconfigured CI host settings can still render that endpoint unroutable. Do not assume calling that method lets you skip network preflight.

### 5.3. Host → container and container → container use two different addresses

A custom Docker network:

~~~java
Network network = Network.newNetwork();

GenericContainer<?> redis = new GenericContainer<>("redis:7-alpine")
    .withNetwork(network)
    .withNetworkAliases("cache")
    .withExposedPorts(6379);
~~~

When **another container on the same Docker network** needs Redis, it dials **`cache:6379`** by alias. When the **JVM on the runner/job** needs Redis, use:

~~~java
String host = redis.getHost();
int mappedPort = redis.getMappedPort(6379);
~~~

**Never** put `cache:6379` into a Redis URL read by a JVM sitting outside the Docker network if the DNS alias `cache` exists only inside Docker. **Never** use the host-mapped port when two containers already share an internal network alias and can communicate directly.

### 5.4. Docker-in-Docker host override

Example job container communicating with TLS DinD:

~~~text
DOCKER_HOST=tcp://docker:2376
DOCKER_TLS_VERIFY=1
DOCKER_CERT_PATH=/certs/client
TESTCONTAINERS_HOST_OVERRIDE=docker
~~~

In this topology, the **`docker`** alias must resolve from inside the job container, and ports published by the daemon must be reachable via that address. Set **`TESTCONTAINERS_HOST_OVERRIDE`** only after verifying actual network reachability.

Never blindly copy DinD settings onto a host-native runner; on host-native runners, **`docker`** is typically not a valid hostname at all.

### 5.5. DNS, IP family, proxies, firewalls, and TLS

Questions to answer when networking fails:

- Can DNS inside the **job container** resolve the registry and `docker` alias?
- Can the Docker **daemon/container network** resolve and pull images? It may sit on a different network than the job.
- On **which interface/host** is the port published? Can the job route there?
- Do firewalls, security groups, or Kubernetes network policies block the daemon API or mapped service ports?
- Does a corporate CI proxy block registry HTTPS or intercept TLS?
- Does `NO_PROXY` include the Docker daemon address, service aliases, and internal hosts that must bypass the proxy?
- Does host IPv4/IPv6 resolution match the listening socket?

Never disable certificate validation to work around CA errors. Fix trust stores and certificate chains per organizational process and verify hostname/TLS matching.

### 5.6. TCP connectivity differs from service readiness

An open TCP port does not mean PostgreSQL can execute queries; similarly, a broker may open its listener before metadata or cluster consensus is ready.

Distinguish:

~~~text
DNS resolves             → host has an address
TCP connect succeeds     → listener and network route exist
TLS handshake succeeds   → trust and protocol match
Authentication succeeds  → credentials have access
SQL SELECT 1 succeeds    → PostgreSQL accepts queries
Migration succeeds       → schema matches application needs
Integration assertion    → business behavior is correct
~~~

**Reaching `SELECT 1` only proves the database is reachable.** Tests must still verify migrated schemas and business invariants.

## 6. Container startup and readiness: avoid Thread.sleep and blind timeouts

### 6.1. Distinguish three moments in the lifecycle

~~~mermaid
flowchart LR
    P[Image pulled] --> C[Container created]
    C --> S[Process started]
    S --> R[Service ready]
    R --> M[Migrations complete]
    M --> T[Integration test executes]
~~~

Docker Engine marks a container **running** while its main process is up; that does not mean the service inside is ready. For instance, PostgreSQL may still be initializing its data directory, replaying WAL, or configuring auth.

### 6.2. Use the module's readiness semantics

`PostgreSQLContainer` uses Testcontainers' specialized wait/coordination logic. Typically:

~~~java
static final PostgreSQLContainer<?> postgres =
    new PostgreSQLContainer<>("postgres:16-alpine")
        .withDatabaseName("integration_db")
        .withUsername("it_user")
        .withPassword("test-only-password");
~~~

These are **test-only credentials**, not passwords for any real environment. The Testcontainers JDBC module supplies a valid endpoint once the container starts cleanly, though tests still require migrations to complete before querying business tables.

### 6.3. Wait strategies for GenericContainer

When using a custom image lacking a dedicated Testcontainers module:

~~~java
import java.time.Duration;

import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.wait.strategy.Wait;

GenericContainer<?> dependency =
    new GenericContainer<>("registry.example.test/team/stub:1.0")
        .withExposedPorts(8080)
        .waitingFor(
            Wait.forHttp("/health/ready")
                .forPort(8080)
                .forStatusCode(200)
        )
        .withStartupTimeout(Duration.ofSeconds(90));
~~~

The image here is a **placeholder name** to replace with an approved image. A wait strategy is trustworthy only if **`/health/ready`** genuinely confirms all underlying dependencies are ready. Never substitute a trivial endpoint that unconditionally returns 200 for real readiness.

For non-HTTP protocols, choose an appropriate wait strategy (log regex, listening port, healthcheck, or custom probe), preferring **protocol-level readiness** over simply observing an open port.

### 6.4. Startup timeouts differ from business SLAs

| Timeout | Scope | Why it differs |
|---|---|---|
| Registry pull timeout | Downloading image | Network/rate limits and image size |
| Container startup timeout | Creating container and waiting ready | Cold start, disk/CPU |
| Spring context startup timeout | Bean wiring, migrations | Config, JDBC, context caching |
| Per-test deadline | Running business scenario | Livelocks, lock waits, dependency calls |
| CI job timeout | Entire job | Protects runners from hung jobs |
| Cleanup/shutdown timeout | Stopping tasks and containers | Prevents leaking resources to other jobs |

Never substitute **`Thread.sleep(5_000)`** for all of these. It triggers false failures on slow runners and wastes time on fast ones. Use **readiness predicates + bounded timeouts + failure diagnostics**.

### 6.5. Capture container logs on startup failure

When a container fails to become ready:

- Record the **container ID, image name/tag/digest, and exit code**.
- Capture **controlled logs**, never dumping the full environment because it may hold secrets.
- Distinguish image pull failures, process crashes, auth errors, DB init failures, disk full, and wrong health endpoints.
- Preserve timestamps and test correlation IDs in CI artifacts if policy permits.

Never automatically print all environment variables or full Docker inspect JSON: `Env`, `Mounts`, and labels sometimes hold credentials or sensitive paths.

### 6.6. Cleanup/reaper (Ryuk) is part of runner readiness

Testcontainers typically uses a cleanup reaper for leftover containers and networks, in many setups **resource reaper/Ryuk**. In environments with restricted Docker APIs/sockets or networking, this helper may fail to start or connect.

Do not treat **`TESTCONTAINERS_RYUK_DISABLED=true`** as a universal CI fix. Disabling cleanup without a replacement leaves behind database containers, networks, and volumes across runs, filling disks, leaking test data, and causing flakiness. If an environment forces disabling it, implement **monitored job-scoped cleanup** and proper runner isolation.

### 6.7. Why retrying the whole test is not a fix for readiness

A test reporting `connection refused` on attempt 1 and PASS on attempt 2 may indicate:

- Unready dependency.
- Unreliably routable Docker mapped port.
- Spring context cache holding a stale endpoint.
- CI resource contention.

Retrying the whole test without fixing the root cause hides bugs and wastes CI capacity. Fix readiness and lifecycles first, retrying only **idempotent operations under explicit policy** when business semantics permit.

## 7. Java/JUnit: wiring Testcontainers with Spring TestContext

### 7.1. Required libraries

A Java 21, Spring Boot, Gradle, and JUnit Jupiter project might declare:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-jdbc")
    runtimeOnly("org.postgresql:postgresql")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
}
~~~

This uses **coordinate conventions from certain Testcontainers Java releases**; module names, package paths, and version management can vary by the project's approved major version. Manage versions via a Spring Boot-compatible BOM or Gradle dependency management—never leave versions blank in an unmanaged build expecting automatic resolution.

If your project uses the Spring Boot BOM, a Gradle plugin, or a version catalog, follow the established build convention. Never randomly upgrade every dependency to **`latest`** mid-incident to fix Docker networking issues.

### 7.2. Minimal integration test with a real endpoint and SQL

The example below verifies the Spring context connects to `PostgreSQLContainer` via dynamic properties, assuming migrations created the **`inventory_stock`** table:

~~~java
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.assertEquals;

@Testcontainers
@SpringBootTest
class PostgreSqlRunnerIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("integration_db")
            .withUsername("it_user")
            .withPassword("test-only-password");

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url",
            postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username",
            postgres::getUsername
        );
        registry.add(
            "spring.datasource.password",
            postgres::getPassword
        );
    }

    @Autowired JdbcTemplate jdbc;

    @Test
    void readsAndWritesThroughRealPostgres()
            throws Exception {
        String tenant = "it-" + UUID.randomUUID();
        String sku = "sku-" + UUID.randomUUID();

        jdbc.update(
            """
            INSERT INTO inventory_stock(
                tenant_id, sku, available
            ) VALUES (?, ?, 3)
            """,
            tenant, sku
        );
        try {
            Integer actual = jdbc.queryForObject(
                """
                SELECT available FROM inventory_stock
                WHERE tenant_id = ? AND sku = ?
                """,
                Integer.class, tenant, sku
            );
            assertEquals(3, actual);
        } finally {
            jdbc.update(
                """
                DELETE FROM inventory_stock
                WHERE tenant_id = ? AND sku = ?
                """,
                tenant, sku
            );
        }
    }
}
~~~

This snippet requires **Spring Boot application configuration** and corresponding migrations in the project. It verifies only the **Spring JDBC → real PostgreSQL** path and fixture scoping. To validate transactions, idempotency, or business APIs, add tests covering HTTP/service boundaries and database invariants rather than just `SELECT`.

### 7.3. Dynamic properties instead of hardcoded URLs

**`@DynamicPropertySource`** injects the URL and credentials of the running container into `ApplicationContext`. Contrast this with hardcoding:

~~~properties
spring.datasource.url=jdbc:postgresql://localhost:5432/production
spring.datasource.username=postgres
spring.datasource.password=some-production-secret
~~~

The configuration above is a **dangerous anti-pattern for integration tests**: it risks hitting out-of-scope databases or failing on DinD runners. Above all, never commit production credentials into properties files.

### 7.4. When Spring contexts are cached across classes

Example:

~~~text
Class A starts PostgreSQLContainer A
Spring TestContext creates a DataSource pointing to A
Class A finishes → Testcontainers stops A

Class B reuses a cached Spring ApplicationContext
DataSource still points to stopped A
→ Connection refused
~~~

This is a lifecycle/caching error, not "flaky PostgreSQL." Align container lifecycles with context scopes:

- Never reuse a context bound to a stopped container.
- When sharing contexts across classes, design an explicitly managed shared container lifecycle with clean teardown.
- Use **`@DirtiesContext`** solely to evict broken contexts when needed, not as a substitute for DB fixture cleanup.
- Under parallel execution, isolate each test with distinct tenant/SKU/`testRunId` values.

### 7.5. Why not wrap every test in @Transactional?

The JUnit test thread's transaction may **still be uncommitted** when HTTP handler or worker threads try to read fixtures. Test-managed rollbacks also fail to undo commits made on other threads or side effects sent to Kafka, S3, or HTTP.

A reliable integration test should:

1. Seed committed fixtures.
2. Call APIs/services through real Spring beans, avoiding manual `new` calls that bypass proxies.
3. Wait for operations to finish within a deadline.
4. Read back **authoritative post-commit DB state**.
5. Clean up **test-owned data only**.

Never run `TRUNCATE` across an entire shared CI database; other tests may be using it concurrently.

### 7.6. Kafka containers need dedicated bootstrap endpoints

When extending suites to Kafka, **never** hardcode `localhost:9092` and expect it to work across runners. Kafka's advertised listeners/ports must match where the JVM and sibling containers connect. Use the **endpoint supplied by the Testcontainers Kafka module** via dynamic properties.

Consumers operate asynchronously; assertions should wait for **`eventId`/consumer progress/terminal state** rather than sleeping 500 ms. A `STARTED` broker container does not prove the application consumed the message properly.

### 7.7. Does the HTTP stub run in the JVM or in a container?

With **`MockWebServer`** started inside the test JVM, the TCP server resides in the job JVM's network namespace. If the Spring app runs in the same JVM (`MockMvc`/`SpringBootTest`), it can dial the URL returned by `MockWebServer`. However, if the app runs inside **another container**, **`localhost` inside the app container does not reach `MockWebServer` in the job JVM**.

In that case:

- Run the mock HTTP server **inside the Docker network** with an alias and internal port, or
- Configure an appropriate host-gateway mapping for the runner, or
- Keep app and JVM inside the same controlled namespace.

Never mix URLs meant for the JVM with URLs meant for an app container. Every TCP socket test must explicitly account for **where the client and server live**.

## 8. Credential taxonomy: at least five distinct types

### 8.1. There is no single "Docker password" that unlocks everything

| Credential | Who uses it? | Purpose | Never use for |
|---|---|---|---|
| **Registry pull token** | Job / Docker auth helper / Testcontainers | Pull images from private registries | PostgreSQL login, cloud APIs |
| **Docker daemon TLS client certificate** | Docker CLI/Testcontainers | Authenticate job to remote/DinD Docker API | Registry authentication |
| **PostgreSQL test user/password** | Application JDBC | Log into test-dedicated `PostgreSQLContainer` | Production DBs |
| **Cloud workload identity/OIDC** | Job/cloud SDK | Exchange short-lived token for cloud sandbox access | Docker Engine permissions |
| **CI platform token** | Approved CI actions/scripts | Read repos, artifacts, or registries per scope | Unrestricted default resources |
| **Service-to-service test token** | HTTP clients in tests | Access controlled stubs/sandboxes | Docker daemon auth |

Beginners often lump 401 errors together:

~~~text
docker pull → 401 Unauthorized
Testcontainers Docker API → TLS client certificate rejected
PostgreSQL JDBC → password authentication failed
HTTP Quote Service → 401 Unauthorized
~~~

These are **four separate boundaries**. Never change the PostgreSQL password because the Docker registry returned 401.

### 8.2. Pulling from a private registry with a narrow-scope token

Shell example for a trusted Linux runner, with tokens injected via CI secret variables:

~~~bash
set -eu
umask 077

# Isolate the job's Docker client config instead of sharing a global user config.
export DOCKER_CONFIG="$(mktemp -d)"
trap 'rm -rf "$DOCKER_CONFIG"' EXIT

printf '%s' "$REGISTRY_PULL_TOKEN" \
  | docker login registry.example.test \
      --username "$REGISTRY_PULL_USER" \
      --password-stdin

docker pull registry.example.test/approved/postgres:16-it
~~~

**Registry/image names are illustrative.** Never write token files via `echo` and commit them, never pass tokens as CLI arguments, and never enable shell **`set -x`** while handling logins.

`docker login` may store credentials or credential-helper references inside **`DOCKER_CONFIG`**. Ensure CI configures this directory to:

- Be readable only by the job.
- Never be uploaded to artifacts or caches.
- Be removed from the runner when the job exits.
- Be visible to the **Testcontainers JVM** under the same user/`DOCKER_CONFIG` if Testcontainers pulls private images directly.

When CLI pulls succeed yet Testcontainers pulls fail, the JVM may be running under a **different user**, reading a different `DOCKER_CONFIG`, or missing the credential helper. Inspect principals and processes rather than copying tokens into source code.

### 8.3. Registry auth and Docker daemon TLS are independent layers

With a remote daemon:

~~~text
Job JVM
  DOCKER_HOST=tcp://docker.example.test:2376
  DOCKER_TLS_VERIFY=1
  DOCKER_CERT_PATH=/run/secrets/docker-client

Docker daemon (mTLS)
  → Pull image from registry (separate auth)
  → Publish PostgreSQL mapped port
~~~

The remote daemon here represents a hypothetical approved infrastructure endpoint. **Never expose the Docker API to the public Internet.** Use authenticated connections only, with network restrictions and strict access control. Client TLS certs are sensitive materials—never upload them into logs/artifacts—and should be short-lived per policy.

### 8.4. Test database credentials are not production secrets

For `PostgreSQLContainer`, use **test-only** usernames and passwords created at container startup:

~~~java
new PostgreSQLContainer<>("postgres:16-alpine")
    .withUsername("integration_user")
    .withPassword("integration-test-only");
~~~

Even though these are non-production values, avoid printing connection URLs with passwords or dumping all JDBC properties. If an integration test truly calls an **external sandbox database**, inject short-lived CI credentials and enforce network controls ensuring tests cannot write to production.

**Strong principle:** for Spring + PostgreSQL business logic tests, prefer self-managed test containers; there is no reason to put production DB passwords on runners.

### 8.5. OIDC and short-lived cloud credentials

When CI needs access to cloud sandboxes or private cloud registries, prefer **OIDC workload identity/federation** over long-lived access keys:

~~~mermaid
sequenceDiagram
    participant J as CI Job (trusted)
    participant I as CI OIDC Issuer
    participant C as Cloud Identity Provider
    participant R as Sandbox Registry
    J->>I: Request signed OIDC token
    I-->>J: Short-lived identity token
    J->>C: Exchange with bound audience/subject
    C-->>J: Scoped temporary credential
    J->>R: Pull approved image
~~~

Cloud trust policies must bind **repository, branch/environment, workflow identity, audience, and role permissions**. Simply having an "OIDC token" is unsafe if the trust policy accepts arbitrary repositories or arbitrary PRs.

If your CI/cloud provider lacks OIDC in the current topology, use **short-lived narrowly scoped secrets** with rotation and auditing. Never hand long-lived cloud admin credentials to a job that only pulls images.

### 8.6. Secret variables are not foolproof

CI log masking usually catches only verbatim strings; encoded, JSON-escaped, base64, substring, or concatenated variants can slip through logs.

Rules:

- Grant secrets only to **trusted jobs** governed by policy.
- Never print environment dumps or HTTP `Authorization` headers.
- Never upload `~/.docker`, `~/.gradle/gradle.properties` containing tokens, test application secrets, or raw Docker inspect outputs.
- Restrict file permissions and lifetimes.
- Avoid passing secrets via build args or image layers, where they persist in image history.
- Clean up temporary tokens/certs when jobs end and rotate exposed credentials immediately.
- Use separate, least-privilege test identities.

Any container on the runner can read files/mounts passed to it. Never mount an entire home directory or secrets directory into a service container just because a test needs one volume.

### 8.7. Fork PRs and untrusted code

Pull requests from forks or unreviewed contributors can alter Java test code, Gradle scripts, or Dockerfiles under the submitter's control. Running those steps **executes arbitrary code on the runner**.

**Do not:**

- Supply sensitive registry or cloud secrets to untrusted PRs.
- Mount privileged host Docker sockets on self-hosted runners holding internal resources.
- Use workflows with broad write permissions to check out and run untrusted PR code.
- Allow PRs to pull arbitrary private images or mount secret volumes.

**Instead:**

- Run untrusted tests on isolated, ephemeral runners lacking production credentials.
- Pull only public or pre-approved images for PRs.
- Run secret-requiring jobs only after review inside separate trusted branches/workflows.
- Enforce strict job permissions and identity trust policies.

**Docker sockets, privileged DinD services, and shared caches are all attack surfaces**, not mere test accelerators.

## 9. Designing the CI pipeline: steps and evidence to collect

### 9.1. Minimal pipeline with separated gates

~~~mermaid
flowchart TD
    A[Checkout trusted code + Gradle wrapper] --> B[Setup JDK and policy-compliant cache]
    B --> C[Docker daemon / DNS / TLS preflight]
    C --> D[Registry auth & approved image pull]
    D --> E[JUnit + Spring TestContext + Testcontainers]
    E --> F[Verify test counts + JUnit XML]
    F --> G[Publish sanitized artifacts]
    G --> H[Cleanup ephemeral resources]
    C -->|Fail| X[Report infrastructure failure]
    D -->|Fail| X
    E -->|Fail| Y[Report test failure + bounded diagnostics]
    F -->|No tests| Z[Mark NOT RUN / fail policy]
~~~

Separating gates turns a generic failure line:

~~~text
CI FAIL
~~~

Into actionable root causes:

~~~text
INFRA: Docker daemon unavailable
IMAGE: private registry pull denied
BOOT: PostgreSQL startup timeout
APP: Spring context/migration failed
TEST: business invariant violated
REPORT: no integration test results generated
~~~

### 9.2. A sensible execution sequence

1. **Check out** trusted code and the Gradle wrapper; never execute PR scripts before enforcing runner boundaries.
2. **Set up the JDK** matching build requirements.
3. **Verify the Docker API**, daemon version/platform, and job user permissions.
4. **Authenticate/pull** approved images using read-only rights if needed.
5. **Execute tests** with Testcontainers, migrations, and isolated fixtures.
6. **Validate reports**: expected suites/cases > 0; never treat skipped/absent as PASS.
7. **Publish bounded diagnostics** on failure alongside JUnit results per retention policy.
8. **Clean up** test-owned resources; ephemeral runners destroyed post-job provide an extra isolation layer.

Never fabricate a "test pass" out of Docker starting cleanly. Startup checks and business assertions are distinct layers; both must exist.

### 9.3. Distinguishing published statuses

| Status | Definition | How the pipeline should reflect it |
|---|---|---|
| **PASS** | Tests executed and assertions met | Success |
| **FAIL_TEST** | Assertions or application behavior wrong | Failure with JUnit XML |
| **FAIL_INFRA** | Runner/Docker/registry/network blocked execution | Failure or infra blocked, never test PASS |
| **FAIL_SETUP** | Spring context/migrations failed to start | Failure with controlled startup logs |
| **NOT_RUN** | Integration tests not discovered/configured | Failure per release gate; never silent success |
| **SKIPPED_BY_POLICY** | Job intentionally skipped per event/trust policy | Display reason clearly, never substitute for PASS |
| **INCONCLUSIVE** | Timed out after side effects, outcome unreconciled | Never conclude business success |

This is a **recommended reporting taxonomy**, not native status labels across all CI providers. A CI UI may show only passed/failed/skipped, while internal reports should preserve the exact **underlying cause**.

## 10. GitHub Actions: Linux hosted runner with PostgreSQL Testcontainers

### 10.1. Preconditions for this example

Assume:

- The repo contains a **verified Gradle wrapper**, Java 21, and a Spring Boot application.
- The **`integrationTest`** task is configured in the project and runs `PostgreSQLContainer` tests.
- CI runs on a **Linux hosted runner** with a usable Docker daemon.
- Test images are public/approved, requiring **no private registry secrets for pull requests**.
- Migrations are configured to run inside the integration test context.

Sample workflow:

~~~yaml
name: integration-tests

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  integration:
    runs-on: ubuntu-24.04
    timeout-minutes: 30
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Set up Java
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - name: Docker preflight
        run: |
          set -eu
          java -version
          docker version
          docker info --format 'Server={{.ServerVersion}} OS={{.OSType}} Arch={{.Architecture}}'

      - name: Execute integration suite
        run: |
          set -eu
          chmod +x ./gradlew
          ./gradlew --no-daemon --console=plain test integrationTest

      - name: Verify integration JUnit reports exist
        if: always()
        run: |
          set -eu
          test -d build/test-results/integrationTest
          find build/test-results/integrationTest \
            -name 'TEST-*.xml' -print | grep -q .

      - name: Archive test reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: integration-test-reports
          path: |
            build/test-results/test/
            build/test-results/integrationTest/
            build/reports/tests/
          if-no-files-found: warn
          retention-days: 7
~~~

**This is an illustrative workflow, not a file verified against your repo.** Action versions and runner images evolve; in high-security environments, **pin Actions to approved commit SHAs**, review permissions, and update deliberately. Do not treat version tags in examples as permanent recommendations.

### 10.2. Why avoid setting TESTCONTAINERS_HOST_OVERRIDE by default?

When the JVM runs directly on a Linux hosted runner, Docker Engine is normally reachable via Unix socket and Testcontainers auto-detects the host address. Adding **`TESTCONTAINERS_HOST_OVERRIDE=docker`** when the hostname `docker` does not exist breaks PostgreSQL connections.

Set the host override only for **job container / DinD / remote daemon** topologies that genuinely need and have verified it.

### 10.3. Checking file existence alone does not prove tests ran

Checking that XML files exist is only a **minimum guard**, not proof that all expected tests executed. A report with **`tests=0`** or all tests skipped also fails to prove business assertions ran.

Organizational gates should also check:

- Total **discovered/executed integration tests** > 0.
- Required test suites are present.
- Skipped tests fall within an approved policy allowlist.
- Zero assertion failures or uncaught infrastructure errors occurred.
- Reports match the exact commit, runner, and image versions.

Enable Gradle's fail-on-no-discovered-tests checks or evaluate XML counters in CI; never accept stale report folders restored from Gradle caches as current-job proof.

### 10.4. Withholding secrets from the sample PR workflow

The workflow above performs **no private registry login**, uses no production DB, and needs no cloud tokens. If pulling private images is needed later, add a **separate trusted job/trigger** with a read-only token and code-review gate. Never attach cloud admin tokens to workflows checking out arbitrary pull requests.

### 10.5. Why always upload reports?

When an integration test FAILS, operators need:

- JUnit XML showing the failing test case.
- HTML test reports or controlled logs.
- Docker/registry/setup failure classification.
- Image, Java, and PostgreSQL versions plus test correlation IDs.

**`if: always()`** ensures archiving runs even when test steps fail. Still, the artifact step **must never turn a test failure into success**; CI status must stay failed, and never mask errors with `continue-on-error` on test steps without another enforcing gate.

### 10.6. Gradle task warning

If a project defines only the **`test`** task, running:

~~~bash
./gradlew test integrationTest
~~~

fails because **`integrationTest`** is undeclared. That is an incomplete build config, not a Docker issue. Define a Gradle JVM Test Suite or source set/task, or invoke tagged tests via the task the project actually configures.

Conceptual setup direction:

~~~kotlin
// build.gradle.kts: illustration for a project using the
// Gradle JVM Test Suite plugin and compatible versions.
testing {
    suites {
        val integrationTest by registering(JvmTestSuite::class) {
            useJUnitJupiter()
            dependencies {
                implementation(project())
            }
        }
    }
}
~~~

This is a **skeleton**; the project must still wire integration-test dependencies, dependency management, task ordering, source sets, Java toolchains, and a compatible Gradle version. Never copy it assuming every repo already has the task and Testcontainers dependencies.

## 11. GitLab CI: Docker-in-Docker with TLS and endpoint mapping

### 11.1. Most critical infrastructure precondition

The example below requires a **GitLab Runner configured by administrators for DinD services**, where:

- The runner supports Docker services and isolates runners per trusted job.
- The Docker-in-Docker daemon uses **TLS**, sharing client certificates via a volume if required by infrastructure.
- The job image includes **JDK 21 + Docker CLI + shell/CA certificates**; use an approved organizational image rather than assuming `docker:cli` includes Java.
- The DNS alias **`docker`** resolves from the job container.
- Privileged mode, if required by the runtime, is restricted to trusted runners—never shared with untrusted PRs.

### 11.2. Skeleton pipeline for a trusted runner

~~~yaml
stages:
  - test

integration_test:
  stage: test
  image: registry.example.test/ci/jdk21-dockercli:approved
  tags:
    - trusted-dind
  services:
    - name: docker:27-dind
      alias: docker
  variables:
    DOCKER_HOST: "tcp://docker:2376"
    DOCKER_TLS_CERTDIR: "/certs"
    DOCKER_TLS_VERIFY: "1"
    DOCKER_CERT_PATH: "/certs/client"
    TESTCONTAINERS_HOST_OVERRIDE: "docker"
  before_script:
    - java -version
    - docker version
    - docker info
  script:
    - chmod +x ./gradlew
    - ./gradlew --no-daemon --console=plain test integrationTest
  artifacts:
    when: always
    paths:
      - build/reports/tests/
    reports:
      junit:
        - build/test-results/test/TEST-*.xml
        - build/test-results/integrationTest/TEST-*.xml
    expire_in: 7 days
~~~

**`registry.example.test/...`** is a placeholder, not a pullable image. Tags **`docker:27-dind`** and **`approved`** illustrate major version/approval conventions; when deploying, pin and verify images compatible with your runner. TLS works only when the DinD service and job container share client certificates at the expected paths; setting variables without mounted certs will not magically enable TLS.

### 11.3. Tracing network flows in DinD

~~~text
Test JVM (job container)
  → docker:2376 (TLS)       [Docker API]
  → docker:dynamicPort      [mapped PostgreSQL service]

Docker daemon (DinD service)
  → OCI registry            [pull image]
  → PostgreSQL container    [create/start/cleanup]
~~~

**`DOCKER_HOST`** and **`TESTCONTAINERS_HOST_OVERRIDE`** serve separate roles. If **`docker version`** succeeds yet JDBC cannot reach the database, inspect the override, routability, and mapped port before altering daemon TLS.

### 11.4. Do not treat plaintext DinD as a safe default

**`DOCKER_HOST=tcp://docker:2375`** without TLS appears in some lab setups. Because the Docker API can launch containers and mount filesystems, plaintext TCP must never be used on shared or untrusted networks. Use **DinD TLS** or another security-approved topology with clear runner isolation.

### 11.5. Why a Docker CLI image is still insufficient

**`docker:cli`** provides only the Docker client; Spring Boot tests also need Java, the Gradle wrapper, and system CA trust stores. Installing a JDK dynamically inside an Alpine job image introduces startup latency, package drift, and OS compatibility quirks. An **approved job image** bundling JDK + Docker CLI + CA bundle yields far more reproducible CI.

### 11.6. GitLab runner permissions and PR risk

DinD often requires elevated kernel/container privileges depending on runtime. Never set **`privileged=true`** on runners accepting arbitrary jobs from all repositories. Isolate runners, tags, and protected-branch policies, restrict registry credentials, and recycle runners between jobs per isolation policy.

## 12. Jenkins or self-hosted runners: privileges, lifecycles, and credential binding

### 12.1. Jenkinsfile on a trusted Linux agent

~~~groovy
pipeline {
    agent { label 'trusted-linux-docker-jdk21' }
    options {
        timeout(time: 30, unit: 'MINUTES')
    }
    stages {
        stage('Docker preflight') {
            steps {
                sh 'java -version'
                sh 'docker version'
                sh 'docker info --format "{{.ServerVersion}}"'
            }
        }
        stage('Integration tests') {
            steps {
                sh './gradlew --no-daemon test integrationTest'
            }
        }
    }
    post {
        always {
            junit(
                allowEmptyResults: false,
                testResults: 'build/test-results/**/TEST-*.xml'
            )
            archiveArtifacts(
                artifacts: 'build/reports/tests/**/*',
                allowEmptyArchive: true
            )
        }
    }
}
~~~

**Assumptions:** the agent has JDK, Docker daemon, and a working Gradle wrapper; Jenkins has JUnit/reporting plugins installed. Never run this on a shared node holding sensitive secrets that also executes untrusted PR code.

### 12.2. Layer-appropriate Jenkins credential binding

When a trusted job needs a registry pull:

~~~groovy
withCredentials([
    usernamePassword(
        credentialsId: 'registry-read-only',
        usernameVariable: 'REGISTRY_USER',
        passwordVariable: 'REGISTRY_TOKEN'
    )
]) {
    sh '''
        set +x
        printf '%s' "$REGISTRY_TOKEN" |
          docker login registry.example.test \
            -u "$REGISTRY_USER" --password-stdin
        docker pull registry.example.test/approved/postgres:16-it
    '''
}
~~~

In production, create a **dedicated `DOCKER_CONFIG`** and delete it after the job; with credential helpers, confirm the Testcontainers JVM reads the right auth context. Jenkins log masking **does not replace** least privilege, runner isolation, and avoiding secret printing.

### 12.3. Self-hosted runners need stronger cleanup than hosted ephemeral ones

On long-lived self-hosted runners, containers, networks, and images from killed jobs linger. Controls:

- Cap job concurrency and runner scope.
- Clean up resources by labels/job owner rather than deleting other jobs' containers.
- Monitor disk volumes, stale containers, inodes, and memory.
- Maintain a procedure to rotate credentials and replace hosts upon suspected compromise.
- Never reuse integration PostgreSQL data volumes across jobs unless tests explicitly design for it.

**Never** run system-wide `docker prune` with volume deletion on a shared Docker host as a "quick fix": it can delete another team's images, volumes, or active containers. Clean up only job-owned resources or move to ephemeral runners.

### 12.4. Comparing cleanup responsibilities

| Runner type | Primary cleanup | Failure prevention |
|---|---|---|
| Hosted ephemeral | Job/container runtime destroyed post-run | Avoid leaking secrets in artifacts/caches |
| Self-hosted ephemeral | VM/runner recycled after each job | Never snapshot images with leftover tokens |
| Self-hosted persistent | Testcontainers + job-owned cleanup and monitoring | Never run global Docker prune on shared hosts |
| DinD per job | Stop DinD service and job volumes | Never share certs/daemon storage across tenants |
| Remote shared daemon | Coordinated ownership labels and scoped cleanup | Forbid touching other jobs' containers |

Ephemeral runners provide strong isolation, yet **never replace** scoped credentials and restricted Docker API access. A compromised job can still access anything granted to it while running.

## 13. Test reports: turning an integration run into auditable evidence

### 13.1. What does JUnit XML contain?

A typical JUnit test report entry looks like:

~~~xml
<testsuite name="ReservationIntegrationIT"
           tests="3" failures="1" errors="0" skipped="0">
  <testcase name="replayDoesNotDoubleReserve">
    <failure message="Expected stock=3 but found stock=1">
      Assertion failed after transaction commit
    </failure>
  </testcase>
</testsuite>
~~~

This XML is illustrative. Gradle, JUnit, and reporting plugins vary in structure; never assume every testsuite XML uses identical attributes or stack-trace formatting.

**Essential evidence:** commit SHA, suite/test case identity, executed count, PASS/FAIL/SKIPPED status, duration, diagnostic error, Java/PostgreSQL/Testcontainers image versions, and test data correlation IDs when needed.

### 13.2. Reports that cannot substitute for each other

| Report | Answers | Does not automatically prove |
|---|---|---|
| Docker daemon preflight | Is the Docker API reachable? | JUnit assertions |
| Image pull result | Did the image download? | PostgreSQL readiness |
| Container logs/health | Is the service process ready? | Business invariants |
| JUnit XML | Which tests ran and passed/failed? | External side effects outside test scope |
| DB readback/assertions | Is committed state right? | Real network delivery if using `MockMvc` |
| Kafka/consumer report | Was the event processed/deduped? | Behavior across all production regions |
| Artifact manifest | Which commit/`testRun` produced the report? | Freshness if stale files were reused |

Never declare "integration OK" from container healthchecks alone. A ready Kafka broker with an unready or mis-offset consumer still breaks business flows.

### 13.3. Avoiding false reports from skipped tests or unexecuted tasks

Patterns to catch:

~~~text
BUILD SUCCESSFUL
0 tests executed
~~~

or:

~~~text
All integration tests skipped: Docker not available
Gradle exit code 0
~~~

When a release gate requires integration evidence, both must register as **NOT RUN/BLOCKED**, never PASS. Use build-tool test discovery settings, XML counters, and suite allowlists to detect them.

Specifically, **Testcontainers skipping when Docker is absent** must never become "all integration tests passed," unless policy requires only unit tests for that event and states the scope explicitly.

### 13.4. Artifact retention, access control, and redaction

Artifacts may contain:

- SQL query parameters or tenant IDs.
- HTTP request/response bodies.
- JDBC URLs, headers, or temporary credentials.
- Application startup logs.
- Full exception stack traces with internal paths.

Before uploading:

1. Never log `Authorization`, DB passwords, registry tokens, or Docker TLS certs.
2. Use synthetic customer data and test-safe identifiers.
3. Bound file counts, log lines, and retention days.
4. Restrict who can download artifacts.
5. Run secret scanning/redaction if required by policy.
6. Never upload home directories, Docker configs, env dumps, or service account tokens.

**Just because a log helps debugging does not make it safe for public artifacts.**

### 13.5. Separating infrastructure status from assertion failures

An error like:

~~~text
No valid Docker environment could be found
~~~

is **`FAIL_INFRA`**, saying nothing about transaction/rollback logic. An error like:

~~~text
Expected reservation count=1, actual=2
PostgreSQL connection and migration succeeded
~~~

is **`FAIL_TEST`** because an invariant was violated. CI dashboards/reports should expose the failure category so the right layer owner acts, rather than labeling everything "flaky."

### 13.6. Never mask a test failure with artifact upload success

When a test step exits non-zero, an upload step running under **`always`** must leave the pipeline red. Never apply `continue-on-error` to required tests or force `exit 0` just so report uploads run.

When aggregating across stages, separate **test execution status** from **report publication status**. A report-storage outage is a separate reporting failure that must not rewrite existing assertion outcomes.

### 13.7. Code coverage does not guarantee integration correctness

High statement/branch coverage does not prove:

- Transactions committed or rolled back on real PostgreSQL.
- Kafka events produced no duplicate business effects.
- HTTP 429/503 dependency errors mapped properly.
- Concurrency prevented overselling.
- Runners hold the permissions needed to launch dependencies.

Coverage is a supporting signal, never a substitute for contract/invariant tests or runner preflights.

## 14. Runner resources: CPU, RAM, disk, network, and concurrency limits

### 14.1. Budget total resources, not just Gradle heap

A Spring integration test job consumes:

~~~text
Runner memory budget
  ├─ Gradle daemon/runner JVM
  ├─ Test worker JVM process/forks (JUnit + Spring ApplicationContext)
  ├─ Docker Engine or DinD service
  ├─ PostgreSQL container + shared buffers
  ├─ Kafka broker container (if used)
  ├─ HTTP stub / Redis / MinIO containers
  ├─ Filesystem cache / page cache
  └─ Log buffers + runner agent
~~~

Giving the JVM excessive heap starves PostgreSQL/Kafka, causing **container OOMKills** or database connection resets. Giving containers too much RAM starves Gradle, slowing Spring TestContext startup or causing `OutOfMemoryError`.

**Never apply one fixed sizing number across all modules.** A PostgreSQL-only suite looks vastly different from PostgreSQL + Kafka + object storage booting together.

### 14.2. Estimating capacity from peak concurrency

Variables to measure:

- **JVM test forks:** Gradle `maxParallelForks` or test task config.
- **JUnit parallel methods/classes:** how many `PostgreSQLContainer` instances boot simultaneously?
- **Concurrent test workers:** how many tasks does each test spawn via `ExecutorService`/virtual threads?
- **Hikari max pool size:** how many connections does each Spring context open?
- **Containers per test context:** PostgreSQL, Kafka, Redis, stubs.
- **Docker daemon memory/storage overhead.**
- **Cold image pull** and registry download bandwidth.

Example:

~~~text
2 Gradle test forks
× 3 JUnit classes running concurrently per fork
× 1 PostgreSQL container / class
= up to 6 PostgreSQL containers initializing simultaneously
~~~

This is a **worst-case capacity estimate**, not a recommended config. If the runner supports only two containers comfortably, tests slow down or time out. Rather than raising deadlines blindly, trim parallelism, share contexts/containers safely, or provision larger runners.

### 14.3. Database connection pools and max_connections

Suppose:

~~~text
Concurrent Spring contexts = 4
Hikari maxPoolSize/context = 10
Potential JDBC connections = 40
~~~

With **one shared PostgreSQL instance** having a low limit, tests hit **`too many clients`** or pool acquisition timeouts. With a dedicated PostgreSQL container per context, connections spread out at the cost of RAM and CPU. Align Hikari and PostgreSQL configs with your actual topology.

Note that adding Java worker threads does not raise JDBC connections. If the pool is small, workers queue for connections, inadvertently testing **pool saturation** instead of just concurrency invariants.

### 14.4. Often-forgotten disk and inode limits

Runner disks hold:

- Docker image layers and downloaded manifests.
- Container writable layers, PostgreSQL WAL/data.
- Kafka topic segments and consumer logs.
- Gradle dependency caches.
- JUnit HTML/XML/artifacts and application logs.
- Temporary files for multipart uploads.

Near disk or inode exhaustion, errors surface as:

~~~text
no space left on device
unable to write PostgreSQL WAL
container exit code 1
image extraction failed
~~~

Never misdiagnose these as transaction-logic failures. Monitor disk **before and after jobs**, cleaning up by ownership. On self-hosted runners, cleanup must not disrupt concurrent jobs on the same host.

### 14.5. Network bandwidth and registry pull storms

Multiple jobs booting Kafka/PostgreSQL images simultaneously can trigger pull storms, hit rate limits, or spike timeouts. Mitigations:

- Approved private registry mirrors.
- Pull-through caches with policies and digest checks.
- Managed image preloading on ephemeral runner images.
- Slim images where behavior under test stays unchanged.
- Capped parallel cold-start jobs.

**Never reuse a database data volume holding stale data to save pull time**; image layer reuse and shared fixture data are completely different things.

### 14.6. OOM, SIGKILL, and accurate retries

When a container dies from memory pressure:

~~~text
PostgreSQL container OOMKilled
JDBC socket reset
JUnit test reports SQLException
~~~

The root cause is **runner capacity**, not faulty SQL business logic. Check exit codes, OOM flags, `dmesg`/Kubernetes termination reasons where permitted, resource graphs, and concurrent container counts—never just retry hoping for luckier scheduling.

### 14.7. Pin Java, Gradle, Docker, and Testcontainers as verified combinations

Compatibility factors:

- Project Java version/bytecode.
- Gradle Wrapper version and JVM support.
- Spring Boot and Spring Framework versions.
- Testcontainers module versions and Docker API compatibility.
- PostgreSQL/Kafka major versions and drivers/protocols.
- Runner OS/architecture and Docker daemon version.

Never "fix" failures by bumping every component to arbitrary versions simultaneously. Upgrade one layer at a time, run migrations and integration suites, and log exact versions in reports.

## 15. Signal-based troubleshooting: which layer failed?

### 15.1. Symptom → suspected boundary → first check matrix

| Symptom | Suspected boundary | First check |
|---|---|---|
| Cannot connect to Docker daemon | Job → Docker API | `docker info`, socket/`DOCKER_HOST`/TLS |
| No valid Docker environment | Testcontainers provider detection | Is Docker API reachable by the **same JVM/user**? |
| Permission denied `docker.sock` | Socket authorization | Runner identity, socket permissions, policy |
| Client certificate rejected | Docker API TLS | Cert path, chain, hostname, expiration |
| Registry unauthorized | Daemon/CLI → registry | Pull token scope, registry login, image path |
| Pull rate limit | Daemon → registry | Authentication, mirror/cache, job concurrency |
| Manifest unknown | Image reference | Name/tag/digest/registry |
| No matching manifest for platform | OCI image ↔ CPU arch | Linux amd64/arm64, multi-arch manifests |
| Container exits early | Image process/container runtime | Exit code + bounded logs |
| Resource reaper cannot connect | Ryuk / helper network | Daemon API, helper ports, runner isolation |
| UnknownHostException: docker | Job DNS/CI services | Is the DinD alias registered and resolvable? |
| JDBC connection refused | JVM → mapped port | `getHost`/`getMappedPort`, override, readiness |
| Password authentication failed | JDBC → PostgreSQL | Test credentials, driver, DB name |
| Relation does not exist | Migration/schema | Did Flyway/Liquibase run on the right `DataSource`? |
| Kafka bootstrap works then fails | Advertised listeners | Broker endpoint returned to JVM/containers |
| HTTP 503 from fake dependency | App/downstream test contract | Stub scenario, retry/error mapping |
| Timeouts only in parallel CI | Resources/lifecycle/fixtures | CPU/RAM, pool, fork count, shared state |
| 0 tests executed | Build/test discovery | JUnit engine, task/source set/tags/filters |
| Tests pass but artifact missing | CI reporting stage | Report paths, permissions, archive condition |

**One error line is never enough to guess the root cause.** This table sets inspection order, never replacing boundary evidence, traces, and logs.

### 15.2. Runbook A — No valid Docker environment

~~~text
Testcontainers initialization:
  Could not find a valid Docker environment
~~~

Triage sequence:

1. Confirm the test JVM is actually running on the expected runner/job image.
2. Run **`docker info`** inside the exact job environment under the same user if possible.
3. Inspect **`DOCKER_HOST`**, sockets, TLS certs, or rootless socket paths.
4. If the CLI works while Java fails, check env vars, process user, and Testcontainers provider compatibility.
5. On Kubernetes/sidecars, confirm a Docker API provider exists rather than `containerd` alone.
6. Never auto-skip the test and report PASS.

**Never** switch an integration suite to H2 just to avoid Docker; the test stops proving PostgreSQL SQL, locking, and transaction semantics.

### 15.3. Runbook B — Image pull failure

~~~text
Failure: registry.example.test/approved/postgres:16-it
Reason: unauthorized
~~~

Check:

1. Does the image reference have the exact registry/repository/tag?
2. Does the token hold pull/read scope for that repo and remain unexpired?
3. Do the Docker CLI **and Testcontainers JVM** read the same auth config/credential helper?
4. Can the daemon reach the registry over DNS/TLS/proxy?
5. Does an arm64 runner require a multi-architecture image?
6. Never paste registry admin tokens into test source or open wide registry access.

If the daemon preloaded the image yet Testcontainers tries pulling anyway, check the **image pull policy** and any mismatched references/digests. Never bypass pull/supply-chain policies unconditionally.

### 15.4. Runbook C — Docker version PASS, PostgreSQL refused

~~~text
docker version: OK
postgres container: RUNNING
Application exception: java.net.ConnectException: Connection refused
~~~

Check:

1. **Where is the JVM?** Host or job container?
2. Do **PostgreSQL's internal port** and Docker's **mapped host port** match what the test expects?
3. Does Spring receive its URL from **`postgres.getJdbcUrl()`** or a hardcoded `application.properties`?
4. Under DinD, is **`TESTCONTAINERS_HOST_OVERRIDE=docker`** appropriate and resolvable via DNS?
5. Do Docker network routes, mapped ports, and firewalls permit JVM access?
6. Has PostgreSQL finished initializing and running migrations?
7. Are credentials and database names accurate?

**Never** replace URLs with `localhost:5432`: it may accidentally hit an unrelated DB on the runner, producing a dangerous false PASS.

### 15.5. Runbook D — Container ready yet Flyway fails

~~~text
PostgreSQL accepts connections
Flyway migration failed: relation already exists
~~~

This is a **schema/migration lifecycle error**, not a Docker daemon issue. Check:

- Is the test database genuinely fresh/empty?
- Was a container reused with an old schema or persistent volume?
- Do migrations run in order against the right schema and user?
- Are overlapping app/test configs running migrations twice?
- Are parallel test classes sharing the same schema?

When resetting the DB, reset only the **test-owned database/namespace**—never drop servers or schemas shared with other suites.

### 15.6. Runbook E — Testcontainers helper/Ryuk fails

~~~text
Container reaper not ready / helper connection refused
~~~

Inspect helper image pulls, Docker daemon API reachability, mapped-port connectivity, and runner network/capability policies. Mechanisms vary by version and environment. Never disable the resource reaper globally without a trustworthy cleanup replacement; passing one CI run while leaking containers is an operational failure.

### 15.7. Runbook F — TLS handshake or proxy errors

~~~text
SSLHandshakeException: PKIX path building failed
~~~

Locate where TLS failed:

- Docker daemon API mTLS?
- OCI registry HTTPS?
- JDBC PostgreSQL TLS?
- HTTP dependency HTTPS?
- Java truststore vs. OS CA store?

Different locations demand different fixes. **Never disable TLS or hostname verification to "fix" CI.** Provision approved CA chains, monitor cert rotation/expiry, configure `proxy`/`no_proxy`, and inspect the Java truststore when JVM trust differs from OS trust.

### 15.8. Runbook G — CI times out while local is stable

Check in order:

1. Is the test spending too long on a **cold image pull**?
2. Do runner CPU/memory/disk suffice, and are containers hitting OOM?
3. Do parallel Gradle/JUnit forks inflate total Hikari connections?
4. Is Spring TestContext caching a context pointing to a stopped container?
5. Does the test rely on **`Thread.sleep`** instead of readiness/event checkpoints?
6. Is a JDBC row lock or unstopped background writer blocking progress?
7. Are fixture tenants/SKUs shared across concurrent tests?

Do not simply multiply timeouts by ten and call it fixed. Separate **startup**, **business operation**, **eventual-state polling**, and **cleanup** deadlines.

## 16. Security hardening: Docker access and secrets are trust boundaries

### 16.1. Threat model of an integration CI job

A Spring Boot test job can execute code from:

- Checked-out source and test files.
- Gradle build scripts and plugins.
- GitHub/GitLab/Jenkins actions and plugins.
- Dockerfiles, container entrypoints, and dependency images.
- The Testcontainers library and images it pulls.
- Application startup migrations and init scripts.

If a job holds a host Docker socket and strong registry/cloud tokens, **a malicious dependency or pull request can abuse those privileges**. Security reviews must evaluate **whether job code is trusted**, not merely whether the Docker daemon starts.

### 16.2. Core principle: never mix trusted and untrusted workloads

~~~mermaid
flowchart TD
    PR[Untrusted pull request] --> U[Ephemeral isolated runner]
    U --> PU[Public/approved images only]
    U --> TU[Unit + isolated integration tests]
    M[Reviewed main/protected branch] --> T[Trusted CI runner]
    T --> O[Scoped OIDC/registry pull access]
    T --> TS[Sandbox integration tests]
    TU --> R[Report without secrets]
    TS --> R
~~~

This is a **privilege separation model**; organizations may add approval gates per policy. Crucially, a fork PR must never automatically obtain cloud admin privileges or access to a shared host's Docker daemon.

### 16.3. The Docker socket is a privilege-escalation path

Mounting:

~~~text
/var/run/docker.sock:/var/run/docker.sock
~~~

into a job container lets code inside the job invoke the host daemon's Docker API. Depending on configuration, it can launch containers with bind mounts or elevated capabilities, read the host filesystem, or disrupt sibling jobs. **Never treat it as a harmless socket.**

Mitigations:

- Use **ephemeral runners** segregated by trust level.
- Use a dedicated per-job daemon where possible, with network and privilege controls.
- Never share runners between production deploy jobs and untrusted tests.
- Restrict Docker API calls via proxies/policies where available, without assuming every Docker command is sandboxed.
- Never leave production secrets on hosts running untrusted code.

### 16.4. Never disable TLS for convenience

Internet workarounds sometimes suggest:

~~~text
DOCKER_TLS_VERIFY=0
insecure-registries=*
curl -k
~~~

Never use these as "general fixes." Each disables authentication on the daemon, registry, or HTTP server, inviting man-in-the-middle attacks or Docker API takeover. Fix trust stores, CA chains, DNS, and network policies on verified infrastructure.

### 16.5. Restrict integration runner network egress

Normal integration tests should contact only:

- Approved OCI registries for image pulls.
- Dependency containers launched by the test itself.
- Internal sandbox endpoints if genuinely required by the test.
- CI artifact/reporting endpoints.

They **never need** access to production databases, production payment gateways, production Kafka topics, or secret-management admin endpoints. Egress policies and sandbox credentials contain blast radius when code or tests misbehave.

Whenever a test sends HTTP to a real address, clarify:

~~~text
Is the URL localhost/Testcontainers stub or an approved sandbox?
Are tenant/user/test data synthetic and isolated?
Could timeouts/retries trigger real side effects?
Is cleanup/reconciliation defined?
~~~

### 16.6. Image signing and action provenance

A private registry is not automatically safe if any job can overwrite tags. Combine:

- Immutable image digests or registry tag immutability.
- Approved publishers/build provenance only.
- Image vulnerability/license scanning with expiring exceptions.
- Pinning CI actions/plugins to reviewed commit SHAs/versions.
- Reviewing third-party action permissions before granting secrets.
- Gradle wrapper distribution checksum verification where required by policy.

**Pinning SHAs proves which code ran, not that the code is vulnerability-free.** Pair it with scanning, review, trust policies, and rotation.

### 16.7. Cache poisoning and credential leakage

Caches accelerate builds yet introduce attack surfaces:

- Gradle dependency caches holding external repository artifacts.
- Docker image caches holding layers pulled by earlier jobs.
- CI cache keys shared across protected and unprotected branches.
- Docker config/credential-helper state lingering on persistent runners.

Never cache secrets, tokens, client TLS private keys, private container volumes, or generated app credentials. Segregate cache namespaces by trust level and verify artifact integrity on reuse.

### 16.8. Read-only registry access suffices for pulls

A typical Testcontainers job needs only **registry pull/read**. It does not need:

- Push/overwrite permissions.
- Tag or repository deletion.
- Service-account creation.
- IAM policy edits.
- Kubernetes cluster administration.

With OIDC/cloud SDKs, scope trust roles tightly to specific repositories and sandbox artifact paths. A **registry write** token just to pull PostgreSQL is dangerously over-scoped.

### 16.9. Credentials in the environment can still leak

When processes share privileges or Docker inspects exist, environment variables can be read if insufficiently isolated. Some tools dump the entire Spring `Environment` on debug. Therefore:

- Use short-lived, narrowly scoped credentials.
- Never embed secrets in Java exception messages.
- Never expose `/actuator/env` publicly on test servers.
- Avoid Spring debug startup logs that dump all properties.
- Never archive raw Docker inspect JSON in artifacts.
- Check permissions on temporary files.

Never assume CI masking catches every copy or encoding variant of a secret.

## 17. Reproducibility: reproducing the exact environment when CI goes red

### 17.1. Record configuration, never secrets

When a failure occurs, a runbook needs:

~~~text
CI commit SHA / test run ID
Runner OS + architecture
Java runtime version
Gradle wrapper version
Docker daemon version
Testcontainers library version
Image names + approved digests
Network topology: host / socket / DinD / remote
Test JVM location: host vs job container
Whether TESTCONTAINERS_HOST_OVERRIDE was set
Test task name + discovered/executed count
Spring profile, DB migration version (without leaking credentials)
First failed boundary and categorized cause
~~~

These details distinguish:

~~~text
Bug occurs only on a new image
vs
Network topology changed
vs
A test fixture was shared
vs
Testcontainers/driver library behavior changed
~~~

Never put **`DOCKER_CERT_PATH` contents**, `REGISTRY_PULL_TOKEN`, or DB passwords into reports for "easier debugging."

### 17.2. Avoid floating latest tags on both test dependencies and runner images

A hard-to-reproduce pipeline:

~~~text
Runner: ubuntu-latest
Job image: java:latest
PostgreSQL: postgres:latest
Kafka: latest
Testcontainers dependencies: latest.release
~~~

Every piece can shift on a different day. Today's PASS may run different binaries tomorrow.

Better design:

- Controlled runner images/versions or recorded exact revisions.
- JDK 21 or the project toolchain's pinned version.
- Committed Gradle Wrapper with checksum policy.
- Pinned PostgreSQL/Kafka major versions, ideally with approved digests.
- Testcontainers modules/BOM locked via dependency management.
- Versioned SQL migrations with clear history.

Upgrades are welcome—just make them **deliberate, PR-reviewed, and regression-tested**.

### 17.3. Fixture isolation matters as much as image pinning

Two runs on the exact same PostgreSQL image with different state yield different outcomes:

~~~text
Run A:
  tenant=shared, sku=S, stock=3
  leaves 2 reservation rows

Run B:
  tenant=shared, sku=S, expects 0 rows
  fails even if app code unchanged
~~~

Use distinct tenants/`testRunId`/SKUs, committed setup state, and test-owned cleanup. For Kafka, Redis, and S3, isolate topic key prefixes, cache namespaces, and object key prefixes.

Never copy persistent production-like database snapshots containing real customer data for "more realistic data." When realistic data is needed, build **synthetic fixtures** matching schemas and constraints under clear governance.

### 17.4. Context/container lifecycles are a common source of mysterious diffs

If Spring TestContext caches a context tied to a stopped container, later classes fail in CI yet pass when run standalone. To reproduce:

1. Run the same class set and parallelism as CI.
2. Check container start/stop timestamps.
3. Verify the context's JDBC URL points to a live endpoint (without printing passwords).
4. Inspect dynamic property registration and context cache keys.
5. Align shared containers or context eviction if lifecycle changes are needed.

Never slap **`@DirtiesContext`** onto every test blindly; rebuilding contexts repeatedly slows CI and fails to cure fixture data leakage.

### 17.5. Meaningful reruns vs. retrying just to turn green

When CI fails:

- **Rerunning the exact commit/env/images** helps determine scheduling sensitivity.
- **Replaying a test data seed** helps reproduce concurrency scenarios.
- **Fault injection** at the identified boundary reproduces errors reliably.

Still, passing on attempt 3 **does not erase failures on attempts 1 and 2**. Flaky suites must be investigated; preserve failure history rather than showing only the last green status.

### 17.6. Invariants to verify once the runner is ready

Once Docker, images, and networking succeed, the real integration test begins. For reservations:

\[
\text{stockBefore} =
\text{stockAfter} + \text{totalCommittedReserved}
\]

For idempotent replay:

~~~text
same tenant + requestId + payload
  → same reservationId
  → no additional DB row
  → no second decrement
~~~

For Kafka outbox:

~~~text
one committed reservation
  → one durable event intent
  → eventual consumer projection by eventId
  → duplicate delivery does not double-apply effect
~~~

**A healthy runner is only the prerequisite, never the test conclusion.** If PostgreSQL and Kafka start cleanly yet transaction/side-effect assertions fail, the pipeline must FAIL.

## 18. Runner preparation anti-patterns and alternatives

### 18.1. Checking only the Docker CLI

~~~bash
docker --version
./gradlew integrationTest
~~~

The CLI can exist while the daemon is stopped or socket access is denied. Run **`docker version` + `docker info`** and confirm the job user and Testcontainers can control the daemon.

### 18.2. Hardcoding localhost:5432

~~~properties
spring.datasource.url=jdbc:postgresql://localhost:5432/integration
~~~

Inside DinD or job containers, `localhost` points to the wrong namespace; on shared runners, another unrelated DB might own that port. Use **`PostgreSQLContainer.getJdbcUrl()`**, dynamic properties, and proper network topology.

### 18.3. Using latest for every image

~~~java
new PostgreSQLContainer<>("postgres:latest");
~~~

Silent major-version bumps break migrations and alter image contents unpredictably. Use **approved majors/tags/digests** with controlled upgrade and regression testing.

### 18.4. Copying production database passwords into CI variables

PostgreSQL integration tests should mostly use ephemeral test DB container credentials. If a remote sandbox is truly needed, issue short-lived, sandbox-only tokens. Never store production admin secrets just to spin up disposable test databases.

### 18.5. Disabling TLS to bypass certificate errors

~~~text
SSLHandshakeException
→ disable verification
→ green pipeline
~~~

This is never a valid fix. Distinguish registry TLS, Docker API TLS, JDBC TLS, and HTTP dependency TLS, then provision proper CA/hostname trust.

### 18.6. Running untrusted PRs on privileged self-hosted runners

When executed PR code reaches a Docker socket, registry token, or powerful cloud role, attackers can abuse those rights. Separate runners by trust level and withhold secrets from untrusted jobs. Never waive threat models just because "the job only runs tests."

### 18.7. Disabling Ryuk/resource cleanup without replacement

A job may PASS while leaking containers, networks, and volumes. Over time, disks fill, ports collide, or stale test data lingers. If policy disables the reaper, implement job-owned cleanup and monitor resource quotas.

### 18.8. Waiting for readiness with Thread.sleep

~~~java
postgres.start();
Thread.sleep(2000);
runBusinessTest();
~~~

Sleeping neither proves DB readiness nor adapts to fast runners. Use Testcontainers modules/wait strategies, startup timeouts, and dedicated migration readiness checks.

### 18.9. Green build when the integration task is skipped

~~~text
Gradle test: BUILD SUCCESSFUL
integrationTest: task not configured / skipped
CI status: green
~~~

When release gates require integration suites, detect **NO TESTS** and report `NOT RUN`/`FAIL_SETUP`. Never equate successful compilation with integration verification.

### 18.10. Running destructive global Docker prunes on shared runners

A global prune can wipe active images or volumes belonging to sibling jobs. Use ephemeral runners or clean up containers strictly by ownership labels/`testRunId`. On shared Docker daemons, global pruning belongs to administrators—never individual test jobs.

### 18.11. Printing all environment variables to debug

~~~bash
# Anti-pattern: strictly avoid in jobs holding secrets.
printenv
~~~

It exposes OIDC tokens, registry credentials, DB URLs, and Java system properties. Replace with a **non-sensitive allowlist**: runner OS/arch, Java version, Docker daemon version, image digest, and error category.

### 18.12. Sharing one PostgreSQL database across all tests

When concurrent tests share `tenant=TEST` and `SKU=DEFAULT`, stock counts and row counts corrupt each other. Use distinct fixture namespaces, foreign-key-ordered cleanup, and clear transaction boundaries. Never wipe the entire DB while other tests run.

### 18.13. Treating a running container as integration PASS

`docker ps` shows only that the container process is alive; it proves nothing about migrations, DB transactions, HTTP dependencies, or Kafka consumers. Tests need **JUnit assertions and real readbacks**; keep Docker health and integration results distinct.

### 18.14. Reusing one credential across all layers

A registry read token is not a Docker daemon TLS cert; a PostgreSQL username is not a Kafka SASL identity; an OIDC role does not run JDBC queries itself. Name and scope credentials strictly by resource, principal, scope, and purpose.

### 18.15. Masking infrastructure failures with infinite retries

When a registry returns unauthorized or a Docker socket denies permission, retrying 20 times wastes capacity and bloats logs with potentially sensitive details. Separate non-retryable config errors from transient rate limits/network blips handled with bounded backoff.

## 19. Case study: taking a CI run from red to trustworthy evidence

### 19.1. Context

An application exposes:

~~~http
POST /v1/reservations
Idempotency-Key: <unique UUID>
Content-Type: application/json

{"sku":"SKU-42","quantity":1}
~~~

Test expectations:

- HTTP 201 when stock is available.
- PostgreSQL commits one reservation.
- Replaying the same key creates no duplicates.
- Remaining stock never goes negative under concurrent requests.
- Kafka outbox intent is recorded if messaging is enabled.

The job runs inside a GitLab container using a DinD service to start PostgreSQL.

### 19.2. Failure 1: Does Docker CLI see the daemon?

~~~text
docker --version → Docker CLI present
docker info → Cannot connect to Docker daemon
~~~

**Conclusion:** failure at **job → Docker API**; zero evidence about PostgreSQL yet. Inspect DinD service DNS, TLS cert volume, `DOCKER_HOST`, and runner privileges. Do not touch Spring datasource settings.

After fixing topology:

~~~text
docker version → Client + Server versions visible
docker info → Server OS=linux; architecture valid
~~~

### 19.3. Failure 2: Pulling a private image

~~~text
Testcontainers: unable to pull registry image
Reason: unauthorized
~~~

**Conclusion:** **registry auth/approved image reference** failure. Use a pull-only token for the target repo and align `DOCKER_CONFIG` between CLI and test JVM; never paste admin passwords into source.

After fixing:

~~~text
Docker image pull: PASS
Container creation: PASS
~~~

### 19.4. Failure 3: JDBC connection refused

~~~text
PostgreSQL container: running
JDBC URL: jdbc:postgresql://localhost:32791/integration_db
Job JVM: inside GitLab job container
~~~

**Conclusion:** the mapped port is not on the **job's `localhost`**. Under DinD, verify the **`docker`** alias + routable host override and read dynamic JDBC URLs from Testcontainers. Do not guess internal port 5432 instead.

After fixing:

~~~text
PostgreSQL readiness: PASS
Flyway migration: PASS
SELECT 1: PASS
~~~

### 19.5. Failure 4: Business test FAILS even though infrastructure PASSED

~~~text
JUnit:
  HTTP 201 returned
  Expected reservation rows=1; actual=2
  Expected stockAfter=4; actual=3
~~~

**Conclusion:** you now have evidence of a **business regression**, likely around idempotency or transactions. Do not blame Docker; fix application code and re-test. Returning HTTP 201 with corrupt database writes cannot be excused by a green Docker preflight.

### 19.6. After the fix: final report

~~~text
Runner/daemon: validated
Image pull: approved and authenticated
Mapped host/port: routable from JVM
PostgreSQL ready and migrated
JUnit integration cases: executed > 0
Reservation happy path: PASS
Idempotent replay: PASS
Out-of-stock rollback: PASS
Concurrency invariant: PASS
JUnit XML/artifact: published without secrets
Cleanup: job-owned resources released
~~~

Only with complete evidence should the pipeline report **module integration tests PASS within executed scope**. If Kafka tests were absent from this suite, never claim "Kafka integration verified" just because PostgreSQL tests succeeded.

### 19.7. Takeaways from the case study

A red pipeline can hide **multiple sequential defects**; fixing layer one uncovers layer two. Layering checks as:

~~~text
Docker API → Registry/Image → Network → Service readiness
    → Migration/Spring context → Business test → Report
~~~

keeps investigations systematic and avoids "fixes" like disabling security, dropping tests, or raising timeouts blindly.

## 20. End-to-end runbook: provisioning a runner from scratch

### 20.1. Inputs to identify upfront

Before configuring CI, gather:

~~~text
Pipeline provider: GitHub / GitLab / Jenkins / other
Job location: host JVM / container JVM
Docker endpoint: Unix socket / TLS DinD / remote daemon
Runner trust level: trusted branch / untrusted PR
Host OS / architecture / resource quota
Approved JDK + Gradle version
Approved PostgreSQL/Kafka/Redis images + registry
Registry pull authentication method
Expected mapped-port host from test JVM
Required migrations and test suites
Expected JUnit report path / release policy
Cleanup and artifact retention owner
~~~

Without knowing where the job JVM runs, you have no basis for setting `TESTCONTAINERS_HOST_OVERRIDE` or JDBC URLs.

### 20.2. Step 1 — Verify the runner holds no excess privileges

- What code sources can reach this runner?
- Are production cloud/database secrets present?
- Does the job need public or private images?
- Are Docker sockets/privileged mode permitted?
- Is an ephemeral runner or isolated per-job daemon available for trusted jobs?

**For untrusted PRs**, never escalate runner privileges or grant private registry secrets just to make Docker preflight pass.

### 20.3. Step 2 — Verify Java and the Docker API

~~~bash
set -eu
java -version
./gradlew --version
docker version
docker info --format '{{.ServerVersion}} {{.OSType}} {{.Architecture}}'
~~~

Under DinD, verify service hostnames/certs first; under host sockets, verify runner user permissions. Do not proceed to image pulls until the Docker API responds.

### 20.4. Step 3 — Pull approved images

1. Verify image reference, digest, and platform.
2. If private, supply a pull-only token.
3. Verify CLI/Java access the right authentication context.
4. Check registry DNS/TLS/proxy/rate limits.
5. Pull the image and log **reference + digest**, never credentials.

Never run images of unknown provenance on runners holding secrets.

### 20.5. Step 4 — Run a real Testcontainers smoke test

Prefer the small JUnit test from Section 7:

- `PostgreSQLContainer` starts from the real JVM.
- Spring receives dynamic JDBC URLs and test credentials.
- The database completes startup and migrations.
- A real SQL `INSERT`/`SELECT`/`DELETE` executes cleanly on that DB.

If the Docker CLI smoke test PASSES yet JUnit fails, diagnose Testcontainers startup, endpoints, and the Java environment—do not assume Docker is verified end-to-end.

### 20.6. Step 5 — Run API/service integration tests

Ensure:

- Test fixtures use isolated tenant/SKU/`requestId` values.
- Real services run through Spring proxies and transactions.
- HTTP or message contracts are verified within scope.
- Database readbacks check post-commit state, rollbacks, and idempotency.
- Async paths enforce deadlines and checkpoints.
- No unexpected exceptions are swallowed by `Future`s or background tasks.

### 20.7. Step 6 — Verify reports and cleanup

Before marking success:

~~~text
Integration test task actually invoked?  YES
Discovered/executed integration tests?   > 0
Required suites present?                 YES
All required assertions passed?          YES
JUnit XML readable and current?          YES
Artifacts sanitized and retained?        YES
Docker resources cleaned/owned?          YES
Runner secrets scoped and expired?       YES
~~~

If Docker preflight FAILS leaving empty JUnit reports, the outcome is **infrastructure blocked**, not test success. If tests FAIL while report upload succeeds, the pipeline remains **FAIL**.

### 20.8. Procedure when upgrading images or CI runners

When upgrading runner images, Docker daemons, Testcontainers, PostgreSQL, or Java:

1. Document the exact component/version change.
2. Run preflight on the new runner.
3. Verify architecture and registry authentication.
4. Execute the Testcontainers smoke test.
5. Run schema migration integration tests.
6. Run contract/transaction/concurrency suites.
7. Compare startup times, resource usage, and reports against baseline.
8. Roll back the version upon any unexplained regression.

Never upgrade everything at once and call "a couple green reruns" proof of compatibility.

## 21. Hands-on exercises and evaluation criteria

### Exercise A — Docker CLI present but daemon unreachable

Given log:

~~~text
$ docker --version
Docker version ... (CLI)

$ docker info
Cannot connect to the Docker daemon at unix:///var/run/docker.sock
~~~

**Tasks:**

1. Identify the failing boundary (JVM/JDBC or job→Docker API?).
2. List at least three causes: stopped daemon, user/socket permissions, wrong `DOCKER_HOST`.
3. Propose a preflight that prints no secrets.
4. Explain why editing the JDBC URL cannot fix this.
5. State the policy if the job runs an untrusted pull request: should the user be added to the `docker` group or a privileged self-hosted runner?

**Passing criteria:** Never report PostgreSQL integration PASS; never grant dangerous Docker privileges to untrusted code.

### Exercise B — Localhost inside DinD

Infrastructure:

~~~text
GitLab job container: JVM + Gradle
GitLab DinD service: alias docker, TLS port 2376
PostgreSQL container internal port: 5432
Published port on DinD: 32791
JDBC URL currently points at localhost:32791
~~~

**Tasks:**

1. Diagram the network namespaces of the job, DinD, and PostgreSQL.
2. Explain why the job's `localhost` differs from DinD's `localhost`.
3. Configure `DOCKER_HOST`, TLS, and host override appropriately.
4. Use `PostgreSQLContainer.getJdbcUrl()` instead of guessing a static URL.
5. Define two connectivity checks: Docker API first, JDBC protocol second.
6. Identify when `TESTCONTAINERS_HOST_OVERRIDE=docker` should *not* be set.

**Passing criteria:** Clearly separates **daemon control endpoints** from **service mapped-port endpoints**.

### Exercise C — Private registry with least-privilege pull

The registry holds private approved images:

~~~text
registry.example.test/approved/postgres:16-it
~~~

**Tasks:**

- Create a **read/pull-only** registry token.
- Supply it via the CI secret store to trusted jobs only, never committing to the repo.
- Log into Docker using **`--password-stdin`**.
- Isolate `DOCKER_CONFIG` and delete it after the job.
- Ensure the Testcontainers JVM reads the Docker auth context under the right user.
- Disable shell xtrace when handling secrets.
- For fork PRs, propose a test branch avoiding private secrets.

**Passing criteria:** Zero credentials appear in source code, process args, JUnit logs, or artifacts.

### Exercise D — Image pinning and runner architectures

Given two runners:

~~~text
Runner 1: linux/amd64
Runner 2: linux/arm64
Image A: postgres:latest
Image B: approved digest supporting both platforms
~~~

**Tasks:**

1. Explain the risks of `latest` and mutable tags.
2. Inspect image manifests/platforms and Docker architecture.
3. Explain when QEMU emulation slows CI down.
4. Design a digest-approval and image-scanning policy.
5. Describe upgrading PostgreSQL major versions without inadvertently breaking migrations.

**Passing criteria:** Never invent fake digests; never treat pinned tags as automatic security guarantees.

### Exercise E — Readiness and Spring migrations

A PostgreSQL container is **RUNNING**, yet JUnit receives:

~~~text
relation "reservations" does not exist
~~~

**Tasks:**

- Verify DB connectivity and schema/migration history.
- Distinguish database readiness from application migration completion.
- Check Spring profiles, `DataSource` URLs, schemas, and Flyway/Liquibase enablement.
- Design readiness checks without `Thread.sleep`.
- Verify fixtures commit before HTTP/worker threads run.

**Passing criteria:** Diagnoses migrations/schemas rather than vaguely blaming Docker startup.

### Exercise F — Expired TLS certificates

Three failures occur across different jobs:

~~~text
1. Docker API client certificate rejected
2. Registry HTTPS handshake failed
3. Java RestClient PKIX path building failed
~~~

**Tasks:** Identify the **three trust boundaries**, which CA/cert stores to inspect, client/server cert roles, and renewal ownership. Explain why disabling TLS verification is wrong for all three. Add protections keeping certificate files out of artifacts.

**Passing criteria:** Never confuse Docker daemon credentials with registry tokens or HTTP service tokens.

### Exercise G — GitHub Actions discovers no integration tests

CI output:

~~~text
Docker preflight PASS
Gradle BUILD SUCCESSFUL
JUnit report: zero integration test cases
Pipeline green
~~~

**Tasks:**

1. Verify whether Gradle's `integrationTest` task exists and ran.
2. Check JUnit engines, source sets, filters, tags, and test discovery.
3. Add a gate that fails when a required integration suite executes zero tests.
4. Upload JUnit XML with **`always`** even when tests fail.
5. Preserve test failure exit status; never use `continue-on-error` to turn failures green.

**Passing criteria:** Reports **`NOT RUN`/`FAIL_SETUP`**, never marking a zero-test run as PASS.

### Exercise H — Fork PRs and secret scope

A `pull_request` workflow automatically checks out code from any fork. Someone wants to attach the **Docker host socket**, a **cloud admin token**, and a **registry push token** to "test the full environment."

**Tasks:**

- Analyze the threat model across test sources, Gradle scripts, and Dockerfiles.
- Point out every excessive permission.
- Design untrusted jobs on isolated ephemeral runners with zero production secrets.
- Design trusted branch jobs using scoped OIDC identities and read-only registry access.
- Highlight risks of shared caches and action/plugin dependencies.

**Passing criteria:** Never run untrusted code on privileged shared runners; never copy long-lived credentials into source.

### Exercise I — Testcontainers/Ryuk and cleanup

A self-hosted runner executes 100 pipelines/day. After one week, Docker disk nears full; logs show multiple failed resource-reaper startups.

**Tasks:**

1. Distinguish image layers, writable layers, volumes, and stale networks.
2. Inspect helper/reaper startup and Docker API/network permissions.
3. Design **job-owned cleanup** using ownership labels where appropriate.
4. Explain the risks of disabling Ryuk without a replacement.
5. Explain the risks of host-wide Docker prunes while sibling jobs run.
6. Recommend ephemeral runners or quotas/monitoring.

**Passing criteria:** Never solve full disks by deleting another job's data.

### Exercise J — Connection pools and runner capacity

A runner has 4 vCPUs and limited RAM; three JUnit classes run in parallel, each starting Kafka + PostgreSQL with Hikari pool size 10.

**Tasks:**

- Tabulate peak containers, JVM forks, and JDBC connections.
- Distinguish Hikari pool timeouts, PostgreSQL `max_connections`, and Docker OOMs.
- Reduce test parallelism or increase capacity thoughtfully.
- Separate cold pull/startup latency from business latency.
- Ensure business assertions are not weakened to "at least one request succeeded" to mask resource errors.

**Passing criteria:** Sizing rests on measurements and topology rather than raising timeouts or spawning extra threads.

### Exercise K — HTTP stub in a different network namespace from the app

A Spring Boot app runs inside a Docker container; `MockWebServer` runs inside the **job JVM**. The app calls `http://localhost:12345` and gets connection refused.

**Tasks:**

1. Clarify what `localhost` means inside the app container.
2. Design an HTTP stub container sharing a Docker network alias, or a routable host-gateway setup.
3. Avoid using Docker alias hostnames from the job JVM when the JVM sits outside that network.
4. Verify method, path, query params, and body across the TCP boundary.
5. Explain when HTTPS/TLS certs are required on the stub.

**Passing criteria:** Understands both **app→stub** and **JVM→container** directions.

### Exercise L — Classifying four sequential failures

A pipeline hits four incidents in succession:

~~~text
Run 1: Docker daemon not reachable
Run 2: Image unauthorized
Run 3: JDBC connection refused
Run 4: HTTP 201 yet two reservation rows for one requestId
~~~

**Tasks:**

1. Classify each as **`FAIL_INFRA`/`IMAGE`/`NETWORK`/`FAIL_TEST`**.
2. Assign the immediate next diagnostic step for each.
3. Specify the evidence required before claiming a Spring business invariant failed.
4. Design logs/reports excluding secrets.
5. Write final PASS criteria covering test counts, JUnit XML, and cleanup.

**Passing criteria:** Never label every red CI run "flaky Docker," and never treat `docker info` PASS as business integration PASS.

## 22. Operational checklist for Docker, images, networking, and credentials on CI runners

### 22.1. Runner and execution boundaries

- [ ] Know whether the **JVM runs on the host or inside a job container**.
- [ ] Know whether the Docker daemon runs on the **host, a DinD service, or a remote machine**.
- [ ] Know whether the runner handles **trusted code or untrusted PRs**.
- [ ] Docker API access is verified from the **exact principal running the test JVM**.
- [ ] Docker CLI version is never treated as proof the daemon is reachable.
- [ ] Docker socket permissions/remote TLS are verified and governed cleanly.
- [ ] The Docker API is never exposed publicly or unauthenticated.
- [ ] Docker host sockets and privileged mode are withheld from untrusted shared runners.
- [ ] Rootless/Kubernetes/remote topologies are verified with a Docker-compatible Testcontainers provider.
- [ ] Clear ownership exists for runner cleanup and artifact/secret access controls.

### 22.2. Java, Gradle, and Testcontainers

- [ ] JDK version matches app and test toolchains.
- [ ] Gradle wrapper is present and verified for version/integrity per policy.
- [ ] JUnit Jupiter engine and Testcontainers modules use compatible dependency management.
- [ ] Versions are never mass-bumped to `latest` just to patch CI errors.
- [ ] Spring TestContext genuinely boots with container-supplied datasources.
- [ ] `PostgreSQLContainer` starts and yields a valid JDBC URL.
- [ ] `@DynamicPropertySource` or equivalent injects accurate URLs, usernames, and passwords into Spring.
- [ ] Production endpoints or `localhost:5432` are never hardcoded when topology differs.
- [ ] Migrations complete on the test database before business assertions run.
- [ ] Spring context cache never reuses connections to stopped containers.
- [ ] Tests never rely on test-thread rollbacks to erase worker/Kafka/HTTP side effects.
- [ ] Fixture namespaces isolate tenants/SKUs/`testRunId`s with owned cleanup.

### 22.3. Images and registries

- [ ] **All** images are inventoried: job, PostgreSQL, Kafka, Redis, HTTP stubs, helpers/reapers.
- [ ] Image sources and repositories are approved.
- [ ] Tags, major versions, or digests are chosen deliberately, avoiding `latest`.
- [ ] CPU architecture matches image manifests.
- [ ] Image pulls succeed from the exact daemon used in jobs.
- [ ] Registry DNS/TLS/CA/proxy settings are configured properly.
- [ ] Tokens grant pull-only access when jobs do not push images.
- [ ] Testcontainers JVM uses the same Docker client auth config/credential helper.
- [ ] Pull rate limits are mitigated via mirrors, caches, auth, and concurrency caps.
- [ ] Image scanning, provenance, and updates satisfy supply-chain policy.
- [ ] Image caching stays separate from container data/fixture reuse.
- [ ] Registry secrets are never written into Dockerfiles, logs, or artifacts.

### 22.4. Networking and dynamic ports

- [ ] `localhost` is clearly distinguished across **host, job, DinD, and dependency containers**.
- [ ] `DOCKER_HOST` targets the exact Docker daemon API endpoint.
- [ ] `DOCKER_TLS_VERIFY`/`DOCKER_CERT_PATH` are set only when TLS applies and with valid certs.
- [ ] `TESTCONTAINERS_HOST_OVERRIDE` is set only when required, using a host routable from the JVM.
- [ ] PostgreSQL JDBC URLs use dynamically mapped hosts/ports rather than guessed ports.
- [ ] Container-to-container traffic uses network aliases and internal ports on the shared Docker network.
- [ ] JVMs outside the Docker network never rely on internal container aliases.
- [ ] CI service alias `docker` resolves properly under DinD.
- [ ] Mapped TCP ports are unblocked by firewalls, proxies, and network policies.
- [ ] IPv4/IPv6 and DNS resolution match listener and routing setups.
- [ ] Kafka advertised listeners/bootstrap endpoints align with JVM/consumer viewpoints.
- [ ] HTTP stub URLs match where the application process executes.
- [ ] DNS, TCP, TLS, auth, and readiness are verified layer by layer.

### 22.5. Readiness, capacity, and cleanup

- [ ] A **running** container is never equated with a **ready** service.
- [ ] Appropriate wait strategies/protocol probes verify PostgreSQL, Kafka, and other services.
- [ ] Startup timeouts are finite—never bare `Thread.sleep`.
- [ ] DB migrations and fixture seeds finish before requests run.
- [ ] JVM heap + DB/broker containers + Docker daemon fit the resource budget.
- [ ] Gradle forks, JUnit parallel tests, and concurrent containers are accounted for.
- [ ] Hikari pool sizes and PostgreSQL connections fit topology.
- [ ] Runner disk and inodes accommodate image layers, DB WAL, Kafka logs, and reports.
- [ ] Image pull concurrency and network bandwidth avoid rate-limit storms.
- [ ] Resource reaper/Ryuk is never disabled without replacement cleanup.
- [ ] Self-hosted runners perform owner-scoped cleanup rather than indiscriminate global prunes.
- [ ] Workers/background consumers stop or reach checkpoints before fixture cleanup.
- [ ] Timeouts distinguish startup, business SLAs, eventual consistency, jobs, and shutdown.

### 22.6. Secrets, trust, and supply chain

- [ ] Registry pull tokens stay separate from Docker daemon TLS client credentials.
- [ ] Test database users never use production passwords.
- [ ] Cloud sandbox access prefers OIDC or short-lived narrowly scoped credentials.
- [ ] OIDC trust policies constrain repository, branch, audience, and workflow.
- [ ] Protected and untrusted workflows never share secrets or privileged runners.
- [ ] CI actions, plugins, and images are reviewed and pinned per policy.
- [ ] Raw environment variables, tokens, `Authorization` headers, and client certs are never printed.
- [ ] Docker configs and temporary secret files are never cached or uploaded.
- [ ] Logs and error reports are redacted with bounded retention and access controls.
- [ ] TLS/certificate verification is never disabled to make tests pass.
- [ ] Runner egress never reaches production systems for integration test sandboxes.
- [ ] Secrets have owners, rotation schedules, and compromise revocation plans.

### 22.7. Reporting and release gates

- [ ] Test tasks are actually configured and invoked; no missing or skipped tasks.
- [ ] JUnit/XML reports confirm **executed tests > 0** across required suites.
- [ ] Skipped/`NOT RUN` states are never equated with PASS.
- [ ] CI distinguishes **`FAIL_INFRA`**, **`FAIL_SETUP`**, **`FAIL_TEST`**, and **report publication failures**.
- [ ] Docker preflight PASS never replaces business integration assertions.
- [ ] Test failure exit codes stay preserved even when artifact uploads succeed.
- [ ] Artifacts are published on failures without containing secrets.
- [ ] Reports link to exact commits, test runs, and image/runtime versions.
- [ ] PostgreSQL readbacks verify committed/rolled-back business transactions.
- [ ] API outcomes, idempotency, and concurrency invariants are verified per module.
- [ ] Kafka/outbox/HTTP/storage are tested when in scope without claiming unverified coverage.
- [ ] Runbooks cover daemon, pull, network, TLS, readiness, resource, and migration failures.
- [ ] Pipelines mark completion only after cleanup and report gates satisfy policy.

## 23. Summary and key principles to remember

A reliable runner is built in sequence: **permissions → Docker API → images → networking → readiness → Spring/Testcontainers → assertions → reporting → cleanup**:

~~~mermaid
flowchart LR
    A[Trusted runner + least privilege] --> B[Docker API reachable]
    B --> C[Approved image pull]
    C --> D[Network + mapped ports]
    D --> E[Service ready + migration]
    E --> F[JUnit integration assertions]
    F --> G[JUnit XML + evidence]
    G --> H[Owned cleanup]
~~~

Remember four core rules:

1. **A reachable Docker daemon does not mean a reachable database.** Docker sockets/`DOCKER_HOST` are the **container control** path; `getHost`/`getMappedPort`/JDBC URLs are the **service connection** path. Under DinD, they can involve two distinct hostnames and ports.
2. **Pullable images are not automatically safe or suitable.** Govern registry permissions, provenance, digests/versions, CPU architecture, and CA/TLS. Image layers can be cached, while business fixtures must stay isolated.
3. **Grant credentials strictly by resource and trust level.** Registry pull tokens, Docker API TLS certs, PostgreSQL test passwords, and cloud OIDC roles are not interchangeable. Privileged runners and Docker sockets must never run untrusted code with secret access.
4. **Green CI matters only when tests actually run and check real behavior.** Docker preflight, PostgreSQL readiness, and JUnit XML represent distinct evidence layers. If integration tests did not execute, report **`NOT RUN`**, never PASS; if tests fail, successful artifact uploads must never alter that failure.

With **JUnit, Spring TestContext, Testcontainers, PostgreSQL, and HTTP/messaging dependencies**, provision runners according to real topology, wire dynamic endpoints and isolated fixtures, and build layered preflights. When failures arise, diagnose **Docker API, registry, network, readiness, migrations, application, or business assertions** accurately before changing anything. That is the foundation for stable, auditable CI integration tests without trading away security for a green build.
