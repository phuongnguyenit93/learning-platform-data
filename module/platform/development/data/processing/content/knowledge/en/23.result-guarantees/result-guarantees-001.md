# Distinguishing Data Ingestion from Processed and Published

> **Chapter:** Result Guarantees  
> **Module:** DATA_PROCESSING — Designing data processing pipelines through normalization, filtering, transformation, grouping, joining, and aggregation using Java Collections and Stream API; distinguishing batch, streaming, and distributed processing while managing state, time windows, backpressure, failures, and result verification.

A pipeline receives 10,000 payment events from a broker. The logs record `received=10000` and `processed=10000`, yet the external revenue table contains only 9,950 transactions. Were 50 events lost? It is impossible to conclude without knowing whether **received** is incremented at `poll`, whether **processed** is incremented after parsing or after writing, and whether the system considers data **published** only when the transaction/manifest completes or as soon as `sendAsync` is called.

Another dangerous situation occurs when a worker successfully writes the result to the database, then loses connection before receiving the response. The worker does not know whether the transaction committed. If it treats a timeout as a definite failure and writes an additive update again, the result may be doubled. If it treats an asynchronous call that was merely queued as already published, users may see reports with missing data.

In DATA_PROCESSING, pipeline correctness does not stop at reading, normalizing, filtering, joining, or aggregating accurately. It also depends on **responsibility boundaries**, **processing evidence**, **publication protocols**, **acknowledged source positions**, and how the system recovers after failures.

**Core principle:** *received* does not mean *processed*, *processed* does not mean *published*, and *published* does not automatically mean *the source has acknowledged progress*. Each milestone must clearly define **who confirms, what the evidence is, how durable it is, what scope it covers, and what happens on retry**.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish `fetched/observed`, `admitted/accepted`, `processed/classified`, `staged`, `sink committed/published`, and `source acknowledged`.
2. Identify the **responsibility commitment point** for HTTP, file/batch, broker, or queue sources; avoid using a vague `received` counter.
3. Design per-record state and job-wide state, distinguishing per-record errors from an incomplete job.
4. Explain crash windows: failures before processing, after processing, after sink write but before acknowledgment, and after checkpointing.
5. Use Java 17 to simulate a source, decision ledger, idempotent sink, checkpoint, and replay without double-counting results.
6. Distinguish *at-most-once*, *at-least-once*, and *exactly-once* by the scope guaranteed from source to sink.
7. Reconcile results across filter/dedup/join/group/window stages, avoiding confusing input records with output rows or retry attempts.
8. Coordinate batch staging, streaming checkpoints, window state, backpressure, transactions, retries, and distributed execution.
9. Design metrics, audit trails, fault testing, and recovery to prove that **the results readers see** accurately reflect committed data.

## 2. Six Progress Milestones That Need Exact Names

A simple processing path can be described as follows:

```mermaid
flowchart LR
    S["Source: file, broker, HTTP"] --> F["FETCHED / OBSERVED"]
    F --> A["ADMITTED: accept responsibility"]
    A --> P["PROCESSED: decision / transformation"]
    P --> T["STAGED: temporary result"]
    T --> C["COMMITTED / PUBLISHED"]
    C --> K["Source ACK / CHECKPOINT"]
    P --> Q["REJECT / QUARANTINE with reason"]
    Q --> C
```

The diagram illustrates **one common safe ordering** for systems that prioritize not losing data: durably persist the required effects before acknowledging the source. An engine's exactly-once protocol may coordinate source-state-sink via transactions/checkpoints rather than making individual calls in this exact linear order.

| Milestone | Primary Meaning | What **Cannot** Yet Be Inferred |
| --- | --- | --- |
| **FETCHED / OBSERVED** | The client has seen/read the data from the source | The application has taken responsibility to store or process it durably |
| **ADMITTED / ACCEPTED** | The system accepts responsibility under a contract at a specific boundary | Business processing has finished |
| **PROCESSED / CLASSIFIED** | Logic has executed and produced a decision or computed result | Output/decision exists durably externally |
| **STAGED** | Data has been written to an unpublished temporary area | Consumers see the valid final result |
| **COMMITTED / PUBLISHED** | The write and publication protocol has completed per policy | The source has definitely recorded the new checkpoint |
| **ACKNOWLEDGED / CHECKPOINTED** | The source/engine records the position from which it can resume | No replay or duplicate side effects remain across all components |

These definitions serve as a **design framework**, not mandatory enums or terminology for Java or every broker. One application may merge several steps if it has a properly scoped transaction; another may need additional states such as `PROCESSING`, `RETRYING`, `QUARANTINED`, `COMMIT_UNKNOWN`, and `CANCELLED`.

### Example from a Request

A user submits a request to generate a report. The server returns an "accepted" response after adding a job to a durable queue. That may be **accepted**, but it does not mean the report has been computed or appears on the download page.

Next, a worker reads the job, runs normalize → filter → join → group, and writes the result to staging. This is **processed/staged**, not yet published. Only when the manifest/transaction publishes a valid report version does the server have grounds to report **COMPLETED** under the contract.

A statement like "request received" must have clear semantics: merely receiving bytes into RAM, or durably writing to a queue? The two cases have vastly different recovery guarantees.

## 3. Separating **Seen** from **Accepted Responsibility**

Never scatter `receivedCount++` wherever a callback arrives and treat it as proof that data has been safely received.

### 3.1. When Reading from a File

`BufferedReader.readLine()` returning a line does not mean that line has parsed into a valid logical record. In a CSV with multi-line cells, the number of physical lines may differ from the number of records. If the file fails mid-way, the number of lines read also does not prove the entire input snapshot was processed.

A batch job needs to know:

- Which file/manifest/source version is the authoritative source.
- How many logical records have been parsed, are pending, and have a decision.
- Which chunk/offset range has been committed.
- Whether the official output file has been published or is still in staging.

When policy permits retrying an entire batch, an in-RAM state of "read up to line 50,000" cannot serve as a durable checkpoint after a process crash.

### 3.2. When Reading from a Broker

A broker can return hundreds of messages in a single `poll` call. The client has **fetched** the messages, while workers have only started processing a portion of them. If you commit the offset corresponding to the last fetched record, the remaining messages in the buffer may be skipped when the consumer restarts.

With a checkpoint representing **the next offset to read**, for a partition with offsets 100, 101, 102:

```text
Fetched:          100, 101, 102
Sink committed:   100, 101
Processing:       102 is running

Safe checkpoint: nextOffset = 102
NOT:              nextOffset = 103
```

This example uses a source with contiguous integer offsets. Sources may have offset gaps, opaque cursors, or different acknowledgment rules. Do not blindly convert every cursor type into adding 1.

### 3.3. When Receiving over HTTP

A server returning `202 Accepted` typically means the request was accepted for processing but not yet completed, **if the API implements that contract**. However, the HTTP status code alone does not prove data was durably written to a queue: the application must design the admission boundary and persist evidence.

A well-designed API can return:

```json
{
  "jobId": "job-2026-011",
  "state": "ACCEPTED",
  "statusUrl": "/jobs/job-2026-011"
}
```

The client queries status afterward instead of treating `ACCEPTED` as "the report is ready." For synchronous processing, HTTP 200/201 may represent a result under a different API contract; **do not use HTTP codes alone to infer that every side effect in a distributed system is atomic or durable**.

### Safe Admission Boundary

When input must not be lost, a server should not acknowledge durable receipt merely because data was placed into an in-RAM queue that can be lost on crash. One option is:

1. Perform minimal validation to determine whether the message can be admitted.
2. Write to a durable log/queue or transaction with an explicit commit.
3. Return the accepted response only after storage confirms.
4. Under overload or full quota, **reject admission** or ask upstream to retry rather than returning accepted and dropping it.

You must define when responsibility transfers from the caller/source to the service. If a request has an **idempotency key**, retrying the same request must return the same logical job/record rather than creating multiple independent jobs.

## 4. Is "Processed" an Algorithmic State or a Durable State?

A pipeline can have multiple internal completion levels:

```text
read
  → parse
  → normalize
  → validate
  → dedup
  → enrich / join
  → filter
  → group / aggregate
  → build decision/result
```

When code finishes constructing a `Result` in RAM, we can say **computation is finished**. However, if the JVM dies right after, the result may vanish. Therefore, use clearly scoped metric names:

- `transformed_attempts_total`: number of completed transform attempts, including retries.
- `classified_records_total`: number of records that reached a processing decision within an attempt scope.
- `decision_committed_total`: number of decisions durably recorded in a ledger by source/epoch.
- `result_published_total`: number of results **published**, in defined output units.

**"Processed" has no single definition shared by all frameworks.** One system may increment `processed` only when side effects commit; another increments it right after transform. Designers must explicitly document the definition rather than guessing semantics from a metric name.

### Filtering Is Not Data Loss

A record may be read and parsed successfully, yet excluded by policy: for example, a `CANCELLED` transaction is excluded from `PAID` revenue. It can have **processed = true** and **business accepted = false**, while still needing a `REJECTED/NOT_PAID` decision persisted if the contract requires auditing.

### Data Errors Differ from Unprocessed Records

A record with `amount="oops"` may receive a `FAILED/BAD_AMOUNT` decision and be routed to quarantine. If writing to quarantine commits, the record can be considered **resolved under policy**, even though it is not added to revenue.

Conversely, a record currently retrying due to a DB timeout **has no terminal decision yet**. Do not turn it into a final FAILED just to inflate the "processed" counter.

## 5. What Does "Published" Mean When There Are Multiple Sinks?

*Published* or *committed* must be tied to **a specific target object and scope**.

| Output | Publication Evidence Usually Required | Notes |
| --- | --- | --- |
| Single report file | Verified staging file, published per filesystem/storage protocol | Closing a writer is not publication; atomic rename depends on storage |
| Multi-file dataset | Official manifest/version pointing to all prepared parts | Renaming individual parts does not make the whole set atomic |
| DB table | Transaction commit or confirmed versioned upsert record | Commit timeout may yield an unknown state |
| Downstream queue/topic | Broker acknowledgment per durability/transaction policy | `sendAsync` or enqueueing to a client buffer may not suffice |
| Object store | Object data and pointer/manifest published per consistency contract | Completed upload does not automatically provide multi-object atomicity |
| Dashboard materialized view | Version/state eligible for readers to see | Cache/CDN/replicas may still exhibit visibility lag |
| Dead-letter/quarantine | Failed record durably stored for lookup/replay | `logger.error` does not replace durable quarantine |

If a pipeline writes to **two independent sinks**, such as a revenue table and an audit ledger, you must define whether `COMMITTED` means both succeeded or only one. When one sink commits and the other fails, you cannot declare the entire pipeline successful if the contract requires consistency.

### Published Does Not Mean "Immediately Visible to Everyone"

A transaction may have committed at the primary, while search replicas or caches still lag behind. This is the difference between **durable commit/visibility under the consistency model** and **observation by a specific client**. Status reporting should state precisely what is guaranteed: where data has committed, which version exists, and when readers are permitted to observe it.

### Publish Only Complete Results

A batch report with 20 partitions may have written 19 parts to staging. If a user sees a `COMPLETED` manifest too early, they may consume an incomplete report.

A common protocol:

```text
NEW
  → RUNNING
  → STAGING (20 parts written)
  → VALIDATING (counts/amount/schema/version)
  → COMMITTING (publish manifest or transaction)
  → PUBLISHED
```

If any step fails, the job must take another state such as `FAILED`, `INCOMPLETE`, or `COMMIT_UNKNOWN`, and staging data must not be presented as the final report.

## 6. A Record Has Processing State; a Job Also Has Its Own State

Do not use a single enum to describe both individual records and the entire batch.

### 6.1. Per-Record State

One model:

```mermaid
stateDiagram-v2
    [*] --> FETCHED
    FETCHED --> ADMITTED: accept responsibility
    ADMITTED --> PROCESSING: worker starts
    PROCESSING --> DECIDED: success / reject / error by policy
    PROCESSING --> RETRY_PENDING: transient error
    RETRY_PENDING --> PROCESSING: new attempt
    DECIDED --> STAGED: write result / decision
    STAGED --> COMMITTED: sink confirms
    COMMITTED --> ACK_ELIGIBLE: eligible to advance source
    ACK_ELIGIBLE --> [*]
```

`DECIDED` can contain `SUCCESS`, `REJECTED`, or `FAILED_QUARANTINED`; that is the **business disposition**, not the commit state. A record can be "classified FAILED" while its **quarantine entry is published successfully**.

If an unexpected error stops the worker before reaching a decision, the state is `RETRY_PENDING`/`ABORTED`, not `FAILED_QUARANTINED` by default.

### 6.2. Job State

| State | Meaning | Safe to Report Final Output Available? |
| --- | --- | --- |
| `ACCEPTED` | Responsibility accepted under admission contract | No |
| `RUNNING` | Work is in progress | No |
| `DRAINING` | Stopped accepting new work, in-flight items remain | No |
| `VALIDATED` | Records/aggregates passed verification | Not yet; still needs commit |
| `COMMITTING` | Executing publication | Do not assume already complete |
| `PUBLISHED` | Publication protocol completed per contract | Yes, within committed scope |
| `PUBLISHED_WITH_RECORD_ERRORS` | Result published, some error records quarantined per policy | Yes, but quality limits must be stated |
| `FAILED` | Completion criteria not met; output is not final | No |
| `CANCELLED` | Cancellation requested and stopped per policy | No, unless a valid version already committed |
| `COMMIT_UNKNOWN` | Unclear whether commit happened after timeout/disconnect | Not yet; state verification required |

If a job has already published successfully and the service loses connection while updating the UI status, do not assume the result vanished. You must **reconcile** against the transaction ID/manifest/sink key to recover the publication state.

## 7. The Most Error-Prone Boundary: After Sink Commit, Before Source Ack

Consider a consumer processing payment `eventId=pay-42, amount=100`:

```text
1. source delivers event at offset 42
2. parse/normalize succeeds
3. write to sink
4. sink COMMIT succeeds
5. worker crashes BEFORE acking nextOffset=43
6. new worker restarts at old checkpoint (42)
7. source redelivers event at offset 42
```

This is possible behavior under **at-least-once**. If the sink executes `UPDATE revenue = revenue + 100` a second time, revenue is wrongly doubled to 200.

If the sink uses idempotency keyed by a stable logical identifier such as `(tenantId,eventId,revision)`, the retry can be recognized as **the same contribution**. However, if the same ID arrives with a different payload, there must be a conflict or version resolution policy; **do not simply ignore all data with duplicate IDs**.

### Four Typical Failure Windows

| Crash Timing | Source Acked? | Sink Committed? | Required Recovery Behavior |
| --- | --- | --- | --- |
| Before processing | No | No | Re-read and process |
| After computing in RAM, before sink write | No | No | Re-read; do not rely on lost RAM accumulators |
| After sink commit, before ack | No | Yes | Replay may occur; sink must be idempotent/transactional |
| After safe ack | Yes | Per committed contract | Resume after offset; state/sink must be consistent |

A fifth case is especially critical: **commit response timeout**. The worker does not know whether the sink committed. You cannot definitively label it "failed" or "succeeded" based solely on a timeout; you must use idempotent retries, transaction status lookup, commit markers, or reconciliation by business key.

### Why Is "Ack First, Write Later" Dangerous?

If the source is acknowledged before durable persistence and the process dies in between, the source may **never redeliver** the event, causing result loss. This is the downside of **at-most-once** when no alternative recovery channel exists.

No single ordering of two separate calls automatically solves all crash windows. You need idempotency/dedup mechanisms, coordinated transaction/checkpoint protocols, or a model with replayable sources and reproducible results.

## 8. Java 17: Simulating Distinct Processed, Sink-Committed, and Checkpoint Milestones

The program below uses **a single partition with contiguous integer offsets** and five records, including valid payments, a policy-rejected record, and a bad-amount record. It simulates three runs:

1. Process, commit, and ack two records, then perform a **controlled stop**.
2. Resume from offset 2; commit offset 2, then write the offset 3 decision, but **intentionally crash before checkpoint 4**.
3. Resume from offset 3; record 3 is reprocessed, the sink recognizes the identical decision so it does not double-count, and then offset 4 is processed.

In the demo, `SimulatedSink` and `Checkpoint` are both **in-RAM objects preserved across the three invocations**. They are deliberately named "simulated": the program demonstrates **milestone ordering and idempotency**, **not durability across an actual JVM/OS crash**. In production, replace them with a sink and checkpoint/transaction providing the corresponding durability and consistency contracts.

Decisions:

- `SUCCESS`: valid `PAID` transaction with valid amount, included in totals.
- `REJECTED`: valid `CANCELLED`, does not contribute to revenue.
- `FAILED`: invalid data; the demo stores the **error decision** in the same simulated sink as evidence. A real application may use a separate durable quarantine.
- Each input record is classified into **one terminal outcome** per rules before committing.

Save as `ReceiptProcessingPublicationDemo.java` and run with Java 17+:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Collectors;

public class ReceiptProcessingPublicationDemo {
    enum Disposition { SUCCESS, REJECTED, FAILED }

    record RawEvent(
        long offset,
        String eventId,
        String status,
        String region,
        String amountText
    ) {
        RawEvent {
            if (offset < 0) {
                throw new IllegalArgumentException("Negative offset");
            }
            Objects.requireNonNull(eventId, "eventId");
        }
    }

    record Decision(
        long offset,
        String eventId,
        Disposition disposition,
        String reason,
        String region,
        BigDecimal amount
    ) {}

    static Decision failed(RawEvent raw, String reason) {
        return new Decision(
            raw.offset(), raw.eventId(),
            Disposition.FAILED, reason, null, null
        );
    }

    static Decision classify(RawEvent raw) {
        String id = raw.eventId().strip();
        if (!id.matches("[A-Za-z0-9-]{1,32}")) {
            return failed(raw, "BAD_ID");
        }

        String status = raw.status() == null
            ? "" : raw.status().strip()
                .toUpperCase(Locale.ROOT);

        if (!Set.of("PAID", "CANCELLED").contains(status)) {
            return failed(raw, "BAD_STATUS");
        }

        String region = raw.region() == null
            ? "" : raw.region().strip()
                .toUpperCase(Locale.ROOT);

        if (!Set.of("HCM", "HN").contains(region)) {
            return failed(raw, "BAD_REGION");
        }

        String value = raw.amountText() == null
            ? "" : raw.amountText().strip();

        if (!value.matches("[0-9]+(\\.[0-9]{1,2})?")) {
            return failed(raw, "BAD_AMOUNT");
        }

        BigDecimal amount = new BigDecimal(value)
            .setScale(2, RoundingMode.UNNECESSARY);

        if (status.equals("CANCELLED")) {
            return new Decision(
                raw.offset(), raw.eventId(),
                Disposition.REJECTED, "NOT_PAID", null, null
            );
        }

        return new Decision(
            raw.offset(), raw.eventId(),
            Disposition.SUCCESS, "ACCEPTED",
            region, amount
        );
    }

    // Simulates a committed sink: keeps exactly one terminal
    // decision per offset. NOT a durable store.
    static final class SimulatedSink {
        private final Map<Long, Decision> committed =
            new HashMap<>();

        void commit(Decision decision) {
            Decision previous = committed.putIfAbsent(
                decision.offset(), decision);

            if (previous != null &&
                    !previous.equals(decision)) {
                throw new IllegalStateException(
                    "Conflicting replay at offset "
                    + decision.offset()
                );
            }
            // Same offset and same decision: idempotent no-op.
        }

        int uniqueCommitted() {
            return committed.size();
        }

        Map<Disposition, Long> counts() {
            return committed.values().stream()
                .collect(Collectors.groupingBy(
                    Decision::disposition,
                    Collectors.counting()
                ));
        }

        Map<String, BigDecimal> revenue() {
            return committed.values().stream()
                .filter(d -> d.disposition()
                    == Disposition.SUCCESS)
                .collect(Collectors.toMap(
                    Decision::region,
                    Decision::amount,
                    BigDecimal::add
                ));
        }
    }

    // Simulates a source checkpoint: stores the NEXT offset.
    // Valid only for a single partition with contiguous offsets.
    static final class Checkpoint {
        private long nextOffset = 0;

        long nextOffset() {
            return nextOffset;
        }

        void advance(long expectedCurrent) {
            if (nextOffset != expectedCurrent) {
                throw new IllegalStateException(
                    "Checkpoint gap/concurrent change");
            }
            nextOffset = Math.addExact(
                expectedCurrent, 1L);
        }
    }

    // maxAcknowledged: max records to ack in this run.
    // failureOffset: throws after sink commit, before ack.
    static int consume(
        List<RawEvent> source,
        SimulatedSink sink,
        Checkpoint checkpoint,
        int maxAcknowledged,
        Long failureOffset
    ) {
        Objects.requireNonNull(source, "source");
        if (maxAcknowledged < 0) {
            throw new IllegalArgumentException("Negative limit");
        }

        long expected = checkpoint.nextOffset();
        int acknowledged = 0;

        for (RawEvent raw : source) {
            if (acknowledged >= maxAcknowledged) {
                break; // Stop accepting more records for this run.
            }

            if (raw.offset() < expected) {
                continue; // Already acked in a previous checkpoint.
            }
            if (raw.offset() != expected) {
                throw new IllegalStateException(
                    "Unexpected/gap offset " + raw.offset());
            }

            // PROCESS: only produces the decision in RAM.
            Decision decision = classify(raw);

            // Simulated PUBLISH: store decision in the sink.
            sink.commit(decision);

            // Simulate the dangerous window after commit,
            // before the source checkpoint advances.
            if (failureOffset != null
                    && raw.offset() ==
                        failureOffset.longValue()) {
                throw new IllegalStateException(
                    "Injected failure after sink commit");
            }

            // ACK: advance only after sink.commit succeeds.
            checkpoint.advance(expected);
            expected++;
            acknowledged++;
        }
        return acknowledged;
    }

    static void check(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        List<RawEvent> source = List.of(
            new RawEvent(0, "pay-01",
                "PAID", "HCM", "100.00"),
            new RawEvent(1, "pay-02",
                "CANCELLED", "HN", "50.00"),
            new RawEvent(2, "pay-03",
                "PAID", "HCM", "40.00"),
            new RawEvent(3, "pay-04",
                "PAID", "HN", "oops"),
            new RawEvent(4, "pay-05",
                "PAID", "HN", "20.00")
        );

        SimulatedSink sink = new SimulatedSink();
        Checkpoint checkpoint = new Checkpoint();

        // Run 1: stop after two committed/acked records.
        int first = consume(
            source, sink, checkpoint, 2, null);
        check(first == 2, "Wrong first-run count");
        check(checkpoint.nextOffset() == 2,
            "Checkpoint after first run");
        check(sink.uniqueCommitted() == 2,
            "Sink after first run");

        // Run 2: process offsets 2 and 3; crash after
        // sink commit of offset 3 without acking offset 3.
        boolean injected = false;
        try {
            consume(source, sink, checkpoint,
                Integer.MAX_VALUE, 3L);
        } catch (IllegalStateException error) {
            if (!"Injected failure after sink commit"
                    .equals(error.getMessage())) {
                throw error;
            }
            injected = true;
        }

        check(injected, "Fault injection not triggered");
        check(checkpoint.nextOffset() == 3,
            "Offset 3 must remain unacknowledged");
        check(sink.uniqueCommitted() == 4,
            "Sink should contain offset 3 already");

        // Run 3: re-read offset 3, sink no-ops on identical
        // decision, then process/commit offset 4.
        int third = consume(
            source, sink, checkpoint,
            Integer.MAX_VALUE, null);

        check(third == 2, "Wrong replay count");
        check(checkpoint.nextOffset() == 5,
            "All five offsets must be acknowledged");
        check(sink.uniqueCommitted() == 5,
            "No duplicate published decision");

        Map<Disposition, Long> counts = sink.counts();
        check(counts.get(Disposition.SUCCESS) == 3L,
            "Wrong success");
        check(counts.get(Disposition.REJECTED) == 1L,
            "Wrong rejected");
        check(counts.get(Disposition.FAILED) == 1L,
            "Wrong failed");

        Map<String, BigDecimal> totals = sink.revenue();
        check(totals.get("HCM").compareTo(
            new BigDecimal("140.00")) == 0,
            "Wrong HCM revenue");
        check(totals.get("HN").compareTo(
            new BigDecimal("20.00")) == 0,
            "Wrong HN revenue");

        System.out.println("After first run: next=2, sink=2");
        System.out.println("After failure: next=3, sink=4");
        System.out.println("After replay: next=5, sink=5");
        System.out.println(
            "Decisions: 3 SUCCESS, 1 REJECTED, 1 FAILED");
        System.out.println("Revenue HCM=140.00 HN=20.00");
        System.out.println("Reconciliation: PASS");
    }
}
```

Expected output:

```text
After first run: next=2, sink=2
After failure: next=3, sink=4
After replay: next=5, sink=5
Decisions: 3 SUCCESS, 1 REJECTED, 1 FAILED
Revenue HCM=140.00 HN=20.00
Reconciliation: PASS
```

### Progression to Understand Precisely

| Time | Processing Reached | Sink Has Decisions for Offsets | Checkpoint `nextOffset` |
| --- | --- | --- | ---: |
| Start | None | None | 0 |
| Run 1 ends | 0–1 | 0–1 | 2 |
| Run 2 processes 2 | 0–2 | 0–2 | 3 |
| Run 2 crashes after sink of 3 | 0–3 | 0–3 | **3** |
| Run 3 replays 3 | 0–3 | 0–3 (no-op) | 4 |
| Run 3 processes 4 | 0–4 | 0–4 | 5 |

At the crash point, the sink holds **4 decisions**, while the source has acknowledged only **3 offsets**. Do not interpret this discrepancy as data loss or jump the checkpoint to 4 without running the protocol. When replaying from 3, the already-written decision is verified and no-oped, and only then does the checkpoint advance.

The number of **processing attempts** across the three runs can exceed the number of logical records because offset 3 is classified again. The final count of committed logical decisions remains 5. Both metrics have different scopes and can both be accurate.

### Simulation Limitations and What Must Not Be Inferred

1. `SimulatedSink` and `Checkpoint` live only in RAM within **the same JVM**. Failures are simulated via exceptions; they do not survive process kills or power loss. Real systems require durable storage and coordinated protocols.
2. `Map<Long,Decision>` deduplicates by **offset** within a single partition. In practice, the same `eventId` can appear at another offset or in another partition; business deduplication requires an identifier like `(tenantId,eventId,revision)` and a conflict/version resolver.
3. `SimulatedSink.commit` runs synchronously and returns after updating the map. Asynchronous RPCs to a real sink can time out before or after commit; production code must handle **COMMIT_UNKNOWN**.
4. The demo processes a single partition with contiguous offsets 0–4 sequentially. With multiple partitions or non-contiguous offsets, use the source's checkpoint/ack protocol rather than a single shared counter.
5. The demo keeps the invalid record `FAILED/BAD_AMOUNT` as a "published" decision in the simulated sink. Production must ensure the **quarantine/decision ledger** is durably stored before acking past failed records.
6. There are no multi-sink transactions, watermarks, keyed state, concurrency, or backpressure. This example proves **distinct milestones**, not a complete production streaming system.
7. `classify` validates amount before the `CANCELLED` policy. Another system might choose a different order, but must publish a consistent rule so a record is never both rejected and failed.
8. `BigDecimal` uses two decimal places in the example; multi-currency revenue must separate keys or convert under an explicit policy rather than summing blindly.

## 9. Counting Correctly: Input, Accepted, Processed, Published, and Acknowledged

A dashboard might display:

```text
source_fetched_attempts = 1,200
logical_input_unique    = 1,000
processing_attempts     = 1,080
classified_terminal     = 1,000
sink_committed_decisions= 1,000
source_acknowledged     = 1,000
```

This is **an example of different units**, not six subsets of the same sum. There can be multiple fetch/processing attempts due to replay; a logical input may be reprocessed without creating a new decision at the sink.

### Boundaries for Each Counter

| Metric | What Does It Count? | Can It Increase on Retry? |
| --- | --- | --- |
| `fetched_attempts_total` | Message deliveries handed by source/client in attempts | Yes |
| `admitted_unique_total` | Logical requests/records for which the service accepted responsibility | No, if idempotency is properly scoped |
| `processing_attempts_total` | Number of processing executions | Yes |
| `classified_records_total` | Logical records with a final decision in the considered snapshot | No, when considering a single committed version |
| `staged_output_rows` | Rows/artifacts awaiting commit | May include leftovers from failed attempts |
| `published_output_rows` | Published rows/artifacts by version | Depends on upsert/correction; do not blindly add attempts |
| `acknowledged_source_records` | Logical source positions acknowledged within scope | Should not be re-incremented after restart |
| `replayed_total` | Detected replays or reprocessings | Yes |
| `quarantined_committed_total` | Failed records durably stored per policy | Should not multiply logical records |
| `commit_unknown_total` | Commit attempts with undetermined outcome | May require reconciliation |

**Never equate `processed = input` as proof that a report has appeared.** Algorithmic correctness and publication correctness are two separate conditions.

### Per-Stage Reconciliation Equations

For a fully classified batch where every record receives exactly one disposition:

\[
N_{\text{input}}
=N_{\text{success}}+N_{\text{rejected}}+N_{\text{failed}}.
\]

If unprocessed records remain because the job stopped:

\[
N_{\text{expected}}
=N_{\text{attempted unique}}+N_{\text{unprocessed}},
\]

**only when** the source manifest/snapshot gives a reliable `N_expected` and the two sets are defined as non-overlapping. Do not relabel `unprocessed` as `failed`.

At publication, you must also check **conservation between decisions and sink**:

\[
N_{\text{committed decisions}}
=N_{\text{success published}}
+N_{\text{rejected audited}}
+N_{\text{failed quarantined}},
\]

if the system requires durably persisting all three groups and each group stores a single decision. If a SUCCESS produces multiple rows after a join/fan-out or an aggregate group represents many events, **the output row count** no longer equals the input record count; use lineage and contribution counts as well.

## 10. Cardinality: Processing One Record Does Not Necessarily Publish One Row

A pipeline can turn N inputs into K outputs through valid operations:

| Stage | Cardinality Relationship | Reconciliation Method |
| --- | --- | --- |
| One-to-one `map` | One input → one output on success | Before/after counts with separate error path |
| `filter` | One input → 0 or 1 output | `pass + reject = eligible input` |
| Dedup | One message → accepted or duplicate/conflict | Separate messages from unique event IDs |
| `flatMap` | One input → 0..n outputs | `Σ fanout(i)`, do not force output=input |
| Inner join many-to-one | One input → 0 or 1 match | `matched + unmatched = candidate input` |
| Join one-to-many | One input → multiple matches | Verify uniqueness/reference cardinality |
| Group/aggregate | N accepted contributions → K groups | `Σ groupCount = N accepted contributions` |
| Top-K | Keep only selected candidates | Record candidate count and selection policy |
| Sliding window | One event → multiple window contributions | Count assignments, not just raw records |
| Correction | A newer event may supersede an older event | Record delta/upsert/retraction; do not sum two snapshots |

For example, 1,000 orders grouped by region produce 12 report rows. `published_rows=12` is correct if the sum of `groupCount` equals the number of events accepted under policy. You must not claim 988 records were "unprocessed" just because the output no longer has one row per order.

### Reconciling Monetary Amounts Independently of Counts

Even if every record has a decision, revenue can be wrong due to:

- Row multiplication in a one-to-many join.
- Mixing different currencies.
- Summing both old and new revisions.
- Retries creating duplicate contributions.
- Rounding errors in local/global aggregates.
- Assigning the wrong event-time window.

For a finalized set of contributions in the same currency unit:

\[
\sum_{\text{accepted logical events}}\mathrm{amount}
=
\sum_{\text{committed groups}}\mathrm{amountTotal},
\]

when each accepted event contributes exactly once to exactly one group. With sliding windows or corrections, compare according to the corresponding **contribution set and update rules**.

## 11. At-Most-Once, At-Least-Once, and Exactly-Once by Scope

These three terms describe **processing/delivery guarantees within a defined boundary**, not automatic quality labels applied to an entire product.

| Model | Common Pattern | Risks / Conditions |
| --- | --- | --- |
| **At-most-once** | Ack/commit source before side effects are guaranteed durable | May drop results if crashing after ack |
| **At-least-once** | Commit effects first, then ack source | May replay; requires idempotency/dedup so effects do not multiply |
| **Exactly-once effects** | Coordinate source position, state, and sink via transactions/checkpoints or a proven idempotent protocol | Must examine **every component** plus retention/ID/version limits |
| **Best effort** | Unclear commits, ad-hoc retries/cleanup | Cannot promise exact counts or durability |

**Do not confuse an exactly-once processing attempt with an exactly-once effect.** An event may be processed twice in RAM due to replay, yet produce only one committed business result thanks to an idempotent sink. Conversely, each worker running only once does not prove a side effect appears exactly once if transactions or acknowledgments fail.

### Where Does Idempotency Belong?

- **Source admission:** the same request/idempotency key does not create two jobs.
- **Record processing:** the same logical event/revision does not create two final business decisions.
- **Partial aggregate:** the same logical source range is not merged twice when a worker retries.
- **Sink:** the same contribution ID/upsert version does not add twice.
- **Output publication:** readers see only a committed report version.

Idempotency at one layer does not automatically protect other layers. For example, a sink preventing duplicates by `sourceOffset` on partition 0 still fails if a duplicate arrives on partition 1 with a different offset: you need a shared business identity if the contract requires uniqueness by event ID.

## 12. When Commit Times Out: You Need an "Unknown" State

A `commit()` RPC can behave as follows:

1. Client sends request.
2. Server applies the transaction.
3. Server sends response.
4. Network drops before the response reaches the client.

From the client's perspective, a timeout **does not prove** the transaction failed. Retrying `total = total + 100` may add the effect a second time.

A safe protocol can:

- Attach a durable `operationId` or logical contribution ID to the command.
- Allow the client to query whether `operationId` has committed.
- Use versioned/fenced upserts or unique constraints inside a transaction.
- Retry **the same operation ID** with idempotent semantics.
- If still unresolved, record `COMMIT_UNKNOWN` and block reporting a definitive status until reconciled.

### Why "SET" and "ADD" Behave Differently

`SET total = 100` by key/version can be idempotent when replaying the same version, though stale updates overwriting newer ones remain an issue. `ADD total += 100` is not idempotent if executed twice. However, merely replacing `ADD` with `SET` is insufficient when partials from multiple sources must be merged; you need proper state, contribution IDs, and ordering/versioning design.

### Outbox, Inbox, and Transactional Sinks

Some systems use a **transactional outbox**: within the same DB transaction, write both the business state change and an outbox row to publish. A publisher reads the outbox and sends to a broker; consumers still must handle duplicates per contract because broker send/ack steps can still retry. **An outbox narrows an inconsistency gap**; it does not automatically create end-to-end exactly-once across all external systems.

A **transactional inbox/idempotency table** can record "operation ID applied" in the same transaction as updating totals. On retry, the system looks up that key and skips re-applying. Keys must live long enough for retention/replay and must resolve payload conflicts; expiring them early lets duplicates slip through.

## 13. Batch: "Finished Reading Files" Is Not "Published Report"

In bounded batch jobs, publication is commonly designed around three areas:

1. **Input snapshot/manifest:** describes the run's full source scope.
2. **Staging:** parts/intermediate results written before publication.
3. **Published version:** an authoritative transaction/manifest pointing to verified results.

```mermaid
flowchart TD
    A["Input manifest / source version"] --> B["Parse - Validate - Normalize"]
    B --> C["Filter / Dedup / Join / Group"]
    C --> D["Staging partition outputs"]
    D --> E{"Count, amount, schema, checksum PASS?"}
    E -->|No| F["FAILED / cleanup or retain staging per policy"]
    E -->|Yes| G["Commit manifest / transaction"]
    G --> H{"Commit confirmed?"}
    H -->|Yes| I["PUBLISHED: readers may view version"]
    H -->|Unknown| J["COMMIT_UNKNOWN: reconcile"]
```

### Avoiding Half-Written File Exports

If you write directly to `daily-report.csv` while consumers are reading it, readers may see an incomplete file. You can write to a staging file, close/verify it, and publish via an atomic move **if the filesystem and path support it**. With multiple files, you need an appropriate manifest/transaction; renaming each part individually does not make the whole set atomic.

### Retrying One Partition in Batch

Suppose out of 20 partitions, worker A created partition 7's part and crashed before the coordinator selected the committed attempt. Worker B reruns the same partition. If the final report lists both parts, revenue is doubled.

You need `jobId`, `sourcePartition`, `inputRange`, `attemptId`, and commit authority: **each logical partition range may have only one valid result selected** or be idempotently merged per protocol. An old attempt's artifact must never auto-publish merely because writing finished.

### Verifying Whole-Batch Status

If there are 1 million inputs, 995,000 classified, and 5,000 unread because the job failed, you must not report `COMPLETED_WITH_RECORD_ERRORS` as if all records were processed. Failed records that were decided/quarantined differ from unprocessed records. Reconcile `expected = classified + unprocessed` and verify all staging outputs before transitioning to PUBLISHED.

## 14. Streaming: Fetched Offset, Processed State, and Checkpoint

Unbounded streaming has no "end of all history." Systems reconcile by **offset range**, **micro-batch**, **checkpoint epoch**, or **event-time window** per policy.

For a single partition:

```text
Source offsets:
100, 101, 102, 103, 104

Fetched:     100,101,102,103,104
Processed:   100,101,102,104
Sink commit: 100,101,102,104
Pending:     103

Safe nextOffset: 103
```

Offset 104 having committed effects does not allow skipping 103. You need **a contiguous prefix of ack-eligible positions**; never use `maxCompletedOffset+1`. With multiple partitions, each partition maintains its own checkpoint; do not share a single offset across an entire consumer group.

### Keyed/Window State Must Checkpoint Together

A pipeline aggregating `(region, windowStart)` holds revenue state, dedup IDs, and watermarks. If the offset checkpoint advances to 105 while the keyed state snapshot only reflects up to 100, restarting from 105 can lose contributions 101–104.

Conversely, if state already reflects 101–104 while the offset remains older, replay can double-count when dedup is missing. Checkpoint frameworks must keep **source progress and operator state consistent**, and the sink must have matching commit semantics.

### Watermark Alone Is Not Publication Success

An event-time watermark indicates time progression and helps trigger windows. It **does not prove** every window result has committed to the sink or become visible downstream.

An idle partition can stall the combined watermark; if marked idle and the watermark jumps ahead, many windows may fire. Yet a late event arriving afterward may require corrections, upserts, or side outputs. Therefore distinguish:

- **Window computed:** accumulator produced a snapshot.
- **Window fired:** operator emitted an output record per trigger.
- **Window published:** sink accepted the output record by version/commit.
- **Window final per policy:** no further late corrections accepted, or past retention/allowed lateness per contract.

Do not use processing time after a restart to assign events to new windows; preserve `Instant eventTime` and version/late policies.

## 15. Distributed Processing: Unifying State Across Workers and Attempts

A multi-worker system can have different completion states for **the same logical task**.

```text
jobId=report-7, partition=2, range=[100,200)

attempt A:
  fetched 100..199
  processed 100..179
  staged partial
  crash

attempt B:
  fetched 100..199
  processed 100..199
  committed partial
```

If a dashboard sums `processed` across both attempts and reports logical processed = 180 + 100 = 280, the units are wrong. That measures **processing attempts**, not unique records in the logical range.

### Three Identifiers That Must Not Be Mixed

| ID | Role |
| --- | --- |
| `jobId/runId` | Processing scope or report version |
| `logicalTaskId/sourceRange` | Business contribution scope, which may be retried |
| `attemptId` | A specific execution attempt of a logical task |
| `ownerEpoch/fencingToken` | Write authority across rebalances/speculative execution |
| `eventId/revision` | Business identity for dedup/correction |
| `outputVersion/commitId` | Result version published by the sink |

**Attempt ID does not replace logical contribution ID.** Two attempts of the same task are not two independent sources of revenue. On retry, select one valid committed attempt or recognize duplicate partials so they are never merged twice.

### Fencing When an Old Worker Is Not Truly Dead

Worker A may be timed out by the coordinator yet still be alive and sending callbacks. Worker B has been granted new ownership and written output. Without fencing, A could overwrite or add another partial after B.

You need an owner epoch protocol, compare-and-set/versioning, or a transactional sink to reject outputs from stale owners and preserve the correct final result. Never assume canceling A guarantees A's side effects cannot happen.

## 16. Backpressure: "Accepted" Requires Quota and Responsibility

Backpressure, bounded queues, and spill directly affect what "accepted" means.

| Situation | What Can Be Stated with Certainty? | What Must Not Be Stated? |
| --- | --- | --- |
| Consumer fetched message into RAM | Source delivered message to attempt | "Processed/published" |
| Producer `offer` to RAM queue succeeded | Item is in the local queue | "Durably persisted across crashes" |
| Queue full, `offer` returned false | Item was **not** admitted to that queue | "Error handled" or "accepted" |
| Written to durable broker per commit policy | Queue system accepted responsibility per contract | "Downstream effects completed" |
| Local spill file closed | A temporary artifact handle was closed | "Durable recovery spool/transaction exists" |
| Worker called `sendAsync` | Send request was initiated | "Sink committed" |
| Sink received idempotent record and confirmed commit | Effect recorded per sink contract | "Source acked" |

For sources that cannot be paused, choose between durable buffering, admission rejection, or a **published loss policy**. You cannot both promise "every message was safely received" and silently drop items when RAM fills up.

### Drops and Coalescing Also Need Clear Dispositions

If policy allows dropping debug logs under overload, record `DROPPED_BY_POLICY` with counts and reasons. For state snapshots, multiple updates can be coalesced by `key+revision`; however, that preserves only **the final state per contract**, not history.

Do not coalesce payment commands `+100, -50, +30` by "keeping the latest update" when the total must reflect all three. An aggregation is valid only when summaries preserve sufficient information and contribution identities, including retries and corrections.

### "Accepted" Can Carry Legal or Business Obligations

In systems with SLAs or audits, returning accepted is a commitment of responsibility. Without durable storage and sufficient quota, **rejecting admission with retry capability** can be more honest and safer than returning success and losing data if the process dies.

## 17. Reconciling Multiple Sinks and Publishing a Consistent Snapshot

Suppose a `PAID` event must write to:

- Transaction history for auditing.
- Regional revenue.
- Downstream notification event.

If all three are updated via three independent systems, a mid-way failure can leave:

```text
history committed    = yes
revenue committed    = yes
notification publish = unknown
```

No automatic atomic transaction spans all three systems. Choose a protocol:

1. One internal source of truth / transaction as the commit boundary.
2. Outbox/changelog to re-emit missing side effects.
3. Idempotency keys and versions downstream.
4. Cross-system reconciliation by commitId/eventId.
5. An aggregate status showing which side effects are pending and which are complete.

If users define "report published" as **the report page is downloadable**, it does not necessarily have to wait for email notifications; email can track its own state. However, if the contract requires both audit and balances to be consistent before returning success, you cannot declare PUBLISHED when only one of the two committed.

### State Names That Avoid Confusion

- `ACCEPTED`: responsibility accepted.
- `PROCESSING`: currently executing.
- `COMPUTED`: computed in RAM.
- `STAGED`: temporary artifact exists.
- `VALIDATED`: passed verification checks.
- `PUBLISHED`: readers have results per commit protocol.
- `NOTIFICATION_PENDING`: secondary work pending, not equated with publication.
- `COMMIT_UNKNOWN`: reconciliation needed.

Do not use bare `DONE` or `OK` in logs for the whole workflow; those words say nothing about which milestone completed.

## 18. Evidence, Lineage, and Auditability

To answer "where did event e42 go?", a useful decision/audit ledger should contain:

| Field | Purpose |
| --- | --- |
| `sourceId`, partition, offset/file row | Trace back to source data |
| `eventId`, `revision`, tenant | Logical identity and version |
| `runId`, `attemptId`, `ownerEpoch` | Distinguish reprocessing and worker ownership |
| `schemaVersion`, `ruleVersion` | Reproduce parse/filter decisions |
| `referenceVersion` | Reproduce join/enrichment |
| `disposition`, `reasonCode` | SUCCESS/REJECTED/FAILED and reason |
| `processedAt` and `eventTime` | Separate processing time from event time |
| `stagingRef`, `outputVersion` | Link to written artifacts |
| `commitId`, `sinkStatus` | Publication evidence and uncertain outcomes |
| `checkpointEpoch` or source cursor | Identify safe resume point |
| `checksum/fingerprint` if needed | Check consistency, detect payload conflicts |

Do not log full personal/sensitive payloads to dashboards. Use IDs/fingerprints and a lineage store governed by access control, retention, encryption, and auditing. Deleting temporary staging data after commit does not permit deleting the decision ledger/checkpoint needed to prove results.

### Same ID, Different Payload

A request idempotency key or event ID may be reused with different data. Never silently treat it as a safe duplicate. Reject with `CONFLICT`, use revision/authority to select a winner, or route to quarantine per policy. A sink that only stores `idSeen=true` without checking version/fingerprint can mask conflicting data.

## 19. Testing the Boundaries, Not Just the Happy Path

Test suites should inject failures in every gap between critical operations, then recover from **the corresponding durable state**, not just RAM variables.

| Scenario | Fault Injection | Required Outcome |
| --- | --- | --- |
| Fetch before admission | Crash after poll | Source can redeliver; do not falsely report durable acceptance |
| Durable admission before processing | Stop worker after queue commit | Job remains processable after restart |
| Processed in RAM before staging | Crash before write | Recompute; do not treat as PUBLISHED |
| Incomplete staging | Half-written file/output part | Readers do not see final result |
| Validation failure | Wrong sum/count/schema | Do not commit manifest |
| Sink commit succeeded, source ack missing | Inject crash | Replay does not double-count contributions |
| Sink commit timeout | Drop response | COMMIT_UNKNOWN / lookup by idempotency |
| Ack before sink (flawed simulation) | Crash after ack | Test exposes potential output loss |
| Duplicate at same offset | Resend identical decision | One committed logical decision |
| Duplicate ID at different offset | Source replay/repartition | Business dedup by identity |
| Same ID, different payload | Event conflict | Do not silently ignore the conflict |
| Filtered record | Valid `CANCELLED` | REJECTED with reason; zero monetary contribution |
| Schema-invalid record | Bad amount | FAILED/quarantine if policy permits |
| Quarantine failure | DLQ unavailable | Do not ack record without required durable decision |
| Incomplete batch read | Only 40/100 processed | INCOMPLETE; 60 are unprocessed, not failed |
| Partition retry | A crashes, B commits | Do not combine counters/partials from both attempts into final |
| One-to-many join | One input yields 3 outputs | Reconcile by fan-out; do not report false record loss |
| Group into fewer rows | 1,000 events into 12 groups | `Σ groupCount` reconciles against accepted |
| Late event | Window already fired on-time | Correction/drop per policy, explicit versioning |
| Rebalance while old worker writes | Owners A/B race | Fencing blocks stale commits |
| State/offset mismatch | Stale state snapshot, newer offset | Test detects lost/doubled totals |
| Spill/disk full | Cannot stage/queue further | Clear backpressure/failure, no fake accepted |
| Re-run same input | Same snapshot and policy | Business-equivalent output version |
| Dual-sink partial failure | Audit commits, aggregate fails | Do not declare both succeeded |
| Reader inspects staging | Simulate partial upload | No PUBLISHED before manifest/commit |
| Crash during cleanup | Temp files remain | Orphan reaper cleans by owner/retention; output stays safe |

### Invariant 1 — Never Transfer Responsibility Before Sufficient Evidence

If an API promises **durable acceptance**, there must be a durable log/transaction/record from which to continue processing or report status. A RAM entry does not satisfy that promise.

### Invariant 2 — Publish Only When Conditions Hold

An output version in `PUBLISHED` state must correspond to a valid commit/manifest that passed required validation and ownership checks. Never mark published merely by incrementing `processedCount`.

### Invariant 3 — Source Ack Never Overtakes Durable Decisions

For a partition using prefix-based checkpoints, every source record before `nextOffset` must have its required effects/decisions committed or covered by a matching recovery protocol. Never ack past a pending record.

### Invariant 4 — Replay Does Not Alter Business Results

For the same logical contribution ID, reprocessing must not add a new contribution to revenue. `processing_attempts` may increase, while `committed_unique_contributions` must not.

### Invariant 5 — Completion Requires Full Coverage

For a finite input snapshot, total finally classified logical records plus remaining unprocessed records must equal expected scope, assuming a reliable snapshot/manifest. Never use post-group output row count directly as the denominator.

### Invariant 6 — Distinguish Meanings of "Present"

Presence of a staging object, a pending transaction, a DB primary commit, and replica-visible results are states with different scopes. Tests must match what clients are genuinely allowed to expect under the consistency contract.

## 20. Resources, Performance, and Trade-Offs of Result Guarantees

Stronger guarantees usually require extra state/IO:

| Mechanism | Cost | Benefit |
| --- | --- | --- |
| Durable admission | Write log/queue before ack | Never accept responsibility without a recovery path |
| Decision ledger | Store per-record reasons/lineage | Auditing and missing/duplicate reconciliation |
| Idempotency table | Lookup/write keys and versions | Prevents duplicate effects on retry |
| Sink transaction | Commit/rollback and locks/IO per system | Atomic state within transaction scope |
| Checkpoint state | Snapshots/changelogs, CPU/disk | Consistent restore of offsets and state |
| Staging + manifest | Temporary storage, validation/commit | Prevents readers from seeing half-finished reports |
| Quarantine/DLQ | Extra side-output writes, retention | Evidence and data repair path |
| Fencing/versioning | Metadata/coordination | Prevents stale attempts writing after rebalance |
| Reconciliation | Reference reads, compute, monitoring | Detects/resolves uncertain states |

### Do Not Equate Throughput with Committed Results

A worker may `map` 100,000 records/s while the sink commits only 20,000 records/s. If a dashboard shows **processed throughput** as pipeline throughput, operators may miss a growing backlog.

Measure:

- `input_fetched_rate`, `admission_committed_rate`.
- `processing_attempt_rate` and `classification_terminal_rate`.
- `sink_committed_rate` and `publication_latency`.
- `source_checkpoint_lag`, `queued_inflight_count`.
- `commit_unknown_count`, `replay_rate`.
- `reconciliation_gap` by scope/version.

### Budgeting Idempotency and Retention

A table storing every event ID forever can grow unboundedly. Yet deleting IDs while the source can still replay breaks deduplication. Choose retention based on **max replay horizon, backfill policy, correction state**, and audit needs—never pick a small TTL solely to save disk space.

### Backpressure Protects Admission Obligations

When downstream slows down, producers/consumers must wait, reject at the admission boundary, or buffer into bounded durable storage. Do not grow worker counts or queues without bound just to push `receivedCount` up quickly. A system serves reliably when **work units carry proof through every milestone**, not when logs merely increment fast.

## 21. Design Checklist for a New Pipeline

Before implementation, answer:

1. **What is the data unit?** HTTP request, broker message, logical event, transaction, aggregate contribution, or output row?
2. **Where is the admission boundary?** Read, enqueued in RAM, written to durable log, or confirmed transaction?
3. **What does "processed" mean?** Parsed, classified, keyed state updated, or sink committed?
4. **What does "published" mean?** File manifest, DB transaction, downstream event, or visible on a user screen?
5. **Who owns state?** Run, partition, task attempt, owner epoch, or framework?
6. **What does the checkpoint represent?** Next offset, opaque cursor, committed manifest chunks; per-partition scope?
7. **What happens on a crash at each step?** Where does replay start, what can duplicate, what can be lost?
8. **Is there an idempotency key?** How are payload/version conflicts detected? How long is retention?
9. **If the sink times out, who confirms commit?** Is there an operation ID, status lookup, or reconciliation procedure?
10. **If a record is filtered/errored, is there a durable side output?** When is acking past it allowed?
11. **How do joins/groups/windows change row counts?** Are count/amount invariants defined in the right unit?
12. **What consistency do multiple sinks need?** Which is the source of truth, and which is handled asynchronously?
13. **On shutdown or rebalance?** Are in-flight items drained, checkpoints safe, and old owners fenced?
14. **When upstream is too fast?** Are backpressure, admission rejection, and durable spill/quotas designed?
15. **Where is audit evidence?** How are source/version/decision/output commits linked?
16. **Which tests prove the result?** Are there real crash tests before/after sink, missing ack, duplicates, conflicts, partial reports, and recovery?

If publication boundaries cannot be answered, naming a state `SUCCESS` creates a false promise for data consumers.

## 22. Practical Exercises

A retail system runs concurrently:

- **End-of-day batch:** 30 files, each with millions of orders. Outputs are revenue by `(region, businessDay, currency)` and a per-record decision table.
- **Online streaming:** three payment event partitions, joined with a versioned reference table, grouped into 5-minute event-time windows to update a dashboard.
- **Report generation API:** HTTP request returns a jobId, worker runs asynchronously, and the final result is stored under a manifest version.

The system encounters these situations:

1. The API returns "accepted" right after placing the job in RAM; the server crashes before durable queueing.
2. The batch reads all 30 files, yet one worker has not finished writing the final part.
3. A payment event updates the DB, then the consumer crashes before checkpointing.
4. An event with the same ID appears in another partition after rebalance with a new revision.
5. A window has fired on-time, then a valid late event arrives needing an update.
6. The audit sink committed, the dashboard sink timed out, so whole-job status is uncertain.
7. The source overloads, RAM queues fill up, and disk spool nears its quota.
8. Old worker A still sends callbacks even though worker B acquired a new owner epoch.

Requirements:

1. Define **fetched/received**, **admitted durable**, **processed**, **staged**, **published**, and **acknowledged** for each channel. Specify the action transitioning each state.
2. Design `jobId`, `eventId`, `revision`, `sourcePosition`, `attemptId`, and `commitId`; explain why each ID has a distinct scope.
3. Fix the API to return `ACCEPTED` only with durable proof, or return appropriate rejection/retry responses when responsibility is not yet accepted.
4. Draw the job state machine including `ACCEPTED → RUNNING → VALIDATED → COMMITTING → PUBLISHED`, plus `FAILED/CANCELLED/COMMIT_UNKNOWN`.
5. Design staging + manifest for the 30 files so readers never see missing parts; explain how a retried part is handled.
6. Identify the safe checkpoint if streaming fetched 100–110 while 106 is retrying and 107–110 already have sink effects. Why not commit 111 immediately?
7. Design an idempotent sink for payment events handling same-payload duplicates and differing-payload conflicts/valid revisions.
8. Design a transaction/operation ID to recover after DB commit timeouts; explain handling when commit status remains uncertain.
9. Distinguish a quarantined `FAILED/BAD_AMOUNT` record from an unprocessed record due to a crash; what is the corresponding count reconciliation formula?
10. Explain why 1 million inputs producing 20 `groupingBy` rows does not mean 999,980 records were lost. Propose count/amount invariants per currency.
11. Propose a checkpoint covering source offsets, dedup state, keyed-window aggregates, rule/reference versions, and watermarks.
12. Design owner epoch/fencing so late callbacks from worker A cannot publish stale output after B begins.
13. Choose a backpressure/admission policy when RAM queues fill, disk spool hits quota, and broker retention nears expiry—without fake acceptance.
14. Build a dashboard covering fetched attempts, admitted unique, processed attempts, classified terminal, committed decisions, published versions, acknowledged positions, in-flight, replay, and commit unknown.
15. Write at least 12 fault-injection cases covering gaps before/after admission, classification, staging, sink commit, checkpointing, rebalance, and reader visibility.
16. Write a short *runbook*: when the UI reports "processed" yet no report appears, what order do you check, how do you verify publication, and how do you avoid double counting on retry?

**Completion criteria:** a reviewer can answer **which milestone a specific record is at, why that milestone was confirmed, when readers may consume the result, what side effects a retry can cause, and what evidence proves no data was lost or doubled**.

## Takeaways

**Ingestion, processing, and publication are three distinct assertions about the same pipeline.** Fetched/read does not prove the service took durable responsibility; parsed/normalized/grouped in RAM does not prove the sink committed; staged does not prove readers see a complete output. Even after sink commit, the source may remain unacknowledged, so retries can redeliver events.

In DATA_PROCESSING, define clear boundaries for admission, terminal decisions, staging/validation, commit/publish, and acknowledgment/checkpointing by **explicit data unit and scope**. Combine idempotency, transactions or manifests, owner fencing, keyed/window state, backpressure, and audit ledgers. **A trustworthy system not only reports how many items were read or processed, but proves which results are published, which remain pending, which errors are unresolved, and how it recovers without losing or multiplying business contributions.**
