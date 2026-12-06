# Definitions and the Scope of Exported/Imported Data in RabbitMQ

## 1. Lesson Objectives and Context

In the **Configuration and Policies** chapter of the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module, we build asynchronous messaging systems based on exchanges, queues, bindings, and routing; use Java/Spring AMQP to send and receive; and ensure publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and cluster operations.

When promoting from **development → staging → production**, or when standing up a new RabbitMQ cluster, the operations team needs to quickly restore the configured **logical structure**. RabbitMQ provides **Definitions Export/Import** to export and import definitions in JSON format.

Key point to remember upfront:

> **Definitions are RabbitMQ metadata, not a backup of all data sitting inside queues or streams.** Importing definitions can recreate queue names, exchanges, bindings, policies, and permissions, **but does not bring old messages back**.

After this lesson, you will be able to:

1. Explain which components are stored in definitions and which are **not** stored.
2. Distinguish **cluster-wide export/import** from **virtual host (vhost) export/import**.
3. Use `rabbitmqctl`, `rabbitmqadmin v2`, the Management UI, and the HTTP API to work with definitions.
4. Read the JSON structure containing `vhosts`, `users`, `permissions`, `queues`, `exchanges`, `bindings`, `policies`, and runtime parameters.
5. Understand that import typically **merges** into existing configuration rather than wiping everything and restoring a snapshot.
6. Recognize limitations around immutable queue/exchange conflicts, partial imports, classic/quorum/stream declarations, and version compatibility.
7. Protect password hashes, permissions, and parameters that may contain secrets, and avoid pushing production exports to public Git repositories.
8. Design **topology** recovery tests, separately test **message data** backups, and divide responsibilities between IaC and Spring Boot.

### 1.1. Practical Scenario

An order service uses:

- Vhost `/shop` to isolate resources and access permissions.
- `topic` exchange `shop.events`.
- Quorum queue `shop.orders.work` to process critical business workflows.
- Binding `orders.created` from the exchange to the queue.
- A policy limiting TTL/dead-lettering according to SLA.
- Service account `order-worker` with least-privilege permissions.

Suppose the queue currently holds **12,000 unprocessed messages**. If you export definitions and import them into an empty cluster:

- You can restore the **names and properties** of the queues, exchanges, bindings, vhosts, and permissions included in the export.
- You **do not** restore those 12,000 messages.
- You **do not** restore in-flight/ack consumer processing state from the old cluster.
- Preserving existing messages requires a **separate data/DR strategy**, not just importing JSON.

## 2. What Are Definitions?

RabbitMQ stores metadata/schema in the broker's internal database. This metadata describes **which system objects must exist** and **how they are connected**, distinct from message payloads or content stored in queues.

```text
RabbitMQ cluster
├── Metadata / Definitions
│   ├── Virtual hosts
│   ├── Users, tags, permissions, topic permissions
│   ├── Queues / Streams (definitions, attributes, and arguments)
│   ├── Exchanges (type, durable, arguments)
│   ├── Bindings (source, destination, routing key, arguments)
│   ├── Policies, operator policies
│   └── Runtime parameters / global parameters
│
├── Message data
│   ├── Classic queue messages
│   ├── Quorum queue messages / logs
│   └── Stream segment data
│
└── Node / runtime configuration
    ├── rabbitmq.conf, advanced.config, enabled_plugins
    ├── TLS files, Erlang cookie, node identity
    ├── Cluster membership / runtime connections
    └── Metrics, consumers, unacked deliveries
```

**Definitions export focuses solely on metadata.** Node configuration and message data require separate management and backup strategies.

In a cluster, RabbitMQ replicates definitions across nodes using the broker's metadata mechanism. In principle, exporting from one node retrieves the topology of the **entire cluster**, not just queues whose leader runs on that node.

### 2.1. Data Scope Table

| Component | Included in Definitions JSON? | Notes |
| --- | --- | --- |
| Vhosts | **Yes** in cluster-wide export | Vhost names and related metadata per version format |
| RabbitMQ users and tags | **Yes** | May contain **password hashes**; not suitable for public export |
| Permissions | **Yes** | Configure/write/read per user and vhost |
| Topic permissions | **Yes** | Routing topic permissions if configured |
| Exchanges | **Yes** | Name, type, durability, arguments; contains no messages |
| Queues/quorum/streams | **Yes, definition only** | Name, durable, auto-delete, arguments such as `x-queue-type` |
| Bindings | **Yes** | Source/destination/routing key/binding arguments |
| Policies / operator policies | **Yes** when within export scope | Queue/exchange configuration rules and guardrails |
| Runtime/global parameters | **Yes** depending on scope/format | May contain Shovel/Federation connection details and secrets |
| Message body/properties in queues | **No** | Backlog cannot be restored via definitions import |
| `Unacked` messages | **No** | In-flight delivery state is not preserved |
| Consumer registrations / connections / channels | **No** | Runtime state; clients must reconnect/resubscribe |
| Pending publisher confirms | **No** | Producers need outbox/retry/idempotency |
| Stream message segments / historical data | **No** | Requires a separate data backup/replication strategy |
| Application consumer offsets/checkpoints | **Cannot be assumed to be restored** | Managed by application/stream tracking and dedicated DR procedures |
| `rabbitmq.conf` / `advanced.config` | **No** | Node configuration, outside definitions JSON |
| TLS certificates / private keys | **Not by default** | If secrets are embedded in runtime parameters, the export may still include secrets |
| Erlang cookie, node name, enabled plugins | **No** | Must be provisioned separately on the target cluster |
| Metrics, DLQ depth, queue Ready/Unacked | **No** | Not an operational snapshot |

**Further distinction:** A dead-letter queue (DLQ) is a **normal queue** in terms of topology. Definitions preserve the DLQ definition and bindings, **not** the dead-lettered messages sitting inside that DLQ.

### 2.2. Why Are Definitions Not a Complete Backup?

The two data sources change at different cadences:

- **Topology:** typically changes during deployments, policy updates, vhost creation, or permission grants.
- **Message data:** is continuously published, delivered, acked, requeued, dead-lettered, expired, or appended to streams.

A definitions JSON file helps rebuild a cluster with a **similar logical structure**, but does not guarantee:

- Events published before the old cluster failed are still present.
- Workers resume from the same delivery tag, offset, or processing state.
- Database side effects stay synchronized with the point of queue recovery.
- New broker nodes have the exact same memory alarms, disk alarms, TLS, or plugins.

For critical workloads, combine **durable queues/streams, replication, publisher confirms, consumer acks, idempotent consumers, transactional outbox**, and a dedicated disaster recovery plan.

## 3. Contents of a Definitions JSON File

### 3.1. Cluster-Wide Example

A cluster-wide definitions file contains arrays defining each resource type. Below is a **simplified** example that intentionally omits user/password fields and minor metadata fields:

```json
{
  "vhosts": [
    {
      "name": "/shop"
    }
  ],
  "users": [],
  "permissions": [],
  "topic_permissions": [],
  "parameters": [],
  "global_parameters": [],
  "policies": [
    {
      "vhost": "/shop",
      "name": "orders-ttl",
      "pattern": "^shop\\.orders\\.",
      "apply-to": "queues",
      "definition": {
        "message-ttl": 600000
      },
      "priority": 0
    }
  ],
  "operator_policies": [],
  "exchanges": [
    {
      "name": "shop.events",
      "vhost": "/shop",
      "type": "topic",
      "durable": true,
      "auto_delete": false,
      "internal": false,
      "arguments": {}
    }
  ],
  "queues": [
    {
      "name": "shop.orders.work",
      "vhost": "/shop",
      "durable": true,
      "auto_delete": false,
      "arguments": {
        "x-queue-type": "quorum"
      }
    }
  ],
  "bindings": [
    {
      "vhost": "/shop",
      "source": "shop.events",
      "destination": "shop.orders.work",
      "destination_type": "queue",
      "routing_key": "orders.created",
      "arguments": {}
    }
  ]
}
```

**Notes:**

- This is a learning sample illustrating **topology definitions**, not a verbatim export from a specific version. Real exports may include `rabbit_version`, `rabbitmq_version`, vhost metadata, and other sections.
- `"x-queue-type": "quorum"` is a queue argument for creating the appropriate queue type; importing does not convert an existing classic queue into quorum in place.
- `message-ttl` inside `policies[].definition` uses the policy key, unlike the queue argument `x-message-ttl` inside `queues[].arguments`.
- `vhost` in cluster-wide sections specifies the **namespace scope**, not an exchange/queue name substitute.
- For quorum queues, the target environment must have a broker/cluster meeting queue type/replica requirements; a single node can create the queue without providing real HA.
- Do not put a hand-edited JSON template directly into production **without test-importing it first**, as field validation rules, plugins, and versions may differ.

### 3.2. Security-Related Sections

```json
{
  "users": [
    {
      "name": "order-worker",
      "password_hash": "<HASH_REDACTED>",
      "hashing_algorithm": "rabbit_password_hashing_sha256",
      "tags": []
    }
  ],
  "permissions": [
    {
      "user": "order-worker",
      "vhost": "/shop",
      "configure": "^$",
      "write": "^shop\\.events$",
      "read": "^shop\\.orders\\.work$"
    }
  ]
}
```

This example **intentionally redacts the hash** and must not be used as a real import file. Actual hashes and algorithms are produced by an export; never fabricate a fake hash and try to import it.

In RabbitMQ:

- User records can contain a **password hash** and hashing algorithm; hashes **remain sensitive data** and must be protected like credential material.
- Permission regexes can grant very broad access, such as `".*"`; never blindly import administrator permissions from production into dev.
- Runtime parameters for dynamic Shovel/Federation or other plugins may contain URIs/credentials or internal endpoints; inspect before moving them out of an environment.
- **Plaintext passwords do not need to be written into definitions files** to perform an export.

### 3.3. Relationship with Spring AMQP

Spring Boot can declare `Exchange`, `Queue`, and `Binding` as Spring Beans and let `RabbitAdmin` declare them on connection:

```java
@Bean
public TopicExchange events() {
    return new TopicExchange("shop.events", true, false);
}

@Bean
public Queue orders() {
    return QueueBuilder.durable("shop.orders.work")
        .quorum()
        .build();
}

@Bean
public Binding orderBinding(Queue orders, TopicExchange events) {
    return BindingBuilder.bind(orders)
        .to(events)
        .with("orders.created");
}
```

Both **definitions import** and **RabbitAdmin declarations** can affect topology, and they do not automatically synchronize with each other. If both sides declare the same queue with different types/arguments, AMQP `queue.declare` may raise `PRECONDITION_FAILED - inequivalent arg`, or import may keep the old object depending on the import path.

A system should define **who owns topology**: broker provisioning/IaC, versioned definitions, or the Spring application. Do not let multiple sources continually overwrite one another without a change process.

## 4. Cluster-Wide Definitions Export

Ways RabbitMQ supports exporting definitions:

| Method | Depends on Management Plugin? | Common Scope |
| --- | --- | --- |
| `rabbitmqctl export_definitions` | **No** | Cluster schema snapshot via Erlang CLI |
| `rabbitmqadmin v2 definitions export` | **Yes**, uses HTTP API | Automation and exports with transformations |
| `GET /api/definitions` | **Yes** | Cluster-wide HTTP API export |
| Management UI → Overview / Definitions | **Yes** | Manual actions for labs and small backups |

### 4.1. `rabbitmqctl`

On a broker node or where the CLI has sufficient access to the node:

```bash
# The path below is on the machine running rabbitmqctl.
rabbitmqctl export_definitions /secure/backups/rabbitmq-defs.json

# Restore topology once the file and target cluster have been verified:
rabbitmqctl import_definitions /secure/backups/rabbitmq-defs.json
```

`rabbitmqctl` interacts with the broker via internal CLI mechanisms and **does not require the management plugin**. It still requires sufficient access to the node/RabbitMQ CLI, environment, and authentication (e.g. Erlang cookie)—it is not something anyone can run arbitrarily from a laptop.

PowerShell on a machine with RabbitMQ CLI:

```powershell
rabbitmqctl.bat export_definitions C:\backups\rabbitmq-defs.json

# Only run import after reviewing the file and checking the target environment:
rabbitmqctl.bat import_definitions C:\backups\rabbitmq-defs.json
```

An export is a JSON metadata snapshot **at read time**. Do not treat exporting on a live node as a transaction covering all message data or as a lock on publishers/consumers.

### 4.2. `rabbitmqadmin v2`

`rabbitmqadmin v2` is a CLI using the **RabbitMQ Management HTTP API**:

```bash
# Export entire cluster to a file.
rabbitmqadmin definitions export --file ./rabbitmq.cluster.definitions.json

# Or print to stdout; use only if log/terminal data leakage is controlled.
rabbitmqadmin definitions export --stdout

# Import definitions from a file (only on an approved environment).
rabbitmqadmin definitions import --file ./rabbitmq.cluster.definitions.json
```

This command requires the management plugin/API to be running and an account with appropriate permissions. How host, vhost, and credentials are supplied can vary via CLI config or environment depending on version; use `rabbitmqadmin help` to verify flags. **Do not hardcode passwords** in commands saved to shell history or pipeline logs.

**Do not confuse syntax:** `rabbitmqadmin v2 definitions export --file ...` differs from legacy `rabbitmqadmin` (v1) syntax. Pin the CLI version in automation or check `rabbitmqadmin definitions export --help` in the actual environment.

### 4.3. Cluster-Wide HTTP API

With the Management HTTP API, use:

```bash
# Example for lab environments: replace BASE_URL and use securely managed credentials.
# /api/definitions: cluster-wide export
curl --fail --silent --show-error \
  --user "$RABBIT_USER:$RABBIT_PASSWORD" \
  -H 'Accept: application/json' \
  "$BASE_URL/api/definitions" \
  -o rabbitmq.cluster.definitions.json

# /api/definitions: cluster-wide import; risk of modifying live metadata.
curl --fail --silent --show-error \
  --user "$RABBIT_USER:$RABBIT_PASSWORD" \
  -H 'Content-Type: application/json' \
  -X POST \
  --data-binary @rabbitmq.cluster.definitions.json \
  "$BASE_URL/api/definitions"
```

In production, `BASE_URL` should be an **HTTPS endpoint** for the RabbitMQ Management API; avoid sending passwords over plaintext HTTP. Environment variables make examples readable, but secrets still must be managed securely without printing expanded commands in CI logs. Restrict permissions on exported files and never log file contents.

`GET /api/definitions` retrieves **cluster-wide** metadata according to the caller's permissions. This export scope goes beyond one application's queues; it may include users, permissions, and multiple vhosts.

## 5. Virtual Host Export/Import: Different from Cluster-Wide

A cluster often serves multiple applications/tenants through vhosts:

```text
RabbitMQ cluster
├── /shop
│   ├── shop.events
│   ├── shop.orders.work
│   └── shop.payment.work
├── /analytics
│   └── analytics.audit.stream
└── /sandbox
    └── sandbox.testing.queue
```

When you only want to seed topology for `/shop`, you do not need to carry other vhosts' data and every cluster user into the target file.

### 5.1. Vhost-Specific Endpoint

```bash
# / in the URL must be percent-encoded as %2F.
# Export vhost /shop: the leading slash is encoded as %2F.
curl --fail --silent --show-error \
  --user "$RABBIT_USER:$RABBIT_PASSWORD" \
  "$BASE_URL/api/definitions/%2Fshop" \
  -o shop.vhost.definitions.json

# Import into vhost /staging-shop (MUST already exist):
curl --fail --silent --show-error \
  --user "$RABBIT_USER:$RABBIT_PASSWORD" \
  -H 'Content-Type: application/json' \
  -X POST \
  --data-binary @shop.vhost.definitions.json \
  "$BASE_URL/api/definitions/%2Fstaging-shop"
```

**Important points:**

1. `/api/definitions/{vhost}` uses a **vhost-specific** format, different from cluster-wide `/api/definitions`.
2. A vhost-specific export does not bind the source vhost name the way cluster-wide definitions do; it can be imported into **a different target vhost**.
3. The target account/vhost, plugins, and permissions must be provisioned/verified per version documentation before importing.
4. Do not POST a **cluster-wide** file to a **vhost-specific** endpoint or vice versa; RabbitMQ requires the matching format.
5. If a vhost name is a slash `/` (or starts with one), the path segment must encode `/` as `%2F`; `/shop` becomes `%2Fshop`. Verify whether proxies/gateways preserve encoded paths accurately.

`rabbitmqadmin v2` example:

```bash
# Export only /shop:
rabbitmqadmin --vhost "/shop" definitions export_from_vhost \
  --file ./shop.vhost.definitions.json

# Import vhost-specific file into existing /staging-shop:
rabbitmqadmin --vhost "/staging-shop" definitions import_into_vhost \
  --file ./shop.vhost.definitions.json
```

This command only processes objects within the selected vhost per CLI/API semantics and **does not move message backlogs from source to target**.

### 5.2. Does a Vhost-Specific Export Include All Users?

No. RabbitMQ omits out-of-scope or unrelated information, including other vhosts' data and users without permissions on the target vhost under current export behavior. Even so, the file may still contain **user records/password hashes** or related permissions.

When the goal is topology only, **strip sensitive sections** and let an identity/secret management system provision users and permissions in the target environment. Never assume "vhost-only means the file definitely has no secrets."

### 5.3. When to Use Cluster-Wide vs. Vhost-Only?

| Use Case | Choice | Reason |
| --- | --- | --- |
| Rebuild the entire schema of a new cluster | Cluster-wide export/import | Needs vhosts, users, permissions, policies, and objects across vhosts |
| Move only `order-service` to a staging vhost | Vhost-specific | Avoids pulling in other tenants' topologies |
| Migrate 500,000 existing messages | **Neither is sufficient** | Definitions contain no message data |
| Back up cluster-wide users/permissions | Cluster-wide with secret controls | Vhost-specific may omit users outside its scope |
| Share demo topology with developers | Vhost-only with secrets scrubbed, or minimal JSON | Reduces scope and exposure |
| Build a QA cluster with identical plugin/TLS config | Definitions **plus** node provisioning | JSON does not recreate plugins, TLS, cookie, or listener config |

## 6. Import Is a **Merge**, Not a Clean-Slate Snapshot Restore

A very common misconception: importing `definitions.json` "resets the broker to the exact old state and deletes anything missing from the file." That is **incorrect** for standard import behavior.

According to the RabbitMQ Management HTTP API:

- Existing objects **not present in the file** are **not deleted automatically**.
- Conflicting **immutable** existing objects (such as queues/exchanges/bindings per API rules) may be left unchanged rather than altered in place.
- **Mutable** objects can be updated/overwritten with values from the file.
- If an import encounters an error, the system may be left **partially applied** rather than rolled back completely.

### 6.1. Clear Example

```text
Target cluster before import:
  queue A (classic)
  queue B (quorum)
  policy ttl-60s

Definitions file:
  queue A (quorum)       <-- type conflict: immutable
  queue C (classic)      <-- does not exist yet
  policy ttl-120s        <-- mutable policy

Target cluster after import (must be verified in practice):
  queue A stays classic  <-- import does not turn classic into quorum
  queue B still exists   <-- absent from file, but not deleted
  queue C can be created
  policy can be updated
```

**Do not use import to migrate queue types** or to "clean up leftover queues." To move from classic → quorum → stream, create a **new queue**, update bindings/routing, drain/backfill messages per plan, and test idempotency.

**Note on distinguishing change channels:** RabbitMQ `queue.declare` from Java/Spring AMQP can return `PRECONDITION_FAILED` when an existing queue's parameters are inequivalent. HTTP definitions import has its own conflict handling semantics; do not assume the two mechanisms react identically.

### 6.2. Importing at Node Startup

Modern RabbitMQ allows loading definitions directly from a local file or HTTPS during node startup. Official documentation states that **boot-time import does not overwrite existing objects**; use this primarily for **schema seeding**.

In a multi-node cluster, if every node imports a large file at boot, redundant work occurs; for large topologies, you may choose to import **after the cluster has formed**.

**Because multiple import mechanisms exist** (`rabbitmqctl`, HTTP API, boot-time), **check documentation for your exact version and test in practice** before relying on idempotency, overwrite, or conflict behavior. Do not design "schema sync" by running imports in an infinite loop hoping it always fixes every discrepancy.

## 7. Automatically Loading Definitions at RabbitMQ Startup

### 7.1. From Local File

Example in the broker's `rabbitmq.conf` (this is **node configuration**, not definitions JSON content):

```ini
# Modern RabbitMQ: importing definitions does not require the management plugin.
definitions.import_backend = local_filesystem
definitions.local.path = /etc/rabbitmq/definitions.json

# Can reduce repeated imports if the file has not changed.
definitions.skip_if_unchanged = true
```

Ensure that:

- The file is mounted into the **exact container/node** before RabbitMQ starts.
- The user running RabbitMQ has read permission on the file.
- The JSON is valid and required plugins are enabled.
- Vhosts, queue types, and policies are supported by that RabbitMQ version.
- The file is versioned/change-controlled, and sensitive data is securely managed.

With Docker/Kubernetes, a `ConfigMap` is appropriate only for JSON **with secrets removed**. If definitions still include users/password hashes, credential-bearing URIs, or sensitive data, use a secret/volume channel with strict RBAC.

### 7.2. From HTTPS

```ini
definitions.import_backend = https
definitions.https.url = https://config.example.internal/rabbitmq/definitions.json

# Use TLS verification and the appropriate internal CA.
definitions.tls.verify = verify_peer
definitions.tls.cacertfile = /etc/rabbitmq/ca.pem
```

Settings must be adjusted for the RabbitMQ release and TLS policy. **Do not disable certificate verification** just to boot faster; definitions can contain password hashes, permissions, and sensitive routing details, so both transport and hosting endpoint must be protected.

### 7.3. When Using Definitions to Seed a Fresh Node

Pay special attention: if a node **is uninitialized** and imports definitions at boot, RabbitMQ may **skip creating the default vhost and default `guest` user**. Without properly seeded users/permissions, applications will fail to connect.

In production, create **dedicated users with unique credentials and least-privilege permissions** via provisioning/secret manager; never rely on the default `guest` account. Avoid copying production exports containing real admin users into staging.

## 8. Export and Transformations: Sanitizing Files Before Sharing

`rabbitmqadmin v2` supports transformations (`--transformations`) on export. This is a useful step to turn an operational snapshot into a **safer topology file for committing/versioning**.

### 8.1. Excluding Users and Permissions

```bash
rabbitmqadmin definitions export --stdout \
  --transformations exclude_users,exclude_permissions \
  > definitions.topology-only.json
```

This file may still contain runtime parameters or other environment-specific details. If the goal is public sharing, inspect every section and argument value further.

### 8.2. Obfuscating Users

```bash
rabbitmqadmin definitions export \
  --file ./definitions.obfuscated.json \
  --transformations obfuscate_usernames
```

This transformation obfuscates usernames and passwords while updating references in permissions consistently. However:

- This **reduces leakage risk**, not a guarantee that the entire file contains no secrets.
- Runtime parameters, endpoints, internal system names, and policy names can still reveal information.
- Never import an obfuscated file into production as a real user recovery file.

### 8.3. Excluding Runtime Parameters and Legacy Policies

```bash
# Exclude runtime parameters, e.g. Shovel/Federation connection details.
rabbitmqadmin definitions export --file ./defs-no-parameters.json \
  --transformations exclude_runtime_parameters

# Migrating from legacy classic mirrored queues: strip keys and remove empty policies.
rabbitmqadmin definitions export --file ./defs-migrated.json \
  --transformations strip_cmq_keys_from_policies,drop_empty_policies
```

Legacy classic queue mirroring (`ha-mode`/`ha-sync-mode`) is no longer valid in RabbitMQ 4.x releases. When restoring an export from RabbitMQ 3.13, never blindly import old policies; check release notes, feature flags, queue types, and verify topology after import.

### 8.4. Safe File Review

Before committing definitions to a repository:

1. Check `users`, `permissions`, `parameters`, and `global_parameters` sections.
2. Search for keys like `password`, `password_hash`, `uri`, `token`, `secret`, `username`, `certificate`, `private_key` (which may be deeply nested in JSON).
3. Remove vhosts, exchanges, queues, or policies belonging to unrelated tenants.
4. Remove environment-specific details (internal hostnames, federation upstreams, shovel endpoints).
5. Enforce file permissions and secret scanning in CI; never print full JSON to pipeline stdout.
6. Review diffs for queue types, durability, bindings, DLX, TTL, retention, priorities, and permissions.
7. Record the **broker version/CLI version and provenance** in operational docs rather than embedding non-schema custom metadata inside an importable file.

If a file containing credentials or hashes is accidentally exposed, do not merely delete the Git commit. Assess exposure, **rotate credentials**, audit logs/access, and follow security incident procedures.

## 9. Definitions, Policies, and Queue Arguments

### 9.1. Do Not Confuse Queue Arguments with Policies

In definitions:

```json
{
  "queues": [
    {
      "name": "orders.work",
      "vhost": "/shop",
      "durable": true,
      "auto_delete": false,
      "arguments": {
        "x-queue-type": "quorum"
      }
    }
  ],
  "policies": [
    {
      "name": "orders-limits",
      "vhost": "/shop",
      "pattern": "^orders\\.",
      "apply-to": "queues",
      "definition": {
        "message-ttl": 300000,
        "max-length": 50000
      },
      "priority": 5
    }
  ]
}
```

Queue arguments are tied to object declaration, whereas policies are a rule layer dynamically applied to matching queues/exchanges for supported features.

| Attribute | Where Is It Placed? | Import Considerations |
| --- | --- | --- |
| `x-queue-type` | Queue argument or vhost Default Queue Type at declaration | Queue type is **immutable**; cannot switch classic ↔ quorum ↔ stream via import |
| `x-message-ttl` | Queue argument | May conflict with or take precedence over user policy |
| `message-ttl` | Policy definition | Easily updated via policy, subject to precedence |
| `x-dead-letter-exchange` | Queue argument | Consider a policy if dynamic updates are desired |
| `dead-letter-exchange` | Policy definition | Requires target exchange, bindings, and permissions |
| `x-delivery-limit` | Quorum queue argument | Check broker version and configuration support |
| `x-max-age` | Stream queue argument | Not equivalent to classic message TTL |
| `max-age` | Stream policy if supported by broker | Retention differs from consumer ack |
| `x-max-priority` | Classic queue at declaration | Does not apply to quorum/stream in classic style |

When a user policy and queue declaration specify the same limit, **client-provided `x-arguments` usually take precedence over user policies**. Operator policies act as administrative guardrails with separate precedence rules; for many numeric limits, the smaller threshold applies. Verify the "effective policy" after import rather than just reading the JSON.

### 9.2. Dependency Order When Building Topology

When importing a definitions file with dependencies:

```mermaid
flowchart LR
    V["Vhost"] --> P["Users / permissions"]
    V --> E["Exchanges"]
    V --> Q["Queues / streams"]
    E --> B["Bindings"]
    Q --> B
    E --> DLX["Dead-letter exchange"]
    DLX --> DLQ["DLQ binding and DLQ"]
    Q --> POL["Policies / queue arguments"]
```

RabbitMQ handles object types across the file during import, but **operators must still verify all dependencies exist** afterward. Queues with `x-dead-letter-exchange` pointing to an unimported exchange, or a `binding` pointing to a queue that failed due to a missing plugin/type, can leave topology incomplete.

With Spring Boot, if the app declares topology at startup simultaneously, a race condition can occur between `RabbitAdmin` and import. Provisioning should finish before starting publishers/consumers that rely on topology, or a readiness gate should verify real broker state.

## 10. Differences Across RabbitMQ Versions

### 10.1. Queue Types and Migration

On RabbitMQ 4.x:

- Classic queues still exist, but legacy classic queue mirroring is gone.
- Quorum queues have replica/cluster requirements; delivery-limit behavior depends on version.
- Streams are a queue type with retention and replay; an existing classic queue cannot become a stream via JSON import.
- Custom plugins and exchange types must be ready before importing definitions that reference them.
- Arguments/policies deprecated or semantically changed between releases must be checked prior to migration.

When migrating from RabbitMQ 3.13 to 4.x, use appropriate transformations, review queue types, and test-run on a staging cluster matching the target release.

### 10.2. Full Bidirectional Compatibility Is Not Guaranteed

An export from a newer RabbitMQ release is not guaranteed to import cleanly into an older broker: object types, fields, feature flags, or plugin-specific parameters may differ. Conversely, older exports may contain unsupported policies.

Safe workflow:

1. Record source broker, target broker, and CLI versions.
2. Export needed files; store the original in a secure backup location.
3. Produce a **sanitized/normalized** version for the target environment.
4. Test import on an **empty** staging cluster matching the target version/plugins.
5. Verify topology, permissions, and real publish/consume operations.
6. Inspect diffs and resolve every conflict before importing into production.
7. Maintain a rollback/runbook; do not assume a failed import rolls back all changes automatically.

## 11. Controlled Topology Backup and Restore Workflow

### 11.1. Recommended Runbook

```mermaid
flowchart TD
    A["Inventory broker, version, vhosts, plugins, queue types"] --> B["Export cluster-wide/vhost-specific definitions"]
    B --> C["Store original with restricted permissions"]
    C --> D["Create secret-scrubbed and version-normalized copy"]
    D --> E["Review diff / policies / queue arguments"]
    E --> F["Test import on empty staging cluster"]
    F --> G{"Topology and behavior pass?"}
    G -- "No" --> H["Fix schema/plugins/migration plan and retest"]
    H --> F
    G -- "Yes" --> I["Back up config/data and schedule change window"]
    I --> J["Import into target cluster"]
    J --> K["Verify object counts, bindings, permissions, and publish/consume"]
    K --> L["Enable app traffic; monitor confirms, unacked, DLQ, errors"]
```

**Before production import:**

- Have a snapshot of the target cluster's current definitions for comparison, without assuming you can revert every change merely by re-importing the old file.
- List existing queues/streams and backlogs, because import does not move or preserve payloads.
- Plan for any mutable policy or permission updates that alter message processing.
- Secure the admin/CI account executing the import.

### 11.2. Read-Only JSON Inspection Patterns

```bash
# Validate JSON syntax, DO NOT run import:
jq empty ./definitions.json

# Summarize object counts, DO NOT print secrets:
jq '{
  vhosts: (.vhosts // [] | length),
  users: (.users // [] | length),
  queues: (.queues // [] | length),
  exchanges: (.exchanges // [] | length),
  bindings: (.bindings // [] | length),
  policies: (.policies // [] | length),
  parameters: (.parameters // [] | length)
}' ./definitions.json

# Check queue types and vhost (contains no messages):
jq -r '.queues[]? | [.vhost, .name, (.arguments["x-queue-type"] // "DQT")] | @tsv' \
  ./definitions.json
```

Note that `"DQT"` above is only a **label flagging that `x-queue-type` was not explicitly declared**, not a statement of which queue type the broker is actually using. To know the actual queue type, check the broker/vhost Default Queue Type and existing objects.

PowerShell can use `ConvertFrom-Json` to inspect a file without importing, though for large files and complex fields you should manage memory and avoid dumping sensitive data.

### 11.3. Comparing Topology After Import

Recommended checks:

- Vhost names, users, and permission scopes.
- Queue names, `durable`, queue type (classic/quorum/stream), and arguments.
- Exchange names, types, durability, and internal flag.
- Bindings: source, destination, destination type, routing key, and arguments.
- Policies/operator policies and effective policy; allowed runtime parameters.
- Import logs, warnings/errors, and any objects that failed creation.
- Test publish with `mandatory=true` + publisher confirms; confirm routing to expected queues.
- Test consumer ack/nack/DLX in the target vhost if impacted.
- Ensure topology is not duplicated between app `RabbitAdmin` and provisioning.

**Raw string JSON comparison** can produce false diffs due to array/field ordering; canonicalize/sort by object name, vhost, and category, and verify semantics. Also run an integration test sending a **new test message** to verify exchange-binding-queue operation; there is no way to test "restoring old messages" from definitions alone.

## 12. Test Lab: Restoring Topology to an Empty Cluster

### 12.1. Objective

Prove that importing definitions restores **metadata**, **not message backlogs**.

**Environment:** two RabbitMQ instances/clusters for testing (SOURCE and TARGET), same version and plugins. Never run this lab on production.

### 12.2. Steps

1. On SOURCE, create vhost `/lab`, topic exchange `lab.events`, durable queue `lab.orders`, and binding `orders.#`.
2. Create policy `lab-ttl` in vhost `/lab` to apply a TTL to matching queues, or keep a separate policy for easy observation.
3. Create a test user with minimal required permissions, avoiding real admin accounts.
4. Publish 3 messages with IDs `LAB-1`, `LAB-2`, `LAB-3` to `lab.orders`, **without starting a consumer**.
5. Verify on SOURCE that 3 messages are in Ready state.
6. Export definitions cluster-wide or for vhost `/lab`, saving the file with restricted permissions.
7. Inspect the JSON: confirm `queues`, `exchanges`, `bindings`, policies, and `vhost` match expected format; check whether `LAB-1`/bodies appear.
8. Create an empty TARGET with the same version, enable plugins, and create the target vhost if doing a vhost-specific import.
9. Import definitions into TARGET; verify queues/exchanges/bindings/policies exist.
10. Verify **Ready=0, Unacked=0** on the new queue if no producer is sending to TARGET. Messages LAB-1..3 still exist only on SOURCE.
11. Publish `LAB-4` to the exchange on TARGET and verify the TARGET queue receives the message per the binding.
12. Verify users/permissions were imported within the right scope (or provisioned separately if the file was scrubbed).

**Test conclusion:** Metadata can be rebuilt; message payloads are not in definitions. Moving messages requires building or choosing a **separate data strategy** (offline backup/restore subject to node identity constraints, shovel/bridge/re-publish with confirms and deduplication, or stream replication/DR as appropriate).

### 12.3. Testing Merge and Conflicts

In the TARGET test environment:

1. Add queue `lab.extra` not present in the definitions file.
2. Re-import the same file.
3. Verify `lab.extra` **still exists**; import is not a command that prunes extra objects.
4. Create a queue with the same name but different type/arguments in an **isolated** experiment.
5. Import the file and observe behavior, log errors/warnings.
6. Verify import does not convert queue types; compare with `PRECONDITION_FAILED` if a Spring app redeclares via AMQP.
7. Intentionally test a file with one invalid definition in the lab to observe **partial apply** behavior and plan cleanup/reconciliation.

Never delete queues with real data just to make an import "pass." All destructive actions must stay strictly inside an isolated lab.

## 13. Distinguishing Definitions Export from Other Mechanisms

| Tool / Mechanism | What Problem Does It Solve? | Restores Old Messages? | Things to Note |
| --- | --- | --- | --- |
| Definitions JSON export/import | Schema backup/seeding: vhosts, topology, users, policies... | **No** | Import merges; not a full state restore |
| `rabbitmq.conf` / IaC provisioning | Node configuration, plugins, TLS, cluster policies, operations | **No** | Must be combined with definitions or app declarations |
| Spring `RabbitAdmin` / `Declarables` | App self-declares exchanges/queues/bindings | **No** | Can conflict on queue type/arguments |
| Node data directory backup | Node disk data (definitions and message stores) | **Possible**, per runbook and recovery constraints | Never copy arbitrarily from a running node; node identity/version matter |
| Quorum/stream replication | Survive node failures via quorum/replicas | Protects data via replicas/majority, **not an independent backup** | Does not protect against logical errors or accidental deletion |
| Shovel/Federation/re-publish | Move/replicate messages across brokers | Can move messages under specific conditions | Watch for duplicates, acknowledgements, ordering |
| Transactional outbox/inbox | Recover business events and prevent duplicate processing | Recovers from DB source if data remains | Requires operating dispatcher, retries, and deduplication |
| Application/DB backup | Stores business data in owning system | Does not directly back up RabbitMQ queues | Must reconcile broker ↔ DB boundaries |

### 13.1. Message Backup Is Not Simply Copying a Folder While the Node Runs

RabbitMQ stores message data in separate areas depending on classic/quorum/stream, tied to node and topology. Disk backups taken while the broker is actively writing can yield an inconsistent snapshot.

Official backup/restore guides have strict constraints regarding **node name**, cluster membership, node state during backup, and especially quorum/streams. Prefer designing proper DR rather than manually copying a directory from node A to node B and treating it as a valid restore.

Under no circumstances should **importing definitions be treated as restoring the message store**.

## 14. Security and Permission Governance

### 14.1. Lifecycle of Export Files

- Store files readable only by people/processes that genuinely need them; use storage encryption at rest.
- Never place production exports containing hashes or runtime secrets into repositories, public tickets, or uncontrolled chat channels.
- Avoid keeping dumps longer than retention policy; securely delete temporary copies after testing.
- Protect the Management API with HTTPS and firewall/network policies; restrict RBAC for export/import accounts.
- Separate **read-only/backup** accounts from **import/update** accounts where your authorization model permits.
- Log who exported/imported, from which environment, artifact checksum, and verification result—never log full file contents.
- Run secret scanning and review files prepared for sharing.

### 14.2. "No Plaintext Passwords Exported" Is Still Not Safe Enough

Exporting password hashes **does not make the file public-safe**. Hashes can be attacked offline; usernames, tags, and permission regexes also reveal authorization structures. Furthermore, runtime parameters may carry previously configured endpoints or secrets.

For backups aimed at restoring **user authentication**, store the original export encrypted/secret-managed. For seeding **topology**, use a file with credentials stripped and provision users via a secret manager.

### 14.3. Import Is a High-Privilege Operation

Cluster-wide import can create/modify metadata across **multiple vhosts** and change users/permissions/policies. Treat it as a **change management operation** with review, approval, audit, and a rollback plan. A faulty policy or permission can alter consumer behavior even though message payloads are not imported.

## 15. Common Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Import succeeds, but queues are empty | Definitions do not contain messages | Use separate DR/message migration; do not assume data must appear |
| Old "extra" queues remain after import | Import merges rather than prunes | Manage deletion via separate workflow; check backlog before deleting |
| Classic queue did not become quorum | Queue type is immutable | Create a new queue and migrate traffic/data cleanly |
| Spring Boot `RabbitAdmin` reports `PRECONDITION_FAILED` | Existing queue/exchange has different arguments/type | Compare definitions and Bean declarations; do not delete queues recklessly |
| Exported vhost-only and POSTed to `/api/definitions` | Mismatched cluster-wide vs. vhost-specific format | Use the matching `/api/definitions/{vhost}` endpoint |
| API returns 401/403 | Wrong permissions/credentials or vhost | Check account, tags/permissions, RBAC |
| API returns 404 for vhost `/` | Slash not encoded properly | Use `%2F` in the URL path |
| Boot import did not create default guest/vhost | Empty node imported definitions omitting them | Seed users/vhosts per security model |
| Import only partially applied | File contains an invalid object or missing plugin | Check logs/import result and reconcile objects individually |
| Plugin-specific exchange/parameter failed to create | Plugin/feature missing on target | Enable/configure plugin before import; check versions |
| Legacy `ha-mode` causes errors on RabbitMQ 4.x | Old mirroring policy unsupported | Transform with `strip_cmq_keys_from_policies,drop_empty_policies` |
| Spring logs send success, but queue has no message | Topology import does not guarantee runtime routing | Check exchanges/bindings, publisher confirms, and mandatory returns |
| Sensitive hashes/URIs seen in JSON | Definitions include user hashes/runtime params | Secret-scrub, rotate if exposed, protect files |
| Updated policy has no effect | Hardcoded `x-arguments` win over user policy or pattern doesn't match | Inspect effective policy, pattern/priority, and operator policy |
| New node cannot join cluster | Definitions omit Erlang cookie/cluster configs | Provision node config/cookie/TLS separately |
| Messages exist on SOURCE but not TARGET | No message migration was performed | Use tested message transfer/DR; verify no loss or duplicates |
| CLI `rabbitmqadmin` reports unknown subcommand | Mixing v1/v2 syntax | Pin version, check `help` for installed release |
| File changed, but boot import did not run | `definitions.skip_if_unchanged` or wrong path/mount | Check file checksum, config, and import logs |
| HTTP import uses a different vhost than source | Vhost-specific format can map to another vhost | Confirm target vhost, permissions, resource names, and routing |

## 16. Self-Check Questions

1. **What are definitions?** — RabbitMQ schema/topology metadata, including vhosts, users, queues, exchanges, bindings, permissions, policies, and parameters.
2. **Do definitions contain message payloads sitting in a quorum queue?** — No.
3. **Does a cluster-wide export from one node include only that node's topology?** — No; definitions are cluster-wide metadata replicated across nodes.
4. **Does `rabbitmqctl export_definitions` require the Management plugin?** — No.
5. **Does `rabbitmqadmin definitions export` require the Management plugin?** — Yes, because it uses the Management HTTP API.
6. **What is the main difference between `GET /api/definitions` and `GET /api/definitions/%2Fshop`?** — One is cluster-wide; the other is scoped to the selected vhost, with a different scope and format.
7. **Can a vhost-only file be imported into a differently named vhost?** — Yes, using the vhost-specific endpoint under appropriate conditions.
8. **Does cluster-wide import automatically delete queues absent from the file?** — No, normal import is a merge.
9. **Does import convert an existing classic queue to quorum by changing `x-queue-type`?** — No.
10. **If an HTTP import fails near the end, does it always roll back all previously created objects?** — No; documentation warns that partial application can occur.
11. **Are password hashes in an export public-safe data?** — No, they must be kept confidential.
12. **If exporting only one vhost, can users still appear?** — Related user records may be included; inspect carefully rather than assuming safety.
13. **Are `rabbitmq.conf`, TLS keys, and the Erlang cookie inside definitions JSON?** — Not by default; node configuration must be provisioned separately.
14. **Why is a test publish/consume still needed even when topology import succeeds?** — To confirm bindings, permissions, queue types, policies, and plugins actually work end-to-end.
15. **Can definitions replace node data backups for message stores?** — No.
16. **When a RabbitMQ 3.13 export has classic mirroring policies, what must be watched when importing into 4.x?** — Keys such as `ha-mode` are no longer valid; transformation/migration is required.
17. **Why maintain both original and scrubbed exports?** — The original is for secure backup; the scrubbed version is for sharing/versioning topology while reducing secret exposure risk.
18. **In a new cluster, are replica count and quorum safety guaranteed solely by declaring the queue?** — No; proper cluster topology, replica count, and majority availability are required.
19. **Does a vhost-only import restore users that do not belong to that vhost?** — No; export/import scope can omit unrelated users.
20. **What is a safe rollback process after a failed import?** — Inspect what was applied, reconcile/migrate objects individually using a runbook/backup; do not assume importing an old file automatically removes new changes.

## 17. Operational Checklist

- [ ] Clearly identify the goal: seed topology, back up schema, migrate a vhost, or DR including messages.
- [ ] Record RabbitMQ, plugin, and CLI versions for both source and target.
- [ ] Choose the right scope (**cluster-wide** or **vhost-specific**) and matching import format.
- [ ] Run exports using a properly scoped account while protecting credentials/HTTPS.
- [ ] Store the original export in encrypted storage with restricted access.
- [ ] Inspect `users`, `password_hash`, `permissions`, and runtime/global parameters.
- [ ] Produce a scrubbed/transformed copy when sharing across environments.
- [ ] Review queue types, DLX, TTL, retention, policies/operator policies, and bindings.
- [ ] Do not rely on definitions to recover message backlogs.
- [ ] Test import on an empty broker with the target's exact release/plugins.
- [ ] Test again on a broker with existing objects to verify merge/conflict/partial-import behavior.
- [ ] Handle node config (TLS, plugins, Erlang cookie, alarms) via separate procedures.
- [ ] Ensure publishers/consumers do not start before topology is ready.
- [ ] After import, verify live metadata and test publish/consume/ack/return.
- [ ] Maintain separate idempotency/outbox/message DR plans if event recovery is required.
- [ ] Log the change, file checksum, and operator; monitor post-deployment.
- [ ] Delete old queues/streams only after verifying backlogs and obtaining approval.

## 18. Conclusion

RabbitMQ **Definitions Export/Import** is an essential tool for versioning and restoring a broker's **logical structure**: virtual hosts, users/permissions, queues, exchanges, bindings, policies, and runtime parameters. It is valuable in CI/CD, test environments, seeding new clusters, and schema backups.

However, definitions **do not contain message payloads, queue backlogs, consumer in-flight state, or node configuration**. Standard imports are **merges**, subject to immutable/mutable conflicts, and do not guarantee full rollback on error. Therefore, never treat definitions JSON as a replacement for message backups, replication, outbox patterns, and end-to-end recovery testing.

A reliable workflow combines **properly scoped export → sensitive data protection → version normalization → test import → topology verification and publish/consume testing → monitored rollout**, while managing message data/DR as an independent problem.

## References

- [RabbitMQ — Schema Definition Export and Import](https://www.rabbitmq.com/docs/definitions): definitions scope, export/import, transformations, and boot-time import.
- [RabbitMQ — HTTP API Reference](https://www.rabbitmq.com/docs/http-api-reference): `GET/POST /api/definitions` and `/api/definitions/{vhost}`, merge/conflict/partial import.
- [RabbitMQ — rabbitmqadmin v2](https://www.rabbitmq.com/docs/management-cli): CLI export/import, vhost-specific operations, and transformations.
- [RabbitMQ — Backup and Restore](https://www.rabbitmq.com/docs/backup): distinguishing schema from message stores, restore constraints.
- [RabbitMQ — Configuration](https://www.rabbitmq.com/docs/configure): `rabbitmq.conf` and node configuration outside definitions.
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies): user/operator policies, precedence, and key semantics.
- [RabbitMQ — Virtual Hosts](https://www.rabbitmq.com/docs/vhosts): namespaces, default queue type, and management scope.
- [RabbitMQ — Access Control](https://www.rabbitmq.com/docs/access-control): user permissions and credential security.
- [Spring AMQP — RabbitAdmin / Declarables](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): application-level topology declaration and redeclaration risks.
