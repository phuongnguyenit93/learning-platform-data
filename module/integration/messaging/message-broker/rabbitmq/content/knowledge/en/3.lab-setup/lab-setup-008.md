# Declaring Your First Exchange, Queue, and Binding via the RabbitMQ UI

## 1. Objectives of This Lab

In asynchronous messaging architectures, applications typically **publish messages to an exchange**, RabbitMQ **uses bindings to route them into queues**, and consumers then pull messages to process. This lab constructs that path directly in the **RabbitMQ Management UI**, helping you visualize the topology before writing publishers and consumers in Java or Spring AMQP.

After completing this lab, you will be able to:

1. Log in to the RabbitMQ Management UI and select the right **virtual host (vhost)**.
2. Create a clearly named **direct exchange**.
3. Create a **queue** and understand the durable, auto-delete, and type options.
4. Create a **binding** from the exchange to the queue with a binding key.
5. Publish a test JSON message to the exchange, match the routing key, and verify the message appears in the queue.
6. Diagnose errors caused by missing exchanges/queues/bindings, access permissions, or UI message-retrieval actions.

**Scope:** This is a UI-based topology exploration lab. Features such as publisher confirms, manual consumer acknowledgements, retries, dead-lettering, quorum queues, and cluster operations are covered in depth in their dedicated labs. Before moving to production, configure those guarantees per your business requirements.

## 2. Expected Outcome: One Complete Message Path

We simulate an order service emitting an event when an order is created. Use **the exact same set of names** throughout the lab:

| Component | Lab Value | Role |
|---|---|---|
| Vhost | `/` (or the lab vhost provided by your instructor) | Namespace holding exchanges, queues, bindings, and permissions. |
| Exchange | `lab.orders.x` | Entry point where publishers send messages. |
| Exchange type | `direct` | Matches routing key against binding key **exactly**. |
| Queue | `lab.orders.created.q` | Holds messages waiting for consumer processing. |
| Binding key | `orders.created` | Rule linking the exchange to the queue. |
| Routing key on publish | `orders.created` | Value attached to **each publish** so the broker can route it. |
| Sample payload | JSON containing `eventId`, `orderId`, `eventType` | Business content stored in the queue. |

```mermaid
flowchart LR
    P["Management UI<br/>Publish message"] -->|"exchange=lab.orders.x<br/>routing key=orders.created"| X{"Direct exchange<br/>lab.orders.x"}
    X -->|"Binding key:<br/>orders.created"| Q[("Queue<br/>lab.orders.created.q")]
    Q -->|"Get messages<br/>or Java consumer"| C["Read / process"]
```

Initially, this lab has **no Java consumer running**. Therefore, a successfully published and routed message normally sits in the **Ready** state inside the queue. Using *Get messages* in the Management UI to inspect the payload provides visual verification.

> **Core rule:** With a direct exchange, a message with `routing key = orders.created` enters a queue bound with `binding key = orders.created`. Declaring a queue without binding it to an exchange **does not automatically create a path** for messages.

## 3. Preparing the Management Environment

### 3.1. Prerequisites

- RabbitMQ is running with the **management plugin/UI** enabled.
- A browser can reach the Management UI URL, usually `http://localhost:15672` locally. **Port 15672** serves the management UI/API; **port 5672** typically serves AMQP connections from applications.
- A RabbitMQ account with UI access and sufficient **configure**, **write**, and **read** permissions on the lab vhost.
- No pre-existing resources with the same names and conflicting definitions. If any already exist, inspect their settings before editing.

If your class or organization already provides RabbitMQ, use the assigned URL, credentials, and vhost. You do not need to launch another broker.

### 3.2. Optional: Running RabbitMQ Management with Docker Locally

If Docker is installed and no RabbitMQ is running yet, you can launch a container for a **local lab**:

```powershell
docker run -d --name rabbitmq-ui-lab `
  -p 127.0.0.1:5672:5672 `
  -p 127.0.0.1:15672:15672 `
  -e RABBITMQ_DEFAULT_USER=labadmin `
  -e RABBITMQ_DEFAULT_PASS=lab-local-password `
  rabbitmq:4-management
```

This command uses PowerShell's **backtick** line continuation at the end of each line and sets a sample password **strictly for local use**. On Linux/macOS, write it on one line or use the appropriate shell line-continuation character. Mapping `127.0.0.1` restricts access from outside the machine. In shared environments, use proper secrets, TLS, and granular authorization; never copy sample passwords into real systems.

Open `http://localhost:15672` and log in with `labadmin` / `lab-local-password`. If the container isn't ready yet, check logs with `docker logs rabbitmq-ui-lab` and retry once the broker finishes booting.

**Data note:** Without a mounted storage volume, removing the container will erase lab topology and messages. Stopping/starting a container is not the same as removing it; perform deletions deliberately.

### 3.3. Navigating the Management UI

Labels may differ slightly across RabbitMQ versions, though you will typically find these areas:

| UI Area | What to Look For | Used in Which Step? |
|---|---|---|
| **Overview** | Broker status, total queues, connections, and messages. | Confirm the broker is running. |
| **Exchanges** | Exchange list, add new exchange section. | Step 1 and publish testing. |
| **Queues and Streams** (or **Queues**) | Queue list, add new queue section, message counts. | Step 2 and result verification. |
| **Admin** | Users, virtual hosts, permissions, policies if authorized. | Managing vhosts/permissions as needed. |

Resources in the following steps must belong to the **same vhost**. The `/` vhost is the default vhost name, **not a URL path separator**.

## 4. Step 1 — Create the Exchange via the UI

1. Select the **Exchanges** tab.
2. Locate **Add a new exchange** or the create-exchange button.
3. Select vhost `/` if the form displays a vhost dropdown.
4. Enter the values below, leave arguments blank, and confirm with **Add exchange** / **Create**.

| UI Field | Value | Explanation |
|---|---|---|
| **Name** | `lab.orders.x` | Exchange name in the selected vhost. |
| **Type** | `direct` | Matches routing key against binding key for equality. |
| **Durability** / **Durable** | **Durable** / enabled | Preserves the exchange definition across broker restarts. |
| **Auto delete** | Disabled | Prevents the exchange from deleting itself automatically. |
| **Internal** (if shown) | Disabled | Allows publishers to send directly to this exchange. |
| **Arguments** | Blank | This lab needs no alternate exchange or extended arguments. |

**Verification:** `lab.orders.x` appears in the list with **Type = direct** and **Durable** set accordingly. Click the exchange name to open its details page. At this point **Bindings** does not yet need a binding to the lab queue.

### Why Choose `direct`?

Because `orders.created` is an exact key, a direct exchange demonstrates a **one publish key matches one binding key** relationship without introducing wildcards. Later you can use `topic` for patterns like `orders.*` or `orders.#`, and `fanout` to broadcast to multiple queues regardless of routing key.

An exchange **is not a queue**: messages are published to an exchange, and the broker decides the target queue(s). Creating an exchange alone does not yet provide anywhere to store messages.

## 5. Step 2 — Create the Queue via the UI

1. Select **Queues and Streams** or **Queues**.
2. Locate **Add a new queue** or the create-queue button.
3. Select the same `/` vhost used for the exchange.
4. Declare the queue per the table and click **Add queue** / **Create**.

| UI Field | Lab Value | Explanation |
|---|---|---|
| **Name** | `lab.orders.created.q` | Queue holding new order messages. |
| **Type** | **Classic**, if UI prompts for type | Basic queue type for learning routing; some versions default based on vhost. |
| **Durability** / **Durable** | **Durable** / enabled | Preserves queue definition on broker restart. |
| **Auto delete** | Disabled | Queue does not auto-delete when consumers disconnect. |
| **Exclusive** (if shown) | Disabled | Does not tie the queue to a single connection. |
| **Arguments** | Blank | No TTL, dead-letter, or max-length limits configured yet. |

If the UI offers a queue type selector and your environment defaults to another type, **explicitly choose Classic** for consistent behavior. If your admin environment forbids classic queues or locks the type, use the instructor-provided type and note any differences. Never try to force-convert a live classic queue into a quorum queue in place: that requires a proper migration plan.

**Verification:** `lab.orders.created.q` appears in the list. Open its details page to confirm name, vhost, durability, and type. Before publishing, **Ready** is normally 0.

### Does a Durable Queue Mean Messages Cannot Be Lost?

No. `durable=true` primarily ensures the **queue definition** survives restarts. **Message** durability also depends on message persistence (`delivery_mode=2` for the relevant delivery path), publisher confirms, the queue type's storage engine, and the failure modes tolerated. This lesson focuses on building topology; never take a single UI Publish click as proof of end-to-end reliability.

## 6. Step 3 — Create a Binding from the Exchange to the Queue

This is the crucial step that completes the route.

1. Return to **Exchanges** and open **`lab.orders.x`**.
2. Locate **Bindings** on the exchange details page.
3. In the add-binding area (usually **Add binding from this exchange**), choose **To queue**.
4. Enter the following details and click **Bind**.

| UI Field | Value |
|---|---|
| **Destination type** | `Queue` |
| **Destination** / **To queue** | `lab.orders.created.q` |
| **Routing key** / **Binding key** | `orders.created` |
| **Arguments** | Leave blank |

Depending on the UI version, you can alternatively open the **queue** details page and add a binding **from exchange** with the exact same values. Both represent the same relationship:

```text
exchange: lab.orders.x
    -- binding key: orders.created -->
queue:    lab.orders.created.q
```

**Verification:** the bindings list on the exchange or queue shows a link from `lab.orders.x` to `lab.orders.created.q` with key `orders.created`. Verify all three parts; matching the queue name in a different vhost or with a different binding key will still fail.

### A Binding Key Is Not a Per-Message Routing Key

`orders.created` on the binding is a **topology rule stored on the broker**. When publishing, you enter `orders.created` into the **Routing key** field of a **specific message**. RabbitMQ compares the two during routing; they are not auto-synced and can differ. With a direct exchange, if a publisher sends `orders.cancelled` without a matching binding key, the message **will not reach** the lab queue.

## 7. Step 4 — Publish a JSON Message Directly in the UI

Once the binding is in place, send a simulated event:

1. Open **Exchanges → `lab.orders.x`**.
2. Scroll to **Publish message**.
3. Set **Routing key** to `orders.created`.
4. Paste the JSON payload below into **Payload**.
5. If the UI provides **Properties**, you may set `content_type` to `application/json`. You can leave properties at defaults on your first run to focus on routing; JSON is still just bytes sent by the application.
6. Click **Publish message** once.

```json
{
  "eventId": "evt-lab-001",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "orderId": "ORD-LAB-001",
  "customerId": "CUS-LAB-01",
  "totalAmount": 250000,
  "currency": "VND"
}
```

**Expected result:** the UI reports that the publish succeeded. Return to `lab.orders.created.q` and refresh if needed; with no consumer running, the **Ready** message count typically increments by 1.

> **Limitation of the Publish button:** A UI confirmation message is not proof that a consumer processed the message. If the binding does not match, sending to an existing exchange does not guarantee a message lands in the target queue. Always inspect the actual queue and bindings.

### Message Properties You Can Try Later

Once basic publishing succeeds, you can experiment with properties such as `message_id`, `content_type`, and `delivery_mode=2` in the UI form's expected format. These apply to **each message**, unlike `durable` on an exchange or queue. If your UI version expects a JSON object for properties, follow the form's guidance; never edit exchange/queue **Arguments** to simulate message properties.

## 8. Step 5 — Inspect the Message in the Queue

1. Open **Queues and Streams/Queues**.
2. Select **`lab.orders.created.q`**.
3. Observe **Ready**, **Unacked**, and **Total** (exact labels may vary).
4. Locate **Get messages**. Request **1 message** on your first check.
5. Carefully review the **Ack mode** or **Requeue** dropdown before clicking **Get Message(s)**.

| Retrieval / Ack Option in UI | Effect to Understand |
|---|---|
| **Requeue** / mode returning message to queue | Ideal when you want to peek at the payload and keep it for a consumer later; may affect delivery order and redelivery metadata. |
| **Ack, no requeue** | Broker treats the retrieved message as acknowledged and removes it from the queue. Use to consume test messages. |
| **Reject/Nack, no requeue** | Broker rejects the delivery; if a dead-letter topology is configured, the message may move there, otherwise it may be discarded. |

Exact labels and options vary by RabbitMQ Management UI version. **Do not pick an Ack mode randomly**: if you only want to read the payload, choose the requeue option if provided, or accept that reading will consume the message and republish when needed.

A successful retrieval shows the JSON payload along with metadata such as routing key, exchange, and headers/properties if present. Example:

```text
Payload:
{"eventId":"evt-lab-001","eventType":"OrderCreated",...}

Exchange:    lab.orders.x
Routing key: orders.created
Queue:       lab.orders.created.q
```

**Important observation:** `Ready = 1` before clicking Get and `Ready = 0` after fetching with ack/no-requeue is normal behavior. If you choose requeue, the message may remain in `Ready` afterward. Never conclude a queue lost a message from a single metric snapshot without knowing which Get mode was used.

### What Do Ready and Unacked Tell You?

- **Ready:** messages sitting in the queue waiting to be delivered. With a valid binding and no consumer, test messages appear here.
- **Unacked:** messages delivered to a consumer using manual acknowledgement that haven't been acknowledged yet. This typically rises while consumers are actively processing, not merely from viewing the queue page.
- **Total:** typically reflects the sum of the two groups above, depending on UI display and sampling timing.

The Management UI refreshes stats periodically; use **Refresh** and re-check before drawing conclusions. If a Java/Spring AMQP consumer is already running on the queue, it can fetch and ack messages fast enough that Ready drops to 0 immediately after publishing.

## 9. Mini-Experiment: Changing the Routing Key to See Bindings in Action

Once the happy path works, try **one more publish** to the same exchange `lab.orders.x`, changing only the routing key:

```text
Routing key: orders.cancelled
Payload:     {"eventId":"evt-lab-002","eventType":"OrderCancelled","orderId":"ORD-LAB-001"}
```

Because the exchange is **direct** and only has binding key `orders.created`, the `orders.cancelled` message **is not routed** to `lab.orders.created.q`. There may not be a prominent error popup on publish: behavior depends on the mandatory flag/returned message settings and the UI.

Next, verify the rule in either of two ways:

1. **Change the next publish's routing key back to `orders.created`**: the new message enters the queue without editing topology.
2. **Add a new binding** from the exchange to the queue with binding key `orders.cancelled`, then re-publish the cancelled message: now the queue receives it too.

This directly demonstrates that **the routing key belongs to a single publish**, whereas **the binding key is a routing configuration stored on the broker**.

| Attempt | Routing Key | Existing Bindings | Expected in `lab.orders.created.q`? |
|---|---|---|---|
| A | `orders.created` | `orders.created` | Yes. |
| B | `orders.cancelled` | Only `orders.created` | No. |
| C | `orders.cancelled` | Added `orders.cancelled` | Yes. |

To restore the lab to its initial state, remove the **extra binding** `orders.cancelled` after the experiment while keeping `orders.created`.

## 10. Common Errors and Root-Cause Identification

| Symptom | Causes to Check | Action in the UI |
|---|---|---|
| Cannot reach `localhost:15672` | Broker/container stopped, plugin disabled, wrong port map, port busy, or different URL. | Check RabbitMQ/Docker status, URL, and assigned port; do not confuse 5672 with 15672. |
| Signed in, but queue/exchange missing | Wrong vhost selected or list filtered; insufficient permissions. | Check vhost selector/details, clear filters, and verify user permissions. |
| Cannot create exchange or queue | Missing `configure` permission, duplicate name with mismatched properties, invalid arguments. | Read the error message; compare Type, Durable, and Arguments of existing resources. |
| Cannot create binding | Typo in queue name, exchange in another vhost, or missing permissions. | Pick the right destination and confirm both resources live in the same vhost. |
| Publish reports success, yet Ready stays 0 | Routing key mismatch; missing binding; another consumer consumed it; TTL/limit or stale UI. | Inspect Bindings, publish routing key, consumers, and queue metrics; publish a message with a new ID if needed. |
| Message exists, yet Get shows nothing | Get ran on wrong queue/vhost, another consumer took it, or an earlier Get consumed it. | Open the right queue, check stats before/after Get, and inspect consumer connections. |
| Exchange/queue vanishes after restart | Declared transient/auto-delete, or resource/container removed. | Check Durable, Auto delete, and container/vhost lifecycle. |
| `PRECONDITION_FAILED` / 406 error | Redeclared a resource with non-matching attributes. | Inspect existing definition; plan topology migrations carefully instead of deleting queues with live data. |
| `ACCESS_REFUSED` / unauthorized | User lacks configure/write/read or vhost access. | Use the proper lab account; have an admin check exact permissions. |

**Quick diagnostic sequence:** same vhost → exchange exists → queue exists → binding matches → publish routing key matches → Ready/Unacked and consumers → Get/Ack mode. Checking in this order beats immediately deleting and recreating the queue.

### Misconceptions to Avoid

- **"Creating a queue is enough to receive messages."** Not if publishers send to a separate exchange and no matching binding exists.
- **"Exchanges store messages waiting to be processed."** Exchanges route; queues store and deliver messages to consumers under RabbitMQ semantics.
- **"The binding key must be a field inside the JSON body."** Direct exchanges match the publish's routing key against the binding key, not arbitrary fields inside the JSON payload.
- **"A durable queue makes messages indestructible."** Durability also relies on message persistence, confirms, policies, queue type, and application handling.
- **"Get messages is read-only and changes no state."** Depending on Ack mode/Requeue, it can consume or reject messages.
- **"Publishing in the UI equals a production publisher."** The UI is great for learning and manual checks; real apps need error handling, confirms, retries, idempotency, and observability.

## 11. Safe Operations and Cleaning Up After the Lab

### Security and Administration

In a classroom setting, lab accounts may have broad permissions for exploring the UI; in real deployments, scope permissions by vhost, separate topology-management rights from publish/consume rights where appropriate, enable TLS, and avoid demo passwords. Because the Management UI can display message payloads and metadata containing business data, use synthetic test payloads with zero real customer data.

In a RabbitMQ cluster, the Management UI can be served from a cluster node; pay attention to node/queue status, **quorum queue** replication, memory/disk monitoring, and access permissions. Never treat one manual UI publish as a test of cluster fault tolerance.

### Deliberate Resource Cleanup

Once finished, you may keep this topology for the upcoming Java/Spring AMQP lessons. If your instructor asks you to clean up the lab, delete only the resources **created specifically for this lab** after confirming no other service uses them:

1. Under **Exchanges** or **Queues**, remove test bindings if any remain.
2. Check whether `lab.orders.created.q` still holds messages or consumers. Deleting a queue deletes any messages inside it.
3. Delete queue `lab.orders.created.q`, then delete exchange `lab.orders.x` if no longer needed.
4. If you created the `rabbitmq-ui-lab` container, remove it only once you're sure you don't need the lab state.

Never delete RabbitMQ's built-in default exchanges or shared resources, as they fall outside this exercise's scope. On an organization-provided broker, follow environment rules before deleting anything.

## 12. Self-Check Outcomes

By the end of this lab, you should be able to answer and demonstrate on the Management UI screen:

| Check | Pass Criteria |
|---|---|
| Exchange | `lab.orders.x` exists in the right vhost, type `direct`, durable. |
| Queue | `lab.orders.created.q` exists in the same vhost, durable; type matches lab. |
| Binding | Link exists from `lab.orders.x` to `lab.orders.created.q` with key `orders.created`. |
| Publish | JSON message sent to exchange with routing key `orders.created`. |
| Route | Queue receives the message with no competing consumer; visible via Get messages. |
| Verify | Able to identify payload, message properties (if set), and effects of Ack/Requeue. |
| Wrong-key test | Understand why `orders.cancelled` does not enter the queue without a matching binding. |

**Lab conclusion:** You have built a **publisher → direct exchange → binding → queue** routing path via the RabbitMQ UI and sent a test message along it. When moving to Java or Spring AMQP, your applications will target the same exchange/queue/routing key names; next up are consumer acknowledgements, publisher confirms, retries/dead-lettering, and production reliability requirements.
