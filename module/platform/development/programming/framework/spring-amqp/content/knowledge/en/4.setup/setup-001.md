# Setting Up Local RabbitMQ with Docker Compose for Practice

To learn **Spring AMQP**, you need a RabbitMQ broker that you can actively start, stop, create exchanges/queues/bindings on, and observe message sending and receiving. **Docker Compose** helps build a consistent practice environment: you only need a single configuration file to run the RabbitMQ broker along with the **RabbitMQ Management** UI, then connect from a Spring Boot application using **RabbitTemplate** and **@RabbitListener**.

This lesson guides you through building a **local environment for learning**. By the end of this lesson, you will be able to:

1. Start RabbitMQ with Docker Compose and persist data in a Docker volume.
2. Distinguish port **5672** for AMQP from **15672** for the HTTP management interface.
3. Manually create exchanges, queues, and bindings, and verify that one message is delivered to multiple queues.
4. Connect Spring AMQP, send messages with RabbitTemplate, and process them with @RabbitListener.
5. Observe broker status, verify connectivity, and troubleshoot common configuration errors.

## 1. Prerequisites and Environment Setup

You need:

- **Docker Engine** running: on Windows/macOS this is typically Docker Desktop; on Linux you can use Docker Engine.
- **Docker Compose V2**, using the **docker compose** command syntax (with a space).
- A terminal (PowerShell, Terminal, or shell), a web browser, and an empty directory for the lab.
- If practicing the Java part: a JDK and a Spring Boot project with the **spring-boot-starter-amqp** dependency.

Verify Docker and Compose in your terminal:

~~~bash
docker version
docker compose version
docker info
~~~

The **docker version** command tells you whether the Docker client and server can communicate; **docker compose version** confirms the Compose plugin; **docker info** helps detect if Docker Engine has not started. If it reports that it cannot connect to the Docker daemon, start Docker Desktop or Docker Engine and try again.

Create a practice directory, for example **spring-amqp-lab**, and place the **compose.yaml** file inside it:

~~~text
spring-amqp-lab/
└── compose.yaml
~~~

You do not need to install RabbitMQ directly on your machine, nor do you need to install Erlang separately: the Docker image already includes the RabbitMQ runtime environment.

## 2. Understanding the Components of the Setup

~~~mermaid
flowchart LR
    A["Spring Boot Application<br/>RabbitTemplate / @RabbitListener"]
    B["127.0.0.1:5672<br/>AMQP 0-9-1"]
    C[("RabbitMQ<br/>Docker container")]
    D["127.0.0.1:15672<br/>HTTP Management"]
    E["Web browser"]
    V[("Docker volume<br/>rabbitmq_data")]
    A <-->|"Send / receive messages"| B
    B <--> C
    E <-->|"Monitor / operate"| D
    D <--> C
    C <-->|"Broker data"| V
~~~

In the diagram:

- **RabbitMQ container** runs the broker and the Management plugin.
- **Port 5672** uses the AMQP protocol for Spring AMQP applications to connect. This is **not** an address to open in a web browser.
- **Port 15672** uses HTTP for the RabbitMQ management page and Management API.
- **Volume** preserves the broker's data state when the container is removed and recreated, as long as the volume still exists.
- **Exchange** receives published messages; **binding** determines which queue receives them; **queue** holds messages for consumers. RabbitMQ Management lets you inspect these components.

## 3. Writing compose.yaml

Create the **compose.yaml** file with the following content:

~~~yaml
name: spring-amqp-lab

services:
  rabbitmq:
    image: rabbitmq:4-management
    hostname: rabbitmq
    restart: unless-stopped

    environment:
      RABBITMQ_DEFAULT_USER: app
      RABBITMQ_DEFAULT_PASS: local_dev_password
      RABBITMQ_DEFAULT_VHOST: /

    ports:
      - "127.0.0.1:5672:5672"
      - "127.0.0.1:15672:15672"

    volumes:
      - rabbitmq_data:/var/lib/rabbitmq

    healthcheck:
      test: ["CMD", "rabbitmq-diagnostics", "-q", "check_running"]
      interval: 10s
      timeout: 5s
      retries: 12
      start_period: 20s

volumes:
  rabbitmq_data:
~~~

The example uses the **rabbitmq:4-management** image to get RabbitMQ 4.x along with the Management plugin. Major version tags can be updated over time; if you need an exact reproducible team or CI environment, agree on and pin a specific version tag or image digest. The password **local_dev_password** is only for the practice environment; do not use it for production deployments.

Explanation of the main configurations:

| Declaration | Purpose |
| --- | --- |
| **name: spring-amqp-lab** | Sets the Compose project name, used to distinguish resources from other projects. |
| **services.rabbitmq** | Names the service. Containers on the same Compose network can locate the broker via the DNS hostname **rabbitmq**. |
| **image: rabbitmq:4-management** | Uses the RabbitMQ image bundled with the management UI. |
| **hostname: rabbitmq** | Keeps the hostname stable, which is useful when using a volume that stores RabbitMQ node data. |
| **RABBITMQ_DEFAULT_USER / PASS** | Creates the default account during initial broker initialization. |
| **RABBITMQ_DEFAULT_VHOST: /** | Uses the default virtual host **/**. |
| **127.0.0.1:5672:5672** | Exposes AMQP only on the loopback interface of the Docker host machine. |
| **127.0.0.1:15672:15672** | Exposes the Management UI only on the loopback interface. |
| **rabbitmq_data:/var/lib/rabbitmq** | Stores broker data in a named volume. |
| **healthcheck** | Checks whether the RabbitMQ application is running using **rabbitmq-diagnostics check_running**. |
| **restart: unless-stopped** | Lets Docker automatically restart the container in appropriate cases, unless explicitly stopped by the user. |

### Why expose ports only on 127.0.0.1?

Configuring **127.0.0.1:5672:5672** and **127.0.0.1:15672:15672** ensures the practice environment only accepts connections from the host machine itself, preventing demo credentials from accidentally being exposed to other machines on the network. If accessing from remote machines or building a distributed environment, you should design proper networking, accounts, permissions, and security rather than arbitrarily removing the loopback restriction.

Other internal RabbitMQ ports (for example, those used for inter-node communication) do not need to be mapped to the host for a **single-broker** lab.

### Why use a named volume?

Messages, queue/exchange definitions, users, and broker metadata can be preserved when you run **docker compose down** and then **docker compose up -d**. However, a volume does not make messages indestructible: keeping messages across restarts also depends on durable queues, persistent delivery mode, and broker policies. The command **docker compose down -v** also removes volumes managed by Compose, so only use it when you truly want to reset all practice data.

## 4. Starting and Checking RabbitMQ Status

In the directory containing **compose.yaml**, run these commands in order:

~~~bash
docker compose config
docker compose up -d
docker compose ps
~~~

**docker compose config** verifies whether Compose can read and parse the configuration; it does not guarantee the broker is running. **docker compose up -d** pulls the image if needed and starts the container in the background. **docker compose ps** displays the service, its status, and port mappings.

You may see the **starting** status while RabbitMQ is initializing. Check further with:

~~~bash
docker compose exec rabbitmq rabbitmq-diagnostics -q check_running
docker compose logs --tail=100 rabbitmq
~~~

If the **check_running** command succeeds and the container is in the **healthy** state, the broker has passed the configured health check. You can follow logs live with:

~~~bash
docker compose logs -f rabbitmq
~~~

Press **Ctrl+C** to exit log following; the container will keep running. Logs are often helpful when you need to see whether the broker has started the AMQP/HTTP listeners or if there are configuration, permission, or port errors.

**Note:** Compose running the container successfully does not mean your Java application can connect. Connecting requires the correct host, port, user, password, and virtual host.

## 5. Logging into RabbitMQ Management

Open the address:

**http://localhost:15672**

Log in using the credentials in **compose.yaml**:

| Field | Lab value |
| --- | --- |
| Username | **app** |
| Password | **local_dev_password** |
| Virtual host when AMQP app connects | **/** |

In the Management UI, the areas to get familiar with are:

- **Overview:** summary of broker health, message rates, connections, and queue counts.
- **Connections:** TCP/AMQP connections between applications and the broker.
- **Channels:** active AMQP channels; a single connection can have multiple channels.
- **Exchanges:** exchanges that receive messages from publishers, exchange types, and bindings.
- **Queues and Streams / Queues:** list of queues, ready/unacked messages, consumers, and test publish/get operations. The tab name may vary across Management UI versions.

When freshly initialized, the broker may only have system exchanges and no business queues yet. This is normal.

## 6. Practicing Routing Directly in the Management UI

Goal: send **one** event to a **fanout exchange** and observe **two queues** both receiving it. You do not need to run the Spring Boot application in this step yet.

### 6.1. Create an exchange

In the **Exchanges** tab, find the option to add a new exchange:

| Property | Value |
| --- | --- |
| Name | **lab.events** |
| Type | **fanout** |
| Durable | **true** |
| Auto delete | **false** |
| Virtual host | **/** |

**Fanout** routes messages to all queues bound to the exchange, ignoring routing keys. A **durable exchange** continues to exist across broker restarts if broker state is persisted.

### 6.2. Create two queues

In **Queues**, create the following two queues in turn:

| Queue name | Durable | Purpose |
| --- | --- | --- |
| **lab.email** | **true** | Receives events to send emails. |
| **lab.audit** | **true** | Receives events to record business audit logs. |

Select the same virtual host **/** and leave other options at their defaults for this lab. If the UI asks for a queue type, you can select the broker's default queue type; use the same queue type throughout the lab session. A durable queue does not automatically guarantee every message will be persisted to disk if the message is not published as persistent.

### 6.3. Create two bindings

Open the **lab.events** exchange, locate the **Bindings** section, and create two bindings with **destination type = queue**:

~~~text
lab.events (fanout)
   ├── lab.email
   └── lab.audit
~~~

With fanout, the binding's routing key does not determine whether a message is sent to a queue. When inspecting the exchange, you should see **two bindings to two queues**.

### 6.4. Publish a message

On the **lab.events** exchange details page, use the **Publish message** feature with a plain-text payload:

~~~text
order.created:O-1001
~~~

Leave the routing key empty if the UI allows; fanout does not need a key to select queues. Set **content type = text/plain** if the interface supports it. Using plain text keeps the example compatible with a listener expecting **String** in the Spring Boot section. If you send a JSON payload with **application/json**, you must configure an appropriate message converter or handle the payload format properly on the consumer side.

Since no consumer is running yet, return to the queue list and check:

| Queue | Expected Ready after one publish | Consumers |
| --- | ---: | ---: |
| **lab.email** | 1 | 0 |
| **lab.audit** | 1 | 0 |

These numbers assume both queues were initially empty, the bindings are correct, and there are no consumers or automatic message-dropping policies. If you publish twice, each queue can have two messages. If you use the UI's **Get messages** feature and choose an ack/remove mode, the message count will change.

In this example, the exchange **routes**, while each queue holds **an independent logical copy**. If two consumers both listen to **lab.email** instead of each listening to its own queue, the two consumers will **share** processing of the messages in that queue rather than both receiving every message.

## 7. Connecting a Spring Boot Application to Local RabbitMQ

Once the environment is working, perform a basic integration into Spring AMQP to try **RabbitTemplate**, **@RabbitListener**, exchanges, queues, and bindings. The examples below assume you already have a Spring Boot project configured with dependency management appropriate for your Spring Boot version.

### 7.1. Add the Spring AMQP starter

For Gradle:

~~~groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-amqp")
}
~~~

For Maven:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
~~~

The starter provides RabbitMQ connection configuration, **RabbitTemplate**, listener containers, and related components. Normally, you do not need to manually open TCP sockets or manually create AMQP connections.

### 7.2. Configure application.yml

If Spring Boot runs **directly on the host machine**, use:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: app
    password: local_dev_password
    virtual-host: /
~~~

These connection details match **compose.yaml**. The username/password values in the example are only for the practice machine. For real projects, pass sensitive information via environment variables or a secret management mechanism.

**If the Spring Boot application also runs in a container on the same Compose network**, the host must be **rabbitmq** and the internal port remains **5672**:

~~~yaml
spring:
  rabbitmq:
    host: rabbitmq
    port: 5672
    username: app
    password: local_dev_password
    virtual-host: /
~~~

Inside a container, **localhost** refers to that container itself; using **localhost** to reach RabbitMQ in another container is a very common cause of connection errors.

### 7.3. Declare exchanges, queues, and bindings from Spring AMQP

The following configuration class uses the **same exchange/queue names** created in the UI. If these objects were previously declared with compatible properties, Spring will work with them. If you have not created them via the UI yet, Spring AMQP can declare them automatically via **RabbitAdmin** once connected to the broker.

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.FanoutExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableRabbit
public class LabTopology {
    public static final String EXCHANGE = "lab.events";
    public static final String EMAIL_QUEUE = "lab.email";
    public static final String AUDIT_QUEUE = "lab.audit";

    @Bean
    public FanoutExchange labExchange() {
        return new FanoutExchange(EXCHANGE, true, false);
    }

    @Bean("emailQueue")
    public Queue emailQueue() {
        return QueueBuilder.durable(EMAIL_QUEUE).build();
    }

    @Bean("auditQueue")
    public Queue auditQueue() {
        return QueueBuilder.durable(AUDIT_QUEUE).build();
    }

    @Bean
    public Binding emailBinding(
            @Qualifier("emailQueue") Queue queue,
            FanoutExchange labExchange) {
        return BindingBuilder.bind(queue).to(labExchange);
    }

    @Bean
    public Binding auditBinding(
            @Qualifier("auditQueue") Queue queue,
            FanoutExchange labExchange) {
        return BindingBuilder.bind(queue).to(labExchange);
    }
}
~~~

These topology declaration beans keep the Java code and the broker consistent. **QueueBuilder.durable(...)** creates a durable queue. The two bindings connect the same fanout exchange to two independent queues.

If you already created a queue via the UI with a queue type or properties incompatible with the Java declaration, RabbitMQ may reject the re-declaration with a **PRECONDITION_FAILED** error. In that case, synchronize the configuration instead of trying to declare the same queue name with two different configurations.

### 7.4. Write a publisher using RabbitTemplate

~~~java
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class LabPublisher {
    private final RabbitTemplate rabbitTemplate;

    public LabPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishCreatedOrder(String orderId) {
        rabbitTemplate.convertAndSend(
                LabTopology.EXCHANGE,
                "",
                "order.created:" + orderId,
                message -> {
                    message.getMessageProperties()
                           .setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                    return message;
                }
        );
    }
}
~~~

The publisher sends **one message** to the **lab.events** exchange. With a fanout exchange, both **lab.email** and **lab.audit** can receive a copy. In this example the payload is a text string, so the listener reads a **String** without needing to declare a JSON message converter.

Setting the delivery mode to **PERSISTENT** aligns the message with durable queues in the persistence lab. This is not an absolute guarantee against data loss: when diving deeper into reliability, you need to learn **publisher confirms**, **consumer acknowledgements**, retries, and dead-lettering.

### 7.5. Write two listeners

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class LabConsumers {

    @RabbitListener(queues = LabTopology.EMAIL_QUEUE)
    public void onEmail(String message) {
        System.out.println("[email] " + message);
    }

    @RabbitListener(queues = LabTopology.AUDIT_QUEUE)
    public void onAudit(String message) {
        System.out.println("[audit] " + message);
    }
}
~~~

Each listener listens to **its own queue**, so both features can receive the event simultaneously. To automatically publish a message when the Spring Boot application starts, you can add an **ApplicationRunner** bean to a **@Configuration** class:

~~~java
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class DemoRunner {
    @Bean
    public ApplicationRunner sendExample(LabPublisher publisher) {
        return args -> publisher.publishCreatedOrder("O-1002");
    }
}
~~~

Run the application from your IDE or with the Spring Boot run command for your project's build tool. When the connection succeeds and both listeners are running, the output may look like:

~~~text
[email] order.created:O-1002
[audit] order.created:O-1002
~~~

The order of the two lines is not guaranteed. If you previously published **text/plain** messages via the Management UI, the listeners may process those waiting messages before or at the same time as the new message. Once the consumers process and ack them, the queue's **Ready** count can return to 0.

## 8. Observing Connections, Queues, and Message Status

Open the **Management UI** while Spring Boot is running to view:

| Where to look | What to check |
| --- | --- |
| **Connections** | There is a connection from the Spring Boot application to the broker. |
| **Channels** | Channels used to publish or consume messages. |
| **Exchanges → lab.events** | Exchange of type fanout and two correct bindings. |
| **Queues → lab.email** | Queue exists and has a consumer; Ready and Unacked change as messages arrive. |
| **Queues → lab.audit** | Second queue, independent of the email queue's state. |
| **Message rates** | Publish, deliver, and acknowledge rates when activity occurs. |

Three common metrics:

- **Ready:** messages currently in the queue and ready to be delivered to a consumer.
- **Unacked:** messages delivered to a consumer that have not yet been acknowledged as completed.
- **Total:** sum of Ready and Unacked at the time of observation.

Do not expect the counters to sit still while listeners are processing: RabbitMQ can transition a message from **Ready → Unacked → acked/removed** very quickly.

Besides the UI, you can observe via commands inside the container:

~~~bash
docker compose exec rabbitmq rabbitmqctl list_exchanges name type
docker compose exec rabbitmq rabbitmqctl list_queues name messages_ready messages_unacknowledged consumers
docker compose exec rabbitmq rabbitmqctl list_bindings
~~~

The **rabbitmqctl list_queues** command typically displays the list for the default virtual host if no vhost is specified; in this lesson the vhost is **/**. When working with multiple virtual hosts, specify the appropriate scope if you want to inspect other queues.

**Observability is part of reliability**: a healthy running broker is not enough; you also need to know whether queues are backing up, whether consumers are connected, whether the number of unacked messages is rising continuously, and whether failed messages are being routed to a dead-letter queue according to the expected policy.

## 9. Testing Durability Across the Container Lifecycle

Distinguish these commands to avoid unintended data loss:

| Command | What happens |
| --- | --- |
| **docker compose stop** | Stops the container, keeping both the container and volume. |
| **docker compose start** | Starts a previously stopped container. |
| **docker compose restart rabbitmq** | Restarts the RabbitMQ service. |
| **docker compose down** | Stops and removes Compose-managed containers/networks; named volumes are kept by default. |
| **docker compose up -d** | Recreates or starts services from the current configuration. |
| **docker compose down -v** | Also deletes Compose named volumes; RabbitMQ data inside the volume will be lost. |

Try this exercise:

1. Stop the Spring Boot application so no consumer takes messages.
2. Publish a message through the Management UI to **lab.events**, and verify both queues have a **Ready** message.
3. Run **docker compose restart rabbitmq**.
4. Reopen the Management UI and verify that the exchange, queues, and messages are still there, provided durable declarations, persistent messages, and an intact volume are used.

For messages published from the Management UI, you must **select the persistent delivery mode property** when running a persistence test. If you only publish a transient message and then restart the broker, you cannot use that result to conclude that durability is broken.

**Distinguish three levels:**

- **Durable exchange:** the exchange definition can survive a restart.
- **Durable queue:** the queue definition can survive a restart.
- **Persistent message:** the message requests durable storage on the broker within an appropriate queue. Combining these options still requires considering publisher confirms, queue types, and failure scenarios when designing real-world reliability.

With RabbitMQ, changing **RABBITMQ_DEFAULT_USER** or **RABBITMQ_DEFAULT_PASS** in Compose usually **does not reset** users already stored in an existing volume; these default variables primarily apply when initializing a new broker. If you need to change a password when a volume already exists, use RabbitMQ's user management tools or intentionally recreate the lab environment when old data is no longer needed.

## 10. Common Issues and How to Resolve Them

| Symptom | Possible cause | How to check/fix |
| --- | --- | --- |
| **Cannot connect to Docker daemon** | Docker Engine is not running or CLI points to the wrong Docker context | Check Docker Desktop/Engine, **docker info**, and the active Docker context. |
| **Port is already allocated** on 5672 or 15672 | Another service is already occupying the port on the host machine | Stop the conflicting service or change the **host-side port**, then update the Spring Boot config / UI URL. |
| **http://localhost:15672** does not open | Container not ready yet, startup error, or wrong mapped port | Use **docker compose ps**, **docker compose logs rabbitmq**, and check the healthcheck. |
| **ACCESS_REFUSED / login failed** | Wrong user/password or credentials/permissions in an old volume differ from current config | Check actual users on the broker and vhost; remember **RABBITMQ_DEFAULT_*** variables do not overwrite existing users. |
| **Connection refused** from Spring Boot | Wrong host/port or broker not running | Apps on the host use **localhost:5672**; apps in the Compose network use **rabbitmq:5672**. |
| **NOT_FOUND - no exchange/queue** | Topology not declared or wrong vhost/name | Check **Exchanges**, **Queues**, **Bindings**, vhost, and declaration beans. |
| **PRECONDITION_FAILED - inequivalent arg** | Redeclaring a queue/exchange with the same name but different properties | Compare queue type, durable, auto-delete, and arguments; synchronize the topology before rerunning. |
| Publish succeeds but queue has no messages | Exchange has no matching binding, consumer processed it very quickly, or message was dropped | Check bindings, routing key, consumers, message rates, and TTL/limit policies. |
| Queue **Ready** grows, no consumers | Listener is not running or is listening to a different queue | Check **@RabbitListener**, connection, queue name, and application logs. |
| Queue **Unacked** grows, does not drop | Consumer received messages without acking, processing is slow, or it is stuck | Check listener logs, prefetch, processing time, and ack/retry policy. |

### Changing host ports when 5672 or 15672 are already in use

You can change only the **left-hand** port in Compose:

~~~yaml
ports:
  - "127.0.0.1:5673:5672"
  - "127.0.0.1:15673:15672"
~~~

In that case, Spring Boot running on the host connects to **localhost:5673**, and the Management UI opens at **http://localhost:15673**. If Spring Boot runs on the same Compose network, it still uses **rabbitmq:5672** because the internal port has not changed. After editing the configuration, rerun **docker compose up -d** for Compose to apply the container changes.

### Checking logs quickly when an error occurs

~~~bash
docker compose ps
docker compose logs --tail=200 rabbitmq
docker compose exec rabbitmq rabbitmq-diagnostics -q check_running
~~~

If the container has exited so **exec** cannot be used, check **docker compose logs rabbitmq** first to find why startup failed.

## 11. Stopping the Environment and Cleaning Up After Practice

When you want to keep data for the next study session:

~~~bash
docker compose down
~~~

Next time, in the same directory:

~~~bash
docker compose up -d
~~~

Only when you are sure you do not need **any** practice data in the named volume, run:

~~~bash
docker compose down -v
~~~

The **-v** flag deletes RabbitMQ data in the associated volume, including saved queues, messages, and definitions. This is a cleanup operation for resetting the learning environment and is not appropriate when you want to continue verifying persistence.

## 12. Next Steps in Learning Spring AMQP

From the environment you just built, you can gradually expand your labs:

| Next topic | How to try in this environment |
| --- | --- |
| **Direct / topic exchange** | Create exchanges and binding keys, publish with different routing keys, and observe which queues receive them. |
| **Competing consumers** | Run two listener instances listening to the same queue and observe how they share the work. |
| **Publisher confirms / returns** | Enable publisher-side settings and try sending to a non-existent exchange or unmatched routing key; observe results for each mechanism. |
| **Consumer ack / nack** | Have a listener simulate controlled errors; monitor Ready/Unacked and redelivery. |
| **Retry / dead-letter** | Declare a retry policy, dead-letter exchange, and dead-letter queue; observe failed messages. |
| **Transactions / consistency** | Analyze how message publishing and database writes can fail independently; consider appropriate consistency mechanisms. |
| **Monitoring** | Track backlog, consumer count, unacked, connections, and publish/ack rates in the Management UI. |

**Lab completion checklist:**

1. Docker Compose shows RabbitMQ running and the healthcheck passing.
2. You can log into **http://localhost:15672** with the practice account.
3. The **lab.events** exchange has two bindings to **lab.email** and **lab.audit**.
4. A single publish places a message into **both queues** when no consumer is running.
5. The Spring Boot application connects via **localhost:5672**, RabbitTemplate sends, and both @RabbitListener methods receive the event.
6. You can use the Management UI or **rabbitmqctl** to inspect queues, bindings, consumers, and Ready/Unacked counts.

Once these items are achieved, the environment is ready to dive deeper into routing, delivery confirmations, retries, dead-lettering, transactions, and observability in **Spring AMQP**.
