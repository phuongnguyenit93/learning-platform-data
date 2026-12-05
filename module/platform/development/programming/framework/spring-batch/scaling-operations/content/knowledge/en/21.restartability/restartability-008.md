# Avoiding Unintended New JobInstances in Spring Batch

## Lesson Objectives

In the **Restartability** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, a dangerous operational failure does not always come from a reader or writer. Sometimes a job finishes technically cleanly, yet **accidentally creates a new `JobInstance`** when it should have **restarted the old `JobInstance`**. Consequences can include re-reading millions of records from scratch, losing checkpoint recovery, writing duplicate business effects, or generating two reports for the same reconciliation period.

This lesson focuses on **keeping a logical unit of work's identity stable**, especially when jobs are triggered by schedulers, REST APIs, CI/CD, Kubernetes CronJobs, or distributed orchestrators.

After this lesson, you will be able to:

- State the exact rule defining `JobInstance` from **job name** and **identifying `JobParameters`**.
- Distinguish **new instance**, **restart**, **new execution**, **item retry**, and **business reprocess**.
- Avoid random or time-dependent parameters like `UUID.randomUUID()`, `System.currentTimeMillis()`, or `run.id` drifting identity.
- Standardize business dates, timezones, tenants, snapshots, data types, and `identifying` flags across every launch path.
- Use `JobLauncher`, `JobOperator.restart`, and `JobOperator.startNextInstance` for their intended purposes.
- Test that two requests for the same unit of work resolve to **one JobInstance**, while restarts create **different JobExecutions**.
- Design intentional reprocessing of already-completed runs without corrupting checkpoints or duplicating data.
- Handle scheduler collisions, concurrent runs, in-flight workers, and anomalous metadata without manually editing `JobRepository`.

> **Version:** Illustrative code uses Spring Batch **5.2.x**, Java 17+, and Spring Framework 6.x. Some APIs differ in Spring Batch 6.x; verify against your target version. The assigned `SPECIAL_NOTE` for this lesson is empty, so no extra side requirements outside the topic are added.

## 1. Fundamental Rule: A JobInstance Is Not a Launch

A `Job` is the pipeline **definition**. A `JobInstance` is a **logical processing run** of that pipeline; a `JobExecution` is a **single execution attempt** of that JobInstance.

```text
JobInstance identity
    = Job name + set of identifying JobParameters

One JobInstance
    -> First JobExecution: FAILED
    -> Restart JobExecution: COMPLETED
```

Example unit of work: summarizing transactions for tenant `retail` on `2026-11-25` over snapshot `s-20261125-v1` using rule set `r1`.

```mermaid
flowchart TB
    J["Job definition: settlementJob"] --> I["JobInstance A<br/>tenant=retail, date=2026-11-25<br/>snapshot=s-20261125-v1, rules=r1"]
    I --> E1["JobExecution #100: FAILED"]
    I --> E2["JobExecution #101: COMPLETED"]
    E1 --> C["Step checkpoint: some chunks already committed"]
    C -. "resumes same instance" .-> E2
    J --> I2["JobInstance B<br/>tenant=retail, date=2026-11-25<br/>snapshot=s-20261125-v2, rules=r1"]
    I2 --> E3["JobExecution #200: different logical run"]
```

When `E1` fails, the right continuation is typically **a new JobExecution for JobInstance A**, not creating JobInstance C with a fresh timestamp. Choosing a **new JobInstance** tells the framework it is a different unit of work, so it **will not reuse the old JobInstance's checkpoints**.

> **Important:** Spring Batch does not inherently know whether "this snapshot and that snapshot truly hold the same data." Readers and the application must enforce business constraints. The repository enforces identity strictly from the supplied **identifying parameters**.

### Easily Confused Terms

| Term | Impact on JobInstance | Example |
| --- | --- | --- |
| **Restart** | Keeps **old JobInstance**, creates new `JobExecution` | `FAILED` job resumes from saved checkpoint |
| **Rerun/Reprocess** | Usually creates an **intentional new JobInstance** | Rerunning a prior date with a new snapshot/rules version |
| **In-step retry** | Remains within current JobExecution | Retrying a chunk after a deadlock |
| **Broker redelivery** | Does not auto-create JobExecution or JobInstance | Remote worker receives a request again |
| **New scheduled run** | A new JobInstance if identifying keys are new | Running next date `2026-11-26` |

## 2. Example: Changing Even One Parameter Shifts Identity

Suppose the same `Job name = settlementJob` and the following parameters:

| Launch | businessDate | tenantId | snapshotId | traceId | JobInstance |
| --- | --- | --- | --- | --- | --- |
| A | 2026-11-25 | retail | s1 | req-1 | Instance A |
| B | 2026-11-25 | retail | s1 | req-2 | **Still A**, if traceId is non-identifying |
| C | 2026-11-25 | retail | s2 | req-3 | **New instance**, snapshotId is identifying |
| D | 2026-11-26 | retail | s1 | req-4 | **New instance**, businessDate is identifying |
| E | 2026-11-25 | retail | s1 | req-5 + a new `run.id` | **New instance** if `run.id` is identifying |
| F | 2026-11-25 | retail | s1 | req-6 + a new identifying timestamp | **New instance** |

Assume `businessDate`, `tenantId`, and `snapshotId` are **identifying** with consistent data types. The table illustrates identity relationships only, not proof that those snapshots exist or are business-valid.

A **non-identifying** parameter is still passed into the JobExecution for steps to read; it simply **does not participate in JobInstance identity**. Therefore, never hide a parameter affecting data or logic as non-identifying and allow it to vary arbitrarily on restart.

### Default `identifying` Flag Is `true`

```java
new JobParametersBuilder()
        .addString("businessDate", "2026-11-25")  // identifying=true
        .addString("traceId", "request-1")         // also identifying=true!
        .toJobParameters();
```

Writing it this way **accidentally makes `traceId` part of identity**. Each request with a different ID creates a new JobInstance even while processing the same date.

Write it explicitly:

```java
new JobParametersBuilder()
        .addString("businessDate", "2026-11-25", true)
        .addString("tenantId", "retail", true)
        .addString("snapshotId", "s1", true)
        .addString("rulesVersion", "r1", true)
        .addString("traceId", "request-1", false)
        .toJobParameters();
```

**Not only must values match—parameter names, types, and identifying flags must match** across every entry point (scheduler, REST, CLI, tests). The repository computes identity from the parameter set and its type metadata.

## 3. Six Sources of Unintended New JobInstances

### 3.1. Timestamps or UUIDs Added to Parameters on Every Launch

```java
// Anti-pattern: every request retry creates a new JobInstance.
JobParameters params = new JobParametersBuilder()
        .addString("businessDate", businessDate)
        .addLong("timestamp", System.currentTimeMillis())
        .addString("requestId", UUID.randomUUID().toString())
        .toJobParameters();

jobLauncher.run(settlementJob, params);
```

Overloads omitting the boolean default to identifying. A new timestamp alone changes identity, causing Spring Batch **to ignore the failed instance's checkpoints**.

**Fix:** Remove unnecessary random parameters; if meant solely for tracing, mark non-identifying. Even better, carry attempt correlation in logging/tracing layers rather than mutating JobParameters across restarts.

```java
JobParameters params = new JobParametersBuilder()
        .addString("businessDate", businessDate, true)
        .addString("snapshotId", snapshotId, true)
        .addString("traceId", traceId, false)
        .toJobParameters();
```

### 3.2. Misusing `RunIdIncrementer` or `startNextInstance`

`RunIdIncrementer` generates a fresh `run.id` value, normally **identifying**.

```java
@Bean
Job settlementJob(JobRepository repo, Step settlementStep) {
    return new JobBuilder("settlementJob", repo)
            .incrementer(new RunIdIncrementer())
            .start(settlementStep)
            .build();
}
```

Merely declaring an incrementer **does not automatically** generate a new `run.id` every time `jobLauncher.run(job, params)` is called. The incrementer is used by orchestration flows requesting **the next instance**, e.g.:

```java
// Use when you want a NEW JobInstance, not to resume a FAILED instance.
Long newExecutionId =
        jobOperator.startNextInstance("settlementJob");
```

Per Spring Batch 5.2 docs, `startNextInstance` intentionally **launches the next instance even if the previous instance is `FAILED`**. Never replace `restart(failedExecutionId)` with `startNextInstance(jobName)` just to bypass restart exceptions.

### 3.3. Computing `now()` at Retry Time Instead of Using the Locked Business Date

```java
// Anti-pattern: incident at 23:59, retry after 00:00 processes a different day.
String date = LocalDate.now().toString();
```

`LocalDate.now()` uses the machine's clock/timezone; managers in two zones or a retry spanning midnight can yield different `businessDate` values. For business-date batches, **`businessDate` is an input of the unit of work**, not the timestamp when the request happens to execute.

**Fix:** Have the scheduler or business layer determine `businessDate` once in the designated timezone, persist it with the snapshot/work order, and pass that exact value on restart. Inject a `Clock` for date-boundary tests.

```java
ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");

// Use when creating a NEW scheduled cycle, not to recompute the cycle on restart.
LocalDate businessDate = LocalDate.now(businessZone).minusDays(1);
String canonicalBusinessDate = businessDate.toString(); // ISO yyyy-MM-dd

// On retry/restart: retrieve canonicalBusinessDate saved when the work order was created.
```

Using `minusDays(1)` here is only an **example** of a prior-day schedule, not a universal rule for every business. If holiday calendars, cut-offs, or special accounting cycles apply, `businessDate` must follow that policy.

### 3.4. Same Meaning, Different Representation, Type, or Key Name

The following values **must not** be assumed to share the same identity:

```text
businessDate=2026-11-25,java.lang.String,true
businessDate=2026-11-25,java.time.LocalDate,true

businessDate=2026-11-25
businessDate=2026/11/25
businessDate=2026-11-25T00:00:00

tenantId=retail
tenantId=Retail
tenantId=retail<space>

snapshotId=s1
sourceSnapshot=s1
```

In Spring Batch 5.x, JobParameters carry type metadata; passing `String` from one entry point and `LocalDate` from another does not guarantee identical identity. Likewise, whitespace, casing, encoding, or key names can yield different job keys.

**Recommendation:** Define a **canonical parameter schema** specifying **names**, **types**, **formats**, **identifying flags**, and **normalization rules**; have every caller share one factory/parser. Do not arbitrarily normalize business keys if the domain distinguishes case or whitespace.

### 3.5. Renaming a Job During Deployment

```java
// Before upgrade
new JobBuilder("settlementJob", jobRepository);

// After upgrade (renamed without a migration plan)
new JobBuilder("settlementJobV2", jobRepository);
```

The `Job` name is part of identity. Even if all parameters stay identical, `settlementJobV2` is treated as a different job and **does not continue `settlementJob`'s history**.

Keep the logical name stable across checkpoint-compatible implementation changes. For incompatible pipeline changes, treat it as a **governed versioned migration/reprocess** rather than silently renaming so "the job can run."

### 3.6. Omitting or Altering Identifying Parameters

If `snapshotId` is identifying yet callers sometimes omit it, apply a different default, or mark it non-identifying, two launches lose matching identity. Conversely, turning a key business parameter non-identifying can cause **two distinct datasets to collide into one JobInstance**.

You must guard not only against "creating too many instances," but also against **merging two distinct units of work into one instance**. Both break restart correctness.

## 4. Designing a Business-Aligned Parameter Contract

A transparent contract for `settlementJob`:

| Name | Type | Identifying | Source | Required |
| --- | --- | --- | --- | --- |
| `tenantId` | String normalized per tenant rules | **true** | Work order | Yes |
| `businessDate` | String ISO `yyyy-MM-dd` | **true** | Business calendar | Yes |
| `snapshotId` | String immutable data version ID | **true** | Snapshot registry | Yes |
| `rulesVersion` | String transform version | **true** | Pipeline release/work order | Yes |
| `traceId` | String | **false** | HTTP/scheduler request | No |
| `operator` | String | **false** | Operational audit | No |
| `debug` changing business output | Arbitrary variation disallowed | Redesign | Policy | Avoid |

There is no need to cram `runKey` into identifying parameters if it can be **deterministically derived** from the fields above. Too many redundant identifying fields increase the chance of one drifting field creating a new instance.

Example business-layer run key derived from canonical identity:

```text
runKey =
  tenantId + ":" + businessDate + ":" + snapshotId + ":" + rulesVersion

retail:2026-11-25:s-20261125-v1:r1
```

Real formats must prevent collisions/escaping issues and respect DB column lengths; if hashing, store canonical fields alongside for auditability. Output `runKey` must stay constant **across all JobExecutions of the same JobInstance**.

### Canonicalization Rules

1. `businessDate` uses `LocalDate.parse(raw)` then `toString()` for fixed ISO output.
2. `tenantId` comes from a defined registry (e.g., canonical lowercase per contract), not an arbitrary display name.
3. `snapshotId` is an assigned immutable ID, never replaced by a temporary file path or per-request timestamp ID.
4. `rulesVersion` is locked when the work order is created, not resolved as "latest rules" at restart time.
5. `traceId` and request metadata serve observability only; they must never govern reader queries, business transforms, or idempotency.
6. Never switch types from `String` to `LocalDate`/`Long` across entry points while expecting to match existing JobInstances.

## 5. Java: A Shared Canonical Parameter Factory

Build a canonical factory in the application. This example assumes tenant IDs only allow lowercase ASCII letters, digits, `-`, and `_` per business policy. If your domain allows other characters, adjust validation **consistently across all callers**.

```java
public final class SettlementJobParametersFactory {

    private SettlementJobParametersFactory() {}

    public static JobParameters create(
            String rawTenant,
            String rawBusinessDate,
            String rawSnapshotId,
            String rulesVersion,
            String traceId) {

        String tenant = Objects.requireNonNull(rawTenant)
                .trim().toLowerCase(Locale.ROOT);

        if (!tenant.matches("[a-z0-9_-]+")) {
            throw new IllegalArgumentException("Invalid tenantId");
        }

        String date = LocalDate.parse(
                Objects.requireNonNull(rawBusinessDate)).toString();

        String snapshot = Objects.requireNonNull(rawSnapshotId).trim();
        String rules = Objects.requireNonNull(rulesVersion).trim();

        if (snapshot.isEmpty() || rules.isEmpty()) {
            throw new IllegalArgumentException(
                    "snapshotId/rulesVersion are required");
        }

        JobParametersBuilder builder = new JobParametersBuilder()
                .addString("tenantId", tenant, true)
                .addString("businessDate", date, true)
                .addString("snapshotId", snapshot, true)
                .addString("rulesVersion", rules, true);

        if (traceId != null && !traceId.isBlank()) {
            builder.addString("traceId", traceId, false);
        }

        return builder.toJobParameters();
    }
}
```

All entry points call the **shared** `SettlementJobParametersFactory.create(...)`. Never construct parameters separately with three different `JobParametersBuilder` calls in scheduler, REST controller, and tests hoping they match.

**Note:** `trim()`/`toLowerCase()` is valid only when the tenant registry defines it so. If `TENANT_A` and `tenant_a` are distinct entities, normalizing them together **wrongly merges JobInstances**. Align business identity before designing canonicalization.

### Separating New Scheduling from Resuming

```text
New work order:
  determine tenant/date/snapshot/rulesVersion
  -> persist canonical identity in orchestration table
  -> build JobParameters and launch once

Restart:
  fetch FAILED JobInstance/JobExecution from JobRepository
  -> restore the exact saved identity
  -> JobOperator.restart(failedJobExecutionId)
  -> never call now()/random()/incrementer to alter identity
```

## 6. Blocking Bad Parameters with `JobParametersValidator`

Spring Batch 5.2's `DefaultJobParametersValidator` checks required/optional key lists. However, to **validate identifying flags, types, formats, and cross-key rules**, write a custom `JobParametersValidator`.

### Schema-Based Validator Example

```java
@Bean("settlementParametersValidator")
JobParametersValidator settlementParametersValidator() {
    Set<String> required = Set.of(
            "tenantId", "businessDate", "snapshotId", "rulesVersion");

    return params -> {
        if (params == null) {
            throw new JobParametersInvalidException(
                    "Missing JobParameters");
        }

        for (String key : required) {
            JobParameter<?> parameter = params.getParameter(key);

            if (parameter == null
                    || !parameter.isIdentifying()
                    || !String.class.equals(parameter.getType())
                    || ((String) parameter.getValue()).isBlank()) {
                throw new JobParametersInvalidException(
                        "Invalid identifying String parameter: " + key);
            }
        }

        JobParameter<?> trace = params.getParameter("traceId");
        if (trace != null
                && (trace.isIdentifying()
                    || !String.class.equals(trace.getType()))) {
            throw new JobParametersInvalidException(
                    "traceId must be a non-identifying String");
        }

        String date = params.getString("businessDate");
        try {
            if (!LocalDate.parse(date).toString().equals(date)) {
                throw new IllegalArgumentException("Non-canonical date");
            }
        } catch (RuntimeException ex) {
            throw new JobParametersInvalidException(
                    "businessDate must be canonical ISO yyyy-MM-dd");
        }

        if (!params.getString("tenantId")
                .matches("[a-z0-9_-]+")) {
            throw new JobParametersInvalidException(
                    "Non-canonical tenantId");
        }

        Set<String> allowed = new HashSet<>(required);
        allowed.add("traceId");

        for (String key : params.getParameters().keySet()) {
            if (!allowed.contains(key)) {
                throw new JobParametersInvalidException(
                        "Unexpected parameter: " + key);
            }
        }
    };
}
```

Attach the validator to the job definition:

```java
@Bean("settlementJob")
Job settlementJob(
        JobRepository jobRepository,
        @Qualifier("settlementStep") Step settlementStep,
        @Qualifier("settlementParametersValidator")
        JobParametersValidator validator) {

    return new JobBuilder("settlementJob", jobRepository)
            .validator(validator)
            .start(settlementStep)
            .build();
}
```

The validator rejects bad parameters **before business processing**, yet **does not replace** the scheduler choosing the right work order or destination reconciliation. If adding a new parameter in a future release, plan backward compatibility for `FAILED` JobInstances awaiting restart.

> **Note on type checks:** This example deliberately uses `String` for all identity fields for uniform consistency. Spring Batch 5.2 also supports other types including `LocalDate`; any type works as long as all entry points and historical data share the contract. Never arbitrarily change a key's type for an unfinished JobInstance.

## 7. Choosing the Right API: Launch, Restart, or Next Instance?

### 7.1. `JobLauncher.run(job, params)`

```java
JobParameters params = SettlementJobParametersFactory.create(
        "retail",
        "2026-11-25",
        "s-20261125-v1",
        "r1",
        "request-01");

JobExecution execution =
        jobLauncher.run(settlementJob, params);
```

Typical behavior:

- If identity does not exist yet: creates a **new JobInstance** and **first JobExecution**.
- If identity exists, previous run is `FAILED`/`STOPPED`, and job qualifies: creates a **new JobExecution for the same JobInstance**.
- If instance is already `COMPLETED`: throws `JobInstanceAlreadyCompleteException`.
- If instance has a running execution: rejects concurrent launch per repository rules.
- If job is non-restartable or context invalid: throws the corresponding error.

**Key point:** `JobLauncher.run` **does not automatically create a new instance on every call**, provided you pass **the exact same identifying parameters** and job name.

### 7.2. `JobOperator.restart(failedExecutionId)`

When operating on a specific failed or stopped execution:

```java
// failedExecutionId is the JobExecution ID, NOT JobInstance ID.
Long resumedExecutionId =
        jobOperator.restart(failedExecutionId);
```

This is the right API for a **resume request** because it explicitly targets the execution/instance to recover. Never reconstruct parameters from current wall-clock time to launch. Verify the execution is restartable and old workers have safely stopped.

### 7.3. `JobOperator.startNextInstance(jobName)`

```java
// Creates the next JobInstance via the Job's JobParametersIncrementer.
Long newExecutionId =
        jobOperator.startNextInstance("settlementJob");
```

This is an intentional **new-instance operation**. Spring Batch can launch the next instance **even if the prior instance is still `FAILED`**. Use it for new scheduled cycles or intentional reprocesses—never as a "Retry failed job" button.

### 7.4. `JobOperator.start(jobName, Properties)`

The `start` API in Spring Batch 5.2 is designed to start **a new instance with the specified parameter set**; it can reject calls when an instance with that identity already exists. Therefore, never treat `JobOperator.start(...)` as a direct drop-in replacement for `JobOperator.restart(...)`.

### Operation Decision Table

| Goal | Suitable API / Flow | What Must Stay Constant |
| --- | --- | --- |
| New scheduled cycle, unseen identity | `JobLauncher.run` or new-instance operation per policy | Canonical parameters of the new work order |
| Recovering a `FAILED`/`STOPPED` JobExecution | **`JobOperator.restart(executionId)`** or `JobLauncher.run` with same identity when eligible | Job name, identifying parameters, snapshot, rules version |
| Rerunning an already-`COMPLETED` job? | Not a restart; requires **intentional reprocess** | New version and output isolation |
| Opening next run cycle with incrementer | `startNextInstance` if incrementer matches business model | Never confuse with failure repair |
| Item/chunk retry | Step fault-tolerance policy | Creates no new JobInstance |
| Remote worker broker redelivery | Transport mechanics + idempotency | Stable business item keys |

## 8. Real-World Scenario: Job `FAILED` Across Midnight

Job `settlementJob` processes day D. The scheduler passes `businessDate=2026-11-25`, `snapshotId=s-20261125-v1`. After four million items, the manager fails near midnight.

**Wrong approach:**

```java
// HTTP "retry" endpoint recomputes input business date from current time.
String nextDate = LocalDate.now().minusDays(1).toString();

JobParameters params = new JobParametersBuilder()
        .addString("businessDate", nextDate)
        .addLong("run.id", System.currentTimeMillis())
        .toJobParameters();

jobLauncher.run(settlementJob, params);
```

The date may flip; `run.id` definitely differs, so the job starts a **new instance**, reading from scratch while the previous run already partially committed data.

**Right approach:**

1. Scheduler persists `workOrderId` pointing to **canonical identity** and the failed `JobExecutionId`.
2. Retry endpoint checks authorization, JobRepository status, and data source state.
3. Confirm old manager/workers are no longer writing to the same run key.
4. Call `jobOperator.restart(failedExecutionId)`; never generate `run.id` or recompute `businessDate`.
5. Verify committed output by business key and snapshot after the job completes.

### Illustrative Work Order Table

```sql
CREATE TABLE batch_work_order (
    work_order_id   varchar(100) PRIMARY KEY,
    job_name        varchar(100) NOT NULL,
    tenant_id       varchar(100) NOT NULL,
    business_date   date NOT NULL,
    snapshot_id     varchar(100) NOT NULL,
    rules_version   varchar(40) NOT NULL,
    run_key         varchar(300) NOT NULL UNIQUE,
    created_at      timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

This is an **illustrative application table**, not a default Spring Batch table. One work order identifies a logical unit of processing and can link to multiple `JobExecutionId` entries in a separate audit table. When multiple reprocess versions are needed, `run_key` must distinguish valid versions and never embed attempt IDs.

## 9. Consequences of an Unintended New Instance

Four major impacts:

### 9.1. Loss of Old Checkpoints

JobInstance A's `StepExecutionContext` does not apply to JobInstance B. B's reader starts over from the beginning, even if A already committed most of the data.

### 9.2. Duplicate Writes or Overwrites

If the writer keys on `(runKey, paymentId)` and `runKey` also gets regenerated, the same payment may be recorded as **two logical runs**. If the writer keys only on `paymentId` and upserts, the new run may overwrite old output. Which behavior is right must be decided at the business layer.

### 9.3. Overlapping Execution While Old Workers Are Still Running

Especially in remote partitioning/remote chunking, an old manager may have `FAILED` or timed out while workers are still processing. Spawning a new JobInstance lets both instances write to the same data slice concurrently. `JobRepository` prevents some concurrent runs of **the same JobInstance**, not two instances with distinct identities targeting the same business output.

### 9.4. Skewed Reporting and SLAs

Counts of new JobInstances, throughput, and commits inflate even though no new unit of business work occurred. Counting only `COMPLETED` JobExecutions can hide duplicated work, lost data, or multiple downstream publications.

## 10. How to Rerun Data That Is Already `COMPLETED`?

An already-`COMPLETED` JobInstance normally cannot be relaunched with the same identifying parameters. That is an **important safeguard**, not a bug to bypass with random timestamps.

If data must be corrected or recomputed under new rules, follow an **intentional reprocess** workflow:

1. Identify the reason: new snapshot, business correction, new `rulesVersion`, or backfill.
2. Record a new work order with **explicit version/identity**; never just append an arbitrary timestamp.
3. Choose an output strategy: stage into a new namespace keyed by `runKey`, diff against the old version, then publish via version pointers or proper transactions/locks.
4. Retain the old version for audit/rollback if needed.
5. Once the new version passes validation, flip active status atomically/via compare-and-swap on version.
6. Never wipe JobRepository or mutate a `COMPLETED` instance's status to force a run.

Example:

```text
Instance A: settlementJob
  tenantId=retail
  businessDate=2026-11-25
  snapshotId=s-v1
  rulesVersion=r1

Instance B: settlementJob
  tenantId=retail
  businessDate=2026-11-25
  snapshotId=s-v2
  rulesVersion=r2
```

Both instances are valid when they genuinely represent **two distinct processing versions**. Define which version is authorized to publish to end users; never let two jobs directly update a live `current_settlement` table without a version guard.

## 11. JobRepository: Inspecting Instances Before and After Launch

Spring Batch stores metadata in tables such as:

- `BATCH_JOB_INSTANCE`: `JOB_INSTANCE_ID`, `JOB_NAME`, `JOB_KEY`.
- `BATCH_JOB_EXECUTION`: `JOB_EXECUTION_ID`, `JOB_INSTANCE_ID`, `STATUS`, timestamps.
- `BATCH_JOB_EXECUTION_PARAMS`: `PARAMETER_NAME`, `PARAMETER_TYPE`, `PARAMETER_VALUE`, `IDENTIFYING` (Spring Batch 5.x schema).
- `BATCH_STEP_EXECUTION` and `BATCH_STEP_EXECUTION_CONTEXT`: status/checkpoint per step.

### Verifying How Many Instances Were Created

```sql
SELECT ji.JOB_NAME,
       COUNT(*) AS instance_count
FROM BATCH_JOB_INSTANCE ji
WHERE ji.JOB_NAME = :jobName
GROUP BY ji.JOB_NAME;
```

This query gives only totals; to detect drift within the same business period, join parameters.

### Comparing Identifying Parameters Across History

```sql
SELECT ji.JOB_INSTANCE_ID,
       je.JOB_EXECUTION_ID,
       je.STATUS,
       p.PARAMETER_NAME,
       p.PARAMETER_TYPE,
       p.PARAMETER_VALUE,
       p.IDENTIFYING
FROM BATCH_JOB_INSTANCE ji
JOIN BATCH_JOB_EXECUTION je
  ON je.JOB_INSTANCE_ID = ji.JOB_INSTANCE_ID
JOIN BATCH_JOB_EXECUTION_PARAMS p
  ON p.JOB_EXECUTION_ID = je.JOB_EXECUTION_ID
WHERE ji.JOB_NAME = :jobName
ORDER BY ji.JOB_INSTANCE_ID,
         je.JOB_EXECUTION_ID,
         p.PARAMETER_NAME;
```

Parameter rows for an instance repeat across multiple JobExecutions; **never count parameter rows as instance counts**. Compare full names, types, values, and identifying flags to catch an accidentally identifying `traceId` or timestamp.

### Same Instance Should Accumulate Multiple JobExecutions on Restart

```sql
SELECT je.JOB_INSTANCE_ID,
       COUNT(*) AS execution_count,
       MIN(je.JOB_EXECUTION_ID) AS first_execution_id,
       MAX(je.JOB_EXECUTION_ID) AS last_execution_id
FROM BATCH_JOB_EXECUTION je
WHERE je.JOB_INSTANCE_ID = :jobInstanceId
GROUP BY je.JOB_INSTANCE_ID;
```

One JobInstance can have multiple attempts; a new `JobExecutionId` **does not prove a new JobInstance was created**. Always check `JOB_INSTANCE_ID`.

### Querying via API Instead of SQL Alone

```java
JobInstance existing =
        jobRepository.getJobInstance(job.getName(), parameters);

JobExecution previous =
        jobRepository.getLastJobExecution(job.getName(), parameters);

if (existing != null) {
    System.out.printf(
            "Existing instance=%d lastStatus=%s%n",
            existing.getInstanceId(),
            previous == null ? "N/A" : previous.getStatus());
}
```

These two APIs support **observability/preflight checks**, not application-level transaction locks. Between checking and launching, another scheduler might create an execution. That is a **TOCTOU race**; continue relying on `JobRepository`/transactions to resolve contention rather than trusting preflight checks to guarantee unique launches.

**Never** edit `JOB_KEY`, `IDENTIFYING`, or delete JobInstance rows via SQL to "get the job to run." Doing so corrupts history and checkpoints.

## 12. Repository Errors Are Control Signals, Not Reasons to Mint a New `runId`

When calling `JobLauncher.run(...)`:

| Error / Status | What to Do | What NOT to Do |
| --- | --- | --- |
| `JobInstanceAlreadyCompleteException` | Confirm period already processed; if reprocess is truly needed, create a new versioned instance | Generate an arbitrary UUID/`run.id` |
| `JobExecutionAlreadyRunningException` | Inspect running execution and duplicate schedulers | Add an identifying timestamp to run concurrently |
| `JobRestartException` | Check restartable policy, state/context, and configuration | Wipe metadata or blindly rewrite params |
| `JobParametersInvalidException` | Fix parameter source to match canonical schema | Remove validator or mark all keys non-identifying |
| Job `FAILED`, eligible for restart | Restart the exact instance | Call `startNextInstance` |
| Stale `STARTED` after JVM crash | Verify manager/workers/in-flight work; run controlled recovery | Guess and update status via SQL |
| Param/type mismatch between scheduler and REST | Standardize factory/parser and check metadata | Assume two JobInstances are one without checking |

If the API responds "already complete," that is duplicate-run protection working as designed. Return an **idempotent result** to the caller (such as reporting period completion with execution history) rather than re-running the batch inside a new instance.

## 13. Schedulers and Concurrency: Preventing Two Threads from Creating Different Identities

### Two Schedulers Triggering the Same Period

A system may run multiple scheduler replicas. Both fire requests for `tenant=retail, date=D, snapshot=s1`. With identical canonical identifying params, `JobRepository` can detect duplicate/running executions for the same JobInstance via transactions/metadata.

However:

- Requests carrying distinct identifying `requestId` values still create **two instances**.
- A pre-check `getJobInstance(...) == null` does not replace repository transactions/uniqueness.
- Multiple instances with distinct identities targeting the same business output can still collide.
- A `FAILED` job whose old remote workers remain in-flight still requires recovery before restarting.

### Recommended Orchestration Model

```mermaid
flowchart TD
    Q["Scheduler / API request"] --> N["Canonicalize business identity"]
    N --> O[("Work order / unique business key")]
    O --> D{"JobInstance exists?"}
    D -->|No| L["Launch with canonical parameters"]
    D -->|FAILED / STOPPED| R["Verify recovery -> restart execution"]
    D -->|STARTED / UNKNOWN| H["Reject overlapping launch, investigate"]
    D -->|COMPLETED| C["Return completed status"]
    L --> J[("JobRepository")]
    R --> J
    J --> V["Reconcile output by runKey"]
```

A work-order table with a business unique key **deduplicates job creation requests**, while JobRepository manages **execution state**. The two layers complement rather than replace each other. If the work-order table and JobRepository use separate transactions, still guard the failure window between enqueueing, launching, and updating status.

### Why Should `traceId` Be Non-Identifying?

Because each HTTP retry can carry a different trace ID while representing **the same unit of work**. If the application needs to track individual attempts, log `requestId`, `JobExecutionId`, and retry reason in a **separate audit/log store** rather than altering identifying JobParameters.

## 14. CLI, Spring Boot, and Converters: Standardizing Parsing

With Spring Batch 5.2's `CommandLineJobRunner` and `DefaultJobParametersConverter`, parameter syntax can look like:

```text
key=value,type,identifying
```

Example argument list for **CommandLineJobRunner**:

```text
tenantId=retail,java.lang.String,true
businessDate=2026-11-25,java.lang.String,true
snapshotId=s-20261125-v1,java.lang.String,true
rulesVersion=r1,java.lang.String,true
traceId=request-42,java.lang.String,false
```

That is the **converter's parameter format**, not a requirement that every Spring Boot CLI/REST endpoint use the exact same string syntax. Boot runners, Spring Batch `CommandLineJobRunner`, Kubernetes arguments, and internal APIs may parse differently; verify the actual converter in use.

If one ingress parses `businessDate` into `LocalDate` while another parses into `String`, identity can diverge even though humans see the same `"2026-11-25"`. Contract tests should cover **every ingress path**.

**Never** copy a Spring Batch 4.x example querying metadata columns `TYPE_CD/DATE_VAL` onto a 5.x schema; Spring Batch 5 changed parameter representation. When upgrading versions, run official schema migrations and verify historical JobInstances remain restartable.

## 15. Automated Testing: Proving No New JobInstance Is Created

### 15.1. Unit Test for Canonicalization and Identifying Flags

```java
@Test
void canonicalRequestsHaveSameIdentifyingParameters() {
    JobParameters a = SettlementJobParametersFactory.create(
            " RETAIL ", "2026-11-25", "s1", "r1", "http-1");

    JobParameters b = SettlementJobParametersFactory.create(
            "retail", "2026-11-25", "s1", "r1", "http-2");

    assertEquals(
            a.getIdentifyingParameters(),
            b.getIdentifyingParameters());

    assertFalse(a.getParameter("traceId").isIdentifying());
    assertFalse(b.getParameter("traceId").isIdentifying());
    assertEquals("retail", a.getString("tenantId"));
}
```

This test verifies normalization and identifying flags only at the **Java layer**; you must also test against real JobRepository metadata. If your API version does not expose `getIdentifyingParameters()` as expected, call `getParameters()` and filter by `JobParameter.isIdentifying()`; check your project's 5.2 Javadocs.

### 15.2. Integration Test: `FAILED` → Restart Uses One Instance

Assuming a Job with a fault-injecting writer throwing once on the second chunk, and a test datasource/JobRepository preserved across both launches:

```java
@Test
void failedLaunchAndRestartUseOneJobInstance() throws Exception {
    JobParameters firstParams = SettlementJobParametersFactory.create(
            "retail", "2026-11-25", "s1", "r1", "request-1");

    JobExecution first =
            jobLauncherTestUtils.launchJob(firstParams);
    assertEquals(BatchStatus.FAILED, first.getStatus());

    JobParameters retryParams = SettlementJobParametersFactory.create(
            "retail", "2026-11-25", "s1", "r1", "request-2");

    JobExecution retry =
            jobLauncherTestUtils.launchJob(retryParams);
    assertEquals(BatchStatus.COMPLETED, retry.getStatus());

    assertNotEquals(first.getId(), retry.getId());
    assertEquals(
            first.getJobInstance().getInstanceId(),
            retry.getJobInstance().getInstanceId());
}
```

This is a **logic skeleton**, omitting `@SpringBatchTest`, DB fixtures, the fail-once writer bean, and transaction/reader test configuration. To run for real, it needs a restartable job with an immutable input snapshot and an error injected before commit. Without the initial failure, `launchJob(retryParams)` would be rejected because the instance is already `COMPLETED`; that is the expected behavior.

### 15.3. Integration Test: `COMPLETED` JobInstance Is Not Re-Run

```java
@Test
void completedInstanceRejectsNewTraceId() throws Exception {
    JobParameters initial = SettlementJobParametersFactory.create(
            "retail", "2026-11-25", "s1", "r1", "trace-a");

    JobExecution completed =
            jobLauncherTestUtils.launchJob(initial);
    assertEquals(BatchStatus.COMPLETED, completed.getStatus());

    JobParameters anotherTrace = SettlementJobParametersFactory.create(
            "retail", "2026-11-25", "s1", "r1", "trace-b");

    assertThrows(
            JobInstanceAlreadyCompleteException.class,
            () -> jobLauncherTestUtils.launchJob(anotherTrace));
}
```

Because `traceId` is non-identifying, changing only it **does not create a new instance**. Isolate JobRepository between test methods via controlled fixtures; **never wipe metadata between the first launch and the retry inside one test**.

### 15.4. Negative Test When an Identifying Timestamp Is Accidentally Added

```java
@Test
void extraIdentifyingTimestampChangesIdentity() {
    JobParameters correct = SettlementJobParametersFactory.create(
            "retail", "2026-11-25", "s1", "r1", "trace-a");

    JobParameters wrong = new JobParametersBuilder(correct)
            .addLong("launchTimestamp", 123456L, true)
            .toJobParameters();

    assertNotEquals(
            correct.getIdentifyingParameters(),
            wrong.getIdentifyingParameters());
}
```

This test is a **negative example**: adding an identifying timestamp alters identity; production factories + validators must block off-schema keys. Never use timestamps "to fix `JobInstanceAlreadyCompleteException`."

### 15.5. Testing Type and Key Variations

| Test Case | Expected Result |
| --- | --- |
| `traceId` A → B and non-identifying | Same identity |
| `snapshotId` s1 → s2 | Intentionally different identity |
| `businessDate` ISO String → typed LocalDate | Detected as schema mismatch, never launched blindly |
| `tenantId` with whitespace/casing per canonical policy | Consistently normalized or rejected |
| Key `businessDate` renamed to `date` | Rejected by validator |
| Missing `rulesVersion` | Rejected by validator |
| Identifying `run.id` or random timestamp appears | Rejected by validator |
| Job name changed `settlementJob` → `settlementJobV2` | Requires migration/reprocess, not treated as restart |
| Two schedulers submit same canonical identity | Single JobInstance; never two legal concurrent executions |
| Process dies between commit and metadata | Restart/reconciliation neither duplicates nor loses business keys |

### 15.6. SQL Asserting JobInstance and JobExecution

```sql
SELECT ji.JOB_INSTANCE_ID,
       COUNT(DISTINCT je.JOB_EXECUTION_ID) AS attempts
FROM BATCH_JOB_INSTANCE ji
JOIN BATCH_JOB_EXECUTION je
  ON je.JOB_INSTANCE_ID = ji.JOB_INSTANCE_ID
WHERE ji.JOB_NAME = 'settlementJob'
  AND ji.JOB_INSTANCE_ID = :expectedJobInstanceId
GROUP BY ji.JOB_INSTANCE_ID;
```

When a restart test succeeds, there is **one `JobInstanceId`** and **at least two attempts** in the prepared `FAILED` → `COMPLETED` case.

## 16. Output Correctness: Look Beyond JobRepository

Even without **creating an unintended new JobInstance**, retries/restarts can replay items because checkpoints and transactions are not completely atomic with external sinks.

Suppose the output table uses unique key `(run_key, payment_id)`:

```sql
CREATE TABLE processed_payment (
    run_key      varchar(300) NOT NULL,
    payment_id   bigint NOT NULL,
    currency     varchar(3) NOT NULL,
    net_amount   numeric(20,2) NOT NULL,
    PRIMARY KEY (run_key, payment_id)
);
```

A PostgreSQL writer can use UPSERT with an appropriate versioning policy. The unique constraint prevents two rows with the same key, yet you must decide how to handle differing payloads across replays: reject mismatches, store versions, or conditionally update.

### Reconciling Missing Input

```sql
SELECT s.payment_id
FROM payment_snapshot s
LEFT JOIN processed_payment p
  ON p.payment_id = s.payment_id
 AND p.run_key = :runKey
WHERE s.snapshot_id = :snapshotId
  AND p.payment_id IS NULL;
```

If business rules require every valid input to produce an output, the result must be **0 rows** after completion. If filtering/skipping exists, add the exact predicates and report excluded items separately.

### Reconciling Versions

```text
JobInstance A -> runKey retail:2026-11-25:s1:r1
JobExecution #1 FAILED
JobExecution #2 COMPLETED

JobInstance B (intentional reprocess)
    -> runKey retail:2026-11-25:s2:r2
```

Same `runKey` across attempts of A; **different `runKey`** when creating B for another snapshot/rules version. Never use `JobExecutionId` as the unique key because it changes across attempts.

## 17. Impact of Multi-Threaded, Partitioned, and Remote Execution

| Model | How JobInstance Is Managed | Risk of Unintended New Instance |
| --- | --- | --- |
| Sequential chunk step | One JobInstance, one StepExecution per step per attempt | Re-reads from start; checkpoints not restored |
| Multi-threaded step | Still one JobInstance/StepExecution; multiple chunk threads | Lost/duplicate work if reader checkpoint is unsafe, compounded by spawning another instance |
| Parallel steps | Multiple distinct StepExecutions sharing one JobInstance | Previously completed flows rerun in the new instance |
| Local partitioning | Manager + child worker StepExecutions inside JobInstance | `COMPLETED` partitions are wasted; entire partitioning restarts |
| Remote partitioning | Distributed StepExecutions with shared metadata | Old workers may still write to the same data slice as the new instance |
| Remote chunking | Manager reader, broker request/reply, worker processor/writer | Old and new requests duplicate items; lost replies don't mean uncommitted |

In **local/remote partitioning**, partition names and bounds must also stay stable across restarts. In **remote chunking**, lost replies can hide worker commits from the manager; per-item idempotency is essential. Preserving the exact JobInstance is **necessary but not sufficient** to guarantee correctness in these models.

## 18. Runbook When Suspecting an Unintended New Instance Was Created

1. **Stop issuing further work:** pause schedulers/retry endpoints so a third instance isn't created; never blindly kill workers mid-commit.
2. **Collect business identity:** job name, tenant, `businessDate`, `snapshotId`, `rulesVersion`, `runKey`; check against work orders.
3. **Query JobRepository:** list `JobInstanceId`s, `JobExecution`s, statuses, and identifying parameters; locate which key drifted.
4. **Identify in-flight work:** check manager, parallel workers, partition handlers, broker, and live DB transactions. `STARTED` may be stale after a crash or reflect a running process.
5. **Reconcile sink:** check committed business keys per `runKey`, files/messages/API side effects, and missing/extra items.
6. **Classify:** can the new instance be retained as a valid reprocess, or is it a duplicate to isolate? Decide explicitly before publishing.
7. **Recover the proper instance:** if the original instance is `FAILED`/`STOPPED` and safe, restart via framework mechanisms without changing identity.
8. **Handle bad outputs:** use versioned staging, verified rollback/compensation, or mark superseded; never indiscriminately delete rows used by another job.
9. **Fix the launcher:** factory/validator/CLI converter, remove random identifying fields, and add negative tests; audit operator actions.
10. **Verify post-fix:** matching `JobInstanceId`, new `JobExecution` on restart, checkpoint reused, output matches snapshot, and no stale messages/workers remain.

**Never** edit `BATCH_JOB_INSTANCE.JOB_KEY` or mutate `BATCH_JOB_EXECUTION.STATUS` via SQL to merge two created instances. Spring Batch does not support merging instances like that; it breaks constraints and checkpoint history.

## 19. Production Checklist

- [ ] Every job has a versioned, reviewed **identifying parameters contract**.
- [ ] `Job.name` stays stable across restart-compatible releases.
- [ ] Identifying values come from a locked **work order/snapshot**, never recomputed from current wall-clock time on retry.
- [ ] No timestamps, UUIDs, traceIds, or attemptIds are identifying unless they truly define a new logical unit of work.
- [ ] `RunIdIncrementer` / `startNextInstance` are used strictly for **new-instance operations**, never for restart recovery.
- [ ] `JobOperator.restart(executionId)` is used for explicit execution recovery alongside verifying old workers stopped.
- [ ] All ingress paths (REST, scheduler, CLI, tests) share one canonical parameter factory, types, and flags.
- [ ] `JobParametersValidator` rejects unknown keys, wrong types, missing snapshots, and improper identifying flags.
- [ ] Non-identifying parameters never alter datasets, rules, or side effects on restart.
- [ ] When a JobInstance is `COMPLETED`, endpoints return status/metadata or require a versioned reprocess—never mint a new run ID to rerun.
- [ ] `JobRepository` uses a persistent DB with transaction isolation/uniqueness blocking concurrent same-instance launches.
- [ ] `JobInstance`, `JobExecution`, and execution context history are retained per retention policy to enable restarts.
- [ ] Business outputs use a stable `runKey` across attempts with per-item/operation idempotency.
- [ ] For partitioning/remote models, verify in-flight workers, partition names, correlation, and committed data before restarting.
- [ ] Tests cover `FAILED` → restart keeping one JobInstance, and `COMPLETED` rejecting launches with different `traceId`.
- [ ] Tests vary types, keys, casing, timezones, and timestamps to catch accidental new instances.
- [ ] Dashboards count new JobInstances per business period and alert when unapproved duplicate instances appear for a period.
- [ ] Runbooks cover source/target reconciliation and versioned reprocessing when data genuinely needs rerunning.

## 20. Self-Check Questions

**1. Why does passing `requestId=UUID` with `addString` and no boolean easily cause bugs?** Because `identifying` defaults to `true`, so every new request ID creates a different JobInstance.

**2. Does `JobLauncher.run(...)` always create a new JobInstance?** No. With the same job name and identifying parameters, if the instance is `FAILED`/`STOPPED` and restartable, it creates a **new JobExecution of the existing instance**.

**3. Does `JobOperator.startNextInstance("settlementJob")` restart a `FAILED` instance?** No. It creates the next instance via the incrementer, even if the previous instance is still `FAILED`.

**4. If only a non-identifying `traceId` changes on retry, does identity change?** No; yet changing non-identifying parameters must still never alter business logic across attempts.

**5. With the same `businessDate="2026-11-25"`, is it safe for one caller to pass `String` and another `LocalDate`?** Never assume equivalence; enforce one typed schema and test actual identity.

**6. Why can renaming a job in a release break restartability of failed jobs?** The job name is part of JobInstance identity; a new name creates a separate metadata namespace that does not inherit old checkpoints.

**7. When a JobInstance is already `COMPLETED` and must be recomputed for new rules, what should you do?** Create an intentional versioned reprocess with output isolation and reconciliation; never add a random identifying timestamp to bypass safeguards.

**8. Are two schedulers sharing the same identity enough to prevent duplicate business effects?** Not enough. The repository guards same-instance launches, yet in-flight workers or instances with different keys targeting the same business sink can still double-write; you need transactions/idempotency and orchestration.

## References

- [Spring Batch 5.2 — The Domain Language of Batch](https://docs.spring.io/spring-batch/reference/5.2/domain.html): `JobInstance`, `JobExecution`, `JobParameters`, and identifying parameters.
- [Spring Batch 5.2 — Advanced Metadata Usage](https://docs.spring.io/spring-batch/reference/5.2/job/advanced-meta-data.html): `JobExplorer`, `JobOperator`, `startNextInstance`, and `JobParametersIncrementer`.
- [Spring Batch 5.2 — Configuring a Job](https://docs.spring.io/spring-batch/reference/5.2/job/configuring.html): `JobBuilder`, `JobParametersValidator`, and restartability.
- [Spring Batch 5.2 — Running a Job](https://docs.spring.io/spring-batch/reference/5.2/job/running.html): launching, restarting, and parameters from entry points.
- [Spring Batch 5.2 API — JobParametersBuilder](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/JobParametersBuilder.html): `addString`/`addLocalDate` and default `identifying=true`.
- [Spring Batch 5.2 API — JobRepository](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/repository/JobRepository.html): `getJobInstance`, `getLastJobExecution`, and uniqueness.
- [Spring Batch 5.2 API — JobOperator](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/launch/JobOperator.html): `restart`, `start`, `startNextInstance`.
- [Spring Batch 5.2 API — DefaultJobParametersConverter](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/converter/DefaultJobParametersConverter.html): `key=value,type,identifying` for `CommandLineJobRunner`.
- [Spring Batch 5.2 — Testing](https://docs.spring.io/spring-batch/reference/5.2/testing.html): `@SpringBatchTest`, `JobLauncherTestUtils`, and restart verification.

**Key takeaway:** To **avoid creating unintended new JobInstances**, treat **job name + identifying JobParameters** as an **immutable business contract** for the lifetime of a unit of work. Never put timestamps, UUIDs, trace IDs, or new `run.id` values into identity when your goal is retry/restart. On failure, **restart the exact JobInstance**; when reprocessing is needed after completion, **intentionally create a new versioned JobInstance**. End-to-end correctness still requires stable snapshots, checkpoints, idempotent writers, and business output reconciliation.
