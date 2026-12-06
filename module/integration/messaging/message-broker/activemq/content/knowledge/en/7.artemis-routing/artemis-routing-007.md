# Policy-based auto-create and auto-delete for addresses and queues

> **Chapter:** Artemis Routing  
> **Focus:** **address-settings** configuration in Apache ActiveMQ Artemis to control when the broker auto-creates and auto-deletes **addresses** and **queues**; applicable to JMS queues/topics, development environments, and governed production deployments.

Having a queue appear right after the first send is convenient during experimentation. That same behavior can become a serious production incident: a single typo in a destination name is enough to create an unconsumed queue; or an overly broad auto-cleanup policy can delete a receiving stream needed to hold messages while an application is temporarily paused. Artemis lets you configure different choices **by address name pattern**, allowing one broker to support dynamic namespaces in a sandbox while requiring pre-declaration for critical business destinations.

This lesson goes straight into **mechanisms, conditions, configuration, and tests** to avoid two misconceptions: treating auto-create like instantiating a Java object, and treating auto-delete like a job that "deletes a queue the instant a consumer disconnects".

## 1. Goals and the targets affected by policy

After this lesson, you will be able to:

1. Independently explain the flags **auto-create-addresses**, **auto-create-queues**, **auto-delete-addresses**, **auto-delete-queues**, and how they relate.
2. Write **address-settings** for two namespaces: one dynamic area for experimentation and one production area requiring pre-provisioning.
3. Determine queue reclamation conditions based on **consumer count, message count, and delay**, while also checking in-flight or scheduled messages.
4. Distinguish broker auto-created queues, statically declared queues, admin-created queues, and JMS subscription queues.
5. Run Java/JMS hands-on labs triggering auto-create, observe object lifecycles, and verify auto-delete on the broker.
6. Diagnose queues that "refuse to disappear", queues that "unexpectedly vanish", and producers that "send successfully yet have no consumer".

### 1.1. Distinguish addresses and queues before enabling policies

In Artemis:

- **Address** is the message reception target associated with one or more routing types.
- **Queue** attaches to an address and holds messages for consumers to consume.
- **ANYCAST** typically distributes each message to one matching queue; consumers on the same queue compete to receive.
- **MULTICAST** typically distributes copies to each matching queue/subscription.

~~~text
Address: lab.auto.invoice.commands.v1     [ANYCAST]
    └── Queue: lab.auto.invoice.commands.v1
          └── Worker A

Address: orders.lifecycle.events.v1        [MULTICAST]
    ├── Queue: inventory-subscription
    └── Queue: notification-subscription
~~~

The pairs "address exists / queue exists" and "address can be deleted / queue can be deleted" **are not equivalent**. An address can exist even with zero queues; conversely, a queue cannot exist independently of its associated address. In JMS, creating a **Queue** or **Topic** object in Java code only creates a logical handle; creating server-side resources happens according to how the broker handles sends, receives, or subscription registrations under effective settings.

## 2. Auto-create and auto-delete configuration groups

In Artemis, these properties are typically declared under **address-settings** in broker config. Each **address-setting** carries a **match** attribute specifying its scope.

| Attribute | Primary effect | Operational question |
|---|---|---|
| **auto-create-addresses** | Allows Artemis to auto-create a non-existent address when an operation requires it and related conditions allow | Is sending to a new address name accepted? |
| **auto-create-queues** | Allows auto-creating a needed queue when the broker handles an eligible operation | If the address exists but the queue does not, does the broker auto-add the queue? |
| **auto-delete-queues** | Enables evaluating eligible queues for reclamation per policy | When a queue has no consumers and meets conditions, is it cleaned up? |
| **auto-delete-addresses** | Enables evaluating eligible addresses for reclamation once no dependent queues remain per conditions | After the last queue vanishes, is the address reclaimed? |
| **auto-delete-queues-delay** | Delay before evaluating queue deletion after conditions are met | Does it avoid deleting immediately during brief consumer restarts? |
| **auto-delete-queues-message-count** | Message count threshold for a queue to qualify for deletion evaluation | Is a queue that still holds backlog preserved? |
| **auto-delete-addresses-delay** | Delay before evaluating eligible empty address deletion | Is there enough buffer before removing an empty address? |

**Core point:** the name **auto-delete** does not promise deleting every empty queue. The broker also checks **resource origin and attributes** (e.g., whether auto-created or intentionally provisioned), count conditions, delays, and the management rules of the running Artemis version.

Some Artemis versions also provide **auto-delete-created-queues**, controlling auto-deletion of queues created through paths other than auto-create. Do not assume queues created via management API, static declaration, and JMS subscriptions share the same lifecycle merely because they share naming styles. When using extended attributes, verify against your exact broker version and inspect queue metadata in the management view.

### 2.1. Two creation flags produce four distinct combinations

| Auto-create address | Auto-create queue | Expectation upon encountering an unprovisioned destination |
|---|---|---|
| Off | Off | Requires address/queue to pre-exist; suits production governance |
| On | On | Can auto-provision both address and queue per configured protocol/routing |
| On | Off | May create the address yet **does not guarantee** a queue exists to receive messages |
| Off | On | Can create needed queues **on an existing address**, without creating new addresses |

These descriptions represent **policy capabilities**, not guarantees that every operation yields identical results. A JMS Queue send, an AMQP link, or a Core API consumer creation may trigger different destination creation paths. **Routing type** and permissions also decide success or failure. To verify, inspect **actual addresses, queues, and bindings** after the operation.

### 2.2. Address name patterns and policy selection order

Artemis typically uses dots to separate segments, with wildcards:

- **\***: one segment.
- **#**: zero or more segments, per Artemis wildcard config syntax.

For example, **match="lab.auto.#"** targets namespaces starting with **lab.auto**; **match="payments.#"** targets addresses in the payments domain. Wildcards in **match** only select policy scope; they do not mean the broker creates an address literally named "lab.auto.#".

When policies overlap, Artemis picks the matching address-setting using its version's wildcard algorithm. The safe practice is to **read back effective policies for concrete names** and avoid relying on hard-to-observe precedence assumptions.

## 3. Sample config: dynamic sandbox, pre-provisioned production

Suppose a team needs:

- **lab.auto.***: auto-create test destinations, auto-clean once no messages or consumers remain.
- **payments.***: owned payment queues, pre-declared, no auto-create or auto-delete.
- A dedicated Artemis instance for hands-on practice with appropriate permissions and persistence.

### 3.1. address-settings fragment

Place the following elements inside the **address-settings** section of Artemis **broker.xml**:

~~~xml
<address-settings>
    <!-- Dynamic namespace for sandbox, never for real business data -->
    <address-setting match="lab.auto.#">
        <auto-create-addresses>true</auto-create-addresses>
        <auto-create-queues>true</auto-create-queues>

        <default-address-routing-type>ANYCAST</default-address-routing-type>
        <default-queue-routing-type>ANYCAST</default-queue-routing-type>

        <auto-delete-queues>true</auto-delete-queues>
        <auto-delete-queues-delay>60000</auto-delete-queues-delay>
        <auto-delete-queues-message-count>0</auto-delete-queues-message-count>

        <auto-delete-addresses>true</auto-delete-addresses>
        <auto-delete-addresses-delay>120000</auto-delete-addresses-delay>
    </address-setting>

    <!-- Business namespace requiring controlled provisioning -->
    <address-setting match="payments.#">
        <auto-create-addresses>false</auto-create-addresses>
        <auto-create-queues>false</auto-create-queues>
        <auto-delete-addresses>false</auto-delete-addresses>
        <auto-delete-queues>false</auto-delete-queues>
    </address-setting>
</address-settings>
~~~

This is a **config fragment** to embed in a compatible Artemis **broker.xml**, not a full broker file. Both **60000** and **120000** delay values are in **milliseconds**. Broker scan schedules and execution timing mean deletion does not necessarily occur at millisecond 60,000 or 120,000 sharp.

**auto-delete-queues-message-count=0** requires the queue to reach **zero messages** before qualifying for deletion. When verifying, also check **delivering/in-flight** messages, scheduled deliveries, and queue metrics for your version. Do not rely on a single aggregate counter without knowing whether delivering messages are included.

**default-address-routing-type / default-queue-routing-type=ANYCAST** guides auto-creation when an operation omits routing type. Even so, how JMS Topic, AMQP, or Core clients specify destinations still affects routing; do not use an ANYCAST-default auto-create namespace to broadcast events needing **MULTICAST** without separate config and testing.

### 3.2. Pre-declaring production queues

Matching **payments.#**, declare the physical destination:

~~~xml
<addresses>
    <address name="payments.charge.commands.v1">
        <anycast>
            <queue name="payments.charge.commands.v1"
                   durable="true"/>
        </anycast>
    </address>
</addresses>
~~~

Now there are **two independent conditions**:

1. Policy forbids applications from auto-creating/auto-deleting payments destinations.
2. Address and queue **payments.charge.commands.v1** have been declared by an admin/provisioner.

Without condition 2, simply disabling auto-create does not produce a usable queue. Without condition 1, a producer typo like **payments.charges.commands.v1** can cause the broker to create a new destination, depending on user permissions and protocol.

### 3.3. Security remains a separate control layer

Auto-create/auto-delete flags **do not replace ACLs**. An application allowed to send to a namespace should not automatically have full permission to create or delete queues.

When designing Artemis permissions, check the appropriate permission set for your version, such as:

- **send**, **consume** for producers/consumers;
- **createAddress** and queue creation rights like **createDurableQueue**, **createNonDurableQueue** where dynamic creation/subscription is allowed;
- **deleteDurableQueue**, **deleteNonDurableQueue**, **deleteAddress**, **manage** restricted to roles that genuinely require them.

Never grant `manage` permission to a producer just to "fix a queue-not-found error". For dynamic namespaces, isolate a sandbox account with quotas and resource limits; for production, separate provisioning accounts from runtime application accounts.

## 4. When exactly do resources auto-appear?

Auto-creation is not necessarily triggered when Java code calls a method creating a Destination object.

~~~mermaid
sequenceDiagram
    participant P as Java JMS Producer
    participant B as Artemis Broker
    participant A as Address Registry
    participant Q as Queue Registry
    P->>P: createQueue("lab.auto.demo.commands.v1")
    Note over P: Creates client-side Destination handle
    P->>B: send(message)
    B->>B: Checks protocol, permissions, policy, routing
    alt Allowed to auto-create per config
        B->>A: Create address if missing
        B->>Q: Create/bind queue if needed and permitted
        B->>Q: Enqueue message
        B-->>P: send/commit result
    else Blocked by policy or permissions
        B-->>P: Error or protocol/operation-specific outcome
    end
~~~

**Exact creation time** depends on the path: producer send, consumer attach, JMS durable subscription, Core API/AMQP, or management operations. The diagram illustrates a common JMS Queue send path, without dictating that every implementation executes each step as a separate transaction.

### 4.1. Scenario A: neither address nor queue exists yet

Inside namespace **lab.auto.#**:

1. The application sends a persistent message to **lab.auto.demo.commands.v1**.
2. If client, routing, and ACLs allow, the broker can create an ANYCAST address and matching queue.
3. The message enters the queue; with no consumer yet, it waits there.
4. Check the management console to confirm **address name, queue name, routing type, durability, and auto-created flag**.

Common misconception: **send succeeding** does not prove a consumer exists. Verify queue bindings and actual message counts.

### 4.2. Scenario B: address exists, queue is missing

If **auto-create-addresses=false**, **auto-create-queues=true**, and the address already exists, an operation capable of triggering queue creation can still create the needed queue per policy. If the address does not exist, there is no basis to assume the operation succeeds automatically.

This is why you must inspect **both address and queue independently**, instead of only checking a JMS destination list on a dashboard.

### 4.3. Scenario C: right name, wrong routing type

An address created as **ANYCAST** does not automatically turn into publish/subscribe **MULTICAST** just because the application calls it "events". If producers and consumers use different protocols or routing hints, messages can land in an unintended queue or miss consumers.

Control rules:

- Dedicate separate namespaces and policies for command queues and event topics.
- For important messages, **pre-provision routing types** and subscription queues explicitly.
- Test both producer and consumer paths, inspecting queue bindings after sending.
- Do not assume an **events** suffix automatically causes Artemis to choose MULTICAST.

## 5. When exactly is a queue auto-deleted?

**Auto-create** and **auto-delete** are two separate decisions. An auto-created queue can persist indefinitely while consumers or messages remain; a manually declared queue may be exempt from auto-deletion even when flags in address-settings are enabled.

You can picture the evaluation flow as follows:

~~~mermaid
flowchart TD
    A["Queue exists"] --> B{"Is queue eligible for auto-delete?"}
    B -->|No| K["Keep queue"]
    B -->|Yes| C{"Any consumers / conditions unmet?"}
    C -->|Yes| K
    C -->|No| D{"Message count meets threshold?"}
    D -->|No| K
    D -->|Yes| E["Wait delay / broker scan cycle"]
    E --> F{"Re-check conditions"}
    F -->|No longer met| K
    F -->|Still met| G["Auto-delete queue"]
    G --> H{"Address eligible for auto-delete and zero queues left?"}
    H -->|No| I["Keep address"]
    H -->|Yes| J["Wait address delay then evaluate deletion"]
~~~

This diagram models condition logic, **not a complete internal algorithm**. Exact conditions also depend on queue attributes, how the queue was created, and broker version.

### 5.1. Queue has messages but zero consumers

Suppose queue **lab.auto.demo.commands.v1** holds 40 messages; all consumers shut down. With policy **auto-delete-queues-message-count=0**, the queue **is not eligible for deletion because backlog remains**.

This is an essential check when consumers go offline for a few minutes. Having auto-delete enabled does not mean a queue gets wiped immediately when a worker restarts.

### 5.2. Queue has zero messages but still has consumers

A consumer remains attached to the queue, even if idle. The queue normally does not qualify for auto-delete when deletion requires zero consumers. Do not confuse an **empty queue** with a **queue with no subscribers**.

### 5.3. Queue just emptied and consumer just closed

Once message count hits the threshold and consumer count reaches 0, the broker may begin evaluating/waiting for **auto-delete-queues-delay**. If a new worker reconnects, or a new message arrives before cleanup runs, conditions change and the queue remains.

Verify using the management view: consumer count, message count, auto-created status, creation timestamp, and queue binding. Do not run a quick send/receive test and conclude auto-delete "doesn't work".

### 5.4. Manually created queues or JMS durable subscriptions

Distinguish at least these cases:

| Origin | Lifecycle interpretation |
|---|---|
| **Auto-created queue** via auto-create | Normally targeted by auto-delete policy when conditions are met |
| **Queue statically declared in broker.xml** | Intended for long-lived operations; not automatically deleted merely when consumers stop |
| **Queue created via admin tool / Core API** | May carry specific auto-delete flags or attributes; check **auto-delete-created-queues** and queue metadata |
| **JMS non-durable topic subscription** | Receiving destination tied to subscription/consumer lifecycle; broker may clean it up per subscription rules |
| **JMS durable topic subscription** | Must persist across subscriber offline periods per contract; do not assume it gets deleted like a non-durable subscription |

For **durable subscriptions**, JMS **unsubscribe** differs completely from **closing a consumer**. Closing only stops receiving; unsubscribe cancels the subscription identity when eligible, which can discard the subscriber's backlog. Do not use auto-delete as a substitute for deliberate durable subscription lifecycle management.

### 5.5. Addresses can remain after a queue is deleted

**auto-delete-addresses** normally evaluates dynamically created addresses once **no dependent queues** remain, after the configured delay. An address with static queues or other subscriptions **is not empty** just because one queue was deleted.

When investigating "queue vanished yet address remained", check:

- Was the address auto-created or manually provisioned?
- Are other queues still bound to the address?
- Has `auto-delete-addresses-delay` elapsed?
- Did any producer/consumer operation recreate the address/queue?
- Is a dynamic subscription or protocol/cluster mechanism holding a binding?

Do not force-delete an address to "tidy up" while active subscriptions or queues still use it.

## 6. Artemis lab: auto-create, consume, then auto-reclaim

### 6.1. Preparation

Use **an Artemis broker dedicated to testing** with the **lab.auto.#** configuration from Section 3 and persistence active. Prepare:

- JDK/Maven matching your **Artemis JMS client** version.
- Client library **org.apache.activemq:artemis-jms-client** using the **javax.jms** API matching the sample code. If your project uses Jakarta Messaging, select the corresponding Jakarta client and change all imports to **jakarta.jms**.
- A lab account permitted to connect/send/consume and create destinations under **lab.auto.#**; do not use production admin credentials.
- Environment variables **MQ_URL**, **MQ_USER**, **MQ_PASSWORD**; URL **tcp://localhost:61616** only applies if the broker has that acceptor open.
- Management console or management API to inspect **addresses, queues, consumerCount, messageCount, routingType, and autoCreated** if exposed by your version.

**Do not** test auto-creation in the payments namespace or delete any queue outside the sandbox.

### 6.2. Java producer/consumer using a stable destination identifier

~~~java
import java.util.UUID;
import javax.jms.ConnectionFactory;
import javax.jms.DeliveryMode;
import javax.jms.JMSConsumer;
import javax.jms.JMSContext;
import javax.jms.Message;
import javax.jms.Queue;
import javax.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class AutoDestinationLab {
    private static final String DEST = "lab.auto.demo.commands.v1";

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException("Use: send | consume");
        }

        String url = required("MQ_URL");
        String user = required("MQ_USER");
        String password = required("MQ_PASSWORD");
        ConnectionFactory factory = new ActiveMQConnectionFactory(url);

        try (JMSContext context = factory.createContext(
                 user, password, JMSContext.SESSION_TRANSACTED)) {

            // This is a JMS handle; the call itself is not
            // an admin command creating a physical server queue.
            Queue queue = context.createQueue(DEST);

            if ("send".equals(args[0])) {
                TextMessage msg = context.createTextMessage(
                    "{\"job\":\"index-document\",\"documentId\":\"doc-42\"}");
                String eventId = UUID.randomUUID().toString();
                msg.setStringProperty("eventId", eventId);

                context.createProducer()
                    .setDeliveryMode(DeliveryMode.PERSISTENT)
                    .send(queue, msg);

                context.commit();
                System.out.println("SEND COMMITTED: " + eventId);
            } else if ("consume".equals(args[0])) {
                try (JMSConsumer consumer = context.createConsumer(queue)) {
                    Message msg = consumer.receive(5000);
                    if (msg == null) {
                        System.out.println("No message within 5 seconds");
                        return;
                    }

                    System.out.println("RECEIVED: "
                        + msg.getStringProperty("eventId"));
                    // Lab: simulate successful processing.
                    // In real apps, commit idempotent business work before JMS ack.
                    context.commit();
                    System.out.println("RECEIVE COMMITTED");
                }
            } else {
                throw new IllegalArgumentException("Use: send | consume");
            }
        }
    }

    private static String required(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing env: " + name);
        }
        return value;
    }
}
~~~

**Java compatibility:** **String.isBlank()** requires Java 11 or later. If running JDK 8 for legacy clients, replace with **value.trim().isEmpty()**. Newer Artemis clients use Jakarta Messaging instead of javax; choose the matching dependency and never mix namespaces.

The program **implements no delete calls**; deletion must be performed by the broker per policy while observed via management tools.

### 6.3. Step-by-step verification scenario

**Step 1 — State before sending.** Use the console/management view to verify neither address nor queue **lab.auto.demo.commands.v1** exists yet. If they remain from a previous run, use an authorized fresh test namespace or perform sandbox cleanup; never claim "auto-create" for pre-existing resources.

**Step 2 — Send one message.** Run the program with argument **send**. Verify the address and queue appear with ANYCAST routing. Observe message count increase with zero consumers. If the client errors, check **ACLs, protocol, effective match, auto-create flags, and routing**.

**Step 3 — Keep consumers off, retain backlog.** Do not run **consume** yet. Wait longer than the configured **auto-delete-queues-delay**, then inspect state again. With message count above threshold 0, the queue must remain preserved per lab policy. This verifies the offline-consumer case.

**Step 4 — Receive and commit.** Run **consume** once. Verify the message is received and the JMS transaction commits. After the process exits, consumer count must return to 0; message count and delivering count must meet expected conditions.

**Step 5 — Observe queue cleanup.** Poll state periodically after the configured delay. Once the broker evaluates eligibility, the auto-created queue can be deleted. Only after the last queue on the address disappears can the auto-created address be evaluated for deletion after **auto-delete-addresses-delay**.

**Step 6 — Send again.** Run **send** again after confirming the old queue/address vanished. Provided auto-create remains enabled with no policy drift, the broker recreates resources on demand. Verify this is a fresh creation rather than a message "restored" from the old queue.

### 6.4. Expected results table

| Time | Queue | Pending messages | Consumers | Explanation |
|---|---|---|---|---|
| Before lab | Absent | None | None | No creation-triggering operation occurred yet |
| After **send** | Present | 1 | 0 | Resources can be auto-created, message enqueued |
| Waiting before receive | Present | 1 | 0 | Threshold messageCount=0 not met |
| After **consume + commit** | Present before cleanup | 0 | 0 | Now eligible for deletion evaluation |
| After delay and eligible scan | May be gone | 0 | 0 | Depends on scan schedule, version, and queue origin |
| After address delay, if no queues remain | Address may be gone | — | — | Only deletes addresses eligible for auto-delete |

If the queue is not deleted, **that is data to investigate**, not a reason to immediately escalate manual delete permissions. Check autoCreated, message count, consumer count, effective config, delay duration, and Artemis version.

## 7. Control lab: disabling auto-create for production destinations

To prove the difference between a **JMS handle** and a **broker resource**, run a control experiment in a test environment using namespace **payments.#**.

1. Pre-provision **payments.charge.commands.v1** using the config from Section 3.2.
2. Run the same Java program targeting that exact name: send/consume work when ACLs are properly granted.
3. In the sandbox, change the name to **payments.charges.commands.v1**, an unprovisioned destination.
4. Try sending and record the client/broker error or behavior. **Do not assume every version returns the exact same exception class or fails at the same moment**.
5. Check the management view: no new address/queue should appear from the typo when policy and permissions are properly locked down.
6. Switch back to the valid name, confirm normal flow works, and revert all test changes.

If test #4 still creates a new resource, investigate **which address-setting actually matched**, whether overlapping wildcard policies exist, and whether the credentials permit creation through management/protocol paths.

### 7.1. Testing two "half-automatic" states

Create two isolated test configs without overlapping production:

- **Address provisioned, queue missing**, **auto-create-queues** on, **auto-create-addresses** off: observe whether JMS Queue or Core consumer operations create the queue on the existing address.
- **Address missing**, **auto-create-addresses** on, **auto-create-queues** off: check whether the address appears without a bound queue for messages to persist in.

Record **client type, protocol, routing type, username, triggering operation, and actual outcome**, because one observation does not generalize across all broker paths.

## 8. JMS Topics and durable subscriptions: the easiest place to misconfigure

Auto-create and auto-delete are riskiest when combined with **MULTICAST** and dynamic subscriptions. With a topic, the event-publishing address may pre-exist, while **subscription queues** appear only when subscribers register.

~~~text
Address: orders.lifecycle.events.v1     MULTICAST
  ├── Inventory subscription queue (durable)
  ├── Notification subscription queue (durable)
  └── Reporting subscriber temporary queue (non-durable)
~~~

### 8.1. Closing a consumer does not mean deleting a subscription queue

- **Non-durable subscribers** typically tie to the consumer/connection lifecycle; the broker can reclaim their queue once unused per provider rules.
- **Durable subscribers** exist specifically to retain messages while consumers are offline; closing a connection **is not an unsubscribe operation**.
- **Shared durable subscriptions** let multiple consumers share one subscription when supported by the JMS version/provider; do not assume every instance creates a brand-new durable subscription.
- Disabling auto-create-queues on a topic address can impact clients attempting to **create new durable subscriptions**. Pre-provision or grant subscription-queue creation rights appropriately for your product, API, and version.

### 8.2. Exercise to recognize both lifecycles

1. Provision MULTICAST address **lab.events.v1** and configure sandbox policies per lab goals.
2. Create a **non-durable** subscriber, publish a message, and close the subscriber.
3. Observe how the subscription queue is created and removed per client/broker mechanics.
4. Create a **durable** subscriber with a stable **clientID** and **subscription name**; receive one message, then disconnect.
5. Publish more messages while the subscriber is offline; inspect the durable subscription's backlog.
6. Reconnect with **the same identity** and drain the backlog.
7. Call **unsubscribe** only after confirming no data needs to be kept in the lab environment.

**Success criteria:** explain why an auto-delete policy for dynamic queues cannot be used as proof that a durable subscription no longer exists, and why changing subscription names per pod creates orphaned backlogs.

## 9. Explaining three common incidents

### 9.1. Proliferating auto-created queues due to typos

**Symptom:** the broker shows **lab.auto.order.command.v1**, **lab.auto.orders.command.v1**, and **lab.auto.order.commands.v1** even though the application only has one business stream.

**Likely causes:** auto-create enabled on a broad namespace; producers hold destination-creation permissions; destination names are free-form strings in code/config; app lacks catalog validation.

**Remediation:**

1. Trace which producer or consumer references each name and stop further invalid creations.
2. Identify which queues hold backlog, in-flight messages, or related DLQs; never delete all queues merely because names look "strange".
3. Standardize names via a shared catalog/constants and CI validation.
4. In production, pre-provision and restrict auto-create; in sandbox, tightly scope namespaces, quotas, and auto-delete.
5. Clean up stray queues **only after** deciding how to handle all remaining messages.

### 9.2. Queue "refuses to auto-delete"

**Symptom:** **auto-delete-queues=true** is set and consumers left long ago, yet the queue still shows up.

**Diagnostic flow:**

~~~text
Does the queue match the intended namespace / address-setting?
    ↓
Is it marked auto-created or eligible for auto-delete?
    ↓
Is consumer count truly 0?
    ↓
Does message count satisfy auto-delete-queues-message-count?
    ↓
Are there delivering / scheduled / redelivery messages or special subscriptions?
    ↓
Have auto-delete-queues-delay and the scan cycle elapsed?
    ↓
Is any client reconnecting or auto-recreating the queue?
    ↓
If still unclear: inspect broker logs, management metadata, and
exact behavior of your Artemis version.
~~~

Do not "fix" this by raising the message count threshold high. Allowing queues with backlog to be deleted can destroy business messages; do that only in an isolated test with disposable data.

### 9.3. Queue "lost" after worker restart

**Symptom:** a worker stops and restarts only to find the queue gone, or the producer waits for queue recreation.

Possibilities to verify: the queue was eligible for auto-delete, emptied out, hit zero consumers with too short a delay; or an admin deleted it; or the app connected to a different broker/environment.

**Improvements:**

- Critical business queues: statically provision, lock down auto-delete, configure durable and storage.
- Short-lived dynamic queues: use a reasonable delay to avoid constant create/delete churn during rolling deployments.
- All queues: log destination name, address, broker endpoint, queue ID where available, and lifecycle reason.
- Do not treat **persistence** as protection against policy-based deletion: when a queue is validly deleted, messages having been persistent does not make the queue resurrect with its backlog.

## 10. Observability and resource limits for auto-create

When allowing runtime dynamic queue creation, risk is not just message volume; **the count of addresses and queues** also impacts metadata, memory, storage, and operability.

| Metric / signal | Purpose |
|---|---|
| Total addresses/queues per namespace | Detect destination explosion |
| Auto-created queues with no owner | Find typoed or abandoned queues |
| Queue count, consumer count, message count | Check auto-delete preconditions |
| Delivering/in-flight, scheduled, redelivery | Avoid assuming a queue is empty while work remains |
| Oldest message age and backlog | Detect queues lacking healthy consumers |
| Journal/paging/disk usage | Track destination/message footprint |
| Creations/deletions per minute | Detect churn from restarts or overly short delays |
| Auth/authorization failures | Catch clients trying to create unauthorized destinations |

In production, comparing a **destination catalog** against live broker state is valuable, while allowing valid provider-created internal queues and subscriptions. Never build an automated reaper that blindly deletes any queue "missing from the catalog".

**Recommended sandbox alerts:** new queue creation rate exceeding baseline, message age rising while consumer count is 0, or a single producer spawning multiple distinct names within one minute. Base thresholds on each environment's baseline and quotas.

## 11. Safe policy rollout plan

Never flip auto-create and auto-delete across a broker carrying live backlog all at once. A verified rollout procedure:

1. **Inventory:** export addresses, queues, routing types, auto-created flags, consumer counts, message counts, and owners for the target namespace.
2. **Classify:** durable business queues, JMS durable subscriptions, non-durable subscriptions, temporary/dynamic queues, and system queues (DLQ/expiry).
3. **Design:** define separate policies for dynamic vs. pre-provisioned namespaces; avoid overly broad wildcards affecting existing destinations.
4. **Test:** run send/consume, offline consumer, restart, backlog retention, typo, recreation, and durable subscriber labs.
5. **Pre-provision:** manually create production addresses/queues that apps must access once auto-create is turned off.
6. **Deploy config:** follow your Artemis version's config update workflow and verify policies took effect; never assume saving the file applied changes automatically.
7. **Readback:** verify names and effective policies; test with least-privilege producer/consumer credentials.
8. **Monitor:** track new destination counts, broker logs, backlogs, DLQ, app errors, and reconnect behavior.
9. **Controlled retirement:** when removing legacy queues, confirm producers stopped and pending/in-flight/scheduled/redelivery items are handled before issuing explicit delete commands.

### 11.1. Policy selection matrix by workload

| Workload type | Auto-create | Auto-delete | Rationale |
|---|---|---|---|
| **Critical payment, order, fulfillment queues** | Usually off; pre-provision | Usually off | Backlog must survive consumer offline/restarts |
| **Sandbox test work queues** | Can enable under dedicated prefix | Can enable with messageCount=0 and delay | Reduces setup friction while preventing unbounded clutter |
| **JMS durable subscriptions** | Design per API/provisioning/ACL | Do not infer from dynamic queue policy; manage unsubscribe | Must retain state while offline |
| **Non-durable topic subscribers** | Per client subscription mechanics | Normally tied to subscription lifecycle | Not meant to hold offline backlog |
| **Temporary reply queues** | Per temporary destination API | Tied to connection/destination lifecycle | Never substitute for business queues |
| **DLQ or expiry queues** | Pre-create with clear owner | Avoid arbitrary auto-deletion | Hold failed data needing investigation and replay |

This table is a **design guide**, not the default settings of every Artemis version.

## 12. Capstone scenario exercise

An order-processing system runs on Artemis. Developers enabled auto-create/auto-delete globally via a broad wildcard. Overnight, the payment service shuts down 15 minutes for an upgrade; one producer typos a queue name, one consumer fails repeatedly, and the system has a durable subscription receiving inventory events.

Design the following changes:

- Payment queue **payments.charge.commands.v1** is pre-provisioned and cannot disappear when consumers disconnect.
- Namespace **lab.auto.#** still permits dynamic creation, yet cleans up with an appropriate delay once truly empty and unconsumed.
- Typo **payments.charges.commands.v1** does not spawn a new production queue.
- DLQ and expiry queues remain governed; auto-delete policies do not accidentally reclaim them.
- The inventory durable subscription is not destroyed by pod restarts and does not change identity across deploys.
- Metrics distinguish **unrouted**, **enqueued**, **in-flight**, **acked**, **moved to DLQ**, and **deleted queues**.

**Required deliverables:**

1. Two **address-settings** snippets by namespace and one production **addresses** declaration snippet.
2. Queue classification table: origin, owner, auto-delete eligibility, and pending data status.
3. Lab results before/after send, consume, delay expiration, and re-auto-create with management observations.
4. Explanation of why **messageCount=0** and **consumerCount=0** alone are insufficient to justify deleting every queue.
5. Rollout, rollback, and monitoring plan for changing policies on a broker holding live data.

### Quick self-check

- **Can auto-delete-addresses be enabled while auto-delete-queues is disabled?** Yes, the flags are independent. However, an address that still has queues will not vanish merely because auto-delete-addresses is on.
- **Does disabling auto-create-queues stop pre-provisioned queues from receiving?** No. The flag governs creating **new queues**; existing queues still receive if routing/ACLs and broker are healthy.
- **Is AUTO_ACKNOWLEDGE related to auto-delete-queues?** Indirectly: acking completes messages so message count can reach the threshold; it is not an immediate "delete queue now" signal.
- **With auto-delete-queues-message-count=0, are unacked messages guaranteed safe from deletion?** Never make absolute claims from a single attribute; understand metrics, queue types, settings, transactions, and version behavior.
- **Does JMS createQueue guarantee creating a queue in Artemis?** No. It creates a client-side handle; physical queue existence depends on operations, protocol, policies, and permissions.
- **Are Artemis configurations identical to ActiveMQ Classic?** No. The **address-settings** attributes here belong to **Artemis**; Classic uses a different destination management model and cannot copy this XML.

**Conclusion:** Auto-create helps brokers accept dynamic destinations conveniently; auto-delete helps clean up **eligible resources**, yet both are safe only when bounded by **namespace, queue origin, consumer/message state, delays, routing types, and permissions**. For critical JMS streams, pre-provision addresses/queues, verify actual effective settings, and manage durable subscriptions intentionally. Every auto-cleanup change needs a test proving **retained messages are not lost when consumers pause temporarily**.
