# Window, State Store, and Changelog Retention

Kafka Streams retains state to perform aggregations, joins, windowing, and queries by key or time range. State can reside in the application's local state store, be backed up to a changelog topic in Kafka, and be restored when tasks move workers or processes restart.

Retention determines which data stays preserved and for how long. For windowed processing, distinguish three concepts: window size, late-arrival tolerance (grace period), and state retention duration. For regular state stores, not every store type provides automatic TTL. Changelogs have their own compaction/retention policies to support recovery.

If retention is set too short, the application may miss late events, fail to query older windows, or fail to recover expected state. If set too long, local disk, changelogs, and broker costs can grow substantially.

## 1. Three Data Layers to Distinguish

A Kafka Streams application typically holds data in three places:

1. **Input topic:** stores source records so consumers can read or replay within topic retention.
2. **Local state store:** stores state used by tasks during processing—such as order totals per window or latest balance per account.
3. **Changelog topic:** stores state store changes in Kafka to recover state when a task is recreated or moves workers.

~~~mermaid
flowchart LR
    I["Input topic<br/>source log retention"] --> P["Kafka Streams task"]
    P --> L["Local state store<br/>window / key-value"]
    L --> C["Changelog topic<br/>compaction / retention"]
    P --> O["Output topic"]
    C --> R["Restore state on restart"]
    R --> L
~~~

These three layers serve different purposes. Keeping input topics longer does not automatically make local state stores keep data longer. Keeping changelogs longer does not mean consumers can replay full input history if the input topic has already expired its retention.

## 2. Window Size, Grace Period, and Retention

For windowed aggregations, distinguish:

- **Window size:** the time interval over which events are grouped into the same window.
- **Grace period:** the duration after a window ends during which Kafka Streams still accepts late-arriving records for that window.
- **Retention:** how long window state is saved in the window store to remain queryable or serve processing.

Example 5-minute window, 2-minute grace, and 24-hour retention:

~~~text
Window:      10:00 ---------------- 10:05
Grace:                               10:05 ---- 10:07
Retention:  state can be retained until storage duration expires per stream-time
~~~

An event timestamped 10:04:30 arriving when stream-time is 10:06 can still be accepted because it is within grace. An event belonging to the window ending at 10:05 that arrives after stream-time passes 10:07 is deemed too late under that window policy.

A 24-hour retention allows closed-window state to exist far beyond the late-event acceptance deadline. This is useful when querying closed window results or maintaining state for downstream requirements.

For time windows, retention must be at least window size plus grace period. For session windows, minimum requirements based on inactivity gap and session grace semantics must be satisfied. Verify constraints for your exact window type and Kafka Streams version when configuring.

## 3. Grace Is Not Retention

These two concepts are frequently confused:

| Property | Question Answered | Effect |
|---|---|---|
| Window size | Which time span does an event belong to? | Defines window boundaries |
| Grace period | How late can an event arrive and still be accepted? | Determines whether late records update the window |
| Retention | How long is window state preserved? | Determines whether window data remains available in the store |

Increasing retention does not automatically allow accepting even later events. To accept later events, increase the grace period. Conversely, increasing grace does not mean retaining window state forever; retention still needs to be large enough to cover window and grace.

Example:

- Window size: 5 minutes.
- Grace: 2 minutes.
- Retention: 24 hours.

A record arriving 10 minutes after the window ends is still rejected by grace, even though the state remains in the store for queries.

## 4. Stream-Time and Wall-Clock Time

Kafka Streams uses record timestamps to track stream time progression. A task's stream-time advances with timestamps observed during processing; it is not simply the current OS wall clock.

This matters for window closure, late events, and state cleanup:

- Records with older timestamps can arrive after records with newer timestamps.
- The grace period sets the bound for accepting out-of-order records.
- Window retention relies on data/stream-time and how the store manages segments.
- If input stops completely, stream-time may stall; state expiration should not be thought of as an independent wall-clock TTL timer.

For instance, if a task has observed timestamp 12:00 and then receives no further records, the host clock advancing to 13:00 does not automatically advance stream-time to 13:00. Hence, state/window cleanup may not occur after the exact wall-clock minutes operators expect.

If business logic requires expiration based on real system time rather than event timestamps, design a timestamp extractor, punctuator, or dedicated expiry logic. Never substitute grace/retention with an assumption that Kafka Streams automatically deletes state by wall clock.

## 5. Retention for Tumbling, Hopping, and Sliding Windows

Common time windows:

- **Tumbling window:** fixed, non-overlapping windows.
- **Hopping window:** windows with an advance interval smaller than window size, allowing overlap.
- **Sliding window:** windows sliding by timestamp differences between records.
- **Session window:** groups records by activity, separated by an inactivity gap.

Example 5-minute tumbling windows:

~~~text
10:00 - 10:05 | 10:05 - 10:10 | 10:10 - 10:15
      W1      |       W2       |       W3
~~~

Example 5-minute hopping windows, 1-minute advance:

~~~text
W1: 10:00 ---------------- 10:05
W2:        10:01 ---------------- 10:06
W3:               10:02 ---------------- 10:07
~~~

A single record can belong to multiple hopping/sliding windows. Thus, state size can exceed expectations if calculated simply by multiplying key count by a single window.

When selecting retention, consider:

- Window size and grace.
- Number of distinct keys.
- Number of overlapping windows.
- State value size.
- Update frequency per key.
- Need to query closed windows.
- Partition count and task count.

Do not choose retention solely from business timelines; estimate entry counts and storage footprint as well.

## 6. Retention for Session Windows

Session windows group same-key records when gaps between activities do not exceed an inactivity gap. When new records arrive, two sessions can connect/merge if spacing meets the condition.

Example 10-minute inactivity gap:

~~~text
order/customer A:
10:00, 10:04, 10:12       -> may belong to the same session
10:40                     -> new session
~~~

The grace period permits late-arriving records to alter sessions within allowed bounds. Retention must suffice to keep session state per window-type rules and query needs.

With session stores, you are not merely counting events. Sessions can expand or merge, shifting key/window boundaries and the volume of state maintained.

## 7. Configuring Window Store Retention with Java DSL

Example counting orders per customer in 5-minute tumbling windows, accepting late events for 2 minutes, and retaining window state for 24 hours:

~~~java
KTable<Windowed<String>, Long> orderCounts =
    builder.stream(
            "orders",
            Consumed.with(Serdes.String(), orderSerde)
        )
        .groupByKey()
        .windowedBy(
            TimeWindows.ofSizeAndGrace(
                Duration.ofMinutes(5),
                Duration.ofMinutes(2)
            )
        )
        .count(
            Materialized.<String, Long, WindowStore<Bytes, byte[]>>as(
                "order-counts"
            )
            .withKeySerde(Serdes.String())
            .withValueSerde(Serdes.Long())
            .withRetention(Duration.ofHours(24))
        );
~~~

This example assumes `orderSerde`, `builder`, and required imports are already declared. A 24-hour retention exceeds window size plus grace (7 minutes).

Key points to note:

- Store name `order-counts` must remain stable if state must recover across restarts.
- `withRetention()` applies to stores with window/session semantics supporting retention.
- Never set retention below the minimum required by window and grace.
- To query older windows longer, retain state long enough and factor in disk/changelog costs.

### 7.1. Session Store

Example session count per customer:

~~~java
KTable<Windowed<String>, Long> sessionCounts =
    builder.stream(
            "customer-activity",
            Consumed.with(Serdes.String(), activitySerde)
        )
        .groupByKey()
        .windowedBy(
            SessionWindows.ofInactivityGapAndGrace(
                Duration.ofMinutes(10),
                Duration.ofMinutes(2)
            )
        )
        .count(
            Materialized.<String, Long, SessionStore<Bytes, byte[]>>as(
                "customer-sessions"
            )
            .withKeySerde(Serdes.String())
            .withValueSerde(Serdes.Long())
            .withRetention(Duration.ofDays(2))
        );
~~~

Check minimum retention and API overloads for session stores in your Kafka Streams version. Two days in this example is an illustrative operational decision, not a mandatory default.

## 8. Standard `KeyValueStore` Has No Automatic TTL

A standard `KeyValueStore` keeps the latest value per key. Kafka Streams does not automatically delete keys after an elapsed duration merely because an application creates a store.

Example store keeping latest balances:

~~~java
KeyValueStore<String, BigDecimal> balances =
    (KeyValueStore<String, BigDecimal>) context.getStateStore("balances");
~~~

If an account sees no events for 90 days, the entry does not vanish automatically just because 90 days passed. To implement expiry, the application must choose an explicit mechanism:

- Store an update timestamp alongside the value and delete keys when aged out.
- Use a punctuator to scan/purge expired keys on an appropriate schedule.
- Use a specialized store with retention semantics.
- Have the source system manage lifecycle and emit tombstone/delete events.

Do not confuse Kafka topic retention with per-key TTL inside a local `KeyValueStore`. A topic can delete segments over time, yet the local state store does not infer that corresponding keys should expire.

### 8.1. Deleting Keys and Changelog Tombstones

When an application calls `delete(key)` on a logged state store, Kafka Streams can write a tombstone to the changelog indicating the key was deleted. During restoration, tombstones prevent the state store from resurrecting old values.

If building custom expiry, ensure delete logic executes and updates the changelog. Simply stopping reads or queries for a key does not mean the key has been removed from the store.

## 9. `VersionedKeyValueStore` and History Retention

Kafka Streams provides versioned key-value stores to retain multiple value versions by timestamp, supporting as-of lookups (retrieving values at a past point in time) and handling out-of-order records per store semantics.

History retention specifies the historical span the store keeps to support querying/writing older versions. This is not a simple TTL for the whole key: the latest value remains current state; retention primarily bounds older version history.

Versioned state stores are supported in newer Kafka Streams releases (Kafka 3.5+). Example creating a supplier:

~~~java
VersionedBytesStoreSupplier supplier =
    Stores.persistentVersionedKeyValueStore(
        "account-history",
        Duration.ofDays(7)
    );

Materialized<String, AccountBalance, KeyValueStore<Bytes, byte[]>> materialized =
    Materialized.<String, AccountBalance>as(supplier)
        .withKeySerde(Serdes.String())
        .withValueSerde(accountBalanceSerde);
~~~

This covers configuring the store supplier; attaching it to an aggregation or processor depends on the specific topology and generic types. Check the API of your Kafka Streams release.

If querying history older than history retention, the store may no longer retain data to answer. Choose retention based on as-of lookup requirements, late-data delays, and multi-version storage costs.

## 10. What Role Does the Changelog Topic Play?

For stores with logging enabled (the common default), Kafka Streams writes state updates to an internal changelog topic. When a task must initialize state again, the framework reads the changelog to reconstruct the store.

~~~mermaid
flowchart TD
    A["Input record"] --> B["Update local state store"]
    B --> C["Write changelog record"]
    C --> D["Commit transaction/checkpoint"]
    D --> E["Task moves or process restarts"]
    E --> F["Restore from changelog"]
    F --> G["Local state ready"]
~~~

A changelog is not a business output topic. Business consumers generally should not subscribe directly to internal changelogs.

Purposes of the changelog include:

- Recovering state after process restarts.
- Recovering tasks when rebalanced to another worker.
- Maintaining state for standby replicas.
- Recovering after local state directory loss.
- Synchronizing state changes between local stores and Kafka.

Changelog topic names are usually tied to application ID and store name. Check the metadata/topic list of the exact application rather than guessing names during operations.

## 11. Changelog Compaction and Delete Retention

Changelog topics typically use log compaction to retain data needed for state recovery. Cleanup policy configuration depends on store type:

- Key-value changelogs usually use `compact`, retaining the latest value per key and tombstones for deleted keys.
- Window/session changelogs can use `compact,delete`, since older window data should expire according to store retention.

Compaction is a background process. It does not delete records immediately when a new value arrives. Multiple versions of a key can coexist in the log until the log cleaner processes segments.

### 11.1. `retention.ms` Is Not `delete.retention.ms`

| Configuration | Meaning |
|---|---|
| `retention.ms` | Duration segments are retained when a topic uses `delete` policy |
| `retention.bytes` | Size limit for retaining logs when a topic uses `delete` policy |
| `cleanup.policy=compact` | Retains latest value per key after compaction |
| `cleanup.policy=compact,delete` | Combines compaction with deleting old segments |
| `delete.retention.ms` | How long tombstones are retained so consumers have time to observe deletes before tombstones are purged |

`delete.retention.ms` is not a key TTL inside the state store. Do not shorten it arbitrarily, because restore consumers or consumers reading compacted topics need enough time to observe tombstones.

For internal changelog topics, Kafka Streams usually sets topic configs appropriate to the store type. Do not manually alter cleanup policies or changelog retention without understanding the application's recovery requirements.

## 12. How Does Window Store Retention Relate to the Changelog?

Window stores retain data by key and window timestamp. The store's changelog must retain enough data to recover state still within retention.

When configuring retention on a window store, Kafka Streams uses that configuration to manage the lifecycle of window data and its internal changelog. For windowed changelogs, the cleanup policy typically combines compaction and deletion to both preserve needed updates and purge overly old window data.

This means:

- Store retention governs which windows remain available in local state.
- The changelog supports restoring entries within the retained window span.
- Changelog retention should not be shortened independently of the store if doing so drops restore data.
- Compaction is not an instantaneous deletion.
- If historical windows must be queried longer, configure suitable store retention from the start.

Do not treat the changelog as a permanent backup. Changelogs compact and expire per configuration. If long-term historical archiving is required, write outputs/events to a topic or storage system built for archiving.

## 13. Input Topic Retention and Replay Capability

Input topics have their own retention:

~~~properties
cleanup.policy=delete
retention.ms=604800000
~~~

This example retains source logs for 7 days by time, unless constrained earlier by other retention limits.

If an application needs to reset/replay from the start, the input topic must still retain the data to replay. If the topic already deleted old segments, Kafka Streams cannot reconstruct lost history merely by resetting offsets.

Distinguish:

- **Input topic retention:** how long source records remain readable/replayable.
- **Window store retention:** how long window state remains available.
- **Changelog retention/compaction:** state data required for task recovery.
- **Output topic retention:** how long emitted results remain readable/replayable by consumers.

Input topics can have shorter retention than changelogs if the goal is fast recovery of current state from the changelog. However, to rebuild state from scratch, source history must remain available long enough or another snapshot/archive must exist.

## 14. State Restoration and Standby Replicas

When a task moves to another worker, Kafka Streams must recover the state store. For logged stores, the framework reads the changelog from the saved offset to rebuild state.

Restore time depends on:

- Volume of changelog data to read.
- Partition count and broker speed.
- Whether local state persists or requires full restoration.
- Compaction and number of records needing replay.
- Network, disk throughput, and RocksDB performance.

You can configure standby replicas to maintain backup state copies on other workers:

~~~properties
num.standby.replicas=1
~~~

Standby tasks read changelogs to keep state close to the active task. When an active task moves workers, a standby can be promoted, cutting restore time. In return, standbys consume extra CPU, network, disk, and task capacity.

Standby replicas do not replace the changelog topic's replication factor and are not independent backups. They are a mechanism to lower recovery time within the same Kafka Streams system.

## 15. State Store Logging

State stores typically enable changelog logging to support fault tolerance. Some stores can be configured with logging disabled:

~~~java
Materialized.<String, Long, KeyValueStore<Bytes, byte[]>>as("temporary-counts")
    .withKeySerde(Serdes.String())
    .withValueSerde(Serdes.Long())
    .withLoggingDisabled();
~~~

Only disable logging when the application accepts losing local state on task reinitialization or can reliably recreate state by other means. If a store accumulates results from reading input history whose input retention is insufficient, disabling the changelog can make state unrecoverable.

Some stores or topologies have specific requirements; consult Kafka Streams documentation and operator semantics before altering logging.

## 16. Estimating State and Changelog Storage

Longer retention means more data stored. An initial estimate for a window store:

\[
\text{State bytes} \approx
\text{active keys}
\times
\text{windows per key}
\times
\text{average value bytes}
\]

Then add overhead for keys, timestamps, indexes, RocksDB, segments, and changelogs.

Example:

- 500,000 active customer keys.
- Average of 24 retained windows per key.
- Average value size of 80 bytes.

Estimated raw payload:

\[
500{,}000 \times 24 \times 80
= 960{,}000{,}000 \text{ bytes}
\]

Roughly 960 MB before overhead. This is not final disk usage; RocksDB indexes, block cache, compaction, serialization, and replication alter real consumption.

When retention grows from 24 hours to 7 days, retained window counts may grow nearly linearly if events/keys are evenly distributed. With overlapping hopping windows or hot keys, growth can vary substantially.

Monitor both local state directories and broker storage. Looking only at changelog topic size does not reflect total disk consumed by RocksDB.

## 17. Changing Retention After the Application Is Running

Changing retention can affect existing state and how tasks restore. Before deploying:

1. Identify the store type and current retention.
2. Verify grace/window constraints.
3. Estimate storage increase/decrease.
4. Inspect changelog topic configs and replication.
5. Check whether the application needs to query older data.
6. Determine whether rebuilding/replaying is necessary.
7. Deploy the new configuration in a test environment.
8. Monitor task restarts, restore times, local disk, and broker storage.

Increasing retention does not recover data already deleted earlier. Decreasing retention can cause older windows to vanish sooner than expected. For major changes, you may need a new store name/application ID and a controlled migration—bearing in mind that changing IDs starts a new state lifecycle; never treat this as a harmless configuration tweak.

Do not edit internal changelog topics directly to force store retention. Prefer configuring via Kafka Streams DSL/configuration and verify what the framework provisions.

## 18. Common Pitfalls

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Late events dropped even though state exists in store | Grace period expired | Adjust grace and inspect stream-time |
| Older windows cannot be queried | Window store retention expired | Increase retention if historical queries are needed |
| Local state grows steadily | Long retention, high cardinality, or keys never deleted | Measure entry count, expiry logic, and RocksDB disk |
| State lost on restart | Store logging disabled or changelog insufficient | Check logging, changelog, and input replay plan |
| Very slow restoration | Large changelog or lost local state | Check restore rate, standby replicas, and storage |
| Changelog topic fills up | Unsuitable retention/compaction or high update volume | Check cleanup policy, segments, and broker storage |
| Deleted keys return after restart | Tombstones mishandled or faulty custom store logic | Check changelog tombstones and restoration |
| Input replay lacks data | Source topic retention deleted history | Increase input retention or use archive/snapshots |
| State does not expire without events | Cleanup relies on stream-time rather than wall clock | Design clock/punctuator expiry if required by business |
| Increased retention but old data missing | Data expired before config change | Requires archive or replay if data remains |

## 19. Retention Design Checklist

- [ ] Distinguished input topics, local state stores, changelogs, and output topics.
- [ ] Window size matches the exact business interval.
- [ ] Grace period fits event lateness/out-of-order distributions.
- [ ] Time window retention is not lower than window size plus grace.
- [ ] Session store retention satisfies inactivity gap and grace.
- [ ] Accounted for stream-time differing from wall-clock time.
- [ ] Never assumed `KeyValueStore` has default TTL.
- [ ] If using versioned stores, history retention meets as-of query needs.
- [ ] State store logging enabled if fault tolerance is required.
- [ ] Changelog cleanup policy matches the store type.
- [ ] `retention.ms` is not confused with `delete.retention.ms`.
- [ ] Input topic retention suffices for replay/reset plans.
- [ ] Changelog retention suffices for restoration per store semantics.
- [ ] Replication factor and min ISR for internal topics are properly set.
- [ ] Local disk, changelog storage, and compaction overhead are sized.
- [ ] Standby replicas evaluated against RTO and resources.
- [ ] Retention changes have test, rollout, and rollback plans.
- [ ] Metrics exist for local state size, restore latency, changelog lag, and topic storage.

Window, state store, and changelog retention address separate concerns. Window size sets the event-grouping interval, grace sets late-event acceptance bounds, and retention governs how long state remains available for queries and recovery. Standard `KeyValueStore`s do not have built-in TTL; changelogs use compaction and retention per store type to support restoration. Plan input topic replay, local state, changelogs, and broker capacity together so applications handle late data accurately and recover cleanly from failures.
