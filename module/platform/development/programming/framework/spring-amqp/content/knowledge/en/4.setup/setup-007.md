# Observing Message Flows with RabbitMQ Management

When a Spring AMQP application sends a message successfully yet the receiving side sees no data, the first question is usually: **did the message reach RabbitMQ, which queue did it enter, is it waiting to be processed, or has a consumer already picked it up?** RabbitMQ Management provides a web interface and HTTP API to observe the broker, exchanges, queues, bindings, connections, channels, consumers, and message metrics. It is an essential tool when learning and operating asynchronous systems built with **RabbitTemplate**, **@RabbitListener**, and RabbitMQ.

This lesson sets up a small lab, then traces a single message across its entire path: **producer → exchange → binding → queue → consumer → acknowledgement (ack)**. At the same time, you will learn how to spot messages that are backed up, processed slowly, unroutable, or at risk of being redelivered.

## 1. Objectives

After this lesson, you will be able to:

- Start RabbitMQ with Management enabled and access the admin interface.
- Locate exchanges, queues, bindings, connections, channels, and consumers in the UI.
- Observe three key metrics: **Ready**, **Unacked**, and **Total**.
- Distinguish publish, deliver, acknowledge, and the business outcome of a Spring AMQP listener.
- Verify several scenarios: no consumer, slow consumer, and wrong routing key.
- Read early diagnostic signals for retries, dead-lettering, configuration errors, and system monitoring.

## 2. What Does RabbitMQ Management See?

RabbitMQ exposes two different communication interfaces:

- **AMQP**, typically on port **5672**, used by applications to send and receive messages. **RabbitTemplate** and **@RabbitListener** use this connection.
- **Management**, typically over **HTTP 15672**, used by operators to inspect state, create/check resources, run test actions, and query metrics via HTTP API.

The Management UI **does not replace consumers** and is **not an audit log storing every message that has ever passed through the broker**. Once a message is acknowledged by a consumer and removed from the queue, you usually cannot open Management to read that message's contents again. Charts reflect operational metrics at a point in time or sampling window, not complete audit evidence for every business event.

~~~mermaid
flowchart LR
    P["Spring Boot Producer<br/>RabbitTemplate"] -->|"publish: demo.created"| X["Direct exchange<br/>demo.events"]
    X -->|"binding: demo.created"| Q["Queue<br/>demo.audit"]
    Q -->|"deliver"| C["Spring Boot Consumer<br/>@RabbitListener"]
    C -.->|"ack after processing succeeds"| Q
    M["RabbitMQ Management<br/>HTTP :15672"] -.->|"observe exchange / routing"| X
    M -.->|"Ready / Unacked / Total"| Q
    M -.->|"connection / consumer"| C
~~~

Normally, a message is published by a producer to an **exchange** along with a **routing key**. The exchange checks **bindings** to route the message to matching queues. Consumers receive from queues and send acks per configuration. In the diagram, dashed lines represent observation or acks; Management does not sit in the actual AMQP data path.

## 3. Preparing the Environment

### 3.1. Running RabbitMQ Management with Docker

You need Docker running and an environment capable of running a Spring Boot application. The following command uses the RabbitMQ image bundled with Management and exposes both ports only to the local machine:

~~~bash
docker run -d --name rabbitmq-ui-lab -p 127.0.0.1:5672:5672 -p 127.0.0.1:15672:15672 -e RABBITMQ_DEFAULT_USER=lab -e RABBITMQ_DEFAULT_PASS=lab123456 rabbitmq:4-management
~~~

Inspect the container:

~~~bash
docker ps
docker logs rabbitmq-ui-lab
~~~

Visit **http://localhost:15672** and log in with **lab / lab123456**. This is only a sample account on a learning machine. In real deployments, use secure credentials, restrict permissions, configure HTTPS/reverse proxy properly, and never expose the management interface publicly on the Internet.

| Component | Local address | Purpose |
|---|---|---|
| AMQP broker | localhost:5672 | Spring AMQP connects to publish/consume |
| Management UI | http://localhost:15672 | Browser UI to observe and manage RabbitMQ |
| Spring Boot demo | http://localhost:8080 | HTTP endpoint to trigger a test publish |

If you already have another RabbitMQ broker, you can use that environment provided the **Management plugin** is enabled, the account has appropriate permissions, and the ports are properly reachable. Creating a new container is not mandatory.

### 3.2. Configuring the Spring Boot application

In your existing Spring Boot project, add the AMQP and Web starters. With Maven, the two corresponding dependencies are:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-amqp</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
</dependencies>
~~~

Place the following configuration in the application's **src/main/resources/application.yml**:

~~~yaml
server:
  port: 8080

spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: lab
    password: lab123456
    listener:
      simple:
        acknowledge-mode: auto
        concurrency: 1
        max-concurrency: 1
        prefetch: 1
~~~

In this example, each listener container processes at most one unacknowledged message per consumer because **prefetch = 1**. With **acknowledge-mode: auto**, the Spring AMQP listener container normally acks **after the listener method completes successfully**. This is a Spring AMQP mode, not RabbitMQ's immediate auto-ack upon delivery. If the method throws an exception, how it is rejected, requeued, or retried depends on configuration.

### 3.3. Declaring the exchange, queue, and binding

Place the Java classes below in a package scanned by Spring Boot. This example uses a **direct exchange**, which is well-suited for observing exact routing-key matching.

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class DemoRabbitTopology {

    @Bean
    DirectExchange demoExchange() {
        return new DirectExchange("demo.events", true, false);
    }

    @Bean
    Queue demoQueue() {
        return QueueBuilder.durable("demo.audit").build();
    }

    @Bean
    Binding demoBinding(Queue demoQueue, DirectExchange demoExchange) {
        return BindingBuilder.bind(demoQueue)
                .to(demoExchange)
                .with("demo.created");
    }
}
~~~

Spring AMQP can automatically declare these beans on the broker via **RabbitAdmin** when the application connects. The queue and exchange in the example are declared **durable** so they remain after the application stops. Note that queue durability alone does not guarantee every message is persisted safely; in practice you also need message persistence policies, publisher confirms, and proper broker configuration.

### 3.4. Creating a producer to publish messages

Create an HTTP endpoint to trigger **RabbitTemplate**. The body here is a simple string to avoid having to configure a JSON converter:

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/lab")
public class DemoPublishController {
    private final RabbitTemplate rabbitTemplate;

    public DemoPublishController(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    @PostMapping("/publish")
    public ResponseEntity<String> publish(
            @RequestParam(defaultValue = "hello") String body) {
        rabbitTemplate.convertAndSend("demo.events", "demo.created", body);
        return ResponseEntity.accepted()
                .body("Called RabbitTemplate to publish: " + body);
    }
}
~~~

**Note:** the HTTP **202** response from this sample endpoint only states that the send method was called without throwing an error at that moment; it **does not confirm the consumer processed it successfully**, and calling **convertAndSend** alone does not replace publisher confirms or publisher returns.

### 3.5. Creating an intentionally slow consumer

The listener sleeps for 5 seconds so you have time to see the **Unacked** state in the UI:

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class DemoMessageListener {
    private static final Logger log =
            LoggerFactory.getLogger(DemoMessageListener.class);

    @RabbitListener(queues = "demo.audit")
    public void receive(String body) throws InterruptedException {
        log.info("START handling message: {}", body);
        Thread.sleep(5_000); // Only for observation in this lab.
        log.info("DONE handling message: {}", body);
    }
}
~~~

Do not use **Thread.sleep** as a way to slow down processing in real applications. This snippet deliberately introduces a delay for illustration: while the listener is processing, the message has been delivered to the consumer but not yet acked; only after the method finishes normally does the container send the ack.

Start Spring Boot using your project's normal run command (for example **mvnw spring-boot:run** with the Maven Wrapper). When the application connects to RabbitMQ, the topology configuration is declared and the listener starts receiving messages.

## 4. Exploring the RabbitMQ Management UI

Labels may vary slightly across Management versions; look for sections with the same functions:

| Area | What to observe? | How it is used in this lesson |
|---|---|---|
| **Overview** | Summary of connections, queues, messages, and throughput rates | Verify broker activity and inspect overall charts |
| **Connections** | TCP/AMQP connections to the broker | Verify the Spring Boot application is connected |
| **Channels** | AMQP channels over those connections | Observe publish/consumer activity and channel status |
| **Exchanges** | Exchanges, exchange types, bindings, manual test publish | Locate **demo.events** and inspect routing keys |
| **Queues and Streams** (or **Queues**) | Queues, message counts, consumers, rates, binding details | Locate **demo.audit** to trace messages |
| **Admin** | Users, permissions, vhosts, policies depending on permissions | Check permissions when access is refused |

Go to **Exchanges → demo.events** and verify the exchange type is **direct**; the bindings section should show the route from **demo.events** to queue **demo.audit** with routing key **demo.created**.

Go to **Queues and Streams → demo.audit**. While the application is running and no message has been published yet, you will typically see **Ready = 0**, **Unacked = 0**, **Total = 0**, and **Consumers = 1**. If another application or consumer is sharing the same queue, the numbers may differ.

## 5. Practice 1 — Tracing a Message While the Consumer Is Active

Keep both RabbitMQ and Spring Boot running. From your terminal, call the endpoint:

~~~bash
curl -X POST "http://localhost:8080/lab/publish?body=first-message"
~~~

On Windows PowerShell, you can use **curl.exe** instead of **curl** if your machine aliases **curl** to PowerShell's own cmdlet.

Switch to **Queues and Streams → demo.audit** and observe:

1. The message is published to **demo.events** with key **demo.created**.
2. The matching binding places the message into **demo.audit**.
3. The listener receives the message; the logs print **START handling message**.
4. During the 5-second processing window, the message **may appear under Unacked = 1** and is no longer in Ready.
5. When the logs print **DONE handling message** and Spring AMQP acks, the message leaves the queue; **Ready**, **Unacked**, and **Total** return to 0.

Click refresh if needed. Management samples periodically, so for fast-processed messages or slower UI refresh intervals you might not see every intermediate state. **Not seeing Unacked = 1 is not enough to conclude the listener is inactive.** Always cross-check logs and metrics.

### Understanding the three counters accurately

| Queue metric | Meaning | Does NOT mean |
|---|---|---|
| **Ready** | Messages waiting to be delivered to a consumer | Total messages ever published |
| **Unacked** | Messages delivered while the broker awaits acknowledgement | Consumer completed business processing |
| **Total** | Total messages currently in the Ready and Unacked groups | Historical total of messages in the system |
| **Consumers** | Number of consumers currently registered on the queue | Number of message copies or successful deliveries |

In a single queue snapshot, normally **Total = Ready + Unacked**; on overview charts and closely spaced refreshes, temporary discrepancies can occur due to sampling timing.

## 6. Practice 2 — Consumer Stopped, Messages Queued

To observe a backlog, first **stop the Spring Boot application**, while **keeping the RabbitMQ container running**. Because the queue and exchange were declared durable, they remain on the broker after the application stops under normal conditions.

Go to **Exchanges → demo.events**. Find the **Publish message** section and enter:

- **Routing key:** demo.created
- **Payload:** hello-from-management-1
- **Payload encoding/properties:** keep defaults for this lab unless otherwise specified.

Click **Publish message**. Repeat with **hello-from-management-2** and **hello-from-management-3**. Some UI versions display a notice saying the message was published or routed, but do not rely on that notice alone; open the queue to verify.

In **Queues and Streams → demo.audit**, for a lab environment with a single producer and a single receiving queue, expect:

| Point in time | Ready | Unacked | Consumers | Interpretation |
|---|---:|---:|---:|---|
| After stopping the app, before sending | 0 | 0 | 0 | Queue empty, no consumers |
| After publishing 3 messages from the UI | 3 | 0 | 0 | Three messages waiting for delivery |
| Restart app, one message being processed | Around 2 | Around 1 | 1 | Prefetch = 1; consumer processes with delay |
| After all three messages are processed and acked | 0 | 0 | 1 | Queue has no remaining waiting or unacked messages |

These values are **expectations in a clean lab**, not fixed figures at every snapshot. When restarting the application, the listener receives the three messages one by one; check the **START/DONE** logs to verify actual processing order. If a listener fails before acking, the message may be redelivered instead of disappearing from the queue.

This experiment shows that RabbitMQ can **decouple when a producer emits a message from when a consumer processes it**. Still, the broker has memory, disk, throughput, and configuration limits; unbounded queue growth is not a safe design.

## 7. Practice 3 — Where Does a Message Go with a Wrong Routing Key?

Keep the **demo.audit** queue and existing binding. In **Exchanges → demo.events → Publish message**, try:

- **Routing key:** demo.unknown
- **Payload:** wrong-routing-key

Because **demo.events** is a direct exchange and the current binding only matches **demo.created**, a message with key **demo.unknown** is **not routed to demo.audit**. Without another matching binding or alternate exchange, RabbitMQ can drop unroutable messages. Compare **Ready/Unacked** on the queue before and after the operation; they should not increase simply from a message with the wrong key.

This explains why **publishing without errors** still does not prove the destination queue received the message. When building reliable producers, consider:

- **Publisher confirms:** the broker reports publication confirmation at the broker level; this is not consumer confirmation.
- **Mandatory flag and publisher returns:** lets the application detect unroutable messages when appropriate.
- **Correct bindings/routing keys:** verify exchange type, queue name, routing key, and vhost whenever messages do not arrive.

Management helps you observe and diagnose, but automated handling of failed publishes or unroutable messages must be designed on the application side.

## 8. Observing Rates and Processing State

Beyond point-in-time message counts, queues and the Overview page also provide **message rates**. Some signals you may encounter:

| Signal | Interpretation when observed | What to check |
|---|---|---|
| **Publish** | Rate at which messages are published | Is traffic reaching the exchange/broker from producers? |
| **Deliver / Get** | Rate at which messages are delivered or fetched from the queue | Are consumers actively receiving messages? |
| **Ack** | Rate at which messages are acknowledged by consumers | Are listeners keeping up with processing and acking? |
| **Ready rising continuously** | Waiting backlog is growing | Too few consumers, consumers too slow, or publish rate too high |
| **High Unacked over time** | Messages delivered but not acked | Slow work, blocked threads, large prefetch, listener/connection issues |
| **Consumers = 0** | Queue has no registered consumers | App stopped, listener not initialized, wrong queue/vhost |

**A high publish rate does not mean business processing succeeded.** Conversely, **Ready = 0** does not prove every message was processed properly either: messages could still be Unacked, acked by a consumer before business state was saved properly, routed to another queue, or dropped by policy.

Management metrics are typically **sampled/aggregated**, so they may lag, appear smoothed, or be absent if statistics collection is disabled. When measuring systems over the long term, export metrics to a proper monitoring stack such as the RabbitMQ Prometheus plugin paired with dashboards and alerts.

## 9. When Errors Occur, Where Should You Look First?

| Symptom | Quick check in Management | Likely things to investigate |
|---|---|---|
| Spring Boot cannot connect | App missing in **Connections**; check broker and vhost | Wrong host/port, username/password, permissions, TLS, broker not ready |
| Producer says sent, but queue count does not rise | **Exchanges → bindings**; check exchange/routing key/vhost | Unroutable, different queue, consumer draining too fast, message dropped |
| **Ready** rises, **Consumers = 0** | **Queues and Streams → demo.audit** | Listener not running, wrong queue/vhost name, subscription not created |
| **Ready** rises, **Consumers > 0** | Check **Deliver/ack rates**, logs, and consumer capacity | Consumer slower than producer, repeated error loop, concurrency/prefetch limits |
| **Unacked** rises or stays stuck | Queue details, channel/connection, listener logs | Listener hung, long processing, missing ack, resource bottleneck |
| Message keeps returning to queue | Ready/unacked state, retry/requeue logs | Consumer exceptions, repeated nack/requeue, missing retry limit |
| Messages appear in DLQ | Check target dead-letter queue, bindings, and error headers if present | Retries exhausted, rejected without requeue, TTL, queue limits, or dead-letter policy |

Some notes when analyzing:

1. **Do not infer business outcomes from acks.** An ack tells the broker the message consumption was confirmed; whether database updates, external API calls, and transactions succeeded as required needs separate evidence.
2. **Do not infer history from the current queue.** Acked messages leave the queue; Management does not store the full payload of every message that passed through.
3. **Be careful with Get messages.** Manually fetching messages in the UI offers different acknowledgment/requeue modes. This action can **alter message state**; if you only want to observe traffic, rely on counters, rates, and logs.
4. **Pay attention to vhost names.** Exchanges and queues belong to a specific vhost. Two queues with the same name in two different vhosts are two distinct resources.

## 10. Connecting to Retries, Dead-Lettering, and Transactions

In Spring AMQP, when a listener fails, options such as in-application retries, reject, requeue, dead-lettering, or compensating actions decide the message's path. Management can show you **whether a message is still in the main queue or has moved to a DLQ**, but it cannot know the full root cause on its own unless the application logs complete context and metadata.

A reliable processing flow typically combines:

- **Producer:** log event IDs and correlation IDs; track publisher confirms/returns; consider a **transactional outbox** when synchronizing DB writes with event publishing.
- **Broker:** correct exchanges, queues, and bindings; appropriate durability and storage policies; clear dead-letter policies and resource limits.
- **Consumer:** idempotency to avoid duplicate processing; timely acks; bounded retries and useful error reason logging.
- **Observability:** Ready/Unacked/Consumers metrics, backlog over time, processing latency, DLQ message counts, and logs carrying event IDs to correlate stages.

For example, when an inventory-reservation consumer fails midway, the broker may redeliver the unacked message. Without **idempotency**, the same order risks being processed multiple times. If a message cannot be processed, retry and DLQ policies isolate failures for investigation; seeing an empty queue alone is not enough to conclude the workflow succeeded.

## 11. Extension Exercises

**Exercise A — Vary consumption speed.** Increase the listener delay from 5 to 10 seconds, send 10 messages, and watch **Ready** gradually decrease alongside **Unacked** with **prefetch = 1**. Record the approximate time to drain the queue.

**Exercise B — Two consumers sharing one queue.** Run a second valid consumer instance connecting to the same vhost/queue (avoiding HTTP port conflicts between instances). Watch **Consumers** change and observe messages distributed across consumers rather than each consumer receiving every copy. Do not assume load distribution is always strictly equal.

**Exercise C — Multiple queues receiving the same event.** Create an additional queue **demo.notifications** with binding **demo.created** on the same **demo.events** exchange. Publish one message and observe that **both queues** can receive their own copy, because the exchange routes to each matching binding.

**Exercise D — Failing consumer.** Have the listener intentionally throw an exception and compare queue states once retry/requeue/DLQ are configured. Document the active configuration, because default behavior is no substitute for a safe retry policy.

## 12. Self-Check

**Question 1.** Ready = 8, Unacked = 2, Consumers = 1. What can you tell?

> There are 8 messages waiting for delivery, 2 messages delivered but not yet acked, and 1 consumer registered on the queue. The total number of messages in the queue across both states is around 10 at the time of observation. You cannot yet confirm whether the 2 messages finished business processing successfully.

**Question 2.** An endpoint calling RabbitTemplate returns HTTP 202, yet the target queue count does not increase. What are the possibilities?

> Mismatched routing key/binding, wrong exchange or vhost, a consumer consumed the message very quickly, the message went to a different queue, or the publication was not confirmed as expected. Cross-check exchanges, bindings, queues, and publisher confirms/returns.

**Question 3.** Does RabbitMQ Management let you view the full contents of all messages processed yesterday?

> No. It is an admin interface and operational metrics dashboard. Acked messages are typically removed from the queue. To look up history, design proper logging, tracing, or event-storage systems.

**Question 4.** Why do you need to watch both Ready and Unacked?

> Ready shows messages waiting to be delivered; Unacked shows messages awaiting consumer confirmation. Looking only at Ready can miss consumers that are processing too slowly or failing to ack.

## 13. Key Takeaways

- **Exchanges and Bindings** help verify whether messages have a valid route into the right queue; **Queues and Streams** show messages waiting or delivered but unacked.
- **Ready, Unacked, Total, Consumers** are fundamental metrics for diagnosing RabbitMQ traffic. Combine them with publish/deliver/ack rates and application logs to understand what is really happening.
- **RabbitTemplate sends messages**, **@RabbitListener processes them**, and **RabbitMQ Management observes broker state**. Publishing, consumer ack, and business completion are **three separate milestones**.
- Management is invaluable in labs and troubleshooting. Real-world reliability also requires publisher confirms/returns, bounded retries, DLQs, idempotency, appropriate transactions, and long-term monitoring.
