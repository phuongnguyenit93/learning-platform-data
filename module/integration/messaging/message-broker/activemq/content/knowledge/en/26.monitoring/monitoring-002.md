# Artemis Management Console, CLI, JMX, and Management API

> **Chapter:** Monitoring  
> **Scope:** Apache ActiveMQ **Artemis** (configuration files `broker.xml`, `bootstrap.xml`, and `management.xml`). This guide covers **four ways to observe and manage the broker**: Web Console (Hawtio), the `artemis` CLI tool, JMX/Jolokia, and the management message API. Examples favor **read-only** usage, include concrete Java code, and explain how to protect access permissions. This is not the ActiveMQ Classic management interface.

## 1. One management model, multiple access paths

When `orders.incoming` accumulates 10,000 messages, an operator needs to know whether the queue still has consumers, how many messages are currently delivering, whether the broker is paging, and whether a restart is needed. Artemis provides **one set of managed resources** (broker, address, queue, connection, session, consumer, bridge, etc.) with multiple clients to access them.

```mermaid
flowchart LR
    U["Browser Operator"] --> W["Artemis Console\nHawtio"]
    W --> J["Jolokia HTTP\nJMX bridge"]
    A["CLI artemis"] --> S["Broker management\nCore protocol"]
    D["Java/JConsole"] --> X["JMX MBeanServer"]
    P["Java Core client"] --> M["Messages to\nactivemq.management"]
    J --> X
    X --> B["Artemis\nManagement Controls"]
    S --> B
    M --> B
    B --> Q["QueueControl\nAddressControl\nActiveMQServerControl"]
```

| Channel | Access point | Primary purpose | Risks to control |
| --- | --- | --- | --- |
| **Console** | `http://localhost:8161/console` in default configuration | Explore topology, inspect queues/consumers, browse messages, controlled operations | Has `Purge`/`Delete`/`Move` buttons; requires RBAC and audit |
| **CLI** | `<instance>/bin/artemis`; shell or one-off commands | Quick investigation, `queue stat`, health checks, queue/address management | Some commands mutate state; avoid secrets in process arguments |
| **JMX** | MBeans in the JVM; remote JMX when **explicitly enabled** | Read attributes, invoke operations, integrate Java tools | Remote JMX/RMI has a large attack surface if exposed publicly |
| **Jolokia HTTP** | `/console/jolokia` | Read/invoke JMX over HTTP/JSON; used by the Console itself | Must secure HTTP(S), credentials, CORS/Origin, and RBAC |
| **Management message API** | Address `activemq.management` over CORE/JMS | Automation within the messaging network without JMX RMI | `manage` permission; destructive commands are also management operations |

**Separate two concepts:** the *management API* consists of the **operations/attributes on resources**. The *management transport* is JMX, Jolokia, CORE/JMS messages, CLI, or Console. The CLI does not cover every operation; for complex automation, use JSON-returning APIs or Micrometer metrics rather than parsing CLI table output.

## 2. Understand resources before reading metrics

Artemis has **addresses** that route to one or more **queues**. Queue metrics should not be arbitrarily added to or subtracted from address metrics; a multicast message can be routed to multiple subscription queues.

| Resource/interface | Useful attributes or operations | Question it answers |
| --- | --- | --- |
| `ActiveMQServerControl` | `getVersion`, `isActive`, `getQueueNames`, `listConnectionIDs`, `listQueues` | Is the broker active? What queues/connections exist? |
| `AddressControl` | `getQueueNames`, `getAddressSize`, pause/block address | Which queues receive messages from this address? Does the address have memory pressure? |
| `QueueControl` | `getMessageCount`, `getConsumerCount`, `getDeliveringCount`, `getMessagesAdded`, `getMessagesAcknowledged` | How many messages are queued, are consumers attached, and is progress happening? |
| `QueueControl` (mutating operations) | `pause`, `resume`, `removeMessages`, `moveMessages` | Intentionally stop delivery, delete, or move messages |
| Connections/sessions | `listConnections`, `listSessions`, `listConsumers` | Which client/protocol is holding resources? |

**Data must be interpreted at the same point in time:**

- `MessageCount`: snapshot of the number of messages in the queue as managed by Artemis, **not** the count of failed business events. It can change between two calls.
- `DeliveringCount`: number of messages **currently being delivered** to consumers whose acknowledgment has not yet completed.
- `ConsumerCount`: number of consumers **currently attached to the queue**; 0 does not prove the broker is broken (workers may be intentionally stopped).
- `MessagesAdded` / `MessagesAcknowledged`: counters scoped to the queue/broker lifecycle; take the **delta between two reads** to calculate rate instead of treating absolute values as messages/second.
- `ScheduledCount`, `MessagesExpired`, `MessagesKilled`: help distinguish scheduled messages, expired messages, and messages moved due to processing failure.

For example, with `MessageCount=10.000` and `ConsumerCount=0`: this is usually a backlog with no running workers; do not rush to `Purge`. With `ConsumerCount=5` while `DeliveringCount` is stuck and `MessagesAcknowledged` is not rising, inspect hung workers/transactions, downstream dependencies, and redelivery.

## 3. Artemis Management Console: observe before acting

### 3.1. Access paths and related configuration

An Artemis instance typically exposes:

```text
Console: http://localhost:8161/console
Jolokia: http://localhost:8161/console/jolokia
Core:    tcp://localhost:61616
```

These are **example default addresses** for an Artemis-created instance and do not apply if an operator changed `bootstrap.xml`, network bindings, or port offsets. Check startup logs for messages like:

```text
AMQ241002: Artemis Jolokia REST API available at ...
AMQ241004: Artemis Console available at ...
```

The Console uses **Jolokia → JMX**. In `etc/bootstrap.xml`, the web binding determines the port/HTTP(S), while `etc/jolokia-access.xml` controls Jolokia/CORS access. `etc/management.xml` governs JMX options, including RBAC or remote JMX connectors.

**By default, allow access only from localhost/VPN/bastion.** Never expose port 8161 to the Internet just to view queues. If a TLS reverse proxy terminates HTTPS and forwards internal HTTP, check Origin/CORS settings; “able to log in, but blank UI” is often caused by Jolokia rejecting the request due to Origin/scheme, not necessarily a CORE broker failure.

### 3.2. Workflow for investigating a queue in the Console

1. Log in using an observer account with appropriate **read permissions**.
2. Go to **Artemis → Queues**, find `orders.incoming`; confirm **Address**, **Routing Type**, and **Queue Name**.
3. Read `Message Count`, `Consumer Count`, `Delivering Count`, `Messages Added/Acked`; record the timestamp and broker/node being observed.
4. Use **Browse** to inspect a few messages/headers/properties when needed. Browse **does not ACK**, though bodies may contain sensitive data and a single browse page does not prove the whole queue is healthy.
5. Check **Connections/Consumers** to identify worker client ID, protocol, user, and remote address.
6. Check **Addresses** (address size, page count) and broker state before concluding whether the bottleneck is consumers, routing, or disk.
7. When changes are required, file an operation/audit ticket, scope by message ID or selector, and require a second confirmation step.

Console actions **are not equivalent**:

| Action | Impact | Safety level |
| --- | --- | --- |
| **Browse** | Only views messages sitting in the queue | Read-only with respect to ACKs; still requires data access authorization |
| **Pause/Resume** | Pauses/resumes dispatch depending on resource | Operational impact |
| **Move** | Removes messages from source queue and adds them to destination queue | Mutates state; verify selector and target queue |
| **Copy** | Adds a copy to target queue while keeping source messages | Risk of double-processing |
| **Purge** | Deletes all messages in the queue | **Destructive**, cannot be undone automatically |
| **Delete Queue** | Deletes the queue resource; its data may be lost | **Destructive**, requires dedicated procedure |

Exact features vary by version/role; **never practice Purge or Delete on a production queue** just to test whether the Console works.

## 4. CLI: `artemis shell`, `queue stat`, node checks

The CLI should be invoked from the **broker instance** or an Artemis installation compatible with the target broker. On Linux:

```bash
ARTEMIS_INSTANCE=/srv/artemis/instance-a

"$ARTEMIS_INSTANCE/bin/artemis" help
"$ARTEMIS_INSTANCE/bin/artemis" help queue
"$ARTEMIS_INSTANCE/bin/artemis" help queue stat
"$ARTEMIS_INSTANCE/bin/artemis" help check

# Management shell; enter connection URL/credentials via prompt if needed.
"$ARTEMIS_INSTANCE/bin/artemis" shell
```

Inside the interactive shell:

```text
Apache Artemis > connect
Apache Artemis > queue stat
Apache Artemis > help queue
Apache Artemis > disconnect
```

`queue stat` can return a table with columns such as:

```text
NAME   ADDRESS   CONSUMER_COUNT   MESSAGE_COUNT   MESSAGES_ADDED
       DELIVERING_COUNT   MESSAGES_ACKED   SCHEDULED_COUNT   ROUTING_TYPE
```

**Run the actual command on your instance to verify exact syntax.** Flags `--url`, `--user`, and `--password` are supported on commands connecting to the broker, but passing passwords directly on the command line can expose them in process lists/shell history. The shell may retain connections/credentials for subsequent commands; use only on a secured administrative host.

On Windows:

```powershell
$instance = 'C:\brokers\artemis-a'
& "$instance\bin\artemis.cmd" help queue
& "$instance\bin\artemis.cmd" shell
```

### 4.1. `queue stat` differs from `check`

`queue stat` is suitable for viewing a **state snapshot across many queues**, not as the sole health check command. The CLI also includes the `check` command group (see `help check` on your running version) to verify conditions such as connectivity or node/queue status.

| Question | Appropriate CLI command | Follow-up during investigation |
| --- | --- | --- |
| Is the broker accepting management connections? | `connect`, `check` group | Console, transport logs |
| Which queue has a high backlog? | `queue stat` | QueueControl/JMX sampled over time |
| Does a queue have no consumers? | `queue stat`, queue detail | `listConsumers` via management API |
| Need to list/modify queue config | `help queue`, appropriate subcommand | Confirm operation does not delete data |
| Need to know if the journal is corrupted while broker is down | `data print`, `data recover` (offline) | **Never run offline data tools on a live broker** |

**The CLI is an operator tool**, and its tabular output is not a stable machine-readable schema. For long-term dashboards, use a metrics plugin or JSON-returning management API rather than parsing `queue stat` output with regex.

## 5. JMX: reading MBeans directly in the JVM

Artemis management resources are exposed as MBeans under the default domain `org.apache.activemq.artemis`. For an anycast queue `orders.incoming` on an address of the same name, an ObjectName typically looks like:

```text
org.apache.activemq.artemis:
  broker=<brokerName>,
  component=addresses,
  address="orders.incoming",
  subcomponent=queues,
  routing-type="anycast",
  queue="orders.incoming"
```

Write it on **a single line** when querying; `brokerName` must come from the actual broker. Artemis uses `ObjectNameBuilder` to construct exact names based on config/version. Do not hardcode “0.0.0.0” as the broker name across all environments simply because it appears in documentation examples.

### 5.1. Remote JMX is **closed by default**

In-JVM JMX management is usually enabled, but the **remote JMX connector is not enabled by default**. One way to configure it in `etc/management.xml`:

```xml
<!-- Snippet inside <management-context ...> of management.xml -->
<connector
    connector-host="127.0.0.1"
    connector-port="1099"
    rmi-registry-port="1098"
    secured="false"/>
```

This snippet is **only for lab/local use or an SSH tunnel**, not a public production configuration. For remote network access, enforce SSL, authentication, authorization, and firewall rules per your runbook, and handle both RMI registry and RMI server ports to avoid hanging connections on random ports.

- Remote JMX uses **JMX/RMI**, not CORE port 61616 and not Console port 8161.
- The broker can enforce RBAC via `management.xml` or via `view/edit` rules in `broker.xml` with `ArtemisRbacMBeanServerBuilder`; do not stack both interception mechanisms simultaneously.
- Local `JConsole` attaches to the JVM typically do not carry credentials matching Artemis RBAC and may be rejected. Do not disable authorization just to “make JConsole work”.

### 5.2. Java 17: reading `MessageCount` and `ConsumerCount` via JMX

This example uses the **standard JDK**, requiring no Artemis dependencies for this class. It assumes secure remote JMX is enabled at `127.0.0.1:1099` and a user has permission to view the queue.

```java
import java.util.Hashtable;
import java.util.Set;

import javax.management.MBeanServerConnection;
import javax.management.ObjectName;
import javax.management.remote.JMXConnector;
import javax.management.remote.JMXConnectorFactory;
import javax.management.remote.JMXServiceURL;

public final class ArtemisQueueJmxRead {
    public static void main(String[] args) throws Exception {
        String url = "service:jmx:rmi:///jndi/rmi://"
                + "127.0.0.1:1099/jmxrmi";

        String[] credentials = {
                required("JMX_USER"),
                required("JMX_PASSWORD")
        };
        Hashtable<String, Object> env = new Hashtable<>();
        env.put(JMXConnector.CREDENTIALS, credentials);

        try (JMXConnector connector = JMXConnectorFactory.connect(
                new JMXServiceURL(url), env)) {

            MBeanServerConnection mbsc =
                    connector.getMBeanServerConnection();

            // Query by resource path instead of guessing brokerName.
            ObjectName pattern = new ObjectName(
                    "org.apache.activemq.artemis:"
                    + "component=addresses,"
                    + "address=\"orders.incoming\","
                    + "subcomponent=queues,"
                    + "queue=\"orders.incoming\",*");

            Set<ObjectName> matches = mbsc.queryNames(pattern, null);
            if (matches.size() != 1) {
                throw new IllegalStateException(
                        "Expected one queue MBean, got " + matches);
            }

            ObjectName queue = matches.iterator().next();
            long count = ((Number) mbsc.getAttribute(
                    queue, "MessageCount")).longValue();
            int consumers = ((Number) mbsc.getAttribute(
                    queue, "ConsumerCount")).intValue();
            int delivering = ((Number) mbsc.getAttribute(
                    queue, "DeliveringCount")).intValue();

            System.out.printf(
                    "queue=%s pending=%d consumers=%d delivering=%d%n",
                    queue, count, consumers, delivering);
        }
    }

    private static String required(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing env " + name);
        }
        return value;
    }
}
```

The `ObjectName` in the example uses the `,*` pattern to ignore broker name/routing type; run this only when you are sure **two brokers/queue MBeans matching the same pattern** do not exist on the same MBeanServer. On systems managing multiple brokers, filter additionally by broker name/routing type and verify exactly one match.

**This is read-only code**: `getAttribute` does not ACK messages. If you invoke `invoke("removeMessages",...)`, you have crossed from monitoring into **data mutation**, requiring edit permissions and an approval process.

## 6. Jolokia HTTP: JMX as JSON

Jolokia is deployed alongside the Console in many Artemis builds. Example endpoint:

```text
http://localhost:8161/console/jolokia
```

**Do not confuse this with a standalone business REST API.** HTTP requests containing `type=read`, `mbean`, and `attribute` are translated by Jolokia into JMX queries; responses include `status`, `value`, and `timestamp`.

Read-only example checking if the broker is active, assuming the lab broker MBean is named `broker="0.0.0.0"` (verify the real name before running):

```bash
curl --silent --show-error \
  --user monitor-user \
  -H 'Origin: http://localhost' \
  -H 'Content-Type: application/json' \
  --data '{"type":"read","mbean":"org.apache.activemq.artemis:broker=\"0.0.0.0\"","attribute":"Active"}' \
  http://localhost:8161/console/jolokia
```

`curl --user monitor-user` avoids hardcoding the password in the command; it prompts interactively. In production, use internal TLS/HTTPS and secret management, and never print credentials or payloads to logs. `Origin` must be allowed by Jolokia in `etc/jolokia-access.xml`; adding wildcard CORS to “fix a blank UI” weakens security.

A valid response might look like:

```json
{
  "request": {
    "type": "read",
    "mbean": "org.apache.activemq.artemis:broker=\"0.0.0.0\"",
    "attribute": "Active"
  },
  "value": true,
  "status": 200
}
```

**Check two error layers**: the HTTP status may succeed while Jolokia's JSON `status` reports an operation error; furthermore, a user may be able to log into the Console yet lack `view` permission on an MBean. Do not infer from port 8161 being open that all management operations are authorized.

### 6.1. When to use Jolokia instead of JMX/RMI?

- When you need HTTP/JSON for easy integration with internal tooling through a reverse proxy with HTTPS, CORS policy, and controlled identity.
- When you want to read a few attributes periodically before a metrics backend is set up.
- When investigating a broker from a network segment unsuitable for JMX/RMI.

**Do not poll large message bodies via Jolokia every second.** Use a metrics plugin for long-term metric collection to avoid CPU pressure, serialization overhead, and data exposure from queue browsing.

## 7. Management message API: managing via Artemis CORE

Artemis allows sending **management request messages** to a special address (by default):

```xml
<!-- Snippet inside the core section of broker.xml -->
<management-address>activemq.management</management-address>

<security-settings>
    <security-setting match="activemq.management">
        <permission type="manage" roles="ops-admin"/>
    </security-setting>
</security-settings>
```

This is a **snippet** that must be merged into existing `<security-settings>` rather than creating duplicate elements. Users in `ops-admin` must be created and assigned roles via authentication/authorization; the snippet only grants `manage` on the management address and is not a complete security configuration for all destinations.

Management request/reply flow:

```mermaid
sequenceDiagram
    participant A as Java Core Admin Client
    participant M as activemq.management
    participant B as Artemis Broker
    A->>M: ClientMessage\nresource=queue.orders.incoming\nattribute=messageCount
    M->>B: Dispatch management request
    B-->>A: Management reply\nresult or operation error
```

`ManagementHelper` populates Artemis-specific properties specifying the **resource name**, **attribute/operation**, and **arguments**. Do not assume it is a regular JMS selector or JSON body.

### 7.1. Java Core: reading `messageCount` via management request/reply

Maven dependency (Java 17+, align version with broker/BOM):

```xml
<dependency>
    <groupId>org.apache.artemis</groupId>
    <artifactId>artemis-core-client</artifactId>
    <version>2.57.0</version>
</dependency>
```

The Maven group/version in the example reflects modern Apache Artemis distributions; in projects with existing dependency management, use the actual compatible BOM/version instead of pinning arbitrary Artemis versions.

File `ArtemisCoreManagementRead.java`:

```java
import org.apache.activemq.artemis.api.core.client.ActiveMQClient;
import org.apache.activemq.artemis.api.core.client.ClientMessage;
import org.apache.activemq.artemis.api.core.client.ClientRequestor;
import org.apache.activemq.artemis.api.core.client.ClientSession;
import org.apache.activemq.artemis.api.core.client.ClientSessionFactory;
import org.apache.activemq.artemis.api.core.client.ServerLocator;
import org.apache.activemq.artemis.api.core.management.ManagementHelper;
import org.apache.activemq.artemis.api.core.management.ResourceNames;

public final class ArtemisCoreManagementRead {
    public static void main(String[] args) throws Exception {
        String url = required("ARTEMIS_URL");
        String user = required("ARTEMIS_USER");
        String password = required("ARTEMIS_PASSWORD");
        String queue = "orders.incoming";

        try (ServerLocator locator =
                     ActiveMQClient.createServerLocator(url);
             ClientSessionFactory factory =
                     locator.createSessionFactory();
             ClientSession session =
                     factory.createSession(user, password, false,
                             true, true, false, 0);
             ClientRequestor requestor =
                     new ClientRequestor(session, "activemq.management")) {

            session.start();

            ClientMessage request = session.createMessage(false);
            ManagementHelper.putAttribute(
                    request, ResourceNames.QUEUE + queue,
                    "messageCount");

            ClientMessage reply = requestor.request(
                    request, 5_000L);
            if (reply == null) {
                throw new IllegalStateException(
                        "Management request timed out");
            }
            if (!ManagementHelper.hasOperationSucceeded(reply)) {
                throw new IllegalStateException(
                        "Management call rejected: "
                        + ManagementHelper.getResult(reply));
            }

            Object value = ManagementHelper.getResult(reply);
            System.out.println("Queue " + queue
                    + " messageCount=" + value);
        }
    }

    private static String required(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing env " + name);
        }
        return value;
    }
}
```

Example environment variables for a test broker:

```text
ARTEMIS_URL=tcp://127.0.0.1:61616
ARTEMIS_USER=ops_reader
ARTEMIS_PASSWORD=<secret provided by lab>
```

**Important points on permissions and versions:**

- `ResourceNames.QUEUE + queue` produces a resource name like `queue.orders.incoming`; `"messageCount"` is an attribute name, not a client-side Java method name.
- The management **message API** over the broker requires `manage` permission on `activemq.management`. If `<management-message-rbac>true</management-message-rbac>` is enabled on a supported version, reading attributes is further restricted by the corresponding `view`/`edit` permission in addition to `manage`.
- The code uses the **Artemis Core client**. `ManagementHelper` cannot be arbitrarily applied to `javax.jms.Message` or another provider's JMS client; Artemis has a corresponding JMS management path, whereas this core helper requires an appropriate `ClientMessage`.
- `ClientRequestor.request(request, 5_000L)` has a timeout; do not use an unbounded wait when calling management from a health endpoint.
- Management replies can return permission errors, missing resource errors, or invalid operation errors even when the transport connection succeeded.

**Do not grant the `ops-admin` role to all business clients** just to provide a queue inspection screen. Separate read-only/monitoring roles from mutating roles and configure JMX/management RBAC according to your version.

## 8. Security: read permissions differ from write permissions

### 8.1. JMX RBAC and message-based management are not identical

| Access path | Common prerequisites | Notes |
| --- | --- | --- |
| Console | Hawtio login + valid role + JMX RBAC | User may log in yet lack `view`/`edit` on MBeans |
| Jolokia | HTTP auth/Origin/CORS + JMX RBAC | Configure HTTP proxy/TLS properly |
| Remote JMX | Connector explicitly enabled + auth + JMX RBAC | Do not expose RMI publicly; handle ports and SSL |
| Core management message | Broker connection + `manage` on management address | With fine-grained message RBAC enabled, also requires `view`/`edit` per operation |
| CLI | Broker credentials + command-specific permissions | CLI does not bypass broker permissions |

Per Artemis docs, JMX authorization can be implemented via:

- `role-access` rules in `management.xml`, commonly distinguishing `get*`/`list*` methods from state-modifying operations.
- Or `mops.*` security-settings in `broker.xml` when `ArtemisRbacMBeanServerBuilder` is enabled. When using this builder, **remove alternative authorization configuration in `management.xml`** as documented.

Example policy principles (RBAC pseudocode; do not copy directly as XML before choosing an authorization mechanism):

```text
ops-viewer: read queue counts, list connections, view broker active
ops-operator: ops-viewer + pause/resume on scoped resources
ops-admin: create/delete queues, move/remove messages, failover/stop
business-app: send/consume on allowed addresses; NO broad management access
```

**Audit every mutation**: who acted, which broker/node, queue, selector/message ID, before/after counts, and change ticket. Commands like `removeMessages("")` or `Purge` can delete **all messages** in a queue without consumer ACKs and cannot be undone via JMS.

### 8.2. Management endpoints are not public health endpoints

A management endpoint can expose payloads, user/remote-address lists, or allow modifying queues. Therefore:

- Place Console/Jolokia and remote JMX behind a private network, VPN/bastion, and TLS.
- Use read-only roles for dashboards; never put admin credentials in exporters/Grafana.
- Protect `etc/jolokia-access.xml`: do not enable wildcard CORS just to call the API from arbitrary browsers.
- Rate-limit polling frequency, cap response sizes, and paginate `listQueues`/`listConnections`.
- Never enable remote JMX on a public port; if needed, use a tunnel and authentication.
- Never log customer message bodies when only `MessageCount` or `ConsumerCount` is needed.

## 9. From snapshots to continuous monitoring

Console, CLI, and JMX reads all return **snapshots**. To detect a growing queue backlog, sample over time:

```text
T0: messageCount=500, messagesAdded=10.000, messagesAcked=9.500
T1: messageCount=750, messagesAdded=10.600, messagesAcked=9.850

Between T0→T1:
  added delta = +600
  acked delta = +350
  backlog delta = +250
```

Only subtract counters when they belong to the **same queue and same lifecycle**; if the broker restarts, the queue is recreated, or counters reset, treat it as a new measurement series rather than interpreting a negative delta as negative business throughput. In practice, expiry, DLQ, moves, scheduled messages, and paging make the backlog equation more complex than `added - acked`.

Artemis supports metrics via its **Micrometer plugin**; for long-term Prometheus/Grafana monitoring, prefer a proper metrics pipeline instead of running `queue stat` every second. Available meters depend on configuration/version; metrics like `artemis.message.count`, `artemis.delivering.message.count`, and `artemis.consumer.count` carry broker/address/queue labels, while JVM/disk metrics form another group.

### Suggested alert table (thresholds must be calibrated)

| Condition | Inspect simultaneously | Response |
| --- | --- | --- |
| Sustained backlog growth | MessageCount, Added/Acked rates, ConsumerCount | Check workers, downstream systems, and ingress volume |
| ConsumerCount unexpectedly 0 | Queue, app deployments, connection errors | Restore workers or verify planned shutdown |
| High DeliveringCount not dropping | In-flight/ACKs, transactions, consumer logs | Find hung consumers, DB errors, or uncommitted tx |
| MessageExpired/MessagesKilled rising | TTL, redelivery, DLQ address | Check timeouts/poison messages |
| Broker near disk/address limit | Address size, paging, store usage | Throttle ingress, fix capacity; do not blindly `Purge` |
| Active=false or failover | Active state, cluster/HA logs | Verify active/backup nodes before routing clients |
| Authentication denied spiking | Audit log and source addresses | Check credentials or abnormal access attempts |

**Measure both the application** (processing latency, DB errors, committed `eventId` counts) and the broker (queue state). Increasing `MessagesAcked` does not mean business side effects committed properly if consumers ACK before committing to the DB.

## 10. Lab verifying Console, CLI, JMX, and management messages

**Prerequisites:** an Artemis test broker running CORE on `61616`, Console on `8161`, anycast queue `orders.incoming` provisioned, and dedicated management users with read-only permissions per channel. You may enable remote JMX **on localhost only** for the lab. Never test destructive operations on real data.

### Lab A — Console and CLI observing the same queue

1. Send 20 persistent messages to `orders.incoming` with **no consumer running**.
2. Console → Artemis → Queues: record `MessageCount`, `ConsumerCount`, and routing type.
3. Run `artemis shell` → `connect` → `queue stat` and compare figures.
4. Start a worker consumer, receive/ACK 5 messages; record the snapshot afterward.
5. In the Console, **Browse** the remaining messages; confirm Browse does not reduce queue count.
6. Check `DeliveringCount` while a worker holds an unACKed message, and see it drop after commit.

**PASS:** Console and CLI point to the same broker/queue and show consistent metrics within the observation window. Two snapshots need not match identically if the queue is actively changing.

### Lab B — Read-only Jolokia/JMX

1. Use the actual broker Console/Jolokia URL from startup logs.
2. In the lab, run `curl` to read `Active` from the broker MBean using read-only credentials.
3. Enable the JMX connector on localhost and connect with remote `JConsole` or run `ArtemisQueueJmxRead`.
4. Compare queue `MessageCount` / `ConsumerCount` from JMX with the Console.
5. Use an account lacking `view` permission and confirm it is rejected while the broker continues operating.
6. Never “fix” errors by disabling authentication/authorization in production.

### Lab C — Management messages

1. Configure `management-address` and `manage` on the test broker, assigning a lab user with matching permissions.
2. Run `ArtemisCoreManagementRead`. Verify `messageCount` returns a result.
3. Change the resource to a nonexistent queue to verify an error is returned rather than only timing out.
4. Use a user lacking `manage` permission and verify the broker rejects the operation.
5. Enable fine-grained management message RBAC **in a test environment** and verify a view-only role can read without being able to invoke `removeMessages`.

### Lab D — Observing overload and pagination

1. Send a controlled burst of messages to the test queue with consumers stopped.
2. Compare `MessageCount` and `MessagesAdded` across 2–3 checkpoints to determine growth rate.
3. Use Console paginated browsing; never fetch payloads of hundreds of thousands of messages into the browser.
4. Use the paginated `listQueues` management API when queue counts are large.
5. Restart consumers, watch backlog shrink and ACKs rise, and compare with application metrics.

## 11. Quick diagnostics

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Cannot open `:8161/console` | Different web binding/port, firewall, broker web server not up | Check startup logs and `bootstrap.xml` |
| Console login succeeds but UI is blank | Jolokia blocked by Origin/CORS/scheme or JMX permissions | Check browser network tab, `jolokia-access.xml`, reverse proxy |
| `queue stat` fails to connect | Wrong URL/credentials, broker CORE port closed | `help queue stat`, `connect`, broker listeners |
| CLI shows different queues than Console | Looking at **two different brokers/nodes** or snapshots at different times | Record broker name, node ID/URL, and timestamp |
| JConsole local attach rejected | Artemis RBAC requires an authenticated subject; local attach sends no credentials | Use secure remote JMX + credentials; do not disable RBAC |
| Remote JMX times out | Connector off by default, RMI ports/firewall, host binding | Configure `management.xml` properly and secure network paths |
| JMX cannot find queue MBean | Wrong ObjectName/broker-name/domain/routing-type or queue does not exist | Use `queryNames` and check actual MBeans |
| Jolokia HTTP 200 but JSON `status` error | JMX permission denied, wrong MBean/attribute, Origin/policy | Inspect `status` + `error`, not only HTTP status |
| Core management request times out | Address/permission/CORE routing issue or broker failing | Verify `manage` permission and management reply path |
| `MessageCount` does not drop despite rising ACKs | Concurrent producers or scheduled/paging/delivery changes | Measure counters over time alongside queue state |
| Browse exposes sensitive payloads | Observer role is too broad | Split ACLs, restrict body access, audit |
| Operator accidentally deletes backlog | Confused `Purge`/`Delete` with viewing stats | Separate roles, require multi-step confirmation and runbooks |

## 12. Safe operations checklist

- [ ] Confirm the exact Artemis broker, URL/port/node being observed.
- [ ] Understand that Console → Jolokia → JMX and CORE management messages are two different management transports.
- [ ] Use the Console to inspect queues, connections, and consumers; **Browse is not Purge**.
- [ ] Use CLI `queue stat`/`help queue` for ad-hoc checks; do not parse tables into production metrics.
- [ ] Know the JMX MBean domain/ObjectName structure and that **remote JMX is disabled by default**.
- [ ] When using Jolokia, secure HTTP(S), Origin/CORS, and RBAC; check JSON `status` as well as HTTP status.
- [ ] Management message API requires `manage`, plus fine-grained `view/edit` when RBAC is enabled.
- [ ] Separate metrics-viewing accounts from accounts that modify/delete queues or force failover.
- [ ] Never hardcode passwords in CLI arguments, source code, or dashboards.
- [ ] Read `MessageCount` alongside `DeliveringCount`, `ConsumerCount`, `MessagesAdded`, `MessagesAcked`, and timestamps.
- [ ] Alert on **rates of change** and SLOs; use a metrics plugin/time-series backend for continuous monitoring.
- [ ] Never use `Purge`/`removeMessages("")` to fix a backlog before diagnosing the root cause.
- [ ] Test denied permissions, broker restarts/failovers, JMX/Jolokia disconnects, and queue state transitions on a lab broker.

## References

1. [Apache Artemis — Management](https://artemis.apache.org/components/artemis/documentation/latest/management.html): `ActiveMQServerControl`, `QueueControl`, JMX, Jolokia, management messages, and RBAC.
2. [Apache Artemis — Management Console](https://artemis.apache.org/components/artemis/documentation/latest/management-console.html): HTTP/console path, Jolokia CORS, and login.
3. [Apache Artemis Console User Guide](https://artemis.apache.org/components/artemis-console/documentation/latest/): Queue Browse/Move/Copy/Purge and views.
4. [Apache Artemis — Command Line Interface](https://artemis.apache.org/components/artemis/documentation/latest/using-cli.html): `artemis shell`, `queue stat`, `help`, `check`.
5. [Apache Artemis — Metrics](https://artemis.apache.org/components/artemis/documentation/latest/metrics.html): Micrometer plugin and broker/address/queue metrics.
6. [Apache Artemis — Using the Server](https://artemis.apache.org/components/artemis/documentation/latest/using-server.html): `bootstrap.xml`, `management.xml`, `jolokia-access.xml`.
7. [Apache Artemis — QueueControl Javadoc](https://artemis.apache.org/components/artemis/documentation/javadocs/javadoc-latest/org/apache/activemq/artemis/api/core/management/QueueControl.html): queue attributes.
