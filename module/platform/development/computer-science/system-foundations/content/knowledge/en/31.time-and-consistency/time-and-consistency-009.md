# Distributed Transactions, Two-Phase Commit, and the Blocking Problem

## 1. Why Are Distributed Transactions Harder Than Single-Database Transactions?

A transaction inside a single database is typically managed by one transaction manager. The database can use a write-ahead log (WAL), locks, versioning, or equivalent mechanisms to guarantee ACID properties within its boundary.

A real-world business operation may span multiple independent systems. For instance, placing an order requires reserving stock in Inventory Service, recording the order in Order Database, and charging payment in Payment Service. Each system has its own storage, processes, logs, and failure points. If one step succeeds while the next fails, overall state can become inconsistent.

A **distributed transaction** is a transaction coordinating changes across multiple resource managers or services so the final outcome obeys a shared consistency rule. A common goal is atomicity: participants either all commit or all abort.

**Two-phase commit (2PC)** is an atomic commit protocol consisting of two phases: *prepare* and *commit/abort*. A coordinator asks every participant whether it can commit. Only if every participant votes YES does the coordinator decide COMMIT. If any votes NO or vote collection fails to complete per policy, the coordinator decides ABORT.

2PC preserves atomicity under the protocol's fault model and assumptions, yet has a major limitation: a participant in the PREPARED state can become blocked if it cannot reach the coordinator to learn the final decision. This is the **blocking problem**.

In **Computer Science System Foundations**, this topic bridges ACID transactions, durable logging, networking, distributed synchronization, crash recovery, data consistency, and service design.

## 2. Distinguishing Local Transactions from Distributed Transactions

A local transaction generally requires only one resource manager coordinating operations within one storage domain. On commit, the transaction manager persists the outcome using that storage system's mechanisms.

A distributed transaction has multiple participants:

~~~text
One business action: place an order
    |
    +--> Order Database
    |
    +--> Inventory Database
    |
    +--> Payment Resource Manager
    |
    +--> Loyalty / Credit Service
~~~

If Order Database commits while Inventory cannot reserve stock, the system may create an unfulfillable order. If Payment captures funds while Order Service times out before saving state, the customer may see an error even though money was charged.

Not every chain of calls across microservices is a distributed transaction. When steps are independent and eventual convergence is acceptable, event-driven workflows or Sagas can be used. 2PC fits when resource managers support a shared commit protocol and the business genuinely requires an atomic decision.

## 3. Roles in Two-Phase Commit

2PC has two primary roles:

- **Coordinator:** creates the global transaction, sends prepare requests, collects votes, durably logs the COMMIT/ABORT decision, and notifies participants of the outcome.
- **Participant / Resource Manager:** manages local resources or data, prepares the transaction, votes YES/NO, and executes the global decision.

An application may invoke a transaction manager; the transaction manager acts as coordinator and orchestrates resource managers such as databases or XA-capable systems.

~~~mermaid
flowchart TD
    A["Application"]
    C["Transaction Coordinator"]
    P1["Participant 1<br/>Order DB"]
    P2["Participant 2<br/>Inventory DB"]
    P3["Participant 3<br/>Payment RM"]
    A --> C
    C <-->|"Prepare / Vote / Decision"| P1
    C <-->|"Prepare / Vote / Decision"| P2
    C <-->|"Prepare / Vote / Decision"| P3
~~~

The coordinator does not have to be a separate physical server. It can be a library or process inside the application. What matters is having a designated role responsible for making the global decision and storing it durably enough for recovery.

## 4. Phase 1: Prepare and Voting

The coordinator sends a PREPARE message to all participants. Each participant checks whether the local transaction can commit.

A participant must reply **YES / PREPARED** only after:

1. Validating required constraints and conditions.
2. Completing local work that can be done before commit.
3. Writing the prepared state to a durable log.
4. Retaining necessary locks or resources so it can commit later.
5. Ensuring the prepared state can be recovered if the process or machine crashes.

If it cannot guarantee commitability, the participant replies **NO** and may abort the local transaction, releasing resources per protocol.

A YES vote is a protocol commitment, not merely saying "things look okay right now." The participant enters a state where it cannot unilaterally commit or abort; it must wait for the global decision or protocol-sanctioned recovery rules.

## 5. Phase 2: COMMIT or ABORT Decision

After collecting votes:

- If all participants vote YES, the coordinator durably logs COMMIT and then sends COMMIT to participants.
- If any participant votes NO, or the coordinator cannot finish collecting votes within its deadline/policy, the coordinator can decide ABORT, durably log ABORT, and send ABORT.

The coordinator must durably log the global decision **before** sending decision messages to participants. That way, if the coordinator crashes after notifying only some participants, recovery can read the log and resend the same decision.

~~~mermaid
sequenceDiagram
    participant C as Coordinator
    participant P1 as Participant 1
    participant P2 as Participant 2
    participant P3 as Participant 3

    C->>P1: PREPARE
    C->>P2: PREPARE
    C->>P3: PREPARE
    P1-->>C: YES (logged PREPARED)
    P2-->>C: YES (logged PREPARED)
    P3-->>C: YES (logged PREPARED)
    Note over C: Durably log COMMIT
    C->>P1: COMMIT
    C->>P2: COMMIT
    C->>P3: COMMIT
    P1-->>C: ACK
    P2-->>C: ACK
    P3-->>C: ACK
~~~

If any participant votes NO, the decision branch is ABORT:

~~~mermaid
sequenceDiagram
    participant C as Coordinator
    participant P1 as Participant 1
    participant P2 as Participant 2

    C->>P1: PREPARE
    C->>P2: PREPARE
    P1-->>C: YES
    P2-->>C: NO
    Note over C: Durably log ABORT
    C->>P1: ABORT
    C->>P2: ABORT
    P1-->>C: ACK
    P2-->>C: ACK
~~~

A timeout during vote collection can lead the coordinator to choose ABORT. However, a timeout does not mean participants have already received ABORT; a PREPARED participant may still have to wait for the message or recovery.

## 6. Why Is Durable Logging Necessary?

Network messages can be lost, duplicated, or delayed. Processes and machines can crash and restart. Therefore, all parties must persist enough transaction state to resume the protocol properly upon recovery.

The coordinator typically persists information such as:

- Global transaction ID.
- List of participants.
- Start time and whether PREPARE was sent.
- Received YES/NO votes.
- COMMIT or ABORT decision.
- Which participants have been notified and acknowledged.

Participants typically persist:

- Global transaction ID and local transaction ID.
- PREPARED state.
- Held resources/locks or information to reconstruct them.
- Received COMMIT/ABORT decision.
- Completion status and whether ACK was sent.

Exact record formats depend on the implementation. What matters is that logs are durable and ordered so recovery never derives a decision conflicting with what was already announced.

## 7. Order of Decision Logging

A core rule:

**The coordinator must force/flush the global decision to a durable log before sending that decision over the network.**

Commit example:

~~~text
Coordinator:
  1. Receive YES from all participants.
  2. Write COMMIT(global_txn_id) to durable log.
  3. Flush log per durability contract.
  4. Send COMMIT to participants.
  5. Collect ACKs and record completion.
~~~

If the coordinator sends COMMIT before logging it and then crashes, participants may have committed while the recovering coordinator has no record of which decision was sent. That could cause the coordinator to issue a conflicting decision.

Participants must also durably log PREPARED before replying YES. If a participant votes YES and loses its prepared state in a crash, upon recovery it may lack the state or locks needed to execute COMMIT safely.

## 8. Coordinator State Machine

The coordinator can be described with high-level states:

| State | Meaning |
|---|---|
| INIT | Global transaction created |
| WAIT | PREPARE sent, awaiting votes |
| COMMIT_DECIDED | COMMIT durably logged |
| ABORT_DECIDED | ABORT durably logged |
| COMPLETED | Outcomes notified and finalized per policy |

Main flow:

~~~mermaid
stateDiagram-v2
    [*] --> INIT
    INIT --> WAIT: Send PREPARE
    WAIT --> ABORT_DECIDED: Any NO or timeout per policy
    WAIT --> COMMIT_DECIDED: All vote YES
    COMMIT_DECIDED --> COMPLETED: Send COMMIT, collect ACK
    ABORT_DECIDED --> COMPLETED: Send ABORT, collect ACK
    COMPLETED --> [*]
~~~

Once COMMIT_DECIDED is logged, the coordinator must never switch to ABORT simply because a participant responds slowly. Likewise, once ABORT_DECIDED is logged, it must never switch to COMMIT. The global decision is immutable.

## 9. Participant State Machine

Participants can use high-level states:

- **ACTIVE:** executing the local transaction.
- **PREPARED / READY:** durably logged prepared state and voted YES.
- **COMMITTED:** received COMMIT decision and completed local commit.
- **ABORTED:** received or executed ABORT decision per protocol.
- **READ_ONLY:** had no changes to commit and was permitted to exit the protocol under the corresponding optimization.

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> PREPARED: Log PREPARED, vote YES
    ACTIVE --> ABORTED: Vote NO / abort
    PREPARED --> COMMITTED: Receive COMMIT
    PREPARED --> ABORTED: Receive ABORT
    COMMITTED --> [*]
    ABORTED --> [*]
~~~

Notably, PREPARED is a decision-waiting state. A participant cannot deduce COMMIT simply because local work is ready; nor can it deduce ABORT simply because the coordinator is temporarily unresponsive.

## 10. The Blocking Problem: What Does Being Blocked Mean?

The **blocking problem** occurs when a participant has voted YES and logged PREPARED, yet cannot receive the COMMIT/ABORT decision because the coordinator or network failed.

While waiting:

- The participant must retain enough state to commit or abort later.
- Associated locks or resources may remain held.
- Other transactions needing the same data may be blocked.
- Connection pools, workers, or open transaction limits may be consumed.
- Prolonged in-doubt states degrade system throughput and availability.

~~~mermaid
sequenceDiagram
    participant C as Coordinator
    participant P1 as Participant 1
    participant P2 as Participant 2

    C->>P1: PREPARE
    C->>P2: PREPARE
    P1-->>C: YES (PREPARED)
    P2-->>C: YES (PREPARED)
    Note over C: Coordinator crashes before sending decision
    Note over P1,P2: Currently PREPARED, outcome unknown
    Note over P1,P2: Retain state/locks and wait for recovery
~~~

This is not necessarily an implementation bug. It is a liveness limitation of classic 2PC under certain failure modes: the protocol prioritizes preventing participants from independently making contradictory decisions.

## 11. Why Cannot a PREPARED Participant Simply Time Out and Abort?

Suppose participant P voted YES. There are two possibilities unknown to P:

1. The coordinator has not logged COMMIT and will subsequently decide ABORT.
2. The coordinator already durably logged COMMIT, yet the COMMIT message was lost or the coordinator crashed before sending it to P.

If P aborts on its own merely because no message arrived within 30 seconds, it might abort while the coordinator and other participants committed. The result would split the global transaction.

Conversely, if P commits on its own because it "finished preparing," it might commit while the coordinator decided ABORT because another participant voted NO.

Therefore:

- Timeouts can help detect suspected failures.
- Timeouts can trigger coordinator queries or recovery.
- Timeouts are not commit/abort decisions in themselves.
- A PREPARED participant needs an authoritative decision or safe recovery rule.

This distinguishes **failure detection** from **transaction decision**. A timeout only indicates no response arrived on time; it proves neither that the peer is dead nor what the global decision is.

## 12. Coordinator Failure Windows

| When coordinator crashes | Possible state | High-level recovery |
|---|---|---|
| Before sending PREPARE | No participant was asked to prepare | Transaction can be aborted on recovery |
| After sending PREPARE, before receiving all votes | Some participants may be ACTIVE or PREPARED | Read log, decide per protocol, and re-notify |
| After receiving all YES, before logging COMMIT | No durable COMMIT decision exists | Recovery can decide ABORT per log/protocol |
| After logging COMMIT, before sending COMMIT | COMMIT decision is durable | Resend COMMIT after recovery |
| After sending COMMIT to some participants | Some committed, others still PREPARED | Resend the same COMMIT decision |
| After all committed, but ACK lost | Participants may already be done | Retry messages/ACKs by transaction ID |

The critical dividing line is whether the decision was durably logged. In a correct implementation, the coordinator never sends COMMIT before logging COMMIT. Therefore, if the recovery log contains no COMMIT record, no participant could validly have received COMMIT from that coordinator.

## 13. Participant Crashes at Different Points

Participants can also crash:

- **Before receiving PREPARE:** the coordinator waits for a vote or times out and can abort.
- **While executing prepare, before logging PREPARED:** on recovery, the participant sees the local transaction was unfinished and coordinates abort.
- **After logging PREPARED, before sending YES:** the participant recovers prepared state from the log and queries/awaits the decision.
- **After sending YES, before receiving decision:** the participant is in an in-doubt state.
- **After receiving COMMIT, before durably logging commit:** recovery must rely on local logs and the global decision to finish.
- **After durable commit, before sending ACK:** the coordinator may resend COMMIT; the participant must handle duplicates idempotently.

Transaction IDs let participants recognize duplicate messages. Logging and idempotent decision handling are essential parts of recovery.

## 14. How Does the Coordinator Recover?

When the coordinator restarts, it reads its durable log to reconstruct state:

1. Identify completed transactions.
2. Identify transactions with an existing COMMIT or ABORT decision.
3. Resend decisions to participants that have not ACKed or confirmed completion.
4. Identify transactions still in WAIT or without a decision.
5. Per recovery rules, choose whether to keep waiting or abort uncommitted transactions.
6. Durably log recovery decisions before notifying participants.

A coordinator can persist the participant list and transaction ID in its log so no YES-voting participant is missed. If a participant were added after the coordinator already decided, implementations need strict rules; a participant must never be added arbitrarily to an already committed transaction.

## 15. Participant Recovery While PREPARED

A restarting participant may find a transaction in PREPARED state in its log. It knows the local transaction has not finalized yet it already voted YES.

A typical recovery procedure:

1. Recover the transaction ID and prepared state.
2. Reacquire necessary locks or resource holds per the storage engine.
3. Contact the coordinator or recovery service to ask for the decision.
4. If COMMIT is received, commit locally and log it.
5. If ABORT is received, roll back locally and log it.
6. Send ACK or status confirmation.
7. Release locks and resources once the decision is applied.

If the coordinator is unreachable and no protocol-guaranteed alternate decision source exists, the participant stays in doubt. Releasing locks via arbitrary local abort would break atomicity.

In certain termination protocols, a participant can ask peer participants to locate someone that already knows the final outcome. If a peer has durably logged COMMIT or ABORT, that decision can be forwarded per protocol rules. A participant that never received PREPARE or knows the transaction could not commit may also provide evidence to terminate waiting in some states. However, if all queried participants are PREPARED and none know the decision, asking peers yields no new information: the transaction remains blocked until the coordinator or an authoritative recovery source becomes available.

## 16. Coordinator Timeouts vs. Participant Timeouts

These two timeouts serve different purposes.

| Timeout | Can be used to | Does not prove |
|---|---|---|
| Coordinator waiting for votes | Avoid waiting forever; choose ABORT if no COMMIT decision exists | That a participant definitely crashed |
| Participant waiting for decision | Detect slow/unreachable coordinator; trigger recovery query | That the transaction ABORTed |
| Coordinator waiting for ACK | Retry decision messages or alert on unconfirmed participants | That a participant failed to commit |
| Application waiting for business outcome | Return pending/unknown status or permit status polling | That the global transaction failed |

Timeouts should be tuned based on latency, load, network paths, and SLAs. Too short causes unnecessary aborts; too long leaves in-doubt transactions holding locks.

Use a monotonic clock for local deadline measurements. Monotonic clocks measure durations reliably, though they do not replace durably persisted transaction decisions.

## 17. Why Does 2PC Reduce Availability?

When the coordinator or the network between coordinator and participants partitions, PREPARED participants cannot learn the decision. To preserve atomicity, they may have to keep waiting.

Consequences:

- Rows or resources stay locked longer.
- Other transactions must wait or trigger deadlock detectors.
- Connection pools and workers remain occupied.
- Transaction queues grow.
- The system may still serve unrelated requests, yet requests touching locked resources are impacted.

2PC does not necessarily bring down the entire system. Blast radius depends on data scope, transaction isolation, and workload partitioning. Still, blocked transactions can cascade if they hold shared resources.

## 18. Relationship Between 2PC, Atomicity, and Isolation

2PC solves getting participants to agree on **one global commit/abort decision**. It does not provide all ACID properties by itself.

- **Atomicity:** 2PC coordinates participants to all commit or all abort within the protocol model.
- **Consistency:** the application and each resource manager must uphold business invariants.
- **Isolation:** provided by each resource manager and transaction isolation level; 2PC does not isolate data automatically.
- **Durability:** requires each participant's logs and storage to ensure commits are durably persisted.

A transaction can be atomic yet violate business invariants if application logic is flawed. A transaction can use 2PC and still read data at an isolation level weaker than the business requires.

## 19. Latency Cost of Two-Phase Commit

A 2PC transaction typically needs at least two logical communication rounds:

1. Coordinator sends PREPARE and receives votes.
2. Coordinator sends COMMIT/ABORT and receives acknowledgments or completions per policy.

Latency increases with round-trip time between coordinator and participants, log flush times, lock wait times, and participant count. If participants span geographic regions, the prepare phase may wait for the farthest participant.

Factors increasing cost:

- Many participants.
- High-latency or high-jitter WAN links.
- Slow durable log flushes.
- Long lock-holding transactions.
- Retries when messages drop.
- Coordinator handling high transaction concurrency.
- Resource contention on participants.

Reducing participant count, keeping transactions short, co-locating resource managers, and avoiding external services that do not support prepare all reduce cost.

## 20. 2PC and Network Partitions

During a network partition, some participants may reach the coordinator while others cannot. The coordinator cannot complete vote collection or notify everyone of the decision.

If participants are already PREPARED, they must wait for the decision. If no COMMIT decision exists yet, the coordinator can decide ABORT per protocol and send it to reachable participants; partitioned nodes learn the outcome once connectivity recovers or via another recovery mechanism.

Do not phrase 2PC as simply "choosing consistency over availability" as a blanket law for all systems. More accurately: when a participant is prepared and cannot learn the decision, the protocol preserves atomicity by blocking the participant rather than letting it decide independently. Availability impact depends on the transaction and scope of locked resources.

## 21. 3PC: Adding a Phase to Reduce Blocking

**Three-phase commit (3PC)** extends 2PC with an intermediate phase often called PRE-COMMIT. The aim is introducing an intermediate state helping participants distinguish cases where the coordinator could not yet commit from cases where a commit decision is essentially established.

High-level flow:

1. **CanCommit:** coordinator asks whether participants can commit; participants vote YES/NO.
2. **PreCommit:** if all vote YES, coordinator sends pre-commit so participants prepare for the final step per protocol.
3. **DoCommit:** coordinator issues the final commit command.

3PC can reduce blocking in certain models assuming bounded message delays and bounded failures. However, in real asynchronous systems, network partitions or unbounded delays can invalidate those assumptions. 3PC is not a universal fix that eliminates all distributed recovery issues.

## 22. How Does 2PC Differ from Consensus?

**Consensus** is the problem of multiple nodes agreeing on a value or log order even if some nodes crash. Algorithms like Raft or Paxos are typically used to replicate state across a group of nodes.

**2PC** is an atomic commit protocol coordinating multiple resource managers. A coordinator collects prepare votes and makes a global decision.

| Aspect | Two-phase commit | Consensus (e.g., Raft/Paxos) |
|---|---|---|
| Goal | All participants commit or abort the same transaction | Replicas agree on a single value/log order |
| Roles | Coordinator and resource managers | Proposer/leader, acceptor/replicas per algorithm |
| Key state | PREPARED and global decision | Quorum/commit index or accepted state |
| Loss of coordinator/leader | PREPARED participants may block | Group can elect a new leader if quorum remains |
| Scope | Atomic commit across multiple resources | Agreement and state replication within one group |

Consensus does not automatically commit a transaction across multiple independent databases. A system can use consensus to replicate the coordinator's log or build a more fault-tolerant commit protocol, yet must still manage prepared states and decision execution on resource managers.

Do not treat "using Raft" as a direct drop-in replacement for 2PC when a transaction updates multiple independent storage systems.

## 23. Does Replicating the Coordinator Solve Blocking?

If a coordinator runs on a single machine, crashing that machine can leave PREPARED participants waiting until the coordinator restarts. A design can replicate coordinator state using consensus or store logs on durable failover-capable storage.

When the coordinator leader fails:

1. The coordinator group elects a new leader if a quorum survives.
2. The new leader reads transaction state committed via consensus.
3. It recovers the participant list and decision state.
4. It resends durably recorded decisions.

This reduces reliance on a single coordinator process. However:

- If quorum is lost, the consensus group cannot make progress either.
- Participants must still handle recovery and duplicate messages.
- Resource managers must still maintain prepared states and obey decisions.
- Replication does not remove network round trips or transaction locking costs.

Variants such as Paxos Commit use consensus instances to decide distributed transaction outcomes, trading higher complexity and message cost for availability. Pick a protocol matching your fault model and availability requirements.

## 24. XA and Transaction Managers

**XA** is an interface standard allowing a transaction manager to coordinate multiple resource managers supporting distributed transactions, typically using 2PC.

Common components:

- **Application:** executes business logic inside the transaction.
- **Transaction Manager (TM):** orchestrates global transactions.
- **Resource Manager (RM):** database or resource capable of prepare/commit/rollback.
- **XA interface:** interface for TM to instruct RMs to enlist and execute phases.

In Java ecosystems, JTA typically provides the application-level transaction API; XA resource adapters connect to compatible resource managers.

Not every database, message broker, or HTTP service supports XA. An ordinary payment REST API cannot naturally accept a PREPARE command and hold a transaction in prepared state. If a participant does not support the protocol, you cannot pretend the whole workflow is protected by 2PC.

## 25. Read-Only Optimization and Presumed Abort

Some implementations optimize the protocol to cut logging and messages.

### Read-Only Participant

If a participant joined the transaction yet has no changes to commit and can prove it, it can vote READ_ONLY. It does not need to keep prepared state like an updating participant and can exit the protocol per implementation rules. The coordinator does not need to send the decision phase to that read-only participant.

### Presumed Abort

Some protocols default to assuming ABORT when a recovering coordinator finds no matching COMMIT record. This optimization can eliminate log records or messages along the abort path. Exact details depend on the protocol variant and implementation.

Never infer presumed abort from a log file missing records without understanding the transaction manager's durability and recovery contract.

## 26. Heuristic Commit/Rollback and the Risk of Breaking Atomicity

A resource manager may expose administrative tools to resolve an in-doubt transaction via heuristic commit or heuristic rollback. These are forced decisions on the resource manager side when waiting for the coordinator is impossible.

Risks:

- A participant heuristically commits when the global decision is ABORT.
- A participant heuristically rolls back when the global decision is COMMIT.
- Participants end up with conflicting outcomes.
- The transaction manager reports heuristic mixed or heuristic hazard depending on the scenario and implementation.

Heuristic resolution is an emergency operational intervention, not a normal 2PC step. Before using it, inspect coordinator logs, participant logs, and the state of other resources, and accept consistency risks. Reconcile and repair business data afterward if needed.

## 27. Example: Placing an Order with Inventory and Payment

Suppose an order requires three updates:

- Order DB: create the order.
- Inventory DB: reserve item stock.
- Payment RM: authorize payment.

If all three resource managers support prepare/commit within one global transaction, 2PC can coordinate the outcome.

~~~mermaid
sequenceDiagram
    participant A as Order Application
    participant T as Transaction Manager
    participant O as Order DB
    participant I as Inventory DB
    participant P as Payment RM

    A->>T: Begin global transaction
    T->>O: PREPARE create order
    T->>I: PREPARE reserve stock
    T->>P: PREPARE authorize payment
    O-->>T: YES
    I-->>T: YES
    P-->>T: YES
    Note over T: Durably log COMMIT
    T->>O: COMMIT
    T->>I: COMMIT
    T->>P: COMMIT
    O-->>T: ACK
    I-->>T: ACK
    P-->>T: ACK
    T-->>A: Transaction committed
~~~

If Inventory votes NO due to out-of-stock, the coordinator logs ABORT and sends ABORT to participants. If Payment is PREPARED when the coordinator crashes before sending the decision, Payment may stay in doubt awaiting recovery.

In practice, external payment gateways rarely support XA prepare. In that case, this diagram is conceptual only; you cannot enroll an HTTP payment API in 2PC if the provider does not support the protocol.

## 28. When Should You Choose a Saga Instead of 2PC?

A **Saga** splits a long workflow into multiple local transactions. If a later step fails, the system executes **compensating actions** to bring the business state back to an acceptable state.

Example:

1. Reserve inventory.
2. Authorize payment.
3. Create shipment.
4. If shipment fails, void authorization and release inventory.

A Saga does not create a single atomic ACID transaction across all systems. Compensating actions are new business operations that can themselves fail or only partially compensate. While the workflow runs, intermediate states can be visible.

| Criterion | 2PC | Saga |
|---|---|---|
| Model | Prepare then global commit/abort decision | Multiple local transactions and compensations |
| Resources | Participants hold prepared state/locks | Each step commits locally |
| Duration | Generally suits short transactions | Fits long-running workflows |
| When participant fails | Can go in-doubt/block | Retry, compensation, or manual recovery |
| Consistency | Protocol-level atomic commit | Eventual/business consistency |
| Requirements | Resource managers supporting prepare | Implementable via APIs/events and compensating actions |

If a workflow spans multiple services, involves user interaction, or calls external providers, a Saga is usually more practical than 2PC.

## 29. TCC: Try, Confirm, Cancel

**TCC** is a business-layer transaction pattern:

- **Try:** check and reserve resources up front.
- **Confirm:** confirm resource usage once the overall workflow succeeds.
- **Cancel:** release reservations if the workflow fails.

For example, Inventory can reserve 2 items for a limited time. If payment succeeds, Confirm converts the reservation into stock deduction; if it fails, Cancel releases the items.

TCC requires business APIs designed to support reservations and idempotent Confirm/Cancel operations. It is not database-level 2PC; steps are stateful business calls with their own timeouts. Reservations need expiry/reaper jobs and reconciliation if the coordinator dies mid-workflow.

## 30. Transactional Outbox and Its Limits

A common microservice bug is updating a database and publishing an event as two separate actions:

~~~text
1. COMMIT order to database
2. Publish OrderCreated to message broker
~~~

If the process crashes between the two steps, the database has the order while the broker never gets the event.

**Transactional outbox** writes business data and an outbox record inside the same local database transaction. A relay reads the outbox and publishes events; consumers process them idempotently.

~~~mermaid
flowchart LR
    A["Order Service"]
    D[("Database<br/>Order + Outbox")]
    R["Outbox Relay"]
    Q[["Message Broker"]]
    C["Consumer"]
    A -->|"One local transaction"| D
    D --> R
    R --> Q
    Q --> C
~~~

An outbox does not turn multiple databases into a 2PC transaction. It guarantees atomicity between the business row and outbox row inside the same database; publishing and consuming still require retries, duplicate handling, and idempotency.

## 31. Handling Duplicate Messages and Fencing

The coordinator may send PREPARE, COMMIT, or ABORT multiple times if ACKs are lost. Participants must handle duplicate messages based on the global transaction ID and persisted state.

Principles:

- Same transaction ID and same decision: handle idempotently, resend ACK if already finished.
- Receiving a decision conflicting with a logged decision: flag a protocol violation, never silently overwrite.
- Message belonging to an old transaction: do not apply to a new transaction.
- Coordinator leader changes: use epoch/generation or proper fencing to block stale commands from an old coordinator.

A fencing token is a monotonically increasing value or generation ID that resource managers can validate. It helps during failovers when an old coordinator might keep issuing outdated commands after coordination authority transferred.

## 32. Designing Short Transactions and Limiting Lock Scope

2PC can hold locks from PREPARED until the decision executes. The longer the transaction, the higher the probability of failure and cost of blocking.

Designs should:

- Include only operations truly needing atomic commit inside a global transaction.
- Never wait on user input or non-prepare external services while holding a transaction open.
- Minimize participant count.
- Avoid holding transactions open across heavy CPU work.
- Choose suitable isolation levels and locking.
- Set business-phase timeouts without turning timeouts into protocol-breaking local decisions.
- Monitor PREPARED transaction age and held lock counts.

If a business flow can be broken into durable steps with compensation, consider a Saga instead of holding long distributed transactions open.

## 33. Observing and Operating 2PC

Useful metrics and logs:

| Signal | Meaning |
|---|---|
| Count of PREPARED transactions | Number of transactions currently awaiting a decision |
| Max age of PREPARED | Long-lived in-doubt transactions |
| Prepare latency | Time spent collecting votes |
| Commit/abort latency | Time spent completing decision phase |
| Vote NO and prepare timeout rate | Participants rejecting or responding slowly |
| Coordinator recovery count | Frequency of coordinator recoveries |
| Participant recovery count | Frequency of participant recoveries |
| Lock wait / lock duration | Workload impact of prepared transactions |
| Heuristic outcome count | Forced resolutions requiring investigation |
| Retry and duplicate decision count | Messaging reliability and recovery behavior |

Logs should include global transaction ID, participant ID, coordinator epoch, phase, state transition, and timestamp. Never log sensitive data or credentials.

Alerts should focus on PREPARED transactions exceeding age thresholds, unrecoverable coordinators, participants missing decisions, and unusual lock-wait spikes.

## 34. Fault Testing Distributed Transactions

Do not test only the happy path. Actively inject faults at state transition boundaries:

1. Participant crashes before receiving PREPARE.
2. Participant crashes after logging PREPARED but before sending YES.
3. Coordinator crashes after receiving partial votes.
4. Coordinator crashes after receiving all YES votes but before logging decision.
5. Coordinator crashes after logging COMMIT but before sending messages.
6. Network drops COMMIT to one participant.
7. Lost ACK causes coordinator to resend COMMIT.
8. Participant crashes after durable commit but before ACK.
9. Extended network partition while participants are PREPARED.
10. Coordinator failover while the old process is still alive.

After each test, verify:

- Do all participants eventually reach the same global decision?
- Are any PREPARED transactions left stuck?
- Are locks and resources released after recovery?
- Do duplicate messages cause double commits?
- Do logs contain sufficient state to recover?
- Are there heuristic outcomes or data needing reconciliation?

Fault injection must run in recoverable test environments; never arbitrarily partition networks or kill processes in production.

## 35. Common Mistakes

- **Thinking YES means committed:** YES only confirms the participant is PREPARED and committed to obey the decision.
- **Letting participants self-abort after a timeout:** can conflict with a COMMIT already logged by the coordinator.
- **Sending COMMIT before logging it:** a coordinator crash can erase an already announced decision.
- **Replying YES before durably logging PREPARED:** the participant may be unable to recover its commit promise.
- **Treating TCP ACK as transaction ACK:** transaction-layer acknowledgment is required.
- **Assuming 2PC provides isolation by itself:** isolation is governed by resource managers and transaction settings.
- **Assuming consensus replaces 2PC:** consensus and atomic commit solve different problems.
- **Assuming 3PC eliminates all blocking:** it relies on specific synchrony assumptions and failure models.
- **Using 2PC with HTTP APIs lacking prepare support:** participants cannot properly follow the protocol.
- **Holding transactions open too long:** increases lock contention and in-doubt probability.
- **Ignoring duplicate messages:** retries are normal; handling must be idempotent.
- **Using heuristic resolution routinely:** can break atomicity.
- **Confusing Sagas with atomic rollback:** compensation is a new business action, not erasing prior history.

## 36. Selection and Implementation Process

When designing a multi-system workflow, answer:

1. Is atomic commit across resource managers genuinely required?
2. Does each participant support prepare/commit/rollback and durable recovery?
3. Who is the coordinator, and where is the coordinator log stored?
4. Which locks/resources does a participant retain after voting YES?
5. How are COMMIT/ABORT decisions durably logged before sending?
6. How do participants recover PREPARED state?
7. What happens on coordinator crash or network partition?
8. How are phase timeouts handled without unilaterally guessing decisions?
9. How are duplicate messages and coordinator failover fenced via transaction ID/epoch?
10. Are transaction duration limits and admission control in place?
11. Which metrics/alerts track in-doubt transactions?
12. If 2PC is too costly or unsupported by participants, can Saga, TCC, or outbox work instead?
13. What is the reconciliation and manual/heuristic recovery procedure?
14. Which failure windows have been tested with fault injection?

## 37. Key Takeaways

- Distributed transactions coordinate multiple resource managers to agree on a business outcome.
- 2PC has two phases: PREPARE/vote and COMMIT/ABORT.
- Participants vote YES only after durably logging a recoverable PREPARED state.
- The coordinator must durably log the global decision before sending COMMIT/ABORT.
- Once a decision is logged, the coordinator must not reverse it.
- A PREPARED participant has not committed; it is waiting for the global decision.
- Blocking occurs when a PREPARED participant cannot reach the coordinator or a recovery source.
- Timeouts detect slowness or faults; they do not prove the transaction aborted.
- Durable logs enable coordinators and participants to recover after crashes.
- 2PC coordinates atomicity; isolation, consistency, and durability still depend on resource managers and the application.
- 2PC can hold locks and reduce availability during prolonged failures.
- 3PC reduces blocking under certain assumptions, yet does not solve arbitrary network partitions.
- Consensus replicates decisions within a group; it does not automatically commit multiple independent resource managers.
- XA provides a 2PC coordination interface for compatible resource managers.
- Sagas and TCC suit long workflows, using compensation or reservations instead of global atomic commits.
- Transactional outbox combines business data and event records in one local transaction, though consumers still require idempotency.
- Recovery, retries, transaction IDs, fencing, and observability are mandatory parts of an operable 2PC system.
