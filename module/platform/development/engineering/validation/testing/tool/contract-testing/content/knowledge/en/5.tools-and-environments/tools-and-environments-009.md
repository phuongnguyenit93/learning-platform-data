# Preparing a Local Environment with Docker When Needed

## 1. Is Docker Required to Learn Contract Testing?

**No.** To get started with *contract testing*, a Java/Spring project can run directly on the developer's machine:

- Consumer tests using Pact JVM spin up the **Pact Mock Server** during JUnit execution, send HTTP requests from the real client, and generate pact files.
- Provider verification can start Spring Boot via `@SpringBootTest` or point to a locally running provider, then verify pact files in a directory or contracts fetched from a Broker.
- Spring Cloud Contract can generate and run provider tests and create stubs with suitable build configuration without packaging every service into containers.

Docker becomes useful when practice needs **dependent infrastructure that can be created and destroyed quickly**, such as a Pact Broker to share contracts and verification results, PostgreSQL to persist Broker data, or a dedicated database for provider tests. Docker reduces differences across team members' machines and makes environments reproducible; it does not by itself replace consumer tests, provider verification, or data preparation logic.

In the `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING` module, the goal is practicing Pact JVM, Pact Broker, and Spring Cloud Contract in Java/Spring, isolating data, managing contract versions, detecting compatibility-breaking changes, and wiring CI/CD. Therefore, the right question is not "how do I containerize the whole system?" but **"which dependency is currently missing to complete the contract testing loop?"**

## 2. Choosing the Environment Level Based on Needs

Do not spin up a complex Docker Compose stack just to run a single consumer Pact test. Pick the simplest level that produces the desired evidence.

| Scenario | Need Docker? | Suitable Environment | Evidence Obtained |
|---|---|---|---|
| Consumer creates pact for `GET /v1/inventory/{sku}` | No | JUnit + Pact mock server running in JVM | Client sends valid requests and understands sample responses |
| Spring provider verifies pact using in-memory fixtures | No | Spring Boot test + Pact verifier | Provider executes interactions accurately |
| Provider must use real PostgreSQL instead of H2 | Depends | Testcontainers or local test DB | Tests provider against a more representative database |
| Multiple projects need to publish pacts and verifications independently | Helpful | Pact Broker + database on Docker Compose or managed Broker | Contracts, versions, and results are shared |
| Testing `can-i-deploy` against environment metadata | Needs a Broker with relevant data | Local, staging, or managed Broker | Compatibility assessment based on recorded versions |
| Consumer uses stubs instead of provider in tests | Not required | JVM mock/stub or Pact stub server depending on workflow | Tests client against simulated interface |
| Testing gateway, network policies, or real message broker | Often useful though not always sufficient | Dedicated container/test environment | Checks integration properties outside basic pact scope |

**Selection principle:** initial runs can use local Pact files; add a Broker when managing multiple versions; containerize only dependencies that need reproducibility. The pilot goal is a reliable path from consumer tests to provider verification, not the number of containers started.

## 3. Typical Local Architecture

Suppose `order-service` consumes the `GET /v1/inventory/{sku}` API of `inventory-service`.

~~~mermaid
flowchart LR
    subgraph Host["Developer machine"]
        CT["order-service: JUnit + Pact Mock Server"]
        PT["inventory-service: Spring Boot + Pact Verifier"]
        CL["Docker CLI / Compose"]
    end
    subgraph Docker["Docker Engine: internal Compose network"]
        PB["Pact Broker :9292"]
        PG["PostgreSQL :5432"]
        PB --> PG
    end
    CT -->|"Publish pact via localhost:9292"| PB
    PT -->|"Fetch pacts and send verification"| PB
    CL --> Docker
    CT -.->|"No container needed"| CT
~~~

In this architecture, **Java/Spring applications run on the host**, while the Broker and PostgreSQL run in Docker. From the host machine, tests access the Broker via the published port, e.g. `http://localhost:9292`. Inside the Compose network, the Broker container reaches the database by service name, e.g. `db:5432` — not `localhost:5432`.

If consumer/provider also run inside containers, URLs change again: `localhost` inside a container refers to that container itself. Services on the same Compose network can then reach the Broker by service DNS name, such as `http://broker:9292`. Distinguish these two setups before configuring Pact JVM and the Pact Broker.

## 4. Preparing Tools on the Developer Machine

Before standing up sample infrastructure, the environment should have:

1. A JDK version compatible with the Spring application and Pact JVM.
2. Maven or Gradle with the project's test dependencies; no separate Pact Mock Server service installation is needed for standard consumer JUnit tests.
3. A running Docker Engine; on Windows and macOS typically via Docker Desktop, on Linux via an appropriate Docker Engine setup.
4. Docker Compose v2 via the `docker compose` command (with a space), not assuming the legacy `docker-compose` binary.
5. Intended host publish ports free of conflicts with other apps, e.g. `9292` for the Broker.
6. Ability to pull images from registries or cached local images, especially behind corporate proxies.

A few commands **for learners to check on their own machines**:

~~~powershell
docker version
docker info
docker compose version
~~~

`docker version` reports client/server details; if the client exists yet cannot reach the daemon, Compose cannot create containers. With Docker Desktop, confirm the engine is running. On Windows, WSL 2/virtualization requirements depend on Docker Desktop settings and machine policies; do not assume every machine has them enabled.

**Commands in this lesson are illustrative guidance.** Running Docker is unnecessary just to read, write, or inspect contracts in early steps.

## 5. Minimal Docker Compose Example for Pact Broker and PostgreSQL

When trying out publishing pacts, recording verifications, and managing versions locally, a Compose setup can be designed as follows. This is **sample content** for a hypothetical `compose.pact.yml` file in a hands-on project, not a requirement to create that file while merely reading.

~~~yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: pact_broker
      POSTGRES_USER: pact
      POSTGRES_PASSWORD: local_pact_password
    volumes:
      - broker-db-data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U pact -d pact_broker"]
      interval: 5s
      timeout: 3s
      retries: 15

  broker:
    image: pactfoundation/pact-broker:latest
    depends_on:
      db:
        condition: service_healthy
    environment:
      PACT_BROKER_DATABASE_ADAPTER: postgres
      PACT_BROKER_DATABASE_HOST: db
      PACT_BROKER_DATABASE_NAME: pact_broker
      PACT_BROKER_DATABASE_USERNAME: pact
      PACT_BROKER_DATABASE_PASSWORD: local_pact_password
      PACT_BROKER_BASE_URL: http://localhost:9292
      PACT_BROKER_PORT: "9292"
    ports:
      - "127.0.0.1:9292:9292"

volumes:
  broker-db-data:
~~~

### Meaning of Each Part

| Setting | Purpose | Important Notes |
|---|---|---|
| `postgres:16-alpine` | Database storing Broker pacts, results, and metadata | Example version; verify compatibility and pin version/digest in official pipelines |
| `pactfoundation/pact-broker:latest` | Image serving the local Pact Broker | `latest` is convenient for trials yet **not strictly reproducible**; real projects should pin a verified tag/digest |
| `db` | Service name and internal DNS for the database | Broker connects to `db` instead of `localhost` |
| `POSTGRES_*` | Creates local database and user when volume is empty | Illustrative password, **never use in real environments** |
| `PACT_BROKER_DATABASE_*` | Database connection config for the Broker | Values must match the DB service |
| `healthcheck` for DB | Checks whether PostgreSQL accepts connections before starting dependents | Passing DB healthcheck does not mean Broker HTTP is ready |
| `depends_on: condition: service_healthy` | Waits for DB to report healthy before starting Broker | If DB credentials are wrong, Broker can still error afterward |
| `127.0.0.1:9292:9292` | Publishes Broker only on host loopback | Limits LAN exposure; does not replace authentication in shared environments |
| `broker-db-data` | Persistent volume storing PostgreSQL data | Normal `down` preserves volume; `down -v` deletes associated volume data |
| `PACT_BROKER_BASE_URL` | Canonical address used when Broker generates links | This example targets clients running **on the host**; not automatically suitable for clients in other containers |

Image names and configuration variables depend on the selected Pact Broker version; before adopting examples in CI or shared systems, check specific image/tag requirements. Do not treat an illustrative `latest` config as a long-term compatibility guarantee. Some environments also require a reverse proxy, TLS, authentication, migrations, or public URL configuration.

### Why Not Publish PostgreSQL to the Host?

The Broker connects to the database over the internal Docker network via `db:5432`. The host machine does not need direct database access to run Pact JVM tests. Hence the example **omits `ports` for PostgreSQL**. Exposing fewer ports avoids colliding with locally installed PostgreSQL instances and limits unintended access.

If a host-based DB admin tool is needed, you can add a local-only port mapping while avoiding port conflicts; that is an optional need, not a required contract testing step.

## 6. Starting, Checking Readiness, and Stopping the Environment

Assume a learner has saved the sample configuration as `compose.pact.yml` inside **their own working directory**. Typical sequence:

~~~powershell
docker compose -f compose.pact.yml up -d
docker compose -f compose.pact.yml ps
docker compose -f compose.pact.yml logs --tail 100 broker
~~~

Meaning:

1. `up -d` creates and starts background services.
2. `ps` shows which services are running and which ports are published.
3. `logs` helps diagnose database or Broker startup errors if HTTP is not responding yet.

Once the Broker is ready, test an HTTP request from **the host**:

~~~powershell
curl.exe -i http://localhost:9292/
~~~

Do not rely solely on `docker compose ps` reporting "running" to conclude the application inside is ready to serve requests. Database connections, migrations, or HTTP server startup may still be progressing after container creation. Use proper healthchecks or an actual HTTP probe before running tests that need the Broker.

To follow logs during investigation:

~~~powershell
docker compose -f compose.pact.yml logs -f broker
docker compose -f compose.pact.yml logs -f db
~~~

To **stop and remove containers/networks created by Compose while preserving volume data**:

~~~powershell
docker compose -f compose.pact.yml down
~~~

To wipe **all local Broker data**, you can use:

~~~powershell
# WARNING: deletes named volumes managed by the Compose project.
docker compose -f compose.pact.yml down -v
~~~

`down -v` is destructive to data; use it only after confirming this is a disposable test Compose project holding no data worth keeping. **Never run `docker volume prune`, wipe all system volumes, or reset Docker Engine** to fix a single pact failure.

## 7. Connecting Pact JVM to the Local Broker

Pact JVM consumer tests and provider verifiers can run directly from Maven/Gradle on the host machine. To use the sample Broker, configure the URL accessed by publish/verify steps:

~~~text
Pact Broker URL (apps running on host): http://localhost:9292

Consumer test:
  JUnit + Pact mock server -> pact file
  publish pact to Broker with consumer version/branch

Provider verification:
  fetch relevant pacts from Broker
  run requests against real Spring provider in test environment
  publish verification result with provider version/branch
~~~

**The Broker is not a mock provider.** While consumer tests run, `order-service`'s HTTP requests still go to the Pact mock server spun up by tests. The Broker is where **contract artifacts are stored and shared** afterward; it does not respond on behalf of `inventory-service` during provider verification.

Configuration details to align:

- Consumer and provider names must be consistent across the DSL, verifier, and Broker, e.g. `order-service` and `inventory-service`.
- Consumer version must tie to a clear build (commit SHA or immutable build ID).
- Provider version corresponds to the exact build under verification; never overwrite using an arbitrary `latest` label.
- Branches, selectors, and recorded deployment versions must reflect release processes if using `can-i-deploy`.
- If the Broker requires authentication, pass tokens via the tool's secure configuration rather than putting them in source code or public contract files.

Pact JVM CLI commands and property/annotation names can change across versions. **Do not assume setting an arbitrary environment variable name will be picked up automatically by Pact JVM.** Configure according to the API/runner in use (such as Pact JUnit Broker annotations, Gradle tasks, or standalone Pact Broker CLI), and inspect logs to confirm the verifier hits the intended source.

### Stage Before Adopting a Broker

A simpler setup has the consumer produce a pact file and the provider verifier read **that exact file** from a supplied test path. This can suffice for an initial pilot. Once both sides verify successfully, add Broker publishing and versioning rules. This separates infrastructure setup difficulties from the core question: **what does the consumer require and does the provider satisfy it?**

## 8. Host and Container Networking: Avoiding `localhost` Confusion

A common mistake when learning Docker is using the same `localhost` everywhere.

| Request Origin | Target to Call | Appropriate URL / Hostname in Example |
|---|---|---|
| JUnit on host | Broker port published on host | `http://localhost:9292` |
| Broker container | PostgreSQL container on same Compose network | `db:5432` (PostgreSQL protocol, not HTTP) |
| Another app on **same** Compose network | Broker container | `http://broker:9292` |
| JUnit on host | Spring Boot running on host port 8081 | `http://localhost:8081` |
| Container on Linux | Service running directly on host | Configure a host address reachable from container; not `localhost` by default |
| Container on Docker Desktop | Service running directly on host | `host.docker.internal` may work in supported setups; verify environment |

On a Compose network, names `broker` and `db` resolve via Compose internal DNS. Containers created by a **different Compose project** do not automatically join this network; connecting requires a shared network configuration or an appropriately published address.

**Note on `PACT_BROKER_BASE_URL`:** if the Broker advertises `http://localhost:9292`, links generated by the Broker may be unusable for clients running in other containers because `localhost` there means the client's own container. When moving consumer/provider CI into containers, design a Broker URL reachable by all relevant clients (e.g., via ingress/reverse proxy or internal DNS) and update the base URL config accordingly. Do not hack `/etc/hosts` or remap ports arbitrarily just to mask symptoms.

## 9. Isolating the Provider Test Database with Docker/Testcontainers

PostgreSQL for the Pact Broker and `inventory-service`'s business database hold **two different kinds of data**:

- Broker DB stores pacts, verifications, versions, and release management metadata.
- Provider test DB stores business records like `SKU-42`, stock quantities, or reservations so the verifier gets valid responses.

Never share the Broker database for business data. When a Spring provider needs real PostgreSQL during verification, two approaches are common:

| Approach | How It Works | When Suitable? |
|---|---|---|
| Adding provider DB in Docker Compose | Another DB service serving multiple local tests | Team wants a fixed environment stack with explicit fixture management |
| **Testcontainers** from JUnit | Java tests start an ephemeral DB container on a dynamic port and tear it down after running | Want isolated environments per test suite with minimal manual setup |

With Testcontainers, Docker Engine must still be available, yet **no separate Compose file is needed for the database**. Illustrative Spring test setup:

~~~java
@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryProviderVerificationTest {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("inventory_test")
            .withUsername("test_user")
            .withPassword("test_password");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    // Pact provider verifier, state setups, and tests per project configuration.
}
~~~

This is an **illustrative skeleton**, not a complete Pact verifier class. It requires Testcontainers dependencies for JUnit 5/PostgreSQL, a JDBC driver, and proper imports; the Spring app needs matching migrations/schemas and fixtures. Using `static @Container` typically shares the container across the test class; it **does not** mean inventory records reset automatically between interactions.

During Pact provider verification, each provider state must prepare scenario-specific data:

~~~java
@State("SKU-42 is available")
void availableSku() {
    // Create/reset SKU-42 with quantity = 5 in test database.
}

@State("UNKNOWN-SKU does not exist")
void missingSku() {
    // Ensure no SKU UNKNOWN-SKU exists in test database.
}
~~~

`@State` only triggers the handler; **Pact does not automatically insert records into PostgreSQL**. Testcontainers provides the ephemeral DB environment, while seeding/cleanup remains test code's responsibility. Data must be reproducible across re-runs and parallel runs. When an interaction fails, distinguish a contract mismatch from a wrong fixture or unexecuted migration.

### When Is Testcontainers Unnecessary?

If provider tests only check controllers with mocked services and do not need a real database, use suitable test slices/mocks. Conversely, if mappings or serialization rely heavily on JDBC behavior, real PostgreSQL provides more reliable signals than a non-equivalent in-memory database.

The decision to use Testcontainers should start from **which dependency needs verification**, not technology trends.

## 10. Running Both Consumer and Provider in Containers: Should You?

It is possible to containerize both `order-service` and `inventory-service`, yet this is usually **not the simplest choice for a first Pact loop**:

- Consumer tests need access to the mock server and run client code in the same test runtime; extra packaging can complicate URL configuration, dynamic ports, and startup times.
- The provider verifier must send requests to the exact provider version and coordinate provider states. If the provider is a container, it must expose test endpoints and a clear way to seed/reset data.
- Ports published to the host differ from internal ports; using `localhost` in the wrong place easily causes connection failures.
- Running the entire live system can turn a fast contract test into a slow, flaky end-to-end test.

If you need to test the final deployable image or gateway routing, running a provider container makes sense. Still, keep **boundaries of responsibility** clear: contract tests prove request/response compatibility, while real infrastructure and wiring may need supplementary integration/E2E tests.

An incremental plan:

1. Run consumer Pact tests on the local JVM.
2. Run provider Pact verification with local Spring Boot and deterministic test data.
3. When contracts need sharing, put Broker + DB in Compose.
4. When provider tests need a real database, add Testcontainers or a separate DB container.
5. Only containerize apps/gateways when that is a specific risk requiring verification.

## 11. Managing Image Versions, Data, and Secrets

A local environment should be reproducible enough that two people running the same tests do not observe two different behaviors.

**Image versions.** Using `latest` in examples is solely for readability while learning. For teams and CI, replace it with verified tags or digests for Pact Broker, PostgreSQL, and dependent images. Tags and digests must be updated deliberately, with database migration plans if the Broker upgrades its schema. Never upgrade all components simultaneously and assume compatibility.

**Data.** Named volumes keep Broker pacts across container restarts. Changing `POSTGRES_USER`/`POSTGRES_PASSWORD` in Compose **does not necessarily update users/passwords inside an already initialized database on an old volume**. When changing credentials, understand DB state and safe update procedures; do not delete volumes holding data you need to preserve.

**Secrets.** `local_pact_password` in the example is strictly for isolated trial environments. Never commit real tokens, production passwords, or CI keys to source code, pact files, or Compose files. For team environments, use secrets, CI-provided environment variables, or the organization's secret management system.

**Network surface.** Bind the Broker to `127.0.0.1` when access is needed only from the host. If sharing a Broker across a team, require authentication, TLS, network policies, and access controls; an unsecured local Broker must never be exposed to the Internet.

**Project isolation.** Compose creates networks/volumes scoped to a project; setting a project name or using consistent directories prevents accidentally altering another stack. During cleanup, always confirm the right Compose project before running commands that delete volumes.

## 12. Common Failures and Pinpointing Root Causes

| Symptom | Possible Cause | Resolution at the Right Layer |
|---|---|---|
| `docker compose up` reports cannot connect to daemon | Docker Engine not running or account lacks permissions | Check `docker info`, engine status, and machine setup |
| Cannot pull image | Proxy/firewall, DNS, or restricted registry | Check network and image registry; do not edit pacts to work around it |
| Port `9292` already in use | Another process is bound to the port | Identify process or pick another host port and update client URL |
| Broker container running yet HTTP not ready | Database initializing/migrating, misconfiguration | Check `logs broker`/`logs db`, health/readiness; avoid fixed sleeps |
| Broker cannot connect to PostgreSQL | Used `localhost` instead of `db`, wrong DB user/password, DB unready | Check internal hostname, env vars, and DB healthcheck |
| Host tests cannot reach Broker | Port unpublished, Broker failed startup, wrong URL | Check `ps` and probe `http://localhost:9292` |
| Containerized tests cannot reach `localhost:9292` | `localhost` points inside the current container | Use `broker` DNS on same network or a reachable URL |
| Broker-generated links broken inside containers | Base URL uses `localhost` while clients run in other containers | Choose a base URL/hostname valid for all clients |
| Pact missing from Broker | Never published, wrong credentials, pacticipant name, or version | Inspect publish logs and consumer build configuration |
| Provider verification fails with `404` | Changed route, wrong target, or provider state missing data | Confirm interaction, target URL, and fixtures before editing pact |
| Flaky test failures | Shared DB data, unready containers, hardcoded port collisions | Use isolated fixtures, healthchecks, or Testcontainers/dynamic ports |
| `can-i-deploy` lacks basis for decision | Verification unpublished or deployed versions unrecorded | Add version/branch/deployment metadata and check selectors |
| Broker data vanished after reset | Deleted volume via `down -v` or switched Compose project | Use managed volumes, back up if needed, verify cleanup commands |

**Failure analysis example:** if consumer Pact tests pass and provider verification fails because `available` changed to `inStock`, that may be a real contract mismatch. If the verifier cannot reach the Broker, that is an infrastructure issue; if the Broker works yet the provider never created `SKU-42`, that is a fixture issue. Do not solve all three by changing expectations to an empty response.

## 13. Docker in CI/CD and Limits of Local Environments

What works on a personal machine must be turned into a repeatable pipeline:

| CI Step | Depends on Docker? | What Must Be Guaranteed |
|---|---|---|
| Consumer Pact test using mock server | Usually no | Correct JDK/test runtime and client code |
| Provider verification with Spring + in-memory state | Usually no | Application/provider target and state handlers present |
| Provider verification using Testcontainers PostgreSQL | Yes | Runner can access Docker Engine, images, and resources |
| Publish pacts and verifications to shared Broker | Not necessarily on runner | Runner has network access/credentials to Broker |
| Spin up ephemeral Broker to test workflow | Yes if using Compose | Does not replace checking versions on the official Broker |
| Evaluate deployability with `can-i-deploy` | Not necessarily | Broker has reliable verification/deployment data |

A local Broker with freshly generated pacts does not by itself prove a new provider is compatible with **currently deployed** consumers. To protect independent releases, CI must reference the real Broker and relevant active versions, publish verifications, and evaluate deployability per policy. For ephemeral environments, never falsely record that a version was deployed to production.

If CI runners lack Docker Engine, do not assume Testcontainers works. Depending on CI, use Docker-capable runners, pre-provisioned test database services, or managed test environments. Options like `Docker-in-Docker`, mounted Docker sockets, and privileged modes have security implications and must follow organizational policy.

### A Scalable Learning Progression

~~~mermaid
flowchart TD
    A["Choose consumer-provider boundary"] --> B["Run consumer Pact test locally"]
    B --> C{"Need to share versions/results?"}
    C -->|No| D["Use local pact files"]
    C -->|Yes| E["Use local/managed Broker"]
    E --> F{"Need real provider database?"}
    D --> F
    F -->|No| G["Direct Spring provider tests"]
    F -->|Yes| H["Testcontainers or Compose DB"]
    G --> I["Provider verification"]
    H --> I
    I --> J["Publish results if using Broker"]
    J --> K["CI evaluates compatibility by version"]
~~~

The diagram illustrates **optional dependencies** rather than forcing learners to deploy every component in a single practice session.

## 14. Exercise: Picking the Minimum Environment for a Pilot

The `order-service` and `inventory-service` teams both use Java/Spring. The consumer needs to test three cases: SKU in stock, SKU out of stock, and SKU nonexistent. Both teams have separate repositories and release schedules.

Carry out the following:

1. **Loop 1 — without Docker:** write consumer Pact tests using the mock server in JUnit; save the pact file and run provider verification on Spring Boot with reproducible fixtures.
2. **Loop 2 — when sharing is needed:** choose a local Broker from the Compose example or a managed Broker; publish pacts with consumer versions and verifications with provider versions.
3. **Loop 3 — when a real DB is needed:** use a dedicated PostgreSQL instance for provider tests via Testcontainers or Compose; ensure provider-state handlers create/reset data for all three scenarios.
4. **Verify connectivity:** explain why JUnit on the host accesses the Broker via `localhost:9292` while the Broker container accesses PostgreSQL via `db:5432`.
5. **Test a breaking change:** on an experimental branch, rename JSON field `available` to `inStock`; observe provider verification reporting incompatible interactions, then revert.
6. **Explain CI:** propose where consumer tests, provider verification, and publish steps run, how relevant versions are selected, and how to avoid confusing a local Broker with a Broker tracking real deployments.

A strong answer identifies **which components genuinely need Docker**, **how to separate contract errors from infrastructure errors**, and **how to keep data/tests independent**. If all three scenarios verify reliably without a real database or Broker, there is no academic reason to force Docker into the first loop.

### Pre-Completion Practice Checklist

- [ ] Consumer Pact tests invoke the real client via mock server, not just mock declarations.
- [ ] Provider verification runs against the real provider application in a test environment.
- [ ] Provider states for inventory scenarios can be created/reset independently.
- [ ] If using a Broker: published exact pacts/versions and verifications/results; confirmed accessibility from test runners.
- [ ] If using Docker: Docker Engine is running, containers are ready, host ports and container DNS are properly configured.
- [ ] No real credentials appear in sample files or logs.
- [ ] If using Testcontainers: runner has Docker and tests do not depend on DB data from previous runs.
- [ ] If evaluating deployments: proper version/branch/deployment metadata exists, not just local environment results.
- [ ] Only clean up test volumes after confirming no data needs to be kept.

## 15. Takeaways

1. **Docker is an environment helper**, not a mandatory step for every contract test.
2. **Pact Mock Server ≠ Pact Broker ≠ real provider.** Mocks run inside consumer tests; the Broker stores artifacts and results; provider verification runs against the provider implementation.
3. **Containerize only needed dependencies.** Brokers and databases are common examples; JVM consumer Pact tests can run without Docker.
4. **`localhost` depends on where code runs.** Use `db` or `broker` inside the Compose network; use host-published ports when tests run on the host.
5. **Provider test data must be isolated.** Testcontainers supplies an ephemeral DB but does not write provider-state handlers for you.
6. **Readiness differs from running.** A live container does not guarantee the app inside is ready; check healthchecks/logs or HTTP probes.
7. **Versions and compatibility gates require real data.** A local Broker is helpful for learning how to publish; release CI needs real deployment states and corresponding verification results.
8. **Cleanup can destroy data.** `docker compose down -v` deletes the Compose project's volumes; use cautiously.

Preparing a contract testing environment properly with Docker means **reducing setup effort while keeping the path consumer test → contract → provider verification → release decision clear**. Start with the simplest test loop; add Compose, PostgreSQL, Testcontainers, or a Broker only when a concrete testing or coordination need calls for them.
