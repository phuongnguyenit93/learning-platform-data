# Configuring Host, Port, Virtual Host, and Connection Credentials

In the **Setup** chapter of **SPRING_AMQP**, the first step for Spring Boot to use **RabbitTemplate** and **@RabbitListener** is establishing a proper connection to RabbitMQ. The **host**, **port**, **virtual host (vhost)**, **username**, and **password** parameters determine which broker the application connects to, which resource space it enters, and what actions it is allowed to perform.

This lesson walks through configuring a working end-to-end connection: running RabbitMQ, declaring connection properties in Spring Boot, sending messages with RabbitTemplate, receiving them with @RabbitListener, and troubleshooting common connection errors. This lays the groundwork for learning exchanges, queues, bindings, delivery confirmations, retries, dead-lettering, transactions, and monitoring asynchronous processing.

## 1. The Five Key Connection Parameters

~~~mermaid
flowchart LR
    A["Spring Boot<br/>RabbitTemplate / @RabbitListener"] -->|"AMQP / TCP"| C["ConnectionFactory<br/>host + port + credentials + vhost"]
    C --> B["RabbitMQ broker<br/>port 5672 (AMQP)"]
    B --> V["Virtual host: app_dev"]
    V --> E["Exchange"]
    E --> Q["Queue"]
    M["Admin browser"] -.->|"HTTP: port 15672"| B
~~~

| Property | Meaning | Local environment example |
|---|---|---|
| **host** | DNS name or IP address of the machine/container running RabbitMQ | **localhost** |
| **port** | Port accepting AMQP protocol connections | **5672** |
| **virtual-host** | Logical namespace containing exchanges, queues, bindings, and access permissions | **app_dev** |
| **username** | RabbitMQ account used to authenticate the application | **learn_amqp** |
| **password** | Password for the RabbitMQ account | Provided via environment variable |

Do not confuse the two common ports:

- **5672**: AMQP over TCP, the port Spring AMQP applications typically use.
- **15672**: HTTP for the RabbitMQ Management UI, used when opening the admin interface in a browser while the Management plugin is active.
- **5671**: AMQPS port typically used when the broker is configured for AMQP over TLS. This port only works if a TLS listener has been configured.

**A virtual host is not a hostname.** A single broker can have multiple independent vhosts, such as **app_dev** and **app_prod**. A queue **orders.q** in **app_dev** is a different resource from a queue with the same name in **app_prod**. An application cannot automatically access queues in another vhost over the same connection.

RabbitMQ has a default vhost of **/**. To use it, configure **virtual-host: "/"**; do not infer the vhost from the machine name or project directory.

## 2. Preparing RabbitMQ for the Development Environment

You can use an existing RabbitMQ broker or run a local broker with Docker Compose. The following example creates the account **learn_amqp**, test password **dev_only_123**, and vhost **app_dev**.

~~~yaml
# compose.yaml
services:
  rabbitmq:
    image: rabbitmq:4-management
    hostname: rabbitmq
    environment:
      RABBITMQ_DEFAULT_USER: learn_amqp
      RABBITMQ_DEFAULT_PASS: dev_only_123
      RABBITMQ_DEFAULT_VHOST: app_dev
    ports:
      - "5672:5672"
      - "15672:15672"
    volumes:
      - rabbitmq_data:/var/lib/rabbitmq

volumes:
  rabbitmq_data:
~~~

Start the broker in the directory containing the Compose file:

~~~bash
docker compose up -d
docker compose ps
~~~

Open **http://localhost:15672** and log in with **learn_amqp / dev_only_123**. In the management UI, verify that the **app_dev** vhost exists and that the **learn_amqp** user has permissions on that vhost.

Hardcoded password values shown here are **only for local practice**. For shared or production environments, use a secret manager or your deployment platform's secret injection mechanism; avoid committing real passwords to Git.

**Note on volumes:** the **RABBITMQ_DEFAULT_USER**, **RABBITMQ_DEFAULT_PASS**, and **RABBITMQ_DEFAULT_VHOST** variables set defaults when RabbitMQ's database is first initialized. If the volume already contains data from a previous run, changing these variables will not necessarily update existing users/vhosts. In that case, inspect or adjust them directly using administrative tools rather than deleting a volume that holds data.

### 2.1. Host changes depending on where the application runs

| Where does Spring Boot run? | Typical host to use | Why? |
|---|---|---|
| On your personal machine, with RabbitMQ publishing port 5672 to the host | **localhost** | Docker port mapping forwards the connection to the broker |
| Inside a container on the same Docker Compose network as RabbitMQ | **rabbitmq** | Compose DNS resolves the service by name |
| On another server | Accessible DNS/IP of the broker | **localhost** would point to the machine running the app itself |
| Inside Kubernetes | DNS of the RabbitMQ Service | The application accesses it via the in-cluster Service |

If **Spring Boot runs inside a container**, **localhost** refers to the Spring Boot container, not the RabbitMQ container. This is one of the most common causes of **Connection refused** errors even while RabbitMQ is running.

## 3. Adding Spring AMQP to Spring Boot

For a Maven project using Spring Boot, add the starter:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
~~~

The starter provides RabbitMQ integration, RabbitTemplate, listener containers, and connection configuration. When the starter and appropriate properties are present, Spring Boot auto-configures **ConnectionFactory**, **RabbitTemplate**, and standard listener components.

At the implementation level:

- **ConnectionFactory** manages creating and reusing connections/channels to RabbitMQ.
- **RabbitTemplate** uses ConnectionFactory to send messages or perform certain AMQP operations.
- **@RabbitListener** receives messages through a listener container, which also uses a connection to the broker.
- **Exchanges, queues, and bindings** are declared inside the **vhost** selected by the connection. Even with the right host and credentials, using the wrong vhost can still prevent the application from finding the expected queues.

Normally, you only need to configure **spring.rabbitmq** properties. There is no need to write a custom **ConnectionFactory** unless you have special requirements.

## 4. Configuring application.yml

Example **src/main/resources/application.yml** file:

~~~yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    virtual-host: ${RABBITMQ_VHOST:app_dev}
    username: ${RABBITMQ_USERNAME:learn_amqp}
    password: ${RABBITMQ_PASSWORD}
    connection-timeout: 10s
    requested-heartbeat: 30s
~~~

Spring Boot resolves the **${ENV_NAME:default}** syntax in order: reading the value from the environment if present, otherwise falling back to **default**. In particular, **${RABBITMQ_PASSWORD}** has no default value, so you must supply the password from the environment or an equivalent configuration source.

The example above matches the Docker Compose broker in section 2. For an application running on your local machine, the only required environment variable setup is:

**Linux/macOS (terminal shell):**

~~~bash
export RABBITMQ_PASSWORD='dev_only_123'
~~~

**Windows PowerShell:**

~~~powershell
$env:RABBITMQ_PASSWORD = 'dev_only_123'
~~~

After setting the environment variable, run the Spring Boot application from the same shell environment or configure the variable in your IDE's Run/Debug settings. If RabbitMQ and the application are on the same Docker Compose network, also set **RABBITMQ_HOST=rabbitmq**.

### 4.1. Meaning of Spring Boot properties

| Property | Illustrative value | Role |
|---|---|---|
| **spring.rabbitmq.host** | **localhost** | Broker address |
| **spring.rabbitmq.port** | **5672** | AMQP connection port |
| **spring.rabbitmq.virtual-host** | **app_dev** | Selects the exchange/queue/binding namespace |
| **spring.rabbitmq.username** | **learn_amqp** | Application identity |
| **spring.rabbitmq.password** | Environment variable | Authenticates identity |
| **spring.rabbitmq.connection-timeout** | **10s** | Timeout limit when opening a connection |
| **spring.rabbitmq.requested-heartbeat** | **30s** | Proposed AMQP heartbeat interval to detect interrupted connections |

The **requested-heartbeat** parameter helps both sides detect certain connection drops; it does **not** replace ACKs, publisher confirms, or message retry mechanisms.

Beyond YAML syntax, you can use Spring Boot environment variables directly, such as **SPRING_RABBITMQ_HOST**, **SPRING_RABBITMQ_PORT**, **SPRING_RABBITMQ_VIRTUAL_HOST**, **SPRING_RABBITMQ_USERNAME**, and **SPRING_RABBITMQ_PASSWORD**. Stick to one consistent configuration source to avoid confusion over which value takes effect.

### 4.2. Configuring multiple broker addresses

If you need to declare multiple RabbitMQ endpoints, Spring Boot supports the **spring.rabbitmq.addresses** property:

~~~yaml
spring:
  rabbitmq:
    addresses: ${RABBITMQ_ADDRESSES:rabbit-1.example:5672,rabbit-2.example:5672}
    virtual-host: ${RABBITMQ_VHOST:app_dev}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
~~~

When **addresses** is used, this list takes precedence over a single **host/port** pair. The addresses must point to actual compatible RabbitMQ nodes/endpoints; supplying multiple addresses **does not automatically create a cluster** or guarantee message replication across nodes.

If you use an AMQP URI to declare the connection, special characters in username, password, and vhost must be properly URI-encoded. For basic setups, individual properties are usually easier to inspect.

## 5. Virtual Host and Account Permissions

A user may log in to RabbitMQ successfully and still **not be permitted to access a vhost**. RabbitMQ separates authentication from authorization.

~~~mermaid
flowchart TD
    A["Application requests connection"] --> B{"Is host:port reachable?"}
    B -->|"No"| C["Check DNS, network, listener, and firewall"]
    B -->|"Yes"| D{"Valid username/password?"}
    D -->|"No"| E["Authentication error"]
    D -->|"Yes"| F{"Does vhost exist and user has permission?"}
    F -->|"No"| G["Vhost access error"]
    F -->|"Yes"| H["Can use exchanges/queues per specific permissions"]
~~~

With the user and vhost initialized by Docker Compose in section 2, the test user can access the **app_dev** vhost. When creating accounts manually on another broker, an administrator must grant permissions explicitly.

Example commands run with **rabbitmqctl** in RabbitMQ's management environment:

~~~bash
rabbitmqctl add_vhost app_dev
rabbitmqctl add_user app_worker 'replace-with-a-secret'
rabbitmqctl set_permissions -p app_dev app_worker '.*' '.*' '.*'
~~~

The last three expressions of **set_permissions** correspond to **configure**, **write**, and **read** permissions. The regex pattern `.*` matches all resource names in the vhost and is **only suitable for illustration or practice**. In production, restrict permissions by exchange/queue and the service's specific role.

If the **app_dev** vhost or **app_worker** user already exists, the corresponding **add_vhost/add_user** commands may report that they already exist. Do not re-run creation commands without checking broker state.

Some organizational principles:

- Each environment or application group can use its own vhost to reduce resource mix-ups.
- Use dedicated application accounts, granting permissions only on the required vhosts and resources.
- An account that only publishes to an exchange does not necessarily need the same permissions as a listener reading from a queue.
- A vhost is a resource-management and authorization boundary; it is **not** a separate physical broker or an absolute performance-isolation mechanism.

**The guest account:** RabbitMQ usually creates an initial **guest/guest** account and restricts it by default to loopback connections. As a result, applications from another machine or container may be rejected even with the right password. Create a dedicated user such as **learn_amqp** instead of relaxing guest access restrictions.

## 6. Verifying with RabbitTemplate and @RabbitListener

An application starting up successfully is **not enough to prove** the entire configuration works. Depending on when connections are opened, network or authorization errors may only surface when a producer, listener, or queue declaration actually connects to the broker. Run a full round-trip send and receive test.

### 6.1. Declare a queue for verification

~~~java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableRabbit
public class RabbitSetupConfig {
    public static final String CHECK_QUEUE = "setup.connection.check.q";

    @Bean
    public Queue connectionCheckQueue() {
        return QueueBuilder.durable(CHECK_QUEUE).build();
    }
}
~~~

In a standard Spring Boot setup, Spring AMQP's **RabbitAdmin** can automatically declare this queue bean on the broker once connected. The queue is created **inside the app_dev vhost**, because ConnectionFactory selected that vhost. A durable queue survives a RabbitMQ restart, though message durability also depends on message type and delivery guarantee strategies.

### 6.2. Send a message when the application is ready

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SetupProbePublisher {
    @Bean
    ApplicationRunner publishProbe(RabbitTemplate rabbitTemplate) {
        return args -> rabbitTemplate.convertAndSend(
                "",
                RabbitSetupConfig.CHECK_QUEUE,
                "hello-from-spring-amqp"
        );
    }
}
~~~

The first argument is **""** (the empty name of the default exchange), and the second argument is the **routing key** matching the queue name. In RabbitMQ, the default exchange routes messages to a queue by queue name when that queue exists.

This approach is used to verify minimal connection configuration. In the exchanges and bindings lesson, you can replace the default exchange with self-declared direct/topic exchanges.

### 6.3. Receive the message via @RabbitListener

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class SetupProbeListener {
    @RabbitListener(queues = RabbitSetupConfig.CHECK_QUEUE)
    public void receive(String body) {
        System.out.println("RabbitMQ received: " + body);
    }
}
~~~

Start the application containing these three classes and the configuration from section 4. If the connection, vhost, and permissions are all correct, the listener will log output similar to:

~~~text
RabbitMQ received: hello-from-spring-amqp
~~~

Spring Boot's default listener is typically configured so the container automatically ACKs after successful processing (**AcknowledgeMode.AUTO**); this is not broker-side auto-ACK upon delivery. This test only verifies the basic connection flow and does not test manual ACK, retries, or connection loss handling.

In the RabbitMQ Management UI, select the **app_dev** vhost, locate the **setup.connection.check.q** queue, and observe the consumer along with the **Ready/Unacked** metrics. With a simple example, the message may be consumed very quickly so no backlog is visible.

**If publishing fails while RabbitMQ is running:** check whether Spring Boot is using the right username, password, and vhost. **If publishing succeeds but the listener does not receive anything:** check the queue in the right vhost, the listener container, read permissions, and application error logs.

## 7. Common Errors and How to Identify Causes

| Symptom / error | Likely possibilities | How to check |
|---|---|---|
| **Connection refused** | Wrong host/port; broker not listening; port not published | Check container, port 5672, firewall, and address in use |
| **UnknownHostException** | Hostname cannot be resolved | Use DNS appropriate for the environment; in Compose use service name **rabbitmq** |
| **ACCESS_REFUSED - Login was refused** | Wrong username/password, restricted user, or user does not exist | Check user, secret, and restrictions on **guest** |
| **access to vhost ... refused** | Vhost does not exist or user lacks permissions | Verify exact vhost name and user permissions on that vhost |
| **NOT_FOUND - no queue** | Queue has not been declared or is being looked up in a different vhost | Check queue name, declaration process, and current vhost |
| **access to queue/exchange refused** | User lacks read/write/configure permissions | Check permission patterns against the exact resource |
| **SSLHandshakeException** | TLS mismatch, invalid certificate/trust | Check TLS port, enable TLS properly on the client, and verify certificates |
| Opening **localhost:5672** in a browser shows no UI | Using AMQP port instead of HTTP Management port | Open **http://localhost:15672** |

When using Docker Compose from section 2, helpful inspection commands include:

~~~bash
docker compose ps
docker compose logs rabbitmq
docker compose exec rabbitmq rabbitmq-diagnostics listeners
docker compose exec rabbitmq rabbitmqctl list_vhosts
docker compose exec rabbitmq rabbitmqctl list_permissions -p app_dev
~~~

**Do not print or share logs containing real passwords** in public channels. If the broker is provided by a managed service, perform equivalent checks via that service's console or API.

### 7.1. Connection succeeds but sending/receiving still fails

Do not draw conclusions solely from being able to log into the Management UI. That is an HTTP connection, whereas Spring AMQP uses a separate AMQP connection. Both may authenticate against RabbitMQ, yet go through different ports, network paths, and operation permissions.

Moreover, opening a connection successfully does not prove messages were routed to a queue or processed completely. Later steps also require **routing keys/bindings**, **publisher confirms/returns**, **consumer acknowledgements**, retries, DLQs, and deduplication depending on the system's reliability targets.

## 8. Secure Connections and Real-World Operations

### 8.1. Connecting over TLS

When RabbitMQ is configured for AMQPS, you can enable TLS on the client and use the port exposed by the broker; the standard port is **5671**:

~~~yaml
spring:
  rabbitmq:
    host: rabbitmq.example.internal
    port: 5671
    virtual-host: app_prod
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    ssl:
      enabled: true
~~~

This example assumes RabbitMQ already has a **TLS listener**, a valid server certificate, and that the application trusts that certificate chain. Environments using internal CAs or mutual TLS must configure the corresponding truststore/certificates. Do not disable certificate or hostname verification as a "quick fix" for connection errors.

### 8.2. Distinguishing reconnection from message retry

- **Connection recovery:** the application and library can attempt to reconnect when the broker/network is interrupted; host/port/TLS settings must be valid for this mechanism to work.
- **Publisher confirm:** tells you whether the broker confirmed a publish under the configured mechanism; does not mean a consumer has finished processing it.
- **Consumer ACK:** informs the broker that a delivery has been processed according to the listener's policy.
- **Message retry and DLQ:** handles failures when message-consumption logic fails; attempt counts must be bounded to avoid infinite failure loops.
- **Idempotency:** necessary because un-ACKed deliveries may be redelivered after a connection failure.

Setting host, port, vhost, and credentials accurately is a **necessary condition**, not yet sufficient for reliable asynchronous processing.

### 8.3. Managing configuration per environment

A common deployment layout:

| Environment | Host | Virtual host | Account |
|---|---|---|---|
| Local | **localhost** or **rabbitmq** | **app_dev** | Dedicated user for learning/dev |
| Staging | Staging broker DNS | **app_staging** | Staging application user |
| Production | Production broker DNS/service | **app_prod** | Dedicated user, centrally managed secret |

Avoid hardcoding production details in source code. You can use Spring Boot profiles, environment variables, or a secret manager; when switching environments, verify **host, port, vhost, username, password**, TLS protocol, and broker permissions.

## 9. Hands-On Practice Exercises

1. Run RabbitMQ with **app_dev** as in section 2, start Spring Boot locally, and verify the listener receives **hello-from-spring-amqp**.
2. Change **RABBITMQ_VHOST** to a non-existent vhost. Record the error message and explain why the broker is still running yet the application cannot reach any queue.
3. Restore the vhost and intentionally set an incorrect **RABBITMQ_PASSWORD**. Compare the authentication error with the network error produced when changing **port** to a port where nothing is listening.
4. Put the application on the same Compose network as RabbitMQ and change **RABBITMQ_HOST** from **localhost** to **rabbitmq**. Explain Compose DNS.
5. Create a new vhost and dedicated account, granting only minimal required permissions; try publishing and consuming to observe permission boundaries.
6. In the Management UI, look up queues across two different vhosts (if created) and explain why having the same queue name does not mean sharing the same data.

**Self-check:** if you can see the broker at **http://localhost:15672** but Spring Boot cannot connect to **localhost:5672**, what should you verify first? If the login credentials are correct yet access to **app_dev** is refused, why might changing the password fail to solve it?

## 10. Key Takeaways

- **Host + port** locate RabbitMQ's AMQP listener; **vhost** selects the resource namespace; **username/password** authenticate the application, and user permissions decide allowed operations.
- **localhost**, **rabbitmq**, and remote broker DNS names are only valid in specific network contexts; check where the application actually runs.
- **5672** is for AMQP, **15672** is for the Management UI, and **5671** is typically for AMQPS when TLS is configured.
- **spring.rabbitmq** is the standard configuration point in Spring Boot; supply passwords via environment variables/secrets and use dedicated accounts for applications.
- Verify connectivity with an **actual publish + consume** round trip before building exchanges/bindings, delivery confirmations, retries, DLQs, and error handling for asynchronous systems.
