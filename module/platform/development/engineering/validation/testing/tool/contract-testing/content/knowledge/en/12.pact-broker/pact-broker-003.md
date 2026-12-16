# Running a Local Broker With a Database Using Docker

## 1. Goal and Context

Pact Broker is a service that stores **Pact contracts** and **provider verification results**, helping independently developed, tested, and deployed applications know which versions are compatible with which other versions. In Java/Spring contract testing practice, the consumer generates contracts from tests; the provider downloads the contracts requiring verification, runs tests against its own application, and sends results back to the Broker. With sufficient data, pipelines can use mechanisms like `can-i-deploy` to support release decisions.

To practice without relying on a team server, we run two containers with Docker Compose:

- **Pact Broker**: web/API application serving contract publication, participant management, versions, and verification results.
- **PostgreSQL**: relational database for the Broker to persist data across container restarts.

Examples will name the consumer `checkout-consumer` and the provider `product-provider`. These are two **independent** Java/Spring applications; they can run outside Docker on a personal machine, while Pact Broker and PostgreSQL run inside Docker. This lesson focuses on the Broker lab infrastructure and does not require creating source code for the two applications upfront.

After this lesson, you will be able to describe the connection flow, create a Compose configuration, start and verify the two services, explain how Docker volumes preserve data, configure URLs used in Pact tests, and identify common errors when publishing/verifying contracts.

## 2. What Does Pact Broker Store and Why Does It Need a Database?

The contract exchange process can be visualized as follows:

```mermaid
flowchart LR
    C["checkout-consumer<br/>Pact consumer test"] -->|"Publish Pact + consumer version"| B["Pact Broker<br/>HTTP API :9292"]
    P["product-provider<br/>Provider verification"] -->|"Fetch Pact / Publish result"| B
    B <-->|"SQL connection :5432"| DB[("PostgreSQL<br/>Named volume")]
    CI["CI/CD release gate"] -->|"can-i-deploy"| B
```

The Broker stores relationships such as: which consumer depends on which provider, the Pact content of a consumer version, a provider version's verification result for that contract, as well as branch and deployment environment metadata when submitted.

Example:

| Entity | Illustrative value | Meaning |
|---|---|---|
| Consumer | `checkout-consumer` | Application calling the API |
| Consumer version | `commit-c5e8a1` | Version that generated the Pact |
| Provider | `product-provider` | Application providing the API |
| Provider version | `commit-p6d2b4` | Version that ran verification |
| Interaction | `GET /products/sku-42` | A specific HTTP expectation |
| Verification result | Passed / Failed | Whether the provider satisfies the consumer's contract |

If the Broker container is deleted while PostgreSQL and the data volume still exist, the Broker can reconnect to the old database. Conversely, if you delete the PostgreSQL volume, locally stored contracts and verification history are also lost. **Containers provide processes; volumes hold data.**

## 3. Preparing the Environment

The lab machine requires:

1. Docker Engine or Docker Desktop running.
2. Docker Compose V2 (`docker compose` syntax, with a space).
3. Port **9292/TCP** on the host not used by another application.
4. Sufficient disk space to pull two images and store the PostgreSQL volume.
5. A terminal such as PowerShell, macOS/Linux Terminal, or an IDE terminal.

To check tools before starting, you can run:

```bash
docker version
docker compose version
docker info
```

If the Docker CLI cannot connect to Docker Engine, start Docker Desktop/daemon first. The following commands are presented for learners **to practice on their own machines**; this lesson does not assume the containers are already running.

Create a separate directory, e.g., `pact-broker-local/`, to store the two configuration files **for the lab environment**:

```text
pact-broker-local/
├── compose.yaml
└── .env
```

In a real project, put `compose.yaml` under version control if the team agrees; do not commit `.env` containing real passwords. Instead, teams can provide `.env.example` with variable names and non-sensitive sample values.

## 4. Configuring Docker Compose With PostgreSQL and Pact Broker

### 4.1. The `.env` File for Local Environment

Example:

```dotenv
# Illustrative values for a lab machine only.
DB_PASSWORD=dev_db_password_123
BROKER_USERNAME=local_admin
BROKER_PASSWORD=dev_broker_password_456
```

`DB_PASSWORD` is the PostgreSQL account password; `BROKER_USERNAME` and `BROKER_PASSWORD` are the HTTP Basic Auth credentials for Pact Broker. They serve **two different authentication systems** and do not have to share the same value.

Docker Compose reads variables from `.env` to substitute into `compose.yaml` when run inside the project directory. `.env` does not automatically turn these values into shell environment variables, nor does it guarantee the variables exist inside containers: they must be explicitly referenced in each service's `environment` section.

In the example below, `DB_PASSWORD` is embedded in the PostgreSQL URL. Use simple alphanumeric values when practicing; if using a password containing special characters like `@`, `:`, `/`, `?#`, properly percent-encode the password component of the URL. In real operations, manage secrets using deployment infrastructure mechanisms rather than committing passwords to a repository.

### 4.2. The `compose.yaml` File

```yaml
services:
  db:
    image: postgres:16-alpine
    restart: unless-stopped
    environment:
      POSTGRES_DB: pact_broker
      POSTGRES_USER: pact
      POSTGRES_PASSWORD: "${DB_PASSWORD:?DB_PASSWORD is required}"
    volumes:
      - broker_pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U pact -d pact_broker"]
      interval: 5s
      timeout: 5s
      retries: 20
      start_period: 10s

  broker:
    image: pactfoundation/pact-broker:latest
    restart: unless-stopped
    depends_on:
      db:
        condition: service_healthy
    ports:
      - "127.0.0.1:9292:9292"
    environment:
      PACT_BROKER_PORT: "9292"
      PACT_BROKER_DATABASE_URL: "postgres://pact:${DB_PASSWORD:?DB_PASSWORD is required}@db:5432/pact_broker"
      PACT_BROKER_LOG_LEVEL: "INFO"
      PACT_BROKER_BASIC_AUTH_USERNAME: "${BROKER_USERNAME:?BROKER_USERNAME is required}"
      PACT_BROKER_BASIC_AUTH_PASSWORD: "${BROKER_PASSWORD:?BROKER_PASSWORD is required}"

volumes:
  broker_pgdata:
```

This is an illustrative configuration for a **local development machine**, not a production deployment configuration. The `latest` tag keeps the example simple but changes over time; when adopting stably in a team or CI, pin the Pact Broker image to a specific version tag or image digest verified by the team. For PostgreSQL as well, establish version upgrade and data backup policies rather than changing images arbitrarily.

Meaning of each part:

| Setting | Role |
|---|---|
| `db` and `broker` | Service names, also DNS hostnames usable inside the Compose network |
| `postgres:16-alpine` | PostgreSQL image for the example |
| `POSTGRES_DB` | Database name created when PostgreSQL initializes data for the first time |
| `POSTGRES_USER` / `POSTGRES_PASSWORD` | Database account and password |
| `broker_pgdata:/var/lib/postgresql/data` | Named volume persisting PostgreSQL data files |
| `pg_isready` | Checks whether PostgreSQL is ready to accept connections |
| `depends_on: condition: service_healthy` | Broker starts after the database container reaches healthy status |
| `PACT_BROKER_DATABASE_URL` | Connection string used by the Broker to access PostgreSQL |
| `127.0.0.1:9292:9292` | Exposes the Broker only on the local machine's loopback interface |
| `PACT_BROKER_BASIC_AUTH_*` | HTTP authentication credentials when calling the Broker |
| `restart: unless-stopped` | Lets Docker restart containers if the process stops unexpectedly |

**Key takeaway:** in the URL `postgres://pact:...@db:5432/pact_broker`, the hostname `db` is the Docker Compose service name. If you write `localhost` here, the Broker will try to connect to the Broker container itself, not PostgreSQL. Similarly, the host machine reaches the Broker via `http://localhost:9292`, while another container on the same Compose network can reach it via `http://broker:9292`.

There is no need to expose PostgreSQL port `5432` to the host machine because the Broker and database already communicate over the internal network created by Compose. Only expose PostgreSQL if there is a specific need such as querying with a database tool from the host, and restrict the port to loopback.

### 4.3. Relationship Between Health Check and Readiness

`pg_isready` only proves PostgreSQL is ready to accept connections. It does not prove the Broker's password is right, the schema is completely prepared, or the HTTP API is serving. Therefore, after `docker compose up -d`, you still need to inspect the **Broker** logs and test HTTP calls.

Depending on the Broker image version, startup may prepare or migrate the schema. If logs report migration/database errors, check compatibility between the Broker version and the database before retrying restarts.

## 5. Starting and Verifying Services

From the directory containing `compose.yaml` and `.env`, run:

```bash
docker compose up -d
docker compose ps
```

`up -d` creates the needed network and volume, pulls images if missing, and starts PostgreSQL followed by the Broker. `ps` displays the status of both containers and published ports. PostgreSQL usually shows health status `healthy`; the Broker needs additional checks at the HTTP layer.

Read logs to follow startup progress:

```bash
docker compose logs --tail=100 db
docker compose logs --tail=100 broker
```

On fresh startup, logs may show database preparation and application initialization. Do not rely solely on Docker listing a container as `Up` to conclude the Broker is ready.

Verify PostgreSQL from inside the database container:

```bash
docker compose exec db pg_isready -U pact -d pact_broker
docker compose exec db psql -U pact -d pact_broker -c "SELECT 1;"
```

`pg_isready` confirms the server accepts connections; the `SELECT 1` query confirms a simple SQL statement can execute using the configured account and database. This is a connectivity check, **not** a verification of all Broker tables.

Open a browser at:

```text
http://localhost:9292/
```

If Basic Auth is enabled, the browser may prompt for the username/password from `.env`. On Windows PowerShell, you can use `curl.exe` to avoid confusion with the `curl` alias:

```powershell
# curl may prompt for local_admin's password:
curl.exe -i -u local_admin http://localhost:9292/
```

The expectation is that the Broker responds with the web UI or HTTP API content (typically 2xx upon successful authentication). If you get `401 Unauthorized`, the HTTP server may already be running, but credentials are wrong or missing. If `connection refused`, prioritize checking port mapping, logs, container status, and whether the broker has finished booting.

## 6. Connecting Two Java/Spring Applications to the Local Broker

Pact Broker does not replace the real provider and does not run contract tests itself. It stores contracts and results; tests are still executed by consumer/provider via Maven, Gradle, or CI.

### 6.1. Consumer Generates and Publishes a Pact

Suppose `checkout-consumer` has a Pact test for the following interaction:

```http
GET /products/sku-42
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "sku-42",
  "name": "Keyboard",
  "available": true
}
```

The proper workflow is:

1. Consumer tests create an HTTP mock server and invoke the application's **real client**.
2. Pact saves the JSON contract file under the configured output directory, e.g., `target/pacts` or `build/pacts`.
3. The publishing tool sends the Pact file to `http://localhost:9292` along with an **immutable consumer version** and branch info.
4. Pact Broker stores the contract in PostgreSQL; the provider can discover and download that contract version to verify.

Illustrative command example using Pact Broker CLI in a POSIX-style shell (when CLI is installed and credentials are supplied via environment):

```bash
export PACT_BROKER_BASE_URL=http://localhost:9292
export PACT_BROKER_USERNAME=local_admin
# Supply PACT_BROKER_PASSWORD via secure prompt or environment secret.

pact-broker publish ./target/pacts \
  --consumer-app-version "commit-c5e8a1" \
  --branch main
```

The `./target/pacts` path is only valid if consumer tests actually write Pacts there. With Gradle, the folder may be `./build/pacts`. Some CLI/plugin versions have different syntax or environment variable handling; follow the documentation of the installed version and verify its publish options. On Windows PowerShell, `export` and `\` line continuations do not apply; use `$env:...` and PowerShell multiline syntax or invoke on a single line.

Never enter real tokens/passwords directly in commands saved in shell history or committed to config files. In CI, supply credentials from a secret store and limit printing sensitive info to logs.

**Meaningful versions:** `commit-c5e8a1` is an example of an immutable version. Use a real Git commit SHA or your team's immutable build ID instead of a mutable label like `latest`. Overwriting a contract under the same version with different content makes tracing compatibility relationships very hard.

### 6.2. Provider Downloads Pact and Publishes Verification Result

In `product-provider`, provider verification starts the Spring Boot application with a test profile, prepares provider states such as `product sku-42 exists`, then sends the Pact requests to the actual HTTP endpoint and compares responses.

An illustrative test structure example:

```java
@Provider("product-provider")
@PactBroker(
        host = "localhost",
        port = "9292",
        scheme = "http"
)
@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class ProductProviderPactTest {
    @LocalServerPort
    int port;

    @BeforeEach
    void setUp(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void pactVerification(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("product sku-42 exists")
    void prepareProduct() {
        // Prepare the product in isolated test data.
        // Do not use the production database.
    }
}
```

The example clarifies the relationship between the provider, Pact Broker, and HTTP target; dependencies/imports, how Broker credentials are supplied, contract selection, and result publishing must be configured to match the Pact JVM version in use. In practice, configuring Broker URL/credentials via test properties or environment lets the same test suite run locally and in CI.

Passing provider verification locally is **not enough** for the Broker to know the result if result publishing is not enabled. When publishing, you must send the exact provider version, branch, and required metadata so the Broker links the result to the right version.

### 6.3. Checking Deployability

Once the Broker has Pacts and verification results, CI can use `can-i-deploy` to evaluate the compatibility of a version against related versions in the target environment.

On a brand-new Broker without deployment/environment records or verification results yet, the query may answer **insufficient evidence**. Do not interpret this as a Docker error or assume "published Pact means deployable." Sufficient version history and verification results per deployment policy must exist.

### 6.4. Distinguishing Three Common Addresses

| Where the tool runs | URL used to reach Pact Broker |
|---|---|
| Browser, Maven, Gradle, or CLI on the host machine | `http://localhost:9292` |
| Container on the **same Compose network** | `http://broker:9292` |
| Another machine on the LAN | Unreachable with the current `127.0.0.1:9292:9292` mapping |

If a CI pipeline runs on a runner on a different machine, `localhost:9292` refers to that runner, not the laptop running Docker. When sharing a Broker across multiple machines, change how the network endpoint, authentication, and TLS are published per infrastructure setup; never simply open the database port or remove authentication.

## 7. Volumes, Container Lifecycle, and Data Backups

Common operational commands:

| Command | Effect | PostgreSQL data |
|---|---|---|
| `docker compose stop` | Stops containers; can be started again | Preserved |
| `docker compose start` | Starts already-created containers | Preserved |
| `docker compose restart broker` | Restarts only the Broker | Preserved |
| `docker compose down` | Removes containers and stack network | **Named volume is preserved** |
| `docker compose up -d` | Recreates/runs stack per config | Reuses existing named volume |
| `docker compose down --volumes` | Removes Compose-managed volumes too | **Data in removed volumes is lost** |

Only use `down --volumes` when **deliberately resetting the lab environment completely** and accepting the loss of stored Pacts/versions/verifications. For data you need to keep, back up beforehand. An example creating an SQL dump from PostgreSQL:

```bash
docker compose exec -T db pg_dump -U pact -d pact_broker > pact_broker_backup.sql
```

The backup file is created on the machine running the command. Verify its validity and store it in an authorized location before swapping images, changing schemas, or deleting volumes. In real operations, establish backup/restore policies, encryption, and periodic recovery tests.

An easily overlooked note: the `POSTGRES_DB`, `POSTGRES_USER`, and `POSTGRES_PASSWORD` variables of the PostgreSQL image are primarily used **when initializing the database on an empty volume**. If you already ran with an old volume and then edit them in `.env`, PostgreSQL will not automatically recreate users or change the old password. Therefore, authentication errors after editing `.env` may come from old data, not Docker Compose.

## 8. Troubleshooting Common Issues

### 8.1. Broker Cannot Connect to PostgreSQL

Symptoms: Broker container restarts continuously; logs report inability to connect to database, wrong user/password, or host not found.

Checks:

- `docker compose ps`: is the database in healthy status?
- `docker compose logs --tail=100 db` and `docker compose logs --tail=100 broker`: are there schema, authentication, DNS, or connection errors?
- The host in `PACT_BROKER_DATABASE_URL` must be `db`, not `localhost`.
- Username, database name, and password must match the data initialized by PostgreSQL; watch out for old volumes holding old credentials.
- If the password contains special characters, the URL string must be properly encoded.

Do not immediately delete the volume when seeing a connection error; check configuration and data first because the volume may contain important contracts.

### 8.2. Port 9292 Is Already in Use

Symptom: Docker reports it cannot bind the port. Another process may be listening on port 9292 on the host.

You can change the host mapping to:

```yaml
ports:
  - "127.0.0.1:9293:9292"
```

Then access the Broker from the host via `http://localhost:9293`. **The port inside the container remains 9292**; URLs between containers on the same network do not change with the host port.

### 8.3. Browser Returns 401 Unauthorized

The Broker received the HTTP request, but credentials are missing or mismatched. Check Basic Auth config and login credentials. Publish/verify commands must also send matching credentials. Having the right PostgreSQL password does not automatically grant HTTP access to the Broker.

### 8.4. Broker Is Reachable, Yet No Contracts Appear

First check whether the consumer Pact tests generated contract files and whether the publish step actually succeeded. Verify the exact consumer/provider names, Pact file path, Broker address, version, and branch. A newly created Broker is empty until applications send data to it.

### 8.5. Pact Exists, Yet No Verification Result Appears

Publishing a Pact and running provider verification are two separate stages. The provider must fetch the right contract version, prepare test data, and **publish the verification result** along with the provider's version. Otherwise, the Broker cannot infer the provider satisfies the contract merely from the Pact file's existence.

### 8.6. Restart Wipes All Data

Check whether you are using the named volume `broker_pgdata` as configured in Compose and whether you previously ran `down --volumes` or changed the Compose project name, causing a different volume to be created. Compose typically prefixes volume names with the project name; two different Compose directories may use two different volumes even when declaring the same `broker_pgdata` key.

### 8.7. Docker Reports Service Healthy, Yet HTTP Is Still Not Ready

The health check in the example applies only to PostgreSQL. The Broker still needs to connect to the database and finish application startup. Wait according to logs and test actual HTTP calls; do not treat `depends_on` as a comprehensive check for the Broker.

## 9. Limitations of the Local Environment and Transitioning to CI/CD

The stack above is suitable for learning Pact Broker, setting up Pact interactions from Java/Spring, isolating test data, and observing contract version management. When moving to a team environment or pipeline:

1. **Pin image versions** for Broker and PostgreSQL; document upgrade and schema migration plans.
2. **Keep passwords out of Git**; use CI or platform secrets and restrict access permissions.
3. **Provide suitable network URLs** for runners and applications on other machines; configure HTTPS, authentication, and reverse proxy if the Broker is shared.
4. **Back up and monitor the database** to preserve Pact and verification history; set up monitoring, volume capacity, and recovery procedures.
5. **Supply immutable version identifiers** when consumers publish Pacts and providers publish verification results; pass branch/environment info per team policy.
6. **Block deployment when compatibility evidence is missing**, based on query results for the target environment rather than merely checking that the Broker's HTTP endpoint is alive.

Pact Broker is not where all tests run: consumer tests and provider verifications still need each application's runner. Provider state data used for verification should reside in `product-provider`'s test database, separate from the PostgreSQL instance used for Pact Broker's internal storage. This separation keeps tests repeatable without cluttering contract management data.

## 10. Comprehensive Practice Exercise and Completion Criteria

Follow these steps in order:

1. Prepare `.env` and `compose.yaml` for the two services `db` and `broker`.
2. Start with `docker compose up -d`; confirm PostgreSQL is healthy and the Broker responds at `http://localhost:9292` with valid authentication.
3. Run `checkout-consumer`'s Pact consumer tests, locate the contract file, and publish it with an immutable consumer version.
4. Verify that the Broker recorded the consumer, provider, and newly published Pact.
5. Run `product-provider`'s provider verification in an isolated test environment; publish the result with the provider version and recheck data in the Broker.
6. Restart only the Broker and confirm contracts persist thanks to the PostgreSQL volume.
7. Try changing the host port from 9292 to 9293 and explain why a container on the same network still uses hostname `broker` with port 9292.
8. Explain the expected outcome of `can-i-deploy` when the Broker lacks sufficient verification results or deployment data for the target environment.

You complete this lesson when you can **start and access Pact Broker with PostgreSQL, accurately explain network/port/volume behavior, distinguish publishing a Pact from publishing a verification, and describe how version data on the Broker is used for compatibility checks in CI/CD**. This is the foundation for deeper study of Pact Broker and automating contract testing in Java/Spring systems.
