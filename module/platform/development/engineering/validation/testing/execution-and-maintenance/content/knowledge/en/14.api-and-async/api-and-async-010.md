# Cleaning Up Messages, Subscriptions, and Leftover Data Between Tests

Asynchronous tests often leave behind state that outlives a single test method: messages in queues or topics, consumer offsets, event-stream subscriptions, webhook callbacks, database records, cache keys, temporary files, and API-created resources. If subsequent runs encounter this leftover state, tests can consume wrong messages, receive stale events, validate outdated data, or collide with another test's cleanup.

To keep tests repeatable and parallelizable, every run must know clearly which resources belong to it, which subscriptions are active, and which state needs cleaning. Cleanup must have explicit scope, bounded duration, and safe idempotent re-execution. When tests fail, teams must capture related messages, offsets, events, and data states before deleting them.

In the **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE** service, managing leftover messages, subscriptions, and data is part of maintaining a healthy test suite. This lesson covers isolating asynchronous data, closing consumers/subscriptions, deleting test-owned data, and investigating incomplete cleanup.

## 1. Why does leftover state make tests unstable?

A test might submit a command, receive `HTTP 202`, and wait for a worker to process a message. After assertions finish, messages or related records may still linger in the system. If the next test reuses the same queue, topic, subscription, or account, it can observe state produced by the earlier test.

Common symptoms:

- A test reads a stale message and mistakes it for the current request's outcome.
- Shared consumer groups cause tests to compete for partitions or share offsets.
- Old subscriptions keep receiving events and writing to memory or files of finished tests.
- Messages get processed twice because the broker redelivered unacknowledged messages.
- Stale cache keys cause APIs to return outdated data.
- Leftover database records or object storage files trigger duplicate external reference errors.
- Broad cleanup wipes shared queues or data, breaking tests on parallel workers.

A green test run does not prove the environment was left clean. Cleanup must be verified and any leftover resources recorded.

## 2. Classifying state to manage

Before designing cleanup, identify each kind of state and how the system stores it.

| State Type | Examples | What to Manage |
|---|---|---|
| Message | Kafka record, RabbitMQ message, JMS message | Topic/queue, message ID, correlation ID, retention |
| Consumer progress | Offset, acknowledgement, delivery tag | Consumer group, partition, commit/ack state |
| Subscription | Durable topic subscription, webhook, SSE/WebSocket | Subscription ID, callback, owner, expiry |
| Database data | Order, customer, audit/test rows | Primary key, namespace, data relationships |
| Cache | Redis key, cache entry | Key prefix, TTL, namespace |
| File/object | Uploads, reports, object storage keys | Path/key, owner, retention |
| Async operation | Jobs, workflows, operation IDs | Terminal states, retries, linked resources |
| External resource | Test accounts, tenants, sandbox objects | Resource ID, ownership, cleanup API |

Every piece of state needs an identifier linking it back to a test run. Never rely on display names or timestamps alone to decide what may be deleted.

## 3. Define owner and namespace per test run

Every test run needs a unique run ID. Under parallel execution, combine worker ID, test ID, and attempt to form a granular namespace.

Example:

~~~text
run_id       = RUN-2026-120
worker_id    = worker-03
test_id      = TC-PAYMENT-021
attempt      = 01
correlation  = RUN-2026-120-TC-PAYMENT-021-A01
queue_name   = qa.RUN-2026-120.worker-03
cache_prefix = qa:RUN-2026-120:worker-03:
data_prefix  = qa-RUN-2026-120-worker-03
~~~

Namespaces must fit the constraints allowed by each system. Some brokers restrict queue/topic characters or lengths; shorten IDs or use stable hashes while keeping the mapping in run metadata.

For every resource, record:

- Owner: run, worker, or test.
- Resource ID or created name.
- Creation timestamp and TTL if any.
- How diagnostics are collected.
- How it is closed or deleted.
- Cleanup status and any errors.

Tests may delete only resources inside namespaces they own. Queues or caches shared across teams require environment-level owners; individual test fixtures must never purge them wholesale.

## 4. Choose a message isolation strategy

Three strategies are commonly used. Pick based on dynamic resource provisioning and broker semantics.

| Strategy | Implementation | Suitable When |
|---|---|---|
| Dedicated resource per run | Create dedicated topic/queue per run or worker | Broker permits dynamic resource creation and deletion |
| Namespace via routing key | Use dedicated exchanges/routing keys or partition conventions | Broker supports routing and fine-grained permissions |
| Shared broker/topic with correlation filter | Each run uses its own consumer identity and filters by correlation ID | Creating dedicated topics/queues is restricted |

Dedicated resources keep cleanup boundaries crisp and lower the risk of reading wrong messages. On shared brokers, tests must filter messages by correlation ID or business key rather than matching approximate payloads or arrival timing.

Isolation strategies must be applied consistently across producers, consumers, test data, and diagnostics. If producers omit correlation IDs, consumers struggle to distinguish active-run messages from residue.

## 5. Kafka: separate consumer groups do not isolate topic data

In Kafka, consumer groups track read progress via offsets. Each group maintains its own partition offsets, yet all groups still read from the same records in the topic. Thus, a unique group ID does not isolate topic contents.

Two common setups:

- Create dedicated topics per run/worker if permissions and operational overhead permit. Records and offsets both remain scoped to the test resource.
- Use a shared topic with a dedicated consumer group per run, attach correlation IDs to records, and filter messages by that ID.

When using shared topics, watch for:

1. Group IDs must be unique enough to prevent unintended offset sharing.
2. Consumers must finish partition assignment and establish read positions before commands emit if reading only new messages.
3. With `auto.offset.reset = earliest`, consumers may read retained historical records; filter by correlation ID and never treat old records as current test results.
4. Do not commit offsets or acknowledge messages before saving needed evidence if investigating redelivery.
5. Do not spawn unbounded consumer groups without offset-metadata retention/cleanup policies.

Illustrative consumer configuration example:

~~~java
Properties properties = new Properties();
properties.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, bootstrapServers);
properties.put(ConsumerConfig.GROUP_ID_CONFIG, "it-" + runId + "-" + workerId);
properties.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false);
properties.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "latest");
~~~

With `auto.offset.reset` set to `latest`, tests must complete subscription and confirm partition assignment before producers emit commands. If a command fires before the consumer is ready, the consumer may start past the newly produced offset and miss the event. A dedicated topic per run is easier to control when supported by the environment.

Never delete or truncate a shared topic to clean up one test. That disrupts other consumers/tests and destroys evidence.

## 6. RabbitMQ: dedicated queues and scoped bindings

With RabbitMQ, tests can declare a dedicated queue per run or worker and bind it to an exchange using a test-specific routing key. Once the test finishes, close the consumer first, then delete the test-created queue and binding.

Exclusive or auto-delete queues may be used when connection lifecycles fit. However, understand exact broker semantics: exclusive queues bind to the declaring connection; auto-delete usually depends on consumers having subscribed and later disconnected. Never rely on those flags in place of tracking resource ownership and verifying cleanup.

When using shared queues:

- Never purge the queue if it holds messages for the system or other tests.
- Route by run-scoped routing keys or correlation IDs.
- Filter messages in consumers using known identifiers.
- Ensure consumers ack only messages within their processing scope.
- Do not delete shared bindings.

Purging is appropriate only on dedicated test-owned queues, after collecting required messages and states. To retain failing evidence, save sanitized payloads and metadata before purging or deleting.

## 7. Subscriptions have independent lifecycles

A subscription registers interest in events from a source. Depending on the technology, it can outlive a test method, connection, or process.

Examples:

- JMS durable subscriptions or broker topic subscriptions.
- Webhook subscriptions created via API.
- SSE or WebSocket connections.
- Cloud event-stream subscriptions.
- Listeners or callbacks registered in test harnesses.

Upon creating a subscription, store its subscription ID, owner, filter, callback endpoint, creation time, and unsubscribe method. Never store only an in-memory connection object; if the runner dies, remote subscriptions can stay active.

For durable subscriptions, define deletion or reuse policies. Stale durable subscriptions hold unread messages and redeliver them in future runs. Fixed client/subscription names across tests easily cause unintended state reuse.

## 8. Subscribe consumers before emitting commands

A common race condition occurs when tests send a command first and start the consumer afterward. If workers run quickly, events can publish before the consumer subscribes.

Safe sequence:

1. Create the queue/subscription or consumer.
2. Wait for the broker to confirm consumer readiness or partition assignment.
3. Record subscription ID and correlation ID in execution metadata.
4. Send the command with the matching correlation ID.
5. Wait for messages/events within the configured timeout.
6. Verify payloads and business states.
7. Collect evidence if the test fails.
8. Close consumers/subscriptions and clean up owned resources.

Do not simply check that the consumer constructor returned. Many clients finish subscribing asynchronously; wait for readiness callbacks or assignment states before sending commands.

## 9. Filter messages by correlation ID and business key

Correlation IDs connect requests to messages and logs. Business keys connect messages to domain entities, such as order IDs or payment IDs. Both serve distinct purposes and may coexist in metadata.

A test filter should verify:

- Correlation ID matches the current execution.
- Event type matches the test action.
- Resource ID matches the created record.
- Event version/schema is compatible.
- The message was not already consumed by another assertion, unless testing fan-out.
- Duplicates are handled per business contract.

Do not check correlation ID alone if multiple events in one flow share that ID. For example, one order may emit `OrderCreated`, `InventoryReserved`, and `OrderConfirmed`. Tests must check specific event types and expected states.

On shared topics, consumers may read records outside the run. Distinguish clearly between skipping out-of-scope records and acking/committing offsets. Commit offsets strictly for the test's own consumer group; never alter progress of shared groups.

## 10. How acknowledgements and offset commits affect evidence

Brokers may redeliver unacknowledged messages or mark messages processed before assertions finish under auto-ack/auto-commit. That directly affects post-failure investigation.

- **Manual acknowledgement:** tests ack messages only after checking them or saving required evidence.
- **Auto acknowledgement:** simpler yet risks clearing messages from streams before test assertions finish.
- **Offset commit:** records a consumer group's read position; committing too early prevents subsequent debug runs from re-reading records via that group.
- **At-least-once delivery:** duplicates may arrive; tests should deduplicate by event ID or business key.
- **Exactly-once processing:** guaranteed only within specific broker/transaction boundaries; do not assume tests will see only one message.

Never leave messages unacknowledged indefinitely if a test hangs. Set consumer timeouts, close connections cleanly, and save delivery metadata. On test failure, diagnostics should capture message ID, partition/offset or delivery tag, and observed ack/commit state.

## 11. Wait for messages with finite deadlines

Tests must not use fixed sleeps and assume messages arrived. Use bounded polling or awaits with reasonable intervals, saving final state on timeout.

Conceptual Java example:

~~~java
Instant deadline = Instant.now().plus(timeout);
long delayMs = 100;

while (Instant.now().isBefore(deadline)) {
    long remainingMs = Duration.between(Instant.now(), deadline).toMillis();
    if (remainingMs <= 0) {
        break;
    }

    Message message = consumer.poll(Duration.ofMillis(
        Math.min(remainingMs, 1000)
    ));

    if (message != null
            && expectedCorrelationId.equals(message.correlationId())
            && expectedEventType.equals(message.type())) {
        return message;
    }

    long waitRemainingMs = Duration.between(Instant.now(), deadline).toMillis();
    if (waitRemainingMs > 0) {
        Thread.sleep(Math.min(delayMs, waitRemainingMs));
    }
    delayMs = Math.min(delayMs * 2, 1000);
}

throw new AssertionError("Expected event was not received before deadline");
~~~

This is pseudocode; poll APIs, timeouts, and thread safety depend on the broker library. In Kafka, `poll` also maintains consumer group membership; do not block threads too long between polls lest `max.poll.interval.ms` expire. Coordinate poll timeouts with overall deadlines.

On timeout, save correlation ID, topic/queue, subscription state, consumer assignments, offsets or delivery states, start/end timestamps, and message read count. This distinguishes undelivered events from misfiltered messages or unready consumers.

## 12. Handling duplicates and out-of-order events

Asynchronous systems frequently deliver duplicate messages or deliver events in an order different from test expectations. Never assume processing order equals send order unless the broker and system contract guarantee it within that partition or key scope.

For stable assertions:

- Use event IDs to detect duplicates.
- Use aggregate/resource IDs to group events for one entity.
- Check versions or sequence numbers when exposed by the domain.
- Wait for terminal states rather than relying on fixed sleeps.
- Clarify which event represents the final state.
- Do not treat duplicates as failures when the consumer contract mandates idempotent processing.

When tests explicitly verify ordering, set explicit preconditions in fixtures and check only the ordering scope guaranteed by the system. For example, Kafka preserves order within a single partition, not globally across multiple partitions.

## 13. Closing consumers and subscriptions properly

Teardown must halt message consumption before deleting queues, topics, subscriptions, or underlying data used by consumers.

Typical sequence:

1. Stop issuing new commands from the test.
2. Wait for running operations to reach terminal states or deadlines.
3. Collect diagnostics if the test failed.
4. Stop pollers/listeners and wait for active callbacks to finish.
5. Commit/ack per chosen semantics.
6. Unsubscribe or delete test-owned durable subscriptions.
7. Close consumers, sessions, and connections.
8. Delete dedicated queues/bindings/topics if policy permits.
9. Verify resources were released.

Exact ordering depends on the broker. For dedicated queues, ensure consumers release active deliveries before deleting queues. For remote subscriptions, invoke unsubscribe APIs and verify inactive/deleted status where supported.

Do not simply call `close` on a client and assume the server removed a durable subscription. Closing a connection often drops only the transport socket while leaving durable subscriptions intact.

## 14. Use fixtures to own message resource lifecycles

Encapsulating setup and cleanup inside shared fixtures or resource scopes keeps every test compliant with the same rules. Fixtures should record resource IDs immediately after creation and register step-by-step cleanup.

Conceptual Java structure:

~~~java
final class MessageTestScope implements AutoCloseable {
    private final MessageAdmin admin;
    private final MessageConsumer consumer;
    private final String queueName;
    private boolean closed;

    MessageTestScope(
            MessageAdmin admin,
            MessageConsumer consumer,
            String queueName) {
        this.admin = admin;
        this.consumer = consumer;
        this.queueName = queueName;
    }

    @Override
    public void close() {
        if (closed) {
            return;
        }
        RuntimeException firstFailure = null;
        try {
            consumer.stopReceiving();
        } catch (RuntimeException failure) {
            firstFailure = failure;
        }

        try {
            consumer.close();
        } catch (RuntimeException failure) {
            if (firstFailure == null) {
                firstFailure = failure;
            } else {
                firstFailure.addSuppressed(failure);
            }
        }

        try {
            admin.deleteQueueIfOwned(queueName);
        } catch (RuntimeException failure) {
            if (firstFailure == null) {
                firstFailure = failure;
            } else {
                firstFailure.addSuppressed(failure);
            }
        }

        if (firstFailure != null) {
            throw firstFailure;
        }
        closed = true;
    }
}
~~~

`MessageAdmin` and `MessageConsumer` represent project adapters. The example illustrates idempotent cleanup that continues releasing remaining resources even after one step fails. Real implementations must add timeouts on stop/close/delete and record leftover resource IDs for janitor cleanup.

If the test already failed, frameworks should preserve the assertion/test failure as primary and attach teardown failures as secondary. If the test passed yet cleanup failed, mark the run with an operational error instead of reporting a clean pass.

## 15. Cleaning up leftover messages without disrupting shared data

Message cleanup depends on ownership and broker architecture:

- Dedicated run queues: collect needed messages, stop consumers, then purge or delete queues per policy.
- Dedicated run topics: save needed diagnostics, close consumers, then delete topics if broker and permissions allow.
- Shared topics: never truncate or delete; filter by correlation ID and let broker retention expire records.
- Shared queues: never purge the whole queue; ack only messages belonging to authorized consumers and flows.
- Shared dead-letter queues: never delete messages merely to make tests look clean; triage and retain evidence by owner.

Purging usually wipes every pending message in a queue rather than selecting one test's items. Purge only dedicated test queues owned by the run. If a test fails and messages serve as evidence, save redacted payloads, headers, IDs, and metadata before purging or deleting.

Never execute global broker resets during test teardown. Global resets belong solely to ephemeral environments provisioned exclusively for a run with a responsible owner.

## 16. Durable subscriptions and stale subscriptions

Durable subscriptions are built to keep collecting messages while subscribers are temporarily offline. Useful in production, they cause cross-test contamination if subscription names are reused.

Principles:

1. Namespace client IDs and subscription names by run/test when required by the broker.
2. Record subscription IDs upon creation.
3. Clarify whether subscriptions are durable or non-durable.
4. Unsubscribe durable subscriptions via proper broker admin operations.
5. Check message backlogs before reusing subscriptions.
6. Never delete subscriptions owned by applications or other teams.

For webhook subscriptions, unregister on the server and verify callbacks stop arriving. Closing a local HTTP server does not automatically cancel subscriptions on the webhook sender.

## 17. Cleaning up database records by namespace

Messages frequently create or update business data. After tests finish, databases may still hold customer, order, payment, or outbox rows.

Common cleanup approaches:

| Approach | Scope | Notes |
|---|---|---|
| Transaction rollback | Single transaction | Works only when all work runs inside one transaction |
| Delete by resource ID | One or a few records | Store IDs returned by the server |
| Delete by run namespace | All data created by the run | Namespace must not collide |
| Drop dedicated schema | One test schema | Only when the schema belongs to the run |
| Dedicated database instance | Whole instance | Deletable after preserving diagnostics |

In asynchronous systems, producers and workers often use separate transactions. Rolling back the test client's transaction will not undo side effects committed by workers. Clean up by resource ID or namespace through data management APIs or fixtures.

Never run broad delete statements on shared databases. Always verify ownership, restrict conditions, and log deleted row counts for auditing.

## 18. Cleaning up cache keys and temporary state

Caches often outlive tests. Using run- or worker-scoped key prefixes lets cleanup target exact ranges.

Example:

~~~text
qa:RUN-2026-120:worker-03:order:ord-8841
qa:RUN-2026-120:worker-03:session:sess-901
qa:RUN-2026-120:worker-03:lock:payment-441
~~~

Cleanup should delete keys under the run's prefix and verify none remain. If caches support TTLs, set TTLs as a secondary safety net. TTLs do not replace active cleanup when subsequent runs immediately need clean state.

Never run `FLUSHDB` or `FLUSHALL` on shared caches. Those commands wipe data for other services or tests. When a test requires an empty cache, provision a dedicated instance/database and verify scope before resetting.

For distributed locks, release only matching lock tokens/owners. Never force-delete locks by name alone when locks may belong to other processes.

## 19. Cleaning up files and object storage

Upload/download tests can leave files in temporary directories, buckets, or object stores. Use dedicated prefixes and log object keys in execution records.

Namespace example:

~~~text
test-artifacts/RUN-2026-120/worker-03/TC-UPLOAD-008/input.json
test-artifacts/RUN-2026-120/worker-03/TC-UPLOAD-008/result.bin
~~~

Before deleting:

- Save files or metadata needed as evidence.
- Verify objects belong to the current run.
- Delete using bounded keys/prefixes.
- Wait for deletion completion if storage deletes asynchronously.
- Log leftover objects if deletion permissions are denied.

Never delete shared buckets. Apply lifecycle policies or TTLs to temporary objects when storage supports them, with explicit owners and retention rules.

## 20. Avoiding race conditions in teardown

A test may invoke cleanup while workers are still processing messages or emitting follow-up events. Deleting queues prematurely can cause cleanup errors to mask original failures or force workers into endless retries.

Before teardown:

1. Stop issuing new commands.
2. Monitor active operations.
3. Wait for terminal states or deadlines.
4. Collect messages and logs still needed.
5. Stop consumers/listeners.
6. Delete data following the dependency graph.
7. Confirm no callbacks or workers continue mutating the resources.

If waiting for workers to finish is impossible, mark the run incomplete and retain resource IDs for a recovery job. Never delete data while services can still recreate or mutate it.

## 21. Cleanup must be idempotent, bounded, and continue on errors

Idempotent cleanup can run multiple times without corrupting state. Deleting an already-absent queue can succeed cleanly if the broker returns a deterministic not-found outcome; unsubscribing an already-closed subscription can be treated as closed.

Each step needs bounded timeouts and retry limits. Transient errors may retry with short backoff; permission or ownership errors must be logged for authorized operators.

One cleanup failure must not block releasing other resources. Record the first error, attach subsequent errors as suppressed or secondary, and keep going. If the test already failed, keep the test failure as primary.

Never swallow exceptions silently inside empty catch blocks. Doing so reports green pipelines while leaked resources accumulate.

## 22. Handling runner kills and skipped teardowns

Teardown hooks do not run in every failure mode. Runners can disconnect, processes can be forcibly killed, or jobs can be canceled. External resources need independent self-healing:

- Tag queues/topics/resources with owner, run ID, and created-at labels if supported.
- Set TTLs or expirations on subscriptions and temporary data.
- Record resource IDs in metadata immediately upon creation.
- Use time-bounded leases for exclusive resources.
- Run a janitor sweeping expired resources or ones without active run owners.
- Delete only resources verified inside managed namespaces.
- Emit audit events whenever the janitor deletes a resource.
- Alert when orphan counts or cleanup durations exceed thresholds.

Janitors must never delete resources solely because names begin with `test`. Verify labels, owners, age, leases, and run state. If a run is still active, the janitor must skip its resources.

## 23. Collecting diagnostics before cleanup

When a test fails, messages and subscriptions are critical evidence. Collect them before purging, unsubscribing, or deleting:

- Run ID, test ID, attempt, and worker ID.
- Broker, topic/queue, partition, offset, or delivery tag.
- Message ID, correlation ID, event type, and timestamp.
- Consumer group, subscription ID, and assignment state.
- Ack/commit state and redelivery counts if any.
- Sanitized payload or payload summary.
- Queue depth, consumer count, lag, or pending message count.
- Database resource IDs and business states.
- Cleanup actions, timestamps, outcomes, and remaining resources.

Never log raw tokens, cookies, personal info, or sensitive payloads. If raw messages must be preserved for debugging, store them in access-restricted storage under approved retention.

## 24. Distinguishing test failures from cleanup failures

A run can yield multiple outcomes simultaneously:

| Test Result | Cleanup Result | How to Report |
|---|---|---|
| Pass | Pass | Run completed cleanly |
| Fail | Pass | Preserve test failure and evidence |
| Pass | Fail | Teardown/operations failure; do not report a clean pass |
| Fail | Fail | Keep test failure primary, cleanup failure secondary |

Do not collapse everything into a generic failed status without stating the cause. Test failures indicate product or environment behavior missed expectations; cleanup failures indicate resources weren't released. Both may require different owners.

When cleanup fails, record resource IDs and the failing step so janitors or operators can follow up. When the test fails and cleanup passes, preserve reports and artifacts to investigate the original root cause.

## 25. Verifying a clean environment before starting tests

Preflight checks catch residue from prior runs before it skews outcomes:

- Confirm dedicated queues/topics do not already exist or sit in expected state.
- Check subscription IDs have not been reused.
- Confirm database namespaces hold no records from other runs.
- Check the new run's cache prefix is unused.
- Confirm object storage prefixes contain no stale artifacts.
- Check prior operations reached terminal state or expired.
- Record broker/topic versions and relevant configuration.

When stale resources appear, verify ownership before deleting. Never auto-delete data merely because its name looks test-like; it may belong to an active run or be retained as failure evidence.

## 26. Tracking cleanup and residue metrics

Operational metrics reveal whether suites are leaving unclean state:

| Metric | Meaning |
|---|---|
| Orphan message/resource count | Expired messages or resources lacking active owners |
| Subscription leak count | Subscriptions remaining active after teardown |
| Queue depth after run | Messages remaining in dedicated test queues |
| Consumer group residue | Group/offset metadata lingering past expected retention |
| Cleanup success rate | Percentage of resources closed or deleted cleanly |
| Cleanup duration | Time taken to finish teardown |
| Redelivery count | Number of times messages were redelivered |
| Stale data count | Leftover records/caches/objects outside valid namespaces |

Define denominators and scopes carefully. Queue depth after a run only applies to dedicated queues; on shared topics, retained records are normal under broker retention. Never count retained shared-topic records as residue.

Track trends by broker, test suite, worker, and build to spot changes causing rising subscription leaks or cleanup timeouts.

## 27. Workflow for investigating stale messages received by tests

When a test receives an unexpected message, investigate in order:

1. Identify current run ID, test ID, worker ID, and correlation ID.
2. Inspect message ID, event type, business key, and timestamp.
3. Check whether consumer groups or subscriptions were reused.
4. On Kafka, inspect topic, partition, offset, group assignment, and `auto.offset.reset`.
5. On RabbitMQ/JMS, inspect queue bindings, durable subscriptions, and ack states.
6. Determine whether the message came from another run or is a duplicate of the same event.
7. Check consumer filters and ack/commit behavior.
8. Reconcile producer, broker, and consumer logs.
9. Check the prior run's cleanup and resource ownership.
10. Purge or delete only after preserving evidence and confirming ownership.

If a message lacks a correlation ID or business key, log that as a traceability gap. Never assume a message belongs to the current test merely because it arrived near request time.

## 28. Common pitfalls

**Sharing one queue across all tests and purging after each:** can delete other workers' messages. Create dedicated queues or filter by namespace.

**Assuming a dedicated consumer group means an isolated topic:** groups separate offsets only. Records still sit in the shared topic.

**Starting consumers after sending commands:** events can arrive before subscriptions exist. Initialize consumers and confirm readiness first.

**Using durable subscriptions with fixed names:** backlogs from previous runs get delivered. Namespace subscriptions per run and unsubscribe properly.

**Enabling auto-ack/auto-commit without thinking:** messages can get acknowledged before assertions or diagnostics finish. Pick semantics matching test goals.

**Deleting shared topics:** breaks other consumers and loses data. Delete only run-owned topics.

**Calling `close` on connections only:** server-side durable subscriptions or webhooks persist. Call admin unsubscribe/delete APIs.

**Running `FLUSHDB`/`FLUSHALL` on shared caches:** wipes other services' data. Use key prefixes or dedicated cache instances.

**Rolling back the database assuming worker side effects roll back too:** workers commit in separate transactions. Clean up by resource ID or namespace.

**Cleaning up while operations are still pending:** workers continue writing data or emitting events. Wait for terminal states or mark runs incomplete.

**Swallowing cleanup exceptions:** pipelines look green while leaked resources pile up. Log errors, record resource IDs, and proceed with remaining cleanup steps.

**Omitting TTLs/janitors:** killed runners leave resources around forever. Use expirations and controlled recovery jobs.

**Logging full payloads:** leaks tokens or sensitive data. Redact and restrict artifact permissions.

## 29. Checklist for cleaning up messages, subscriptions, and leftover data

**Before running**

- [ ] Run ID, worker ID, test ID, and correlation ID exist.
- [ ] Owners and namespaces are defined for every queue/topic/subscription.
- [ ] Dedicated resource or shared-broker filtering strategy is selected.
- [ ] Consumer groups and subscriptions are verified not to be reused unintentionally.
- [ ] Consumers are initialized and readiness verified before sending commands.
- [ ] Appropriate timeouts, retention, and TTLs are configured.
- [ ] Database, cache, file, and object data created by the run are tracked.
- [ ] Cleanup is registered immediately after each successful allocation.

**During execution**

- [ ] Message ID, correlation ID, event type, and resource ID are recorded.
- [ ] Events are filtered by correlation ID and business key.
- [ ] Duplicates and event ordering follow the system contract.
- [ ] Ack/commit semantics match test goals.
- [ ] Event polling/waiting has finite deadlines.
- [ ] Shared queues/topics/caches are never purged.
- [ ] Sanitized diagnostics are logged on test failure.

**During teardown**

- [ ] New commands are stopped and active operations awaited.
- [ ] Required messages, offsets, subscription states, and logs are collected.
- [ ] Consumers/listeners are stopped and active callbacks awaited.
- [ ] Run-owned durable subscriptions or webhooks are unsubscribed.
- [ ] Dedicated queues/bindings/topics are deleted within permission boundaries.
- [ ] Database/cache/objects are deleted by namespace or resource ID.
- [ ] Cleanup is time-bounded, idempotent, and continues when one step fails.
- [ ] Test failures stay primary; teardown failures are recorded as secondary.

**After running**

- [ ] Consumers, subscriptions, and connections are verified closed.
- [ ] Remaining queue depth or resources are checked within the right scope.
- [ ] Cleanup summaries and unhandled resource IDs are saved.
- [ ] Test reports and redacted diagnostics are published.
- [ ] TTLs or janitors are assigned for orphaned resources.
- [ ] Subscription leaks, orphan resources, and cleanup durations are monitored.

## 30. Operating principles

Cleaning up messages, subscriptions, and leftover data between tests requires upholding these principles:

1. **Every resource has an owner:** runs, workers, or tests take responsibility for resources they create.
2. **Clear namespaces:** run IDs, worker IDs, test IDs, and correlation IDs separate data.
3. **Understand broker semantics:** consumer groups, offsets, acknowledgements, and subscriptions have distinct lifecycles.
4. **Consumers ready before commands:** avoid missing events from race conditions.
5. **Never break shared data:** purge or delete only run-owned resources.
6. **Wait for async processing:** never delete data while workers may still write or emit events.
7. **Bounded cleanup:** idempotent, finite timeouts, continuing past single errors.
8. **Capture evidence before deleting:** preserve messages, offsets, logs, and states on test failures.
9. **Off-runner recovery exists:** TTLs, leases, and janitors handle leftover resources.
10. **Verify post-teardown:** inspect subscriptions, queues, caches, and data within scope.

When messages, subscriptions, and data are isolated per run, tests execute in parallel with minimal interference. Cleanup targets the exact resources to close, and diagnostics retain the evidence needed to investigate misrouted events, redelivered messages, or stale state corrupting test results.