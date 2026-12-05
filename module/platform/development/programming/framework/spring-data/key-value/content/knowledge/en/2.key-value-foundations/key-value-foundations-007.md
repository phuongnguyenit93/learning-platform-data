# Durability, Consistency, and Availability in Storage Selection

When choosing a key–value data store for a Spring application, simply being able to store a key–value pair is only the starting condition. The application must also know whether data survives failures, whether reads observe the latest updates, and whether the system continues serving requests when a component fails. These three questions correspond to durability, consistency, and availability.

Spring Data KeyValue provides abstractions such as repositories, `KeyValueTemplate`, and `KeyValueAdapter` so application code can work with entities under the key–value model. These abstractions standardize data access, but they do not dictate how data is written to disk, replicated, synchronized, or recovered. Those guarantees come from the adapter, the backend, the deployment configuration, and how the application handles errors.

## Three Properties to Evaluate

### Durability: Does Data Remain After a Successful Write?

Durability describes the ability to retain an acknowledged update even when failures occur. Clarify what level of "failure" is in scope:

- An application process stops or restarts.
- A host or container is replaced.
- The operating system or host crashes before data finishes flushing.
- A disk or availability zone is lost.
- Multiple data replicas fail within the same time window.

A `save` operation returning successfully only indicates that the call completed according to the contract of the component in use. It does not by itself prove that data has been durably persisted to storage media. A backend may acknowledge after writing to memory, after writing to a log, after flushing to disk, or after a quorum of replicas has received the data. Each policy yields different protection levels and latency.

Backups are also part of a data-protection strategy, but backups are not synonymous with per-write durability. A periodic backup helps recover from disasters, yet updates made after the backup timestamp may be lost. Know the backup frequency, retention period, and recovery procedure clearly.

With `MapKeyValueAdapter`, data lives in process memory. When the process exits and a new map is created, data from the previous map is not restored automatically. This adapter is suitable when data can be recreated or only needs to live for the process's lifetime; it does not meet requirements for durable persistence across restarts.

### Consistency: How Do Reads Observe Data?

Consistency describes the relationship between read and write operations, especially under concurrent requests or multiple backend replicas. During design, ask whether a read following a write must observe the newly written value, and how the result is decided when two users update the same key.

Common terms include:

- **Read-after-write:** after a client writes successfully, subsequent reads by that client observe the newly written update.
- **Strong consistency / linearizability:** operations appear as if they occurred in a single sequential order consistent with the real-time order of non-overlapping operations.
- **Eventual consistency:** if no new updates occur and the system continues operating, replicas eventually converge to the same value; during convergence, a read may return a stale value.

Not every system provides the same consistency level for every operation. Some backends offer strong guarantees when reading and writing on a single node, yet exhibit replication lag across replicas. Other backends prioritize continuing to accept requests across multiple nodes and accept that reads may temporarily return stale data.

With the key–value model, writing a single key is usually easier to reason about than a business rule spanning multiple keys. For example, updating a balance and recording a transfer transaction are two changes that must be coordinated. If the application writes two separate keys without the backend providing transactions or an appropriate atomic mechanism, a failure between writes can leave partial state. Neither repositories nor `KeyValueTemplate` automatically create cross-key transactions if the adapter/backend does not support them.

When multiple requests update the same key concurrently, define a conflict-resolution policy: last-write-wins, version checking before writing, compare-and-set operations, locking, or another atomic mechanism. Simply reading a value and writing back a new value allows two concurrent requests to read the same version and overwrite each other's changes (lost update).

### Availability: Can the System Keep Answering Requests?

Availability reflects the system's ability to respond to requests within defined time bounds, even when a component fails. A running application process does not equate to high availability for the entire service: the backend may lose connectivity, a node may become overloaded, the network may partition, or operations may time out.

Measures such as multiple replicas, automatic failover, load balancing, sensible timeouts, and fault recovery can improve service availability. However, replicating data also raises consistency trade-offs: a replica may not yet have received the latest update when another node acknowledges a write.

A `MapKeyValueAdapter` in each process can keep serving local operations while that process stays alive. However, two application instances hold two separate map regions; one instance does not automatically see updates made by the other. If an instance restarts, its local data is lost as well. Therefore, increasing the number of application replicas does not turn a local map into a highly available distributed key–value store.

## Placing the Three Properties Side by Side

| Property | Question to answer | Evidence to look for |
|---|---|---|
| Durability | If a failure happens after a successful write, does the data survive? | Durable write mechanisms, replication, backups, and restore test results |
| Consistency | Under what rules do clients observe updates? | Consistency level, read/write behavior, concurrent update handling |
| Availability | When a node or network fails, are requests still processed? | Replicas, failover, timeouts, recovery targets, and fault-injection test results |

The three properties are interrelated but not interchangeable. A backend may keep data highly durable yet be temporarily unreachable. A service may respond quickly and continuously yet acknowledge writes before data is durably stored. A system may keep serving traffic during a network partition while some reads return un-updated data.

## CAP and Trade-Offs Under Network Partitions

CAP is frequently used to discuss distributed data systems. The three concepts in CAP are:

- **Consistency:** in the CAP context, consistency generally means strong consistency under the linearizability model.
- **Availability:** every request sent to a non-failing node receives a valid response within finite time.
- **Partition tolerance:** the system continues operating when nodes cannot communicate with one another due to network faults.

When a distributed system experiences a network partition, it must choose how to handle requests to balance strong consistency against availability. One side may reject or block certain requests to avoid returning inconsistent data; the other side may keep accepting requests while allowing replicas to temporarily hold divergent values.

Do not reduce CAP to "every system can only pick two of three properties" and apply it mechanically to every scenario. What matters is the system's behavior when a network partition actually occurs. Nor does CAP capture durability, performance, transactions, recoverability, or every consistency level a backend can offer.

For an application using Spring Data KeyValue, CAP is not a property chosen by the repository or template. It is a consequence of the distributed architecture and the backend's policies. Read the contracts of the adapter and deployed storage system to know which requests continue, which are rejected, and which data may be temporarily out of sync.

## What Does Spring Data KeyValue Guarantee?

You can view the layers in Spring Data KeyValue as tiers with distinct responsibilities:

| Layer | Primary responsibility | What else to verify |
|---|---|---|
| Entity and mapping metadata | Defines entity type, ID, and keyspace | ID rules, schema changes, and mapping behavior |
| Repository | Provides domain-level operations API | Supported query methods and thrown exceptions |
| `KeyValueTemplate` | Coordinates operations via `KeyValueOperations` | Semantics of each operation and error handling |
| `KeyValueAdapter` | Connects the abstraction to the backend | Atomicity, transactions, queries, and concurrency |
| Backend | Performs data storage and serving | Durability, consistency, availability, backup, and recovery |

For example, a repository can declare save and lookup operations for an entity:

```java
public interface SessionRepository
        extends KeyValueRepository<Session, String> {
}
```

Application code can call `save(session)` and then `findById(session.getId())`. This interface does not tell you whether the record was flushed to disk, how many nodes it was replicated to, or what value a read from another replica will observe. Answering those questions requires examining the concrete adapter and backend.

Similarly, replacing `MapKeyValueAdapter` with another adapter may preserve most repository code, but it does not mean operational characteristics stay the same. The new backend may have different latency, different conflict handling, different value-size limits, or different transaction support. When changing adapters, re-evaluate the assumptions the application relies on.

## Choosing a Store Based on Application Requirements

No single choice fits every workload. Start by determining the consequences if data is lost, if reads must wait for synchronization, or if the service temporarily stops responding.

| Scenario | Common priority | Selection direction |
|---|---|---|
| Sample data, test data, or recreatable caches | Simplicity, speed, and low cost | An in-memory Map may suffice if scope is a single process |
| Business data that must survive restarts | Durability and backups | A backend with durable storage, explicit write-acknowledgment policies, and recovery procedures |
| Multiple instances reading and writing the same dataset | Data sharing and concurrent update control | A shared backend with consistency rules and atomic operations suited to the workload |
| Service needing to keep running when a node fails | Availability and recovery | A backend with replicas, tested failover, and appropriate recovery targets |
| Data sensitive to update ordering or business invariants | Consistency and atomicity | A backend providing consistency levels, transactions, or synchronization mechanisms meeting the invariants |

For example, a cache can tolerate losing data on restart if the application can reload it from the primary source. In that case, the Map adapter can be useful for testing or a single-instance local cache. Conversely, if a key–value store holds order state where losing an acknowledged update causes business discrepancies, an in-memory map does not meet durability requirements. If multiple instances concurrently update order state, you must also examine consistency and concurrent-write resolution.

For login session data, the decision can differ depending on whether users accept logging in again when an instance restarts, whether sessions must be shared across multiple instances, and whether the system requires immediate session revocation. The very same entity type may require different backends when operational requirements change.

## Evaluating Through Failure Scenarios

Reading backend documentation is a first step; verify behavior via controlled tests under a configuration close to the deployment environment.

| Test scenario | What to observe | Property tested |
|---|---|---|
| Write a key, receive acknowledgment, then restart the process | Does the value remain after startup? | Durability |
| Write data, then kill the node holding the data | Can it still be read from another node or restored from backup? | Durability and availability |
| Two clients update the same key concurrently | Do results suffer lost updates or violate business rules? | Consistency |
| Read from a replica immediately after writing | How long can a stale value be observed? | Consistency |
| Sever network connectivity between nodes | Are requests served, blocked, or rejected? | Availability and consistency |
| Restore from backup | How much data at most is lost, and how long does the service take to resume? | Recovery and durability |

During evaluation, record the backend version, replica configuration, write-acknowledgment policy, timeouts, and fault-injection method. Testing only on a single local process cannot represent behavior under multiple nodes or network partitions.

Two recovery metrics are often useful:

- **RPO (Recovery Point Objective):** the maximum acceptable data loss, usually expressed as the time interval between the recovery point and the time of the failure.
- **RTO (Recovery Time Objective):** the maximum acceptable time to restore service after a failure.

RPO and RTO are operational targets that must be agreed upon with the business. They turn vague demands like "no data loss" or "must stay up continuously" into testable criteria. A backend with backup or failover features does not automatically meet targets if recovery procedures have never been rehearsed.

## Checklist Before Finalizing an Adapter

Before choosing an adapter for a data type, determine:

1. Can the data be recreated, or must it survive restarts and host failures?
2. Does the application need to read the latest update immediately, or can it tolerate stale data for a period?
3. Do multiple clients or multiple instances update the same key concurrently? Which mechanism prevents lost updates?
4. Does a business operation update multiple keys that require atomicity?
5. When the backend or network fails, should the application keep serving, wait, or reject requests?
6. What are the acceptable RPO, RTO, response time, and operational cost?
7. Have restart, node loss, network partition, concurrent updates, and backup restoration been tested?

After answering, verify whether the adapter truly provides the required guarantees and whether the application handles residual failure modes properly. Do not infer guarantees from repository or template names, or from a `save` call returning successfully.

## Conclusion

Durability answers whether data is retained after failures; consistency answers the rules under which clients observe and update data; availability answers whether the service continues responding to requests when components fail. When using Spring Data KeyValue, repositories and `KeyValueTemplate` structure data access, while the adapter and backend determine most storage and operational semantics. The right choice depends on the impact of data loss, acceptable latency, concurrent-update handling, and the application's recovery objectives.
