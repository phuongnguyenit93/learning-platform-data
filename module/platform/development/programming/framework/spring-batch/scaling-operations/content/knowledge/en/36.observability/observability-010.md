# Masking Sensitive Business Data

## 1. Why Can Observability Become a Data Leak?

A Spring Batch pipeline processes millions of payment transactions. Each item carries customer IDs, email addresses, account numbers, transaction identifiers, and provider tokens. When a remote partitioning worker fails, a developer adds a log line to make debugging easier:

```java
// UNSAFE: anti-pattern example; never use with real data.
log.error("Cannot import payment record: {}", paymentRecord, exception);
```

If `paymentRecord.toString()` prints every field, business data flows into log agents, collectors, log storage, dashboards, alerts, and support tickets—potentially outliving the source database itself. Moreover, `exception.getMessage()` or stack traces can contain **SQL bind values, URL query parameters, HTTP bodies, or CSV file excerpts**. Enabling `DEBUG` once during an outage can replicate sensitive data across multiple systems.

In Spring Batch setups running **multi-threaded steps, parallel steps, partitioning, remote chunking, or distributed workers**, the leak surface grows even larger:

- Manager and workers have distinct logging/tracing pipelines, configurations, and access controls.
- `JobParameters` and `ExecutionContext` are persisted to `JobRepository` for restarts.
- `Partitioner` may embed emails, customer IDs, or tenant names inside `StepExecution.stepName`.
- Remote chunk requests/replies, message headers, dead-letter queues, and retry logs may hold payloads.
- Micrometer metrics or OpenTelemetry span attributes may attach business IDs as tags.
- Operational tools export logs, heap dumps, SQL queries, and snapshots to external destinations.

The topic **“Masking Sensitive Business Data”** belongs to the **Observability** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module targets scaling large-data workloads while still measuring bottlenecks, thread safety, retry/restart behavior, and operational quality. **Protecting data directly inside telemetry** is part of architectural correctness, not a last-minute log cleanup step.

> **Core principle:** collect only the **signals required for diagnosis and operations**, never business payloads by default. Prefer **allowlisting safe fields at the telemetry source**; collector-level redaction is an extra defense layer, not your sole guarantee.

### Learning Objectives

After this lesson, you will be able to:

1. Classify sensitive data and trace its paths through logs, metrics, traces, metadata, brokers, and support tools.
2. Design observability event schemas **free of business payloads** while still supporting `JobExecution`/`StepExecution` and bottleneck investigation.
3. Understand why regex masking, `***` replacement, or plain SHA-256 hashing **are insufficient** across all scenarios.
4. Write `StepExecutionListener`s and logging helpers that emit only approved statuses and counters.
5. Use random reference IDs or keyed HMACs to support authorized lookups without turning sensitive identifiers into metric labels.
6. Keep `JobParameters`, `ExecutionContext`, and partition names safe without breaking checkpoints or restarts.
7. Control data exposure across remote chunking, SQL logs, traces, Actuator, dumps, dashboards, and incident response.
8. Test for leaks across normal paths, error paths, crashes, retries/restarts, multi-worker runs, and export pipelines.

## 2. “Sensitive” Means More Than Passwords

**Sensitive data** here covers any value whose exposure, cross-linking, or unauthorized modification creates risk for individuals, customers, the organization, or trade secrets. It extends beyond PII (*personally identifiable information*).

| Category | Examples | Risk in telemetry |
| --- | --- | --- |
| **Direct personal data** | Full name, email, phone, address, government IDs | Identity exposure, unauthorized contact |
| **Financial data** | Account numbers, card numbers, transactions, balances, salaries | Financial and behavioral exposure |
| **Proprietary business data** | Contract pricing, customer strategy, orders, risk scores | Trade secret leaks |
| **Medical/special records** | Lab results, treatment records | Severe privacy exposure |
| **Secrets/credentials** | Passwords, API tokens, broker credentials, JDBC URLs with passwords, private keys | Privilege escalation and lateral spread |
| **Indirect identifiers** | Customer ID, tenant ID, object keys, file paths containing names | Reverse lookup or joining against external datasets |
| **Sensitive metadata** | Interaction timestamps, IP, device, location, data source | Behavioral inference or re-identification |
| **Error payloads** | Validation errors carrying JSON/CSV rows, SQL bind params, HTTP bodies | Leaks during retries/failures |
| **Inferred attributes** | Risk tier, fraud flags, segmentation, expected revenue | Exposes internal decision logic |

A value like `customer-000123` may not identify someone to an outsider on its own, yet anyone with lookup access in another system can **link it back**. Never assume an “internal-looking” identifier is safe to emit into every observability backend.

### 2.1. Four Pragmatic Classification Levels

| Suggested level | Data types | Default handling |
| --- | --- | --- |
| **PUBLIC** | Public feature names, standard status labels | Safe to include in appropriate telemetry |
| **INTERNAL** | Component codes, environments, job types, non-identifying internal system IDs | Use within bounds and access controls |
| **CONFIDENTIAL** | Customer IDs, business amounts, order paths, sensitive ops docs | Exclude from general telemetry; store in protected audits if needed |
| **SECRET/RESTRICTED** | Access tokens, passwords, keys, special personal/regulated data | Never log; manage via secret stores / strictly controlled repositories |

These four tiers are an **internal implementation model**, not a universal legal classification. Organizations must apply active security policies and privacy regulations suited to context, data class, storage location, and retention.

## 3. Map of Data Leaks in Spring Batch

An item can get logged in many places even if your `ItemWriter` never calls a logger.

```mermaid
flowchart TB
    SRC["Source: DB / file / object"] --> READER["ItemReader"]
    READER --> PROC["ItemProcessor"]
    PROC --> WRITER["ItemWriter"]
    WRITER --> SINK[("Business sink")]
    READER -.->|"toString, validation"| LOG["Application logs"]
    PROC -.->|"exception, retry"| LOG
    WRITER -.->|"SQL params, HTTP body"| LOG
    READER -.->|"Step state"| REPO[("JobRepository")]
    PROC -.->|"attributes"| TRACE["Traces / APM"]
    WRITER -.->|"tags"| METRIC["Metrics / dashboards"]
    PROC --> BROKER[("Chunk / partition broker")]
    BROKER --> DLQ[("Retry / DLQ / DLT")]
    LOG --> COLL["Collector / SIEM / storage"]
    TRACE --> COLL
    METRIC --> COLL
    COLL --> ALERT["Alerts / tickets / exports"]
```

### 3.1. Layer-by-Layer Checklist

| Layer | High-risk data | Primary control |
| --- | --- | --- |
| Reader/processor/writer | Item `toString()`, full JSON/CSV, raw exceptions | Safe events; never log payloads |
| `JobRepository` | `JobParameters`, `ExecutionContext`, step names, exit descriptions | Reference IDs/allowlists, DB permissions, retention |
| JVM logging | MDC, stack traces, log patterns, thread dumps | Safe schema, sanitization, zero secrets |
| JDBC/APM | SQL literals, bind variables, connection URLs | Disable sensitive param logging; control instrumentation |
| HTTP client/server | `Authorization` headers, URL queries, request/response bodies | Header allowlists, no body capture, generic errors |
| Broker | Headers, chunk payloads, DLQs, retry transports | ACL/TLS/encryption/retention; never dump payloads |
| Metrics | Input-derived tags/labels | Low-cardinality allowlists |
| Traces | Span attributes, baggage, exception events | Attribute policies, sampling, collector redaction |
| Exports/alerts | Log excerpts in Slack/email/tickets, incident bundles | Minimal templates, access control |
| Debug tools | `heapdump`, thread dumps, log files, crash reports | Never expose publicly; gated temporary access |

**Key lesson:** sensitive data can leak into telemetry **before ever reaching the log collector**. Configuring a regex mask at the central log store misses local log files, heap dumps, APM agents, retry topics, and dashboard screenshots.

## 4. Designing “Safe Observability Events” with Allowlists

For a payment-processing job, a useful operational event looks like:

```json
{
  "event": "batch.partition.completed",
  "service": "spring-batch-scaling-operations",
  "job_type": "payment-import",
  "worker_step_type": "paymentWorker",
  "job_execution_id": 1750,
  "step_execution_id": 8191,
  "status": "COMPLETED",
  "read_count": 200000,
  "write_count": 199998,
  "filter_count": 2,
  "duration_ms": 91823,
  "retry_count": 0,
  "trace_id": "random-trace-reference"
}
```

This is an **illustrative log schema**, not default Spring Batch output. It contains no email, account number, monetary amount, API token, or record payload. `trace_id` must be a valid ID generated by the tracing system; the string above is illustrative only.

From this safe event, SREs can still answer:

- Which worker ran slowly, and how many records did it commit?
- Did retries climb, and was the error category database or transport?
- Which partition shows a mismatch between read and write counts?
- Did any `StepExecution` hang or worker crash?
- Did total runtime breach the SLA in the reader, processor, or writer?
- Did the manager receive all replies or stall waiting?

Verifying a **specific transaction** belongs in an **access-controlled audit/reconciliation service**, not as an excuse to print customer IDs in general logs and metrics.

### 4.1. Allowlist vs. Denylist

An **allowlist** defines which fields may be emitted:

```text
event type
job type from a static enum
step type from a static enum
status from an enum
policy-approved internal execution IDs
counts and durations
standardized error category
random request/trace ID, never a business key
```

A **denylist** tries to match and mask known field names like `password`, `token`, and `email`. It routinely misses aliases: `apiKey`, `access_key`, `accountNo`, `payload`, `customerReference`, unkeyed error messages, URL paths, or newly added identifiers.

**Enforce allowlists in the application**; use collector denylists/regexes as **defense in depth**, especially to catch misconfigurations or third-party libraries emitting unexpected logs.

### 4.2. Keeping Three Needs Separate

| Need | Data | Access path |
| --- | --- | --- |
| **Operational telemetry** | Counts, timings, statuses, error categories | Broader internal dashboards/logs |
| **Business audits** | Who did what to which record, after auth | RBAC-protected audit DB/service with retention and access logs |
| **Sensitive forensics/debugging** | Approved minimal data samples during incidents | Restricted, time-bound, encrypted, audited channel |

Never push audit data into general logs just because “support needs to look it up.” A trace ID in logs can point operators to the audit tool, which **must enforce its own authorization** rather than treating possession of a trace ID as proof of access.

## 5. An Often-Overlooked Leak: `JobParameters`

`JobParameters` identify or configure a `JobInstance`. With a JDBC `JobRepository`, these parameters are persisted in the metadata database per schema/version. They can surface in:

- `JobOperator`, job launch APIs, dashboards, and CLIs;
- Job parameter tables inside `JobRepository`;
- Exceptions when launch/restart fails or parameter validation rejects input;
- Default or custom logs printing `jobParameters.toString()`;
- Alerts/webhooks shipping execution metadata.

### 5.1. What Not to Do

```java
// UNSAFE: JobParameters may be persisted and printed in many places.
JobParameters params = new JobParametersBuilder()
        .addString("customerEmail", email)
        .addString("apiToken", token)
        .addString("accountNumber", accountNumber)
        .toJobParameters();
```

Even without logging, you risk persisting sensitive data inside `JobRepository`. Setting `identifying=false` **is not encryption or data hiding**; non-identifying parameters can still be persisted and read.

### 5.2. Use Controlled Business References

```java
// Better pattern: pass only an opaque ID pointing to a controlled manifest.
JobParameters params = new JobParametersBuilder()
        .addString("manifestId", manifestId, true)
        .addString("sourceSchemaVersion", "v3", false)
        .toJobParameters();
```

`manifestId` should be an unpredictable/random reference or an internal ID **evaluated as non-sensitive wherever it appears**; if it directly reveals a customer or tenant, it is not safe yet. The manifest store must enforce independent access controls rather than granting data access merely from knowing the ID.

**Why keep an identifying parameter?** On a Spring Batch restart, the same `JobInstance` must bind to the exact same input/snapshot. A stable identifying `manifestId` prevents accidentally switching source datasets. **Never** swap in a random `run.id` on each retry and call it a restart.

### 5.3. Where Should Secrets Live?

- Store passwords/credentials in a secret manager, protected environment/volumes, or workload identity mechanisms.
- Workers receive permissions via configuration/identity, **never** via `JobParameters`.
- Never serialize credentials into `ExecutionContext` for “easy resume.”
- Bound scope, rotation, auditing, and lifetime of secrets.
- Never log URLs/connection strings containing passwords or `Authorization` headers; reading secrets from environment variables does not protect them if `/env`, heap dumps, or debug logs are exposed.

## 6. `ExecutionContext`: Durable Checkpoint, Not a Payload Store

`ExecutionContext` supports restarts for `JobExecution` and `StepExecution`. Both the framework and application store offsets, input resources, ranges, snapshot IDs, cursors, and reader state there.

Because this metadata can be **serialized into `JobRepository`**, avoid:

```java
// UNSAFE:
executionContext.put("currentPaymentRecord", paymentDto);
executionContext.putString("lastApiResponse", responseBody);
executionContext.putString("authorization", bearerToken);
executionContext.putString("accountId", rawAccountId);
```

Raw records, response bodies, and secrets end up in context tables, database backups, exports, or debug dumps. Oversized payloads also bloat metadata and slow down commits and checkpoints.

### 6.1. What Should Be Stored?

| Field | Store? | Notes |
| --- | --- | --- |
| `snapshotId` | Yes, if non-sensitive and access-controlled | Must stay stable across restarts |
| `fileId` or opaque resource key | Yes, per contract | Avoid filenames containing emails/national IDs |
| `rangeStart/rangeEnd` | Yes, if bounds leak no PII | If keys are customer IDs, use logical slice IDs |
| `pageNumber`/`readCount` | Yes | Does not prove unique output |
| `checkpointVersion` | Yes | Keep schema/reader version explicit |
| Raw account number | Avoid | Point to an access-controlled manifest/database |
| Full JSON/CSV payload | Avoid | Increases leak risk and metadata bloat |
| API key/DB credential | Never | Use secret management |
| Exception stack trace holding data | Never | Log by safe error category |

### 6.2. Example Context Using Logical IDs

```java
ExecutionContext context = new ExecutionContext();
context.putString("manifestId", manifestId);
context.putString("partitionId", "partition-000042");
context.putLong("offset", 18_000L);
context.putString("readerVersion", "v2");
```

`partitionId` is a **logical code carrying no raw tenant/business identity**. A real `Partitioner` must also ensure partition names and input mappings **do not change when restarting the same `JobInstance`**. Changing partition names just to scrub leaks **after a job already has checkpoints** can break recovery; fix the naming design at the manifest source before starting a new batch.

### 6.3. Step Names Can Leak Data Too

```text
Do not:
paymentWorker:email=person@example.invalid
paymentWorker:customerPhone=0900000000
paymentWorker:/data/tenant-acme/private/account-123.csv

Do:
paymentWorker:partition-000042
```

Spring Batch uses worker step names to identify partitions; these values surface in `BATCH_STEP_EXECUTION.STEP_NAME`, `spring.batch.step` metric tags, logs, and traces. **Never use an unclassified business key as a step name**.

## 7. Java: Allowlist-Based `StepExecutionListener` Logging

An application does not need to print item data to confirm whether a step ran cleanly. Example using **Spring Batch 5.x** and SLF4J:

```java
import java.sql.SQLException;
import java.util.List;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.batch.core.BatchStatus;
import org.springframework.batch.core.ExitStatus;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.core.StepExecutionListener;

public final class SafeBatchStepListener
        implements StepExecutionListener {

    private static final Logger LOG =
            LoggerFactory.getLogger(SafeBatchStepListener.class);

    @Override
    public ExitStatus afterStep(StepExecution execution) {
        String stepType = safeStepType(execution.getStepName());
        String outcome = execution.getStatus() == BatchStatus.COMPLETED
                ? "completed" : "not_completed";

        LOG.info(
            "batch.step.end step_type={} outcome={} " +
            "read_count={} write_count={} filter_count={} " +
            "rollback_count={}",
            stepType,
            outcome,
            execution.getReadCount(),
            execution.getWriteCount(),
            execution.getFilterCount(),
            execution.getRollbackCount()
        );

        if (!execution.getFailureExceptions().isEmpty()) {
            LOG.warn(
                "batch.step.failure step_type={} error_category={}",
                stepType,
                errorCategory(execution.getFailureExceptions())
            );
        }
        return null; // Do not alter ExitStatus.
    }

    private static String safeStepType(String stepName) {
        // Allowlist; do not emit raw StepExecution.stepName.
        if (stepName.equals("paymentManagerStep")) {
            return "payment_manager";
        }
        if (stepName.startsWith("paymentWorkerStep:")) {
            return "payment_worker";
        }
        return "other";
    }

    private static String errorCategory(List<Throwable> failures) {
        for (Throwable t : failures) {
            if (t instanceof SQLException) {
                return "database";
            }
        }
        return "processing";
    }
}
```

**Limitations of this example:**

- `errorCategory` is a coarse classifier; production systems can build a **stable taxonomy** (`validation`, `database`, `network`, `timeout`, `security`, `unknown`).
- Never print the exception object directly, `getMessage()`, raw SQL, `JobParameters`, `ExecutionContext`, or `StepExecution.toString()`.
- `safeStepType` emits only **static step type names**, omitting any partition names that could contain sensitive data.
- `readCount`/`writeCount` are framework counters, **not guaranteed to equal unique committed business records** after retries or restarts.
- This listener logs no data, yet **cannot stop other libraries, drivers, or APM agents from logging payloads**.
- `afterStep` runs only when execution reaches that lifecycle callback; hard kills may emit no end log. Keep using `JobRepository` and health/heartbeats to detect stale executions.

### 7.1. Why Not Log Raw Exceptions?

Error-path anti-pattern:

```java
// UNSAFE if the exception message contains record data.
LOG.error("Failed to write item {}", item, exception);

// Also risky when exception.toString() includes input.
LOG.error("Failed: {}", exception.getMessage());
```

A validation exception might carry `Invalid row: email=...`, or an HTTP client exception might include the response body. Stack traces occasionally embed SQL literals or vendor-specific details. For deep investigation, route **filtered evidence** to a restricted audit channel with its own workflow rather than enabling full payload logging cluster-wide.

For exception classes audited to **contain zero business data**, you can log class + stack trace under policy and sampling. Never make “log stack trace on every exception” the default for sensitive pipelines.

### 7.2. Ensuring Thread Safety of Loggers and State

SLF4J loggers are thread-safe across threads, whereas **business state stored in singleton listeners/processors** may not be. Never store `currentCustomerId` in a mutable singleton field to log in `afterStep`; under multi-threaded steps, IDs get swapped across threads.

To log throughput or duration, use Micrometer `Timer`s or listeners holding no raw business state; never stash whole items in `MDC`/`ThreadLocal` to “grab on failure.”

## 8. Structured Logging Does Not Automatically Mean Safe

Structured JSON logs simplify querying, yet if the app emits:

```json
{
  "event": "batch.item.validation_failed",
  "payload": {
    "fullName": "Example Person",
    "email": "person@example.invalid",
    "accountNo": "DEMO-ACCOUNT-NOT-REAL",
    "token": "DEMO-TOKEN-NOT-REAL"
  },
  "exception": "Cannot parse record: { ...full payload... }"
}
```

then JSON merely makes **sensitive data easier to query**, not safer.

A better schema:

```json
{
  "event": "batch.item.validation_failed",
  "job_type": "payment-import",
  "step_type": "paymentWorker",
  "error_category": "invalid_schema",
  "rule_code": "PAYMENT_DATE_FORMAT",
  "source_partition": "partition-000042",
  "retryable": false,
  "failed_count": 1
}
```

`rule_code` comes from a **stable enum** with no input values. `source_partition` must likewise use safe codes rather than customer or tenant names.

### 8.1. Do Not Rely Solely on Regex Masking

A regex hunting for emails and phone numbers can:

- Miss IDs lacking recognizable structure;
- Fail on Unicode, encodings, nested JSON, Base64, or multiline stack traces;
- Accidentally redact essential technical diagnostics;
- Miss binary payloads, metric tags, and DLQ messages;
- Get bypassed when code switches logging frameworks or encoders.

Use regex at agents/collectors as an extra detection net, **never letting application code log raw records freely in hopes regex will catch everything**.

### 8.2. Partial Masking Can Still Identify Individuals

```text
phone=******1234
email=p***@example.invalid
account=**********9876
```

Masking part of a string can still allow linkage to a real individual, especially combined with timestamps, location, tenant ID, amount, or rare events. **Masked data is not necessarily anonymized**, so it still requires classification, access controls, and retention limits.

## 9. Lookup References: Random ID, Hash, or HMAC?

Occasionally you need to link logs to a business audit without emitting raw customer IDs.

| Approach | Pros | Limitations |
| --- | --- | --- |
| **Random opaque reference** | Reveals zero business key syntax | Requires a protected lookup registry; knowing the ID does not grant access |
| **Plain SHA-256 hash** | Easy to compute, deterministic | Small domains can be dictionary/brute-force guessed |
| **Keyed HMAC-SHA-256** | Much harder to guess without the key | Still linkable; key compromise/rotation concerns; not absolute anonymity |
| **Encrypted token** | Decryptable when authorized | Key management, ciphertext size, decryption permissions |
| **Partial masking** | Human-readable | Re-identifiable; unsuitable for strict policies |

**Never call a hashed customer ID “fully anonymous data.”** Pseudonyms remain linkable across events, and anyone holding the key or reference dataset can re-identify individuals.

### 9.1. Java: Creating an HMAC Reference Only When Truly Needed

```java
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class SafeReference {

    private SafeReference() {}

    public static String hmacReference(
            String namespace,
            String businessId,
            byte[] secretKey) throws Exception {

        if (secretKey == null || secretKey.length < 32) {
            throw new IllegalArgumentException("Invalid HMAC key");
        }

        // Separate namespace to avoid collisions across identifier types.
        String input = namespace.length() + ":" + namespace
                + businessId.length() + ":" + businessId;

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secretKey, "HmacSHA256"));
        byte[] digest = mac.doFinal(
                input.getBytes(StandardCharsets.UTF_8));

        // 128-bit truncated reference for internal lookup use cases.
        byte[] prefix = Arrays.copyOf(digest, 16);
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(prefix);
    }
}
```

**Mandatory requirements if applied:**

- Obtain `secretKey` from a secret manager/KMS or approved key-management service—**never** hardcode or place it in YAML, `JobParameters`, or logs.
- Maintain `keyId`/rotation policies and stable namespace scoping; upon rotation, the same business ID yields a new reference.
- Never log the raw `businessId`, key, or combined input string.
- 128-bit truncated output is a tradeoff for **lookup references**, never sole proof for financial transactions or authorization.
- Values retain **linkability** across emissions under the same key; govern them as pseudonymized data.
- **Never** use this output as a per-customer Prometheus tag: even HMACed, high cardinality and individual tracking risks remain.

If you only need to join a job run to logs, **`JobExecutionId` or a random trace ID** is usually simpler and safer than HMACing customer IDs.

### 9.2. An ID Safe in Logs Is Not Automatically Safe Everywhere

`job_execution_id` is an internal ID useful for querying `JobRepository`. Exposed on public dashboards, external exports, or unrestricted metadata queries, it still carries linkage risks. Access control over **real metadata stores** matters more than simply renaming a field to `id`.

## 10. `MDC`/`ThreadLocal`: Safe Context in Multi-Threaded Environments

`MDC` automatically appends thread-scoped fields to logs. Putting a raw customer ID into `MDC` lets **every logger on that thread** emit that ID—including third-party libraries.

### 10.1. Anti-Pattern

```java
// UNSAFE:
MDC.put("customerEmail", customer.getEmail());
MDC.put("record", record.toString());
processor.process(record);
// Forgetting MDC.clear() leaks data into the next item/job.
```

In thread pools, threads **are reused**. Without cleanup, one customer's or `JobExecution`'s context bleeds into another job's logs. With async/remote workers, `MDC` also **does not automatically propagate cleanly** across executors or brokers; forwarding it blindly can leak sensitive context to other nodes.

### 10.2. Setting and Clearing Context Safely by Scope

```java
import org.slf4j.MDC;

void processOneWorkUnit(
        long jobExecutionId,
        WorkUnit item) throws Exception {

    // Use only fields classified as safe; never put items into MDC.
    try (MDC.MDCCloseable job =
             MDC.putCloseable(
                 "job_execution_id", Long.toString(jobExecutionId));
         MDC.MDCCloseable stage =
             MDC.putCloseable("stage", "normalize")) {

        safeProcessor.process(item);
    }
}
```

This illustrates scoped logging only; `WorkUnit` and `safeProcessor` are application dependencies. With SLF4J's `MDC.MDCCloseable`, keys are removed when the scope closes. If prior MDC entries must be preserved, use an explicit snapshot/restore strategy; do not assume `close()` restores overwritten prior values.

**Never propagate `MDC` wholesale across `TaskExecutor` without filtering keys.** When using a `TaskDecorator` or context-propagation library, propagate only **allowlisted fields** such as trace context or job type; never copy raw request headers, baggage, or record metadata from untrusted sources.

### 10.3. Correlation in Remote Chunking

When the manager dispatches chunk/partition requests, use a **random transport correlation ID or protocol-defined correlation** to match requests and replies. However:

- Never alter mandatory Spring Batch Integration headers arbitrarily.
- Never stuff raw account/customer IDs into `correlationId` for debugging.
- Headers logged by brokers, consumers, or logging agents can linger in DLQs and traces.
- For business audits, store the correlation → business record mapping inside an RBAC-protected service.

## 11. Metrics: Why Labels Must Never Contain Business IDs

Micrometer metrics carry tags, which Prometheus exports as label sets. A dangerous example:

```java
// UNSAFE: leaks IDs and creates high cardinality.
Counter.builder("batch.payment.processed")
       .tag("customer_email", item.getCustomerEmail())
       .tag("account_no", item.getAccountNumber())
       .register(meterRegistry)
       .increment();
```

With 3 million customers, this spawns millions of series, blowing up memory and ingestion costs, slowing queries, and exposing identifiers in `/actuator/prometheus`, dashboards, and TSDB backups.

### 11.1. Recommended Tags

| Tag | Example | Why it works |
| --- | --- | --- |
| `job_type` | `payment-import` | Static enum / low cardinality |
| `step_type` | `paymentWorker` | Step type name, excluding partition key |
| `outcome` | `success` / `failure` | Small closed set |
| `error_category` | `database` / `validation` / `network` | Closed taxonomy |
| `source_type` | `file` / `jdbc` / `broker` | Small set |
| `environment` | `prod` / `staging` | Contains no secrets |
| `worker_role` | `manager` / `worker` | Splits pipeline roles |
| `size_class` | `small` / `medium` / `large` | Expresses cost without leaking raw values |

Avoid attaching:

- Emails, phone numbers, account numbers, card tokens, personal IDs;
- File paths containing customer names;
- Entire `JobParameters` or `ExecutionContext`;
- `StepExecution.stepName` carrying tenant/business-key suffixes;
- `JobExecutionId`, `StepExecutionId`, or per-item UUIDs on high-cardinality histograms;
- Per-customer HMAC business IDs as a way to “legitimize” metric labels.

### 11.2. Metrics Can Leak Data from Small Cohorts

Even with safe labels, a metric like:

```text
business_export_approved_amount{department="tiny-team-A"} = 912345.67
```

can expose sensitive figures if only one person or transaction belongs to that group. Check whether the **metric value** itself reveals confidential business data, not just labels. Prefer counts, durations, or size bands when operationally sufficient, and keep financial aggregates inside access-controlled reporting stores.

### 11.3. Spring Batch 5.x and 6.x Differ in Enabling Metrics

Per **Spring Batch 5.2** documentation, the framework provides Micrometer metrics under the `spring.batch` prefix such as `spring.batch.job`, `spring.batch.step`, `spring.batch.item.read`, and `spring.batch.chunk.write`. **Spring Batch 6.x** documentation describes configuring `ObservationRegistry` and `ObservationHandler`s to drive metrics.

**However**, even when the framework emits metrics automatically, configuring **job/step names** unsafely can still leak business IDs. Never treat “built-in metrics” as guaranteed free of sensitive data. Audit actually exported tags, dependency versions, and `MeterFilter`/registry policies.

## 12. Java: Custom Metrics Using Safe Labels Only

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;

public final class SafeBatchMetrics {
    private final Counter succeeded;
    private final Counter failed;

    public SafeBatchMetrics(MeterRegistry registry) {
        this.succeeded = Counter.builder("batch.records.processed")
                .description("Records successfully processed")
                .tag("step_type", "payment_worker")
                .tag("outcome", "success")
                .register(registry);

        this.failed = Counter.builder("batch.records.processed")
                .description("Records that failed")
                .tag("step_type", "payment_worker")
                .tag("outcome", "failure")
                .register(registry);
    }

    public void onSuccess() {
        succeeded.increment();
    }

    public void onFailure() {
        failed.increment();
    }
}
```

In real applications, define **which boundary “processed” means**: read, processor succeeded, writer invoked, or **sink committed**. Calling `onSuccess()` prior to transaction commit can count items that later roll back. Document the contract clearly; metric counters serve performance monitoring, never replacing business audits and reconciliation after retries/restarts.

**Thread-safety note:** Micrometer `Counter`s support concurrent increments across threads; by contrast, custom accumulators like `HashMap<customerId, count>` require synchronization and risk retaining sensitive data on the heap. Never turn metrics into a customer-state cache.

## 13. Traces: Span Attributes, Baggage, and Error Events

Distributed tracing connects manager → broker → worker → database. It can also propagate metadata across **multiple processes and organizations**.

```mermaid
flowchart LR
    M["Manager span"] --> H["Message headers / trace context"]
    H --> W["Worker span"]
    W --> J["JDBC / HTTP spans"]
    J --> C[("Collector / tracing backend")]
    M -.-> C
    W -.-> C
    C --> DASH["Dashboard / support export"]
```

Fields to evaluate:

| Field | Recommended behavior |
| --- | --- |
| `trace_id`, `span_id` | System-generated trace IDs; still enforce access controls and retention |
| `job_type`, `step_type` | Low-cardinality, free of raw IDs |
| `partition_group` | Enum/size bucket if helpful for triage |
| `retry_attempt` | Small integer without payloads |
| `db.system`, `messaging.system` | Technical attributes per semantic conventions |
| Raw SQL/bind values | Disable capture or sanitize before export |
| Full URLs with query params | Use sanitized route/path; never capture tokens |
| HTTP request/response bodies | Never capture by default |
| `user.id`, `account.number` | Keep out of general traces; never auto-attach |
| `baggage` containing user data | Never propagate; filter at ingress |

### 13.1. Baggage Is a Special Propagation Channel

OpenTelemetry/W3C Baggage passes key/values across process boundaries. Putting a secret email or tenant into baggage carries it across HTTP headers, queue messages, and logs of services far outside batch scope.

**Never allow user-controlled baggage to be copied into every span/log.** Allowlist permitted keys, enforce size/quota limits, and strip sensitive entries at ingress; when integrating external services, explicitly define what context propagation is allowed outbound.

### 13.2. Sampling Is Not Redaction

Sampling 1% of traces **still stores 1% of sensitive payloads**. It cuts volume without making retained data safe. Meanwhile, logs, metrics, unsampled context propagation, APM errors, and broker headers can still leak data.

**Privacy controls must run before sampling/export**, backed by collector scrubbing as a second defense. Never rely on sampling or storage budgets to solve security.

### 13.3. Exception Events in Spans

Trace instrumentation can automatically record `exception.message` and `exception.stacktrace`. If an exception message embeds item inputs, it lands in the tracing backend even after application logs stripped payloads.

Enforce a concrete policy:

1. Disable or customize sensitive exception capture in your active instrumentation.
2. Classify error codes using a safe enum.
3. Cover JDBC/HTTP client exceptions in code reviews and integration tests.
4. Scrub tainted content at the collector before export per version/exporter capabilities.
5. Maintain a separate forensic channel for incidents truly requiring full stack traces.

## 14. SQL/JDBC Logging and APM: The Risk of Bind Parameters

Consider a valid batch query:

```sql
SELECT invoice_id, customer_email, amount
FROM invoice_source
WHERE customer_email = :customerEmail
  AND batch_id = :batchId;
```

Enabling JDBC bind-parameter logging leaks sensitive values:

```text
[UNSAFE EXAMPLE]
Preparing statement ... customer_email=person@example.invalid
Binding parameter [1] = person@example.invalid
```

Likewise, `JdbcBatchItemWriter` SQL carrying business data can cause ORM/JDBC drivers, proxies (like SQL loggers), APM agents, or DB audit logs to capture bind values. Leaks arise in:

- Spring JDBC `DEBUG`/`TRACE` logging or `StatementCreatorUtils` depending on version;
- Hibernate/JPA parameter binding logs;
- JDBC proxies such as `p6spy`/`log4jdbc` if installed;
- Driver-level wire/protocol logging;
- APM SQL capture / slow-query sampling;
- Database server logs, `pg_stat_statement`/query logs, or audit extensions;
- Application error messages embedding SQL literals.

**No single property disables every leak path across all libraries**. Audit your actual stack and configure each layer accordingly. In production, record query duration, sanitized SQL operation/query fingerprints, row counts, error categories, and connection waits—you never need raw bind values to see why a DB is slow.

### 14.1. Query Fingerprints Are Safer Than Raw SQL

```text
Do not:
SELECT * FROM customers WHERE email='person@example.invalid'

Use instead:
operation=read_customer
db_system=postgresql
query_template_id=CUSTOMER_LOOKUP_V1
duration_ms=118
rows=1
```

`query_template_id` is a static application-defined label containing no input identifiers. If an APM normalizes SQL into fingerprints automatically, **verify directly** that it does not retain literals/PII in other fields, tags, or exception events.

### 14.2. Debugging a Bad Item Without Printing the Item

Instead of logging the malformed record:

1. Log a safe `rule_code`, input source version, and opaque partition ID.
2. Increment a failed-item metric by **error category**.
3. Write an **audit reference** to the record in a restricted store without printing its contents.
4. Authorized personnel can look up the record through an audited workflow.
5. When sharing reproducers with developers, build a **synthetic/test record** exhibiting the same bug rather than pasting real customer data into tickets.

## 15. HTTP/REST and External APIs: Keep Tokens Out of Telemetry

Workers may call billing, payment, or verification APIs. Common leak vectors:

- `Authorization: Bearer ...`, API keys in headers/query strings;
- URLs with `?email=...` or `?access_token=...`;
- Request/response bodies captured by HTTP client interceptors;
- Server errors echoing the full request;
- Exception messages embedding `responseBodyAsString`;
- Reverse proxy/sidecar access logs and APM spans;
- Retry libraries logging payloads on every attempt.

**Better design:**

```text
HTTP method = POST
route template = /payments/{id}/validate
status family = 5xx
retryable = true
duration_ms = 430
error_category = downstream_timeout
external_service = payment_gateway
```

Never log raw URLs carrying tokens or business identifiers. On a `429`, log status and retry/backoff budgets without the response body. If a gateway error code echoes user-supplied input, map it to an **internal safe enum**.

## 16. Messaging: Remote Chunking, Partitioning, DLQs, and Replies

In **remote chunking**, the manager sends `ChunkRequest`s containing **items** to workers. If items are payment DTOs, the broker request queue **literally stores business data**, even if logs print nothing. Worker replies, failure payloads, and error channels can also carry sensitive metadata depending on adapters/versions.

In **remote partitioning**, messages usually carry step execution identity/context, yet `ExecutionContext` or partition names can still leak PII if misconfigured.

### 16.1. Why Are DLQs Still Sensitive Data Stores?

When message processing fails, brokers may copy/move payloads to a DLQ/DLT. That creates another copy with a different lifecycle that may be:

- Downloaded for manual replay;
- Opened inside a broker management UI;
- Logged by diagnostic workers/tools;
- Exported to a data lake for error analysis;
- Accessed by teams holding broker rights without source-DB rights.

**A DLQ is not automatically a “safe zone” just because it is named `dead-letter`.** Apply ACLs, encryption in transit/at rest per provider, retention limits, audits, restricted read access, and controlled replay tooling.

### 16.2. Telemetry Contract for Chunk Requests

| Log / emit | Never log / emit |
| --- | --- |
| Job type and worker step type | Full `ChunkRequest.toString()` |
| Opaque partition ID, protocol chunk sequence | Lists of sensitive item IDs |
| Payload **bytes** or record count | Raw serialized payloads |
| Retry count / transport error category | `Authorization` headers, broker credentials |
| Approved correlation ID | Customer account number used as correlation ID |
| Publish/receive/ACK/reply latency | Response bodies containing business data |
| Worker outcomes and sink commit signals | SQL bind values from writers |

No transport metric proves **business exactly-once**. Workers can commit the DB and lose the reply; manager retries cause items to re-run. Rely on business idempotency and reconciliation; **omitting payloads from logs** must never break deduplication or recovery.

### 16.3. Protecting Retry and Restart Logs

```text
Do not:
"Retrying customer=ACCT-... payload={...} token=..."

Do:
"batch.work.retry step_type=payment_worker
 error_category=downstream_timeout
 retry_attempt=2 backoff_ms=800"
```

Emit only `retry_attempt`, status, duration, and safe error codes. To pinpoint which specific unit failed, use an access-controlled correlation/reference rather than logging business payloads.

## 17. Spring Boot Actuator Does Not Replace a Data Policy

Spring Boot Actuator can expose metrics, health, and endpoints like `/env`, `/configprops`, `/logfile`, `/heapdump`, or `/httpexchanges` depending on dependencies and configuration. Several endpoints can expose secrets, logs, or memory contents.

Per recent Spring Boot documentation, `/env` and `/configprops` provide **default sanitization**, and `show-values` supports policies like `never`/`when-authorized`/`always`. **Never flip `show-values=always` to debug production** without accounting for exposed data; nor assume default sanitization protects custom actuator endpoints or heap dumps.

### 17.1. A Cautious, Illustrative Exposure Configuration

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  endpoint:
    env:
      show-values: never
    configprops:
      show-values: never
```

Syntax reflects **modern Spring Boot versions**; verify against your exact version. This **is not a complete security configuration**: `/prometheus` and `/health` can still expose topology or business metrics if public. Enforce secure ingress, Spring Security/roles, network policies, TLS, collector authentication, and environment-specific access controls.

**If you define a custom `SecurityFilterChain`**, Actuator auto-security may not behave as expected. Test actual access as unauthenticated users, regular users, and monitoring service identities.

### 17.2. Especially Sensitive Endpoints

- `heapdump`: can hold DTOs, secrets, and decrypted strings in memory.
- `logfile`: serves raw log files if file logging is configured.
- `env/configprops`: can expose config values when unsanitized viewing is permitted.
- `httpexchanges`: request/response metadata that can leak routes or headers depending on capture settings.
- `threaddump`: generally carries less payload than heap dumps, yet can still expose thread names containing business keys.
- Custom `/jobparameters`/`/executions` endpoints: validate output DTOs and never return raw `ExecutionContext`.

Expose only endpoints truly needed for operations; put monitoring on a dedicated secured channel. Never rely on “internal VPC only” as your sole excuse to skip authentication.

## 18. Collector and Pipeline Redaction: Second Line of Defense

An observability pipeline may span several layers:

```mermaid
flowchart LR
    APP["Application: allowlisted events"] --> AGENT["Agent / sidecar"]
    AGENT --> COL["Collector: filter/redact"]
    COL --> STORE[("Logs / metrics / traces backend")]
    STORE --> VIEW["Dashboard / alert / export"]
    APP -.->|"Never pass payloads by default"| SRC["RBAC-protected business audit service"]
```

### 18.1. What to Do at the Collector

- Accept only attributes belonging to published schemas where sources can normalize cleanly.
- Strip known sensitive headers (`Authorization`, `Cookie`, token-like fields).
- Sanitize `url.query`, `db.statement`/query literals, and exception messages per policy.
- Bound event size, sampling, and retry/export queues with quotas.
- Secure collector ↔ backend with authentication/TLS and least privilege.
- Log/meter **counts of dropped/redacted events** without re-printing the blocked content.
- Version-pin collector/agent configs and test whenever upgrading instrumentation.
- Define explicit fail-open vs. fail-closed behavior if the redaction component errors.

**Never** log the raw event to debug why redaction failed; doing so creates another leak. Log **field names, categories, and counts**, never rejected values.

### 18.2. Do Not Depend on a Single Choke Point

If the application writes raw PII to disk before the collector reads it, data is already on disk. If the collector filters logs while an APM agent ships traces separately, traces still leak. If the collector trims metric labels while `JobRepository` dumps are freely exported, metadata still leaks.

Layer controls across **source data minimization + agent redaction + storage access control + audits/retention**.

## 19. Error Handling: Detailed Enough to Debug, Zero Payload Exposure

How do you investigate specific errors without logging personal data?

### 19.1. Use an Error Taxonomy and Rule Codes

| Error class | Safe fields to log | Forbidden by default |
| --- | --- | --- |
| CSV parse | `error_category=bad_format`, static column/rule code, opaque file-partition | Raw row, customer-named filename |
| Constraint violation | `error_category=constraint`, internal constraint enum | SQL bind values, record contents |
| API timeout | `error_category=timeout`, static remote service name, duration | Full URL/token/body |
| Auth failure | `error_category=auth`, endpoint type | Credentials, tokens, full headers |
| Broker unavailable | `error_category=transport`, queue type, retry count | Message payload, broker password |
| Duplicate business event | `error_category=duplicate`, retry count | Raw business key, event payload |
| Permission denied | `error_category=access`, component name | Full secret path, credential |
| Unmapped exception | `error_category=unknown`, alert reference | Raw stack trace unless scrubbed |

Never use `exception.getClass().getSimpleName()` as a business rule code if class names come from dynamic plugins/tenant sources carrying unexpected text; for sensitive errors, map to a **controlled enum** to keep dashboards stable and limit exposure.

### 19.2. Is Quarantining a Bad Record Allowed?

When you must preserve raw records for reprocessing, write them to a **quarantine data store** with:

- Access controls equal to or stricter than the source;
- Encryption and secret management;
- Retention aligned with business/legal policies;
- Immutable IDs/references for reconciliation;
- Audited access and export/download actions;
- Replay tools enforcing authorization and idempotency;
- Zero copying into logging backends or public tickets.

Quarantine **is a business data store**, not “logs made safe by sitting in a DLQ.” Include it in your pipeline's data governance and threat model.

## 20. Dashboards and Alerts Can Leak Data Too

Dashboards are often shared far more broadly than production databases. A “top failed customers” panel showing account IDs or dollar amounts leaks data even if underlying logs have ACLs.

### 20.1. Role-Based Dashboard Design

| Role | Allowed to view | Does not need |
| --- | --- | --- |
| Operations SRE | Job type, runtime, queue depth, status, error category, trace ref | Raw customer/item payloads |
| Developer | Categorized code errors, sanitized traces, performance spans | Real production records |
| Business operator | Aggregated counts, approved reports, authorized audit links | Broker credentials, raw stack traces |
| Security responder | Indicators/incident IDs, access audits, leak scope | Standing access to all records |
| Audit store admin | Business records per controlled request/approval | Unbounded exports to general dashboards |

**Additional risk:** alerts sent over email/chat/tickets may be archived or forwarded outside the organization. Keep alert payloads minimal:

```text
Job payment-import
Partition group impacted: 8 of 64
Error category: downstream_timeout
SLA risk: high
Trace reference: <opaque internal link>
```

Never attach full log events/bodies or screenshots containing customer fields. If a link works without authentication, **an opaque URL is not access control**.

### 20.2. Aggregation Alone May Not Protect Small Groups

If a tenant has **only one transaction** during a window, a dashboard displaying total dollar volume per tenant reveals that single transaction's value. Consider minimum cohort sizes, suppression, coarser aggregation, and data-access policies; no single fixed k-anonymity constant fits every case.

## 21. Retention, Encryption, and Access Control

Scrubbing payloads in application code is the first line of defense. Persisted telemetry copies still require:

1. **Least privilege**: minimal permissions for log viewers, dashboard editors, exporters, and collector service accounts.
2. **Encryption in transit**: app → collector → backend over appropriate TLS/mTLS; protect broker transports too.
3. **Encryption at rest**: logs, traces, metric stores, `JobRepository`, quarantine/DLQs, backups, and object exports.
4. **Shortest reasonable retention**: separate operational troubleshooting retention from regulated business audit retention.
5. **Access auditing**: track who queries/exports logs, views audit records, or downloads heap dumps and incident bundles.
6. **Backup/replica governance**: remember copies replicate across regions and accounts.
7. **Deletion/remediation workflow**: when PII lands in telemetry, purge/redact stored copies and replicas per procedure—don't just patch code.
8. **Cross-tenant isolation**: prevent queries/dashboards from exposing one tenant's telemetry to another.
9. **Secret rotation**: when a token hits logs, deleting logs is not enough; revoke/rotate the secret per incident policy.
10. **Authorized break-glass**: forensic access requires approval, auditing, scoping, time limits, and post-review.

**Never default to “keep logs as long as possible.”** A logging backend is not a proper business-event archive; aging, unindexed data lacking clear access controls and retention rules becomes toxic liability.

## 22. Multi-Tenant Batch and Data-Linkage Risks

In multi-tenant systems, seemingly technical metadata can still enable inference:

```text
paymentWorker:tenant=bank-premium-A
source_path=/data/bank-premium-A/settlement-2026-11-26.csv
exception=Invalid account for customer 8472...
metric_tag={tenant=bank-premium-A, high_value=true}
```

All of these can expose major client identities, settlement schedules, data volumes, or transaction tiers.

### 22.1. Preserving Tenant Isolation Without Broadcasting Tenant IDs

- Assign safely namespaced logical partition IDs and store mappings in an access-controlled registry.
- Restrict `JobRepository` queries or isolate metadata boundaries when tenants do not share a trust domain.
- Separate roles/tenancy across log indexes, tracers, and dashboards; disallow cross-tenant queries by default.
- Use cohort/tenant classes **only if approved** and large enough to avoid identifying small groups.
- To debug a single tenant, use audit references and dedicated authorization rather than turning on cluster-wide `DEBUG`.
- Telemetry data residency/retention may differ from the business DB; evaluate before exporting.

### 22.2. Turning a Filename into a Metric Label Is a Double Risk

A `filePath` like `/customer-A/statement-2026-11.csv` both leaks the tenant and explodes cardinality per file. Use `source_type=file`, `format=csv`, and `size_bucket=large`; keep exact file identities inside a restricted manifest/audit registry.

## 23. Performance and Cost of Privacy-Safe Observability

Data minimization generally **reduces** cost by avoiding DTO serialization and large payload ingestion into logging pipelines. Still, certain safeguards carry overhead:

| Safeguard | Cost | How to manage |
| --- | --- | --- |
| Per-item HMAC | Cryptographic CPU and secret access | Use only when truly needed; don't HMAC millions of records just for logs |
| Multi-stage regex redaction | CPU/latency and false positives | Allowlist at source; benchmark |
| Structured logging | JSON encoding and allocations | Tune sampling and log levels |
| OpenTelemetry tracing | Span memory/export bandwidth | Instrument key stages; omit payloads |
| Histogram metrics | Time-series/bucket cost | Low cardinality and bounded bucket counts |
| Audit reference lookup | Queries against protected registry/DB | Authorized incident investigators only |
| Encryption and DLP scans | I/O/CPU | Offload from hot paths where architecture permits |
| Quarantine records | Storage and compliance lifecycle | Bounded retention and capacity |

**Never use “privacy” as an excuse to turn off all metrics needlessly.** Keep CPU, JVM GC, DB pools, queue ages, chunk durations, and retry rates running on safe aggregated signals. The goal is reducing telemetry sensitivity, not blinding operations.

## 24. Testing to Guarantee Zero Data Leaks

A source-code security review alone is not enough. Run the pipeline with **synthetic canary values**, trigger every failure path, and inspect **all observability outputs**.

### 24.1. Synthetic Canary Set

```text
Synthetic email:    canary-user@example.invalid
Synthetic account:  DEMO-ACCOUNT-PLACEHOLDER-4137
Synthetic token:    DO-NOT-USE-TOKEN-CANARY-5981
Synthetic tenant:   canary-tenant-confidential
Synthetic URL:      https://example.invalid/api?access_token=CANARY
```

These values **are not real data** and not usable credentials. In controlled tests, inject the same canaries into JSON fields, CSV columns, `JobParameters` (negative tests), exception messages, broker headers, DB bind parameters, and file paths.

### 24.2. Test Matrix

| Test | Scenario | Expected outcome |
| --- | --- | --- |
| T01 | Normal successful chunk | Zero raw canaries in logs/traces/metrics |
| T02 | Invalid CSV/JSON record | Emits only rule code/error category |
| T03 | Writer SQL constraint exception | Emits no bind params or raw records |
| T04 | HTTP 429/500 returning body with canary | Response body not captured |
| T05 | `DEBUG`/`TRACE` accidentally enabled for JDBC | Security test fails if parameter logging leaks |
| T06 | `ItemProcessor` retry | Does not log full DTO on each attempt |
| T07 | Worker crash after DB commit before reply | Retry/error logs emit no chunk payloads |
| T08 | Remote chunking DLQ | Proper ACL/retention; never exposed on dashboards |
| T09 | Manager/worker MDC reuse | No leftover tenant context from prior tasks |
| T10 | `ThreadPoolTaskExecutor` async | No raw MDC/baggage leaked across threads |
| T11 | Partition name containing email (negative test) | Preflight rejects name or telemetry drops raw value |
| T12 | `JobParameters` containing token (negative test) | Launch policy rejects; token never persisted |
| T13 | `ExecutionContext` containing raw DTO (negative test) | Validation rejects or test catches metadata contamination |
| T14 | Actuator `/env`/`/configprops` | Secrets hidden from unauthorized callers |
| T15 | `/heapdump`/`/logfile` endpoints | Blocked from unauthorized access |
| T16 | Metric label using account number | Rejected by `MeterFilter`/schema tests |
| T17 | Trace exception event containing payload | Blocked by scrubber/instrumentation policy |
| T18 | Collector exporter failure | Never falls back to dumping raw payloads to stderr/backups |
| T19 | Sample support ticket alert | Contains zero canaries/bodies/secrets |
| T20 | `JobRepository` SQL query audit | Permissions and metadata field policies enforced |
| T21 | Rolling deploy across two worker versions | Both enforce consistent log/trace policies |
| T22 | Incident exports/backups | Sanitization, retention, and RBAC enforced on copies |
| T23 | Pseudonym HMAC lookup | Cannot infer ID without secret; rotation tested |
| T24 | Failed business reconciliation | Report uses counts and opaque IDs, never full dataset dumps |

### 24.3. Scanning Test Harness Outputs

Reference workflow:

```text
1. Seed a test-only synthetic dataset with known canary strings.
2. Enable instrumentation close to production for the actual target version.
3. Run success, failure, timeout, retry, and worker-crash scenarios.
4. Collect logs from apps, sidecars, collectors, and backends.
5. Collect spans, metric labels/values, alert payloads, and Actuator responses.
6. Inspect JobRepository/ExecutionContext strictly in an authorized test DB.
7. Inspect broker request/reply/DLQ messages using test-only credentials.
8. Search for exact canaries plus URL-encoded, JSON-escaped, and Base64 variants.
9. Validate schema allowlist semantics, not just regex string matching.
10. Fail the pipeline if any canary appears in unauthorized telemetry.
11. Verify business outputs remain accurate and restarts still work.
```

**Never test using real PII.** Exact-match canary checks catch many leaks, though they miss every encoding or transformation. Combine with schema validation, static analysis/code reviews, and production DLP scans per policy.

### 24.4. Java Unit Test Idea with In-Memory Logger

Rather than coupling to one logging test library, here is the contract idea:

```java
// PSEUDOCODE: implement with ListAppender/TestLogger
// depending on your project's Logback/Log4j2 version.
var canary = "canary-user@example.invalid";

runBatchWithSyntheticItemAndForcedValidationError(canary);

String logs = captureTestLogEvents();
assertThat(logs).doesNotContain(canary);
assertThat(logs).contains("error_category=invalid_schema");

// Add assertions for traces, metric labels, and JobRepository.
// Log unit tests alone do not prove collectors/transports are safe.
```

Never simulate business replays by throwing a fake exception after commit if the test actually needs to verify **DB commit succeeded while the reply was lost**; use an accurately placed fault hook or broker/network proxy in an integration test.

## 25. Runbook When Sensitive Data Is Found in Telemetry

### Step 1 — Rapid Containment

Identify the data type (PII, secret, financial, confidential business), emission source (logger/JDBC/APM/exception/`JobRepository`/broker), time window, services, worker versions, and export destinations. Never paste sensitive samples into general chat channels “to show everyone.”

### Step 2 — Stop Ongoing Leaks

- Disable or reconfigure the **exact logging path** leaking data without blinding all observability.
- Apply allowlists/redaction before export.
- For exposed secrets, **revoke/rotate** per incident policy; deleting logs is never enough.
- Verify whether sidecars, collectors, and APM exporters are still transmitting content.
- Avoid destroying evidence needed for authorized investigations.

### Step 3 — Scope All Copies

Local log files, agents, central storage, dashboards, traces, metrics, alert emails, tickets, DLQs, debug bundles, backups, and DR replicas may all hold copies. Investigate **actual access scope** via audit logs, not just “configured” scope.

### Step 4 — Restore Access Control

Tighten RBAC/ACL rules, revoke share links, restrict exports/queries, and verify multi-tenant isolation. Move records needed for investigation to a controlled forensic channel.

### Step 5 — Remediate Stored Copies per Policy

Schedule deletion, redaction, or expiration across all affected stores, including snapshots and backups per platform capabilities and legal obligations. Under legal holds, follow approved procedures; never declare data “completely purged” while unverified copies remain.

### Step 6 — Test the Fix

Run canary tests across **normal, failure, retry, restart, distributed worker**, and export paths. Confirm safe logging still captures durations, error categories, counts, retries, statuses, and business reconciliation references.

### Step 7 — Postmortem and Prevention

Add checks to code reviews, CI redaction tests, DLP alerts, version-controlled instrumentation configs, field classification registries, and clear ownership for every telemetry source.

## 26. Case Study: Remote Chunking Incident During Peak Load

A bank runs a nightly import from files and JDBC data across **one manager and 12 remote workers**. Each chunk holds 500 transactions. When a gateway times out, workers log:

```java
// UNSAFE:
log.warn("Retry chunk {}: {}", chunkId, items, gatewayException);
```

The log collector ingests gigabytes of JSON per hour; support staff spot **account numbers and identifying data** inside error traces. Workers also print `ChunkRequest` to logs, while the broker DLQ stores full payloads. Runtime metrics still work, yet security exposure has escaped the source application.

### 26.1. Root-Cause Analysis

1. DTO `toString()` prints every field.
2. Code logs raw `items` and exception messages on the failure path.
3. HTTP client APM instrumentation captures URLs containing query identifiers.
4. `Partitioner` names partitions after raw account ranges, leaking into `BATCH_STEP_EXECUTION` and metrics.
5. Broker DLQ has long retention and broad read permissions over message bodies.
6. Support dashboard displays raw exceptions for “easier debugging.”
7. No canary integration tests covered retries or lost replies.

### 26.2. Remediation Plan

1. Switch to an allowlisted event schema: `step_type`, chunk sequence, retry attempt, error category, duration, and counts.
2. Remove `items`/raw exceptions from logs; sanitize exception events and JDBC/HTTP spans.
3. Name partitions `partition-000x` with mappings stored in an RBAC-protected registry; apply to **new `JobInstance`s** so in-flight restart checkpoints aren't broken.
4. Restrict `JobParameters` to a safe `manifestId`, omitting account lists and tokens.
5. Secure the DLQ with encryption, ACLs, retention, controlled replay tooling, and access audits; never surface payloads on general dashboards.
6. Preserve business idempotency/reconciliation by transaction ID inside the business DB rather than deleting business keys to protect logs.
7. Keep trace/correlation IDs protocol-scoped without account IDs.
8. Lock down Actuator/`logfile`/`heapdump` and verify `SecurityFilterChain`.
9. Run canary tests covering 429/500s, JDBC exceptions, worker crashes after commit, manager restarts, DLQ replays, and collector exports.
10. Benchmark throughput and queue ages to prove privacy controls **did not impair operability**.

### 26.3. What Counts as Success?

- Zero raw test canaries appear in logs, traces, metric labels, alerts, or unauthorized Actuator endpoints.
- `JobRepository` stores only classified metadata/references with proper access controls.
- DLQs/quarantine still carry payloads per contract while being governed as **sensitive business data**, not public logs.
- SREs can still isolate failing workers, retry storms, straggler partitions, backlogs, and RTO risks.
- Restarts on the same `JobInstance`/manifest preserve checkpoints cleanly; idempotency keeps outputs complete and deduplicated.
- Exposed secrets are handled per incident policy, and telemetry copies are scoped, mitigated, and verified.

**This does not mean** passing one test guarantees zero future leaks: instrumentation upgrades, new libraries, custom exceptions, and schema changes can open new paths. Re-verify privacy observability periodically and on every platform change.

## 27. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| “Logs are internal, so they need no protection.” | Logs routinely replicate to many backends, users, and tickets. |
| “Hiding passwords is enough.” | PII, business data, indirect IDs, and error payloads are sensitive too. |
| “Structured JSON logging is automatically safe.” | JSON can still serialize entire payloads. |
| “Regex masking emails and phones stops every leak.” | Misses business IDs, encodings, traces, binary payloads, and aliases. |
| “SHA-256 hashing a customer ID makes it anonymous.” | Low-entropy domains can be guessed and hashes remain linkable. |
| “HMACing customer IDs makes them safe metric labels.” | Pseudonyms remain linkable and still explode cardinality. |
| “Masking all but the last few characters makes personal data safe.” | Combining with metadata still enables re-identification. |
| “Non-identifying `JobParameter`s aren't stored in the repository.” | Non-identifying only affects `JobInstance` identity, not persistence. |
| “`ExecutionContext` lives only in RAM.” | It powers checkpoints/restarts and is serialized to the DB. |
| “Partition names are just technical identifiers.” | They can embed customer IDs/paths and become metric tags. |
| “Logging raw exceptions is always safe since it's just stack traces.” | Messages, SQL params, and HTTP bodies often ride inside exceptions. |
| “MDC clears and propagates cleanly across threads by itself.” | Thread reuse and propagation risk cross-task leaks. |
| “Turning off JDBC `DEBUG` is enough.” | APM agents, drivers, proxies, and DB logs can still capture values. |
| “1% sampling makes the data safe.” | The sampled 1% still leaks raw PII. |
| “Collector redaction is enough; apps can log anything.” | Local log files and other agents can store payloads before the collector. |
| “DLQs are purely technical, holding no business data.” | They normally hold full message payloads. |
| “Actuator auto-sanitization protects `heapdump` too.” | Heap dumps capture live objects in memory. |
| “A trace ID grants access to business records.” | It is only a reference; authorization must be enforced separately. |
| “Renaming a raw account ID field makes it safe.” | Sensitivity follows the value, not the field name. |
| “Metrics are just numbers so they can't leak business data.” | Values/tags on tiny cohorts can expose sensitive figures. |
| “Job `COMPLETED` proves zero data leaks.” | Batch correctness and privacy are independent properties. |
| “Without logging payloads, debugging errors is impossible.” | Safe taxonomies, counts, traces, references, and audit services enable triage. |
| “Deleting central logs closes the incident.” | Backups, agents, tickets, DLQs, and exports may still hold copies. |

## 28. Self-Check Questions

**Q1.** A `JobParameter` holds `customerEmail` with `identifying=false`. Can that email still be persisted into `JobRepository`?

*Hint:* Yes. `identifying=false` only affects how `JobInstance` identity is computed—it is **not** a security control.

**Q2.** A `StepExecution.stepName` is `paymentWorker:account-9876`. Even if logs never print items, where else can that leak?

*Hint:* `BATCH_STEP_EXECUTION` metadata, built-in step metric tags, logs/traces, and dashboards.

**Q3.** Is using `SHA-256(phone)` as a metric label completely safe?

*Hint:* No. Phone domains are guessable, hashes remain linkable, and time series scale with user count.

**Q4.** A worker calls `log.error("...", exception)` when the exception message contains SQL bind values. What is the risk?

*Hint:* Logs capture user data even though application code never passed `item` directly to the logger. Audit exception messages and instrumentation.

**Q5.** A log collector uses regex to mask emails. Why must you still test APM traces and DLQs?

*Hint:* Log collectors guard only one output path; traces and broker messages are separate systems that can still retain raw payloads.

**Q6.** Why does MDC inside a thread pool require cleanup?

*Hint:* Threads are reused; stale context can leak into another job/tenant and corrupt correlation.

**Q7.** After removing payload logging, how do you investigate a bad item while protecting data?

*Hint:* Emit a safe error category/rule code + opaque reference; authorized staff look up the record through a protected business audit/quarantine service.

**Q8.** Spring Batch metrics show a worker finished, while a DLQ still holds raw failed items. Can we declare the system “leak-free”?

*Hint:* No. DLQs contain business data and require ACLs, encryption, retention, audits, and isolation from general observability.

**Q9.** If an API token is found in logs, is fixing the logger and deleting the log entry enough?

*Hint:* No. Revoke/rotate the secret, locate all copies/exports, check access logs, and follow incident response procedures.

## 29. Production Readiness Checklist

- [ ] Data classification defined for PII, financial/business secrets, credentials, and indirect identifiers.
- [ ] Data-flow diagram mapped from sources through reader/processor/writer to logs, metrics, traces, `JobRepository`, and brokers.
- [ ] Telemetry events enforce **allowlisted fields**, never auto-serializing `Item`/DTOs.
- [ ] Zero raw `JobParameters`, `ExecutionContext`, `StepExecution.toString()`, or full exception messages logged.
- [ ] `JobParameters` exclude secrets, raw PII, and payloads, carrying only safe snapshot/reference IDs.
- [ ] `ExecutionContext` stores only necessary checkpoint/manifest/range metadata, never business records.
- [ ] Partition/step names exclude customer/tenant identities and sensitive file paths.
- [ ] `StepExecutionListener`/loggers emit safe error categories, counts, durations, and statuses.
- [ ] MDC fields are allowlisted, scoped-cleaned, and follow thread-propagation policies.
- [ ] Zero business data, per-user HMACs, or high-cardinality IDs in metric labels.
- [ ] Metric **values** audited against small-cohort inference risks.
- [ ] Spring Batch 5.x/6.x instrumentation verified for exact version and emitted tags.
- [ ] SQL/JDBC/ORM/driver/APM parameter capture audited and tested.
- [ ] HTTP client/server logging omits `Authorization`, query secrets, and request/response bodies by default.
- [ ] Trace attributes/baggage/exception events obey scrub/allowlist policies; sampling never substitutes for redaction.
- [ ] Broker requests/replies/headers/DLQs enforce access control, encryption, and retention.
- [ ] Collector redaction never acts as the sole gate; app-side logging is controlled directly.
- [ ] Actuator endpoints expose the minimum set with authn/authz and access tests.
- [ ] `/env`/`/configprops` block unsanitized values; `/heapdump`/`/logfile` are locked down.
- [ ] Central logs/traces/metrics, support tickets, and alert exports enforce RBAC and access auditing.
- [ ] Authorized business audit lookup workflow exists without treating trace IDs as credentials.
- [ ] HMAC/pseudonymization, if used, includes secret storage, key rotation, and threat modeling.
- [ ] Retention, encryption, backups, and data residency satisfy governing policies.
- [ ] Synthetic canary tests cover normal, validation, SQL, HTTP, remote, retry, and restart paths.
- [ ] Canary scans inspect logs, traces, metric labels, Actuator, alerts, and test `JobRepository` DBs.
- [ ] Worker crashes after commit and lost replies tested **without** leaking payloads in debug logs.
- [ ] MDC/thread reuse, message header mapping, DLQ/quarantine, and collector fallback tested.
- [ ] Incident runbooks cover secret revocation/rotation, scoping exports/backups, and remediation verification.
- [ ] Code review / CI guards block logging DTOs or raw exceptions against policy.
- [ ] Even after trimming telemetry data, runtime metrics, queue age, retries, statuses, and business reconciliation remain intact.
- [ ] Never claim data is “anonymous” merely because direct fields were masked or hashed.
- [ ] Re-audit scheduled whenever upgrading Spring Batch, Spring Boot, Micrometer, OTel agents, or JDBC/broker adapters.

## References

- [Spring Batch — Monitoring and Metrics 5.2](https://docs.spring.io/spring-batch/reference/5.2/monitoring-and-metrics.html): built-in Micrometer timers and tags; controlling job/step names.
- [Spring Batch 6.x — Micrometer Support](https://docs.spring.io/spring-batch/reference/spring-batch-observability/micrometer.html): `ObservationRegistry`, Micrometer, and version differences.
- [Spring Batch — Domain Language of Batch](https://docs.spring.io/spring-batch/reference/domain.html): `JobInstance`, `JobExecution`, `StepExecution`, `JobParameters`, and `ExecutionContext`.
- [Spring Batch — Configuring a JobRepository](https://docs.spring.io/spring-batch/reference/job/configuring-repository.html): metadata database and persistence.
- [Spring Batch — Database Schema Appendix](https://docs.spring.io/spring-batch/reference/schema-appendix.html): information stored in `BATCH_*` tables.
- [Spring Batch — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): manager/worker, partitioning, concurrency, and distributed flows.
- [Spring Batch Integration — Externalizing Batch Process Execution](https://docs.spring.io/spring-batch/reference/spring-batch-integration/externalizing-execution.html): remote chunk request/reply and message transport.
- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): exposure, security, and sanitization for `/env`/`/configprops` and sensitive endpoints.
- [Spring Boot — Logging](https://docs.spring.io/spring-boot/reference/features/logging.html): logging configuration and structured output.
- [SLF4J — MDC API](https://www.slf4j.org/api/org/slf4j/MDC.html): thread-bound context and lifecycle.
- [Micrometer — Meters and Tags](https://docs.micrometer.io/micrometer/reference/concepts/meters.html): meter identity and dimension tags.
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation/introduction.html): telemetry observations and key-value conventions.
- [OpenTelemetry — Semantic Conventions](https://opentelemetry.io/docs/concepts/semantic-conventions/): consistent attributes across logs/metrics/traces; watch out for sensitive attributes.
- [OpenTelemetry — Handling Sensitive Data](https://opentelemetry.io/docs/security/handling-sensitive-data/): guidance on minimizing and protecting sensitive data in telemetry.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): data minimization, sanitization, and log security.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): managing and rotating secrets.
- [Prometheus — Naming and Labels](https://prometheus.io/docs/practices/naming/): metric labels and cardinality.
- [NIST SP 800-122](https://csrc.nist.gov/pubs/sp/800/122/final): guide to protecting the confidentiality of PII.

**Key takeaway:** **Observability must show what the job is doing, where it is slow, why it failed, and whether restarts behaved properly—without copying sensitive business data into telemetry**. In Spring Batch scaling, combine **source-side field allowlists, minimal `JobParameters`/`ExecutionContext`, opaque partition names, low-cardinality metric labels, payload-free traces/logs, collector-side redaction as backup, and RBAC-protected audit stores**. Test across **success paths, failures, retries, lost replies, worker crashes, and exports** so your pipeline is both observable and data-safe.
