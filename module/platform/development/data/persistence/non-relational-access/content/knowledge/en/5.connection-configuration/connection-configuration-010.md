# Keeping Secrets Out of Source Code and Avoiding Leaks in Connection Strings or Logs

## 1. Context and Objectives

Java applications in **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** connect to NoSQL stores: MongoDB (document), Redis (key-value), Cassandra (wide-column), and Neo4j (graph). Each connection specifies endpoints, ports, database/keyspace names, driver options, TLS settings, and authentication identities. **A working connection does not equal a securely configured connection.**

This lesson in the **Connection and Configuration** chapter establishes three requirements:

1. Keep passwords, tokens, private keys, and other secrets **out of source code, committed config files, container images, and build artifacts**.
2. Prevent credentials from appearing in **connection URIs, startup logs, error messages, tracing, monitoring, and health endpoints**.
3. Enforce **access identities, least privilege, TLS, secret lifetimes, and rotation workflows** for each datastore.

A common mistake:

```java
// WRONG: replacing <PASSWORD> with a real password leaks it via code and logs.
String uri = "mongodb://app_user:<PASSWORD>@db.internal:27017/catalog";
log.info("Connecting with {}", uri);
```

This URI embeds authentication identity. With a real credential, it enters source code, pull requests, Git history, and every log aggregator. Changing the log level from INFO to DEBUG does not solve the issue because DEBUG can be turned on during incident troubleshooting.

**Design principle:** connection addresses are configuration; credentials are secrets delivered via a dedicated runtime channel; logs contain only approved diagnostic fields.

## 2. Through What Channels Can Secrets Leak?

| Information Type | Example | How to Handle |
|---|---|---|
| Non-secret config | Pool size, timeout, logical name | Can be stored in `application.yml` |
| Infrastructure info | Hostname, cluster, topology, keyspace | Limit exposure; avoid exposing in public APIs unnecessarily |
| Auth secrets | Passwords, Redis ACL secrets, access tokens, API keys | Secret manager or secure runtime injection |
| Cryptographic material | TLS private keys, keystore passwords, signing keys | Provision with strict permissions; maintain revocation workflows |
| Sensitive data | BSON values, Redis payloads, CQL/Cypher bind parameters | Do not log by default; govern retention and access |

Do not audit only `application.yml`. Secrets also leak via Git history, `.env` files, command-line arguments, shell history, CI output, Docker layers, heap dumps, process environments, exception messages, driver command tracing, APM spans, and Actuator endpoints. A service can fetch a secret properly from a secret manager and then **accidentally log the entire configuration object holding that secret**.

Encryption at rest and TLS in transit protect only their respective stages. Once a driver receives a credential, it resides in application memory; debug access, crash dumps, and logs must also be controlled.

### 2.1. Connection Configuration Contract

For each datastore, decide:

| Item | Question |
|---|---|
| Endpoint | Which target for dev/staging/prod? How are TLS and hostname verification configured? |
| Identity | Which service account may read/write which data? |
| Secret source | Secret manager, mounted file, or environment injection? |
| Client | Which driver/connection pool is created and who closes it? |
| Timeout/retry | On auth errors, network drops, or write timeouts, how does it behave? |
| Logging | Which logical dependency names and failure codes are allowlisted for logs? |
| Rotation | When credentials change, must pools be reinitialized? |
| Verification | Which test proves secrets never appear in output? |

Never set fallback passwords like `DB_PASSWORD=changeme` to make startup "convenient." If a required secret is missing, the application should **fail fast**, reporting only which config key is missing without dumping the environment or raw properties.

```mermaid
flowchart LR
    A[application.yml: hosts and timeouts] --> C[Spring Boot configuration]
    B[Secret manager or protected mount] --> D[Runtime injection]
    D --> C
    C --> E[Java driver / connection pool]
    E --> F[(MongoDB / Redis / Cassandra / Neo4j)]
    E -. allowlisted metadata .-> G[Metrics and logs]
```

## 3. Spring Boot: Separating Regular Config from Credentials

The illustrative YAML below targets modern Spring Boot/Spring Data versions; **verify exact property names and support in your actual version**. Hostnames are examples. Cassandra TLS settings must be added according to your driver and infrastructure.

```yaml
spring:
  data:
    mongodb:
      host: mongodb.internal.example
      port: 27017
      database: catalog
      authentication-database: admin
      username: "${APP_MONGO_USERNAME}"
      password: "${APP_MONGO_PASSWORD}"
    redis:
      host: redis.internal.example
      port: 6380
      username: "${APP_REDIS_USERNAME}"
      password: "${APP_REDIS_PASSWORD}"
      ssl:
        enabled: true
  cassandra:
    contact-points: cassandra.internal.example
    port: 9042
    local-datacenter: dc1
    keyspace-name: access_events
    username: "${APP_CASSANDRA_USERNAME}"
    password: "${APP_CASSANDRA_PASSWORD}"
  neo4j:
    uri: neo4j+s://neo4j.internal.example:7687
    authentication:
      username: "${APP_NEO4J_USERNAME}"
      password: "${APP_NEO4J_PASSWORD}"
```

In real files, saved placeholders use standard Spring property placeholder syntax, e.g. `${APP_MONGO_PASSWORD}`. The runtime must supply each variable's value; never store real passwords in YAML files. This snippet shows a multi-datastore app; each service should configure only the stores it actually uses.

Store-specific notes:

- **MongoDB:** this example specifies separate host/port and authentication properties. When using `mongodb+srv`/Atlas or multiple hosts, use the appropriate client configuration; never arbitrarily mix `uri` with separate host/username properties assuming all take effect together.
- **Redis:** configure user/password per Redis ACLs and real endpoints. Verify the TLS port and trusted CA; do not merely toggle a property and ignore certificate failures.
- **Cassandra:** `local-datacenter` must match topology. Username/password does not replace TLS settings; configure SSL context/trust separately where required.
- **Neo4j:** scheme `neo4j+s://` indicates encrypted connectivity with certificate verification per driver conventions, requiring a valid chain of trust and hostname.

### 3.1. Environment Variables Are Not an Absolute Vault

Environment variables keep secrets out of source code, yet privileged processes can read environments; debugging, crash dumps, or misconfigured orchestration can expose them. Depending on your threat model, use a secret manager SDK, workload identity, or restricted-permission file mounts. Never pass credentials as command-line arguments like `--spring.data.redis.password=<PASSWORD>` because process listings or shell histories can record them.

Files like `application-dev.yml` and `application-prod.yml` may hold non-secret timeouts and endpoints; never put real passwords in any profile. Adding `.env` to `.gitignore` does not erase copies already committed or shared. Once a secret leaks, **revoke or rotate it** rather than merely deleting a line in Git.

## 4. Avoid Embedding Secrets in URIs When Credential-Separated APIs Exist

| Store | Risky String Example | Recommended Direction |
|---|---|---|
| MongoDB | `mongodb://user:<PASSWORD>@host/db` | Separate credentials from endpoints via client settings/properties |
| Redis | `redis://user:<PASSWORD>@host:6379` | Use connection factories or configs with separate credentials |
| Cassandra | DSN, auth config, or CLI options containing passwords | Separate auth provider and secrets from contact points |
| Neo4j | URL/URI embedding username/password/token | Secret-free endpoint URI, using `AuthTokens` or Spring authentication |

Strings showing `<PASSWORD>` merely illustrate the risk and **do not assert every driver supports that URL syntax**. One driver might mask passwords in `toString()`, yet another layer might still log the raw URI. Percent-encoding merely escapes URL syntax characters and does not encrypt or protect secrets.

### 4.1. MongoDB Java Driver: Credentials Separated from Connection String

```java
import com.mongodb.ConnectionString;
import com.mongodb.MongoClientSettings;
import com.mongodb.MongoCredential;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;

String endpoint = "mongodb+srv://cluster.example.org/catalog";
String user = System.getenv("APP_MONGO_USERNAME");
String password = System.getenv("APP_MONGO_PASSWORD");
if (user == null || user.isBlank() ||
    password == null || password.isEmpty()) {
    throw new IllegalStateException("Missing MongoDB credential");
}

MongoClientSettings settings = MongoClientSettings.builder()
    .applyConnectionString(new ConnectionString(endpoint))
    .credential(MongoCredential.createCredential(
        user, "admin", password.toCharArray()))
    .build();

MongoClient client = MongoClients.create(settings);
// In real applications, manage lifecycle and close the client at shutdown.
```

This pattern uses the MongoDB Java Driver directly. If using Spring Data MongoDB, configure `MongoTemplate`/repositories to use a single managed client; avoid spawning extra unintended pools. Never log `settings`, credentials, or raw exception messages. Note that the password still sits in application memory during authentication even when absent from the URI.

### 4.2. Neo4j Java Driver: URI Specifies Location, AuthToken Authenticates

```java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;

String uri = "neo4j+s://neo4j.internal.example:7687";
String user = System.getenv("APP_NEO4J_USERNAME");
String password = System.getenv("APP_NEO4J_PASSWORD");
if (user == null || user.isBlank() ||
    password == null || password.isEmpty()) {
    throw new IllegalStateException("Missing Neo4j credential");
}

Driver driver = GraphDatabase.driver(
    uri, AuthTokens.basic(user, password));
// Inject driver; call close() when the application shuts down.
```

With Spring Data Neo4j, you can use the Spring Boot–configured bean from URI and authentication properties, provided credentials are injected at runtime and never logged. Even when an auth token is outside the URI, never log the token itself or objects holding it.

### 4.3. When an SDK Requires a URI Containing Credentials

If a vendor only issues a DSN/URI containing a token or password:

1. Treat **the entire URI string as a secret**, loading the whole string via secret management.
2. Never put that string into source code, terminal commands, logs, traces, health endpoints, or exceptions.
3. Substitute a logical alias (e.g., `catalog-mongo-primary`) whenever emitting diagnostic messages.
4. Encode special characters strictly per driver documentation; encoding never substitutes for secrecy.
5. Test both config loading and failure paths rather than relying on regexes to scrub every secret format.

## 5. Logging and Tracing: Emit Only Allowlisted Fields

Logging like this can turn a connection failure into a secret leak:

```java
// WRONG: driver messages may include URIs, hostnames, or credentials.
log.error("Mongo connection failed: " + exception.getMessage());

// WRONG: configuration objects may contain passwords/tokens.
log.debug("Connection config: {}", connectionProperties);

// Caution: stack traces can carry sensitive details depending on the driver.
log.error("Connection failed", exception);
```

Instead of printing unchecked values, define an **allowlist of loggable fields**:

```java
String dependency = "mongo-catalog";
String failureClass = classifyFailure(exception);
log.warn(
    "datastore_connect_failed dependency={} class={} attempt={}",
    dependency, failureClass, attempt);
```

Here `classifyFailure` is an application-defined helper returning only fixed codes such as `AUTH_REJECTED`, `TLS_HANDSHAKE_FAILED`, `NETWORK_UNAVAILABLE`, and `TIMEOUT`. **Never** have it return raw `exception.getMessage()` or `toString()`. This snippet illustrates the design concept and is not a standalone compilable Java method since `exception`, `attempt`, and the classifier belong to the application.

| Channel | Should Emit | Should Never Emit |
|---|---|---|
| Application logs | Logical datastore, error category, non-sensitive request/trace ID | Passwords, auth URIs, raw properties, tokens |
| Health/Actuator | `UP`/`DOWN` or access-controlled error codes | Full connection config, usernames/passwords |
| APM/tracing | Latency, allowlisted operation names, aggregate outcomes | Bind parameters with personal data, credentials, payloads |
| Driver debug | Bounded details per environment policy | Full config dumps, auth tokens, raw data-bearing commands |
| Log collector | Pre-filtered logs, RBAC, proper retention | Unfiltered secrets hoping the collector will scrub them |

### 5.1. Driver-Specific Leak Vectors

- **MongoDB:** connection strings, `MongoClientSettings`, command monitoring, MongoDB filters containing sensitive values, driver exceptions.
- **Redis:** ACL credentials, Redis URIs, command logging/monitoring, full payloads on `SET` or `HSET`, Redis connection factory details.
- **Cassandra:** CQL statements with bound values, query tracing, auth providers/configs, driver errors.
- **Neo4j:** `AuthToken`, Bolt/Neo4j URIs, Cypher parameter values, driver tracing and debug output.

Parameterizing queries prevents string-concatenation injection, yet **does not automatically hide parameter values in logs**. A query like `WHERE email = ?` can still leak emails if tracing dumps all bound values.

### 5.2. Why You Should Not Rely Solely on Regex Redaction

A regex masking `password=...` can miss secrets inside JSON, URI user-info, headers, percent-encoded strings, custom objects, or differently named fields. **Never writing secrets to logs in the first place** is far more reliable than scrubbing after the fact. Collector redaction, CI secret scanning, and leak alerting are valuable secondary defenses.

If stack traces are strictly required for diagnostics, verify message behavior for the exact driver and version in use, restrict log access, limit retention, and avoid wrapping sensitive config values into exception messages.

## 6. Secrets in CI/CD and Kubernetes

Applications are typically built and deployed via pipelines. Never bake credentials into Dockerfiles, build args, or artifacts; never enable full environment dumps in CI steps. Supply secrets only to jobs and environments that truly need them. Where possible, use workload identities or authenticated secret-manager connections to reduce static password sprawl.

Example Kubernetes Deployment that **references** a platform-provisioned Secret:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-service
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog-service
  template:
    metadata:
      labels:
        app: catalog-service
    spec:
      containers:
        - name: app
          image: registry.example.org/catalog-service:1.0.0
          env:
            - name: APP_MONGO_USERNAME
              valueFrom:
                secretKeyRef:
                  name: catalog-mongo-auth
                  key: username
            - name: APP_MONGO_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: catalog-mongo-auth
                  key: password
```

The manifest holds references, **not secret values**. Secrets must still be created via secure workflows with restricted read permissions; never commit `Secret` manifests containing real values to Git. Kubernetes Secrets encode YAML values in base64; **base64 is not encryption**. Enforce RBAC, encryption at rest (e.g., etcd encryption), service account scoping, pod/volume policies, and log access controls.

With secrets injected via **environment variables**, updating a Kubernetes Secret does not automatically update environment variables inside running processes. Usually a rollout/restart or dedicated reload mechanism is needed depending on deployment design. With **mounted files**, check file update propagation and when the driver/client re-reads them; an already-open pool may keep using old credentials even after the file updates.

### 6.1. File Mounts and Secret Managers

A protected file mount or secret manager SDK reduces the chance of secrets appearing in command lines or environments, yet does not eliminate the need to protect filesystems, pod permissions, memory dumps, or post-read logging.

Never call `Files.readString(...)` and log the entire contents to "verify secret readability." Validate existence, permissions, valid length, and categorized errors; never blindly `trim()` passwords because whitespace may be part of the real secret. With dynamic credentials, track credential TTLs and refresh clients before tokens expire.

## 7. TLS, Server Verification, and Least Privilege

Keeping passwords out of source code while sending them over unencrypted connections is still inadequate. For stores authenticating with usernames/passwords or tokens, enforce TLS and **verify certificates/hostnames** per deployment model.

| Datastore | Configuration Points to Verify |
|---|---|
| MongoDB | Enable TLS matching topology; trust CA and verify server hostname; never disable checks just to connect |
| Redis | Use TLS port/endpoint, verify CA/certificate; configure per-account ACLs |
| Cassandra | Enable SSL/TLS for native driver/CQL as needed; configure SSL context/truststore and hostname verification per driver |
| Neo4j | Pick verified TLS schemes like `neo4j+s://` and verify chain of trust/hostname |

TLS protects data in transit and helps verify the remote endpoint. It **does not replace** authorization, encryption at rest, or secret management. If servers use a private CA, distribute the trust anchor securely; never disable certificate verification in production to hide misconfigured trust.

### 7.1. Least Privilege per Store

| Datastore | Example Account Policy |
|---|---|
| MongoDB | Service account scoped to required databases/collections; separate read-only vs. read-write where suitable |
| Redis | ACL restricting commands and key patterns; avoid using admin accounts for every service |
| Cassandra | Role scoped to required keyspaces/tables; avoid unnecessary schema-change or admin rights |
| Neo4j | Permissions scoped by database, role, and required graph operations; never use admin as an app account |

Isolate credentials by **environment**, **service**, and **privilege tier**. If one password is shared across all systems, a single small leak compromises multiple stores. Separating accounts limits blast radius and enables targeted revocation.

## 8. Rotating and Revoking Secrets While Applications Run

Credentials must change on expiration, staff turnover, permission changes, or suspected compromise.

```mermaid
flowchart LR
    A[Create new credential] --> B[Grant least privilege]
    B --> C[Provision via secret manager]
    C --> D[Roll out or reload client/pool]
    D --> E[Verify connectivity and load]
    E --> F[Revoke old credential]
    F --> G[Audit logs and remaining active instances]
```

A practical procedure should answer:

1. Does the datastore allow **two credentials to coexist** during transition? If not, plan a cutover compatible with acceptable downtime.
2. Do already-open pools keep using old authenticated sessions? Must the service restart, recreate client beans, or does the driver support refresh?
3. How does the new secret reach every instance, and how do you confirm every instance picked it up?
4. Are there metrics for `AUTH_REJECTED`, timeouts, success rates, and migrated instance counts?
5. After revoking the old credential, do you verify processes, audit logs, and background jobs?
6. If code rollback is needed, can the older code read the newly provisioned credential format?

**Rolling back application code does not roll back passwords.** Once the old credential is revoked, rolling back code alone can break all connections. Deployment plans must treat application versions and credential versions as separate lifecycles.

When a secret is found in logs or Git, contain further spread, revoke/rotate the credential, inspect audit logs, and remediate exposed copies per incident procedures. Deleting a secret in a new commit does not make the leaked credential safe.

## 9. Handling Connection Errors Without Exposing Information

| Situation | How to Handle |
|---|---|
| Missing required secret | Fail fast; log missing config key name without dumping environment |
| Wrong credential | Classify as `AUTH_REJECTED`; alert and check secret distribution, never retry unboundedly |
| Transient DNS/network blip | Bounded timeouts, backoff, and jitter without log flooding |
| Invalid TLS certificate/hostname | Report TLS verification error; fix trust/certificate, never disable verification |
| Rotated secret | Reload/restart driver and pool per design; monitor readiness |
| Timeout after writing data | Never blindly retry non-idempotent commands when outcome is unknown |
| Health check cannot connect | Return concise status; never expose config details or secrets in HTTP responses |

Example dependency status DTO **containing no exception details**:

```java
public record DependencyStatus(
    String dependency,
    String status,
    String failureClass
) {}

var state = new DependencyStatus(
    "redis-product-cache",
    "DEGRADED",
    "AUTH_REJECTED");
```

If returned over an API, expose only fields callers are authorized to view. Public endpoints may need only `UP/DOWN`; `failureClass` details belong in internal monitoring. Never let APIs return raw driver exceptions or stack traces.

A timeout after a write can occur **after the server executed the command**. For Redis `INCR`, Cassandra conditional writes, MongoDB updates, or Neo4j relationship creation, uncontrolled retries can cause unintended side effects. Design idempotency keys, conditional writes, or business-state checks.

## 10. Testing for Leaks and Configuration Reliability

Connection verification must test **connectivity**, **access permissions**, and **absence of sensitive traces**. Use synthetic canary secrets in tests; never use production credentials to test redaction.

| Check | Pass Criteria |
|---|---|
| Scan source, Git, CI output, and build artifacts | No real credentials or private keys committed |
| Startup missing credential | Fails fast, emits categorized message without printing raw settings |
| Startup invalid credential | Canary secret never appears in logs/traces/exceptions/Actuator |
| Inspect URI/DSN | Contains no credentials unless API mandates it; such DSNs are managed as secrets |
| Verify TLS | Invalid certificates/hostnames are rejected; valid CA connects |
| Verify least privilege | Account has permissions solely on required data and commands |
| Credential rotation | Updating secret, refreshing client/pool, and revoking old secret succeeds |
| Timeout/network tests | Bounded retries, no log floods, no unsafe write repetition |
| Inspect APM/health | No usernames/passwords, tokens, raw URIs, or secret payloads |

Designing a canary test:

```text
Given:
  A unique synthetic password string injected via runtime.
When:
  The driver attempts to connect with invalid credentials and throws an exception.
Then:
  Capture logs and traces within the test scope.
  Assert the canary string never appears in any output.
  Assert the error code classifies as AUTH_REJECTED.
```

Where possible, run integration tests against matching driver/server versions and real TLS in test environments. Mocking a Spring Data repository **does not prove** the driver hides URIs in exceptions, Actuator protects output, or secrets reload properly.

### 10.1. Checking Config Changes in Pull Requests

Reviewers should ask:

- Are secrets injected at runtime or placed in source, profiles, scripts, or Dockerfiles?
- Could URIs, stack traces, startup logs, metrics, traces, or health endpoints expose secrets?
- Do TLS/CA/hostname settings still verify server identity?
- Are account permissions scoped per service and datastore?
- If credentials rotate, how do pools/drivers handle and verify the change?
- Can timeouts and retries trigger log floods or duplicate writes?
- Have tests proven canary secrets never appear in output?

## 11. Practice Scenario

A Java service uses MongoDB for product catalogs, Redis for caching, Cassandra for event logging, and Neo4j for recommendation graphs. Legacy code looks like:

```java
// <PASSWORD> values are placeholders, not real passwords.
String mongoUri = "mongodb://service:<PASSWORD>@mongo:27017/catalog";
String redisUri = "redis://:<PASSWORD>@redis:6379";

log.info("Mongo URI = {}", mongoUri);
log.debug("Redis connection = {}", redisUri);
// application-prod.yml also stores real URIs for both stores.
```

Design improvements:

1. Identify current leak vectors, including Git history and log aggregators.
2. Diagram secret manager → runtime injection → Java drivers for all four stores; list what stays in Git.
3. Write example configurations separating endpoints from credentials and explain how to handle vendors requiring monolithic DSNs.
4. Propose an allowlist of error codes for auth, TLS, and network failures; specify log fields.
5. Outline a MongoDB password rotation workflow while two app instances run concurrently, ending with revoking the old credential.
6. Design tests for missing secrets, invalid passwords, invalid TLS, and canary secrets appearing in driver exceptions.
7. Explain why service-level accounts must still be separated even though all four connections use TLS.

### Self-Check Questions

1. Why is storing a password in a Kubernetes Secret as base64 not considered secure encryption?
2. Why do environment variables keep secrets out of commits yet not eliminate runtime exposure risks?
3. Why can logging raw `exception.getMessage()` or `MongoClientSettings` be dangerous?
4. If an SDK only accepts a token-bearing URI, how should the entire URI be classified?
5. Why do parameterized queries fail to protect parameter values if APM logs bind values?
6. Why prefer a fixed error-code allowlist when logging instead of relying solely on regex redaction?
7. If a Kubernetes Secret updates while a pod runs, will the Java client immediately use the new credential?
8. Why can code rollback fail after the old credential has been revoked?

**Key takeaway:** NoSQL authentication secrets must be provisioned and managed outside source code; avoid embedding them in URIs/logs when credentials can be separated, and when a secret-bearing URI is mandatory, protect the entire string as a secret. TLS, least privilege, log/trace controls, credential rotation, controlled error handling, and canary integration tests are essential parts of secure MongoDB, Redis, Cassandra, and Neo4j configuration.
