# ExecutionContext When Upgrading Spring Batch

In a Spring Batch system processing large datasets, `restart` capability depends on reading back the state of the previous run. When upgrading the framework version, changes in how `ExecutionContext` is stored or read can prevent an otherwise stable job from resuming: `ItemReader` fails to restore its position, partitions get re-executed, or `JobRepository` cannot read historical data.

This lesson belongs to the **Version Compatibility** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The goal is to understand `ExecutionContext` changes when upgrading Spring Batch, verify compatibility across parallel/distributed processing components, and establish a migration process with evidence of **restartability, zero data loss, and zero duplicate processing**.

> Scope: focuses on upgrading from Spring Batch 4.x to 5.x and from 5.x to 6.x; actual dependency versions must be checked against the target version's migration guide. Changes to `JobParameters`, metadata schema, and `JobRepository` configuration directly affect restart even though they are outside `ExecutionContext` itself.

## 1. What Does ExecutionContext Store and Why Do Upgrades Affect Restart?

`ExecutionContext` is a key–value map persisted by Spring Batch in `JobRepository` to retain recoverable state. It should not be treated as storage for large business payloads or shared cross-worker memory.

A batch job typically has two kinds of context:

| Type | Attached To | Typically Contains | When Persisted |
| --- | --- | --- | --- |
| **Step ExecutionContext** | A specific `StepExecution` | Cursor, file position, last committed ID, partition data bounds, `ItemStream` state | In a chunk-oriented step, typically updated at commit points |
| **Job ExecutionContext** | A `JobExecution` | Values passed between steps, job-level checkpoints | Typically saved between step executions |

With `ItemStream`, the typical sequence is:

```text
Job start / restart
        |
        v
ItemStream.open(stepExecutionContext)
        |
        v
Read -> Process -> Write a chunk
        |
        v
ItemStream.update(stepExecutionContext)
        |
        v
Save context / commit chunk
        |
        +---- failure afterward ----> Restart -> read committed checkpoint
```

`open` reads the previous execution's state, while `update` contributes state about to be saved. How far recovery reaches also depends on how the reader/writer manages checkpoints and real transactions. If there are side effects outside the transaction (API calls, notifications, writes to another system), successfully reading back the context **does not automatically guarantee** outputs are not duplicated.

For example, a step reading a 2-million-line file writes `position=1250000` into the context. After the job stops, the new version must decode `position` accurately and interpret it with the exact same semantics before resuming at the next line. If the new version changes the key, data type, numbering convention, or serializer, the job can fail or start over from the beginning.

## 2. Two Compatibility Layers to Check Separately

There are two independent compatibility contracts:

1. **Data contract (`ExecutionContext`):** do the old and new serializers understand the same format? Are values, class names, data types, keys, and reader/partitioner logic compatible?
2. **Metadata/job instance contract:** are the `BATCH_*` schema, `JobParameters`, job/step names, `JobExecution` statuses, and cross-version restart rules still compatible?

Verifying that a serializer can read old bytes only solves the first contract. A job may still **not be permitted by Spring Batch to restart** because metadata or `JobParameters` changed.

### Important Changes by Version

| Upgrade Path | Key Changes to Watch | Operational Impact |
| --- | --- | --- |
| **4.x → 5.x** | Spring Batch 5 changed the default serializer from JSON/Jackson to `DefaultExecutionContextSerializer` stored as Base64; Jackson became an optional dependency. `JobParameters` and related schemas also changed. | Do not assume old JSON contexts can be read by the new default serializer; test migration on a metadata copy and plan for historical jobs. |
| **5.x → 6.x** | `JacksonExecutionContextStringSerializer` in v6 uses Jackson 3; Jackson 2 has `Jackson2ExecutionContextStringSerializer`, which is deprecated. Spring Batch 6 also changed how `JobParameters` are stored. | Re-verify JSON config, type mapping/trusted classes. **Failed job instances started on v5 cannot be restarted directly on v6** per the 6.0 migration guide. |
| **6.0 → 6.1** | Some reader/writer builders with `saveState=true` may derive a default name from class/bean names when `name` is not configured. | Keep `ItemStream` checkpoint names/keys stable when changing bean or reader configs; test restart against real metadata. |

Sources: [Spring Batch 5.0 Migration Guide](https://github.com/spring-projects/spring-batch/wiki/Spring-Batch-5.0-Migration-Guide), [Spring Batch 6.0 Migration Guide](https://github.com/spring-projects/spring-batch/wiki/Spring-Batch-6.0-Migration-Guide), [What's new in 6.1](https://docs.spring.io/spring-batch/reference/whatsnew.html).

**Do not equate Base64 with JSON or a security encryption mechanism.** Base64 is an encoding for serialized bytes, not encryption. You cannot tell the full object types inside solely by looking at a string prefix; verify the actual serializer and deserialization behavior in a test environment.

## 3. Serializer Changes: The Most Common Cause of Context Read Errors

### 3.1. Historical Data and Current Serializer Can Differ in Format

In Spring Batch 4.x, common configurations used Jackson to write context as JSON. Starting in Spring Batch 5, the standard batch configuration's default serializer is `DefaultExecutionContextSerializer` using Base64 representation. In Spring Batch 5.2, the Jackson 2 serializer is named `Jackson2ExecutionContextStringSerializer`. In Spring Batch 6, `JacksonExecutionContextStringSerializer` moves to Jackson 3; the Jackson 2 class is kept temporarily as deprecated.

Data example **illustrating the concept**, not an exact standard Spring Batch payload:

```text
A logical context:
  cursor.lastId: 1250000
  partition.rangeEnd: 1500000

If using JSON serializer:
  data is stored as a JSON string (possibly with type metadata)

If using DefaultExecutionContextSerializer:
  data is stored as a Base64 string of the serialized content
```

Changing the serializer only affects how context is saved and loaded; **it does not automatically convert** existing rows in `BATCH_STEP_EXECUTION_CONTEXT` or `BATCH_JOB_EXECUTION_CONTEXT`. If old rows are needed for restart, maintain a compatible read path or perform a verified migration.

### 3.2. Serializable and Surviving Class Changes

With the default serializer, non-transient values must be serializable (typically implementing `java.io.Serializable`). Storing full application class objects in context can fail after an upgrade:

- `ClassNotFoundException`: a class previously stored in context was removed or moved to another package.
- `InvalidClassException`: incompatible Java-serialized object format, such as a changed `serialVersionUID` or class structure.
- `NotSerializableException`: added a non-serializable field or value.
- Jackson errors on type IDs, untrusted types, or inability to reconstruct object types.
- `ClassCastException`/\`getLong\`/\`getString\` failure when old data and new code use different types for the same key.

A more resilient practice is **storing small, stable, simple values**: `String`, `long`, `int`, immutable checkpoint tokens, source IDs, and partition boundaries. If storing objects is unavoidable, enforce schema versioning, serializer tests, and a clear migration policy.

### 3.3. Context Should Store Checkpoints, Not Processing Payloads

| Good to Store | Limit or Avoid |
| --- | --- |
| `lastCommittedId=1250000`, `pageIndex=40` | Lists of hundreds of thousands of records |
| `fileName` and appropriate read position | Streams, JDBC connections, file handles, threads |
| Partition `rangeStart/rangeEnd` | JPA entities attached to a persistence context |
| `checkpoint.version=2` | Application classes changing frequently without a compatibility plan |
| Business key for idempotency | Passwords, access tokens, sensitive data in DB metadata |

Keeping context small also prevents column overflow errors, reduces commit overhead, and relieves CLOB processing pressure.

## 4. Inspect Metadata Before Changing Versions

With `JdbcJobRepository`, two key tables are:

- `BATCH_STEP_EXECUTION_CONTEXT`: tied to `STEP_EXECUTION_ID`, containing `SHORT_CONTEXT` and `SERIALIZED_CONTEXT`.
- `BATCH_JOB_EXECUTION_CONTEXT`: tied to `JOB_EXECUTION_ID`, with corresponding context columns.

Schema names, prefixes, and column types may differ by DB and configuration; these are the default names. The queries below are **read-only**, using safe parameters instead of SQL string concatenation.

### 4.1. Inventory Incomplete Jobs

```sql
SELECT
    ji.JOB_NAME,
    je.JOB_EXECUTION_ID,
    je.STATUS,
    je.START_TIME,
    je.END_TIME
FROM BATCH_JOB_EXECUTION je
JOIN BATCH_JOB_INSTANCE ji
    ON ji.JOB_INSTANCE_ID = je.JOB_INSTANCE_ID
WHERE je.STATUS IN ('STARTING', 'STARTED', 'STOPPING',
                    'STOPPED', 'FAILED', 'UNKNOWN')
ORDER BY je.JOB_EXECUTION_ID DESC;
```

Cross-check statuses against processes/pods and logs; a lingering `STARTED` row alone does not prove a worker died. Never edit batch status via SQL just to “allow restart”.

### 4.2. Identify Contexts to Preserve

```sql
SELECT
    se.JOB_EXECUTION_ID,
    se.STEP_EXECUTION_ID,
    se.STEP_NAME,
    se.STATUS,
    se.READ_COUNT,
    se.WRITE_COUNT,
    sec.SHORT_CONTEXT,
    CASE WHEN sec.SERIALIZED_CONTEXT IS NULL
         THEN 'SHORT_ONLY'
         ELSE 'HAS_LONG_CONTEXT'
    END AS CONTEXT_STORAGE
FROM BATCH_STEP_EXECUTION se
LEFT JOIN BATCH_STEP_EXECUTION_CONTEXT sec
    ON sec.STEP_EXECUTION_ID = se.STEP_EXECUTION_ID
WHERE se.JOB_EXECUTION_ID = ?
ORDER BY se.STEP_EXECUTION_ID;
```

`SHORT_CONTEXT` may only contain a prefix of the serialized string; for long contexts, the complete payload lives in `SERIALIZED_CONTEXT`. Never treat `SHORT_CONTEXT` as a full copy when migrating data, and never dump metadata payloads into centralized logs if they contain sensitive data.

For job-level context, query `BATCH_JOB_EXECUTION_CONTEXT` by `JOB_EXECUTION_ID`. When determining the active serializer, rely first on the **application configuration of the version that wrote the data** combined with test deserialization on a metadata copy; do not decide solely by eyeballing strings in the DB.

## 5. Choosing an ExecutionContext Upgrade Strategy

Three common strategies:

| Strategy | When Appropriate | Conditions and Limitations |
| --- | --- | --- |
| **Drain then upgrade** | Can finish or resolve all running/incomplete jobs before deployment | Lowest checkpoint compatibility risk; still verify schema and historical jobs |
| **Keep old serializer during transition** | Need to read old-format contexts and target framework still supports that serializer | Must test both reading **and writing**, type mapping, classpath, schema; does not solve `JobParameters` or `JobInstance` incompatibilities |
| **Verified context data migration** | Mandatory to carry over old checkpoints into a new format | Requires conversion tooling per app schema, DB copy, rollback definition, and per-context reconciliation; never rewrite strings by guesswork |

For **5.x → 6.x**, the official migration guide states that due to `JobParameters` serialization changes, **failed job instances started on v5 cannot be restarted directly on v6**. The default plan must complete/restart successfully on v5 or perform a valid `abandon` **before** switching to v6. Keeping the Jackson 2 serializer in v6 only provides context format compatibility in supported cases; it **does not bypass** the restart restriction on historical job instances.

For **4.x → 5.x**, also account for the schema/job parameter changes listed in the 5.0 migration guide. When historical jobs are incomplete, do not assume the new version can discover and restart old data. If completing them before migration is impossible, establish a business plan and independent testing rather than faking `COMPLETED` statuses.

## 6. Serializer Configuration Example When Preserving JSON Format

In Spring Batch 6 using a JDBC repository and annotation-based configuration, you can declare a **temporary** Jackson 2 serializer while preparing a format transition:

```java
// Example for Spring Batch 6.x: imports omitted to focus on configuration.
// Requires compatible Jackson 2 dependencies and JDBC infrastructure.

@Configuration
@EnableBatchProcessing
@EnableJdbcJobRepository(
    executionContextSerializerRef = "legacyContextSerializer"
)
class BatchInfrastructureConfig {

    @Bean
    ExecutionContextSerializer legacyContextSerializer() {
        // Deprecated API in v6, strictly a transitional solution.
        return new Jackson2ExecutionContextStringSerializer();
    }
}
```

This is an illustrative configuration for environments using `@EnableBatchProcessing` and `@EnableJdbcJobRepository`; supply `DataSource`, transaction manager, and infrastructure beans per your application. When using `JdbcDefaultBatchConfiguration`, the corresponding customization hook is `getExecutionContextSerializer()`. In Spring Batch 5, the `executionContextSerializerRef` attribute lives on `@EnableBatchProcessing`. Do not arbitrarily mix Spring Boot auto-configuration and manual Batch configuration.

When using Jackson 2/3 to deserialize custom objects, explicitly configure **trusted classes** and object reconstruction rules; avoid permitting arbitrary types unchecked. The Jackson 2 solution in Spring Batch 6 is deprecated and planned for removal in a future release, so establish a plan to exit this dependency.

If contexts are currently Base64 from the default serializer, enabling the JSON serializer as above **does not make old Base64 data readable**. Changing formats requires proper migration or keeping the matching serializer for data that must be accessed.

API documentation: [`EnableJdbcJobRepository`](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/core/configuration/annotation/EnableJdbcJobRepository.html), [`JdbcDefaultBatchConfiguration`](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/core/configuration/support/JdbcDefaultBatchConfiguration.html), [`ExecutionContextSerializer`](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/core/repository/ExecutionContextSerializer.html).

## 7. Writing Upgrade-Friendly and Testable Checkpoints

Keep key names, value types, and data meanings stable across versions. Example in a reader implementing `ItemStream`:

```java
// Logic illustration: open/update methods belong to ItemStream.
// Spring Batch 5: org.springframework.batch.item.ExecutionContext
// Spring Batch 6: org.springframework.batch.infrastructure.item.ExecutionContext

private static final String LAST_ID = "ordersReader.lastCommittedId";
private long lastCommittedId;

@Override
public void open(ExecutionContext context) {
    lastCommittedId = context.containsKey(LAST_ID)
            ? context.getLong(LAST_ID)
            : 0L;

    // Initialize cursor using lastCommittedId.
}

@Override
public void update(ExecutionContext context) {
    // Value must represent progress that can be safely replayed.
    context.putLong(LAST_ID, lastCommittedId);
}
```

The snippet above assumes reader logic advances `lastCommittedId` only to positions the system is permitted to checkpoint; real code must synchronize with commits, transactional writers, and how the reader emits records. When resuming with `id > lastCommittedId`, ensure the resume ID has a suitable ordering, source data is not mutated in ways that cause skipped rows, and queries use deterministic ordering.

Recommended practices:

1. **Use stably namespaced keys** per reader/step, e.g., `ordersReader.lastCommittedId`; avoid accidentally renaming beans or components with `saveState=true` since many `ItemStream`s derive keys from component names.
2. **Keep data types consistent**, e.g., `getLong` for the same key across every release. If changing `int` to `long`, define how saved checkpoints are read.
3. **Add a schema version when needed**, e.g., `ordersReader.checkpointVersion=2`; read both v1 and v2 during migration with explicit logic.
4. **Keep context small**, storing IDs and offsets instead of entire object graphs; use a separate table for large business progress tracking.
5. **Register `ItemStream` properly** if reader/writer is wrapped by a delegate; `open/update/close` callbacks must execute for checkpoints to persist.
6. **Do not set `saveState=false` casually** on readers that must resume from a previous position; disabling state persistence requires an alternative recovery strategy.

## 8. Impact in Multi-Threaded, Partitioned, and Remote Worker Systems

In the Spring Batch scaling module, the serializer is only one piece of the contract among distributed components.

### Multi-Threaded Step

Multiple threads may share a single `StepExecution` and its context. A single cursor key can be wrong if threads process inputs out of order; checkpointing “highest ID read” does not mean all lower IDs have committed. During upgrades, inspect **thread safety**, commit ordering, and resume logic. Never treat a non-thread-safe reader as shared simply because the new serializer can read the context.

### Parallel Steps and Partitioning

Each step/partition has its own `StepExecution` and context. `Partitioner` often writes values like `rangeStart`, `rangeEnd`, or `filePath` into context; the `worker step` reads these values to determine its assigned data slice. When upgrading:

- Keep step/partition names identical when resuming against old metadata; changing partitioning strategies can yield different data boundaries on restart.
- Never change units or interpretation of `rangeStart/rangeEnd` without migration (e.g., inclusive upper bound changed to exclusive upper bound).
- Ensure manager and workers agree on keys and data types. For remote partitioning, verify `JobRepository`/serializer configs match and workers can access required metadata.
- `gridSize` is a work-splitting hint, not a substitute for per-partition checkpoints on restart; check re-partitioning policies in your specific version.

### Remote Chunking and Distributed Workers

Chunks/messages can be redelivered after timeouts or crashes. Upgrading the `ExecutionContext` serializer of `JobRepository` **does not mean** you upgraded the message broker's serializer. These two formats can have different classpaths, versions, and configurations.

Therefore, test separately:

- Can contexts in the DB be read back?
- Are message producers/consumers compatible in payloads and headers?
- Do old and new workers process the same IDs/chunks identically?
- Are writers idempotent by business key when messages are redelivered?

**Do not deploy mixed major-version managers/workers against the same active job** without test proof of protocol, context, and committed-data compatibility. A standard web-service rolling deployment is insufficient to prove safe rollout for an in-flight batch job.

## 9. Production Upgrade Runbook

Follow gated checkpoints, especially when multiple workers share a `JobRepository`:

**Before upgrade**

1. Lock down the matrix of **Spring Batch – Spring Boot/Framework – JDK – Spring Integration/broker client – database driver** for the exact target version.
2. Record the active serializer, custom classes in context, metadata schema version, table prefixes, and repository configuration.
3. Inventory incomplete `JobInstance`s, plus lingering `FAILED/STOPPED/UNKNOWN` and `STARTED` rows; verify against runtime processes rather than status alone.
4. For v5 → v6 upgrades, complete or `abandon` failed v5 job instances before cutover, per official migration guidance.
5. Stop accepting new jobs for the deployment window; wait for workers/partitions to finish or stop cleanly, ensuring no old workers are still writing.
6. Take a consistent backup of the **entire Batch metadata schema** along with related business/changelog tables, retaining DB restore paths and old-version binaries.

**In staging using an anonymized copy of production data**

1. Apply the official migration DDL provided by the maintainers for your DB type and target version path. Never re-run initialization scripts that wipe metadata.
2. Test reading representative contexts: short/long contexts, checkpoints with custom objects, partitions, old/new schemas.
3. Test an intentionally failed job from before the upgrade and verify restart behavior **within the supported limits of each version path**, without assuming cross-major restart always works.
4. Test fresh runs, stop/restart within the target version, and recovery when a worker is killed; reconcile source-to-target data with zero duplicates.
5. Measure serialize/deserialize times, context sizes, commit times, and throughput under realistic concurrency settings.

**After deployment**

1. Open new schedules only once repository, serializer, workers/manager, and DB migration share the tested configuration.
2. Monitor deserialization errors, class loading issues, `ItemStream.open/update`, rollbacks, retries, failed step counts, queue lag, and duplicate output.
3. Verify business reconciliation reports; if rollback is needed, only revert version/schema via the **tested restore scenario**, never assuming old code can read metadata written by new code.
4. Record an audit trail: build versions, migration scripts, cutover timestamp, remaining incomplete executions, test results, and approvers.

## 10. Required Compatibility Test Suite

| Scenario | How to Execute | Expected Result |
| --- | --- | --- |
| Context round-trip | Serialize then deserialize representative key/value sets with target config | Values, types, and keys remain intact |
| Historical context | Read copies of contexts written by the prior version | Succeeds if migration path is supported; failures caught pre-prod if unsupported |
| Mid-chunk checkpoint | Process part of a job, force failure after several commits, restart on target version | No missed records, no unintended duplicates |
| Changed object class | Read checkpoint containing a renamed/changed custom type | Clear migrator succeeds or fails with an actionable message |
| Parallel/partition | Force one partition to fail while others complete | Only needed slices rerun, with exact data ranges |
| Remote message redelivery | Kill worker after writing output but before ack/result receipt | Retry causes no duplicate side effects |
| Growing context size | Test payloads exceeding `SHORT_CONTEXT` threshold | Full context saved/read via LOB without truncation |
| Cross-major version | Simulate incomplete old job across a major version jump | Documented limits observed; never fake a “pass” by creating a new `JobInstance` |
| Release rollback | Test restoring pre-upgrade DB/schema copy and binaries | New jobs and metadata recover per planned procedure |

**Pass criteria:** compare both `readCount/writeCount` and actual output business data; record counts alone are insufficient when duplicates and lost records offset each other. For transactional data, use unique keys, idempotency keys, or audit tables to prove correctness.

## 11. Diagnosing Post-Upgrade Failures

| Symptom | Possible Cause | Priority Action |
| --- | --- | --- |
| `StreamCorruptedException`, Base64 error, Jackson parse | Reading JSON with default Base64 serializer or vice versa; corrupted payload | Compare writer/reader serializers on a DB copy; never manually edit strings |
| `ClassNotFoundException`, `InvalidClassException` | Custom object changed class/`serialVersionUID`, missing JAR | Check classpath/schema values; use a migrator or compatible reader version |
| Jackson reports `not trusted`/type ID | Type mapping or allowlist changed, Jackson 2 → 3 | Identify valid trusted types; allowlist only required classes |
| Reader restarts from scratch despite checkpoint | Renamed key/bean, `saveState`, reader not registered as `ItemStream`, or new `JobInstance` created | Compare context/keys and job identifying parameters |
| Cannot restart failed v5 job on v6 | Historical `JobParameters` limitation in v6 migration | Complete/abandon per pre-migration procedure; design alternative business handling |
| `BATCH_*` schema exception | DDL not migrated properly or DB/table prefix changed | Cross-check migration scripts, schema, and repository configuration |
| V6 no longer persists context in DB | V6 uses `ResourcelessJobRepository` when only `@EnableBatchProcessing` is set | Configure `@EnableJdbcJobRepository` or `JdbcDefaultBatchConfiguration` properly |
| Lost data or duplicates after restart | Checkpoint mismatches commit, partition change, non-idempotent external side effect | Halt affected processing, reconcile data, fix resume/idempotency logic before rerunning |

A serialize/deserialize exception is a technical symptom; it does not immediately tell you whether business data was lost. Reconcile the last commit, outputs, and logs before restarting or discarding context.

## 12. Upgrade Readiness Checklist

Answer “Yes” to the following criteria before moving heavy workloads to the new version:

- [ ] Exact source/target versions, JDK, and related dependencies are known.
- [ ] Active serializer and actual context format in metadata have been identified.
- [ ] Running/failed job executions have been inventoried with a plan to drain, complete, or abandon properly.
- [ ] Restart limitations for `JobParameters` and metadata on major upgrades have been reviewed thoroughly.
- [ ] Repository and reconciliation datasets have been consistently backed up.
- [ ] Schema migration has been executed on staging using the official scripts of the target version.
- [ ] Historical contexts, long checkpoints, custom objects, and `ItemStream` key names have been tested.
- [ ] Multi-threading, partitioning, broker redelivery, and killed-worker restarts have been tested.
- [ ] Business checks confirm output has zero missing or duplicate data.
- [ ] Rollback procedures, including matching DB and binary restores, have been rehearsed.

**Principle to remember:** `ExecutionContext` is a persistent state contract across runs. When upgrading Spring Batch, compatibility must be proven across all three layers: **checkpoint data – JobRepository metadata – reader/partition/worker runtime behavior**. Successfully upgrading dependencies or launching a fresh job does not prove historical jobs can restart safely.

## References

1. [Spring Batch 5.0 Migration Guide – Execution context serialization updates](https://github.com/spring-projects/spring-batch/wiki/Spring-Batch-5.0-Migration-Guide).
2. [Spring Batch 6.0 Migration Guide – Historical data access implications and Jackson 3](https://github.com/spring-projects/spring-batch/wiki/Spring-Batch-6.0-Migration-Guide).
3. [Spring Batch Reference – The Domain Language of Batch](https://docs.spring.io/spring-batch/reference/6.0/domain.html).
4. [Spring Batch Reference – Metadata Schema](https://docs.spring.io/spring-batch/reference/6.0/schema-appendix.html).
5. [Spring Batch Reference – Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/6.0/scalability.html).
6. [Spring Batch Reference – Configuring a JobRepository](https://docs.spring.io/spring-batch/reference/6.0/job/configuring-repository.html).
7. [Spring Batch 6.1 – What's New](https://docs.spring.io/spring-batch/reference/whatsnew.html).
