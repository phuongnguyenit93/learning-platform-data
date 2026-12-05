# Never Store Credentials in Spring Batch ExecutionContext

A Spring Batch job often needs to connect to databases, read files from object storage, call partner APIs, or publish messages to a broker. These operations typically require **credentials** such as database passwords, API keys, OAuth access tokens, refresh tokens, private keys, or connection strings containing authentication secrets. When building restartable jobs, developers are sometimes tempted to put credentials into `ExecutionContext` so workers can “grab them again when resuming”.

**This is an unsafe design.** `ExecutionContext` is **metadata that can be serialized and persisted to `JobRepository`**, not a secrets vault. Credentials placed in context can outlive the run, end up in metadata tables, backups, database replicas, diagnostic dumps, or another worker's runtime environment. Switching serializers from Java/Base64 to JSON does not make them safe; putting secrets in `JobParameters` does not solve it either, because job parameters can also be persisted in the repository.

This lesson belongs to the **ExecutionContext** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module aims at scaling Spring Batch for large data workloads using multi-threaded steps, parallel steps, partitioning, and distributed models—measuring bottlenecks, ensuring thread safety, handling retry/restart, operating jobs, and choosing architectures suited to real resources.

**Learning objectives:**

- Know why **you must never write credentials into `StepExecutionContext`, `JobExecutionContext`, or `JobParameters`**.
- Distinguish metadata for **identifying resources** from secrets for **authenticating resource access**.
- Understand leak paths through `JobRepository`, serialization, backups, logs, traces, and remote workers.
- Choose mechanisms to fetch secrets **at the time of use** via security configuration, secret providers, or workload identity.
- Handle restarts, secret rotation, expired tokens, access permissions, and provider outages.
- Write Java/Spring Batch 5.x examples, test that secrets are never persisted, and design a leak-response runbook.

## 1. Distinguishing Batch State from Authentication Credentials

`ExecutionContext` is Spring Batch's key–value store for holding state needed for recovery, such as reader positions and partition bounds. Credentials grant authorization to access resources; the two types of data have **completely different purposes and lifecycles**.

| Data Type | Example | Suitable for ExecutionContext? | Reason |
| --- | --- | --- | --- |
| Checkpoint | `orders.reader.nextIndex=1500` | Yes, if aligned with commit boundary | Progress recovery |
| Partition range | `startId=1001`, `endId=2001` | Yes | Describes logical work |
| Snapshot | `snapshotId=B2026-11` | Yes | Pins input for restart |
| Non-secret resource name | `sourceId=orders-v3` | Conditionally | Purely a reference, governed by access control |
| Database password | Source/target database password | **No** | Readable from metadata/backups |
| API key / bearer token | Key for calling partner APIs | **No** | Grants access and usually expires |
| OAuth refresh token | Token issuing new access tokens | **No** | Highly sensitive; can mint new tokens |
| Private key / certificate secret | Signing key or TLS private key | **No** | Severe risk if copied |
| Full connection URL with secrets | JDBC URL containing `user/password` | **No** | Secret is still persisted inside the URI |
| Signed URL | URL containing signature/expiry | **Usually no** | URL itself can act as a bearer credential |
| Secret alias/ID | `credentialProfile=orders-readonly` | **Conditionally** | Must contain no secret; must not grant access by itself |
| OAuth scope / role | Non-secret capability name | Conditionally | Carries business intent only, never replaces authorization |

**Lesson:** Not every string containing the word “credential” is a secret, yet never assume every reference is harmless. Aliases, secret vault paths, tenant IDs, or role names can disclose internal topology; classify sensitivity and restrict permissions per your threat model.

### Safe Checkpoint Example

```java
import org.springframework.batch.item.ExecutionContext;

public final class OrdersCheckpoint {
    public void save(ExecutionContext ctx,
                     long resumeAfterId,
                     String snapshotId) {
        if (resumeAfterId < 0 || snapshotId == null
                || snapshotId.isBlank()) {
            throw new IllegalArgumentException("Invalid checkpoint");
        }

        ctx.putInt("orders.checkpoint.schemaVersion", 1);
        ctx.putLong("orders.reader.resumeAfterId", resumeAfterId);
        ctx.putString("orders.reader.snapshotId", snapshotId);
        // DO NOT add dbPassword/apiKey/accessToken.
    }
}
```

On restart, the reader reopens the source by `snapshotId` and `resumeAfterId`. Credentials are supplied **separately** by the authentication infrastructure in the worker's environment.

## 2. Why Can ExecutionContext Persist Data Long-Term?

Spring Batch generally has two contexts:

- **`StepExecutionContext`**: belongs to a `StepExecution`, typically holding reader checkpoints, partitioning bounds, and `ItemStream` state.
- **`JobExecutionContext`**: belongs to a `JobExecution`, typically holding metadata shared across Steps.

With a JDBC `JobRepository`, contexts are written to tables such as `BATCH_STEP_EXECUTION_CONTEXT` and `BATCH_JOB_EXECUTION_CONTEXT`. These rows can persist long after a job finishes as `COMPLETED` or `FAILED`, governed by the system's retention policy.

```mermaid
flowchart TB
    APP["Reader / Listener / Partitioner"] --> EC["ExecutionContext\nMap key -> value"]
    EC --> SER["ExecutionContextSerializer"]
    SER --> JR["JobRepository DAO"]
    JR --> META[("BATCH_*_EXECUTION_CONTEXT")]
    META --> BK["Backups / replicas / snapshots"]
    META --> REST["Deserialize on restart"]
    REST --> WORK["New Worker / StepExecution"]
    BAD["Secret in context"] --> EC
    BK --> RISK["Secret outlives the job lifecycle"]
    WORK --> RISK
```

Anyone with read access to metadata or backups can inspect data from long before. Even expired credentials can still leak internal configuration or be replayed elsewhere. Metadata copies can end up outside the original secret owner's control boundary.

**`ExecutionContext.putString(...)` is not an “in-RAM-only” operation.** When the framework persists the context, values are written to the database with no guarantee they will vanish once the job completes.

## 3. Why Don't Base64, JSON, and Java Serialization Protect Secrets?

`ExecutionContextSerializer` converts context data into a representation storable in `JobRepository`. In Spring Batch 5.x, `DefaultExecutionContextSerializer` uses Java object serialization and Base64 encoding; other setups may use JSON or custom serializers.

- **Base64 is encoding, not encryption.** Anyone with the bytes and standard tools can decode it.
- **JSON is a format**, usually directly human-readable; it provides zero confidentiality.
- **Java serialization** may look opaque to the human eye, yet it is not a secret-protection mechanism—and adds deserialization vulnerabilities if tampered with by untrusted parties.
- **TLS** protects data in transit within its scope, never erasing secrets stored inside metadata.
- **Database encryption at rest** protects certain physical storage access threats, yet authorized query users or applications still see plaintext once decrypted.
- **Encrypting secrets individually before placing them in context** reduces certain storage risks while complicating key management, rotation, and recovery; it is not a default replacement for a secret manager.

If an application needs secrets, the primary rule is **never put secrets into context in the first place**. Proper secret management, least-privilege access, and short credential lifetimes beat serializing secrets and trying to hide them.

### Do Not Rely on Raw Substring Checks

Because credentials in metadata may be Base64-encoded or serialized in another format, checking `serializedText.contains(token) == false` **does not prove** the context is secret-free. Proper testing must inspect **keys and values before serialization** against an explicit allowlist contract, alongside controlled verification on test data.

## 4. Unexpected Places Where Credentials Can Surface

It's not just the two context tables. An application can inadvertently leak secrets into other channels:

| Storage / Output | Common Leak Path | Safeguard |
| --- | --- | --- |
| `StepExecutionContext` | `ctx.putString("apiToken", token)` | Store only non-secret checkpoints/metadata |
| `JobExecutionContext` | Listener promotes secret to Job context | Never promote/write credentials |
| **`JobParameters`** | Launching job with `password`/`accessToken` | Use only identifying/non-secret parameters |
| `JobRepository` tables & backups | Serialized metadata retained long-term | Least privilege, retention, encryption at rest |
| `ExitStatus` / exception messages | HTTP client prints URL/headers/tokens | Redaction; safe exception wrapping |
| Structured logs / MDC | Logging full params/context/requests | Field allowlist; never log secrets |
| Metrics / tracing | Secret accidentally used as tag/span attribute | Non-sensitive, low-cardinality tags only |
| Message brokers | Token placed in remote headers/payloads | Use worker service identity instead |
| Thread dumps / heap dumps | Secrets lingering in heap, singletons/caches | Restrict dumps, ACL/retention, short-lived tokens |
| Config / CI/CD | Hardcoded passwords or printed env vars in pipelines | Secret injection, strict ACLs, masking, audits |

Putting a token in `jobParameters['apiToken']` and reading it with `@StepScope` **does not prevent** persistence in `JobRepository`. `JobParameters` are run metadata and can be persisted in parameter tables—they are not a secret distribution channel.

## 5. Anti-Pattern: Writing Passwords into StepExecutionContext

Code to avoid:

```java
// Wrong: putting passwords into restartable metadata.
ExecutionContext context = stepExecution.getExecutionContext();
context.putString("target.db.password", databasePassword);
context.putString("api.authorization", bearerToken);
```

At every checkpoint where the context persists, these values can be serialized and saved to the repository. If a `JobExecution` has multiple partitions or Steps, multiple copies accumulate.

### Better Approach

```java
ExecutionContext context = stepExecution.getExecutionContext();
context.putString("input.snapshotId", snapshotId);
context.putLong("reader.resumeAfterId", committedKey);

// Worker obtains credentials via a DataSource/SecretProvider configured
// for the runtime environment, never through ExecutionContext.
```

Restartability relies on **data describing position and input source**, not on preserving the old password. When a new worker runs, it authenticates using currently valid credentials granted appropriate permissions.

## 6. Anti-Pattern: Credentials in JobParameters

Suppose an `exportOrders` Job receives at launch:

```text
batchId=B2026-11
apiToken=<REDACTED>
```

If code uses:

```java
@Value("#{jobParameters['apiToken']}")
String apiToken;
```

then even on a `@StepScope` bean, the token still comes from `JobParameters`. Those parameters can live long-term in `JobRepository` and appear in operational dashboards or logs whenever operators inspect the job.

**Replace with:**

```text
JobParameters:
  batchId=B2026-11
  snapshotId=orders-v3

Worker configuration:
  service identity / secret provider capability = orders-export
```

Here `orders-export` is a **non-secret capability name**; the worker must still authenticate and be authorized to access the real secret. Never turn an unchecked alias into arbitrary secret-fetching authority.

### Identifying Parameters Must Stay Clean Too

`JobParameters` carry an identifying flag used to define `JobInstance`. Never make a token an identifying parameter because:

1. Token rotation changes `JobInstance` identity even though the business work hasn't changed.
2. Tokens get persisted in long-lived metadata.
3. Restarts and audits become confusing when the same `batchId` unexpectedly spawns multiple instances.

A credential is not **batch job identity**.

## 7. Safer Pattern: Store References, Fetch Secrets on the Worker

```mermaid
flowchart LR
    S["Scheduler"] --> M["Manager Job\nbatchId/snapshotId"]
    M --> EC["ExecutionContext\ncheckpoint + logical work key"]
    M --> Q["Partition/Chunk request\nno tokens"]
    Q --> W["Worker identity"]
    W --> SP[("Secret provider / IAM")]
    SP --> ST["Valid credential\nscoped only where needed"]
    ST --> DB["DB / API / broker"]
    W --> EC
```

An ideal flow:

1. The job launches with non-secret **job metadata**.
2. Workers are granted a **service identity** by the infrastructure (service account, workload identity, mTLS identity, or policy-issued credentials).
3. Before calling a source/destination, the worker uses its identity to obtain valid short-lived credentials/tokens from a **secret provider**, or authenticates directly if the resource supports it.
4. Secrets are used solely by connection clients—never pushed into `JobParameters`, `ExecutionContext`, broker headers, or logs.
5. Workers save checkpoints at commit boundaries via `ItemStream` and `JobRepository`.
6. When restarting on another worker, the new identity obtains valid credentials; checkpoints remain intact because they **do not depend on tokens**.

**Do not equate “secret alias” with “secret content”.** You may store a reference key/ID if your contract allows it and the alias is non-sensitive, provided the worker **authorizes** that alias against the job/tenant/role rather than letting callers pick arbitrary secrets by editing headers or contexts.

## 8. DataSource Configuration: Put Credentials in the Right Layer

For JDBC readers/writers, the standard practice is configuring a dedicated `DataSource` via infrastructure/secret injection rather than having readers pull passwords from `ExecutionContext`.

Illustrative Spring Boot configuration:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://db.internal:5432/orders
    username: ${ORDERS_DB_USER}
    password: ${ORDERS_DB_PASSWORD}
```

Environment variables here are simply **one runtime secret-passing option**, not a claim that env vars are always secure. Some platforms expose env vars via process inspection, debug endpoints, logs, shell history, or CI/CD. For stricter requirements, prefer workload identity, secret managers, or platform-native integrations with strict ACLs and auditing.

`DataSource` is configured and managed by Spring, supporting connection pooling, TLS, and proper credential rotation. `ItemReader`/`ItemWriter` inject the configured `DataSource` without passing passwords through `JobParameters`.

### Reader Configuration

```java
import javax.sql.DataSource;

import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcPagingItemReader;
import org.springframework.batch.item.database.builder.JdbcPagingItemReaderBuilder;
import org.springframework.batch.item.database.support.PostgresPagingQueryProvider;
import org.springframework.batch.item.database.Order;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;

import java.util.Map;

@Bean
@StepScope
public JdbcPagingItemReader<OrderRow> ordersReader(
        DataSource ordersDataSource,
        @Value("#{jobParameters['batchId']}") String batchId,
        @Value("#{stepExecutionContext['range.startId']}") Long startId,
        @Value("#{stepExecutionContext['range.endId']}") Long endId) {

    if (batchId == null || batchId.isBlank()
            || startId == null || endId == null
            || startId >= endId) {
        throw new IllegalArgumentException("Invalid worker input");
    }

    var query = new PostgresPagingQueryProvider();
    query.setSelectClause("SELECT id, amount");
    query.setFromClause("FROM staging_orders");
    query.setWhereClause(
            "WHERE batch_id = :batchId AND id >= :startId AND id < :endId");
    query.setSortKeys(Map.of("id", Order.ASCENDING));

    return new JdbcPagingItemReaderBuilder<OrderRow>()
            .name("ordersReader")
            .dataSource(ordersDataSource)
            .queryProvider(query)
            .parameterValues(Map.of(
                    "batchId", batchId,
                    "startId", startId,
                    "endId", endId))
            .rowMapper((rs, row) -> new OrderRow(
                    rs.getLong("id"), rs.getBigDecimal("amount")))
            .pageSize(200)
            .saveState(true)
            .build();
}
```

`OrderRow` is an application-defined record/class. This snippet assumes `batchId` locks the input snapshot and `id` is a unique sort key within the slice; production must verify source immutability and indexing. **No parameter carries credentials**, yet the reader still connects through the infrastructure-configured `ordersDataSource`.

### Pool Lifecycle Note

When a database password rotates, existing pooled connections may stay alive or new connections may fail depending on the DB and provider. You need a strategy for pool refresh/rebuild, connection validation, bounded retries, and graceful restarts. **`ExecutionContext` must never cache old passwords to keep pools running**; access must be managed in the infrastructure layer.

## 9. Java Example: Fetching API Tokens at Time of Use

A remote worker may need to call a partner API with no JDBC `DataSource` involved. You can define a `TokenProvider` interface to abstract token retrieval inside the worker.

```java
public interface TokenProvider {
    // Retrieve a token for a capability authorized on this worker.
    // The provider must enforce appropriate TTL, rotation, and access control.
    String currentToken(String capability) throws Exception;
}

public interface OrdersGateway {
    // Responsible for HTTPS, auth headers, and log redaction.
    void submit(
            ExportOrder order,
            String bearerToken,
            String idempotencyKey) throws Exception;
}
```

These are illustrative interfaces, **not built-in Spring Batch APIs**. Real credentials come from an implementation backed by an actual secret manager or identity provider.

### Writer That Never Stores Tokens in State

```java
import java.math.BigDecimal;
import java.util.Objects;

import org.springframework.batch.item.Chunk;
import org.springframework.batch.item.ItemWriter;

public record ExportOrder(
        String batchId, long orderId, BigDecimal amount) {}

public final class ExternalOrdersWriter
        implements ItemWriter<ExportOrder> {

    private final TokenProvider tokens;
    private final OrdersGateway gateway;

    public ExternalOrdersWriter(
            TokenProvider tokens, OrdersGateway gateway) {
        this.tokens = Objects.requireNonNull(tokens);
        this.gateway = Objects.requireNonNull(gateway);
    }

    @Override
    public void write(Chunk<? extends ExportOrder> chunk)
            throws Exception {
        // Token is short-lived; keep it strictly as a local variable for this write call.
        // Never place it in bean state, ExecutionContext, or JobParameters.
        String token = tokens.currentToken("orders-export");

        for (ExportOrder order : chunk) {
            String idempotencyKey = order.batchId()
                    + ":" + order.orderId() + ":export-v1";
            gateway.submit(order, token, idempotencyKey);
        }
    }
}
```

In a real Java project, `public record ExportOrder` and `public class ExternalOrdersWriter` belong in their respective source files. When `OrdersGateway.submit` uses HTTP, it must transmit the token via standard Authorization headers over **HTTPS** and **never log token values**.

**Important caveats:**

- Because the token is a `String`, Java does not guarantee immediate erasure from the heap after the callback returns. Minimizing reference lifetimes and avoiding caches/logs still helps, yet **never promise memory “zeroization”** for `String`.
- `TokenProvider` should not hit a remote secret endpoint on every single item if that creates a bottleneck; bounded short-lived caching, rotation, and invalidation per provider policy are appropriate.
- A worker failing mid-chunk during HTTP calls may have produced external side effects that do not roll back with the DB transaction. `idempotencyKey` must follow the API's exact contract; otherwise, consider a transactional outbox or saga.
- A token expiring mid-request needs controlled refresh/retry logic—never stuff old tokens into context to “recover”.
- If the provider is unavailable, fail cleanly with bounded retry/backoff for transient errors; never fall back to a hardcoded token.
- The HTTP client and provider can be shared across worker threads if their implementations are thread-safe; temporary tokens must never be stored in mutable singleton fields.

### Declaring the Writer Bean

```java
import org.springframework.batch.item.ItemWriter;
import org.springframework.context.annotation.Bean;

@Bean
public ItemWriter<ExportOrder> externalOrdersWriter(
        TokenProvider tokenProvider,
        OrdersGateway ordersGateway) {
    return new ExternalOrdersWriter(
            tokenProvider, ordersGateway);
}
```

`@StepScope` is not required just to obtain tokens, because this worker does not read secrets from `StepExecutionContext`. If a bean needs `StepExecution`-scoped business parameters, late-bind only verified `batchId`/range/tenant values; **never late-bind passwords from context**.

## 10. Refreshing Tokens Mid-Job

A job can run longer than an access token's lifetime—for example, a 30-minute token TTL vs. a 4-hour Step. Storing the initial token in `ExecutionContext` both **leaks it** and **fails to prevent expiration**.

```mermaid
sequenceDiagram
    participant W as Worker
    participant SP as TokenProvider
    participant API as External API
    participant JR as JobRepository
    W->>JR: Load checkpoint (no secrets)
    W->>SP: Resolve token for capability
    SP-->>W: Current short-lived token
    W->>API: HTTPS request
    API-->>W: Success
    W->>JR: Persist checkpoint per lifecycle
    Note over W,SP: Token expires or is rotated
    W->>SP: Resolve/refresh valid token
    SP-->>W: New token
    W->>API: Continue same business operation
```

### Handling 401/403 by Category

- `401 Unauthorized` may indicate an expired, revoked, or invalid credential. You can attempt a **bounded** refresh if the provider supports it and the error clearly indicates expiry.
- `403 Forbidden` typically signals missing permissions; never retry indefinitely and never self-escalate privileges. Audit policies, roles, and scopes.
- Provider unreachable: apply transient retries with backoff, jitter, and a strict attempt cap.
- Secret revoked due to a security incident: **never hunt for an old token in context to reuse**; follow revocation/rotation procedures.
- Never log full responses/headers from identity providers when tokens appear in bodies or `Authorization` headers.

If `TokenProvider` caches tokens by TTL, that cache belongs in the security/runtime layer with strict bounds and refresh hooks; never use `ExecutionContext` as a token cache.

## 11. Credential Rotation and Restartability

Required invariant: **restarting the same `JobInstance` still processes the exact same business snapshot, while freely using newly issued valid credentials**.

| Value | Across JobExecutions Before and After Restart | Why |
| --- | --- | --- |
| `batchId` / identifying business params | Typically unchanged | Same `JobInstance` |
| `snapshotId`, partition range | Kept immutable per contract | Reads exact input set |
| Reader checkpoint | Restored from persisted context | Resumes at exact commit point |
| `JobExecutionId`, `StepExecutionId` | May change | New execution attempt |
| **DB password / OAuth token** | **Can and often must change** | Rotation, expiry, revocation |
| Worker host/thread | May change | Partition/remote scheduling |
| Secret provider identity policy | Must authorize the new worker | Never bind permissions to old checkpoints |

If a restart fails because the previous run's token expired, **never put a token into `JobParameters` to reuse it**. Fix the worker's credential resolution and permissions, inspect committed outputs, and restart via Spring Batch.

### Credential Lifetimes Are Not Data Snapshots

`snapshotId` might identify a locked November order batch—it is **immutable for the job**. An access token merely authorizes execution—it is **rotatable and expiring**. Putting both into `ExecutionContext` as if “restarts must reuse identical bytes” confuses two orthogonal concerns.

## 12. Local Partitioning: Workers Need No Passwords in Context

Local partitioning uses `Partitioner` to produce a `Map<String, ExecutionContext>` for worker `StepExecution`s. Contexts should hold **input slices**, never credentials to access sources for those workers.

Partitioner example:

```java
import java.util.LinkedHashMap;
import java.util.Map;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

public final class SimpleRangePartitioner implements Partitioner {
    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        Map<String, ExecutionContext> result = new LinkedHashMap<>();
        int count = Math.max(1, gridSize);

        for (int i = 0; i < count; i++) {
            var context = new ExecutionContext();
            context.putInt("partition.bucketId", i);
            context.putInt("partition.bucketCount", count);
            context.putString("input.snapshotId", "B2026-11");
            result.put("bucket-" + i, context);
        }
        return result;
    }
}
```

This snippet demonstrates **compact metadata** only; production must lock `bucketCount` and the hash algorithm per `JobInstance` rather than varying mappings with thread counts on restart. Worker readers rely on `bucketId/bucketCount` and snapshot; credentials come from `DataSource`/providers in the worker environment.

**Security risk when sharing beans:** a `DataSource` or `TokenProvider` may be a singleton shared across worker threads. Audit thread safety and permission scoping. Never write `currentPassword` or `currentTenantToken` into a mutable singleton field to switch between partitions—that can leak one tenant's/worker's credentials to another worker.

## 13. Remote Partitioning: Permissions Are Granted at the Worker

In remote partitioning, the manager creates worker `StepExecution`s and `ExecutionContext`s, then sends requests to workers in remote JVMs. Workers may read their contexts from `JobRepository` per architecture.

```mermaid
flowchart TB
    M["Manager PartitionStep"] --> P["Partitioner\nbucket/range/snapshot"]
    P --> JR[("JobRepository\nworker ExecutionContext")]
    P --> Q[("Request broker")]
    Q --> W["Worker JVM"]
    W --> JR
    W --> SI["Worker service identity"]
    SI --> SP[("Secret manager / IAM")]
    SP --> DS["Worker DataSource / API client"]
    DS --> INPUT["Input/Output"]
```

### Why Putting Tokens in Worker ExecutionContext Is Especially Dangerous

1. The manager serializes credentials for multiple workers to fetch, creating **multiple copies**.
2. Workers may run on separate hosts/namespaces; anyone able to read metadata sees the credentials.
3. On restart, old credentials may be expired or revoked.
4. The manager needs permission to mint/handle secrets even when only workers need them.
5. Cross-tenant exposure occurs if a partition/context is misrouted.

**Proper design:** the manager sends only the work descriptor. Each worker uses its own workload identity to obtain **least-privilege** credentials. If tenant-specific, the worker validates the tenant/batch context against policy before selecting a secret profile—never trusting a self-declared alias as authorization.

### Classpath/Schema Risk Too

A context containing a custom `SecretBundle` Java object can break deserialization on workers running a different version. Simple `String/Long/Integer` metadata lowers serialization risk, yet **never repurpose Strings to carry passwords**. “Serializable” and “non-sensitive” are two separate checks.

## 14. Remote Chunking: Never Put Tokens in Message Headers

In typical remote chunking, **the manager reads items and dispatches `ChunkRequest`s**, while workers process/write them and return `ChunkResponse`s. Chunk handlers usually do not own a reader `StepExecution` context like remote partitioning.

An anti-pattern:

```java
// Illustration of what NOT to do:
Message<?> requestWithSecret = MessageBuilder.fromMessage(request)
        .setHeader("x-api-key", apiKey)
        .build();
```

Placing credentials into broker headers or payloads exposes them in queues, dead-letter queues, replay logs, traces, dashboards, and message replicas. Brokers also have different retention lifecycles and ACLs from `JobRepository`.

**Better design:**

- Messages carry items or business operation IDs plus correlation/Job/Step identities per protocol.
- Workers authenticate themselves with the secret provider or target API using runtime-issued permissions.
- Brokers enforce TLS, authentication/authorization, and strict producer/consumer ACLs.
- Never copy raw API `Authorization` headers into broker metadata.
- Workers maintain independent transactions/idempotency since broker redeliveries can reprocess messages.
- Message retries/replays never require old tokens, keeping rotation non-disruptive.

**Do not confuse execution identity with credentials.** `JobExecutionId`, `StepExecutionId`, and correlation IDs aid tracing; they are neither proof of authorization nor bearer tokens.

## 15. Least Privilege for Batch Workers

Keeping secrets out of context is only **one defense layer**. Once workers can fetch secrets at runtime, restrict what those secrets grant.

| Resource | Permissions to Grant | Avoid |
| --- | --- | --- |
| Source database | Read-only on required schemas/tables | Superuser or full-DB access |
| Target database | Insert/update on specific business tables | `DROP`/DDL or reading secret tables |
| Secret provider | Fetch only this service's specific secrets/capabilities | Reading/listing all secrets |
| `JobRepository` | Only framework-required operations | Exposing metadata globally to every worker/job |
| Broker | Publish/consume only designated destinations | Admin rights or wildcard queue access |
| Object storage | Read only specific buckets/prefixes/snapshots | Whole-bucket permissions when unnecessary |
| Monitoring | Redacted logs/traces | Dashboards displaying raw headers/credentials |

In multi-tenant jobs, service identities and access permissions must align with the tenant/workload. Never rely on a mutable `x-tenant-id` header to authorize database access if callers can spoof that header at the boundary.

When suspecting overly broad access, the solution is **tightening IAM/DB grants**, isolating identities, and auditing access—never hiding tokens inside `ExecutionContext`.

## 16. Transactions, Rollbacks, and Side Effects with Runtime Credentials

Credentials **authorize** a worker to act, yet have nothing to do with **atomicity of actions**.

- A JDBC writer using an authenticated `DataSource` can participate in chunk transactions when configured with the right transaction manager/resource.
- An HTTP API call made with a valid token still **does not roll back** when the worker's JDBC transaction rolls back.
- Message broker acknowledgements do not automatically commit atomically with databases.
- Checkpoints in `ExecutionContext` do not protect out-of-transaction side effects.

For example, a writer calls an API for 100 items and fails on the last one: retry may resend the 99 already-succeeded requests. Tokens never need persistence, yet **idempotency keys** for each business operation must remain stable across restarts.

### Use an Outbox When Publishing Events After DB Commit

```mermaid
flowchart LR
    C["Chunk transaction"] --> O["Write DB output"]
    C --> E["Write outbox event ID"]
    O --> COM["COMMIT same DB"]
    E --> COM
    COM --> PUB["Publisher"]
    PUB --> SP["Runtime secret / identity"]
    SP --> BROKER["Broker/API"]
    BROKER --> CON["Idempotent consumer"]
```

The publisher obtains runtime credentials for the broker/API; the outbox stores **business event payloads and IDs**, never access tokens. If the publisher crashes after sending yet before marking published, events can replay; consumers must enforce idempotency.

**Never use `ExecutionContext` as an outbox holding request lists alongside tokens.** A transaction-aware outbox or durable work table manages event lifecycles; context holds only batch metadata.

## 17. Is Storing a Secret Alias Truly Safe?

Jobs handling multiple partners sometimes need to pick connection accounts. A non-secret `credentialProfileId` may appear in metadata, provided it is treated strictly as a **reference**, never as authorization.

```text
JobParameters:
  batchId=B2026-11
  partnerId=partner-A

Job/Step metadata:
  sourceSnapshot=partner-A-orders-v3
  credentialProfileId=orders-import-readonly

Worker:
  service identity authenticates with provider
  policy verifies partner-A may use orders-import-readonly
  provider issues short-lived secret
```

**Risks to address:**

1. Aliases may reveal customer names or infrastructure endpoints; avoid storing sensitive identifiers unnecessarily.
2. If callers supply the alias, verify the caller is authorized to request that profile.
3. Workers must never fetch arbitrary secrets merely because an alias is syntactically valid.
4. When a secret rotates, the alias still points to the newest version—**never pin secret values** into `JobInstance`.
5. To reproduce business outputs, pin **processing rules and snapshots**, not old credentials.
6. If provider policies change, workers must fail safely and raise operational alerts rather than weakening authentication.

Often, you don't need any alias in context at all; it can come from **the service identity's config** or a protected tenant mapping on the worker.

## 18. Secret Manager Unavailable: What About Restarts?

Keeping secrets outside context creates a runtime dependency on credential infrastructure. That dependency must be operated reliably—not bypassed by persisting tokens.

| Scenario | Desired Behavior | What to Avoid |
| --- | --- | --- |
| Temporary secret provider timeout | Bounded retries with backoff/jitter; circuit breaker if apt | Unbounded retries saturating the provider |
| Token expired | Refresh/re-resolve per policy | Pulling an old token from checkpoints |
| Secret revoked | Fail/wait for re-issuance per runbook | Reusing revoked credentials |
| Worker moves host/JVM | Use new host's workload identity | Copying passwords across requests |
| Invalid tenant permission | Reject cleanly and audit | Falling back to a default tenant's secret |
| Database password rotation | Refresh pools/connections per supported mechanism | Pushing new passwords into `JobRepository` |
| Provider error contains sensitive text | Redact/sanitize logs; classify error | Logging raw response bodies/headers |
| Job restarts days later | Fetch fresh valid credentials | Pinning tokens from the original launch day |

**Restartability does not require identical credentials to the prior run.** It requires valid access to **the same business data source** using accurate checkpoints and `JobParameters`.

## 19. Logs, Exceptions, and Tracing Are Secondary Leak Paths

Even when contexts contain zero secrets, code can leak them via `logger.info("params={}", jobParameters)` or logging HTTP requests with `Authorization` headers.

### Anti-Pattern

```java
// Wrong: objects may contain secrets or sensitive metadata.
log.info("Step context: {}", stepExecution.getExecutionContext());
log.info("Job params: {}", jobExecution.getJobParameters());
log.debug("HTTP headers: {}", httpHeaders);
```

### Log Only Allowlisted Fields

```java
import org.springframework.batch.core.StepExecution;

public void logStepProgress(StepExecution step) {
    // Log only reviewed operational fields.
    log.info(
        "stepName={} stepExecutionId={} read={} write={} commit={}",
        step.getStepName(),
        step.getId(),
        step.getReadCount(),
        step.getWriteCount(),
        step.getCommitCount());
}
```

`log` is the application-supplied logger. Never log raw `ExecutionContext`, tokens, connection URLs with passwords, or identity provider response bodies.

### When Exceptions Contain Secrets

Some HTTP clients embed query strings, headers, or bodies inside exception messages. When Spring Batch writes an exception into `ExitStatus.exitDescription`, metadata can leak secrets **even if the context itself is clean**. Therefore:

- Avoid credentials in query strings/URLs.
- Log only redacted exceptions; never echo full request headers or bodies.
- Never call `exception.toString()` unchecked if libraries embed sensitive data in messages.
- When wrapping exceptions, retain only **error code, logical endpoint name, HTTP status, and retryable flag**.
- Test actual logs and `ExitStatus` using canary tokens in test environments.
- Never attach raw secrets to tracing span attributes or metric labels.

## 20. Standardizing Context Schemas via Allowlists

Regex scans for keys like `password`, `token`, or `secret` help as a sanity check yet **are insufficient**: a key named `configuration` can still hold a JWT or signed URL. A stronger design is an **explicit allowlist of permitted keys and data types**.

Helper example:

```java
import java.util.Map;
import java.util.Set;

import org.springframework.batch.item.ExecutionContext;

public final class SafeContextContract {
    private static final Set<String> KEYS = Set.of(
            "orders.checkpoint.schemaVersion",
            "orders.reader.resumeAfterId",
            "orders.reader.snapshotId",
            "partition.startId",
            "partition.endId");

    public void validate(ExecutionContext ctx) {
        for (Map.Entry<String, Object> entry : ctx.entrySet()) {
            String key = entry.getKey();
            Object value = entry.getValue();

            if (!KEYS.contains(key)) {
                // Do not print key/value without a safe logging policy.
                throw new IllegalStateException(
                        "Unexpected ExecutionContext field");
            }
            if (!(value instanceof Integer)
                    && !(value instanceof Long)
                    && !(value instanceof String)) {
                throw new IllegalStateException(
                        "Unexpected ExecutionContext value type");
            }
            if (value instanceof String s && s.length() > 128) {
                throw new IllegalStateException(
                        "ExecutionContext string exceeds policy");
            }
        }
    }
}
```

**Scope of application:** this helper applies only to **contexts following the application schema above**—do not apply it blindly to a full `StepExecutionContext` containing keys created by **Spring Batch's built-in readers/writers**. In production, allowlist actual namespaces/versions or validate **the application-owned slice** without stripping or blocking valid framework state.

Furthermore, a short 64-character string can still be an API key. Key + semantics allowlists, data classification, and testing matter; length caps merely prevent oversized payloads and **do not prove absence of secrets**.

### Never Dump Entire Config Objects via Convenience Codecs

```java
// Wrong if the object contains secrets:
context.put("config", entireApplicationConfiguration);

// Better: record only checkpoint state with an explicit contract:
context.putInt("orders.checkpoint.schemaVersion", 1);
context.putLong("orders.reader.resumeAfterId", nextSafeId);
context.putString("orders.reader.snapshotId", snapshotId);
```

Never store Spring `Environment`, `DataSourceProperties`, `OAuth2AuthorizedClient`, token caches, password-bearing config DTOs, or `SecurityContext` in `ExecutionContext`.

## 21. Unit Testing: Blocking Credentials from State

JUnit example using a canary value *that is not a real secret*. The test explicitly enforces permitted application keys rather than checking whether Base64 disguised a string.

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.batch.item.ExecutionContext;

class SafeContextContractTest {
    private final SafeContextContract contract =
            new SafeContextContract();

    @Test
    void acceptsCheckpointMetadata() {
        var ctx = new ExecutionContext();
        ctx.putInt("orders.checkpoint.schemaVersion", 1);
        ctx.putLong("orders.reader.resumeAfterId", 1200L);
        ctx.putString("orders.reader.snapshotId", "B2026-11");

        assertDoesNotThrow(() -> contract.validate(ctx));
    }

    @Test
    void rejectsTokenInContext() {
        var ctx = new ExecutionContext();
        ctx.putLong("orders.reader.resumeAfterId", 1200L);
        ctx.putString("apiToken", "TEST_CANARY_NOT_A_REAL_TOKEN");

        assertThrows(IllegalStateException.class,
                () -> contract.validate(ctx));
    }

    @Test
    void rejectsCredentialsHiddenUnderGenericKey() {
        var ctx = new ExecutionContext();
        ctx.putString(
                "options", "TEST_CANARY_NOT_A_REAL_TOKEN");

        assertThrows(IllegalStateException.class,
                () -> contract.validate(ctx));
    }
}
```

**This is a structural unit test**; it does not prove no library in the system logs credentials, nor that `ExitStatus` stays free of secrets. You must also test `JobRepository`, remote message adapters, and logging pipelines.

### Serializer Round-Trip with Safe State

```java
import static org.junit.jupiter.api.Assertions.*;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.util.LinkedHashMap;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.batch.core.repository.dao.DefaultExecutionContextSerializer;

class SafeStateSerializationTest {

    @Test
    void persistsOnlyExpectedBusinessState() throws Exception {
        var serializer = new DefaultExecutionContextSerializer();

        Map<String, Object> state = new LinkedHashMap<>();
        state.put("orders.checkpoint.schemaVersion", 1);
        state.put("orders.reader.resumeAfterId", 1200L);
        state.put("orders.reader.snapshotId", "B2026-11");

        var buffer = new ByteArrayOutputStream();
        serializer.serialize(state, buffer);

        var restored = serializer.deserialize(
                new ByteArrayInputStream(buffer.toByteArray()));

        assertEquals(state, restored);
        assertFalse(restored.containsKey("apiToken"));
        assertFalse(restored.containsKey("password"));
    }
}
```

Serializer unit tests **do not replace integration tests** writing/reading a real `JobRepository`. In production, avoid dumping entire contexts just to search for secrets if those dumps create yet another leak path; use authorized copies, redaction tools, and minimal evidence.

## 22. Integration Test: JobRepository Contains Zero Credentials

An end-to-end test should use a representative JDBC `JobRepository` and a mock secret provider returning only a canary value, running the job across multiple chunks.

### Test Design

1. Prepare a `JobInstance` with non-secret `batchId`/snapshot; never pass passwords in `JobParameters`.
2. Have the mock `TokenProvider` return a test-only canary string.
3. Run a Step with reader, processor, writer, and small checkpoint state.
4. Inject a failure in the third chunk so Spring Batch persists metadata for committed chunks and transitions to `FAILED`.
5. Inspect `StepExecutionContext`/`JobExecutionContext` **via APIs or controlled queries**, confirming only allowed keys/values exist.
6. Verify `BATCH_JOB_EXECUTION_PARAMS`, exit descriptions, and test logs/traces contain zero occurrences of the canary.
7. Restart the same `JobInstance` while the `TokenProvider` returns a different canary, verifying the pipeline resumes from the right checkpoint.
8. If running remotely, verify message headers/payloads on the test broker contain zero occurrences of the canary.
9. Reconcile outputs for zero missing/duplicate items and zero duplicated out-of-transaction side effects.

### Controlled Read-Only Investigation Query

```sql
-- Do not SELECT raw serialized contexts into general logs/consoles.
-- Exact tables/columns/prefixes depend on the actual JDBC JobRepository schema.
SELECT se.STEP_EXECUTION_ID,
       se.STEP_NAME,
       se.STATUS,
       se.READ_COUNT,
       se.WRITE_COUNT,
       se.COMMIT_COUNT,
       se.ROLLBACK_COUNT
FROM BATCH_STEP_EXECUTION se
WHERE se.JOB_EXECUTION_ID = :jobExecutionId
ORDER BY se.STEP_EXECUTION_ID;
```

To inspect context contents, prefer metadata-reading APIs in a controlled test environment with **in-process assertions** rather than printing raw `SHORT_CONTEXT` or `SERIALIZED_CONTEXT` to public logs. When forensic inspection is required, restrict it to authorized responders under retention and evidence-handling rules.

## 23. Combined Testing: Transactions, Rotation, and Restarts

| Scenario | Test Setup | What to Prove |
| --- | --- | --- |
| Worker first run | Resolve token when writer starts | Zero secrets in context/params |
| Token expires mid-job | Provider issues fresh token | Worker recovers cleanly without reading old tokens from metadata |
| Provider timeout | Inject transient errors | Bounded retries with backoff; no hardcoded fallback |
| Token revoked | Provider/API rejects requests | Fails safely without reusing old secrets |
| Worker restarts on another JVM | Kill worker and start on new host | Context holds state only; new identity obtains valid permissions |
| DB password rotation | Rotate credentials in provider | New pools/connections work per policy |
| Tampered credential alias | Swap partner/profile illicitly | Authorization blocks access to another secret |
| Batch Step using `@StepScope` | Pass canary token in `JobParameters` (negative test) | Contract/policy catches disallowed values |
| HTTP exception contains header | Mock client throws sensitive message | Logs/`ExitStatus` are redacted |
| Broker redelivers request | Deliver same item twice | No credentials in broker; business idempotency holds |
| Output DB and `JobRepository` on separate resources | Crash right after output commit | Checkpoint may lag; replay creates no duplicates |
| Multiple concurrent partitions | Scale up worker threads/processes | No tenant token cross-talk; zero token logging |
| Deployment rollback | Revert to prior binary version | Prior version needs no credentials from context |
| Metadata backups/replicas | Audit policies and permissions | Zero application secrets persisted |

A security checklist that only checks “did we log the token?” while ignoring **metadata, brokers, and exception descriptions** is incomplete.

## 24. When Credentials Are Found in Context: How to Respond

If a secret was ever persisted in `ExecutionContext`, do not simply delete the line writing the secret and consider the incident closed. The secret may already reside in databases, replicas, backups, logs, and older deployments.

### Controlled Remediation Process

1. **Stop further writes:** block the code path pushing secrets into context/`JobParameters`/logs/messages; pause the job if needed to reduce exposure.
2. **Assess blast radius:** credential type, granted permissions, exposure window, `JobExecution`/`StepExecution` IDs, and affected environments/replicas/backups.
3. **Rotate/revoke** affected credentials immediately per security incident procedures—never wait for metadata cleanup before revoking access.
4. **Tighten access** to `JobRepository` and backups; audit operator, worker, and CI/CD permissions.
5. **Fix the design** so workers use runtime providers/identities and contexts store only checkpoints.
6. **Plan legacy metadata handling**: account for `FAILED`/`STOPPED` jobs awaiting restart; apply a tested migration on a copy rather than blindly wiping keys.
7. **Review logs, DLQs, traces, and backups** under retention and incident policies; avoid copying secrets further while investigating.
8. **Verify data correctness** before and after migrating state; never reset checkpoints in ways that drop or duplicate outputs.
9. **Re-test restarts/rotation** post-migration using fresh credentials.
10. **Prevent recurrence** through policy tests, code reviews, controlled secret scanning, and audits.

**Never edit `BATCH_STEP_EXECUTION_CONTEXT` or `BATCH_JOB_EXECUTION_CONTEXT` directly via ad-hoc SQL to scrub strings.** Serialized state may be a binary/encoded blob; partial edits can make `JobRepository` unable to deserialize it. Any migration must understand the format, preserve valid state, and include a rollback plan.

### Why Must Rotation Precede Backup Cleanup?

You can never guarantee every backup, replica, or log holding the secret can be purged instantaneously. Revoking and rotating cuts off abuse of the exposed credential immediately. Long-term stored copies still require retention/compliance cleanup, yet **never rely solely on deleting copies** to prevent misuse.

## 25. Observability: Monitor Without Monitoring the Secrets

Useful metrics for credential operations:

| Metric / Signal | Meaning | How to Keep It Safe |
| --- | --- | --- |
| Secret resolve latency | Slow secret provider | Tag only capability/service class; never log tokens |
| Secret resolve errors | Provider unavailable, permission denied | Classify errors; omit sensitive response bodies |
| Token refresh count | Rotation/expiry frequency | Never tag unique token IDs onto every metric |
| API 401/403 rate | AuthN/AuthZ failures | Distinguish causes; never emit secrets to logs |
| Worker Step restart count | Restarts triggered by auth failures | Correlate by `JobExecutionId` in logs |
| `JobRepository` update latency | Metadata bottlenecks | Never dump serialized state |
| Broker redelivery count | Re-dispatched requests | Enforce business idempotency; never log auth headers |
| Failed output reconciliation | Missing/duplicate business work | Check business keys; exclude secrets |

**Avoid high-cardinality metric tags** such as raw `accessToken`, full JWT claims, `JobExecutionId`, or per-operation IDs on every time series. Use structured logs with allowlisted fields and access control.

### Useful Log Without Credentials

```text
event=batch_worker_api_failure
jobExecutionId=1501
stepName=exportOrdersWorker
partition=range-003
capability=orders-export
httpStatus=401
retryable=true
tokenValue=<NOT_LOGGED>
```

If capability, partition, or tenant metadata is also sensitive under your threat model, omit or pseudonymize it per policy.

## 26. Code Review: Mandatory Questions to Ask

When reviewing changes touching `ExecutionContext`, `@StepScope`, launchers, or worker messaging:

1. Does `context.put(...)` ever receive an object that might hold credentials?
2. Is `@Value("#{jobParameters['password']}")`, `apiKey`, or `refreshToken` used anywhere?
3. Does any logger print raw `JobParameters`, `ExecutionContext`, HTTP requests, or exception messages?
4. Does any step listener promote secrets from Step context to Job context?
5. Does any remote chunking writer consume credentials from message headers/payloads?
6. Do workers run under least-privilege service identities?
7. Are passwords/tokens cached longer than needed in singletons or `ThreadLocal`s?
8. Does secret rotation require worker/pool restarts, and is there a runbook?
9. Could retries or auth failures replay non-idempotent side effects?
10. Do tests inject canary tokens into contexts/params and verify guards block them?
11. Are `JobRepository` ACLs, backups, retention, and redaction policies defined?
12. Is there a safe migration path if an earlier version persisted secrets?

**Do not judge by variable names alone:** a key named `options` or `connectionInfo` can hide secrets. Inspect actual data sources and runtime value types, especially for large config objects.

## 27. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| “Context is in RAM only, so no storage risk” | `JobRepository` persists and backs it up |
| “Tokens in Step context are safer than Job context” | Both can be persisted in the repository |
| “`@StepScope` keeps passwords secret” | Scope never erases values saved in `JobParameters`/context |
| “`JobParameters` is a proper way to pass secrets” | Job parameters are often persisted and shown in dashboards |
| “Base64 encrypts secrets” | Base64 is strictly an encoding |
| “DB has encryption at rest, so storing tokens is fine” | Authorized DB/app readers still see plaintext values |
| “A signed URL is just a file path” | Many signed URLs act as bearer credentials |
| “Restarts must keep the exact previous token” | Fresh credentials should come from identity/rotation |
| “Just delete the secret key from context after use” | Earlier checkpoints and backups may already hold it |
| “No secrets in context means zero leaks” | Params, logs, exceptions, brokers, and heap dumps remain leak paths |
| “`TokenProvider` makes API calls transactional” | Auth is separate from atomicity; HTTP side effects survive rollbacks |
| “A secret alias equals permission to access that secret” | Workers must still authenticate/authorize against policy |
| “Just wipe the SQL blob” | Breaks deserialization/restarts and leaves backups untouched |
| “Anyone with `JobRepository` access should know every secret” | Violates least privilege; keep secrets out of repository |
| “Short-lived tokens don't need protection” | Live tokens grant active access and can be abused |

## 28. Production Checklist: Never Store Credentials in Context

- [ ] `StepExecutionContext` stores only work checkpoints/metadata—never passwords, tokens, API keys, or private keys.
- [ ] `JobExecutionContext` contains zero credentials, including via promotion from Step contexts.
- [ ] `JobParameters` hold only non-secret business inputs; launchers never accept passwords/tokens.
- [ ] Zero connection URLs with embedded passwords or capability-bearing signed URLs stored.
- [ ] Custom context values enforce an allowlist of keys/types/semantics; never serialize `SecurityContext` or huge config beans.
- [ ] `ItemStream.open/update/close` handles only restart state, never token caches.
- [ ] `JobRepository` enforces strict ACLs, encryption at rest, and compliant backup/retention policies.
- [ ] Never log full `ExecutionContext`, `JobParameters`, request headers, or secret-bearing client exceptions.
- [ ] `ExitStatus`/failure descriptions audited for redaction on client/API failures.
- [ ] Workers fetch credentials from secret providers, workload identities, or protected runtime config.
- [ ] Workers receive least-privilege access to only required secrets and data.
- [ ] Tenant/credential aliases are authorized before resolving secrets.
- [ ] Token refresh/expiry/revocation handled with bounded retries and backoff.
- [ ] Restarting the same `JobInstance` preserves snapshot/partition mappings while using fresh credentials.
- [ ] `DataSource`/connection pools define a refresh strategy for database secret rotation.
- [ ] Local partitioning never shares mutable token/tenant state across worker threads.
- [ ] Remote partitioning never embeds secrets into worker `ExecutionContext`.
- [ ] Remote chunking never sends tokens inside `ChunkRequest` headers or payloads.
- [ ] Brokers/queues/DLQs enforce ACLs, TLS, and retention/redaction policies.
- [ ] Side effects outside JDBC transactions enforce idempotency keys, outboxes, or compensation.
- [ ] Tested canary secrets cannot enter contexts, params, metadata, logs, or messages.
- [ ] Tested worker restarts on different JVMs, token rotation/expiry, and provider unavailability.
- [ ] Prepared rotation/revocation and migration playbooks in case secrets were ever persisted.
- [ ] After retries/restarts, outputs are reconciled by business keys and values—not just `COMPLETED`.
- [ ] Secrets/metadata policies are reviewed periodically alongside batch infrastructure changes.

## 29. Applied Questions and Self-Assessment

1. Why are both `StepExecutionContext` and `JobExecutionContext` inappropriate places to store API keys?
2. If an application uses `DefaultExecutionContextSerializer` and DB values look like Base64, is the token kept secret?
3. A Job is launched with `JobParameters.password`. Even if the writer never puts the password into context, where does metadata risk remain?
4. Contrast an immutable `snapshotId` with a TTL-bound OAuth access token. Which must stay unchanged across restarts?
5. When is storing a `credentialProfileId` in context acceptable? Which authorization checks remain mandatory?
6. A remote partitioning worker must process tenant A's data in a fresh JVM. Should it receive the secret from the manager message or fetch it via its own service identity?
7. When an API returns `401` halfway through a job, should you read the old token from `ExecutionContext`? Describe the refresh/retry strategy.
8. If `ExitStatus.exitDescription` captures a raw HTTP exception containing an `Authorization` header, why do secrets still leak despite a clean context?
9. A signed URL is stored as `fileUri`. When is a URI effectively a credential requiring protection?
10. Why does setting `token = null` after an API call not guarantee erasing the `String` from the heap?
11. When a broker redelivers a remote chunk worker request, how should you distinguish secret rotation from business idempotency?
12. Design an integration test using a non-real canary token to verify zero secrets enter `JobRepository`, logs, message headers, or exception descriptions.
13. If a credential was previously persisted in metadata and backups, what remediation steps take top priority?
14. Why can directly deleting `SERIALIZED_CONTEXT` break restarts?
15. When running multiple worker threads, why is a singleton `currentTenantToken` field dangerous?
16. Is encrypting tokens before putting them in context a better default than a runtime secret provider? List the trade-offs.

## Conclusion

**Never storing credentials in `ExecutionContext`** is a foundational rule for operating Spring Batch safely and restartably. `ExecutionContext`, `JobParameters`, and `JobRepository` exist for identifying work, tracking progress, and checkpointing—they are not secrets vaults. Base64/JSON/Java serialization, `@StepScope`, and encryption at rest do not turn persisting tokens into an acceptable default.

With large workloads and many workers, **persist compact business state with a stable schema**, let workers **fetch live credentials at time of use via least-privilege service identities**, and never transmit secrets through contexts or broker messages. Pair secret rotation, log redaction, idempotency, retry/restart, and fault injection to protect both **security and data correctness**.
