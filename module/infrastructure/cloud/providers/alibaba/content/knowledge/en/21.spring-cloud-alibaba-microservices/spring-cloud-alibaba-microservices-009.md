# Seata and Distributed Transaction Considerations in Spring Cloud Alibaba

In the **CLOUD_PROVIDERS_ALIBABA** module, learners design and operate applications on Alibaba Cloud: account/RAM governance, VPC, ECS, OSS, RDS, containers, serverless, event integration, observability, security, and cost control. This lesson in the **Microservices with Spring Cloud Alibaba** chapter explains **Apache Seata**, distributed transaction modes, and **when not to use a synchronous distributed transaction**.

A training platform on Alibaba Cloud runs three Spring Boot services: `order-service` creates orders in **ApsaraDB RDS for MySQL**, `inventory-service` reserves class seats in another RDS instance, and `account-service` updates learner wallets. Services communicate over Spring Cloud OpenFeign or HTTP, with Nacos/MSE optionally providing discovery and configuration. If seat reservation succeeds while order creation fails, the system must revert in a **business-correct** manner. If a third-party gateway already charged the card, you cannot assume an SQL `ROLLBACK` on one database "undoes" that external charge.

**Key takeaway:** Seata coordinates **multiple transaction branches** across supported services and data sources, yet **it does not turn every API, message queue, webhook, or external payment into an ACID transaction**. AT, TCC, Saga, and XA differ sharply in **lock duration, isolation guarantees, rollback mechanics, code intrusiveness, and operational overhead**. Selection starts from **business invariants and fault models**, not from dropping in an annotation.

> **Scope and versions:** Examples use Java/Spring Boot, Alibaba Cloud RDS MySQL, ACK/ECS, Nacos, and Seata. Spring Cloud Alibaba 2025.x documentation lists compatible Seata version **2.5.0** for releases `2025.0.0.0` and `2025.1.0.0`; Apache Seata provides a separate **v2.6** deployment guide. **Do not upgrade Seata runtime/client from 2.5.0 to 2.6.0** inside a Spring Cloud Alibaba BOM without verifying dependency and behavior compatibility. SQL, YAML, and endpoints below are **lab references** or explicitly labeled pseudocode, not commands to execute in production.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **local transactions**, **distributed transactions**, **eventual consistency**, **compensation**, and **idempotency**.
2. Explain why Spring's `@Transactional` **does not** span two independent databases or multiple HTTP services automatically.
3. Describe the exact roles of Seata **TC (Transaction Coordinator)**, **TM (Transaction Manager)**, and **RM (Resource Manager)**.
4. Trace **XID** creation, transaction context propagation, branch registration, and the full global transaction lifecycle.
5. Explain **AT phase 1 / phase 2**: before/after images, `undo_log`, global locks, local commit, and rollback via compensation.
6. Recognize **AT write/read isolation limits**, unsupported SQL/datasource cases, and risks of unproxied writes.
7. Compare **AT, TCC, Saga, and XA** across atomicity, isolation, latency, compensating code, lock duration, and business fit.
8. Design TCC with **Try/Confirm/Cancel**, handling **idempotent retries**, empty rollbacks, and hanging calls.
9. Design Saga with forward/compensating actions, recognizing that **compensation does not erase history** and Saga lacks automatic isolation.
10. Configure Seata dependencies matching the **Spring Cloud Alibaba BOM**, register TC via Nacos, and create version-accurate `undo_log` tables.
11. Apply `@GlobalTransactional` at orchestration boundaries and distinguish it from branch-level `@Transactional`.
12. Verify **XID propagation** over OpenFeign/HTTP and catch XID loss across async threads or message queues.
13. Run success/failure labs for RDS MySQL AT, reconcile records, and roll back safely without mutating `undo_log` manually.
14. Design alternatives using **transactional outbox + idempotent consumers**, or Saga/event-driven workflows with reconciliation.
15. Define SLOs, metrics, and runbooks covering global timeouts, lock conflicts, rollback retries, `undo_log` growth, TC HA, and database failovers.
16. Evaluate security, blast radius, cost, and GO/NO-GO gates before introducing distributed transactions to production.

## 2. Why Distributed Transactions?

### 2.1. `@Transactional` Does Not Span Microservices

Spring `@Transactional` coordinates a single transaction manager/resource scope—typically **one database/datasource**. If a service also makes HTTP calls:

~~~java
// PSEUDOCODE: @Transactional only guards DB work owned by this transaction manager.
@Transactional
public void enroll(String orderId) {
    orderRepository.create(orderId);           // order-service RDS
    inventoryClient.reserveSeat(orderId);      // Separate RDS in another service
    billingClient.charge(orderId);             // External payment gateway
}
~~~

When `billingClient.charge` throws an exception, the order database rolls back, **yet the seat reservation in inventory-service may already be committed** and the third party may already have captured funds. Sharing a Java call stack does not form a distributed transaction scope. **Spring Cloud Alibaba integrates Seata** to coordinate supported branches, though distinct engines/SDKs must still participate explicitly in context.

### 2.2. Three Consistency Levels to Separate

| Level | Desired guarantee | Example |
| --- | --- | --- |
| **Local ACID** | Atomicity, consistency, isolation, durability in one RDS transaction | Insert `orders` + `order_items` in same DB |
| **Globally coordinated branches** | Multiple branches coordinate commit/rollback via a Seata mode | Deduct seats and create order across two RDS MySQL DBs |
| **Eventual consistency workflow** | Local steps complete over time with retries and compensation | Create order, reserve seat, send email, grant access via MQ |

**Do not open a distributed transaction** when two tables can be updated safely inside **one local transaction**, or when asynchronous notification via an **outbox** suffices. Distribution adds failure states, TC hops, and response latency.

### 2.3. Problem Model

~~~mermaid
flowchart LR
  API["POST /enrollments"] --> O["order-service / RDS Orders"]
  O --> I["inventory-service / RDS Seats"]
  I --> A["account-service / RDS Wallet"]
  A --> PAY["External payment provider"]
  O -.-> E["ApsaraMQ event"]
  P["Failure after some local commits"] --> Q{"How to recover?"}
  Q --> AT["Seata AT/TCC/XA where supported"]
  Q --> SAGA["Saga: forward + compensation"]
  Q --> OUT["Outbox and idempotent event workflow"]
~~~

**Seata does not automatically cover** payment gateways, webhooks, email, OSS, or ApsaraMQ, because those systems do not become XA/AT resources merely by placing `@GlobalTransactional` in Java.

## 3. Seata Architecture: TC, TM, RM, XID

### 3.1. Core Components

| Component | Where does it run? | Role |
| --- | --- | --- |
| **TC — Transaction Coordinator** | `seata-server`, optionally multiple replicas on ACK/ECS | Tracks global/branch states and drives global commit/rollback |
| **TM — Transaction Manager** | SDK inside the service **initiating** the global transaction | Begins, commits, or rolls back global transactions based on business exceptions |
| **RM — Resource Manager** | SDK inside each **participating branch** service | Registers branches, reports status, executes commit/rollback, manages resources |
| **XID** | Issued by TC, passed in call context | Global transaction identifier linking all participating branches |
| **Branch ID** | Assigned by TC per branch | Identifies a specific branch under a global XID |
| **undo_log** | **Each business database** in AT mode | Stores before/after data images for automatic AT branch rollback |
| **Global lock** | Coordinated via TC, usually stored in TC lock store | Enforces write isolation across concurrent AT global transactions |

One service can act as **TM** at the ingress call while also acting as **RM** for its own DB branch. Seata TC **is not** a hidden transaction log replacing RDS; its coordinator state must be **persisted durably** with proper availability and backups.

### 3.2. Transaction Execution Flow

~~~mermaid
sequenceDiagram
  autonumber
  participant C as API Client
  participant O as Order TM/RM
  participant TC as Seata TC
  participant I as Inventory RM
  participant D1 as RDS Order
  participant D2 as RDS Inventory
  C->>O: POST /enroll
  O->>TC: Begin global transaction
  TC-->>O: XID
  O->>D1: Local order business SQL + undo_log
  O->>TC: Register/order branch and global lock
  D1-->>O: Local branch commit
  O->>I: RPC with XID
  I->>D2: Local reserve SQL + undo_log
  I->>TC: Register/inventory branch and global lock
  D2-->>I: Local branch commit
  I-->>O: Business result
  alt All branches success
    O->>TC: Global commit
    TC-->>O: Commit accepted/completed per mode
    TC->>I: Phase-2 cleanup/release
  else Failure/timeout
    O->>TC: Global rollback
    TC->>I: Apply undo/compensation
    TC->>O: Apply undo/compensation
    TC-->>O: Global status
  end
~~~

**This sequence illustrates high-level logic**, not exact wire packet ordering. In AT mode, **branch registration, global-lock checks, and `undo_log` writes** attach to the **local transaction** commit through the proxy, while phase-2 commit mainly cleans up logs and locks. **HTTP XID propagation** works only when framework integration/instrumentation is actually active.

### 3.3. Separating Service Registry from Transaction Coordinator

**Nacos** acts as a **service registry/config center**, whereas **Seata TC** serves as the **transaction coordinator**. Registering services in the same MSE/Nacos namespace does not turn Nacos into a TC. On Alibaba Cloud, Seata TC runs **on ACK or ECS**, registering with an authorized **Nacos/MSE endpoint**, and requires its own HA, state store, DNS/network security, and backup plan.

Seata supports multiple registry/config backends (file, Nacos, etc.) and TC stores (file, db, redis, raft depending on version). **File mode** fits labs; **db/raft mode** suits production after checking operational docs and version compatibility.

### 3.4. XID Propagation Is Mandatory for Branch Participation

Once `@GlobalTransactional` creates an XID, outbound requests to inventory-service must carry that XID and the callee must bind it into its transaction context. Without a working SDK interceptor or supported HTTP client, the downstream branch may **commit as an ordinary local transaction**, immune to global rollback.

Verify XID propagation **by logging on the callee and inspecting TC branch registrations**, not merely seeing an HTTP header present. **Never trust an XID supplied by public Internet clients**: Seata context should flow only internally between authenticated services.

## 4. AT Mode: Automatic Rollback for Relational RDS

### 4.1. Prerequisites for AT Mode

Seata **AT (Automatic Transaction)** fits when:

- Data resides in a **local-ACID RDBMS** supported by JDBC and Seata.
- Business SQL can be proxied by Seata to generate before/after undo images.
- **Business tables have primary keys** and compatible SQL patterns.
- **Every participating business database** has an `undo_log` table matching the Seata version deployed.
- Seata **`DataSourceProxy`** wraps the datasource **exactly once**, avoiding double-proxying or unproxied bypasses for critical writes.
- Global XIDs propagate cleanly and branches register with TC.

**Not every engine, driver, or SQL feature supports AT.** Certain DDL, triggers, stored procedures, bulk/multi-table updates, or dialect-specific syntax may fail to proxy or undo properly; check the support matrix and test rollbacks directly.

### 4.2. How AT's Two Phases Differ from Traditional XA 2PC

| Phase | What AT does | Consequence |
| --- | --- | --- |
| **Phase 1** | Proxy reads before image → runs DML → writes after image + `undo_log` in **same local TX** → registers branch/global lock → **local COMMIT** | Local DB locks/connections release early; committed changes become visible |
| **Phase 2 commit** | TC signals completion; RM mainly **cleans up `undo_log`** and releases global lock | Fast and asynchronous in many implementations |
| **Phase 2 rollback** | RM reads `undo_log`, verifies current data matches after image, writes compensating DML from before image, then cleans up | Must handle conflicts, retries, and dirty writes from unproxied writers |

**AT does not hold XA prepare DB locks open until global decision.** Because phase 1 commits locally, **normal reads can see intermediate data prior to global completion**. This is AT's core trade-off: short local locks in exchange for weaker default global read isolation than a serializable ACID transaction.

### 4.3. Example Undo Logic

Suppose `seat_capacity.available=10`:

~~~text
Before image:  available = 10
Business DML:  UPDATE seat_capacity SET available = 9 WHERE course_id = 'java'
After image:   available = 9
Local branch:  COMMIT business UPDATE + undo_log in same DB TX
Global result:
  COMMIT    -> remove undo log / global lock
  ROLLBACK  -> verify current image; write available = 10
~~~

If an external writer bypassed Seata and updated `available=7` between phases, rollback cannot blindly overwrite `10` without clobbering valid updates. Seata AT enforces **after-image validation** (dirty-data detection) and **global locks** across coordinated writers. Any writer bypassing the proxy breaks invariants; **governing DB write paths** is part of the design.

### 4.4. Global Write Lock vs. Database Row Lock

A Seata **global lock** is TC-managed state synchronizing **Seata-aware AT branches**, not a replacement for MySQL row locks:

- Local SQL updates still acquire InnoDB row/transaction locks.
- Before local commit, AT must **acquire/check the global lock** on affected rows.
- On global lock contention, the branch retries and locally rolls back if timeout expires.
- Global rollback needs local row locks to apply undo; another branch holding a local lock while waiting on a global lock can contend, so Seata uses lock retry policies to prevent deadlocks.
- Global locks **do not block ordinary reads** of already locally committed rows.
- Writes from cron scripts, DB consoles, or ETL **bypassing Seata proxies** ignore global locks altogether.

### 4.5. Read Isolation: No Default Global Read-Committed Guarantee

Seata AT docs note local isolation of `READ COMMITTED` or higher, yet **default AT global read isolation behaves effectively like read-uncommitted across distributed branches**: another transaction can read locally committed branch state while the global XID is still undecided.

When a flow truly needs **global lock-aware reads**, Seata can proxy `SELECT ... FOR UPDATE` in the proper context to check the global lock. That **adds lock wait and latency**, and normal `SELECT` queries do not become globally serialized. **Never treat mid-AT balances or available seat counts as final business state unless readers honor a consistency contract.**

### 4.6. AT Failure Window

~~~mermaid
flowchart TD
  START["TM begins XID"] --> B1["Branch 1 local TX + undo"]
  B1 --> B2["Branch 2 local TX + undo"]
  B2 --> Q{"Any branch fails or XID times out?"}
  Q -->|"No"| COMMIT["Global commit: cleanup logs / locks"]
  Q -->|"Yes"| ROLLBACK["Global rollback: validate after images"]
  ROLLBACK --> CONFLICT{"Dirty data / local lock conflict?"}
  CONFLICT -->|"No"| UNDO["Apply before images and finish"]
  CONFLICT -->|"Yes"| ALERT["Retry + alert; manual reconciliation if needed"]
  COMMIT --> DONE["Business status confirmed"]
  UNDO --> DONE
~~~

**A global timeout does not instantly guarantee every branch has rolled back.** TC may hold `rollback-retrying` status across RM/network/DB outages; implement monitoring, reconciliation, and operator runbooks rather than merely catching controller exceptions.

## 5. Comparing AT, TCC, Saga, and XA

| Criterion | **AT** | **TCC** | **Saga** | **XA** |
| --- | --- | --- | --- | --- |
| Mechanism | Auto undo via JDBC proxy | Business-level Try/Confirm/Cancel | Local commits + forward/compensation | XA prepare/commit/rollback |
| Phase-1 local DB TX | **Commits early** with undo | Try/reserve commits | Each step commits independently | **Prepared**, holds resources |
| Default isolation | Incomplete global read isolation | Implemented by business logic | No automatic isolation | XA resources hold locks |
| Code intrusiveness | Usually low if SQL supported | High: 3 methods per action | Medium–high: states & compensations | Low business code, strict DB/driver limits |
| Best fit | Short multi-RDS/JDBC business ops | Reservable/freezable resources | Long workflows, external/legacy APIs | XA-capable DBs needing strict coordination |
| Auto-rolls back external payment/email? | No | Only if API supports reliable Cancel | Via defined business compensation | No if resource is non-XA |
| Recommended duration | Short | Short/medium, reservations with TTL | Medium/long | Short, to avoid holding locks |
| Major risks | Unproxied dirty reads/writes, global lock contention | Empty rollback, hanging, duplicate Confirm/Cancel | Compensation failure, no isolation | Lock retention, coordinator/network outages |
| Operations | TC, undo logs, lock store | TC + reservation/fence tables | State engine, step logs, compensations | XA in-doubt XIDs/resources |

**No single mode wins everywhere.** Seata AT is often the **simplest** choice for 2–3 **controlled** MySQL services on short transactions; TCC fits explicit **reservation semantics**; Saga handles long workflows without holding global locks; XA suits DBs with solid XA support where lock duration trade-offs are acceptable.

### 5.1. Quick Decision Matrix

| Question | If "Yes" | Recommended approach |
| --- | --- | --- |
| Are all tables in **one RDS transaction**? | Yes | **Local `@Transactional`**, skip Seata |
| Multiple RDS MySQL DBs, AT-supported JDBC SQL, short flow? | Yes | Evaluate **AT** and load-test locks/rollback |
| Need to freeze seats/wallet prior to final commit? | Yes | Evaluate **TCC** with reservation state |
| Waiting on user approval, external payments, or emails? | Yes | **Saga/outbox + reconciliation** |
| DB/driver supports XA and strong atomic coordination is vital? | Yes | Evaluate **XA**, verify lock timeouts and recovery |
| Only need to publish an event after RDS commit? | Yes | **Transactional outbox**, skip global TX just for MQ |
| Require strict global serializable reads across the entire flow? | Yes | Do not rely on AT/Saga defaults; rethink state locality, DB design, and locks |
| No team ready to operate TC/Saga/recovery? | Yes | Simplify boundaries first, reduce distributed writes |

## 6. TCC: Try, Confirm, Cancel and Failure Patterns to Design Upfront

### 6.1. Why TCC Fits Course Seat Reservation

Suppose a Java course has 10 open seats. When a learner clicks enroll, the system **holds 1 seat** and only permanently deducts it once the order clears. That maps directly to a **reservation**:

1. **Try**: validate prerequisites, **reserve** the seat or funds with a unique business key; create no irreversible side effect yet.
2. **Confirm**: promote the reservation to `CONFIRMED`, consuming the reserved quota.
3. **Cancel**: release the reservation back to `CANCELLED` if Try executed.

TCC delegates coordination to TC/TM/RM, while **reservation/confirmation/cancellation logic is application-written**, rather than Seata auto-generating SQL rollbacks from before images as in AT.

~~~mermaid
sequenceDiagram
  participant TM as Enroll service TM
  participant TC as Seata TC
  participant INV as Inventory TCC resource
  participant ACC as Wallet TCC resource
  TM->>TC: Begin global XID
  TM->>INV: Try reserve seat(orderId)
  INV-->>TM: Reservation recorded
  TM->>ACC: Try reserve payment(orderId)
  ACC-->>TM: Amount frozen
  alt All Try success
    TM->>TC: Commit global
    TC->>INV: Confirm seat reservation
    TC->>ACC: Confirm wallet hold
  else Any Try fails
    TM->>TC: Rollback global
    TC->>ACC: Cancel wallet hold, if any
    TC->>INV: Cancel seat, if any
  end
~~~

### 6.2. Reservation States and Invariants

| State | Resource held? | Allow Confirm? | Allow Cancel? |
| --- | --- | --- | --- |
| `NONE` | No | No, missing Try | May receive empty rollback; write fence |
| `TRIED` | Yes, pending | Yes, move to `CONFIRMED` | Yes, release to `CANCELLED` |
| `CONFIRMED` | Resource consumed | Idempotent Confirm retry | Never casually "cancel"; use dedicated refund/return flow |
| `CANCELLED` | Released | Reject late Confirm | Idempotent Cancel retry |
| `SUSPENDED` | Late Try blocked | No | Empty rollback already recorded |

Strong designs enforce **PK/unique `order_id`** on reservations and **conditional state updates**. Available and reserved counters must remain non-negative, maintaining the invariant:

\[
\text{total seats}=\text{available}+\text{reserved}+\text{confirmed}
\]

(assuming no refunds or expired seats in this simplified model; production must account for full lifecycle states).

### 6.3. TCC Business Action Pseudocode

~~~java
// PSEUDOCODE API (annotation names match Seata TCC).
// Production implementation needs Spring bean/resource registration and exact client version.
public interface SeatReservationTcc {
    @TwoPhaseBusinessAction(
        name = "seatReservationTcc",
        commitMethod = "confirm",
        rollbackMethod = "cancel",
        useTCCFence = true
    )
    boolean tryReserve(
        BusinessActionContext context,
        @BusinessActionContextParameter(paramName = "orderId") String orderId,
        @BusinessActionContextParameter(paramName = "courseId") String courseId
    );

    boolean confirm(BusinessActionContext context);
    boolean cancel(BusinessActionContext context);
}
~~~

`useTCCFence=true` illustrates Seata's built-in **fence mechanism** in supported versions; do not enable it without creating the `tcc_fence_log` table and checking version semantics. **Real code** must ensure Try/Confirm/Cancel share the same `XID/branchId/business key` and recover DB states across retries. Never write Confirm/Cancel as an unguarded `UPDATE count=count-1` where a retry double-deducts.

### 6.4. Three Classic TCC Hazards

| Hazard | Scenario | Countermeasure |
| --- | --- | --- |
| **Idempotence** | TC sends `Confirm` or `Cancel` repeatedly due to timeouts | Unique action/XID/branch key + idempotent state transitions |
| **Empty rollback** | Cancel arrives though Try never persisted a reservation | Persist a **Cancelled** tombstone/fence and return success safely |
| **Hanging** | Cancel arrives before Try; delayed Try arrives afterward | Fence (`SUSPENDED`/`CANCELLED`) rejects late Try |

~~~mermaid
sequenceDiagram
  participant TC as TC
  participant R as TCC Resource
  TC->>R: Try(reservation A)
  Note over TC,R: Network drop: Try may not arrive
  TC->>R: Cancel(reservation A)
  R->>R: No reservation; persist empty rollback fence
  R-->>TC: Cancel OK
  Note over TC,R: Delayed Try arrives
  TC->>R: Try(reservation A) delayed
  R->>R: Fence says cancelled/suspended
  R-->>TC: Reject late Try
~~~

Never return success on an empty rollback **without recording a marker**: a delayed Try arriving later could freeze capacity permanently. Seata's TCC fence (`tcc_fence_log`) addresses these three hazards, though business code must still handle **unique keys, capacity checks, compensations, and external faults**.

### 6.5. TCC Does Not Fit Every Third Party

If a payment provider supports **authorize / capture / void** with idempotency keys, you can model a TCC-like flow (Try=authorize, Confirm=capture, Cancel=void). Even then, providers may not share identical timeout or rollback semantics; Seata **does not turn external APIs into TCC resources automatically** without careful wrapping and operations. Once captured/settled or if void is unsupported, reversing requires a **refund**—a brand-new transaction rather than a byte-exact rollback.

### 6.6. Mandatory TCC Test Cases

1. Duplicate Try with same `orderId`: reserves at most one seat.
2. Duplicate Confirm: never deducts twice.
3. Duplicate Cancel: never restores twice.
4. Cancel before Try: persists empty rollback fence and blocks delayed Try.
5. Confirm arriving after Cancel: refuses transition to CONFIRMED.
6. Either service times out/restarts between Try and Confirm: idempotent recovery.
7. Reservation expiration: controlled release without racing an active Confirm.
8. Behavior under DB unique conflicts, network timeouts, and TC restarts.

## 7. Saga: Long-Running Transactions with Forward Steps and Compensations

### 7.1. A 10-Minute Workflow Example on Alibaba Cloud

An enrollment flow covers creating an order, reserving a seat, calling a payment provider, granting course access, publishing an event, and sending an email. Execution can span minutes or wait for user 3-D Secure confirmation. **Never hold a global DB transaction or lock open across that span.**

Saga persists **orchestration state** durably, running each step as a **local commit** with matching compensation on downstream failures:

~~~mermaid
flowchart TD
  NEW["Saga START"] --> ORDER["Create order PENDING"]
  ORDER --> SEAT["Reserve seat"]
  SEAT --> PAY["Authorize/capture payment"]
  PAY --> GRANT["Grant course access"]
  GRANT --> MSG["Publish notification via outbox"]
  MSG --> DONE["COMPLETED"]
  SEAT -->|"Failure"| CO["Cancel order"]
  PAY -->|"Failure"| CS["Release seat, cancel order"]
  GRANT -->|"Failure"| CP["Void/refund if allowed, release seat"]
  CO --> FAIL["FAILED/COMPENSATED"]
  CS --> FAIL
  CP --> FAIL
~~~

**Compensation is a brand-new business action**, such as `RefundPayment` or `ReleaseSeat`, and may not erase every external effect: sent emails cannot be unsent, learners may have viewed material, and gateway fees may be non-refundable. Design a **business compensation policy** and audit log.

### 7.2. Orchestration vs. Choreography

| Model | Who tracks overall progress? | Advantages | Risks |
| --- | --- | --- | --- |
| **Orchestrated Saga** | State-machine coordinator drives steps/compensations | Clear visibility, timeouts, manual repair | Coordinator/workflow store becomes a dependency |
| **Choreographed Saga** | Services react to events; state is decentralized | Loose coupling, event scalability | Harder to trace end-to-end flow, cyclic events/compensations, contract drift |

**Seata Saga** supports state-machine / annotation modes depending on version to define steps and compensations. When only 2–3 local DB steps exist without needing a workflow engine, **outbox + idempotent consumers** often suffice—do not deploy Seata TC solely to "check a microservices box."

### 7.3. Every Step Needs Idempotency Keys and State Guards

~~~text
Saga instance: enroll-2026-lab-001
Step A: CreateOrder(aggregateId)  -> ORDER_CREATED
Step B: ReserveSeat(orderId)      -> SEAT_RESERVED
Step C: AuthorizePayment(orderId) -> PAYMENT_AUTHORIZED
Step D: GrantAccess(orderId)      -> ACCESS_GRANTED

On failure after C:
  Compensate B: ReleaseSeat (idempotent)
  Compensate C: VoidAuthorization or Refund as policy permits
  Compensate A: MarkOrderCancelled (do not delete audit)
  Record step outcomes and unresolved compensation tasks
~~~

In implementation, **compensation order** must respect dependencies and partial side effects; sometimes **forward recovery** is preferable if compensating is unviable. Never blindly assume Saga compensation reverses every step in one fixed order.

### 7.4. Saga Provides No Automatic Isolation

In a Saga, each step commits locally and concurrent transactions can observe intermediate states. If funds credit before debiting, a recipient might spend them before compensation executes. **Behavior already taken cannot be undone** merely by flipping a balance back.

Mitigation techniques:

- **Semantic locks**: `PENDING` records cannot be consumed as `CONFIRMED`.
- **Reservations** with TTLs and confirmed states.
- **Versioned state transitions** / optimistic locking to ignore stale events.
- **Escrow/restricted balances** with accounting invariants.
- **Pre-designed compensations** with escalation/manual fallback.
- **Audit trails** logging "written then cancelled" rather than hard deletes.

### 7.5. Seata Saga State-Machine Definitions Must Match Engine Version

Seata Saga models process graphs via **JSON state machines**, pairing service tasks with compensations. The JSON below is a **conceptual model**, not a schema guaranteed across every release:

~~~json
{
  "sagaName": "EnrollCourse",
  "version": 1,
  "steps": [
    {"name": "CreateOrder", "compensate": "CancelOrder"},
    {"name": "ReserveSeat", "compensate": "ReleaseSeat"},
    {"name": "AuthorizePayment", "compensate": "VoidOrRefundPayment"},
    {"name": "GrantAccess", "compensate": "RevokeAccess"}
  ],
  "failurePolicy": "compensate-or-forward-with-manual-review",
  "idempotencyKey": "enrollment-attempt-id"
}
~~~

**This JSON is explanatory architecture pseudocode**, not official Seata engine config. For Seata Saga, use StateMachine JSON syntax and v2.x samples compatible with `StateMachineEngine`, validating step/compensation mappings before publishing.

### 7.6. Three Edge Cases Compensations Must Handle

- **At-least-once retry:** receiving `RefundPayment(orderId)` twice refunds only once.
- **Empty compensation:** rollback arrives when the original step never committed → do not release someone else's resource.
- **Hanging:** a delayed original step retry arrives **after** compensation → block creating inconsistent state.
- **Partial compensation failure:** refund API temporarily fails → enter `COMPENSATION_PENDING`, retry/DLQ/escalate rather than marking COMPLETED.
- **Irreversible actions:** sent emails or consumed third-party fees/coupons require business resolution and operator alerts.

## 8. XA: 2PC with Transaction Resources and Long Locks

### 8.1. Differing from AT on When Resources Release

In **Seata XA mode**, the RDBMS must support the **XA protocol**. Branches run SQL up to **XA prepare**, typically **holding resources and locks** while awaiting the global decision.

~~~mermaid
sequenceDiagram
  participant TM as TM
  participant TC as TC
  participant DB1 as XA DB A
  participant DB2 as XA DB B
  TM->>TC: Begin XID
  TM->>DB1: Work + XA PREPARE
  TM->>DB2: Work + XA PREPARE
  alt All prepared
    TM->>TC: Global COMMIT
    TC->>DB1: XA COMMIT
    TC->>DB2: XA COMMIT
  else Failure or timeout
    TM->>TC: Global ROLLBACK
    TC->>DB1: XA ROLLBACK
    TC->>DB2: XA ROLLBACK
  end
~~~

Advantages: uses database transaction protocols to maintain prepared states, avoiding AT's early exposure of local commits. Drawbacks: **prepared/in-doubt branches hold locks and connections longer**, complicating DB logs and coordinator recovery; timeouts or crashes can block other services. **Never stretch XA across non-XA payment APIs, SMQ, or email.**

### 8.2. When Does XA Make Sense?

- All participants are verified **XA-compatible databases/resources**.
- Flows are **brief**, write-light, and involve no slow human or remote provider waits.
- Business invariants demand stronger atomic coordination than compensation provides.
- The team runs **prepared-transaction monitoring and recovery runbooks** and accepts throughput costs.

**Do not equate XA with "always safer"**: timeouts, network partitions, stuck prepared transactions, and lock starvation can behave worse than eventual consistency on long flows or external APIs.

### 8.3. Seata XA vs. AT: DataSource Proxies Must Differ

Seata XA documentation specifies `DataSourceProxyXA`, whereas AT uses `DataSourceProxy` or matching AT auto-proxy config. Starting in Seata 2.x, auto-proxy supports selecting mode by version settings. **Never double-proxy** with both starter auto-proxy and manual wrappers, and never switch `AT→XA` solely by editing `@GlobalTransactional`.

## 9. Architectural Decision: Do You Truly Need a Synchronous Distributed Commit?

### 9.1. Options for an Online Learning Platform

| Requirement | Preferred candidate | Rationale |
| --- | --- | --- |
| Order + order items in one RDS | Local `@Transactional` | Simple ACID, minimal failure boundaries |
| Order + seats in two internal RDS DBs, < few sec, JDBC supported | Seata AT or business reservation | Keeps multi-DB writes aligned; test lock/rollback behavior |
| Hold seats and funds with reserve/cancel semantics | TCC | Explicit application control over reservation states |
| Online payments, 3-D Secure, email/OSS, external APIs | Saga + outbox | Avoids long global DB locks; business compensations |
| Emit event after RDS commit | Transactional outbox | Ties durable event intent to local commit |
| Strict DB XA coordination, short flow, XA resources | XA | Explicit prepare/recover at higher locking cost |
| Long-running course video rendering/transcoding | Queue + idempotent job/Saga | Minutes/hours retries, unsuitable for DB global TX |

### 9.2. Start from Bounded Contexts and Data Ownership

Splitting three microservices that **all write directly to the same RDS table** is an anti-pattern—Seata cannot fix muddled ownership. Before adopting Seata, answer:

- Which service **owns** order, payment, and seat data?
- Can atomic state changes live inside **one service/database**?
- Is a `PENDING` state acceptable to the business? If so, eventual consistency is often simpler.
- Are real-time strongly consistent reads required, or is **convergent state** within seconds sufficient?
- If an external service fails, how far can compensation reach?
- Is there a reconciliation ledger to catch stuck eventual workflows?
- Is an ops team prepared to run TC, locks, undo logs, and recovery?

**Do not force HTTP, databases, ApsaraMQ, and external providers under one XID** when they lack a shared participant protocol.

### 9.3. Decide Using Failure Budgets, Not Slogans

If the platform must never oversell seats yet tolerates a 5-second pending confirmation, an **atomic conditional reservation inside the seat-owning RDS**, combined with an outbox event and eventual order reconciliation, meets the requirement without needing a distributed transaction across inventory and order. Conversely, expecting <200 ms latency across 4 RDS instances and 2 RPCs under global XA/AT will struggle against SLOs.

Good architecture **minimizes participants and transaction duration**, even when Seata is used.

## 10. Integrating Spring Cloud Alibaba, Nacos, and Seata on Alibaba Cloud

### 10.1. Align Versions Before Adding Dependencies

Official **Spring Cloud Alibaba 2025.x Release Notes** specify:

| Spring Cloud Alibaba | Spring Cloud | Spring Boot | BOM-managed Seata |
| --- | --- | --- | --- |
| `2025.0.0.0` | `2025.0.0` | `3.5.0` | `2.5.0` |
| `2025.1.0.0` | `2025.1.0` | `4.0.0` | `2.5.0` |

Apache Seata publishes a current **v2.6 deployment guide**. Seata Server/SDK 2.6 introduces differences (such as separating NamingServer and Console since 2.4) compared with 1.5.x guides. **Separate the SCA dependency baseline from standalone Seata releases**; manually bumping Seata requires compatibility tests, dependency-tree inspection, and excluding SCA's transitive starter properly.

**Do not copy Spring Cloud Alibaba 2.2.x snippets** (Spring Boot 2.3/Seata 1.x) into 2025.x projects; package names, properties, serialization, SQL scripts, and APIs differ.

### 10.2. Illustrative Maven BOM and Dependencies

~~~xml
<!-- Maven snippet for Spring Boot 3.5 / Spring Cloud 2025.0 / SCA 2025.0.0.0.
     Assumes a matching Spring Boot parent or BOM is imported. -->
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>org.springframework.cloud</groupId>
      <artifactId>spring-cloud-dependencies</artifactId>
      <version>2025.0.0</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
    <dependency>
      <groupId>com.alibaba.cloud</groupId>
      <artifactId>spring-cloud-alibaba-dependencies</artifactId>
      <version>2025.0.0.0</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>

<dependencies>
  <dependency>
    <groupId>com.alibaba.cloud</groupId>
    <artifactId>spring-cloud-starter-alibaba-seata</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-jdbc</artifactId>
  </dependency>
  <dependency>
    <groupId>com.mysql</groupId>
    <artifactId>mysql-connector-j</artifactId>
    <scope>runtime</scope>
  </dependency>
  <!-- For RPC via BOM-compatible Spring Cloud OpenFeign,
       add the OpenFeign starter and verify XID propagation. -->
</dependencies>
~~~

This is a **POM excerpt, not a complete `pom.xml`**. Parent/Java settings must match your Spring Boot target; verify **effective POM / dependency tree** in builds. **Never declare both** `spring-cloud-starter-alibaba-seata` and a mismatched `seata-spring-boot-starter` without following 2.6 exclusion instructions, or duplicate autoconfigurations will collide.

### 10.3. Lab Config via Nacos Registry/Config

Seata maps **transaction group → TC cluster** to locate its coordinator. Using Nacos for registry and config:

~~~yaml
# application.yml — reference config for business services.
# NOT a fully vetted production configuration.
spring:
  application:
    name: order-service
  datasource:
    url: jdbc:mysql://rds-lab.internal:3306/seata_order_lab
    username: app_user_from_secret
    password: PROVIDED_BY_SECRET_INJECTION

seata:
  enabled: true
  tx-service-group: enroll-lab-tx-group
  enable-auto-data-source-proxy: true
  data-source-proxy-mode: AT
  registry:
    type: nacos
    nacos:
      application: seata-server
      server-addr: nacos-lab.internal:8848
      group: SEATA_GROUP
      namespace: lab-namespace-id
      cluster: default
  config:
    type: nacos
    nacos:
      server-addr: nacos-lab.internal:8848
      group: SEATA_GROUP
      namespace: lab-namespace-id
      data-id: seataServer.properties
~~~

**Property keys can vary by Seata/SCA version**; this highlights **registry application, Nacos namespace/group, transaction group, and auto-proxy**. Never hardcode real credentials like `app_user_from_secret`; inject via managed Secrets Manager or Kubernetes Secrets and **never commit Secret manifests to Git**. Check the exact generated configuration metadata of your chosen Seata release for naming variants such as `data-id` vs. `dataId`.

In **Nacos Config Center** (DataId `seataServer.properties`, group `SEATA_GROUP` in this lab, per the relevant config guide), add the mapping:

~~~properties
service.vgroupMapping.enroll-lab-tx-group=default
~~~

Meaning: business service transaction group `enroll-lab-tx-group` routes to the TC cluster named `default`. **This is distinct from Nacos service discovery groups**; the two are frequently confused. The TC server must register with matching application/group/namespace/cluster. In production, deploy **HA registry and TC clusters** and test failover.

### 10.4. Using Standalone Seata Client 2.6

The **Seata v2.6 Beginner Deployment Guide** documents using directly:

~~~xml
<dependency>
  <groupId>org.apache.seata</groupId>
  <artifactId>seata-spring-boot-starter</artifactId>
  <version>2.6.0</version>
</dependency>
~~~

If your project uses `spring-cloud-starter-alibaba-seata` from an SCA BOM managing Seata 2.5.0, **do not blindly add the 2.6.0 dependency alongside it**. Apache Seata upgrade guidance instructs **excluding SCA's transitive starter** before declaring the new starter and running compatibility tests. Start labs with **one BOM-published version matrix** before upgrading runtimes manually.

### 10.5. Deploying TC and State Store

~~~mermaid
flowchart LR
  ORDER["order-service pod(s)"] --> NACOS["Nacos / MSE registry"]
  INV["inventory-service pod(s)"] --> NACOS
  NACOS --> TC1["Seata TC pod A"]
  NACOS --> TC2["Seata TC pod B"]
  TC1 --> STORE["TC state store (DB/HA mode)"]
  TC2 --> STORE
  ORDER --> RDS1["RDS order: orders + undo_log"]
  INV --> RDS2["RDS inventory: seats + undo_log"]
  STORE --> BK["Backup + monitoring"]
~~~

On Alibaba Cloud:

1. Run **Seata TC** on ACK/ECS over **private VPC networking**, reachable only by business services and ops.
2. Keep **Nacos/MSE registry** within authorized private networks with auth and namespace isolation.
3. Persist **TC state** in a supported DB or HA mode with backups and tested failover.
4. Store application rows and AT `undo_log` in **business RDS databases**; do not conflate the TC store with business schemas.
5. Propagate XID and trace context across **service-to-service RPCs** via gateway/discovery frameworks.
6. **Multi-AZ** TC Pods alone are insufficient if the TC store or Nacos runs single-AZ or lacks cross-AZ security group rules.
7. **Cross-Region DR** is not automatic in Seata; RDS, Nacos, and TC state require restore checkpoints and reconciliation.
8. Each layer incurs quotas, latency, and costs; never expose TC to the public Internet.

In Seata **v2.6**, TC's default RPC port is **8091**, while NamingServer/Console components run separately (Console **8081**), differing from older docs citing `7091`. Never diagnose Seata 2.x using default ports from 1.x guides without verifying runtime configs.

### 10.6. AT Business DBs vs. the TC Store DB

| Database | Tables | Purpose |
| --- | --- | --- |
| **RDS Order** | `orders`, `undo_log` | Order records and rollback images for the order branch |
| **RDS Inventory** | `seats`, `undo_log` | Seat counts and rollback images for the inventory branch |
| **Seata TC store** | `global_table`, `branch_table`, `lock_table`, `distributed_lock`, `vgroup_table` per schema/version | Global/branch states, global locks, and coordinator mappings |

**Do not place TC tables inside every business schema**, nor place `undo_log` only in the coordinator DB expecting RMs to share it. Pull SQL DDL from the **exact Seata tag**: `script/client/at/db/` for business `undo_log`; `script/server/db/` for TC store. **Never copy 1.x blog schemas for TC 2.6.**

### 10.7. Seata DataSource Proxy and ORM Compatibility

Seata AT requires the **proxied `DataSource`** used by your DAOs, MyBatis, or JPA layer. With `seata-spring-boot-starter`, auto-proxy is typically enabled per the 2.6 guide. When managing multiple custom datasources, MyBatis-Plus dynamic datasources, or manual `DataSourceProxy`:

- Choose **one** proxying approach (auto **or** manual).
- Verify which datasource backs your transaction manager and check for double wrapping.
- Ensure every RM connection sees the proper XID/branch; unproxied transactions skip `undo_log` and global locks.
- For XA, switch to the XA proxy and supported DB drivers instead of retaining the AT proxy.
- Configure **transaction manager propagation** and Spring AOP properly; self-invocation on annotated methods bypasses interceptors.
- Verify SQL/ORM compatibility for your Seata version; do not assume all native queries, stored procedures, or triggers roll back cleanly.

## 11. AT Lab with Spring Boot, Seata, and Two RDS Schemas

### 11.1. Goal, Environment, and Safety

**Goal:** Watch one XID span services, commit two local branches on success, and automatically undo an already locally committed `orders` row when the inventory branch fails. Use **a lab MySQL and lab Nacos/Seata TC**, never production RDS or admin RAM credentials.

| Component | Sample value |
| --- | --- |
| Orchestrator | `enroll-coordinator`, Spring Boot lab |
| RM 1 | `order-service`, datasource `seata_order_lab` |
| RM 2 | `inventory-service`, datasource `seata_inventory_lab` |
| Database | 1 MySQL lab instance with **2 schemas** (sufficient for learning), or 2 lab RDS instances |
| TC | Seata Server matching the **SCA BOM version** |
| Registry | Private lab Nacos with dedicated namespace/group |
| RPC | Compatible OpenFeign/RestTemplate + XID propagation integration |
| Data | Synthetic orders, courses, and seats; zero PII |
| AT schema | `undo_log` in **both schemas** |
| Expected failure | Inventory rejection/exception triggers global rollback |
| Monitoring | XID, branch state, `undo_log` counts, SQL row states |
| Cleanup | Only approved lab resources |

Using two schemas on one lab instance lowers cost; production microservices typically own separate RDS instances. **This lab does not validate failover across separate RDS instances or AZs.** Keep DB endpoints private and secrets injected securely.

### 11.2. Step 1 — Initialize Two Lab Business Schemas

~~~sql
-- ONLY ON AUTHORIZED LAB MYSQL.
-- CREATE DATABASE intentionally fails if already present rather than dropping someone else's data.
CREATE DATABASE seata_order_lab CHARACTER SET utf8mb4 COLLATE utf8mb4_bin;
CREATE DATABASE seata_inventory_lab CHARACTER SET utf8mb4 COLLATE utf8mb4_bin;

CREATE TABLE seata_order_lab.orders (
  order_id VARCHAR(64) NOT NULL PRIMARY KEY,
  course_id VARCHAR(64) NOT NULL,
  learner_id VARCHAR(64) NOT NULL,
  state VARCHAR(16) NOT NULL,
  amount_minor BIGINT NOT NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE seata_inventory_lab.seats (
  course_id VARCHAR(64) NOT NULL PRIMARY KEY,
  available INT NOT NULL,
  confirmed INT NOT NULL DEFAULT 0,
  updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

INSERT INTO seata_inventory_lab.seats
  (course_id, available, confirmed)
VALUES ('course-java-lab', 3, 0);
~~~

This is a **demo schema**. Production needs tenant scoping, unique constraints, versioning, audit trails, payment ledgers, and never trusting caller-supplied `learner_id`. Any insert requires authorized DB permissions and an identified transaction owner.

### 11.3. Step 2 — Create `undo_log` in Both Schemas

**The `undo_log` table is mandatory for AT**; exact DDL varies by version/engine. Reference MySQL DDL from Seata v2.x docs:

~~~sql
CREATE TABLE seata_order_lab.undo_log (
  id BIGINT NOT NULL AUTO_INCREMENT,
  branch_id BIGINT NOT NULL,
  xid VARCHAR(128) NOT NULL,
  context VARCHAR(128) NOT NULL,
  rollback_info LONGBLOB NOT NULL,
  log_status INT NOT NULL,
  log_created DATETIME(6) NOT NULL,
  log_modified DATETIME(6) NOT NULL,
  PRIMARY KEY (id),
  UNIQUE KEY ux_undo_log (xid, branch_id),
  KEY ix_log_created (log_created)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE seata_inventory_lab.undo_log
LIKE seata_order_lab.undo_log;
~~~

**When running the lab**, apply SQL directly from your chosen Seata release tag rather than treating this sample as canonical DDL. Never drop or truncate `undo_log` in production to clear a stuck rollback; losing rollback info can leave data **unrecoverable as intended**.

### 11.4. Step 3 — Configure TC Store and Registry

- Deploy a **lab** Seata TC using file store only if single-node state loss on crash is acceptable, or DB/HA store per docs.
- Use a **dedicated TC schema** (`script/server/db`) for DB mode rather than `seata_order_lab`.
- Register TC in Nacos as `seata-server` with matching group, namespace, and cluster.
- Add transaction group mapping `enroll-lab-tx-group=default` pointing services to Nacos.
- Ensure TC port 8091 and registry access are reachable privately across lab Pods without opening to the Internet.
- Start TC before business services and inspect logs for successful Nacos registration.

**Do not reference `seata-server` via Docker localhost if services run across separate ACK hosts.** Use topology-appropriate DNS/discovery and confirm Nacos registers reachable Pod/service IPs.

### 11.5. Step 4 — Bind XID in Coordinator and Branches

~~~java
// Java / Spring Boot pseudocode for transaction boundary.
// import org.apache.seata.spring.annotation.GlobalTransactional;
// import org.apache.seata.core.context.RootContext;

@Service
public class EnrollmentCoordinator {
    private final OrderClient orderClient;
    private final InventoryClient inventoryClient;

    public EnrollmentCoordinator(OrderClient order, InventoryClient inventory) {
        this.orderClient = order;
        this.inventoryClient = inventory;
    }

    @GlobalTransactional(name = "enroll-course", rollbackFor = Exception.class)
    public void enroll(String orderId, String learnerId, String courseId) {
        String xid = RootContext.getXID();
        if (xid == null) {
            throw new IllegalStateException("Seata global XID missing");
        }

        orderClient.createPending(orderId, learnerId, courseId);
        inventoryClient.reserve(courseId, orderId);
        // Throwing from reserve with proper propagation triggers global rollback.
    }
}
~~~

**Important:** invoke `enroll` **through a Spring proxy bean**, not via `this.enroll(...)` self-invocation. Never catch an exception from `inventoryClient.reserve` only to return JSON `success:false` without rethrowing: TM may trigger a **global commit** if it sees normal return flow.

### 11.6. Step 5 — Order and Inventory Branches

~~~java
// PSEUDOCODE RM order-service; HTTP Controller/Feign definitions omitted.
@Service
public class OrderBranchService {
    private final JdbcTemplate jdbc;

    public OrderBranchService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void createPending(String orderId, String learnerId, String courseId) {
        requireGlobalXid(); // assert RootContext.getXID()!=null
        jdbc.update(
          "INSERT INTO orders(order_id, course_id, learner_id, state, amount_minor) "
        + "VALUES (?, ?, ?, 'PENDING', 100000)",
          orderId, courseId, learnerId
        );
    }

    private void requireGlobalXid() {
        if (RootContext.getXID() == null) {
            throw new IllegalStateException("Branch did not join global TX");
        }
    }
}

@Service
public class InventoryBranchService {
    private final JdbcTemplate jdbc;

    public InventoryBranchService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void reserve(String courseId, String orderId) {
        requireGlobalXid();
        int n = jdbc.update(
          "UPDATE seats SET available=available-1, confirmed=confirmed+1 "
        + "WHERE course_id=? AND available>0",
          courseId
        );
        if (n != 1) {
            throw new IllegalStateException("NO_AVAILABLE_SEAT");
        }
    }

    private void requireGlobalXid() {
        if (RootContext.getXID() == null) {
            throw new IllegalStateException("Branch did not join global TX");
        }
    }
}
~~~

**This skeleton is not compile-ready**: classes, imports, and Feign controllers are omitted. Note that `orderId` in `reserve` does not yet record an idempotency row: **production requires a business reservation key** to prevent double-reserving an order or oversharing seats, even with Seata. The lab uses minimal SQL solely to demonstrate AT rollback—never use this verbatim for real ledgers or payments.

### 11.7. Step 6 — Propagate XID Across Feign/HTTP

- With the compatible **Spring Cloud Alibaba Seata integration**, OpenFeign/RestTemplate automatically propagates transaction context (per SCA Quick Start).
- On both order-service and inventory-service, log `RootContext.getXID()` in the lab and compare it to the coordinator's XID.
- Confirm **global and branch registrations** inside Seata TC rather than checking only the header string.
- If using custom OkHttp/WebClient/gRPC, queues/ApsaraMQ, or thread pools, **do not assume XID propagates automatically**; test instrumentation and redesign async boundaries where needed.
- **Strip untrusted public XID headers** at edge/API gateways so external callers cannot spoof transaction contexts.
- **Never stretch one XID across an MQ event consumed minutes later** expecting synchronous AT semantics. Use Saga/outbox for async work.

### 11.8. Step 7 — Happy-Path Test

Invoke the coordinator using an authorized test client:

~~~http
POST /lab/enrollments
Content-Type: application/json
X-Lab-Token: REPLACE_WITH_AUTHORIZED_TEST_TOKEN

{"orderId":"order-lab-1001","learnerId":"learner-lab-7","courseId":"course-java-lab"}
~~~

**Note:** the endpoint above is **illustrative**; controller and auth code are omitted from the skeleton. Implement the lab endpoint and proper authentication before running, and avoid real PII in payloads.

Before the test, seats should read `available=3, confirmed=0`; afterward:

~~~sql
SELECT order_id, state FROM seata_order_lab.orders
WHERE order_id='order-lab-1001';

SELECT course_id, available, confirmed
FROM seata_inventory_lab.seats
WHERE course_id='course-java-lab';
~~~

**Expected hypothesis:** one order row created, seats read `available=2, confirmed=1`, and the global transaction marks completed/committed. After phase-2 cleanup, `undo_log` may be empty; **do not assume `undo_log=0` at an arbitrary instant proves no XID ran**.

### 11.9. Step 8 — Intentional Rollback Test

In the **lab**, allow the inventory branch to read an authorized test-only flag `X-Lab-Fail-After-Order=true`, or use an approved test double that throws an exception **after the order branch commits locally** and **before the inventory branch succeeds**.

~~~text
Global XID started
  order branch local COMMIT (order-lab-fail-1002 exists temporarily)
  inventory branch throws NO_AVAILABLE_SEAT / injected failure
  TM global ROLLBACK
  Seata TC instructs order RM rollback
  order undo_log restores before image; order row removed
  inventory unchanged
  global state reaches rollback-completed after retries, if necessary
~~~

**Never intentionally fill RDS disks or kill production TC instances** to trigger errors. Wait for TC rollback completion or timeout and inspect failed/retrying status before concluding verification.

~~~sql
-- After confirming global rollback has finished:
SELECT COUNT(*) AS order_should_be_absent
FROM seata_order_lab.orders
WHERE order_id='order-lab-fail-1002';

SELECT available, confirmed FROM seata_inventory_lab.seats
WHERE course_id='course-java-lab';
~~~

**Expected:** order count **0**, inventory unchanged from before the failed test. If rollback stalls with rows lingering in `undo_log`, record FAIL and investigate instead of deleting undo rows.

### 11.10. Step 9 — Test Lost XID via Staging Integration Test

Build a staging **HTTP mock/stub** that omits XID propagation. Expected results:

- Order/inventory services check `RootContext.getXID()` and **fail closed** when a required branch lacks an XID.
- The coordinator receives the exception and rolls back instead of silently leaving an orphan local commit.
- A companion integration test using proper Feign instrumentation proves **both branches share one XID**.

**Never claim a rollback test "passed" when a branch failed to register with TC.** Inspect TC transaction/branch status alongside DB state before validating framework wiring.

### 11.11. Step 10 — Lab Verification and Cleanup

| Check | Evidence |
| --- | --- |
| Build/dependency compatibility | Spring Boot/Cloud/SCA/Seata versions match BOM |
| TC reachable | Valid registry mapping and port 8091 |
| XID propagation | Matching XID in coordinator and every RM |
| Commit case | Order row exists, inventory decrements by one |
| Rollback case | Order row removed, inventory unchanged |
| Undo cleanup | Phase-2 finishes promptly |
| Concurrent enrollment | No `available<0` or overselling |
| Failure injection | Mock/test toggles restricted to staging |
| Logs/security | No leaked credentials, learner PII, or public XID trust |
| Cost/cleanup | No unintended billable lab resources left active |

Afterward, clean up **only** lab business schemas/tables, lab TC, private Nacos namespace/test services, lab pods/secrets, and approved logs. **Never drop `undo_log`, `global_table`, or `lock_table` on a shared multi-app TC instance**, and never delete shared Nacos, RDS, VPC, or RAM resources.

## 12. Fault Model: Timeouts, Ambiguous Commits, and Rollback Traps

### 12.1. Global Outcomes Differ from HTTP Responses

A client receiving `504 Gateway Timeout` on `POST /enrollments` faces multiple possibilities:

- **Case A:** TM/TC never committed, global rollback finished, no order exists.
- **Case B:** branches committed and global commit succeeded, but the HTTP response dropped.
- **Case C:** global transaction sits in `Committing/CommitRetrying/RollbackRetrying`; TC needs recovery time.
- **Case D:** an RM lost the XID or wrote unproxied, resulting in an **uncoordinated local commit**.

With an identical client timeout, the outcome cannot be guessed. Guard with a **stable business idempotency key (order/enrollment attempt)** and status queries backed by the **authoritative business database**, never retrying with a newly minted order ID.

### 12.2. Failure Matrix and Expected Behavior

| Timing / fault | AT | TCC/Saga/XA | Evidence & response |
| --- | --- | --- | --- |
| TM crash before Begin XID | No global TX started | No global TX started | No local commit yet; retry with stable key |
| TC unreachable before Begin | Cannot begin XID | Cannot begin | Fail fast / return 503; never run uncoordinated |
| Branch drops XID | Can locally commit outside AT | TCC resource unregistered | Fail closed via assertion; contract tests |
| Network timeout after local branch commit | TC may trigger rollback | TCC/Saga step may have run | Query global/branch state; never blindly reverse |
| Missing AT `undo_log` | No before-image rollback | TCC/Saga do not use AT `undo_log` | No-go; fix DDL/proxy and verify before enabling |
| AT phase-2 undo hits modified row | Dirty-data / rollback conflict | N/A under same semantics | Alert, inspect data; never blindly disable validation |
| AT global lock conflict | Branch retries/times out | TCC reserves contend in app logic | Shorten TX, eliminate hot row, redesign strategy |
| TCC Cancel arrives before Try | Not TCC | Empty rollback / hanging | Fence/tombstone blocking delayed Try |
| TCC Confirm retried | Not TCC | Risk of double charge/deduction | Idempotent state machine / unique keys |
| Saga compensation blocked | Not AT undo | Stuck in COMPENSATION_PENDING | Manual escalation / forward recovery |
| XA prepared branch + TC crash | Not XA (unless XA mode) | Locks held until recovery | HA TC/store, inspect prepared XIDs |
| RDS failover mid-rollback | Rollback retries may stall | Retries branch/compensation per mode | Restore connectivity, let TC retry, reconcile |
| Payment provider charged | AT DB rollback **does not undo charge** | Saga refunds/voids if API allows | Business ledger/outbox and idempotency |
| ApsaraMQ publish ACK lost | Cannot auto-roll back event | Saga event step needs dedupe | Outbox publisher retries with stable `event_id` |
| Caller retries POST after 504 | Risks spinning new global TX | Risks duplicate TCC/Saga | Dedupe business request prior to Begin |
| TC store loses state | Global locks/branch state lost | Recovery context lost | Backups / HA store, tested DR drills |

### 12.3. Never Swallow Exceptions at the TM Boundary

~~~java
// Anti-pattern: system treats transaction as committed despite branch failure.
@GlobalTransactional
public Result badEnroll(String orderId) {
    orderClient.create(orderId);
    try {
        inventoryClient.reserve(orderId);
    } catch (Exception ex) {
        return Result.failed("Inventory rejected"); // TM sees normal method return!
    }
    return Result.success();
}

// Better pseudocode: exception exits through global TX interceptor.
@GlobalTransactional(rollbackFor = Exception.class)
public Result enrollOrThrow(String orderId) {
    orderClient.create(orderId);
    inventoryClient.reserve(orderId); // throws on business failure
    return Result.success();
}
~~~

**Note:** Seata global rollback is driven by the framework's **transaction interceptor/return path**; catching exceptions, logging, and returning a failure wrapper object hides the rollback signal from TM. If APIs return business error codes, translate rollback-worthy codes into exceptions at the TM boundary. Also never span global TX over endpoints returning 202 for async background work.

### 12.4. Rollback Conflicts Differ from Backend Exceptions

- **Phase-1 business exception**: TM requests rollback.
- **Global lock conflict**: branch cannot acquire global lock per policy; locally rolls back or retries.
- **Undo validation conflict**: current row differs from recorded after image, indicating an unproxied dirty write. Never "force restore before image" without knowing who owns the subsequent write.
- **Rollback retrying**: TC is still recovering. A client HTTP 500 does not prove rollback failed permanently or finished.
- **Unretryable failure**: requires DB/TC/operator intervention per runbook with captured evidence.
- **TCC/Saga compensation failure**: requires retrying or fixing the business action / third-party API, not an undo SQL script.

### 12.5. Timeout Budgets and Participant Counts

If Seata global timeout is 60 seconds while each service sets a 30-second HTTP timeout and clients retry 3 times across 2 layers, the global transaction can expire mid-retry, leaving **branches in mixed states**. Ensure:

\[
T_{\text{global}} > T_{\text{critical path expected}} + T_{\text{bounded retries}} + \text{margin},
\]

while **keeping global timeouts compact** so AT global locks or XA prepared locks are not held excessively.

Sample budget for a **short, synchronous 3-branch flow**:

| Step | Budgeted time (example) |
| --- | ---: |
| Order DB write | 150 ms |
| Inventory RPC + DB write | 250 ms |
| Account RPC + DB write | 300 ms |
| TC overhead/network | 100 ms |
| Variance headroom | 200 ms |
| **Total target** | **1,000 ms** |

These are **hypothetical lab targets**, not standard Seata/Alibaba Cloud latencies. If a payment gateway or user confirmation needs **minutes**, never stretch AT/XA timeouts to cover the flow; switch to Saga/outbox.

### 12.6. Idempotency Beyond Seata's Scope

Even if one XID commits strictly once, **the client can trigger a second XID** by retrying POST with a fresh request unless guarded:

- Unique `(tenant_id, enrollment_attempt_id)` in RDS.
- Request hash verification matching key and payload.
- Stable business `orderId` and TCC reservation ID across retries.
- Inbox deduplication on downstream event consumers.
- External provider idempotency keys per provider contract.
- Never use `XID` as the sole business idempotency key, since every retry mints a new XID.

## 13. Alternatives: Transactional Outbox, Idempotent Consumers, and Reconciliation

### 13.1. RDS Transaction + Event Intent Handles Smaller Scope

When the sole goal is **emitting an event if and only if an order commits**, Seata distributed transactions **are unnecessary**. One local transaction writes `orders` and `event_outbox` atomically:

~~~mermaid
sequenceDiagram
  participant API as Spring Boot order-service
  participant RDS as RDS MySQL
  participant PUB as Outbox publisher
  participant MQ as ApsaraMQ
  participant INV as Inventory consumer
  API->>RDS: BEGIN; INSERT order + event_outbox
  RDS-->>API: COMMIT
  API-->>API: Return 202 / operation ID
  PUB->>RDS: Claim PENDING event
  PUB->>MQ: Publish stable event_id
  MQ-->>PUB: ACK (or timeout unknown)
  PUB->>RDS: Mark SENT after ACK
  MQ->>INV: At-least-once delivery
  INV->>INV: Processed-event dedupe + DB TX
  INV-->>MQ: Consumer ACK after commit
~~~

**Successful RDS commit guarantees event intent durability**; a publisher dispatches asynchronously afterward and retries across MQ outages. Lost broker ACKs can produce duplicate publishes, so consumers must be **idempotent**. While not an atomic commit between RDS and MQ, this delivers **eventual reliable delivery** subject to outbox retention, retries, and operations.

### 13.2. Minimal Outbox Schema

~~~sql
-- Lab database only; do not run on production RDS verbatim.
CREATE TABLE event_outbox (
  event_id VARCHAR(128) NOT NULL PRIMARY KEY,
  aggregate_id VARCHAR(64) NOT NULL,
  aggregate_version BIGINT NOT NULL,
  event_type VARCHAR(64) NOT NULL,
  payload JSON NOT NULL,
  state VARCHAR(20) NOT NULL DEFAULT 'PENDING',
  attempts INT NOT NULL DEFAULT 0,
  next_attempt_at DATETIME(6) NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  sent_at DATETIME(6) NULL,
  KEY ix_pending (state, next_attempt_at, created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
~~~

Publishing should track states (`PENDING / SENDING / SENT / ERROR_REVIEW`), claim leases/CAS, and retention policies. Never mark SENT before broker ACK; crashing after ACK but before marking SENT re-drives a duplicate with the same `event_id`, which downstream deduplicates by business key.

### 13.3. Idempotent Consumers and External Side-Effect Boundaries

~~~sql
-- Lab consumer DB.
CREATE TABLE processed_events (
  consumer_name VARCHAR(64) NOT NULL,
  event_id VARCHAR(128) NOT NULL,
  processed_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (consumer_name, event_id)
) ENGINE=InnoDB;
~~~

Inside the **same consumer DB transaction**, insert the marker if absent, apply the local business mutation, commit, and only then ACK the message / commit the offset. Without atomicity between the marker and business state, crashes risk dropped or duplicated effects. For external email or payment APIs, enforce provider idempotency or use a **subsequent outbox**, never expecting an RDS rollback to unsend an email.

### 13.4. Comparing Outbox and Seata AT

| Criterion | **Seata AT** | **Outbox + event-driven** |
| --- | --- | --- |
| Business flow | Synchronous multi-branch global XID | Asynchronous chained local commits |
| API latency | Waits for RPCs/global outcome | Can return 202 right after local durable commit |
| Cross-DB atomicity | Global rollback per AT mode | Eventual consistency + compensation |
| Failure model | Global locks, undo logs, TC uptime | Retries, duplicate deliveries, backlogs, reconciliation |
| Best fit | Short flows across controlled JDBC RDSs | Notifications, long flows, heterogeneous resources |
| Complexity | DataSource proxy, TC store, locks | Outbox dispatcher, inbox dedupe, state machines |
| Security | TC/XID/`undo_log`/private RPC | MQ identities and outbox payload protection |
| Observability | XID/branch/global states | `event_id`, outbox age, consumer lag |
| SLO | Short-lived global transactions | Time-to-convergence and backlog freshness |

**Never view outbox as "less correct" or Seata as "inherently more accurate"**: they uphold **different consistency contracts**. Whenever `PENDING` is acceptable, outbox/Saga usually pairs much better with cloud-native messaging and external APIs.

### 13.5. Reconciliation Is the Final Guardrail

Scheduled periodic checker:

~~~text
For all PAID orders older than allowed convergence threshold:
  if enrollment entitlement missing:
    verify event_outbox and consumer receipts
    re-drive event idempotently or open incident
  if seat reservation still PENDING too long:
    inspect saga/TC state and owner-approved compensation
  if payment duplicated:
    compare provider ledger and internal payment_attempt_id
    stop automatic retry; escalate refund/adjustment

Never blindly UPDATE balances or DELETE orders to hide mismatches.
~~~

Reconciliation requires **scope, time windows, business keys**, count metrics, and audited remediation actions. Seeing "global completed" in Seata TC never proves the payment gateway or enrollment email also succeeded.

## 14. Operating Seata TC on Alibaba Cloud: HA, Metrics, Logs, and DR

### 14.1. Production Dependencies

| Dependency | Risks | Requirements |
| --- | --- | --- |
| **Seata TC Pods** | Crashes, disconnects, rolling upgrades | Multiple replicas, health probes, graceful shutdown |
| **TC state store** | DB failover, ephemeral/Redis state loss | HA backups, tested recovery; never use single-node file mode in prod HA |
| **Nacos/MSE registry** | Wrong namespace/group, discovery failure | Redundant endpoints, private VPC, auth and monitoring |
| **Business RDS** | TX stalls, `undo_log` growth, lock waits | RDS HA, slow-query tuning, schema/undo retention |
| **Inter-service RPC** | Timeouts, partitions, dropped XID | Budgeted retries, XID propagation tests, tracing |
| **ACK Pods / ECS** | Pod churn, restarts | Connection draining, readiness probes, bounded HPA |
| **ApsaraMQ** | Event retries/lag | Outbox/inbox, DLQ, isolated TX boundaries |
| **Secrets/RAM** | Leaked TC credentials or DB passwords | KMS/Secrets Manager, least privilege, rotation |
| **CloudMonitor/SLS** | Missing incident forensics | Alerts on global retries/timeouts/locks/undo |
| **Billing** | Growing TC nodes, DB/network/logs spend | Budgets, headroom, and deprovisioning |

### 14.2. TC File, DB, Redis, and Raft Stores

Per Seata v2.6 documentation:

- **File mode**: suited for standalone/simple labs, persisting sessions to local files. Lacks automatic cluster durability on ephemeral Pod disks.
- **DB mode**: shares state and global locks in a database; inherits HA when backed by an HA DB, at the cost of extra DB latency and maintenance.
- **Redis mode**: offers high throughput, requiring proper Redis persistence/HA config to survive restarts without state loss.
- **Raft mode**: built-in consensus replicating state across TC nodes; must follow documented voter counts, topology, and persistent volume rules.

**There is no universal default.** Weigh **state RPO/RTO**, AZ placement, private networking, backups, consistency, and quorum-loss recovery. Losing Seata TC state can be worse than losing metrics: RMs still hold `undo_log` records with no coordinator telling them whether to commit or roll back.

### 14.3. Minimum Metrics and Alerts

| Metric / signal | Source | Purpose |
| --- | --- | --- |
| Active global transactions | TC/Seata console/metrics | Detect lingering XIDs |
| Commit/rollback counts & rates | TC logs/metrics | Track baseline pace and failure rates |
| Global timeout count | TC/TM | Spot deadline overruns |
| Prolonged `Committing/CommitRetrying/RollbackRetrying` | TC status table/console | Catch stuck recovery branches |
| Global lock conflicts/retries | TC/RM | Identify hot-row contention and throughput drag |
| Branch registration failures | RM/TC | Catch XID, registry, or proxy misconfigurations |
| `undo_log` row count/age/bytes | Business RDS | Catch stalled cleanup or retention leaks |
| RDS lock waits/deadlocks | RDS metrics/slow logs | Spot AT/XA contention |
| XA prepared/in-doubt TX count | DB engine/ops API | Detect held resources |
| TCC fence / Saga backlog | Business DB / state engine | Catch stalled retries/compensations |
| CPU/memory/network/RPC p99 | TC Pod/ACK/CloudMonitor | Catch saturation or failovers |
| XID + trace correlation | SLS/OpenTelemetry logs | Trace failures across services |
| Outbox pending age/DLQ | DB/MQ | Monitor E2E reliability outside Seata |
| RDS failovers, TC store errors | CloudMonitor/DB audit | Guide post-incident recovery |
| Cost by resource group | Billing/Cost Center | Track lab vs. production spend |

### 14.4. Global Timeouts and Lock Contention

When workloads share a `hot row` such as one aggregate seat counter updated by every learner, every global TX contends on a **global-lock hotspot**. Scaling ACK Pods up can **increase lock conflicts** instead of throughput. Mitigations:

1. Shrink critical sections and minimize branches/RPCs inside global TX.
2. Keep slow reads and blocking external HTTP calls outside global TX.
3. Shard or partition records by business key where invariants permit.
4. Use an **inventory reservation owner** with local atomic conditional updates + outbox instead of global TX per request.
5. Tune lock retry/timeout **from measurements**, never raising limits blindly.
6. Verify SQL indexes and InnoDB lock spans; slow local queries stretch global lock holds.
7. In TCC, reserve capacity per business key rather than a single global hotspot row where possible.

### 14.5. Recovery and Dangerous Console Operations

Seata 2.6 Console provides actions to **stop/retry global transactions, alter statuses, or delete transactions/branches/global locks**. **Never invoke Force Delete Global Transaction/Global Lock simply to "turn the dashboard green"**: docs warn this can cause **dirty writes** by removing lock/state guards before rollback finishes.

Minimal runbook for a stuck rollback:

1. Record XID, branch IDs, services/RDS instances, global status, and timeout timestamp.
2. Capture logs/traces, identify the **business key**, and determine which side is authoritative.
3. Check TC/RDS connectivity, error logs, schemas, and `undo_log` presence.
4. Inspect current row values, after-image validation failures, unproxied writers, and lock waits.
5. Repair broken dependencies/permissions/networking first so TC's automatic retries can recover transient faults.
6. If recovery stays blocked, DBA/SRE and business owner jointly approve remediation per Seata Console docs.
7. Never force rollback/delete without checking external side effects (charges, refunds, notifications).
8. Post-recovery, reconcile order–seat–payment–enrollment using stable business IDs.
9. Document root cause/prevention and codify the scenario into regression tests.

### 14.6. Security, Privacy, and Multi-Tenant Isolation

- **Never expose Seata RPC or Console directly to the Internet**; use private networking and service auth/mTLS where supported.
- Isolate Nacos/MSE registry and TC stores inside **VPCs and namespace/config scopes** with least-privilege IAM/RAM.
- Protect TC Console and DB with strict auth and audit logs over anyone permitted to **force delete global locks**.
- Treat XID as internal context; reject user-supplied XID headers from Internet clients.
- `undo_log` stores **before/after images of sensitive data**, potentially including PII or payment fields. Apply disk encryption, secure backups, tight log access, and retention limits; never paste raw `rollback_info` into public tickets.
- Logs/traces need `trace_id, xid, branch_id, service, status`, **not raw learner names, emails, or card numbers**.
- Enforce per-tenant authorization and data ownership in business logic; Seata **does not check tenant permissions** merely because branches share an XID.
- Minimize RDS, Nacos, and TC security groups/whitelists; load credentials via Secrets Manager/KMS instead of Git or Java source.

### 14.7. Cost and Performance

\[
C_{\text{Seata architecture}} \approx
C_{\text{TC compute+HA}}
+C_{\text{TC state DB/Redis}}
+C_{\text{business RDS overhead}}
+C_{\text{network/RPC}}
+C_{\text{logs+monitoring}}
+C_{\text{operations/DR}}.
\]

AT adds **before/after image queries, `undo_log` writes, global lock RPCs**, and phase-2 cleanup; XA increases **DB lock holds and blocked queries**; Saga/TCC add **state tables, compensations**, and operational logic. Measure **accepted throughput, P95 latency, RDS IOPS, lock wait, restart recovery time, and cost per successful enrollment** rather than counting lines of Java.

On Alibaba Cloud, resources are billed independently by product, Region, and instance tier (ACK nodes, RDS, Tair, Nacos/MSE, SLS, CloudMonitor). **Seata OSS is free software**, while **its infrastructure and operations are not**.

## 15. Troubleshooting: Seata Fails to Roll Back or Transactions Stall

### 15.1. Symptom Lookup Table

| Symptom | Common causes | Verification & fix |
| --- | --- | --- |
| `@GlobalTransactional` runs yet XID is null | Bypassed Spring proxy, missing starter/auto-config, disabled | Check bean proxy, dependencies, TX interceptor, starter logs |
| Coordinator has XID, inventory branch shows null | HTTP/Feign interceptor didn't send/bind XID | Log callee XID, inspect transport integration, fail closed |
| Branch commits locally and ignores global rollback | RM never registered branch, unproxied DataSource | Inspect TC branch table, actual proxied DataSource, rollback test |
| `undo_log` table not found | Missing AT DDL in **business schema** | Create using exact Seata version script after approval |
| `undo_log` rows piling up | Phase-2 cleanup or TC comms failing, stuck TXs | Check XID states, cleanup worker, RM connectivity; do not delete manually |
| Rollback reports dirty data | Unproxied writer changed row after phase 1 | Audit business key, after images, and writers; reconcile manually |
| Global lock timeout | Hot row, local+global lock contention, retry budget | Shrink TX, trim participants, remove hotspot, tune from metrics |
| XA prepared locks held long | TC down or in-doubt branch | Inspect XA state/TC recovery; DBA coordination, avoid solo force commits |
| TCC Cancel skipped/fails | Unregistered resource, mismatched action name, exception | Check TCC registration, interface bindings, branch logs |
| TCC Confirm runs twice | Non-idempotent callback/retry | Unique/fence table + state-transition guards |
| Late TCC Try grabs resources after Cancel | Missing empty rollback/hanging fence | Add `tcc_fence_log` + tombstones and integration tests |
| Saga rolls back yet email was sent | Email is an irreversible side effect | Design business compensation/notice workflow and audit |
| Saga state machine stuck | Compensation API failing/timing out, non-durable logs | Inspect state engine logs, retry/recover/escalate manually |
| Branch `@Transactional` doesn't wrap | Self-invocation, wrong TX manager, visibility | Test transaction boundaries and Spring AOP |
| Downstream returns error code yet TM commits | Exception swallowed and turned into normal return | Re-throw mapped business exception at TM boundary |
| Cannot locate TC via Nacos | Mismatched namespace/group/app/cluster/vgroup mapping | Compare registry entries, `service.vgroupMapping`, network ports |
| TC connection timeout on 8091 | VPC/SG/DNS/service name/network policy block | Verify private connectivity, health, cluster routing |
| Seata Console missing on 7091 | Copied Seata 1.5.x config onto 2.4+ | Use current version's NamingServer/Console port |
| Startup fails after Seata upgrade | BOM mismatch, duplicate starters/classes | Inspect dependency tree, follow upgrade guide & tests |
| TC Pod restart wipes state | Ephemeral file store, non-HA store | Move to DB/Raft HA storage, test backup/restore |
| Redis TC store drops state on restart | Weak persistence/replication config | Check Redis durability and recovery runbook |
| RDS failover causes rollback retries | RM datasource slow to reconnect | Restore connections, monitor TC status and `undo_log` |
| Global TX COMMITTED yet duplicate orders appear | Caller retried creating new XID without idempotency | Enforce stable business key + RDS uniqueness |
| Duplicate MQ events delivered | Publish timeout/ACK loss, producer retry | Use transactional outbox + consumer dedupe |
| Payment charged yet AT rolled back order | External API excluded from DB transaction | Reconcile ledger, refund/void per provider policy |
| Seata used where service needs no global TX | Tool misused to mask broken ownership | Consolidate local TX or switch to Saga/outbox |
| Logs say success yet business state is wrong | Checked TC status only, ignored invariants | Query order/seat/wallet/payment ledger by business IDs |
| P95 spikes after enabling Seata | Undo images, DB locks, TC RPCs, excessive branches | Run load tests, trace slow spans, check RDS locks/hotspots |
| RDS/CloudMonitor bill jumps | Large `undo_log`, TC DB load, high-cardinality logs | Set retention, budgets, and sampling |

### 15.2. Failed Rollback Investigation Runbook

1. Confirm **Region, Seata/SCA versions, TC node, transaction group, and RDS instance IDs**.
2. Extract **XID, branchIds, and traceId** for the operation (excluding PII).
3. Inspect XID status: `Begin, Committing, CommitRetrying, Rollbacking, RollbackRetrying, TimeoutRollbacking`, or version-specific states.
4. List **registered branches**; if one is missing, inspect XID propagation and auto-proxy wiring.
5. Check `undo_log` inside each RM business DB (not TC DB), global locks, and current row contents.
6. Review **request/response timeouts** and any swallowed exceptions at TM.
7. Verify RDS connectivity, row locks/deadlocks, TC state store, and registry health.
8. On dirty-write errors, identify **unproxied writers** and batch/admin jobs.
9. Never **force delete XIDs/locks** or edit `undo_log.rollback_info` manually; preserve evidence for DBA/SRE.
10. Restore failing dependencies and watch automatic TC retries; if needed, execute **approved** Console retries per Seata guides.
11. Reconcile **business invariants** (remaining seats, order status, wallet ledger, payment provider captures).
12. If compensation cannot complete, file an incident/corrective task rather than returning 200.
13. Post-recovery, document impacted transactions, RPO/RTO, and test/config gaps.
14. Add a regression test covering the exact failure window; never treat "TC green" as complete proof.

### 15.3. Read-Only Diagnostic SQL in the Lab Database

~~~sql
-- LAB read-only checks; do not modify or delete undo_log.
SELECT COUNT(*) AS orders_count FROM seata_order_lab.orders;

SELECT course_id, available, confirmed
FROM seata_inventory_lab.seats
WHERE course_id='course-java-lab';

-- If undo cleanup stalls, inspect metadata only; avoid reading raw rollback_info
-- as it may contain sensitive before/after images.
SELECT xid, branch_id, log_status, log_created
FROM seata_order_lab.undo_log
ORDER BY log_created DESC
LIMIT 20;

SELECT xid, branch_id, log_status, log_created
FROM seata_inventory_lab.undo_log
ORDER BY log_created DESC
LIMIT 20;
~~~

These queries match **only the demo schema** built in Section 11. TC store tables and permissions differ by version; never query production `global_table` without proper authorization.

## 16. Case Studies: Distributed Architecture on Alibaba Cloud

### 16.1. Scenario A — Two RDS Databases Plus External Payment

A learning platform operates:

- `order-service` on ACK using **RDS MySQL A**.
- `seat-service` on ACK using **RDS MySQL B**.
- `payment-service` calling a **third-party PSP** with `authorize/capture/refund` (idempotency contract to verify).
- `notification-service` dispatching emails via an external provider.
- OpenFeign for RPCs, Nacos/MSE for discovery.
- Goals: zero overselling, zero double-charging, healthy API p95 < 400 ms, and tolerance for `PENDING` enrollment states up to 30 seconds.
- Peak load 800 enrollments/min with hot courses; rollback MTTR < 15 min, though refunds may settle slowly.

**Tasks:**

1. Classify consistency requirements for `orders`, `seats`, `payments`, and `notifications`.
2. Identify which steps fit inside **local ACID** and which cannot roll back via Seata AT.
3. Sketch a **Seata AT design covering Order+Seat only**, then evaluate TX duration and hot rows.
4. Sketch a **seat reservation owner + outbox/Saga** design and pick the option better matching RPO/business SLOs.
5. If choosing **TCC**, specify exact Try/Confirm/Cancel actions for seats and PSP.
6. Sequence a failure where PSP charges successfully but HTTP times out, leaving outcome unknown.
7. Specify stable `payment_attempt_id` and unique constraints preventing double charges.
8. Analyze what happens if TM rolls back after PSP captures—which compensations are valid and who approves them?
9. Design **business states**: PENDING, SEAT_RESERVED, PAYMENT_AUTHORIZED, COMPLETED, COMPENSATION_PENDING, FAILED.
10. Specify **XID propagation**, internal auth, and rejecting client-supplied XIDs.
11. Propose metrics: TC retries, lock waits, oldest outbox age, payment reconciliation lag, and oversell count.
12. Plan DR if RDS fails over between phase 1 and phase 2.
13. Size backpressure/concurrency when 10,000 learners rush one course simultaneously.
14. Compare costs: adding TC HA/store/`undo_log` vs. Saga/outbox/queues.
15. Document your choice and define **rejection criteria** if load tests breach latency or lock-conflict SLOs.

**Typical sound direction:** place capacity ownership in `seat-service` using **atomic conditional reservations** directly in its RDS, and pair **idempotency + outbox/Saga** for slower payments and external side effects. Seata AT can still work for a **brief RDS-only segment** where scope is bounded and hot rows aren't bottlenecks. Neither choice is universally mandated; justify with **business rules and load tests**.

### 16.2. Scenario B — TC Crash Mid-Transaction

Suppose `order-service` locally commits its business row + undo while `inventory-service` awaits a global lock, and the primary TC Pod restarts with delayed Nacos updates. Learners should:

- Contrast TC **file store** vs. **DB/Raft HA** and trace consequences if local files disappear.
- Identify global/branch statuses and undo logs requiring durability.
- Explain whether client retries mint a new XID and how business idempotency prevents duplicate orders.
- Explain why **force deleting a global lock** risks dirty writes.
- Design a **staging** recovery drill proving failover does not diverge state.
- Check **global timeout** alongside local HTTP timeouts.
- State RTO/RPO targets for coordinator state and business transactions.
- List post-recovery verification evidence: order/seat invariants, failed branches, user impact.

### 16.3. Assignment / Lab Grading Rubric

| Criterion | Evidence of mastery |
| --- | --- |
| Transaction concepts | Clear distinction between local `@Transactional` and Seata global XID |
| TC/TM/RM | Accurate roles, branch registration, global decision |
| AT mechanics | Phase-1 local commit/undo/global lock and phase-2 cleanup/rollback |
| Isolation | Separates global dirty reads/writes from DB row locks |
| TCC | Try/Confirm/Cancel + fence, idempotency, empty rollback, hanging |
| Saga | Forward/compensations, lack of isolation, manual recovery |
| XA | Prepare/lock duration and in-doubt recovery |
| Versioning | Spring Boot/Cloud/SCA/Seata aligned to BOM/upgrade guides |
| Cloud deployment | ACK/ECS, Nacos, business/TC RDS stores, HA and security |
| Integration | Seata proxy, XID via Feign, exception propagation |
| Data correctness | Working commit/rollback lab, business invariants, idempotency |
| Recovery | Avoids force-deleting state; provides DB/TC/Seata evidence |
| Alternatives | Uses outbox/reconciliation appropriately without forcing Seata |
| Observability | Tracks XID/branch, undo, lock retries, RDS p95, MQ lag |
| Safety/cost | Isolated lab, protected secrets, cleanup, budget awareness |

## 17. Self-Check Questions

1. Why doesn't `@Transactional` roll back an HTTP call to another service?
2. How do TC, TM, RM, and XID differ?
3. If an API coordinator acts as RM for its own DB, can it simultaneously act as TM?
4. How does Seata TC differ in responsibility from Nacos/MSE registry?
5. During AT phase 1, has the local RDS transaction already committed?
6. Which databases store `undo_log`—only the TC store?
7. How do before and after images enable AT rollback?
8. How does a global lock differ from an InnoDB row lock?
9. Are all `SELECT` statements in AT globally isolated at `READ COMMITTED` by default?
10. Why can a writer bypassing Seata proxy trigger an AT rollback conflict?
11. Can AT rollback undo a sent email or a PSP card charge?
12. Why must `undo_log` be written in the **same local transaction** as business data?
13. Does Seata AT require SQL and primary key support?
14. What happens if a `DataSource` is double-proxied?
15. Does `@GlobalTransactional` automatically carry XID across a custom queue consumer 10 minutes later?
16. Why can catching and returning after an exception trigger a global commit?
17. What reservation actions correspond to TCC Try, Confirm, and Cancel?
18. What is a TCC empty rollback?
19. If Cancel arrives before Try, what prevents a delayed Try from running?
20. Which failure modes does `tcc_fence_log` help address?
21. When a Saga compensation issues a refund, is that an atomic rollback of the original DB write?
22. Does Saga provide automatic isolation across locally committed steps?
23. Why should Sagas use versioned states or semantic locks?
24. At which stage does XA hold locks, and why can throughput drop?
25. When is local `@Transactional` better than every Seata mode?
26. When order + outbox live in the same RDS, is Seata required just to publish messages?
27. Can an outbox publisher emit duplicates if a broker ACK is lost?
28. Why must consumers implement durable event ID / inbox deduplication?
29. Can XID act as the idempotency key for a new user POST retry?
30. Which Spring Boot and Seata versions pair with Spring Cloud Alibaba `2025.0.0.0` in the release matrix?
31. How do Seata v2.6 Console and NamingServer differ from v1.5 guides?
32. Why shouldn't you add `seata-spring-boot-starter` v2.6 directly alongside SCA's BOM-managed v2.5 starter?
33. Is Seata TC file storage suitable for production HA on ACK with ephemeral disks?
34. Which tables belong in the TC DB store, and how do they differ from `undo_log`?
35. If the coordinator has an XID yet a branch service sees null, what should you inspect?
36. What state can result from an RDS failover mid-rollback?
37. Can you delete a global lock in the Console to clear alerts and call recovery complete?
38. Which metrics reveal stalled global transactions or lagging undo cleanup?
39. An external payment succeeded yet HTTP 504 returned: what is the safe next step?
40. If a 30-second `PENDING` enrollment state is acceptable, which architecture fits async workflows best?
41. If an inventory hot row causes global lock contention, does scaling Pods help?
42. Why doesn't Seata replace tenant authorization on RDS?
43. When phase-2 AT rollback hits a dirty-data conflict, should you disable data validation to force rollback?
44. Why is "global transaction committed" insufficient proof that a learner received course access?
45. Which lab distinguishes an RM missing its XID from a branch failing while holding an XID?

**Answer hints:** (1) local resource only; (2) coordinator/originator/participant/transaction ID; (3) yes; (4) discovery/config vs. TX coordination; (5) yes, committed locally; (6) each AT business DB; (7) snapshot to compute undo; (8) TC lock vs. DB row lock; (9) no; (10) bypassed global lock/mutated row image; (11) no; (12) atomic undo capture; (13) yes; (14) broken interceptor/undo behavior; (15) no; (16) interceptor sees normal return; (17) reserve/confirm/release; (18) Cancel arriving before Try persisted; (19) fence/tombstone; (20) idempotency, hanging, empty rollback; (21) no, compensating action; (22) no; (23) intermediate states are visible; (24) after XA prepare; (25) all mutations live in one DB; (26) no, outbox suffices; (27) yes; (28) prevent duplicate business effects; (29) no, every new global request gets a fresh XID; (30) Boot 3.5.0 / Seata 2.5.0; (31) separated Console/NamingServer 8081 since 2.4; (32) version conflict / duplicate starters; (33) no; (34) global/branch/lock/distributed_lock/vgroup vs. business `undo_log`; (35) Feign/interceptor/config; (36) rollback retry states; (37) no, risks dirty writes; (38) XID/branch retries and `undo_log` count/age; (39) query authoritative payment status and dedupe; (40) Saga/outbox; (41) no, often worsens; (42) Seata only coordinates TX; (43) no, investigate; (44) verify business ledger/consumer state; (45) XID assertion test vs. post-branch rollback integration test.

## 18. Summary and Official References

### 18.1. Key Takeaways

**Seata is valuable when a problem genuinely demands multi-branch coordination, yet it never replaces data ownership design, idempotency, or recovery planning.**

- `@Transactional` governs one typical local transaction scope; `@GlobalTransactional` invokes Seata TM/TC/RM to coordinate supported branches.
- **AT** performs **phase-1 local commit + `undo_log` + global lock** and phase-2 commit cleanup or before-image rollback. **AT does not promise strict global read isolation by default.**
- **TCC** uses application-defined Try/Confirm/Cancel methods; implement idempotent retries, empty rollbacks, hanging fences, and reservation ledgers.
- **Saga** chains local commits with business compensations; well-suited to long flows and external APIs, though **lacking automatic isolation**.
- **XA** relies on XA prepare, holding locks/resources until global resolution; suited to brief flows on XA-capable DBs with in-doubt recovery plans.
- On Alibaba Cloud, run Seata TC on ACK/ECS; pair Nacos/MSE for registry/config, RDS for business data/`undo_log`, and a dedicated HA TC store; apply RAM, Secrets, VPC, SLS, and CloudMonitor for safe operations.
- **Align Spring Cloud Alibaba and Seata strictly to the BOM/SDK matrix**; server, console, and DDL scripts change across releases. Never mix snippets casually between Seata 1.x and 2.x.
- For payments, email, MQ, and long tasks, favor **outbox + idempotent consumers + Saga/reconciliation** instead of dragging XIDs across async workflows.
- XID or transaction commit statuses **never replace business invariants**; reconcile orders, seats, wallets, and PSP ledgers after incidents.
- Evaluate latency, RDS lock contention, global timeouts, TC recovery, HA/DR, and total cost ahead of production rollout.

### 18.2. Official Spring Cloud Alibaba References

- [Spring Cloud Alibaba 2025.x — Release Notes and Spring Boot/Cloud/Seata compatibility matrix](https://sca.aliyun.com/en/docs/2025.x/overview/version-explain/)
- [Spring Cloud Alibaba 2025.x — Seata Quick Start, starter, Nacos, Feign/XID propagation](https://sca.aliyun.com/en/docs/2025.x/user-guide/seata/quick-start/)
- [Spring Cloud Alibaba — Seata Advanced Guide](https://sca.aliyun.com/en/docs/2025.x/user-guide/seata/advanced-guide/)
- [Spring Cloud Alibaba GitHub — releases and examples](https://github.com/alibaba/spring-cloud-alibaba/releases)

### 18.3. Apache Seata: Mechanics and Deployment

- [Apache Seata — What Is Seata? AT, TCC, Saga, XA](https://seata.apache.org/docs/overview/what-is-seata/)
- [Apache Seata — AT Mode, before/after images, write isolation](https://seata.apache.org/docs/dev/mode/at-mode/)
- [Apache Seata — Transaction Isolation in AT](https://seata.apache.org/docs/user/appendix/isolation/)
- [Apache Seata — TCC Mode and Try/Confirm/Cancel](https://seata.apache.org/docs/user/mode/tcc/)
- [Apache Seata — TCC Fence, idempotence/empty rollback/hanging](https://seata.apache.org/blog/seata-tcc-fence/)
- [Apache Seata — Saga Mode and compensation](https://seata.apache.org/docs/user/mode/saga/)
- [Apache Seata — XA Mode and database locking trade-off](https://seata.apache.org/docs/v2.0/user/mode/xa/)
- [Apache Seata v2.6 — Beginner Deployment Guide, TC storage, datasource auto-proxy](https://seata.apache.org/docs/ops/deploy-guide-beginner/)
- [Apache Seata — High Availability deployment](https://seata.apache.org/docs/ops/deploy-ha/)
- [Apache Seata — Nacos configuration center](https://seata.apache.org/docs/user/configuration/nacos/)
- [Apache Seata — Parameter Configuration: timeout/undo/proxy/locks](https://seata.apache.org/docs/user/configurations/)
- [Apache Seata — Transaction Control and Global Lock Console (dangerous operations)](https://seata.apache.org/docs/user/console/transaction-control/)
- [Apache Seata — FAQ on datasource proxy and XID propagation](https://seata.apache.org/docs/overview/faq/)

### 18.4. Alibaba Cloud Reference Infrastructure

- [Container Service for Kubernetes (ACK) documentation](https://www.alibabacloud.com/help/en/ack/)
- [ApsaraDB RDS for MySQL documentation](https://www.alibabacloud.com/help/en/rds/)
- [Microservices Engine (MSE) documentation](https://www.alibabacloud.com/help/en/mse/)
- [Simple Log Service (SLS) documentation](https://www.alibabacloud.com/help/en/sls/)
- [CloudMonitor documentation](https://www.alibabacloud.com/help/en/cloudmonitor/)
- [Resource Access Management (RAM) documentation](https://www.alibabacloud.com/help/en/ram/)
- [ApsaraMQ for RocketMQ documentation](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/)

**For real deployments**, validate the **Seata release + SCA BOM, datasource/driver, TC store HA, private networking, RDS engine support matrix, SQL DDL scripts, SDK/XID propagation, load-test results, and Regional pricing**. This lesson describes architecture and operations **for authorized labs**; never execute experimental DDL, fault injection, force deletes of global transactions, or rollback drills in production.
