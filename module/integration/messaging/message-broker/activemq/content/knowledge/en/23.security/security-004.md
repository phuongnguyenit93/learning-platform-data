# Least-Privilege Permissions for Send, Receive, Create, Delete, and Administration

> **Chapter:** Security  
> **Scope:** Role-based access control (**RBAC**) for Apache ActiveMQ **Artemis** and **Classic** in module `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ`: identity verification, `send`/`consume`/`browse` permissions, creating/deleting addresses/queues, broker management operations, and permission testing for Java JMS producers/consumers.  
> **Goal:** Derive a **least-privilege permission matrix** from business requirements, implement destination-scoped ACLs, detect excessive privileges, and verify both **allowed** and **denied** cases. Security mechanisms must never compromise reliability across queues, topics, acknowledgments, transactions, redelivery, and DLQs.

## 1. Problem: Producers Only Need to Send, Consumers Only Need to Receive

An order processing system has four types of actors:

- **`order-service`:** only **sends** `OrderCreated` to queue `app.orders.created`.
- **`invoice-worker`:** only **receives** and ACKs jobs from that queue.
- **`audit-reviewer`:** only **inspects** pending contents for investigation, without consuming/ACKing.
- **`queue-deployer` / `queue-cleanup`:** creates and deletes destinations per release/operations workflows; application accounts must never be able to delete queues.

A single shared "admin" account across all services might make the system run, but if `order-service` leaks its credentials, an attacker could read sensitive data, delete queues, or access the management plane. **Least privilege** requires each identity to receive **only the exact actions, destinations, and duration** needed.

```mermaid
flowchart LR
    P["Order service\nrole: orders_writer"] -->|"send"| Q["ANYCAST address/queue\napp.orders.created"]
    Q -->|"consume + ACK"| C["Invoice worker\nrole: invoice_reader"]
    Q -. "browse without ACK" .-> A["Audit reviewer\nrole: audit_browser"]
    D["Queue deployer\nrole: queue_deployer"] -. "approved create" .-> Q
    X["Cleanup operator\nrole: queue_cleanup"] -. "delete per change request" .-> Q
    M["Ops administrator"] --> MG["Management endpoint\nprotected separately"]
```

**Three layers must not be conflated:**

1. **Authentication:** "Who are you?" For example, mTLS/JAAS verifies `svc_order`.
2. **Authorization:** "What can you do on which resource?" The broker compares the user's roles against ACLs on the address/queue or management resource.
3. **Network/transport protection:** TLS, firewalls, secret rotation, and restricted management ports protect transit and credentials; **TLS alone does not prove a user has permission to delete a queue**.

This lesson focuses on the **authorization** layer, mentioning authentication/TLS only where needed for ACLs to take real effect.

## 2. Building a Least-Privilege Matrix Before Writing XML

### 2.1. Matrix for the Order Queue

| Action | `orders_writer` | `invoice_reader` | `audit_browser` | `queue_deployer` | `queue_cleanup` | `ops_admin` |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Send to `app.orders.created` | **Yes** | No | No | No | No | Only with operational reason |
| Consume + ACK | No | **Yes** | No | No | No | Only with operational reason |
| Browse pending content | No | No | **Yes** | No | No | Grantable separately |
| Create address/queue | No | No | No | **Yes** | No | Administrative |
| Delete address/queue | No | No | No | No | **Yes** | Administrative |
| Call management APIs | No | No | No | Per provisioning scope | Per cleanup scope | **Yes**, scoped by operation |
| Read metrics without exposing payload | No | No | No | As needed | As needed | Separate `ops_observer` |

**Never grant permissions based solely on titles like "developer", "service", or "admin".** Permissions must tie to **real use cases**. A queue-depth monitoring dashboard does not implicitly need to `browse` payloads, `consume` jobs, or hold `deleteDurableQueue`.

### 2.2. System Roles and Identities Must Be Decoupled

```text
User / service account                 Role             Scope
----------------------------------------------------------------
svc_order_producer                    orders_writer    app.orders.created
svc_invoice_consumer                  invoice_reader   app.orders.created
svc_audit_review                      audit_browser    app.orders.created
svc_order_deployment                   queue_deployer   app.orders.created
svc_cleanup_operator                   queue_cleanup    app.orders.created
svc_broker_operations                  ops_admin        management endpoint
```

A person or workload can hold multiple roles, but avoid accumulating permanent privileges indefinitely. **Service accounts** are for workloads; **human operators** use personal identities and time-bounded elevated privileges, without sharing default passwords across teams.

**Permission scope:** `app.orders.created` is a specific resource. Granting `app.#` or `>` simply for convenience exposes many unrelated queues; every wildcard is a security decision that requires review.

## 3. Artemis: Distinguishing Every Precisely Named Permission

Apache ActiveMQ **Artemis** uses `<security-setting>` to authorize by **address**, supporting exact match/wildcards; in some cases, **fully qualified queue names** (FQQNs) can authorize down to individual queues.

| Artemis Permission | Checked Behavior | Least-Privilege Note |
| --- | --- | --- |
| `send` | Send messages to matching addresses | Grant only to producers of that flow |
| `consume` | Receive/ACK messages from queues under the address | Grant only to workers; does not imply `browse` |
| `browse` | Inspect messages in a queue without removing them | Can expose **full payloads**; not a read-only metric |
| `createAddress` | Create addresses matching `match` | Do not grant to applications acting only as producers |
| `deleteAddress` | Delete addresses matching `match` | Risk of routing disruption; cleanup role only |
| `createDurableQueue` | Create **durable queues** under an address | Provisioners only; durable queues affect storage/recovery |
| `deleteDurableQueue` | Delete durable queues | Can destroy pending backlog |
| `createNonDurableQueue` | Create non-durable queues | Do not blindly let every app create temporary/reply destinations |
| `deleteNonDurableQueue` | Delete non-durable queues | Separate from consume permission |
| `manage` | Send **management messages** to operate via the management address | Not merely "view metrics"; protect very tightly |
| `view`, `edit` | Distinguish read-only vs. mutating operations in management APIs when corresponding RBAC is enabled | Does not replace destination `send`/`consume`/`browse` |

### 3.1. Independent Permissions That Do Not Auto-Escalate

- A user with only `send` **does not get** `consume` or `browse`.
- A user with only `consume` **does not get** `browse` in Artemis; this enables an auditor role that cannot ACK.
- A user with `browse` **does not get** receive/ACK rights.
- A user with `createDurableQueue` **does not get** `deleteDurableQueue`.
- `manage` applies to the management-message channel; do **not** treat it as a "monitoring read" bit. JMX/Console access also has separate security configurations.

**Note on auto-creation:** When `auto-create-addresses`/`auto-create-queues` are enabled, a send/consume against a non-existent destination can trigger auto-creation depending on protocol/JMS mapping. Whether auto-creation is permitted also depends on configuration, client type, and permissions. **Do not assume calling `createQueue(name)` in Java means the user has administrative rights to create physical queues.** For systems needing immutable topology, **pre-provision** queues and disable auto-create in application namespaces; test against real clients and protocols.

## 4. Artemis: Implementing the Permission Matrix

### 4.1. Pre-Provisioning Destinations in `broker.xml`

Use an **ANYCAST address with a durable queue**. Workers consume from the same queue without needing to create it whenever each instance boots.

Snippet placed inside the **existing** `<addresses>` section of `<core>`:

```xml
<addresses>
    <address name="app.orders.created">
        <anycast>
            <queue name="app.orders.created">
                <durable>true</durable>
            </queue>
        </anycast>
    </address>
</addresses>
```

**Do not create a second `<addresses>` block in an existing file.** If the queue is already provisioned, edit the existing config and account for live data/consumers before changing routing types.

In the existing `<address-settings>` section, lock down accidental auto-creation/deletion in the app namespace:

```xml
<address-settings>
    <address-setting match="app.orders.#">
        <auto-create-addresses>false</auto-create-addresses>
        <auto-create-queues>false</auto-create-queues>
        <auto-delete-addresses>false</auto-delete-addresses>
        <auto-delete-queues>false</auto-delete-queues>
    </address-setting>
</address-settings>
```

Key points:

- `auto-create-* = false` is a **topology policy**, not a replacement for ACLs. Clients still need `send`/`consume` on the right destination.
- `auto-delete-* = false` prevents automatic cleanup of auto-created destinations under the rule; **explicit deletion** remains controlled by ACLs/management.
- Some **JMS subscription queues** have their own lifecycle created by the provider for normal topic operation; verify broker and protocol behavior rather than applying this ANYCAST queue rule blindly to all topics.
- `app.orders.#` is a segment-based wildcard using `.` as the default separator. Never place a wildcard covering `activemq.management`.

### 4.2. `security-settings`: Grant Only Required Actions

Snippet placed inside **existing `<security-settings>`**:

```xml
<security-settings>
    <security-setting match="app.orders.created">
        <!-- Business producer can only send -->
        <permission type="send" roles="orders_writer"/>

        <!-- Business worker can only receive -->
        <permission type="consume" roles="invoice_reader"/>

        <!-- Auditor can view bodies without ACKing -->
        <permission type="browse" roles="audit_browser"/>

        <!-- Provisioner only has create rights -->
        <permission type="createAddress" roles="queue_deployer"/>
        <permission type="createDurableQueue" roles="queue_deployer"/>
        <permission type="createNonDurableQueue" roles="queue_deployer"/>

        <!-- Cleanup operator separated from provisioner -->
        <permission type="deleteAddress" roles="queue_cleanup"/>
        <permission type="deleteDurableQueue" roles="queue_cleanup"/>
        <permission type="deleteNonDurableQueue" roles="queue_cleanup"/>
    </security-setting>

    <!-- Management via management messages: SEPARATE namespace -->
    <security-setting match="activemq.management">
        <permission type="manage" roles="ops_admin"/>
    </security-setting>
</security-settings>
```

**This is a snippet to merge**, not a duplicate `<security-settings>` block in `broker.xml`. In real configs, compare against existing rules (including `#` wildcards) and verify effective roles after reload/restart.

Because `app.orders.created` **is already pre-created**, normal producers and consumers do not need `create*`/`delete*` permissions. Provisioner and cleanup are separate operational accounts used in controlled workflows, not injected into production app processes as default credentials.

### 4.3. Matching Rule: **Most Specific Wins, No Inheritance**

Artemis applies the **most specific security-setting** to a resource. If you have:

```xml
<security-setting match="app.orders.#">
    <permission type="send" roles="orders_writer"/>
    <permission type="consume" roles="invoice_reader"/>
</security-setting>

<security-setting match="app.orders.created">
    <permission type="send" roles="orders_writer"/>
</security-setting>
```

then `app.orders.created` uses the **second** rule; it **does not inherit** `consume` from the first rule. As a result, `invoice_reader` is denied consume. This can be an **intentional deny**, or a common misconfiguration when adding a rule to "just override send."

**Verification approach:** Build a table of **resource -> final matched rule -> effective roles/permissions**. Whenever editing ACLs, re-run both positive and negative tests; never inspect one XML block and assume wildcard permissions combine additively.

### 4.4. Identity/Role Mapping: Roles in XML Must Actually Exist

`security-setting` references **roles**, not usernames directly. With Artemis JAAS `PropertiesLoginModule`, `artemis-roles.properties` looks like:

```properties
orders_writer=svc_order_producer
invoice_reader=svc_invoice_consumer
audit_browser=svc_audit_review
queue_deployer=svc_queue_deployment
queue_cleanup=svc_cleanup_operator
ops_admin=svc_broker_operations
```

This is only **an illustration of role -> user list mapping**, not a command that auto-creates accounts. In Artemis, `artemis-users.properties` must contain corresponding accounts with **valid passwords/hashes** configured via IAM/JAAS or the broker instance CLI. Never insert real plaintext passwords into lessons or commit credential files to Git.

**Real-world operations:**

- Production should use JAAS/LDAP/Kerberos, SCRAM, or mTLS fitting the architecture alongside centralized secret management.
- Use distinct users for producers, consumers, deployers, auditors, and admins; never attach everything to the default `admin` role.
- Permissions can be **cached** for performance; Artemis provides `authorization-cache-size` and `security-invalidation-interval`. When revoking roles, measure cache expiration times and check active connections.
- Authentication only verifies identity. **An account holding multiple roles** receives the union of effective permissions; accidentally assigning a provisioning role grants broad powers even when the XML rules are correct.

## 5. Browse, Consume, and Admin Are Not the Same Read Operation

### 5.1. `browse` Sees Data and Can Violate Privacy

`QueueBrowser` inspects messages in a queue **without removing/ACKing** them. Yet "read-only" only means **non-mutating to the queue**; a browser can read amounts, emails, addresses, or PII inside payloads.

```text
queue app.orders.created:
    M1: {"orderId":"O-1","customerEmail":"..."}
    M2: {"orderId":"O-2","customerEmail":"..."}

invoice_reader: consume + ACK  -> M1 leaves queue after processing
audit_browser: browse          -> observes M1/M2, no ACK
ops_observer: queueCount=2     -> needs metrics only, should not view body
```

**Recommendation:** Create a dedicated metrics/monitoring role with only `view` via appropriate management RBAC/JMX, and grant `browse` only to staff who genuinely must investigate payloads under an audit workflow. Never grant `browse` to every consumer or operations team by default.

### 5.2. `consume` Has Side Effects

A consumer allowed to receive can:

- Acknowledge/commit messages, removing them from the queue.
- Roll back repeatedly, triggering redelivery/DLQ.
- Prefetch messages into buffers or leave dangling transactions.
- With multiple consumers, alter which worker actually processes jobs.

Therefore, a tool that "just wants to peek at a queue" **must not** create a `MessageConsumer` and call `receive()`; use `QueueBrowser` or management metrics if authorized. In Classic, `read` merges browse and consume, requiring additional controls to separate those capabilities.

### 5.3. Administration Can Be More Dangerous Than Send/Receive

The management plane can allow purging queues, moving messages, deleting durable queues, creating bridges, pausing addresses, or modifying security/users depending on version and role. **Never grant `manage` to an application service** just to check queue depth.

Separate two roles:

- **Observer:** `view`/read-only only on management APIs with RBAC configured.
- **Operator:** only approved mutating commands; never grant blanket permissions without auditing.

In Artemis, `manage` **controls management messages** sent to `activemq.management`. JMX, Jolokia/Web Console, and management messages each have **separate protection mechanisms and role mappings**. Granting `manage` on the management address does not automatically create a "JMX read-only" policy; conversely, an under-protected JMX configuration can allow access bypassing message ACLs.

## 6. Artemis: Read-Only Administration vs. Mutating Administration

### 6.1. `view`/`edit` Take Effect Only When Proper RBAC Is Enabled

Artemis supports `view` for **read** management commands/attributes and `edit` for state-mutating commands. Which operations classify as `view` depends on the `view-permission-method-match-pattern` regex configuration.

**When enabling RBAC over management messages**, set `management-message-rbac=true` inside `<core>` and configure permissions for **both the management address and the `mops` namespace**:

```xml
<!-- Inside existing core -->
<management-message-rbac>true</management-message-rbac>

<!-- Inside existing security-settings -->
<security-setting match="activemq.management">
    <permission type="manage" roles="ops_observer,ops_admin"/>
</security-setting>

<security-setting match="mops.#">
    <permission type="manage" roles="ops_observer,ops_admin"/>
    <permission type="view" roles="ops_observer,ops_admin"/>
    <permission type="edit" roles="ops_admin"/>
</security-setting>
```

This is an **example management policy choice**, **replacing** the minimal `activemq.management` block in Section 4.2 when actively deploying management-message RBAC; never leave two overlapping `<security-setting match="activemq.management">` blocks. Depending on the management client, creating a **reply queue** or sending management messages may require `send`, `consume`, or `createNonDurableQueue`/`createAddress` on the **corresponding resources**. Grant only after verifying the exact management flow, never across the entire broker with wildcards.

**Why does `manage` + `view` still require caution?** If `management-message-rbac=false`, `manage` alone is very broad for management messages; an account given `manage` for "view-only" can invoke mutating operations. `view`/`edit` are not automatically enforced on management messages unless fine-grained RBAC is turned on.

### 6.2. JMX MBeans: Do Not Confuse with Management Messages

Artemis can control JMX via:

1. `management.xml` (authorization for MBean operations), or
2. **RBAC via `security-settings`** using prefix `mops.#` when configuring the special MBeanServer interceptor.

To enable the second mechanism, Artemis documentation requires the JVM property:

```text
-Djavax.management.builder.initial=org.apache.activemq.artemis.core.server.management.ArtemisRbacMBeanServerBuilder
```

When using this builder, the corresponding `authorization` section in `management.xml` **must be removed** to avoid two interceptors conflicting. The `mops.#` example above only applies to JMX when this mechanism is active. **Never enable the JVM property in production and drop `management.xml` without testing both read-only and mutating operations.**

Example RBAC tests:

- `ops_observer` calls a read operation like viewing `messageCount`: **PASS**.
- `ops_observer` calls a mutating operation like `removeMessages`: **DENY**.
- `ops_admin` calls an approved admin command: **PASS**, after verifying the operation will not cause data loss.

**Do not treat a successful Web Console login as proof that all MBean operations are restricted.** Console/Hawtio has its own authn/authz layer; always test the actual endpoint in use.

## 7. FQQN: Restricting Permissions to a Queue Under a Shared Address

When Artemis uses a **MULTICAST address** with two subscription queues, for example:

```xml
<address name="app.orders.events">
    <multicast>
        <queue name="billing.q"/>
        <queue name="analytics.q"/>
    </multicast>
</address>
```

If `consume` is granted only on the **address** `app.orders.events`, roles can receive from queues under that address (depending on how they subscribe). You can restrict down to **fully qualified queue names**:

```xml
<security-setting match="app.orders.events::billing.q">
    <permission type="consume" roles="billing_worker"/>
</security-setting>

<security-setting match="app.orders.events::analytics.q">
    <permission type="consume" roles="analytics_worker"/>
</security-setting>
```

FQQN `address::queue` constrains **consume** permission to the exact queue. Keep two warnings in mind:

1. **Do not use wildcards inside an FQQN** expecting `#`/`*` matching—FQQN security matching targets specific queue names.
2. **You cannot use `send` on an FQQN to stop fan-out of messages sent to the address.** A producer with `send` on `app.orders.events` can publish a message that the broker routes to **both subscription queues**, even without `send` on individual FQQNs. Address-level `send` and FQQN-level `consume` solve **different** problems.

If Analytics payloads are legally/privacy-wise forbidden from reaching Billing, **separate addresses/destinations or filter/transform data before routing**, rather than relying on consumer ACLs to prevent messages from entering every queue.

## 8. ActiveMQ Classic: `read`, `write`, `admin` Differ from Artemis

ActiveMQ **Classic** uses `authorizationPlugin` with three primary permissions:

| Classic | Equivalent Goal | Key Difference |
| --- | --- | --- |
| `read` | Consume **and browse** destination | **Does not separate** `consume` and `browse` like Artemis |
| `write` | Send messages to destination | Does not equate to broker administration |
| `admin` | Allows **dynamic/lazy destination creation** when needed | **Not equivalent** to full JMX/Console privileges; does not map 1:1 to Artemis `manage` |

Classic controls queues/topics via `authorizationEntry` with destination-name wildcards. Never copy `<security-setting>`/`<permission type="consume">` from Artemis into Classic `activemq.xml`; the two XML schemas differ.

### 8.1. XBean XML: ACL for a Pre-Provisioned Queue

Example `conf/activemq.xml`, **`<plugins>` fragment inside an existing broker**; authentication/JAAS is a separate responsibility:

```xml
<plugins>
    <!-- JAAS domain must exist in the broker's login.config -->
    <jaasAuthenticationPlugin configuration="activemq"/>

    <authorizationPlugin>
        <map>
            <authorizationMap>
                <authorizationEntries>
                    <!-- Pre-created business queue -->
                    <authorizationEntry
                        queue="app.orders.created"
                        read="invoice_readers,audit_readers"
                        write="orders_writers"
                        admin="queue_deployers"/>

                    <!-- Advisory: broker/clients need auxiliary topics created -->
                    <authorizationEntry
                        topic="ActiveMQ.Advisory.>"
                        read="broker_admins"
                        write="broker_admins"
                        admin="*"/>

                    <!-- Depending on client, may need advisory rights for temp -->
                    <authorizationEntry
                        topic="ActiveMQ.Advisory.TempQueue"
                        read="reply_clients"
                        write="reply_clients"
                        admin="*"/>
                    <authorizationEntry
                        topic="ActiveMQ.Advisory.TempTopic"
                        read="reply_clients"
                        write="reply_clients"
                        admin="*"/>
                </authorizationEntries>

                <tempDestinationAuthorizationEntry>
                    <tempDestinationAuthorizationEntry
                        read="reply_clients"
                        write="reply_clients"
                        admin="reply_clients"/>
                </tempDestinationAuthorizationEntry>
            </authorizationMap>
        </map>
    </authorizationPlugin>
</plugins>
```

**This is an illustrative ACL config** to merge into existing `<plugins>`; do not create duplicate authentication/authorization plugins. `jaasAuthenticationPlugin configuration="activemq"` requires JAAS domain `activemq` to already be configured (e.g., `PropertiesLoginModule`/LDAP) with valid users and groups; adding this XML alone does not create credentials.

**Common pitfalls:**

- Classic `read` covers both browse **and** consume. The `audit_readers` role above **cannot enforce browse-only**: if an auditor account must browse without ever consuming, use a broker/architecture or monitoring tool with an extra control layer; do not advertise this role as queue-level read-only.
- `admin="queue_deployers"` permits **dynamic destination creation** in the matched namespace, **not** purging/deleting queues via JMX.
- Advisory topics `ActiveMQ.Advisory.>` require appropriate **`admin`** so advisory destinations can be created when clients perform operations. Granting `read/write` to all users on all advisories is **unnecessary and leaks metadata**.
- Temporary destinations have their **own ACL**; without `tempDestinationAuthorizationEntry`, per Classic documentation, read/write/admin on temporary destinations may be overly permissive. Conversely, setting it too tightly can break JMS request/reply and `TemporaryQueue`; assign `reply_clients` per real flow.
- Some Classic clients listen to temp-destination advisories; they **may need** temp advisory read rights or disabling advisory watches on the client. Test with the exact protocol/client instead of opening `read="*"` on all advisories without reason.

### 8.2. Classic: Delete and Admin Privileges Do Not Live in Those Three ACLs

Never assume a user with Classic `admin` can delete production queues or invoke arbitrary JMX MBeans. Delete/purge/stop operations via **JMX, Web Console, or Jolokia** have separate authentication/authorization and network exposure. You must:

- Restrict network access to admin/JMX ports; enable TLS/appropriate authentication.
- Separate human admin roles from CI/CD machines; never reuse `orders_writers`/`invoice_readers`.
- If administering via web/HTTP, verify permission policies and your specific Classic version; do not treat queue `authorizationPlugin` as sufficient to protect JMX endpoints.
- Require approval for dangerous operations: `purgeQueue`, `removeQueue`, ACL changes, bridges/network connectors, broker restarts.

**Specifically:** Never grant `admin="*"` on business queues just to fix a producer sending to an uncreated destination. The right fix is to **pre-provision the queue** and check names, client/session setup, and connection ACLs; grant dynamic creation only to deployment accounts.

## 9. Java 17/Jakarta JMS Lab: Testing Allowed and Denied Operations

To see ACLs genuinely enforced, use an independent program connecting to **Artemis** with different service accounts. The broker is configured per Section 4 with queue `app.orders.created` pre-existing.

### 9.1. Maven Dependencies

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>example.messaging</groupId>
    <artifactId>artemis-security-acl-probe</artifactId>
    <version>1.0.0</version>
    <properties>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>
    <dependencies>
        <dependency>
            <groupId>org.apache.activemq</groupId>
            <artifactId>artemis-jakarta-client</artifactId>
            <version>2.38.0</version>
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
```

Version `2.38.0` is **this example's pin**, not claimed as the latest. The API uses `jakarta.jms`; Classic 5.x commonly uses `javax.jms` and different dependencies. Never mix both namespaces when compiling.

### 9.2. `AuthorizationProbe.java`

Create `src/main/java/example/messaging/AuthorizationProbe.java`:

```java
package example.messaging;

import java.util.Enumeration;
import java.util.UUID;

import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.JMSRuntimeException;
import jakarta.jms.JMSSecurityRuntimeException;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.QueueBrowser;
import jakarta.jms.TextMessage;

import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class AuthorizationProbe {
    private static final String DESTINATION = "app.orders.created";

    private AuthorizationProbe() {}

    public static void main(String[] args) {
        if (args.length != 1 ||
                !(args[0].equals("send")
                || args[0].equals("receive")
                || args[0].equals("browse"))) {
            throw new IllegalArgumentException(
                    "Usage: AuthorizationProbe send|receive|browse");
        }

        String action = args[0];
        String url = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://127.0.0.1:61616");
        String user = requiredEnv("BROKER_USER");
        String password = requiredEnv("BROKER_PASSWORD");

        ConnectionFactory factory = new ActiveMQConnectionFactory(url);
        int mode = action.equals("browse")
                ? JMSContext.AUTO_ACKNOWLEDGE
                : JMSContext.SESSION_TRANSACTED;

        try (JMSContext context =
                factory.createContext(user, password, mode)) {

            // createQueue(String) creates a JMS handle. It does NOT prove
            // the physical queue was created or the user has create rights.
            Queue queue = context.createQueue(DESTINATION);

            switch (action) {
                case "send" -> {
                    String testId = UUID.randomUUID().toString();
                    TextMessage message = context.createTextMessage(
                            "ACL-PROBE eventId=" + testId);
                    message.setStringProperty("eventId", testId);
                    context.createProducer()
                            .setDeliveryMode(DeliveryMode.PERSISTENT)
                            .send(queue, message);
                    context.commit();
                    System.out.println("SEND PASS eventId=" + testId);
                }

                case "receive" -> {
                    try (JMSConsumer consumer =
                            context.createConsumer(queue)) {
                        Message received = consumer.receive(2000);
                        if (received == null) {
                            System.out.println(
                                    "RECEIVE AUTHENTICATED, queue empty");
                        } else {
                            System.out.println("RECEIVE messageId="
                                    + received.getJMSMessageID());
                            // Lab message; ACK via JMS commit.
                            context.commit();
                            System.out.println("RECEIVE COMMIT PASS");
                        }
                    }
                }

                case "browse" -> {
                    try (QueueBrowser browser = context.createBrowser(queue)) {
                        Enumeration<?> messages = browser.getEnumeration();
                        int count = 0;
                        while (messages.hasMoreElements() && count < 3) {
                            Object item = messages.nextElement();
                            Message m = (Message) item;
                            System.out.println("BROWSE id="
                                    + m.getJMSMessageID());
                            count++;
                        }
                        System.out.println("BROWSE PASS samples=" + count);
                        // Browser does not ACK/remove messages.
                    }
                }

                default -> throw new IllegalStateException("Unexpected");
            }

        } catch (JMSSecurityRuntimeException denied) {
            System.err.println("ACL DENY: " + denied.getMessage());
            System.exit(4);
        } catch (JMSRuntimeException transportOrProviderError) {
            System.err.println(
                    "JMS ERROR: " + transportOrProviderError.getMessage());
            System.exit(5);
        }
    }

    private static String requiredEnv(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                    "Missing environment variable: " + key);
        }
        return value;
    }
}
```

**Explanation of test behavior:**

- Users/roles are switched via `BROKER_USER`/`BROKER_PASSWORD` on **each run**; never hardcode credentials in code or command-line history.
- `createQueue("app.orders.created")` obtains a **JMS Queue object**; it is not a physical provisioning operation to test `createDurableQueue`. To test create/delete, use the management or Core API with the corresponding role.
- `send` and `receive` use a transacted `JMSContext` to send/ACK at explicit boundaries; exceptions may be thrown when creating the consumer/browser, on send, or on commit depending on provider.
- `browse` prints only **`JMSMessageID`**, not payloads, to minimize PII exposure. A browser may not return a consistent snapshot while other producers/consumers are active.
- `JMSSecurityRuntimeException` is the expected denial signal; however, a broker/provider can wrap permission errors in another `JMSRuntimeException`. **Always cross-check broker audits/logs** to distinguish denial from connection timeout, wrong destination, or offline broker.
- Use a **lab-only queue**: `receive` will ACK and remove a real message. Never run this tool on a production queue just to test ACLs.

### 9.3. Commands and Test Matrix

Before each command, set environment variables with credentials for the target role, then run:

```bash
mvn -q compile exec:java -Dexec.mainClass=example.messaging.AuthorizationProbe -Dexec.args=send
mvn -q compile exec:java -Dexec.mainClass=example.messaging.AuthorizationProbe -Dexec.args=receive
mvn -q compile exec:java -Dexec.mainClass=example.messaging.AuthorizationProbe -Dexec.args=browse
```

Run **the appropriate command per case**—you do not need to run all three sequentially with the same account. Account/role setup to test:

| Account / Role | `send` | `receive` | `browse` | Expected Outcome |
| --- | :---: | :---: | :---: | --- |
| `svc_order_producer` / `orders_writer` | **PASS** | **DENY** | **DENY** | Producer only |
| `svc_invoice_consumer` / `invoice_reader` | **DENY** | **PASS** | **DENY** | Worker only |
| `svc_audit_review` / `audit_browser` | **DENY** | **DENY** | **PASS** | Queue browser only |
| `svc_queue_deployment` / `queue_deployer` | **DENY** | **DENY** | **DENY** | Destination provisioning only |
| Wrong password or non-existent user | **DENY AUTHN** | **DENY AUTHN** | **DENY AUTHN** | Cannot enter broker |

**To verify `receive` PASS**: have the producer send a lab message first. When the queue is empty, `receive()` returning `null` is normal and **does not prove full data reception**; "consumer created successfully" with no broker ACL denial is still meaningful, but confirm with a real delivery.

**To verify `browse` PASS**: send a message first, run the browser, confirm the message remains in the queue after browsing, and confirm it disappears only after an authorized consumer ACKs it.

### 9.4. Testing Create and Delete Permissions: Do Not Confuse with `JMSContext.createQueue`

On a **dedicated lab broker**, test using the **Artemis management API or Core `ClientSession.createQueue(QueueConfiguration)` / `deleteQueue`** (depending on version) instead of JMS `createQueue(String)`:

| Scenario | Required Outcome |
| --- | --- |
| `orders_writer` tries to create an auxiliary durable queue | **DENY** |
| `invoice_reader` tries to delete an auxiliary durable queue | **DENY** |
| `queue_deployer` creates a durable queue **within granted scope** | **PASS** |
| `queue_deployer` deletes that queue | **DENY** |
| `queue_cleanup` deletes an **already-empty lab queue** | **PASS** |
| `queue_cleanup` creates a new queue | **DENY** |
| `ops_observer` calls read-only management operation | **PASS** if appropriate RBAC is enabled |
| `ops_observer` calls mutating management operation | **DENY** |
| `ops_admin` calls an approved operation | **PASS**, fully audited |

**Never test deletion on `app.orders.created` if it holds real data or live listeners.** Create a dedicated address/queue for lifecycle tests with **an identically structured `security-setting`** for the test name. Queue cleanup runbooks must require ingress stopped and backlog at 0, with operator identity verified and changes logged.

## 10. Negative Testing and Operating ACLs Without Disrupting JMS

### 10.1. Policy Rollout Sequence at Deployment

1. **Inventory existing identities:** producers, consumers, auditors, bridges, console, DLQ/retry services, CI provisioners, monitoring, and automation.
2. **Map actual destinations:** Which queues/topics are sent/received? Are there FQQN subscriptions, temporary reply-to queues, virtual destinations, or dynamic bridges?
3. **Create narrow roles:** Roles **by function**, never one shared `admin` role.
4. **Pre-provision queues:** Avoid granting create permissions to clients just because startup relies on auto-create.
5. **Run positive/negative tests:** Both `SEND PASS`/`CONSUME PASS` and `SEND DENY`/`CONSUME DENY`; test browse separately.
6. **Test failover/reconnect:** Do credentials/roles remain valid after reconnect? How does auth cache expire? Does the client retry endlessly on denial?
7. **Test rollback/DLQ:** Does the worker consume from the source queue and does the broker **internally** route failed messages to the DLQ properly? A DLQ replay service is a separate principal—grant `consume` on DLQ + `send` on source within an approved scope.
8. **Canary rollout:** Watch auth failures, denied operations, queue depth, ACK throughput, redelivery/DLQ, and latency shifts; keep a policy revert plan ready in case a business flow is accidentally blocked.

**Warning:** An ACL error is typically a configuration fault **that rapid retries cannot fix**. A denied producer retrying every 10 ms can flood logs and increase load; a consumer unable to create a Session/MessageConsumer can leave a Spring container stuck in a recovery loop forever. Distinguish `authentication failure`, `authorization denied`, and transient network errors to alert/stop properly.

### 10.2. Spring JMS: Permissions and Recovery Behavior

For example, `@JmsListener(destination = "app.orders.created")` uses the credentials of the **ConnectionFactory** configured in the application. If the principal only has `send`:

- The container may connect successfully (authentication PASS) yet **fail to create the consumer** (authorization DENY).
- The Spring container may continue recovery/retries, logging messages such as "could not refresh JMS Connection" or broker security errors depending on version/mechanism.
- Increasing `concurrency` or `receiveTimeout` **will not fix** missing consume permission.
- Use a separate principal for the `JmsTemplate` producer if needed; **do not** grant both `send` and `consume` just to conveniently reuse one application-wide ConnectionFactory.

An application needing to both send event A and consume queue B can use two independent principals/ConnectionFactories along service boundaries. If forced to share one identity, grant only **`send` for A** and **`consume` for B**, never wildcards across all namespaces.

### 10.3. Special Resources to Audit

| Resource | Risk | Specific Check |
| --- | --- | --- |
| **DLQ** | Any consumer can read failed payloads potentially containing PII | Grant `browse`/`consume` only to ops/replay service; control requeuing |
| **TemporaryQueue / ReplyTo** | One account may view/access replies of another workload | Control temp create/delete/read per client, advisories, and provider |
| **Multicast topics** | A single message sent to an address fans out to multiple queues | Authorize `send` on address, `consume` on FQQN |
| **Classic `Advisory.>`** | Exposes destination names and consumer/producer info | Separate advisory admin from data read/write; avoid data wildcards |
| **Bridge/cluster users** | Principal can route data across brokers/namespaces | Dedicated account with only required source/target permissions |
| **Management port** | Can purge queues, edit roles, or shut down broker | Network ACLs, TLS, authentication, management RBAC |
| **Wildcards `#`/`>`** | Send/read rights spill beyond intended namespace | Inspect specificity, precedence, negative cases |
| **Shared credentials** | Cannot trace who deleted or ACKed | Individual identities and audit logs without secrets |

## 11. Auditing: How to Prove "Least Privilege" Is Correct

Looking at XML and saying "writer only has send" is not enough. You need operational evidence:

- **Effective ACL snapshot** by resource, role, and user at release time, including the most specific matching wildcard rules.
- **Negative test report:** writer denied consume/browse/create/delete/manage; reader denied send/create/delete/manage; auditor denied consume.
- **Authentication logs and authorization denials** on the broker, containing no plaintext passwords.
- **Administrative activity audit:** which user created/deleted a destination, when, on which broker, under which change request. Artemis has audit logger options; enable as required and protect logs.
- **Post-rotation/revocation permission checks:** authorization cache, active connections, re-authentication, and impact on consumer failover.
- **Data exposure checks:** browse can inspect payloads; read-only tokens must not invoke HTTP management move/purge; staging/production use separate credentials.
- **Upgrade checkpoints:** security behavior can shift across patches; track security advisories and re-run the test matrix after broker/client upgrades.

**Incident detection metrics:** `authentication_failures_total`, `authorization_denied_total` by action/resource, expiring credential count, `queue_depth`, `ACK/s`, and `redelivery`. If producers are denied sends, incoming queue traffic may **drop**, making dashboards look "queue healthy" while data is actually blocked at the source—monitor producer errors in parallel.

## 12. Anti-Patterns and Fixes

| Anti-Pattern | Consequence | Replacement |
| --- | --- | --- |
| All microservices share an `admin` credential | Compromising one service impacts the whole broker | Service accounts + role strictly scoped to function |
| Reader gets `send`, `consume`, and `deleteQueue` | Can alter/wipe data unintentionally | Permission matrix separating write/consume/lifecycle |
| Auditor uses `MessageConsumer.receive()` to "peek" | Can ACK and lose business messages | Dedicated Artemis `browse`, Console read-only RBAC |
| Assuming Classic `read` is browse-only | Classic `read` also allows consume | Additional controls at tooling/architecture level |
| Assuming Classic `admin` equals full JMX | Confuses dynamic destination creation with management | Protect management APIs separately |
| Granting only `send` while relying on unchecked auto-create | Resources spawned outside expected topology/ACLs | Pre-provision + disable namespace auto-create |
| Setting one broad wildcard, forgetting exact-match overrides | A queue gets too many or too few permissions | Audit effective rules; negative tests |
| Setting `send` on FQQN to stop fan-out | Sending to the address still routes to all queues | Split addresses by data and consumer scope |
| Creating a "monitor" role with `manage` without fine-grained RBAC | Monitor can invoke mutating commands | Proper view-only JMX config or enable `management-message-rbac` |
| Granting `browse` to every operator | Payloads/PII exposed | Read-only metrics and access logs; approved browse |
| Granting delete to CI/CD producers | Buggy deploy script can delete a queue with backlog | Separate provisioner/cleanup, approvals, and draining |
| Skipping denied-operation tests | Broken ACLs surface only in production | Negative tests in pipeline/canary |
| Enabling only TLS without authn/authz | Encrypted traffic, yet principals hold excessive permissions | TLS + authn + RBAC + secrets management |

## 13. Exercises with Acceptance Criteria

### Exercise A — Write a Narrow Permission Matrix

A system has `catalog-publisher` sending `ProductChanged`, `search-indexer` consuming, `support-dashboard` needing only message counts, and `support-investigator` needing to browse payloads on tickets.

**Task:** Define four separate roles, specify who needs `send`/`consume`/`browse`/`view`, and identify which permissions must **not** be given to the dashboard.

*Guided answer:* Producer only `send`, indexer only `consume`, dashboard only appropriate management `view`, investigator only approved `browse`; none need routine queue create/delete.

### Exercise B — Artemis Positive/Negative Tests

Using the Section 4 config and Java `AuthorizationProbe`, test `send`/`receive`/`browse` with the writer, reader, and auditor accounts.

**Task:** Build a 3×3 matrix and verify exactly three PASS cells and six DENY cells. Cross-check broker logs to separate authn/authz/transport.

*Guided answer:* Writer PASS send, reader PASS receive, auditor PASS browse; every other combination DENY. Seed dedicated lab messages for receive/browse so empty queues are not confused with denials.

### Exercise C — Checking Exact Match and Inheritance

`security-setting match="app.orders.#"` grants `send` and `consume`; `match="app.orders.created"` is added specifying only `send`.

**Question:** Can the consumer role still consume from `app.orders.created`? Why?

*Guided answer:* No, if the most specific rule omits `consume`; Artemis does not inherit permissions from less specific wildcard rules.

### Exercise D — Create and Delete Permissions

`queue_deployer` needs to create new queues, `queue_cleanup` needs to delete drained lab queues. Producers only send.

**Task:** Choose the right `createAddress`, `createDurableQueue`, `deleteDurableQueue`, `deleteAddress` permissions per resource, and explain why `JMSContext.createQueue(String)` does not test physical creation rights.

*Guided answer:* Two separate lifecycle permission sets; Java `createQueue` creates a JMS handle, whereas testing provisioning requires calling management/Core create/delete APIs on a lab broker with the right role.

### Exercise E — Securing a Multicast Flow

`app.orders.events` has two queues: `billing.q` and `analytics.q`. Producers may send to the address, while Billing may only consume `billing.q`.

**Task:** Write the FQQN ACL for consume, and explain why address-level `send` by the producer can still put messages into both queues.

*Guided answer:* `match="app.orders.events::billing.q"` grants `consume` to Billing. Multicast routing on the address still fans out; to isolate data scopes, separate addresses/payloads.

### Exercise F — Read-Only Administration

A staff member needs to check queue depth via Console/JMX without being able to purge queues.

**Task:** Why can't you simply grant Artemis `manage` on `activemq.management` and treat it as read-only? Describe the two `view/edit` mechanisms and how to verify mutating commands are denied.

*Guided answer:* `manage` authorizes sending management messages; fine-grained RBAC must be enabled for that channel, or JMX must be protected via `management.xml`/MBeanServer RBAC. Test read operations PASS and `purge`/`removeMessages` DENY in a lab without real data.

### Exercise G — Classic vs. Artemis

Migrating from Classic to Artemis. Classic config: `read="auditors"`, `write="producers"`, `admin="deployers"`.

**Task:** Provide the minimal mapping to Artemis and point out one permission that **cannot be separated** in Classic destination ACLs.

*Guided answer:* Classic `write` corresponds roughly to Artemis `send`; Classic `read` combines both `consume` and `browse`, which Artemis separates; Classic `admin` is mainly dynamic creation, whereas Artemis has distinct address/queue create/delete rights; do not auto-map it to broker `manage`.

### Exercise H — Responding When ACLs Block an Application

After an ACL upgrade, a Spring `@JmsListener` loops in recovery, `ConsumerCount=0`, and the queue grows. An engineer suggests increasing `receiveTimeout`.

**Task:** In what order should you investigate? Why will increasing the timeout not solve the problem?

*Guided answer:* Check identity and roles, destination/ACL match, authz-denied logs, ConnectionFactory credentials, pre-provisioned queues, and then network/transport; timeout does not grant `consume` permission.

## 14. References

1. Apache ActiveMQ Artemis — [Authentication & Authorization](https://artemis.apache.org/components/artemis/documentation/latest/security.html): address-based RBAC, `send`/`consume`/`browse`, lifecycle permissions, FQQNs, precedence, `manage`, and `view`/`edit`.
2. Apache ActiveMQ Artemis — [Address Settings](https://artemis.apache.org/components/artemis/documentation/latest/address-settings.html): `auto-create-addresses`, `auto-create-queues`, `auto-delete-*`, and client/protocol semantics.
3. Apache ActiveMQ Artemis — [Management](https://artemis.apache.org/components/artemis/documentation/latest/management.html): management messages, `management-message-rbac`, `mops.#`, and JMX RBAC.
4. Apache ActiveMQ Artemis — [Address Model](https://artemis.apache.org/components/artemis/documentation/latest/address-model.html): ANYCAST, MULTICAST, and fully qualified queue names.
5. Apache ActiveMQ Classic — [Security](https://activemq.apache.org/components/classic/documentation/security): authentication plugins, `authorizationEntry`, `read/write/admin`, advisory, and temporary destination ACLs.
6. Apache ActiveMQ Classic — [JMX](https://activemq.apache.org/components/classic/documentation/jmx): operations and administrative surfaces requiring separate protection.
7. Jakarta Messaging — [JMSContext API 3.1](https://jakarta.ee/specifications/messaging/3.1/apidocs/jakarta.messaging/jakarta/jms/jmscontext): `createProducer`, `createConsumer`, `createBrowser`, and local JMS transactions.
8. Jakarta Messaging — [QueueBrowser API](https://jakarta.ee/specifications/platform/11/apidocs/jakarta/jms/queuebrowser): non-destructive browsing and enumeration consistency limits.
9. Apache ActiveMQ Artemis — [Latest Security Advisories](https://artemis.apache.org/components/artemis/documentation/latest/security.html) and [Classic Security Advisories](https://activemq.apache.org/components/classic/security): review patches before exposing broker/management endpoints.

> **Remember:** Least privilege is a four-dimensional matrix: **identity × action × destination × lifecycle**. In Artemis, separate `send`, `consume`, `browse`, address/queue create/delete rights, and `manage`/`view`/`edit`; in Classic, recognize that `read/write/admin` do not match every Artemis permission. Pre-provision destinations whenever possible, lock down unnecessary auto-create, protect management APIs separately, and **prove via positive/negative tests** that each principal can only perform its granted tasks.
