# How Definitions Export Differs from Message Data Backup in RabbitMQ

## 1. Objective: configuration recovery differs from pending-work recovery

This lesson belongs to the **Operations and Upgrades** chapter of module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**. The module aims at building asynchronous messaging systems with RabbitMQ, understanding exchanges, queues, bindings, routing, Java Client or Spring AMQP; while practicing publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and cluster operations.

Suppose a payment service uses RabbitMQ Cluster A:

- Exchange `payment.events` has routing key `payment.authorized`.
- Quorum queue `payment.capture.work` has three members across three nodes and holds **120,000 unconsumed messages**.
- The Spring Boot consumer confirms delivery with ACK **after the database transaction succeeds**.
- DLQ `payment.capture.dlq` holds 1,500 messages needing analysis.
- A stream `payment.audit.stream` retains event history for seven days.
- The operations team exports `definitions.json` and tries importing it onto a new RabbitMQ Cluster B.

After importing:

- Exchanges, queues, bindings, policies, and valid metadata can be recreated.
- `payment.capture.work` on Cluster B **does not automatically have the 120,000 messages**.
- `payment.capture.dlq` also **does not automatically have the 1,500 messages**.
- `payment.audit.stream` may appear as a stream definition, yet **does not automatically contain old log records**.
- Committed database transactions and application outbox records **are not inside RabbitMQ definitions**.

Core point:

> **Definitions export is a copy of broker structure/rules; message backup is a copy of data sitting in queues/streams. A JSON definitions file does not turn into a full copy of the RabbitMQ data directory.**

### 1.1. After completing this lesson, you will be able to

1. Accurately explain what **definitions (schema/topology)** are and where **messages/queue state** are stored.
2. List what gets exported/imported: vhosts, users, permissions, exchanges, queues, bindings, policies, and runtime parameters.
3. Distinguish definitions from **payloads, pending/unacked messages, stream log segments, and offset tracking**.
4. Export definitions using `rabbitmqctl`, `rabbitmqadmin`, or the HTTP API and control sensitive contents.
5. Import topology safely onto an empty cluster; understand import/merge behavior and boot-time import limitations.
6. Understand where RabbitMQ stores message data for **classic**, **quorum**, and **stream** types.
7. Evaluate disk backups only when nodes are stopped, and recovery constraints requiring the **exact same RabbitMQ node name**, storage/PVC, and cluster identities.
8. Design a combination of **definitions-as-code + data backup/DR + transactional outbox/replay + confirms/ACK/idempotency**.
9. Calculate RPO/RTO by business contract instead of mistaking "having definitions" for "zero message loss".
10. Test a recovery drill that clearly separates recovered configuration, pending messages, DLQ, stream data, and side effects.

> **Version note:** Based on RabbitMQ 4.4 documentation (as of late 2026). From RabbitMQ **4.3**, **Khepri** is the sole metadata store; earlier releases could use Mnesia. Disk-level restore instructions must not be extrapolated from examples for another release: always verify **RabbitMQ/Erlang versions**, cluster node names, queue types, storage layout, and plugin compatibility.

## 2. Two kinds of data in RabbitMQ: definitions and contents

### 2.1. An easy mental model

```mermaid
flowchart TB
    P["Java / Spring AMQP Publisher"] --> EX["Exchange: payment.events"]
    EX -->|"binding: payment.authorized"| Q["Quorum queue: payment.capture.work"]
    Q --> CON["Spring Consumer + DB"]
    Q -.-> DLQ["Dead-letter queue"]
    EX -.-> ST["Stream: payment.audit.stream"]

    subgraph META["Metadata / definitions (Khepri 4.3+)"]
      V["Vhosts + Users + Permissions"]
      T["Exchange / Queue / Stream Definitions"]
      BP["Bindings / Policies / Runtime Parameters"]
    end

    subgraph DISK["Message data on node disks"]
      C["Classic message store"]
      QQ["Quorum queue Raft message data"]
      SL["Stream append-only log + retained data"]
    end

    T -.->|"Describes objects"| EX
    T -.->|"Describes queue"| Q
    BP -.->|"Routing and policy rules"| EX
    Q -.->|"Message records"| QQ
    ST -.->|"Log records"| SL
```

| Category | Example | Function | In definitions JSON? |
| --- | --- | --- | --- |
| **Metadata – vhost** | `/payments` | Logical namespace | **Yes** |
| **Metadata – user/permission** | `capture-worker`, `read` regex | AuthN/AuthZ | **Yes** if full export, subject to backend limits |
| **Metadata – exchange** | `payment.events`, `topic`, durable | Routing | **Yes** |
| **Metadata – queue** | `payment.capture.work`, `quorum` | Queue type, durability, arguments | **Yes** |
| **Metadata – binding** | Routing `payment.authorized` | Exchange→queue connection rule | **Yes** |
| **Metadata – policy** | `dead-letter-exchange`, TTL, delivery limit | Operational rule application | **Yes** |
| **Metadata – runtime parameter** | Federation upstream, Shovel config | Broker/plugin links | **Yes**, may contain secrets |
| **Message payload** | Transaction JSON `eventId=E-19` | Work payload | **No** |
| **Queue backlog** | 120,000 Ready messages | Pending deliveries | **No** |
| **Unacked delivery state** | 80 in-flight deliveries | Unconfirmed status | **No** |
| **DLQ messages** | 1,500 failed payloads | Events needing triage | **No** |
| **Stream log data** | 7 days of audit events | Event records for replay | **No** |
| **Offset/consumer progress** | Stream offset tracking | Consumption position | **No** in definitions JSON |
| **Business DB/outbox** | Order committed, pending outbox | Business source of truth | **No**; belongs to app storage |
| **Node configuration** | `rabbitmq.conf`, TLS private key | OS/application configuration | **Not by default** in definitions |

**Note on "Yes":** A definitions export can be scoped to a vhost or transformed to strip items like users/permissions/runtime parameters. Thus "Yes" means **can be included in a full export**, not that every JSON file contains all of those items.

### 2.2. A simple example

The same RabbitMQ object has two layers:

```text
Queue name:       payment.capture.work
Queue type:       quorum
Durable:          true
DLX policy:       payment.dlx
Binding:          payment.events --payment.authorized--> payment.capture.work
Messages Ready:   120000
Messages Unacked: 80
Consumer Count:   12

Definitions export keeps structural info:
  name, vhost, durable, arguments/type, bindings, policies...

Definitions export DOES NOT keep:
  120000 message bodies/properties, 80 in-flight payloads,
  exact delivery/recovery state, queue Raft log...
```

An **empty queue declaration** differs from **recovered queue data**. This dictates how to answer requests like:

- "I want to spin up a staging environment like production without copying PII": **export scrubbed definitions**.
- "I want unACKed messages back after a disk failure": **definitions are not enough**.
- "I want to replay 30 minutes of events after a disaster": needs **a durable event source, retained stream, outbox, or DR strategy**, not just JSON.

## 3. The metadata store in RabbitMQ 4.3+ is not the message store

### 3.1. Role of Khepri

RabbitMQ 4.3 and later use **Khepri**, a **Raft-based** metadata store, to manage:

- User records/permissions in the internal authentication backend;
- Virtual hosts;
- Exchanges, queues, streams, and bindings;
- Policies and runtime parameters;
- Cluster metadata.

Metadata is replicated among cluster nodes, while **queue/stream payloads are stored separately**.

```mermaid
flowchart LR
    subgraph M["Khepri metadata Raft cluster"]
      MA["Node A metadata member"]
      MB["Node B metadata member"]
      MC["Node C metadata member"]
    end

    subgraph Q["Queue payment.capture.work Raft group"]
      QA["A: queue leader/message replica"]
      QB["B: queue follower/message replica"]
      QC["C: queue follower/message replica"]
    end

    MA --- MB
    MB --- MC
    QA --- QB
    QA --- QC
```

The diagram shows **two distinct logical consensus groups**. Having Khepri majority does not automatically prove a given quorum queue has majority. For example, in a five-node cluster, metadata may have three members online while a specific quorum queue with three members on three other nodes has lost two members: metadata can still serve requests while that queue is unavailable.

### 3.2. Cluster membership and queue messages

A queue definition states that a queue has name X, type quorum, and specific arguments. It **does not carry all log records and live replica membership state as a portable data bundle importable into any cluster**.

Consequences:

- Importing definitions into a new cluster **does not enroll old members** into a quorum group holding old data.
- The new queue receives topology from the import + target cluster policy/config, yet **contains none of the messages from the source**.
- Matching queue/stream names **do not make** two objects the same data entity.
- Adding a node to a cluster **does not automatically clone** all messages residing on other nodes; member management follows its own rules.

### 3.3. Do not confuse Raft replication with backup

Quorum queues maintain multiple replicas to continue operating when a minority of nodes fail. However, if:

- A consumer ACKs erroneously and the app deletes the DB record;
- An admin user runs `purge` on the queue;
- A TTL/max-length policy expires/drops messages;
- Poison messages are DLXed or dropped per configuration;
- An application bug publishes corrupted payloads;
- The entire cluster/data disks are lost or an entire region/AZ fails;

then the replicas can **all reflect the same deleted/corrupted state**. Replication provides HA/data safety within supported failure modes, **not an independent point-in-time backup**.

## 4. What does a full definitions export include?

### 4.1. Scope of objects

| Common JSON section | Example | Restore notes |
| --- | --- | --- |
| `rabbit_version` / auxiliary metadata | Export release | Helps verify compatibility, not payloads |
| `users` | Internal users, tags, password hashes | Sensitive; external LDAP/OAuth users may not appear as internal records |
| `vhosts` | `/payments`, `/sales` | Creates namespaces |
| `permissions` | Configure/write/read regex | Needs matching users/vhosts |
| `topic_permissions` | Routing permission rules | Review cross-tenant access |
| `parameters` | Federation upstream, Shovel runtime config | Can contain full URIs/credentials |
| `global_parameters` | Cluster tags, global settings | Not a copy of all `rabbitmq.conf` settings |
| `policies` | DLX, TTL, queue settings | Behavior may vary across releases |
| `operator_policies` | Operator-defined guardrails | Included in corresponding exports if backend supports |
| `queues` | Name, durable, auto_delete, arguments | **No message bodies** |
| `exchanges` | Name, type, durable, arguments | No messages |
| `bindings` | Source, destination, routing_key, arguments | Can route to newly imported empty queues |

**Plugins:** some objects are declared by plugins or are only valid when the plugin is present. For example, dynamic Shovel/Federation parameters can exist in definitions, yet the plugin, TLS key files, CA certificates, and valid remote credentials must still be provisioned on the target.

### 4.2. Simplified JSON sample for reading comprehension

The snippet below is **structurally illustrative**, **not a complete production import file**, and intentionally omits real users/password hashes:

```json
{
  "rabbit_version": "4.4.x",
  "users": [],
  "vhosts": [
    {"name": "/payments"}
  ],
  "permissions": [],
  "topic_permissions": [],
  "parameters": [],
  "global_parameters": [],
  "policies": [
    {
      "vhost": "/payments",
      "name": "capture-dlx",
      "pattern": "^payment\\.capture\\.work$",
      "apply-to": "queues",
      "definition": {
        "dead-letter-exchange": "payment.dlx"
      },
      "priority": 0
    }
  ],
  "queues": [
    {
      "name": "payment.capture.work",
      "vhost": "/payments",
      "durable": true,
      "auto_delete": false,
      "arguments": {
        "x-queue-type": "quorum"
      }
    }
  ],
  "exchanges": [
    {
      "name": "payment.events",
      "vhost": "/payments",
      "type": "topic",
      "durable": true,
      "auto_delete": false,
      "internal": false,
      "arguments": {}
    }
  ],
  "bindings": [
    {
      "source": "payment.events",
      "vhost": "/payments",
      "destination": "payment.capture.work",
      "destination_type": "queue",
      "routing_key": "payment.authorized",
      "arguments": {}
    }
  ]
}
```

In practice, fields vary by exporter/version and objects; use an **actual export file from the exact version** as the schema source. This sample only illustrates what exists in topology and what **does not**.

### 4.3. Things normally absent from definitions

- Message bodies/payload bytes and AMQP basic properties of messages sitting in queues;
- Ready, Unacked, redelivery/in-flight delivery state, and consumer channel runtime state;
- Publisher confirm sequence/transaction state on producers;
- Stream records, segment files, retention data, and consumer offsets stored in stream storage;
- Exact Raft logs/states of each quorum queue, election history, and replica catch-up progress;
- RabbitMQ node runtime flags/`rabbitmq.conf`/`advanced.config`/enabled plugin files;
- Erlang cookie, private TLS keys, keystore passwords, K8s Secrets, PVC/PV contents;
- App business DB, Kafka/HTTP dependencies, outbox, idempotency inbox, and DLQ triage decisions;
- Monitoring histories, logs, and traces from Prometheus/Tempo/ELK.

**Having the queue name does not mean the messages inside the queue were backed up.**

## 5. Exporting definitions: three official methods

### 5.1. `rabbitmqctl export_definitions` – no Management plugin needed

On a running RabbitMQ node with proper CLI permissions:

```bash
# Read-only broker metadata export to a JSON file in an authorized location.
rabbitmqctl export_definitions \
  /var/backups/rabbitmq/definitions-2026-11-28.json

# Validate JSON syntax (if jq is available):
jq empty /var/backups/rabbitmq/definitions-2026-11-28.json

# Print key names; DO NOT print full contents containing user hashes/URIs:
jq -r 'keys[]' /var/backups/rabbitmq/definitions-2026-11-28.json
```

Advantage: **does not require enabling the Management plugin or HTTP API**, suitable for environments blocking HTTP management traffic.

Limitations:

- The node/broker must be healthy enough to export metadata; this is not a cold disk snapshot.
- The file can contain sensitive info; never commit directly to Git/chat.
- Exporting **for a single vhost** omits users/objects/vhosts outside that scope unlike a full cluster export.
- Exporting does not quiesce publishing traffic: **messages are not placed in the file**.

### 5.2. `rabbitmqadmin` v2 – using the Management HTTP API

```bash
# Example command; rabbitmqadmin must have HTTPS, endpoint,
# user, and credentials configured through a secure procedure.
rabbitmqadmin definitions export \
  --file /var/backups/rabbitmq/definitions-2026-11-28.json

# To create a topology version safe to share after review:
rabbitmqadmin definitions export \
  --file /var/backups/rabbitmq/topology-scrubbed.json \
  --transformations exclude_users,exclude_permissions,exclude_runtime_parameters
```

The transformation names above are documented features of **rabbitmqadmin v2**. This command does not automatically make the entire file "public-safe": patterns, vhost names, hostnames in policies, topology names, and other plugin params can still expose infrastructure structure.

### 5.3. Management API `GET /api/definitions`

```text
GET /api/definitions
Content-Type / Accept: application/json

This exports cluster-wide definitions.
Requires Management plugin and auth.
HTTPS and API access permissions must be controlled.
Does not include messages in queues/streams.
```

If you need to export a single vhost, RabbitMQ provides a vhost-scoped endpoint, though **cluster-wide and per-vhost definitions have different formats**; on import, you must also use the matching endpoint.

Never put Basic Auth credentials in logged terminal sample commands. In pipelines, use a credential provider/service account, TLS verification, and masked logs, avoiding exposing tokens in argv/history.

### 5.4. Timing considerations during export

Definitions can change while being exported:

- Ops creates a new policy or edits permissions;
- Apps create/delete auto-delete/exclusive queues;
- Dynamic Shovel or Federation parameters change;
- An IaC system and a definitions import job run concurrently.

Although metadata is replicated/transactional, using a backup as a **source of truth** requires freezing or managing a change window, version control, diff/hashing, and recording both timestamp and RabbitMQ release.

Definitions backups **have no message-payload RPO**. A file exported 5 seconds ago still cannot recover unconsumed messages from 5 seconds ago.

## 6. Securing definitions JSON: it can contain sensitive info

### 6.1. Two commonly overlooked secret groups

1. `users` in definitions contain **password hashes** and hashing algorithm details for the internal authentication backend. Hashes are not plaintext passwords, yet **remain sensitive assets** vulnerable to offline attacks.
2. `parameters` can store **runtime parameters** for **Dynamic Shovel/Federation upstream URIs**, containing usernames/passwords or remote endpoints.

```text
definitions.json:
  users[] -> name, tags, password_hash, hashing_algorithm
  parameters[]:
    component = federation-upstream
    value.uri = amqps://bridge:REDACTED@broker.remote/...
  parameters[]:
    component = shovel
    value.src-uri = amqps://...
    value.dest-uri = amqps://...
```

`REDACTED` is a placeholder, not a real credential. Using `amqps` protects the **network hop**, not every value stored inside the exported JSON.

### 6.2. When to keep full vs. scrubbed exports

| Purpose | Definitions variant | Why |
| --- | --- | --- |
| Disaster recovery in the same security domain | Full encrypted export, RBAC + audit | Must restore exact users/permissions/policies/parameters |
| Staging/CI topology testing | Exclude user hashes, credentials, runtime parameters | Never bring production secrets into test |
| Public sharing as learning examples | Build minimal handcrafted files with fake resource names | Avoid leaking hostnames/policies/infrastructure |
| Cluster migration to a new environment | Intentional review/transform | Old credentials, vhosts, and policies may not fit |
| GitOps topology management | Declassified definitions-as-code, secrets outside repo | Separate schema from secrets |

### 6.3. Useful transformations in rabbitmqadmin v2

| Transformation | Purpose |
| --- | --- |
| `exclude_users` | Remove users |
| `exclude_permissions` | Remove permissions (often combined with `exclude_users`) |
| `exclude_runtime_parameters` | Remove dynamic Shovel/Federation and runtime params |
| `obfuscate_usernames` | Replace usernames/password-hash-like fields with tool-generated dummy values |
| `exclude_policies` | Strip policies when importing topology independently |
| `strip_cmq_keys_from_policies` | Strip legacy classic mirroring keys |
| `drop_empty_policies` | Drop policies left empty after transformation |

Example cleaning up 3.x data before a 4.x upgrade review:

```bash
rabbitmqadmin definitions export \
  --file /secure/reviews/defs-for-upgrade.json \
  --transformations strip_cmq_keys_from_policies,drop_empty_policies,exclude_runtime_parameters
```

**Do not use this transformation directly as a production topology-fix step.** Before importing, review legacy queue types, deprecated parameters, plugin availability, operator policies, and authentication setup.

### 6.4. Storage rules

- Encrypt at rest and restrict who can read definitions backups.
- Never post real JSON into uncontrolled tickets/CI artifacts.
- Backups need retention, immutability/versioning, audit trails, and a revoke/rotate plan if leaked.
- A full backup restoring user/password hashes does not replace backups of **keystores/private keys** or external Identity Provider setups.
- When importing to test, **never** retain production remote URIs/credentials from Federation/Shovel; disable/remap them.
- Test secret redaction across **the entire file**, not only the `users` field.

## 7. Importing definitions: rebuilds topology, does not restore messages

### 7.1. Import via CLI or Management API

With a reviewed definitions file, on a test broker/cluster:

```bash
# Does not require rabbitmq_management plugin:
rabbitmqctl import_definitions /secure/backup/definitions.json

# Using rabbitmqadmin v2 + Management HTTP API:
rabbitmqadmin definitions import /secure/backup/definitions.json
```

If `payment.capture.work` is a quorum queue holding 120,000 messages on the source cluster while the target cluster is empty, after import:

- Exchanges, queues, bindings, and policies can be recreated;
- Queue `payment.capture.work` is created on target yet has **Ready=0, Unacked=0** before producers send messages;
- The DLQ has its old name yet carries no old failed payloads;
- Streams get matching definitions yet carry no old historical records;
- Runtime values/permissions must be checked before opening traffic.

**This is a structural recovery step, not a message restore.**

### 7.2. Import has merge semantics, not a wipe-all full sync

The RabbitMQ HTTP API `POST /api/definitions` uses **merge** semantics: objects already on the server not listed in the uploaded file remain intact. When mutable definitions conflict, some parts may be overwritten; for immutable objects (such as queue type or exchange type), existing definitions are generally preserved. If an import errors out partway, a subset of objects may remain applied.

| Situation | Do not assume | Must verify |
| --- | --- | --- |
| File omits queue X | X gets deleted | X may still remain on target |
| File declares quorum while queue X is classic | Queue converts to quorum | Queue type does not change; requires separate migration |
| Policy TTL/priority changed | No impact on data | Review precedence and retention |
| File has bindings while source queue had pending messages | Messages copy to destination queue | Bindings only route newly published messages along matching paths |
| One object fails midway through import | All operations roll back | Check for partial apply |
| Per-vhost JSON sent to cluster-wide endpoint | API auto-guesses format | Use the scope-appropriate import endpoint |
| Federation/Shovel param imported | Remote link is automatically safe | Provision plugins, TLS, secrets, network, authz |

Therefore, compare **pre/post-import diffs** by vhost, queue type, exchange type, bindings, policies, users, and resource permissions. Never infer success from HTTP 2xx alone.

### 7.3. Boot-time import via `rabbitmq.conf`

RabbitMQ supports importing definitions automatically at node boot:

```ini
# Real path must be provided by IaC/ConfigMap/PV provisioning:
definitions.import_backend = local_filesystem
definitions.local.path = /etc/rabbitmq/definitions.json

# Avoid re-importing when the file has not changed:
definitions.skip_if_unchanged = true
```

- Useful for default schemas, blue-green deployments, or test clusters;
- Imports after plugin activation, so custom exchange types/plugin objects require plugins to be available;
- Does not require the Management plugin;
- On large clusters, many nodes importing simultaneously can take time; consider importing once after cluster boot;
- **Contains no message bodies**, even if the boot-import file came from production.

**Security note:** if importing a file stripped of users/permissions, a fresh cluster may lack service users for apps to connect. Do not enable remote `guest` access from every host just to test production.

### 7.4. Verify topology and message counts after import

```bash
# Read-only on test cluster:
rabbitmqctl list_vhosts
rabbitmqctl list_queues -p /payments \
  name type durable messages_ready messages_unacknowledged consumers
rabbitmqctl list_exchanges -p /payments name type durable
rabbitmqctl list_bindings -p /payments \
  source_name destination_name destination_kind routing_key
rabbitmqctl list_policies -p /payments
```

Record values **before import on source**, **after import on target**, and demonstrate that message counts were not copied even though queue/exchange/binding counts may match.

## 8. Where message data lives on RabbitMQ nodes

### 8.1. Storage areas

Per the RabbitMQ backup guide, a node's data directory contains these areas:

| Directory by queue type | Contains | Things to remember |
| --- | --- | --- |
| `msg_stores` | Message data for classic queues | Classic queues in 4.x have no replicated payload copies on peers |
| `quorum` | Raft log/message data of quorum queue members | Per-queue replication group |
| `stream` | Append-only stream log records | Retention and stream offsets tied to log data |
| Metadata store / Khepri | Users/vhosts/definitions/policies | Separate from message stores; exportable as JSON |
| Config files outside data dir | `rabbitmq.conf`, TLS keys, enabled plugins | Not automatically in JSON exports |

You can read the data directory path from:

```bash
rabbitmq-diagnostics status
# Look for "Node data directory" in the output.
```

For example, on many Linux package installations, the root is related to `/var/lib/rabbitmq/mnesia`; deployments may configure another location. In Kubernetes, verify actual PVC/PV mounts, node names, and volume permissions instead of hardcoding paths from another distro's example.

### 8.2. Copying one node does not back up the whole cluster

```text
Cluster A: Nodes A/B/C

Classic queue classic.mail:
  Data resides only on Node B.

Quorum queue quorum.payment:
  Raft members and replicated messages reside on A/B/C.

Stream audit.events:
  Stream members/logs reside per stream topology.

Copying Node A's data directory:
  Does not include classic.mail messages on B.
  Does not automatically sync a cluster-wide point-in-time state.
  Does not guarantee Node A's data can move to a differently named node.
```

Metadata is replicated across cluster nodes, whereas **message payload placement depends on queue type**. Do not confuse metadata consistency with the ability to restore all cluster queue/stream members simultaneously.

### 8.3. Why PVC/cloud snapshots are not automatically safe

A disk/PVC snapshot may complete technically yet not be an **application-consistent snapshot**:

- RabbitMQ may still be appending/quorum-committing messages during the snapshot;
- Snapshots of A, B, and C can have slightly different timestamps;
- Queue Raft logs, Khepri metadata, and stream segments may not align to the same checkpoint;
- Publisher-confirmed messages might be missing from a snapshot if taken inconsistently;
- When restoring to a pod with a different name, queue Raft/nodename identities are incompatible;
- A filesystem `snapshot succeeded` result does not prove message replay or DB reconciliation will satisfy requirements.

Therefore, **do not treat a VolumeSnapshot/rsync of a running broker as a recoverable message backup per RabbitMQ documentation**. You need a validated procedure tailored to the RabbitMQ release and storage backend.

## 9. Cold backup of message data: conditions and limits

### 9.1. Official principles

RabbitMQ guidance states:

1. **To back up messages of a node, stop the node first.**
2. For clusters with replicated queues, **perform a controlled cluster-wide stop** for a coordinated backup to reduce inconsistent-state risk.
3. Backing up nodes sequentially while peers continue publishing/acking can cause **duplicates or skewed state** upon restore.
4. Raw disk restore is only supported onto a node with the **exact same nodename** used at backup; quorum/stream data does not support node renaming.
5. For message data to load, definitions for the corresponding vhosts/queues must exist; data for unknown queues/vhosts may be ignored/removed.
6. Copying files is only meaningful with an **application-consistent** backup plan, not ad-hoc live data copying.

### 9.2. Why backing up nodes at different times is dangerous

```mermaid
sequenceDiagram
    participant P as Publisher
    participant Q as Quorum queue A/B/C
    participant C as Consumer DB
    participant BK as Backups
    P->>Q: Publish E-47
    Q-->>P: Publisher confirm
    BK->>Q: Snapshot node A at T1
    Q->>C: Deliver E-47
    C-->>Q: ACK after DB commit
    BK->>Q: Snapshot node B at T2
    BK->>Q: Snapshot node C at T3
    Note over BK,Q: Replicas may not share the same checkpoint
```

After restore, message E-47 might need replay, collide with a committed DB entry, or leave queue state misaligned with a single consistent timestamp. **Never infer exactly-once restoration from snapshots taken at staggered times.**

### 9.3. Cold backup runbook gates

**Before backup**

1. Define RPO/RTO and classify queues/streams by SLA;
2. Inventory RabbitMQ/Erlang releases, plugins, nodenames, PVC/data paths, and queue membership;
3. Select a change window and notify publisher/consumer owners;
4. Ensure producers use confirms/outbox and consumers ACK after commit with idempotency;
5. Freeze topology/permission/policy changes and export definitions;
6. Throttle/quiesce incoming messages and protect replayable event sources;
7. Prepare encrypted backup destination, sufficient storage, checksums, and access controls;
8. Verify quorum/cluster health and node stop/start sequence.

**During backup**

9. Quiesce publish/consume flows per business contract;
10. Stop RabbitMQ nodes in coordination; verify processes have stopped writing to data directories;
11. Copy **all required data for each node**, preserving ownership/permissions and nodename mapping;
12. Write a manifest describing release, node names, paths, timestamps, and backup contents;
13. Compute checksums and protect backups at rest; never expose TLS private keys or credential exports;
14. Never mix data directories across nodes or rename members.

**After backup**

15. Restart following cluster/Khepri guidance for your release;
16. Wait for cluster majority, healthy queue/stream members, and follower catch-up;
17. Resume publishers/consumers gradually; verify confirm/ack/retry;
18. Reconcile Ready/Unacked/DLQ/stream retention, business DB/outbox/eventIds;
19. Schedule a separate restore drill; do not treat backup success logs as sufficient proof.

### 9.4. Methods that must NOT be considered proper message backups

```bash
# WARNING: do not run while RabbitMQ is still writing data.
# tar -C /var/lib/rabbitmq -cpf rabbitmq-live.tar mnesia
# rsync -a /var/lib/rabbitmq/mnesia/ /backup/live/
```

Even if the commands above return exit code 0, that only means **file copy succeeded**, not that the dataset across Khepri, queue Raft logs, and stream segments is consistent.

### 9.5. Illustrative backup set layout

```text
rabbitmq-cold-backup-2026-11-28/
  manifest.json                # version, node names, timestamps
  definitions-full.json        # sensitive, encrypt/restrict access
  config-inventory.txt         # contains no private secrets
  rabbit-node-a/              # data dir of rabbit@node-a
  rabbit-node-b/              # data dir of rabbit@node-b
  rabbit-node-c/              # data dir of rabbit@node-c
  checksums.sha256
  restore-runbook.md
```

This is an **illustrative layout**, not a RabbitMQ-prescribed folder schema. If only JSON is saved, explicitly label it **definitions-only** in the backup inventory.

## 10. Restoring message data: exact identity and metadata

### 10.1. Raw disk restore only supports the exact same nodename

```text
Source node names:
  rabbit@node-a -> backed-up data A
  rabbit@node-b -> backed-up data B
  rabbit@node-c -> backed-up data C

Restore target names must remain identical:
  rabbit@node-a <- data A
  rabbit@node-b <- data B
  rabbit@node-c <- data C

DO NOT arbitrarily change to:
  rabbit@new-pod-a <- data A
  rabbit@new-pod-b <- data B
  rabbit@new-pod-c <- data C
```

RabbitMQ docs require the **exact node name** for modern disk restores; quorum queues/streams in particular do not allow renaming via this method. Cluster DNS/hostname/PVC mappings must be prepared so each node sees its corresponding identity and data directory.

**Definitions JSON is an exception in a different sense:** because it only restores schema, it can be imported into a new cluster with different node names; that does not make message Raft logs portable too.

### 10.2. Full node backup vs. message-folders-only

- **Full node data-directory backup:** already contains metadata + messages for that node. When restored to the exact data dir/nodename, RabbitMQ can boot with matching metadata/messages; importing definitions separately beforehand is usually unnecessary.
- **Message directories only:** definitions for vhosts/queues must exist before RabbitMQ loads those data files.
- **Definitions JSON only:** contains no message/stream data to restore.

**Do not interpret** the advice "import definitions before restoring message folders" as a universal recipe to spin up a fresh cluster and copy `quorum` and `stream` folders from an old cluster anywhere you like. Raft membership, cluster identity, release, and restore order still must match.

### 10.3. Decision tree for selecting the restore path

```mermaid
flowchart TD
    S["Recovery incident occurred"] --> Q{"What does the backup set contain?"}
    Q -- "Definitions JSON only" --> A["Create new cluster with matching plugins/config"]
    A --> B["Import definitions -> check topology/permissions"]
    B --> C["Queues/streams empty; replay from event sources/outbox"]
    Q -- "Cold full node data dirs" --> D["Provision exact release/nodename/PVC mapping"]
    D --> E["Restore each node data dir with same identity"]
    E --> F["Boot cluster, verify Khepri/queue majority and data"]
    Q -- "Message folders only" --> G["Escalate: metadata+Raft-aware restore procedure"]
    G --> F
    F --> H["Reconcile events with app DB/outbox/inbox"]
    C --> H
```

### 10.4. Why does a successful restore still require idempotency?

A snapshot at T0 may contain event E-99; the consumer processed and ACKed E-99 at T1, and the business DB committed. If DR reverts RabbitMQ message data to T0 while the database retains T1 state:

- E-99 can become visible to the consumer again;
- RabbitMQ does not know the business DB already committed E-99 at T1;
- The consumer must check its idempotency key and avoid double charging;
- If E-100 was published **after T0** and the source is gone, a cold backup alone cannot recover E-100.

**Reconciliation by eventId/business transaction** proves true DR correctness, not queue count = 0 or Pod Ready.

### 10.5. Cross-release disk restore must follow the upgrade path

- RabbitMQ 4.3+ Khepri metadata differs from Mnesia in 3.x/4.2.
- Internal queue/stream storage formats, Raft logs, and enabled feature flags have compatibility rules tied to specific upgrade paths.
- Do not copy raw disks from a RabbitMQ 4.2 cluster onto a blank 4.4 cluster bypassing documented upgrade/migration steps.
- Never run `reset`/`force_reset`, delete PVCs, or change nodenames during a "trial" restore.
- Rehearse in **isolation**, keeping original backups immutable so retries remain possible.

## 11. Replication, high availability, and backup do not replace each other

### 11.1. Selection matrix by failure model

| Mechanism | Primary protection | Does NOT protect against |
| --- | --- | --- |
| Durable queue + persistent message | Survives restarts/crashes per queue semantics | Accidental deletion, total storage failure |
| Publisher confirms | Broker took responsibility for message | Consumer DB commit or independent backup |
| Consumer ACK after DB commit | Reduces message loss from premature ACK | Redelivery if ACK is lost |
| Quorum queue/stream replicas | Survives minority member loss while majority holds | Purge/delete, logical corruption, cluster-wide disaster |
| Definitions export | Restores topology/users/policies | Message bodies/stream logs |
| Cold full data backup | Restores a consistently captured data checkpoint | Automatic zero RPO, portability to different nodenames |
| Transactional outbox | Records business event atomically with DB transaction | Automatically retaining events past retention |
| Stream retention/replay | Re-reads events still within log retention | Data already evicted by retention or total log loss |
| Shovel/Federation | Moves/distributes data across brokers | Immutable point-in-time backup and exactly-once |
| Warm standby DR | Shortens RTO/RPO when properly designed | Requires verifying lag, split-brain, access control |
| Independent business event journal | Replays history by event IDs | Does not rebuild broker topology or runtime config |

**Replication synchronizes current state; backup preserves a separate checkpoint to return to the past.**

### 11.2. Quorum queues are not "three independent backups"

A three-member quorum queue can survive one member failure while keeping a 2/3 majority. Yet if:

- An application ACKs before DB commit and crashes;
- An authorized user `purge`s or deletes the queue;
- A TTL/max-length policy drops/dead-letters messages;
- A producer sends a bad payload that still gets confirmed;
- Ransomware or an admin action alters logical contents;
- An entire availability zone/region and all members fail simultaneously;

having three replicas does not automatically create an **independent restore point**. Logical operations and policies affect replicated data, and cluster failure domains may overlap.

### 11.3. Shovel/Federation is not a full message backup

Dynamic Shovel typically consumes from a source queue and republishes to a destination. With `ack-mode=on-confirm`, it ACKs the source after the destination broker confirms.

```text
Cluster A: source.queue -> Shovel -> Cluster B: dest.queue

When destination confirms:
  Source can ACK and the message is removed from source queue.
  Destination now holds the message for consumers.
  There is no independent immutable snapshot of source at T0.
```

Federation applies different semantics depending on queue/exchange federation and does not automatically replay all past messages. Using bridges for DR requires:

1. Separate clusters/vhosts/users/TLS credentials;
2. Destination confirmations and routing/mandatory-return checks;
3. Monitoring link lag, backlog, dead-lettering, and consistency;
4. Stable eventIds and consumer idempotency;
5. Cutover/failback preventing dual-cluster event processing;
6. Measuring RPO/RTO under network partitions right at publish/ack time.

Never write "Shovel = message backup" in a design without an immutable/retained event source and clear DR runbook.

### 11.4. Streams support replay, but retention is bounded

A RabbitMQ Stream is an append-only persistent log re-readable within its retention window.

```text
Stream audit.events
  - max-age = 7D (example)
  - Consumer A read E-1 and advanced its offset
  - Consumer B can replay E-1 while the segment containing E-1 remains in retention
  - After retention cleans up the segment: E-1 is no longer available to replay

Definitions export still contains the name audit.events and retention arguments,
but DOES NOT contain E-1 log data or offset-tracking state.
```

Broker-side stream offset tracking may be stored inside **the stream itself** outside message records. Exporting/importing definitions **does not replace** restoring stream data and offsets.

### 11.5. Blue-green deployment is not disk-level restore

If the goal is migrating RabbitMQ from an old cluster to a new cluster:

- Importing definitions rebuilds exchanges/queues/bindings/policies;
- You need a plan to transfer messages sitting in old queues or pause producers/consumers;
- Outbox/replay or bridges (Shovel/Federation) may be used with appropriate semantics;
- Prevent both clusters from processing the same event simultaneously and causing double side effects;
- Verify queue type/version/topology compatibility;
- After cutover, maintain a controlled old-cluster retention/rollback window.

```mermaid
flowchart LR
  P["Producer + transaction outbox"] --> OLD["Old Cluster A"]
  P -.->|"Controlled cutover"| NEW["New Cluster B"]
  OLD -->|"Move/drain/replay per contract"| NEW
  NEW --> C["Idempotent consumer + inbox"]
  DEF["Scrubbed/IaC definitions"] -.-> NEW
  RET["Backup/retained event log"] -.->|"Replay missing event IDs"| NEW
```

Do not assume importing JSON transferred in-flight deliveries. Publisher confirms can be lost during endpoint switches, resulting in **UNKNOWN**; retries can create duplicates, so consumers must be idempotent.

## 12. Transactional outbox/inbox as the recovery source for business contracts

### 12.1. Why should outbox be designed from the start?

An application stores order state in a database yet publishes to RabbitMQ in a separate call. If the DB commits and the producer dies before publishing, the message may never enter RabbitMQ. If publishing is confirmed yet the outbox row is not updated properly due to a crash, retries will create duplicates.

Model:

```mermaid
sequenceDiagram
    participant API as Payment API
    participant DB as Payment DB + Outbox
    participant PUB as Outbox Publisher
    participant MQ as RabbitMQ
    participant CON as Consumer + Inbox
    API->>DB: Transaction: payment + event E-102
    DB-->>API: Commit
    PUB->>MQ: Publish E-102 durable message
    MQ-->>PUB: Publisher confirm (or UNKNOWN)
    PUB->>DB: Mark confirmed / record attempt
    MQ->>CON: Deliver E-102
    CON->>CON: Dedupe by eventId in DB transaction
    CON-->>MQ: ACK after business commit
```

Notes:

- Outbox status `CONFIRMED` does not mean downstream business logic has committed.
- If the outbox row is deleted immediately upon confirm and RabbitMQ message data is lost before consumer commit, **nothing remains to replay** unless another business journal is kept.
- RPO must define how long outbox/events are retained and whether any other event origin exists.
- If the broker is lost, publishers can resend from the outbox/journal into queues recreated from definitions; consumers dedupe by event ID.

### 12.2. Replay strategy pseudocode

```text
For each business event E in durable journal:
  if E requires delivery after recovery checkpoint:
    publish E to exchange with original eventId
    wait for publisher confirm and check mandatory return
    if outcome UNKNOWN:
      keep E eligible for retry
    if publish confirmed and routed:
      record publish evidence
      do not assume consumer business processing done

Consumer:
  begin DB transaction
  if inbox already contains E.eventId:
    skip duplicate business side effect
  else:
    apply business update
    insert inbox record E.eventId
  commit DB
  ACK RabbitMQ delivery
```

**This is a conceptual algorithm**; production requires outbox row locking, unique dedupe constraints, transaction boundaries, poison-message policies, retry backoff, and secure data retention.

### 12.3. Measure RPO by event IDs, not queue counts

Queue Q having 10,000 messages before disaster and 10,000 messages after restore **is not enough** to prove they are the same 10,000 events:

- E-100 may be missing while E-101 is duplicated;
- Events already committed to DB may be replayed;
- Events confirmed yet unACKed by consumers may be lost;
- TTL/DLX differences may occur;
- Stream retention may have purged older segments.

Compare sets of event IDs/sequence numbers from the source journal, controlled broker delivery logs, and consumer inbox/DB. Never expose raw PII payloads to unapproved monitoring.

## 13. RPO/RTO: measure by real data and time

### 13.1. Definitions

- **RPO (Recovery Point Objective):** maximum acceptable data deviation/loss over time, or the data point reconstructible via replay.
- **RTO (Recovery Time Objective):** maximum acceptable time to restore service functionality to SLO.
- **RPA/RTA:** actual recovery point/time achieved during a drill.

Topology RPO and message RPO **differ**. Exporting definitions every 15 minutes bounds loss of **schema changes**, not message RPO = 15 minutes because the file carries no payloads.

### 13.2. Capacity example for a 30-minute broker outage

Assume:

- Input `500 events/second`;
- Average payload `2,000 bytes`;
- Broker outage `30 minutes`;
- Events remain in outbox/event journal for replay.

Events needing buffering:

\[
N = 500 \times 30 \times 60 = 900{,}000
\]

Minimum payload size:

\[
B = N \times 2{,}000 = 1.8\ \text{GB}
\]

If replayed entirely into three-member quorum queues, ideal aggregate payload writes across replicas are roughly **5.4 GB**, excluding Raft logs, metadata, indexes, compaction, DLQ, and network. This is only a **first-order estimate**, not a benchmark.

Also account for:

- App database/outbox storage to hold events during the outage;
- Normal traffic plus replay traffic running concurrently when the cluster returns;
- Retention windows long enough that replay does not depend on immediate processing;
- Remaining disk headroom on target queues/streams;
- Producer confirms, retry backoff, and consumer throughput limiting replay bursts.

### 13.3. Strategy matrix

| Scenario | Metadata RPO | Message RPO | RTO trade-off |
| --- | --- | --- | --- |
| Hourly definitions export | Up to ~1 hour without IaC | **Does not protect messages** | Cluster builds fast yet queues start empty |
| GitOps topology + secret store | Per versioned config/audit | Does not protect messages | Topology deploys automatically |
| Daily cold full data backup | Per coordinated backup | Per snapshot + subsequent replay | Involves downtime/large data volume |
| Quorum replication (3 members) | Independent metadata | Protects minority node failures; not point-in-time backup | Fast failover while quorum holds |
| 7-day stream log retention | Independent definitions | Replayable within retention **if logs remain** | Recovery speed depends on log read volume |
| Transactional outbox/retained journal | Carries no topology | Can republish unprocessed events if retention suffices | Re-ingestion has overhead and needs dedupe |
| Warm standby cluster | Per topology sync/IaC | Per replication lag/cutover contract | Lowers RTO at higher cost and orchestration effort |

### 13.4. Phased RTO diagram

```text
T0 Incident detected
T1 Compute/network/storage available
T2 RabbitMQ cluster boots and metadata/Khepri healthy
T3 Definitions, plugins, users, permissions, TLS tested
T4 Message data restored OR replay source validated
T5 Publisher clients reconnect and confirms pass
T6 Consumer DB commits and ACKs pass
T7 Backlog/DLQ/stream retention state acceptable
T8 Business SLO back to target
```

A Pod Ready dashboard at T2 or visible queues at T3 **is not DR completed** if events have not yet been recovered/replayed.

## 14. Runbook for choosing recovery path by scenario

### 14.1. Questions before starting

1. Did the cluster lose only topology or message data as well?
2. Do nodes retain original PersistentVolumes/data directories and node identities?
3. Does Khepri metadata have majority, and does each quorum queue/stream have majority?
4. Does the latest definitions file have a valid checksum from the matching RabbitMQ version?
5. Is there a **coordinated cold backup** of each node, or only a JSON export?
6. Is there a durable event source: business DB, outbox, retained stream, or journal?
7. Which event IDs were publisher-confirmed, consumer-ACKed, and DB-committed?
8. Do external users/IdP, secrets, CAs, plugins, policies, or Shovel/Federation endpoints need reprovisioning?
9. What are the business RPO/RTO targets and who approves loss/replay windows?
10. Can producers/consumers be paused, traffic fenced, or blue-green fencing used to prevent double side effects?

### 14.2. Runbook A — Topology only needed, old messages not needed

1. Provision a target cluster with supported RabbitMQ version and plugins.
2. Provision TLS, credentials, vhosts, and separate secret-manager permissions.
3. Review definitions; strip production-specific URIs or secrets.
4. Import definitions via `rabbitmqctl`/`rabbitmqadmin`.
5. Verify exchanges, queues, bindings, queue types, policies, and DLX.
6. Confirm queues are **empty** before new messages arrive.
7. Publish a test event with a stable `eventId` and await publisher confirm.
8. Consume/DB-commit/ACK in test; verify idempotency.
9. Report `TOPOLOGY_RESTORED`; **do not** report `MESSAGES_RESTORED`.

### 14.3. Runbook B — Full cold data backup available

1. Read manifests, integrity checksums, snapshot timestamps, owners, and node names.
2. Verify the backup was taken while RabbitMQ was **stopped/quiesced** in a coordinated cluster state.
3. Protect the original backup; run trial restore in an isolated environment.
4. Provision **exact nodenames, versions, and volume mappings**; never copy data onto a renamed node.
5. Restore full data directories per recorded mapping, preserving permissions/ownership.
6. Start the cluster in coordination; wait for Khepri majority and quorum/stream member recovery.
7. Inspect classic queues on data-owning nodes, quorum queues, and stream logs/offsets.
8. Reconcile message/event IDs against application DB/outbox checkpoints.
9. Replay missing events from the source journal, preventing duplicates with inbox/unique constraints.
10. Verify Ready/Unacked/DLQ, publisher confirms, consumer ACKs, and business SLO.
11. Never run `force_reset`/delete PVCs/rename nodenames without explicit approval.

### 14.4. Runbook C — No message backup, business event source available

1. Confirm the journal/outbox retains **enough history** to replay events.
2. Select checkpoint by event sequence/timestamp/consumer inbox rather than guessing by queue depth.
3. Import definitions into a new empty cluster.
4. Test routing with `mandatory`/returns and publisher confirms.
5. Replay event IDs in rate-limited batches with retry handling if publishers get UNKNOWN.
6. Consumers dedupe inside DB transactions and ACK after commit.
7. Reconcile source counts, unique committed IDs, DLQ, and retries.
8. Report actual achieved RPO/RTO and any un-replayable events whose source retention expired.

### 14.5. Runbook D — Blue-green migration between two clusters

1. Create Cluster B using reviewed/transformed definitions with separate users/TLS.
2. Enable topology verification, consumer inbox, and duplicate handling.
3. Use Shovel `on-confirm` or outbox replay per contract; monitor lag/confirms/returns.
4. Prevent races: do not let A and B update the business DB simultaneously without fencing.
5. Drain A across both Ready **and** Unacked, plus DLQ/orphan messages.
6. Switch producers/consumers during the cutover window; track in-flight UNKNOWN confirms.
7. Reconcile IDs/side effects before retiring A after the rollback window.
8. Never treat B having imported definitions as proof that "A has no messages left".

## 15. Lab A — Export/import: queue name exists yet messages vanish on target

### 15.1. Environment

Use two separate RabbitMQ test instances/clusters `source` and `target` on the same release. Create vhost `/lab`, direct exchange `lab.events`, durable queue `lab.orders`, and binding `orders.created`.

```text
Source:
  lab.events --orders.created--> lab.orders
  E-01, E-02, E-03, E-04, E-05 are Ready.

Export definitions.json -> import on Target.

Target:
  lab.events --orders.created--> lab.orders
  Queue exists yet Ready = 0.
```

### 15.2. Execution

1. Create topology on source via Management UI/IaC or approved CLI.
2. Publish five messages with persistent delivery mode and wait for publisher confirms.
3. Do not start consumers; verify source queue Ready=5.
4. Export definitions from source with `rabbitmqctl export_definitions`.
5. Import JSON into empty target with `rabbitmqctl import_definitions`.
6. Confirm exchange/queue/binding names on target match source.
7. Confirm target Ready=0/Unacked=0 while source still has Ready=5.
8. Publish E-06 **only on target**; target consumer receives E-06, not E-01…E-05.
9. Conclude: topology import does not transfer messages.

**Pass criteria:** accurately state that cold data backup, transfer, or replay is additionally needed to recover E-01…E-05.

## 16. Lab B — DLQ policy imported, DLQ messages not imported

1. Create a source queue and DLX/DLQ on source.
2. Publish `eventId=E-BAD`, have consumer reject with `requeue=false`.
3. Confirm DLQ holds E-BAD (do not ack/delete via Management Get).
4. Export/import definitions to target.
5. Inspect target DLX/queue/binding/policy: structure exists.
6. Confirm target DLQ does not contain E-BAD.
7. Explain that DLQ data is also **message payload** needing message backup or replay source.
8. Measure DLQ age/owner; never auto-replay poison messages indefinitely.

**Pass criteria:** understand "backed up DLQ definition" differs from "backed up failed messages".

## 17. Lab C — Scrub definitions containing sensitive information

1. Create a test service user with restricted permissions.
2. Declare a test Shovel/Federation runtime parameter with a fake URI; never put real passwords in the exercise.
3. Export full definitions; verify `users`/`parameters` sections hold sensitive data.
4. Export scrubbed version:

```bash
rabbitmqadmin definitions export \
  --file ./topology-scrubbed.json \
  --transformations exclude_users,exclude_permissions,exclude_runtime_parameters
```

5. Confirm user hashes and dynamic link URIs were stripped.
6. Review the entire JSON to see if hostnames, policies, or plugin-specific metadata still need protection.
7. Import the scrubbed file into target; provision separate users/secrets for target.
8. Verify backup access controls, retention, and audit logging.

**Pass criteria:** use transformations as a verified filtering step, without assuming `definitions.json` is automatically safe to commit to Git.

## 18. Lab D — Boot-time import and handling drift

1. Create a new test broker and prepare a definitions JSON with `/lab` topology.
2. Add `definitions.import_backend=local_filesystem` and `definitions.local.path`.
3. Enable `definitions.skip_if_unchanged=true` if supported by the release.
4. Boot RabbitMQ; verify plugin activation completes before import.
5. Confirm queues are empty before publishing test messages.
6. Restart the broker; verify no queue data magically appears simply from import.
7. Try modifying a policy/topology per test guide and compare behavior with merge semantics.
8. If the file stripped users/permissions, provision service accounts via IaC/secret manager.
9. Document the difference between `schema-as-code` and message backup.

**Pass criteria:** do not use boot-time import as a mechanism to restore pending deliveries.

## 19. Lab E — Cold backup vs. JSON export

**Perform only on a RabbitMQ test node with disposable data; never run destructive restores in production.**

1. Record exact `rabbit@nodename`, data directory, and RabbitMQ/Erlang versions.
2. Create a durable classic test queue; publish 5 persistent messages and wait for confirms.
3. Stop the broker completely via the service manager; verify the data directory is no longer written to.
4. Copy the **full node data directory** to a secure backup location, preserving ownership/permissions.
5. Provision an isolated restore environment with the **exact same nodename** and supported version.
6. Restore the full data directory, start the broker, and verify E-01…E-05 by event IDs.
7. Provision **another target** importing only definitions JSON.
8. Compare: cold data restore can recover the message store; definitions-only target has empty queues.
9. Document business limitations: snapshot point, idempotency, and post-snapshot data requiring replay.
10. Do not rename nodenames or copy Raft data to a differently named target.

**Pass criteria:** distinguish three outcomes: configuration recovered, messages recovered, business side effects recovered.

## 20. Lab F — Quorum/stream replication vs. full backup

1. Create a three-node test cluster, a three-member quorum queue, and a short-retention stream.
2. Record publisher-confirmed event IDs in an independent test journal.
3. Check `rabbitmq-queues quorum_status` and `rabbitmq-streams stream_status`.
4. Stop one lab node and verify the queue/stream retains majority as expected.
5. Bring the node back; wait for the replicated member to catch up.
6. Perform a **coordinated cold backup** of the entire test cluster into one backup set.
7. Restore onto hosts/pods with identical node names in an isolated lab.
8. Verify Khepri majority, queue/stream members, records, and offsets.
9. Compare event IDs against the source journal to identify replays/duplicates.
10. Do not call a single replica's data dir a full cluster backup.

**Pass criteria:** articulate the difference between failure tolerance (replication) and recoverable checkpoints (backup).

## 21. Lab G — Replay via outbox when only definitions exist

1. Create 20 events in a transactional outbox with unique sequences/eventIds.
2. Have the publisher send messages with confirms, and the consumer use inbox dedupe and ACK after DB commit.
3. Keep the database/journal, but spin up an **empty target broker in the lab** to simulate broker loss.
4. Import definitions; observe queues exist without old messages.
5. Use the journal/inbox to select events needing replay.
6. Replay with unchanged event IDs and publisher confirms, handling `NO_ROUTE` and UNKNOWN.
7. Inject a lost consumer ACK scenario; observe duplicate delivery yet only one DB side effect.
8. Reconcile all 20 event IDs at the end, identifying committed vs. pending events.
9. Measure recovery duration and temporary buffering volume.
10. Conclude that outbox/journal + dedupe—not JSON itself—enables business recovery.

**Pass criteria:** prove topology restore + replay + idempotency satisfy the contract even if the old RabbitMQ message store is lost.

## 22. Lab H — Cutover to a new cluster without double consumption

1. Cluster A holds 100 pending events; Cluster B has imported definitions yet empty queues.
2. Set up Shovel `on-confirm` or a custom replay model.
3. Measure source/destination queue states and confirmed IDs.
4. Sever the WAN in the lab right during publish/confirm; record retries, UNKNOWN/duplicates.
5. Use consumer inbox/unique DB constraint to prevent double application.
6. Once target has caught up, cut over producers then consumers per fencing plan.
7. Reconcile both Ready + Unacked, DLQ, and event IDs.
8. Do not retire A while unreconciled orphan messages remain.
9. Document what JSON handled (topology) and what the bridge handled (message transfer).
10. Report measured RPO/RTO; do not assume zero-loss by default.

**Pass criteria:** never confuse live message movement with immutable backup.

## 23. Backup and recovery test matrix

| ID | Input / simulated fault | Verification result required |
| --- | --- | --- |
| DEF-01 | Export full definitions from running cluster | JSON contains vhost/exchanges/queues/bindings/policies matching source |
| DEF-02 | Source queue has 5 Ready messages; target imports JSON | Target queue has the name yet **0 messages** |
| DEF-03 | Source DLQ has 3 poison messages; target imports JSON | DLQ definition exists yet payloads are not copied |
| DEF-04 | Source stream has 10,000 records; target imports JSON | Target stream definition contains no historical records |
| DEF-05 | Metadata exported from one healthy cluster node | Schema data reflects cluster metadata view, not node-local queue contents |
| DEF-06 | Export per-vhost instead of cluster-wide | Users/other vhosts may be absent from JSON |
| DEF-07 | JSON contains users/password hashes | Security scanner/RBAC classifies file as sensitive |
| DEF-08 | JSON contains Shovel/Federation URI | Credentials detected inside runtime parameters |
| DEF-09 | `rabbitmqadmin` export with `exclude_users` | Target must provision users separately |
| DEF-10 | Export with `exclude_runtime_parameters` | Shovel/Federation links do not appear on target |
| DEF-11 | Definitions include old bindings | Route metadata is imported; messages are not replayed automatically |
| DEF-12 | Target has conflicting immutable queue type | Import does not convert classic to quorum |
| DEF-13 | Target has objects absent from JSON | Import does not delete extra objects outside the file |
| DEF-14 | Import fails midway through sections | Partial-applied state detected and reconciled |
| DEF-15 | Boot-time definitions import | Schema created; old messages do not appear |
| DEF-16 | Boot-time import on multi-node cluster | No import storms; uses skip-if-unchanged where appropriate |
| DATA-01 | Copy live data directory via tar/rsync | Process flagged as **not a consistent backup** |
| DATA-02 | Cold backup node A while classic queue lives on B | Backup A lacks payloads of classic queue on B |
| DATA-03 | Raw restore with different nodename | Unsupported restore path flagged |
| DATA-04 | Full node data dir backed up with same nodename | Restore drill validates both metadata and messages |
| DATA-05 | Only `msg_stores` backed up while target lacks queue definition | Risk of message data failing to load |
| DATA-06 | Only quorum/stream folder copied to fresh cluster | Not treated as portable import; use version-specific DR |
| DATA-07 | Metadata and message snapshots taken out of sync | Reconciliation test identifies duplicates/missing entries |
| DATA-08 | Rolling backups while publishers still send | Inconsistency/replay risk identified |
| DATA-09 | Backup checksum mismatch | Incomplete/corrupt dataset rejected for restore |
| DATA-10 | PVC mapped to wrong new Pod | Halt changes; preserve data dir/node identity |
| DATA-11 | Full cluster backup restored to 3 pods with exact identities | Khepri/queue majority and stream members healthy |
| DATA-12 | Cross-version raw disk import skipping upgrade path | Test fails/blocked before affecting production |
| MSG-01 | Persistent publish + confirm | Evidence recorded of broker accepting message per semantics |
| MSG-02 | Publish outcome UNKNOWN before crash | Outbox retains for retry with stable eventId |
| MSG-03 | Consumer DB commit followed by lost ACK | Redelivery may happen; inbox prevents double-apply |
| MSG-04 | Consumer ACK before DB transaction | Test flags risk of losing business side effect |
| MSG-05 | Producer routes with no binding | Mandatory returns detect `NO_ROUTE` |
| MSG-06 | TTL/max-length policy drops messages | Replication does not protect against logical expiration |
| MSG-07 | 3-member quorum loses 1 | Majority holds; does not mean a cold backup exists |
| MSG-08 | 3-member quorum loses 2 | Queue lacks majority; cannot use definitions to recover messages |
| MSG-09 | Stream retention purges old segment | Events outside retention cannot be replayed from stream |
| MSG-10 | Outbox retention too short | Source lacks replayable events; RPO missed |
| MSG-11 | Replay 1,000 events to target | Business DB unique event count accurate; no double commits |
| MSG-12 | Destination confirms yet source Shovel ACK lost | Possible duplicate; idempotent consumer passes |
| DR-01 | Target cluster imports definitions only | Marked `TOPOLOGY_RESTORED` only |
| DR-02 | Target restores data yet business DB has different checkpoint | EventId/commit timestamp reconciliation mandatory |
| DR-03 | RTO timer stopped at Pod Ready | Test fails since business SLO not yet proven |
| DR-04 | Cutover A→B with two consumer groups touching DB | Fencing/inbox prevents double side effects |
| DR-05 | Backup set intact yet restore drill never passed | Cannot declare `RECOVERY_VERIFIED` |
| DR-06 | Full DR drill on non-PII test data | Clear RPA/RTA and RPO/RTO evidence |

**Test criteria:** do not rely solely on queue names or queue counts; verify event IDs, AMQP payloads where needed, queue state, consumer processing, and business database results.

## 24. Troubleshooting: symptoms and handling decisions

| Symptom | Likely cause | Priority action |
| --- | --- | --- |
| Import reports success yet queues remain empty | Expected definitions-only semantics | Locate cold backup, outbox, or retained journal |
| Import creates queues yet lacks users | Scrubbed JSON or per-vhost export | Provision authn/authz via IaC/secret manager |
| `ACCESS_REFUSED` permission error after import | Users/vhost regex differ on target | Compare users/permissions/topic permissions |
| Target quorum queue has different group size from source | Different target nodes/policy/config | Review queue arguments and target topology |
| Queue name matches yet type unchanged | Immutable queue declaration | Perform separate queue-type migration |
| Shovel links auto-start toward production | Imported runtime params with prod URIs | Sever links, rotate leaked credentials, remap params |
| Import partially applies then fails | Partial application/invalid object | Diff, fix incompatible schema, re-import after review |
| Old classic mirroring policy rejected on new release | `ha-mode` removed in RabbitMQ 4.x | Apply supported transformation and migration plan |
| Definitions file lacks recent queue changes | Stale export/IaC drift | Reconcile changes and define metadata RPO |
| Still no queue data after restart | Only JSON imported; disks not restored | Select proper recovery mode |
| Cold disk backup fails to boot due to nodename | Restored under different identity | Restore same nodename/PVC; do not rename files blindly |
| Backed-up node A lacks classic payloads | Classic leader lived on node B | Inventory queue owners and back up all relevant nodes |
| Quorum queue lacks leader after restore | Membership/quorum/state mismatch | Check Khepri vs. per-queue majority; preserve original data |
| Stream exists yet replay finds no records | Definitions-only or retention expired | Restore stream logs or source journal |
| Replayed messages duplicate in DB | Snapshot older than DB commit; lost ACK | Inbox/unique constraint on eventId |
| Subset of messages after T0 missing | Backup RPO gap and missing journal | Report loss impact and recover from other sources of truth |
| Target accepts old credentials | Full definitions contained user hashes | Rotate/re-provision auth if security domain changed |
| Backend lacks TLS trust | TLS key/CA not included in definitions | Provision secrets/certs and verify hostname |
| Consumer sees queue yet receives no messages | Routing key/binding/permissions or empty queue | Send canary and trace route |
| Disk full after rapid replay | Data size/replica multiplication | Throttle replay, expand storage, monitor alarms |
| Quorum replicas healthy yet event missing | Unconfirmed publish/expired/ACKed | Reconcile publisher outbox/returns and app DB |
| Backups pass checksum yet restore fails | Identity/version/application mismatch | DR drill, review backup protocol |
| RTO exceeds SLA | Data copy/replay too slow, target lacks headroom | Incremental source events, warm standby, recovery rehearsals |
| Pod Ready yet business pipeline idle | Only measured broker TCP/cluster health | End-to-end canary confirms/consumer DB ACK |

## 25. Production backup and recovery checklist

- [ ] Clearly distinguish `definitions export`, `message data backup`, `HA replication`, and `DR replay` in operational docs.
- [ ] Every business queue has an owner, queue type, durability, and business-defined RPO/RTO.
- [ ] Full definitions are exported from a running broker via an official method.
- [ ] Exports include version, timestamp, checksum, retention, and encryption/access controls.
- [ ] IaC acts as topology source of truth with drift reviews.
- [ ] `users` password hashes and `parameters` Shovel/Federation URIs are treated as sensitive data.
- [ ] Scrubbed topology exports exist for test/staging without copying production credentials.
- [ ] Imports are tested on fresh targets, validating policies/queue types/bindings/permissions.
- [ ] JSON import is never assumed to restore Ready/Unacked/DLQ messages or stream records.
- [ ] When message backups are required, a documented stop/backup/restore protocol matching the release exists.
- [ ] Live `tar`/`rsync` is never run and claimed as a RabbitMQ application-consistent backup.
- [ ] For clusters, full backup sets cover all relevant nodes, not just the most recently snapshotted node.
- [ ] Nodenames/hostname/PVC mappings, RabbitMQ/Erlang versions, and plugin lists are saved in the manifest.
- [ ] Data dir backups restore with the exact same nodename, without renaming quorum/stream members.
- [ ] Khepri majority and per-quorum-queue/stream group majorities are verified post-restore.
- [ ] Plans exist to restore definitions before message dirs for partial backups, without splicing Raft logs across mismatched identities.
- [ ] Classic queue data placement is tracked; no assumption of cluster-metadata replication.
- [ ] Stream retention/offset replay and time boundaries are verified.
- [ ] Quorum replication and publisher confirms are properly implemented, not treated as historical backups.
- [ ] Consumers ACK after DB commit with idempotent inboxes or unique event ID constraints.
- [ ] Transactional outbox/event journals retain data long enough for required RPO.
- [ ] Replay is rate-limited/backed off and monitors publisher confirms/returns/UNKNOWN.
- [ ] Shovel/Federation/blue-green migration/cutover procedures prevent double consumption.
- [ ] Backup integrity checks, immutable copies, and access audits are in place.
- [ ] Restore drills run independently without overwriting backup sources or impacting production.
- [ ] RPA/RTA are measured with evidence meeting target RPO/RTO.
- [ ] Business acceptance relies on confirmed/committed event IDs, not merely Pods Ready or queue counts.
- [ ] Incident owners know when to declare a data gap rather than making unsupported "zero message loss" claims.
- [ ] Emergency runbook exists for leaked definitions backups containing credentials.
- [ ] After RabbitMQ/Erlang upgrades, backup/restore procedures are re-tested on the exact release.

## 26. Self-check questions

1. **What is Definitions JSON?** — A metadata/topology description such as vhosts, queues, exchanges, bindings, users/permissions, policies, and runtime parameters.
2. **Do definitions contain pending messages?** — No.
3. **Does a DLQ definition contain failed message bodies?** — No.
4. **Does a stream definition contain log records and offset tracking?** — No.
5. **What is the sole metadata store since RabbitMQ 4.3?** — Khepri.
6. **Does Khepri majority guarantee every quorum queue has majority?** — No, each queue has its own group.
7. **What directories hold RabbitMQ message data?** — `msg_stores`, `quorum`, `stream` by queue type.
8. **Does a 4.x classic queue have message copies on every node?** — No.
9. **Do quorum queue replicas replace cold backups?** — No; replication/availability is not an immutable point-in-time snapshot.
10. **Can a full definitions file contain password hashes?** — Yes, so protect it as sensitive data.
11. **Where can Shovel/Federation secrets reside?** — Runtime parameters and definitions exports.
12. **How to export without the Management plugin?** — `rabbitmqctl export_definitions`.
13. **How to import without the Management plugin?** — `rabbitmqctl import_definitions`.
14. **How to configure boot-time import?** — `definitions.import_backend=local_filesystem` and `definitions.local.path`.
15. **What is `definitions.skip_if_unchanged` for?** — Avoids unnecessary repeated imports when the file has not changed.
16. **Does importing definitions delete target objects missing from the file?** — No; it uses merge semantics.
17. **Does import convert a classic queue to quorum if the name matches?** — No, queue type is immutable and requires migration.
18. **Which transformation strips runtime parameters?** — `exclude_runtime_parameters` in rabbitmqadmin v2.
19. **Why verify schema after import?** — Partial apply, conflicts/permissions/plugin differences may occur.
20. **Does taking a live PVC snapshot automatically create a RabbitMQ consistent backup?** — No.
21. **What must you do before backing up node message data?** — Stop the node; for replicated clusters, do a coordinated backup.
22. **Can raw disk be restored onto a node with a different name?** — Not under supported methods, especially with quorum/streams.
23. **If a backup contains only message folders, what is needed?** — Corresponding definitions and proper identity/restore procedures.
24. **If restoring a full node data dir, must you import definitions first?** — No, metadata is already inside the full backup.
25. **What can a snapshot at T0 and DB commit at T1 cause?** — Duplicate replay or mismatch; requires idempotency.
26. **Does a publisher confirm prove consumer DB commit?** — No.
27. **Does confirm UNKNOWN mean the message definitely did not reach the broker?** — No; it may have committed and the confirm was lost.
28. **What does consumer ACK after DB commit help achieve?** — Reduces lost business side effects; redelivery can still happen.
29. **How long should an outbox retain events?** — Per business DR/replay retention contract, not deleted immediately upon confirm by default.
30. **Is Shovel `on-confirm` an immutable backup?** — No, it is message movement.
31. **Can a stream still within retention be replayed?** — Yes, if records/log segments still exist.
32. **If stream retention deleted segments, can definitions help replay?** — No.
33. **Are metadata RPO and message RPO the same?** — No.
34. **When is DR declared complete?** — When topology, messages/replay, and business SLO/DB commits are verified.
35. **Does a successful backup copy prove restore succeeds?** — No, you must rehearse restores.

## 27. Summary

Distinguish **three levels of recovery**:

1. **Definitions recovery:** rebuilds vhosts, users, permissions, policies, exchanges, queues, bindings, and runtime parameters. This is metadata; messages and stream records **are not in JSON exports**.
2. **RabbitMQ message storage recovery:** handles `msg_stores`/`quorum`/`stream` in node data directories using a cold backup/restore procedure with exact identities, synchronized cluster members, and matching RabbitMQ release. It is not a simple JSON import, and copying files from a running broker can be inconsistent.
3. **Business recovery:** verifies confirmed events, consumer DB commits, outbox/inbox, DLQ, and replay as needed. Quorum replication, streams, and Shovel/Federation aid availability/data transfer yet do not replace RPO/RTO planning and idempotency.

For critical deployments, combine **definitions-as-code, encrypted backups, documented DR protocols, publisher confirms/returns, consumer acknowledgements, transactional outbox/event journals, and idempotent replay**. Measure recovery by **event IDs and business SLOs**, not just the presence of queue names after import.

## References

- [RabbitMQ — Backup and Restore](https://www.rabbitmq.com/docs/backup): two kinds of node data; disk paths; cold message backup, same nodename, and restore metadata order.
- [RabbitMQ — Schema Definition Export and Import](https://www.rabbitmq.com/docs/definitions): CLI/API export/import, transformations, boot-time imports, and schema semantics.
- [RabbitMQ — HTTP API Reference](https://www.rabbitmq.com/docs/http-api-reference): `GET/POST /api/definitions`, merge behavior, per-vhost formats, and partial apply.
- [RabbitMQ — Metadata Store/Khepri](https://www.rabbitmq.com/docs/metadata-store): schema vs. payloads, Raft metadata, Khepri 4.3+.
- [RabbitMQ — Clustering with Khepri](https://www.rabbitmq.com/docs/metadata-store/clustering): metadata majority and cluster recovery.
- [RabbitMQ — Clustering](https://www.rabbitmq.com/docs/clustering): node identity, peer discovery, cluster membership.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): Raft members, publisher confirms, and data safety assumptions.
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams): append-only data, replay, offsets, and retention.
- [RabbitMQ — Shovel Plugin](https://www.rabbitmq.com/docs/shovel): source/destination message movement and AMQP safety.
- [RabbitMQ — Configuring Dynamic Shovels](https://www.rabbitmq.com/docs/shovel-dynamic): `ack-mode=on-confirm`, runtime parameter storage.
- [RabbitMQ — Federation](https://www.rabbitmq.com/docs/federation): linking clusters and data flow semantics.
- [RabbitMQ — Runtime Parameters](https://www.rabbitmq.com/docs/parameters): dynamic parameters in metadata/definitions.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): taking responsibility for messages and redelivery.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): confirms, retransmits, duplicates, and idempotency.
- [RabbitMQ — Upgrading RabbitMQ](https://www.rabbitmq.com/docs/upgrade): version compatibility/rolling upgrade guidelines.
- [RabbitMQ — Production Checklist](https://www.rabbitmq.com/docs/production-checklist): capacity, storage, availability, and operations.
- [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/): RabbitTemplate confirms/returns, consumer acknowledgements, listener recovery.
- [Spring Boot — RabbitMQ AMQP Integration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): AMQP 0-9-1 configuration, reliable publishers and consumers.
