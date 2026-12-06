# Multi-stage processing flows and passing messages between queues

## 1. The problem: a request passing through multiple services

In an ordering system, a request may have to go through **order validation → inventory reservation → workflow finalization**. Each step has its own processing time, failure modes, and scaling needs. Combining everything into one long synchronous RPC forces the client to wait, propagates failures easily, and makes it hard to resume from completed steps when one service is interrupted.

An alternative is a **multi-stage message workflow over RabbitMQ**. Each stage consumes messages from its own queue, executes business logic, and publishes a new message to trigger the next stage. Independent services can scale consumers, retry, or route failed work to a dead-letter queue (DLQ) without keeping an RPC connection open across the entire workflow.

This lesson belongs to the **RPC and integration patterns** chapter of module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`, aiming to build asynchronous messaging systems with RabbitMQ; understand exchanges, queues, bindings, routing, and messaging via Java or Spring AMQP; and practice publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limiting, security, and cluster operations.

After this lesson, you will be able to:

1. Explain how a worker **forwards work to another stage** by publishing a new message rather than assuming RabbitMQ moves messages from one queue to another automatically.
2. Design exchange, queue, and binding topology for a three-step independent pipeline.
3. Propagate `workflowId`, `eventId`, `causationId`, schema version, and metadata to trace a request across stages.
4. Write a Spring Boot/Spring AMQP example with three `@RabbitListener` handlers, each publishing a message that triggers the next step.
5. Spot the reliability gap when **publishing the next step and ACKing the current step**, and choose outbox, idempotency, publisher confirms, or compensation appropriately.
6. Design retries/DLX and load limits to prevent infinite loops, lost messages, or duplicate processing.

## 2. A queue does not automatically push messages to another queue

RabbitMQ routes messages **from an exchange to queues** using bindings and routing keys. When a consumer reads a message from queue A, RabbitMQ does not implicitly know the next stage is queue B. **The application itself** must evaluate the processing outcome and publish a follow-up message to the appropriate exchange and routing key.

```mermaid
flowchart LR
    IN[API / Order Service] -->|workflow.validate| X{{Direct exchange<br/>workflow.steps.x}}
    X -->|workflow.validate| V[(workflow.validate.q)]
    X -->|workflow.reserve| R[(workflow.reserve.q)]
    X -->|workflow.finalize| F[(workflow.finalize.q)]
    V --> WV[Validation worker]
    WV -->|publish workflow.reserve| X
    R --> WR[Reservation worker]
    WR -->|publish workflow.finalize| X
    F --> WF[Finalization worker]
    WF --> DONE[(Workflow completed)]
```

The diagram shows three **deliveries across three queues**; the worker at each step receives its step's delivery and creates a **new** message for the next step. There is no single delivery tag shared across the whole pipeline.

| Concept | RabbitMQ or application? | Purpose |
| --- | --- | --- |
| `Exchange`, `queue`, `binding`, `routingKey` | Broker and topology contract | Selects which queue receives each step's messages. |
| `basicAck` or listener container ACK | Consumer confirming to broker | Completes **the delivery on the current queue**; does not confirm the entire workflow. |
| `RabbitTemplate.convertAndSend(...)` | Spring AMQP application | Emits a new message to trigger another step. |
| `workflowId`, `stage`, `eventId` | Application contract | Correlates messages belonging to one workflow and identifies the stage to process. |
| Publisher confirms | Broker → publisher | Confirms publish at the broker level; does not prove the next worker finished. |
| DLX/DLQ | Broker | Moves failed messages out of the active queue per policy. |

**Key takeaway:** The chapter title includes "RPC," yet a multi-stage pipeline **is not necessarily RPC**. If the caller does not need an immediate result, return a `workflowId` or `jobId` and provide a status endpoint or emit a completion event. Use request-reply with `replyTo`/`correlationId` only when the caller genuinely needs a response within a clear deadline.

## 3. Two common coordination styles

### 3.1. Choreography: each step emits the next event

Each worker knows its completion condition and publishes an event for the subsequent step. For example:

```text
OrderSubmitted -> OrderValidated -> InventoryReserved -> WorkflowCompleted
```

The advantage is low dependency on a central coordinator. The drawback is **distributed workflow logic**: with 10 stages, branching, retries, or compensations, it is very hard to see from one place where a workflow stands and who owns completion.

### 3.2. Orchestration: a coordinator decides the next step

A coordinator service maintains workflow state, sends commands to queues, waits for outcome events, and decides the next step or compensating action. This fits workflows with complex states, timeouts, and branching, though the coordinator must be reliable and its state durably stored.

| Criterion | Choreography | Orchestration |
| --- | --- | --- |
| Who chooses the next step? | Worker after handling an event. | Coordinator / state machine. |
| Global state | Must be aggregated from events/stores. | Usually lives in the coordinator's state store. |
| Complexity when adding branches | Easy to create implicit coupling across events. | Clearer to express with an explicit state machine. |
| Compensation on step failure | Services coordinate via failure event contracts. | Coordinator actively issues compensation commands. |
| Bottleneck | Distributed logic, harder to trace. | Coordinator must scale and tolerate faults well. |

The hands-on example below uses **linear choreography** to clarify how messages pass between queues; the end of the lesson covers upgrading to orchestration or Sagas for multi-step transactions.

## 4. Data contract across stages

Do not pass only an `orderId` and rely on logs to guess which message belongs to which workflow. With retries, duplicate deliveries, concurrent orders, and rolling app versions, use a minimal envelope:

```json
{
  "workflowId": "wf-73a1",
  "orderId": "order-1001",
  "stage": "RESERVE",
  "eventId": "wf-73a1:RESERVE",
  "causationId": "wf-73a1:VALIDATE",
  "schemaVersion": 1
}
```

| Field | Meaning | Notes |
| --- | --- | --- |
| `workflowId` | Stable ID of the entire workflow. | Used for status lookup/tracing; unchanged across stages. |
| `orderId` | Business entity identifier. | Not necessarily unique across multiple workflows for one order. |
| `stage` | The step the current message requests. | Verified against queue/handler to avoid contract mismatches. |
| `eventId` | Logical ID **of this stage's message**. | Supports idempotency; re-emitting the same step must keep the same ID. |
| `causationId` | ID of the message that triggered the current step. | Builds causal chains for failure analysis. |
| `schemaVersion` | Payload structure version. | Supports backward compatibility and rolling deploys. |

Constructing `eventId = workflowId + ":" + stage` works only when **each stage executes at most once in a linear workflow**. If a step can legitimately run multiple times (approval loops, batching, fan-out splits), include `stepExecutionId` or an execution sequence number in the idempotency key; never collapse valid executions as duplicates.

In AMQP, you can set `correlationId = workflowId`, `messageId = eventId`, and headers like `x-workflow-id` for observability. The broker **does not use these IDs to select queues**; it still uses exchanges and routing keys. Using `correlationId` for workflow tracing here does not automatically create request-reply RPC; if an RPC is nested inside a workflow, manage that call's correlation separately.

## 5. Topology and terminal stop for failed messages

We declare:

- Direct exchange `workflow.steps.x`.
- Three durable queues: `workflow.validate.q`, `workflow.reserve.q`, `workflow.finalize.q`.
- Three corresponding bindings: `workflow.validate`, `workflow.reserve`, `workflow.finalize`.
- Dead-letter exchange `workflow.dlx` with terminal queue `workflow.failed.q`, receiving deliveries rejected with `requeue=false`.

```mermaid
flowchart TB
    X{{workflow.steps.x}} -->|workflow.validate| V[(workflow.validate.q)]
    X -->|workflow.reserve| R[(workflow.reserve.q)]
    X -->|workflow.finalize| F[(workflow.finalize.q)]
    V -. reject / nack false .-> DX{{workflow.dlx}}
    R -. reject / nack false .-> DX
    F -. reject / nack false .-> DX
    DX -->|workflow.failed| D[(workflow.failed.q)]
    D --> H[Manual investigation / redrive]
```

Do not configure `workflow.failed.q` to route back to the primary queues automatically. That gives poison messages a **terminal stop** instead of looping back to the failing worker. In real environments, DLX can often be managed via RabbitMQ policies with agreed topology ownership. Quorum queues, TTLs, queue length limits, and dead-letter strategies must match storage requirements, broker version, and operational infrastructure.

## 6. Preparing the Spring Boot project

The example uses Java 17+, Spring Boot 3.x, and Spring AMQP 3.x. Do not run multiple Java apps whose component scan includes identically named demo classes from other lessons; isolate this in its own practice package/project `example.workflow`.

### 6.1. Dependencies

With Maven using the Spring Boot parent/BOM:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-amqp</artifactId>
    </dependency>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.retry</groupId>
        <artifactId>spring-retry</artifactId>
    </dependency>
</dependencies>
```

Or Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-amqp")
    implementation("com.fasterxml.jackson.core:jackson-databind")
    implementation("org.springframework.retry:spring-retry")
}
```

`spring-boot-starter-amqp` brings in `RabbitTemplate`, listener infrastructure, and the RabbitMQ Java Client. `jackson-databind` allows `Jackson2JsonMessageConverter` to serialize/deserialize JSON bodies to Java records; this is essential if Jackson is not already pulled in by another starter. `spring-retry` provides the infrastructure for listener retry configuration in the next section. Versions are managed by the Spring Boot BOM; do not manually mix incompatible versions.

### 6.2. Environment configuration

File `src/main/resources/application.yml`:

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: ${RABBITMQ_VHOST:/}
    dynamic: false
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 5
        concurrency: 2
        max-concurrency: 4
        default-requeue-rejected: false
        retry:
          enabled: true
          max-attempts: 3
          initial-interval: 500ms
          multiplier: 2
          max-interval: 2s
```

Credentials must come from environment variables or a secret manager. `localhost` applies only when the broker is reachable on loopback; Docker/Kubernetes containers typically use service hostnames. Non-TLS AMQP usually uses port `5672`; TLS requires TLS configuration and the corresponding port, typically `5671`. Management HTTP port `15672` is not an AMQP port.

Setting `dynamic: false` by default avoids accidentally declaring queues/exchanges in production. In **local/test environments allowed to auto-declare**, add `application-local.yml`:

```yaml
spring:
  rabbitmq:
    dynamic: true
```

And activate `SPRING_PROFILES_ACTIVE=local` against a **dedicated lab vhost/broker**. Never enable `local` in production. In staging/production, these queues must be pre-provisioned; `@RabbitListener(queues=...)` does not declare exchanges, queues, and bindings completely.

Spring's `acknowledge-mode: auto` means the listener container normally ACKs **after the handler succeeds**, not broker auto-ack upon delivery. Retry in this configuration caps attempts at **three per delivery**, including the first try. When processing still fails at the end, `default-requeue-rejected: false` instructs the container to reject without requeue so the message can enter the DLQ. Do not stack `@Retryable` or an unbounded custom retry interceptor on the same handler.

## 7. Three-step pipeline implementation example

### 7.1. Record representing the message

Create `src/main/java/example/workflow/WorkflowEvent.java`:

```java
package example.workflow;

public record WorkflowEvent(
        String workflowId,
        String orderId,
        String stage,
        String eventId,
        String causationId,
        int schemaVersion
) {
    public WorkflowEvent advanceTo(String nextStage) {
        return new WorkflowEvent(
                workflowId,
                orderId,
                nextStage,
                workflowId + ":" + nextStage,
                eventId,
                schemaVersion
        );
    }
}
```

`advanceTo()` creates a **new message** for the next stage while preserving `workflowId`. `eventId` is derived deterministically per stage so resending the same step keeps the same idempotency key. For workflows with loops or branches, extend this ID scheme as described in section 4.

### 7.2. Declaring exchanges, queues, bindings, and DLQ

Create `src/main/java/example/workflow/LocalWorkflowTopology.java`:

```java
package example.workflow;

import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration
@Profile("local")
public class LocalWorkflowTopology {
    public static final String EXCHANGE = "workflow.steps.x";
    public static final String DLX = "workflow.dlx";
    public static final String VALIDATE_QUEUE = "workflow.validate.q";
    public static final String RESERVE_QUEUE = "workflow.reserve.q";
    public static final String FINALIZE_QUEUE = "workflow.finalize.q";
    public static final String FAILED_QUEUE = "workflow.failed.q";
    public static final String VALIDATE_KEY = "workflow.validate";
    public static final String RESERVE_KEY = "workflow.reserve";
    public static final String FINALIZE_KEY = "workflow.finalize";
    public static final String FAILED_KEY = "workflow.failed";

    @Bean
    public Declarables workflowDeclarations() {
        DirectExchange steps = new DirectExchange(EXCHANGE, true, false);
        DirectExchange dead = new DirectExchange(DLX, true, false);

        Queue validate = QueueBuilder.durable(VALIDATE_QUEUE)
                .deadLetterExchange(DLX).deadLetterRoutingKey(FAILED_KEY).build();
        Queue reserve = QueueBuilder.durable(RESERVE_QUEUE)
                .deadLetterExchange(DLX).deadLetterRoutingKey(FAILED_KEY).build();
        Queue finalizeQueue = QueueBuilder.durable(FINALIZE_QUEUE)
                .deadLetterExchange(DLX).deadLetterRoutingKey(FAILED_KEY).build();
        // Terminal DLQ: no DLX routing back to active queues.
        Queue failed = QueueBuilder.durable(FAILED_QUEUE).build();

        return new Declarables(
                steps, dead,
                validate, reserve, finalizeQueue, failed,
                BindingBuilder.bind(validate).to(steps).with(VALIDATE_KEY),
                BindingBuilder.bind(reserve).to(steps).with(RESERVE_KEY),
                BindingBuilder.bind(finalizeQueue).to(steps).with(FINALIZE_KEY),
                BindingBuilder.bind(failed).to(dead).with(FAILED_KEY)
        );
    }
}
```

`Declarables` groups declarations so `RabbitAdmin` can discover and declare them when auto-declaration is enabled locally. The actual queues live on the broker, not inside the JVM's `Declarables`. If a queue with the same name already exists with incompatible `durable`, `x-queue-type`, DLX, or arguments, the broker returns `PRECONDITION_FAILED`; changing queue types requires a dedicated migration rather than redeclaration.

### 7.3. JSON converter for publisher and consumers

Create `src/main/java/example/workflow/WorkflowMessagingConfiguration.java`:

```java
package example.workflow;

import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.amqp.support.converter.MessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class WorkflowMessagingConfiguration {
    @Bean
    public MessageConverter messageConverter() {
        return new Jackson2JsonMessageConverter();
    }
}
```

In standard Spring Boot 3.x auto-configuration, this converter bean is applied to both `RabbitTemplate` and the default listener container. If you define a custom `RabbitTemplate` or `RabbitListenerContainerFactory`, verify the converter is attached to both sending and receiving sides. Across polyglot services, rely on JSON schemas and stable logical type mappings rather than coupling long-term to Java package names in `__TypeId__` headers.

### 7.4. Publisher emitting initial and stage-transition messages

Create `src/main/java/example/workflow/WorkflowPublisher.java`:

```java
package example.workflow;

import java.util.UUID;

import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class WorkflowPublisher {
    private final RabbitTemplate rabbitTemplate;

    public WorkflowPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public String start(String orderId) {
        String workflowId = UUID.randomUUID().toString();
        WorkflowEvent initial = new WorkflowEvent(
                workflowId, orderId, "VALIDATE",
                workflowId + ":VALIDATE", null, 1);
        publish(initial, LocalWorkflowTopology.VALIDATE_KEY);
        return workflowId;
    }

    public void publish(WorkflowEvent event, String routingKey) {
        rabbitTemplate.convertAndSend(
                LocalWorkflowTopology.EXCHANGE,
                routingKey,
                event,
                message -> {
                    message.getMessageProperties().setMessageId(event.eventId());
                    message.getMessageProperties().setCorrelationId(event.workflowId());
                    message.getMessageProperties().setDeliveryMode(
                            MessageDeliveryMode.PERSISTENT);
                    message.getMessageProperties().setHeader(
                            "x-workflow-id", event.workflowId());
                    return message;
                }
        );
    }
}
```

`convertAndSend()` here **merely sends the message and returns after the client send call**. Although `publisher-confirm-type: correlated` is enabled in YAML, this snippet does not attach `CorrelationData` or await/record confirms per publish. Therefore, **never treat this `publish(...)` snippet as a guaranteed atomic handoff**. Section 8 analyzes this exact gap and production solutions.

### 7.5. Three listeners processing and forwarding steps

Create `src/main/java/example/workflow/WorkflowStages.java`:

```java
package example.workflow;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class WorkflowStages {
    private final WorkflowPublisher publisher;

    public WorkflowStages(WorkflowPublisher publisher) {
        this.publisher = publisher;
    }

    @RabbitListener(queues = LocalWorkflowTopology.VALIDATE_QUEUE)
    public void validate(WorkflowEvent event) {
        requireStage(event, "VALIDATE");
        requireOrderId(event);

        // Demo: place order validation logic here.
        System.out.println("Validated " + event.orderId());
        publisher.publish(event.advanceTo("RESERVE"),
                LocalWorkflowTopology.RESERVE_KEY);
    }

    @RabbitListener(queues = LocalWorkflowTopology.RESERVE_QUEUE)
    public void reserve(WorkflowEvent event) {
        requireStage(event, "RESERVE");

        // Demo: does not call a real inventory reservation database yet.
        System.out.println("Reserved inventory for " + event.orderId());
        publisher.publish(event.advanceTo("FINALIZE"),
                LocalWorkflowTopology.FINALIZE_KEY);
    }

    @RabbitListener(queues = LocalWorkflowTopology.FINALIZE_QUEUE)
    public void finalizeWorkflow(WorkflowEvent event) {
        requireStage(event, "FINALIZE");

        // Demo: real apps must durably persist COMPLETED state.
        System.out.println("Workflow completed: " + event.workflowId());
    }

    private static void requireStage(WorkflowEvent event, String expected) {
        if (!expected.equals(event.stage()) || event.schemaVersion() != 1) {
            throw new IllegalArgumentException("Invalid stage or schema version");
        }
    }

    private static void requireOrderId(WorkflowEvent event) {
        if (event.orderId() == null || event.orderId().isBlank()) {
            throw new IllegalArgumentException("Missing orderId");
        }
    }
}
```

With `AUTO` ack listeners, the Spring container ACKs the delivery after the method completes normally. If the method throws an exception, retries and requeue/rejection follow listener configuration. This code only logs, without a database, transactions, idempotency store, or outbox; its purpose is to show **how a new message is created to advance to the next queue**.

### 7.6. Entry point and how to test-run

Create `src/main/java/example/workflow/WorkflowApplication.java`:

```java
package example.workflow;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class WorkflowApplication {
    public static void main(String[] args) {
        SpringApplication.run(WorkflowApplication.class, args);
    }
}
```

Prepare the local broker/vhost, configure credentials, activate profile `local`, and start the app. From a dev endpoint or integration test, invoke:

```java
String workflowId = workflowPublisher.start("order-1001");
System.out.println("Submitted workflow=" + workflowId);
```

This snippet illustrates calling an injected `WorkflowPublisher`, **not code to run automatically inside `main()`**. Avoid creating dummy workflows on every application startup or deployment.

When the broker has all bindings and listeners running, logs should print:

```text
Validated order-1001
Reserved inventory for order-1001
Workflow completed: 7d72f4e9-... (actual UUID differs)
```

Each stage begins only after its message has been published and delivered to its queue. Under redeliveries or multiple workers, **duplicate log lines** can appear; never use log line counts to claim exactly-once execution. The initialization API should return `workflowId` and status `ACCEPTED/PENDING`, never `COMPLETED` right when `start(...)` returns.

## 8. The hardest problem: publishing the next step and ACKing the current step

Suppose a worker finishes `VALIDATE`, needs to publish `RESERVE`, and ACKs the delivery from `workflow.validate.q`. These two actions belong to **two separate confirmation streams**:

```mermaid
sequenceDiagram
    participant B as Broker
    participant V as Validation worker
    participant DB as Business DB

    B->>V: Delivery VALIDATE
    V->>DB: Persist VALIDATED status
    V->>B: Publish RESERVE
    Note over V,B: Next publish and inbound ACK do not form a distributed transaction
    V-->>B: ACK delivery VALIDATE
```

Two critical failure windows:

| When the failure happens | What can happen | Consequence |
| --- | --- | --- |
| Worker ACKs `VALIDATE` after calling `convertAndSend`, while `RESERVE` publish was never confirmed by broker | The next message may never reach the broker. | **Lost step**: validate is ACKed, yet reserve never triggers. |
| Broker received `RESERVE`, while worker disconnects before `VALIDATE` ACK reaches broker | `VALIDATE` can be redelivered. | **Duplicate step**: another worker may publish `RESERVE` again. |
| DB commits, worker dies before publishing `RESERVE` | Inbound is redelivered if unACKed, yet DB side effect already committed. | Requires idempotency and safe forwarding. |

**There is no exactly-once guarantee using only `RabbitTemplate.convertAndSend()` and `@RabbitListener` AUTO.** Even if you wait for a publisher confirm ACK before returning from the handler, there remains a window where the outbound publish is confirmed while the inbound ACK never reaches the broker. Publisher confirms reduce ambiguity on the **publish**, not merge ACK and publish into one atomic operation.

### 8.1. Simple approach: publisher confirms + idempotency

For lightweight workloads, the worker can publish with `CorrelationData`, wait for confirm with a timeout, inspect `ReturnedMessage` if using `mandatory` and returns, and only then exit the handler. If the broker does not confirm, throw an exception for bounded listener retry. Meanwhile, every handler must be **idempotent** by `eventId`/business key to handle redeliveries.

Example send waiting for confirm (illustrative snippet assuming a `RabbitTemplate` configured with correlated confirms and returns):

```java
CorrelationData correlation = new CorrelationData(
        java.util.UUID.randomUUID().toString());

rabbitTemplate.convertAndSend(
        LocalWorkflowTopology.EXCHANGE,
        LocalWorkflowTopology.RESERVE_KEY,
        nextEvent,
        correlation
);

CorrelationData.Confirm confirm = correlation.getFuture()
        .get(10, java.util.concurrent.TimeUnit.SECONDS);

if (!confirm.isAck() || correlation.getReturned() != null) {
    throw new IllegalStateException("Next-stage publish not confirmed/routed");
}
```

This is a **method fragment**: you must import `CorrelationData`, define `nextEvent`, handle `InterruptedException`/`ExecutionException`/`TimeoutException`, and handle uncertain outcomes on timeout. Use a fresh `CorrelationData` per attempt. Never block workers indefinitely; if using `future.get()`, cap concurrency since the listener thread is waiting. `mandatory=true` and `publisher-returns=true` must be enabled properly on the template/connection factory for `getReturned()` to detect unroutable messages.

This approach **still lacks atomicity** across database, publish, and inbound ACK. For critical workflows, use the pattern below.

### 8.2. Production approach: transactional outbox + consumer idempotency

The outbox pattern records the business state change and **intent to send the next step** in **the same database transaction**; a background publisher later sends outbox records to RabbitMQ and marks them sent **only after broker confirmation**. If the process dies, unsent outbox rows remain available to resend.

```mermaid
flowchart TD
    IN[(Main queue)] --> CON[Stage consumer]
    CON --> TX[DB transaction]
    TX --> STATE[(Business state + processed_event_id)]
    TX --> OUT[(Outbox next-stage event)]
    CON --> ACK[ACK inbound after commit]
    OUT --> RELAY[Outbox relay]
    RELAY -->|publish + confirm| EX{{workflow.steps.x}}
    EX --> NEXT[(Next-stage queue)]
```

Minimal procedure:

1. Consumer reads the event, extracts `eventId`, and opens a DB transaction.
2. Check a unique key such as `(consumer_name, eventId)` or an appropriate business lock. If already processed, skip repeating side effects.
3. Apply the business mutation and insert **one** outbox record for `nextEvent.eventId` idempotently within the same transaction.
4. Commit the database. Then the container can ACK the inbound message. If the worker crashes before ACK, the broker redelivers; the unique check blocks duplicate writes.
5. The outbox relay sends pending rows to the exchange with the right routing key, checks publisher confirms/returns, and retries with backoff. Mark outbox sent only upon expected confirmation.
6. If the relay publishes and crashes before updating the outbox, it can republish. The next stage's consumer **must also be idempotent**.

An outbox minimizes the risk of **losing steps after DB commit** and supports crash recovery, yet **does not guarantee exactly-once delivery**. You still need schema unique constraints, bounded retries/quarantine, backlog monitoring on outbox lag, and handling for invalid data.

### 8.3. What about forwarding steps without DB side effects?

Even a "compute-only then publish" stage faces loss/duplication because publish and inbound ACK are non-atomic. Low-risk cases may accept at-least-once with idempotent downstream consumers, or store lightweight step-forwarding checkpoints. Never treat an in-memory `ConcurrentHashMap` as durable proof that a message was forwarded.

## 9. Retries, DLQ, and per-step failure handling

Unlike short RPCs, workflows can fail at different stages. Never apply a single unbounded retry policy to all errors.

| Error group | Example | Handling strategy |
| --- | --- | --- |
| Transient | Database timeout, brief network glitch, overloaded warehouse API. | Short retry with backoff; if still failing, move to DLQ or delayed retry with bounded budget. |
| Permanent data error | Blank `orderId`, unsupported schema version, mismatched stage. | Reject without requeue into DLQ/quarantine; no hot retries. |
| Next-step publish error | Broker unconfirmed, wrong exchange/routing, disconnect. | Never ACK inbound as successful without durable handoff; use confirms/outbox. |
| Side effect done, then redelivered | Lost inbound ACK or outbox relay resent. | Idempotency via event/step execution ID. |
| Step requires undoing earlier work | Stock reserved, then payment authorization fails. | Saga/compensation with persisted state and compensation retries; never undo data by dropping messages. |

`default-requeue-rejected: false` paired with queues declaring a DLX routes failed messages to `workflow.failed.q` when rejected without requeue. In Spring `AUTO` listeners, retry advice and error handlers govern final disposition; conversion errors can occur before the business method runs, so the handler does not always run `max-attempts` times.

**Never configure a DLQ with a TTL looping back to the main queue infinitely.** A schema-invalid message would cycle forever. If delayed retries are needed, build retry queues/schedulers with an **enforced retry budget** and a terminal DLQ. The broker's `x-death` header tracks dead-letter cycles, not Spring Retry's in-process attempts within one delivery.

### When reprocessing a failed workflow

Before redriving from a DLQ, an operator or automated tool must verify:

1. Which step failed (source queue/`stage`) and the root cause.
2. Whether that step's side effect already committed and how idempotent the system is.
3. Whether the workflow is still permitted to continue, or has expired or transitioned to `CANCELLED`.
4. Whether the payload matches current schema/version and data authorization rules.
5. The maximum redrive limit and when to escalate to manual handling.

Do not ACK a DLQ message simply for handing a republish task to a thread pool; if a redrive tool must guarantee handoff, await publisher confirm or write a durable command before ACKing the DLQ message.

## 10. Ordering, parallelism, and load limits

Multiple queues let each stage scale independently. However, **business processing order is not automatically workflow order** when queues have multiple consumers, messages retry, or workflows branch.

| Issue | Example | Design option |
| --- | --- | --- |
| Step A slow, B idle | Validation backlog grows; reserve queue stays empty. | Scale validation within DB limits; never scale consumers blindly. |
| One message retries slowly | Consumer holds unACKed delivery, tying up worker. | Appropriate prefetch; short internal retries, longer retries via queue/scheduler with budget. |
| Duplicate / out-of-order | `FINALIZE` arrives before `RESERVED` state exists. | State machine preconditions; idempotency; controlled skip/wait/retry. |
| Sequential per workflow | Two commands for the same `orderId` run concurrently. | Partition by key, single-active-consumer where fitting, optimistic locking/transactions, and state guards. |
| DLQ steadily grows | Many permanent failures. | Alert on rate/depth/age; never auto-redrive everything blindly. |

Monitor `messages_ready`, `messages_unacknowledged`, consumer count, throughput, per-stage duration, message age, and outbox lag. `prefetch=5` in the example is a starting point for load testing, not universally optimal. If a stage calls a slow downstream service, apply timeouts, in-flight caps, and circuit breakers/bulkheads rather than just adding concurrency.

### Why check state before processing?

Consider `workflowId=wf-73a1`: event `RESERVE` is delivered twice due to a lost ACK. If two workers update inventory without checking state or idempotency keys, stock could be deducted twice. Reliable state transitions verify **current state + version**, apply conditional updates inside a transaction, and record the processed event ID.

A workflow marked `CANCELLED` must not advance to `FINALIZE` simply because an old message sat in the queue. Late events must be checked against persisted state; the broker cannot enforce this business invariant for the application.

## 11. Returning to callers: return a workflow ID, don't hold long RPCs

When an API accepts user requests, a fault-tolerant design is:

```text
POST /orders
  -> persist request + workflowId
  -> return 202 Accepted { "workflowId": "wf-73a1" }

GET /workflows/wf-73a1
  -> { "status": "RESERVING" }

When completed:
  -> { "status": "COMPLETED" }
```

This is a **contract pattern**, not HTTP endpoints built into this lesson's sample app. A `202 Accepted` response only means the request was **accepted per the API's guarantee**; if you only published to RabbitMQ without broker confirms or an outbox, be careful claiming it is durably saved. Persist state in a database or workflow store rather than inferring state from empty queues.

If request-reply RPC is genuinely required for a specific step, `replyTo` and `correlationId` can be used, but never keep a reply queue/client future waiting for a workflow taking hours. For delayed outcomes, completion events, webhooks, or polling by `workflowId` fit better. A single RPC's `correlationId` does not replace the durable workflow-wide `workflowId`.

## 12. When rollback is needed: Sagas and compensation

A multi-step workflow is not an ACID transaction spanning services. For example:

1. Validation succeeds.
2. Inventory reservation succeeds.
3. Payment authorization fails permanently.

The system may need a **ReleaseInventoryReservation** command/event to compensate step 2, then mark the workflow `FAILED` or `CANCELLED`. Compensation is a **new business action**, not the broker rolling back messages or another service's database.

Key Saga requirements:

- Every step and compensating step must be **idempotent**, since messages can redeliver.
- Durably persist state, step sequence, and compensation decisions to survive restarts.
- Define timeouts for pending steps, compensation retry policies, and escalation when compensation fails.
- Distinguish reversible actions (releasing stock reservation) from non-reversible ones (an email already sent to a user).
- Ensure full observability across causes, workflow IDs, event IDs, and service actions.

When workflows involve complex branching or compensation, orchestration with a durable state machine is often clearer than pure choreography. RabbitMQ transports messages; **state correctness and compensation logic still belong to the application**.

## 13. Testing multi-stage flows

Run tests in an isolated test vhost/broker; avoid modifying queues holding production data.

| Test case | Action | Expectation |
| --- | --- | --- |
| **T1 — Happy path** | Start workflow for `order-1001`. | `VALIDATE` → `RESERVE` → `FINALIZE`; logs share the same `workflowId`. |
| **T2 — Missing binding** | In test vhost, drop the `workflow.reserve` binding. | Next-step message is unroutable; requires returns/confirms or outbox to catch, never treat inbound ACK as success. |
| **T3 — Data error** | Send blank `orderId` to validate queue. | Listener handles error per policy; after bounded retries, lands in terminal DLQ. |
| **T4 — Mid-step restart** | Pause/kill worker after processing stage but before ACK in fault-injection test. | Message may redeliver; idempotency prevents duplicate side effects. |
| **T5 — Duplicate message** | Publish two copies with the same `eventId` at one stage. | In a production build with an idempotency store, only one side effect/transition commits. |
| **T6 — Slow broker/downstream** | Throttle broker/downstream; watch prefetch and backlogs. | Latency alerts trigger, in-flight caps hold, threads do not grow unboundedly. |
| **T7 — Outbox relay restart** | Stop relay after publish but before marking `SENT`. | On restart, may republish; downstream consumer deduplicates. |
| **T8 — DLQ redrive** | Pick a fixed failed message and redrive in a controlled manner. | Workflow advances only if state permits; no infinite loops. |

### Common deployment issues

| Symptom | What to check | Mitigation |
| --- | --- | --- |
| `VALIDATE` finishes, no `RESERVE` | Next publish failed/unroutable, `convertAndSend()` unconfirmed, worker ACKed too early. | Correlated confirms, mandatory returns, outbox, and per-stage alerts. |
| One step runs twice | Lost ACK, broker redelivery, or relay resend. | Idempotency, unique constraints, conditional state transitions. |
| DLQ has no failed messages | Wrong DLX/binding/vhost, missing permissions, swallowed exception ACKed by container. | Check topology, listener error handler, ack mode, and broker logs. |
| Workflow never finishes despite empty queues | Lost message, state store error, or final step did not write `COMPLETED`. | Durable workflow state, audit events/outbox, reconciliation by `workflowId`. |
| Old message corrupts new state | Out-of-order/redelivery after workflow cancelled. | Validate preconditions and version per transition; never trust payload `stage` as current state. |
| `PRECONDITION_FAILED` on deploy | Existing queue has differing type/arguments, e.g., classic vs. quorum or DLX. | Agree on ownership and migrations; never blindly redeclare. |

## 14. Practical implementation checklist

- [ ] Each stage has a clear **queue, routing key, owner, and schema**; never confuse queues with exchanges.
- [ ] Propagate `workflowId` for end-to-end tracking, `eventId` for deduplication, and `causationId` for causal lineage.
- [ ] Each handler validates stage/schema/state and transitions only when business preconditions hold.
- [ ] Handoffs between current and next steps use a reliability strategy: confirms/returns, idempotency, and where needed, transactional outbox.
- [ ] Retries are bounded; permanent failures go to a terminal DLQ/quarantine with controlled redrive tooling.
- [ ] Never equate ACKing one delivery with completing the entire workflow, nor `publisher confirm ACK` with downstream success.
- [ ] Never auto-declare or mutate production topology outside provisioning pipelines; enforce least-privilege user/vhost permissions, TLS, and secret management.
- [ ] Cap prefetch/concurrency/in-flight work; monitor backlogs, per-stage duration, DLQs, outbox lag, and retry rates.
- [ ] For side effects requiring reversal, define idempotent Sagas/compensations backed by durable state.
- [ ] APIs return `workflowId` to track long-running flows rather than holding unbounded RPC reply futures.

## 15. Self-check questions

1. When a worker reads a message from queue A, does RabbitMQ automatically move that message to queue B upon `basicAck`? If not, who emits the next message?
2. Why do `workflowId`, `eventId`, and `causationId` serve different roles? When retrying the same step, which ID should stay stable?
3. Under Spring `AUTO` ack, in what situation can a handler calling `convertAndSend` and returning normally lose the next step?
4. Why does waiting for a publisher confirm before ACKing the inbound message still not create an atomic transaction across two queues and a database?
5. What risk does a transactional outbox reduce? Why is idempotency still required at the next stage's consumer?
6. If a DLQ has a TTL routing poison messages back to the main queue, what happens on a permanent error?
7. Once a workflow moves to `CANCELLED`, how do you prevent a late `FINALIZE` message from flipping its state to `COMPLETED`?
8. When is choreography suitable, and when should you use orchestration with Saga compensation?
9. Why should an API triggering a multi-minute workflow return `202 Accepted` with `workflowId` instead of blocking on RabbitMQ request-reply?

**Completion criteria:** design three queues/stages wired to an exchange and bindings, accurately explain how consumers publish new messages to advance stages, run the Spring AMQP example, read cross-stage metadata, and analyze failure windows across **business processing → publishing next step → ACKing current step**. Learners must also propose idempotency, outbox/confirms, retry/DLQ, and workflow state guards to run multi-stage pipelines safely on RabbitMQ.
