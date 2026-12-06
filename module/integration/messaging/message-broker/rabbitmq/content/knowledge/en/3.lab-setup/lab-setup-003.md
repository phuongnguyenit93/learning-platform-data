# AMQP Port, Management Port, and RabbitMQ Port Mapping

## Lesson Objectives

When running RabbitMQ in Docker, many learners can open the management UI at `http://localhost:15672`, yet their Java application still fails with `Connection refused`, or they change the host port to `5673` and then edit `rabbitmq.conf` so the broker listens on `5673`. Usually the root cause is not exchanges, queues, or publisher confirms: the learner is confusing the **protocol**, **RabbitMQ listener**, **container port**, and **host-published port**.

This lesson belongs to the **Lab Environment** chapter of the **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ** module. The module covers building asynchronous messaging systems with RabbitMQ: exchanges, queues, bindings, routing, Java or Spring AMQP, publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, security, and cluster operations. Before diving into those techniques, you need to wire **client → broker** and **browser → Management UI** properly.

After completing this lesson, you will be able to:

1. Explain the differences between **AMQP 5672**, **AMQPS 5671**, **Management HTTP 15672**, and **Management HTTPS 15671**.
2. Read Docker's `-p HOST_IP:HOST_PORT:CONTAINER_PORT` syntax and identify the right port in each context.
3. Run an isolated RabbitMQ lab with custom host ports, such as `5673 → 5672` and `15673 → 15672`.
4. Connect the Java Client, Spring AMQP, browser, and HTTP API to the **right host, port, protocol, and vhost**.
5. Explain why `localhost` inside an application container does not point to the RabbitMQ container.
6. Verify mappings with `docker port`, actual listeners with `rabbitmq-diagnostics listeners`, and access with appropriate TCP/HTTP tools.
7. Distinguish `Connection refused`, timeouts, HTTP 401, `ACCESS_REFUSED`, TLS errors, and topology `404 NOT_FOUND` errors.
8. Avoid exposing Management UI or AMQP to the Internet while practicing.

> **Scope:** Examples focus on RabbitMQ 4.x, Docker bridge networking, Java Client, and Spring AMQP. `rabbitmq:4-management` is a lab image; sample usernames/passwords are intentionally for local use only. Do not copy port/password settings verbatim to production. This lesson does not perform academic QA or run live experiments directly; learners can execute them in their own environment.

## 1. Check the Port Table Before Configuring

RabbitMQ is a broker with **multiple listeners**. Common ports include:

| Default Port | Protocol / Function | Who Connects? | Available in `rabbitmq:4-management` Lab? |
| --- | --- | --- | --- |
| **`5672/TCP`** | AMQP 0-9-1; AMQP 1.0 when supported/enabled | Java Client, Spring AMQP, **non-TLS** publisher/consumer apps | **Yes**, under default lab configuration |
| **`5671/TCP`** | AMQP over TLS, often called **AMQPS** | Java/Spring apps using TLS | **Not auto-enabled** just by using the management image; must configure certificates/listener |
| **`15672/TCP`** | Management **HTTP**: web UI, REST API, `rabbitmqadmin` | Browser, `curl`, admin tools | **Yes**, in the `-management` image |
| **`15671/TCP`** | Management **HTTPS** over TLS | Browser/API with TLS verification | **Only when an HTTPS listener is configured** |
| `15692/TCP` | Prometheus HTTP metrics | Prometheus/scraper | Only when the `rabbitmq_prometheus` plugin is enabled |
| `15691/TCP` | Prometheus metrics over TLS | Monitoring with TLS | Only when the plugin and TLS listener are configured |
| `4369/TCP` | Erlang Port Mapper Daemon (epmd) | RabbitMQ nodes and distributed CLI | Present on internal networks; **never expose to the Internet** |
| `25672/TCP` | Erlang distribution, cluster/CLI communication | RabbitMQ nodes and CLI | Typically internal; **no `-p` needed for a single-node lab** |
| `5552/5551` | RabbitMQ Stream protocol, plain/TLS | Stream clients | Depends on plugin/config |
| `1883/8883` | MQTT plain/TLS | MQTT clients | Depends on plugin/config |
| `61613/61614` | STOMP plain/TLS | STOMP clients | Depends on plugin/config |

**Two things to memorize:**

- **AMQP clients do not connect on `15672`.** That is the HTTP API/UI, not the AMQP protocol. Opening the UI successfully **does not prove** AMQP port 5672 is working.
- **Browsers do not open `http://localhost:5672` for administration.** That port expects AMQP protocol frames, not HTML/REST.

The ports in this table are **common defaults**, not immutable rules. Operators, containers, firewalls, proxies, and `rabbitmq.conf` can use different ports. Always inspect the **runtime listeners** before drawing conclusions.

### 1.1. Four Easily Confused Terms

| Concept | Meaning | Example |
| --- | --- | --- |
| **Listener** | TCP socket the broker is **actually listening on** inside RabbitMQ's runtime environment | RabbitMQ listens on `0.0.0.0:5672` inside the container |
| **Container port** | Port in the container's network namespace | `5672` is RabbitMQ's port inside the container |
| **Host port** | Port published by Docker on the machine running Docker | `5673` is the host machine port |
| **Publish/mapping** | Rule forwarding connections from the host port to the container port | `127.0.0.1:5673 → container:5672` |

The word "publish" in Docker means **exposing a port**, which differs from a RabbitMQ "publisher" meaning **sending a message**. The two actions have nothing to do with exchanges, queues, routing keys, or publisher confirms.

### 1.2. Distinguishing Port and Vhost

`5672` and `5673` are **TCP ports**. `/` or `lab_vhost` is a **RabbitMQ virtual host**, a logical namespace holding exchanges, queues, bindings, and permissions.

A connection can reach the **right AMQP port** and still fail because:

- Username/password is incorrect.
- The user lacks permissions on the vhost.
- The client chose `/` while resources live in `lab_vhost`.
- The exchange/queue does not exist in the vhost the client is using.

**Do not change ports to fix a vhost error.** Classify errors by network layer, authentication, and topology first.

## 2. Diagram: From the Host Machine to RabbitMQ in Docker

Suppose Docker Engine/Docker Desktop runs on your laptop and you choose **host AMQP 5673, host Management 15673** to avoid colliding with another broker.

```mermaid
flowchart LR
    subgraph HOST["Learner's machine (host)"]
        J["Java / Spring AMQP<br/>127.0.0.1:5673"]
        B["Browser / curl<br/>http://127.0.0.1:15673"]
    end
    subgraph DOCKER["Docker bridge / container rmq-ports-lab"]
        A["RabbitMQ AMQP listener<br/>container:5672"]
        M["Management HTTP listener<br/>container:15672"]
    end
    J -->|"Docker port mapping<br/>127.0.0.1:5673 → 5672"| A
    B -->|"Docker port mapping<br/>127.0.0.1:15673 → 15672"| M
```

Looking along the traffic path:

```text
                         HOST MACHINE                 RABBITMQ CONTAINER

Java/Spring Client  -->  127.0.0.1:5673  --Docker-->  0.0.0.0:5672 AMQP
Browser / curl      -->  127.0.0.1:15673 --Docker-->  0.0.0.0:15672 HTTP

Notes:
  - Docker host mapping does not change RabbitMQ's listener port.
  - Clients running on the host use HOST PORT 5673.
  - rabbitmq-diagnostics inside the container sees port 5672.
  - No mapping does not mean the broker isn't listening internally.
```

Docker uses network translation/proxying depending on the environment to forward traffic. What matters for the learner is the **destination from the client's perspective**, without assuming Docker Desktop shares the host's network namespace.

### 2.1. Formula for Reading `-p`

```text
docker run -p [HOST_IP:]HOST_PORT:CONTAINER_PORT IMAGE

Example:
-p 127.0.0.1:5673:5672

127.0.0.1 = host address allowed to accept connections
5673      = host port where Java Client connects
5672      = port broker listens on inside the container

-p 127.0.0.1:15673:15672

15673     = host port where browser/curl connects
15672     = HTTP Management port inside the container
```

When writing `-p 5673:5672` **without specifying a host IP**, Docker generally publishes the port on **all network interfaces** (`0.0.0.0`, potentially IPv6 as well). For a lab with simple passwords and unencrypted HTTP Management, that is risky. Prefer `127.0.0.1:...` on personal machines.

**There is no need to map `4369`, `25672`, or `15692`** in this basic two-port test. The more ports you expose, the larger the attack surface.

## 3. Preparation Before Creating the Container

### 3.1. Prerequisites

- Docker Engine or Docker Desktop is running.
- Linux/macOS Bash terminal or Windows PowerShell.
- A web browser able to reach loopback.
- If testing Java Client: JDK 17+, Maven 3.9+.
- No production RabbitMQ instance sharing containers, volumes, or credentials with the lab.
- Host ports `5673` and `15673` are free; you may substitute another port pair if occupied.

Check Docker:

```bash
docker version
docker info
```

If the Docker daemon is not running, the command will report a connection error to Docker Engine; that is not a RabbitMQ error.

### 3.2. Check Host Ports Before Running

On Windows PowerShell:

```powershell
# Is any TCP listener already responding on the intended host port?
Test-NetConnection 127.0.0.1 -Port 5673
Test-NetConnection 127.0.0.1 -Port 15673

# Inspect local TCP listeners (for reference only, requires appropriate privileges).
Get-NetTCPConnection -State Listen |
    Where-Object { $_.LocalPort -in 5673, 15673 } |
    Select-Object LocalAddress, LocalPort, OwningProcess
```

On Linux:

```bash
ss -ltn '( sport = :5673 or sport = :15673 )'
```

On macOS if `lsof` is available:

```bash
lsof -nP -iTCP:5673 -sTCP:LISTEN
lsof -nP -iTCP:15673 -sTCP:LISTEN
```

**Interpretation:** before the RabbitMQ lab runs, `TcpTestSucceeded: False` or finding no listener is normal. Afterward, you expect the connection to succeed. Host tools may display differently with Docker Desktop, NAT, or userland proxies; **`docker port` and an actual connection test** are more reliable evidence than just looking at `ss`.

If a port is already occupied, **do not terminate an unfamiliar process with `kill`/`taskkill`**. Identify its owner and pick a different host port for the lab.

## 4. Practice A — Running RabbitMQ with Default Port Mapping

To understand the basic syntax, the official image can be run with **matching port numbers**. Only run this if 5672/15672 are not currently in use:

```bash
# Only use when host ports 5672 and 15672 are free.
# Do not run simultaneously with the "rmq-ports-lab" command in the next section.
docker run --rm -d --name rmq-ports-default -p 127.0.0.1:5672:5672 -p 127.0.0.1:15672:15672 -e RABBITMQ_DEFAULT_USER=lab_user -e RABBITMQ_DEFAULT_PASS=lab_only_123 -e RABBITMQ_DEFAULT_VHOST=lab_vhost rabbitmq:4-management
```

Verify:

```bash
docker ps --filter name=rmq-ports-default
docker port rmq-ports-default
docker exec rmq-ports-default rabbitmq-diagnostics -q ping
docker exec rmq-ports-default rabbitmq-diagnostics -s listeners
```

**Expected mappings:**

```text
5672/tcp  -> 127.0.0.1:5672
15672/tcp -> 127.0.0.1:15672
```

**Connecting from host:**

- Java/Spring AMQP: `127.0.0.1:5672`.
- Browser: `http://127.0.0.1:15672/`.
- Management HTTP API: `http://127.0.0.1:15672/api/overview` (requires auth).

**Do not confuse:** the RabbitMQ `-management` image enables the UI/HTTP API plugin, yet **does not automatically enable TLS listeners** `5671` and `15671`. If you publish those two TLS ports in Docker while RabbitMQ is not listening on them internally, TLS clients will still fail.

Stop this **dedicated lab container** before Practice B:

```bash
# Only after verifying it is the lab container and holds no data to keep.
docker stop rmq-ports-default
```

Because `--rm` was used and no volume was mounted, the lab container is removed once stopped. This is intentional behavior and is **not** applicable to production RabbitMQ.

## 5. Practice B — Mapping 5673 → 5672 and 15673 → 15672

This is the main approach in this lesson. **The port number on the left of the colon changes; the right side stays the same**.

### 5.1. One Command Suitable for Any Terminal

This **single-line** command works in PowerShell and any terminal supporting the Docker CLI:

```bash
docker run --rm -d --name rmq-ports-lab -p 127.0.0.1:5673:5672 -p 127.0.0.1:15673:15672 -e RABBITMQ_DEFAULT_USER=lab_user -e RABBITMQ_DEFAULT_PASS=lab_only_123 -e RABBITMQ_DEFAULT_VHOST=lab_vhost rabbitmq:4-management
```

If using Bash, you can wrap lines with `\`:

```bash
docker run --rm -d \
  --name rmq-ports-lab \
  -p 127.0.0.1:5673:5672 \
  -p 127.0.0.1:15673:15672 \
  -e RABBITMQ_DEFAULT_USER=lab_user \
  -e RABBITMQ_DEFAULT_PASS=lab_only_123 \
  -e RABBITMQ_DEFAULT_VHOST=lab_vhost \
  rabbitmq:4-management
```

**PowerShell note:** Do not paste Bash line continuations with trailing `\` into PowerShell; use the single-line version, or use PowerShell's backtick line continuation properly. The password `lab_only_123` is **training data only** and will be visible in the startup command/container configuration; production must use Docker/Kubernetes Secrets and least-privilege users/permissions.

### 5.2. Inspecting the Container and Runtime

```bash
docker ps --filter name=rmq-ports-lab

# If the broker isn't ready yet, docker exec ping may fail during startup.
docker exec rmq-ports-lab rabbitmq-diagnostics -q ping

# Actual listeners inside the container
docker exec rmq-ports-lab rabbitmq-diagnostics -s listeners

# Docker published mappings from the host
docker port rmq-ports-lab

# Check lab vhost/user (no need to print credentials)
docker exec rmq-ports-lab rabbitmqctl list_vhosts
docker exec rmq-ports-lab rabbitmqctl list_users
```

Expected in `docker port` output:

```text
5672/tcp  -> 127.0.0.1:5673
15672/tcp -> 127.0.0.1:15673
```

In `rabbitmq-diagnostics -s listeners`, expect at least:

```text
Interface: [::], port: 5672, protocol: amqp
Interface: [::], port: 15672, protocol: http
```

**Do not expect the internal listeners to show 5673 or 15673.** Those ports belong to the Docker host mapping, not the broker's `rabbitmq.conf` settings.

Whether listeners show `0.0.0.0`, `[::]`, or another address depending on the IPv4/IPv6 platform still requires actual testing. The broker listener must be able to accept traffic from the container's network namespace; if the broker binds only to `127.0.0.1` **inside the container**, Docker publish forwarding from the host may not reach it. Do not change listener addresses blindly; verify at runtime.

### 5.3. Connecting to the UI and HTTP API from the Host

Open your browser:

```text
URL:       http://127.0.0.1:15673/
Username:  lab_user
Password:  lab_only_123
Vhost:     lab_vhost
```

Procedure:

1. The UI displays the RabbitMQ Management login screen.
2. Sign in with the lab account.
3. Inspect **Overview**, **Connections**, and **Queues and Streams**.
4. Seeing the Management UI open with no connections yet is **normal**: we have not run the Java Client yet.
5. Select the right vhost `lab_vhost` so you don't confuse resources with the default `/` vhost.

Check the API from the terminal:

```bash
# No credentials provided: an HTTP 401 indicates the
# HTTP listener/API received the request and requires authentication.
curl -i http://127.0.0.1:15673/api/overview
```

In Windows PowerShell, `curl` may be an alias for `Invoke-WebRequest`. Use:

```powershell
curl.exe -i http://127.0.0.1:15673/api/overview
```

An HTTP `401 Unauthorized` response in this unauthenticated example **does not mean the port mapping is broken**; on the contrary, the request reached the HTTP API. A `Failed to connect`/`Connection refused` error points to the TCP/mapping/listener layer not working.

To call the API with authentication, use an authorized credential-management method; avoid putting real passwords in URLs, shell history, screenshots, or issue trackers. Merely opening the UI or GETting the API does not send an AMQP message.

### 5.4. Checking the AMQP Port from the Host

On Windows:

```powershell
Test-NetConnection 127.0.0.1 -Port 5673
Test-NetConnection 127.0.0.1 -Port 15673
```

On Linux/macOS if `nc` is available:

```bash
nc -vz 127.0.0.1 5673
nc -vz 127.0.0.1 15673
```

A successful TCP connect **only proves a socket accepted the connection**. It **does not** prove:

- The application speaks the right AMQP protocol.
- The broker authenticates the username/password.
- The vhost is valid and the user has permissions.
- Exchanges/queues/bindings have been declared.
- Publisher confirms/consumer ACKs work.

To verify AMQP for real, run a Java Client smoke test as in section 7.

## 6. Address Table by Client Location

This is the most important part when moving from a personal machine to Docker Compose or Kubernetes.

| Where Is the Client? | Hostname to Use | AMQP Port | Management URL |
| --- | --- | ---: | --- |
| Java running **directly on the host**, lab B | `127.0.0.1` | **5673** | `http://127.0.0.1:15673` |
| Browser/curl on the **host**, lab B | `127.0.0.1` | Does not use AMQP | **`15673`** |
| `docker exec` **inside the RabbitMQ container** | RabbitMQ local listener | **5672** | `http://127.0.0.1:15672` if local Management is enabled |
| App **container on the same Docker Compose network** | `rabbitmq` (service name) | **5672** | `http://rabbitmq:15672` if allowed |
| App container on a **different network** | Cannot resolve service DNS | No connection until networking is configured | Cannot use localhost |
| App on another machine on the LAN | Real host IP/DNS, if published to that interface | Host port allowed by firewall | HTTP Management should go over HTTPS/private access |
| App in Kubernetes in the same namespace/network | Broker Service DNS | **Service port**, typically 5672 or TLS 5671 | Service management port if exposed internally |
| Operator via `kubectl port-forward` | `127.0.0.1` on laptop | Forwarded local port | Forwarded local management port |

### 6.1. Why Doesn't `localhost` Always Point to RabbitMQ?

Each container on a Docker bridge usually has its **own network namespace**:

```text
Host machine:
  localhost = the host machine itself / Docker host networking endpoint

Container "orders-api":
  localhost = container orders-api itself
  NOT container rabbitmq

Container "rabbitmq":
  localhost = the RabbitMQ container itself

If orders-api and rabbitmq share a Compose network:
  orders-api -> rabbitmq:5672  [correct]
  orders-api -> localhost:5672 [wrong, unless RabbitMQ shares the same namespace]
  orders-api -> localhost:5673 [wrong, that is not the app container's host port]
```

Do not hardcode `127.0.0.1` in Spring Boot and then run the app in a separate container; `Connection refused` very often happens because the app is calling **itself**.

### 6.2. A Host Port Is Not a Service-to-Service Port

If a Docker Compose file contains:

```yaml
ports:
  - "127.0.0.1:5673:5672"
  - "127.0.0.1:15673:15672"
```

When on the same Compose network, apps still connect to the RabbitMQ service at `rabbitmq:5672`. Port `5673` is only for **publishing to the host**. You do not need to change service-to-service connections when changing the host port from `5673` to `5674`.

**`expose` vs. `ports`:** `expose` documents ports intended for internal use and does not publish them to the host. Containers on the same network can still connect to the container port even without `ports` or `expose`, as long as the listener, firewall, and permissions allow it.

## 7. Java Client: Real Smoke Test Over the AMQP Port

To prove the connection goes beyond a TCP handshake, we will declare a **temporary exclusive queue** in the lab vhost, publish a message via the default exchange, retrieve it, and send a manual ACK.

### 7.1. Minimal Maven Project

```text
rabbitmq-port-smoke/
├── pom.xml
└── src/main/java/vn/example/PortSmoke.java
```

Contents of `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>vn.example</groupId>
    <artifactId>rabbitmq-port-smoke</artifactId>
    <version>1.0-SNAPSHOT</version>
    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>
    <dependencies>
        <dependency>
            <groupId>com.rabbitmq</groupId>
            <artifactId>amqp-client</artifactId>
            <version>5.38.0</version>
        </dependency>
    </dependencies>
    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.6.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

The RabbitMQ Java Client version above was a released version at the time of writing, used as an example of **pinning a lab dependency**. In real applications, follow the BOM and security patches approved by your organization; the Java Client is released independently of RabbitMQ Server.

### 7.2. Code Running from the Host

Create `src/main/java/vn/example/PortSmoke.java`:

```java
package vn.example;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import com.rabbitmq.client.MessageProperties;

import java.nio.charset.StandardCharsets;

public final class PortSmoke {
    public static void main(String[] args) throws Exception {
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Missing RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();

        // App runs on the HOST, so use host port 5673.
        factory.setHost(env("RABBITMQ_HOST", "127.0.0.1"));
        factory.setPort(Integer.parseInt(env("RABBITMQ_PORT", "5673")));
        factory.setVirtualHost("lab_vhost");
        factory.setUsername("lab_user");
        factory.setPassword(password);
        factory.setConnectionTimeout(5000);

        try (Connection connection =
                 factory.newConnection("port-smoke-host");
             Channel channel = connection.createChannel()) {

            // Server-generated queue name, non-durable, exclusive,
            // auto-delete. Resource used only within this lab connection.
            AMQP.Queue.DeclareOk declared =
                channel.queueDeclare("", false, true, true, null);
            String queueName = declared.getQueue();

            channel.confirmSelect();
            byte[] data = "port-mapping-ok"
                .getBytes(StandardCharsets.UTF_8);

            // Default exchange "", routingKey = server-named queue.
            channel.basicPublish(
                "", queueName, true, MessageProperties.BASIC, data);
            channel.waitForConfirmsOrDie(5000);

            GetResponse delivery = channel.basicGet(queueName, false);
            if (delivery == null) {
                throw new IllegalStateException("Broker returned no message");
            }

            String body = new String(
                delivery.getBody(), StandardCharsets.UTF_8);
            if (!"port-mapping-ok".equals(body)) {
                throw new IllegalStateException(
                    "Unexpected message body: " + body);
            }

            channel.basicAck(
                delivery.getEnvelope().getDeliveryTag(), false);

            System.out.printf(
                "PASS: host=%s port=%d vhost=lab_vhost queue=%s body=%s%n",
                factory.getHost(), factory.getPort(), queueName, body);
        }
    }

    private static String env(String key, String fallback) {
        String value = System.getenv(key);
        return value == null || value.isBlank() ? fallback : value;
    }
}
```

**Why is this test more trustworthy than `nc`?** Because it simultaneously verifies TCP, the AMQP connection handshake, username/password, vhost, queue declaration, publish/confirm, routing via the default exchange, delivery, and manual ACK.

**Limitation:** The temporary queue is non-durable and the message is non-persistent; this test **only verifies connectivity and port mapping**, making no durability claims across restarts. Real workloads require durable exchanges/queues, publisher confirms with correlation/outbox, manual consumer ACK after DB commit, and idempotency.

### 7.3. Running with Bash

```bash
export RABBITMQ_HOST=127.0.0.1
export RABBITMQ_PORT=5673
export RABBITMQ_PASSWORD=lab_only_123

mvn -q compile exec:java -Dexec.mainClass=vn.example.PortSmoke
```

PowerShell:

```powershell
$env:RABBITMQ_HOST = "127.0.0.1"
$env:RABBITMQ_PORT = "5673"
$env:RABBITMQ_PASSWORD = "lab_only_123"

mvn -q compile exec:java "-Dexec.mainClass=vn.example.PortSmoke"
```

Expected output looks similar to:

```text
PASS: host=127.0.0.1 port=5673 vhost=lab_vhost
      queue=amq.gen-... body=port-mapping-ok
```

The generated queue name differs on each run. When the program closes the connection, the exclusive/auto-delete queue is cleaned up. An SLF4J logging warning about no configured backend may appear depending on Java Client dependencies, which **does not mean the AMQP check failed**.

### 7.4. If Java Runs in a Container Instead of the Host

Keep the code identical and only adjust:

```text
RABBITMQ_HOST=rabbitmq
RABBITMQ_PORT=5672
RABBITMQ_PASSWORD=<lab password from secret/compose>
```

The application container must be on the **same Docker network** as the `rabbitmq` service. `127.0.0.1:5673` will not work in that case. To compare, run the same smoke test from the host first, then from an app container in the Compose setup in section 9.

## 8. Spring AMQP: Two Configurations by Where the App Runs

### 8.1. Spring Boot Running on the Host

```yaml
spring:
  rabbitmq:
    host: 127.0.0.1
    port: 5673
    username: lab_user
    password: ${RABBITMQ_PASSWORD}
    virtual-host: lab_vhost
    connection-timeout: 5s
    requested-heartbeat: 30s
```

If your Spring Boot project uses Spring AMQP auto-configuration, these `spring.rabbitmq.*` keys control the client connection factory. Do not set `spring.rabbitmq.port: 15673` just because "the UI opens"; the app will speak AMQP to the HTTP Management listener and fail.

### 8.2. Spring Boot Running in Docker Compose Alongside RabbitMQ

```yaml
spring:
  rabbitmq:
    host: rabbitmq
    port: 5672
    username: lab_user
    password: ${RABBITMQ_PASSWORD}
    virtual-host: lab_vhost
    connection-timeout: 5s
    requested-heartbeat: 30s
```

Only **hostname/port** change because the client runs in a different network; username/password/vhost stay the same. **Do not change `rabbitmq.conf` to move the listener from 5672 to 5673** just because the host port is 5673.

### 8.3. If the Application Uses AMQPS

When using TLS, much more changes than just the port number:

- The broker must have an active **AMQP TLS listener**, typically **container port 5671**.
- Java/Spring must configure SSL/TLS, trust the CA, verify hostname/SAN, and optionally provide client certificates for mTLS.
- URIs must use `amqps://...` when using URI configuration, never confused with `https://...`.
- If Docker publishes `127.0.0.1:5674:5671`, Java on the host connects to **5674** with TLS; containers on the same network use **5671**.
- Using a host port other than 5671 **does not disable TLS**, though the certificate hostname must match the server name the client connects to.

**Do not enable `useSslProtocol()` and point it at the non-TLS `5672` lab**, nor disable certificate verification just to make the connection "stop erroring."

## 9. Docker Compose: Distinguishing Host Port and Service DNS

This is the preferred approach when the lab includes both publisher/consumer containers and RabbitMQ. Compose creates a default network for the project, and each service is reachable by **service name**.

### 9.1. Sample `compose.yaml`

```yaml
services:
  rabbitmq:
    image: rabbitmq:4-management
    hostname: rabbitmq
    environment:
      RABBITMQ_DEFAULT_USER: lab_user
      RABBITMQ_DEFAULT_PASS: lab_only_123
      RABBITMQ_DEFAULT_VHOST: lab_vhost
    ports:
      # Expose host port pair so apps on the HOST can connect:
      - "127.0.0.1:5673:5672"
      - "127.0.0.1:15673:15672"
    healthcheck:
      test: ["CMD", "rabbitmq-diagnostics", "-q", "ping"]
      interval: 10s
      timeout: 5s
      retries: 12

  # INTEGRATION TEMPLATE: only add this service if you have the
  # vn-example/rabbitmq-port-smoke:lab image built in a separate project.
  # app:
  #   image: vn-example/rabbitmq-port-smoke:lab
  #   environment:
  #     RABBITMQ_HOST: rabbitmq
  #     RABBITMQ_PORT: "5672"
  #     RABBITMQ_PASSWORD: lab_only_123
  #   depends_on:
  #     rabbitmq:
  #       condition: service_healthy
```

**No explicit `networks` needed:** Compose automatically creates a project network so the `app` container resolves `rabbitmq`. Never use dynamic container IPs, as IPs can change after recreation.

**`depends_on: condition: service_healthy`** delays starting the app until the broker's healthcheck passes, but **does not replace** client retry/recovery, vhost verification, topology provisioning, or handling later broker restarts.

The credentials in the YAML are a **demo password**; in shared repositories, replace them with secret management and never commit real credentials. The image does not mount a volume, so data is lost when the container is removed/recreated; this is an ephemeral lab.

### 9.2. Compose Commands

```bash
# Run in the directory containing compose.yaml
docker compose up -d
docker compose ps
docker compose port rabbitmq 5672
docker compose port rabbitmq 15672
docker compose exec rabbitmq rabbitmq-diagnostics -s listeners
docker compose exec rabbitmq rabbitmqctl list_vhosts
```

Expected:

- `docker compose port rabbitmq 5672` returns host port **5673** (and host bind address).
- `docker compose port rabbitmq 15672` returns host port **15673**.
- `rabbitmq-diagnostics` inside the container still reports listeners `5672`/`15672`.
- If adding an `app` service in the same project, set `RABBITMQ_HOST=rabbitmq` and `RABBITMQ_PORT=5672`.

**Do not run** `docker run --name rmq-ports-lab` and Compose with the same host ports `5673/15673` simultaneously. Choose one method; otherwise the container started second will fail with **address/port already allocated**.

### 9.3. Compose Does Not Need to Publish AMQP for Same-Network Apps

If the lab **only** contains services on the same Compose network and does not need Java on the host, you can omit:

```yaml
ports:
  - "127.0.0.1:5673:5672"
```

App containers can still call `rabbitmq:5672` over the internal network. You only need to publish a host port when clients **outside the network** must connect. You may keep the Management port bound locally for a browser, or disable/restrict it when not needed.

## 10. Port Conflicts and How to Change Ports Safely

### 10.1. Running Multiple RabbitMQ Labs on the Same Machine

Two containers can both listen on `5672` **inside each container** because they have separate network namespaces. What cannot be done simultaneously is **binding the same host IP:port**.

| Lab | Container AMQP | Host AMQP | Container HTTP | Host HTTP |
| --- | ---: | ---: | ---: | ---: |
| `rmq-lab-a` | 5672 | 5673 | 15672 | 15673 |
| `rmq-lab-b` | 5672 | 5674 | 15672 | 15674 |
| `rmq-lab-c` | 5672 | 5675 | 15672 | 15675 |

Even though all containers use `container:5672`/`container:15672`, each host port must differ on the same interface.

Example starting an independent lab B, **only if the new host ports are free**:

```bash
docker run --rm -d --name rmq-lab-b -p 127.0.0.1:5674:5672 -p 127.0.0.1:15674:15672 -e RABBITMQ_DEFAULT_USER=lab_user -e RABBITMQ_DEFAULT_PASS=lab_only_123 -e RABBITMQ_DEFAULT_VHOST=lab_vhost rabbitmq:4-management
```

**Do not change RabbitMQ's listener inside the container to 5674.** Changing the host port does not alter exchanges, queues, vhosts, users, credentials, or RabbitMQ node internals.

### 10.2. One Host Port Cannot Map to Two Containers Simultaneously

When you see a Docker error such as:

```text
Ports are not available: exposing port TCP
127.0.0.1:5673 ... bind: address already in use
```

Troubleshooting steps:

1. Run `docker ps` to see which container already published this port.
2. Check whether another service (database, local RabbitMQ, application) is using it.
3. Choose another host port, such as `5676`, and update **only** the client running from the host.
4. Keep container port `5672` if the broker still listens on the default.
5. Run `docker port` + the smoke test to verify.

Do not kill someone else's container or alter production firewalls just to free a port for a lesson.

### 10.3. Mappings Do Not Change Automatically on an Existing Container

The `-p` mappings are normally fixed at **container creation time**. There is no way to edit port mappings of a running Docker container like editing an application config value.

If you want to change the host port of a **lab container with no data worth keeping**, stop/remove it and create a new container with a different `-p`. If the container has a **real data volume**, manage its lifecycle/volume and backups before recreating. **Never delete a production volume just to change a port.**

## 11. How Does a RabbitMQ Listener Differ from Docker Mapping?

There are two independent configuration layers.

### 11.1. Broker Configuration `rabbitmq.conf`

Example listener configuration:

```ini
# Illustrates RabbitMQ configuration only, not Docker.
listeners.tcp.default = 5672
management.tcp.port = 15672
```

When RabbitMQ already listens on these two ports inside the container, Docker can publish them to host **5673 and 15673** without touching `rabbitmq.conf`.

Conversely, if you intentionally change them:

```ini
listeners.tcp.default = 5678
management.tcp.port = 15678
```

then the Docker mapping must also point to the **new container ports**, for example:

```text
-p 127.0.0.1:5673:5678
-p 127.0.0.1:15673:15678
```

However, these are **two separate configuration steps**, not an automatic side effect. You do not need to do this to learn port mapping.

### 11.2. Opening a Docker Port Does Not Make RabbitMQ Create a Listener

Suppose you run:

```text
-p 127.0.0.1:5674:5671
-p 127.0.0.1:15674:15671
```

This only publishes **container ports 5671 and 15671**. If the broker is not configured for AMQP TLS/Management HTTPS:

- `rabbitmq-diagnostics listeners` will **not** list 5671/15671.
- Java `amqps://127.0.0.1:5674` and browser `https://127.0.0.1:15674` will not work.
- Fix it by **properly configuring TLS listeners/certificates**, or falling back to non-TLS ports in an isolated lab—never by pointing `http` at a TLS port.

**Distinction:** `5671` is **AMQP over TLS**, while `15671` is **HTTPS** for Management; TLS is the security layer and does not merge the two protocols into one.

### 11.3. TLS in Labs and Production

In production, you should:

1. Configure the broker AMQP TLS listener with proper certificates/private keys and CA.
2. Use `amqps`, client truststore/CA, and hostname verification; mTLS when required by policy.
3. Configure an independent Management HTTPS listener or place Management behind a secured TLS reverse proxy.
4. Expose Management only via private networks, VPN/bastion, or ingress with auth/ACL.
5. Never log private keys, passwords, or URIs containing credentials; store secrets in an approved secret mechanism.
6. Test certificate expiration/rotation and SNI/SAN when running behind a load balancer.

**Do not use `useSslProtocol()` against a plaintext-only broker, and do not disable certificate verification just to make a test "pass."** Docker `-p` does not perform a TLS handshake on behalf of the broker or a proxy.

## 12. HTTP Management, AMQP, and CLI Are Three Different Paths

Learners often lump everything together as "connecting to RabbitMQ." In reality, there are multiple paths:

| Tool | Typical Port / Protocol | Purpose |
| --- | --- | --- |
| Java `ConnectionFactory` | `5672`/`5671` AMQP | Publish/consume, declare topology |
| Spring `RabbitTemplate` | `5672`/`5671` AMQP | Publish, confirms/returns |
| Spring `@RabbitListener` | `5672`/`5671` AMQP | Consume, manual ACK |
| Browser Management UI | `15672` HTTP or `15671` HTTPS | Inspect exchanges/queues/bindings/metrics |
| `curl /api/overview` | `15672`/`15671` HTTP(S) | REST API |
| `rabbitmq-diagnostics`/`rabbitmqctl` | Erlang distribution/epmd to node | Internal admin/CLI operations, **does not use AMQP 5672** |
| Prometheus scraper | `15692` HTTP if plugin enabled | Metrics scraping |

### 12.1. Why Doesn't `rabbitmqctl` Run from the Host Use Port 5673?

`rabbitmqctl` is a node administration CLI using **Erlang distribution** and authenticated with an Erlang cookie—it is not an AMQP publisher. It does not turn `-p 5673:5672` into a channel for invoking the RabbitMQ CLI.

In the lab, the simplest way is:

```bash
docker exec rmq-ports-lab rabbitmqctl list_vhosts
docker exec rmq-ports-lab rabbitmq-diagnostics -s listeners
```

There is no need to publish `4369` or `25672` to the host. In production clusters, the CLI relies on node names, cookies, internal networking, and proper permissions; never expose distribution ports publicly just to call the CLI from a laptop.

### 12.2. The Prometheus Port Is Not the Management Port

If you want to measure queue backlog, consumer count, publisher confirms, or resource alarms with Prometheus, you need the `rabbitmq_prometheus` plugin and its listener, typically `15692` internally.

```bash
# Only if the lab requires Prometheus; not required for this lesson.
docker exec rmq-ports-lab rabbitmq-plugins enable rabbitmq_prometheus
docker exec rmq-ports-lab rabbitmq-diagnostics -s listeners
```

**Note:** If the container was **not created with `-p` for 15692**, enabling the plugin only makes the listener reachable to scrapers on the same network (if network/ACLs permit); it does not retroactively add a host port mapping. To let a host scraper access it, you must deliberately configure host port publishing and consider security. Do not expose Prometheus metrics to the Internet.

## 13. Kubernetes: `port-forward` Is Not the Same as a Service Port

When moving up to cluster environments, Docker's host/container pair corresponds roughly to **Service port / targetPort / local port-forward** in Kubernetes.

Conceptual example:

```text
Spring app in Kubernetes:
  host = rabbitmq.messaging.svc.cluster.local
  port = Service port (e.g. 5672)

RabbitMQ Pod:
  AMQP listener = targetPort 5672
  HTTP Management = targetPort 15672

Admin on laptop:
  kubectl port-forward svc/<rabbitmq-service> 5673:5672 15673:15672
  Java local -> 127.0.0.1:5673
  Browser local -> http://127.0.0.1:15673
```

Commands **illustrating an authorized environment only**:

```bash
# Read-only command: inspect services in namespace
kubectl -n messaging get svc

# When the service actually exposes the corresponding ports:
kubectl -n messaging port-forward svc/rabbitmq 5673:5672 15673:15672
```

Replace the `rabbitmq` service name and `messaging` namespace with your actual names; the RabbitMQ Cluster Operator may create multiple services with different roles. `port-forward` remains active **only while the terminal session runs** and can break if pods or networking change. It is useful for debugging, **not a production HA connection path**.

**Never put `127.0.0.1:5673` into an app Pod's config** just because your laptop is running `port-forward`. Pods must still connect to the **Service DNS** over the cluster network. Also do not equate Kubernetes NodePort/Ingress/LoadBalancer with Docker `-p` without understanding the network and security boundaries.

## 14. Layer-by-Layer Troubleshooting Table

| Symptom | Likely Cause to Check | How to Verify | Resolution |
| --- | --- | --- | --- |
| `docker run` reports `address already in use` | Host port already occupied | `docker ps`, `Get-NetTCPConnection`/`lsof` | Change the **host port**, keep the container port |
| `docker ps` does not show the container | Container not running or exited | `docker ps -a`, `docker logs` | Check startup/image/config |
| `docker port` looks right, yet Java gets `Connection refused` | Listener not ready, wrong IP/port, container down | `rabbitmq-diagnostics listeners`, TCP test | Start broker, use `5673` from host |
| `localhost:5672` fails, `localhost:5673` succeeds | Host mapping is `5673:5672` | `docker port` | Host Java app uses 5673 |
| Containerized Java calling `localhost:5673` gets refused | `localhost` refers to the **app container**, not broker | Compose network/DNS, app config | Call `rabbitmq:5672` |
| Browser opening `http://127.0.0.1:5673` fails | Port 5673 is AMQP, not HTTP | `docker port` | Use `http://127.0.0.1:15673` |
| Java AMQP connecting to `15673` gets `protocol/header` error | Speaking AMQP to the HTTP listener | Logs, effective port | Use AMQP host port 5673 |
| HTTP API returns `401 Unauthorized` | API works, missing/invalid auth | `curl -i /api/overview` | Use authorized account/credentials |
| UI returns `403 Forbidden` | Authenticated, lacks role/permissions | User tags, server logs | Grant needed permissions; avoid admin user for apps |
| `ACCESS_REFUSED` on AMQP connect | Wrong password/vhost permissions/`guest` restriction | Server auth logs, `list_users`, `list_permissions` | Fix account and vhost; do not change ports blindly |
| TLS handshake error on 5672 | Client uses TLS against plaintext listener | `listeners`, Java SSL config | Use TLS listener 5671 (or its mapped host port) |
| HTTP to 15671 reports SSL/protocol error | Wrong scheme or HTTPS not enabled | `listeners`, certificate | Enable HTTPS listener and use `https://` |
| `404 NOT_FOUND - no exchange` after connecting | Exchange does not exist in vhost | `list_exchanges -p` | Provision/fix exchange name, open a new channel |
| `312 NO_ROUTE` | Exchange exists, no binding matches | `list_bindings`, returns | Fix routing/bindings; unrelated to port mapping |
| `406 PRECONDITION_FAILED` | Redeclared queue/exchange with mismatched properties | Queue/exchange inventory | Fix declaration; do not delete queues holding data |
| TCP opens, but Java auth times out | Broker overload, TLS mismatch, proxy, still starting | Broker logs, handshake, alarms | Trace from socket to protocol/auth |
| `rabbitmqctl` from host fails on 5673 | CLI uses Erlang distribution, not AMQP | `docker exec ... rabbitmqctl` | Run CLI in container or authorized admin environment |
| `http://127.0.0.1:15673` reachable from LAN | Host port bound too broadly or firewall/proxy issue | `docker port`, host bind addr | Bind `127.0.0.1`, tighten firewall/auth |
| Browser UI opens, but publisher cannot connect | 15672 listener healthy, AMQP listener not necessarily healthy | Check 5672 separately + Java handshake | Verify both ports and vhost |
| App in Compose only connects after restart | Startup race, broker not ready, missing recovery | Healthcheck, logs, client retries | Proper readiness + retries/reconnect lifecycle |

### 14.1. Six-Step Procedure When "Cannot Connect to RabbitMQ"

**Step 1 — Determine where the client runs.** Host, Compose container, VM, or Pod? Record the effective hostname/port. Do not swap IPs/ports by guesswork.

**Step 2 — Determine the protocol.** AMQP, AMQPS, HTTP, HTTPS, or Erlang CLI? Use the matching port/protocol.

**Step 3 — Check port publishing.** For Docker from the host, run `docker port <container>`. If the expected mapping is missing, adjust how the container is run—do not point host Java at an unpublished internal port.

**Step 4 — Check actual listeners.** Run `docker exec ... rabbitmq-diagnostics -s listeners`. A port missing from the listener list means the broker is not accepting connections there.

**Step 5 — Check TCP and handshake.** `Test-NetConnection` or `nc`, followed by the Java smoke test/HTTP API. TCP connect succeeding **does not guarantee** auth/vhost/TLS are right.

**Step 6 — Check topology only after connection succeeds.** `list_exchanges`, `list_queues`, `list_bindings`, permissions, and confirms/returns. Do not try to fix `404 no exchange` by changing `5673` to `15673`.

### 14.2. Diagnostic Log Template

```text
Environment:                  local Docker lab B
Client location:              Windows host
Client protocol:              AMQP 0-9-1 (no TLS)
Effective endpoint:           127.0.0.1:5673
Docker port mapping:          5673 -> 5672
Broker AMQP listener:         5672
Broker Management listener:   15672
Management URL from host:     http://127.0.0.1:15673
Vhost / username:             lab_vhost / lab_user
TCP connect test:             PASS
AMQP Java smoke test:         PASS
HTTP /api/overview (no auth): 401 expected
Exchange/queue scope:         lab only
Secrets in logs:              NONE
Decision:                     PASS / FAIL / INCOMPLETE
```

This information gives anyone enough context to investigate routing next without guessing which node or vhost each tool is hitting.

## 15. Security When Publishing Ports

### 15.1. Risky Defaults

```text
-p 5672:5672
-p 15672:15672
```

Without a host IP, Docker usually binds to **all interfaces**. On a laptop on public Wi-Fi or a machine with a public IP, RabbitMQ/Management could be exposed unintentionally if firewall rules permit.

Replace with:

```text
-p 127.0.0.1:5673:5672
-p 127.0.0.1:15673:15672
```

This is a safeguard for a **local lab**, not a complete security strategy. Docker Engine versions prior to **28.0.0** had caveats where hosts on the same LAN could reach loopback-bound ports under certain setups; keep Docker updated and use a firewall where strict security is needed.

### 15.2. Do Not Use `guest` from App Containers

RabbitMQ includes a default `guest` user, but by default it **is only allowed to connect via local loopback from the broker's perspective**. An app in another container over a bridge network looks like a remote client, so `guest/guest` may be rejected even when host and port are right.

**Do not configure:**

```ini
# NOT RECOMMENDED: removes default protection on guest.
loopback_users = none
```

Create a dedicated application user and grant permissions on the **right vhost**. This lesson created `lab_user` via image initialization variables. In production, scope each user to the needed `configure`/`write`/`read` permissions, prefer TLS, and use secret management.

### 15.3. Management UI Is an Administrative Surface

The UI/HTTP API can read topology and modify/delete resources depending on permissions. Therefore:

- Never expose `15672` to the Internet on a lab image with simple passwords.
- Use a VPN/bastion/private network, a TLS reverse proxy, authentication/authorization, and auditing.
- Do not grant dev/test accounts production admin roles.
- Enable `management` only where needed; separate read-only monitoring roles from mutating roles.
- API screenshots/logs can expose topology and sensitive data; redact before sharing.
- Docker's `127.0.0.1` binding is not RabbitMQ access control; valid accounts and vhosts are still required.

### 15.4. Cluster Ports Are Not Application Ports

`4369` and `25672` serve Erlang node discovery/distribution and CLI operations, involving cluster cookies and node names. Never open them to the public Internet just to run `rabbitmqctl` from the Docker host. For production clusters, configure internal inter-node networking per RabbitMQ docs and restrict access.

Normal publisher/consumer apps only need the AMQP/AMQPS listener; browsers/admins need a protected Management endpoint; observability uses the internal Prometheus listener when enabled.

## 16. Verification Exercises, Intentional Faults, and Answers

### Exercise 1 — Reading Mappings

Given:

```text
-p 127.0.0.1:5678:5672
-p 127.0.0.1:15678:15672
```

**Question:** Which port does the Java Client on the host use? What URL does the browser open? Inside the container, which ports does `rabbitmq-diagnostics listeners` show?

> **Answer:** Host Java uses **5678**; browser opens `http://127.0.0.1:15678`; inside, the broker still listens on AMQP **5672** and HTTP Management **15672**.

### Exercise 2 — App Running in Docker Compose

`compose.yaml`:

```yaml
services:
  rabbitmq:
    image: rabbitmq:4-management
    ports:
      - "127.0.0.1:5673:5672"
  app:
    image: my-app:lab
    environment:
      RABBITMQ_HOST: localhost
      RABBITMQ_PORT: "5673"
```

**Question:** Why does `app` get `Connection refused`?

> **Answer:** Inside `app`, `localhost` is the app container itself. Because both services share the Compose network, set `RABBITMQ_HOST=rabbitmq` and `RABBITMQ_PORT=5672`; host port 5673 is not for service-to-service connections.

### Exercise 3 — UI Opens, Java Still Errors

The browser accesses `http://127.0.0.1:15673` fine. Java calls `127.0.0.1:15673` over AMQP.

> **Answer:** Port `15673` maps to Management **HTTP**. Java must call AMQP host port **5673**. UI success does not prove AMQP connectivity.

### Exercise 4 — Distinguishing TCP and Authentication

`Test-NetConnection 127.0.0.1 -Port 5673` returns `TcpTestSucceeded=True`. Java still receives `ACCESS_REFUSED`.

> **Answer:** TCP reached the broker, but authentication, vhost/permissions, or the `guest` loopback restriction failed. Inspect broker auth logs and the client's effective credentials; do not alter Docker port mappings when TCP already works.

### Exercise 5 — Enabling HTTPS Fails

You add `-p 127.0.0.1:15674:15671` to Docker `run`, yet `https://127.0.0.1:15674` does not work.

> **Answer:** Docker `-p` does not create a **Management TLS listener**. You must configure `management.ssl.port`/certificates and verify listener 15671, or use HTTP 15672 in a local lab.

### Exercise 6 — Two RabbitMQ Containers

Lab A uses `127.0.0.1:5673:5672`. Can Lab B use `127.0.0.1:5674:5672`?

> **Yes.** Each container has its own internal port 5672; what must differ is the **host port**. When pointing apps to A or B, choose the matching hostname/port/vhost.

### Exercise 7 — AMQP TLS Port

The broker has a `5671` TLS listener inside and Docker maps `127.0.0.1:5679:5671`. Where does Java on the host connect?

> **Answer:** `127.0.0.1:5679` **with TLS enabled and a valid trusted certificate**. Do not use plaintext simply because the host port number is 5679.

### Exercise 8 — RabbitMQ CLI

You run `rabbitmqctl` from your laptop targeting `127.0.0.1:5673` and it fails, even though Java publishes fine.

> **Answer:** `rabbitmqctl` does not use the AMQP port; it uses Erlang distribution/CLI authentication. With a Docker lab, use `docker exec rmq-ports-lab rabbitmqctl ...`; never expose cluster ports to the Internet.

### Exercise 9 — API Returns 401

`curl -i http://127.0.0.1:15673/api/overview` returns status `401`; is the mapping broken?

> **No.** That is the Management API's HTTP response requesting authentication. Provide authorized credentials; do not change the port to 5673.

### Exercise 10 — Cluster Admin from the Internet

A learner plans to run `docker run -p 4369:4369 -p 25672:25672 -p 15672:15672` on a VM with a public IP for easier debugging.

> **Unsafe.** Never expose Erlang distribution/epmd and Management to public networks this way. Use a private network/bastion, authorized access, and HTTPS; in local labs bind to loopback.

### 16.1. Ordered Control Experiments

Perform on a personal machine authorized to run Docker:

1. Start lab B with `5673:5672` and `15673:15672`.
2. Run `docker port` and record both mappings.
3. Run `rabbitmq-diagnostics listeners` and record both internal listeners.
4. Open UI `http://127.0.0.1:15673` and log in as `lab_user`.
5. Test TCP host ports `5673` and `15673`.
6. Run the Java smoke test from the host against `127.0.0.1:5673`; capture `PASS` output.
7. **Intentionally** change the Java port to `15673` for **one lab run**, record the protocol/handshake error, then restore `5673`.
8. **Intentionally** change the Java port to `5672` (unmapped in lab B) to compare `Connection refused`; verify beforehand that no other RabbitMQ on the host listens on 5672.
9. Try Compose: use `rabbitmq:5672` from an app container and confirm `localhost:5673` is not used.
10. Complete the evidence table and intentionally remove the lab container when no longer needed.

**Never inject intentional faults in production.** Steps 7/8 must happen in an isolated lab where no real apps or queues are affected.

### 16.2. Results Record Sheet

| Item | Result to Record | PASS When |
| --- | --- | --- |
| Docker published AMQP | Host `127.0.0.1:5673` → container `5672` | `docker port` matches |
| Docker published Management | Host `127.0.0.1:15673` → container `15672` | `docker port` matches |
| RabbitMQ listeners | AMQP 5672, HTTP 15672 | Confirmed by `rabbitmq-diagnostics` |
| Browser UI | `http://127.0.0.1:15673` | Login shows Overview |
| Unauthenticated HTTP GET | `401` properly understood | API returns HTTP, not TCP refusal |
| AMQP TCP | `127.0.0.1:5673` | TCP connect succeeds |
| Java smoke | Temp queue, publish confirm, get + ack | Program prints `PASS` |
| Docker app connection | `rabbitmq:5672` | App container connects properly |
| TLS listener | Never assume 5671/15671 exist | Listener verified before client setup |
| Security | Published ports loopback-only, lab credentials | No production credentials or public ports |

## 17. Lab Cleanup, Summary, and References

### 17.1. Stopping the Lab Properly

If using `docker run --rm`:

```bash
# Only run after confirming this is your personal lab container.
docker stop rmq-ports-lab
```

If using Docker Compose:

```bash
# Run in the directory containing the lab's compose.yaml.
docker compose down
```

**Do not run `docker compose down -v` or delete another project's volumes.** The sample Docker lab intentionally mounts no volume; if you added a volume to retain data, verify backups/data ownership before deleting. Never stop a production broker to complete this step.

### 17.2. Five Rules to Remember

1. **5672 is AMQP, 15672 is HTTP Management**; 5671/15671 are two **distinct** TLS listeners that must be explicitly configured.
2. Docker `-p HOST_PORT:CONTAINER_PORT` **does not** change the port RabbitMQ listens on inside the container.
3. Java running **on the host** uses the **host port**; Java running **on the Compose network** uses **service name + container/service port**.
4. `docker port` proves the mapping, `rabbitmq-diagnostics listeners` proves the listener, and the **AMQP smoke test** proves real handshake/auth/vhost/publish behavior.
5. In labs, **bind `127.0.0.1`**, use dedicated users, and avoid exposing Management/cluster ports to the Internet; production demands TLS, RBAC, and monitoring.

### References

- [RabbitMQ — Networking](https://www.rabbitmq.com/docs/networking): AMQP 5672/5671 ports, Management 15672/15671, Erlang distribution, plugins, and listener interfaces.
- [RabbitMQ — Management Plugin](https://www.rabbitmq.com/docs/management): Management UI/API, enabling the plugin, HTTP/HTTPS ports, and port settings.
- [RabbitMQ — Troubleshooting Network Connectivity](https://www.rabbitmq.com/docs/troubleshooting-networking): `rabbitmq-diagnostics listeners`, TCP/firewalls, and broker interfaces.
- [RabbitMQ — Troubleshooting TLS-enabled Connections](https://www.rabbitmq.com/docs/troubleshooting-ssl): AMQP TLS listeners, certificate issues, and protocol mismatches.
- [RabbitMQ — Access Control](https://www.rabbitmq.com/docs/access-control): user/vhost permissions, `guest` loopback-only restrictions, and security.
- [RabbitMQ — Installing RabbitMQ / Docker](https://www.rabbitmq.com/docs/download): `rabbitmq:4-management` image and Docker commands for local labs.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): Java `ConnectionFactory`, channels, publish/consume, and recovery.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): publish confirmations, manual consumer ACK, and reliability boundaries.
- [Docker Docs — Publishing and Exposing Ports](https://docs.docker.com/get-started/docker-concepts/running-containers/publishing-ports/): host IP/host port/container port syntax and `EXPOSE` semantics.
- [Docker Docs — Port Publishing and Mapping](https://docs.docker.com/engine/network/port-publishing/): port exposure, loopback binding, and firewall/Docker version notes.
- [Docker Docs — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/): default networks, service-name DNS, and container ports.
- [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/): `ConnectionFactory`, `RabbitTemplate`, `@RabbitListener`, and related Spring Boot properties.

**Conclusion:** When encountering a RabbitMQ connection error in a lab, don't change ports at random. Identify **where the client runs → which protocol → which address/host port → which Docker mapping → which broker listener → which user/vhost**. With `127.0.0.1:5673:5672` and `127.0.0.1:15673:15672`, host Java uses **5673**, host browsers use **15673**, while the broker and apps on the same Docker network continue using **5672/15672**.
