# Preparing JDK, Gradle, Docker, and Messaging Send/Receive Tools

> **Chapter:** Lab Setup  
> **Scope:** Apache ActiveMQ Classic and Apache ActiveMQ Artemis; hands-on asynchronous communication using queues, topics, and JMS in Java.  
> **Expected outcome:** The development machine can run a broker in Docker, send/receive messages via command-line tools, compile and run a Java application using Gradle, read messages on the console, and troubleshoot common setup errors.

## 1. What Will This Lab Build?

In asynchronous integration, a **producer** sends messages to a **message broker**, while a **consumer** receives and processes messages independently. This guide prepares the toolset so that subsequent labs can focus on JMS, acknowledgment, transactions, redelivery, dead-letter queues (DLQ), security, and operations instead of getting stuck on machine configuration.

```mermaid
flowchart LR
    subgraph Host["Development machine"]
        J["Java 17 application<br/>Gradle + JMS client"]
        CLI["Terminal / Artemis CLI"]
        WEB["Browser<br/>Web console"]
    end
    subgraph Docker["Docker container"]
        B[("ActiveMQ Artemis<br/>Broker")]
        Q[("Queue: lab.orders")]
        T[("Topic: lab.events")]
        B --- Q
        B --- T
    end
    J <-->|"TCP 61616"| B
    CLI <-->|"TCP 61616"| B
    WEB -->|"HTTP 8161"| B
```

In the diagram, **61616** is the messaging connection port, while **8161** is the management console port for the lab configuration. These ports serve different purposes: being able to open the web console does not mean the Java application can connect to the broker.

We choose **Artemis** as the primary broker to demonstrate the Java application with `jakarta.jms`. At the end of this guide, there are instructions to start **ActiveMQ Classic** separately for comparison, along with a table for selecting the corresponding JMS client. The two brokers have different architectures and configurations; avoid assuming that swapping containers will automatically keep all source code compatible.

### 1.1 Minimum Requirements and Organization

| Tool | Purpose | How to verify |
|---|---|---|
| JDK 17 | Compile and run Java applications. | `java -version`, `javac -version` |
| Gradle 8.x | Download JMS libraries, compile, and run the lab application. | `gradle --version` or Gradle Wrapper |
| Docker Engine / Docker Desktop | Run the broker isolated from the development machine. | `docker version`, `docker info` |
| Docker Compose plugin (recommended) | Easily start the repeatable lab configuration. | `docker compose version` |
| Terminal | Run installation, Docker, Gradle, and CLI commands. | PowerShell or Bash/Zsh |
| Browser | Inspect the broker via the web console. | Access `http://localhost:8161/console` |

We recommend using **JDK 17 LTS** and Gradle **8.10.2** for the examples in this guide; this is an illustrative version set to keep the instructions consistent, not a requirement that every ActiveMQ project must use these exact versions. If using a real project's Gradle Wrapper, prefer the version pinned by the project. Your machine should have enough memory for both Docker and the JVM; at least a few GB of free RAM are needed when running an IDE, broker, and test application simultaneously.

To remain OS-independent, this guide distinguishes:

- **Windows:** run commands in **PowerShell**, using `gradlew.bat`.
- **Linux/macOS:** run commands in **Bash/Zsh**, using `./gradlew`.
- **Docker:** the `docker ...` syntax is virtually identical across all three platforms.

## 2. Installing the JDK and Verifying the Java Environment

The **JDK (Java Development Kit)** includes `javac` for compiling and `java` for running programs. Installing only the JRE is not enough if you need to compile source code.

### 2.1 Installing JDK 17

Choose a maintained JDK 17 distribution, such as **Eclipse Temurin**, Microsoft Build of OpenJDK, or your OS OpenJDK package. You can download the installer from [Eclipse Adoptium](https://adoptium.net/) and follow the instructions for Windows/macOS/Linux.

- On **Windows**, install the JDK and ensure a new terminal recognizes `java` and `javac` via `PATH`. If your IDE or Gradle does not detect it automatically, configure `JAVA_HOME` to point to the **JDK root directory**, not to `bin`.
- On **macOS/Linux**, use the appropriate installer or package manager; then set `JAVA_HOME` if the environment has multiple JDKs. Do not assume the installation path is identical across all machines.

Open a **new terminal** to avoid retaining stale environment variables, then run:

```bash
java -version
javac -version
```

The result is valid when both commands succeed and display major version **17**. On PowerShell, you can inspect further:

```powershell
$env:JAVA_HOME
Get-Command java
Get-Command javac
```

On Bash/Zsh:

```bash
echo "$JAVA_HOME"
command -v java
command -v javac
```

If `java` and `javac` report different versions, your machine may be prioritizing two different JDKs in `PATH`. Fix `JAVA_HOME`/`PATH` before moving on to Gradle. An empty `JAVA_HOME` line is not necessarily an error if Gradle and `javac` still select the right JDK; in projects with multiple JDKs, configure it explicitly.

## 3. Preparing Gradle and the Gradle Wrapper

**Gradle** manages dependencies, compiles code, runs tests, and packages applications. The **Gradle Wrapper** (`gradlew` / `gradlew.bat` and its accompanying configuration files) locks the Gradle version per project so builds are consistent across machines.

### 3.1 Checking Gradle

If Gradle is not installed yet, install a version compatible with JDK 17 following the [official guide](https://gradle.org/install/). Check:

```bash
gradle --version
```

In the output, pay attention to the **Gradle version** and the **JVM** running Gradle. Your machine needs network connectivity the first time Gradle downloads the distribution and libraries.

For a new project, once Gradle is installed, generate the Gradle Wrapper:

```bash
gradle wrapper --gradle-version 8.10.2
```

This command must be run **inside the Gradle project directory that already contains `settings.gradle` and `build.gradle`**. The wrapper generates `gradlew`, `gradlew.bat`, and files under `gradle/wrapper/`; keep them in version control in real projects.

From there, use the command matching your OS:

| Task | Windows PowerShell | Linux/macOS |
|---|---|---|
| Check version | `.\gradlew.bat --version` | `./gradlew --version` |
| Compile | `.\gradlew.bat classes` | `./gradlew classes` |
| Run application | `.\gradlew.bat run --args="produce queue"` | `./gradlew run --args="produce queue"` |

On Linux/macOS, if `./gradlew` lacks execute permission, run `chmod +x gradlew` once in the project directory. You can use the `gradle` command instead of the wrapper for quick tests, but the wrapper is preferable when sharing guides and source code.

## 4. Installing Docker and Checking the Daemon

Docker lets you run the broker and tear down the test environment without installing the broker directly onto your OS. On Windows/macOS, use Docker Desktop; on Linux, you can use Docker Engine with the Compose plugin. On Windows, Docker Desktop typically uses the **WSL 2 backend**; make sure WSL/virtualization is enabled according to your system instructions.

Reference documentation: [Docker Engine](https://docs.docker.com/engine/) and [Docker Desktop](https://docs.docker.com/desktop/).

Run the following commands:

```bash
docker --version
docker version
docker info
docker compose version
```

`docker --version` only shows that the **Docker CLI** is installed; `docker info` and the **Server** section in `docker version` confirm that the Docker daemon is actually running. If the terminal returns `Cannot connect to the Docker daemon`, start Docker Desktop/service before pulling images.

**Enterprise environment note:** networks with proxies or registry mirrors may require Docker configuration before images and Gradle dependencies can be downloaded. Do not bypass your organization's proxy and registry authentication policies.

## 5. Starting ActiveMQ Artemis with Docker

To avoid exposing the broker on other network interfaces, this example binds ports to **`127.0.0.1`**. We create a dedicated lab account for use only on the development machine:

| Parameter | Lab value |
|---|---|
| Docker container | `amq-artemis-lab` |
| Broker inside container | TCP `61616` |
| Web console inside container | HTTP `8161` |
| Development machine ports | `127.0.0.1:61616`, `127.0.0.1:8161` |
| Lab user | `labuser` |
| Lab password | `labpass123` |

The password above is **only for local machine demonstration**, not a secure configuration for production environments.

### 5.1 Quick Run with `docker run`

Create a volume to persist the broker instance and data across **container delete/recreate** cycles if compatible with the image being used:

```bash
docker volume create amq-artemis-lab-data
```

Run the container:

```bash
docker run -d --name amq-artemis-lab -p 127.0.0.1:61616:61616 -p 127.0.0.1:8161:8161 -e ARTEMIS_USER=labuser -e ARTEMIS_PASSWORD=labpass123 -v amq-artemis-lab-data:/var/lib/artemis-instance apache/activemq-artemis:latest-alpine
```

Meaning of the options:

- `-d`: run in the background;
- `--name`: assign a stable name for inspection/log commands;
- `-p host:container`: publish the TCP messaging port and HTTP console port to the development machine;
- `-e`: supply the initial credentials when the image initializes the broker;
- `-v`: mount a named volume so data does not depend on the container's temporary filesystem.

`latest-alpine` helps you get started quickly, but it **does not pin a version**; results may change over time. When reproducing results for a team, replace it with a specific Artemis tag/digest verified with the image and JMS client your project uses. Do not change the image or delete a lab volume containing data you need to keep without backing it up first.

Inspect the container and logs:

```bash
docker ps --filter name=amq-artemis-lab
docker logs --tail 100 amq-artemis-lab
```

In the logs, look for signs that the broker has started along with its acceptors/listeners. Wait for the bootstrap process to complete before sending/receiving; `docker ps` showing the container as **Up** does not guarantee the broker is ready to accept connections.

Access:

- **Artemis web console:** `http://localhost:8161/console`
- **Java/CLI connection from development machine:** `tcp://localhost:61616`
- **Lab credentials:** `labuser` / `labpass123`

The Artemis console typically uses the **Hawtio** management UI. If the UI path changes depending on the image version, check the logs and documentation for the specific image you are running. For a remote Docker host, `localhost` in the examples must be replaced with the reachable Docker host address and corresponding security configuration.

### 5.2 Repeatable Configuration Option with Compose

If your team uses Docker Compose, place the following content in **`compose.yaml` in your team's lab directory**:

```yaml
services:
  artemis:
    image: apache/activemq-artemis:latest-alpine
    container_name: amq-artemis-lab
    environment:
      ARTEMIS_USER: labuser
      ARTEMIS_PASSWORD: labpass123
    ports:
      - "127.0.0.1:61616:61616"
      - "127.0.0.1:8161:8161"
    volumes:
      - artemis-data:/var/lib/artemis-instance

volumes:
  artemis-data:
```

Run `docker compose up -d`, follow logs with `docker compose logs -f artemis`, and stop with `docker compose down`. **Choose one of either `docker run` or Compose**, since both examples use the same container name and ports. The Compose volume may have a different name than the `docker run` volume because Compose prepends the project name.

## 6. Tools to Send/Receive Messages Without Writing Java

Once the broker is up, you can send/receive a few messages using the **Artemis CLI** inside the container. This is a way to smoke-test connectivity and queues before testing Gradle.

### 6.1 Producing Messages with the Artemis CLI

Run from the **development machine's terminal**; `docker exec` executes the CLI **inside the container**:

```bash
docker exec amq-artemis-lab /var/lib/artemis-instance/bin/artemis producer --url tcp://localhost:61616 --user labuser --password labpass123 --destination queue://lab.cli.orders --message-count 3
```

Then receive the three messages:

```bash
docker exec amq-artemis-lab /var/lib/artemis-instance/bin/artemis consumer --url tcp://localhost:61616 --user labuser --password labpass123 --destination queue://lab.cli.orders --message-count 3
```

With Artemis's default configuration allowing **auto-create address/queue**, `lab.cli.orders` is created on access. If broker policy disables auto-creation, you must create the address/queue beforehand via the management UI or admin CLI. Some image tags may organize the executable path differently; if the CLI does not exist at the path above, check the documentation for your specific image. `--message-count` is the number of messages the tool will send or wait to receive, not the number of messages remaining in the queue.

**Verify via console:** open the Addresses/Queues section or the appropriate management screen, find `lab.cli.orders`, and observe the available message count before/after the consumer command. Console menu names may vary by Artemis version.

### 6.2 Testing the Path When Connections Fail

In PowerShell, check the ports:

```powershell
Test-NetConnection 127.0.0.1 -Port 61616
Test-NetConnection 127.0.0.1 -Port 8161
```

On Linux/macOS, you can use `nc -vz 127.0.0.1 61616` and `nc -vz 127.0.0.1 8161` if `netcat` is installed. Success on a TCP check only proves there is a listener on the port; you still need to check the protocol, username/password, and send/receive permissions.

## 7. Creating a Gradle Project to Send/Receive JMS in Java

We will build a small command-line application with two commands, **`produce`** and **`consume`**, each supporting **`queue`** or **`topic`**. This sample uses **Jakarta Messaging (`jakarta.jms`)** and the **Artemis Jakarta** client; do not mix it with the `javax.jms` dependency of ActiveMQ Classic 5.x.

### 7.1 Project Structure

```text
activemq-lab/
├── settings.gradle
├── build.gradle
├── gradlew                # Generated by gradle wrapper
├── gradlew.bat            # Generated by gradle wrapper
├── gradle/
│   └── wrapper/           # Generated by gradle wrapper
└── src/
    └── main/
        └── java/
            └── lab/
                └── MessagingLab.java
```

Create the directories, source file, and configuration files using any IDE/editor. Do not manually create an empty `gradlew` file; you must run `gradle wrapper` after the Gradle configuration is in place.

**`settings.gradle`:**

```groovy
rootProject.name = 'activemq-lab'
```

**`build.gradle`:**

```groovy
plugins {
    id 'java'
    id 'application'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    implementation 'jakarta.jms:jakarta.jms-api:3.1.0'
    implementation 'org.apache.activemq:artemis-jakarta-client:2.37.0'
    runtimeOnly 'org.slf4j:slf4j-simple:2.0.16'
}

application {
    mainClass = 'lab.MessagingLab'
}
```

**Dependency explanation:** `jakarta.jms-api` provides the standard interfaces; `artemis-jakarta-client` provides the Artemis connection implementation; `slf4j-simple` provides minimal logging for the example. The client version is an **example** baseline; when upgrading the broker, check the compatibility matrix and security advisories for the release in use. Gradle will download the libraries during the first build.

**`src/main/java/lab/MessagingLab.java`:**

```java
package lab;

import jakarta.jms.DeliveryMode;
import jakarta.jms.Destination;
import jakarta.jms.JMSContext;
import jakarta.jms.JMSProducer;
import jakarta.jms.Message;
import jakarta.jms.JMSConsumer;
import jakarta.jms.TextMessage;
import java.util.UUID;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class MessagingLab {
    private static final String QUEUE_NAME = "lab.orders";
    private static final String TOPIC_NAME = "lab.events";

    private MessagingLab() { }

    public static void main(String[] args) {
        if (args.length != 2 ||
                !("produce".equals(args[0]) || "consume".equals(args[0])) ||
                !("queue".equals(args[1]) || "topic".equals(args[1]))) {
            System.err.println("Usage: produce|consume queue|topic");
            System.exit(2);
        }

        String brokerUrl = env("BROKER_URL", "tcp://localhost:61616");
        String user = env("BROKER_USER", "labuser");
        String password = env("BROKER_PASSWORD", "labpass123");

        ActiveMQConnectionFactory connectionFactory =
                new ActiveMQConnectionFactory(brokerUrl);

        try (JMSContext context = connectionFactory.createContext(
                user, password, JMSContext.AUTO_ACKNOWLEDGE)) {
            Destination destination = "queue".equals(args[1])
                    ? context.createQueue(QUEUE_NAME)
                    : context.createTopic(TOPIC_NAME);

            if ("produce".equals(args[0])) {
                String eventId = UUID.randomUUID().toString();
                TextMessage message = context.createTextMessage(
                        "OrderCreated: ORD-101");
                message.setStringProperty("eventId", eventId);

                JMSProducer producer = context.createProducer()
                        .setDeliveryMode(DeliveryMode.PERSISTENT);
                producer.send(destination, message);
                System.out.println("SENT to " + args[1] + ": "
                        + message.getText() + " (eventId=" + eventId + ")");
            } else {
                JMSConsumer consumer = context.createConsumer(destination);
                System.out.println("Waiting up to 15 seconds on " + args[1]);
                Message incoming = consumer.receive(15_000);
                if (incoming == null) {
                    System.out.println("No message available.");
                } else if (incoming instanceof TextMessage) {
                    TextMessage text = (TextMessage) incoming;
                    System.out.println("RECEIVED: " + text.getText());
                    System.out.println("eventId="
                            + text.getStringProperty("eventId"));
                } else {
                    System.out.println("Received another message type: "
                            + incoming.getClass().getSimpleName());
                }
            }
        } catch (Exception error) {
            System.err.println("Messaging failed: " + error.getMessage());
            throw new RuntimeException(error);
        }
    }

    private static String env(String key, String fallback) {
        String value = System.getenv(key);
        return value == null || value.isBlank() ? fallback : value;
    }
}
```

With Java 17, the `instanceof` expression in the example uses the traditional form for readability. **`JMSContext`** is the object managing the connection and session in JMS 2.x/Jakarta Messaging and can be closed with `try-with-resources`. **`createQueue`** and **`createTopic`** create client-side destination objects; whether the broker auto-creates the physical destination depends on Artemis policy.

### 7.2 Declaring Connection Settings via Environment Variables

You can run the demo immediately with the three default values on a personal machine. To practice externalizing configuration outside source code, declare them in your terminal:

**Windows PowerShell:**

```powershell
$env:BROKER_URL = "tcp://localhost:61616"
$env:BROKER_USER = "labuser"
$env:BROKER_PASSWORD = "labpass123"
```

**Linux/macOS:**

```bash
export BROKER_URL="tcp://localhost:61616"
export BROKER_USER="labuser"
export BROKER_PASSWORD="labpass123"
```

Environment variables are only inherited from the **terminal running Gradle**. If you open a new window, you must set them again or configure them in your IDE's run configuration. In real projects, remove default passwords from source code and use a secret manager or an approved secret injection mechanism.

### 7.3 Compiling and Testing with a Queue

After creating `settings.gradle`, `build.gradle`, and the Java file, navigate to `activemq-lab` and run `gradle wrapper --gradle-version 8.10.2` once.

**Windows PowerShell:**

```powershell
.\gradlew.bat classes
.\gradlew.bat run --args="produce queue"
.\gradlew.bat run --args="consume queue"
```

**Linux/macOS:**

```bash
./gradlew classes
./gradlew run --args="produce queue"
./gradlew run --args="consume queue"
```

Sample output (the ID is randomly generated and changes on every run):

```text
SENT to queue: OrderCreated: ORD-101 (eventId=...)
Waiting up to 15 seconds on queue
RECEIVED: OrderCreated: ORD-101
eventId=...
```

With a **queue**, messages sent before the consumer starts can still be received afterward while the broker retains them per configuration. Running `consume queue` again without sending a new message will typically display `No message available.` after up to 15 seconds. If the queue already has messages from a previous run, the received output may differ; use a new queue name or delete that specific lab queue in the console to redo the experiment.

### 7.4 Testing with a Topic: Different Execution Order from a Queue

A **topic** demonstrates broadcasting events to subscribers. Because the example uses a **non-durable consumer**, open **two terminals** in the project directory:

1. **Terminal A:** run `run --args="consume topic"` and wait for `Waiting up to 15 seconds on topic`.
2. **Terminal B:** while terminal A is still waiting, run `run --args="produce topic"`.
3. Observe terminal A displaying `RECEIVED`. If the subscriber has timed out, restart the consumer before sending.

Corresponding commands on Windows:

```powershell
# Terminal A
.\gradlew.bat run --args="consume topic"

# Terminal B (open another terminal)
.\gradlew.bat run --args="produce topic"
```

On Linux/macOS, replace `.\gradlew.bat` with `./gradlew`.

In the publish/subscribe model, **each active subscription** can receive a copy of the event. If you run two independent topic consumers simultaneously, both can receive the published event; if you run two competing consumers on the **same queue**, each message is typically received by one consumer. Durable subscriptions require an additional client ID/subscription identifier and retention configuration, which are outside the scope of this short-lived receive example.

**Note on compilation time:** the first time Gradle downloads dependencies, it may take longer than the 15-second receive window. Run `classes` in both terminals if needed, or publish the message again as soon as the subscriber is actually waiting.

## 8. Comparing the ActiveMQ Classic Environment

ActiveMQ **Classic** and **Artemis** both support queues, topics, and JMS, but they use **different clients and configurations**. The main lab uses Artemis; you can run Classic in a separate container using **development machine ports 61617 and 8162** to avoid conflicts:

```bash
docker run -d --name amq-classic-lab -p 127.0.0.1:61617:61616 -p 127.0.0.1:8162:8161 apache/activemq-classic:latest
```

Check the logs:

```bash
docker logs --tail 100 amq-classic-lab
```

Access to the Classic console is typically at `http://localhost:8162/admin`. Classic's TCP address **from the development machine** is `tcp://localhost:61617`. Credentials and how the web console is exposed depend on the image tag/configuration; do not assume Artemis credentials work to log into Classic. If you only need Artemis, there is no need to start the Classic container.

### 8.1 Choosing the Right Java Client for the Broker and API Namespace

| Environment | Example dependency | Import namespace |
|---|---|---|
| ActiveMQ Artemis with Jakarta Messaging | `org.apache.activemq:artemis-jakarta-client:2.37.0` | `jakarta.jms.*` |
| ActiveMQ Classic 5.x with traditional JMS | `org.apache.activemq:activemq-client:5.18.3` | `javax.jms.*` |

The Java example in section 7 uses the **Artemis Jakarta client** and does not guarantee compatibility with a Classic broker simply by changing the URL. If you want to test the application with Classic, configure the appropriate Classic client, adjust imports, `ConnectionFactory`, address, and credentials; verify protocol and version compatibility before running. Also do not assume that every Classic version only supports `javax.jms`: check the specific Classic/client version and how Jakarta client variants are distributed.

### 8.2 Why Understand Addresses and Queues in Artemis?

At the JMS layer, we use `Queue` and `Topic`. Inside Artemis, the broker routes messages to an **address** and then delivers them to **queues** bound to that address:

- **ANYCAST:** typically corresponds to queue semantics; a message goes to one matching queue according to routing configuration.
- **MULTICAST:** corresponds to pub/sub semantics; a message can go to multiple subscription queues.

This concept matters when inspecting the console: address and queue names sometimes match, yet they are **not the same entity**. Do not assume that creating a JMS Topic will always automatically create durable queues for every future consumer.

## 9. A Small Test on Acknowledgment and Durability

The goal of the setup lab is **environment verification**, not implementing complex transactional business logic. Still, you should understand three distinctions:

| Concept | Meaning for the lab |
|---|---|
| Persistent delivery | The producer asks the broker to persist the message durably; survival across restarts also depends on volumes, storage, and broker configuration. |
| Acknowledgment | The consumer confirms the message was received under JMS semantics; the demo's `AUTO_ACKNOWLEDGE` is a simple mode. |
| Redelivery / DLQ | If processing fails, the broker/client can redeliver, then move the message to a dead-letter address/queue once policy limits are exceeded. |

Controlled experiment with a queue:

1. Run `produce queue` **once** without running the consumer yet.
2. View the `lab.orders` queue in the console and check the pending message count.
3. Restart the **same container** with `docker restart amq-artemis-lab` and wait for the broker to become ready.
4. Run `consume queue` and observe that the message is received if storage/persistence configuration behaves as expected.
5. Inspect the queue after receiving to verify the pending message count decreased.

This is a **controlled restart** test; it does not prove the system will never lose messages upon power loss, volume corruption, or a crash at the exact moment of disk write. **Do not run `docker rm -v` or delete the volume before the test**, as doing so can delete the data you intend to verify.

With `AUTO_ACKNOWLEDGE`, the demo illustrates simple send/receive; for reliable business processing, you will practice **transacted sessions**, retry/redelivery, idempotency, and DLQs in subsequent labs. Do not interpret a `RECEIVED` log line as a guarantee that an independent database transaction has committed.

## 10. Troubleshooting Common Issues

| Symptom | Common cause | How to check and fix |
|---|---|---|
| `java` or `javac` is not recognized | JDK not installed or incorrect `PATH` | Open a new terminal, check JDK 17/`JAVA_HOME`, and executable paths. |
| `gradle wrapper` does not run | Bootstrap Gradle not installed, or command run in wrong directory | Run inside the directory containing `build.gradle`/`settings.gradle`; install a compatible Gradle version. |
| Gradle fails to download dependencies | DNS, proxy, repository, or TLS certificates | Check network, `mavenCentral()`, corporate proxy configuration, and the specific error message. |
| `docker info` cannot connect | Daemon not running, Docker Desktop/WSL error, or permissions | Start the service/desktop; check Docker context and socket access permissions. |
| `port is already allocated` | Port 61616/8161 is occupied by another process/container | Check `docker ps`; change the **host port** and update `BROKER_URL` accordingly. |
| Console is reachable but Java reports `connection refused` | Wrong TCP host/port, broker not ready, or wrong mapping | Check `docker ps`, `docker logs`, verify 61616; do not use HTTP port 8161 for JMS. |
| `JMSSecurityException` or authorization error | Wrong username/password or insufficient send/receive permissions | Check environment variables, broker auth/role config, destination name, and logs. |
| Queue consumer times out after 15 seconds | Queue has no messages, sent to wrong queue, or already consumed | Resend, verify `lab.orders` name and message count in the console. |
| Topic consumer receives nothing | Subscriber started after producer, timed out, or wrong topic | Start the subscriber first, then run `produce topic` while it is still connected. |
| Docker CLI `artemis` not found | Image changed path or using Classic | Check image/tag type, CLI path, and documentation for the running image. |
| Processed message reappears | Missing acknowledgment, rollback, or reconnect/redelivery | Monitor `JMSRedelivered`, delivery count, and implement idempotent processing. |

### 10.1 Distinguishing Addresses from the Host vs. from a Container

This is a common mistake when moving a Java application into Docker:

- **Application running on the development machine:** `tcp://localhost:61616` points to the broker's published port.
- **CLI running via `docker exec` inside the Artemis container itself:** `tcp://localhost:61616` points to the broker inside that container.
- **Application running in another container on the same Docker network:** `localhost` points to the **application container**, not the broker. When using Compose, connect using the service name, e.g. `tcp://artemis:61616`, provided both containers are on the same network and the broker is listening on an appropriate address.

To reduce security exposure, the messaging and console ports in the lab are published to `127.0.0.1`. For real systems, configure **TLS**, authentication, address/queue authorization, secret management, and network access restrictions; never expose `61616` or `8161` openly to the Internet.

## 11. Cleaning Up and Restoring the Environment

When you only want to pause the lab while keeping the container and volume:

```bash
docker stop amq-artemis-lab
docker start amq-artemis-lab
```

When you finish a lab using `docker run` and **no longer need the container**, you can remove it:

```bash
docker rm -f amq-artemis-lab
```

This command **does not automatically delete the named volume** `amq-artemis-lab-data`. Only when you are certain the lab data is no longer needed should you delete the volume with `docker volume rm amq-artemis-lab-data`; deleting a volume cannot be undone without a backup.

If you ran the optional Classic broker, you can stop and remove the Classic lab container separately with `docker rm -f amq-classic-lab`. With Compose, use `docker compose down` to stop and remove the project's containers; avoid adding `-v` when you want to preserve volume data.

## 12. Environment Acceptance Checklist

Check off the following criteria before moving on to advanced JMS producer/consumer labs:

- [ ] `java -version` and `javac -version` show JDK 17 is available.
- [ ] Gradle/Wrapper runs on the right JDK, and `classes` compiles successfully.
- [ ] Docker daemon is ready and the Artemis container starts without critical errors.
- [ ] Web console is accessible at `http://localhost:8161/console` using the lab credentials.
- [ ] Artemis CLI sends three messages and the CLI consumer receives all three from the lab queue.
- [ ] Java `produce queue` / `consume queue` work in order.
- [ ] Java `consume topic` started before `produce topic` receives the event while the subscription is active.
- [ ] Clear distinction between the broker URL for an application running on the host versus inside another container.
- [ ] Understanding that authentication, authorization, TLS, persistence, acknowledgment, and retry/DLQ are configurations that require further verification before production use.

### Extension Exercises

1. Run **two queue consumers** in two terminals and send five messages sequentially; observe which worker receives each message and explain why strict round-robin distribution should not be assumed.
2. Run **two topic consumers** simultaneously and send one message; compare with a queue and identify the condition for a subscriber to receive a copy.
3. Stop a consumer for one minute, send a few queue messages, then restart the consumer; compare this with the non-durable topic case.
4. Change Artemis's host port from 61616 to 61618, update `BROKER_URL`, and verify the connection path. Only change container port mappings after properly stopping/removing the old lab container.
5. In the console, find the addresses and queues created by the examples. Explain why Artemis can represent a JMS topic as a multicast address with multiple subscription queues.

**Summary:** The JDK provides the Java environment; Gradle/Wrapper ensures consistent builds; Docker launches an isolated ActiveMQ broker; and the Artemis CLI, web console, and Jakarta JMS application verify each layer from networking and authentication to queues/topics. Once the three tests—**CLI send/receive**, **Java queue**, and **Java topic**—work, you have the baseline environment to study acknowledgment, transactions, redelivery, DLQs, and reliable broker operations.
