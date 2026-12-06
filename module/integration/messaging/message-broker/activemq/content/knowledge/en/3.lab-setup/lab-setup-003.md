# Creating an ActiveMQ Artemis Broker Instance and Identifying broker.xml, bootstrap.xml, and management.xml

> **Chapter:** Lab Setup  
> **Technology:** Apache ActiveMQ Artemis (part of module `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ`)  
> **Scope:** Create a standalone broker to practice queues/topics, routing, and Java/JMS; know exactly where the broker is configured, how startup works, and how management permissions are set.

## 1. Lab Objectives

After this guide, you will be able to:

1. Distinguish the Artemis installation directory (`ARTEMIS_HOME`) from a **broker instance** (`ARTEMIS_INSTANCE`), and create and run an instance on Linux/macOS or Windows.
2. Locate the three files `etc/broker.xml`, `etc/bootstrap.xml`, and `etc/management.xml` in the new instance.
3. Explain **which file controls acceptors, addresses, queues, routing, and persistence; which file initializes the broker and web console; and which file authorizes management/JMX operations**.
4. Configure a test queue and connect from Java using JMS with authentication, send a persistent message, and receive a message within a JMS transaction.
5. Diagnose port, XML syntax, authentication, protocol, and access-permission issues at the lab level.

**Key point to remember:** In Artemis, the software distribution and the running broker are two different things. The `artemis create` command generates **an instance with its own configuration, data, and startup scripts**. When editing lab configuration, edit inside `ARTEMIS_INSTANCE/etc`, not inside the Artemis distribution directory.

## 2. ARTEMIS_HOME and ARTEMIS_INSTANCE

ActiveMQ Artemis provides a broker for asynchronous communication. Applications can send commands to a queue for one worker to process, or broadcast events through a topic for multiple subscriptions to receive. Artemis routes messages to **addresses** and **queues** using **anycast** or **multicast** routing types; JMS APIs partially abstract this internal model.

Two locations are frequently confused:

| Concept | What does it contain? | Role |
|---|---|---|
| **`ARTEMIS_HOME`** | Downloaded/extracted Artemis distribution, libraries, `bin/artemis` or `bin/artemis.cmd` tool | Used to create instances; can remain unchanged when creating multiple instances. |
| **`ARTEMIS_INSTANCE`** | Instance run scripts, `etc/`, data, logs, runtime files | Where the broker actually reads configuration and stores data. |
| **Broker process** | JVM running Artemis with paths pointing to the instance | Opens client and management ports and processes messages. |

Example directory structure after creating an instance, with illustrative directory names:

~~~text
/opt/apache-artemis-<version>/                  <-- ARTEMIS_HOME
└── bin/
    └── artemis                                <-- Broker creation tool

/srv/artemis/lab01/                            <-- ARTEMIS_INSTANCE
├── bin/
│   └── artemis                                <-- Script to run this broker
├── etc/
│   ├── broker.xml                             <-- Core broker / routing / storage
│   ├── bootstrap.xml                          <-- Bootstrap / web console
│   ├── management.xml                         <-- JMX management / authorization
│   ├── login.config                           <-- JAAS login domain
│   ├── artemis-users.properties               <-- Users (depending on configuration)
│   └── artemis-roles.properties               <-- Role groups (depending on configuration)
├── data/                                      <-- Journal/paging/bindings when in use
├── log/                                       <-- Instance logs
└── tmp/                                       <-- Temporary files, release-dependent
~~~

The actual structure may include `artemis.profile`, `artemis-utility.profile`, `logging.properties`, `jolokia-access.xml`, or other directories depending on the release and instance creation options. Use the **files generated in your actual instance** as the configuration source; do not assume every Artemis version has an identical layout.

### Three Configuration Files to Identify

| File in `ARTEMIS_INSTANCE/etc` | Primary responsibility | When to inspect or edit? |
|---|---|---|
| **`broker.xml`** | Core broker configuration: broker name, storage, acceptors/connectors, addresses, queues, routing, `address-settings`, `security-settings`, and other operational settings | When changing client port `61616`, declaring queues/topics, DLQs, retries, quotas, or send/consume permissions |
| **`bootstrap.xml`** | Startup configuration: references `broker.xml`, JAAS domain, embedded web server/console, and web apps | When checking which file the broker loads or which port/address the console binds to (commonly `8161`) |
| **`management.xml`** | Management context configuration and administrative access control, especially JMX operations | When restricting which roles can view or modify broker attributes/operations via the management interface |

Both `broker.xml` and `management.xml` can contain security settings, but they **do not replace each other**: `security-settings` in `broker.xml` controls messaging actions such as sending/receiving on addresses; `role-access` in `management.xml` controls administrative operations in the management context.

~~~mermaid
flowchart TD
    H[ARTEMIS_HOME/bin/artemis] -->|create| I[ARTEMIS_INSTANCE]
    I --> B[bin/artemis run]
    B --> S[etc/bootstrap.xml]
    S --> X[etc/broker.xml]
    S --> W[Web console: port 8161 commonly used]
    I --> M[etc/management.xml]
    X --> A[Client acceptor: port 61616 commonly used]
    X --> Q[Addresses / Queues / Routing]
    X --> D[(Journal / Paging / Persistence)]
    M --> J[JMX authorization]
~~~

The ports above are **common defaults for a newly created instance**, not a guarantee for every build or environment. The active configuration determines the final addresses and ports.

## 3. Preparing the Environment

This lab uses:

- A JDK compatible with the **chosen Artemis version**; check the Java requirements of the release you are using. The hands-on code example uses Java 17.
- An extracted **Apache ActiveMQ Artemis** distribution; its `bin` directory contains `artemis` (Linux/macOS) or `artemis.cmd` (Windows).
- Permissions to create the instance directory and open local ports.
- Two expected local ports: `127.0.0.1:61616` for JMS/Core; `127.0.0.1:8161` for the web console. If a port is already occupied, adjust the configuration before starting.
- Maven or a Java IDE if running the JMS verification section.

You can check the JDK with:

~~~bash
java -version
~~~

Do not place a broker instance **inside the extracted Artemis distribution directory**. Multiple instances can share one distribution, but they need **separate network ports and data directories**. If you install two instances `lab01` and `lab02`, renaming the directory alone is not enough; two brokers cannot both bind `127.0.0.1:61616` and `127.0.0.1:8161` on the same machine.

## 4. Creating a Broker Instance with the Artemis CLI

### 4.1. Linux or macOS

Suppose Artemis was extracted to `/opt/apache-artemis-<version>` and you want to create an instance at `/srv/artemis/lab01`. Adjust paths according to your user permissions.

~~~bash
# Fill in the actual Artemis distribution directory:
ARTEMIS_HOME="/opt/apache-artemis-<version>"

# Choose a non-existent instance directory:
ARTEMIS_INSTANCE="/srv/artemis/lab01"

# Create the instance:
"$ARTEMIS_HOME/bin/artemis" create "$ARTEMIS_INSTANCE"
~~~

The `create` command may prompt interactively for **username, password, role, and anonymous access**. Exact prompts and CLI options depend on the version. For an authenticated lab, create a dedicated user (e.g., `labuser`), a role you control (e.g., `lab-admin`), set a sufficiently strong password, and do not enable anonymous login just to bypass login errors.

To run the broker in the foreground:

~~~bash
"$ARTEMIS_INSTANCE/bin/artemis" run
~~~

Keep this terminal open to watch startup logs and XML errors. Press `Ctrl+C` when you need to stop the broker. Depending on the platform, you can install the broker as a service; here we use `run` for visibility.

### 4.2. Windows PowerShell

~~~powershell
# Adjust to the actual extracted Artemis path.
$artemisHome = "C:\tools\apache-artemis-<version>"
$instance = "C:\artemis-instances\lab01"

# Create the instance in a new directory.
& "$artemisHome\bin\artemis.cmd" create $instance

# Run the instance in the foreground.
& "$instance\bin\artemis.cmd" run
~~~

PowerShell requires the call operator `&` when the executable path is inside a quoted string. Do not run `create` a second time on an instance containing data you want to keep, and do not arbitrarily copy the `data/` directory between two running brokers.

### 4.3. Recognizing a Successful Creation

After `create` finishes:

1. The `ARTEMIS_INSTANCE` directory exists.
2. Broker run scripts exist in `bin/`.
3. At least the three instance files `etc/broker.xml`, `etc/bootstrap.xml`, and `etc/management.xml` exist.
4. When running `bin/artemis run`, the logs report no configuration syntax errors, port conflicts, or data directory write-permission errors.

Check file existence on Linux/macOS:

~~~bash
test -f "$ARTEMIS_INSTANCE/etc/broker.xml" && echo "broker.xml: OK"
test -f "$ARTEMIS_INSTANCE/etc/bootstrap.xml" && echo "bootstrap.xml: OK"
test -f "$ARTEMIS_INSTANCE/etc/management.xml" && echo "management.xml: OK"
~~~

On Windows PowerShell, in a terminal where `$instance` is set:

~~~powershell
Test-Path -LiteralPath "$instance\etc\broker.xml"
Test-Path -LiteralPath "$instance\etc\bootstrap.xml"
Test-Path -LiteralPath "$instance\etc\management.xml"
~~~

Three `True` results confirm the files exist; they do **not** yet confirm that the XML content is valid or that the broker actually read those files.

## 5. Reading and Configuring `broker.xml`

Open `ARTEMIS_INSTANCE/etc/broker.xml`. This is where three fundamental questions are answered:

- **Where does the broker listen?** Check `<acceptors>`.
- **Where do messages go?** Check `<addresses>`, each `<address>`, and the routing type inside.
- **How does the broker handle errors/overload and enforce permissions?** Check `<address-settings>` and `<security-settings>`.

Artemis supports multiple protocols; an open port alone does not mean a client using any protocol can connect. If Java uses the **Artemis JMS client based on the Core protocol**, the acceptor must allow `CORE`.

### 5.1. Acceptor for Local JMS

The snippet below illustrates the **existing `<acceptors>` section inside `<core>`** in `broker.xml`:

~~~xml
<acceptors>
    <acceptor name="lab-core">
        tcp://127.0.0.1:61616?protocols=CORE,AMQP
    </acceptor>
</acceptors>
~~~

Explanation:

- `127.0.0.1` accepts connections only from the machine running the broker; suitable for a local lab.
- `61616` is the commonly used messaging client port.
- `CORE` is for Artemis Core clients, including the Artemis JMS client in the Java example below.
- `AMQP` is for AMQP 1.0 clients; listing AMQP **does not** mean every AMQP client automatically behaves like JMS Core.

**Do not paste a second `<acceptors>` block** if `broker.xml` already has one. Edit the existing acceptor or add `<acceptor>` in the right place, verifying other ports and names do not conflict. There is no need to enable every protocol in a local environment.

### 5.2. Addresses, Anycast Queues, and Multicast Topics

In Artemis, `anycast` routes a message to one matching queue, commonly used for work distribution; `multicast` routes a message to multiple related queues/subscriptions, commonly used for topics/events.

The following snippet belongs **inside the existing `<addresses>` element**, and is not a complete `broker.xml`:

~~~xml
<address name="lab.orders">
    <anycast>
        <queue name="lab.orders"/>
    </anycast>
</address>

<address name="lab.events">
    <multicast/>
</address>
~~~

Meaning:

| Address | Routing type | Expected behavior |
|---|---|---|
| `lab.orders` | `anycast` | One queue holding jobs for competing consumers to receive. |
| `lab.events` | `multicast` | Each event is distributed to matching subscriptions/queues per configuration. |

A topic can broadcast events to multiple parties, but whether an offline subscriber receives messages depends on the subscription type (durable vs. non-durable). Simply declaring `<multicast/>` does not pre-create every durable subscription an application might later use.

Some instances enable `auto-create-addresses` or `auto-create-queues`. Because this lab needs clear visibility into configuration, we **explicitly declare `lab.orders`** and verify it. If the broker already has a declaration with the same name, edit it in place rather than adding a duplicate.

### 5.3. Redelivery, DLQ, and Size Limits

Example policy for addresses starting with `lab.`, placed **inside the existing `<address-settings>`**:

~~~xml
<address-setting match="lab.#">
    <dead-letter-address>DLQ</dead-letter-address>
    <max-delivery-attempts>5</max-delivery-attempts>
    <redelivery-delay>1000</redelivery-delay>
    <max-size-bytes>10485760</max-size-bytes>
    <address-full-policy>PAGE</address-full-policy>
</address-setting>
~~~

Illustrated settings:

- `lab.#` matches the lab address group using Artemis wildcard syntax.
- `redelivery-delay` is 1,000 ms before the corresponding redelivery attempt per configuration.
- `max-delivery-attempts` limits delivery attempts before applying dead-letter handling, depending on the message management mechanism.
- `dead-letter-address` requires a valid `DLQ` address; many Artemis templates pre-create `DLQ` and `ExpiryQueue`—**verify before using** rather than adding duplicates.
- `max-size-bytes` is part of address size control; `PAGE` allows the broker to switch to paging under configured conditions, which **does not** mean disk capacity is unlimited.

Because `address-settings` has matching rules and defaults, check whether `lab.#` is overridden by a more specific rule. Add this only when practicing retry/DLQ; you do not need to replace all default broker policies.

### 5.4. Send and Consume Permissions

If you created the `lab-admin` role during `artemis create` and assigned it to `labuser`, you can restrict permissions on lab addresses with a block **inside the existing `<security-settings>`**:

~~~xml
<security-setting match="lab.#">
    <permission type="send" roles="lab-admin"/>
    <permission type="consume" roles="lab-admin"/>
</security-setting>
~~~

This example specifically illustrates send and consume permissions for explicitly declared addresses. Operations like creating/deleting queues, creating subscriptions, and managing the broker have separate permissions; if switching to `lab-producer`/`lab-consumer` roles, you must declare those roles and assign them to the corresponding users. Do not delete other default rules unless you understand their impact on the web console, DLQ, or system addresses.

**Note:** The XML snippets in these subsections are **configuration fragments** intended to modify or supplement the appropriate section of the existing file. Do not stitch them together into a new file missing the root element, namespaces, schema, and essential configurations generated by `artemis create`.

## 6. Reading and Configuring `bootstrap.xml`

Open `ARTEMIS_INSTANCE/etc/bootstrap.xml`. This file answers: **At startup, which broker configuration does Artemis load, and where does the web console listen?**

A typical instance has lines/sections with the following meanings (illustrative snippet—**keep the generated web app declarations intact**):

~~~xml
<jaas-security domain="activemq"/>

<server configuration="file:${artemis.instance}/etc/broker.xml"/>

<web bind="http://127.0.0.1:8161" path="web">
    <!-- Keep the <app .../> elements from the current release intact. -->
</web>
~~~

This snippet **is not the entire contents of `bootstrap.xml`**. The real file includes a root tag, namespaces, and version-dependent elements. Key distinctions:

- `<server configuration="...">` points to the **Core broker file** to load. The `${artemis.instance}` expression is substituted by Artemis with the instance path at runtime; do not change it to the distribution path.
- `<jaas-security domain="activemq"/>` refers to the JAAS authentication domain. `login.config` and the configured user/role store participate in login; changing the domain requires keeping it synchronized with the JAAS configuration.
- `<web bind="...">` determines the HTTP address/port of the embedded web server. `path="web"` does not mean user URLs always end with `/web`: the console path also depends on `<app>` elements.
- The standard console access URL in default configurations is typically `http://127.0.0.1:8161/console`, which may redirect depending on the release. Do not expose `0.0.0.0:8161` to external networks without configuring TLS, authentication, and access control.

**Example distinguishing the two ports:** to change `tcp://127.0.0.1:61616` for JMS, edit the acceptor in `broker.xml`; to change `http://127.0.0.1:8161` for the console, edit `web bind` in `bootstrap.xml`. The two ports serve **two different connection types**.

## 7. Reading and Configuring `management.xml`

Open `ARTEMIS_INSTANCE/etc/management.xml`. Artemis provides administration and monitoring capabilities via JMX and the built-in management UI. This file focuses on **authorization to invoke management methods**, not on defining application queues.

Example permission rules (place **within the existing `<authorisation>` structure**, preserving namespaces and any allowlists/connectors generated in the file):

~~~xml
<role-access>
    <match domain="org.apache.activemq.artemis">
        <access method="list*" roles="lab-admin"/>
        <access method="get*" roles="lab-admin"/>
        <access method="is*" roles="lab-admin"/>
        <access method="set*" roles="lab-admin"/>
        <access method="*" roles="lab-admin"/>
    </match>
</role-access>
~~~

Meaning:

- `domain` identifies the management object domain to which the rules apply.
- `list*`, `get*`, and `is*` are typically read operations; `set*` or broader wildcards can include state-changing operations.
- `roles` are roles granted by the authentication mechanism. Roles in the example must exist and be assigned to the corresponding user.
- Rules can include multiple `match`/`access` entries with varying specificity; **do not replace the whole file with the snippet above**, and do not assume wildcards alone satisfy least-privilege principles.

If you need a read-only user to view broker status, separate the read role from the operator role and verify **every method** needed by the console/JMX. In real configurations, the console may use Jolokia/Hawtio and additional safeguards; editing `management.xml` does not replace JAAS authentication, TLS, or network access restrictions.

### Three Easily Confused Security Scopes

| Question | Where to look first |
|---|---|
| Can a user send to `lab.orders`? | `broker.xml`: `security-settings`, and the instance's user/role files |
| Which port does the console run on? | `bootstrap.xml`: `web bind` |
| Which JMX management attributes can a user view/modify? | `management.xml`: `authorisation / role-access` |
| Can a user log in to the broker/console at all? | `bootstrap.xml` (JAAS domain) along with `login.config` and the corresponding user/role store |

## 8. Verifying Configuration After Startup

After editing configuration, **stop and restart the broker in the lab** to be certain all three files have been loaded. Some Core changes may hot-reload under certain conditions, but do not assume every change in `broker.xml`, `bootstrap.xml`, or `management.xml` takes effect immediately.

### 8.1. Checking Logs

From the terminal running `bin/artemis run`, observe:

1. The broker starts up with no XML parsing exceptions.
2. Both the client acceptor and the web server bind to the chosen addresses/ports; there is no `Address already in use`.
3. `data/` and `log/` have appropriate read/write permissions.
4. Declared queues/addresses appear in the console or management tools.

Do not rely on a single fixed log string: log messages, log levels, and logger names can vary across releases.

### 8.2. Checking the Local Network

On Windows PowerShell:

~~~powershell
Test-NetConnection -ComputerName 127.0.0.1 -Port 61616
Test-NetConnection -ComputerName 127.0.0.1 -Port 8161
~~~

On Linux/macOS, you can check the client port with an OS-appropriate tool (for example `nc` if installed):

~~~bash
nc -vz 127.0.0.1 61616
nc -vz 127.0.0.1 8161
~~~

Two open ports **only prove a process is listening**; they do not prove JMS login succeeds or that queues have been created. Open a browser to the console (usually `http://127.0.0.1:8161/console`), log in with the account created in step 4, and inspect the `lab.orders` address.

If the console fails to open while JMS still connects, check `bootstrap.xml` and web server logs. If the console opens while JMS reports connection refused, check the acceptor in `broker.xml` instead of changing the console port.

## 9. Java/JMS: Sending and Receiving a Message to Test the Broker

This section verifies end-to-end that the instance is running, the client port is right, the user has send/receive permissions, the anycast queue exists, and transactions can commit.

### 9.1. Choosing the Client with the Right Namespace

Artemis supports multiple JMS client lines. The example below uses **Jakarta JMS** with `jakarta.jms.*` imports and the Maven artifact `artemis-jakarta-client`.

Add the dependency to your own Java project; declare the `artemis.version` property in `<properties>` of `pom.xml` with **a specific, compatible Artemis client version** matching the running environment:

~~~xml
<dependency>
    <groupId>org.apache.activemq</groupId>
    <artifactId>artemis-jakarta-client</artifactId>
    <version>${artemis.version}</version>
</dependency>
~~~

This snippet depends on a Maven property; you must define `<artemis.version>` with a real value before building. Older projects using the `javax.jms` namespace may require a different artifact accordingly. Do not mix `javax.jms` and `jakarta.jms` in the same code, or assume an ActiveMQ Classic dependency can replace the Artemis client in every setup.

### 9.2. Java Program to Test the Queue

Save the `ArtemisQueueLab` class in your own practice project. Configure `ARTEMIS_USER` and `ARTEMIS_PASSWORD` in the Java process environment to match the user created in step 4; the source code contains no password.

~~~java
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import java.util.UUID;

public final class ArtemisQueueLab {
    private static final String URL = "tcp://127.0.0.1:61616";
    private static final String QUEUE_NAME = "lab.orders";

    public static void main(String[] args) throws Exception {
        if (args.length != 1 ||
            (!"send".equals(args[0]) && !"receive".equals(args[0]))) {
            System.err.println("Usage: ArtemisQueueLab send|receive");
            return;
        }

        String user = requiredEnv("ARTEMIS_USER");
        String password = requiredEnv("ARTEMIS_PASSWORD");
        ActiveMQConnectionFactory factory =
            new ActiveMQConnectionFactory(URL);

        try (JMSContext context = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {

            Queue queue = context.createQueue(QUEUE_NAME);

            if ("send".equals(args[0])) {
                TextMessage message =
                    context.createTextMessage("PrepareShipment:ORD-1001");
                message.setStringProperty(
                    "eventId", UUID.randomUUID().toString());

                context.createProducer()
                    .setDeliveryMode(DeliveryMode.PERSISTENT)
                    .send(queue, message);

                context.commit();
                System.out.println("Sent and committed message: " +
                    message.getJMSMessageID());
            } else {
                Message received = context.createConsumer(queue)
                    .receive(3000);

                if (received == null) {
                    System.out.println("No message within 3 seconds.");
                    return;
                }

                try {
                    if (!(received instanceof TextMessage)) {
                        throw new IllegalArgumentException(
                            "Only TextMessage is supported in lab");
                    }
                    TextMessage text = (TextMessage) received;
                    System.out.println(
                        "Received eventId=" +
                        text.getStringProperty("eventId") +
                        ", body=" + text.getText());

                    // In a real application: perform idempotent business processing.
                    context.commit();
                } catch (Exception error) {
                    context.rollback(); // Allow redelivery per policy.
                    throw error;
                }
            }
        }
    }

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing environment variable " + name);
        }
        return value;
    }
}
~~~

**Usage:**

1. Start the broker from the instance.
2. Set the lab's `ARTEMIS_USER`/`ARTEMIS_PASSWORD` in your application's run configuration; do not commit passwords to source control.
3. Run `ArtemisQueueLab` with argument `send`; you should see a message ID after `context.commit()` succeeds.
4. Run again with argument `receive`; you should see the same payload and `eventId`.
5. Check that queue depth decreases when the consumer commits, or observe the remaining message if no consumer has received it yet.

**Why use a transaction?** With `JMSContext.SESSION_TRANSACTED`, sending or confirming receipt happens via `commit()`; on failure, `rollback()` lets the broker redeliver according to policy. A JMS transaction does not automatically coordinate atomically with an external database transaction. Production consumers need an idempotency key to prevent duplicate side effects if processing finishes but the JMS ACK/commit fails.

**One environment detail:** The example uses `String.isBlank()`, so it requires Java 11 or later; Java 17 is used here as the lab baseline. If a user can log into the console but Java cannot receive messages, separately check `send`/`consume` permissions on `lab.orders` and confirm the queue exists with the exact name.

## 10. Troubleshooting by Symptom

| Symptom | Cause to check | Where to check first |
|---|---|---|
| `artemis create` executable not found | Wrong `ARTEMIS_HOME` or incomplete extraction | Use the exact `bin/artemis` or `bin/artemis.cmd` from the distribution |
| Broker fails to start after editing XML | Malformed XML, duplicate section, unsupported parameter for the version | Check startup logs; revert the recent change in the **instance file** |
| `Address already in use: 61616` | Another broker or process is using the port | Stop the old process or change the acceptor |
| Console `8161` fails to open | `web bind`, occupied port, or console app not loaded | Check `bootstrap.xml` and web logs |
| JMS reports `Connection refused` | Wrong URL/port; acceptor not open or bound to another address | Check `broker.xml`: `<acceptors>` |
| JMS reports authentication/authorization failure | Incorrect user/password, role lacks `send`/`consume` | Check user/roles and `broker.xml`: `security-settings` |
| Connects, but queue shows no messages | Wrong queue name, missing anycast queue, another consumer consumed it | Check `<addresses>` and consumer count |
| Client fails protocol negotiation | Acceptor disallows CORE or incompatible client/dependency | Check `protocols=CORE,...` and JMS namespace/version |
| Console login succeeds but management actions are denied | Management method permissions or web app policy | Check `management.xml` and management roles |
| Message redelivered multiple times | Consumer rollback, dropped connection, or processing error | Check commit logic, redelivery policy, DLQ, and idempotency |

Save a backup copy of the instance configuration before each complex experimental change so you can return to a working lab setup. Do not move journal data manually while the broker is running.

## 11. Security and Operational Principles

Creating an instance is only the first step. In this lab, the following practices help prevent flawed assumptions when moving to real environments:

- **Block unintended access:** use `127.0.0.1` for local acceptors and the web console. When network access is required, design TLS, firewalls, authorization, and access logging.
- **Do not use anonymous access on brokers holding real data:** provision task-specific users, restrict send/consume or management permissions, and keep secrets out of source code.
- **Do not treat `management.xml` as the sole security file:** messaging policies in `broker.xml`, JAAS in `bootstrap.xml`/auth files, and management authorization are separate layers.
- **Understand persistence:** Artemis can write journal/paging files under `data/`, yet data safety also depends on capacity, filesystem, sync settings, backups, and HA. Adding consumers does not scale downstream capacity infinitely.
- **Monitor queues:** track queue depth, message age, enqueue/dequeue rates, redelivery, DLQ, consumer count, journal/paging, and disk usage.
- **Separate configuration from application code:** broker addresses, users, secrets, queues, and protocols belong in deployment configuration; never hardcode sensitive data in repositories.
- **Make configuration changes in a controlled manner:** confirm which instance loads the configuration, verify on a lab instance, and then follow the system rollout process.

With ActiveMQ Classic, the configuration files and runtime model are not identical to Artemis. Do not mechanically apply Artemis's `broker.xml`, `bootstrap.xml`, and `management.xml` layout to Classic. This guide focuses on an **Artemis broker instance**, using Java/JMS to illustrate message broker integration in an asynchronous communication system.

## 12. Self-Check Exercises

1. Can two broker instances sharing `ARTEMIS_HOME` run simultaneously? To run on the same machine, which resources must be separated?
2. To change the JMS port from `61616` to `61626`, which file do you edit? To change the console port from `8161` to `8162`, which file do you edit?
3. In `broker.xml`, explain the difference between `<anycast>` with queue `lab.orders` and `<multicast/>` on `lab.events`.
4. If a user can log into the console successfully but is denied when sending a message to `lab.orders`, what is the first check? Why might editing `management.xml` alone not solve the error?
5. In a Java/JMS transacted session, what can happen if a consumer updates the DB successfully and then the JVM crashes before `context.commit()`?
6. Write down the full paths to the three core configuration files of **the instance you just created**; capture the current `web bind`, acceptor, and role-access values without sharing any passwords.

**Lab completion criteria:** a new Artemis instance is created and run from its own directory; the three configuration files are located and properly distinguished; `lab.orders` is routed with anycast; the Java program successfully sends and receives at least one authenticated message; and you can identify which file to inspect for errors related to JMS, the web console, or management permissions.

**Conclusion:** `ARTEMIS_HOME` holds the tools to create brokers, while `ARTEMIS_INSTANCE` holds the specific broker's configuration and data. Within an instance, **`broker.xml` controls the message broker**, **`bootstrap.xml` controls bootstrap and web settings**, and **`management.xml` controls management authorization**. Defining these three boundaries clearly enables effective queue/topic configuration, JMS connectivity, and troubleshooting, laying the groundwork for advanced lessons on acknowledgment, transactions, redelivery, DLQs, and reliable broker operations.
