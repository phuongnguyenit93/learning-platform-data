# Using `rabbitmqctl`, `rabbitmq-diagnostics`, and `rabbitmqadmin` for the Right Purpose

## 1. One broker, three tools, three approaches

When operating RabbitMQ, administrators commonly encounter three tools:

- `rabbitmqctl`: CLI for administering **nodes, clusters, and broker resources** via the RabbitMQ/Erlang communication mechanism.
- `rabbitmq-diagnostics`: CLI for checking **health, runtime configuration, internal connectivity, and incident signs** of a RabbitMQ node.
- `rabbitmqadmin`: CLI for managing/observing **objects via the RabbitMQ Management HTTP API**, which can run from another machine if network, certificates, and access permissions allow.

The three tools overlap in some areas, but **cannot be substituted arbitrarily**. A successful `rabbitmq-diagnostics ping` command does not prove a specific queue still has quorum; a `rabbitmqctl cluster_status` command returning all nodes does not prove a Java client has permission to publish; an HTTP success response from `rabbitmqadmin` does not prove Erlang distribution between cluster members is completely healthy.

### Opening problem

`Order Service` uses Spring AMQP to publish `OrderCreated` to exchange `orders.events.x`, routing to quorum queue `orders.created.q`. SRE receives an alert: publisher confirms are slow, consumers are not receiving messages, and one node was just upgraded. Three groups of questions arise:

1. **Is the node running and participating in the cluster?** Use `rabbitmq-diagnostics` and `rabbitmqctl` to inspect runtime/cluster.
2. **Are the queue, exchange, binding, and vhost correct?** Use `rabbitmqctl` or `rabbitmqadmin` with the corresponding permissions and syntax.
3. **Are messages actually flowing through and being processed?** Combine CLI/HTTP API with Java/Spring logs, publisher confirms, consumer ACKs, retry/DLQ, and database results.

This lesson belongs to the **Operations and Upgrades** chapter of module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. The module covers asynchronous messaging systems, exchanges, queues, bindings, routing, Java/Spring AMQP, publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and cluster operations.

**Objectives after this lesson:**

1. Choose the right CLI for an operational question instead of guessing by command name.
2. Understand connection mechanisms and permissions: Erlang node/cookie differs from Management HTTP user/password/TLS.
3. Run the **read-only** command group before changing cluster or queue state.
4. Distinguish process liveness, node readiness, queue quorum, and end-to-end application health.
5. Recognize operations that can lose messages, alter metadata, or disconnect clients.
6. Write pre/post-upgrade checklists, CLI failure scenarios, and a lab test matrix.

## 2. 30-second tool selection table

| Need to answer | Prefer using | Why |
| --- | --- | --- |
| Does the broker node respond to Erlang ping? | `rabbitmq-diagnostics ping` | Checks communication to the target node without needing the Management plugin. |
| Is the RabbitMQ application running? | `rabbitmq-diagnostics check_running` | Differs from an Erlang process existing while the app is not ready yet. |
| Which listeners does the node have open? | `rabbitmq-diagnostics listeners` | Observes runtime port/protocol instead of guessing 5672/5671. |
| Are there resource alarms on the node? | `rabbitmq-diagnostics check_local_alarms` or version-supported diagnostics commands | Helps detect disk/memory pressure. |
| Cluster membership and running nodes? | `rabbitmqctl cluster_status` | Observes the cluster at the node plane. |
| List of vhosts/users/permissions? | `rabbitmqctl list_vhosts`, `list_users`, `list_permissions` | Broker administration and checking permissions per vhost. |
| Queues, exchanges, bindings, policies? | `rabbitmqctl list_queues/list_exchanges/list_bindings/list_policies` | Queries topology via the node CLI. |
| Want HTTP administration from another machine? | `rabbitmqadmin`, Management HTTP API | Uses HTTPS/API with account/permissions; does not need Erlang cookie on the remote machine. |
| Create/modify topology from an administrative pipeline? | `rabbitmqadmin`/HTTP API or organization-approved IaC tools | Audited operations, permissions, and post-change verification. |
| Quorum queue leader or members lost? | `rabbitmqctl cluster_status` + version-supported queue status/`rabbitmq-queues` | Do **not** infer majority from the number of TCP-reachable nodes. |
| Risky cluster membership changes? | Version-specific runbooks and supported tools, not ad-hoc commands | Can affect data, quorum, and running applications. |
| Verify publish/consume succeeded? | Application tests + confirms/returns/ACK/DB | CLI queue listing cannot prove business processing completed. |

**Selection rule:** if the question concerns **node/cluster processes**, start with `rabbitmq-diagnostics` or `rabbitmqctl`. If it concerns **managing resources over HTTP** from an authorized network, consider `rabbitmqadmin`. If it concerns **the outcome of an event**, additional evidence from both the application and broker is required.

## 3. Three different connection planes

```mermaid
flowchart LR
    OP["Operations machine / SRE"] --> D["rabbitmq-diagnostics"]
    OP --> C["rabbitmqctl"]
    OP --> A["rabbitmqadmin"]
    D --> ERL["Erlang distribution + cookie"]
    C --> ERL
    ERL --> N["RabbitMQ node"]
    A --> HTTP["Management HTTP(S) API + user/password"]
    HTTP --> MGMT["Management plugin / API listener"]
    MGMT --> N
    JAVA["Java / Spring AMQP app"] --> AMQP["AMQP TCP/TLS + vhost/permissions"]
    AMQP --> N
```

### 3.1. `rabbitmqctl` and `rabbitmq-diagnostics`

These two CLIs typically communicate with the **RabbitMQ Erlang node** via distribution, requiring:

- Correct target node name, typically in `rabbit@hostname` form.
- Consistent shortname or longname mode and working hostname resolution.
- Correct **Erlang cookie** according to security principles.
- Network/ports for Erlang distribution if controlling the node from another machine.
- A CLI version compatible with the broker and appropriate execution permissions.

They do **not** log into AMQP using `spring.rabbitmq.username/password`. Having a Java service's password **does not grant** the ability to run `rabbitmqctl reset`. Conversely, having the Erlang cookie to run the CLI **does not prove** the application's AMQP account has access to the vhost.

### 3.2. `rabbitmqadmin`

`rabbitmqadmin` uses the RabbitMQ **Management HTTP API**, requiring:

- Management plugin/API listener enabled on the broker or management endpoint.
- DNS/TCP/HTTPS route from the machine running the tool to the API.
- Appropriate Management user/credentials, vhost permissions, and resource permissions for the specific operation.
- CA/hostname verification certificates if using HTTPS.

Administering over HTTP is advantageous when running from an authorized operations/automation machine without **having to copy the Erlang cookie** outside the host/container running RabbitMQ.

### 3.3. Java/Spring AMQP is the fourth path

Java applications use AMQP 0-9-1 on `5672` or AMQPS on `5671` **when the corresponding listener is configured**. The Management API commonly uses `15672` (HTTP) or `15671` (HTTPS) if enabled; these ports are common defaults and are not guaranteed across every installation.

Do not use `rabbitmqadmin` as a substitute for application consumers to prove idempotency, database commit, or publisher confirm latency; nor send messages via `rabbitmqctl` as if it were a regular Java producer.

## 4. Preflight before running any CLI

Before pressing Enter on a machine with production operational access:

1. Identify the **environment** (`dev`/`staging`/`production`), cluster, hostname, nodename, and vhost.
2. Identify the CLI binary and **version**; syntax/field names can differ between releases.
3. Check the required permissions/credentials; avoid printing passwords or the Erlang cookie to logs.
4. Classify the command as **read-only**, **change topology**, **change runtime**, or **destructive/data-loss risk**.
5. Check whether the command runs on **one node** or affects the entire cluster/vhost.
6. For mutating commands: have a change request, backup/rollback, approver, and clear stop criteria.

### Check `help` for the exact binary

```bash
# On a host/container with the corresponding RabbitMQ CLI.
rabbitmqctl --help
rabbitmq-diagnostics --help

# rabbitmqadmin has multiple version lines (legacy v1 and v2).
rabbitmqadmin --help
```

For commands with subcommand help, check directly, for example:

```bash
rabbitmqctl help list_queues
rabbitmqctl help cluster_status
rabbitmq-diagnostics help listeners
```

Help syntax and field names must be verified against the running RabbitMQ version. If `rabbitmqadmin` v2 is installed, **do not copy v1 commands verbatim** and expect the same options/command hierarchy. If `rabbitmqadmin` is not available, enabling the Management plugin **does not automatically install the CLI binary on the operator's machine**.

### Remember to specify the right node and vhost

`rabbitmqctl`/`rabbitmq-diagnostics` support targeting a node via CLI options depending on version, usually `-n rabbit@mq-1` or `--node rabbit@mq-1`:

```bash
# Example checking a specific node; requires valid nodename/DNS/cookie.
rabbitmq-diagnostics -n rabbit@mq-1 ping
rabbitmqctl -n rabbit@mq-1 cluster_status
```

For queues/exchanges, always explicitly specify the vhost when needed, e.g., `-p orders`. The default vhost `/` is not the `orders` vhost; two queues with the same name in two vhosts are still **two different resources**.

## 5. `rabbitmq-diagnostics`: checking the actual state of a node

`rabbitmq-diagnostics` is suited for **diagnostic checks**, RabbitMQ application status, listeners, and signs related to the runtime environment. It is usually the first tool when asking "is the broker running?".

### 5.1. Check path from shallow to deep

```bash
# 1. Does the target Erlang node respond?
rabbitmq-diagnostics -q ping

# 2. Is the RabbitMQ application running on the node?
rabbitmq-diagnostics -q check_running

# 3. Which listeners does the node currently have?
rabbitmq-diagnostics listeners

# 4. Detailed runtime, resource, plugins, and version information.
rabbitmq-diagnostics status

# 5. Check local resource alarms.
rabbitmq-diagnostics -q check_local_alarms
```

The `-q` flags are used when you want shorter output and focus on the exit status; the specific quietness/format depends on the version. Do not assume every diagnostics subcommand is read-only: there may be commands for control or technical handling; check help before running unfamiliar commands.

### 5.2. `ping` does not equal queue readiness

A RabbitMQ node can answer `ping` while:

- The RabbitMQ application is stopped, just starting, or not ready to accept AMQP connections.
- The AMQP listener is not enabled or a firewall is blocking clients.
- A disk/memory alarm is affecting publishing.
- A quorum queue lacks majority due to replica/offline/partition.
- The application's user/permission/vhost is wrong.

Therefore, `ping` is a **local liveness signal**, not an "end-to-end application health check". When a broker has just upgraded or restarted, continue by checking `check_running`, `listeners`, cluster/queue health, and an authorized publish/consume flow.

### 5.3. What questions does `listeners` answer?

Examples of what to look for in the output:

| Observed listener | Meaning | Does not prove |
| --- | --- | --- |
| AMQP TCP `5672` | Plaintext AMQP listener is configured on the node. | External clients are allowed by firewall. |
| AMQP TLS `5671` | TLS listener exists for AMQP. | Cert SAN/CA/hostname verification is valid from Java. |
| Management HTTP `15672` | HTTP API/UI listener is active if plugin matches. | AMQP publish can route to a queue. |
| Management HTTPS `15671` | API/UI over HTTPS if configured. | Quorum queues are all healthy. |
| Prometheus `15692` | Metrics HTTP listener if plugin is enabled. | Metrics scrape from Prometheus network succeeds. |

Port values are only **common defaults**; actual output is the evidence. A service using port `5671` will fail if the broker only has a `5672` listener. Conversely, having a TLS listener is not enough to assert that the Java client trusts the CA and uses a hostname matching the SAN.

### 5.4. Use `status` at the right time

`rabbitmq-diagnostics status` provides rich runtime information such as version, listeners, alarms, memory, and the Erlang/RabbitMQ environment depending on version. It is useful when taking a **state snapshot** before/after maintenance.

However:

- Output can be long and change format after upgrades; do not parse with regexes relying on fixed line positions.
- Do not post full internal output to public channels. It may contain hostnames, paths, and environment details that need protection.
- If the node cannot be reached over Erlang distribution, a `status` error does not itself prove AMQP TCP is also dead: check separate network planes.
- A node returning healthy `status` can still have a failing queue; follow up with `rabbitmqctl` or the HTTP API.

### 5.5. Choose the right level of health check

| Level | Question | Signal/check |
| --- | --- | --- |
| Process liveness | Is the Erlang process present and responsive? | `rabbitmq-diagnostics ping`. |
| Application running | Has the RabbitMQ application started? | `rabbitmq-diagnostics check_running`. |
| Node resource health | Does the node have alarms/resource pressure? | `check_local_alarms`, `status`, Prometheus. |
| Listener readiness | Is the required AMQP socket available? | `listeners` and TCP/TLS test from the client runtime. |
| Cluster health | Which members are running, any network partition? | `rabbitmqctl cluster_status` on relevant nodes. |
| Queue data availability | Does the target queue have a leader/majority? | Version-appropriate queue-specific status/tooling. |
| Application result | Was the message routed, confirmed, consumed, ACKed, and committed? | Integration test with dedicated `eventId`, application metrics/logs/DB. |

For Kubernetes readiness/liveness probes, avoid putting business-impacting checks or scanning all queues into probes that run every few seconds. An overly heavy probe can generate load itself while the broker is recovering. Health checks must be fit for purpose; use separate metrics/alerts for quorum/business availability.

## 6. `rabbitmqctl`: observing and administering nodes/clusters

`rabbitmqctl` has both **state-reading** commands and **mutating/high-risk** commands. The command group below consists mainly of read queries; every command must be run against the identified node, vhost, and RabbitMQ version.

### 6.1. Observing nodes and membership

```bash
# Local node or configured target node.
rabbitmqctl status
rabbitmqctl cluster_status
```

`cluster_status` helps distinguish **member nodes** from **running nodes** depending on version output. An offline node can still remain in membership metadata; therefore, **"three node names listed" does not mean three nodes are online**.

For an N=3 quorum queue, majority is 2. However, the count is of **voting members of that queue**, not total broker nodes: a five-node cluster where a queue only has three voting members still needs 2/3; a newly joined node **does not automatically become a replica of every queue**.

### 6.2. Observing vhosts, users, and permissions

```bash
# List vhosts and users (does not return plaintext passwords).
rabbitmqctl list_vhosts
rabbitmqctl list_users

# Permissions in vhost orders.
rabbitmqctl list_permissions -p orders
```

In RabbitMQ, `configure`/`write`/`read` permissions are typically declared using patterns applied to resources within a vhost. A user allowed to **log into a vhost** is not necessarily permitted to declare queues or publish to an exchange. Do not "fix" issues by granting `.*` or administrator to every service before finding the actual root cause.

**Avoid running permission-modifying commands during investigation without change approval.** `list_permissions` is read-only; `set_permissions` is a security change and can grant overly broad access.

### 6.3. Observing queues and backlog

```bash
# Common fields; check rabbitmqctl help list_queues on your current version.
rabbitmqctl list_queues -p orders \
  name messages_ready messages_unacknowledged consumers

# Can add type/durable in supported versions.
rabbitmqctl list_queues -p orders name type durable
```

Explanation:

- `messages_ready`: messages waiting eligible for delivery.
- `messages_unacknowledged`: deliveries sent that consumers have not yet ACKed.
- `consumers`: number of consumers registered with the queue at query time.
- `type`: e.g., classic or quorum depending on how the queue was declared.

Do not infer `messages_ready=0` means "all events were processed successfully": there may still be `unacknowledged` messages, messages dead-lettered to another queue, transformed into new events, or lost due to policy/TTL. Always reconcile consumer logs/DB and DLQ by `messageId`/`correlationId`.

**Observation command performance:** if the broker has tens of thousands of queues/connections, listing everything can consume significant resources and produce huge output. Query only when needed, use version-supported filters/field selection, and prefer Prometheus/Management API for frequent dashboards.

### 6.4. Observing exchanges, bindings, and policies

```bash
rabbitmqctl list_exchanges -p orders name type durable
rabbitmqctl list_bindings -p orders
rabbitmqctl list_policies -p orders
```

When a publisher receives confirm ACK but the consumer sees no message, compare **exchange name, routing key, binding, and queue/vhost**:

```text
Publisher:
  vhost=orders
  exchange=orders.events.x
  routingKey=orders.created

Broker:
  exchange orders.events.x (direct)
  binding orders.created -> queue orders.created.q

Consumer:
  vhost=orders
  queue=orders.created.q
```

If a binding is missing, RabbitMQ can accept the publish and return confirm ACK while the message does not reach the intended queue. To detect unroutable messages, the publisher needs `mandatory=true`/returned messages or an appropriate alternate exchange mechanism.

### 6.5. Observing connections/channels during incidents

RabbitMQ versions support different connection/channel queries and field names:

```bash
# Example: refer to rabbitmqctl help list_connections/list_channels.
rabbitmqctl list_connections name user vhost state
rabbitmqctl list_channels
```

Information to inspect:

- How many client connections go to each node and from which applications?
- Is there a reconnect storm after a rolling upgrade or DNS/LB change?
- Did channel count/consumer count change abnormally?
- Are there many connections to a node about to be drained?
- Are clients connected to the right vhost and user?

Output may contain network addresses, user identifiers, or sensitive information. Only collect/transport it within authorized observability systems.

## 7. `rabbitmqadmin`: managing via the Management HTTP API

`rabbitmqadmin` is useful when SRE/automation needs to **query or manage topology remotely over HTTP(S)**. It is not the Erlang distribution path and does not use the Erlang cookie.

### 7.1. Prerequisites

1. RabbitMQ Management plugin/API is enabled and the HTTP(S) listener is active on the broker/LB.
2. The Management endpoint (e.g., `https://mq-admin.internal.example:15671`) has DNS/TCP/TLS reachability **from where the CLI runs**.
3. A Management user is created with appropriate permissions, correct vhost, and allowed resources.
4. The CLI is installed on the operator machine/automation container; do not assume it exists on a laptop just because the RabbitMQ server has the plugin installed.
5. The CLI version is identified. **Legacy `rabbitmqadmin` v1 and v2 have different interfaces**.

### 7.2. Important: v1 and v2 syntax are not identical

Common examples for **legacy rabbitmqadmin v1**:

```bash
# Syntax belongs to rabbitmqadmin v1; run only with a version confirmed to support it.
rabbitmqadmin list vhosts
rabbitmqadmin list exchanges
rabbitmqadmin list queues
rabbitmqadmin list bindings
```

Some **rabbitmqadmin v2** lines organize subcommands by resource, such as `rabbitmqadmin queues list` instead of `rabbitmqadmin list queues`. Because CLI options, credential/config file handling, and output formats vary by version, **you must inspect `rabbitmqadmin --help` and the help of the installed version** before copying commands into scripts.

Do not pass real usernames/passwords in command-line flags or URLs: they can appear in shell history, process lists, and automation logs. Use **the config/secret injection mechanism supported by that exact CLI version** and protect credential files per organizational policy. When using the Management HTTP API over HTTPS, preserve certificate verification; never use `--insecure`/disable TLS verification as a workaround for SAN/CA errors in production.

### 7.3. When should you use the Management API?

| Case | Benefit | Conditions/risks |
| --- | --- | --- |
| Query queues/exchanges/bindings from an authorized admin machine | No need for Erlang cookie or distribution ports. | API endpoint and user/vhost permissions must be correct. |
| Automate topology creation with IaC | Changes can be audited and desired state applied. | Wrong vhost/policy can affect many queues at once. |
| List information for portals/dashboards | HTTP responses can be processed by tools. | Pagination/data volume can be large; do not spam the API. |
| Observe a node via Management API | Familiar interface for remote operators. | A broken plugin/endpoint does not mean RabbitMQ AMQP is down. |
| Set policies/permissions | Centralized management via change process. | Can change queue behavior, routing, TTL/DLX; do not use for ad-hoc "testing". |

### 7.4. When `rabbitmqadmin` is unavailable: use the API with read permissions

If API access is granted and HTTPS is used, you can inspect queues in **vhost `orders`** via the API:

```bash
# Run from a secure interactive terminal; curl prompts for password since --user only has username.
# The CA file must be an organization-trusted CA; do not use -k/--insecure.
curl --fail --silent --show-error \
  --cacert /path/to/ca.pem \
  --user "$RABBITMQ_USERNAME" \
  "https://mq-admin.internal.example:15671/api/queues/orders"
```

If the vhost is `/`, in the Management API URL it must be URL-encoded as `%2F` in the corresponding path segment. Vhosts with other special characters must also be encoded properly. The command above only illustrates **reading resources from an organization-authorized endpoint**; API responses can be large and contain internal topology info, so do not paste them directly into public channels.

**Windows PowerShell note:** different shells have different environment variable syntax; for example, Bash `"$RABBITMQ_USERNAME"` cannot be pasted directly into PowerShell with the same effect. In PowerShell, you can use `$env:RABBITMQ_USERNAME`, while still entering secrets securely per procedure and avoiding saving them to command history.

### 7.5. Distinguish Management accounts from AMQP accounts

An account with `read` permission on a queue does not necessarily have the required Management tags/API permissions. Conversely, being able to log into the Management UI does not guarantee an application has `write` access to an exchange in a specific vhost. When encountering HTTP `401/403` or AMQP `ACCESS_REFUSED`, inspect **the right auth plane**, rather than resetting passwords across every component.

## 8. Classify commands before running: read-only vs. destructive

Having "admin" in a tool's name does not make every command dangerous, but some subcommands can **disconnect applications, alter resource definitions, lose data**, or cause the cluster to lose quorum. Operators must read the exact command, target node/vhost, and scope.

| Group | Example | Impact | Procedure |
| --- | --- | --- | --- |
| **Observation** | `rabbitmq-diagnostics ping/status/listeners`; `rabbitmqctl cluster_status/list_queues` | Mostly read-only; can cause load on large queries. | Can be used with observer permissions; retain minimal output. |
| **Permission changes** | `rabbitmqctl set_permissions`, creating/deleting users | Changes client access. | Change approval, least privilege, lab test, audit. |
| **Topology changes** | Creating/deleting queues/exchanges/bindings via HTTP API/`rabbitmqadmin` | Alters routing, removes resources holding messages. | IaC/change request, backup/validation, per-resource rollback. |
| **Policy changes** | `rabbitmqctl set_policy` or API policy update | Can change TTL, DLX, max-length, queue behavior. | Evaluate existing queues, `x-arguments` conflicts, retention impact. |
| **Drain/maintenance** | Version-supported maintenance commands | Can shift traffic, leaders, connections. | Approved runbook, verify queues/replicas and client reconnect. |
| **Stop application/node** | `rabbitmqctl stop_app`, stop/shutdown via supported tools | Broker interruption on node, may trigger failover. | Check quorum/leader and operate one node at a time. |
| **Reset/forget member** | `rabbitmqctl reset`, `force_reset`, `forget_cluster_node` | **High risk** to metadata/data/quorum/cluster membership. | Only per approved recovery playbook; not default troubleshooting. |
| **Delete/purge** | Deleting or purging a queue via API/CLI | Can lose unprocessed messages. | Never use to "make the dashboard clean"; verify scope/retention and recovery plan. |

### 8.1. Why is `reset` not a connection-fix command?

`rabbitmqctl reset` on the managed node can wipe local RabbitMQ state, removing the node from the cluster or losing resources/data depending on the situation; `force_reset` requires an even more specific procedure. If Java reports `UnknownHostException` or `ACCESS_REFUSED`, running `reset` will not fix DNS or AMQP user permissions, and can cause a major incident.

Similarly, `forget_cluster_node` is a dedicated operation for removing a node from membership under appropriate conditions; it **does not restore messages that only existed on a failed node** and does not automatically heal a quorum queue that lost majority. Do not run it in production simply because a node has a temporary network outage.

### 8.2. `purge_queue` vs. `delete_queue`

- **Purge queue** removes ready messages in the queue according to API/queue-type semantics, but **does not** cancel all deliveries already sent and unACKed at consumers. Estimating lost data must be based on actual state.
- **Delete queue** deletes the queue resource, causing loss of messages in the queue and impacting consumers/producers/routing. The queue might be redeclared automatically by RabbitAdmin/clients, but old messages are not "automatically recovered" just because the name matches.

A large backlog may be caused by a slow consumer DB, poison messages, or WAN network errors. The solution is increasing processing capacity, retry/DLQ, and scaling, **not** purging business data just to bring `messages_ready` down.

### 8.3. "Safe-looking mutating commands" still need pre/post checks

For example, updating a TTL policy via CLI looks less dangerous than deleting a queue, but it can cause messages to expire early and route to DLX/disappear per configuration. To make the change:

1. Capture current policies/topology with read commands.
2. Evaluate queue types, `x-arguments`, and policy/operator policy precedence.
3. Test in an environment matching production.
4. Deploy with versioning/approval/rollback.
5. Monitor queue depth, DLQ, publish confirm outcomes, and consumer processing.

Never apply a broad regex policy like `.*` to every queue in a vhost if the target is only a small subset.

## 9. Scenario A: Java connection fails while broker is healthy

When a Spring Boot application reports `UnknownHostException`, `Connection refused`, `SSLHandshakeException`, or `ACCESS_REFUSED`, do **not** assume the fault lies in cluster metadata.

```mermaid
flowchart TD
    A["Spring AMQP cannot connect"] --> B{"Can client runtime resolve DNS?"}
    B -->|No| C["Fix DNS/FQDN/network namespace"]
    B -->|Yes| D{"Does TCP to AMQP listener work?"}
    D -->|No| E["Check listeners, firewall, LB, NetworkPolicy"]
    D -->|Yes| F{"Is TLS handshake / hostname verification valid?"}
    F -->|No| G["Check AMQPS port, SAN, CA, and SNI"]
    F -->|Yes| H{"Is AMQP login/vhost permitted?"}
    H -->|No| I["Check user, password, vhost, permissions"]
    H -->|Yes| J["Check exchange/queue/binding and queue health"]
```

### Role of each tool

- `rabbitmq-diagnostics listeners`: which port is the broker listening on for AMQP/AMQPS?
- `rabbitmqctl list_vhosts`, `list_permissions -p orders`: are vhost/permissions correct?
- `rabbitmqadmin` or Management API: reconcile topology using an appropriately privileged account.
- **From the Java runtime itself:** DNS resolution, TCP, TLS hostname, and AMQP handshake; these cannot all be verified by broker-side CLIs.

Example test from a client machine with OpenSSL (only when network/CA permit):

```bash
# Test TLS to the AMQPS listener; do not test Management API on this port.
openssl s_client \
  -connect mq.internal.example:5671 \
  -servername mq.internal.example \
  -verify_hostname mq.internal.example \
  -CAfile /path/to/approved-ca.pem
```

A successful TLS connection does not prove user/vhost/queue permissions. An account can log in and still be rejected from publishing due to missing `write` permission on the exchange. Do not fix AMQP errors by exposing Erlang distribution port `25672` to the internet.

## 10. Scenario B: Publish is confirmed, but consumer receives nothing

Suppose Spring AMQP reports a `CorrelationData` ACK; the `@RabbitListener` consumer has no processing log for `evt-101`.

### Step 1 — Distinguish confirm from routing

```text
Producer:
  messageId=evt-101
  exchange=orders.events.x
  routingKey=orders.created
  vhost=orders
  confirm=ACK
  returned=?

Consumer:
  queue=orders.created.q
  vhost=orders
  ACK/business outcome unclear
```

Confirm ACK only confirms the publish was processed by the broker according to contract; if no matching queue/binding exists, the message may **not be routed**, and with `mandatory=true` you must inspect returned messages. Therefore:

1. Check `rabbitmqctl list_exchanges -p orders` or the Management API equivalent.
2. Check `rabbitmqctl list_bindings -p orders` and the routing key; pay attention to exchange type (`direct/topic/fanout/headers`).
3. Inspect the actual queue: `messages_ready` and `messages_unacknowledged`.
4. Inspect consumer registration, concurrency/prefetch, error/retry/DLQ, and permissions.
5. Reconcile `messageId`, `correlationId`, and DB/outbox state; do not conclude "processed" from queue depth.

### Step 2 — Use read commands to reconcile topology

```bash
rabbitmqctl list_exchanges -p orders name type durable
rabbitmqctl list_bindings -p orders
rabbitmqctl list_queues -p orders \
  name messages_ready messages_unacknowledged consumers
```

If the exchange or queue was created in vhost `/` while the app connects to `orders`, identical names **do not mean the same resource**. Do not create additional resources with `rabbitmqadmin` as a "quick fix" without identifying topology ownership.

### Step 3 — Investigate consumer acknowledgement

If `messages_unacknowledged` is high:

- Is the consumer running slow DB/API calls, holding messages in-flight?
- Are many prefetched deliveries waiting because the thread pool cannot keep up?
- Does the listener have a transaction/error handler delaying ACK?
- Was there a new connection/channel after failover, with deliveries being redelivered?

If `messages_ready` is high while `consumers=0`, investigate listener lifecycle, Java DNS/AMQP auth/vhost, queue name, and `@RabbitListener` registration before changing topology.

## 11. Scenario C: Broker runs, but quorum queue is unavailable

Nodes A, B, and C belong to the same cluster. A critical queue has three voting members, requiring a `2/3` majority. When two members are offline or partitioned, publishers may still open TCP connections to node A, yet the queue **cannot serve writes with quorum**.

```mermaid
flowchart LR
    P["Java Publisher"] --> A["RabbitMQ node A: running"]
    A --> Q["orders.created.q: quorum N=3"]
    Q --> B["member B: offline"]
    Q --> C["member C: offline"]
    Q --> R["No 2/3 majority"]
```

To investigate:

```bash
# 1. Observe membership/running nodes.
rabbitmqctl cluster_status

# 2. Check queue type/identity in vhost.
rabbitmqctl list_queues -p orders name type

# 3. Check version-appropriate quorum queue management tools.
rabbitmq-queues help
rabbitmq-queues help quorum_status
```

If the version supports the appropriate quorum status subcommand:

```bash
# Illustrative syntax; verify help on the running broker version.
rabbitmq-queues quorum_status -p orders orders.created.q
```

**Do not infer queue quorum solely from `rabbitmqctl cluster_status`.** The voting member count of **each queue** can differ from total RabbitMQ nodes. A quorum queue with N=3 needs 2; N=5 needs 3. Adding a fourth node to the cluster does not automatically guarantee a replica of the queue resides on that node.

When quorum is lost, do not arbitrarily run `rabbitmqctl force_reset`/`forget_cluster_node` to "let the queue keep writing". You must evaluate the network/storage root cause and follow the data recovery playbook for **the exact queue type/version**, protecting minority state and remaining replicas.

## 12. Scenario D: HTTP Management API fails while AMQP keeps running

A Java application continues publishing/consuming normally, while `rabbitmqadmin` reports connection timeout, HTTP `401/403`, or `503`:

| Error | Layer | What to check |
| --- | --- | --- |
| `rabbitmqadmin: command not found` | Tool not installed on client machine. | Binary/path/version; not broker AMQP health. |
| DNS timeout to `mq-admin` | Admin machine resolver/network. | DNS from admin runtime, VPN, firewall. |
| TLS SAN/CA mismatch | HTTP(S) transport security. | Management listener/LB cert, CA/hostname verification. |
| HTTP `401` | Authentication failed. | Credentials and authentication backend; do not log passwords. |
| HTTP `403` | Authorization/permissions restricted. | User management tags/vhost/resource permissions. |
| HTTP `404` | Endpoint/API path or object does not exist. | API path, vhost URL encoding, version/resource. |
| HTTP `5xx` | API/backend/proxy/plugin issue. | Management plugin/listener, reverse proxy, broker runtime. |
| Erlang CLI works, HTTP API fails | Separate Management plane issue. | Use diagnostics/ctl to check node; investigate Management. |

**Do not open HTTP management ports publicly** to work around a temporary network issue. The Management API is a sensitive administrative surface; use internal networks/VPN, HTTPS, identity, and permissions.

## 13. Using CLIs before, during, and after a rolling upgrade

For a RabbitMQ cluster serving publisher confirms, quorum queues, Spring AMQP consumers, and retry/DLQ, upgrading a node must be treated as **a stateful change**. The goal of the CLI is to help operators **collect evidence and verify step-transition conditions**, not merely run a sequence of commands for compliance.

### 13.1. Before upgrade: capture a baseline

Items to record:

- RabbitMQ/Erlang versions, plugin/feature-flag compatibility, and the upgrade path supported by the target version.
- Cluster membership, running nodes, partitions/resource alarms, and hostnames/nodenames.
- Quorum queue/stream leaders and replicas, queue data availability/majority.
- Exchange/queue/binding/policy/vhost definitions, user/permission topology.
- Current AMQP connections/channels/consumers and load; queue ready/unacked/DLQ.
- Publisher confirm ACK/NACK/unknown rate, consumer throughput, end-to-end latency, and business SLA.
- Backup/restore plan covering **definitions and message data** appropriate for the technology/storage, plus restoration rehearsal duration.

Common read commands to build a baseline:

```bash
rabbitmq-diagnostics status
rabbitmq-diagnostics listeners
rabbitmq-diagnostics -q check_local_alarms

rabbitmqctl cluster_status
rabbitmqctl list_vhosts
rabbitmqctl list_policies -p orders
rabbitmqctl list_queues -p orders \
  name type messages_ready messages_unacknowledged consumers

# Feature flag inspection commands/capabilities depend on version.
rabbitmqctl help list_feature_flags
```

If the running broker version supports `rabbitmqctl list_feature_flags`, use it per help to check feature flag states. **Do not enable all feature flags or alter cluster compatibility** just while capturing a baseline: some changes cannot be disabled and affect downgrade capability.

#### Definitions backup is not message backup

An exported definitions file can contain vhosts, users (typically auth data in API-safe form), exchanges, queues, bindings, policies, and parameters depending on method/version. It is **not equivalent to a copy of all messages currently sitting in queues**.

To achieve appropriate RPO/RTO, design backup/restore around storage/queue type, cluster state, replication, and application outbox/replay. Do not declare "RabbitMQ is backed up" simply because `rabbitmqadmin export` returned a JSON file containing topology.

### 13.2. Compatibility checks and per-node plan

Before a rolling upgrade:

1. Read the supported upgrade path for the **source → target version pair**, Erlang runtime, plugins, feature flags, queue types, and mixed-version constraints.
2. Have a realistic rollback strategy: not every new feature flag/data format supports downgrade.
3. Verify the cluster is healthy **before** starting; do not upgrade when a quorum queue lacks majority or a disk alarm is unresolved.
4. Evaluate the voting member count of each critical queue: will shutting down one node leave sufficient majority?
5. Select a canary node or a production-like staging cluster to test the entire change.
6. Ensure clients (Java/Spring) have reconnect/backoff/confirm-unknown handling and idempotency.

**Do not invent an "ad-hoc rolling upgrade" when the RabbitMQ version/queue type requires a specific procedure.** If running the RabbitMQ Cluster Operator, follow the upgrade/reconcile mechanism supported by the operator and RabbitMQ version instead of modifying nodes via CLI outside desired state.

### 13.3. Before maintaining a node: drain vs. remove membership

RabbitMQ provides version-dependent maintenance/drain tools, which may include `rabbitmq-upgrade`:

```bash
# Help check only; DOES NOT change node state.
rabbitmq-upgrade --help
rabbitmq-upgrade help drain
rabbitmq-upgrade help revive
```

Actual drain commands, leader/connection migration capabilities, and usage conditions **depend on version**. Drain does not mean all quorum voting members/stream replicas/classic queue data have been moved; **removing a node from cluster membership** is a separate procedure. Apply only after reading the exact documentation/runbook and performing queue placement preflight.

On the client side:

- Remove the node from the LB so it does not receive **new connections** during maintenance.
- Existing AMQP TCP connections can persist long-term; removing the backend from the LB alone does not close them.
- When connections are cut, consumer unacked deliveries can be redelivered.
- Publisher confirm outcomes can become unknown if the connection drops before ACK/NACK reaches the client.
- Stable event IDs/idempotent consumers handle duplicates; CLI drain cannot "guarantee exactly-once".

### 13.4. After a node is upgraded: do not stop at `ping`

Verify sequentially:

```bash
rabbitmq-diagnostics -q ping
rabbitmq-diagnostics -q check_running
rabbitmq-diagnostics listeners
rabbitmq-diagnostics -q check_local_alarms
rabbitmqctl cluster_status
rabbitmqctl list_queues -p orders \
  name type messages_ready messages_unacknowledged consumers
```

Continue observing queue-specific leaders/members and client reconnection. Do **not** stop the next node merely because the newly upgraded node answers ping if quorum replicas are not yet healthy/caught up or producer confirm latency is out of threshold.

Some queues may still remain healthy even with one node offline, but the cluster has **lost its tolerance for one more failure**. Restore planned redundancy before the next upgrade step.

### 13.5. After the full rolling upgrade

Compare against the baseline:

| Layer | Pre-upgrade | Post-upgrade evidence required |
| --- | --- | --- |
| Node/cluster | Member list, versions, alarms. | All expected nodes running and compatible, no new partitions/alarms. |
| Queue availability | Quorum/leader/replica placement. | Voting members/leader healthy, availability within SLO. |
| Topology | Exchanges, bindings, queues, policies. | Definitions match IaC; no resources created in wrong vhost. |
| Client | Connections/channels, retry/confirm. | Spring AMQP reconnect/consume stable, no runaway reconnect storm. |
| Data | Backlog/outbox/retention/consumer progress. | No unexpected data loss or DLQ spike; replay/reconciliation complete. |
| Performance | Confirm latency p50/p95/p99 and consumer rate. | SLO still met; not merely "lower CPU". |
| Security | Listeners/TLS/users/permissions. | No unintended open ports or escalated privileges. |
| Monitoring | Metrics/traces/log queries. | Alarms/dashboards still work after plugin/API changes. |

Do not declare rollback "easy" if the upgrade modified queue metadata, storage, or feature flags where downgrade is unsupported. In those cases, you need a **forward recovery plan** or restoration verified in staging.

## 14. Automating read-only checks with exit codes

Automation should output clear status, halt when preflight fails, and avoid writing credentials to logs. Bash example using commands verified for the environment's version:

```bash
#!/usr/bin/env bash
set -euo pipefail

echo "[preflight] node ping"
rabbitmq-diagnostics -q ping

echo "[preflight] application running"
rabbitmq-diagnostics -q check_running

echo "[preflight] local resource alarms"
rabbitmq-diagnostics -q check_local_alarms

echo "[preflight] cluster membership snapshot"
rabbitmqctl cluster_status

echo "[preflight] queue backlog snapshot for vhost orders"
rabbitmqctl list_queues -p orders \
  name messages_ready messages_unacknowledged consumers

echo "[preflight] completed"
```

This is an **observation script** run on a host/container with a CLI having the right cookie/nodename. It does not verify quorum members of every queue, measure publisher confirms/consumer DB, or assess the quality of all nodes. If a `-q` check fails, `set -e` stops the script and returns nonzero; when used in CI/CD, capture status/alerts properly and **never suppress errors with `|| true`**.

### 14.1. Do not create an overly heavy health endpoint

A cron running `list_queues` across hundreds of thousands of queues every second can create unnecessary load. A startup probe continuously connecting over Erlang distribution also carries overhead. Separate them:

- **Liveness/readiness probe:** lightweight, stable, targeted check.
- **Monitoring:** Prometheus or Management metrics at an appropriate frequency.
- **Incident snapshot:** detailed query filtered by vhost/queue when investigating.
- **Change gate:** check queue/cluster/application reliability before a rolling upgrade step.

Include timeouts and concurrency limits in automation calling the CLI to avoid spawning piles of hung processes when a node is unresponsive.

### 14.2. Correlate CLI with metrics and logs

`rabbitmqctl list_queues` shows backlog at a point in time; to know **growth/drain rate**, you need time-series metrics. `rabbitmq-diagnostics check_local_alarms` reports current node status, while Prometheus helps determine when the alert started. `rabbitmqadmin` via HTTP API can help an admin backend display snapshots, but should not be polled aggressively to replace a metrics system.

For event-driven workflows, prioritize log fields `messageId`/`correlationId`/`traceId`, publisher confirms, and consumer business status to link CLI data to an actual event; queue depth alone carries no message identity.

## 15. Security and access control for operational tools

### 15.1. Protect the Erlang cookie and distribution ports

`rabbitmqctl` and `rabbitmq-diagnostics` can wield broad power once connected to a broker node using the Erlang cookie. Therefore:

- Never put the Erlang cookie in Git, CI logs, chat, URLs, or unencrypted backup files.
- Restrict who can read the cookie file or exec commands inside the RabbitMQ container.
- Allow Erlang distribution/EPMD only between peers and genuinely required admin hosts.
- Never expose Erlang distribution ports on a public load balancer just to run CLI tools from a laptop.
- Audit risky runtime operations and never share administrative privileges with a Java publisher service account.

### 15.2. Protect the Management HTTP API

- Expose only via private network/VPN/approved bastion or controlled endpoints.
- Prefer HTTPS with CA and hostname verification; never use insecure skip verification.
- Grant Management users/tags and vhost resource permissions following **least privilege**.
- Never embed passwords in command-line process arguments, HTTP URLs, or committed scripts.
- Separate read-only observer accounts from topology-deploying accounts with write/configure permissions.
- Restrict definitions-export/user-inspection rights, as outputs can contain internal configuration.

### 15.3. Establish a two-step approval operational process

For commands modifying cluster membership, deleting/purging queues, rotating secrets, or applying data-impacting policies:

1. One person prepares **read-only evidence**: target cluster/node/vhost, snapshot, reason, and scope.
2. An accountable approver reviews the **exact command/API request** and rollback/forward recovery plan.
3. Execute during a maintenance window, logging request ID/change ID and operator.
4. Re-read results from the CLI and test Java/Spring AMQP with a test event ID.
5. Close the change only when queue availability, security, confirm/error rates, and business SLO pass.

The CLI is a powerful tool, but operational quality depends far more on **scope, verification, and process** than typing speed.

## 16. CLI test matrix on an isolated RabbitMQ lab

Do not use production/shared clusters to intentionally stop nodes, change passwords, reset cookies, delete queues, fill disks, or lose majority. Each case below requires a dedicated test broker/vhost/queue, approved access, and sufficient logs/evidence.

| Case | Test objective | Command/execution path | Expected result |
| --- | --- | --- | --- |
| **T1 — Node reachable** | CLI connects via Erlang to broker. | `rabbitmq-diagnostics ping`. | Success exit code on running test node; does not assert queues are healthy. |
| **T2 — Application running** | Distinguish Erlang process from RabbitMQ app. | `rabbitmq-diagnostics check_running`. | App status accurately reflected; if app is intentionally stopped in lab, check fails. |
| **T3 — Actual listeners** | Identify enabled AMQP and Management ports. | `rabbitmq-diagnostics listeners`. | Ports/protocols match broker config; do not confuse Management 15672 with AMQP 5672. |
| **T4 — Local alarm** | Check resource alarms. | `rabbitmq-diagnostics check_local_alarms`, metrics. | Meaningful alarm snapshot; never run destructive stress tests in production. |
| **T5 — Cluster membership** | Running vs. configured nodes. | `rabbitmqctl cluster_status`. | Distinguish offline members from running; run CLI from authorized node. |
| **T6 — Vhost isolation** | Same queue name across two vhosts. | `rabbitmqctl list_queues -p ...`. | Returns only resources in the specified vhost. |
| **T7 — Read permissions** | Determine where a user has read/write/configure. | `rabbitmqctl list_permissions -p ...`. | Permissions interpreted by resource regex, not inferred from user existence. |
| **T8 — Exchange and binding** | Verify topology of `OrderCreated`. | `list_exchanges`/`list_bindings` or Management API. | Routing key/exchange/queue/vhost match message contract. |
| **T9 — Ready/unacked backlog** | Distinguish undelivered vs. delivered unACKed messages. | `rabbitmqctl list_queues ...`. | Ready/unacked recorded separately; do not conclude ready=0 means DB committed. |
| **T10 — Management plugin disabled** | Test independent HTTP plane. | `rabbitmqadmin` or HTTPS API. | HTTP may fail while Erlang CLI/AMQP still work; do not open public Management. |
| **T11 — Management HTTP user lacks permissions** | Distinguish 401/403 from cluster health. | API call using low-privilege test account. | Proper auth/permission error; do not elevate to administrator to "test". |
| **T12 — Legacy vs. v2 rabbitmqadmin** | Determine syntax by version. | `rabbitmqadmin --help` and subcommand help. | Script uses valid syntax for the installed binary, without mixing command structures. |
| **T13 — Wrong Erlang cookie in lab** | Distinguish CLI distribution error from AMQP authentication. | Test only in authorized environment with recovery path. | `rabbitmqctl` cannot connect; AMQP user/password does not fix the cookie. |
| **T14 — Wrong DNS/nodename** | Distinguish shortname/longname mismatch. | `rabbitmq-diagnostics -n ... ping`. | Diagnose nodename/resolution properly instead of resetting node. |
| **T15 — Missing binding** | Confirm ACK yet message never reaches queue. | App test publish mandatory + `list_bindings`. | Returned message recorded; do not treat confirm ACK as consumer processed. |
| **T16 — Consumer unacked** | Find consumer holding deliveries. | Queue fields + app logs. | Identify unacked/ack lifecycle; do not purge queue. |
| **T17 — Quorum queue missing member** | Distinguish node liveness from queue majority. | Cluster test, queue-specific status. | Node answers ping yet queue without majority cannot serve normally. |
| **T18 — Rolling upgrade canary** | Use CLI to verify each upgrade step. | Pre/post read-only snapshots and synthetic app event. | Advance to next node only when replication, confirms, and consumer/DB are stable. |
| **T19 — Management HTTP TLS mismatch** | Verify hostname/CA. | HTTPS client/`rabbitmqadmin` with test CA. | TLS error classified; do not disable verification. |
| **T20 — Large topology** | Estimate cost of listing queues/connections. | Use a sufficiently large dataset in lab and measure time/CPU. | Choose sensible observation frequency; do not poll heavy CLI every second. |
| **T21 — Operator reconciliation** | Understand desired state in Kubernetes. | On lab cluster using supported RabbitMQ Operator. | Do not apply manual changes assuming the operator will keep them. |
| **T22 — End-to-end verification** | See whether CLI snapshot accurately predicts business result. | Java/Spring publish test event → consumer → DB. | Evidence includes confirm/routing, ACK/commit, and business state, not just status/queue depth. |

### How to evaluate results

For each case, record:

```text
Case ID / run time:
Environment / RabbitMQ version / Erlang version:
CLI binary / version / command used:
Target nodename / vhost / endpoint:
Command nature: READ_ONLY / MUTATING / DESTRUCTIVE:
Expected exit/result:
Actual exit/result:
Broker cluster/queue snapshot:
AMQP client test / publisher confirm / consumer result:
Deviation from expected:
Rollback/cleanup (lab only):
```

Do not include Erlang cookies, passwords, API tokens, or raw sensitive payloads in the report. For mutating/network-blocking commands, record **test data** and verify cleanup restored the lab to an appropriate state.

## 17. Lab exercise: one event, three observation angles

### 17.1. Step A — Create a safe scope

Prepare a test RabbitMQ broker and an independent Java/Spring AMQP test application. Example expected resources:

| Property | Lab value |
| --- | --- |
| Virtual host | `orders` |
| Exchange | `orders.events.x` (`direct`) |
| Routing key | `orders.created` |
| Queue | `orders.created.q` (durable; quorum may be used per test env) |
| Message ID | `evt-lab-001` |
| Workflow/correlation ID | `flow-lab-77` |
| Publisher | `Order Service` |
| Consumer | `Inventory Service` |

Names are illustrative; do not assume resources already exist. Provision topology using organization-approved methods (e.g., IaC, test fixture, or Management API) and ensure correct vhost/user/permissions. **Do not create/delete resources in production** just to run a lesson exercise.

### 17.2. Step B — Inspect node and vhost before publishing

```bash
rabbitmq-diagnostics -q ping
rabbitmq-diagnostics -q check_running
rabbitmq-diagnostics listeners
rabbitmqctl cluster_status
rabbitmqctl list_vhosts
rabbitmqctl list_queues -p orders \
  name messages_ready messages_unacknowledged consumers
```

Save the snapshot. If the broker is only running a single-node lab, do not require `cluster_status` to show three names. If using a three-member quorum queue, there must actually be three voting members and healthy majority in the lab — do **not** infer that from having three Docker containers with similar names.

### 17.3. Step C — Verify routing with `rabbitmqctl` or `rabbitmqadmin`

```bash
rabbitmqctl list_exchanges -p orders name type durable
rabbitmqctl list_bindings -p orders
```

If using `rabbitmqadmin`, choose syntax for the **exact binary version** and Management API endpoint. Do not leave HTTP management publicly open just for lab convenience.

Before sending the event, the learner must identify:

1. Does the exchange exist in `orders`?
2. Which queue does the binding route `orders.created` to?
3. How many consumers does the queue currently have?
4. Is the queue quorum? If so, what is the majority/replica placement?
5. Could another consumer on the same queue pick up the test message?

### 17.4. Step D — Java/Spring AMQP publish and consume

Sample Spring Boot 3.x configuration using a single lab broker endpoint:

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    virtual-host: orders
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Sample sending code to illustrate the logical ID of an event:

```java
import java.util.UUID;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;

String eventId = "evt-lab-001";
String workflowId = "flow-lab-77";
CorrelationData attempt = new CorrelationData(UUID.randomUUID().toString());

rabbitTemplate.convertAndSend(
        "orders.events.x",
        "orders.created",
        "{\"eventType\":\"OrderCreated\",\"orderId\":\"order-lab-001\"}",
        message -> {
            var properties = message.getMessageProperties();
            properties.setMessageId(eventId);
            properties.setCorrelationId(workflowId);
            properties.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
            properties.setContentType("application/json");
            return message;
        },
        attempt);

attempt.getFuture().whenComplete((confirm, error) -> {
    // This is a callback; do not perform heavy DB/HTTP I/O here.
    if (error != null) {
        System.err.println("publish outcome unknown: " + eventId);
    } else if (confirm != null && confirm.isAck()) {
        System.out.println("broker confirm ACK: " + eventId);
    } else {
        System.out.println("broker confirm NACK or unknown: " + eventId);
    }
});
```

This is an **illustrative snippet** using an already-configured `RabbitTemplate`, not a complete standalone application. The lab must check `attempt.getReturned()`/mandatory returns separately so ACK is not mistaken for "routed to queue", and must include a **timeout policy for pending confirms**. A real consumer must ACK at the business commit point, with idempotency when retrying after an unknown outcome.

### 17.5. Step E — Correlate three data sources

Immediately after sending:

1. **Application:** record `eventId`, `correlationId`, confirm/return outcome.
2. **CLI:** inspect queue `messages_ready`, `messages_unacknowledged`, and consumers. If processing is very fast, queue depth may return to 0 before you read it; do not conclude the event never arrived.
3. **Consumer/DB:** record processed event, transaction commit, or processed-event ledger.

Example of a valid timeline:

```text
T0  app: rabbit.publish.attempt eventId=evt-lab-001
T1  broker: publisher confirm ACK
T2  app: rabbit.consume.received eventId=evt-lab-001
T3  DB: business operation committed
T4  consumer: handler completed / ACK requested
```

T1 does not prove T3. T4 is the point where the app/container requests ACK under its semantics, and does not itself create broker confirmation that all side effects were exactly-once. If T2 does not occur, check bindings, vhost, consumer registration, DLQ/retry, and queue quorum.

### 17.6. Step F — Intentional faults, lab only

Choose one of the scenarios:

- Send to a routing key with no binding to observe `mandatory return`/confirm semantics.
- Pause the test consumer so `messages_ready` increases, then resume and watch it drain.
- Send an invalid-schema test message and observe bounded retry/DLQ.
- Disconnect the publisher connection while awaiting confirm, mark outcome unknown, then retry with the same logical event ID.

Do **not** inject faults by deleting user-serving queues, resetting nodes, filling disks, or opening network partitions on a production cluster. After the lab, delete only resources **created by the lab itself** following authorized cleanup procedures.

## 18. Diagnostic table: which command when seeing which error?

| Symptom | Do not jump to conclusions | Priority check | Next step |
| --- | --- | --- | --- |
| `rabbitmqctl` reports `nodedown` | Broker process is definitely dead. | Nodename, DNS, Erlang cookie, EPMD/distribution network, `rabbitmq-diagnostics ping`. | Read node logs/OS service state; distinguish CLI connectivity from AMQP. |
| `rabbitmq-diagnostics ping` succeeds but AMQP connect refused | Node is ready for Java. | `listeners`, firewall, LB, protocol/port. | Test TCP/TLS and AMQP from the client runtime itself. |
| `check_running` fails after startup | Cluster needs a reset. | Service startup logs, compatibility/plugin/resource alarms. | Fix the verified cause; do not run `force_reset` arbitrarily. |
| `cluster_status` lists an offline node | Node is still running just because it appears in membership. | Running vs. configured nodes, partitions, host/network. | Assess quorum queue members and recovery plan. |
| `list_queues` does not show expected queue | Queue was definitely lost. | Right vhost? Was queue declared? Node/API targeting right cluster? | Reconcile topology owner/IaC and declare logs. |
| `list_queues` returns ready=0, very high unacked | Events have finished processing. | Consumer prefetch, DB latency, ACK lifecycle. | Check listener threads, retries, unacked aging. |
| Quorum queue lacks majority | Simply adding a broker node will make the queue healthy. | Voting members and leader of that **specific queue**. | Restore quorum per proper playbook; check replication. |
| HTTP Management returns `401` | Erlang cookie is wrong. | Account/API auth; URL and TLS, user secret. | Do not edit Erlang cookie to fix HTTP Basic auth. |
| HTTP Management returns `403` | RabbitMQ node is down. | User tags/vhost/resource permissions. | Apply approved least-privilege change. |
| HTTP Management returns `404` for vhost `/` | API does not support queues. | URL path, `%2F` encoding, resource existence. | Check endpoint and vhost/queue names. |
| `rabbitmqadmin` reports unknown command | Management plugin is broken. | `rabbitmqadmin --help`, CLI v1/v2 version. | Use syntax matching the installed binary. |
| API works yet `rabbitmqctl` cannot connect | RabbitMQ stopped serving AMQP. | Cookie/nodename/distribution ports, node status. | Check AMQP listener and Management plugin separately. |
| `list_bindings` looks right yet consumer receives nothing | RabbitMQ definitely lost the message. | Queue readiness/quorum, consumer connection, DLQ, routing, ACK logs. | Trace event ID end-to-end. |
| Publisher confirm ACK, returned message present | Message entered the queue. | Mandatory return reason, exchange/binding. | Fix routing/topology; do not mark delivered. |
| Disk alarm and slow publisher | Increasing timeout is enough. | `check_local_alarms`, disk free, queue backlog/retention. | Backpressure, resolve storage safely. |
| Plugin/CLI differs after upgrade | Broker lost data. | Binary versions, supported flags/subcommands, installed plugins. | Read help/version changelog; verify data/queue state. |
| A node is lost after hostname rename | Must reset entire cluster. | RabbitMQ nodename/data volume/hostname mapping and peer discovery. | Follow replace-node/migration runbook. |
| Quorum status healthy yet business is slow | Broker is definitely the bottleneck. | Publisher confirms, consumer/DB p99, ready/unacked. | Separate queueing vs. application processing. |
| Frequent `rabbitmqctl list_connections` is very slow | Need to run it more often. | Connection count, CLI overhead, management metrics. | Reduce frequency/fields; use metrics for time series. |
| Messages vanish from main queue | Someone purged it. | DLX, TTL, consumer ACK, routing, queue policy, operator changes. | Investigate event lineage and audit before concluding. |

## 19. Safe operations checklist for SRE

### 19.1. Tool preparation

- [ ] Identify exact cluster, environment, namespace/host, RabbitMQ and Erlang versions.
- [ ] Understand the three planes: Erlang distribution, Management HTTP API, and AMQP client.
- [ ] Know the CLI binary version; consult `--help`/subcommand help instead of guessing syntax.
- [ ] Manage the Erlang cookie as a secret; keep it out of commands/logs/CI artifacts.
- [ ] Verify Management HTTPS certificate/CA and user permissions securely.
- [ ] Never expose Management or distribution ports publicly for temporary debugging convenience.
- [ ] Use accounts with only required permissions; read-only accounts must not be abruptly elevated.

### 19.2. During diagnosis

- [ ] Start with read-only commands `ping`/`check_running`/`listeners`/`status`.
- [ ] Reconcile `cluster_status` with running nodes; do not merely count configured nodes.
- [ ] For quorum queues, check actual voting members and leader separately.
- [ ] Always specify the vhost explicitly when inspecting queues, exchanges, bindings, and permissions.
- [ ] Know that `messages_ready` differs from `messages_unacknowledged` and business completion.
- [ ] Never treat publisher confirm ACK as consumer/DB success.
- [ ] Check TLS/DNS/TCP errors from the Java client runtime itself when the issue is client connectivity.
- [ ] When HTTP API fails, inspect Management/plugin/API rather than assuming the entire broker is down.
- [ ] Review all logs/metrics alongside timestamps, application deployments, and `eventId`/`correlationId`.

### 19.3. During changes/upgrades

- [ ] Have a backup/recovery plan for **definitions and message data** per queue type, with tested restores.
- [ ] Evaluate feature flags, version compatibility, and upgrade/downgrade paths.
- [ ] Check quorum/leader/replica/alarms before stopping each node.
- [ ] Have a canary/rolling plan with stop criteria and stay within quorum failure tolerance.
- [ ] Know that drain does not mean removing a node from the cluster or moving all replicas.
- [ ] Never run `reset`/`force_reset`/`forget_cluster_node` without an appropriate playbook.
- [ ] Never purge/delete queues or apply broad policy changes just to clear symptoms.
- [ ] Check publisher unknown confirms, consumer redelivery, and idempotency during failover.
- [ ] After each step, verify node/cluster/queue/application state, not just `ping`.
- [ ] Ensure operator/IaC desired state is compatible with any runtime changes.

### 19.4. At incident/change closure

- [ ] Store read-only evidence in authorized storage and redacted.
- [ ] Record which commands ran, which node/vhost was targeted, timestamps, and exit codes.
- [ ] Verify queue topology, listeners/TLS, permissions, quorum members, and capacity remain as expected.
- [ ] Verify a test event with publisher confirm, routing, and consumer/business result.
- [ ] Monitor backlog/DLQ/retry and p95/p99 over an appropriate window.
- [ ] Document uncertainties (unknown confirms, data needing reconciliation) rather than claiming absolute perfection.
- [ ] Update runbooks/monitoring/automation when upgrades alter CLI syntax or output formats.

## 20. Self-check questions

1. How do `rabbitmqctl`, `rabbitmq-diagnostics`, and `rabbitmqadmin` differ in their primary purposes?
2. Which tools typically use the Erlang cookie? Which uses Management HTTP user/password?
3. Why can `rabbitmqadmin` run from a machine outside the broker without carrying the Erlang cookie, if authorized?
4. Does a successful `rabbitmq-diagnostics ping` prove an AMQP queue has quorum and the application published successfully?
5. What information does `check_running` add compared to `ping`?
6. Why does `listeners` not prove a Java client from another VLAN can connect?
7. Which command shows which nodes in the cluster are currently running?
8. Why can an offline node still appear in membership?
9. What do `list_queues` with `messages_ready`/`messages_unacknowledged` help diagnose?
10. When `messages_ready=0`, why can you not conclude consumers committed business work?
11. If publisher confirm ACKs yet the consumer receives nothing, which commands check exchange, binding, and routing key?
12. What does `rabbitmqctl list_permissions -p orders` answer, and why should you not grant admin to every consumer?
13. Can a quorum queue with three voting members and only one online serve writes normally?
14. Why is `rabbitmqctl cluster_status` insufficient to calculate majority for **each queue**?
15. When should you also inspect `rabbitmq-queues quorum_status` or the queue-specific Management API?
16. What differences between `rabbitmqadmin` v1 and v2 can break old shell scripts?
17. Does enabling the RabbitMQ Management plugin mean the `rabbitmqadmin` CLI automatically exists on every client machine?
18. How does HTTP `401/403` differ from an Erlang distribution `nodedown` error?
19. If the Management API returns 404 for vhost `/`, what is one path-encoding cause?
20. Why should you not run `rabbitmqctl reset` when Spring AMQP gets `UnknownHostException`?
21. How do purge queue and delete queue differ, and why are both dangerous for unprocessed messages?
22. How can changing a TTL policy affect data even without deleting a queue?
23. Why is a definitions export not a complete backup of message data?
24. Before a rolling upgrade, how should you check feature flags, replica placement, and client reconnection?
25. Does draining a node from the LB automatically remove it from cluster membership?
26. Why must you verify healthy quorum/replication **before upgrading the next node**?
27. When CLI output formats change, why should you avoid parsing with rigid column/line regexes?
28. When the broker returns confirm ACK alongside a `mandatory` returned message, how must the operator interpret the outcome?
29. Why can a health probe continuously running cluster-wide `list_queues` backfire?
30. What evidence confirms a RabbitMQ incident is resolved **at the business layer**?

## 21. Synthesis scenario: choose the tool before choosing the fix

The operations team receives three alerts simultaneously:

- **Alert A:** Spring AMQP reports `UnknownHostException: mq.internal.example`.
- **Alert B:** Broker on `mq-2` reports a disk alarm and publisher confirms are slow.
- **Alert C:** Quorum queue `payments.confirmed.q` has three voting members, but only one member is online.

You must **not** solve everything with a reset or RabbitMQ restart. Plan the response:

| Alert | First tool/data source | Investigation direction |
| --- | --- | --- |
| A — client DNS | DNS/TCP test from the client runtime itself, then `rabbitmq-diagnostics listeners` if needed. | DNS resolver, FQDN, Kubernetes Service/LB, firewall; do not edit Erlang cookie. |
| B — resource alarm | `rabbitmq-diagnostics check_local_alarms/status`, Prometheus, backlog via `rabbitmqctl`. | Disk capacity, queue retention, consumer throughput, and backpressure; do not purge data arbitrarily. |
| C — quorum | `rabbitmqctl cluster_status` + quorum queue-specific status. | Voting member placement, offline nodes, network partition, data, and recovery playbook. |

When A/B/C have different root causes, three responders can work in parallel under incident procedures, but any mutating action must be coordinated so the cluster does not lose further quorum or block producers from sending recovery events.

### Example of an evidence-based SRE response

> "Node `mq-2` still responds to diagnostics but has a local disk alarm. Cluster membership shows three nodes, yet queue `payments.confirmed.q` only has one of three voting members online, so the queue lacks majority. The Management API returning HTTP success does not change that conclusion. We have temporarily rate-limited publishing, preserved data/outbox, are handling the node/network issue per playbook, and will allow traffic recovery only after verifying quorum, confirms, consumers, and business outcomes."

This is an **illustrative** response, not a statement about a live running environment. It clearly separates which layers have evidence and which still require verification.

**Completion criteria:** the learner selects `rabbitmq-diagnostics` for node health/listeners/alarms, `rabbitmqctl` for cluster/vhost/topology/permissions, and `rabbitmqadmin` for HTTP API administration; knows the difference between the Erlang cookie and HTTP/AMQP credentials; runs read commands targeting the exact node/vhost; avoids uncontrolled `reset`, purge, delete, or policy changes; and uses CLI data to build an upgrade runbook checking quorum, replication, retries, publisher confirms, and consumer business results. **Completion is not merely a CLI returning exit code 0**, but proving the cluster/queues and Java/Spring AMQP flows operate within reliability SLOs.
