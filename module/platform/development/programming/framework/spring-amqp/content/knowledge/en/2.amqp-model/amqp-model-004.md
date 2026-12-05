# Virtual Hosts and Resource Isolation Scope in RabbitMQ

When integrating RabbitMQ with Spring AMQP, an application typically declares **exchanges**, **queues**, and **bindings**, then uses `RabbitTemplate` to send messages and `@RabbitListener` to receive them. However, those resources do not live in one shared namespace for the entire broker: they always belong to a **virtual host** (abbreviated as **vhost**). Understanding vhosts properly helps prevent an application in one environment from accidentally using queues from another environment, while enabling appropriate access control design.

After this lesson, you will be able to explain what a vhost isolates, configure Spring Boot to connect to the right vhost, grant access permissions, and verify that two vhosts do not automatically exchange messages with each other.

## 1. What Is a Virtual Host?

**A virtual host is a logical namespace and authorization boundary inside a RabbitMQ broker.** Each AMQP connection connects to **one specific vhost**. Channels created from that connection—along with declare, publish, bind, and consume operations—operate within the scope of the selected vhost.

RabbitMQ typically has a default vhost named `/`. You can create additional vhosts such as `/orders-dev`, `/orders-test`, or `/payments` to separate resources by environment, application, or user group.

For example, two vhosts can both own an exchange named `orders.events` and a queue named `orders.created`. Despite having identical names, these are **two independent sets of resources**. A message sent to the `orders.events` exchange in `/orders-dev` will not automatically appear in the `orders.created` queue in `/orders-test`.

```mermaid
flowchart TB
    B["RabbitMQ broker"]
    B --> D["Vhost: /orders-dev"]
    B --> T["Vhost: /orders-test"]
    D --> DE["Exchange: orders.events"]
    DE --> DQ["Queue: orders.created"]
    T --> TE["Exchange: orders.events"]
    TE --> TQ["Queue: orders.created"]
```

The edges in the diagram represent ownership/routing **within each vhost**; there is no direct binding connecting two vhosts.

### How Does a Vhost Differ from a User and a Broker?

| Concept | Function | Scope |
| --- | --- | --- |
| **Broker/cluster** | Runs RabbitMQ, accepts connections, and provides message processing infrastructure | The RabbitMQ infrastructure in use |
| **Virtual host** | Contains AMQP resources and bounds access scope | A namespace within a broker/cluster |
| **User** | Identity for authenticating when connecting | Managed at the RabbitMQ level; can be granted permissions across multiple vhosts |
| **Permission** | Specifies which resources a user may configure, write to, or read from | Granted **per vhost** and resource name pattern |

A user can be granted permissions on multiple vhosts; creating a user does **not** automatically allow access to all vhosts. Conversely, creating a new vhost does not automatically create a new user.

## 2. What Is Isolated and What Remains Shared?

| Component | Impact of the vhost boundary |
| --- | --- |
| **Exchange** | The same exchange name can be declared independently in multiple vhosts; publishing to an exchange only routes within the connection's vhost. |
| **Queue** | The same queue name can exist in multiple vhosts, with separate messages and consumers. |
| **Binding / routing key** | A binding connects an exchange to a queue (or another exchange) in the same vhost. Routing keys are only matched against bindings in that vhost. |
| **Default exchange** | The default exchange (`""`) operates independently per vhost, not as a shortcut for cross-vhost messaging. |
| **Dead-letter exchange (DLX)** | A queue uses a DLX within its own vhost; an identical DLX name in another vhost does not route messages across to it. |
| **Policies and permissions** | Policies and `configure`/`write`/`read` permissions are applied per vhost scope. |
| **Broker CPU, RAM, disk, network** | Vhosts on the same broker/cluster **still share infrastructure resources**; a vhost does not provide strict performance isolation. |

This creates two kinds of isolation to distinguish:

- **AMQP resource isolation:** identical exchange/queue names do not collide across vhosts; there is no direct routing across vhost boundaries.
- **Access isolation:** only users granted permissions on a vhost can connect and perform operations allowed by their permissions.

**A vhost is not equivalent to a dedicated broker, dedicated server, or dedicated resource quota.** An application building up an excessive backlog can put memory, disk, or traffic pressure on the broker, thereby affecting applications in other vhosts. If strong operational isolation between production and test environments is required, consider separate brokers/clusters along with appropriate monitoring and resource limits.

## 3. How Is the Message Path Constrained by the Vhost?

Suppose an order service uses `/orders-dev`:

1. Spring AMQP opens a connection to RabbitMQ with `virtual-host=/orders-dev`.
2. `RabbitTemplate` publishes a payload to exchange `orders.events` with routing key `order.created`.
3. RabbitMQ looks up matching bindings **inside `/orders-dev`** and routes the message to the `orders.created` queue in that vhost.
4. `@RabbitListener` consuming the `orders.created` queue on a connection to `/orders-dev` receives the message.

If the consumer application switches to `/orders-test`, the listener will only see the `orders.created` queue in `/orders-test` (provided the queue exists and the user has sufficient permissions). Even though the exchange, queue, and routing key keep the same names, messages in `/orders-dev` stay in `/orders-dev`.

Because a connection belongs to exactly one vhost, using multiple vhosts within **one Spring application** usually requires configuring **multiple connection factories** and corresponding templates/listener containers. Changing only queue names or routing keys cannot create cross-vhost routing. If business requirements truly need messages transferred between vhosts, an explicitly configured forwarding component is required, such as a service using two connections or an appropriate Shovel/Federation mechanism.

## 4. Creating Vhosts and Granting Permissions in RabbitMQ

The example below illustrates `rabbitmqctl` commands on a machine with broker administrative privileges. The commands can be run in an appropriate terminal or RabbitMQ management environment:

```bash
# Two independent namespaces for learning and testing
rabbitmqctl add_vhost /orders-dev
rabbitmqctl add_vhost /orders-test

# Create an application user (replace the example password with a strong secret)
rabbitmqctl add_user orders_app 'replace-with-a-strong-password'

# Grant access only to resources starting with "orders."
# in /orders-dev; no permissions granted yet for /orders-test.
rabbitmqctl set_permissions -p /orders-dev orders_app '^orders\..*$' '^orders\..*$' '^orders\..*$'

# Inspect configured vhosts and permissions
rabbitmqctl list_vhosts
rabbitmqctl list_permissions -p /orders-dev
rabbitmqctl list_permissions -p /orders-test
```

The `set_permissions` command takes three regular expressions in order:

| Permission | Typical Meaning | Example Operation |
| --- | --- | --- |
| `configure` | Create, delete, or alter definitions of allowed resources | Declare matching queue/exchange |
| `write` | Publish messages to allowed exchanges and participate in certain binding operations | Publish to `orders.events` |
| `read` | Consume messages from allowed queues and participate in certain binding operations | Consume from `orders.created` |

In the example, all three `^orders\..*$` patterns match only names starting with `orders.`. These permissions **apply only on `/orders-dev`** because the command specifies `-p /orders-dev`; the user cannot yet connect to `/orders-test`. In real systems, grant narrow permission patterns by role: a publisher usually does not need `configure` or `read` permissions if infrastructure already declares resources for it. When setting passwords, prefer a secret management mechanism rather than storing real passwords in source code or shell history.

> **Note:** Certain special exchanges created automatically by RabbitMQ have names starting with `amq.` or the empty name `""`; the permission pattern in the example intentionally restricts access to `orders.*` application resources. If an application needs to use other resources, review permissions to match its needs.

## 5. Selecting a Vhost in Spring Boot and Spring AMQP

With the `spring-boot-starter-amqp` dependency, Spring Boot can create `ConnectionFactory`, `RabbitTemplate`, and listener components based on `spring.rabbitmq.*` configuration. A configuration for a development environment:

```yaml
# application.yml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: /orders-dev
```

Set the environment variable `RABBITMQ_USERNAME=orders_app` and the corresponding `RABBITMQ_PASSWORD` using the runtime environment's secure configuration mechanism. **The property determining the AMQP scope here is `spring.rabbitmq.virtual-host`.** If no vhost is configured, the connection normally uses the default vhost `/`, yet real applications should declare it explicitly to avoid connecting to the wrong vhost.

Next, declare the application's resources using Spring AMQP:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderMessagingConfig {

    @Bean
    public TopicExchange ordersExchange() {
        return new TopicExchange("orders.events", true, false);
    }

    @Bean
    public Queue ordersCreatedQueue() {
        return QueueBuilder.durable("orders.created").build();
    }

    @Bean
    public Binding ordersCreatedBinding(Queue ordersCreatedQueue,
                                        TopicExchange ordersExchange) {
        return BindingBuilder.bind(ordersCreatedQueue)
                .to(ordersExchange)
                .with("order.created");
    }
}
```

With Spring Boot's standard auto-configuration, `RabbitAdmin` can declare these exchange/queue/binding beans on the broker over the application's connection, meaning the declarations above live inside `/orders-dev`. If you switch the vhost to `/orders-test` and grant sufficient permissions, Spring will declare a separate set of resources in the new vhost. The Java beans above do **not** contain the vhost name: the vhost is determined at the connection factory.

The publisher and consumer can be as simple as:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishCreated(String orderId) {
        rabbitTemplate.convertAndSend("orders.events", "order.created", orderId);
    }
}
```

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderConsumer {

    @RabbitListener(queues = "orders.created")
    public void onOrderCreated(String orderId) {
        System.out.println("Received order: " + orderId);
    }
}
```

In this example, the payload is a `String` to focus on vhost scope. Delivery confirmation, retries, and dead-lettering are other aspects of reliable asynchronous processing; they still must be configured and observed **inside the exact vhost** of the message flow.

## 6. Hands-On Verification of Isolation

After running the application connected to `/orders-dev`, verify in sequence:

1. Check that the exchange and queue were created in `/orders-dev`:

   ```bash
   rabbitmqctl list_exchanges -p /orders-dev name type
   rabbitmqctl list_queues -p /orders-dev name messages consumers
   ```

2. Call `OrderPublisher.publishCreated("ORD-1001")` from an application flow (such as a controller or an integration test) and observe `OrderConsumer` receiving `ORD-1001` while the listener is active.
3. Check `/orders-test` with `rabbitmqctl list_queues -p /orders-test name messages consumers`. The `orders.created` queue in `/orders-dev` **does not automatically appear** in `/orders-test`.
4. Try running another instance of the application with `virtual-host: /orders-test`; `orders_app` will be refused connection because the user does not yet have permissions for that vhost. If you want to verify independent resource sets, use a user with permissions on `/orders-test` or intentionally grant permissions before running the second instance.
5. Once both application instances are running in the two different vhosts, publish a message on one side and observe: the listener on the other side does not receive that message, even though the exchange, queue, and routing key names are identical.

### Common Issues

| Symptom | Possible Cause to Check | How to Resolve |
| --- | --- | --- |
| Connection refused when selecting a vhost | Vhost does not exist or user lacks permission to access the vhost | Verify `virtual-host` name, `list_vhosts`, and `list_permissions -p ...` |
| `ACCESS_REFUSED` reported when declaring, publishing, or consuming | `configure`, `write`, or `read` regex does not cover the resource/operation | Check exchange/queue names and grant minimum required permissions |
| Listener cannot find queue (`NOT_FOUND`) | Queue has not been declared in the **current vhost**, even though it may exist in another vhost | Check queues with `-p`; declare in the right vhost or fix connection config |
| Messages appear in an unintended environment | Two applications are actually using the **same vhost**, or a bridge is configured | Check the vhost of each connection, connection factory, and forwarding component |
| One overloaded vhost impacts another vhost | Shared broker/cluster resources | Monitor queue depth, RAM, disk, and throughput; separate infrastructure when needed |

In the RabbitMQ Management UI, always check the **Virtual host** filter when viewing Exchanges, Queues, Bindings, and Connections. A queue not showing up in the UI is sometimes simply due to filtering the wrong vhost.

## 7. Design Principles When Using Multiple Vhosts

- Choose vhosts based on **clear administrative and authorization boundaries**, such as by environment or application group. There is no need to create a vhost per queue or per routing key.
- Set `spring.rabbitmq.virtual-host` explicitly per environment configuration; manage usernames/passwords with secrets or environment variables.
- Grant permissions per vhost and restrict `configure`/`write`/`read` to the responsibilities of publishers, consumers, and deployment pipelines.
- Define exchanges, queues, bindings, and DLXs **within the same vhost** as the business flow; when cross-vhost communication is needed, design an explicit forwarding mechanism.
- Monitor vhosts alongside **broker-wide** resources: vhosts provide logical isolation, not guaranteed CPU, memory, and disk isolation.

**Key takeaway:** when a message fails to reach the right consumer, before hunting for bugs in the routing key or `@RabbitListener`, check whether the publisher and consumer are connected to the **same virtual host**. That is the foundational condition for exchanges, queues, and bindings to work together in RabbitMQ.
