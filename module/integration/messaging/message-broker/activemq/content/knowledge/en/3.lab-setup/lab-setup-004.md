# Standing Up ActiveMQ Classic and Artemis with Docker Compose Using Isolated Ports and Credentials

## 1. Objectives and Expected Outcomes

This lab in the **Lab Setup** chapter of module **INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ** guides you through running **Apache ActiveMQ Classic** and **Apache ActiveMQ Artemis** simultaneously on one machine using Docker Compose. Upon completion, you will be able to send and receive Java/JMS messages, inspect queues in the management consoles, and explain how to isolate ports, credentials, data, and connection scopes for each broker.

Outcomes to verify:

1. Both **classic** and **artemis** containers run together in a single Compose project.
2. Classic's messaging protocol listens on **127.0.0.1:61616**; Artemis listens on **127.0.0.1:61617** on the **host machine**. Inside each container, both can still use port **61616**.
3. Classic's web console is at **http://127.0.0.1:8161/admin/**; Artemis's is at **http://127.0.0.1:8162/console**. Each console uses its corresponding broker's credentials.
4. JMS users for Classic and Artemis are **different** and connect to the right broker; supplying an incorrect password must be rejected once security configuration applies.
5. Java producers/consumers send and receive a **TextMessage** through a **queue** on each broker.
6. Broker data is stored in **named volumes** so it does not disappear by default when containers are recreated, while also demonstrating how to remove lab data intentionally.

### Port Architecture Diagram

~~~mermaid
flowchart LR
    subgraph HOST["Host machine: 127.0.0.1"]
        JC["Java client Classic"]
        JA["Java client Artemis"]
        B1["Browser Classic"]
        B2["Browser Artemis"]
    end

    subgraph COMPOSE["Docker Compose / bridge network"]
        C["classic\ncontainer: 61616, 8161"]
        A["artemis\ncontainer: 61616, 8161"]
        VC[("classic-data")]
        VA[("artemis-data")]
        C --- VC
        A --- VA
    end

    JC -->|"host 61616 → 61616"| C
    JA -->|"host 61617 → 61616"| A
    B1 -->|"host 8161 → 8161"| C
    B2 -->|"host 8162 → 8161"| A
~~~

| System | Compose service DNS | Internal messaging port | Host messaging port | Host console | Sample accounts |
| --- | --- | ---: | ---: | --- | --- |
| ActiveMQ Classic | **classic** | 61616 | **61616** | **8161** at **/admin/** | **classic_app** for JMS; **classic_ops** for web |
| ActiveMQ Artemis | **artemis** | 61616 | **61617** | **8162** at **/console** | **artemis_app** for bootstrap JMS and web |

These are **two independent brokers**, not a cluster. They do not automatically synchronize messages, queues, or accounts. A producer sending to Classic will not cause a consumer connected only to Artemis to receive that message.

## 2. Prerequisites and Technical Decisions

You need a running **Docker Engine**, **Docker Compose v2** (the **docker compose** command with a space), permissions to run Docker, four free host ports, and several GB of free disk space for images and broker journals. To run Java, you also need **JDK 17+** and **Maven**. Docker Desktop on Windows/macOS or Docker Engine on Linux both work with the network setup below.

Check your tools:

~~~powershell
docker version
docker compose version
java -version
mvn -version
~~~

The guide uses two public images, **apache/activemq-classic** and **apache/activemq-artemis**, with the **latest** tag as an example to illustrate Compose syntax. **latest is not an immutable version**: pulling at two different times can result in different broker releases and default behaviors. For real projects or reproducible labs, replace it with **tags or digests verified for the exact release**, and record the image, Java, and JMS client versions used.

The two broker lines do not share an identical configuration set:

- **Classic** uses image bootstrap variables such as **ACTIVEMQ_CONNECTION_USER**, **ACTIVEMQ_CONNECTION_PASSWORD**, **ACTIVEMQ_WEB_USER**, and **ACTIVEMQ_WEB_PASSWORD** to configure connection and web credentials.
- **Artemis** uses **ARTEMIS_USER**, **ARTEMIS_PASSWORD**, and **ANONYMOUS_LOGIN** when initializing the broker instance. In a basic lab setup, one Artemis bootstrap user can work for both JMS and the console. Separating application and management accounts **inside Artemis** requires configuring additional users, roles, and permissions in the broker.

Environment values should only be treated as the bootstrap interface of the **selected image**. If your image/tag does not support those variables or the broker already has an existing configuration volume, check the documentation for that exact tag and the instance state before assuming variables took effect.

## 3. Preparing the Lab Structure and Accounts

On your machine, create a new directory, such as **activemq-dual-lab**, containing the two files described in this guide:

~~~text
activemq-dual-lab/
├── compose.yaml
└── .env
~~~

This section **instructs the learner to create files in their own lab directory**; the Markdown lesson itself does not require editing any other files in the course repository.

Create **.env** for Docker Compose with three distinct credential sets. The following passwords **are sample data for a local machine only** and must be changed before use in any shared environment:

~~~dotenv
CLASSIC_IMAGE=apache/activemq-classic:latest
ARTEMIS_IMAGE=apache/activemq-artemis:latest

CLASSIC_JMS_USER=classic_app
CLASSIC_JMS_PASSWORD=ClassicLocal_61616_ChangeMe

CLASSIC_WEB_USER=classic_ops
CLASSIC_WEB_PASSWORD=ClassicLocal_8161_ChangeMe

ARTEMIS_USER=artemis_app
ARTEMIS_PASSWORD=ArtemisLocal_61617_ChangeMe
~~~

**Do not commit `.env` containing passwords** to Git, do not paste file contents into tickets/chat, and do not use sample passwords on multi-user machines. You may commit an **.env.example** with only variable names and placeholder values. For secrets containing special characters (**#**, **$**, spaces), keep Docker Compose's parsing and interpolation rules in mind; test logging in directly with the configured account rather than assuming a password was preserved verbatim during parsing.

Account isolation here works at two layers:

- **Between the two brokers:** Classic uses **classic_app**, Artemis uses **artemis_app**; passwords differ and authentication stores are not shared.
- **Within Classic:** the account for JMS connections (**classic_app**) is separate from the web account (**classic_ops**).
- **Within Artemis:** the minimal example uses one bootstrap user for both surfaces. To have **artemis_app** for JMS and **artemis_ops** for the console, you must create two users/roles and restrict permissions using **artemis-users.properties**, **artemis-roles.properties**, and broker security policies. Do not pretend that simply adding an environment variable accomplishes this.

## 4. Writing `compose.yaml` for Both Brokers

Create **compose.yaml**:

~~~yaml
name: activemq-dual-lab

services:
  classic:
    image: ${CLASSIC_IMAGE:-apache/activemq-classic:latest}
    restart: unless-stopped
    environment:
      ACTIVEMQ_CONNECTION_USER: ${CLASSIC_JMS_USER:?CLASSIC_JMS_USER is required}
      ACTIVEMQ_CONNECTION_PASSWORD: ${CLASSIC_JMS_PASSWORD:?CLASSIC_JMS_PASSWORD is required}
      ACTIVEMQ_WEB_USER: ${CLASSIC_WEB_USER:?CLASSIC_WEB_USER is required}
      ACTIVEMQ_WEB_PASSWORD: ${CLASSIC_WEB_PASSWORD:?CLASSIC_WEB_PASSWORD is required}
    ports:
      - "127.0.0.1:61616:61616"
      - "127.0.0.1:8161:8161"
    volumes:
      - classic-data:/opt/apache-activemq/data
    networks:
      - brokers

  artemis:
    image: ${ARTEMIS_IMAGE:-apache/activemq-artemis:latest}
    restart: unless-stopped
    environment:
      ARTEMIS_USER: ${ARTEMIS_USER:?ARTEMIS_USER is required}
      ARTEMIS_PASSWORD: ${ARTEMIS_PASSWORD:?ARTEMIS_PASSWORD is required}
      ANONYMOUS_LOGIN: "false"
    ports:
      - "127.0.0.1:61617:61616"
      - "127.0.0.1:8162:8161"
    volumes:
      - artemis-data:/var/lib/artemis-instance
    networks:
      - brokers

networks:
  brokers:
    driver: bridge

volumes:
  classic-data:
  artemis-data:
~~~

Port mappings have the format **host-address:host-port:container-port**. Thus **127.0.0.1:61617:61616** does not change the connector configuration inside Artemis to 61617; it only publishes the container's port 61616 as 61617 on the host machine.

Notable points in the configuration:

| Compose line | Rationale |
| --- | --- |
| **name: activemq-dual-lab** | Gives the project and volumes easily recognizable names when running Compose commands |
| **classic**, **artemis** | Two independent services with corresponding internal DNS hostnames |
| **127.0.0.1** before ports | Publishes only on host loopback, appropriate for a personal machine |
| **ACTIVEMQ_CONNECTION_*** | Credentials for Classic's OpenWire/JMS clients per the referenced image |
| **ACTIVEMQ_WEB_*** | Login credentials for Classic's web console per the referenced image |
| **ARTEMIS_USER/PASSWORD** | Bootstrap Artemis user on a new instance |
| **ANONYMOUS_LOGIN: "false"** | Requests not enabling anonymous access when creating the Artemis instance |
| **classic-data**, **artemis-data** | Two separate storage locations via named volumes |
| **brokers** | Bridge network for containers; allows access by service name |

In the Classic image line, **/opt/apache-activemq/data** is the familiar data path of the Classic image used; in Artemis, **/var/lib/artemis-instance** holds the initialized instance. Container paths can vary by image/tag or custom builds, so check your release before deciding on a long-term storage layout. Do not mount an empty directory over a configuration directory without knowing how the startup script creates the broker instance.

**Why not set `container_name`?** Docker Compose automatically names containers based on project/service and provides **classic**/**artemis** DNS within the network. Not hardcoding container names avoids collisions when running multiple independent Compose projects.

**Why not add a `healthcheck` immediately?** Images/tags may differ in whether **sh**, **curl**, **nc**, or CLI tools are present inside. A healthcheck copied from another image can easily produce false negatives. This lab verifies functionality via sockets, logs, consoles, and an actual JMS send/receive round-trip—stronger evidence than merely seeing an open port.

## 5. Starting Up, Verifying Ports, and Checking the Consoles

Open a terminal inside **activemq-dual-lab**:

~~~powershell
docker compose config --quiet
docker compose pull
docker compose up -d
docker compose ps
~~~

**config --quiet** validates syntax and required variables without printing the interpolated configuration (which may include passwords) to the screen. **pull** fetches images by tag; **up -d** creates the network, volumes, and starts both services. **ps** displays containers and published ports. Do not assume a broker is ready the instant its container status turns **Up**: broker/journal initialization may still be running.

Inspect logs per service:

~~~powershell
docker compose logs --tail=100 classic
docker compose logs --tail=100 artemis
~~~

To follow logs live during startup:

~~~powershell
docker compose logs -f --tail=50 artemis
~~~

Stop following with **Ctrl+C**; this does not stop the container. Check sockets from **Windows PowerShell**:

~~~powershell
Test-NetConnection 127.0.0.1 -Port 61616
Test-NetConnection 127.0.0.1 -Port 61617
Test-NetConnection 127.0.0.1 -Port 8161
Test-NetConnection 127.0.0.1 -Port 8162
~~~

If **TcpTestSucceeded = True**, the TCP port was reachable at the time of the check. That result **does not prove** JMS authentication, queue routing, or commit behavior work; sections 7 and 8 test those layers.

Open a browser on the host machine itself:

- **Classic:** **http://127.0.0.1:8161/admin/**, log in as **classic_ops** with **CLASSIC_WEB_PASSWORD**.
- **Artemis:** **http://127.0.0.1:8162/console**, log in as **artemis_app** with **ARTEMIS_PASSWORD**.

Depending on the console version, the UI may redirect to a URL with a trailing **/** or a different login page; do not take UI appearance as proof that a particular JMS protocol is ready. On some older or custom images, console paths and how authentication is triggered vary: check logs or release documentation if you encounter HTTP 404/401.

### Host and Containers Use Different Endpoints

| Where is the client running? | Classic URL | Artemis URL |
| --- | --- | --- |
| Java running directly on the host | **tcp://127.0.0.1:61616** | **tcp://127.0.0.1:61617** |
| Java running in a service on the **brokers** network | **tcp://classic:61616** | **tcp://artemis:61616** |
| Another machine on the LAN | Not directly reachable under default config | Not directly reachable under default config |

Do not pass **tcp://127.0.0.1:61617** to an application running **inside another container**: in that context, **127.0.0.1** is the application container itself, not the Docker host. Use the service DNS name when containers share a network. For external connections, design proper port publishing, TLS, firewalls, and authentication; this lab intentionally keeps ports bound to loopback.

## 6. Testing Java/JMS with Artemis (Jakarta Messaging)

Artemis supports multiple protocols; this example uses the Artemis JMS client with the **jakarta.jms** namespace. The broker exposes port 61616 inside its container, while Java on the host uses **61617**.

In a **separate Java demo directory** on your machine, create a minimal Maven project with **src/main/java/ArtemisProbe.java** and **pom.xml**. Dependencies follow a reference release; pick versions matching your broker when reproducing the experiment:

~~~xml
<!-- pom.xml for the Artemis demo project -->
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>lab.messaging</groupId>
  <artifactId>artemis-jms-probe</artifactId>
  <version>1.0.0</version>
  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>
  <dependencies>
    <dependency>
      <groupId>org.apache.activemq</groupId>
      <artifactId>artemis-jakarta-client</artifactId>
      <version>2.42.0</version>
    </dependency>
  </dependencies>
  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.13.0</version>
      </plugin>
      <plugin>
        <groupId>org.codehaus.mojo</groupId>
        <artifactId>exec-maven-plugin</artifactId>
        <version>3.3.0</version>
      </plugin>
    </plugins>
  </build>
</project>
~~~

The **ArtemisProbe.java** class accepts **send** or **receive**; the session uses **SESSION_TRANSACTED**, so the program must **commit** after sending or successfully processing. The message includes an **eventId** for tracking in logs.

~~~java
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import java.util.Objects;
import java.util.UUID;

public final class ArtemisProbe {
    public static void main(String[] args) throws Exception {
        if (args.length != 1 ||
                (!"send".equals(args[0]) && !"receive".equals(args[0]))) {
            throw new IllegalArgumentException("Usage: send | receive");
        }

        String url = System.getenv().getOrDefault(
                "JMS_URL", "tcp://127.0.0.1:61617");
        String user = Objects.requireNonNull(
                System.getenv("JMS_USER"), "Missing JMS_USER");
        String password = Objects.requireNonNull(
                System.getenv("JMS_PASSWORD"), "Missing JMS_PASSWORD");

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);

        try (JMSContext context = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {
            Queue queue = context.createQueue("lab.orders");

            if ("send".equals(args[0])) {
                String eventId = UUID.randomUUID().toString();
                TextMessage message = context.createTextMessage(
                        "OrderPlaced:ORD-1001");
                message.setStringProperty("eventId", eventId);

                context.createProducer()
                        .setDeliveryMode(DeliveryMode.PERSISTENT)
                        .send(queue, message);
                context.commit();

                System.out.println("ARTEMIS SENT eventId=" + eventId);
            } else {
                JMSConsumer consumer = context.createConsumer(queue);
                Message message = consumer.receive(10000);
                if (message == null) {
                    System.out.println("ARTEMIS EMPTY: no message in 10s");
                    return;
                }

                try {
                    if (!(message instanceof TextMessage)) {
                        throw new IllegalArgumentException("TextMessage required");
                    }
                    String eventId = message.getStringProperty("eventId");
                    String payload = ((TextMessage) message).getText();

                    // In a real application, database commit and idempotency
                    // must succeed before committing JMS.
                    System.out.println("ARTEMIS RECEIVED " + eventId
                            + " payload=" + payload);
                    context.commit();
                } catch (Exception error) {
                    context.rollback();
                    throw error;
                }
            }
        }
    }
}
~~~

Run **in the Java demo project terminal** on the Windows host (set the password to match the value in **.env**; the example uses lab credentials):

~~~powershell
$env:JMS_URL = "tcp://127.0.0.1:61617"
$env:JMS_USER = "artemis_app"
$env:JMS_PASSWORD = "ArtemisLocal_61617_ChangeMe"

mvn -q compile exec:java "-Dexec.mainClass=ArtemisProbe" "-Dexec.args=send"
mvn -q compile exec:java "-Dexec.mainClass=ArtemisProbe" "-Dexec.args=receive"
~~~

On Linux/macOS, export **JMS_URL**, **JMS_USER**, and **JMS_PASSWORD** similarly before running the two Maven commands. Note that Docker Compose reads **.env** to create containers, but **does not automatically export those variables into the host shell** running Maven.

Expected output: **SENT** displays an eventId, and **RECEIVED** displays the same eventId and payload. Queue **lab.orders** is auto-created if the broker/role allows auto-create; if disabled, pre-create the address/queue with **ANYCAST** and grant send/consume permissions first. After successful receive and commit, that message is no longer pending in the queue.

## 7. Testing Java/JMS with ActiveMQ Classic (javax.jms)

For ActiveMQ Classic, this example uses the **org.apache.activemq:activemq-client** client and the **javax.jms** namespace. This is **a separate Maven demo project**; do not mix **javax.jms** and **jakarta.jms** on the same classpath as if the two packages were interchangeable.

Create a similar Classic Maven project, replacing the dependency in **pom.xml** with:

~~~xml
<dependencies>
  <dependency>
    <groupId>org.apache.activemq</groupId>
    <artifactId>activemq-client</artifactId>
    <version>6.1.6</version>
  </dependency>
</dependencies>
~~~

Keep **maven.compiler.release=17**, **maven-compiler-plugin**, and **exec-maven-plugin** as in the full POM in section 6. If choosing another Classic release, pick a compatible client and check the minimum JDK and Javax/Jakarta API on the exact dependency used.

The **ClassicProbe.java** class uses the JMS 1.1-style API: **Connection → Session → Producer/Consumer**. Compared to **JMSContext** in the Artemis example, the API calls differ, but the meaning of **commit/rollback** is the same.

~~~java
import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;
import org.apache.activemq.ActiveMQConnectionFactory;

import java.util.Objects;
import java.util.UUID;

public final class ClassicProbe {
    public static void main(String[] args) throws Exception {
        if (args.length != 1 ||
                (!"send".equals(args[0]) && !"receive".equals(args[0]))) {
            throw new IllegalArgumentException("Usage: send | receive");
        }

        String url = System.getenv().getOrDefault(
                "JMS_URL", "tcp://127.0.0.1:61616");
        String user = Objects.requireNonNull(
                System.getenv("JMS_USER"), "Missing JMS_USER");
        String password = Objects.requireNonNull(
                System.getenv("JMS_PASSWORD"), "Missing JMS_PASSWORD");

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);
        Connection connection = factory.createConnection(user, password);

        try {
            connection.start();
            Session session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            try {
                Queue queue = session.createQueue("lab.orders");

                if ("send".equals(args[0])) {
                    MessageProducer producer = session.createProducer(queue);
                    try {
                        producer.setDeliveryMode(DeliveryMode.PERSISTENT);
                        String eventId = UUID.randomUUID().toString();
                        TextMessage message = session.createTextMessage(
                                "OrderPlaced:ORD-2002");
                        message.setStringProperty("eventId", eventId);
                        producer.send(message);
                        session.commit();
                        System.out.println("CLASSIC SENT eventId=" + eventId);
                    } finally {
                        producer.close();
                    }
                } else {
                    MessageConsumer consumer = session.createConsumer(queue);
                    try {
                        Message message = consumer.receive(10000);
                        if (message == null) {
                            System.out.println("CLASSIC EMPTY: no message in 10s");
                            return;
                        }
                        try {
                            if (!(message instanceof TextMessage)) {
                                throw new IllegalArgumentException(
                                        "TextMessage required");
                            }
                            System.out.println("CLASSIC RECEIVED "
                                    + message.getStringProperty("eventId")
                                    + " payload="
                                    + ((TextMessage) message).getText());
                            session.commit();
                        } catch (Exception error) {
                            session.rollback();
                            throw error;
                        }
                    } finally {
                        consumer.close();
                    }
                }
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }
}
~~~

Test Classic on the host:

~~~powershell
$env:JMS_URL = "tcp://127.0.0.1:61616"
$env:JMS_USER = "classic_app"
$env:JMS_PASSWORD = "ClassicLocal_61616_ChangeMe"

mvn -q compile exec:java "-Dexec.mainClass=ClassicProbe" "-Dexec.args=send"
mvn -q compile exec:java "-Dexec.mainClass=ClassicProbe" "-Dexec.args=receive"
~~~

In the Classic console, find queue **lab.orders** and its **enqueued/dequeued**, **queue size**, and **consumer count** metrics (field names may vary by UI). When testing Artemis, the queue has the same name **lab.orders** but resides on a **different broker**; the two queues do not share messages.

### Verifying That Credentials and Ports Are Actually Isolated

After both probes succeed, try **changing JMS_USER to the other broker's user** while keeping the endpoint unchanged. Under a proper security configuration, login must fail. Then restore the correct user; you do not need to delete or recreate volumes to test invalid credentials.

Try these additional checks:

| Test | Expectation |
| --- | --- |
| ArtemisProbe to **61617** with Artemis user | Connects and sends/receives successfully |
| ClassicProbe to **61616** with Classic user | Connects and sends/receives successfully |
| ClassicProbe to **61616** with Artemis user | Rejected by authentication if that account was not created in Classic |
| ArtemisProbe to **61617** with Classic user | Rejected by authentication if that account was not created in Artemis |
| Opening Classic console URL on **8162** | Does not show Classic console, because 8162 maps to Artemis |
| Opening Artemis console URL on **8161** | Does not show Artemis console, because 8161 maps to Classic |

**Protocol note:** Classic JMS client on Classic's port and Artemis JMS client on Artemis's port are the clearest tests. Both brokers can support multiple protocols, and Artemis typically has a multi-protocol acceptor; do not conclude an endpoint is invalid merely because the **wrong client library** was chosen in a test.

## 8. Persistent Data and Docker Compose Lifecycle

Successfully sending a **PERSISTENT** message is the first step; to observe persistence across restarts, watch what happens when a message **has not yet been acknowledged by a consumer**.

Experiment:

1. From one broker's Java app, run **send**.
2. **Do not run receive yet**; check that the queue holds the message.
3. Restart the corresponding service.
4. Once the service stabilizes, run **receive** and verify the eventId.

Example testing Artemis specifically:

~~~powershell
docker compose restart artemis
docker compose logs --tail=80 artemis
~~~

Wait for the broker to restart, then run **ArtemisProbe receive**. Do the same for **classic**. Persistent messages can still be affected by TTL, policies, quotas, storage configuration, and failover mechanisms; in a lab with proper data volumes, unacknowledged messages are expected to survive a normal restart.

| Command | Effect | Volume data |
| --- | --- | --- |
| **docker compose stop** | Stops services | Preserved |
| **docker compose start** | Starts already-created services | Preserved |
| **docker compose restart artemis** | Restarts Artemis | Preserved |
| **docker compose down** | Removes Compose containers and network | **Preserves named volumes** |
| **docker compose up -d** after down | Recreates containers reusing project volumes | Previous data can be reused |
| **docker compose down -v** | Also deletes project-managed named volumes | **Deletes lab broker data** |

Run **down -v** only when intentionally resetting **all** messages, journals, and the Artemis instance in the lab. This command is destructive to data; avoid running it on brokers with data you need to keep.

### Important Warning: Changing Passwords While the Old Volume Still Exists

The Artemis image typically uses **ARTEMIS_USER/PASSWORD** during initial broker instance creation. Once the instance resides in the **artemis-data** volume, changing **.env** and running **up -d** does not guarantee the user/password inside the instance is updated. Inspect the instance's security files and the account management procedure for your release.

In a learning environment **with no data worth keeping**, you can reset the instance via **down -v** and recreate it; in real environments, **update users/roles/secrets inside the broker** using the product's proper mechanism, synchronize client credentials, and verify permissions. Deleting a data volume to change a password is not an acceptable operational procedure.

## 9. Acknowledgment, Transactions, Redelivery, and DLQ in the Lab

Both probe applications use a **transacted JMS session**. When **commit** completes after receive, the broker considers the message consumed in that session. If the consumer receives a message and **rolls back**, or crashes before **commit**, the message can be redelivered according to redelivery policy. This is fundamental to reliable asynchronous messaging.

Hands-on trial:

1. Send an event to **lab.orders**.
2. In the consumer code, replace the **commit** line in the receive branch with **rollback** for the first attempt.
3. Run receive one more time and observe receiving the same **eventId** again.
4. Restore commit after testing; if a message repeatedly fails, limit attempts and configure a DLQ.

**Do not conclude exactly-once** merely because the queue returns to 0 after a single commit. If a database transaction commits but the JMS commit drops due to connection loss, the broker may redeliver. In real applications, use a stable **eventId** and record processed state in the DB within the same transaction as side effects; upon redelivery, recognize the event was already processed and commit JMS without deducting inventory or charging twice.

### Sample Configuration on Artemis

The XML snippet below illustrates policy in Artemis's **broker.xml**; it **does not take effect merely by pasting it into compose.yaml**. When customizing, place it **inside the existing address-settings section** matching the broker instance's XML structure and ensure the corresponding dead-letter address/queue exists or is auto-created per policy:

~~~xml
<address-setting match="lab.#">
  <dead-letter-address>DLQ</dead-letter-address>
  <expiry-address>ExpiryQueue</expiry-address>
  <redelivery-delay>2000</redelivery-delay>
  <redelivery-multiplier>2.0</redelivery-multiplier>
  <max-redelivery-delay>30000</max-redelivery-delay>
  <max-delivery-attempts>5</max-delivery-attempts>
</address-setting>
~~~

Meaning:

- **redelivery-delay = 2000**: wait 2 seconds before retrying where applicable.
- **redelivery-multiplier = 2.0**, **max-redelivery-delay = 30000**: increase delay exponentially up to a 30-second cap.
- **max-delivery-attempts = 5**: limit failed delivery attempts before applying DLQ policy.
- **dead-letter-address = DLQ**: address receiving messages that meet dead-letter criteria.
- **expiry-address = ExpiryQueue**: destination for expired messages, distinct from business failures.

To actually use DLQ/expiry, verify bindings/queue routing, security permissions, destination auto-creation, and console visibility. Never force failing messages to loop indefinitely back to the main queue.

### Client Redelivery Configuration with ActiveMQ Classic

With Classic, an example of configuring **client-side redelivery policy** (set on **ActiveMQConnectionFactory** before creating a Connection) is:

~~~java
org.apache.activemq.RedeliveryPolicy policy =
        factory.getRedeliveryPolicy();
policy.setInitialRedeliveryDelay(2000);
policy.setUseExponentialBackOff(true);
policy.setBackOffMultiplier(2.0);
policy.setMaximumRedeliveries(4);
~~~

Classic also has a broker-side **dead-letter strategy** in destination policies; which DLQ queue is chosen depends on broker configuration. Understand the boundary: setting a client policy on Classic is not equivalent to editing Artemis's **address-settings**, nor does it turn Classic into Artemis.

## 10. Security: Separating Accounts Is Necessary, Not Sufficient

This is a lab running on a personal machine; binding published ports to **127.0.0.1** limits external network connections. In real systems, additional protection layers are required:

- **Authentication:** disallow anonymous access if business requirements demand it; do not use sample passwords; supply secrets via an appropriate secret management mechanism.
- **Authorization:** producers should only send to required destinations, consumers should only consume from their own queues; operators/admins have separate administrative permissions. Successful authentication does not imply a user has access to every queue.
- **TLS:** the **tcp://** URLs in this guide do not encrypt traffic. In multi-host environments, configure TLS connectors/acceptors and matching client truststores/keystores; the console should also sit behind HTTPS via a reverse proxy or broker security.
- **Console management:** restrict console access sources, protect management endpoints, and never expose the console to the Internet with a simple password.
- **Secrets in Compose:** environment variables can be exposed through certain inspection commands or Docker permissions; do not print full **docker compose config** output to public logs. Consider Docker secrets or a secret manager based on image capabilities in production.
- **Storage and auditing:** persistent volumes do not replace backup/restore, disk quotas, journal/paging monitoring, DLQ alerts, retention, and policies for handling sensitive message payloads.

To separate **console users and JMS users in Artemis**, configure additional roles with appropriate **send**, **consume**, **browse**, **manage**, and **create/delete address/queue** permissions; **manage** in particular should be tightly restricted. With Classic, separating **ACTIVEMQ_WEB_*** and **ACTIVEMQ_CONNECTION_*** is a start, but broker authorization per queue/topic must still be designed when multiple applications share a broker.

## 11. Troubleshooting by Symptom

| Symptom | Possible cause | How to isolate |
| --- | --- | --- |
| **port is already allocated / bind failed** | Host port 61616/61617/8161/8162 is occupied | **docker compose ps**, check apps using the port; change the **host port** to the left of **:** and update `JMS_URL` |
| Classic starts but Artemis does not | Image pull error, instance/volume or write permission error | **docker compose logs --tail=100 artemis**, verify volume path and image version |
| **connection refused** to 61617 | Artemis not ready, wrong port mapping, Docker Engine not running | **docker compose ps**, **Test-NetConnection**, inspect startup logs |
| **Authentication failed** | Wrong user/password, env not applied, Artemis instance still using old credentials | Check **.env**, verify logging into the right broker and volume lifecycle; do not delete data prematurely |
| Console 401/403 | Wrong admin account or role lacks permissions | Try web credentials for the right broker and inspect role/security configuration |
| Console 404 | Wrong path or different image variant | Try **/admin/** (Classic) or **/console** (Artemis), check logs and release docs |
| Java **ClassNotFound** or **NoSuchMethod** | Wrong JMS classpath, mixing javax/jakarta, incompatible dependencies | Separate the two Maven projects and check client artifacts/versions |
| Producer sends successfully but consumer receives nothing | Reading wrong broker, wrong destination, uncommitted message, expired TTL, missing permissions | Print **JMS_URL** (never print password), queue name, eventId; inspect queue depth/in-flight/expiry |
| Message lost after restart | Sent non-persistent, already acked/expired, wrong volume mapping | Check delivery mode, ack status, retention, and mount path |
| Queue keeps growing | No consumer or slow/failing consumer, high prefetch, DB bottleneck | Observe consumer count, queue depth, oldest-message age, redelivery, and resources |
| Message not entering DLQ | DLQ/attempts not configured, wrong binding, default policy differs from assumption | Inspect actual broker config, delivery count, and DLQ destination |

When debugging, always note **which broker**, **host or container**, **which port**, **which user** (never record passwords), **which queue/topic**, and **which eventId**. These details typically pinpoint the cause faster than randomly changing configuration.

### Three Most Common Pitfalls

**Confusing host port with container port:** in Compose, **61617:61616** means Java on the host uses **61617**, whereas Java on the same Docker network uses **61616** with hostname **artemis**.

**Confusing JMS accounts with console accounts:** Classic can provision two separate credential sets. Logging into the console successfully does not prove **classic_app** has permission to consume a queue; test with an actual JMS client.

**Confusing container up with message processed:** a running broker only shows the process is alive. Verify end-to-end sending, receiving, committing, idempotency, and redelivery.

## 12. Extension Exercises and Acceptance Criteria

### Exercise A — Send a Distinct Message to Each Broker

Send **OrderPlaced:ORD-2002** to Classic and **OrderPlaced:ORD-1001** to Artemis. Open both consoles and confirm queue **lab.orders** appears on each broker. Receive each message with the matching application. Explain why the eventId and queue name can be identical while messages are not mixed between the two brokers.

### Exercise B — Test an Incorrect Password

Temporarily change **JMS_PASSWORD** in your shell to the other broker's password and try **send**. Confirm the client is rejected, record the error in logs, and restore the secret. If sending still succeeds, check anonymous authentication, default accounts, or stale credential configs; do not consider the exercise passed.

### Exercise C — Prove Persistence

Send a message in **PERSISTENT** mode, do not run receive, restart the right broker, and then receive it. State the differences between **docker compose restart**, **down**, and **down -v**. If results differ from expectations, check journals/volumes/TTL/policies rather than assuming a broker bug.

### Exercise D — Redelivery and DLQ

Modify the consumer to roll back a specific message, configure a policy with retry delay and attempt limit in the lab environment, and observe **JMSRedelivered**/**JMSXDeliveryCount** where provided by the broker. After the threshold, inspect the DLQ and propose a data-fix/replay procedure. While testing, avoid tight rollback loops that flood logs or CPU.

| Criterion | How to verify | Passes when |
| --- | --- | --- |
| Both brokers run side by side | **docker compose ps** and logs | Both start cleanly with no port conflicts |
| Isolated ports | Test-NetConnection and console URLs | 61616/8161 point to Classic; 61617/8162 point to Artemis |
| Isolated credentials | Console login and valid/invalid user probes | Right broker succeeds; wrong credentials are rejected |
| Messaging works | ArtemisProbe and ClassicProbe | EventId/payload sent and received on the right queue |
| JMS transaction works | Send/receive branches call commit | Message acknowledged after successful processing |
| Persistence works | Send, restart, receive again | Unacknowledged persistent message can still be received after restart |
| Incident handling | Rollback test and DLQ inspection | Can explain redelivery, backoff, and retry threshold |
| Understand security limits | Inspect localhost endpoints, TLS, roles | Does not equate username/password with authorization and encryption |

## 13. Stopping the Lab and Key Takeaways

Stop containers while keeping data:

~~~powershell
docker compose stop
~~~

Remove Compose containers and network while **preserving named volumes**:

~~~powershell
docker compose down
~~~

Only when lab data is no longer needed and you want to completely delete the test instances:

~~~powershell
docker compose down -v
~~~

This lab established **two isolated ActiveMQ environments** to verify **queues, routing, Java producers/consumers, JMS acknowledgment/transactions, redelivery/DLQs, and connection security**. Keep three boundaries clear: **host-published ports** differ from **internal container ports**; **Classic credentials** differ from **Artemis credentials**; and **broker received the message** differs from **consumer processed and acknowledged successfully**. Moving from lab experiments to operations requires adding version pinning, TLS, RBAC, failover testing, backlog/DLQ monitoring, and side-effect control via idempotency.
