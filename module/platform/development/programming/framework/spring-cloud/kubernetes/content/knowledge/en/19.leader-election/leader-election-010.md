# Why leader election does not guarantee exactly-once execution

## Lesson objectives

In the **Leader Election** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson explains the limits of electing one Pod to coordinate work. After this lesson, you can:

- Distinguish an active recorded leader from a business side effect committed exactly once.
- Analyze failures when Pods die, lose connectivity, pause for long durations, or miss responses.
- Combine leader election with business keys, transactions, idempotency, outbox, and fencing.
- Choose verification checks based on final persisted data rather than counting leader election logs.

Prerequisites: a multi-replica Spring Boot application, leadership-change callbacks, database transactions, and background tasks.

## 1. Two questions belonging to two different scopes

Leader election answers the question: **which instance is currently permitted by the coordination mechanism to assume a role?**

Exactly-once execution must answer a different question: **for a specific business operation, which effect has been committed, and will any retry produce a new effect?**

Suppose three Pods serve a daily customer report generation service. Electing Pod A as leader prevents all three Pods from scanning the list of due reports simultaneously. However, that mechanism does not store the conclusion that customer X's report for date D was successfully created.

The following two statements are not equivalent:

```text
At time t, the coordinator records one leader for role R.

Across the entire lifetime of operation K,
the system commits only one valid effect for K.
```

Even assuming two leaders are never active at the same time, leader A can still create an effect, crash before recording completion, and then leader B retries the same operation. Sequential duplication alone is enough to refute the inference "one leader implies exactly once"; split brain is not even required.

### Guarantee levels to name accurately

| Concept | Guaranteed within defined scope | Still needs handling |
| --- | --- | --- |
| At-most-once | Does not exceed one attempt or one applied effect, depending on contract | May lose work |
| At-least-once | Work is retried until succeeding, if recovery conditions are met | May repeat calls and executions |
| Exactly-once effect | An operation has exactly one committed effect within a specific consistency boundary | Must prove both deduplication and completion capability |
| Idempotency | Repeating the same valid request produces no additional observable effect | Does not by itself ensure anyone will retry |
| Leader election | Coordinates authority to assume a role | Does not replace business logs, transactions, or stale-owner write rejection |

In this lesson, "exactly once" focuses on the **committed effect**, without requiring the JVM to enter a method strictly once. A method may be invoked multiple times while altering business data only once.

## 2. What part does Spring Cloud Kubernetes provide?

To avoid mixing APIs across release branches, callback examples in this lesson use the Fabric8/ConfigMap implementation described in the Spring Cloud Kubernetes 3.3.x documentation. The artifact is `spring-cloud-kubernetes-fabric8-leader`; the application receives `OnGrantedEvent` and `OnRevokedEvent`. The ConfigMap name is configured via `spring.cloud.kubernetes.leader.config-map-name`. [Leader Election 3.3 documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/leader-election.html).

This coordination record does not form a distributed transaction with the reports table, message broker, or external HTTP server. Changing the role holder and producing business outcomes are two independent state flows.

When reading other documentation or applications using Lease, verify the exact library, version, lock resource, and expiration model. Do not apply a Lease algorithm's timeouts to every ConfigMap implementation. The reasoning on commits, retries, and idempotency in this lesson still applies regardless of the coordination resource.

The official Kubernetes `client-go` documentation also notes the limitation that leader election does not guarantee only one client actually acts as leader—meaning it does not provide fencing on its own. This illustrates the coordination boundary, not a claim that Spring calls this Go library. [client-go leaderelection documentation](https://pkg.go.dev/k8s.io/client-go/tools/leaderelection).

## 3. Failure windows that leader election cannot close

### 3.1. Effect occurred, completion marker not yet saved

Suppose a task sends a notification to an external service:

1. A is leader and picks up operation `notify:X:D`.
2. A calls the service; the service records and sends the notification.
3. A crashes before updating the completion status in the application's database.
4. B becomes leader and sees the operation is still unfinished.
5. B sends the notification again.

```mermaid
sequenceDiagram
    participant A as Pod A
    participant S as Target service
    participant DB as Job log
    participant B as Pod B
    A->>S: Send operation K
    S->>S: Commit effect of K
    S-->>A: Success
    Note over A,DB: A crashes before marking complete
    B->>DB: Read incomplete jobs
    DB-->>B: K still needs processing
    B->>S: Retry K
    Note over S: Receiver-side idempotency needed to avoid duplicate effect
```

Reversing the order to "mark done first, call service later" creates the opposite window: A can crash after marking done but before sending. B skips the operation and work is lost.

**Marking first risks losing work; marking afterward risks duplicating work.** Closing this window requires a shared transaction or a recovery protocol supported by the receiver.

### 3.2. Timeout does not prove the operation failed

An HTTP timeout only indicates the caller did not receive a result within the deadline. There are at least two possibilities:

- The request was never processed by the receiver.
- The receiver committed, but the response was delayed or lost.

If you retry immediately with a new identifier, the second case can create the effect a second time. If you do not retry, the first case can be forgotten. The system must preserve the original operation identifier and have a way to query or reconcile ambiguous results.

This failure occurs within a single leader tenure and can also occur when coordination transfers from A to B.

### 3.3. The old leader still has work running

Consider an algorithm with timed leadership holds, or a situation where the controller reassigned leadership after determining A was no longer valid:

| Illustrative timestamp | Pod A | Pod B | Effect target |
| --- | --- | --- | --- |
| t0 | Holds coordination rights, starts work | Waiting | No effect yet |
| t1 | Long pause or loses connection to API server | Continues observing | May still be reachable from A |
| t2 | Has not yet observed leadership loss | Eligible to acquire leadership per algorithm | Receives requests from B |
| t3 | Continues executing old work | Processing new work | May receive requests from both A and B |

This table describes a risk window, not fixed handover timings across all implementations. Losing connectivity to the Kubernetes API server does not mean losing connectivity to PostgreSQL, a broker, or an HTTP service.

A leadership-revocation callback cannot be processed inside a stalled JVM. By the time the callback runs, a prior HTTP request may already have left the process. Cancelling a `Future` or interrupting a thread cannot roll back an effect already committed in another system.

### 3.4. Check-then-write still leaves a gap

The following example is not enough to protect outcomes:

```java
if (leadershipGate.mayStartWork()) {
    // Leadership can be lost or process paused right here.
    remoteClient.apply(operation);
}
```

This is the time-of-check to time-of-use gap. A second check only creates a new, smaller gap that still exists. To reject an old owner at write time, the write receiver must participate in checking appropriate authority or tokens.

### 3.5. Even one leader can miss scheduled runs

If each Pod only runs "today's work" when cron fires, a leaderless interval can cause a day to go unprocessed. Electing a new leader does not replay missed cron ticks automatically.

Therefore, deduplication is only half the requirement. The other half is persisting the list of required jobs, detecting missing ones, and retrying once the system recovers.

## 4. Leadership callbacks should manage lifecycle

The application should use callbacks to enable or disable **accepting new work**. Do not run a long batch directly inside the listener. With multiple roles, filter for the right role; the event API provides `getRole()` and `getContext()`. [AbstractLeaderEvent API](https://docs.spring.io/spring-integration/api/org/springframework/integration/leader/event/AbstractLeaderEvent.html).

Example local gate for the exact `daily-report` role:

```java
import java.util.concurrent.atomic.AtomicBoolean;

import org.springframework.context.event.EventListener;
import org.springframework.integration.leader.event.OnGrantedEvent;
import org.springframework.integration.leader.event.OnRevokedEvent;
import org.springframework.stereotype.Component;

@Component
public class LeadershipGate {

    private static final String ROLE = "daily-report";
    private final AtomicBoolean accepting = new AtomicBoolean(false);

    @EventListener
    public void onGranted(OnGrantedEvent event) {
        if (ROLE.equals(event.getRole())) {
            accepting.set(true);
        }
    }

    @EventListener
    public void onRevoked(OnRevokedEvent event) {
        if (ROLE.equals(event.getRole())) {
            accepting.set(false);
        }
    }

    public boolean mayStartWork() {
        return accepting.get();
    }
}
```

This gate only reflects state observed by the process. The scheduler or worker uses it to decide whether to accept more work; business outcomes must still be protected downstream. The example also assumes listeners execute in normal delivery order without arbitrarily dispatching events to an executor that could reorder them.

When granted leadership, the worker starts or wakes the scan loop for missing work. When losing leadership or shutting down, the worker closes the gate, requests stoppage at safe boundaries, and waits with a bound for running work. Work with unclear outcomes must leave traces for recovery.

If A loses leadership and later regains it, distinguish the two execution generations inside the application. A boolean flipping back to `true` does not prove a task from the old generation is allowed to resume. You can use a local generation number or per-run cancellation token, though they are still not fencing at the database or remote service.

## 5. Operation identity must survive across all tenures

Each operation needs a **stable operation key**, derived from business data or assigned once and persisted durably. For daily reports:

```text
daily-report:<tenant-id>:<business-date>
```

Example:

```text
daily-report:9eedc6c7-f8a9-4a9c-95cd-7d9ca128e038:2026-11-23
```

Pod A, Pod B, and every retry must use the same key for the same report. Do not use Pod name, retry timestamp, or a fresh UUID per invocation as the deduplication key. Those values only identify an attempt.

You must also specify:

- Which time zone the business date belongs to; compute once and store with the job.
- When input data was snapshotted; retries must reference the same snapshot.
- Same key with different input data is a contract error, not a valid new request.
- How long keys and results are retained to cover automatic retries, manual replays, and recovery windows.
- Report correction operations have their own business identifiers and clear versioning rules.

Do not append a new configuration version to the key merely because a ConfigMap changed. A configuration change does not automatically authorize re-applying old effects. If issuing an amendment is permitted, model it as a new operation linked to the prior one.

An in-RAM `Set<String>` does not satisfy this requirement: it disappears on restart and is not shared across Pods. The log must live in durable storage accessed by all parties under consistent rules.

## 6. Example: single effect inside one PostgreSQL transaction

The following example creates a report, records the processed key, and creates an event-emission intent in **the same database**. This is an illustrative design proposed by the lesson; the leader only reduces worker contention.

### 6.1. Preconditions

- The application has Spring JDBC, the PostgreSQL driver, and a transaction manager managing the same `DataSource`.
- Each customer/date pair has a finalized `itemCount` snapshot persisted before calling the service.
- All report-creation paths go through the same data constraints.
- The example uses `READ COMMITTED` isolation; connection or transaction errors are retried externally with the same operation key.
- No direct HTTP call or broker publish happens inside this transaction.

Schema:

```sql
CREATE TABLE processed_operation (
    operation_key text PRIMARY KEY,
    completed_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE daily_report (
    operation_key text PRIMARY KEY
        REFERENCES processed_operation(operation_key),
    tenant_id uuid NOT NULL,
    report_date date NOT NULL,
    item_count bigint NOT NULL CHECK (item_count >= 0),
    UNIQUE (tenant_id, report_date)
);

CREATE TABLE outbox_event (
    event_key text PRIMARY KEY,
    operation_key text NOT NULL
        REFERENCES processed_operation(operation_key),
    payload jsonb NOT NULL,
    published_at timestamptz
);
```

`processed_operation` is the completion marker for the unit of work. Although the row is inserted first in the method, it becomes a durable completion marker only when **the entire transaction commits**. Do not commit this row separately before creating the report.

PostgreSQL handles unique-key conflicts via `INSERT ... ON CONFLICT ... DO NOTHING`. The example uses this instead of "SELECT to check if missing, then INSERT," which two Pods can both pass concurrently. [PostgreSQL INSERT](https://www.postgresql.org/docs/current/sql-insert.html).

### 6.2. Business service

```java
import java.sql.Date;
import java.time.LocalDate;
import java.util.Objects;
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;

@Service
public class DailyReportService {

    private final JdbcTemplate jdbc;

    public DailyReportService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional(isolation = Isolation.READ_COMMITTED)
    public boolean createReport(
            UUID tenantId, LocalDate businessDate, long itemCount) {

        Objects.requireNonNull(tenantId, "tenantId");
        Objects.requireNonNull(businessDate, "businessDate");
        if (itemCount < 0) {
            throw new IllegalArgumentException("itemCount must be non-negative");
        }

        String key = "daily-report:" + tenantId + ":" + businessDate;

        int inserted = jdbc.update("""
            INSERT INTO processed_operation(operation_key)
            VALUES (?)
            ON CONFLICT (operation_key) DO NOTHING
            """, key);

        if (inserted == 0) {
            Long existing = jdbc.queryForObject("""
                SELECT item_count
                FROM daily_report
                WHERE operation_key = ?
                """, Long.class, key);

            if (existing == null || existing.longValue() != itemCount) {
                throw new IllegalStateException(
                    "Operation key was reused with different input");
            }
            return false;
        }

        jdbc.update("""
            INSERT INTO daily_report(
                operation_key, tenant_id, report_date, item_count)
            VALUES (?, ?, ?, ?)
            """, key, tenantId, Date.valueOf(businessDate), itemCount);

        jdbc.update("""
            INSERT INTO outbox_event(event_key, operation_key, payload)
            VALUES (
                ?, ?,
                jsonb_build_object('operationKey', CAST(? AS text))
            )
            """, key + ":created", key, key);

        return true;
    }
}
```

A return value of `true` means this call created the report; `false` means the corresponding report already existed with the same input. If the completion table has a row without a matching report row, the query must fail to surface the invariant violation rather than silently treating it as success.

The scheduler invokes `DailyReportService` via the injected bean. In Spring's standard proxy mode, calling a `@Transactional` method on oneself via `this.createReport(...)` does not trigger transaction advice like a call through the proxy. [Spring Framework: Using @Transactional](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html).

If A and B insert the same key simultaneously, the unique constraint arbitrates at the database. B may wait on A's transaction. If A rolls back, B can insert and proceed; if A commits, B takes the already-exists branch. Two Pods do not need to synchronize a flag in RAM.

### 6.3. Failure points and expected outcomes

| Failure point | Durable state | How subsequent retry handles it |
| --- | --- | --- |
| Before opening transaction | Nothing yet | Creates normally |
| After inserting marker but before inserting report | Transaction uncommitted; changes roll back when transaction fails | Re-inserts same key |
| After inserting report but before commit | No committed outcome yet | Retries whole transaction |
| Commit succeeds but response to worker is lost | Marker, report, and outbox already exist | Sees existing key, validates input, and skips |
| After commit but before publishing event | Report and outbox already exist | Relay continues reading outbox |

Unique keys and transactions prove **no two effects commit for the same key in this design**. To claim "exactly once," you also need a durable work source, retries, and recovery conditions so incomplete work eventually runs.

Do not purge deduplication markers while still allowing replays of old operations. If archiving or pruning data is needed, the retention policy must preserve recognition of existing outcomes.


## 7. When effects lie outside the database

### 7.1. Outbox records intent, not automatic once-only delivery

In the example above, the report and outbox row commit together. An independent relay reads unpublished events, publishes to the broker, and marks `published_at`.

The relay still has a failure window:

1. Broker receives the event.
2. Relay crashes before marking it published.
3. Another relay reads the row again and publishes the same event again.

Therefore, the relay must preserve `event_key` across all deliveries. The consumer uses that key in an inbox or processed-events table. Recording the inbox entry and applying the consumer's business update must also sit in the same transaction if using the same database.

```text
Producer DB:
  report + outbox                      -- one transaction

Relay:
  publishes event_key, may redeliver   -- do not assume single send

Consumer DB:
  inbox(event_key UNIQUE) + effect     -- another transaction
```

If the consumer goes on to call HTTP or send an email, its inbox transaction does not cover that external effect. You must inspect the contract of the step outside the database; do not label the system "end-to-end exactly-once" merely because a producer outbox was added.

### 7.2. Idempotency keys must be enforced by the receiver

For HTTP, the application can send a stable identifier if the target service supports it:

```http
POST /notifications
Idempotency-Key: notify:9eedc6c7-f8a9-4a9c-95cd-7d9ca128e038:2026-11-23
Content-Type: application/json

{"tenantId":"9eedc6c7-f8a9-4a9c-95cd-7d9ca128e038","businessDate":"2026-11-23"}
```

This is an example contract of a hypothetical API, not a header that automatically works with every server. The receiver must ensure concurrent requests with the same key do not both apply effects, persist a stable result, and detect same-key-different-payload mismatches.

Before relying on this mechanism, understand key scope, key retention duration, behavior while a request is in progress, and result lookup capability. The caller's maximum retry window must fit within how long the receiver remembers keys.

If the receiver does not support idempotency or reliable lookups, the application cannot use leader election to eliminate ambiguity after a timeout. Persist an "indeterminate" state, reconcile via business transaction IDs, and provide an exception-handling procedure. Do not immediately flip it to "failed" and create a brand-new operation.

## 8. Fencing rejects requests from an old owner

Idempotency and fencing solve two different problems:

- **Idempotency** recognizes the same operation so it does not produce effects again.
- **Fencing** blocks an owner from an old tenure from continuing to write after a new owner has been recognized at the target resource.

A fencing design typically issues a monotonically increasing token per valid tenure, such as A having token 41 and B having token 42. These numbers are only examples of a protocol to build, not default tokens emitted by Spring Cloud Kubernetes.

The receiver stores the accepted token watermark and applies the rule:

```text
Inside the target resource's locking/transaction mechanism:

if token < recorded watermark:
    reject request from old owner
else:
    update watermark if needed
    check operation key
    apply effect if operation not yet completed
```

Once B registers token 42 at the receiver before performing the new tenure's work, a late request carrying token 41 is rejected. Duplicate requests carrying token 42 still need an operation key; fencing does not deduplicate within the same tenure and does not automatically order requests within that tenure.

This design is meaningful only if all of the following hold:

1. Token issuance is bound to valid leadership acquisition; an old owner cannot ask for a higher token and impersonate a new owner.
2. The receiver validates the token atomically with the write, not "read token then write later" as two separate operations.
3. Every critical write path goes through the check; no side API bypasses fencing.
4. There is a clear activation boundary: the receiver must record the new tenure before blocking the old owner takes effect there.

Before that boundary, an old request can still be accepted by the receiver. If there are multiple independent receivers, activation at one does not mean activation at all of them. This must be proven in the design, not inferred from a log line saying "B became leader."

Pod names, UUIDs, local-clock timestamps, or a per-JVM `AtomicLong` do not create a valid global epoch. Also do not treat `resourceVersion` as automatic application fencing: resource version ordering, relationship to tenures, and atomic validation at write time are separate contracts. See metadata semantics in [Kubernetes API Concepts: Resource versions](https://kubernetes.io/docs/reference/using-api/api-concepts/#resource-versions).

For an independent report that only needs to insert one row per key, a unique constraint and transaction may already suffice to protect the effect. Fencing is more useful when a leader must repeatedly mutate the same shared resource and stale writes can corrupt newer state.

## 9. Recoverability and operations on Kubernetes

### 9.1. Store work that needs doing, not just completed work

A deduplication log only answers which work has completed. The system also needs to know which work ought to exist.

A recovery flow suitable for the reporting example:

1. Persist due report periods along with customer, business date, and input snapshot.
2. The leader scans both the current period and missing periods within the supported recovery window.
3. Workers invoke the service with the stable key.
4. If crashing after commit but before updating job status, the next attempt sees the existing outcome and completes the bookkeeping.
5. Track age of incomplete jobs; retry with backoff and have a path when retry budget is exhausted.

If using a `RUNNING` status or job claiming mechanism, define how to reclaim claims from dead workers. Do not let a permanent `RUNNING` flag block all future attempts.

**Safety** means not committing duplicate effects or letting stale writes corrupt state. **Liveness** means valid work eventually makes progress to completion when dependencies recover. Satisfying one side does not prove the other.

### 9.2. Coordination deadlines are not transaction timeouts

Shortening leader handover time can improve recovery speed, yet also makes the system more sensitive to API server latency or pauses. Extending hold duration can reduce flapping, yet delays when a new owner receives authority.

Choose parameters matching the active algorithm and version. No TTL number by itself proves exactly-once execution. Transaction timeouts, HTTP timeouts, task deadlines, and shutdown durations are distinct bounds.

When receiving a leadership-loss signal, stop accepting new work, check cancellation at unit-of-work boundaries, and keep a recovery path for indeterminate results. A controlled shutdown narrows failure windows, yet does not replace deduplication when a process stops abruptly.

### 9.3. RBAC and lock scope must match across replicas

Candidates must use the same namespace, resource name, and coordination role for the same job. Two groups using different locks can both have valid leaders while writing to the same dataset.

Use a dedicated ServiceAccount and namespace-scoped Role granting the exact resources and verbs the implementation needs. Permission to update a ConfigMap/Lease does not mean permission to write business data. If restricting `get/update` with `resourceNames`, note top-level `create` cannot be restricted by name the same way; you can pre-create the lock resource during deployment if the implementation supports it. [Kubernetes RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

Example observation commands for a ConfigMap deployment, with illustrative names replaced by actual environment names:

```bash
kubectl -n reports get configmap daily-report-leader -o yaml

kubectl auth can-i update configmaps/daily-report-leader --as=system:serviceaccount:reports:report-worker -n reports
```

The `--as` flag requires impersonation permission for the inspector. Checking a single verb does not prove the entire permission set required by the client is sufficient. For implementations using Lease, check the exact resource in the `coordination.k8s.io` API group.

### 9.4. Pod health and observing effects

A Pod being healthy and ready to receive HTTP does not mean it is authorized to run leader tasks. Conversely, followers can still serve reads or regular APIs. Readiness also does not automatically stop schedulers and cannot retract an in-flight request.

Logs should distinguish:

- `operation_key`: one business operation across all attempts.
- `attempt_id`: each individual attempt, which can change.
- `pod_uid`, role, and execution generation: execution origin.
- Outcome: created, already existed, rolled back, indeterminate, or rejected by fencing.

Monitor leader switches, lock renewal/read failures, pending job age, deduplication hits, rejected requests, and outbox backlog. Do not put operation keys as metric labels with unbounded cardinality; place them in logs or traces.

Five "started processing" log lines can correspond to just one committed effect. A "succeeded" log can also mask a duplicated external effect. Evidence must come from business tables and target-system state.

## 10. Hands-on verification with fault injection points

Prepare a test environment with three replicas, shared PostgreSQL, a durable job source, and a mock receiving service with an effect log. The faults below are scenarios to actively inject in the test environment, not pre-run output.

| Experiment | How to create the scenario | What to observe |
| --- | --- | --- |
| Retry same key | Call service multiple times with same snapshot | One report, one completion marker, one outbox row |
| Cross-Pod contention | Send concurrent calls through the service bean with same key | Only one call returns created; others see already exists |
| Crash mid-transaction | Stop process after inserting marker, before commit | No orphaned completion marker committed; retry creates report |
| Lost commit response | Prevent worker from receiving response after DB commits | Retry sees existing data, creates no extra report |
| Failure after publish | Stop relay after broker ack, before marking outbox | Multiple deliveries may occur yet consumer commits one effect |
| Ambiguous HTTP outcome | Mock server commits then drops response | Retry preserves idempotency key; server records one effect |
| Old leader returns | In an expiry-based handover model, stall A so B wins leadership, then resume A | Duplicate effect blocked; with fencing, stale request rejected past activation boundary |
| No leader across a period | Stop candidates across due timestamp then restore | Scan loop finds missed period and completes it |
| Same key, different input | Resubmit old date/customer with different `itemCount` | Raises contract error, does not overwrite old outcome |

Timeout experiments should explicitly isolate the two branches: "not committed" and "committed but response lost." Simply adding random latency makes it easy to lose track of which branch was just tested.

With a test dataset of a single operation, you can verify:

```sql
SELECT operation_key, item_count
FROM daily_report;

SELECT count(*) AS completed_operations
FROM processed_operation;

SELECT event_key, published_at
FROM outbox_event;
```

With multiple operations, filter by target keys and also check for expected keys that are missing. Unique constraints prevent duplicate rows, yet do not reveal an entirely missed job.

Acceptance criteria must state the scope explicitly: one committed report for key K; one consumer effect for event K; or one notification recorded by the mock service for idempotency key K. Do not collapse these scopes into a single general claim when only one table was checked.

## 11. Choosing features needed for deployment

| Scenario | Appropriate platform mechanism | Role of leader election |
| --- | --- | --- |
| Only one instance needs to scan due list to reduce load | Durable job source and idempotent service | Pick the scanner, reduce contention |
| Multiple workers process independent items from a queue | Per-message/operation delivery, retry, and deduplication | A single global leader may be unnecessary |
| Effect lives solely inside PostgreSQL | Unique constraint and transaction | Assists coordination, not the final protection layer |
| Emit events after writing data | Transactional outbox and idempotent consumer | Can coordinate relay, still must tolerate redelivery |
| Call external service | Receiver-side idempotency, lookup, and reconciliation | Does not replace the target service's contract |
| Old owner might overwrite newer state | Receiver-enforced fencing combined with operation key | Provides coordination lifecycle to integrate the protocol |
| Periodic task fits the Job model | CronJob/Job and re-runnable business logic | Can drop in-app leader scheduler |

CronJob also does not prove exactly-once execution: Kubernetes documentation notes the possibility of two Jobs or zero Jobs at a given time and requires Jobs to be idempotent. A Job can also launch the same program twice even with parallelism and completions set to one. [CronJob limitations](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/#job-creation), [Jobs: Handling Pod and container failures](https://kubernetes.io/docs/concepts/workloads/controllers/job/#handling-pod-and-container-failures).

Within Spring's Kubernetes integration, `DiscoveryClient` and Spring Cloud LoadBalancer serve finding/selecting call targets; ConfigMap and Secret supply configuration data; Configuration Watcher helps react to config changes. Those features do not create business transactions or deduplication logs. Only add components that solve a concrete deployment need.

## 12. What must be proven before claiming exactly-once

A well-founded design must answer these questions:

1. What is the business unit being protected and which operation key represents it?
2. Which effects fall inside the same transaction; which lie outside?
3. When an effect commits but the response is lost, how does a retry retrieve the outcome?
4. Which constraint arbitrates two concurrent calls with the same key right at the write target?
5. When the old leader returns, where are its write rights bounded?
6. Who detects and retries interrupted or missed-schedule work?
7. When deduplication keys expire or data is pruned, how will old replays be handled?
8. Did testing verify data at the receiver, or only check leadership logs?

Leader election is valuable when one coordinator is needed. Guarantees on outcomes come from operation identities, durable state, commit boundaries, and the rules of the system actually applying the effect.
