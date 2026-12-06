# Hung transactions, fencing, and blocked read_committed consumers

Kafka transactions enable atomic writes across multiple records and consumer offsets. However, every transaction must finish with a commit or abort. If a producer holds a transaction open too long, the broker expires and aborts it; an older producer can be fenced when another producer initializes the same `transactional.id`; and `read_committed` consumers can temporarily stall behind an unfinished transaction on the same partition.

These three symptoms frequently appear together yet require layer-specific diagnosis. Hung transactions involve producer lifecycles and the transaction coordinator. Fencing involves epochs and ownership of `transactional.id`. Blocked consumers involve the partition's last stable offset (LSO). Increasing consumer timeouts or switching to `read_uncommitted` does not fix an unclosed transaction.

## 1. Understanding transactions and LSO

### 1.1. Transaction lifecycle

Transactional producers use a stable `transactional.id` so brokers recognize a logical producer across restarts. The producer calls `initTransactions()`, begins a transaction, writes one or more records, and concludes with `commitTransaction()` or `abortTransaction()`.

```java
producer.initTransactions();

try {
    producer.beginTransaction();
    producer.send(new ProducerRecord<>("orders", "order-42", "created"));
    producer.send(new ProducerRecord<>("order-audit", "order-42", "created"));
    producer.commitTransaction();
} catch (Exception ex) {
    // Handle according to exception type and producer state.
    throw ex;
}
```

This is a flow sketch; real error handling must separate recoverable exceptions from fatal ones like fencing. Never let any code branch exit while leaving a transaction open on the producer. Every path must reach a clear outcome: commit, abort, or close the producer so the coordinator can reclaim the transaction on timeout.

Brokers run a transaction coordinator that tracks transaction state and producer epochs. Transaction state is persisted in the internal `__transaction_state` topic. The coordinator registers partitions participating in a transaction and later writes commit or abort transaction markers so consumers distinguish committed records from aborted ones.

### 1.2. Why read_committed may return no new records

Each partition maintains a high watermark (HW), marking data replicated enough to satisfy partition durability rules. `read_committed` consumers are additionally bounded by the last stable offset (LSO). LSO is the safe boundary for returning records whose transaction outcome is known; the earliest open transaction on a partition holds LSO behind newer records.

Example partition offset layout:

```text
Offset:   100       101        102        103        104
          |         |          |          |          |
          A         B          C          D          E
                    \__________/
                     transaction T1

T1 is open; record 102 has no commit/abort marker yet.
LSO can stay at 101 even though HW has reached 105.
```

In this example, a `read_committed` consumer can read records before LSO, yet cannot receive records behind the unfinished transaction. Once T1 commits or aborts and its marker is written, LSO advances and the consumer resumes reading. This block is per partition: one partition with an open transaction can stall while other partitions of the same topic keep progressing.

`read_uncommitted` can read uncommitted or aborted records, making it useful for certain diagnostic steps. It is never a production fix if business contracts require processing only committed data. Reading an uncommitted record risks triggering side effects for data that eventually aborts.

## 2. Identifying hung transactions

Transactions can remain open for several reasons:

- Application calls `beginTransaction()` yet has a code path that fails to commit or abort.
- Slow/hung business logic, database calls, or HTTP calls run inside the transaction.
- Retries or backoffs occur inside the transaction, pushing duration past `transaction.timeout.ms`.
- Producer crashes, loses connectivity, or stops before finishing the transaction.
- The transaction coordinator or the leader of a `__transaction_state` partition is unavailable.
- Brokers lack replicas/ISR for the internal transaction state topic or transaction markers.
- An older producer remains alive after failover/restart and keeps sending commands with a stale epoch.

### 2.1. Measuring transaction open duration

Log at least these milestones per transaction:

| Milestone | Details to record |
|---|---|
| Start | `transactional.id`, producer instance, timestamp of `beginTransaction()` |
| Record writes | Topic/partition, record count, send duration, and callback results |
| Completion | Commit/abort start timestamp and final outcome |
| Failure | Exception class, message, producer epoch if available, related coordinator/broker |
| Impact | Affected partitions, consumer lag, and duration LSO stopped advancing |

Never log sensitive payloads merely to diagnose transactions. Use correlation IDs or business transaction IDs to link producer, coordinator, and consumer logs.

Compare transaction open time against the producer's `transaction.timeout.ms`. This setting must fall within the broker's `transaction.max.timeout.ms`. When a producer exceeds the transaction timeout, the coordinator aborts the transaction; writing and replicating transaction markers still takes time, so LSO may not jump forward at the exact instant of timeout.

### 2.2. Checking the transaction coordinator and internal topic

If multiple `transactional.id`s fail together or transactions cannot commit/abort, inspect the coordinator broker and the internal `__transaction_state` topic:

- Do `__transaction_state` partitions have leaders?
- Does ISR satisfy `transaction.state.log.min.isr`?
- Do brokers hold enough replicas for `transaction.state.log.replication.factor`?
- Do broker logs show coordinator loading, state log, timeout, leader election, or transaction marker errors?
- Is the cluster under-replicated or missing brokers simultaneously?

In small local-development clusters, production-oriented default replication values may not fit. Lowering replication factor/min ISR for test clusters must be deliberate; never weaken production durability settings just to make transactions run again.

The transaction coordinator is whichever broker leads the corresponding `__transaction_state` partition. Therefore, inspect not only the broker receiving producer requests, but also the broker leading that state partition and cluster-wide metadata/leader election health.

## 3. Fencing and producer epochs

### 3.1. Fencing protects against zombie producers

Kafka increments the producer epoch whenever a new producer initializes the same `transactional.id`. Any older producer using a lower epoch is fenced. This prevents a stale instance from writing after the application transfers ownership of a logical producer to a new instance.

Fencing commonly occurs when:

- Two instances run concurrently with the same `transactional.id`.
- Multiple pods share a single static `transactional.id`.
- A rollout starts a new producer before the old producer shuts down.
- An old producer hangs or experiences a network partition, then resumes sending after a replacement initialized.
- The application reuses a transactional ID across independent logical producers.

`ProducerFencedException` is fatal for the fenced producer. That producer cannot continue the transaction by retrying the same call. Close/stop the old producer, fix instance lifecycle management, and let the new producer own the transactional ID as designed. Never catch and ignore the exception to keep sending.

### 3.2. Rules for naming transactional.id

`transactional.id` must remain stable across restarts of the same logical producer so Kafka can recognize and fence old sessions. At the same time, it must be unique across concurrently active logical producers.

| Design | Assessment |
|---|---|
| Each pod has its own ID, stable across restarts of that pod | Good when instance identity is persistently managed |
| All pods share `orders-producer` | Broken under concurrent runs; pods fence each other |
| Generate a brand-new random ID on every startup | Avoids concurrent collisions yet loses fencing/recovery of the prior logical producer and can leave transactions waiting to time out |
| One ID per independent shard/worker, exclusively assigned | Good if the system enforces one active owner at a time |

In orchestrated environments, base identity on the runtime model: StatefulSet ordinals, shard assignments, or controlled ownership leases. Do not merely embed random hostnames if your goal is tracking the same logical producer across restarts.

### 3.3. Spring Kafka transaction ID prefix

Spring Kafka uses `transactionIdPrefix` to generate transactional IDs for producers cached by the producer factory. The prefix must be unique across application instances. Example:

```yaml
spring:
  kafka:
    producer:
      transaction-id-prefix: ${INSTANCE_ID}-orders-tx-
```

`INSTANCE_ID` must be assigned uniquely per running instance and remain stable according to your restart policy. Never let all replicas inherit a shared default such as `local` in production. When multiple transactional producers run concurrently inside one instance, Spring Kafka manages suffixes to assign distinct IDs within that prefix.

When using transactions in Spring Kafka, configure `KafkaTransactionManager` and use `KafkaTemplate`/listener containers via framework transaction support. Never manually create an extra producer outside the factory sharing a transactional ID with the container.

## 4. Handling producer errors properly

### 4.1. Distinguishing fatal errors from abortable errors

Not every exception inside a transaction shares the same recovery path.

| Error category | Action |
|---|---|
| `ProducerFencedException` or fatal epoch error | Producer lost ownership; close producer and initialize a valid replacement |
| Serialization or validation error before sending | Fix data/contract; abort the current transaction |
| Transient send error or broker timeout | Assess producer and transaction state; retry only when API/state allows |
| `commitTransaction()` timeout | Do not assume committed; per client API guidance, abort if producer state permits and handle uncertain outcome via idempotency |
| Coordinator unavailable | Check coordinator/state topic; bounded retries per client mechanics, watch transaction timeout |

A Kafka producer can enter a fatal state after certain errors. On fatal errors, call `close()` and construct a new producer with valid identity; never call `beginTransaction()` again on a failed producer.

### 4.2. Example transaction handling with KafkaProducer

The snippet below illustrates handling structure. In real applications, classify exceptions per your Kafka client version and ensure `close()` runs whenever the producer is no longer usable:

```java
KafkaProducer<String, String> producer = createTransactionalProducer();
producer.initTransactions();

try {
    producer.beginTransaction();
    producer.send(new ProducerRecord<>("orders", "order-42", "created"));
    producer.commitTransaction();
} catch (ProducerFencedException | InvalidProducerEpochException fatal) {
    // This producer no longer owns transactional.id.
    producer.close();
    throw fatal;
} catch (KafkaException recoverableOrFatal) {
    try {
        producer.abortTransaction();
    } catch (ProducerFencedException | InvalidProducerEpochException fenced) {
        producer.close();
        throw fenced;
    }
    throw recoverableOrFatal;
}
```

This is a discussion skeleton, not a universal policy for all exceptions. `KafkaException` can represent either a fatal or non-abortable error; before calling `abortTransaction()`, confirm the producer remains valid and in an abortable state. Exceptions like fencing or invalid epoch are fatal and must not enter standard abort handling. If `commitTransaction()` times out, follow the Kafka client's contract; never blindly re-trigger external side effects.

In production, close producers in `finally` or lifecycle hooks and never retain fenced instances. Avoid immediately spawning a new producer with the same transactional ID from multiple threads or instances without single-owner guarantees.

## 5. Setting a sensible transaction timeout

Producers use `transaction.timeout.ms` to bound how long the coordinator waits for a transaction to finish. Brokers cap the maximum via `transaction.max.timeout.ms`. Pick a timeout based on p99 transaction duration, expected retries, and recovery needs; never raise it indefinitely to hide hung code paths.

```java
props.put(ProducerConfig.TRANSACTIONAL_ID_CONFIG, transactionalId);
props.put(ProducerConfig.TRANSACTION_TIMEOUT_CONFIG, 120_000);
props.put(ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG, true);
props.put(ProducerConfig.ACKS_CONFIG, "all");
```

The 120-second example is illustrative only. Brokers must permit this value; if it exceeds `transaction.max.timeout.ms`, the broker rejects the config or transaction initialization. In Spring Boot, pass producer settings via `spring.kafka.producer.properties` matching your Spring Boot version.

Guidelines:

- Keep transactions short; avoid slow external calls inside transactions unless necessary.
- Set timeouts on every dependency and on overall processing.
- Never retry for minutes inside an open transaction.
- Pick `transaction.timeout.ms` large enough for legitimate traffic while still letting brokers reclaim hung transactions promptly.
- Monitor transaction timeouts and open transaction counts after every deployment.

For long-running workflows, split work into smaller transactions with checkpoints/idempotency or use an outbox/workflow pattern. A long-lived Kafka transaction is not a distributed lock for long jobs.

## 6. Diagnosing blocked read_committed consumers

### 6.1. Separating blocked partitions from non-polling consumers

When a `read_committed` consumer polls continuously yet receives no new records, verify:

1. Has the consumer been assigned partitions without continuous rebalances?
2. Are log end offset/HW advancing while committed offset and consumed records stay flat?
3. Is there an open producer transaction on that partition?
4. Is LSO pinned at the offset of an unfinished transaction?
5. Has the coordinator finished writing and replicating commit/abort markers?

A `read_committed` consumer can return empty batches even when producers have written newer records behind the block. That does not mean the topic is empty. While one partition stalls at LSO, other partitions can still read normally.

### 6.2. Controlled isolation level comparison

In an isolated diagnostic check, you can run two independent consumer groups:

```java
readCommittedProps.put(ConsumerConfig.ISOLATION_LEVEL_CONFIG, "read_committed");
readUncommittedProps.put(ConsumerConfig.ISOLATION_LEVEL_CONFIG, "read_uncommitted");
```

If `read_uncommitted` sees new records while `read_committed` does not, this signals an open transaction/LSO block. However, this comparison alone does not identify which transaction is hung; correlate producer `transactional.id`, coordinator logs, and partition state. Use `read_uncommitted` strictly for diagnosis, never as a workaround for business flows requiring committed data.

Both consumers need separate group IDs so offsets stay independent. Both must subscribe/assign the exact partition, finish assignment, and poll with a timeout. Ensure older records or unrelated transactions do not skew your conclusion.

### 6.3. Reading broker logs and metrics

Search logs by `transactional.id`, producer ID, coordinator broker, and `__transaction_state` partition. Useful events include:

- Transaction start, commit, or abort.
- Transaction timeout and coordinator-initiated abort.
- Producer epoch increments or producer fencing.
- Coordinator loading/reloading transaction state.
- Errors writing transaction state or transaction markers.
- State topic partition leader loss, low ISR, or request timeouts.

Exact metric and MBean names vary across Kafka versions and monitoring stacks. Watch transaction coordinator metrics, active transactional ID counts, transaction start/end/timeout rates, request latency, request errors, under-replicated partitions, and ISR. Consult the metric/JMX catalog for your running version instead of assuming uniform names across releases.

To isolate the cause, align three timelines:

| Source | Question |
|---|---|
| Producer application logs | Which transaction started without finishing? Which instance owns the ID? |
| Broker/coordinator logs | Did the coordinator receive begin/commit/abort? Are there timeouts, fencing, or state log errors? |
| Consumer logs/metrics | Which partition is stalled? Is the consumer polling steadily and holding assignment? |

## 7. Safely recovering hung transactions and fencing

Follow this sequence:

1. **Determine scope:** capture blocked topics/partitions, `transactional.id`, producer instances, consumer groups, and when LSO stopped advancing.
2. **Identify owner:** find every instance configured with that transactional ID. Confirm whether multiple concurrent owners or an old instance remains running.
3. **Inspect coordinator:** locate the coordinator broker and `__transaction_state` partition health; fix broker/ISR faults before touching producers.
4. **Stop zombie producers:** if an instance was replaced, shut down the old instance so it stops sending and triggering further fencing.
5. **Initialize valid owner:** have the valid producer call `initTransactions()` with the logical owner's transactional ID; this fences stale producers and lets the coordinator resolve prior transactions.
6. **Wait for transaction completion:** verify commit/abort markers are written and LSO advances past the blocked offset.
7. **Verify consumer:** confirm `read_committed` resumes reading, and offsets and lag progress normally.
8. **Reconcile business state:** inspect event IDs/side effects for duplicates or out-of-sync external state.

Never manually delete `__transaction_state`, edit log segments to strip transaction markers, or relax production isolation levels to mask hangs. Those actions corrupt transaction state or expose uncommitted data to business consumers.

If the coordinator is unavailable, restore leader/ISR on the internal state topic first. If only one producer hung, recover its valid owner and fence that transactional ID cleanly. Do not reflexively restart the entire cluster without knowing which broker/coordinator is affected.

## 8. Spring Kafka: managing transaction lifecycles

### 8.1. Configuring the transaction manager

Spring Kafka configures transactional producers via `transaction-id-prefix`. With listener containers, the container can manage transactions for consume-process-produce flows. Example prefix config:

```yaml
spring:
  kafka:
    producer:
      transaction-id-prefix: ${INSTANCE_ID}-orders-tx-
    consumer:
      properties:
        isolation.level: read_committed
```

The prefix must be unique per application instance. `read_committed` consumers fit pipelines that must observe only committed transactions; if any transaction stays open long on a partition, record visibility latency rises with LSO.

### 8.2. Using KafkaTemplate in transactions

```java
@Service
public class OrderPublisher {
    private final KafkaTemplate<String, String> kafkaTemplate;

    public OrderPublisher(KafkaTemplate<String, String> kafkaTemplate) {
        this.kafkaTemplate = kafkaTemplate;
    }

    public void publish(OrderCreated event) {
        kafkaTemplate.executeInTransaction(operations -> {
            operations.send("orders", event.orderId(), toJson(event));
            operations.send("order-audit", event.orderId(), toAuditJson(event));
            return null;
        });
    }
}
```

`executeInTransaction` creates a transaction for Kafka operations inside the callback and commits upon completion; exceptions abort the transaction via framework handling. Keep callbacks short and avoid prolonged network/database calls inside them when unnecessary.

If an application coordinates databases and Kafka, `@Transactional` across two transaction managers does not create a distributed atomic transaction. Choose outbox/inbox or a recoverable coordination pattern. Kafka transactions ensure atomicity across Kafka operations enlisted in that transaction, including offsets in supported consume-transform-produce setups.

## 9. Symptom and resolution matrix

| Symptom | Likely cause | Priority action |
|---|---|---|
| `read_committed` sees no new records while `read_uncommitted` does | LSO pinned by open/unmarked transaction | Locate `transactional.id`, coordinator, and unfinished transaction |
| `ProducerFencedException` on send or commit | Another producer claimed the same transactional ID | Stop zombie, enforce single owner per ID, create valid new producer |
| `initTransactions()` hangs | Coordinator recovering prior transaction or state topic/coordinator unavailable | Check coordinator, `__transaction_state`, ISR, and broker logs |
| Transaction aborted after long processing | Exceeded `transaction.timeout.ms` or coordinator abort | Shorten transactions, move retries outside, set justified timeout |
| Many transactional IDs time out together | Coordinator/broker or internal state topic issue | Check leaders, ISR, replication, and coordinator metrics |
| One partition stalls while others read fine | Open transaction pinning LSO on that partition | Identify producer writing to that partition and finish transaction |
| Consumer reads data yet corrupts business state after switching to `read_uncommitted` | App processed uncommitted/aborted records | Restore `read_committed` and fix original producer transactions |

## 10. Verification criteria for resolution

- [ ] Every logical producer has a distinct `transactional.id` with no two concurrent active owners.
- [ ] All transactions commit or abort within the chosen timeout.
- [ ] No stale producer keeps sending after a new instance assumes ownership.
- [ ] Transaction coordinator and `__transaction_state` partitions are stable with healthy ISR.
- [ ] LSO advances past blocked offsets once transactions conclude.
- [ ] `read_committed` consumers resume reading committed records without lowering isolation level.
- [ ] Application reconciles side effects and tolerates replays after aborts/restarts.
- [ ] Logs and metrics correlate producer, coordinator, partition, and consumer via transaction/correlation IDs.

Hung transactions, fencing, and blocked consumers are symptoms tied to transaction lifecycles. When producer identities are managed properly, transactions stay time-bounded, and the coordinator completes markers, `read_committed` consumers resume reading committed data while preserving Kafka's atomic guarantees.
