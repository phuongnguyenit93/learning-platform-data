# Management UI, HTTP API, and Command-Line Tools

> **Chapter:** Architecture and Protocols  
> **Scope:** RabbitMQ, the Management plugin, the HTTP API, `rabbitmqadmin` v2, `rabbitmqctl`, `rabbitmq-diagnostics`, `rabbitmq-plugins`, `rabbitmq-queues`, `rabbitmq-streams`, and observability/investigation techniques when applications use Java or Spring AMQP.  
> **Audience:** Developers, QA engineers, SREs, and administrators who need to know **which path each tool uses to reach RabbitMQ**, what it may view or mutate, and why management tools **do not replace** messaging protocols.

## 1. Three Ways to Access RabbitMQ: Data Plane, Management Plane, and Node CLI

A RabbitMQ cluster both transfers messages for applications and lets humans and automation inspect or modify configuration. Separate these access paths from the start.

```mermaid
flowchart TB
    APP["Java / Spring AMQP publisher and consumer"] -->|"AMQP 0-9-1 TCP 5672 / TLS 5671"| B[("RabbitMQ broker")]
    UI["Browser Management UI"] -->|"HTTP(S) 15672 / 15671"| M["rabbitmq_management plugin HTTP API"]
    CURL["curl / automation / rabbitmqadmin v2"] -->|"HTTP(S) 15672 / 15671"| M
    M -->|"Cluster info and admin operations"| B
    CLI["rabbitmqctl / diagnostics / queues / plugins"] -->|"Erlang distribution + cookie"| N["Erlang node runtime"]
    N --- B
    PROM["Prometheus scraper"] -->|"HTTP 15692 if plugin enabled"| MET["rabbitmq_prometheus"]
    MET --- B
```

- **Data plane:** AMQP 0-9-1 (standard in Java/Spring), AMQP 1.0, Stream Protocol, and MQTT/STOMP when their plugins are enabled. This is the path carrying publish, consumer delivery, publisher confirms, and acknowledgement semantics.
- **Management plane:** the Management UI is a **web application** built on top of the HTTP API; viewing queues, connections, policies, or users translates into HTTP requests to the management plugin.
- **Node/Erlang CLI plane:** `rabbitmqctl`, `rabbitmq-diagnostics`, and companion utilities talk directly to the **Erlang node** over Erlang distribution using the **Erlang cookie**. They do not “log into the HTTP API” with a RabbitMQ username/password.
- **Telemetry plane:** the Prometheus plugin exposes a dedicated metrics endpoint, far better suited than the Management API for long-term time-series retention.

**Common mistake:** Seeing port `15672` open and pointing Java `ConnectionFactory` to it. The management port **does not speak AMQP**; AMQP apps must target `5672`/`5671` or the configured AMQP listener. Conversely, HTTP `GET /api/queues` is not `basic.consume` and does not create an AMQP consumer.

## 2. Picking the Right Tool for the Job

| Task | Right Tool | Avoid Using |
| --- | --- | --- |
| Quick view of Ready/Unacked counts | UI, HTTP GET for a specific queue, `rabbitmqctl list_queues` | `purge_queue` just to “check numbers” |
| Inspect exchanges, bindings, vhosts, policies | UI, HTTP API, `rabbitmqadmin` v2 | Test-publishing from a client in production without permission |
| Inspect Erlang VM, alarms, listener ports | `rabbitmq-diagnostics` | Relying solely on a UI that may itself be unhealthy |
| List channels/connections, consumer tags | `rabbitmqctl` or UI/API | Looking only at total consumer count |
| Check cluster nodes/partitions | `rabbitmqctl cluster_status`, diagnostics, nodes API | Treating HTTP 200 as proof the whole cluster is healthy |
| Check quorum members/leader | `rabbitmq-queues quorum_status` | Assuming running node count suffices for every queue |
| Investigate streams | `rabbitmq-streams`, stream-specific views | Assuming streams behave like classic queues |
| Enable/disable plugins | `rabbitmq-plugins` with change approval | Arbitrary HTTP requests to manage the Erlang runtime |
| Automate topology/policies | IaC/Topology Operator, HTTP API, `rabbitmqadmin` v2 | Manual UI clicking to rebuild production |
| Long-term metrics and alerting | `rabbitmq_prometheus` + Prometheus/Grafana | Polling cluster-wide `GET /api/queues` every second |
| Send/receive business messages | RabbitMQ Java Client / Spring AMQP / stream client | HTTP `publish`/`get` as the primary messaging path |
| Emergency node recovery/upgrades | Runbooks, `rabbitmq-upgrade`, version-matched CLI | Random reset/stop/delete clicks from the UI |

The core distinction lies in **protocol, authentication identity, and side effects**. `rabbitmqadmin` v2 is an **HTTP API client**; `rabbitmqctl` is an **Erlang node CLI**. Even when both “list queues”, they do not share the same transport, permissions, or failure modes.

## 3. Management Plugin: Enabling and Ports

The Management UI and HTTP API are both provided by `rabbitmq_management`. The plugin ships with RabbitMQ distributions but may not be enabled unless configured; official Docker images tagged `-management` usually pre-enable it.

### 3.1. Enabling the Plugin (Only on Managed Nodes/Labs)

```bash
# MUTATING COMMAND ON PLUGIN STATE — only when authorized.
rabbitmq-plugins enable rabbitmq_management

# READ-ONLY: verify enabled plugins.
rabbitmq-plugins list -e
rabbitmq-diagnostics -s listeners
```

Per RabbitMQ documentation, enabling the management plugin can be done online **without restarting the node**. In multi-node setups, plugin activation and deployment must be consistent—do not configure one node and assume every node automatically serves management endpoints.

### 3.2. Ports to Distinguish

| Default Port | Role | Condition |
| --- | --- | --- |
| `5672` | Plaintext AMQP 0-9-1 | AMQP listener enabled |
| `5671` | AMQP 0-9-1 over TLS | TLS listener configured |
| `15672` | Management UI + HTTP API | Management plugin HTTP listener |
| `15671` | Management UI + HTTP API over HTTPS | Management HTTPS listener configured |
| `15692` | Prometheus HTTP metrics | Prometheus plugin |
| `15691` | Prometheus HTTPS metrics | Prometheus TLS listener |
| `4369` | Erlang EPMD for cluster/CLI | Appropriate operations network |
| `25672` | Erlang distribution between nodes/CLI | Per distribution port configuration |
| `35672–35682` | CLI client-side port range (default) | Shifts with distribution port config |

Not every port is open in every environment. Never expose `25672` or `4369` to the public Internet just because CLI tools fail to connect. Erlang distribution is a sensitive control channel that normally belongs inside a trusted management/cluster network.

### 3.3. Example Loopback HTTP Listener Configuration

```ini
# rabbitmq.conf — single-host test environment example.
management.tcp.ip = 127.0.0.1
management.tcp.port = 15672
```

In production, prefer **HTTPS plus ingress/proxy/ACLs** restricting admin access instead of binding HTTP to all interfaces. Example illustrating TLS config for the management plugin:

```ini
# File paths are illustrative only; real files must exist.
management.ssl.port = 15671
management.ssl.cacertfile = /etc/rabbitmq/tls/ca.pem
management.ssl.certfile = /etc/rabbitmq/tls/server.pem
management.ssl.keyfile = /etc/rabbitmq/tls/server.key

# If only HTTPS is desired, avoid exposing a public HTTP listener.
# How to disable HTTP listener depends on config/version and deployment.
```

Ensure certificates carry the proper SAN hostname, correct file permissions, verified TLS policies, and reverse proxies that preserve `%2F` when querying the default vhost. Do not copy these snippets straight into production without reviewing existing config and certificate provisioning.

### 3.4. Management UI Is an HTTP Client, Not the HA Single Source of Truth

In a cluster, the management plugin on one node collects/aggregates stats from peers; a single HTTP API endpoint can serve **cluster-wide information**, yet that does not prove every member is healthy. During node outages or partitions, the API can return partial/stale data or time out. Always verify cluster membership, per-queue quorum, and actual application message flow.

## 4. Isolated Lab to Practice UI, API, and CLI

You can practice locally using Docker on a development machine. Example `compose.yaml`:

```yaml
services:
  rabbitmq:
    image: rabbitmq:4.4.1-management
    hostname: rabbitmq-mgmt-lab
    container_name: rabbitmq-mgmt-lab
    ports:
      - "127.0.0.1:5672:5672"
      - "127.0.0.1:15672:15672"
      - "127.0.0.1:15692:15692"
    environment:
      RABBITMQ_DEFAULT_USER: labadmin
      RABBITMQ_DEFAULT_PASS: labpass
      RABBITMQ_DEFAULT_VHOST: "/"
    volumes:
      - rabbitmq_mgmt_lab_data:/var/lib/rabbitmq
    healthcheck:
      test: ["CMD", "rabbitmq-diagnostics", "-q", "ping"]
      interval: 10s
      timeout: 5s
      retries: 12

volumes:
  rabbitmq_mgmt_lab_data:
```

This is a **lab**, not a production setup: plaintext HTTP/AMQP, demo credentials, single non-HA broker, and no TLS/certs/backups/limits. Ports bind to `127.0.0.1` to block external access. On a remote Docker host, loopback is **the Docker host's loopback**; use a VPN or SSH tunnel when accessing remotely rather than exposing ports directly.

### 4.1. Starting and Checking

```bash
docker compose up -d
docker compose ps
docker exec rabbitmq-mgmt-lab rabbitmq-diagnostics -q ping
docker exec rabbitmq-mgmt-lab rabbitmq-plugins list -e
docker exec rabbitmq-mgmt-lab rabbitmq-diagnostics -s listeners
```

Open `http://127.0.0.1:15672` and log in with `labadmin/labpass`. If a port is already in use, change the host-side port mapping for **this lab**; never stop another running RabbitMQ without verifying ownership.

### 4.2. Stopping the Lab vs. Deleting All Data

```bash
docker compose down
```

By default, that preserves the named volume. Only for a disposable lab project, once certain every message is test data, consider:

```bash
# DESTRUCTIVE — NEVER use against real data.
docker compose down -v
```

`down -v` deletes the named volume holding the message store and definitions. Never run it to “fix” an HTTP 401, a plugin error, or a RabbitMQ startup failure.

## 5. Exploring the Management UI Along the Message Flow

An effective way to navigate the UI is **cluster → vhost → exchange → queue → consumer/connection → node**, rather than stopping at Overview.

### 5.1. Overview

The overview shows connection/channel/queue/consumer counts, total Ready/Unacked, publish/deliver/ACK rates, and node summaries. Always read stats alongside their time window:

- `Ready` is the count of undelivered messages.
- `Unacked` is the count of deliveries sent under manual acknowledgement for which the broker has not yet received an ACK/NACK/reject.
- `messages = Ready + Unacked` in the relevant scope.
- `publish/s` is not `consumer ACK/s`.
- A high `consumer count` does not guarantee high business success; workers may be stalled on the database.

### 5.2. Queues and Streams

Open a queue to inspect `type` (classic/quorum/stream), `durable`, arguments, consumer count, Ready/Unacked messages, and rates. If a queue has a DLX, check `x-dead-letter-exchange`, `x-dead-letter-routing-key`, or the effective policy. For quorum queues, evaluating fault tolerance requires checking **members, leader, and quorum health**—do not declare safety just because Ready is small.

**Caution:** The **Get messages** button in the UI performs a **consume** operation, not a zero-impact read. Depending on ack mode, it can remove messages or requeue them, changing state and ordering. Never “peek payloads” in production without authorization and a runbook.

### 5.3. Exchanges and Bindings

Open an exchange to check its `type` and bindings. For example, if a producer sends to topic exchange `orders.events` with routing key `orders.created` while queue `orders.work` is bound only with `payments.*`, the message is **unroutable**. If the publisher sets `mandatory=true`, it receives `basic.return`; publisher confirm ACK may still arrive because the broker processed the publish even without a matching queue.

The UI helps spot broken bindings/routing; it **does not** prove the business DB committed.

### 5.4. Connections, Channels, and Consumers

- **Connection:** TCP socket from Java/Spring to the broker, client-provided name, vhost, peer address, channel count, and negotiated heartbeat.
- **Channel:** logical multiplexing inside a connection; delivery tags belong to the channel.
- **Consumer:** subscription on a queue with consumer tag, prefetch, ACK mode, and channel.

When `Unacked` climbs, trace queue → consumers/channels → connections → service/Pod/JVM; do not immediately raise prefetch or restart every Pod. Closing a connection from the UI is a **disruptive action**: all unacked deliveries on that connection can be requeued/redelivered, causing duplicate business side effects if idempotency is missing.

### 5.5. Admin: Users, Vhosts, Policies, and Limits

Admin tabs allow managing resources depending on user roles, though not every UI user has those privileges. Before changing a policy, verify which queues match its regex, priority, version/node support, and rollback plan. Never click `Delete queue`, `Purge`, or change permissions just to make a dashboard look “clean”.

## 6. HTTP API: URI Structure and Methods

The management plugin exposes a REST-like HTTP API at `/api`. It uses HTTP semantics and RabbitMQ user permissions, not the AMQP protocol.

### 6.1. HTTP Methods Differ in Impact

| Method / Endpoint | Meaning | Impact |
| --- | --- | --- |
| `GET /api/overview` | Overview summary | Read |
| `GET /api/nodes` | Node list and metrics | Read |
| `GET /api/vhosts` | List virtual hosts | Read |
| `GET /api/queues/{vhost}/{name}` | Single queue metrics/metadata | Read |
| `GET /api/exchanges/{vhost}/{name}` | Single exchange metadata | Read |
| `GET /api/bindings/{vhost}` | Bindings in vhost | Read |
| `GET /api/connections` | Connections | Read; payload can be large |
| `GET /api/consumers/{vhost}` | Consumers in vhost | Read |
| `GET /api/definitions` | Export schema definitions | Read, yet includes sensitive metadata/credential hashes |
| `PUT /api/queues/{vhost}/{name}` | Declare queue | **Mutating** |
| `PUT /api/exchanges/{vhost}/{name}` | Declare exchange | **Mutating** |
| `POST /api/queues/{vhost}/{name}/get` | Fetch messages from queue | **Consumes messages** |
| `DELETE /api/queues/{vhost}/{name}/contents` | Purge Ready messages | **Destroys Ready data** |
| `DELETE /api/queues/{vhost}/{name}` | Delete queue | **Destroys queue/data** |
| `DELETE /api/connections/{name}` | Close connection | **Drops client connections** |

Having the word “get” at the end of a URL does not make it an HTTP **GET**. `POST /get` alters delivery state and is **not a read-only query**.

### 6.2. URL-Encoding the Default Vhost

The default RabbitMQ vhost is named `/` and must be URL-encoded as `%2F` when passed as a path parameter:

```text
Vhost name:    /
URL path:      /api/queues/%2F/lab.orders.work

Vhost name:    customer-a
URL path:      /api/queues/customer-a/lab.orders.work
```

Queue names containing `/`, `#`, `%`, or special characters must also be percent-encoded **per path segment**. Never concatenate unescaped user input into URL paths; when behind a reverse proxy, ensure the proxy does not decode/rewrite `%2F` into `/` and cause HTTP 404s.

### 6.3. Headers, Auth, and HTTP Status Codes

HTTP API requests typically include `Accept: application/json` and Basic Auth or another configured auth scheme. In the lab you can use `curl -u`, while production requires **HTTPS and secrets**.

| HTTP Status | Likely Meaning | Where to Investigate |
| --- | --- | --- |
| `200` | Read succeeded | Inspect JSON body and scope/vhost |
| `201`/`204` | Resource created/deleted/updated depending on endpoint | Do not assume every endpoint returns the same status |
| `400` | Invalid JSON/input | Check schema and URL encoding |
| `401` | Unauthenticated | Credentials/auth backend, TLS/proxy |
| `403` | Insufficient permissions | User tags, vhost permissions, resource regex |
| `404` | Wrong path/vhost/resource or hidden resource | Compare URL/vhost, plugin, existence |
| `405` | Wrong HTTP method | Check HTTP API reference |
| `409`/`412` | Conflict/conditional precondition depending on endpoint | Check topology/expected state |
| `429`/`503`/`5xx` | Rate limit/overload/proxy/broker error per setup | Retry with backoff, check health metrics |

Never pass `curl --insecure`/`-k` to work around TLS errors in production; fix the CA/trust/hostname instead. HTTP API responses can expose usernames, vhosts, addresses, and resource names, so avoid dumping raw bodies to public logs.

## 7. Calling Read-Only HTTP APIs with curl

In the Section 4 Docker lab, all examples target `127.0.0.1:15672` with user `labadmin`. To keep passwords out of shell history, pass `--user labadmin` so `curl` prompts interactively; in automation, use a secret store or credential helper.

### 7.1. Reading Overview, Nodes, and Vhosts

```bash
# READ-ONLY: curl will prompt for labadmin's password.
curl --fail --silent --show-error \
  --user labadmin \
  -H 'Accept: application/json' \
  'http://127.0.0.1:15672/api/overview'

curl --fail --silent --show-error \
  --user labadmin \
  'http://127.0.0.1:15672/api/nodes'

curl --fail --silent --show-error \
  --user labadmin \
  'http://127.0.0.1:15672/api/vhosts'
```

In Bash, `\` is the line-continuation character. On PowerShell 5.1, write commands on **one line** or invoke `curl.exe` instead of PowerShell's `curl` alias; credential handling on Windows can also vary by shell.

### 7.2. Reading **One Specific Queue** Instead of Listing All Queues

```bash
# Returns 404 if lab.orders.work has not been created yet.
curl --fail --silent --show-error \
  --user labadmin \
  'http://127.0.0.1:15672/api/queues/%2F/lab.orders.work'
```

Key JSON fields to inspect:

| Field | Value/Meaning | Avoid Misinterpreting |
| --- | --- | --- |
| `name`, `vhost`, `type` | Queue identity and type | Same name in another vhost is a different queue |
| `durable`, `arguments` | Topology/optional args | Durable does not imply quorum replicas |
| `policy`, `operator_policy` | Effective policy (if any) | Don't judge solely from client x-arguments |
| `messages_ready` | Messages ready for delivery | Excludes Unacked |
| `messages_unacknowledged` | Delivered, unacked messages | Does not prove workers are actively using CPU |
| `messages` | Total Ready + Unacked | Not count of unique business events |
| `consumers` | Consumer subscriptions | Does not prove application health |
| `message_stats` | Activity counters/rates | May be absent with no activity |
| `node`/leader/online replicas | Placement, per queue type/version | One field alone is insufficient for quorum health |

If `lab.orders.work` is missing during a production incident investigation, never create it via the API just to “make `curl` return 200”; verify the vhost, queue name, application declarations, and ownership.

### 7.3. Filtering and Pagination When Listing Queues

`GET /api/queues` or `GET /api/queues/{vhost}` can return **a massive object list** and add overhead on large clusters. The RabbitMQ HTTP API supports pagination on list endpoints: check your running version's docs for `page`, `page_size`, and the `pagination` flag.

```bash
# READ-ONLY; fetches only the first page in vhost /.
curl --fail --silent --show-error \
  --user labadmin \
  'http://127.0.0.1:15672/api/queues/%2F?page=1&page_size=50&pagination=true'
```

When paginated responses wrap results in pagination metadata, scripts must parse `items`, page totals, and counts matching the schema—never hardcode “the response is always a JSON array” once pagination is enabled. Detailed queue-list queries can also be heavy; **querying a single queue by name** is far cheaper and more precise.

### 7.4. Reading Connections and Consumers

```bash
curl --fail --silent --show-error \
  --user labadmin \
  'http://127.0.0.1:15672/api/connections'

curl --fail --silent --show-error \
  --user labadmin \
  'http://127.0.0.1:15672/api/consumers/%2F'
```

Connection responses can be huge and contain peer addresses, auth users, client properties, and rates—operational data that **should not be posted publicly**. In production, use appropriately scoped monitoring endpoints and redact before pasting into tickets.

### 7.5. Reading Schema Definitions Without Message Payloads

```bash
# Lab only / when configuration export is authorized.
curl --fail --silent --show-error \
  --user labadmin \
  'http://127.0.0.1:15672/api/definitions'
```

A definitions export normally includes users, vhosts, permissions, exchanges, queues, bindings, policies, and runtime parameters. It **does not** replace full backups containing the message store, quorum logs, or stream data. Definition files can contain password hashes, URIs, and sensitive parameters; encrypt and restrict access.

## 8. Mutating Topology via HTTP API: Safe Lab Practice

You can declare exchanges/queues via HTTP `PUT` instead of an AMQP client or CLI. Understand the effects before running them.

### 8.1. Creating a Topic Exchange and a Classic Queue

```bash
# TOPOLOGY-MUTATING COMMANDS — lab only, never on shared brokers.
curl --fail --silent --show-error \
  --user labadmin \
  -X PUT \
  -H 'Content-Type: application/json' \
  -d '{"type":"topic","durable":true,"auto_delete":false,"internal":false,"arguments":{}}' \
  'http://127.0.0.1:15672/api/exchanges/%2F/lab.orders.events'

curl --fail --silent --show-error \
  --user labadmin \
  -X PUT \
  -H 'Content-Type: application/json' \
  -d '{"durable":true,"auto_delete":false,"arguments":{"x-queue-type":"classic"}}' \
  'http://127.0.0.1:15672/api/queues/%2F/lab.orders.work'
```

Because `lab.orders.work` uses `x-queue-type=classic`, you cannot change it to `quorum` on the existing queue of the same name. Queue type and many `x-arguments` are immutable; conflicting redeclarations fail with precondition errors. To switch queue types, use a planned migration, replay, or blue-green topology.

### 8.2. Binding the Queue to the Exchange

```bash
# MUTATING COMMAND — lab only.
curl --fail --silent --show-error \
  --user labadmin \
  -X POST \
  -H 'Content-Type: application/json' \
  -d '{"routing_key":"orders.created","arguments":{}}' \
  'http://127.0.0.1:15672/api/bindings/%2F/e/lab.orders.events/q/lab.orders.work'
```

`/e/` marks the source **exchange**; `/q/` marks the destination **queue**. For other bindings, check the endpoint reference for exchange-to-exchange bindings. Repeating actions in IaC requires **idempotency** and checking existing definitions; never assume every `POST` is harmless to retry blindly.

### 8.3. Why Not Use the Management HTTP API for Primary Publish/Consume?

RabbitMQ provides HTTP endpoints to publish and get messages, yet official documentation **discourages** using them as a general messaging transport because:

- Short-lived HTTP requests carry far higher overhead than long-lived AMQP connections.
- Publisher confirms, consumer acknowledgements, prefetch, credit/flow control, and streaming are properly supported by AMQP/stream libraries.
- HTTP `POST /get` is a consume action; polling alters queue state and ordering.
- In Java or Spring AMQP, use `RabbitTemplate`, the Java Client, or the stream client; reserve the HTTP API for **operations, config checks, and ad-hoc dashboards**.

### 8.4. Destructive Actions Need Guardrails

| Operation | Risk | Prerequisite |
| --- | --- | --- |
| `DELETE /api/queues/.../contents` | Deletes Ready messages | Confirmation of lab queue, backup, change owner |
| `DELETE /api/queues/...` | Deletes entire queue and durable data | Inventory of producers, consumers, and data |
| `DELETE /api/connections/...` | Drops TCP, requeues unacked | Idempotent consumers, redelivery assessment |
| `PUT policy` | Regex may affect many queues | Review regex, priority, and vhost |
| `PUT definitions`/import | Changes topology, auth, and policies | Snapshot export, diff, approval, rollback |
| `POST /api/queues/.../get` | Consumes; may requeue or drop | Test queues only and explicit ackmode |

Never pre-fill destructive commands with production hostnames. Even in a lab, distinguish an idle empty queue from one holding another test's messages.

## 9. `rabbitmqadmin` v2: A CLI Speaking HTTP, Not Erlang Distribution

`rabbitmqadmin` v2 is a **standalone** CLI using the Management HTTP API. It fits scripting and interactive admin from a laptop, CI runner, or bastion with HTTPS access and no Erlang cookie.

RabbitMQ now ships `rabbitmqadmin` v2 with syntax **different from v1**. Do not mix v1 arguments (such as `declare queue name=x`) with v2 (such as `queues declare --name x`) expecting compatibility.

### 9.1. Installing/Checking the Tool

`rabbitmqadmin` v2 is distributed via RabbitMQ project releases as a standalone binary/tool, separate from `rabbitmqctl` which ships with the Erlang node. Install it separately on client hosts (or use a standardized tooling image). Check help first:

```bash
rabbitmqadmin --help
rabbitmqadmin queues --help
rabbitmqadmin show overview --help
```

The read examples below assume a **connection profile** is configured for your lab HTTP API endpoint. You can also pass `--host`, `--port`, `--username`, and `--password` per help. Production should use HTTPS, certificate verification, and secret injection—never put passwords in shell history.

### 9.2. Read-Only Commands in `rabbitmqadmin` v2

```bash
# READ-ONLY; requires configured profile/credentials.
rabbitmqadmin show overview
rabbitmqadmin nodes list
rabbitmqadmin vhosts list
rabbitmqadmin --vhost "/" queues list
rabbitmqadmin --vhost "/" exchanges list
rabbitmqadmin --vhost "/" bindings list
rabbitmqadmin --vhost "/" consumers list
rabbitmqadmin connections list
rabbitmqadmin channels list
```

A specific queue:

```bash
rabbitmqadmin --vhost "/" queues show \
  --name "lab.orders.work" \
  --columns "name,type,messages,consumers"
```

For script-friendly output, use `rabbitmqadmin --non-interactive show overview`. V2 does not emit arbitrary JSON/CSV across every command as some tools do; when stable JSON is required, **call the HTTP API directly** and validate its schema.

### 9.3. Mutating Commands via v2 (Example Only, Do Not Run in Production)

```bash
# TOPOLOGY-MUTATING — lab only.
rabbitmqadmin --vhost "/" exchanges declare \
  --name "lab.orders.events" \
  --type "topic" \
  --durable true

rabbitmqadmin --vhost "/" queues declare \
  --name "lab.orders.work" \
  --type "classic" \
  --durable true
```

V2 places **global options before the subcommand**: `rabbitmqadmin --vhost "/" queues list`; do not put `--vhost` after the subcommand expecting the parser to accept it.

### 9.4. Key Differences Between `rabbitmqadmin` and `rabbitmqctl`

| Aspect | `rabbitmqadmin` v2 | `rabbitmqctl` |
| --- | --- | --- |
| Protocol | HTTP API | Erlang distribution |
| Auth | RabbitMQ user / HTTP auth | Erlang cookie |
| Network | 15672/15671 or custom proxy | Distribution ports / EPMD |
| Suited for remote laptops | Yes, with HTTPS+ACL | Erlang ports are rarely exposed externally |
| Resource CRUD | Yes, many endpoints | Partial, especially runtime/vhost/user/policy |
| Erlang runtime/node operations | Does not replace core CLI | Stronger for node state and lifecycle |
| When management plugin is down | May become unusable | Still works if Erlang node accepts CLI |
| Security | User tags / permissions | Cookie grants high trust; keep in trusted zone |

**Do not** assume v2 is a drop-in replacement for v1; always check docs for the exact installed version.

## 10. Command-Line Tool Suite Bundled with RabbitMQ

RabbitMQ ships several executables with distinct responsibilities; record exact command names in runbooks:

| Tool | Focus | Read-Only Examples |
| --- | --- | --- |
| `rabbitmqctl` | Queues, users/vhosts, connections/channels, policies, cluster, app state | `list_queues`, `list_connections`, `cluster_status` |
| `rabbitmq-diagnostics` | Node VM, ports, alarms, networking, health | `ping`, `status`, `listeners`, `check_running` |
| `rabbitmq-plugins` | Plugin state and activation | `list -e` |
| `rabbitmq-queues` | Queue operations, quorum status, rebalancing | `quorum_status` |
| `rabbitmq-streams` | Stream operations | `stream_status` |
| `rabbitmq-upgrade` | Maintenance/upgrade helpers | `help`, version-specific status checks |
| `rabbitmqadmin` v2 | Remote HTTP-based administration | `show overview`, `queues list` |

On Windows, RabbitMQ-installed tools have `.bat` suffixes (`rabbitmqctl.bat`, `rabbitmq-diagnostics.bat`, etc.); on Linux/macOS, invoke the command name directly. Each tool's `help` command is the **source of truth for your local version**, since plugins can register extra subcommands.

### 10.1. Plugin Subcommand Discovery

A RabbitMQ plugin can provide CLI subcommands. Only when the plugin is enabled and listed in the enabled plugins file will those subcommands be discovered by the CLI tool. Therefore, a **missing CLI subcommand** may simply mean the plugin is disabled or from a different version, not that RabbitMQ is broken.

```bash
rabbitmqctl help
rabbitmq-diagnostics help
rabbitmq-queues help
rabbitmq-streams help
rabbitmq-plugins help

# View help for a single command before running it:
rabbitmq-diagnostics help status
rabbitmqctl help list_queues
```

## 11. `rabbitmqctl`: Inspecting Queues, Consumers, Channels, Connections, and Clusters

`rabbitmqctl` is normally executed on the broker host, inside the RabbitMQ Pod, or from a bastion with Erlang distribution access and the matching cookie. Examples below target the **lab** container:

### 11.1. Cluster and Broker State

```bash
docker exec rabbitmq-mgmt-lab rabbitmqctl cluster_status
docker exec rabbitmq-mgmt-lab rabbitmqctl status
docker exec rabbitmq-mgmt-lab rabbitmqctl list_feature_flags
```

`cluster_status` displays membership/running nodes, partitions, and related state. A three-node cluster with two nodes up still does not guarantee **every** quorum queue has a majority: check each queue's membership.

### 11.2. Queues and Totals

```bash
docker exec rabbitmq-mgmt-lab rabbitmqctl list_queues -p / \
  name type durable messages messages_ready \
  messages_unacknowledged consumers
```

Always specify `-p` on reads to avoid confusing identically named queues in different vhosts. On a cluster, this command collects data across nodes and becomes expensive with very large queue counts; do not poll more frequently than needed.

### 11.3. Connections, Channels, and Consumers

```bash
docker exec rabbitmq-mgmt-lab rabbitmqctl list_connections \
  name user vhost state peer_host peer_port channels

docker exec rabbitmq-mgmt-lab rabbitmqctl list_channels \
  name user vhost connection consumer_count \
  messages_unacknowledged prefetch_count

docker exec rabbitmq-mgmt-lab rabbitmqctl list_consumers -p /
```

Tracing workflow when `Unacked` is high:

1. `list_queues` identifies which queue holds deliveries.
2. `list_consumers` finds subscriber/consumer tags.
3. `list_channels` identifies the channel holding Unacked and its prefetch.
4. `list_connections` maps the channel to user, host, and client.
5. Application logs, Java thread dumps, and JDBC pool metrics pinpoint where the listener is blocked.

Never assume `consumers=10` means 10 workers are progressing cleanly; they may all be stalled waiting on a DB or network call without ACKing.

### 11.4. Distinguishing Read Commands from State-Changing Commands

| Command | Category | Warning |
| --- | --- | --- |
| `rabbitmqctl list_queues` | Read | Heavy with hundreds of thousands of queues |
| `rabbitmqctl cluster_status` | Read | Does not replace per-queue quorum health |
| `rabbitmqctl list_connections` | Read | Output includes sensitive IPs/users |
| `rabbitmqctl add_user` | Mutating | Requires strict authorization and auditing |
| `rabbitmqctl set_permissions` | Mutating | Easy to grant overly broad `.*` |
| `rabbitmqctl set_policy` | Mutating | Regex can match many queues; plan rollback |
| `rabbitmqctl close_connection` | Disruptive | Requeues unacked; potential duplicate side effects |
| `rabbitmqctl purge_queue` | Destroys Ready data | Never use to fix Unacked |
| `rabbitmqctl reset` | Risks wiping local state | Not a normal restart procedure |
| `rabbitmqctl stop_app` / `shutdown` | Stops service | Requires quorum/capacity/maintenance gates |

**Rule:** A command is “read-only” if it does not mutate broker state; however, commands scanning many objects still carry overhead. Apply least privilege and rate-limited diagnostics when a cluster is under stress.

## 12. `rabbitmq-diagnostics`: Readiness, Listeners, and Alarms

Unlike `rabbitmqctl`, which focuses on resources and administration, `rabbitmq-diagnostics` focuses on Erlang runtime and RabbitMQ node health.

### 12.1. Essential Commands to Know

```bash
# READ-ONLY inside the lab container.
docker exec rabbitmq-mgmt-lab rabbitmq-diagnostics -q ping
docker exec rabbitmq-mgmt-lab rabbitmq-diagnostics -s status
docker exec rabbitmq-mgmt-lab rabbitmq-diagnostics -s listeners
docker exec rabbitmq-mgmt-lab rabbitmq-diagnostics -q check_running
docker exec rabbitmq-mgmt-lab rabbitmq-diagnostics -q check_local_alarms
```

Understand what each check proves:

| Check | Proves | Does **Not** Prove |
| --- | --- | --- |
| `ping` | Erlang node responds to CLI | Queues/consumers are processing |
| `status` | Node runtime/broker details | End-to-end business success |
| `listeners` | Which ports the node is bound to | Client firewall/proxy reachability |
| `check_running` | RabbitMQ application is running | Producer confirms meet SLO |
| `check_local_alarms` | Node currently has no local alarms | Whole cluster/queue replicas are healthy |
| `check_port_connectivity` (where supported) | Reachability to relevant ports | Does not replace connection auth or business tests |

If `ping` PASSES while `check_running` FAILS, the Erlang runtime is up while the RabbitMQ application is not yet ready. If `check_running` PASSES while `check_local_alarms` reports a disk/memory alarm, publishers can still be blocked. Even if all pass, Java workers may still fail to ACK because they are stuck on a DB.

### 12.2. Check Actual Listeners Before Declaring Service Down

```bash
rabbitmq-diagnostics -s listeners
```

If `5672` is listening without `15672`, the management plugin may be disabled or the HTTP listener restricted/moved. Never look for AMQP errors on port `15672`. If the Management UI times out while Java AMQP continues publishing/consuming, the **management plane** may have failed independently of the **data plane**.

### 12.3. Target the Right Node in Docker/Kubernetes

- `docker exec rabbitmq-mgmt-lab ...` executes the CLI **inside** the Erlang node container, where matching cookie and CLI version usually reside.
- On Kubernetes, `kubectl exec` into **the exact RabbitMQ Pod** or use Operator-supported tools—avoid running CLI from an app Pod lacking the cookie.
- When invoking `-n rabbit@...` from a host or bastion, verify nodename, DNS, EPMD, Erlang distribution ports, and cookie access.
- Never commit the cookie to Git or paste it into chat/tickets; the cookie grants cluster-level trust.

## 13. `rabbitmq-queues`, `rabbitmq-streams`, `rabbitmq-plugins`, `rabbitmq-upgrade`

Not every question is answered by `list_queues`. Quorum queues, streams, and maintenance workflows require specialized tools.

### 13.1. Quorum Queue Status

```bash
# Read-only. Works only when orders.work is actually a quorum queue.
rabbitmq-queues -n rabbit@rmq-a quorum_status -p orders orders.work
```

Shows online members, leader, and quorum state. **A three-replica quorum queue needs a 2/3 majority**, and the command requires exact queue and vhost names. If the target is a classic queue, do not run `quorum_status` and conclude “the queue is broken” simply because the command does not match the queue type.

**Never run** `rabbitmq-queues grow`, `shrink`, `rebalance`, or `delete_member` without a maintenance plan and quorum verification. Changing members/leaders can affect availability and data.

### 13.2. Streams

```bash
# Read-only; stream/vhost names are examples.
rabbitmq-streams -n rabbit@rmq-a stream_status -p orders orders.events.stream
```

Streams have retention, offsets, segments, and a producer/consumer model distinct from AMQP classic/quorum queues. Do not judge full stream replication/replay health solely from `messages_ready`/`Unacked`. Use stream-specific status and lag metrics.

### 13.3. Plugins

```bash
rabbitmq-plugins list
rabbitmq-plugins list -e

# MUTATING — run ONLY when authorized, e.g. enabling management in lab:
# rabbitmq-plugins enable rabbitmq_management
```

Plugins affect listener ports, HTTP endpoints, and CLI command discovery. Before upgrading the broker, verify compatibility for both bundled and community plugins. Never disable `rabbitmq_management` during an incident when SREs rely on the UI to investigate unless planned explicitly.

### 13.4. Upgrade/Maintenance Tools

`rabbitmq-upgrade` provides maintenance helpers like `drain` and `revive` depending on version, while stopping/restarting services is usually managed by systemd/Kubernetes. Do not confuse `drain` with “emptying queues”; it places the node in maintenance mode, closes/blocks client connections, and transfers leadership where appropriate. Before touching a live cluster, review upgrade/rolling-upgrade docs and **quorum safety gates**, not just CLI help.

## 14. Authorization: Management Tags Are Not AMQP Resource Permissions

RabbitMQ enforces **two key permission layers**: *management user tags* govern access to admin UI/API views, while *resource permissions* `configure`/`write`/`read` govern actions on queues and exchanges **within a vhost**.

| Management Tag | Typical Privileges | Do Not Assume |
| --- | --- | --- |
| No tag | No Management UI/API access | Can still use AMQP if granted resource perms |
| `management` | View resources in permitted vhosts and own connections/channels | Cannot view the whole cluster |
| `policymaker` | Same as `management`, plus manage policies/parameters | Cannot modify users by default |
| `monitoring` | View node-level stats, other users' connections/channels, global stats | Does not automatically grant publish/consume/configure on resources |
| `administrator` | Manage vhosts, users, permissions, connections | Does not bypass every AMQP resource permission automatically |

A user tagged `administrator` is **not automatically permitted** to consume every queue. Conversely, a Java/Spring user with `read` on a queue can consume via AMQP even with **zero** UI access. Never grant `administrator` to every application just to let them auto-declare topology.

### 14.1. `configure`, `write`, and `read` Are Three Regexes

- `configure`: create/delete queue/exchange structures.
- `write`: publish to exchanges and certain binding operations.
- `read`: consume/get from queues and certain binding operations.
- Regexes are evaluated against **resource names inside the corresponding vhost**.
- `'^$'` matches no normal resource names and is commonly used to deny operations.

Example creating a monitoring account in the **lab** (mutating operation):

```bash
# MUTATING: execute only on a lab broker under your control.
docker exec rabbitmq-mgmt-lab rabbitmqctl add_user \
  lab-monitor 'REPLACE_WITH_LAB_SECRET'
docker exec rabbitmq-mgmt-lab rabbitmqctl set_user_tags \
  lab-monitor monitoring
docker exec rabbitmq-mgmt-lab rabbitmqctl set_permissions \
  -p / lab-monitor '^$' '^$' '^$'
```

In real deployments, provision users via secret management/automation, verify scoped read-only API access, and confirm the account cannot publish, purge, or mutate. Management tags grant **observability**, not resource regex rights. Never leak real passwords into shell history, chat, or tickets.

### 14.2. Why Can `guest` Fail to Log In Remotely?

The default `guest` user is restricted to loopback access. If an SRE tries `guest/guest` from a laptop against a remote broker and fails, that is likely a **built-in security protection**. Never disable loopback restrictions or expose management ports to the Internet; create dedicated users, enforce HTTPS/VPN, and assign least-privilege permissions.

### 14.3. The Erlang Cookie Is a Separate Authentication Mechanism

Core CLI tools authenticate to the Erlang node via `.erlang.cookie`, completely separate from HTTP Basic/OAuth users. If the CLI fails authentication while the UI logs in fine, inspect the cookie, `RABBITMQ_NODENAME`, DNS, EPMD, and distribution ports—**do not** change the RabbitMQ HTTP password, as that will not fix a cookie mismatch.

The cookie is a cluster-level secret: never commit it to Git, paste it in logs/tickets, or copy it into every Pod just to run diagnostics. Use controlled `docker exec`/`kubectl exec` or a bastion inside a trusted zone.

## 15. Protect the Management Plane with Network Controls, TLS, and Auditing

The Management UI/API can alter permissions, policies, or drop connections. Both management ports and Erlang distribution must stay inside controlled networks.

| Source | Target | Common Port | Rule |
| --- | --- | --- | --- |
| Java/Spring application | AMQP listener | 5671 TLS | Per-app user and vhost |
| SRE VPN/bastion | Management UI/API | 15671 HTTPS | Allowlist, auditing, MFA at ingress/IdP |
| Automation runner | HTTP API | 15671 HTTPS | Least-privilege service account |
| Prometheus scraper | Metrics endpoint | 15692 or TLS listener | Internal telemetry network |
| RabbitMQ cluster peers | EPMD/distribution | 4369/25672 and custom config | Cluster-only network |
| CLI operator/agent | Erlang distribution | Per CLI/node config | Trusted admin network |
| Public Internet | Management/CLI | – | **Do not expose** |

**HTTPS is more than changing the URL.** It requires matching SAN hostnames, CA chains, verification, secret rotation, and reverse-proxy rules that do not decode away `%2F` in vhost paths. Never use `curl -k`/`--insecure` as a production workaround; fix trust and hostnames.

When securing the API:

1. Authenticate with scoped user roles; avoid admin accounts for dashboards.
2. Open ports only to VPN/bastions and monitoring clients.
3. Never place Basic credentials in query strings or public logs.
4. Bound list/polling frequency, body size, and concurrent management requests.
5. Audit user, permission, policy, queue, and connection-closure actions.
6. Alert on brute-force or anomalous management login attempts.
7. Treat `GET /api/definitions` as sensitive data even without message payloads: it can hold password hashes, URIs, and parameters.

## 16. Management Stats vs. Prometheus: Two Different Purposes

The management plugin samples stats periodically and stores them in **volatile memory**, suitable for interactive investigation but unsuited to long-term time series. RabbitMQ recommends Prometheus/Grafana for production metrics, alerting, and longer retention.

### 16.1. Why Can the UI Lag or Diverge?

- Statistics have a sampling interval and do not update on every microsecond `basic.ack`.
- Counters/rates may not appear yet if a queue has seen no traffic.
- Restarting the stats database can clear chart history while **durable messages remain intact**.
- Application `publish attempt` differs from broker accepted/routed publish.
- Consumer `ACK/s` differs from publisher confirm `ACK/s`.
- Node outages or partitions can cause missing or duplicated scope aggregation if dashboards mishandle them.

`collect_statistics_interval` configures the sampling interval in milliseconds. On large clusters, raising the interval lowers overhead at the cost of slower UI updates:

```ini
# rabbitmq.conf — illustrative value only; do not change blindly in production.
collect_statistics_interval = 30000
```

### 16.2. Prometheus Metrics

Enable the plugin in the **lab**:

```bash
docker exec rabbitmq-mgmt-lab \
  rabbitmq-plugins enable rabbitmq_prometheus

curl --fail --silent --show-error \
  'http://127.0.0.1:15692/metrics'
```

The detailed endpoint lets you select metric families:

```bash
curl --fail --silent --show-error \
  'http://127.0.0.1:15692/metrics/detailed?family=queue_coarse_metrics&family=queue_delivery_metrics&vhost=%2F'
```

Sample PromQL queries (verify exact series/label names against your plugin version):

```promql
rabbitmq_detailed_queue_messages_ready{
  vhost="/", queue="lab.orders.work"
}
```

```promql
rabbitmq_detailed_queue_messages_unacked{
  vhost="/", queue="lab.orders.work"
}
```

```promql
rate(
  rabbitmq_detailed_queue_messages_acked_total{
    vhost="/", queue="lab.orders.work"
  }[5m]
)
```

`messages_ready`/`unacked` are **gauges**, whereas `messages_acked_total` is a **counter**. Never compute `rate(messages_ready[5m])` as ACK/s. In multi-node clusters, check whether metrics are node-local or cluster-wide before calling `sum`, to avoid double counting.

### 16.3. Multi-Layer Dashboard

| Panel | Question It Answers |
| --- | --- |
| Nodes, memory/disk alarms | Are Erlang/nodes healthy with sufficient headroom? |
| Quorum members, stream status | Does each queue/stream still have a majority and leader? |
| Ready, Unacked, and message age | How deep are the backlog and in-flight work? |
| Publisher confirmed/s, NACK, returns | Are producers handing messages to the broker safely? |
| Consumer ACK/s, redelivery/s, DLQ | Are workers progressing or stuck in a retry hot loop? |
| Java/Spring processing p99 | Is a business dependency stalling? |
| Business DB commits, inbox/outbox pending | Are end-to-end business effects succeeding? |
| Connection/channel churn | Are clients hitting a reconnect storm? |

**Never treat HTTP API 200 as proof that the broker application, quorum, and business services are all healthy.**

## 17. Scoped Health Checks in Clusters and Kubernetes

```mermaid
flowchart TD
    UI["UI/API returns HTTP 200"] --> G{"Entire cluster healthy?"}
    G -->|"Not necessarily"| CLI["rabbitmqctl cluster_status / diagnostics"]
    CLI --> Q["Per-queue quorum / stream status"]
    Q --> CLIENT["Java/Spring AMQP publish confirm + consume ACK"]
    CLIENT --> DB["Business DB commit / SLO"]
    DB --> PASS{"All gates PASS?"}
    PASS -->|"Yes"| OK["Healthy within tested scope"]
    PASS -->|"No"| INC["Incident / investigation"]
```

- `rabbitmq-diagnostics ping` proves the Erlang node responds, not that the RabbitMQ app is running.
- `check_running` proves the RabbitMQ application is running, not that queues still hold quorum.
- `check_local_alarms` checks local alarms, not that the entire cluster is alarm-free.
- `cluster_status` shows members/partitions, not the quorum of **every** queue.
- `rabbitmq-queues quorum_status` inspects a specific queue, not whether the business DB committed.
- An AMQP publish/consume smoke test verifies the client path, while business idempotency/SLOs remain necessary.

With the RabbitMQ Kubernetes Cluster Operator, make configuration changes through the CR/Operator lifecycle. `kubectl get pods` showing `Running` does not guarantee queue majorities. Avoid editing Operator-managed StatefulSets directly; drive changes through CRs/IaC and watch events and `preStop`/termination grace periods.

## 18. Connecting to Java/Spring AMQP: Monitoring Does Not Replace the Data Plane

Java/Spring applications must connect to the **AMQP port**, never using the Management API for regular publishing/consuming.

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

public final class RabbitConnectionCheck {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        // URI for local Docker lab only; never use over public networks.
        factory.setUri("amqp://labadmin:labpass@127.0.0.1:5672/%2F");
        factory.setConnectionTimeout(5000);
        factory.setRequestedHeartbeat(30);

        try (Connection c = factory.newConnection("lab-java-client");
             Channel ch = c.createChannel()) {
            System.out.println("AMQP channel open=" + ch.isOpen());
        }
    }
}
```

With Spring Boot:

```yaml
spring:
  rabbitmq:
    addresses: "broker-a.internal.example:5671,broker-b.internal.example:5671"
    virtual-host: orders
    username: orders-app
    password: PLACEHOLDER_USE_SECRET_STORE
    ssl:
      enabled: true
    requested-heartbeat: 30s
    connection-timeout: 5s
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 20
        concurrency: 2
```

Spring's `AcknowledgeMode.AUTO` is container ACK after listener success, distinct from AMQP `autoAck=true`. If publishers receive confirms while `Unacked` climbs, inspect consumer channels and Java/DB processing—do not raise the management plugin stats interval to “fix” a business bottleneck.

For tracing, attach `messageId`/`correlationId` in the application and log by event ID, yet **never put event IDs into Prometheus labels**. Never use HTTP `POST /get` to search for a payload by event ID because it is a destructive consume action, not a read-only search.

## 19. Three Real-World Investigation Scenarios

### Case A — Java Publishes Fine, but Management UI Fails

**Premise:** Java Client connects on `5672` and publisher confirms succeed. Browser access to `http://127.0.0.1:15672` returns connection refused.

**Do not conclude:** “RabbitMQ broker is down.” If the broker confirms AMQP publishes and consumers keep ACKing, at least the data plane is running.

**Diagnostic steps:**

1. `rabbitmq-diagnostics -s listeners`: is port `15672` listed?
2. `rabbitmq-plugins list -e`: is `rabbitmq_management` enabled on **the node being queried**?
3. `curl -v` against the exact interface/port: TCP connection error or HTTP 401/403?
4. Check `management.tcp.ip`: is it bound to loopback while accessed remotely?
5. Check container port mappings, Kubernetes Service/Ingress, firewall, and reverse proxy.
6. If HTTPS is enabled, verify hostname/certificate and port `15671`.
7. If HTTP returns 200 yet the UI renders blank, check browser dev tools, HTTP API errors, and user tags.

**Sample conclusion:** RabbitMQ AMQP is working, while the management plugin/listener/access path failed independently. Repair the management plane under change approval; never restart the whole cluster just because the UI failed.

### Case B — UI Login Succeeds, but Queue Is Missing

**Premise:** User `orders-viewer` logs into the UI yet does not see `orders.work`, even though Java consumers still receive messages.

**Possible hypotheses:**

- The browser is viewing vhost `/`, while the queue actually lives in `orders`.
- The user holds a management tag but **lacks permissions** to access the expected vhost/resource.
- The queue lives on a different cluster (staging vs. production).
- The queue was auto-deleted or declared under a different name by producer/consumer.
- UI stats/cache are stale or requests hit an inconsistent node/partition.

**Read-only investigation:**

```bash
rabbitmqctl list_vhosts
rabbitmqctl list_permissions -p orders
rabbitmqctl list_queues -p orders \
  name type durable messages_ready messages_unacknowledged consumers
```

Cross-check `GET /api/queues/orders/orders.work` with an appropriately authorized account—never widen permissions to `.*` for everyone just so the UI displays everything.

**Sample conclusion:** A queue's identity is `(vhost, queueName)`; UI roles and AMQP resource permissions differ, so never treat an empty UI screen as proof that a queue was deleted.

### Case C — Queue `Unacked` Climbs, CLI Responds, Yet Application Stalls

**Premise:** `Ready=0`, `Unacked=500`, `consumers=10`, `ACK/s≈0`. `rabbitmq-diagnostics ping` and `check_running` PASS.

**Investigation:**

1. `rabbitmqctl list_queues -p orders ...` to identify the queue.
2. `list_consumers` → `list_channels` to find channels holding Unacked.
3. `list_connections` to locate the owning service/Pod/JVM.
4. Application logs and thread dumps: are listeners blocked on JDBC, HTTP, or incomplete `Future`s?
5. Hikari pool/DB lock waits, downstream API p99, executor queues, and GC.
6. Look for errors like `PRECONDITION_FAILED - unknown delivery tag` if code ACKs on the wrong channel/tag.
7. Check consumer ACK mode `AUTO`/`MANUAL`/`NONE`; Spring `AUTO` waits for the listener method to return cleanly.
8. Assess idempotency before closing connections/Pods: unacked deliveries can redeliver.

**Sample conclusion:** Node health and UI/API responsiveness do not prove application business processing is healthy. Fix the application or downstream dependency, and intervene on the broker only with clear evidence.

## 20. Common Errors and Resolution Matrix

| Symptom | Suspect Layer | Priority Check |
| --- | --- | --- |
| Java `Connection refused` on port 15672 | Wrong protocol port | AMQP uses 5672/5671 |
| Browser 15672 connection refused | Management plugin/listener/firewall | `plugins list -e`, `diagnostics listeners` |
| HTTP `401` | Bad auth or `guest` loopback restriction | User credentials/backend, source IP |
| HTTP `403` | Missing tag or vhost/resource permissions | `list_users`, `list_permissions` |
| HTTP `404` when vhost is `/` | Bad URL encoding or missing resource | Use `%2F` for default vhost |
| HTTP `405` | Wrong HTTP method | Consult REST API endpoint reference |
| `rabbitmqadmin` v2 rejects v1 commands | CLI version mismatch | `rabbitmqadmin --help`, v2 syntax |
| `rabbitmqctl` auth failed while UI login works | Erlang cookie differs from HTTP password | Cookie, node name, DNS, distribution |
| `rabbitmqctl` timeout | EPMD/distribution ports or node offline | `ping`, listeners/firewall, nodename |
| `list_queues` very slow | Many queues/nodes/partition | Specify vhost, limit polling, per-queue API |
| UI shows `Ready=0` yet work is unfinished | `Unacked` overlooked | Check `Ready+Unacked` and ACK/s |
| `Unacked` grows steadily | Consumer backlog, ACK path, DB/API | Channels/connections, Java threads/DB metrics |
| Publisher confirms ACK, yet queue has no message | Unroutable publish, mandatory return | Bindings/routing key, returns |
| `rabbitmq_prometheus` endpoint unresponsive | Plugin/listener/port mismatch | Plugin enabled, 15692, ACL |
| Prometheus metric missing | Wrong family/label/scope, no traffic | Raw `/metrics/detailed`, plugin version |
| Queue UI shows `consumers=0` | Consumer unsubscribed/permissions, reconnect | Java/Spring logs, connections |
| Queue `type` differs from expectation | Default queue type/declare args | Effective metadata, queue immutability |
| HTTP API `/get` changes `Ready` count | It is a **consume action**, not read-only | Stop testing on shared broker; reconcile data |
| Quorum queue unavailable with one member down | Queue lacks majority | `quorum_status`, member health |
| Stat rates reset yet messages remain | Management stats database is volatile | Distinguish metrics history from durable store |
| Policy change affects many queues | Overly broad regex/policy priority | Policy diff, audit, rollback |
| CLI help lacks plugin subcommand | Plugin disabled/different version | `rabbitmq-plugins list -e`, help |
| Port 15672 exposed to Internet | Risky firewall/ingress rule | Restrict, TLS, VPN, audit/rotate secrets |

### 20.1. A “Read First, Modify Later” Runbook

```mermaid
flowchart TD
    INC["Incident reported"] --> SCOPE["Pin cluster/vhost/queue/node/app and timestamp"]
    SCOPE --> PROTO{"AMQP issue or management/API/CLI?"}
    PROTO -->|"AMQP"| AP["Check 5671/5672, confirms, consumer ACK"]
    PROTO -->|"HTTP UI/API"| HP["listeners, plugin, TLS, tags, API endpoint"]
    PROTO -->|"Erlang CLI"| CP["node name, cookie, EPMD/distribution"]
    AP --> Q["Ready/Unacked, queue type, quorum, resources"]
    HP --> Q
    CP --> Q
    Q --> BIZ["Business metrics, error budgets, DB commit"]
    BIZ --> G{"Root cause and rollback clear?"}
    G -->|"No"| OBS["Continue read-only diagnostics"]
    OBS --> SCOPE
    G -->|"Yes"| FIX["Approved change with bounded blast radius"]
    FIX --> VERIFY["Verify data+SLO; RCA"]
```

Never close connections, delete queues, or grant broad `administrator` privileges during initial triage. Impactful changes require an owner, scope, data-safety checks, auditing, and rollback.

## 21. Eight Hands-On Exercises and Acceptance Checklist

> **Conditions:** Use only the Docker lab from Section 4. Never run destructive commands on a shared broker. Distinguish **reading state** from **creating lab resources**, and capture logs/screenshots with expected vs. actual results for verification.

### Exercise A — Identify Data Plane and Management Plane

1. Start the lab container.
2. Run `rabbitmq-diagnostics -s listeners` and record ports `5672` and `15672`.
3. Open the UI and inspect HTTP responses.
4. If available, use the Java Client to send AMQP to `5672`; never send AMQP to `15672`.
5. Diagram network traffic from `Java/Spring → AMQP` and `Browser → HTTP API`.
6. Document why the management port is not a broker AMQP listener.

**Pass:** correctly identifies every protocol/port and never confuses HTTP basic auth with the Erlang cookie.

### Exercise B — Compare Three Tools Reading the Same Queue

1. Create the lab exchange/queue via the HTTP API from Section 8 or `rabbitmqadmin` v2.
2. Inspect the queue in the UI.
3. Call `GET /api/queues/%2F/lab.orders.work` to read metadata.
4. Run `rabbitmqctl list_queues -p / ...` to cross-check type/Ready/consumers.
5. Record timestamps and note sampling lag if rates differ.
6. Explain similarities and differences in connection/authentication.

**Pass:** traces the exact same queue identity across UI/API/CLI without consuming messages while intending only to read.

### Exercise C — Inspect Routes, Exchanges, and Bindings

1. Open the Exchanges tab and select `lab.orders.events`.
2. Inspect bindings to `lab.orders.work`.
3. Call HTTP GET on the exchange and bindings.
4. Inspect queue `durable`, `type`, and `arguments`.
5. Provide examples of matching and non-matching routing keys.
6. Explain how `mandatory return` differs from publisher confirms.

**Pass:** understands exchange → queue routing and never assumes every publish ACK was routed.

### Exercise D — Least-Privilege Monitoring Account

1. In the lab, create user `lab-monitor` with tag `monitoring` and regex `'^$'` for configure/write/read.
2. Test UI/API login and view Overview.
3. Attempt a mutating request **on lab resources only** to verify rejection.
4. Contrast tags with resource permissions.
5. Delete the test account once evidence is captured, if permitted and no longer needed.

**Pass:** the account has appropriate observability without `administrator` or broad AMQP publish/consume rights.

### Exercise E — Diagnose Two Similar-Looking Failures

1. Disable/isolate **only** the Management HTTP listener in the lab using a tested config while keeping AMQP active.
2. Verify Java AMQP still works if the broker is healthy.
3. Use `rabbitmq-diagnostics listeners` to spot the missing HTTP listener.
4. Restore the management plugin/listener per lab runbook.
5. Simulate HTTP 401 with bad credentials and compare with TCP connection refused.
6. Explain the differences across auth, listener, and broker data plane.

**Pass:** does not mistake a Management UI failure for a broker AMQP outage.

### Exercise F — Compare HTTP API with `rabbitmqadmin` v2

1. Install/verify `rabbitmqadmin` v2 from official RabbitMQ releases.
2. Run `rabbitmqadmin show overview` and `queues list`.
3. Run HTTP GET `/api/overview` and `/api/queues/%2F`.
4. Compare outputs, demonstrating `rabbitmqadmin` v2 talks to the HTTP API.
5. Use `--non-interactive` for script-friendly output.
6. Find one v1 syntax form unsupported as-is in v2 and document the migration.

**Pass:** accurately explains why `rabbitmqadmin` does not replace `rabbitmqctl`.

### Exercise G — Inspect Alarms, Health, and Prometheus

1. Run `rabbitmq-diagnostics ping`, `check_running`, and `check_local_alarms`.
2. Verify the Prometheus plugin is enabled in the lab.
3. Read `/metrics` and `/metrics/detailed`.
4. Build a table of queue Ready/Unacked and ACK counter/gauge values (with lab traffic if generated).
5. Explain why Management UI rates lag and why Prometheus fits long-term storage.
6. Note the boundary: do not test quorum loss or full broker disk on a shared system.

**Pass:** never concludes whole-system health from a single probe, and distinguishes gauges from counters.

### Exercise H — Complete an Incident Runbook and Inventory Risky Actions

1. Take sample scenarios: UI 403, CLI auth failed, and low app ACK/s.
2. For each case, pinpoint the relevant auth/network/protocol layer.
3. Write the first three **read-only** commands for each case.
4. List operations requiring change approval: purge, delete queue, close connection, reset, policy mutate.
5. Build a post-fix verification checklist: UI/API/CLI + AMQP confirms/ACK + business SLO.
6. Document how to keep passwords/cookies/tokens out of logs and tickets.

**Pass:** produces a runbook with clear blast radius awareness and avoids fixing bugs via data-loss operations.

### 21.1. Pre-Action Checklist for Production RabbitMQ

- [ ] Exact environment/cluster, vhost, queue, node, and owner confirmed.
- [ ] Identified whether the tool speaks HTTP API, AMQP, or Erlang distribution.
- [ ] Read-only commands used first to inspect state and ensure needed backups exist.
- [ ] User tags and resource permissions follow least privilege.
- [ ] Management/CLI ports restricted to trusted networks with verified TLS.
- [ ] Queue type, quorum membership, or stream status verified when relevant.
- [ ] Object lists are not polled aggressively enough to add cluster load.
- [ ] UI Get messages / API `POST /get` are not used as read-only queries.
- [ ] No queues purged/deleted or connections closed without a business impact plan.
- [ ] Change approval, audit logs, rollback, and owner in place.
- [ ] Stop/rollback criteria and post-change SLOs defined.
- [ ] Data reconciliation plan via message/event IDs ready if redeliveries occur.

### 21.2. Knowledge Acceptance Criteria

| Code | Evidence | Sample Status |
| --- | --- | --- |
| TC-01 | Distinguish HTTP 15672 from AMQP 5672 | PENDING |
| TC-02 | Management plugin enabled / right listener | PENDING |
| TC-03 | UI, HTTP API, and CLI identify the same queue | PENDING |
| TC-04 | Proper `%2F` URL encoding for default vhost | PENDING |
| TC-05 | Knows GET queue differs from `POST /get` | PENDING |
| TC-06 | `rabbitmqadmin` v2 vs. `rabbitmqctl` | PENDING |
| TC-07 | Understands management tags vs. resource permissions | PENDING |
| TC-08 | Checks health/alarms and queue-type specific status | PENDING |
| TC-09 | Distinguishes gauge vs. counter metrics | PENDING |
| TC-10 | Avoids destructive actions during triage | PENDING |
| TC-11 | Runbook structured by auth/network/protocol scope | PENDING |
| TC-12 | Cleans up only Docker lab, preserving volumes as needed | PENDING |

**PENDING is not PASS.** This is a guided knowledge/hands-on lesson; learners must run commands in a lab environment, capture real logs, and verify outcomes rather than marking items tested merely from reading examples.

## 22. Self-Check Questions and References

### 22.1. Questions

1. Which protocol does the Management UI use to talk to RabbitMQ?
2. Why is the Management UI considered an HTTP API client application?
3. Why cannot Java `ConnectionFactory` connect to port 15672 to send AMQP traffic?
4. What are the usual non-TLS/TLS AMQP ports?
5. What are the default ports for the HTTP API and UI?
6. Which endpoint/port does the Prometheus RabbitMQ plugin expose?
7. What communication does Erlang distribution/EPMD serve?
8. Does `rabbitmqctl` authenticate with HTTP username/password or the Erlang cookie?
9. Which protocol and authentication method does `rabbitmqadmin` v2 use?
10. Why does `rabbitmqadmin` v2 not completely replace `rabbitmqctl`?
11. How does a management user tagged `management` differ from `monitoring`?
12. Does the `administrator` tag automatically grant all AMQP resource permissions?
13. Within which scope are `configure`, `write`, and `read` assigned?
14. Why should the `guest` user not log in remotely over the Internet?
15. What does `%2F` mean in an API URL?
16. Why is a queue named `orders.work` in vhost `orders` different from one in vhost `/`?
17. What information does `GET /api/queues/{vhost}/{name}` return?
18. Does HTTP `POST /api/queues/.../get` read messages in a read-only manner?
19. How does `DELETE /api/queues/.../contents` affect Ready and Unacked?
20. Why should HTTP API publish/get not be used as the primary data plane?
21. When is pagination needed on the HTTP API?
22. Is `GET /api/definitions` a full backup of messages?
23. When UI 15672 fails while Java publishing succeeds, which layer should you inspect first?
24. How do HTTP 401 and 403 differ?
25. What can cause RabbitMQ CLI auth failure even when Management UI login succeeds?
26. What does `rabbitmq-diagnostics ping` prove?
27. How does `check_running` differ from `check_local_alarms`?
28. How does `rabbitmqctl list_queues` differ from `list_channels`?
29. Starting from high Unacked, how do you trace queue → consumer → channel → connection?
30. Why does a high consumer count not prove high business throughput?
31. In a three-node cluster with two nodes running, is that enough to prove every quorum queue is online?
32. Which tool checks quorum status?
33. Why do streams require separate status checks?
34. Why can a disabled plugin cause missing CLI subcommands?
35. Why are management statistics unsuitable for multi-month metric retention?
36. What trade-off comes with changing `collect_statistics_interval`?
37. Distinguish Prometheus gauges and counters in Ready vs. ACK metrics.
38. Why should you not use `rate(messages_ready[5m])` to calculate ACK/s?
39. When a publisher receives confirm ACK, does that prove the consumer committed to the DB?
40. Why is `mandatory` + `basic.return` important when verifying routing?
41. When can closing a connection trigger duplicate deliveries?
42. Why does `purge_queue` not fix stuck ACKs?
43. Which management tags and resource permissions should a monitoring account have?
44. If the HTTP API sits behind a reverse proxy, what must you watch regarding `%2F` and TLS?
45. Which prerequisites must be satisfied before executing topology changes in production?

### 22.2. Official RabbitMQ and Spring Documentation

- [RabbitMQ — Management Plugin](https://www.rabbitmq.com/docs/management)
- [RabbitMQ — HTTP API Reference](https://www.rabbitmq.com/docs/http-api-reference)
- [RabbitMQ — rabbitmqadmin v2, HTTP API CLI](https://www.rabbitmq.com/docs/management-cli)
- [RabbitMQ — CLI Tools](https://www.rabbitmq.com/docs/cli)
- [RabbitMQ — rabbitmqctl Manual](https://www.rabbitmq.com/docs/man/rabbitmqctl.8)
- [RabbitMQ — rabbitmq-diagnostics Manual](https://www.rabbitmq.com/docs/man/rabbitmq-diagnostics.8)
- [RabbitMQ — rabbitmq-plugins Manual](https://www.rabbitmq.com/docs/man/rabbitmq-plugins.8)
- [RabbitMQ — rabbitmq-queues Manual](https://www.rabbitmq.com/docs/man/rabbitmq-queues.8)
- [RabbitMQ — rabbitmq-streams Manual](https://www.rabbitmq.com/docs/man/rabbitmq-streams.8)
- [RabbitMQ — Networking](https://www.rabbitmq.com/docs/networking)
- [RabbitMQ — Access Control, User Tags and Resource Permissions](https://www.rabbitmq.com/docs/access-control)
- [RabbitMQ — Configuration](https://www.rabbitmq.com/docs/configure)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams)
- [RabbitMQ — Upgrading and Maintenance](https://www.rabbitmq.com/docs/upgrade)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Docker Image](https://hub.docker.com/_/rabbitmq)
- [Spring Boot — AMQP Messaging](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Spring AMQP — Connections](https://docs.spring.io/spring-amqp/reference/amqp/connections.html)
- [Kubernetes — StatefulSet](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/)

**Conclusion:** The Management UI, HTTP API, and CLI tools help observe, configure, and operate RabbitMQ, yet they have **different connection paths, permissions, and limits**. Use AMQP/Java/Spring to transfer messages; use the HTTP UI/API and `rabbitmqadmin` for controlled administration; use core CLI tools with the Erlang cookie for node diagnostics; and use Prometheus for long-term metrics. Always trace from the queue through the application to business effects before concluding a message was processed successfully.
