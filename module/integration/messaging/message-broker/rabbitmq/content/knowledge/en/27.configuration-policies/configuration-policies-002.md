# Distinguishing Node Configuration, Virtual Host Configuration, and Resource Configuration in RabbitMQ

## Lesson Objectives

In RabbitMQ, the same operational requirement can be handled through multiple configuration mechanisms: tuning broker process parameters, configuring a **virtual host (vhost)** scope, or assigning attributes to a specific **queue/exchange**. Choosing the wrong scope can cause a change to affect many applications unexpectedly, or have no effect because a value was fixed when the resource was declared.

After this lesson, you will be able to:

1. Classify a configuration requirement under **node**, **vhost**, or **resource**; identify which components are affected.
2. Choose the right enforcement mechanism: `rabbitmq.conf`, vhost administration commands, queue/exchange declarations, **policies**, or **operator policies**.
3. Explain the difference between configuration storage scope, application scope, and where CPU/RAM/disk are actually consumed.
4. Practice setting up an asynchronous messaging application using RabbitMQ with sensible limits and rules, then verify the results.

> **Context:** Examples use an order-processing application with exchanges, queues, and consumers. The knowledge applies when connecting via the RabbitMQ Java client or Spring AMQP, as well as when operating clusters, quorum queues, retries, and dead-lettering. CLI syntax below is for Bash; JSON quoting in PowerShell/CMD may differ.

## 1. Three Configuration Layers Answer Three Kinds of Questions

| Layer | Question to Answer | Target and Scope | Typical Mechanism | Examples |
| --- | --- | --- | --- | --- |
| **Node** | *How does this broker run and use host resources?* | A RabbitMQ node process; some keys have cluster-wide meaning | `rabbitmq.conf`, environment variables, `advanced.config`, Erlang VM config, plugins | AMQP port, TLS listener, memory/disk alarm thresholds |
| **Virtual host** | *Which application/team can access which namespace, with what quotas?* | One vhost in the cluster, including metadata, permissions, and per-vhost limits | `rabbitmqctl`, HTTP API, Management UI, definitions | Vhost `orders-prod`, permissions for `orders_app`, `max-connections`, `max-queues`, default queue type |
| **Resource** | *How does this queue or exchange behave?* | A queue, stream, exchange, binding, or group of resources matching a policy in a vhost | AMQP declarations, `x-arguments`, policy/operator policy, Management UI/API | Durable/quorum queue, message TTL, dead-letter exchange, queue length limit |

The following diagram illustrates the difference between **logical organization** and **execution infrastructure**:

```text
RabbitMQ cluster
│
├── Physical/process nodes
│   ├── rabbit@node-a  ← listeners, RAM/disk alarms, TLS ...
│   ├── rabbit@node-b  ← listeners, RAM/disk alarms, TLS ...
│   └── rabbit@node-c  ← listeners, RAM/disk alarms, TLS ...
│
└── Shared logical metadata in the cluster
    ├── vhost: orders-prod
    │   ├── Permissions, limits, default queue type
    │   ├── exchange: orders.events
    │   ├── queue: orders.created
    │   ├── binding: orders.events → orders.created
    │   └── policy: applied by resource name and type
    └── vhost: billing-prod
        ├── Separate permissions and limits
        └── queue: orders.created  ← same name, still a different resource
```

Do not interpret this diagram as meaning queues "run inside" a vhost with isolated RAM/CPU. **Vhosts provide logical separation and authorization; queues still use the resources of physical nodes.** A quorum queue has replicas placed on nodes; a vhost does not provide hardware resource isolation by itself.

## 2. Node Configuration: Broker Process and Runtime Environment

A node is a running RabbitMQ instance, typically identified by a name like `rabbit@node-a`. Node configuration covers how the broker boots, listens on the network, configures TLS, monitors resource thresholds, and integrates with the operating environment.

### 2.1. Where Is Configuration Typically Placed?

- **`rabbitmq.conf`:** primary configuration file for the server and plugins, using `key = value` syntax.
- **Environment variables / `rabbitmq-env.conf`:** node name, paths, startup flags, and environment settings.
- **`advanced.config`:** special settings requiring Erlang term syntax, used only when standard configuration mechanisms are insufficient.
- **`enabled_plugins` / plugin tools:** enables plugins such as Management; plugin configuration is placed in the corresponding config mechanism.

Illustrative `rabbitmq.conf` on a node:

```ini
# TCP listener for the node
listeners.tcp.default = 5672

# Node resource alarm thresholds; illustrative values,
# tune according to actual RAM, disk, and workload
vm_memory_high_watermark.relative = 0.4
disk_free_limit.absolute = 2GB

# Effective only when the rabbitmq_management plugin is enabled
management.tcp.port = 15672
```

`listeners.tcp.default` determines the AMQP connection port the node listens on. `vm_memory_high_watermark` and `disk_free_limit` are **resource alarm/flow-control thresholds**, not per-queue RAM or disk quotas. When a node hits a resource alarm, applications across multiple vhosts can be affected together.

In a cluster, do not assume every setting in `rabbitmq.conf` has purely local impact. Some limits, such as cluster-level vhost/queue/exchange counts, **are declared per node but carry cluster-wide semantics** and must be set consistently across nodes. Conversely, listeners and disk/memory thresholds are closer to per-node settings. Editing a config file on one machine does not automatically synchronize it to the remaining nodes.

### 2.2. When to Choose the Node Layer?

Choose node configuration when the requirement concerns **operational characteristics of the broker**: opening a TLS port, configuring an auth backend, changing memory alarm thresholds, logging, or network parameters. Many file changes require restarting nodes via a controlled deployment process; check documentation for each key because not all settings share the same update mechanism.

Two commands commonly used to inspect before and after changes:

```bash
rabbitmq-diagnostics status       # Node status and active configuration files
rabbitmq-diagnostics environment  # Effective configuration of the node
```

**Common mistake:** wanting a specific TTL for `orders.created` and looking for a node-wide TTL key in `rabbitmq.conf`. If the behavior applies only to one queue or a group of queues, move to the resource configuration layer.

## 3. Virtual Host Configuration: Namespace, Permissions, and Quotas

A **vhost** is a logical domain containing exchanges, queues, bindings, consumer connections, permissions, and policies. When a new vhost is created, RabbitMQ initializes a separate namespace with default exchanges, but **does not grant access to application users automatically**. Vhosts are created via admin commands, the Management UI, or the API—not by adding entries to `rabbitmq.conf`.

### 3.1. Creating a Vhost and Assigning Permissions

Example for an orders environment; assume the `orders_app` account has already been securely provisioned:

```bash
# Create a logical domain and set the default queue type for new declarations
rabbitmqctl add_vhost orders-prod \
  --description "Order processing in production" \
  --default-queue-type quorum

# Grant configure / write / read permissions for names starting with orders.
rabbitmqctl set_permissions -p orders-prod orders_app \
  '^orders\.' '^orders\.' '^orders\.'

# Inspect vhost info and permissions
rabbitmqctl list_vhosts name description default_queue_type
rabbitmqctl list_permissions -p orders-prod
```

The three regular expressions in `set_permissions` correspond to `configure`, `write`, and `read` permissions on resources in **that specified vhost**. This is only an example; in practice, verify exact exchange/queue names and grant only needed permissions. Never grant full-vhost permissions just because a consumer needs to read from one queue.

A Java application connects directly to a vhost via connection configuration:

```java
ConnectionFactory factory = new ConnectionFactory();
factory.setHost("rabbitmq.internal");
factory.setPort(5672);
factory.setVirtualHost("orders-prod");
factory.setUsername("orders_app");
factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

// Use factory.newConnection() to create a connection.
// For production, configure TLS, timeouts, and recovery appropriately.
```

With Spring Boot/Spring AMQP, the equivalent configuration is:

```yaml
spring:
  rabbitmq:
    host: rabbitmq.internal
    port: 5672
    virtual-host: orders-prod
    username: orders_app
    password: ${RABBITMQ_PASSWORD}
```

An application can only interact with queues/exchanges within the connected vhost. A queue named `orders.created` in `orders-prod` and one with the same name in `billing-prod` are two distinct objects. Moving messages between two vhosts requires a bridge component with appropriate permissions, such as an application or Shovel.

### 3.2. Per-Vhost Limits

RabbitMQ supports limiting **concurrent connections** and **queues/streams** per vhost:

```bash
rabbitmqctl set_vhost_limits -p orders-prod \
  '{"max-connections":200,"max-queues":500}'

# Inspect current limits
rabbitmqctl list_vhost_limits -p orders-prod
```

These limits are useful when multiple applications share a cluster. **Default limits for vhosts matching a name pattern** can be defined in `rabbitmq.conf`, though the limit values apply per vhost. However, this does not guarantee each vhost gets a fixed slice of CPU, RAM, or I/O. `max-queues` also does not replace **per-queue length/size limits**; those belong to resource configuration and operator policies.

### 3.3. Default Queue Type Belongs to the Vhost, Queue Type Belongs to the Resource

The `--default-queue-type quorum` option is stored in vhost metadata. It only determines **the default type when a client declares a new queue without passing `x-queue-type`**. A client can still declare a specific supported queue type; default queue type does not force every queue to be quorum.

If you change the default queue type later, existing queues **do not change type**. Queue type is fixed at declaration time and cannot be converted directly via a policy.

## 4. Resource Configuration: Queues, Exchanges, Bindings, and Policies

This layer governs messaging object behavior: how exchanges route, whether queues are durable, how long messages live, when dead-lettering occurs, message count limits, and which queue type is used.

### 4.1. Declaring Resources from a Client

Example Java client creating an exchange, queue, and binding in the connected vhost:

```java
try (Connection connection = factory.newConnection();
     Channel channel = connection.createChannel()) {

    // Direct exchange, durable
    channel.exchangeDeclare("orders.events", "direct", true);

    // Durable queue; queue type comes from vhost default
    // when x-queue-type is not specified.
    channel.queueDeclare("orders.created", true, false, false, null);

    // Only messages with matching routing key are routed to the queue.
    channel.queueBind("orders.created", "orders.events", "orders.created");
}
```

Here, `durable`, `exclusive`, `autoDelete`, exchange type, and bindings are **resource properties**. They do not become defaults for all vhosts or all nodes. With `queueDeclare`, redeclaring an existing queue with incompatible properties can trigger `PRECONDITION_FAILED`; redeclaration must not be used as a mechanism to change queue types.

Some queue properties can be passed via `x-arguments` at declaration time:

```java
Map<String, Object> arguments = new HashMap<>();
arguments.put("x-message-ttl", 60_000); // Per-message TTL in the queue, in ms

channel.queueDeclare("orders.temporary.inbox", true, false, false, arguments);
```

The snippet above illustrates the mechanism, but in real operations, values likely to change (such as TTL or queue length limits) should generally be set via **policies**. That lets operators adjust them without modifying and redeploying the application just to change a parameter.

### 4.2. Policy: Stored per Vhost, Acting on Groups of Resources

A policy is a rule belonging to **one vhost**, matching resources via a regular expression and applying a set of runtime-updatable parameters. Policies allow updating multiple matching queues/exchanges at once.

```bash
# Applies only to queues starting with orders.temporary.
# message-ttl: 60,000 ms = 60 seconds
rabbitmqctl set_policy -p orders-prod temporary_ttl \
  '^orders\.temporary\.' '{"message-ttl":60000}' \
  --priority 10 --apply-to queues

# Verify policies and resources in the exact vhost
rabbitmqctl list_policies -p orders-prod
rabbitmqctl list_queues -p orders-prod name durable arguments
```

Key point: a policy is **managed at the vhost scope** but **governs resource behavior**. The `temporary_ttl` policy in `orders-prod` does not affect a queue with the same name in `billing-prod`. In RabbitMQ, policies are stored in metadata/runtime parameters—users do not manually edit `rabbitmq.conf` on each node for them.

Policies are typically suited for message TTL, dead-letter routing, queue length limits, or alternate exchanges (depending on resource type and RabbitMQ version). Certain properties fixed at declaration time, such as **`x-queue-type`** and **`x-max-priority`**, cannot be changed via policies on already-created queues.

### 4.3. Operator Policy: Operational Guardrails

An **operator policy** is also vhost-scoped, set by operators to cap parameters requested by applications or user policies. For example, `max-length` can be capped on resource-sensitive queues to prevent a publisher from creating an unbounded backlog.

When multiple sources specify the same attribute, **per-attribute precedence rules** apply—values are not summed:

| Source | Scope/Meaning | Rule to Remember |
| --- | --- | --- |
| `x-arguments` in queue declaration | Specific queue | Usually takes precedence over **user policy** for the same key; exceptions may apply to streams or special attributes |
| **User policy** (`set_policy`) | Resources matching regex in a vhost | If multiple user policies match, the one with the **highest priority** wins; avoid duplicate priorities |
| **Operator policy** (`set_operator_policy`) | Guardrails set by operators on matching resources | Can cap/override both client values and user policies; for many numeric limits like TTL or max-length, the effective value is usually the **lower value** |

For example: if a user policy requests `max-length = 10,000` while an operator policy caps `max-length = 5,000`, the effective limit is `5,000`. If an application declares `x-max-length = 2,000`, `2,000` stays within the operator policy guardrail. Specific rules can vary by parameter type; check the precedence table in the official documentation when configuring special attributes.

## 5. Practical Scenario: Two Applications Sharing a Cluster

Suppose a RabbitMQ cluster has three nodes `rabbit@node-a`, `rabbit@node-b`, and `rabbit@node-c`. Two systems `orders` and `billing` may share identical queue/exchange names, require separate access control, and need temporary order messages to expire after 60 seconds.

**Step 1 — Node:** configure listeners/TLS and appropriate resource alarm thresholds on each node. Verify each node's effective configuration with `rabbitmq-diagnostics`. This protects and runs the broker on shared infrastructure.

**Step 2 — Vhost:** create `orders-prod` and `billing-prod`, assign least-privilege permissions to each application account, and set connection/queue limits as needed. This isolates namespaces and reduces the risk of an application creating excessive objects.

**Step 3 — Resources:** in `orders-prod`, declare `orders.events`, `orders.created`, and bindings; attach a TTL policy to `orders.temporary.*` queues. In `billing-prod`, a completely different `orders.created` queue can be declared without being affected by `orders-prod` policies.

**Step 4 — Verification:**

```bash
# Check broker status and configuration
rabbitmq-diagnostics status
rabbitmq-diagnostics environment

# Check vhosts, permissions, and limits
rabbitmqctl list_vhosts name default_queue_type
rabbitmqctl list_permissions -p orders-prod
rabbitmqctl list_vhost_limits -p orders-prod

# Check objects and policies in the selected vhost
rabbitmqctl list_exchanges -p orders-prod name type durable
rabbitmqctl list_queues -p orders-prod name durable arguments
rabbitmqctl list_bindings -p orders-prod
rabbitmqctl list_policies -p orders-prod
```

In the Management UI, always select and check the right vhost before concluding that a queue, exchange, or policy does not exist. When inspecting policies, distinguish between **values passed directly in `arguments`** and the **effective policy**; they may appear in separate fields or sections.

### Quick Selection Table for Change Requests

| Requirement | Preferred Layer | Reason |
| --- | --- | --- |
| Change AMQP port or configure TLS listener | Node | Listeners are opened by the RabbitMQ node process |
| Adjust broker RAM/disk alarms | Node | Throttles host resource usage |
| Allow `orders_app` to access only order exchanges/queues | Vhost + permissions | User permissions are scoped by vhost and resource regex |
| Cap orders app to max 200 connections | Vhost | `max-connections` is attached to the vhost |
| Set default queue type of `orders-prod` to quorum | Vhost metadata | Used only when new queues omit `x-queue-type` |
| Force a specific queue to be quorum | Resource at declaration | Queue type is a fixed property of the queue |
| Apply 60-second TTL to multiple `orders.temporary.*` queues | Policy in vhost | Runtime policy selects queue group via regex |
| Cap backlog so apps cannot exceed safe thresholds | Operator policy / queue config | Directly governs queue behavior and limits |

## 6. Common Mistakes and How to Analyze Them

**Mistake 1 — "Created the queue, but the application cannot see it."** Check `virtual-host` in the connection string, username permissions, and the selected vhost in the Management UI. Same-named queues in two vhosts are not the same object.

**Mistake 2 — "Created a new vhost, but the application still gets access refused."** Creating a vhost does not automatically grant permissions to application users. Check `configure`, `write`, and `read` permissions against the exact exchange/queue names the client uses.

**Mistake 3 — "Changed default queue type to quorum, but old queues are still classic."** Default queue type applies only to newly declared queues that do not specify a type. Converting an existing queue requires designing a data/consumer/publisher migration, not just changing vhost metadata.

**Mistake 4 — "Changed the TTL policy, but the queue still uses a different value."** Check the vhost, regex, and priority; inspect whether `x-message-ttl` in the declaration or an operator policy is intervening. Also, attributes not supported by policies will not change via policies.

**Mistake 5 — "Separated into vhosts, why does another app slow down when disk fills up?"** Vhosts only isolate logically. Nodes still share CPU/RAM/disk across workloads from multiple vhosts; monitor node resource alarms, back-pressure, queue growth, and apply appropriate limits.

**Mistake 6 — "Edited `rabbitmq.conf` on one node, but results differ across nodes."** Verify which file was loaded, restart status, and effective configuration on each node. For keys with cluster-wide semantics declared per node, verify consistency across the entire cluster.

## 7. Self-Check

1. You need to change the AMQP port from `5672` to another port for node `rabbit@node-a`. Which layer? **Node**, because listeners belong to the broker process.
2. You need to prevent `billing_app` from reading queues in `orders-prod`. Which layer? **Permissions in the vhost**, because authorization is scoped to vhost and resource names.
3. You need a 5-minute TTL for all queues prefixed with `audit.temp.` in vhost `audit`. Which layer? **Policy in vhost `audit`**, acting on queues matching the regex; `message-ttl` is `300000` ms.
4. You want all **existing** queues to become quorum just by changing `default_queue_type`. Is that possible? **No**; queue type is fixed at declaration time.
5. Two vhosts both have a queue named `events`. Do the two queues share data and processing resources? **No**; they are two independent logical resources, though they may share host hardware resources at the node level.

## References

- [RabbitMQ — Configuration](https://www.rabbitmq.com/docs/configure): files, environment variables, and checking effective node configuration.
- [RabbitMQ — Virtual Hosts](https://www.rabbitmq.com/docs/vhosts): logical isolation, permissions, metadata, default queue type, and per-vhost limits.
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies): user policies, operator policies, priority, supported parameters, and precedence rules.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queue declaration, optional arguments, and queue type constraints.
- [RabbitMQ — Limits and Timeouts](https://www.rabbitmq.com/docs/limits): per-node, per-vhost, per-user, and per-cluster limits.

**Key takeaway:** identify the *target to control* first, then select the configuration layer. Nodes govern how the broker runs; vhosts govern namespaces, permissions, and logical quotas; queues/exchanges and policies govern message behavior. A policy can be **stored at vhost scope** while **applying to resources**—these two concepts complement each other.
