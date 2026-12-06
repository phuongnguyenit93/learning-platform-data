# Building an Order Processing Queue with a Producer and Multiple Consumers

> **Chapter:** Hands-on Exercises  
> **Scope:** Order processing pipeline using a queue, one producer, and multiple competing consumers; persistent messages, transactions, rollback, redelivery, and Dead Letter Queue (DLQ) on ActiveMQ Artemis. The final section shows how to migrate the model to ActiveMQ Classic.  
> **Outcome:** A single run creates a dedicated queue, sends order events in batches, distributes them across multiple workers, retries a transiently failing order, and moves a poison message to the DLQ after a limited number of delivery attempts.

## 1. Problem Statement and Architecture

The order-intake API needs to quickly acknowledge that a command has been queued; background workers process orders and can scale out by adding more consumers when traffic increases.

```mermaid
flowchart LR
    API["Order producer"] -->|"persistent + transaction"| Q[("orders queue")]
    Q --> C1["Consumer 1"]
    Q --> C2["Consumer 2"]
    Q --> C3["Consumer 3"]
    C1 --> S["Order processing"]
    C2 --> S
    C3 --> S
    Q -. "max deliveries exceeded" .-> DLQ[("DLQ")]
```

**A queue with multiple competing consumers** means the broker distributes each message to one consumer in the group subscribed to that queue. The consumers share work from a single backlog; a message is not broadcast to every worker like a topic.

This exercise implements:

- A producer that generates an order ID, event ID, amount, and payload.
- A producer that sends persistent messages to queue `orders.<runId>`, committing in batches.
- Four independent consumers subscribed to the same queue; each consumer has its own `JMSContext`/session.
- Workers that process valid orders and commit the transaction to ACK.
- One order that fails transiently on the first delivery; after rollback, it is redelivered and processed successfully.
- One poison order that always fails; after three delivery attempts, Artemis moves it to `DLQ`.
- Each run has its own `runId`; the DLQ uses a selector to read only the poison message from the current run.

The lab simulates business processing in Java. The production extension section explains where to place the DB transaction and inbox; a JMS commit does not automatically cover the database.

## 2. Prerequisites and Tools

- Java 17, Maven 3.9 or later.
- Apache ActiveMQ Artemis 2.50.x running locally.
- Artemis Jakarta JMS client matching the broker version.
- A terminal and permission to edit the broker instance.
- No database is required for the first lab step; order processing is simulated with a Java method.

The main exercise uses the `jakarta.jms` namespace. ActiveMQ Classic 5.x typically uses `javax.jms`; do not mix the two namespaces in the same source set. When running Classic, use the client artifact and API namespace matching the broker version.

## 3. Initializing an Artemis Broker for the Lab

From the Artemis installation directory, create a dedicated broker instance:

```bash
./bin/artemis create ./order-broker --user labadmin --password 'replace-with-a-local-lab-password' --require-login
```

On Windows PowerShell, use the `artemis.cmd` script in the installation directory:

```powershell
& "$env:ARTEMIS_HOME\bin\artemis.cmd" create ".\order-broker" --user labadmin --password "replace-with-a-local-lab-password" --require-login
```

The password is only for the local lab broker; do not commit it to source control. The broker creates the user/role during initialization. Pass the corresponding credentials through the application's environment variables.

Open `order-broker/etc/broker.xml`. Inside `<core>`, add the address and DLQ queue configuration; merge elements into the corresponding sections if they already exist, and do not create two sibling `<addresses>` or `<address-settings>` elements.

```xml
<addresses>
    <!-- Work queues are dynamically created as orders.<runId>. -->
    <address name="DLQ">
        <anycast>
            <queue name="DLQ" durable="true"/>
        </anycast>
    </address>
</addresses>

<address-settings>
    <address-setting match="orders.#">
        <auto-create-addresses>true</auto-create-addresses>
        <auto-create-queues>true</auto-create-queues>
        <default-queue-routing-type>ANYCAST</default-queue-routing-type>

        <redelivery-delay>1000</redelivery-delay>
        <redelivery-delay-multiplier>2.0</redelivery-delay-multiplier>
        <max-redelivery-delay>5000</max-redelivery-delay>

        <max-delivery-attempts>3</max-delivery-attempts>
        <dead-letter-address>DLQ</dead-letter-address>
    </address-setting>
</address-settings>
```

Explanation:

- `orders.#` matches addresses with prefix `orders.`; each run uses its own queue such as `orders.run-001`.
- `ANYCAST` provides queue work-distribution semantics: each message is delivered to one consumer in the group.
- `auto-create-addresses` and `auto-create-queues` allow the broker to create the lab queue when the JMS client uses the destination for the first time. Production should provision destinations through a deployment workflow and disable auto-create if strict control is required.
- `redelivery-delay=1000` delays the first redelivery by one second; a multiplier of 2 increases the delay for subsequent attempts, capped at 5 seconds.
- `max-delivery-attempts=3` limits the number of delivery attempts by the broker before dead-lettering according to Artemis semantics.
- `dead-letter-address=DLQ` routes poison messages to the DLQ address; the durable queue `DLQ` receives those messages.

Start the broker:

```bash
./order-broker/bin/artemis run
```

On Windows:

```powershell
.\order-broker\bin\artemis.cmd run
```

The application uses the **Artemis Core protocol** via the default TCP acceptor on port `61616`. Verify that the instance's `broker.xml` has a Core acceptor listening on this port; do not use an ActiveMQ Classic OpenWire URI to connect an Artemis Core client.

## 4. Creating the Maven Project

Structure:

```text
order-queue-lab/
  pom.xml
  src/
    main/
      java/
        lab/
          OrderQueueLab.java
```

File `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>lab.messaging</groupId>
    <artifactId>order-queue-lab</artifactId>
    <version>1.0.0</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <artemis.version>2.50.0</artemis.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.artemis</groupId>
            <artifactId>artemis-jakarta-client</artifactId>
            <version>${artemis.version}</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
                <configuration><release>17</release></configuration>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.5.0</version>
                <configuration>
                    <mainClass>lab.OrderQueueLab</mainClass>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
```

If the environment uses a different Artemis patch release, pin `artemis.version` to a client version compatible with the broker and use the same dependency across all runs.

## 5. Java Code: Producer and Multiple Competing Consumers

Create `src/main/java/lab/OrderQueueLab.java`:

```java
package lab;

import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.JMSProducer;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.QueueBrowser;
import jakarta.jms.Session;
import jakarta.jms.TextMessage;

import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import java.util.Locale;
import java.util.Enumeration;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

public final class OrderQueueLab {

    private static final String DLQ_NAME = "DLQ";
    private static final int PRODUCER_BATCH_SIZE = 10;

    private OrderQueueLab() {
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 3) {
            throw new IllegalArgumentException(
                    "Usage: <runId> <consumerCount> <orderCount>");
        }

        String runId = args[0];
        int consumerCount = Integer.parseInt(args[1]);
        int orderCount = Integer.parseInt(args[2]);

        require(runId.matches("[A-Za-z0-9_-]{1,24}"),
                "runId must contain only letters, digits, '_' or '-'");
        require(consumerCount >= 2 && consumerCount <= 32,
                "consumerCount must be between 2 and 32");
        require(orderCount >= 3 && orderCount <= 10000,
                "orderCount must be between 3 and 10000");

        String brokerUrl = requiredEnv("BROKER_URL");
        String username = requiredEnv("ARTEMIS_USER");
        String password = requiredEnv("ARTEMIS_PASSWORD");

        String queueName = "orders." + runId;
        String transientOrderId = orderId(1);
        String poisonOrderId = orderId(Math.max(2, orderCount / 2));

        CountDownLatch consumersReady =
                new CountDownLatch(consumerCount);
        CountDownLatch successfulOrders =
                new CountDownLatch(orderCount - 1);

        AtomicBoolean running = new AtomicBoolean(true);
        AtomicReference<Throwable> fatalFailure =
                new AtomicReference<>();

        Map<String, AtomicInteger> processedByWorker =
                new ConcurrentHashMap<>();

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(
                        brokerUrl, username, password);

        ExecutorService workers =
                Executors.newFixedThreadPool(consumerCount);

        try {
            for (int i = 1; i <= consumerCount; i++) {
                String workerId = "consumer-" + i;
                workers.submit(new ConsumerWorker(
                        factory, queueName, runId, workerId,
                        transientOrderId, poisonOrderId,
                        consumersReady, successfulOrders,
                        running, fatalFailure, processedByWorker));
            }

            require(consumersReady.await(20, TimeUnit.SECONDS),
                    "Consumers did not become ready");
            throwIfFatal(fatalFailure);

            publishOrders(factory, queueName, runId, orderCount,
                    transientOrderId, poisonOrderId);

            long deadline = System.nanoTime()
                    + TimeUnit.SECONDS.toNanos(90);

            while (successfulOrders.getCount() > 0
                    && System.nanoTime() < deadline) {
                throwIfFatal(fatalFailure);
                successfulOrders.await(250, TimeUnit.MILLISECONDS);
            }

            throwIfFatal(fatalFailure);
            require(successfulOrders.getCount() == 0,
                    "Timed out waiting for successful orders");

            DeadLetterInfo deadLetter =
                    browseDeadLetter(factory, runId, 20_000);

            require(poisonOrderId.equals(deadLetter.orderId()),
                    "Unexpected DLQ order: " + deadLetter.orderId());

            System.out.println();
            System.out.println("=== RUN RESULT ===");
            System.out.println("runId=" + runId);
            System.out.println("queue=" + queueName);
            System.out.println("consumers=" + consumerCount);
            System.out.println("published=" + orderCount);
            System.out.println("businessCompleted=" + (orderCount - 1));
            System.out.println("transientRetryOrder=" + transientOrderId);
            System.out.println("deadLetteredOrder=" + deadLetter.orderId());
            System.out.println("deadLetterEventId=" + deadLetter.eventId());

            processedByWorker.forEach((worker, count) ->
                    System.out.println(worker + " completed="
                            + count.get()));

        } finally {
            running.set(false);
            workers.shutdown();

            if (!workers.awaitTermination(10, TimeUnit.SECONDS)) {
                workers.shutdownNow();
                workers.awaitTermination(10, TimeUnit.SECONDS);
            }

            factory.close();
        }
    }

    private static void publishOrders(
            ActiveMQConnectionFactory factory,
            String queueName,
            String runId,
            int orderCount,
            String transientOrderId,
            String poisonOrderId) throws Exception {

        try (JMSContext context =
                     factory.createContext(Session.SESSION_TRANSACTED)) {

            Queue queue = context.createQueue(queueName);
            JMSProducer producer = context.createProducer()
                    .setDeliveryMode(DeliveryMode.PERSISTENT);

            try {
                for (int number = 1; number <= orderCount; number++) {
                    String id = orderId(number);
                    long amountMinor = 125_000L + number * 1_000L;
                    String eventId = runId + ":" + id + ":created:v1";

                    String body = "{"
                            + "\"orderId\":\"" + id + "\","
                            + "\"amountMinor\":" + amountMinor + ","
                            + "\"currency\":\"VND\""
                            + "}";

                    TextMessage message =
                            context.createTextMessage(body);
                    message.setStringProperty("runId", runId);
                    message.setStringProperty("eventId", eventId);
                    message.setStringProperty("orderId", id);
                    message.setLongProperty("amountMinor", amountMinor);

                    if (id.equals(transientOrderId)) {
                        message.setStringProperty(
                                "labScenario", "fail-once");
                    } else if (id.equals(poisonOrderId)) {
                        message.setStringProperty(
                                "labScenario", "always-fail");
                    } else {
                        message.setStringProperty(
                                "labScenario", "normal");
                    }

                    producer.send(queue, message);

                    if (number % PRODUCER_BATCH_SIZE == 0
                            || number == orderCount) {
                        context.commit();
                        System.out.println(
                                "PRODUCER_COMMIT throughOrder=" + id);
                    }
                }
            } catch (Exception failure) {
                try {
                    context.rollback();
                } catch (RuntimeException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }

    private static DeadLetterInfo browseDeadLetter(
            ActiveMQConnectionFactory factory,
            String runId,
            long timeoutMillis) throws Exception {

        try (JMSContext context = factory.createContext()) {
            Queue dlq = context.createQueue(DLQ_NAME);
            String selector = "runId = '" + runId + "'";
            QueueBrowser browser = context.createBrowser(dlq, selector);
            context.start();
            long deadline = System.nanoTime()
                    + TimeUnit.MILLISECONDS.toNanos(timeoutMillis);

            while (System.nanoTime() < deadline) {
                Enumeration<?> messages = browser.getEnumeration();
                if (messages.hasMoreElements()) {
                    Message message = (Message) messages.nextElement();
                    return new DeadLetterInfo(
                            message.getStringProperty("eventId"),
                            message.getStringProperty("orderId"),
                            message.getJMSMessageID());
                }
                Thread.sleep(250);
            }

            throw new IllegalStateException(
                    "No matching message arrived in DLQ");
        }
    }

    private static final class ConsumerWorker implements Runnable {

        private final ActiveMQConnectionFactory factory;
        private final String queueName;
        private final String runId;
        private final String workerId;
        private final String transientOrderId;
        private final String poisonOrderId;
        private final CountDownLatch ready;
        private final CountDownLatch successfulOrders;
        private final AtomicBoolean running;
        private final AtomicReference<Throwable> fatalFailure;
        private final Map<String, AtomicInteger> processedByWorker;

        private ConsumerWorker(
                ActiveMQConnectionFactory factory,
                String queueName,
                String runId,
                String workerId,
                String transientOrderId,
                String poisonOrderId,
                CountDownLatch ready,
                CountDownLatch successfulOrders,
                AtomicBoolean running,
                AtomicReference<Throwable> fatalFailure,
                Map<String, AtomicInteger> processedByWorker) {
            this.factory = factory;
            this.queueName = queueName;
            this.runId = runId;
            this.workerId = workerId;
            this.transientOrderId = transientOrderId;
            this.poisonOrderId = poisonOrderId;
            this.ready = ready;
            this.successfulOrders = successfulOrders;
            this.running = running;
            this.fatalFailure = fatalFailure;
            this.processedByWorker = processedByWorker;
        }

        @Override
        public void run() {
            try (JMSContext context =
                         factory.createContext(Session.SESSION_TRANSACTED)) {

                Queue queue = context.createQueue(queueName);
                JMSConsumer consumer = context.createConsumer(queue);
                context.start();
                ready.countDown();

                while (running.get()) {
                    Message message = consumer.receive(1000);
                    if (message == null) {
                        continue;
                    }

                    String eventId = message.getStringProperty("eventId");
                    String orderId = message.getStringProperty("orderId");
                    String messageRunId =
                            message.getStringProperty("runId");

                    int deliveryCount = message.propertyExists(
                            "JMSXDeliveryCount")
                            ? message.getIntProperty("JMSXDeliveryCount")
                            : 1;
                    boolean redelivered = message.getJMSRedelivered();

                    try {
                        require(runId.equals(messageRunId),
                                "runId mismatch");
                        require(eventId != null && !eventId.isBlank(),
                                "eventId is required");
                        require(orderId != null && !orderId.isBlank(),
                                "orderId is required");
                        require(message instanceof TextMessage,
                                "Expected TextMessage");

                        if (orderId.equals(transientOrderId)
                                && deliveryCount == 1) {
                            throw new IllegalStateException(
                                    "Injected transient failure on first delivery");
                        }
                        if (orderId.equals(poisonOrderId)) {
                            throw new IllegalStateException(
                                    "Injected permanent failure for DLQ test");
                        }

                        processOrder(
                                (TextMessage) message, orderId, eventId);

                        // ACK messages in the transacted session.
                        context.commit();

                        processedByWorker
                                .computeIfAbsent(workerId,
                                        ignored -> new AtomicInteger())
                                .incrementAndGet();
                        successfulOrders.countDown();

                        System.out.printf(
                                "COMMITTED worker=%s order=%s "
                                + "eventId=%s delivery=%d redelivered=%s%n",
                                workerId, orderId, eventId,
                                deliveryCount, redelivered);

                    } catch (Exception processingFailure) {
                        System.err.printf(
                                "ROLLBACK worker=%s order=%s "
                                + "delivery=%d redelivered=%s reason=%s%n",
                                workerId, orderId, deliveryCount,
                                redelivered,
                                processingFailure.getMessage());

                        try {
                            context.rollback();
                        } catch (RuntimeException rollbackFailure) {
                            rollbackFailure.addSuppressed(
                                    processingFailure);
                            throw rollbackFailure;
                        }
                    }
                }

            } catch (Throwable failure) {
                fatalFailure.compareAndSet(null, failure);
                running.set(false);
            } finally {
                ready.countDown();
            }
        }
    }

    private static void processOrder(
            TextMessage message,
            String orderId,
            String eventId) throws Exception {

        String body = message.getText();
        long amountMinor = message.getLongProperty("amountMinor");

        require(body != null && body.contains(
                        "\"orderId\":\"" + orderId + "\""),
                "Payload orderId does not match property");
        require(amountMinor > 0, "Order amount must be positive");

        // Simulate validation, inventory reservation, and order recording.
        Thread.sleep(25);

        System.out.printf("PROCESSED order=%s amountMinor=%d eventId=%s%n",
                orderId, amountMinor, eventId);
    }

    private static String orderId(int number) {
        return String.format(Locale.ROOT, "ORD-%04d", number);
    }

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                    "Environment variable is required: " + name);
        }
        return value;
    }

    private static void throwIfFatal(
            AtomicReference<Throwable> fatalFailure) {
        Throwable failure = fatalFailure.get();
        if (failure != null) {
            throw new IllegalStateException(
                    "A consumer worker stopped unexpectedly", failure);
        }
    }

    private static void require(boolean condition, String reason) {
        if (!condition) {
            throw new IllegalStateException(reason);
        }
    }

    private record DeadLetterInfo(
            String eventId,
            String orderId,
            String jmsMessageId) {
    }
}
```

### 5.1. Why Does Each Consumer Have Its Own Context?

A JMS `Session`/`JMSContext` is not an object to be shared arbitrarily across multiple threads. Each worker creates its own transacted `JMSContext` and `JMSConsumer`. The broker dispatches to independent workers without forcing the application to synchronize multiple threads on the same session.

The factory is shared to create contexts; the consumer connection/session is a private resource per worker. Each message is received and processed by a single consumer on that delivery. The broker does not guarantee an exact even split of messages across workers.

### 5.2. Why Does the Producer Commit in Batches?

The producer sends persistent messages within a transacted context. `send()` is not the commit boundary; `context.commit()` completes the current batch.

A batch size of 10 reduces the number of commit round trips. Changing the batch size affects throughput, commit wait latency, and the number of messages that can roll back together. When a commit fails due to a lost connection, the outcome can be indeterminate; production code must keep a stable event ID to safely reconcile/retry.

### 5.3. Why Does the Consumer Commit After Processing?

The consumer uses a transacted context. When processing succeeds, `context.commit()` confirms receipt and ACKs within the transaction. When processing fails, `context.rollback()` cancels the ACK so the broker can redeliver according to policy.

If DB processing completes but the JMS commit fails, the message may be redelivered. The lab simulates processing in memory and therefore does not prove the durability of business side effects. Production must use a transactional inbox/idempotency key when writing to a DB or calling external systems.

## 6. Running the Exercise

Set environment variables pointing to the broker:

```powershell
$env:BROKER_URL = "tcp://localhost:61616"
$env:ARTEMIS_USER = "labadmin"
$env:ARTEMIS_PASSWORD = "replace-with-a-local-lab-password"

mvn -q compile exec:java -Dexec.args="run-001 4 20"
```

On Bash:

```bash
export BROKER_URL="tcp://localhost:61616"
export ARTEMIS_USER="labadmin"
export ARTEMIS_PASSWORD="replace-with-a-local-lab-password"

mvn -q compile exec:java -Dexec.args="run-001 4 20"
```

Arguments:
- `run-001`: run ID; use only letters, digits, hyphens, and underscores.
- `4`: number of consumer workers.
- `20`: number of orders published.

The application creates queue `orders.run-001`. For the next run, use `run-002` to create a new queue. The DLQ uses the `runId` selector, so results are isolated from older DLQ messages.

## 7. Expected Results and How to Read Them

The output order may vary because the four consumers run concurrently. A typical output:

```text
PRODUCER_COMMIT throughOrder=ORD-0010
ROLLBACK worker=consumer-2 order=ORD-0001 delivery=1 redelivered=false reason=Injected transient failure on first delivery
COMMITTED worker=consumer-3 order=ORD-0002 delivery=1 redelivered=false
...
COMMITTED worker=consumer-1 order=ORD-0001 delivery=2 redelivered=true
ROLLBACK worker=consumer-4 order=ORD-0010 delivery=1 redelivered=false reason=Injected permanent failure for DLQ test
ROLLBACK worker=consumer-2 order=ORD-0010 delivery=2 redelivered=true reason=Injected permanent failure for DLQ test
ROLLBACK worker=consumer-3 order=ORD-0010 delivery=3 redelivered=true reason=Injected permanent failure for DLQ test

=== RUN RESULT ===
runId=run-001
queue=orders.run-001
consumers=4
published=20
businessCompleted=19
transientRetryOrder=ORD-0001
deadLetteredOrder=ORD-0010
deadLetterEventId=run-001:ORD-0010:created:v1
consumer-1 completed=...
consumer-2 completed=...
```

Log lines are interleaved depending on the scheduler, prefetch, and processing speed:

- `ORD-0001` rolls back on the first attempt, is redelivered with a higher delivery count, and finally commits successfully.
- `ORD-0010` fails on every processing attempt, rolls back three times, and then moves to the DLQ according to the broker configuration.
- 19 valid orders are committed; one poison order ends up in the DLQ.
- Each consumer may process a different count. This is not an error as long as the total business completion count is correct.

**Do not expect global processing order.** With multiple consumers, a later message may finish before an earlier one. If the business logic requires ordering by `orderId` or aggregate key, partition the queue/consumer by key or use controlled message grouping; do not rely on console log order.

## 8. Verifying in the Artemis Console/JMX

In the management console or management API, check:

| Target | What to Verify |
| --- | --- |
| `orders.run-001` | Address/queue created properly, routing type ANYCAST |
| Consumer connections | Four consumer registrations present during the run |
| Message count | Queue drops to 0 after messages complete or poison message moves |
| Delivering count | Messages currently delivered but not yet committed; may be non-zero while workers are processing |
| DLQ | Contains the poison message of `run-001` with `orderId=ORD-0010` |
| Redelivery | Logs show increasing delivery count and `JMSRedelivered=true` after rollback |
| Persistent store | Persistent messages are stored in the broker journal; do not confuse memory-only sends with durability |

Queue depth can temporarily be 0 while messages are delivering/prefetched. Cross-check message count, delivering count, and consumer logs; do not look at only a single number.

## 9. Extended Experiments

### 9.1. Increasing the Consumer Count

Run separate iterations with 2, 4, and 8 consumers; keep order count, payload, and broker configuration the same. Record total processing time for all orders, orders per worker, queue depth, delivering count, broker/consumer CPU, and rollback/redelivery rate.

Throughput does not necessarily scale linearly. Consumers can contend on CPU, disk, DB connection pools, or downstream API quotas. For small workloads, the overhead of creating extra connections/threads may outweigh the parallelism benefit.

### 9.2. Changing the Producer Batch Size

Try batch sizes of 1, 10, 50, and 100. Observe the number of producer commits, send/commit latency, queue backlog, and the number of messages rolled back when a transaction fails.

Larger batches reduce commit overhead but increase the number of messages inside a single transaction and the time the first message in a batch waits for commit. Do not choose a batch size based solely on producer throughput.

### 9.3. Increasing Consumer Processing Time

Replace `Thread.sleep(25)` with 100 ms or 500 ms. The producer may send faster than consumers complete, causing the backlog to grow. Measure ingress and ACK/dequeue rates; if the backlog grows continuously, scale workers or apply admission control on the producer.

### 9.4. Testing Redelivery and DLQ

- Let `ORD-0001` fail once and then succeed: verify rollback, delay, and the next delivery attempt.
- Let `ORD-0010` fail continuously: verify `JMSXDeliveryCount`, `JMSRedelivered`, and the DLQ.
- Change `max-delivery-attempts` in the lab, restart the broker, and confirm the behavior.
- Use a separate lab queue/DLQ; do not test poison messages on a production queue.

## 10. Migrating the Model to ActiveMQ Classic

The producer + competing consumers model remains the same: multiple consumers subscribe to the same queue and the broker dispatches each message to one worker. The main differences are the client API namespace, transport, and redelivery/DLQ configuration.

With ActiveMQ Classic, the `orders.<runId>` destination can be matched using a destination policy:

```xml
<destinationPolicy>
    <policyMap>
        <policyEntries>
            <policyEntry queue="orders.>"
                         producerFlowControl="true">
                <deadLetterStrategy>
                    <individualDeadLetterStrategy
                        queuePrefix="DLQ."
                        useQueueForQueueMessages="true"/>
                </deadLetterStrategy>
            </policyEntry>
        </policyEntries>
    </policyMap>
</destinationPolicy>
```

With the individual dead-letter strategy, messages from `orders.run-001` are moved to the corresponding prefixed DLQ queue, such as `DLQ.orders.run-001`. Observe the exact DLQ destination created by the policy.

Example Classic client configuration:

```java
import org.apache.activemq.ActiveMQConnectionFactory;
import org.apache.activemq.RedeliveryPolicy;

ActiveMQConnectionFactory factory =
        new ActiveMQConnectionFactory(
                "tcp://localhost:61616");

RedeliveryPolicy policy = factory.getRedeliveryPolicy();
policy.setInitialRedeliveryDelay(1000);
policy.setUseExponentialBackOff(true);
policy.setBackOffMultiplier(2.0);
policy.setMaximumRedeliveryDelay(5000);
policy.setMaximumRedeliveries(3);
```

Classic redelivery policy is typically configured on the client connection factory; the broker uses a poison ACK/DLQ strategy to isolate messages exceeding the redelivery limit. Test the actual delivery count on the exact Classic version and client namespace in use.

With Classic 5.x, the source uses `javax.jms` and artifact `org.apache.activemq:activemq-client` matching a broker-compatible version. When using a Classic release with the Jakarta API, choose the artifact/namespace for that release. Do not copy Artemis `jakarta.jms` imports into a Classic 5.x project.

## 11. Upgrading the Lab to Database-Safe Order Processing

The lab only simulates `processOrder()` with sleep and logging. If replaced with a DB update, a failure window appears:

1. The consumer writes the order to the DB and commits.
2. The process crashes before the JMS transaction commits.
3. The broker redelivers the message.
4. The consumer runs again and may write the order a second time.

The solution is a transactional inbox:

```sql
CREATE TABLE processed_order_event (
    consumer_name varchar(120) NOT NULL,
    event_id varchar(200) NOT NULL,
    processed_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
```

Within a single DB transaction:
- Insert `(consumer_name, event_id)`.
- If it is a new insert, apply the order changes in the same transaction.
- If the unique key already exists, skip the side effect because the event has already been processed.
- Commit the DB.
- Then commit the JMS transaction to ACK.

If the JMS commit fails after the DB commit, the next redelivery hits the unique key and does not update the order a second time. HTTP/payment side effects must have their own idempotency keys; a JDBC inbox does not automatically roll back an HTTP request.

A real producer should also write the order and the outbox event in the same DB transaction. An outbox publisher may resend an event if the broker received it but the publisher crashed before marking the row published; the consumer inbox handles that duplicate send safely.

## 12. Design Rules for Running Multiple Consumers in Production

- **One consumer context/session per worker thread.** Do not share a JMS session across threads.
- **Keep handlers idempotent.** Reconnects, rollbacks, consumer crashes, or lost ACKs can cause redeliveries.
- **Define clear transaction boundaries.** Producers commit in batches; consumers commit after business work; DB work needs an inbox or XA when resource coordination is genuinely required.
- **Bound retries.** Use backoff, maximum delivery attempts, and a DLQ. Do not retry a poison message infinitely.
- **Monitor backlog and in-flight counts.** Low queue depth does not mean no messages are currently delivering.
- **Do not assume even distribution.** Prefetch, dispatch, processing speed, and consumer subscription timing affect distribution.
- **Do not assume global FIFO.** Multiple workers do not finish in receive order; use key-based partitioning/grouping when ordering within a key scope is required.
- **Manage the DLQ like an operational queue.** Have an owner, alerts, retention, auditing, root-cause classification, and a replay procedure.
- **Use persistent delivery for order events.** Persistent delivery protects messages according to the broker's durability configuration; it does not replace backups/HA and does not cover DB side effects.
- **Set resource limits.** Producer flow control, address memory/page limits, and disk headroom must be sufficient so backlogs do not fill the broker.

## 13. Acceptance Matrix

| ID | Test | PASS Criteria |
| --- | --- | --- |
| H1 | One producer sends 20 persistent orders | Producer commits all 20 messages |
| H2 | Two or more consumers on the same queue | Multiple workers receive and process messages; each delivery belongs to one worker |
| H3 | Consumer processes successfully | Successful latch decrements only after JMS commit |
| H4 | One transient failure on first attempt | Rollback, redelivery count increases, subsequent attempt commits successfully |
| H5 | One poison order | After delivery limit, message appears in DLQ |
| H6 | New Run ID | Queue name and DLQ selector isolate runs from one another |
| H7 | Increase consumer count | No message loss; throughput and distribution are measured rather than assumed |
| H8 | Consumer stops while processing | Uncommitted messages are redelivered when consumer/broker recovers |
| H9 | DB updates then JMS ACK fails | Inbox prevents duplicate DB side effects |
| H10 | Broker restart | Pending persistent messages are recovered per store/config |
| H11 | Queue at end of run | Distinguish pending, delivering, completed, and dead-lettered |
| H12 | Classic variant | Client namespace, redelivery policy, and individual DLQ verified for the version |

## 14. Self-Check Questions

1. How does a queue with multiple competing consumers differ from a topic with multiple subscribers?
2. Why does each worker need its own `JMSContext`/session?
3. How does `send()` differ from producer transaction `commit()`?
4. What behavior does a consumer rollback trigger on the broker?
5. What do `JMSRedelivered` and `JMSXDeliveryCount` help diagnose?
6. Why does a poison message need delivery attempt limits and a DLQ?
7. Why can't you expect messages to be split evenly among four consumers?
8. Why do multiple consumers not guarantee global processing order?
9. If the DB commit succeeds but the JMS ACK has not committed, what happens?
10. How does a transactional inbox prevent duplicate DB side effects?
11. How does Artemis `dead-letter-address` link the main queue to the DLQ?
12. When migrating to Classic 5.x, why must the namespace change from `jakarta.jms` to `javax.jms`?

**Hints:** (1) a queue dispatches work to one consumer per delivery, while a topic fans out per subscription; (2) sessions/contexts are not thread-safe; (3) send belongs to the transaction, while commit confirms the batch; (4) an un-ACKed delivery is redelivered; (5) identifying redelivery attempts; (6) preventing infinite retries; (7) prefetch, timing, and processing time vary; (8) workers run concurrently; (9) redelivery may occur; (10) unique event key and DB transaction; (11) messages exceeding delivery attempts are routed to the dead-letter address; (12) different API namespace/client generation.

## 15. References

- [Apache ActiveMQ Artemis — Getting Started](https://artemis.apache.org/components/artemis/documentation/latest/using-server.html): creating a broker instance, running the server, and connecting clients.
- [Apache ActiveMQ Artemis — JMS](https://artemis.apache.org/components/artemis/documentation/latest/using-jms.html): JMS queues, producers, consumers, and the Jakarta client.
- [Apache ActiveMQ Artemis — Address Model](https://artemis.apache.org/components/artemis/documentation/latest/address-model.html): addresses, ANYCAST, MULTICAST, and queue routing.
- [Apache ActiveMQ Artemis — Message Redelivery and Undelivered Messages](https://artemis.apache.org/components/artemis/documentation/latest/undelivered-messages.html): delivery attempts, delayed redelivery, and dead-letter addresses.
- [Apache ActiveMQ Classic — Message Redelivery and DLQ Handling](https://activemq.apache.org/components/classic/documentation/message-redelivery-and-dlq-handling): rollback, redelivery policy, and DLQ.
- [Apache ActiveMQ Classic — Per Destination Policies](https://activemq.apache.org/components/classic/documentation/per-destination-policies): queue-specific policies, flow control, and dead-letter strategies.
- [Jakarta Messaging Specification](https://jakarta.ee/specifications/messaging/): transactions, acknowledgments, message properties, and consumer semantics.

> **Expected Outcome:** The producer commits 20 persistent order events; multiple consumers on the same queue share the processing; the transiently failing order is redelivered and completed; the poison order is moved to the DLQ after the delivery limit. The exercise demonstrates how queues scale workers, how transactions control ACKs, and why production order systems still need idempotency/inbox/outbox for business side effects.
