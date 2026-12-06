# Classic Authorization Policy and Artemis Security Settings

> **Chapter:** Security  
> **Scope:** Authorizing producers, consumers, and destination administration on **Apache ActiveMQ Classic 5.x** and **Apache ActiveMQ Artemis**. Focuses on authorization by queue/topic/address, identity-to-role mapping, temporary destinations, DLQs, and verifying both allowed and denied permissions. Java examples use **ActiveMQ Classic 5.x / `javax.jms`**; Artemis illustrations distinguish the `jakarta.jms` API per compatible client.

## 1. Business Problem: Producers Must Not Read Data Uninvited

In an order processing flow, three identities correspond to three scopes:

- `orders-publisher`: only sends jobs to the `lab.sec.orders` queue.
- `orders-worker`: only consumes jobs from the `lab.sec.orders` queue.
- `broker-operator`: administers destinations per granted permissions, not implicitly administering the entire console/JMX.

Target permission matrix:

| Operation | Publisher | Worker | Operator |
|---|:---:|:---:|:---:|
| SEND to `lab.sec.orders` | Allowed | Denied | Allowed |
| CONSUME from `lab.sec.orders` | Denied | Allowed | Allowed |
| BROWSE without dequeueing | Denied | Allowed | Allowed |
| Create/delete queue | Denied | Denied | Per specific admin permission |
| Access out-of-scope queues | Denied | Denied | Per specific allowlist |
| Access console/JMX | Denied | Denied | **Separate** admin configuration |

**Authentication** proves which identity a connection belongs to; **authorization** decides what operations that identity can perform on a destination. TLS protects the connection and **does not implicitly grant permissions**. A connection can log in successfully yet be rejected by the broker when calling `send`, `createConsumer`, or `createBrowser`.

```mermaid
flowchart LR
    C["Client + credentials"] --> T["TLS / Transport"]
    T --> I{"Authentication<br/>identity, roles"}
    I -->|Fail| E["Reject connection"]
    I -->|Pass| A{"Authorization<br/>destination + action"}
    A -->|Deny| D["Reject operation"]
    A -->|Allow| Q[("Queue / Topic / Address")]
```

The role name `broker-operator` **creates no magical privileges**. The broker only permits actions covered by the permissions mapped to that role in policy. Specifically, Classic `admin` does not equate to web console/JMX administration rights; Artemis `manage` likewise does not automatically grant permissions across external management systems.

## 2. From the Classic Model to the Artemis Model

### 2.1 ActiveMQ Classic: `authorizationPlugin`

Classic configures an `authorizationMap` with `authorizationEntry` elements targeting **JMS queue/topic destinations**. Three primary attributes:

| Classic Permission | Practical Meaning | Notes |
|---|---|---|
| `read` | Consume; typically includes `QueueBrowser` browsing | No separate `browse` permission like Artemis |
| `write` | Send messages to destination | Does not necessarily allow creating new destinations |
| `admin` | Permissions related to creating/managing destinations per Classic semantics | Does not automatically add `read` and `write`, nor replace JMX security |

Classic supports destination wildcards like `lab.sec.>` and `lab.sec.*`. Verify pattern matching and overlapping rules on your exact version rather than assuming a specific entry always overrides a broader one. Newly created queue names later on may inadvertently fall under a previously granted wildcard.

### 2.2 ActiveMQ Artemis: `security-settings`

Artemis uses **address + queue**: one address can hold ANYCAST or MULTICAST queues. `security-settings` policies match **address patterns**, commonly using `#` for multi-level and `*` for single-level wildcards.

| Artemis Permission | Controlled Operation |
|---|---|
| `send` | Send messages to an address |
| `consume` | Receive messages from a queue/subscription |
| `browse` | Read message lists/contents without dequeueing |
| `createDurableQueue` / `deleteDurableQueue` | Create/delete durable queues |
| `createNonDurableQueue` / `deleteNonDurableQueue` | Create/delete non-durable queues |
| `createAddress` / `deleteAddress` | Create/delete addresses in supported versions |
| `manage` | Permission to invoke broker management operations via the corresponding mechanism |

Do not use Classic's `read/write/admin` in Artemis `broker.xml`. Conversely, `send/consume/browse` are not interchangeable attribute names in Classic's `authorizationEntry`.

### 2.3 Goal Mapping Table, Not Literal Syntax Mapping

| Goal | Classic | Artemis |
|---|---|---|
| Send to queue | `authorizationEntry queue="..." write="..."` | `security-setting match="address"` + `send` |
| Consume from queue | `read` | `consume` |
| Browse | Typically controlled by `read` | Dedicated `browse` |
| Create queue | `admin` + destination creation policy | `createDurableQueue`/`createNonDurableQueue`, possibly `createAddress` |
| Create temporary reply queue | `tempDestinationAuthorizationEntry` | Appropriate non-durable queue/address creation and SEND/CONSUME permissions |
| Hierarchy wildcards | `>` / `*` | `#` / `*` |
| Target matched | Classic queue/topic destination | Artemis address and routing/queue mapping |
| Management plane control | Separate web/JMX and broker-specific ACLs | `manage` plus separate console/JMX/HTTP security policies |

**Testing trap:** if a queue does not yet exist, a "send-only" operation may require **queue/address creation permissions** due to auto-create. A connection rejected at destination creation does not prove the send permission is misconfigured. Pre-provision a queue to test SEND/CONSUME separately from CREATE.

## 3. Classic: Per-Queue Policy with Least Privilege

### 3.1 Pre-Creating Queues to Separate Write and Create Rights

A snippet in Classic `activemq.xml`:

```xml
<!-- Insert inside existing Classic <broker> configuration. -->
<destinations>
    <queue physicalName="lab.sec.orders"/>
</destinations>
```

Pre-creating the queue lets the publisher identity need only `write` and the worker need only `read`. Do not assume every application needs `admin` on a wildcard pattern to "auto-create queues when needed."

### 3.2 Authentication and Authorization in `<plugins>`

Example **for a lab Classic broker only** using `simpleAuthenticationPlugin` and `authorizationPlugin`. Illustrative passwords **must never be used in production**:

```xml
<!-- Elements inside existing Classic <plugins>. -->
<simpleAuthenticationPlugin anonymousAccessAllowed="false">
    <users>
        <authenticationUser username="demo-writer"
                            password="writer-local-lab-only"
                            groups="orders-writer"/>
        <authenticationUser username="demo-reader"
                            password="reader-local-lab-only"
                            groups="orders-reader"/>
        <authenticationUser username="demo-admin"
                            password="admin-local-lab-only"
                            groups="security-admin"/>
    </users>
</simpleAuthenticationPlugin>

<authorizationPlugin>
    <map>
        <authorizationMap>
            <authorizationEntries>
                <authorizationEntry
                    queue="lab.sec.orders"
                    read="orders-reader,security-admin"
                    write="orders-writer,security-admin"
                    admin="security-admin"/>
            </authorizationEntries>
            <tempDestinationAuthorizationEntry>
                <tempDestinationAuthorizationEntry
                    read="security-admin"
                    write="security-admin"
                    admin="security-admin"/>
            </tempDestinationAuthorizationEntry>
        </authorizationMap>
    </map>
</authorizationPlugin>
```

This is a **Classic XBean configuration** snippet, not a standalone XML document. If the broker already has `<plugins>`, JAAS/LDAP, or another authorization map, merge the configuration and inspect startup logs; **do not add a parallel block** assuming both will work automatically. In production, use an organization-managed identity backend, secret injection/rotation, TLS, and authentication failure monitoring. `simpleAuthenticationPlugin` with plaintext passwords is only for illustrating isolated lab brokers.

**Read rules by role, not username:**

1. `demo-writer` authenticates successfully and receives role `orders-writer`. `write` on `lab.sec.orders` is allowed, while `read`/`admin` are not granted.
2. `demo-reader` has role `orders-reader`. `read` is allowed, including creating consumers and typically QueueBrowsers; `write` is absent.
3. `demo-admin` has role `security-admin`, which is **listed under all three: `read`, `write`, and `admin`**. Do not assume putting a role only in `admin` grants all permissions.
4. `anonymousAccessAllowed="false"` means anonymous connections are rejected at authentication, **before ACL evaluation**.
5. `tempDestinationAuthorizationEntry` in this example only grants access to `security-admin`; writer/reader **cannot use temporary reply queues under this policy**. That becomes a separate test case if request–reply is later enabled.

**Unmatched destinations:** expect unlisted destinations to be denied, but check all other authorization entries, wildcards, and default/role policies actually loaded by the broker. Never claim deny based on a snippet read in isolation from the running configuration.

### 3.3 Topics, Wildcards, and Branch-Level Privilege Leaks

If there is a separate audit topic, add an entry inside **the same `authorizationEntries`**:

```xml
<authorizationEntry
    topic="lab.sec.audit"
    read="auditors,security-admin"
    write="audit-publisher,security-admin"
    admin="security-admin"/>
```

A user with `read` on queue `lab.sec.orders` **does not automatically get permission** to read topic `lab.sec.audit`. Durable topic consumers may require additional permissions to create/maintain subscriptions; verify against your actual API/client version.

A wildcard rule that requires careful review:

```xml
<!-- Example requiring RISK ASSESSMENT, do not apply by default. -->
<authorizationEntry queue="lab.sec.>"
                    read="security-admin"
                    write="orders-writer,security-admin"
                    admin="security-admin"/>
```

A rule like this could allow the writer to send to `lab.sec.payment-command` or `lab.sec.admin-task` if someone creates those queues later. When rules overlap/cover one another, do not assume "specific wins over broad"; verify how the configuration loads and run **negative tests** against sensitive destinations.

### 3.4 Temporary Destinations, Advisories, and Replies

Spring JMS `JmsTemplate.sendAndReceive` often uses a `TemporaryQueue` as the reply destination. The caller needs permission to create/use the temporary destination, and the replying worker needs permission to send replies to it. `tempDestinationAuthorizationEntry` is precisely what gets forgotten most often in Classic configurations.

Never fix a reply error by granting temp rights to anonymous or every service. Identify the exact requester/responder create/read/write roles needed, or choose a shared reply queue with specific ACLs and `JMSCorrelationID` rules. A `JMSReplyTo` destination supplied by a client **is not proof that the requester is authorized to receive sensitive content**.

Classic has advisory topics, typically under the `ActiveMQ.Advisory.>` namespace. Some clients/plugins observe metadata via advisories. If ACLs are too tight, auxiliary features may fail; if too broad, destination/consumer metadata can leak. Scope advisory permissions to verified needs; **never open all topics `>` just to silence warnings**.

## 4. Artemis: Protecting Addresses with Security Settings

### 4.1 Pre-Provisioning an ANYCAST Queue Before Checking Permissions

For comparison, Artemis `broker.xml` can define:

```xml
<!-- Fragment of existing <addresses> section. -->
<address name="lab.sec.orders">
    <anycast>
        <queue name="lab.sec.orders" durable="true"/>
    </anycast>
</address>
```

Artemis separates **address** from **queue**. In this example, an ANYCAST address and queue sharing the same name make permission testing straightforward. With topic/MULTICAST, multiple subscription queues can exist under the **same address**; looking only at the client-side queue name can easily match the wrong policy.

### 4.2 Configuring `<security-settings>`

Assume the authentication backend accurately assigns roles `orders-writer`, `orders-reader`, and `security-admin`. Inside `<security-settings>` of Artemis `broker.xml`:

```xml
<!-- Insert into existing <security-settings>. -->
<security-setting match="lab.sec.#">
    <permission type="send" roles="orders-writer,security-admin"/>
    <permission type="consume" roles="orders-reader,security-admin"/>
    <permission type="browse" roles="orders-reader,security-admin"/>

    <permission type="createDurableQueue" roles="security-admin"/>
    <permission type="deleteDurableQueue" roles="security-admin"/>
    <permission type="createNonDurableQueue" roles="security-admin"/>
    <permission type="deleteNonDurableQueue" roles="security-admin"/>
    <permission type="createAddress" roles="security-admin"/>
    <permission type="deleteAddress" roles="security-admin"/>
    <permission type="manage" roles="security-admin"/>
</security-setting>
```

**Interpretation:** writer only has `send`; reader has `consume` and `browse`; admin is listed on all required permissions. In Artemis, **`consume` does not automatically imply `browse`**; if a worker only needs to receive jobs without viewing messages via a browser UI, consider omitting `browse`. Specific create/delete permissions and management attribute support depend on broker version; check the schema/effective settings of your exact Artemis release.

**Matching rule:** `match="lab.sec.#"` follows the address hierarchy. Inspect `match="#"` settings, more specific settings, and your Artemis version's policy selection behavior simultaneously. **Do not assume policies accumulate** across other rules simply because multiple patterns match. Every allow **and** deny case must be tested against an instance that has actually reloaded/restarted its configuration.

### 4.3 The Authentication Backend Decides Which Roles a User Has

`<permission ... roles="orders-writer"/>` **does not create users**. Roles come from JAAS/security manager, LDAP, or the authentication backend configured on the broker. When Artemis uses **`PropertiesLoginModule`**, the role file (path defined by JAAS config) can look like:

```properties
# Example role=users, not password configuration.
orders-writer=demo-writer
orders-reader=demo-reader
security-admin=demo-admin
```

Manage passwords and hashed credentials via organization-approved tools/backends; **never create a plaintext password file assuming Artemis loads it securely**. Never equate usernames with roles: a principal can belong to multiple roles, and the broker evaluates the role set after authentication.

### 4.4 Address/Queue/FQQN and Durable Subscriptions

A multicast example might have:

```text
Address: lab.sec.events
  Queue: subscription.invoice
  Queue: subscription.audit

A JMS/Core client may reference an FQQN like:
  lab.sec.events::subscription.audit
```

Security settings must match the **address and operation**; do not rely solely on a queue name string if the broker resolves the destination to a different address and queue. Verify FQQNs, routing types, auto-create behavior, and effective permissions for the exact client/protocol.

For durable topic subscriptions, `consume` permission may not be enough to **create the durable queue the first time**. If the application does not need to create queues dynamically, pre-provision via an operator and grant only consume. If dynamic creation is needed, grant `createDurableQueue` scoped to the address alongside quotas/retention/provisioning rules.

### 4.5 Temporary Queues, DLQs, and Management

- **Reply queues:** may require creating non-durable queues/addresses, sending, and receiving on temporary destinations. Test requester create/read and responder send, not just SEND request.
- **DLQ/expiry:** these addresses can hold complete sensitive payloads; grant consume/browse only to an incident-handling role, not to every worker.
- **Auto-create:** an application intending only to send/consume might hit create queue/address checks. Restrict auto-create and separate provisioning permissions for better control.
- **Management:** `manage` does not replace console/Jolokia/JMX security, nor grant send/receive permissions. Protect the management plane separately.

## 5. Java JMS Classic Lab: Proving Both Allow and Deny

**Goal:** run a Java program with three operations—`send`, `receive`, `browse`—against `lab.sec.orders`. Switch identities and confirm the matrix in Section 1. The lab uses:

- ActiveMQ Classic 5.x configured per Section 3, OpenWire at `tcp://127.0.0.1:61616`.
- Java 17, Gradle 8.x, Classic JMS client namespace **`javax.jms`**.
- Lab queue only—never run against customer data or a production broker.
- Broker has pre-created the queue and permits the identities to log in; example credentials are strictly for lab use.

### 5.1 Gradle

`settings.gradle`:

```groovy
rootProject.name = 'classic-acl-probe'
```

`build.gradle`:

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
    implementation 'org.apache.activemq:activemq-client:5.18.3'
    runtimeOnly 'org.slf4j:slf4j-simple:1.7.36'
}

application {
    mainClass = 'lab.AclProbe'
}
```

This client version pin illustrates the API; **it is not claimed to be the latest or production-approved**. When adopting in real systems, verify compatibility, client/broker CVEs, and dependency management.

### 5.2 `AclProbe.java`: SEND, RECEIVE, BROWSE

Create `src/main/java/lab/AclProbe.java`:

```java
package lab;

import java.util.Enumeration;
import java.util.UUID;
import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.JMSException;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.QueueBrowser;
import javax.jms.Session;
import javax.jms.TextMessage;
import org.apache.activemq.ActiveMQConnectionFactory;

public final class AclProbe {
    private static final String QUEUE = "lab.sec.orders";

    private AclProbe() { }

    public static void main(String[] args) throws Exception {
        if (args.length != 1
                || !("send".equals(args[0])
                || "receive".equals(args[0])
                || "browse".equals(args[0]))) {
            System.err.println("Usage: send | receive | browse");
            return;
        }

        String url = env("BROKER_URL", "tcp://127.0.0.1:61616");
        String user = System.getenv("BROKER_USER");
        String password = System.getenv("BROKER_PASSWORD");
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);

        // Without BROKER_USER, try anonymous: lab broker denies it.
        Connection connection = user == null || user.isBlank()
                ? factory.createConnection()
                : factory.createConnection(user, password);
        try {
            connection.start();
            Session session = connection.createSession(
                    false, Session.AUTO_ACKNOWLEDGE);
            try {
                Queue queue = session.createQueue(QUEUE);
                switch (args[0]) {
                    case "send":
                        send(session, queue);
                        break;
                    case "receive":
                        receive(session, queue);
                        break;
                    case "browse":
                        browse(session, queue);
                        break;
                    default:
                        throw new IllegalStateException("Unsupported");
                }
            } finally {
                session.close();
            }
        } catch (JMSException e) {
            // Do not log message bodies or passwords.
            System.err.println("JMS failed: "
                    + e.getClass().getSimpleName());
            throw e;
        } finally {
            connection.close();
        }
    }

    private static void send(Session session, Queue queue)
            throws JMSException {
        MessageProducer producer = session.createProducer(queue);
        try {
            String jobId = UUID.randomUUID().toString();
            TextMessage message = session.createTextMessage(
                    "acl-test-job:" + jobId);
            message.setStringProperty("jobId", jobId);
            producer.send(message, DeliveryMode.PERSISTENT, 4, 60_000L);
            System.out.println("SEND OK jobId=" + jobId);
        } finally {
            producer.close();
        }
    }

    private static void receive(Session session, Queue queue)
            throws JMSException {
        MessageConsumer consumer = session.createConsumer(queue);
        try {
            Message message = consumer.receive(5_000L);
            if (message == null) {
                System.out.println("RECEIVE permitted; no message in 5s");
            } else {
                System.out.println("RECEIVE OK id="
                        + message.getJMSMessageID());
            }
        } finally {
            consumer.close();
        }
    }

    private static void browse(Session session, Queue queue)
            throws JMSException {
        QueueBrowser browser = session.createBrowser(queue);
        try {
            Enumeration<?> found = browser.getEnumeration();
            int count = 0;
            while (found.hasMoreElements() && count < 10) {
                Message message = (Message) found.nextElement();
                System.out.println("BROWSE id="
                        + message.getJMSMessageID());
                count++;
            }
            System.out.println("BROWSE OK sampled=" + count);
        } finally {
            browser.close();
        }
    }

    private static String env(String key, String fallback) {
        String value = System.getenv(key);
        return value == null || value.isBlank() ? fallback : value;
    }
}
```

**Note:** `AUTO_ACKNOWLEDGE` in this lab can dequeue a message when `receive()` returns; never run this command on a production queue just to check permissions. `browse()` does not dequeue, yet it can read message contents if application code requests them—so **never grant browse permission to a metadata observer just to check queue depth**. In some clients, authorization errors occur at `createProducer`, `createConsumer`, `createBrowser`, or `send/receive`; tests must inspect exceptions and broker logs rather than inferring from failure timing.

### 5.3 Running with Both Roles

In terminals configured against the lab broker:

```bash
# Publisher sends a test job.
export BROKER_USER=demo-writer
export BROKER_PASSWORD=writer-local-lab-only
gradle run --args="send"

# Same publisher identity: RECEIVE is denied.
gradle run --args="receive"

# Switch to reader to browse first, then consume.
export BROKER_USER=demo-reader
export BROKER_PASSWORD=reader-local-lab-only
gradle run --args="browse"
gradle run --args="receive"

# Reader cannot send.
gradle run --args="send"
```

In PowerShell, replace `export BROKER_USER=...` with `$env:BROKER_USER = "..."` and set `$env:BROKER_PASSWORD` similarly. Placing credentials in environment variables like this is for **local labs only**; in production use a secret store/injection, never pass passwords in process arguments or commit them to repos.

Expected outcome: publisher **succeeds on send** but is denied consume/browse; reader **succeeds on browse/consume** but is denied send. To test anonymous access, run in a terminal without the two credential variables; the lab broker sets `anonymousAccessAllowed=false`, so connection/start must be rejected.

**A deny test must observe a permission error** (authorization failure), not merely `receive()` returning `null`. The queue might be empty even when the identity is permitted; use a seeded test message and broker-side logs. After each test case, check queue state to ensure denied operations **had no side effect**.

### 5.4 Equivalent Artemis Jakarta JMS Snippet for SEND

When porting this test to Artemis, use the **Artemis Jakarta JMS client** matching your broker version, not Classic `activemq-client` from the `build.gradle` above. Example inside a Java method:

```java
import jakarta.jms.JMSContext;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

ActiveMQConnectionFactory factory =
        new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");

try (JMSContext context = factory.createContext(
        "demo-writer", "credential-from-lab-secret-store")) {
    context.createProducer().send(
            context.createQueue("lab.sec.orders"), "artemis-acl-probe");
}
```

`ActiveMQConnectionFactory` above belongs to **Artemis**, even though its simple class name matches a Classic class; `JMSContext` belongs to `jakarta.jms`. This is a SEND-focused snippet that must live in code with proper imports and dependencies, **not a standalone file**. If your application uses Spring Boot 3, `spring-boot-starter-artemis` can manage the compatible client; verify acceptors/protocols, credentials, and queue routing against the real Artemis broker.

## 6. Test Matrix: Denial Cases Are Mandatory

Never accept authorization based solely on "writer can send a message." Negative cases must confirm the broker **actually denies the operation**:

| ID | Identity / Operation | Classic | Artemis | Expected |
|---|---|---|---|---|
| A1 | Writer SEND `lab.sec.orders` | `write` | `send` | **Allow** |
| A2 | Writer CONSUME `lab.sec.orders` | Missing `read` | Missing `consume` | **Deny** |
| A3 | Reader CONSUME `lab.sec.orders` | `read` | `consume` | **Allow** |
| A4 | Reader SEND `lab.sec.orders` | Missing `write` | Missing `send` | **Deny** |
| A5 | Reader BROWSE queue | `read` | `browse` | **Allow** |
| A6 | Writer BROWSE queue | Missing `read` | Missing `browse` | **Deny** |
| A7 | Writer creates non-existent queue | Missing `admin` | Missing create queue/address | **Deny** |
| A8 | Operator SEND, CONSUME, BROWSE lab queue | Listed for all three permissions | Listed for all three permissions | **Allow** |
| A9 | Anonymous connection | `anonymousAccessAllowed=false` | Realm/security manager grants no anonymous identity | **Deny** |
| A10 | Reader accesses destination outside `lab.sec.orders` | No allowing entry | No out-of-scope permission | **Deny** after checking defaults |
| A11 | Writer creates TemporaryQueue | Temp rule grants admin only | Missing appropriate temp create permission | **Deny** |
| A12 | Reader inspects DLQ with out-of-scope data | Separate DLQ ACL | Separate DLQ security setting | **Deny**, unless specialized role |
| A13 | Client creates new durable topic subscription | `read` and related create permissions | `consume` and create durable queue if needed | Per provisioning policy |
| A14 | Role changed while connection is live | Check role cache/session | Check role cache/session | Verify new permissions take effect |

**Evidence for a negative case:** the client **authenticated successfully** yet the operation was denied, the broker logged principal/destination/action, and the queue was unaffected. If the connection fails at password/TLS, that is an **authentication test**, not proof of authorization.

Providers may raise `JMSSecurityException`, `JMSException` with a linked cause, or an error when creating the consumer/producer. Do not require every connector to throw the exact same exception subclass. Classify by root cause and broker logs—**never** treat `receive()` returning `null` as being blocked.

### 6.1 Tests Must Distinguish Existing Queues from Auto-Create

Run A1–A6 against a pre-created queue. Then try a new queue such as `lab.sec.orders-extra` under the same publisher account. Destination creation may be denied due to missing `admin` (Classic) or create queue/address (Artemis). If queues are not auto-created per broker policy, a destination-not-found error must also be distinguished from a missing `send` permission.

When designing least privilege, prefer **pre-provisioning queues/addresses** by an operator or dedicated pipeline instead of granting wildcard create rights to every service just so listener containers can start.

### 6.2 Test Both Durable Topics and Temporary Replies

For a new durable consumer:

1. Create the subscription on the lab broker with the right principal/role.
2. Identify **which address** holds the created subscription queue in Artemis.
3. Disconnect and publish a persistent message while the subscriber is offline.
4. Reconnect, verify consume and backlog; if it fails at step 1, distinguish **create permission** from **consume permission**.
5. Test denial using a principal without read permission on that topic/address.

For request–reply:

1. Requester creates a `TemporaryQueue` and sets `JMSReplyTo`.
2. Worker receives the request and sends a response to the destination in `JMSReplyTo`.
3. Verify the requester receives the response and correlation matches.
4. Test a requester lacking temp create permission and a responder lacking temp write permission, verifying both failures.
5. If using a shared reply queue, check destination ACLs and separate `JMSCorrelationID` selectors; a selector is a routing filter, **not authorization**.

## 7. Security Pitfalls Even Syntactically Valid ACLs Can Hit

### 7.1 Broad Wildcards Expose Future Destinations

The following two configurations are **not examples to apply verbatim**:

```xml
<!-- Classic: writer can write to the whole branch. -->
<authorizationEntry
    queue="lab.sec.>"
    write="orders-writer"/>
```

```xml
<!-- Artemis: send to the entire address branch. -->
<security-setting match="lab.sec.#">
    <permission type="send" roles="orders-writer"/>
</security-setting>
```

If `lab.sec.payment-command` or `lab.sec.admin-task` is created later, an old producer role could inherit permissions on the new destination without review. Separate namespaces by domain/tenant/sensitivity; use narrow patterns, inventory existing **and planned** destinations, and run deny tests against new queue names sharing the prefix.

**Never use JMS selectors for tenant isolation.** If two tenants both have `consume` on a queue holding mixed messages, a client can drop or alter its selector. Security boundaries must rely on destination/address ACLs, gateway identity/tenant authorization, and real data permissions—not merely a `tenantId` payload property.

### 7.2 Browse Permission Can Expose PII Without ACKs

`QueueBrowser` or Artemis `browse` typically allows viewing metadata and **message contents**. A dashboard account that only needs pending/dequeue counts **should not be granted browse/read body access** across sensitive queues. Separate **observe metrics** on the management plane from **read message** on the data plane. Redact payloads in logs, audit browse/replay actions, and restrict access to DLQs containing PII.

### 7.3 DLQs and Expiry Destinations Need Separate Security

Failed or expired messages can be routed by the broker to a DLQ/expiry queue/address. Payloads there may contain tokens, emails, ID numbers, or sensitive business data. Read/edit/replay rights should be granted to a specialized operations role, not inherited by every worker.

Note that broker-internal forwarding/dead-letter handling may use special internal paths or identities; verify internal behavior on your exact broker version. Never conclude "workers lack DLQ send permission so the broker won't route messages to the DLQ" from standard client tests alone.

### 7.4 Permissions in a Cluster Do Not Automatically Sync as Expected

With multiple broker nodes or HA:

- Each node might load **different security configs** or cache stale roles.
- A client failing over to another node might encounter denials even though it worked previously.
- A broker in a network of brokers might see destinations/messages via internal paths differently from direct clients.
- Broker management, JAAS/LDAP, and caches have different refresh schedules.

Test identities across **each node/failover path**, confirm whether role changes apply to live connections or only after reconnect/restart, and save evidence of effective policy changes. Never widen wildcards to mask config-sync issues.

### 7.5 Roles and Permissions Do Not Replace TLS or Secret Management

- TLS/mTLS protects client–broker connections; verify certificates/hostnames and use appropriate cipher suites.
- Broker credentials and role mappings require filesystem ACLs, secret rotation, and auditing.
- Never use example passwords from this lesson in real environments; never put credentials in URLs or logs.
- Disable anonymous access or explicitly bound anonymous scope if a special environment truly requires it; verify with negative tests.
- Protect the web console, Jolokia/JMX, backups, and journal data separately.
- Enforce connection/consumer limits and rate limits; even with valid ACLs, an authorized principal can flood messages if quotas are absent.

## 8. Runbook for Changing Permissions on a Live Broker

**Step 1 — Inventory:** list principals, roles, queues/topics/addresses, subscriptions, temporary destinations, DLQs, management clients, and owners of each service. Confirm **whether the broker actually runs Classic or Artemis**, rather than guessing from client artifact names.

**Step 2 — Build a Matrix:** specify which roles get SEND, CONSUME, BROWSE, CREATE, DELETE, MANAGE. Distinguish pre-created vs. auto-created queues and Artemis addresses vs. queues.

**Step 3 — Least-Privilege Review:** grant no broader wildcards than needed; verify permissions required for request–reply, durable subscriptions, and DLQs. Define the "must deny" cases.

**Step 4 — Test in Staging:** run A1–A14 with both valid and invalid roles. Inspect error types, queue depth, message audits, broker logs, and JMX before/after.

**Step 5 — Roll Out with Rollback:** back up effective configurations, apply authentication backend and authorization policies in sync, perform controlled restarts/reloads per version capability, and watch for new errors.

**Step 6 — Post-Check:** monitor consumer counts, enqueue/dequeue rates, denial logs, temporary destination errors, DLQs, and post-failover traffic. Record evidence without passwords or message bodies.

### 8.1 Error Classification Signals

| Signal | How to Investigate |
|---|---|
| Login/TLS failure | Credentials, identity backend, certificates, anonymous policy |
| Authorization denied on SEND | Principal/roles, destination/address, `write` or `send` |
| Consumer fails to start | `read`/`consume`, queue/subscription creation, whether queue exists |
| QueueBrowser error | Classic `read` or Artemis `browse`, management vs. data access |
| Request–reply timeout | Temporary reply create/read/write, `JMSReplyTo`, correlation, timeout |
| DLQ missing expected messages | Redelivery policy, forwarding/expiry, security, and metrics |
| Role changed but permissions unchanged | Live connections, policy cache, reload/restart, other nodes |
| ConnectionFactory error switching Classic <-> Artemis | Client API, protocol/acceptor—not automatically authorization |

Denial event logs should include **principal, action, destination, and broker node**, without raw passwords or payloads. When the broker reports "not authorized," do not promote the service to `security-admin` before identifying the missing permission and offending call path.

## 9. Debunking Misconceptions

| False Claim | Accurate Explanation |
|---|---|
| "If login works, send and receive will work." | Authentication and authorization are two distinct steps. |
| "Classic `admin` equals full read/write." | Only permissions explicitly listed in `read`, `write`, `admin` apply per policy. |
| "Artemis `consume` is enough to browse." | `browse` is a separate permission. |
| "Classic wildcard `>` has the same syntax as Artemis `#`." | Each broker has its own matcher; verify effective policy. |
| "A writer with send permission can auto-create queues." | Creating destinations is a separate right governed by settings. |
| "Selector `tenantId='X'` blocks other tenants." | Selectors are for routing/filtering, not a security boundary. |
| "DLQs don't need ACLs because they only hold failed messages." | DLQs can hold full sensitive payloads and replayable messages. |
| "`JMSReplyTo` guarantees requesters receive replies securely." | Temp/shared reply permissions and data scope validation are still required. |
| "Artemis `manage` is the web admin account." | Management console/JMX and broker permissions must be evaluated separately. |
| "Updating one broker node covers the whole cluster." | Check roles/caches/policies on every node and failover path. |
| "`receive()` returning null proves consume was denied." | The queue may be empty; require authorization failure evidence. |

## 10. Self-Check Questions and Checklist

### Exercises

1. A publisher has `write` on `lab.sec.orders` but cannot send when the queue does not exist yet. Distinguish **write** from **admin/create** and propose a provisioning approach without granting wildcard admin.
2. A worker has `consume` on Artemis, yet `QueueBrowser` is blocked. Why can this be the intended behavior?
3. Why does adding role `security-admin` only to Classic's `admin` attribute not guarantee it can read/write the queue?
4. A client receives requests and sends replies to `JMSReplyTo`. Which permissions must be checked for Classic temporary destinations and Artemis non-durable queues?
5. Which permissions does a durable topic subscriber need when its subscription does not exist yet? How does pre-creation by an operator reduce application privileges?
6. Two tenants share a queue using selectors on `tenantId`. Why does this design fail tenant isolation?
7. Artemis has address `lab.sec.events` and subscription queue `audit-reader`. Why can matching security solely by queue name fail?
8. A broker just added wildcard `lab.sec.>` for writers. Which sensitive future destinations could be exposed?
9. When a worker fails over to a backup node and gets denied, which state/configurations should you inspect before loosening permissions?
10. A `security-admin` user cannot read messages over JMX despite having Artemis `manage`. Identify the security layers to analyze.

### Review Checklist

- [ ] Confirmed exact Classic/Artemis broker and real identity backend.
- [ ] Built an allow/deny matrix by principal/role and destination/address.
- [ ] Distinguished Classic `read/write/admin` from Artemis `send/consume/browse/create/delete/manage`.
- [ ] Verified wildcard matching, overlapping rules, and auto-create behavior.
- [ ] Pre-provisioned queues/addresses/subscriptions before testing send/consume where appropriate.
- [ ] Executed negative tests after successful authentication and confirmed the broker rejects operations.
- [ ] Protected temporary reply queues, `JMSReplyTo`, DLQ/expiry, and durable subscriptions.
- [ ] Never used selectors/tenant properties as a substitute for security mechanisms.
- [ ] Restricted payload browse/read to those who truly need it; metadata monitoring uses separate permissions.
- [ ] Established separate control boundaries for TLS, secret stores, management console/JMX, and storage.
- [ ] Tested policies across all nodes and failover paths; prepared a rollback runbook.

**Conclusion:** **ActiveMQ Classic** uses `authorizationPlugin`/`authorizationEntry` per queue/topic with `read`, `write`, `admin`, and separate policies for temporary destinations. **ActiveMQ Artemis** uses `security-settings` per address with `send`, `consume`, `browse`, create/delete, and `manage`. Both rely on roles from authentication, yet **policies cannot be copied verbatim between the two brokers**. Least privilege is only proven when **valid operations are allowed and unauthorized operations are denied**, after checking queue creation, replies, DLQs, durable subscriptions, wildcards, and the management plane.
