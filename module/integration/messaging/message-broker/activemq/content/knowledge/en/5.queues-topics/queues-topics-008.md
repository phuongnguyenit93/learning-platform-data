# Naming Conventions, Pre-Provisioning, and Lifecycle Management for Destinations

> **Chapter:** Queues and Topics  
> **Scope:** Managing naming, declaration, and lifecycle of queues, topics, addresses, and subscriptions in Apache ActiveMQ Classic and Apache ActiveMQ Artemis. Examples apply to Java/JMS applications while distinguishing broker-specific operations.

In asynchronous integration systems, a destination is an **integration contract between services**. If a producer renames a queue, a consumer accidentally creates a topic, or a subscription is deleted while unprocessed messages remain, the system can silently accumulate backlog or lose a data feed. Therefore, naming and creating destinations must be managed like an API interface change: with conventions, an owner, versioning, permission checks, a migration plan, and retirement criteria.

This lesson focuses on three practical questions:

1. How should destinations be named to remain **stable, searchable, conflict-free, and safe to evolve**?
2. **Who creates them**, **when**, and how do we catch wrong names or misconfigurations before applications process real data?
3. When rolling out a new version, retiring a subscriber, or removing an old queue, how do we **avoid deleting active backlogs, creating orphaned destinations, or dropping consumer groups**?

## 1. What "Identities" Does a Destination Have?

Before naming anything, identify **what object is actually being named**. A single name appearing in Java code does not necessarily map to one unique physical object on the broker.

| Object | Meaning | Who typically manages lifecycle? |
|---|---|---|
| **JMS Queue / JMS Topic** | Logical destination referenced by producers/consumers via the JMS API | Application teams per integration contract |
| **Classic queue / topic** | Physical destination matching the name in ActiveMQ Classic | Broker administration, configuration, or management tools |
| **Artemis address** | Message entry point applying routing type | Broker administration / messaging platform |
| **Artemis queue** | Storage structure holding messages for consumers, bound to an address | Platform or subscription-creation mechanism |
| **Durable subscription** | Persistent receive identity of a subscriber group on a topic | Consumer team, coordinated with administrators |
| **Temporary destination** | Short-lived destination tied to a JMS connection's lifetime | Application creating/closing the connection |

### 1.1. One JMS Name Can Map Differently Between Classic and Artemis

In **ActiveMQ Classic**, a name like `billing.charge.commands.v1` is typically a single JMS queue destination. In **Artemis**, a JMS queue typically maps to an **ANYCAST address** and its corresponding queue; a JMS topic maps to a **MULTICAST address** with appropriate subscription queues.

Artemis example:

~~~text
JMS Queue: billing.charge.commands.v1
  Address: billing.charge.commands.v1  [ANYCAST]
  Queue:   billing.charge.commands.v1

JMS Topic: orders.events.v1
  Address: orders.events.v1           [MULTICAST]
  Queue:   inventory.orders.v1        [durable subscriber / queue]
  Queue:   notifications.orders.v1    [durable subscriber / queue]
~~~

The diagram illustrates **logical planning**. Two statically declared multicast queues can serve as separate receive streams, yet they **do not automatically share the same identity and lifecycle** as durable subscriptions created by every JMS client version. When applications call `createDurableSubscriber` or `createSharedDurableConsumer`, the broker may manage subscription queues using client- and version-specific internal naming rules. Never guess internal queue names solely from the displayed subscription name.

### 1.2. Destination Names, Subscription Names, and Consumer Names Must Be Separate

Suppose an inventory service needs order events:

- **Topic/address:** `orders.events.v1` — event publishing contract known to the producer and multiple consumers.
- **Durable subscription name:** `inventory-order-events-v1` — identity of the receive stream owned by the inventory team.
- **JMS client ID:** `inventory-service-prod` — identity component for unshared subscriptions in the corresponding JMS model.
- **Consumer instance:** `inventory-worker-03` — ephemeral deployment identifier for logs/metrics, **not** a destination name.

If every application deployment generates a new durable subscription name from its pod name, the broker can accumulate stale subscriptions and growing backlogs over time. Therefore, **durable subscription identities must remain stable across restarts**, whereas process identities may change.

## 2. Destination Naming Rules

A good naming convention lets readers immediately identify **business domain, purpose, compatibility scope, and object type**. There is no mandatory syntax across all ActiveMQ deployments; teams should agree on a convention and verify validity against their broker and protocols.

### 2.1. An Easy-to-Adopt Convention

Suggested for multi-team systems:

~~~text
<domain>.<resource>.<purpose>.v<major>
~~~

Examples:

| Name | Intended kind | Owner | Meaning |
|---|---|---|---|
| `billing.payment.commands.v1` | Queue | Billing | Command requesting payment processing |
| `orders.lifecycle.events.v1` | Topic | Orders | Order lifecycle events |
| `inventory.reservation.commands.v1` | Queue | Inventory | Request to reserve stock |
| `shipping.label.jobs.v1` | Queue | Shipping | Job to generate shipping labels |
| `risk.order-review.events.v1` | Topic | Risk | Events for risk evaluation |

Components:

- **domain:** bounded context or owning business domain, e.g., `billing`, `orders`.
- **resource:** primary entity/stream, e.g., `payment`, `reservation`.
- **purpose:** message category, commonly `commands`, `events`, `jobs`, or a clear event/task name.
- **v<major>:** contract version that producers and consumers align on when breaking changes occur.

This is a **recommended convention**, not required JMS syntax. If an organization already has another standard, what matters is clear documentation and consistent validation.

### 2.2. Syntax Rules to Enforce

1. Use lowercase ASCII letters, digits, dot separators, and hyphens within segments once tested with your broker/protocols—for example, `orders.lifecycle.events.v1`.
2. Avoid spaces, diacritics/non-ASCII characters, control characters, and inconsistent casing. Brokers may treat names differing only in case as two distinct destinations.
3. Never place **user IDs, emails, phone numbers, tokens, individual tenant identifiers**, or sensitive data into destination names. Names frequently leak into logs, dashboards, metric labels, and configs.
4. Avoid **wildcard** characters in static names. Classic has destination wildcards using `*` and `>`; Artemis uses wildcards in address matching, commonly `*` and `#` with dot delimiters. Valid characters and interpretation depend on configuration.
5. Do not use prefixes/reserved namespaces belonging to admin components, advisories, DLQs, system destinations, or internal mappings of your running version. Conventions should list those reserved regions explicitly.
6. Keep name lengths within what deployment tools, metric backends, and admin apps handle cleanly. Do not assume a single uniform character limit across Classic, Artemis, all protocols, and all monitoring systems.
7. Never embed hostnames, ports, broker nodes, or pod names in destinations. Connection endpoints belong in deployment config; business stream identities should outlive any single host.

**Important note:** dots make names readable, yet they can also serve as **wildcard boundaries** in routing/authorization policies. Test ACLs against both exact names and patterns like `orders.#` or `orders.>` (depending on product), especially before permitting auto-create.

### 2.3. Should Environment Names Be Embedded?

If **dev, staging, and production use isolated brokers or namespaces**, you can keep the same contract name `orders.lifecycle.events.v1` in every environment, because environment separation is handled by connectivity/broker boundaries.

If multiple environments **must share one broker**, partition explicitly, e.g.:

~~~text
dev.orders.lifecycle.events.v1
staging.orders.lifecycle.events.v1
prod.orders.lifecycle.events.v1
~~~

However, sharing a broker must be paired with separate ACLs, quotas, resources, and operational workflows. **A `prod.` prefix by itself does not provide security isolation.** Each environment must enforce checks on queues/addresses/subscriptions, not just producer names.

### 2.4. Do Not Turn Destination Names into Payloads

For example, do not create thousands of per-order queues:

~~~text
payment.commands.OD-10010001
payment.commands.OD-10010002
payment.commands.OD-10010003
...
~~~

This causes **destination explosion**: multiplying queues, bindings, metric labels, ACLs, and cleanup overhead. Instead, use a single contract queue:

~~~text
payment.commands.v1
~~~

and pass `orderId`, `eventId`, `tenantId`, and `traceId` inside the payload or appropriate message properties. Only create per-tenant/customer queues when **strict physical isolation** is an explicit design requirement with quotas, owners, TTLs, and automated reclamation.

## 3. What Metadata Record ("Catalog Entry") Should a Destination Have?

A queue name alone is not enough for two teams to integrate. Maintain a **destination catalog** as a reviewable contract deployable via automation.

| Field | Why it is needed |
|---|---|
| **name, kind** | Exact name and queue/topic type |
| **broker/product/environment** | Distinguishes Classic/Artemis, scope, and deployment target |
| **address, routingType, queueName** | Required for clarity when using Artemis |
| **owner, producer(s), consumer group(s)** | Identifies change approvers and incident responders |
| **durability, subscription identity** | Defines whether backlog persists when consumers go offline |
| **contract/schema version** | Message compatibility level and upgrade rules |
| **ACL, auto-create policy** | Who is authorized to send, consume, create, or delete |
| **redelivery/DLQ/expiry/retention** | What happens upon failures or expiration |
| **resource limits, alerts, SLO** | Prevents unbounded queue growth and detects bottlenecks |
| **lifecycle state, deprecation date** | Indicates whether the destination is active or pending retirement |

Example **business descriptor** file (not direct broker config):

~~~yaml
# destination-catalog.yaml: project-defined format
environment: production
product: activemq-artemis
destinations:
  - name: billing.payment.commands.v1
    kind: queue
    address: billing.payment.commands.v1
    routingType: ANYCAST
    queueName: billing.payment.commands.v1
    owner: team-billing
    producers: [order-api]
    consumers: [payment-worker]
    durable: true
    autoCreate: false
    dlq: billing.payment.dlq
    maxDeliveryAttempts: 5
    sla:
      maxPendingAgeSeconds: 120
    state: ACTIVE

  - name: orders.lifecycle.events.v1
    kind: topic
    address: orders.lifecycle.events.v1
    routingType: MULTICAST
    owner: team-orders
    producers: [order-service]
    subscribers:
      - owner: team-inventory
        subscription: inventory-order-events-v1
        mode: durable
      - owner: team-notification
        subscription: notification-order-events-v1
        mode: durable
    state: ACTIVE
~~~

Do not feed this file directly to Artemis expecting the broker to parse it. It is a **development-level source of truth**; automation translates it into broker configuration, admin commands, or API calls for the target product and version. Deploying changes without updating the catalog should be treated as **configuration drift**.

## 4. What Does "Pre-Provisioning" Mean and Why Is It Needed?

**Pre-provisioning** means creating/declaring destinations on the broker beforehand, configuring routing, durability, ACLs, and policies, and **verifying actual state** before new producer/consumer versions start running.

~~~mermaid
flowchart LR
    C["Destination catalog<br/>reviewed"] --> P["Provision broker<br/>and ACLs"]
    P --> V["Verify address / queue<br/>routing / permissions"]
    V --> D["Deploy consumers<br/>stable subscriptions"]
    D --> U["Enable producers to send"]
    U --> M["Monitor backlog<br/>and errors"]
~~~

Deploying **consumers before producers** usually minimizes initial backlog buildup when introducing new streams. Yet not all systems strictly require online consumers before sending: with pre-created queues/durable subscriptions and proper storage policies, the broker can retain messages while consumers are offline.

### 4.1. Destination Creation Options

| Creation method | When appropriate | Risks to control |
|---|---|---|
| **Static declaration** in broker config | Critical queues/topics, infrequent changes, reviewed rollouts | May require reload/restart depending on broker and deployment method |
| **Provision via management API/JMX/CLI** | Automated pre-deploy infrastructure creation | Must be idempotent, check drift, keep audit logs, and manage admin credentials |
| **Auto-create on app access** | Sandboxes, tests, controlled experimental environments | Typos spawn stray queues, missing ACLs/policies, hard to track owners |
| **JMS temporary destinations** | Short-lived connection-scoped reply-to | Never use for critical backlogs or offline subscribers |

**JMS `session.createQueue(name)` and `session.createTopic(name)` only create application-side destination reference handles**. They must not be treated as reliable server provisioning steps. The broker may auto-create upon the next send/consume depending on configuration and product. Never use those two API calls as a test that the physical queue was properly created.

### 4.2. Concrete Benefits of Pre-Provisioning

- Typos like `billing.payments.commands.v1` instead of `billing.payment.commands.v1` are caught during deploy/verification.
- ACLs exist before producers begin sending, avoiding cases where a user connects yet lacks send permission.
- DLQ and expiry addresses/queues can be verified upfront, rather than discovering a missing error destination only after a failure occurs.
- Backlog/retention limits and quotas apply from the very first message, reducing unintended data buildup.
- Subscription owners establish stable durable identities before events begin flowing.
- Every change can record **change ID, version, operator, and verification evidence**.

### 4.3. When Is Auto-Create Still Useful?

Auto-create can help in development environments or dynamic flows such as client-managed subscriptions. What matters is **scoping permissions and boundaries**:

- Production: favor **pre-provisioning** for critical destinations; runtime applications hold only required send/consume permissions.
- Sandboxes: auto-create may be permitted under a dedicated prefix, paired with quotas and cleanup policies.
- For JMS durable subscriptions: creating a subscription may cause the broker to create internal queues, so disabling auto-create globally requires checking interactions with **subscription APIs** and corresponding `createDurableQueue` permissions in Artemis.
- On Kubernetes/ephemeral workers, never give every replica unrestricted permission to create durable queues and never name subscriptions after pods.

There is no single guaranteed "auto-create default" across every version, plugin, and configuration of Classic/Artemis. Document the **actual effective policy** in your catalog and verify with a non-existent name in a test environment.

## 5. Pre-Provisioning in ActiveMQ Artemis

Artemis separates **addresses** and **queues**. Establishing a clear destination requires confirming both **routing type** and **queue binding**.

### 5.1. Static Configuration for Command Queues and Event Topics

The snippet below belongs inside `<addresses>` in Artemis `broker.xml`:

~~~xml
<addresses>
    <!-- One command stream, multiple workers competing on the same queue -->
    <address name="billing.payment.commands.v1">
        <anycast>
            <queue name="billing.payment.commands.v1"
                   durable="true"/>
        </anycast>
    </address>

    <!-- One event retained separately for two consumer groups -->
    <address name="orders.lifecycle.events.v1">
        <multicast>
            <queue name="inventory.order-events.v1"
                   durable="true"/>
            <queue name="notification.order-events.v1"
                   durable="true"/>
        </multicast>
    </address>
</addresses>
~~~

Expected topology:

~~~text
billing.payment.commands.v1  [address, ANYCAST]
  └── billing.payment.commands.v1       [queue]
        ├── payment-worker-1
        └── payment-worker-2

orders.lifecycle.events.v1   [address, MULTICAST]
  ├── inventory.order-events.v1         [queue]
  └── notification.order-events.v1      [queue]
~~~

**Note on JMS Topics:** the two statically declared multicast queues above create **two physical receive streams**. If a Java client uses `Topic` and `createDurableSubscriber`, subscription identity and the Artemis-managed queue may be created/mapped differently depending on configuration, API, and version. Choose one model explicitly:

1. **Static queue management**: applications consume directly from that queue via a supported mechanism (using Artemis fully qualified queue names when needed); or
2. **JMS durable subscription management**: define `clientId`/subscription identities, subscription-creation permissions, durability policies, and unsubscribe lifecycles.

Never assume that declaring queue `inventory.order-events.v1` will automatically cause `createDurableSubscriber(topic, "inventory-v1")` to bind to that exact queue.

### 5.2. Controlling Auto-Create and Auto-Delete in Address Settings

Artemis lets you configure policies by address pattern, e.g., a **fragment** inside `<address-settings>`:

~~~xml
<address-settings>
    <address-setting match="billing.#">
        <auto-create-addresses>false</auto-create-addresses>
        <auto-create-queues>false</auto-create-queues>
        <auto-delete-addresses>false</auto-delete-addresses>
        <auto-delete-queues>false</auto-delete-queues>
    </address-setting>
</address-settings>
~~~

Meaning for the **billing prefix**: applications are expected to use pre-provisioned addresses/queues; the broker will not auto-create or auto-delete them via the auto-create/auto-delete mechanisms governed by this policy.

Watch out for three details:

- `match="billing.#"` is an Artemis **address pattern** following current wildcard syntax, not a specific queue name; scope it carefully so other streams are unaffected.
- Configuration keys and defaults can vary across versions; verify the effective config after broker start/reload.
- Disabling auto-create queues can impact new JMS durable subscriptions or dynamic subscription mechanisms. For topics, design appropriate **policies and permissions** rather than copying queue settings blindly to every address.

Do not enable `auto-delete-queues` just to clean up old queues in production. Auto-delete depends on consumer conditions and queue state; understand queue types, thresholds, and version behavior thoroughly. A durable business queue holding important backlog must be retired through a controlled procedure.

### 5.3. Verification After Provisioning

For each destination, use the appropriate console, CLI, or management API **to read back state**, checking:

- Address exists with exact name and routing type (`ANYCAST` or `MULTICAST`).
- Queue exists, `durable` flag matches, bound to the right address, and filters/max-consumers (if any) match requirements.
- Producer user holds only needed send permissions; consumer user holds appropriate consume permissions, plus subscription creation permissions if required by the architecture.
- DLQ/expiry destinations, redelivery policies, and address limits are in place.
- Test producer sends an **isolated test message** and test consumer receives/ACKs on the exact queue; clean up test data per runbook so it is not mistaken for real backlog.

If an admin command reports success yet the queue is bound to the wrong address, provisioning **has not passed**. Successful creation and architectural correctness are two separate checks.

## 6. Pre-Provisioning in ActiveMQ Classic

Classic uses queue/topic names more directly at the destination layer. Destinations can be statically declared in broker configuration or created via management tools/JMX.

Example **fragment** inside Classic's broker configuration:

~~~xml
<destinations>
    <queue physicalName="billing.payment.commands.v1"/>
    <topic physicalName="orders.lifecycle.events.v1"/>
</destinations>
~~~

Points to remember:

- Pre-declaring a topic **does not mean** all durable subscribers already exist. Each subscriber maintains its own identity and storage state.
- Classic can **auto-create destinations on demand** under many configurations. A typo in a producer or consumer can spawn a brand-new destination. When strict governance is needed, verify destination auto-creation, admin permissions, and policies for your exact Classic version.
- **Network of Brokers** and wildcard subscriptions can affect destination visibility across brokers. Do not assume same-named queues on two brokers automatically merge backlogs.
- Operations like remove/purge via JMX/admin must distinguish **deleting messages** from **deleting the destination itself**.

For teams practicing `configuration as code`, the snippet above is part of the input, yet you still need a process to **apply config to the broker**, verify it took effect, and record change history. Configuration sitting on disk un-reloaded is not equivalent to an existing destination.

## 7. Java/JMS Example: Referencing a Stable Name Does Not Mean Pre-Created

The following example uses JMS 2.x with the `javax.jms` namespace and the corresponding Artemis client. If your system uses Jakarta Messaging, pick the compatible `jakarta.jms` client/library and update imports consistently; never mix the two APIs.

~~~java
import javax.jms.ConnectionFactory;
import javax.jms.DeliveryMode;
import javax.jms.JMSContext;
import javax.jms.Queue;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public class PaymentCommandPublisher {
    // The name is the contract across producer, broker, and consumer.
    private static final String DESTINATION =
        "billing.payment.commands.v1";

    public static void main(String[] args) {
        String url = required("MQ_URL");
        String user = required("MQ_USER");
        String password = required("MQ_PASSWORD");

        ConnectionFactory factory = new ActiveMQConnectionFactory(url);

        try (JMSContext context = factory.createContext(
                 user, password, JMSContext.SESSION_TRANSACTED)) {
            // Creates only a Java Destination handle; DOES NOT verify server queue exists.
            Queue destination = context.createQueue(DESTINATION);

            context.createProducer()
                .setDeliveryMode(DeliveryMode.PERSISTENT)
                .send(destination,
                      "{\"commandId\":\"cmd-1001\",\"paymentId\":\"pay-42\"}");

            context.commit();
            System.out.println("Committed command to " + DESTINATION);
        }
    }

    private static String required(String key) {
        String value = System.getenv(key);
        if (value == null || value.trim().isEmpty()) {
            throw new IllegalArgumentException("Missing env: " + key);
        }
        return value;
    }
}
~~~

Running this requires an active broker, matching client library version, and corresponding environment variables. The example avoids hardcoding passwords. With **auto-create disabled** and an unprovisioned queue, send/commit can fail; observe the actual error. With auto-create enabled, the exact same program will happily send into an unintended queue if the name has a typo.

In production, include an **independent pipeline provisioning verification step** using the management API/CLI. A JMS `createQueue()` call **is not a health check for destination configuration**.

### 7.1. Catching Name Drift Early in CI/CD

Rather than letting each service duplicate string literals, share constants or config keys alongside a catalog reconciliation step:

~~~text
Reviewed destination catalog
    ↓
CI: verify producer and consumer referenced names exist in catalog
    ↓
Provision: create address/queue/topic/subscription + ACLs on broker
    ↓
Verify: read back actual state, compare against catalog
    ↓
Deploy: consumer → producer
    ↓
Monitor: detect drift and ownerless destinations
~~~

A conceptual CI check might inspect:

~~~text
expected = {
  "billing.payment.commands.v1": { type: "QUEUE", durable: true },
  "orders.lifecycle.events.v1": { type: "TOPIC" }
}

for each referencedDestination:
    assert referencedDestination in expected

for each brokerDestination:
    if brokerDestination not in expected and not allowlistedSystemDestination:
        report as unmanaged destination
~~~

The snippet above is **illustrative pseudocode**, not runnable code. Explicitly exclude internal, temporary, advisory, DLQ, and broker-managed subscription queues so internal objects are not flagged as errors.

## 8. Managing Durable Subscription Identity and Lifecycle

For topics, changing the destination **is not enough**: manage who subscribes, whether that identity persists when offline, and when it may be removed.

### 8.1. Durable Subscriber in Java

Example using the `javax.jms` JMS 1.1/2.x API to highlight `clientID`, `subscriptionName`, and receiving:

~~~java
import javax.jms.Connection;
import javax.jms.ConnectionFactory;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.Session;
import javax.jms.Topic;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public class InventoryDurableSubscriber {
    private static final String TOPIC = "orders.lifecycle.events.v1";
    private static final String CLIENT_ID = "inventory-service-prod";
    private static final String SUBSCRIPTION = "inventory-order-events-v1";

    public static void main(String[] args) throws Exception {
        String url = required("MQ_URL");
        String user = required("MQ_USER");
        String pass = required("MQ_PASSWORD");

        ConnectionFactory factory = new ActiveMQConnectionFactory(url);
        Connection connection = factory.createConnection(user, pass);
        try {
            // Set before using connection/session.
            connection.setClientID(CLIENT_ID);
            Session session = connection.createSession(
                false, Session.CLIENT_ACKNOWLEDGE);
            try {
                Topic topic = session.createTopic(TOPIC);
                MessageConsumer consumer =
                    session.createDurableSubscriber(topic, SUBSCRIPTION);
                try {
                    connection.start();
                    Message msg = consumer.receive(5000);
                    if (msg != null) {
                        // Real app: idempotent handling then DB commit.
                        System.out.println("Message ID=" + msg.getJMSMessageID());
                        msg.acknowledge();
                    }
                } finally {
                    consumer.close();
                }
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }

    private static String required(String key) {
        String value = System.getenv(key);
        if (value == null || value.isEmpty()) {
            throw new IllegalArgumentException("Missing env: " + key);
        }
        return value;
    }
}
~~~

Operational conditions:

- **Do not vary `CLIENT_ID` or `SUBSCRIPTION` per pod/restart**; changing them causes the broker to treat it as a new subscriber while the old subscriber keeps accumulating backlog.
- For **unshared** durable subscriptions under traditional JMS semantics, never open two active subscribers simultaneously with the same `clientID` and `subscriptionName`. If load sharing is required, evaluate a **shared durable subscription** supported by your JMS/provider version, or a dedicated queue with competing consumers.
- **JMS client IDs must be unique within the provider's applicable scope and configuration** across concurrent connections. If multiple replicas need the same subscription, use a supported sharing model rather than assigning the same client ID arbitrarily.
- Creating a `Topic` handle does not guarantee the topic/address is provisioned; creating a durable subscriber may require permission to **create subscription queues** on the broker.
- If a durable subscription's selector must change, check JMS/provider limits and follow an unsubscribe/recreate plan; never change it mid-backlog without a migration plan.

### 8.2. Unsubscribe Differs from Disconnect

- **Closing consumer or connection**: stops receiving; durable subscriptions normally stay alive and the broker keeps matching messages.
- **Unsubscribe**: destroys the durable subscription identity; unconsumed backlog on that subscription may be discarded per semantics/provider.
- **Deleting topic/address**: broker-level action that can impact **multiple subscriptions**, usually with broader blast radius than unsubscribing one group.

In JMS, after **confirming the subscription has no active consumers** and completing the retirement plan, you can invoke:

~~~java
// API example, run only inside an approved retirement procedure,
// on a Session bound to the matching connection/clientID.
session.unsubscribe("inventory-order-events-v1");
~~~

Never put `unsubscribe` in a production consumer's `finally` block, or every application shutdown will wipe the backlog and subscriber identity. For shared durable subscriptions, identity and unsubscribe requirements depend on the corresponding API/provider; use the exact API and test against the real broker.

## 9. Standard Lifecycle of a Destination

Model the lifecycle with explicit states and entry/exit criteria:

~~~mermaid
stateDiagram-v2
    [*] --> PROPOSED
    PROPOSED --> APPROVED: review contract / owner / ACL
    APPROVED --> PROVISIONED: provision + readback
    PROVISIONED --> ACTIVE: consumer ready + producer enabled
    ACTIVE --> DEPRECATED: announce migration
    DEPRECATED --> DRAINING: stop new writes
    DRAINING --> RETIRED: verify all pending/in-flight work
    RETIRED --> REMOVED: delete under change control
~~~

This is a **recommended governance workflow**, not built-in states implemented by Classic/Artemis. Organizations may add `ROLLBACK`, `PAUSED`, or `ARCHIVED` as needed.

### 9.1. Creation

**Before going active:**

1. Assign an **owner** responsible for the message contract, consumers, and DLQ triage.
2. Decide queue/topic, routing type, subscription identity, durability, and expected consumer count.
3. Specify policies for permissions, retries, DLQ, TTL/expiry, retention, backlog limits, and alerts.
4. Provision using an **idempotent** tool: re-running the same declaration must converge consistently without creating differently named duplicates.
5. Read back from the real broker; test send/receive on the exact queue/subscription; log evidence in the change record.
6. Deploy consumers capable of handling messages, then enable producer traffic where appropriate.

### 9.2. Modifying Properties

Some properties can be updated in place (e.g., adjusting thresholds/backoff per broker capabilities), whereas others require **creating a new destination**:

| Change | Recommended handling |
|---|---|
| Raise alert thresholds or metric metadata | Usually no destination rename needed |
| Adjust retry/TTL policies while preserving contract | Review impact on queued messages; apply under change control |
| Rename destination | Treat as changing the contract address; migrate producers/consumers deliberately |
| Switch queue to topic or ANYCAST to MULTICAST | **Major semantic change**, usually requires a new destination |
| Breaking schema change for old consumers | Bump contract version or apply compatibility strategy |
| Change owner, security boundary, or tenant isolation | Review ACLs, storage, and data migration path |

Do not bump to `v2` solely for editing descriptions or adding a backward-compatible optional field. Versioning in the name exists to isolate **incompatible contracts**; align detailed rules with your team's schema registry or message contract guidelines.

### 9.3. Retirement

Never delete a queue merely because "no consumers are online" or "message count is 0". Before retiring, verify **all message sources and all incomplete states**:

- No producers, schedulers, retry publishers, bridges/federation, batch jobs, or failover paths still write to the old destination.
- No consumers/subscriptions remain active or expect to reconnect for backlog.
- Pending, delivering/in-flight, scheduled/redelivery messages and related copies have been processed, migrated, or explicitly approved for discard.
- DLQ/expiry/replay tools no longer reference the old name.
- All brokers in clusters/networks/federations have been checked; identical names do not mean data exists on only one node.
- Observation evidence is recorded: timestamps, metrics, producer/consumer inventory, approver, and verification results.

**Purging messages**, **unsubscribing**, **deleting a queue**, and **deleting an address/topic** are **four distinct operations**; all can cause data loss, each with a different scope. Operational runbooks must name the exact intended operation.

## 10. Migrating from Destination v1 to v2

Renaming a destination does not cause producers and consumers to "follow along" automatically. It is a distributed contract change.

### 10.1. Example: Changing Payment Command Payload

Suppose `billing.payment.commands.v1` carries only `paymentId`, while v2 adds `currency`, `amountMinor`, and stricter schema checks.

**Do not** delete v1 and create v2 in the same deployment. Use a staged path:

1. **Register v2** in the catalog: owner, schema, queue/address, policies, ACLs, DLQ, SLOs.
2. **Provision v2** and read back. Confirm v2 did not auto-create with the wrong routing type.
3. **Deploy v2 consumers** with idempotency; keep v1 consumers draining old backlog.
4. **Shift producers** via feature flag or rollout to send new messages to v2. Ensure canonical business state is persisted before publishing (e.g., outbox).
5. **Monitor both in parallel** (v1/v2): producer errors, queue age, in-flight, DLQ, business outcomes.
6. **Stop writes to v1**, audit all write paths, then drain v1 to agreed criteria.
7. **Retire v1**: revoke send permissions on v1, shut down old consumers after verification, and delete under change control when ready.

~~~mermaid
flowchart LR
    P["Producer"] --> F{"Feature flag / rollout"}
    F -->|Initial phase| V1["Queue v1"]
    F -->|Migration phase| V2["Queue v2"]
    V1 --> C1["Consumer v1<br/>drain backlog"]
    V2 --> C2["Consumer v2"]
~~~

If a project opts to **dual publish** the same command to both v1 and v2 during transition, both consumers can execute **the same business action twice**. Only dual publish when **deduplication/idempotency by business command ID** is in place and the goal is explicit (e.g., running a side-effect-free shadow consumer). For payments, it is usually safer to **route each business request to one primary processing version** at a time.

### 10.2. Example: Migrating an Event Topic

When migrating `orders.lifecycle.events.v1` to `orders.lifecycle.events.v2`, multiple consumer groups must upgrade independently:

- Each subscriber needs a plan to **read v1/v2** while maintaining corresponding stable subscription identities.
- If the producer emits v1 and v2 in parallel for compatibility, a consumer reading both may observe **the same business event** in two formats.
- Attach a cross-version **eventId** and explicit schema version; idempotency must rely on business identity, not solely on the `JMSMessageID` of two separately published messages.
- Do not unsubscribe v1 durable subscriptions simply because v2 consumers are up; verify v1 backlog and retirement criteria first.

Without dual publishing, define a clear cutover/bridge strategy so no events are missed while groups upgrade asynchronously.

## 11. Dynamic Destinations, Temporary Destinations, and Cleanup Procedures

### 11.1. Temporary Destinations Are for Request/Reply, Not Business Queues

JMS supports `TemporaryQueue` and `TemporaryTopic` for short-lived destinations, commonly used as `JMSReplyTo` for a single connection.

~~~java
import javax.jms.Connection;
import javax.jms.ConnectionFactory;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TemporaryQueue;
import javax.jms.TextMessage;

// Code inside a method that already has ConnectionFactory factory.
Connection connection = factory.createConnection(user, password);
try {
    Session session = connection.createSession(
        false, Session.AUTO_ACKNOWLEDGE);
    try {
        TemporaryQueue replyTo = session.createTemporaryQueue();
        MessageConsumer replies = session.createConsumer(replyTo);
        try {
            Queue requests = session.createQueue("shipping.quote.requests.v1");
            MessageProducer producer = session.createProducer(requests);
            try {
                TextMessage request = session.createTextMessage("quote:OD-1001");
                request.setJMSReplyTo(replyTo);
                request.setJMSCorrelationID("request-1001");

                connection.start();
                producer.send(request);

                Message response = replies.receive(3000);
                if (response == null) {
                    System.out.println("No response within timeout");
                }
            } finally {
                producer.close();
            }
        } finally {
            replies.close();
            replyTo.delete();
        }
    } finally {
        session.close();
    }
} finally {
    connection.close();
}
~~~

This illustrates **the caller side**; receiving a reply requires a responder reading `shipping.quote.requests.v1`, sending to `request.getJMSReplyTo()`, and echoing `JMSCorrelationID`.

Never use temporary queues to receive jobs while a client goes offline. Temporary destinations are bound to the creating connection's lifecycle (and have specific access rules); once the connection disappears, replies may have nowhere to land. `delete()` proactively reclaims the resource; closing the connection also terminates the temporary destination per the JMS contract. Production code must handle timeouts/retries and secure `JMSReplyTo`.

### 11.2. Auto-Delete Queues Differ from Backlog Cleanup

In Artemis, auto-delete policies for dynamic queues/addresses can reclaim unused objects, though **conditions** depend on queue type, settings (e.g., auto-delete delay/grace period), and version. In Classic, inactive-destination garbage collection can be configured per policy/version.

Never enable automatic deletion on **durable business queues** without proving that backlogs, in-flight messages, scheduled redeliveries, and offline consumers are unaffected. If dynamic destinations need automatic cleanup, isolate them in a **dedicated namespace** with clear rules:

- Destinations must have an owner or declared use case;
- No subscriptions requiring offline retention exist;
- Explicit TTL/retention and quotas are enforced;
- Audit logs record create/delete operations;
- Alerts fire before approaching expected destination limits.

### 11.3. Safe Retirement Runbook for Business Queues

Sample runbook:

~~~text
1. Freeze new writes: disable producer routes + revoke send permission.
2. Confirm no hidden producers: batch, retry, bridge, scheduler, failover.
3. Drain: pending=0, delivering=0, scheduled/redelivery=0
   (verify counter definitions per broker/version).
4. Resolve DLQ/replay references; record backlog disposition.
5. Review durable subscribers, consumer deployments, and related nodes.
6. Snapshot/backup if required by policy; document recovery capability.
7. Execute targeted delete using the proper admin tool.
8. Readback: verify destination is actually gone and did not auto-create back.
9. Monitor: application errors, unexpected sends, orphan subscriptions.
~~~

`pending=0` is **necessary but not sufficient**; messages may be in-flight or sitting in a DLQ. Even when counters hit 0 at a point in time, **block new write sources first** to prevent a race between verification and deletion.

## 12. Permissions and Preventing Stray Destinations

A naming convention only holds if the broker **enforces** it through provisioning and ACLs.

### 12.1. Reference Permission Matrix

| Role | Send | Consume | Create destination/subscription | Delete | Manage |
|---|---:|---:|---:|---:|---:|
| Producer of `billing.payment.commands.v1` | Yes, exact queue | No | No | No | No |
| Payment worker | No, if unnecessary | Yes, exact queue | No | No | No |
| Inventory subscriber | No, if unnecessary | Yes, on assigned subscription | Only if required by JMS registration and approved | No unrestricted delete | No |
| Provisioning service | Per procedure | Per procedure | Yes, scoped by prefix/catalog | Yes, under change control | Limited |
| Broker administrator | Per ops policy | Per ops policy | Yes | Yes | Yes |

These columns represent **recommended policy**; actual permission names vary. Artemis uses address permissions like `send`, `consume`, `createDurableQueue`, `deleteDurableQueue`, `createNonDurableQueue`, `deleteNonDurableQueue`, and `manage` (version-dependent). Classic typically manages authorization via `read`, `write`, `admin`, and destination patterns. Apply the exact ACLs of **your deployed product**.

### 12.2. Four Common Mistakes

| Mistake | Consequence | Detection/prevention |
|---|---|---|
| Producer mistypes one character with auto-create enabled | Creates a new queue; old consumers never see the messages | Catalog validator; do not grant arbitrary queue creation rights |
| Durable subscriber uses pod-based names | Every rollout creates a new subscription, growing backlog | Stable subscription IDs and orphan subscription audits |
| Deleting a queue when consumer count is 0 | Loses messages waiting for an offline consumer | Check backlog, durable state, and change approvals |
| Switching queue to topic while keeping the same name | Changes semantics, misroutes or drops receive branches | Require type/routingType as mandatory fields in the catalog |

### 12.3. Monitoring Drift and Ownerless Destinations

At least daily or during release pipelines, **reconcile actual broker objects against the catalog**:

~~~text
Declared: billing.payment.commands.v1 (ANYCAST, durable)
Actual:   billing.payments.commands.v1 (ANYCAST, durable)
Result:   DRIFT: declared queue missing + unexpected queue present
Action:   stop rollout; investigate which producer/consumer used the wrong name
~~~

Classify findings:

- **Declared but missing:** not provisioned, deleted by mistake, or wrong broker.
- **Unexpected static destination:** no owner, possibly auto-created or created by an overly privileged account.
- **Orphaned subscription:** durable subscription with no consumers/owner still retaining messages.
- **Policy mismatch:** routing, durability, DLQ, auto-create, TTL, or ACL differs from catalog.
- **Cross-environment collision:** dev app writing to a production queue due to wrong endpoint/credentials.

Never auto-delete every object "missing from the catalog": brokers maintain system destinations, advisories, DLQs, and valid provider-managed subscription queues. Maintain an allowlist and recognize internal objects by **broker version/protocol** before automating cleanup.

## 13. Labs with Verification Criteria

### Lab A — Detecting Typo-Driven Auto-Create

**Setup:** in an Artemis sandbox, pre-create `billing.payment.commands.v1` with ANYCAST; run two trials with auto-create enabled and disabled.

1. Use the producer to send a test message to `billing.payment.commands.v1`.
2. Change one letter to `billing.payments.commands.v1`.
3. With auto-create enabled, inspect whether a new address/queue appears and what routing type it gets.
4. With auto-create disabled for that prefix, observe the send/commit error per client/protocol and verify the typo queue does not exist.

**Outcome to explain:** why didn't `createQueue(name)` in Java catch the typo? What pipeline step is needed to catch it before deployment?

### Lab B — Topic with Two Consumer Groups and One Offline

**Setup:** `orders.lifecycle.events.v1` MULTICAST and two separate queues `inventory.order-events.v1`, `notification.order-events.v1`, or two JMS durable subscriptions with stable identities.

1. Stop the inventory consumer while keeping its durable receive stream properly registered.
2. Publish three `OrderCreated` events.
3. Have notification receive and ACK.
4. Start inventory and verify the three events remain waiting in its corresponding queue/subscription.
5. Compare pending/delivering metrics for each receive stream.

**Outcome to explain:** why did inventory still retain its messages after notification ACKed? What changes if an offline non-durable subscription is used instead?

### Lab C — Zero-Loss v2 Rollout

**Setup:** queue `billing.payment.commands.v1` holds backlog, and you want to migrate to v2 with a new schema.

1. Provision queue v2 and deploy consumer v2 first.
2. Enable a feature flag shifting **a portion of new traffic** to v2 while monitoring metrics on both sides.
3. Shift all producers to v2 after verifying safety.
4. Keep consumer v1 running until **pending, in-flight, scheduled**, and related retry paths are drained.
5. Collect evidence before retiring v1; avoid deleting shared-environment queues during lab practice.

**Outcome to explain:** why is `pending=0` alone insufficient to delete v1? What happens if an old batch job still writes to v1 after cutover day?

### Lab D — Cleaning Up Orphan Durable Subscriptions

**Setup:** create a test durable subscription in the sandbox, then shut down the consumer **without calling unsubscribe**.

1. Publish new messages to the topic and inspect the test subscription's backlog.
2. Restart the client with **the same identity** and verify it still receives the messages.
3. Try changing the subscription ID and observe a new subscription appearing in the management view.
4. Return to the original ID to drain the backlog and perform a controlled retirement.
5. Unsubscribe the test name only after confirming no needed messages remain and no active consumers exist.

**Outcome to explain:** why is a subscription name part of resource lifecycle management rather than a random string generated at app startup?

## 14. Production Readiness Checklist for a Destination

- [ ] Name follows convention, stays stable across deploys, and contains no sensitive data or unintended wildcards.
- [ ] Catalog documents **owner**, producers, consumers/subscribers, destination kind, and contract/schema version.
- [ ] Explicitly separated **Classic queue/topic** vs. **Artemis address + routing type + queue**.
- [ ] Queue/topic is pre-provisioned, or auto-create policy is tightly scoped with clear justification.
- [ ] For topics, durable/shared subscription identities and modes are recorded and verified against the API/provider.
- [ ] Least-privilege permissions (`send`, `consume`, `create`, `delete`, `manage`) are applied for the exact broker.
- [ ] Routing, durability, retry, DLQ, expiry, TTL, and quotas are read back from the live broker.
- [ ] CI/CD validates that all application-referenced destinations exist in the catalog with matching types.
- [ ] Tested destination typos in sandbox, failover/reconnect as applicable, and inspected counters.
- [ ] Rollback and migration plans exist for new contract versions/names.
- [ ] Retirement criteria include halting writes, draining pending/in-flight/scheduled, handling DLQ/replay, and verifying subscriptions.
- [ ] Audit logging on create/delete, drift detection dashboards for ownerless destinations, and designated recovery owners are in place.

**Core rule:** A destination must be treated as a **contracted resource with a defined lifecycle**, not an arbitrary string literal in source code. Consistent naming prevents confusion; **pre-provisioning + readback** catches misconfigurations before real traffic hits; **verified retirement** protects messages that are still pending, in-flight, or held in subscriptions. When working with both ActiveMQ Classic and Artemis, always verify operations against the exact destination model and broker version.
