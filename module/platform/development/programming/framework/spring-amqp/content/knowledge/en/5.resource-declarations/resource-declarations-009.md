# Passive Declarations, Missing Resources, and Property Mismatch Errors

In the **Resource Declarations** chapter of **SPRING_AMQP**, merely connecting to RabbitMQ is only the first step. The application must also ensure that **exchanges**, **queues**, and **bindings** actually exist and possess properties matching what producers and consumers expect.

Spring AMQP helps declare topology via **Queue**, **Exchange**, **Binding**, and **RabbitAdmin**. However, when an application starts up or recovers a connection, RabbitMQ can return errors if resources have not been created yet or already exist with a different configuration. Understanding **passive declaration**, **active declaration**, and property equivalence checks is essential to operating a system that sends with **RabbitTemplate** and receives with **@RabbitListener** with predictable behavior.

## 1. How Do Passive and Active Declarations Differ?

In AMQP 0-9-1, **queue.declare** and **exchange.declare** operations can be executed in **passive** or **active** mode.

| Criterion | Active declaration | Passive declaration |
|---|---|---|
| Intent | Ensure the resource exists with the declared configuration | Check whether the resource already exists |
| When resource does not exist | Usually creates it if permissions allow | Returns **404 NOT_FOUND** and closes the channel |
| When resource already exists | Broker checks equivalence of required properties | Does not modify the resource; generally only checks existence |
| When properties are inequivalent | Can return **406 PRECONDITION_FAILED** | Not used to validate the full configuration |
| Use cases | Self-provisioning topology at startup, initial declaration | Verifying pre-provisioned infrastructure; operational checks |

**Passive does not mean "declare while ignoring errors".** It is an existence check sent to the broker. If the queue or exchange does not exist, the check fails and the broker closes the **channel** that issued the check.

Conversely, **active does not mean "overwrite the old resource's configuration".** The broker will not arbitrarily convert a durable queue into non-durable, or change an exchange from direct to topic merely because the application redeclares the same name.

### 1.1. Positions of exchange, queue, and binding

~~~mermaid
flowchart LR
    P["Producer<br/>RabbitTemplate"] --> E["Exchange<br/>jobs.exchange"]
    E -->|"Binding: jobs.work"| Q["Queue<br/>jobs.work.q"]
    Q --> C["Consumer<br/>@RabbitListener"]
    A["RabbitAdmin / AMQP client"] -. "active declare" .-> E
    A -. "active declare" .-> Q
    V["Topology verifier"] -. "passive check" .-> E
    V -. "passive check" .-> Q
~~~

Exchanges and queues are the two resource types that have corresponding passive declare operations. **Bindings do not have a dedicated passive declare operation in standard AMQP 0-9-1 APIs.** To inspect bindings, you can view topology via the RabbitMQ Management UI/API or admin CLI; to verify the actual route, test publishing and consuming in a controlled flow.

The fact that **the exchange exists** and **the queue exists** does not by itself prove there is a binding with the right routing key between them.

## 2. Why Does RabbitMQ Close the Channel on a Declaration Error?

AMQP structures communication into connection and channel layers:

- **Connection**: the TCP/AMQP connection between the application and RabbitMQ.
- **Channel**: a logical protocol session inside a connection; publish, consume, and declare normally run on a channel.
- **Protocol exception**: the broker signals a precondition/operation violation, typically by closing the channel.

~~~mermaid
flowchart TD
    A["Application sends declare"] --> B{"Does resource exist?"}
    B -->|"No; passive=true"| C["404 NOT_FOUND<br/>Close channel"]
    B -->|"No; active"| D["Create if permitted"]
    B -->|"Yes; passive=true"| E["Confirm existence<br/>Do not alter config"]
    B -->|"Yes; active"| F{"Are properties equivalent?"}
    F -->|"Yes"| G["Redeclaration succeeds"]
    F -->|"No"| H["406 PRECONDITION_FAILED<br/>Close channel"]
~~~

Two core errors of this lesson:

| AMQP Code | Error Name | Typical Cause |
|---|---|---|
| **404** | **NOT_FOUND** | Passive declare of a queue/exchange that does not yet exist in the connected vhost |
| **406** | **PRECONDITION_FAILED** | Active declare of a resource with the same name but differing properties that cannot be changed |

There are also **ACCESS_REFUSED** errors if the account lacks operation permissions, and **RESOURCE_LOCKED** when accessing an exclusive queue belonging to another connection. Do not reduce all declare errors to 404 or 406.

**A closed channel does not necessarily bring down the connection or the entire broker.** However, a closed channel cannot be reused. Spring AMQP can allocate a new channel for subsequent operations, yet retrying the exact same invalid declaration will repeat the error. If multiple containers try starting simultaneously, logs can fill rapidly even while RabbitMQ stays healthy.

## 3. Practice Context: System-Managed Topology

Suppose a job-processing service uses the following topology:

| Component | Name | Expected Properties |
|---|---|---|
| Direct exchange | **jobs.exchange** | durable = true, autoDelete = false |
| Queue | **jobs.work.q** | durable = true, exclusive = false, autoDelete = false |
| Binding | **jobs.exchange → jobs.work.q** | routing key = **jobs.work** |
| Virtual host | **app_dev** | All resources reside in the same vhost |

To stay focused on resource declarations, assume RabbitMQ is already running and Spring Boot can connect to the host/port, vhost **app_dev**, and an account with appropriate permissions.

Example connection properties:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: app_dev
    username: learn_amqp
    password: dev_only_123
~~~

The password here is purely for local illustration. In real deployments, supply passwords via environment variables or a secret manager.

To use Spring AMQP in a Spring Boot project, include the starter:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
~~~

## 4. Active Declaration with Queue, Exchange, Binding, and RabbitAdmin

When the application **is responsible for creating the topology**, the usual approach is declaring Spring AMQP beans.

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class JobsTopologyConfig {
    public static final String EXCHANGE = "jobs.exchange";
    public static final String QUEUE = "jobs.work.q";
    public static final String ROUTING_KEY = "jobs.work";

    @Bean
    public Declarables jobsTopology() {
        DirectExchange exchange =
                new DirectExchange(EXCHANGE, true, false);

        Queue queue = QueueBuilder.durable(QUEUE).build();

        Binding binding = BindingBuilder.bind(queue)
                .to(exchange)
                .with(ROUTING_KEY);

        return new Declarables(exchange, queue, binding);
    }
}
~~~

**RabbitAdmin** can automatically send the corresponding active declarations when a connection is established, if auto-declaration is enabled. In standard Spring Boot setups, this mechanism is enabled by default via the **AmqpAdmin/RabbitAdmin** bean created by Boot when **spring.rabbitmq.dynamic** is enabled.

Expected first-run outcome:

1. Exchange **jobs.exchange** does not exist → created with type **direct**, durable **true**.
2. Queue **jobs.work.q** does not exist → created with durable **true**.
3. Binding with routing key **jobs.work** is declared.
4. Producers publishing via **RabbitTemplate** and consumers receiving via **@RabbitListener** can use the shared topology.

On subsequent restarts, **redeclaring with identical properties** usually succeeds. This is a useful property of active declaration with equivalent configuration.

**Note:** declaring beans in the application **does not by itself guarantee** RabbitAdmin actually ran, had permission to create resources, or avoided channel errors. Always check startup logs and broker state.

### 4.1. Do not confuse active declaration with publish

~~~java
rabbitTemplate.convertAndSend(
        "jobs.exchange",
        "jobs.work",
        "job-123"
);
~~~

The command above **publishes a message**; it **does not auto-declare** exchanges, queues, or bindings. If the exchange does not exist, the broker can close the channel with **404 NOT_FOUND**. If the exchange exists yet lacks a matching binding, the message may not be routed to any queue; in that case look into mandatory returns and publisher confirms rather than concluding success from publish not throwing an error.

## 5. Passive Declaration: Checking Without Creating Resources

When an operations team or provisioning pipeline manages topology, the application may need to verify upfront that required resources **already exist**.

RabbitMQ's Java client has the methods:

- **Channel.queueDeclarePassive(queueName)**
- **Channel.exchangeDeclarePassive(exchangeName)**

Spring AMQP lets you invoke those methods via **RabbitTemplate.execute(ChannelCallback)**.

~~~java
import com.rabbitmq.client.AMQP;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class JobsTopologyProbe {
    private final RabbitTemplate rabbitTemplate;

    public JobsTopologyProbe(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void requireExchange() {
        rabbitTemplate.execute(channel -> {
            channel.exchangeDeclarePassive("jobs.exchange");
            return null;
        });
    }

    public QueueSnapshot requireQueue() {
        return rabbitTemplate.execute(channel -> {
            AMQP.Queue.DeclareOk result =
                    channel.queueDeclarePassive("jobs.work.q");
            return new QueueSnapshot(
                    result.getMessageCount(),
                    result.getConsumerCount()
            );
        });
    }

    public record QueueSnapshot(
            int readyMessages,
            int consumerCount
    ) {}
}
~~~

In this example:

- **exchangeDeclarePassive** confirms the named exchange exists; it **does not return** type, durability, or arguments for comparison.
- **queueDeclarePassive** returns the **ready message count** and **consumer count** at the moment of inspection. These numbers are a point-in-time snapshot and do not replace monitoring metrics.
- The two checks are invoked in **two separate RabbitTemplate.execute calls**. If the first check hits 404 and the channel closes, the program raises an error instead of trying to reuse a broken channel.
- If the queue or exchange does not exist, Spring AMQP throws a RabbitMQ-related exception. The specific 404 code may appear in the root cause or logs depending on library version and exception path.

You can call the probe during startup to catch topology mismatches early:

~~~java
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class JobsTopologyPreflight {
    @Bean
    ApplicationRunner verifyRequiredTopology(
            JobsTopologyProbe probe
    ) {
        return args -> {
            probe.requireExchange();
            JobsTopologyProbe.QueueSnapshot snapshot =
                    probe.requireQueue();

            System.out.printf(
                    "Queue exists: ready=%d, consumers=%d%n",
                    snapshot.readyMessages(),
                    snapshot.consumerCount()
            );
        };
    }
}
~~~

**Crucial point of this experiment:** if **RabbitAdmin** is auto-creating exchanges and queues in the same application, the topology may already have been created **before the passive probe runs**. In that case the probe no longer proves "resources were pre-provisioned".

To verify existence independently, use an application/profile **containing only JobsTopologyProbe and JobsTopologyPreflight**, **without registering JobsTopologyConfig**, while disabling Spring Boot's automatic RabbitAdmin creation:

~~~yaml
spring:
  rabbitmq:
    dynamic: false
~~~

The **spring.rabbitmq.dynamic=false** property prevents Spring Boot from auto-creating an AmqpAdmin bean. If the project defines its own RabbitAdmin or listeners have their own declaration/recovery mechanisms, check those as well to prevent unintended topology creation.

**Do not use passive declarations to verify durable, autoDelete, queue type, DLX, or complete bindings.** To guarantee those properties, compare via the management API/actual topology or actively manage a version-controlled definition.

## 6. 404 NOT_FOUND Error: Resource Does Not Exist

Suppose the application invokes:

~~~java
rabbitTemplate.execute(channel -> {
    channel.queueDeclarePassive("jobs.work.q");
    return null;
});
~~~

Yet **jobs.work.q** has not been created in vhost **app_dev**. An illustrative RabbitMQ error message:

~~~text
channel.close:
  reply-code=404
  reply-text=NOT_FOUND - no queue 'jobs.work.q' in vhost 'app_dev'
~~~

A similar situation occurs with **exchangeDeclarePassive** when the exchange does not exist.

Common causes:

- The provisioning team has not created the resource yet.
- The application connected to **the wrong virtual host**. A resource with the same name in **/** does not imply it exists in **app_dev**.
- Queue/exchange name is misspelled, has mismatched casing, or varies by profile.
- An auto-delete/exclusive queue disappeared after a prior consumer/connection ended, depending on lifecycle conditions.
- The resource was deleted during operations or deployment.

### How to resolve

1. Confirm the actual **host, port, vhost, and username** used by Spring Boot.
2. Check the exchange/queue list in **the right vhost** via Management UI or RabbitMQ CLI.
3. Identify who is responsible for creating the topology: the application, infrastructure, or a migration pipeline.
4. If the application owns the topology, active-declare with the standard configuration and appropriate permissions.
5. If infrastructure owns the topology, fix the provisioning step and only start consumers once resources are ready.

**Do not blindly switch every passive declare to active just to make 404 disappear.** If a missing queue is a deployment error, auto-creating a new queue missing DLX, TTL, or queue type can route data into a resource that violates the contract.

### 6.1. When `@RabbitListener` encounters a non-existent queue

~~~java
@RabbitListener(queues = "jobs.work.q")
public void receive(String jobId) {
    // Process job
}
~~~

The listener container needs a valid queue to begin receiving messages. When the queue does not exist yet, Spring AMQP may try declaring/recovering or retrying connection and consumption depending on container type, **missingQueuesFatal** configuration, RabbitAdmin, and recovery mechanisms. Do not guess the cause merely from the listener not receiving messages.

Inspect startup logs, vhost, queue name, RabbitAdmin status, and resources on the broker. If your organization requires queues to exist beforehand, perform a separate check during deployment/preflight and ensure declaration processes do not accidentally create new queues.

## 7. 406 PRECONDITION_FAILED Error: Same Name, Different Properties

Example: RabbitMQ already has queue **jobs.work.q** with **durable=true**. Another application version tries to active-declare the same queue with **durable=false**:

~~~java
@Bean
public Queue incompatibleQueue() {
    return new Queue("jobs.work.q", false);
}
~~~

The declaration command will be rejected. An illustrative message:

~~~text
channel.close:
  reply-code=406
  reply-text=PRECONDITION_FAILED -
    inequivalent arg 'durable' for queue 'jobs.work.q' in vhost 'app_dev':
    received 'false' but current is 'true'
~~~

Key points to understand:

- **The queue name already exists**, yet the new active declaration is not equivalent to the existing definition.
- RabbitMQ **never silently converts** a durable queue into a non-durable one.
- The declaring channel is closed; RabbitAdmin or the listener container may log startup errors.
- **A passive check may still succeed**, because it only verifies queue existence without comparing durability.

### 7.1. Properties prone to conflict

| Resource | Property That Can Fail on Redeclare | Example |
|---|---|---|
| Queue | **durable** | Broker true, code false |
| Queue | **autoDelete** | Broker false, code true |
| Queue | **exclusive** | Declaration differs in access/ownership |
| Queue | **x-queue-type** | Code wants **quorum**, existing queue is **classic** |
| Queue | **x-max-priority**, certain **x-arguments** | Declaration config differs from current state |
| Exchange | **type** | Broker **direct**, code **topic** |
| Exchange | **durable**, **autoDelete**, certain arguments | Broker and code declarations are inequivalent |

Equivalence rules have details specific to RabbitMQ version, queue type, policies, and argument types. Therefore, when seeing **406**, read the exact **reply-text** and compare against current configuration rather than guessing the mismatch from the error code alone.

Some arguments are configured via **policies** or **operator policies** and follow dedicated precedence rules. Updating a policy can alter effective behavior without requiring applications to redeclare queues with new arguments; however, not every property can be changed via policy.

### 7.2. Exchanges can also hit 406

RabbitMQ already has **jobs.exchange** as a direct exchange. The application changes code to:

~~~java
@Bean
public TopicExchange wrongExchangeType() {
    return new TopicExchange("jobs.exchange", true, false);
}
~~~

Active-declaring with **type=topic** against an existing **type=direct** resource will be rejected. You cannot convert an exchange type simply by restarting Spring Boot.

### 7.3. Does a binding with a different routing key cause 406?

Not necessarily. For many standard bindings, declaring an additional binding with a different routing key **adds another routing relationship** rather than replacing the old binding. For instance, binding **jobs.work** can remain while the application adds binding **jobs.updated**. As a result, messages are routed under both rules whenever they match.

Thus, besides confirming exchanges and queues exist, inspect the binding list to prevent under-routing or over-routing.

## 8. Step-by-Step Diagnostics on RabbitMQ and Spring AMQP

### 8.1. Look up topology in the right vhost

In RabbitMQ Management UI, select vhost **app_dev**, open **Exchanges** and **Queues and Streams**, and inspect name, type, durable, autoDelete, arguments, and bindings.

If you have RabbitMQ CLI access on the broker node, these commands inspect configuration:

~~~bash
rabbitmqctl list_vhosts
rabbitmqctl list_queues -p app_dev name durable auto_delete arguments
rabbitmqctl list_exchanges -p app_dev name type durable auto_delete arguments
rabbitmqctl list_bindings -p app_dev source_name destination_name routing_key
~~~

These are **read-only inspection** commands; they neither declare nor delete resources. Depending on the environment, administrators can use the Management UI or HTTP API instead of the CLI.

### 8.2. Compare definitions from both sides

Example checklist when hitting a 406 error:

| Property | On Broker | In Application | Outcome |
|---|---|---|---|
| Queue name | jobs.work.q | jobs.work.q | Match |
| Virtual host | app_dev | app_dev | Match |
| Durable | true | false | **Inequivalent** |
| Auto-delete | false | false | Match |
| Queue type | classic | classic | Match |

If the actual queue is durable, updating code to **QueueBuilder.durable("jobs.work.q")** can resolve the mismatch, provided other properties are also equivalent. Conversely, if the application genuinely needs a new queue with different semantics, design a **migration plan** instead of forcing the broker to alter the old queue's properties.

### 8.3. Distinguishing incident categories

| Symptom | Check First |
|---|---|
| **404 on passive queue declare** | Is the queue in the right vhost? |
| **404 on passive exchange declare** | Is the exchange in the right vhost? |
| **404 when publishing to exchange** | Does the exchange exist, and is its name spelled right? |
| **406 on active queue declare** | Durable, autoDelete, x-arguments, queue type |
| **406 on active exchange declare** | Exchange type, durable, autoDelete, arguments |
| **ACCESS_REFUSED** | User's configure/read/write permissions on the vhost |
| **RESOURCE_LOCKED** | Which connection owns the exclusive queue? |
| **No messages received despite queue existing** | Binding, routing key, consumer, ACK, queue read permissions |

Declaration-level **404/406** errors are distinct from a listener processing a message and then **NACKing**, **retrying**, or routing it to a **dead-letter queue**. Those mechanisms relate to delivery and business processing; they cannot fix a topology that is wrong from the start.

## 9. Safely Adjusting Topology When a Queue Already Holds Data

A queue may currently contain **Ready** and **Unacked** messages while serving multiple consumers. Deleting the queue to recreate it with the right properties risks **losing messages**, disrupting workers, and altering routing.

Cautious process when you must change properties that cannot be updated in-place:

1. **Snapshot current state**: vhost name, queue/exchange names, arguments, bindings, message counts, and active consumers.
2. **Define the target contract**: official queue type, durability, TTL, DLX, retries, permissions, and routing keys.
3. **Classify the change**: can it be managed via policy, or does it require creating new resources?
4. **If new resources are needed**, create a newly versioned queue (e.g., **jobs.work.v2.q**) with the proper configuration and matching bindings.
5. **Shift traffic in a controlled manner**: adjust producers/bindings and consumers according to plan, drain remaining messages in the old queue; handle deduplication and ordering while both queues run in parallel.
6. **Verify and clean up last**: remove old queues/bindings only after confirming no messages remain to preserve and a rollback plan is in place.

### 9.1. When to use policies?

Operational settings such as dead-letter exchange and certain limits/TTLs can be managed via **RabbitMQ policies** depending on queue type and RabbitMQ version. This lets operations adjust rules without modifying every application declaring the queue.

Do not view policies as a way to "change any property" of a queue. For example, converting an existing **classic queue** to a **quorum queue** is not as simple as applying a policy and redeclaring the same name.

### 9.2. Should RabbitAdmin declaration errors be ignored?

Spring AMQP supports options like **ignoreDeclarationExceptions** on RabbitAdmin/Declarable to keep processing despite certain declaration failures.

This option **does not turn a misconfigured queue into a valid one**, nor does it guarantee listeners will run safely. If the application continues with a mismatched topology, producers may send down the wrong path or consumers may fail to read the queue. Only use exception ignoring when you clearly understand which resources may fail and why that failure is acceptable.

## 10. Hands-On Comparison of Passive and Active Declarations

This hands-on exercise can be performed on a RabbitMQ instance **dedicated to development**, never on queues holding critical data.

### Exercise A: Checking a non-existent queue

1. Use the passive check profile from section 5 without registering auto-declared topology beans.
2. Pick a non-existent queue name, e.g., **jobs.missing.check.q**.
3. Call **queueDeclarePassive** with that queue name.
4. Observe **404 NOT_FOUND** and the channel closing.
5. Re-check on the broker to confirm the queue **was not created**.

### Exercise B: Create then passively check

1. Enable **JobsTopologyConfig** from section 4 to active-declare the exchange, queue, and binding.
2. Inspect the three resources in vhost **app_dev**.
3. Run the passive-only profile from section 5 again.
4. Confirm **exchangeDeclarePassive** and **queueDeclarePassive** succeed.
5. Observe the message and consumer counts returned by **Queue.DeclareOk**; explain why these values can change between two calls.

### Exercise C: Triggering a 406 error in a test environment

1. Keep **jobs.work.q** in state **durable=true**.
2. Run a test configuration that active-declares the same name with **durable=false**.
3. Observe **406 PRECONDITION_FAILED** and locate the **inequivalent arg** string in the logs.
4. Check the queue on the broker: the existing queue retains its original durable property.
5. Fix the definition back to **durable=true**, restart, and verify declaration succeeds.

**Do not delete the queue to make the error disappear in step 3.** The lesson is that RabbitMQ enforces property consistency; the application must declare the agreed contract accurately.

### Exercise D: Distinguishing existence from routing

1. Keep the declared exchange and queue intact.
2. Use RabbitTemplate to publish to **jobs.exchange** with routing key **jobs.unknown** when no matching binding exists.
3. Check the result and inspect actual bindings on the broker.
4. Add a matching binding and retry; if you need to detect unroutable messages, use **mandatory return** per publisher configuration.

Through Exercise D, you will see that **a successful passive declare does not prove messages can reach the queue**.

## 11. Self-Assessment Questions

1. What does a passive queue declare check? Can it verify **durable** and **x-dead-letter-exchange**?
2. Why can a passive declare on a missing queue close a **channel** while both the RabbitMQ broker and connection remain healthy?
3. A durable queue of the same name already exists, and the application redeclares it as non-durable. Which error does RabbitMQ return? What information should you check before fixing it?
4. Can two different vhosts both have a queue named **jobs.work.q**? Which vhost's passive declare will see which queue?
5. If an application both enables RabbitAdmin auto-creation and runs a passive preflight check, does a passing preflight prove the queue was pre-provisioned externally?
6. When asked to switch from a classic queue to a quorum queue while the old queue holds many messages, why must you design a migration?
7. When both the exchange and queue exist yet messages sent by RabbitTemplate never reach the consumer, what additional components will you inspect?

## 12. Key Points to Remember

- **Passive declaration** confirms a queue/exchange exists; it neither creates missing resources nor guarantees properties match expected configuration.
- **Active declaration** can create missing resources; for existing resources, the broker verifies equivalence rather than arbitrarily overwriting them.
- **404 NOT_FOUND** usually indicates a missing resource in a passive check; **406 PRECONDITION_FAILED** usually indicates a redeclaration with mismatched properties.
- Protocol errors can close a **channel**. Do not try to reuse a broken channel or infinitely retry an invalid declaration.
- **RabbitAdmin** may auto-declare topology before application checks run. Be clear on which system owns provisioning.
- When topology already carries data, **inspection and controlled migration** are safer than deleting and recreating queues.
- Proper topology is the foundation for **RabbitTemplate**, **@RabbitListener**, ACKs, retries, dead-lettering, and reliable Spring AMQP observability.
