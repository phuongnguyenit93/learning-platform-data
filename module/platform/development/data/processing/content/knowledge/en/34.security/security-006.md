# Managing Source and Sink Secrets Outside Application Code

## 1. Why Does a Data Processing Pipeline Need Dedicated Secret Management?

A data pipeline typically connects to **sources** to read data and **sinks** to store or emit results. For example, a batch job reads orders from PostgreSQL, normalizes and filters them using Java Collections/the Stream API, groups by customer, and writes summary tables into another database. A streaming job may read messages from a broker and write to object storage, another topic, or an external API.

These connections often require **secrets**: database passwords, API keys, access tokens, client secrets, TLS private keys, and authentication credentials for brokers or cloud services. If secrets are placed directly in source code, committed config files, Docker images, or logs, anyone with read access to those artifacts can use them to access data beyond intended boundaries.

This lesson belongs to the **Security** chapter of the **DATA_PROCESSING** module, where learners design normalization, filtering, transformation, joining, and aggregation steps for batch, streaming, and distributed processing while managing state, time windows, backpressure, errors, and result verification. It focuses on **keeping source and sink secrets outside application code, scoping permissions, and operating securely throughout the pipeline lifecycle**.

After this lesson, learners should be able to:

- Identify which credentials must be managed as secrets in a pipeline.
- Distinguish between **secret values**, **secret references**, and **non-sensitive configuration**.
- Separate source-reading identities/permissions from sink-writing identities/permissions under least privilege.
- Inject secrets into Java applications via runtime configuration or secret providers without hardcoding.
- Build workflows for testing, rotation, revocation, and handling authentication errors without leaking secret values.

## 2. Identifying Secrets and Common Exposure Points

| Pipeline Component | Examples of Protected Info | Recommended Permissions |
| --- | --- | --- |
| Source database | Reader password, IAM token, authentication key | `SELECT` on required tables/views |
| Source Kafka/message broker | SASL password, OAuth client secret, private key | Read assigned topics and consumer group |
| Source object storage | Access key/secret key, temporary credentials | Read-only on input bucket/prefix |
| Sink database | Writer password, token | `INSERT`/`UPDATE` on required target schema/tables |
| Sink Kafka/message broker | Producer credentials or token | Write-only to target topic |
| Sink REST API | API key, bearer token, client certificate | Call only authorized endpoints/business scopes |
| Secret management system | Workload identity to fetch secrets | Read only the environment's assigned secrets |

**Secrets are not limited to password strings.** Private keys, refresh tokens, certificates bundled with private keys, and connection strings with embedded passwords must all be protected. Endpoints, database names, and topic names are usually non-sensitive configuration; however, internal addresses or routing info may still require restricted access per organizational policy.

Never place secrets in locations easily copied or retained long-term:

- Java constants, source code, unit test fixtures, notebooks, or committed `.properties`/`.yaml` files.
- URL parameters such as `jdbc:...?...password=...`; URIs containing tokens can enter logs, exceptions, and monitoring tools.
- Shell commands passing secrets as CLI arguments, which can persist in history or appear in process listings.
- Dockerfile `ENV`/`ARG` instructions holding real credentials, image layers, or image configs.
- Debug logs, arbitrary stack traces, client error messages, trace baggage, span attributes, or metric labels.
- Checkpoint/state snapshot files, dead-letter queues (DLQs), temp files, or memory dumps if credentials are included.

**Principle:** source code and deployment artifacts should contain only **how to retrieve a secret** or **a reference to a secret**, never **actual secret values**.

## 3. Three Configuration Layers: Application, Reference, and Actual Secret

A controllable design separates three layers:

1. **Application configuration:** topic names, passwordless URLs, batch sizes, time windows, timeouts, retry counts.
2. **Secret reference:** a logical identifier like `data-processing/prod/source-db-reader`; not a password. Indicates where runtime looks up the secret.
3. **Secret value:** supplied at runtime via a secret management system or short-lived identity; restricted access and never logged.

Illustrative configuration example—**not a universal secret URL standard**:

~~~yaml
pipeline:
  name: daily-order-aggregation
  source:
    jdbcUrl: jdbc:postgresql://source.internal:5432/orders
    credentialsRef: data-processing/prod/orders-reader
  sink:
    jdbcUrl: jdbc:postgresql://sink.internal:5432/analytics
    credentialsRef: data-processing/prod/analytics-writer
  batchSize: 1000
~~~

Locally, references can map to development environment variables; in production, an adapter can read from a secret manager using workload identity. The config file above is insufficient to access the database because it contains no real secrets. Restrict read access to config files as well if internal hostnames are sensitive.

### Secret Flow Diagram

~~~mermaid
flowchart LR
    Deploy["Config: endpoint + secret reference"] --> App["Java data processing pipeline"]
    Identity["Workload identity"] --> Manager["Secret manager / identity service"]
    Manager -->|"Secret value over protected channel"| App
    App -->|"Read-only"| Source[("Source")]
    App -->|"Write-only"| Sink[("Sink")]
    App --> Telemetry["Metrics/logs with sensitive data filtered"]
~~~

Runtime must authenticate the workload's identity with the secret store; merely knowing `credentialsRef` must not suffice to fetch the secret. Require encryption in transit (TLS), authorization controls, secret-access audit logs, and a revocation process.

## 4. Java Example: Fetching Credentials at Runtime

This example demonstrates **not hardcoding** passwords in Java. For local development convenience, `EnvironmentSecretProvider` reads secrets from environment variables. In production, the adapter can be swapped for a secret manager client or workload-identity authentication without changing processing logic.

~~~java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;

interface SecretProvider {
    String required(String key);
}

final class EnvironmentSecretProvider implements SecretProvider {
    @Override
    public String required(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            // Report only the missing setting name; never print secrets.
            throw new IllegalStateException("Missing required setting: " + key);
        }
        return value;
    }
}

final class PipelineConnections {
    private final SecretProvider secrets;

    PipelineConnections(SecretProvider secrets) {
        this.secrets = secrets;
    }

    Connection openSource() throws SQLException {
        String url = secrets.required("SOURCE_JDBC_URL");
        String user = secrets.required("SOURCE_DB_USER");
        String password = secrets.required("SOURCE_DB_PASSWORD");

        Connection connection = DriverManager.getConnection(url, user, password);
        connection.setReadOnly(true); // Driver hint; DB privileges are the primary guard.
        return connection;
    }

    Connection openSink() throws SQLException {
        String url = secrets.required("SINK_JDBC_URL");
        String user = secrets.required("SINK_DB_USER");
        String password = secrets.required("SINK_DB_PASSWORD");

        return DriverManager.getConnection(url, user, password);
    }
}
~~~

Example using connections with `try-with-resources`:

~~~java
SecretProvider provider = new EnvironmentSecretProvider();
PipelineConnections connections = new PipelineConnections(provider);

try (Connection source = connections.openSource();
     Connection sink = connections.openSink()) {
    // Read data from source, normalize/filter/aggregate,
    // then write to sink via parameterized statements (PreparedStatement).
    // Never write user/password to logs or output payloads.
}
~~~

Important notes:

- `SOURCE_DB_USER` and `SINK_DB_USER` must be **two separate identities** with appropriate read and write privileges. `setReadOnly(true)` is a connection hint/property; it **does not replace** database `GRANT`/`REVOKE` permissions.
- `System.getenv` is a simple config-injection mechanism, but **environment variables still hold plaintext secrets in the process environment** and can be exposed via admin tools, misconfigurations, or process dumps. Managed environments should prefer workload identity, short-lived credentials, or secret managers when supported.
- Java `String` is immutable and cannot be reliably wiped from memory. Avoid keeping, copying, or passing passwords across unnecessary components. When authentication supports short-lived tokens or passwordless connections, prefer those.
- `DriverManager` works well for examples, whereas real applications usually use connection pools. During credential rotation, pools must be able to refresh or recreate connections.
- Do not confuse separating secrets from source code with **encrypting data** in transit or at rest; authentication, authorization, and TLS must each be designed explicitly.

### Injecting a Secret Provider for Testing

Using the `SecretProvider` interface lets unit tests supply **dummy values** without accessing real credentials:

~~~java
import java.util.Map;

final class FakeSecretProvider implements SecretProvider {
    private final Map<String, String> settings;

    FakeSecretProvider(Map<String, String> settings) {
        this.settings = settings;
    }

    @Override
    public String required(String key) {
        String value = settings.get(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing required setting: " + key);
        }
        return value;
    }
}

SecretProvider fake = new FakeSecretProvider(Map.of(
        "SOURCE_JDBC_URL", "jdbc:postgresql://localhost:5432/source_test",
        "SOURCE_DB_USER", "test_reader",
        "SOURCE_DB_PASSWORD", "dummy-source-value",
        "SINK_JDBC_URL", "jdbc:postgresql://localhost:5432/sink_test",
        "SINK_DB_USER", "test_writer",
        "SINK_DB_PASSWORD", "dummy-sink-value"
));
~~~

The `dummy-...` values are fake test data only. Do not call `openSource()`/`openSink()` with this fixture unless a matching test database is configured. When testing data-processing logic, mock connections so no database is required; for integration tests, use dedicated test accounts with scoped privileges.

## 5. Secret Management Strategies by Environment

### 5.1. Local Development

- Use credentials dedicated strictly to **development** databases/brokers; never copy production accounts.
- Load secrets from a local file outside version control, environment variables, or team secret tooling. Add local files to ignore rules, remembering `.gitignore` does not remove secrets previously committed.
- Provide `.env.example` or documentation containing **only variable names and placeholders**—never real values.
- Never use database admin accounts to run everyday data-processing examples.

### 5.2. CI/CD and Automated Testing

- Store secrets in the CI/CD secret store or fetch temporary credentials via integrated workload identity; scope by environment/job.
- Grant secrets only to jobs that need them; avoid supplying them to builds or tests that do not connect to real systems.
- Never print the full environment, config files, authorization headers, or stack traces containing connection strings to job logs.
- Never automatically expose production credentials to pull requests from untrusted code.
- When building artifacts/container images, verify no secret files or sensitive debug outputs are packaged inside.

### 5.3. Staging and Production

- Prefer **managed identities / workload identities** and short-lived credentials whenever sources/sinks support them.
- If long-lived passwords or API keys are unavoidable, store them in an encrypted secret manager with access controls, auditing, and rotation policies.
- Map identities separately per application, environment, source, and sink; never reuse one account across all pipelines.
- In container orchestration, both mounted secret files and injected environment variables require runtime controls. Mounted files allow platforms to update values on disk, but **the application/pool must actively reload them**; never assume open connections automatically pick up rotated credentials.
- Protect secret-reading permissions on the cluster, node access, logs, and backups.

| Option | Advantages | Limitations to Understand |
| --- | --- | --- |
| Runtime environment variables | Simple, convenient for local/small apps | Values exist in process environment; hard to refresh on rotation |
| Permission-restricted mounted secret files | Decoupled from image; file can be swapped at runtime | Depends on file permissions, mount setup, and reload mechanism |
| Secret manager via SDK | Centralized versioning, audit, policy, and rotation | Requires bootstrap identity, TLS, caching, and outage handling |
| Workload identity / short-lived tokens | Reduces long-lived stored credentials | Depends on source/sink IAM support, token refresh, and config |
| Hardcoded passwords/keys | Unacceptable | Hard to revoke, easy to leak, and blurs environments |

## 6. Least-Privilege Access for Sources and Sinks

Separating permissions goes beyond having two password variables. Each account needs only the permissions required for its role:

| Identity | Sufficient Permissions | Permissions to Withhold |
| --- | --- | --- |
| `orders-reader` on source database | `SELECT` on permitted tables/views | `INSERT`, `UPDATE`, `DELETE`, schema changes, admin privileges |
| `metrics-writer` on sink database | `INSERT`/`UPDATE` on target summary tables | Reading out-of-scope PII tables, dropping schemas, admin |
| `events-consumer` on broker | Consume input topics, use assigned consumer group | Publishing to arbitrary topics, modifying cluster config |
| `results-producer` on broker | Produce to target topic | Reading sensitive topics or administering broker |
| `archive-writer` on object storage | Write to output bucket/prefix | Reading or deleting the entire source bucket |

In **distributed** pipelines, multiple workers may share a workload identity by design, yet that identity's permissions must still be precisely scoped. Where isolation between tenants or datasets is required, consider separating identities by tenant, namespace, or resource so a bug in one worker cannot read or overwrite all data.

When sources contain sensitive data, restrict **readable data** via views or row-level policies where suitable. When sinks store aggregated data, control destination tables and retention policies so write permissions do not become a data-exfiltration path.

## 7. Secret Rotation, Expiration, and Revocation

**Rotation** replaces old secrets with new ones on a schedule or upon suspected compromise. If a password is changed while a pipeline still holds an old connection pool, jobs can fail mid-run. Procedures must account for active connections and replayability:

1. **Prepare:** identify which sources/sinks use the secret, who owns it, token lifetimes, batch schedules, and streaming checkpoints/offsets.
2. **Provision new version:** update the target system and secret store. Where dual active credentials are supported, create a controlled overlap window.
3. **Roll out refresh:** clients fetch new credentials, refresh pools/producers/consumers per library capability, and recover dropped connections.
4. **Verify:** connect under least privilege, process a test batch, and verify aggregation accuracy and sink side effects.
5. **Revoke:** disable the old credential once workloads have fully migrated; confirm no old workload still depends on it.
6. **Observe:** monitor auth failure rates, retries, queues, latency, lag, and committed checkpoints/offsets.

Never rotate by updating a secret in one place and assuming every running JVM reloads it automatically. Many connection pools, HTTP clients, and broker clients cache credentials in objects or connections until recreated. Short-lived tokens also require refresh logic and clock-skew handling.

When **secret exposure** is suspected, prioritize revoking/rotating the credential, reviewing access audits, and assessing what data may have been accessed. Removing a string from a new commit does not make an already-exposed credential safe. If it was ever committed to git, follow repository history-cleanup procedures too, but **rotation/revocation** is the immediate primary defense.

## 8. Handling Authentication Errors Without Leaking Secrets

A pipeline must distinguish **missing configuration**, **invalid/revoked credentials**, **expired tokens**, **insufficient privileges**, **transient connectivity drops**, and **overloaded sinks**. Each requires different handling.

| Situation | Appropriate Response | What to Avoid |
| --- | --- | --- |
| Required reference or secret missing | Fail fast; report missing config key name | Printing the entire environment map or passwords |
| Password/token rejected | Flag auth error, inspect rotation/permissions; stop or bounded-retry if credential refresh is possible | Retrying forever with the same wrong password |
| Expired token | Refresh from identity provider when supported; bounded retry | Logging old or new tokens |
| Insufficient privileges at source/sink | Report authorization error, block unauthorized action | Escalating to an admin account |
| Secret manager temporarily unavailable | Bounded backoff; use short-lived cache if policy permits and still valid | Reusing stale credentials indefinitely or falling back to hardcoded secrets |
| Transient network error | Retry with backoff, jitter, and load caps | Triggering a retry storm causing backpressure |

Operational messages should include **error code**, **logical connection name**, and **correlation ID** instead of credentials. For example:

~~~text
WARN pipeline=orders-daily component=source-db
     code=AUTH_REFRESH_FAILED attempt=2 correlationId=7b2f...
~~~

Never emit `Authorization` headers, JDBC connection strings with passwords, certificate payloads, or tokens into logs. Note that some third-party library exceptions include endpoints, URLs, or sensitive parameters. Before forwarding errors to centralized logging, configure redaction, control log levels, and review how exceptions are formatted.

### Impact on Batch and Streaming Correctness

- If the **source** fails authentication, never write an empty summary to the sink and mark it successful: that produces false results due to missing data.
- If the **sink** rejects write permissions, preserve checkpoint/offset and retry mechanisms consistent with the processing contract so records are not silently lost.
- If the sink succeeded but the client missed the ACK due to timeout, retries can write duplicates. Enforce idempotency/upserts/transactions/outbox per architecture; good secret management does not solve duplicate writes on its own.
- With stateful windows, restarting after rotation must restore state/checkpoints consistently; never store tokens or passwords inside state or checkpoints.
- In distributed pipelines, an auth-failing pod/worker must not tight-loop retry and overload sources/sinks; use backoff and concurrency caps.

## 9. Testing Pipeline Secret Management

Include the following cases in an appropriate test suite:

| Test Group | Input / Simulation | Expected Outcome |
| --- | --- | --- |
| Missing secret | `SOURCE_DB_PASSWORD` absent | Clear config error, no secrets in logs |
| Empty secret | Provider returns blank string | Rejected before opening connection |
| Identity separation | Fake provider supplies two distinct credential sets | Source uses SOURCE keys, sink uses SINK keys |
| Source permissions | Read-only account attempts a write | Database rejects regardless of Java `setReadOnly` |
| Sink permissions | Sink account accesses out-of-scope resource | Access denied |
| Secret manager transient error | Provider throws transient failure | Bounded retry, error-coded metric, no credential leak |
| Rotation | Provider switches from version A to B | New connections use B after reload, never stuck on A |
| Token expiration | Client receives expired/unauthorized error | Refreshes if contract permits, no infinite loop |
| Log inspection | Trigger DB or API failure and log | Zero passwords, tokens, or sensitive headers present |
| Reprocessing after sink error | Write succeeds but ACK lost | No inflated counts or duplicate business side effects |

A small unit test for the provider can use fake data and verify missing-key errors:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

import java.util.Map;

class SecretProviderTest {
    @Test
    void returnsConfiguredValue() {
        SecretProvider provider =
                new FakeSecretProvider(Map.of("SOURCE_DB_USER", "test_reader"));

        assertEquals("test_reader", provider.required("SOURCE_DB_USER"));
    }

    @Test
    void missingSettingReportsOnlyItsName() {
        SecretProvider provider = new FakeSecretProvider(Map.of());

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> provider.required("SOURCE_DB_PASSWORD"));

        assertEquals(
                "Missing required setting: SOURCE_DB_PASSWORD",
                error.getMessage());
    }
}
~~~

`FakeSecretProvider` is the mock class shown in Section 4, placed in the same test package. This test verifies mock config retrieval and error messaging; it **does not prove** credentials are secure in infrastructure. Combine it with integration tests of database/broker privileges, log inspection, CI configuration checks, and rotation drills.

## 10. Deployment Checklist and Common Mistakes

Before deploying a Java pipeline to an environment with real data, check:

1. **Secret detection:** verify source code, configs, test files, logs, and images contain no real credentials; use secret scanning in CI.
2. **Authorization:** source and sink use identities tailored to their tasks, separated across environments and resources; no admin accounts for routine jobs.
3. **Runtime injection:** adapters fetch from workload identity/secret managers or controlled runtime mechanisms; values never reside in built artifacts.
4. **Transit and storage:** enforce TLS on connections, restrict read permissions on files/sockets/secret stores, and minimize caching/memory residency of secrets.
5. **Operations:** rotation/revocation procedures, pool/client reload mechanisms, access auditing, and expiration alerts are active.
6. **Error handling:** never write secrets to logs/metrics/traces, never retry invalid credentials indefinitely, and never ignore missing-data failures.
7. **Pipeline correctness:** measure and test reruns, checkpoints, sink commits, post-rotation recovery, and duplicate side-effect prevention.
8. **Documentation:** list variable/reference names, required permissions, and test-environment setup; never put actual secret values in docs.

Common pitfalls to avoid:

- Moving a password from a Java file into a still-committed `application.yml` and assuming it is protected.
- Using one all-powerful credential for source, sink, and administrative tasks.
- Putting passwords inside JDBC URLs for "easy debugging" or logging full configs at startup.
- Keeping tokens indefinitely in static variables, connection pools, and checkpoints, rendering rotation ineffective.
- Running integration tests against production data and production credentials just to save fixture setup time.
- Testing only that connections work while ignoring least privilege, revocation failures, and recovery.

## 11. Applied Exercises

**Exercise 1 — Source and sink configuration.** For a pipeline reading an orders table, filtering and aggregating via Java Streams, and writing a summary table, list the required config variables/references. Separate ordinary config from secrets, and describe two least-privilege database identities.

**Exercise 2 — Refactor insecure code.** Given code containing `DriverManager.getConnection("jdbc:...","admin","password123")`, replace it with `SecretProvider` and separate source/sink connections. Ensure real password values are supplied strictly at runtime.

**Exercise 3 — Rotation error handling.** Design a scenario where a streaming consumer's token is revoked mid-window. Show how to fetch a new token, reinitialize the client, keep checkpoints consistent, perform bounded retries, and avoid inflating counts/side effects at the sink.

**Exercise 4 — Testing.** Using `FakeSecretProvider`, write tests for missing secrets, blank secrets, source/sink separation, and non-leaking error messages. If a test database is available, confirm read-only/read-write permissions are enforced as designed.

**Completion criteria:** learners can run a pipeline with credentials supplied externally from application code; clearly explain secret management per source/sink, least privilege, rotation/revocation plans, and tests ensuring neither secrets leak nor results corrupt upon authentication failures.
