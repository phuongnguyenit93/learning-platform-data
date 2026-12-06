# Running RabbitMQ with Docker and Docker Compose

## 1. Objectives and Lab Outcomes

RabbitMQ is a message broker that helps application components exchange messages via **exchanges**, **queues**, and **bindings**. Before writing publishers/consumers in Java or Spring AMQP, you need a broker running reliably that you can inspect.

In this lesson in the **Lab Environment** chapter, we will spin up a local RabbitMQ instance using **Docker**, inspect the management UI, manually send and receive a message, and then switch to **Docker Compose** for a savable, repeatable configuration. This lays the groundwork for lessons on routing, publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limiting, security, and cluster operations.

After completing this lesson, you will be able to:

1. Distinguish the AMQP connection port from the RabbitMQ Management UI port.
2. Start and stop RabbitMQ using a single `docker run` command.
3. Start RabbitMQ using `docker compose up -d` with a named volume and healthcheck.
4. Create a queue and send/receive messages via the Management UI.
5. Verify the broker using the Docker CLI and `rabbitmq-diagnostics`.
6. Connect a Java/Spring AMQP application from the host machine or from a container on the same Compose network.
7. Diagnose common errors involving ports, authentication, volumes, and broker readiness timing.

> **Scope:** This is a **single-node** learning environment using unencrypted HTTP/AMQP and sample credentials on a personal machine. This guide does not set up clustering, TLS, or production deployment.

## 2. Preparing the Environment

### 2.1. Required Tools

- A running **Docker Engine**, for example via Docker Desktop on Windows/macOS or Docker Engine on Linux.
- **Docker Compose V2** integrated into the CLI, invoked as `docker compose` (with a space).
- A terminal such as PowerShell, Windows Terminal, Terminal on macOS, or a Linux shell.
- A web browser to access the Management UI.

Open a terminal and verify:

~~~bash
docker --version
docker version
docker compose version
docker info
~~~

Expected results:

- `docker --version` displays the CLI version.
- `docker version` connects to the Docker daemon and shows both **Client** and **Server** details.
- `docker compose version` displays Compose V2.
- `docker info` reports no daemon connection errors.

If `docker --version` succeeds but `docker version` reports that it cannot connect to the daemon, start Docker Desktop or Docker Engine first. You do not need to install RabbitMQ and Erlang directly on the host machine.

### 2.2. Image and Ports

This lesson uses the official community image on Docker Hub: **`rabbitmq:4-management`**. The `4-management` tag pulls a version from the RabbitMQ 4.x branch with the **Management Plugin** pre-enabled. This tag may change as new releases arrive; to reproduce an environment accurately over the long term, pin a specific version tag or image digest after verifying compatibility.

| Container Port | Protocol, Purpose | Who Uses It? |
| --- | --- | --- |
| `5672` | AMQP without TLS | Publishers/consumers, e.g. Spring AMQP |
| `15672` | HTTP Management UI and HTTP API | Learners opening a browser, admin tools |
| `5671` | AMQP over TLS when configured | Secure AMQP clients |
| `15671` | HTTPS for Management when configured | Browser/API over TLS |
| `4369`, `25672` | Erlang/cluster communication | RabbitMQ nodes in clustering scenarios |

In this lesson we only publish the two ports **5672 and 15672** to the host. **Do not use `http://localhost:5672` to open the Management UI:** that is the AMQP port, not HTTP. TLS/cluster ports are neither configured nor published to the host.

### 2.3. How to Connect Based on Application Location

| Where the Program Runs | AMQP Host | AMQP Port |
| --- | --- | --- |
| Java/Spring Boot on the host machine | `localhost` | `5672` |
| Java/Spring Boot on the same Docker Compose network | `rabbitmq` (Compose service name) | `5672` |
| Browser on the host machine | `http://localhost:15672` | `15672` (HTTP) |

Another container generally cannot use `localhost:5672` to connect to RabbitMQ, because `localhost` inside that container points to **the application container itself**. The name `rabbitmq` is only resolved by Docker as a service name when both containers are on an appropriate Compose network.

## 3. Method 1 — Quick Start with Docker

### 3.1. Creating the Container and Named Volume

Run the **single-line command** below; this syntax works in PowerShell, Bash, and most terminals with the Docker CLI:

~~~bash
docker run -d --name rabbitmq-lab --hostname rabbitmq-lab -p 127.0.0.1:5672:5672 -p 127.0.0.1:15672:15672 -e RABBITMQ_DEFAULT_USER=labuser -e RABBITMQ_DEFAULT_PASS=labpass-change-me -v rabbitmq-run-data:/var/lib/rabbitmq rabbitmq:4-management
~~~

Parameter breakdown:

| Parameter | Effect |
| --- | --- |
| `-d` | Runs the container in the background (detached) |
| `--name rabbitmq-lab` | Names the container for easier management |
| `--hostname rabbitmq-lab` | Keeps the hostname stable, useful for RabbitMQ node identity and data |
| `-p 127.0.0.1:5672:5672` | Allows host access to AMQP only via loopback |
| `-p 127.0.0.1:15672:15672` | Allows host access to the management UI only via loopback |
| `RABBITMQ_DEFAULT_USER` | Creates the default user for a **new database** |
| `RABBITMQ_DEFAULT_PASS` | Sets the sample password for the newly created user |
| `-v rabbitmq-run-data:/var/lib/rabbitmq` | Uses a Docker named volume to preserve RabbitMQ state |
| `rabbitmq:4-management` | RabbitMQ 4.x image with the Management Plugin |

**Lab account:** `labuser` / `labpass-change-me` is strictly for learning on a personal machine. Avoid using this password in environments accessible to others; do not commit real credentials into source code.

Using `127.0.0.1` on the host side protects the lab environment: ports are not exposed by default on all network interfaces. With Docker Desktop and specific networks, you should still check the firewall and relevant system policies.

### 3.2. Inspecting the Container and Startup Logs

~~~bash
docker ps
docker logs --tail 80 rabbitmq-lab
docker exec rabbitmq-lab rabbitmq-diagnostics -q ping
docker exec rabbitmq-lab rabbitmq-diagnostics -q status
~~~

You should see the container **Up**, no critical errors remaining in the logs, and the `ping` command exiting with a success code. `rabbitmq-diagnostics ping` verifies the CLI can communicate with the node; it does not replace full production readiness and broker health checks.

If the CLI returns an error because RabbitMQ is still initializing, check the logs again and re-run the check once the node starts operating. On the first run, Docker also needs to pull the image, so startup may take longer than subsequent runs.

Note that `docker ps` only lists running containers; if RabbitMQ exits immediately after starting, use `docker ps -a` to inspect its status and check the logs:

~~~bash
docker ps -a
docker logs rabbitmq-lab
~~~

### 3.3. Opening the Management UI

Navigate to:

**http://localhost:15672**

Sign in with:

- Username: `labuser`
- Password: `labpass-change-me`

After signing in, commonly used sections include:

| Area | Function |
| --- | --- |
| **Overview** | Node overview, connections, channels, message rates |
| **Connections** | AMQP connections from applications |
| **Channels** | Channels inside connections |
| **Exchanges** | Exchanges and routing information |
| **Queues and Streams** | Create/inspect queues, ready/unacked counts, consumers |
| **Admin** | Users, virtual hosts, permissions (if authorized) |

The UI may vary slightly across RabbitMQ versions. With the `-management` image, the management plugin is already enabled; no extra command is needed to enable it in the default case.

## 4. Smoke Test — Create a Queue, Publish, and Consume a Message

This test verifies the **actual message path** rather than merely checking that the container is running.

### 4.1. Create a Queue

1. Go to **Queues and Streams**.
2. Select the option to create a new queue (usually **Add a new queue**).
3. Set the name: `lab.hello`.
4. Choose type **Classic** for basic testing if the UI asks for a type; set **Durable** = true.
5. Keep **Auto-delete** = false and leave other options at defaults.
6. Confirm queue creation.

RabbitMQ offers both classic queues and quorum queues. This starter lesson uses a classic queue to focus on send/receive mechanics; later lessons will practice quorum queue durability and replication.

### 4.2. Publish via the Default Exchange

1. Open the **Exchanges** tab and select **(AMQP default)** (the default exchange, whose actual name is an empty string).
2. In the **Publish message** area, enter **Routing key** = `lab.hello`.
3. Payload: `Xin chao RabbitMQ tu Docker`.
4. If the UI offers delivery mode selection, choose **persistent** (value 2).
5. Click **Publish message**.

Every queue automatically has a binding from the default exchange using **the queue's own name**. Therefore, routing key `lab.hello` routes the message to the queue of the same name without manually creating a binding.

Return to **Queues and Streams** and select `lab.hello`. With no consumer retrieving the message yet, you will normally see **Ready = 1**.

### 4.3. Test Consuming via the Management UI

1. Open the `lab.hello` queue details.
2. Locate the **Get messages** section.
3. Choose the appropriate acknowledgement behavior, such as **Ack message** or the equivalent *ack/requeue false* mode.
4. Set the number of messages to retrieve to **1** and click **Get Message(s)**.
5. Verify the returned payload is `Xin chao RabbitMQ tu Docker`.

If you retrieve the message and choose **ack**, it is removed from the queue; the total message count should return to **0**. If you choose **requeue**, the message returns to the queue and becomes available again. The Management UI is only suitable for testing and inspection; in real applications, AMQP clients consume messages and control consumer acknowledgements.

### 4.4. Inspecting the Queue via CLI

~~~bash
docker exec rabbitmq-lab rabbitmqctl list_queues name messages messages_ready messages_unacknowledged consumers
~~~

Interpretation:

- `messages_ready`: messages waiting to be delivered.
- `messages_unacknowledged`: delivered to a consumer but not yet acked.
- `messages`: total ready and unacknowledged messages according to queue state.
- `consumers`: number of consumers subscribed to the queue.

This test does **not** mean you have practiced publisher confirms. Confirms are a confirmation protocol on the publisher channel; publishing through the management UI only demonstrates that the broker receives, routes, and delivers a message to a consumer.

## 5. Managing the Lifecycle of a `docker run` Container

After testing, stop and remove the container to avoid **port conflicts** with the Compose setup used in the next section:

~~~bash
docker stop rabbitmq-lab
docker rm rabbitmq-lab
~~~

These two commands remove the container but **do not delete the named volume** `rabbitmq-run-data`. If you later recreate the container with the matching volume name and hostname, the saved state can be reused. Do not reuse an existing volume for tests that require a clean initialization unless you actively manage the data lifecycle.

Check that the volume still exists:

~~~bash
docker volume ls
docker volume inspect rabbitmq-run-data
~~~

Only when you are **certain you want to delete all lab data from this run** should you execute:

~~~bash
docker volume rm rabbitmq-run-data
~~~

Deleting a volume can destroy queue definitions, users, stored messages, and other broker data. In this lesson, deleting the volume is **optional**, not mandatory.

## 6. Method 2 — Running with Docker Compose

`docker run` is good for quickly trying a single container. With Compose, the configuration—including image, ports, credentials, volume, and healthcheck—is declared in a file and can be integrated into a repeatable lab workflow.

### 6.1. Create a Lab Directory and `compose.yaml`

Create a dedicated directory on your machine, such as `rabbitmq-lab`, and create `compose.yaml` with the following contents:

~~~yaml
services:
  rabbitmq:
    image: rabbitmq:4-management
    hostname: rabbitmq-compose-lab
    ports:
      - "127.0.0.1:5672:5672"
      - "127.0.0.1:15672:15672"
    environment:
      RABBITMQ_DEFAULT_USER: labuser
      RABBITMQ_DEFAULT_PASS: labpass-change-me
    volumes:
      - rabbitmq-compose-data:/var/lib/rabbitmq
    healthcheck:
      test: ["CMD", "rabbitmq-diagnostics", "-q", "ping"]
      interval: 10s
      timeout: 5s
      retries: 12
      start_period: 20s
    restart: unless-stopped

volumes:
  rabbitmq-compose-data:
~~~

**Configuration breakdown:**

| Element | Meaning |
| --- | --- |
| `services.rabbitmq` | Service name, which also acts as the DNS name for containers on the same Compose network |
| `image` | Uses RabbitMQ with the Management Plugin |
| `hostname` | Keeps the RabbitMQ node hostname stable when the container is recreated |
| `ports` | Publishes AMQP and Management UI to the host's loopback |
| `environment` | Initializes the default user/password when the broker starts with fresh data |
| `volumes` | Preserves broker data after the container is stopped and recreated |
| `healthcheck` | Tells Docker when the node responds to a basic check |
| `restart: unless-stopped` | Automatically restarts after certain exits or Docker restarts, unless explicitly stopped |
| `volumes.rabbitmq-compose-data` | Declares a Compose-managed named volume |

Compose V2 **does not require** a top-level `version:` field. The port format `127.0.0.1:5672:5672` follows `HOST_IP:HOST_PORT:CONTAINER_PORT`.

> **Note on passwords:** Putting the password directly in `compose.yaml` is only meant to make running the lab easy for learners. In real projects, use securely managed environment variables or a secret store; avoid putting secrets in Git, logs, or public docs.

### 6.2. Validate Configuration and Start Up

Open a terminal **in the directory containing `compose.yaml`**, then run:

~~~bash
docker compose config
docker compose up -d
docker compose ps
~~~

- `docker compose config` validates and displays the resolved Compose configuration.
- `docker compose up -d` creates the network, volume, and starts the service.
- `docker compose ps` displays the container, status, and health.

**Minor warning:** `docker compose config` may print environment variable values, including passwords, to the terminal or logs. In this local example it is a test account; for real credentials, be careful where output is stored.

On the first run you may see `health: starting`. Once RabbitMQ responds to `rabbitmq-diagnostics -q ping`, the healthcheck transitions to `healthy`. This healthcheck is a **basic node health** signal; production setups also need checks for alarms, storage capacity, connections, and message acceptance.

### 6.3. Reading Logs and Inspecting Inside the Container

~~~bash
docker compose logs --tail=100 rabbitmq
docker compose exec rabbitmq rabbitmq-diagnostics -q ping
docker compose exec rabbitmq rabbitmq-diagnostics -q status
docker compose exec rabbitmq rabbitmqctl list_queues name messages consumers
~~~

To follow logs continuously:

~~~bash
docker compose logs -f rabbitmq
~~~

Stopping log viewing with **Ctrl+C** only exits the log stream; it does not stop the RabbitMQ service.

The Management UI remains at **http://localhost:15672**, with username `labuser` and password `labpass-change-me`. Repeat the test from section 4—creating `lab.hello`, publishing, and getting a message—to confirm the Compose configuration works properly.

### 6.4. Distinguishing Container, Service, Image, and Volume

~~~mermaid
flowchart LR
    A["Java / Spring AMQP<br/>on host"] -->|"localhost:5672"| P["AMQP port mapping"]
    B["Browser on host"] -->|"localhost:15672"| U["UI port mapping"]
    P --> S["Service rabbitmq<br/>RabbitMQ 4.x container"]
    U --> S
    C["App on same Compose network"] -->|"rabbitmq:5672"| S
    S <--> V[("Named volume<br/>rabbitmq-compose-data")]
~~~

- **Image**: template of the filesystem and RabbitMQ runtime.
- **Container**: a running RabbitMQ process instantiated from an image.
- **Compose Service**: configuration telling Docker how to create/manage the container.
- **Named volume**: data storage persisting outside the container lifecycle.

Compose typically prefixes resource names with the **project name**. Thus the actual volume may be named something like `rabbitmq-lab_rabbitmq-compose-data` rather than just `rabbitmq-compose-data`. Check with `docker volume ls` or `docker compose config`; never guess names when intending to delete a volume.

## 7. Verifying Data Persistence Across Container Recreation

The goal of this section is to demonstrate that the **named volume** works while understanding the conditions required for queue/message data to be preserved.

### 7.1. Prepare Verification Data

In RabbitMQ running via Compose:

1. Create queue `lab.persist` with **Durable = true**.
2. Publish message `Message can luu lai` to the default exchange with routing key `lab.persist`.
3. Select **persistent delivery mode** for the message if the UI provides that field.
4. Do not consume the message; verify the queue shows one message in the **Ready** state.

You need **both a durable queue and a persistent message** to test message survival across restarts under RabbitMQ's mechanics; the named volume ensures the data directory is not deleted along with the container. This is a hands-on verification exercise and does not replace full durability guarantees across all queue types and crash scenarios.

### 7.2. Stop and Start Again

~~~bash
docker compose down
docker compose up -d
docker compose ps
~~~

`docker compose down` stops and removes containers/networks created by Compose, but **preserves named volumes by default**. `up -d` creates a new container and reattaches the old volume.

Return to the Management UI:

- Queue `lab.persist` still exists.
- The unconsumed message typically remains in the **Ready** state.
- Saved accounts/vhosts/queue definitions can also be preserved in the volume.

Inspect from the terminal:

~~~bash
docker compose exec rabbitmq rabbitmqctl list_queues name durable messages
~~~

If data is missing, check whether you accidentally ran `down -v`, changed the project/volume/hostname, altered storage settings, or published a non-persistent message.

### 7.3. Stopping, Restarting, and Deleting Data

| Command | Result | Keeps Named Volume? |
| --- | --- | --- |
| `docker compose stop` | Stops service, keeps container | Yes |
| `docker compose start` | Starts stopped container | Yes |
| `docker compose restart` | Restarts service | Yes |
| `docker compose down` | Removes project containers/networks | **Yes**, by default |
| `docker compose down -v` | Removes project containers/networks and named volumes | **No** — lab data is lost |
| `docker compose up -d --force-recreate` | Recreates container from current config | Yes, if volume mapping stays the same |

Do not run `docker compose down -v` when you need to preserve messages, queues, users, or configuration data. Do not treat a named volume as a backup: accidental deletion, disk failure, or broker misconfiguration can still result in data loss.

## 8. Testing Connection from Java/Spring AMQP

Once RabbitMQ is running, Java applications can communicate over **AMQP 0-9-1** on port `5672`. The following example assumes you already have a Spring Boot project with the `spring-boot-starter-amqp` dependency.

### 8.1. Maven Dependency

In `pom.xml` of an existing Spring Boot project, add the dependency if not already declared:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
~~~

Spring Boot manages the dependency version when the project uses a compatible parent or BOM; you do not need to manually specify a version for this dependency alone in the example.

### 8.2. Connection Configuration When Running on the Host

In `application.yml`:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    password: labpass-change-me
    virtual-host: /
~~~

If the application runs as **another service on the same Docker Compose network**, change `host` to `rabbitmq`. Do not use `localhost` inside an application container to point to a broker in another container.

### 8.3. Declaring a Queue, Simple Publisher, and Consumer

~~~java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.stereotype.Component;

@Configuration
@EnableRabbit
class RabbitLabConfiguration {

    @Bean
    Queue labSpringQueue() {
        return QueueBuilder.durable("lab.spring").build();
    }

    @Bean
    ApplicationRunner sendLabMessage(RabbitTemplate template) {
        return args -> template.convertAndSend(
            "", "lab.spring", "Xin chao tu Spring AMQP"
        );
    }
}

@Component
class RabbitLabConsumer {

    @RabbitListener(queues = "lab.spring")
    public void receive(String text) {
        System.out.println("Da nhan message: " + text);
    }
}
~~~

Explanation:

1. `QueueBuilder.durable("lab.spring")` declares a durable queue when the application starts.
2. `RabbitTemplate.convertAndSend("", "lab.spring", ...)` publishes to the **default exchange** (empty string name) and routes by queue name.
3. `@RabbitListener(queues = "lab.spring")` registers a consumer reading from the queue.
4. When the handler completes successfully and the listener container uses Spring's `AUTO` acknowledgement mode, the framework handles consumer acknowledgement according to container settings.

Upon starting the application, you expect to see the log `Da nhan message: Xin chao tu Spring AMQP`. If you do not see it right away, inspect the connection, listener, and queue in the Management UI. Because the consumer picks up messages very quickly, the queue count may return to **0** before you notice it in the web UI.

**This is a minimal send/receive example** and does not yet include publisher confirms, retries, dead-lettering, idempotency, or dedicated service permissions. Error handling and production configurations must be added in dedicated advanced lessons.

## 9. Common Troubleshooting

### 9.1. Cannot Access `localhost:15672`

Check in order:

~~~bash
docker compose ps
docker compose logs --tail=100 rabbitmq
docker compose exec rabbitmq rabbitmq-diagnostics -q ping
~~~

Causes and symptoms:

- Container is not running or is restarting continuously: inspect logs.
- Broker is still starting up: health may still be `starting`.
- Port mapping is incorrect: check `ports` and `docker compose ps`.
- Another container/service already occupies port 15672: Compose may report `port is already allocated` or `bind: address already in use`.
- Trying to access port `5672` from a browser: switch to **15672**.

If another RabbitMQ instance on the system already uses 5672 or 15672, you can change the **host-side ports**, for example `127.0.0.1:5673:5672` and `127.0.0.1:15673:15672`. In that case, apps running on the host must use AMQP port **5673** and the UI will be at **http://localhost:15673**; the ports **inside the container** remain 5672/15672.

### 9.2. Login Fails Even After Changing Password in Compose

`RABBITMQ_DEFAULT_USER` and `RABBITMQ_DEFAULT_PASS` are used to **initialize** broker state. If the volume already contains data, changing these two variables **does not** change the password of the existing user.

To list users:

~~~bash
docker compose exec rabbitmq rabbitmqctl list_users
~~~

For an existing lab with data, change the password using RabbitMQ user administration tools (UI/Admin or CLI with appropriate permissions). Only when you **intentionally want to reset the lab and accept data loss** will `docker compose down -v` reset data to a fresh state on the next startup.

### 9.3. Java Reports `Connection refused`

Distinguish three cases:

| Symptom | What to Check |
| --- | --- |
| App on host fails connecting to `localhost:5672` | Container, port mapping, firewall, RabbitMQ logs |
| App in container fails connecting to `localhost:5672` | Change host to `rabbitmq` when on the same Compose network |
| Right host/port, but reports `ACCESS_REFUSED` / authentication failure | User/password, vhost, permissions |

`rabbitmq` is Compose's internal DNS name; apps running directly on the host normally connect via `localhost` using the published host port.

### 9.4. Message Does Not Reach the Queue

Check:

1. Did the publisher use the right **exchange**?
2. Does the routing key match a **binding**? With the default exchange, the routing key is typically the queue name itself.
3. Does the queue exist in the **right virtual host**?
4. Did another consumer already consume the message quickly?
5. Are you confusing **Ready** and **Unacked**?

Later when using direct/topic exchanges, you will need to create explicit bindings. A message published to an exchange with no route to any queue may end up in no queue; API-level publish success does not prove a consumer processed it. The lessons on publisher confirms and mandatory returns examine this scenario in depth.

### 9.5. Container Reports Resource Errors or Fails to Start

- Check available disk space for Docker volumes.
- Check Docker Desktop/host memory.
- Inspect logs with `docker compose logs rabbitmq`.
- Check node status, listeners, and alarms using `rabbitmq-diagnostics` while the broker is running.
- If reusing volume data from an older RabbitMQ version, review **version upgrade rules** before changing the image tag.

Do not resolve issues by deleting volumes before verifying whether any data needs to be kept.

## 10. Operational and Security Notes After the Lab Succeeds

Even though you have only started the broker, the following aspects directly affect upcoming advanced RabbitMQ lessons:

### 10.1. Data Durability

- Named volumes help data survive container recreation.
- Durable queues and persistent messages relate to keeping messages across restarts, but **do not by themselves guarantee exactly-once business processing**.
- Publisher confirms tell the publisher the broker has confirmed the publish under the corresponding mechanism.
- Consumer acknowledgements confirm delivery processing on the consumer side; you must account for redelivery and idempotency.

### 10.2. Retries, Dead-Lettering, and Avoiding Processing Loops

From the base lab, you can expand by creating exchanges/queues, adding a dead-letter exchange (DLX), configuring delayed retries, and testing nack/requeue. Avoid infinite requeue on unrecoverable errors, as it can cause CPU spin loops and message storms.

### 10.3. Quorum Queues and Clustering

A single RabbitMQ node running in Docker **is not a high-availability cluster**. Quorum queues are designed for consensus-based replicated storage when enough nodes exist; creating a quorum queue on a single node does not automatically provide node fault tolerance. Clustering lessons need to consider node identity, cookies, networking, node count, and actual quorum.

### 10.4. Load Limiting

Monitor `messages_ready`, `messages_unacknowledged`, consumer count, and publish/deliver/ack rates. When connecting real clients, use appropriate **prefetch** and concurrency values to avoid overwhelming consumers, databases, or downstream APIs.

### 10.5. Security

- The examples bind ports only to `127.0.0.1`; **do not expose 15672 to the Internet**.
- The `labuser` account is strictly for practice. In real environments, use dedicated users, separate vhosts, and least privilege.
- Enable TLS for connections requiring security; unencrypted HTTP and AMQP in this lesson are unsuitable for transmitting secrets over untrusted networks.
- Do not place real passwords directly inside committed Compose files.
- Monitor disk/memory alarms and maintain a backup/recovery plan; a volume is not a substitute for backups.

## 11. Lesson Completion Checklist

Verify the following criteria:

- [ ] `docker version` connects to the Docker daemon.
- [ ] `docker compose version` displays Compose V2.
- [ ] `docker run` starts RabbitMQ and `rabbitmq-diagnostics -q ping` succeeds.
- [ ] Opened **http://localhost:15672** and signed in with the lab account.
- [ ] Created queue `lab.hello`, published a message via the default exchange, and retrieved it successfully.
- [ ] Stopped/removed the `docker run` container to free up the ports.
- [ ] `docker compose up -d` started the service and the healthcheck reached healthy status.
- [ ] Created durable queue `lab.persist`, published a persistent message, then ran `down`/`up -d` and confirmed data remained.
- [ ] Able to explain the difference between `localhost:5672` and `rabbitmq:5672` when connecting from host vs. container.
- [ ] Able to run the Spring AMQP example and observe the consumer receiving the message.

### Self-Check Questions

1. Why is `docker ps` reporting a running container insufficient to prove publishers/consumers can exchange messages?
2. Why does the Management UI use port 15672 while Spring AMQP typically uses port 5672?
3. Why should two services on the same Compose network use the hostname `rabbitmq`?
4. What happens to data when running `docker compose down`, and how does that differ from `docker compose down -v`?
5. Why does editing `RABBITMQ_DEFAULT_PASS` not necessarily change the password of an account already created in a volume?
6. Do durable queues and persistent messages replace publisher confirms and consumer acknowledgements?
7. If you publish a message and `messages_ready` stays at 0, what should you check before concluding the message was lost?

## 12. Summary

You now have two ways to spin up a RabbitMQ 4.x broker locally: `docker run` suits quick tests; `docker compose` saves startup configuration, ports, users, volumes, and healthchecks. **Signing into the Management UI, creating a queue, publishing, and consuming a message** verifies the fundamental AMQP flow; merely seeing a container in the running state is not enough.

With this foundation, you can move on to writing Java/Spring AMQP publishers and consumers, building exchanges–queues–bindings, and practicing publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limiting, security, and multi-node deployments.

### Official References

- [RabbitMQ — Installing RabbitMQ (Docker)](https://www.rabbitmq.com/docs/download)
- [Docker Hub — RabbitMQ Official Image](https://hub.docker.com/_/rabbitmq)
- [RabbitMQ — Management Plugin](https://www.rabbitmq.com/docs/management)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [Docker Docs — Docker Compose CLI](https://docs.docker.com/compose/reference/)
