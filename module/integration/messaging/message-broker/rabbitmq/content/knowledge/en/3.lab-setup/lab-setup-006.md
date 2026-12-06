# Creating a Dedicated Virtual Host for an Application

In RabbitMQ, a **virtual host (vhost)** is a logical namespace for exchanges, queues, bindings, and access permissions. When multiple applications share a broker or cluster, creating a dedicated vhost prevents resource name collisions, misrouted messages, and overly broad permissions. This hands-on lab walks through creating a vhost, an application user, a send/receive flow, and verifying connectivity from Java or Spring AMQP.

This lesson belongs to the **Lab Environment** chapter of the **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ** module, focused on building asynchronous messaging systems with RabbitMQ. The lab output serves as the base for experimenting with publisher confirms, consumer acknowledgements, retries, dead-letter queues, quorum queues, load limiting, security, and cluster operations in later lessons.

## 1. Lab Objectives and Structure

After completing this lab, learners will be able to:

1. Create a dedicated vhost using the **Management UI** or **`rabbitmqctl`**.
2. Create an application user and restrict permissions by vhost and resource naming pattern.
3. Declare a direct exchange, a durable queue, and a binding inside the right vhost.
4. Send a test message, verify routing, and connect using the RabbitMQ Java Client or Spring AMQP.
5. Recognize errors caused by wrong vhost names, missing permissions, mismatched bindings, and wrong hostnames in Docker.
6. Explain the logical isolation boundaries and operational responsibilities of RabbitMQ.

Names used consistently throughout this lesson:

| Component | Lab Value |
| --- | --- |
| Application vhost | **lp-orders-dev** |
| Application user | **lp-orders-app** |
| Direct exchange | **lp.events** |
| Queue | **lp.jobs** |
| Binding/routing key | **jobs.created** |
| AMQP port | **5672** |
| Management UI port | **15672** |

Operational flow diagram:

~~~mermaid
flowchart TB
    P["Java / Spring AMQP Publisher"] -->|"jobs.created"| E
    subgraph B["RabbitMQ broker / cluster"]
        subgraph V["Vhost: lp-orders-dev"]
            E["Direct exchange: lp.events"]
            Q[("Queue: lp.jobs")]
            E -->|"binding jobs.created"| Q
        end
        R["Other vhost: /"]
    end
    Q --> C["Java / Spring AMQP Consumer"]
~~~

The publisher, exchange, queue, and consumer in this diagram all use **lp-orders-dev**. Other vhosts such as **/** do not automatically see or receive messages from these resources.

## 2. Preparing the RabbitMQ Environment

You need a running RabbitMQ instance, an account authorized to manage vhosts/users, and one of two management interfaces: the **Management UI** or **`rabbitmqctl`**. If your course or organization provides a broker, connect directly using the provided credentials; you do not need to spin up a new broker.

### 2.1. Running RabbitMQ with Docker (Optional)

On a machine with Docker Desktop and Docker Compose installed, create **compose.yaml** in your lab directory:

~~~yaml
services:
  rabbitmq:
    image: rabbitmq:4-management
    container_name: rabbitmq-lab
    hostname: rabbitmq-lab
    ports:
      - "127.0.0.1:5672:5672"
      - "127.0.0.1:15672:15672"
    environment:
      RABBITMQ_DEFAULT_USER: labadmin
      RABBITMQ_DEFAULT_PASS: ${RABBITMQ_ADMIN_PASSWORD}
    volumes:
      - rabbitmq_lab_data:/var/lib/rabbitmq

volumes:
  rabbitmq_lab_data:
~~~

Set **RABBITMQ_ADMIN_PASSWORD** to a strong password in your environment or a **.env** file (never commit it to Git):

~~~dotenv
RABBITMQ_ADMIN_PASSWORD=replace-with-a-strong-lab-password
~~~

Run:

~~~bash
docker compose up -d
docker compose ps
docker exec rabbitmq-lab rabbitmq-diagnostics ping
~~~

Once the broker is ready, open **http://localhost:15672** and log in as **labadmin** with your configured password. The **rabbitmq:4-management** image serves a lab environment with the web UI enabled; in real deployments, pin a tested image version, enable TLS, manage secrets, and restrict network access. The example binds ports to **127.0.0.1** so the service is not accidentally exposed to other machines.

**Volume note:** the default account environment variables apply when initializing broker data. If the volume already contains data, editing environment variables and restarting the container does not necessarily change an existing user's password. Update passwords through admin tools; never delete volumes if they still hold messages or resource definitions you need.

## 3. Step 1 — Create the Virtual Host

Choose either method below.

### Method A: Management UI

1. Log in to the **Management UI** with an admin account.
2. Navigate to **Admin → Virtual Hosts** (label/location may vary slightly across versions).
3. Select the add virtual host form, enter **lp-orders-dev**, and confirm.
4. Verify **lp-orders-dev** appears in the list.

Creating a vhost only creates the namespace; **application users do not have access to the new vhost** until permissions are explicitly granted.

### Method B: rabbitmqctl

With the containerized broker from the preparation step:

~~~bash
docker exec rabbitmq-lab rabbitmqctl add_vhost lp-orders-dev
docker exec rabbitmq-lab rabbitmqctl list_vhosts name
~~~

If RabbitMQ is installed natively on the host, run **rabbitmqctl** from the broker administration environment instead of **docker exec**. Check the list before creating to avoid re-running the command for an already existing vhost.

**Expected result:** the vhost list includes **lp-orders-dev**. RabbitMQ also typically has the default **/** vhost, which is its own separate namespace. A new vhost does not mean a separate RabbitMQ node or server is created.

## 4. Step 2 — Create the Application User and Grant Permissions

Do not use the admin account inside applications for publishing and consuming. This lab creates a dedicated user named **lp-orders-app**.

### 4.1. Create the User

Under **Admin → Users**, create:

| Field | Value |
| --- | --- |
| Username | **lp-orders-app** |
| Password | A new strong password chosen by the learner |
| Tags | Leave blank if only connecting over AMQP without UI admin needs |

Store the password in the **RABBITMQ_APP_PASSWORD** environment variable on the machine running Java/Spring. Never write real passwords in source code or shell command history. When creating users via CLI, use a secure password input method supported by your RabbitMQ version.

### 4.2. Grant Permissions in the Target Vhost

RabbitMQ assigns three main permission categories per **user + vhost** pair:

| Permission | Typical Role |
| --- | --- |
| **configure** | Declare or modify queue/exchange definitions where permitted |
| **write** | Publish to exchanges and perform write-scoped operations |
| **read** | Consume from queues and perform read-scoped operations |

In this lab, the app declares its own exchange, queue, and binding, so we use a regular expression allowing all three permissions on resources starting with **lp.**:

~~~text
configure: ^lp\..*
write:     ^lp\..*
read:      ^lp\..*
~~~

In the Management UI, select user **lp-orders-app**, choose vhost **lp-orders-dev** under **Permissions**, enter the three expressions above, and save. Or use the CLI after the user has been created:

~~~bash
docker exec rabbitmq-lab rabbitmqctl set_permissions -p lp-orders-dev lp-orders-app "^lp\..*" "^lp\..*" "^lp\..*"
docker exec rabbitmq-lab rabbitmqctl list_permissions -p lp-orders-dev
docker exec rabbitmq-lab rabbitmqctl list_user_permissions lp-orders-app
~~~

These commands are written on **one line** so they work in both Bash and PowerShell. The **^** anchors the start of the name; **lp\\.** matches the literal characters **lp.**; and **.*** matches the rest. Thus **lp.events** and **lp.jobs** are permitted, whereas **other.jobs** does not match.

Do not grant extra permissions on the **/** vhost merely to get the app connected. If the app cannot open a connection to **lp-orders-dev**, inspect the vhost name and existing permissions.

**Production note:** these permissions are designed for a lab that auto-declares its own topology. In real systems, operators often pre-create exchanges/queues/bindings and grant narrower permissions to publishers or consumers. Creating a binding can require combined permissions on the involved resources; do not assume every command needs only one of the three permission types.

## 5. Step 3 — Declare the Exchange, Queue, and Binding

To test routing, we need a **direct exchange** and a queue inside **lp-orders-dev**. With a direct exchange, a message with routing key **jobs.created** is routed to a queue bound with the matching binding key.

In the Management UI:

1. Select/filter to **vhost lp-orders-dev**.
2. Under **Exchanges**, declare exchange **lp.events**, type **direct**, **durable = true**, **auto-delete = false**.
3. Under **Queues and Streams**, declare queue **lp.jobs**, **durable = true**, **auto-delete = false**. For this lab, **classic** type is suitable.
4. Open the **lp.jobs** queue details page and locate **Bindings**.
5. Add a binding from exchange **lp.events** to queue **lp.jobs** with routing key **jobs.created**.
6. Verify the exchange, queue, and binding appear under the right vhost.

Inspect via CLI:

~~~bash
docker exec rabbitmq-lab rabbitmqctl list_exchanges -p lp-orders-dev name type durable
docker exec rabbitmq-lab rabbitmqctl list_queues -p lp-orders-dev name durable messages_ready consumers
docker exec rabbitmq-lab rabbitmqctl list_bindings -p lp-orders-dev
~~~

Standard AMQP bindings cannot span from an exchange in **lp-orders-dev** to a queue in **/**. Even if the same exchange/queue names appear in two vhosts, they remain two completely separate sets of resources.

## 6. Step 4 — Publish and Verify Routing

Before writing Java code, you can test sending a message directly in the Management UI:

1. Select vhost **lp-orders-dev** and open exchange **lp.events**.
2. Under **Publish message**, enter routing key **jobs.created**.
3. Enter the JSON payload:

~~~json
{
  "eventId": "lab-001",
  "eventType": "jobs.created",
  "jobId": "JOB-1001",
  "source": "rabbitmq-vhost-lab"
}
~~~

4. Publish the message.
5. Open queue **lp.jobs**. With no consumer running, **messages_ready** normally increases by one.
6. Use **Get messages** to inspect the payload. Choose the right ack/requeue mode: acking removes the message from the queue, whereas requeuing puts it back for a consumer to receive.

If an active consumer is already running, **messages_ready = 0** does not mean publishing failed: the consumer may have received and acked it immediately. Check consumer logs and publish/deliver/ack rates.

To inspect queue metrics:

~~~bash
docker exec rabbitmq-lab rabbitmqctl list_queues -p lp-orders-dev name messages_ready messages_unacknowledged consumers
~~~

**If the exchange receives the message but the queue does not:** check the vhost, exchange name, exchange type, routing key, and binding key. Being accepted by an exchange does not automatically mean a message was routed to a queue; later lessons cover publisher confirms, publisher returns, and handling unroutable messages.

## 7. Step 5 — Connect from the RabbitMQ Java Client

In a Java project with the **com.rabbitmq:amqp-client** dependency, the example below publishes a message to vhost **lp-orders-dev**:

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.MessageProperties;
import java.nio.charset.StandardCharsets;

public class VhostPublishDemo {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("lp-orders-dev");
        factory.setUsername("lp-orders-app");
        factory.setPassword(System.getenv("RABBITMQ_APP_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare("lp.events", "direct", true);
            channel.queueDeclare("lp.jobs", true, false, false, null);
            channel.queueBind("lp.jobs", "lp.events", "jobs.created");

            String payload = "{\"eventId\":\"lab-java-001\","
                + "\"jobId\":\"JOB-1002\"}";
            channel.basicPublish(
                "lp.events",
                "jobs.created",
                MessageProperties.PERSISTENT_TEXT_PLAIN,
                payload.getBytes(StandardCharsets.UTF_8)
            );
            System.out.println("Published to lp-orders-dev");
        }
    }
}
~~~

Before running, set the **RABBITMQ_APP_PASSWORD** environment variable for the Java process to the password you created. When running the app on your machine against Docker with published ports, **localhost** works. If Java runs inside another container, **localhost** points to that container itself; when containers share a Docker network, usually use the service hostname **rabbitmq**.

The crucial line is **factory.setVirtualHost("lp-orders-dev")**: the vhost is selected when establishing the connection, not when calling **basicPublish**. `exchangeDeclare`, `queueDeclare`, and `queueBind` execute within that connection's vhost scope. Setting persistent delivery helps retain messages across certain restarts alongside proper resource config, yet **is not enough for safe publishing**: for instance, publisher confirms are not enabled here, nor are publish failures, dropped connections, or unroutable messages handled.

## 8. Step 6 — Connect with Spring Boot and Spring AMQP

With Spring Boot, add the **spring-boot-starter-amqp** dependency. Configure **application.yml**:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: lp-orders-dev
    username: lp-orders-app
    password: ${RABBITMQ_APP_PASSWORD}
~~~

Below is an illustrative Spring AMQP configuration (imports omitted to focus on RabbitMQ):

~~~java
@Configuration
public class RabbitLabTopology {
    @Bean
    public DirectExchange labEvents() {
        return new DirectExchange("lp.events", true, false);
    }

    @Bean
    public Queue labJobs() {
        return QueueBuilder.durable("lp.jobs").build();
    }

    @Bean
    public Binding labJobsBinding(Queue labJobs, DirectExchange labEvents) {
        return BindingBuilder.bind(labJobs)
            .to(labEvents)
            .with("jobs.created");
    }
}
~~~

Exchange, queue, and binding beans can be automatically declared by Spring AMQP when a suitable `RabbitAdmin` is present. If the application performs declarations, the user needs the corresponding permissions—that is why the lab granted **configure** permission.

Add a publisher and consumer:

~~~java
@Component
public class RabbitLabRunner implements CommandLineRunner {
    private final RabbitTemplate template;

    public RabbitLabRunner(RabbitTemplate template) {
        this.template = template;
    }

    @Override
    public void run(String... args) {
        template.convertAndSend(
            "lp.events", "jobs.created", "JOB-SPRING-001"
        );
    }
}

@Component
public class RabbitLabConsumer {
    @RabbitListener(queues = "lp.jobs")
    public void handle(String jobId) {
        System.out.println("Received job: " + jobId);
    }
}
~~~

When running successfully, the application console should log a line like **Received job: JOB-SPRING-001**. **CommandLineRunner** sends another message every time the app restarts—handy for a demo, though not a production event-publishing pattern.

Under the Spring AMQP listener container's normal **AUTO** acknowledge mode, the framework acks when the listener completes without error. If the listener throws an exception, requeue, reject, or retry behavior depends on container settings. Creating a vhost does not alter ack or retry semantics.

If an application must use multiple vhosts simultaneously, create a **separate ConnectionFactory per vhost** and wire each `RabbitTemplate` or listener container to the appropriate factory. An already-open connection/channel cannot switch vhosts on a per-send basis.

## 9. Step 7 — Verify Permission Boundaries and Isolation Scope

Verify the following:

1. List exchanges and queues in **lp-orders-dev**: you should see **lp.events** and **lp.jobs**.
2. Switch the Management UI to vhost **/**: those two resources do not appear there.
3. Inspect permissions for **lp-orders-app**: it should only have permissions in **lp-orders-dev**.
4. Configure a client to try connecting to vhost **/** as **lp-orders-app**; without permissions on **/**, the broker rejects opening the connection. Afterward, restore the config to **lp-orders-dev**.

~~~bash
docker exec rabbitmq-lab rabbitmqctl list_exchanges -p lp-orders-dev name type
docker exec rabbitmq-lab rabbitmqctl list_queues -p lp-orders-dev name messages_ready
docker exec rabbitmq-lab rabbitmqctl list_user_permissions lp-orders-app
~~~

RabbitMQ includes built-in system exchanges inside every vhost, so do not expect vhost **/** to be completely empty. What to verify is that **resources you created in lp-orders-dev do not leak into or share namespaces with other vhosts**.

### Lab Permissions vs. Production Runtime Permissions

Our app currently holds all three **configure/write/read** permissions matching the **lp.** prefix to simplify self-declaring topology. In production, separate responsibilities:

| Component | Typical Permissions Needed When Topology Is Pre-Provisioned |
| --- | --- |
| Publisher | **write** on target exchanges; no need to create queues |
| Consumer | **read** on target queues; no need to create exchanges |
| Bootstrap/deploy account | **configure** and the permissions required to declare bindings |

Permissions must cover operations frameworks execute at startup, not just publish/consume calls visible in business code. Never grant **.\*** on every resource in every vhost as a quick fix.

## 10. Common Troubleshooting

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| **ACCESS_REFUSED** when opening connection | Wrong user/password or missing vhost permissions | Check vhost name, user, and **list_user_permissions** |
| **NOT_FOUND** when using an exchange | Exchange not declared in current vhost | Check **lp.events** in **lp-orders-dev** |
| **ACCESS_REFUSED** during declare/bind | Regex disallows resource or operation needs combined permissions | Inspect **configure/write/read** permissions on the resources |
| **PRECONDITION_FAILED** on redeclare | Properties differ from existing exchange/queue | Match **durable**, type, and arguments; avoid deleting queues with data |
| Publish succeeds, yet queue receives nothing | Routing key or binding mismatch | Check **jobs.created** on both publisher and binding |
| **messages_ready = 0** | Consumer already consumed and acked immediately | Check consumer logs, **messages_unacknowledged**, and deliver/ack metrics |
| App in container uses **localhost:5672** and fails | Pointing at the app container itself | Use service hostname **rabbitmq** on the shared network |
| Changed Compose password, but old one still applies | Account already exists in persistent volume | Change via admin tools; preserve data you need |

If an error happens **immediately when opening a connection**, check host, port, TLS, username, password, and vhost. If an error occurs **after the connection is open**, inspect resource permissions, exchanges/queues/bindings, and consumer state. Separating those two stages pinpoints the real issue instead of over-granting permissions.

## 11. Security, Operations, and Limitations of Vhosts

A vhost **isolates resource names and access permissions**, yet **does not create a separate physical broker**. Two vhosts on the same cluster still share CPU, RAM, disk, and network, and both can be affected by disk/memory alarms, node failures, or cluster configuration changes.

When building real environments:

| Concern | Recommendation |
| --- | --- |
| **Vhost naming** | Clearly reflect application and environment, e.g., **orders-dev**, **orders-prod** |
| **Accounts** | Dedicated user per app/role; avoid admin accounts for runtime apps |
| **Passwords and TLS** | Store in a secret manager or secure env vars; encrypt and verify connections as required |
| **Permissions** | Scope to specific vhosts and resource patterns; typically separate topology management |
| **Management UI** | Restrict network exposure and administrative accounts |
| **Load limiting** | Monitor queue counts, connections, backlogs, prefetch, and memory/disk alarms |
| **Reliability** | Design publisher confirms, consumer acknowledgements, bounded retries, and DLQs |
| **Availability** | Evaluate classic vs. quorum queues, node counts, and cluster policies |
| **Environment separation** | Use separate clusters when stronger resource and fault-domain isolation is needed |

**Never treat deleting a vhost as a casual reset operation.** Deleting a vhost destroys all exchanges, queues, bindings, and messages inside it. When cleaning up a lab, identify exact test resources and ensure no other application uses them before acting.

## 12. Acceptance Checklist

Check off each item after verifying it yourself:

- [ ] Vhost **lp-orders-dev** appears in the vhost list.
- [ ] Account **lp-orders-app** was created with its own password.
- [ ] User has permissions on **lp-orders-dev** and needs none on **/**.
- [ ] Exchange **lp.events** is a direct exchange in the right vhost.
- [ ] Queue **lp.jobs** exists and is declared durable.
- [ ] Binding **jobs.created** links the exchange to the queue.
- [ ] Published a message and observed its payload in the queue or consumer logs.
- [ ] Java/Spring AMQP connects using vhost **lp-orders-dev**.
- [ ] Verified resources in the new vhost do not share a namespace with **/**.
- [ ] Able to explain why vhosts do not replace TLS, granular authorization, monitoring, or separate clusters.

## 13. Extension Exercises

1. Create vhost **lp-orders-test**, declare a queue also named **lp.jobs**, then publish a message into **lp-orders-dev**. Explain why the queue in **lp-orders-test** does not automatically receive this message.
2. Create a user with only **read** permission on queue **lp.jobs** in **lp-orders-dev** after topology exists. Try consuming and try declaring a new exchange to compare behavior; pay attention to extra operations performed by frameworks.
3. Change the binding key to **jobs.updated** while keeping the publisher sending **jobs.created**, and observe what happens. Restore the proper key and retest.
4. Pause the consumer, publish several messages, watch **messages_ready** and **messages_unacknowledged**, then restart the consumer to observe load buffering.
5. Discuss how to add DLQ, retries, and quorum queues to the same vhost, along with the limitations of hosting multiple vhosts on a single cluster.

### Key Takeaway

**Creating a dedicated virtual host is the first step toward scoping how applications use RabbitMQ.** A complete lab covers: creating a vhost, granting user permissions, declaring an exchange/queue/binding, testing publish and consume, and configuring Java/Spring AMQP to select the right vhost at connection time. Vhosts isolate namespaces and permissions; reliability, load control, and fault tolerance must still be engineered through publisher confirms, acknowledgements, retries, DLQs, quorum queues, security, and cluster operations.
