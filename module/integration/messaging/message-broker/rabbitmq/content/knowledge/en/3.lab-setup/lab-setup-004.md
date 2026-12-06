# Creating a Lab Account and Restricting the Guest Account

## Learning Objectives

After this lesson, you will be able to:

- Explain why RabbitMQ ships with a default `guest` account that only allows connections from the RabbitMQ node's loopback address.
- Create a dedicated user and virtual host for practicing exchanges, queues, bindings, and routing.
- Distinguish authentication from authorization, and `configure`/`write`/`read` permissions from Management UI access tags.
- Connect Java or Spring AMQP applications using a lab account instead of sharing an administrative account.
- Diagnose common errors involving login, vhost access, and operations on unauthorized resources.

## 1. Why Use a Dedicated Lab Account?

RabbitMQ is a **message broker**: sending applications (*publishers*) publish messages, the broker routes them via exchanges/bindings to queues, and receiving applications (*consumers*) process the messages. In asynchronous integration systems, a broker often serves multiple applications. Each application should have a clear identity and permission scope to avoid accidentally interfering with another service's resources.

Two concepts must be distinguished:

1. **Authentication:** the broker identifies who is connecting, for example via username and password.
2. **Authorization:** the broker decides whether an authenticated user may connect to a virtual host, declare queues, publish to an exchange, or consume from a queue.

A client can authenticate validly and still receive `ACCESS_REFUSED` because it lacks permission on a specific queue or exchange. Conversely, knowing a queue name does not grant permission to read messages from it.

In this lesson we will create a **virtual host** `rabbitmq_lab` and a **user** `lab_student`, then grant permissions only for resources whose names start with `lab.`. This setup is sufficient for running Java Client/Spring AMQP examples while demonstrating the **least privilege** principle.

## 2. The Default `guest` Account

Standard RabbitMQ installations typically include a default user named `guest` with password `guest`; this user usually carries the `administrator` tag and broad permissions on the default `/` vhost. Because these credentials are widely known, RabbitMQ **by default only allows `guest` to connect from the RabbitMQ node's own loopback address**.

### 2.1. Understanding "localhost" Properly

| Where the Client Runs | Is `guest` Allowed to Connect by Default? | Explanation |
|---|---|---|
| Same RabbitMQ node, connecting to loopback `127.0.0.1` | Usually yes | The broker sees the source address as loopback |
| Another machine on the same LAN | No | Source is not the broker's loopback |
| Another container or virtual machine | No, if the broker sees a non-loopback source | Each environment has its own network namespace |
| Browser on the host machine via Docker published ports | Should not be assumed yes | NAT/proxying can make the source address seen by the broker differ from loopback |
| Another node in a RabbitMQ cluster | No, if the source address is not the receiving node's loopback | Cluster membership does not bypass account restrictions |

This restriction belongs to the broker's `loopback_users` policy, not a specific feature of the Java Client or Spring AMQP. It applies whenever clients reach a RabbitMQ node across different network paths.

For example, suppose RabbitMQ runs inside Docker on a laptop. Even when a user opens `http://localhost:15672` on the host machine, the request may traverse Docker NAT, causing the broker to view it as a non-loopback connection relative to the container. Consequently, logging in as `guest` may be rejected even though the web UI loaded.

**Do not relax the policy to allow remote `guest` logins merely as a quick lab workaround.** In particular, never expose RabbitMQ ports externally while keeping default passwords. The right approach is to **create a new account with its own password and grant the needed permissions**.

## 3. Preparing RabbitMQ for Practice

This lesson assumes you have a running RabbitMQ node and permission to run `rabbitmqctl` on that node. You can use a native RabbitMQ install, a container, or the lab environment prepared in previous lessons.

If you don't have a broker yet and want to use Docker on a personal machine, the following example starts RabbitMQ with the Management UI and **exposes the two ports only on the host's loopback**:

```powershell
docker run -d --name rabbitmq-lab --hostname rabbitmq-lab -p 127.0.0.1:5672:5672 -p 127.0.0.1:15672:15672 rabbitmq:4-management
```

| Port | Role |
|---|---|
| `5672/TCP` | AMQP 0-9-1 listener, typically used by RabbitMQ Java Client/Spring AMQP |
| `15672/TCP` | HTTP Management UI when the `rabbitmq_management` plugin is enabled |

This example uses the `-management` image variant so the Management UI is available. If your machine already has RabbitMQ or a `rabbitmq-lab` container, **do not create another container with the same name or ports**; use the existing environment.

Verify the broker:

```powershell
docker ps
docker exec rabbitmq-lab rabbitmq-diagnostics ping
```

Commands below use `docker exec rabbitmq-lab` because the example names the container that way. If RabbitMQ is installed natively, run the `rabbitmqctl` part directly on the host/node. If your container has a different name, substitute your container name.

### Authentication and Authorization Flow

```mermaid
flowchart TD
    A[Java / Spring AMQP client] -->|Username + password| B[(RabbitMQ)]
    B --> C{Valid credentials?}
    C -->|No| D[Login rejected]
    C -->|Yes| E{Authorized for vhost?}
    E -->|No| F[Vhost access rejected]
    E -->|Yes| G{Authorized on exchange / queue?}
    G -->|Yes| H[Allow publish / consume / declare]
    G -->|No| I[ACCESS_REFUSED]
```

A **virtual host (vhost)** is a logical namespace for exchanges, queues, bindings, and access permissions. A vhost is not a virtual machine or an independent cluster; vhosts still share the underlying broker/cluster resources.

## 4. Creating a Virtual Host and Lab Account

We will use these illustrative values:

| Object | Value | Purpose |
|---|---|---|
| Vhost | `rabbitmq_lab` | Isolate lab resources |
| User | `lab_student` | Learner or demo application identity |
| Exchange | `lab.events` | Target where publishers send messages |
| Queue | `lab.hello` | Queue where consumers receive messages |
| Allowed name scope | `^lab[.].*` | Permit only resources prefixed with `lab.` |

### Step 1 — Create the Vhost

```powershell
docker exec rabbitmq-lab rabbitmqctl add_vhost rabbitmq_lab
docker exec rabbitmq-lab rabbitmqctl list_vhosts
```

The `rabbitmq_lab` vhost separates lab resources from the default `/` vhost. Creating a vhost does not automatically grant permissions to all users.

### Step 2 — Create the User with a Dedicated Password

```powershell
docker exec rabbitmq-lab rabbitmqctl add_user lab_student "REPLACE_WITH_STRONG_PASSWORD"
docker exec rabbitmq-lab rabbitmqctl list_users
```

**Replace** `REPLACE_WITH_STRONG_PASSWORD` with a strong practice password of your choice—never reuse `guest`/`guest`. The syntax above illustrates passing a password via CLI; command-line passwords may appear in terminal history or process lists. In shared/production environments, use secure secret-provisioning mechanisms supported by your RabbitMQ version, and never store real passwords in source code, shared labs, or repositories.

After adding the user, `list_users` shows the user and tags, **not the password**. A newly created user does not necessarily have access to any vhost yet.

### Step 3 — Grant Permissions on the Right Vhost

```powershell
docker exec rabbitmq-lab rabbitmqctl set_permissions -p rabbitmq_lab lab_student "^lab[.].*" "^lab[.].*" "^lab[.].*"
docker exec rabbitmq-lab rabbitmqctl list_user_permissions lab_student
docker exec rabbitmq-lab rabbitmqctl list_permissions -p rabbitmq_lab
```

The argument order for `set_permissions` is:

```text
rabbitmqctl set_permissions -p <vhost> <user> <configure-regex> <write-regex> <read-regex>
```

| Permission | Typical Purpose | Lab Example |
|---|---|---|
| `configure` | Declare/delete/modify resources where operations require configure rights | Declaring queue `lab.hello` or exchange `lab.events` |
| `write` | Publish to exchanges and certain binding operations | Sending messages to `lab.events` |
| `read` | Read/consume from queues and certain binding operations | Consumer reading `lab.hello` |

Permissions are checked **per operation on each resource**; an action like creating a binding may require combined permissions on both the exchange and the queue. The user is only granted permissions on `rabbitmq_lab`, not automatically on `/`.

The regex `^lab[.].*` matches names starting with `lab.` such as `lab.events` or `lab.hello`. It **does not match** `orders.events` or `private.queue`. Using `[.]` matches a literal dot; an unescaped `.` in regex would match any character.

A completely isolated lab sometimes uses three `.*` regexes to allow everything in a vhost. However, scoping by name as shown here teaches you how to avoid over-permissioning. In real systems, you can separate a user that only publishes to predefined exchanges from a user that only consumes from predefined queues, instead of giving both topology-declaration rights.

### Step 4 — Allow Management UI Access

```powershell
docker exec rabbitmq-lab rabbitmqctl set_user_tags lab_student management
docker exec rabbitmq-lab rabbitmqctl list_users
```

The `management` tag lets the user access the Management UI features permitted for that tag. **Tags do not replace `configure`/`write`/`read` permissions.** A user does not need `administrator` just to send and receive messages; business applications should not be granted high-privilege admin tags.

If you are using an installation without the Management plugin enabled, assigning the tag will not make the web UI appear on its own. Make sure `rabbitmq_management` is enabled and the web port is reachable per network policy.

## 5. Verifying the Account in the Management UI

With the sample Docker configuration, open:

`http://localhost:15672`

Sign in with username `lab_student` and **the password you created**, not `guest`. Select vhost `rabbitmq_lab`; create a `direct` exchange named `lab.events` and a queue named `lab.hello`, then create a binding from the exchange to the queue with routing key `lab.hello`.

**Expected outcome:** the user signs in to the UI, sees the permitted resources of `rabbitmq_lab`, and can create topology within the `lab.` scope. The user does not automatically have access to `/`; when attempting to create `private.queue` in `rabbitmq_lab`, the `configure` permission does not match so the broker rejects it.

Some authorization errors over AMQP will **close the channel**; if experimenting via Java, open a new channel before the next attempt.

If the management UI fails to load, inspect the container, port mapping, Management plugin, firewall, and listeners before assuming a wrong password. If the page loads but login fails, check username/password and broker logs. If login succeeds yet operations fail, check the **vhost** and **permission regexes**.

## 6. Connecting with the RabbitMQ Java Client

To test the lab account, you can use `com.rabbitmq:amqp-client` in a Java project. The program below uses AMQP 0-9-1 to declare an exchange/queue, create a binding, publish a message, and read it back.

First, set the `RABBITMQ_PASSWORD` environment variable to `lab_student`'s password in the app's runtime environment. Never hardcode passwords in source code.

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import com.rabbitmq.client.MessageProperties;

import java.nio.charset.StandardCharsets;

public class RabbitMqLabConnection {
    public static void main(String[] args) throws Exception {
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("RABBITMQ_PASSWORD is not set");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("rabbitmq_lab");
        factory.setUsername("lab_student");
        factory.setPassword(password);

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare("lab.events", BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare("lab.hello", true, false, false, null);
            channel.queueBind("lab.hello", "lab.events", "lab.hello");

            channel.confirmSelect();
            channel.basicPublish(
                    "lab.events",
                    "lab.hello",
                    MessageProperties.PERSISTENT_TEXT_PLAIN,
                    "Xin chao RabbitMQ".getBytes(StandardCharsets.UTF_8)
            );
            channel.waitForConfirmsOrDie(5_000);
            System.out.println("Broker confirmed publish");

            GetResponse response = channel.basicGet("lab.hello", false);
            if (response != null) {
                String body = new String(response.getBody(), StandardCharsets.UTF_8);
                System.out.println("Received: " + body);
                channel.basicAck(response.getEnvelope().getDeliveryTag(), false);
            }
        }
    }
}
```

**Explanation of key steps:**

- `factory.setVirtualHost("rabbitmq_lab")` ensures the client operates in the authorized resource namespace. Connecting to the default `/` vhost with this user would be rejected because no permissions were granted there.
- `exchangeDeclare`, `queueDeclare`, and `queueBind` require the corresponding permissions on `lab.*` resources.
- `basicPublish` sends the message to the exchange with routing key `lab.hello`. The binding routes the message to the queue.
- `confirmSelect` + `waitForConfirmsOrDie` demonstrates **publisher confirms**: the broker confirms handling the publish within that scope, which **does not prove a consumer executed business logic**.
- `basicGet("lab.hello", false)` reads one message using manual acknowledgement; `basicAck` acknowledges after the demo prints it. In real applications, only ack after business results are safely persisted and account for duplicate processing upon redelivery.

This program only demonstrates lab connectivity and permissions; it does not implement retries, dead-lettering, load limiting, business error handling, or quorum queue fault tolerance. Those topics belong to subsequent advanced lessons.

### Equivalent Configuration for Spring AMQP

In a Spring Boot app with the `spring-boot-starter-amqp` dependency, `application.yml` can be configured as follows:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: lab_student
    password: ${RABBITMQ_PASSWORD}
    virtual-host: rabbitmq_lab
```

`RabbitTemplate`, `@RabbitListener`, and Spring AMQP's queue/exchange declaration beans will use these connection settings. If Spring Boot runs **in another container**, `localhost` refers to the app container itself, not the RabbitMQ container: replace it with the RabbitMQ service name on the shared Docker network or a routable hostname.

## 7. Testing Granted and Denied Permissions

After verifying the user works, perform each test as `lab_student`:

| Test | Expected Result | Takeaway |
|---|---|---|
| Log in to UI with valid username/password | Succeeds if Management is enabled and tag is valid | Authentication and UI access rights |
| Connect via AMQP to `rabbitmq_lab` | Succeeds | User has permissions in the target vhost |
| Declare exchange `lab.events` | Succeeds | `configure` regex matches |
| Declare queue `lab.hello` | Succeeds | `configure` regex matches |
| Publish to `lab.events` | Succeeds if exchange exists | `write` regex matches |
| Read queue `lab.hello` | Succeeds if queue exists and holds a message | `read` regex matches |
| Declare queue `orders.private` | Rejected | `configure` regex does not match |
| Connect to vhost `/` without permissions | Rejected | Permissions are per-vhost |
| Use `guest` from another host/container | Rejected by default | Default user's loopback restriction |

**Distinguishing error categories:**

- *Cannot open TCP connection:* wrong hostname/port, broker stopped, firewall, network, listener, or TLS.
- *Login rejected:* wrong credentials, user does not exist, or `guest`/loopback policy blocking.
- *Correct password, but vhost invalid or unauthorized:* check `set_permissions -p ...`.
- *Connected, but `ACCESS_REFUSED` on declare/publish/consume:* check the actual resource name, `configure`/`write`/`read` regexes, and which permission the operation requires.

### CLI Commands to Inspect State

```powershell
docker exec rabbitmq-lab rabbitmqctl list_users
docker exec rabbitmq-lab rabbitmqctl list_vhosts
docker exec rabbitmq-lab rabbitmqctl list_user_permissions lab_student
docker exec rabbitmq-lab rabbitmqctl list_permissions -p rabbitmq_lab
docker exec rabbitmq-lab rabbitmqctl list_queues -p rabbitmq_lab name messages consumers
```

`list_queues` lists queues in the vhost along with their message and consumer counts. If `lab.hello` is missing, verify the program declared the right queue in the right vhost and ran successfully.

## 8. Security Principles Beyond the Lab Environment

The steps here are a starting point for learning authorization; when bringing RabbitMQ into real integration systems, you must:

1. **Never use `guest` for remote applications.** Each service or role should have its own user/credentials so permissions can be revoked without breaking other apps.
2. **Do not grant `administrator` out of habit.** A publisher sending to an existing exchange may not need `configure` or admin tags. A consumer only reading a queue generally does not need permission to create arbitrary resources.
3. **Design vhosts around environment/application boundaries.** Vhosts isolate logic and permissions, but do not isolate CPU/disk or prevent noisy-neighbor load impacts on the same cluster.
4. **Store passwords securely.** Use strong passwords and a secret manager or proper secret provisioning. Avoid committing passwords, tokens, or connection URIs with secrets to Git, and avoid printing them in logs.
5. **Restrict network access.** Expose AMQP and Management listeners only where genuinely needed; apply IP bindings, firewalls, and load balancers appropriately.
6. **Configure TLS when needed.** Password authentication does not encrypt traffic in transit. Over untrusted networks, use TLS and certificate validation.
7. **Monitor access and operations.** Track login failures, connection/channel counts, unexpected permissions, queue backlogs, consumer acknowledgements, publisher confirms, and processing latency.
8. **Test in a cluster.** Verify all nodes share consistent auth/authorization configs, how clients recover connections, and behavior during node unavailability.

### Cleaning Up Resources When Done

Only after verifying no application or lesson still needs `rabbitmq_lab`, you may delete **your own lab user and vhost**:

```powershell
docker exec rabbitmq-lab rabbitmqctl delete_user lab_student
docker exec rabbitmq-lab rabbitmqctl delete_vhost rabbitmq_lab
```

**Warning:** deleting a vhost deletes all exchanges, queues, bindings, and messages inside that vhost. Do not run cleanup commands if you are about to practice send/receive, publisher confirms, consumer acknowledgements, or retries in the same environment.

## 9. Self-Check Questions

**Q1.** When RabbitMQ runs in Docker on a personal machine, why might logging in as `guest` via `localhost:15672` sometimes fail?

**Hint:** The broker may see the connection originating through Docker networking/NAT rather than the RabbitMQ node's loopback.

**Q2.** Why is granting the `management` tag not enough for a user to declare queues?

**Hint:** Tags govern Management UI access; `configure` permissions inside the vhost are checked separately.

**Q3.** Does the regex `^lab[.].*` allow creating queue `orders.invoice`?

**Answer:** No. That queue does not begin with the `lab.` prefix.

**Q4.** A Spring Boot application uses the right credentials yet gets a permission error when publishing to `orders.events`. What should you inspect?

**Hint:** Check the vhost, whether the exchange exists, and whether the `write` regex matches `orders.events`. Under this lesson's configuration, that name falls outside the permitted scope.

**Q5.** Once a publish succeeds and the broker returns a publisher confirm, can we assume the consumer has updated the database?

**Answer:** No. Confirms cover the broker accepting the publish; business processing and consumer acknowledgement are separate stages.

## 10. Summary

RabbitMQ checks **client identity**, then checks the **vhost** and **operation permissions** before permitting declarations, publishes, or consumes. `configure`, `write`, and `read` permissions are enforced via regex per vhost; tags such as `management` control web UI capabilities and do not automatically grant resource permissions.

The default `guest` user has a loopback restriction to prevent remote abuse. For labs, the right practice is to create a **dedicated user, dedicated password, dedicated virtual host, and least-privilege permissions**, then connect using the RabbitMQ Java Client or Spring AMQP. This forms the basis for upcoming lessons on exchanges, routing, publisher confirms, consumer acknowledgements, retries/dead-lettering, quorum queues, and RabbitMQ operations.
