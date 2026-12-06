# Work Queues and Background Consumer Groups

> **Chapter:** Integration Patterns  
> **Scope:** Designing a **work queue** (*task queue*) on Apache ActiveMQ Classic/Artemis so a producer delegates work asynchronously to a **competing consumers group**. This lesson focuses on work coordination, worker scaling, ACK/commit timing, retry/redelivery, DLQ, idempotency, observability, and ordering limits. The main Java code uses **ActiveMQ Classic 5.x + `javax.jms` (JMS 1.1)**; the Artemis sections use address/anycast configuration and explicitly point out provider differences.

## 1. Why do we need a work queue?

An application receives a request to generate a PDF report. If the HTTP handler directly aggregates the data and renders the PDF in 30 seconds, the connection may time out, each request ties up a web thread, and increased load bottlenecks the system.

Instead, the web/API service creates a **job** and puts it into the `background.jobs` queue. One or more background workers pick up the job, process it, update the status, and acknowledge the JMS message:

~~~mermaid
flowchart LR
    API["API / Producer"] -->|send jobId| Q["JMS Queue: background.jobs"]
    Q --> W1["Worker 1"]
    Q --> W2["Worker 2"]
    Q --> W3["Worker 3"]
    W1 --> DB[("Job status / business data")]
    W2 --> DB
    W3 --> DB
~~~

**Core property:** with **one queue and multiple consumers**, the workers are *competing consumers*. The broker distributes **each delivery** to one eligible consumer; it does not broadcast a copy to **every** worker as with multiple independent topic subscriptions.

From there, we must distinguish:

- **Asynchronous:** the API can return once the intent to create the job has been persisted/sent, without waiting for rendering to finish.
- **Load buffering:** the queue holds the backlog when there are more jobs than worker capacity at a given moment.
- **Scale-out:** more workers can be added **consuming from the same queue**.
- **Lifecycle decoupling:** the producer and workers do not need to run at the same time.
- **Redelivery on failure:** a job not yet acknowledged to the broker can be redelivered.

The phrase "each job goes to only one worker" must be understood as **each queue delivery typically goes to one consumer**, not **exactly-once business execution under every failure**. Redelivery and producer retries can still cause the same `jobId` to be seen more than once.

### 1.1. Learning objectives

After this lesson, you can:

1. Distinguish a work queue from topic fan-out and from consumer groups in other models.
2. Identify the message boundaries **pending → dispatched/in-flight → ACK/commit → completed**.
3. Write a Java producer that sends persistent jobs and multiple independent Java workers that process the same queue.
4. Choose prefetch, worker count, transaction, and redelivery/DLQ settings for background workloads.
5. Handle crashes after the side effect has committed but before the JMS ACK.
6. Measure queue lag, job age, throughput, retries, and verify that the system does not process business operations twice.

## 2. How do queues and competing consumers work?

A producer sends messages to **a queue destination**. The broker retains messages it is responsible for delivering and selects one of the eligible consumers.

~~~text
                         JMS Queue: background.jobs
                        +---------------------------+
Producer A ------------>| J1 | J2 | J3 | J4 | J5  |
Producer B ------------>|                         |
                        +------+-------+----------+
                               |       |
                       dispatch|       |dispatch
                               v       v
                            Worker A  Worker B
                          Session A   Session B
~~~

Suppose two workers are active simultaneously:

| Message | First dispatch | Example outcome |
|---|---|---|
| J1 | Worker A | A processes and commits |
| J2 | Worker B | B processes and commits |
| J3 | Worker A | A crashes before commit |
| J4 | Worker B | B processes and commits |
| J3 (redelivery) | Worker B or a new worker | May be processed again |

**Note:** the table is an illustrative scenario, not a fixed dispatch schedule or a round-robin guarantee from ActiveMQ.

A JMS queue can have one consumer or dozens of consumers; there is no need to use a "consumer group ID" in every worker like in a partitioned log model. With a JMS **Queue**, subscribing to the same `background.jobs` destination already makes the consumers compete for messages.

### 2.1. Work queue vs. topic fan-out

| Criterion | JMS Queue (competing consumers) | JMS Topic |
|---|---|---|
| Goal | Share one set of jobs across a worker pool | Broadcast events to multiple independent subscriptions |
| Same message | One consumer processes **each delivery** on the queue | Each matching subscription can receive its own copy |
| Scale by adding 3 workers | Increases consumers sharing the backlog | If each worker creates its own subscription, processing may be duplicated |
| Offline consumer | Persistent messages can keep waiting in the queue | Depends on durable/non-durable subscription |
| Example | Report rendering, queued email sending, image resizing | OrderCreated received by Billing, Analytics, and Fraud |

If **Billing** and **Analytics** must both receive every OrderCreated event, do not put both groups on **the same work queue** expecting each side to get all events. Use a topic/durable subscriptions, or an Artemis multicast address routing to **two independent queues**: one queue for Billing, one queue for Analytics; each queue has its own competing consumers pool.

### 2.2. Artemis: distinguishing address and queue

In Artemis, an **address** is where producers send; a **queue** receives messages according to the routing type. For a work queue, use **anycast**. Workers receive from the same physical queue; do not create a new queue for each worker.

Example:

~~~xml
<!-- Fragment inside <addresses> of etc/broker.xml -->
<address name="background.jobs">
  <anycast>
    <queue name="background.jobs" durable="true"/>
  </anycast>
</address>
~~~

With an address that has **multiple anycast queues**, the broker can route messages across queues according to anycast semantics; that is **different** from multiple consumers reading **one** queue. To have a worker pool share a single backlog, start with **one anycast queue** and multiple consumers.

In ActiveMQ Classic, a JMS Queue is named `background.jobs`; Classic's destination policy configuration has its own syntax—do not copy the Artemis `<addresses>` fragment into `activemq.xml`.

## 3. Designing the job contract: data must be sufficient for retry and auditing

A job should have a **stable identifier**, job type, version, creation time, minimal parameters, and duplicate-handling rules.

Example payload:

~~~json
{
  "jobId": "job-20261117-0001",
  "jobType": "report.generate.v1",
  "reportId": "R-1001",
  "requestedAt": "2026-11-17T03:00:00Z",
  "parameters": {
    "format": "pdf",
    "language": "vi"
  }
}
~~~

In JMS, fields frequently used for filtering/observability can be placed in properties:

~~~java
TextMessage message = session.createTextMessage(payloadJson);
message.setStringProperty("jobId", stableJobId);
message.setStringProperty("jobType", "report.generate.v1");
message.setJMSType("report.generate.v1");
~~~

**Three identifiers to keep separate:**

- `jobId`: business ID stable across **all re-sends** of the same job; serves as the idempotency key.
- `JMSMessageID`: provider-generated for a single JMS message/send; not guaranteed to stay the same if the producer creates a new message on retry.
- `JMSCorrelationID`: contract-dependent, used to link a request/trace; not implicitly a job ID.

If a job produces a large file, typically include the **safely stored object URI + checksum** in the message instead of stuffing the entire file into the body. If you want broker-managed large bodies, Artemis has dedicated large-message streaming, but that does not replace job completion tracking.

### 3.1. Where does the job result live?

Do not make the initial HTTP request wait for consumer ACK. Two common patterns:

1. The API accepts the job, saves status `QUEUED`, and returns `202 Accepted` with `jobId`. The client polls `GET /jobs/{jobId}` or subscribes to a separate notification.
2. The worker publishes a `JobCompleted/JobFailed` event after committing the result to the data store. Other services listen according to the event contract.

**A JMS ACK is not "job succeeded" from the user's perspective.** ACK only confirms delivery for the messaging session. A job can fail business logic and require an error status or DLQ even while the broker is still healthy.

## 4. Lifecycle of a job in a work queue

A message can go through these steps:

~~~mermaid
stateDiagram-v2
    [*] --> Pending: Producer send/commit
    Pending --> Delivering: Broker dispatch
    Delivering --> Completed: Worker processes + JMS ACK/commit
    Delivering --> Pending: Rollback / connection lost
    Pending --> Expired: TTL expired
    Delivering --> DeadLetter: Exceeded redelivery policy
    DeadLetter --> Pending: Controlled redrive
    Completed --> [*]
    Expired --> [*]
~~~

The diagram is an **operational model**, not the official internal state names of Classic/Artemis.

### 4.1. "Sent" is different from "processed"

| Milestone | Meaning that can be asserted |
|---|---|
| Producer creates `TextMessage` | The job is only an object in application memory |
| `producer.send()` on a transacted session | The message is inside an uncommitted transaction |
| Send `session.commit()` succeeds | The broker/provider has confirmed the send transaction per configured semantics |
| Broker dispatch | The message has been delivered to the client/consumer; may still be in-flight |
| Worker writes DB result | Business side effect has committed in the DB transaction |
| Worker receive `session.commit()` | The JMS receive transaction committed; the broker no longer owes delivery for that attempt |
| Producer/consumer loses commit response | Outcome may be **unknown**; must not assume it did not commit |

**Important:** a local JMS transaction does not automatically include PostgreSQL/S3/payment API transactions. The worker must handle idempotency at the business storage layer.

### 4.2. Reasons a message can reappear

- The worker receives and then calls **rollback** due to a processing error.
- The worker dies before ACK/commit takes effect.
- The connection drops during processing/commit; the broker returns the message to a redeliverable state.
- The producer retries after not receiving a commit response, creating a new message with the same `jobId`.
- An admin redrives the DLQ or replays events.

Therefore, **the name "work queue" does not mean exactly-once processing**.

## 5. Java ActiveMQ Classic 5.x: preparing the lab environment

The following examples use **Java 11+, ActiveMQ Classic 5.x, and `javax.jms` (JMS 1.1)**, with a lab broker at `tcp://localhost:61616`. You need a `background.jobs` queue and a demo user `app/lab-secret` with send/consume permissions. Replace with actual lab environment credentials.

If using Maven with a Classic 5.x client version matching the broker, an example dependency:

~~~xml
<dependency>
  <groupId>org.apache.activemq</groupId>
  <artifactId>activemq-client</artifactId>
  <version>5.18.3</version>
</dependency>
~~~

These classes import `javax.jms`, **not** `jakarta.jms`. In Spring Boot 3.x or the Artemis Jakarta client, the namespace and dependency change; do not copy Classic 5.x code directly onto a Jakarta classpath and change only a single import.

### 5.1. Producer: sending a persistent job and preserving `jobId` across retries

File `WorkProducer.java`:

~~~java
import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;
import org.apache.activemq.ActiveMQConnectionFactory;

public final class WorkProducer {
    private static final String BROKER = "tcp://localhost:61616";

    public static void main(String[] args) throws Exception {
        if (args.length != 2 || args[0].trim().isEmpty()) {
            throw new IllegalArgumentException(
                    "Usage: WorkProducer <jobId> <jobPayload>");
        }
        String jobId = args[0];  // Stable ID, created/stored at the business layer.
        String payload = args[1];

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(BROKER);

        Connection connection =
                factory.createConnection("app", "lab-secret");
        try {
            Session session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            try {
                Queue queue = session.createQueue("background.jobs");
                MessageProducer producer = session.createProducer(queue);
                try {
                    producer.setDeliveryMode(DeliveryMode.PERSISTENT);

                    TextMessage message = session.createTextMessage(payload);
                    message.setStringProperty("jobId", jobId);
                    message.setJMSType("background.job.v1");
                    message.setLongProperty(
                            "enqueuedByAppAtMs", System.currentTimeMillis());

                    try {
                        producer.send(message);
                        session.commit(); // Send is confirmed here.
                        System.out.println("PUBLISHED jobId=" + jobId
                                + " jmsId=" + message.getJMSMessageID());
                    } catch (Exception sendFailure) {
                        // Commit outcome may be UNKNOWN when response is lost.
                        try {
                            session.rollback();
                        } catch (Exception rollbackFailure) {
                            sendFailure.addSuppressed(rollbackFailure);
                        }
                        throw sendFailure;
                    }
                } finally {
                    producer.close();
                }
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }
}
~~~

**Points to check:**

- A **single queue** is used for all jobs; do not create a queue per job ID.
- `DeliveryMode.PERSISTENT` requests durable storage according to the JMS provider/broker semantics.
- With a transacted session, `commit()` confirms the send batch.
- `jobId` is provided by the caller. A retry for the same job must use **the exact stored jobId and payload**, not generate a different ID.
- Do not call `connection.start()` for a producer-only client; it is needed to enable delivery to consumers.
- JMS 1.1 `Connection`/`Session` do not support `try-with-resources` under this API contract, so `try/finally` is used.

**Limitation:** the example does not yet have a transactional outbox. If the producer handles an HTTP request, commits the DB successfully, and dies **before** the JMS send, the broker does not know the job exists. For critical jobs, store an outbox row in the same DB transaction as the job creation request and let a dispatcher relay it.

## 6. Java worker: one process, one JMS session, one consumer

File `WorkConsumer.java` uses a **local JMS transaction** per receive. If business processing succeeds, the worker calls `session.commit()`; on error, it calls `session.rollback()` so the message can be redelivered according to policy.

~~~java
import javax.jms.Connection;
import javax.jms.JMSException;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;
import org.apache.activemq.ActiveMQConnectionFactory;

public final class WorkConsumer {
    private static final String BROKER = "tcp://localhost:61616";

    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                    "Usage: WorkConsumer <workerId> <maxSuccessJobs>");
        }
        String workerId = args[0];
        int maxSuccessJobs = Integer.parseInt(args[1]);
        if (maxSuccessJobs <= 0) {
            throw new IllegalArgumentException("maxSuccessJobs must be > 0");
        }

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(BROKER);

        // Classic-specific: prevent one worker from holding too many jobs in prefetch.
        factory.getPrefetchPolicy().setQueuePrefetch(1);

        // Lab only; verify actual client/broker policy.
        factory.getRedeliveryPolicy().setInitialRedeliveryDelay(1000L);
        factory.getRedeliveryPolicy().setRedeliveryDelay(2000L);
        factory.getRedeliveryPolicy().setUseExponentialBackOff(true);
        factory.getRedeliveryPolicy().setBackOffMultiplier(2.0);
        factory.getRedeliveryPolicy().setMaximumRedeliveries(5);

        Connection connection =
                factory.createConnection("app", "lab-secret");

        try {
            Session session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            try {
                Queue queue = session.createQueue("background.jobs");
                MessageConsumer consumer = session.createConsumer(queue);
                try {
                    connection.start(); // Allow provider to deliver messages.

                    int completed = 0;
                    while (completed < maxSuccessJobs) {
                        Message message = consumer.receive(5000L);
                        if (message == null) {
                            System.out.println("IDLE worker=" + workerId);
                            break;
                        }

                        String jobId = message.getStringProperty("jobId");
                        System.out.printf(
                                "RECEIVED worker=%s jobId=%s "
                              + "jmsId=%s redelivered=%s%n",
                                workerId, jobId,
                                message.getJMSMessageID(),
                                message.getJMSRedelivered());

                        try {
                            if (!(message instanceof TextMessage)) {
                                throw new IllegalArgumentException(
                                        "Expected TextMessage");
                            }
                            if (jobId == null || jobId.trim().isEmpty()) {
                                throw new IllegalArgumentException(
                                        "Missing jobId");
                            }

                            String payload =
                                    ((TextMessage) message).getText();
                            doBackgroundWork(jobId, payload, workerId);

                            // Only after the work is considered successful.
                            session.commit();
                            completed++;
                            System.out.println(
                                    "COMMITTED " + workerId + " " + jobId);
                        } catch (Exception workFailure) {
                            System.err.println(
                                    "FAILED " + workerId + " "
                                    + jobId + ": " + workFailure);
                            try {
                                session.rollback();
                            } catch (JMSException rollbackFailure) {
                                workFailure.addSuppressed(rollbackFailure);
                                throw workFailure; // Session is no longer reliable.
                            }
                            // In practice, classify errors and apply DLQ policy;
                            // do not hot-retry poison messages infinitely.
                        }
                    }
                } finally {
                    consumer.close();
                }
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }

    private static void doBackgroundWork(
            String jobId, String payload, String workerId)
            throws Exception {
        if ("always-fail".equals(payload)) {
            throw new IllegalStateException("Fault injection for " + jobId);
        }
        // "slow" provides enough time to kill the worker during crash tests.
        long workMs = "slow".equals(payload) ? 10000L : 300L;
        System.out.println("PROCESSING " + workerId + " " + jobId);
        Thread.sleep(workMs);
        System.out.println("WORK_DONE " + workerId + " " + jobId);

        // Simulation: NO durable business DB transaction yet.
        // Production: commit DB + idempotent inbox before JMS commit.
    }
}
~~~

**Exact explanation:**

1. Each worker process has its own **Connection**, **Session**, and **MessageConsumer** on the same `background.jobs` queue.
2. `Session.SESSION_TRANSACTED` makes receive ACK managed by `commit()/rollback()`; there is no need to call `message.acknowledge()`.
3. If processing succeeds but the worker crashes before `session.commit()`, the broker can redeliver the job to another worker.
4. A JMS `Session` **must not be used concurrently by multiple threads**. The example uses one consumer loop per JVM; to run multiple threads, create **one session/consumer per thread** or use a listener container that manages concurrency.
5. `queuePrefetch(1)` is a **Classic-specific** API to reduce a slow worker hoarding many messages; it does not guarantee strict round-robin.
6. The redelivery policy here is **Classic client configuration**, not Artemis syntax; `maximumRedeliveries=5` is the maximum number of redeliveries in the client policy, which differs from how Artemis counts delivery attempts.
7. `doBackgroundWork` only sleeps/logs. **It is not yet safe enough for work with real side effects**; implement the idempotency in section 9 before moving to production.

### 6.1. Why not share one session across a worker pool?

A common mistake:

~~~java
// Wrong idea: sharing one JMS Session and MessageConsumer across multiple
// threads calling receive()/commit()/rollback() on each other.
ExecutorService pool = Executors.newFixedThreadPool(8);
for (int i = 0; i < 8; i++) {
    pool.submit(() -> receiveAndCommitOnTheSameSession(sharedSession));
}
~~~

A JMS Session is a **single-threaded context by usage contract**, and the transaction/ack scope belongs to the session. Two threads can accidentally commit/rollback each other's deliveries. The solution is to create a separate session for each worker, or let the Spring JMS listener container manage the number of sessions/consumers.

The snippet above is an **error illustration**, not complete runnable code; `sharedSession` and `receiveAndCommitOnTheSameSession` are hypothetical names.

## 7. Running multiple workers to observe competing consumers

After compiling and configuring the Classic 5.x classpath properly, try running in **three terminal windows** or IDE Run Configurations.

First start two worker processes:

~~~text
WorkConsumer worker-A 100
WorkConsumer worker-B 100
~~~

Then on the producer, send several jobs with different IDs:

~~~text
WorkProducer job-001 render-report-R001
WorkProducer job-002 render-report-R002
WorkProducer job-003 render-report-R003
WorkProducer job-004 render-report-R004
WorkProducer job-005 render-report-R005
WorkProducer job-006 render-report-R006
~~~

These lines show **main class names and arguments**. When actually running, use your IDE, Maven Exec, or `java -cp ... WorkProducer ...` with the proper classpath. The worker example has a 5-second idle timeout; if you start workers too long before sending jobs, they may exit when `receive()` returns null. In the lab, you can **send the backlog first**, then start worker A and B almost simultaneously.

**Expected observations:**

- Each `jobId` is logged as `RECEIVED` by one worker during normal processing.
- There is no guarantee of strict A–B–A–B alternation.
- A faster worker can receive more jobs.
- When one worker stops, the remaining worker can still process **unacknowledged messages** after the broker detects the lost connection.
- If a job causes repeated rollbacks, observe redeliveries before the job enters the DLQ per configuration.

To measure work per worker, count `COMMITTED worker-A/B` lines per run rather than only `RECEIVED`, because a message may have been received and rolled back.

### 7.1. Testing a crash without writing process-killing fault code

1. Send a job with payload `slow` and start one worker.
2. Wait for the `PROCESSING` log to appear.
3. In the lab environment, **forcibly stop** the worker process before the `COMMITTED` log.
4. Start another worker and observe that the same `jobId` can be redelivered.
5. Check `getJMSRedelivered()` and, if supported by the client, `JMSXDeliveryCount`.

If the old worker only sleeps/logs, redelivery proves **queue/ACK semantics**, not duplicate side effects. To test the more dangerous boundary, simulate a DB commit before JMS commit and use an inbox as in section 9.

## 8. Prefetch, fairness, and scaling worker count

The broker generally tries to dispatch messages to eligible consumers. However, **there is no JMS contract requiring jobs to be divided equally across all workers**.

Suppose:

- Worker A processes a job in 100 ms.
- Worker B processes a job in 2 seconds.
- The broker prefetches 100 jobs to each worker.

Worker B can **hold many in-flight jobs**, even when A is idle or has already finished its batch. That is why **prefetch** must be reviewed when jobs have uneven processing times.

### 8.1. Prefetch in ActiveMQ Classic

For the Classic lab, set it on the connection factory **before creating consumers**:

~~~java
factory.getPrefetchPolicy().setQueuePrefetch(1);
~~~

You can also configure it via the connection URL using the Classic client options corresponding to your version, though the Java example above makes the setting's scope clear.

| Prefetch | Benefit | Trade-off |
|---|---|---|
| Low, e.g. 1 | Fewer jobs buffered at slow workers; easier to observe distribution | More broker/client round-trips; may reduce throughput |
| High | Fewer round-trips when each job is very short | One worker may hold many unprocessed messages, making work distribution uneven |
| 0 (if client mechanism allows) | Pulls messages on demand, useful for some polling patterns | Must check `receive()` and client pull behavior; adds overhead |

**Prefetch is not a thread count**, not the number of jobs processed concurrently in one Session, and not a completion-order guarantee.

### 8.2. Artemis does not use the Classic prefetch API

Artemis has **consumer window/flow control** in the Artemis client; message-level behavior is not identical to Classic's `ActiveMQPrefetchPolicy` API. If you need to tune how many messages/bytes a client buffers ahead, use the Artemis client/URI/`ServerLocator` options matching **the exact version and protocol**.

**Do not call `factory.getPrefetchPolicy()` on the Artemis Jakarta JMS client** expecting it to exist. Every tuning decision must be measured against message size, processing time, and broker memory/network.

### 8.3. Balancing capacity and backlog

If each worker processes an average of 4 jobs/second and there are 3 independent workers:

~~~text
Ideal capacity    = 3 × 4 = 12 jobs/s
Producer arrival  = 15 jobs/s
Backlog growth    ≈ 15 - 12 = 3 jobs/s
After 10 minutes  = 3 × 600 = 1,800 new waiting jobs
~~~

These calculations are only an **average-case model**, ignoring variance, retries, I/O, DB bottlenecks, prefetch, and latency. Adding a fourth worker gives an ideal capacity of 16 jobs/s with only a 1 job/s margin, which still bottlenecks easily during traffic spikes.

Evaluating scale-out must consider:

- Actual worker CPU, memory, and concurrency.
- Database, upstream API, and object storage limits.
- Number of connections/sessions/consumers permitted by the broker.
- Processing time distribution (p95/p99), not only the average.
- Rollback/poison job rate reducing useful capacity.
- Backlog drain rate after adding workers.

**Adding consumers will not help if the primary bottleneck is the database or a downstream service.** In that case, adding workers can even trigger a retry storm.

## 9. Idempotent worker: avoiding duplicate side effects

Suppose a worker calls an invoice-creation API. Dangerous sequence:

~~~text
Worker A receives job-001
    -> creates invoice in DB, COMMIT succeeds
    -> crashes before JMS session.commit()
Broker sees unacknowledged delivery
    -> redelivers job-001 to Worker B
Worker B creates a second invoice if it does not check jobId
~~~

We need an *idempotent consumer* design: the same `jobId` may be delivered multiple times, but the business effect is committed only once.

### 9.1. Inbox with a unique key

PostgreSQL example:

~~~sql
CREATE TABLE processed_jobs (
    consumer_name TEXT NOT NULL,
    job_id        TEXT NOT NULL,
    processed_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, job_id)
);

CREATE TABLE generated_reports (
    job_id        TEXT PRIMARY KEY,
    location      TEXT NOT NULL,
    generated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

Within **a single DB transaction**, the worker:

~~~sql
BEGIN;

-- Application checks whether a row was INSERTed.
INSERT INTO processed_jobs(consumer_name, job_id)
VALUES ('report-worker-group', 'job-001')
ON CONFLICT DO NOTHING
RETURNING job_id;

-- Only if the first INSERT returned a new row:
INSERT INTO generated_reports(job_id, location)
VALUES ('job-001', 's3://report-bucket/output/job-001.pdf');

COMMIT;
~~~

The snippet above illustrates a **conditional branch**: the `INSERT INTO generated_reports` statement must be executed by the application **only if** the first INSERT produced a new row, not run unconditionally in one SQL script regardless of outcome.

Correct order in a worker with side effects in the same database:

~~~text
receive JMS message
  -> BEGIN DB TX
  -> INSERT unique inbox(jobId)
       if already exists: skip side effect
       if new: perform business mutation
  -> COMMIT DB TX
  -> JMS session.commit()  (ACK delivery)
~~~

If the DB rolls back, the worker **does not commit JMS**. If the DB commits and JMS commit fails, subsequent redelivery sees the inbox row and does not write the side effect a second time.

### 9.2. With APIs outside the DB: idempotency key or saga

If a job calls an email provider, payment gateway, or object storage upload, writing the inbox first and then calling the external service can create **failure windows**:

- Inbox commits but the service has not been called yet → the next redelivery gets skipped.
- The service already processed the request but the worker has not saved the result → a retry can produce duplicate side effects.

When the side effect is outside the database, you need an **idempotency key** supported by the external service, or a state machine/workflow with reconciliation. For example, name the object key by `jobId` and use conditional put/ETag; for payments, use the payment provider's idempotency key.

**Do not claim that JMS transaction + inbox always achieves exactly-once for all external side effects.** You must identify which system is the source of truth and where the transaction boundaries lie.

## 10. Retry/redelivery and Dead Letter Queue for failed jobs

A job can fail due to:

- **Transient errors:** flaky network to DB, API returning 503, storage timeout.
- **Permanent errors:** invalid data, unsupported schema, unrecoverable missing permissions.
- **Poison job:** throws the same exception on every attempt.

If a worker rolls back infinitely and the broker immediately redelivers the poison job, the queue can be monopolized by that job. You need **bounded attempts + backoff + DLQ** and a fix/replay procedure.

### 10.1. Classic: redelivery policy on the client, DLQ strategy on the broker

In the `WorkConsumer` example, the Classic client configures:

~~~java
factory.getRedeliveryPolicy().setInitialRedeliveryDelay(1000L);
factory.getRedeliveryPolicy().setRedeliveryDelay(2000L);
factory.getRedeliveryPolicy().setUseExponentialBackOff(true);
factory.getRedeliveryPolicy().setBackOffMultiplier(2.0);
factory.getRedeliveryPolicy().setMaximumRedeliveries(5);
~~~

When redeliveries exceed the Classic client's policy, the broker can receive a **poison acknowledgment** and send the message to the DLQ according to the configured dead-letter strategy. Default behavior, DLQ naming, and redelivery details must be verified for the exact client/broker version.

Classic usually has a default DLQ named `ActiveMQ.DLQ` if no custom strategy is chosen. To split DLQs per queue, you can use a fragment **inside `<broker>` in `activemq.xml`**:

~~~xml
<destinationPolicy>
  <policyMap>
    <policyEntries>
      <policyEntry queue="background.jobs">
        <deadLetterStrategy>
          <individualDeadLetterStrategy
              queuePrefix="DLQ."
              useQueueForQueueMessages="true"/>
        </deadLetterStrategy>
      </policyEntry>
    </policyEntries>
  </policyMap>
</destinationPolicy>
~~~

This is a **Classic policy fragment**, not an Artemis configuration. With prefix `DLQ.`, the lab queue's DLQ may be `DLQ.background.jobs`. In practice, check existing dead-letter strategies in the current broker to avoid overlapping policies or unintended destination changes.

### 10.2. Artemis: redelivery/DLQ in broker address settings

Artemis configures redelivery via **address settings**. Example fragment inside `<core>` of `broker.xml`:

~~~xml
<addresses>
  <address name="background.jobs">
    <anycast>
      <queue name="background.jobs" durable="true"/>
    </anycast>
  </address>

  <address name="DLQ">
    <anycast>
      <queue name="DLQ" durable="true"/>
    </anycast>
  </address>
</addresses>

<address-settings>
  <address-setting match="background.jobs">
    <dead-letter-address>DLQ</dead-letter-address>
    <max-delivery-attempts>6</max-delivery-attempts>
    <redelivery-delay>1000</redelivery-delay>
  </address-setting>
</address-settings>
~~~

Meaning:

- `max-delivery-attempts=6` is interpreted by Artemis as the **total number of attempts** for the message, unlike "maximum redeliveries after the first delivery" in some Classic client policies.
- `redelivery-delay=1000` sets the wait interval before redelivery, per Artemis semantics.
- `dead-letter-address=DLQ` requires a valid DLQ address/queue/routing; otherwise failed messages may not arrive where they can be monitored.
- Placing `<addresses>` and `<address-settings>` must follow the schema/element ordering of your Artemis version. This is an **illustrative fragment**, not a complete `broker.xml`.

**Do not assume that changing `spring.jms.*` in Spring Boot overrides the Artemis broker's `redelivery-delay`/`dead-letter-address`.**

### 10.3. Error classification and poison handling

In a production worker:

1. Definitely unrecoverable validation error → mark job FAILED or route to DLQ per policy; avoid hot retries.
2. Transient network/timeout error → rollback and redeliver with bounded delay/backoff.
3. Unknown error → log attempt/eventId/exception class without exposing sensitive payloads; maintain observability.
4. Arriving in DLQ → alert, analyze root cause, fix data/code, then perform a **controlled redrive**, keeping the same `jobId`.
5. If a job exceeds its business deadline → handle as expired/terminal per contract rather than letting TTL silently delete it and lose status traceability.

**Do not treat the DLQ as another normal worker consumer group.** It is an isolation area for messages unprocessable within policy and requires its own operational procedure.

## 11. Ordering, job affinity, and consumer groups

A queue with multiple consumers optimizes for **work distribution**, not **global completion order**.

For example, the producer sends:

~~~text
J1: update Account A, sequence=1
J2: update Account A, sequence=2
J3: update Account B, sequence=1
~~~

Worker A receives J1 and processes slowly; Worker B receives J2 and processes quickly. **J2 can commit before J1**, violating ordering for Account A.

Some solutions:

- **Design independent/idempotent jobs** that do not require ordering; best fit for competing consumers.
- **Message groups** such as the `JMSXGroupID` property when supported by the Classic/Artemis client and broker: messages with the same key are pinned to one consumer per provider policy, helping preserve relative ordering under normal operating conditions.
- **Split queues/partitions by business key** or use a single sequential worker for groups requiring strict ordering.
- **Optimistic locking/sequence checks** in the database to detect out-of-order processing.

Example group property:

~~~java
message.setStringProperty("JMSXGroupID", accountId);
~~~

This is a **provider-supported JMSX extension depending on version**, not a guarantee that the exact same worker will always hold the group after a crash/rebalance. A hot group can become a bottleneck, and backlog/retries still require testing.

### 11.1. Selectors are not a default load-balancing mechanism

You can create a consumer with a selector:

~~~java
MessageConsumer pdfWorker = session.createConsumer(
    queue, "jobType = 'report.generate.v1'");
~~~

Then the consumer only receives messages with matching properties. However, if workers in a pool use different selectors, they **no longer evenly share the whole backlog**, because each worker is only eligible for a subset of messages.

For an equivalent worker pool, start with **one queue, one message contract, no selector**, and add selectors or separate queues only when there is a real need to split workloads.

## 12. Spring Boot: listener pool without manually sharing a Session across threads

If the application uses Spring Boot and Spring JMS, you can implement workers with `@JmsListener`. The Spring listener container manages consumer/session concurrency; you do not need to share one Session across multiple threads yourself.

Example for Boot 3.x/Jakarta JMS, when the project has the starter for **a single provider**:

~~~java
import org.springframework.jms.annotation.JmsListener;
import org.springframework.stereotype.Component;

@Component
public class BackgroundJobListener {

    @JmsListener(
        destination = "background.jobs",
        concurrency = "3-6")
    public void receive(String payload) {
        processJob(payload); // Needs idempotency if there are side effects.
    }

    private void processJob(String payload) {
        // Demo: production writes business result + inbox keyed by jobId.
        System.out.println(payload);
    }
}
~~~

To control ACK/rollback, configure a **listener container factory** with proper transactions—for example using `DefaultJmsListenerContainerFactory`, setting `sessionTransacted=true`, and checking the error handler/transaction manager. **Simply adding `concurrency="3-6"` does not automatically provide proper ACK semantics after database commit.**

On each Spring Boot instance, concurrency 3–6 means a single instance can run multiple consumers. With 4 replicas, total consumers can reach 12–24; you must account for DB capacity and broker connection/session limits.

Either Artemis or Classic can provide a JMS `ConnectionFactory` to Spring, but **`spring.activemq.*` and `spring.artemis.*` are different provider configurations**; do not copy XML or client APIs from one to the other.

## 13. Monitoring queues and jobs to know when to scale

A work queue needs metrics for both **messaging** and **business completion**.

| Metric | Question answered | Action |
|---|---|---|
| `queue_pending_messages` | How many jobs are waiting for broker dispatch? | Track backlog and growth rate |
| `queue_delivering_messages` | How many messages are dispatched but unacknowledged? | Detect workers holding jobs too long |
| `enqueue_rate / dequeue_rate` | How much faster is the producer than workers? | Decide on scaling/rate limiting |
| `oldest_job_age_seconds` | How long has the oldest incomplete job waited? | Alert on deadline violations |
| `job_processing_seconds` p50/p95/p99 | How long does a worker take to process? | Capacity planning, find slow jobs |
| `worker_busy_ratio` | Are workers saturated? | Scale when downstream still has capacity |
| `redelivery_total` | How many messages were redelivered? | Investigate crashes/retries/poison jobs |
| `dlq_messages_total` | How many jobs failed after policy? | Alert and run redrive runbook |
| `job_completed_total / job_failed_total` | Did the business operation actually finish? | Do not confuse ACK with completion |

The metric names in the table are **application/management observability suggestions**, not exact JMX/management attribute names identical across every Classic/Artemis version.

### 13.1. When should you scale up workers?

Suppose average processing latency is ~250 ms/job (4 jobs/s/worker). Adding workers helps when:

1. `enqueue_rate` exceeds `completion_rate` long enough for a backlog to accumulate.
2. Workers are CPU-saturated or I/O-bound, while downstream resources still have spare capacity.
3. The broker has enough connection/session and disk/store capacity.
4. Error/redelivery rates are low; adding consumers will not worsen poison-job congestion.

If the DB has already hit its 500 queries/s limit, increasing worker count can cause more timeouts and **reduce** useful throughput. Instead, rate-limit, batch appropriately, or split job types into separate queues/worker pools.

### 13.2. Backpressure must preserve the intent to do work

If the broker is slow/full:

- The producer should bound send timeouts, classify errors, and avoid infinite hot retries.
- For critical jobs, persist pending jobs/outbox rows in the DB so process restarts do not lose intent.
- Do not create a new queue per request to "relieve backlog"; that increases destination management overhead.
- Slow/fast jobs can be separated into two queues with dedicated pools if one class starves workers.
- For workloads that must be canceled when overdue, define a business deadline and FAILED/EXPIRED states rather than relying solely on JMS TTL.

## 14. Verifiable hands-on exercises

### A — Two workers competing on one queue

1. Clear the lab queue while keeping broker persistence enabled.
2. Send 20 jobs with distinct `jobId` values.
3. Start two workers reading `background.jobs` with prefetch=1.
4. Record the `jobId → workerId` mapping from the `COMMITTED` lines.

**Expected:** Each job is committed by one worker in a normal run; job counts across workers may be uneven. There is no strict A/B alternation guarantee.

### B — One worker crashes mid-slow job

1. Send `WorkProducer job-slow slow`.
2. Start worker A and wait for `PROCESSING worker-A job-slow`.
3. Kill worker A before `COMMITTED`.
4. Start worker B and observe that the job can be redelivered and committed.

**Explanation:** The broker had not received worker A's ACK/commit. Redelivery is not a fresh send from the producer; distinguish `JMSMessageID` from `jobId`.

### C — Poison job

1. Send `WorkProducer job-bad always-fail`.
2. Run a worker and observe rollbacks and delivery counts.
3. Once the redelivery policy threshold is reached, observe the DLQ per broker configuration.
4. Do not redrive immediately before fixing the root cause of the failure.

**Explanation:** Infinite retries degrade useful throughput; the DLQ isolates failed jobs.

### D — Crash after DB side effect but before JMS commit

1. Use the worker version that actually writes to the database and inbox with a unique `jobId`.
2. Inject a fault after DB commit and before JMS `session.commit`.
3. Restart the worker; the message can be redelivered.
4. Verify `processed_jobs` has a single row and the report/invoice was not created twice.

**Explanation:** This is the most important idempotency test; `JMSRedelivered` cannot replace a business unique key.

### E — More workers without higher throughput

1. Measure one worker, two workers, and four workers on the same job set.
2. Record CPU/DB utilization, p95 processing time, queue lag, and redeliveries.
3. If the DB saturates at two workers, adding more workers may not increase completion rate.

**Explanation:** Scaling consumers does not add capacity to the database or downstream APIs.

### F — Mistakenly using a topic for a job queue

A producer sends `JobCreated` to a topic, and three workers create three different non-shared subscriptions.

**Expected:** All three subscriptions can receive the event; a single job risks being processed three times. Use **one JMS queue** for a pool sharing work, not an independent topic subscription per worker.

### G — Artemis: two anycast queues on the same address

An anycast address has queues Q1 and Q2, each with two consumers. The producer sends to the address.

**Explanation:** This is **not** one queue with four consumers. The broker can route messages between Q1/Q2 under anycast semantics, and each queue dispatches to its own consumers. If you want one shared backlog with four workers, declare **one queue** and four consumers.

## 15. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Creating a separate queue per worker | No shared backlog; complex routing/scaling | One queue, multiple competing consumers |
| Using independent topic subscriptions for a worker pool | Every worker can receive a copy of the event | Queue or a shared subscription per appropriate contract |
| Treating successful `send()` as job completion | API reports success too early; unaware of worker failures | Store job status, completion event/query |
| Using `AUTO_ACKNOWLEDGE` when side effects must commit before ACK without checking semantics | May ACK before DB commit | Transacted receive or controlled ACK after DB commit |
| Sharing one JMS Session across 8 threads | Races/ACK/rollback overwrite each other | Separate worker/session, or Spring JMS listener container |
| Using `JMSMessageID` as the business key | Producer retries create new messages causing duplicates | Stable `jobId` + inbox unique key |
| Assuming queues always round-robin | Slow workers hoard jobs, skewing load | Tune prefetch/concurrency based on measurement |
| Rolling back poison jobs infinitely | Retry storm, delaying healthy jobs | Limit attempts, backoff, and DLQ |
| Adding consumers when downstream is already saturated | More timeouts and redeliveries | Rate-limit, optimize DB/I/O, or split queues |
| Relying on JMS ACK to mark "job completed" | ACK does not equal business commit | Separate business state and idempotency |
| Using one queue for an event needing fan-out to three services | Each service gets only a subset of messages | Topic/durable subscriptions or multicast → separate queues |
| Assuming multiple consumers preserve global FIFO | Later jobs can finish before earlier ones | Grouping/partitioning/sequence control |
| Scaling solely on queue depth | Misses in-flight work, oldest job, and poison jobs | Measure backlog age, in-flight, completions, retries |
| Putting huge payloads uncontrollably into small JMS messages | Higher heap/disk/network usage, slower workers | Object storage + URI/checksum when appropriate |

## 16. Pre-production checklist

- [ ] Does the worker pool genuinely need to **share one set of jobs**, rather than each group receiving every event copy?
- [ ] Do all workers use the same physical JMS queue; does Artemis have the right anycast address/queue?
- [ ] Does the producer send jobs with a fixed `jobId`, schema version, and durable publishing/transactions as required?
- [ ] Does the API return queued/accepted status instead of treating send success as business completion?
- [ ] Does each worker/thread have its own JMS session/consumer or use container-managed concurrency?
- [ ] Is there a DB-commit-before-JMS-commit/ACK boundary and inbox/idempotency keyed by `jobId`?
- [ ] Have worker crashes before commit, crashes after side effects, rollbacks, redeliveries, and producer retries been tested?
- [ ] Is prefetch/consumer window tuned appropriately for job processing times without holding too many messages in-flight?
- [ ] Is there a redelivery/backoff/attempts/DLQ policy matching Classic or Artemis, along with a redrive runbook?
- [ ] Have throughput, p95/p99 processing time, oldest pending age, backlog drain, and downstream capacity been measured?
- [ ] Is there handling for permanently failed jobs, expired jobs, job cancellation, and `jobId` tracing?
- [ ] Are there any per-business-key ordering requirements, and have the right grouping/partitioning/DB sequence mechanisms been chosen?
- [ ] Are the broker/queues secured with credentials, ACLs, TLS, and message validation?
- [ ] Is there a producer outbox/recovery plan when the broker is down, plus producer unknown-commit metrics?
- [ ] Have scaling from 1 to N workers and stopping one worker while remaining jobs still complete been tested?

## 17. Conclusion

**A work queue + competing consumers group** is the right pattern when multiple workers must **share processing of a single backlog**: the producer sends to one JMS Queue, the broker dispatches to eligible consumers, and workers process and ACK/commit. ActiveMQ Classic uses a JMS Queue/destination policy; Artemis typically implements this with **one anycast queue and multiple consumers**.

What determines reliability is **not** "a message only goes to one worker", but **completing jobs safely across crashes, redeliveries, retries, and scale-out**. That requires a stable `jobId`, clear transaction/ACK boundaries, inbox/idempotency at the result store, bounded redeliveries with a DLQ, and monitoring backlog age and downstream capacity. When the requirement is **fan-out to multiple services**, switch to topics/multicast with independent subscriptions/queues rather than forcing multiple business groups to compete on one work queue.
