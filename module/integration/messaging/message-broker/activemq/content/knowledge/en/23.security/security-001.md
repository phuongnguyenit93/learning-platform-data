# Distinguishing Connection Authentication from Destination Authorization

> **Chapter:** Security  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — Apache ActiveMQ Classic and Artemis in asynchronous communication over queues, topics, and JMS; Java producers/consumers, acknowledgment, transactions, redelivery, DLQs, security, and reliable broker operations.  
> **Scope:** Clearly distinguish **authentication** (who can connect) from **authorization** (what an authenticated user can do on a specific destination). The main examples use **Apache ActiveMQ Artemis 2.40.0**, **Jakarta JMS 3.1**, and **Java 17**. ActiveMQ Classic 5.x is compared separately regarding ACLs, clients, and protocols.

## 1. Two Separate Security Boundaries

A `shipping-worker` service logs in to the broker using a valid username and password. Creating the `JMSContext` succeeds, and the client can even retrieve JMS metadata. Immediately afterward, however, sending to the `shipping.commands` queue fails because the account only has **consume** permission, not **send** permission.

This is **not a contradiction**:

- **Connection authentication:** the broker verifies identity—for example, a username/password in JAAS properties/LDAP or a principal from an appropriate authentication mechanism. Result: the client is recognized as **who** it is.
- **Authorization:** the broker matches the identity and its **roles/principals** against permissions on an **address, queue, destination, or management operation**. Result: that identity is permitted to **perform which operations, and where**.
- **TLS:** protects the transport channel and authenticates the peer's TLS identity according to configuration. TLS **does not mean** the account has been granted permission to send/receive JMS messages. Even mTLS requires mapping the certificate identity to a principal/role if you want to use it for authorization.

~~~mermaid
sequenceDiagram
    participant C as JMS client
    participant T as Transport / TLS
    participant A as Artemis authentication
    participant Z as Artemis authorization
    participant Q as Queue shipping.commands

    C->>T: TCP + TLS handshake (if enabled)
    T-->>C: Transport channel established
    C->>A: Username + password / broker auth mechanism
    A-->>C: Authentication succeeded, principal/roles
    C->>Z: SEND to shipping.commands
    Z-->>C: DENIED if send role is missing
    Note over C,Q: Successful login does not grant SEND permission
    C->>Z: CONSUME shipping.commands
    Z->>Q: Check consume role
    Q-->>C: Delivery if permitted
~~~

### 1.1. Desired Behavior Matrix

The example system has three types of service users:

| Identity | Role | Login | `send` shipping.commands | `consume` shipping.commands | `browse` |
|---|---|---:|---:|---:|---:|
| `app-writer` | `shipping-producer` | Allowed | Allowed | **Denied** | Denied |
| `app-reader` | `shipping-consumer` | Allowed | **Denied** | Allowed | Denied |
| `app-auditor` | `shipping-auditor` | Allowed | Denied | Denied | Allowed |
| `unknown-user` | No valid identity | **Denied** | Never reaches check | Never reaches check | Never reaches check |

Keep the three test outcomes strictly separated:

1. **Wrong password:** fails at authentication, before any valid role context exists.
2. **Correct password, missing permission:** authentication passes; authorization denies the operation on the destination.
3. **Correct role, wrong routing/queue:** authentication and authorization may both pass, yet messages are not routed as expected; this is a **destination/routing issue**, not necessarily a security error.

**Security does not end with the question "did the connection succeed?".** A smoke test that only calls `createConnection()` or `createContext()` can miss security gaps or missing permissions when the application begins actually sending or receiving.

## 2. Check Chain from Socket to Destination

~~~text
Correct TCP endpoint?
    |
    +-- No -> DNS/port/firewall/connection refused
    |
    v
TLS correct? (if acceptor requires it)
    |
    +-- No -> handshake, trust chain, certificate/SAN
    |
    v
Does the broker support the right wire protocol?
    |
    +-- No -> Core/OpenWire/AMQP mismatch
    |
    v
Authentication: is the user/principal recognized?
    |
    +-- No -> auth failure; no valid session
    |
    v
Destination operation:
  send / consume / browse / createQueue / deleteQueue / manage...
    |
    +-- Missing role/ACL -> authorization denied
    |
    v
Broker routing, queue, selector, TTL, redelivery...
    |
    v
Consumer business logic and ACK/transaction
~~~

### 2.1. A Connection Identity Does Not Automatically Grant Management Rights

In practice, brokers have distinct privilege groups:

- Connection is accepted.
- Sending messages to an **address**.
- Consuming messages from a queue.
- Browsing messages without removing them.
- Creating/deleting addresses or queues (both durable and non-durable).
- Administering the broker, viewing/editing configuration/metrics via management channels.

An account that only needs to receive jobs from a queue should not have permission to create/delete destinations or perform administrative operations. **Least privilege** also improves reliability by preventing a buggy service from deleting queues or creating massive numbers of addresses.

### 2.2. Authentication Happens at Connection, Authorization Happens at Action

Depending on the JMS provider, some connections/consumers may be initialized **lazily**; errors may surface during `createContext`, `createProducer`, `send`, `createConsumer`, `receive`, or when a listener container starts.

Therefore, do not tie diagnosis to "the exception is thrown at line N." Classify using the **operation type, broker/client error messages, and security audit**:

- Invalid credentials/JAAS realm -> authentication.
- Valid user missing `send`/`consume`/`browse` -> authorization.
- Missing destination or auto-create policy blocking -> destination provisioning; may involve `createAddress`/`createDurableQueue` permissions.
- Connection failure after TLS -> transport/identity; the broker may not have reached username verification yet.

Note: producer and consumer services may **use the same broker URL** but must use **two different identities/roles**.

## 3. Identities, Roles, and Permissions in Artemis

Artemis can authenticate using compatible security manager/JAAS configurations, such as **properties-based login**, LDAP, or other integrated mechanisms. An easy-to-observe example uses **properties-based JAAS**.

### 3.1. Standard Mapping Chain

~~~text
JMS username = app-writer
         |
         v
JAAS / SecurityManager verifies password
         |
         v
Principal = app-writer
         |
         v
Role mapping: app-writer belongs to shipping-producer
         |
         v
broker.xml:
security-setting match="shipping.commands"
  send -> shipping-producer
  consume -> shipping-consumer
         |
         v
send OK, consume DENIED
~~~

Do not confuse these:

- **Username**: a login identity, e.g., `app-writer`.
- **Role**: a logical set of privileges, e.g., `shipping-producer`.
- **Permission**: an action checked by the broker, e.g., `send`.
- **Destination/address match**: where the permission takes effect, e.g., `shipping.commands`.

A user can hold multiple roles, and a role can be granted to multiple users. Configuring a role **does not** implicitly grant any permission unless the broker's `security-settings` map that role to the corresponding permission.

### 3.2. Example Role Mapping in Properties Files

An Artemis instance using `PropertiesLoginModule` may have files such as:

~~~text
etc/
  login.config
  artemis-users.properties
  artemis-roles.properties
~~~

Example **role -> username list** mapping in `artemis-roles.properties`:

~~~properties
shipping-producer=app-writer
shipping-consumer=app-reader
shipping-auditor=app-auditor
shipping-admin=broker-operator
~~~

User passwords reside in `artemis-users.properties` in a format/hash compatible with the **version and login module**. Do **not** copy real passwords into lessons or Git. Use the instance's user management tool, or a managed identity/secret system, to create/update credentials; check the CLI help for your running Artemis version and the reload/restart procedure for security configuration changes.

Example **illustrating placement** in the login config file, not a replacement for an existing file:

~~~text
activemq {
    org.apache.activemq.artemis.spi.core.security.jaas.PropertiesLoginModule required
        debug=false
        org.apache.activemq.jaas.properties.user="artemis-users.properties"
        org.apache.activemq.jaas.properties.role="artemis-roles.properties";
};
~~~

The broker must actually use the corresponding security domain/login module; file paths are resolved according to the instance and JVM configuration. If the broker already uses LDAP, certificate authentication, or a plugin, **do not blindly add a properties login module** and assume it overrides the existing policy.

**Creating users and assigning roles are separate steps from ACLs.** You can assign `shipping-producer` to `app-writer` and still be denied sending if `send` is missing on the target security-setting.

### 3.3. Do Not Confuse Broker Passwords with TLS Credentials

| Component | What is it used for? |
|---|---|
| `app-writer` / broker password | Broker authentication |
| `shipping-producer` | Role for the broker to authorize operations |
| Client TLS truststore | Verifying the broker's certificate and identity |
| Broker TLS keystore | Server private key and certificate |
| TLS client certificate (when using mTLS) | Proof of client's TLS identity |
| Mapping certificate principal -> role | Needed if broker auth is cert-based and you want to grant JMS permissions |

**mTLS does not mean "automatically allowed to send/consume."** The broker still needs to know which principal is allowed to do what. In the username/password + server-auth TLS model, TLS and broker credentials are two independent layers of protection.

## 4. Artemis Destination-Based ACLs: Least-Privilege Configuration

Assume a work queue **has already been created**. XML fragment inside the existing `<addresses>` section of `broker.xml`:

~~~xml
<address name="shipping.commands">
    <anycast>
        <queue name="shipping.commands" durable="true"/>
    </anycast>
</address>
~~~

In Artemis, an address is the routing point and a queue holds messages/deliveries. The example JMS queue `shipping.commands` uses an address and queue of the same name with **ANYCAST** routing. Do not add duplicate entries to `broker.xml` if the destination already exists.

### 4.1. Exact Security-Setting

Inside the existing `<security-settings>` section:

~~~xml
<security-setting match="shipping.commands">
    <permission type="send" roles="shipping-producer"/>
    <permission type="consume" roles="shipping-consumer"/>
    <permission type="browse" roles="shipping-auditor"/>

    <!-- Granted separately to the provisioning admin role. -->
    <permission type="createAddress" roles="shipping-admin"/>
    <permission type="deleteAddress" roles="shipping-admin"/>
    <permission type="createDurableQueue" roles="shipping-admin"/>
    <permission type="deleteDurableQueue" roles="shipping-admin"/>
    <permission type="createNonDurableQueue" roles="shipping-admin"/>
    <permission type="deleteNonDurableQueue" roles="shipping-admin"/>
</security-setting>
~~~

The operations are separated as follows:

| Artemis Permission | Meaning in This Lesson |
|---|---|
| `send` | Allows producers to send to matching addresses |
| `consume` | Allows consumers to consume messages from matching queues |
| `browse` | Allows viewing messages without consuming/ACKing via the browse API |
| `createAddress` / `deleteAddress` | Allows creating/deleting addresses; should not be granted to regular workers |
| `createDurableQueue` / `deleteDurableQueue` | Creating/deleting durable queues |
| `createNonDurableQueue` / `deleteNonDurableQueue` | Creating/deleting non-durable queues, potentially related to reply/temp-queues |
| `manage` | Permission to perform broker management operations via the management mechanism; do **not** grant to producers/consumers that only need to send/receive |

**Important property:** deny in this pattern is expressed by **not granting** the permission to the corresponding role. Do not assume from this example that a production broker already enforces complete default-deny: you must inspect **all overlapping/adjacent security-settings, wildcards, `security-enabled`, role mappings, and management policies** currently active.

If the existing configuration includes `match="#"` or wildcard rules, verify **which rule actually matches** `shipping.commands`. Looking at only a local XML snippet can miss a permissive wildcard elsewhere or a permission overridden by matching rules.

### 4.2. Do Not Let Auto-Create Skew the Test

A producer with `send` does not necessarily have permission to auto-create a new address or queue. If a message is sent to a non-existent destination, the broker may:

- Reject it due to provisioning/authorization policy.
- Auto-create the address/queue if auto-create is enabled and the account has the appropriate permissions.
- Fail to route the message to the intended queue depending on policies/address settings; the outcome must be verified against the actual broker.

To test **send vs consume** cleanly, pre-create the queue, and in a lab environment you can disable auto-create on the address:

~~~xml
<!-- Inside existing <address-settings>, merge rules with the same match. -->
<address-setting match="shipping.commands">
    <auto-create-addresses>false</auto-create-addresses>
    <auto-create-queues>false</auto-create-queues>
</address-setting>
~~~

If an `address-setting` already exists for redelivery, DLQ, paging, or expiry on `shipping.commands`, **merge** the fields rather than creating multiple rules with the same `match`. Do not disable auto-create on a production broker just to run a lab.

### 4.3. Queue Browsers and Temporary Destinations

- `QueueBrowser` requires the appropriate browse permission; it does not implicitly grant consume permission and does not ACK messages.
- A JMS request–reply application creating a temporary queue may need **create/delete non-durable queue** permissions in addition to typical consume/send permissions. Grant only the necessary permissions with an appropriate scope and workflow.
- A durable topic subscription may require durable queue creation and consume permissions depending on topology; creating a subscription is not just "logging in."
- An account permitted to `send` to `shipping.commands` is not implicitly permitted to `send` to any other address.

**Permission to send/receive and permission to create/delete destinations are two different questions.** Many "consumer can create a connection but cannot subscribe" errors stem from queue/subscription creation permissions or target ACLs, not passwords.

## 5. Analyzing Specific Scenarios

### 5.1. User Can Log In, but Send Is Denied

~~~text
createContext(app-reader, correct-password) -> OK
send(shipping.commands)                     -> authorization denied
~~~

The broker authenticates `app-reader` as valid and resolves role `shipping-consumer`, but the `send` security-setting only lists `shipping-producer`. **Proper fix:** use the producer account or assign roles according to security governance decisions; do **not** randomly rotate passwords, disable security, or grant system-wide `#` permissions.

### 5.2. Producer Can Send, but Consumer Is Denied

~~~text
createContext(app-writer, correct-password) -> OK
send(shipping.commands)                     -> OK
createConsumer(shipping.commands)            -> authorization denied
~~~

`app-writer` has the send role but not consume. Separating roles this way prevents producers from reading message contents or accidentally pulling work.

### 5.3. User Has Browse, but Not Consume

`app-auditor` is granted `browse` on `shipping.commands`. Monitoring staff can inspect messages through the appropriate **broker/browse API** without being able to create a regular consumer to pull/ACK messages. However, viewing the **web console/Jolokia/management endpoint** has its own administrative policies; do not equate destination `browse` with full console login rights.

### 5.4. TLS Succeeds, but User Has Wrong Password

Server-auth TLS verifies the broker, not the username. After the handshake, a user with a wrong password is still rejected by authentication. With mTLS, the client certificate must also go through a mapping/role mechanism if the broker uses the certificate principal for authorization.

### 5.5. Connection OK, Right Role, Wrong Queue

If `shipping.commands` exists but the client targets `shipping.command`, the broker may report destination not found, auto-create it, or apply no-route handling depending on configuration. Do not attribute every "message not seen" case to ACLs; inspect the **address, routing type, destination name, and consumer selector**.

## 6. Java Lab: Same URL, Changing Credentials Changes Permissions

This lab uses **Artemis 2.40.0**, **JDK 17**, **Jakarta JMS 3.1**, and the `shipping.commands` queue. Prerequisites: the broker is configured with the users/roles and security-settings above; clients connect via native Core transport at `tcp://127.0.0.1:61616`.

### 6.1. Maven

Structure:

~~~text
jms-security-boundary/
├── pom.xml
└── src/main/java/lab/SecurityBoundaryLab.java
~~~

`pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>lab</groupId>
    <artifactId>jms-security-boundary</artifactId>
    <version>1.0.0</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.activemq</groupId>
            <artifactId>artemis-jakarta-client</artifactId>
            <version>2.40.0</version>
        </dependency>
        <dependency>
            <groupId>jakarta.jms</groupId>
            <artifactId>jakarta.jms-api</artifactId>
            <version>3.1.0</version>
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
                <version>3.5.0</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

### 6.2. Program Exercising Four Operations

File `src/main/java/lab/SecurityBoundaryLab.java`:

~~~java
package lab;

import java.util.Enumeration;
import java.util.UUID;

import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.JMSRuntimeException;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.QueueBrowser;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class SecurityBoundaryLab {

    private static final String QUEUE = "shipping.commands";

    private SecurityBoundaryLab() {}

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: auth | send | consume | browse");
        }

        String url = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://127.0.0.1:61616");
        String user = requiredEnv("BROKER_USER");
        String password = requiredEnv("BROKER_PASSWORD");

        ConnectionFactory factory = new ActiveMQConnectionFactory(url);

        try (JMSContext context = factory.createContext(
                user, password, JMSContext.AUTO_ACKNOWLEDGE)) {

            switch (args[0]) {
                case "auth" -> {
                    // Fetch metadata to observe connection activity.
                    // Does not verify queue permissions here.
                    System.out.println("AUTH_OK user=" + user
                            + " jmsVersion="
                            + context.getMetaData().getJMSVersion());
                }

                case "send" -> {
                    Queue destination = context.createQueue(QUEUE);
                    TextMessage message = context.createTextMessage(
                            "ship-order-1001");
                    message.setStringProperty("eventId",
                            UUID.randomUUID().toString());

                    context.createProducer()
                            .setDeliveryMode(DeliveryMode.PERSISTENT)
                            .send(destination, message);

                    System.out.println("SEND_OK queue=" + QUEUE
                            + " user=" + user);
                }

                case "consume" -> {
                    JMSConsumer consumer = context.createConsumer(
                            context.createQueue(QUEUE));

                    Message received = consumer.receive(3000);
                    if (received == null) {
                        System.out.println("CONSUME_ALLOWED_NO_MESSAGE");
                    } else {
                        System.out.println("CONSUME_OK messageId="
                                + received.getJMSMessageID());
                        // AUTO_ACKNOWLEDGE: delivery is ACKed
                        // per JMS provider semantics.
                    }
                }

                case "browse" -> {
                    QueueBrowser browser = context.createBrowser(
                            context.createQueue(QUEUE));
                    try {
                        Enumeration<?> messages =
                                browser.getEnumeration();
                        int count = 0;
                        while (messages.hasMoreElements()) {
                            messages.nextElement();
                            count++;
                        }
                        System.out.println("BROWSE_OK sampled=" + count);
                    } finally {
                        browser.close();
                    }
                }

                default -> throw new IllegalArgumentException(
                        "Invalid mode: " + args[0]);
            }
        } catch (JMSRuntimeException failure) {
            // Pinpoint the failure using broker audit; providers may
            // differ in exception subtype and when it is thrown.
            System.err.println("JMS_OPERATION_FAILED mode=" + args[0]
                    + " user=" + user
                    + " reason=" + failure.getClass().getSimpleName());
            throw failure;
        }
    }

    private static String requiredEnv(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing variable " + key);
        }
        return value;
    }
}
~~~

**Properties of this example:**

- `auth` verifies session establishment/communication with the provider; **it does not prove send/consume permission**.
- `send` performs a real publish operation, giving the broker a chance to enforce the `send` permission on the address.
- `consume` creates a real consumer; consume permission may be checked at creation or on receive, depending on client/provider.
- `browse` uses `QueueBrowser` to inspect messages without ACKing them; on a dynamic snapshot/queue, the browse count is not an atomic queue-depth measurement.
- The `consume` mode uses `AUTO_ACKNOWLEDGE` and **can pull and ACK real messages**. Run it only against a dedicated lab queue, never a production queue.
- The code only demonstrates the **broker access control** boundary, with no business database. `SEND_OK` does not mean a shipping worker has completed the shipment.
- Do not print passwords or sensitive payloads. In production, analyze errors together with broker audits and correlation IDs, not solely by exception class.

### 6.3. Running Positive and Negative Tests

In PowerShell, against a lab broker configured with the three users:

~~~powershell
$env:BROKER_URL = "tcp://127.0.0.1:61616"
mvn -q -DskipTests package
~~~

**Scenario A — user with send permission only:**

~~~powershell
$env:BROKER_USER = "app-writer"
$env:BROKER_PASSWORD = "LAB_WRITER_PASSWORD"

mvn -q exec:java "-Dexec.mainClass=lab.SecurityBoundaryLab" "-Dexec.args=auth"
mvn -q exec:java "-Dexec.mainClass=lab.SecurityBoundaryLab" "-Dexec.args=send"
mvn -q exec:java "-Dexec.mainClass=lab.SecurityBoundaryLab" "-Dexec.args=consume"
~~~

Expected output:

~~~text
AUTH_OK user=app-writer jmsVersion=...
SEND_OK queue=shipping.commands user=app-writer
JMS_OPERATION_FAILED mode=consume user=app-writer reason=...
~~~

The consume command must be denied when the broker enforces the ACL as configured. The exact exception type may vary; do **not** hardcode tests to expect only one specific subtype.

**Scenario B — user with consume permission only:**

~~~powershell
$env:BROKER_USER = "app-reader"
$env:BROKER_PASSWORD = "LAB_READER_PASSWORD"

mvn -q exec:java "-Dexec.mainClass=lab.SecurityBoundaryLab" "-Dexec.args=auth"
mvn -q exec:java "-Dexec.mainClass=lab.SecurityBoundaryLab" "-Dexec.args=consume"
mvn -q exec:java "-Dexec.mainClass=lab.SecurityBoundaryLab" "-Dexec.args=send"
~~~

Expected output:

~~~text
AUTH_OK user=app-reader jmsVersion=...
CONSUME_OK messageId=...
JMS_OPERATION_FAILED mode=send user=app-reader reason=...
~~~

If another consumer already took the message, `CONSUME_ALLOWED_NO_MESSAGE` can also be a valid outcome for testing **consume permission**. To test receiving a specific message, ensure the lab queue is seeded properly with no competing consumers.

**Scenario C — auditor user with browse permission only:**

~~~powershell
$env:BROKER_USER = "app-auditor"
$env:BROKER_PASSWORD = "LAB_AUDITOR_PASSWORD"

mvn -q exec:java "-Dexec.mainClass=lab.SecurityBoundaryLab" "-Dexec.args=browse"
mvn -q exec:java "-Dexec.mainClass=lab.SecurityBoundaryLab" "-Dexec.args=consume"
~~~

Expect browse to succeed (sampled count may be 0 if the queue is empty) and consume to be denied.

**Scenario D — wrong credentials:**

~~~powershell
$env:BROKER_USER = "app-writer"
$env:BROKER_PASSWORD = "wrong-password"

mvn -q exec:java "-Dexec.mainClass=lab.SecurityBoundaryLab" "-Dexec.args=auth"
~~~

Expect rejection at broker authentication; you cannot infer missing `send` or `consume` rights from this failure. Placeholder passwords in example commands are for lab use only; real passwords must never be placed in documentation, Git, or logs.

### 6.4. Independent Acceptance Matrix

| Case | Valid User? | Permission Tested | Expected Result |
|---|---:|---|---|
| A1: writer auth | Yes | Destination not yet checked | PASS |
| A2: writer send | Yes | `send` | PASS |
| A3: writer consume | Yes | `consume` | **DENIED** |
| B1: reader consume | Yes | `consume` | PASS (may be no message) |
| B2: reader send | Yes | `send` | **DENIED** |
| C1: auditor browse | Yes | `browse` | PASS |
| C2: auditor consume | Yes | `consume` | **DENIED** |
| D1: wrong password | No | Authentication | **DENIED** before destination action |
| E1: right role, wrong address | Yes | Routing/ACL on another address | Do not guess root cause before checking security + destination |

Repeat after every security policy or client version change. **Do not test only happy paths:** testing an authenticated user being denied is proof that role separation works.

## 7. Spring Boot: Valid Credentials Can Still Lack Listener Permissions

If a service uses Spring Boot 3.x and the Artemis starter, a minimal profile might look like:

~~~yaml
spring:
  artemis:
    mode: native
    broker-url: "${ARTEMIS_BROKER_URL}"
    user: "${ARTEMIS_USER}"
    password: "${ARTEMIS_PASSWORD}"

app:
  messaging:
    queue: shipping.commands
~~~

Configured via **environment/secret provider**:

~~~text
SPRING_PROFILES_ACTIVE=prod
ARTEMIS_BROKER_URL=tcp://mq.internal.example:61617?sslEnabled=true;...
ARTEMIS_USER=app-reader
ARTEMIS_PASSWORD=<injected-secret>
~~~

Do not hardcode passwords and do not log resolved URLs if they contain truststore passwords. Verify TLS truststore/hostname separately from broker credentials.

Example listener:

~~~java
package lab.shipping;

import org.springframework.jms.annotation.JmsListener;
import org.springframework.stereotype.Component;

@Component
public class ShippingListener {
    @JmsListener(destination = "${app.messaging.queue}")
    public void process(String body) {
        // Demo. Production: DB transaction + idempotent handler.
        System.out.println("SHIPPING_REQUEST_RECEIVED");
    }
}
~~~

If the app uses `app-reader`, the listener can subscribe/consume, but `JmsTemplate.convertAndSend("shipping.commands", ...)` using the **same ConnectionFactory/user** will be denied due to missing `send`. This is by security design, not a Spring bug.

**A shared ConnectionFactory credential does not automatically separate producer/consumer roles.** If a service genuinely has both responsibilities, decide whether to grant the required permissions on the exact destination or configure **two ConnectionFactories with separate credentials**, wired explicitly in Spring. Do not broaden a user's global permissions just to reuse one convenience method.

### 7.1. A Listener Startup Failure Is Not Necessarily a Wrong Password

When `@JmsListener` starts, the container must create a connection, session, and consumer. Failures can come from:

- Wrong user or unloaded secret.
- Wrong acceptor/TLS or incompatible protocol.
- User is authenticated but lacks `consume`.
- Destination is not yet provisioned, requiring `createAddress` or `createDurableQueue` per policy.
- Queue/topic routing mismatch.
- ACL on the right address, but role mapping has not been reloaded.
- Another listener container in the application using the wrong ConnectionFactory.

Log sufficient context—**destination, listener ID, profile, non-sensitive username, error category**—and never log passwords. Separate authentication failure signals from authorization denials on the broker.

## 8. TLS, Authentication, and Authorization Cannot Substitute for Each Other

### 8.1. Artemis Acceptor TLS Snippet

Example inside the existing `<acceptors>` section of `broker.xml`, for lab brokers only—replace secrets securely:

~~~xml
<acceptor name="core-tls">
    tcp://0.0.0.0:61617?protocols=CORE;sslEnabled=true;keyStorePath=/run/secrets/broker.p12;keyStorePassword=REPLACE_ME;keyStoreType=PKCS12;needClientAuth=false
</acceptor>
~~~

This is **server-authenticated TLS**, not mTLS, because `needClientAuth=false`. When mTLS is enabled, the broker must validate client certificates and have an identity/role mechanism if using cert-based authentication. Configuring a TLS listener **does not grant** `send`, `consume`, or `browse` permissions.

On the Artemis client, the transport URI can enable:

~~~text
tcp://mq.internal.example:61617?sslEnabled=true;trustStorePath=/run/secrets/ca-trust.p12;trustStorePassword=REPLACE_ME;trustStoreType=PKCS12;verifyHost=true
~~~

The server certificate needs a SAN matching `mq.internal.example`. Do not enable `trustAll=true` or disable `verifyHost` to work around production errors. Do not place real passwords inside URIs that get logged or committed to source code.

### 8.2. What Does Each Error Prove?

| Error | Approximate Conclusion | Cannot Yet Conclude |
|---|---|---|
| Socket timeout/refused | Network/endpoint unreachable | What permissions the user has |
| SSL handshake/trust failure | Client could not establish a trusted TLS channel | Whether the broker accepts the username |
| Authentication failure | Identity not recognized by the broker | Send/consume permissions of another valid user |
| Authorization failure on send | User has a security context but lacks send permission at destination | Whether another consumer can receive |
| Authorization failure on consume | User lacks receive permission or related destination config | Whether producer send succeeds |
| No-route/no destination | Routing/provisioning needs investigation | That the password is definitely wrong |

Multiple errors can exist simultaneously: for example, staging may have both wrong DNS **and** a wrong password, yet you only see the TCP error first. Once you fix the lower layer, the auth error surfaces. Test sequentially from transport up to permissions.

## 9. ActiveMQ Classic: Same Principles, Different Permission Names and Config

**ActiveMQ Classic 5.x** has its own authentication and authorization mechanisms, typically through an **authentication plugin/JAAS** and an **authorization plugin** with `read`, `write`, and `admin` ACLs. This is **not** Artemis-style `security-setting` XML.

Illustrative XBean snippet inside `<broker>` of Classic `activemq.xml`:

~~~xml
<plugins>
    <!-- Lab only: never store plaintext passwords in production. -->
    <simpleAuthenticationPlugin>
        <users>
            <authenticationUser username="app-writer"
                                password="LAB_ONLY_REPLACE"
                                groups="shipping-producer"/>
            <authenticationUser username="app-reader"
                                password="LAB_ONLY_REPLACE"
                                groups="shipping-consumer"/>
        </users>
    </simpleAuthenticationPlugin>

    <authorizationPlugin>
        <map>
            <authorizationMap>
                <authorizationEntries>
                    <authorizationEntry queue="shipping.commands"
                                        read="shipping-consumer"
                                        write="shipping-producer"
                                        admin="shipping-admin"/>
                </authorizationEntries>
            </authorizationMap>
        </map>
    </authorizationPlugin>
</plugins>
~~~

This snippet **only illustrates role-assignment syntax**; it is not a complete broker file or a secure production policy. In real Classic deployments, you must configure permissions for advisory destinations, temporary destinations, and other destinations as needed, while auditing default/wildcard ACLs and appropriate authentication mechanisms.

| Operation | Artemis | Classic |
|---|---|---|
| Producer publishes message | `send` | `write` |
| Consumer receives message | `consume` | `read` |
| Create/administer destination | Separate permissions like `createDurableQueue`, `createAddress`, `delete...` | `admin` per destination ACL and management mechanism |
| Message browser | Separate `browse` | Usually tied to `read` under the Classic authorization model; verify client/browser behavior |
| Identity/role source | JAAS/security manager per config | Authentication plugin/JAAS/LDAP per config |

**Do not copy Artemis XML into Classic or mechanically rename permissions.** Traditional Classic 5.x clients use `javax.jms`, whereas the Artemis examples here use `jakarta.jms`. With Spring Boot 3, choose a Jakarta-compatible Classic client or an actual matching configuration—do not mix namespaces.

A Classic pitfall: `read` on a queue can mean permission to **consume**; you cannot create a "view-only without consuming" user merely by inferring from the permission name. If read-only auditing is required, design a dedicated management/monitoring channel with appropriate privileges and verify its behavior.

## 10. Avoid Broadening Permissions by Turning Everything into Admin

When hitting `not authorized`, it is tempting to apply a quick fix like:

~~~xml
<!-- Do NOT use as a production fix to make errors go away: -->
<permission type="send" roles="all"/>
<permission type="consume" roles="all"/>
<permission type="createAddress" roles="all"/>
<permission type="deleteAddress" roles="all"/>
~~~

If the `all` role is broadly granted, this opens numerous operations to many clients, masks the root cause, and expands the blast radius. **Authorization errors must be fixed with the minimal permission on the exact destination for the exact role.**

### 10.1. Least-Privilege Review Rules

1. Does this service **only send**, or also receive?
2. Which **specific address/queue** does it operate on?
3. Are destinations pre-provisioned, or does the application need to create them?
4. Does it need browse, temporary queues, or durable subscriptions?
5. Does it need broker administrative operations? If not, do not grant `manage`.
6. Which roles does the user hold at runtime? Was the security config reloaded successfully?
7. Which ACL is the **effective rule** on the broker when wildcards/overlaps exist?
8. Are users/roles shared across services, breaking auditability?

### 10.2. Environment-Specific Permissions and Rotation

- **Local:** lab accounts with needed permissions on lab queues; never reuse production secrets.
- **Staging:** near-production policies, negative tests (writers cannot consume, readers cannot send).
- **Production:** per-service identities, least privilege, auditing, secret rotation.
- When rotating passwords/roles, mind ConnectionFactory/pool behavior keeping live connections open; updating a secret file does not automatically make all existing connections re-authenticate immediately. Plan reloads/restarts and overlap between old and new credentials carefully.
- If a credential is compromised, revoke/rotate it at the authentication source, not just by deleting an environment variable from one pod.

## 11. Protecting the System When Testing Authorization

Access-denial tests are necessary, but must be bounded:

- Use **dedicated lab brokers/queues** and mock users; do not test denials by blasting production queues.
- Limit message counts and `receive` timeouts to avoid backlogs.
- Distinguish `JMSSecurityException` from `JMSSecurityRuntimeException` or exceptions wrapped by Spring/providers; consult broker audit logs to confirm the cause.
- Never log raw credentials, tokens, private keys, truststore passwords, or customer data in payloads.
- If proving browse permission, avoid printing full sensitive bodies; use sample message IDs/metadata only.
- After policy changes, verify whether existing pooled connections are still cached and whether the policy has been loaded.
- If auditing is enabled, limit PII and enforce retention periods; do not turn logging into a new security vulnerability.

## 12. Runbook When Connection Succeeds but Send or Receive Fails

### Step 1 — Confirm Endpoint and Transport

Verify broker URL, host, port, DNS/container namespace, TLS/truststore, and protocol. If TLS/transport has not succeeded, it cannot be classified as an authorization error yet.

### Step 2 — Confirm the Authenticated Principal

Check which username is used at runtime, the JAAS/security manager mechanism, and broker authentication audit logs. Do not assume from a profile file if environment variables or a secret manager override it.

### Step 3 — Identify the Denied Operation

Distinguish precisely: `send`, `consume`, `browse`, `createAddress`, `createDurableQueue`, `delete...`, or `manage`. Verify exact queue destination and address routing names.

### Step 4 — Compare Role Mapping Against ACLs

For Artemis properties login: inspect the effective role mapping; then check which `security-setting match=...` is actually selected for the target address. For Classic: inspect authentication groups and destination `authorizationEntry` `read/write/admin`.

### Step 5 — Check Auto-Create and Topology

Does the destination already exist? Are request–reply temporary queues, durable topic subscriptions, or Spring-initialized queues involved? If so, create/delete permissions matter too. Do not grant them if the application does not need them.

### Step 6 — Run Positive and Negative Cases

- Valid writer: auth PASS, send PASS, consume DENIED.
- Valid reader: auth PASS, consume PASS, send DENIED.
- Wrong credentials: auth DENIED.
- Reader against an unauthorized queue: DENIED per policy.
- Browser-only identity: browse PASS, but cannot consume.

### Step 7 — Verify After Fixing

Confirm broker security errors drop, consumers register on the right queue, producers can send, and messages are processed/ACKed with redelivery/DLQ behaving per policy. **Do not treat "authentication OK" or "send OK" as proof that consumer business processing succeeded.**

## 13. Reasoning Questions

**1. Why can `createContext()` succeed while `createConsumer()` fails?**  
Because connection authentication accepted the identity, while authorization on the queue did not grant `consume` or the required destination creation permissions.

**2. Does a user with `send` on `shipping.commands` automatically get `consume`?**  
No. These are two separate permissions in Artemis. Granting both requires explicit ACL/role configuration.

**3. Does a valid TLS server certificate prove the JMS user has permission to create queues?**  
No. TLS authenticates the server/channel; broker user/roles and `createDurableQueue` or `createNonDurableQueue` permissions are an independent layer.

**4. Should a service with `browse` permission be granted `manage` to inspect messages more easily?**  
Not by default. `manage` has a much broader administrative scope; grant it only with approved need, whereas inspecting messages typically only requires restricted browse/monitoring mechanisms.

**5. Why does disabling auto-create cause a previously working application to fail?**  
The application may have relied on the broker auto-creating addresses/queues. You must formally provision the destination or grant scoped create permissions, rather than immediately assuming a wrong password.

**6. Can an Artemis `security-setting` be applied directly to Classic `activemq.xml`?**  
No. Classic uses `read/write/admin` groups and authorization plugins; Artemis has its own permission taxonomy.

**7. Password is right and role is right, yet after an ACL change a connected client still behaves unexpectedly—what should you check?**  
Check whether the broker reloaded the policy, security caches, connection pools/cached credentials, and the effective matching rule; never judge solely from the edited file.

**8. Does a successful producer send prove the consumer has processed and ACKed the message?**  
No. Authentication/authorization only govern operation permissions; delivery, business transactions, and ACKs are independent milestones.

## 14. Security Review Checklist

- [ ] Identify the exact authentication backend: properties, LDAP, certificate principal, or another mechanism.
- [ ] Give each client its own identity/secret; never reuse a broker admin account.
- [ ] Test TLS and broker authentication independently; do not treat mTLS as full authorization.
- [ ] Verify user/principal-to-role mapping on the running broker.
- [ ] Apply send/consume/browse ACLs to the exact address/queue and wildcard scope.
- [ ] Do not grant address/queue create/delete permissions to regular workers if unnecessary.
- [ ] Account for request–reply temporary queues and durable subscriptions if used by the app.
- [ ] Protect management/console permissions separately from JMS destination permissions.
- [ ] Do not hardcode secrets or log URLs/truststores/passwords.
- [ ] Include negative tests: wrong password, writer cannot consume, reader cannot send.
- [ ] Do not rely solely on client exception types while ignoring broker audit logs.
- [ ] Verify policies after reload/restart and with actual connection pooling.
- [ ] Do not resolve authorization errors by granting broad roles on all destinations.
- [ ] Monitor security denials, auth failures, audits, and secret rotation.
- [ ] Distinguish security passes from queue routing and business processing success.

## 15. Technical Conclusion

**Connection authentication answers "who are you?", while destination authorization answers "what are you allowed to do, and where?".** A producer can log in to the broker successfully yet be denied `send`; a consumer can log in yet lack `consume`; and successful TLS only proves the configured channel state and TLS identity, without granting JMS privileges.

With **Artemis**, check the full chain: **authentication backend -> principal/role mapping -> security-setting match -> specific permissions**. With **ActiveMQ Classic**, keep the same principles while using Classic's own plugins, `read/write/admin`, clients, and protocols. Reliability goes hand in hand with security when applications hold only the minimum required permissions, policies are verified with both allow and deny cases, and **login / send / receive / ACK / business completion** are never conflated.
