# Delivering Configuration, Definitions, and Secrets Through a Deployment Pipeline

> **Chapter:** Deployment  
> **Scope:** RabbitMQ deployed on VMs/containers/Kubernetes serving asynchronous Java or Spring AMQP messaging systems. This document guides managing three artifact groups—**broker configuration**, **definitions/topology**, and **secrets**—through controlled CI/CD or GitOps, focusing on initialization order, least privilege, auditable changes, preventing message loss, and recoverability.

## 1. Problem: One Repository, Three Very Different Kinds of Data

A development team prepares to promote the ordering system from staging to production. Everything is declared in files:

- `rabbitmq.conf` specifies the AMQP listener, TLS, memory/disk watermarks, and definitions path.
- `orders-definitions.json` holds vhosts, exchanges, quorum queues, bindings, and policies.
- A YAML file contains application passwords, the Erlang cookie, and the TLS private key.
- The CI/CD pipeline runs definitions import on every deploy and restarts all Pods simultaneously to "sync config."

This setup hides several serious bugs. Storing secrets in Git lets anyone with repo access read credentials. Importing definitions with an existing queue name but a different queue type cannot safely alter an immutable property. Having every node boot and import a large definitions file duplicates work across the cluster. Restarting all brokers simultaneously can strip quorum queues of majority. And if GitOps deletes a `Queue` CR, the Topology Operator can **delete the real queue** along with its queued messages.

Therefore, "putting configuration into a pipeline" is not just running `kubectl apply` or `rabbitmqctl import_definitions`. You must know **which artifact is the source of truth**, **who owns each object**, **what can mutate at runtime**, **the exact apply order**, and **how to roll back when live data exists**.

```mermaid
flowchart LR
    G[Git: reviewed non-secret config] --> CI[CI validate + policy gates]
    S[Secret manager] --> SR[Secret sync / injection]
    CI --> CD[CD / GitOps reconciliation]
    SR --> RB[Broker identity + TLS files]
    SR --> APP[App connection credentials]
    CD --> RB
    RB --> CL[Healthy RabbitMQ cluster]
    CD --> TOPO[Definitions / Topology Operator]
    CL --> TOPO
    TOPO --> Q[(Queues + exchanges + bindings)]
    APP --> P[Spring producer / consumer]
    P --> Q
    CL --> OBS[Metrics + checks]
    Q --> OBS
```

### Learning Objectives

After this lesson, you will be able to:

1. Separate `rabbitmq.conf`/node configuration, RabbitMQ definitions, and auth secrets into three distinct deployment streams.
2. Choose the right source of truth, owner, and format for topology: definitions import, provisioner, or Messaging Topology Operator.
3. Explain boot-time import, post-boot import, merge semantics, immutable objects, and partial-apply risks.
4. Design a pipeline with validation, review, diffing, ordered deployment, post-deploy verification, and rollback.
5. Distinguish RabbitMQ node identity/Erlang cookie, AMQP users, management credentials, and TLS certificates.
6. Deploy/rotate secrets without exposing plaintext in Git, logs, command lines, or build artifacts.
7. Recognize and prevent cases where GitOps deletes queues containing messages.
8. Operate Java/Spring AMQP clients cleanly across broker endpoint, credential, or certificate changes.
9. Verify drift, permissions, queue semantics, producer confirms, consumer ACKs, and business outcomes post-rollout.
10. Build negative/positive tests and a go-live checklist for a RabbitMQ deployment pipeline.

## 2. Three Artifact Groups: Config, Definitions, and Secrets

| Group | Examples | Primary Scope | How Changes Apply |
| --- | --- | --- | --- |
| **Broker/node configuration** | `rabbitmq.conf`, `advanced.config`, plugin list, node naming | Listeners, TLS paths, memory/disk alarms, clustering, logging | Many changes require **rolling node restarts** |
| **Definitions/topology** | Vhosts, users, queues, exchanges, bindings, policies, runtime parameters | Messaging structure and runtime behaviors | Import, RabbitMQ HTTP/CLI, or Topology Operator; varies by resource |
| **Secrets/identities** | AMQP passwords, Erlang cookie, TLS private keys, OAuth client secrets | Authentication and trust boundaries | Secret manager, injection, ordered rotation |
| **Application configuration** | Spring `addresses`, `virtual-host`, confirms, listener concurrency | How producers/consumers interact with the broker | Usually app rollouts or dynamic config per design |
| **Operational artifacts** | Alert rules, Grafana dashboards, runbooks, backup policies | Detection, recovery, and SLO protection | Separate CI/CD yet versioned alongside changes |

A single change can span multiple groups. For example, enabling AMQPS updates broker listeners/certs, Spring Boot truststores, NetworkPolicies, health checks, and possibly endpoints. Never treat that as changing **only `rabbitmq.conf`**.

### Source-of-Truth Rules

- **Git:** holds reviewed non-secret configs, pinned software versions, policies, topology structures, and manifests containing secret references.
- **Secret manager:** holds real secret values; Git stores only key names/secret references and access policies.
- **RabbitMQ runtime:** source of **actual observed state** to reconcile against desired state.
- **Business event ledger/outbox:** source confirming **data was processed**, never stored inside definitions.
- **CMDB/IaC inventory:** owners for clusters/vhosts/queues, failure domains, lifecycles, and approvers.

Never equate "Git says so" with "the cluster applied it correctly." Always check for drift and post-deploy state.

## 3. Ownership Matrix Across Teams

| Change Type | Owner | Additional Approver | Evidence |
| --- | --- | --- | --- |
| RabbitMQ image/Erlang version | Platform/SRE | Security/Operations | Compatibility matrix and staging tests |
| Node configs/cluster formation | Platform/SRE | Cluster ops team | Config review, quorum/failover proof |
| Vhosts, queues/exchanges/bindings | Integration + Platform | Consumer/producer owners | Contract + topology diff |
| TTL/DLX/overflow/quorum policies | Data owner + Platform | SRE | Data-retention/replication impact |
| AMQP service-account permissions | App/Platform | Security | Least-privilege review |
| TLS cert/server key | Platform/Security | Security | Trust-chain + rotation test |
| Erlang cookie | Platform/Security | Incident/change owner | Coordinated rotation runbook |
| Spring app credentials | App owner | IAM/Security | Secret sync and reconnect test |
| Queue deletion/migration | Data owner | Platform + change approver | Backlog drain, reconciliation, rollback |
| Emergency manual action | On-call | Incident commander per policy | Audit trail + drift reconciliation |

**Single-owner rule:** one queue or policy must never be simultaneously "owned" by Spring `RabbitAdmin`, automated definitions import, a Terraform provider, and the Messaging Topology Operator. Competing controllers overwrite one another or collide over immutable attributes.

## 4. Recommended Repository Layout Without Secrets

An **illustrative layout**—not a requirement to create these files for the current task:

```text
infrastructure/
  rabbitmq/
    versions.lock                 # Broker/Erlang/operator versions
    clusters/
      dev/
        broker.conf               # Non-secret node settings
        topology.json             # Sanitized definitions
      staging/
        broker.conf
        topology.json
      production/
        broker.conf
        topology.json
    operator/
      cluster.yaml                # RabbitmqCluster desired state
      topology/                   # Queue/Exchange/Binding/Policy CRs
    policies/
      validation-rules.yml        # CI rules and safety gates
    monitoring/
      alerts.yml
      dashboard.json
    runbooks/
      topology-mismatch.md
      secret-rotation.md
      queue-migration.md

secret-manager/                     # Separate protected service, not Git files
  rabbitmq/prod/erlang-cookie
  rabbitmq/prod/tls/server-private-key
  rabbitmq/prod/users/orders-publisher
  rabbitmq/prod/users/orders-consumer
```

Never commit real secrets, even base64-encoded. **Kubernetes Secret `data:` is base64 encoding, not encryption.** An exported definitions file containing `password_hash` also holds sensitive data; keep it in protected storage or strip users when unnecessary.

### Artifact Manifest

Each release should record:

```yaml
release:
  id: orders-messaging-2026-11
  rabbitmq_version: "PINNED_AND_VERIFIED_VERSION"
  topology_revision: "git-commit-sha"
  secret_references:
    - "secret://rabbitmq/prod/orders-publisher"
    - "secret://rabbitmq/prod/tls"
  change_ticket: "CHG-EXAMPLE"
  owner: "platform-messaging"
```

Values above are illustrative labels; real pipelines need resolved versions, commit SHAs, and controlled access. Never record raw secret values in release manifests.

## 5. Dependency Order of a Safe Deployment

```mermaid
flowchart TD
    A[Review SLO, compatibility, ownership] --> B[Provision storage/DNS/network and secret references]
    B --> C[Deliver Erlang cookie + TLS material]
    C --> D[Deploy broker configuration and nodes]
    D --> E[Verify cluster membership and quorum]
    E --> F[Provision vhosts, users and permissions]
    F --> G[Provision exchanges, queues, bindings, policies]
    G --> H[Verify topology and routing]
    H --> I[Deploy Spring producer / consumer credentials]
    I --> J[Canary publish, confirm, consume, business commit]
    J --> K{SLO + data checks pass?}
    K -->|No| X[Stop rollout, recover safely]
    X --> H
    K -->|Yes| L[Progressive traffic promotion]
```

Components can reconcile automatically as preconditions become ready, yet the dependency order must hold. Depending on tooling and bootstrap permissions, a pipeline might create queues before users, yet **consumers must never receive live traffic before queues, bindings, and permissions match the contract**.

### Never Force Everything into a Fake Atomic Transaction

No single transaction spans:

- Updating files/volumes on each RabbitMQ node.
- Importing cluster metadata.
- Rotating passwords in the secret manager.
- Rolling/restarting Spring Boot clients.
- Committing the business DB and ACKing messages.

Therefore pipelines require **phased rollouts, checkpoints, and recovery/idempotency**—never promising an "atomic deploy" merely because one CI workflow turned green.

## 6. `rabbitmq.conf`: Respect the Node Config Lifecycle

`rabbitmq.conf` uses RabbitMQ's "modern style" ini-like format. Example settings:

```ini
# /etc/rabbitmq/rabbitmq.conf — non-secret, peer-reviewed.
# Illustrative example; pick thresholds from real CPU/RAM/disk.
listeners.tcp = none
listeners.ssl.default = 5671

ssl_options.cacertfile = /etc/rabbitmq/tls/ca.pem
ssl_options.certfile = /etc/rabbitmq/tls/server.pem
ssl_options.keyfile = /etc/rabbitmq/tls/server-key.pem
ssl_options.verify = verify_peer
ssl_options.fail_if_no_peer_cert = false

vm_memory_high_watermark.relative = 0.6
disk_free_limit.absolute = 4GB
```

This file **contains no private keys**; it only references secret-backed file paths. `fail_if_no_peer_cert=false` describes **server-only TLS** when clients omit certificates, not mandatory mTLS. If your organization requires mTLS, configure and test client certificates/identities under a separate contract.

### Restart vs. Runtime Apply

- Changes to `rabbitmq.conf` and `advanced.config` usually **take effect on node restart**.
- Changes to policies, queues/exchanges/bindings, user permissions, and many runtime parameters happen via the control plane **without restarting all nodes**.
- Certain queue arguments are **immutable** and cannot change via policy, import, or restart.
- Replacing certificate or secret files on disk **does not guarantee** every live listener reloads them automatically. Verify release-specific reload behavior or perform a supported rollout.
- Changing `rabbitmq-env.conf`, node naming, or storage locations heavily affects startup; treat those as infrastructure changes.

**Avoid processes that "restart the broker on every binding change."** Topology reconciliation and node configuration have distinct lifecycles.

## 7. Separating `rabbitmq-env.conf`, Environment Variables, and Extra Configs

RabbitMQ also uses environment variables for file paths, nodenames, and settings required **before** config parsing.

Example:

```bash
# Example environment variables only; contain no passwords.
RABBITMQ_CONFIG_FILE=/etc/rabbitmq/rabbitmq.conf
RABBITMQ_NODENAME=rabbit@rmq-0.rabbitmq.svc
```

Modern `rabbitmq.conf` also supports environment variable interpolation:

```ini
# String interpolation occurs prior to parsing.
cluster_name = orders-$(DEPLOYMENT_ENV)
```

**Never treat environment variables as a "default secure secret store."** On many platforms, env vars leak through process introspection, debugging, crash dumps, or Kubernetes Pod spec read access. Prefer secret-backed mounted files or supported secret providers; if env vars are unavoidable, lock down access and log redaction.

### Multiple Config Files

Modern RabbitMQ supports `RABBITMQ_CONFIG_FILES` pointing to a directory of `.conf` files read in alphabetical order. This lets you organize `10-network.conf`, `20-limits.conf`, and `30-monitoring.conf`, provided you verify **effective precedence** and prevent two files from setting conflicting keys.

Never let a node inherit `rabbitmq.conf` from a container image while mounting a ConfigMap to another path assuming both are loaded. Pipelines should verify the **effective config path** and checksums after startup.

## 8. Plugins: Must Be Enabled Before Topology Uses Them

RabbitMQ plugins such as `rabbitmq_management`, `rabbitmq_prometheus`, `rabbitmq_shovel`, `rabbitmq_federation`, and custom exchange plugins are deployed/enabled per pinned release.

Dependency sequence:

```text
Install compatible RabbitMQ release + plugins
  -> Activate needed plugins
  -> Start/verify RabbitMQ nodes
  -> Import topology using plugin-defined types/runtime parameters
  -> Validate actual exchanges, shovels, federation links
```

**RabbitMQ's boot-time definitions import runs after plugins activate**, so topology using dynamic Shovels or custom exchange types can import cleanly once the plugin is ready.

Never import definitions containing an `x-delayed-message` exchange into a cluster missing the matching plugin and blame "RabbitMQ JSON parsing." Plugin compatibility and queue feature support are **release gates**, never hotfixes applied directly in production.

### Do Not Equate Enabled Plugins with Open Ports

Enabling Management/Prometheus does not mean those endpoints should be public. Management API and metrics listeners require proper NetworkPolicies, firewalls, TLS, and access control. Secret pipelines must never hand management admin credentials to application Pods just to scrape metrics.

## 9. What Do Definitions Actually Contain?

RabbitMQ **definitions** hold cluster metadata/topology, typically including:

| Resource | Example | Risk When Changed |
| --- | --- | --- |
| Virtual host | `orders` | Deleting a vhost deletes all queues and messages inside it |
| Exchange | `orders.events`, type `topic` | Type/internal/durability form part of the contract |
| Queue | `orders.created.q`, type `quorum` | Type/arguments are immutable and hold data state |
| Binding | `orders.created` → queue | Wrong routing causes unroutable drops or unintended fanout |
| Regular policy | DLX, TTL, max-length | Alters message retention/overflow behavior |
| Operator policy | Guardrail TTL/length/overflow | Separate precedence rules; impacts all matched queues |
| Users + permissions | AMQP identities, regex permissions | Can accidentally lock out applications |
| Runtime parameters | Dynamic Shovel, Federation upstreams | May embed endpoint URIs/credentials |
| Topic permissions | Topic exchange publish/read scopes | Wrong regex can over-expose topics |

**Definitions do not include message stores sitting inside queues.** Exporting metadata rebuilds topology; it is **not** a backup of unacked messages.

### Minimal Illustrative Definitions File

```json
{
  "vhosts": [
    {"name": "orders"}
  ],
  "exchanges": [
    {
      "name": "orders.events",
      "vhost": "orders",
      "type": "topic",
      "durable": true,
      "auto_delete": false,
      "internal": false,
      "arguments": {}
    }
  ],
  "queues": [
    {
      "name": "orders.created.q",
      "vhost": "orders",
      "durable": true,
      "auto_delete": false,
      "arguments": {"x-queue-type": "quorum"}
    }
  ],
  "bindings": [
    {
      "source": "orders.events",
      "vhost": "orders",
      "destination": "orders.created.q",
      "destination_type": "queue",
      "routing_key": "orders.created",
      "arguments": {}
    }
  ],
  "policies": [
    {
      "name": "orders-dead-letter",
      "vhost": "orders",
      "pattern": "^orders[.]created[.]q$",
      "apply-to": "queues",
      "definition": {"dead-letter-exchange": "orders.dlx"},
      "priority": 10
    }
  ]
}
```

**Note:** this JSON illustrates structure only; it does not declare `orders.dlx`, the DLQ, or DLX bindings. Importing JSON cleanly **does not mean retry/DLQ works**. Real deployments need complete definitions, permissions, and routing tests.

This example intentionally **omits `users` and `permissions`** because they are provisioned via a separate secret/identity stream. This stops staging password hashes from leaking into production via a shared definitions file.

## 10. Ways to Load Definitions into RabbitMQ

Common paths:

| Method | Requirements | When to Use |
| --- | --- | --- |
| `rabbitmqctl import_definitions` | CLI/Erlang distribution, cookie, node access | Bootstrapping or controlled operations |
| `rabbitmqadmin` v2 import | Management HTTP API with auth | CI/CD after cluster is ready |
| `POST /api/definitions` | Management plugin/HTTPS and permissions | HTTP automation |
| Import at node boot | Local file/HTTPS + RabbitMQ config | Fresh environments, small/medium definitions |
| Messaging Topology Operator | Kubernetes CRDs, operator, API connectivity | Kubernetes GitOps with continuous reconciliation |
| Provisioner API/IaC | Controller/Terraform/provider/automation | Organizations with explicit ownership and validation |

### Post-Boot CLI Import

```bash
# Run only in authorized environments after review and backup.
rabbitmqctl await_startup --timeout 300
rabbitmqctl import_definitions /secure/artifacts/orders-definitions.json
```

`rabbitmqctl import_definitions` **does not require the Management plugin**. It connects via CLI using the node name and Erlang cookie, not AMQP username/password login.

### `rabbitmqadmin` v2 Import

```bash
# rabbitmqadmin v2 requires an appropriate credentials/config file.
# Never pass passwords in argv, command history, or CI logs.
rabbitmqadmin definitions import --file /secure/artifacts/orders-definitions.json
```

CLI syntax depends on **tool version** (especially `rabbitmqadmin` v1 vs. v2); verify `rabbitmqadmin --help` in your pinned runner. If calling the HTTP API directly, POST JSON to `/api/definitions` over HTTPS using an authorized admin/provisioner identity.

## 11. Boot-Time Import: Configuration and Trade-Offs

Modern RabbitMQ supports core definitions import **without requiring the Management plugin**:

```ini
# rabbitmq.conf — JSON file must be provisioned before the node starts.
definitions.import_backend = local_filesystem
definitions.local.path = /etc/rabbitmq/definitions/orders.json
definitions.skip_if_unchanged = true
```

`definitions.skip_if_unchanged=true` skips redundant imports when the file is unchanged. For boot-time import, the JSON file must exist at the mounted path **before the RabbitMQ process starts**.

### Importing Over HTTPS

RabbitMQ also supports importing from an HTTPS endpoint with dedicated TLS trust settings:

```ini
definitions.import_backend = https
definitions.https.url = https://config.internal.example.net/rabbitmq/orders.json

# Illustrative CA path only; extra TLS options may be required per release.
definitions.tls.verify = verify_peer
definitions.tls.cacertfile = /etc/rabbitmq/definitions-ca/ca.pem
```

The internal endpoint must enforce authentication, authorization, certificate verification, artifact integrity, and availability. **Never use plaintext HTTP** or untrusted public URLs for production topology, especially if JSON includes user hashes or runtime parameters.

### Bootstrapping a Fresh Node vs. an Initialized Node

When an **uninitialized node** imports definitions on first boot, RabbitMQ **does not auto-create the default `/` vhost and `guest` user** like a standard blank boot. You must ensure appropriate vhosts, users, and an admin/provisioner account exist to continue managing the node.

In multi-node clusters, boot-time imports can execute redundantly across nodes, especially for large definitions files. With many queues/policies, a **single post-boot import** after cluster formation is easier to measure, control, and less prone to startup contention.

**Never use boot-time import as a cure-all for drift.** RabbitMQ import does not auto-delete objects absent from the file, and immutable attributes cannot convert in place.

## 12. Import Semantics: Merge, Not Full Cluster Replace

This is a vital data-safety rule.

### Essential Rules to Remember

- Definitions import is **not** "reset the cluster to match this JSON."
- Existing objects **missing from the file** are generally **not deleted automatically**.
- On boot-time import, RabbitMQ does not treat the file as an instruction to overwrite existing resources.
- Over the **Management HTTP API**, RabbitMQ **merges** definitions: conflicting immutable objects may be ignored/kept as-is; mutable objects may be updated.
- A mid-import failure via HTTP **can leave a partially applied state**, with no all-or-nothing transaction across the file.

Never assume "import is completely idempotent so just rerun it" without knowing which resources are mutable and what drift exists on the target. Implement **preflight diffing, conflict detection, and postcondition validation**.

### Example Queue-Type Conflict

```text
Production actual:
  orders.created.q = durable classic queue, 50,000 messages pending

Desired definitions:
  orders.created.q = durable quorum queue

What NOT to assume:
  "Importing JSON will convert classic to quorum while keeping 50,000 messages"

Required approach:
  Plan a new queue + route/consumer migration + reconciliation
  or another documented supported migration path for selected version.
```

RabbitMQ queue type is a declaration property. Changing `x-queue-type` does not migrate messages and cannot be forced by policy or restart.

## 13. Policies and Optional Arguments: What Can Mutate at Runtime?

RabbitMQ regular policies apply parameters across matching queues/exchanges:

- Dead-letter exchange/routing behavior.
- Message TTL and length/byte limits where queue type supports them.
- Certain overflow/retention and federation settings.
- Other release- and resource-specific settings.

**Not all optional arguments can be modified via policy.** For instance, queue type and classic priority queue max-priority levels are fixed at declaration time.

### Precedence Matters

In many cases, application-declared `x-arguments` take **higher precedence than regular policies**. Operator policies follow their own guardrail precedence rules, typically enforcing the stricter value on numeric TTL/length limits. Exceptions exist by queue type and argument, so consult docs for your exact release.

Never assume a production policy will cap TTL if Spring code hardcoded `x-message-ttl`. Inspect **effective policy/arguments** on the queue.

### Conditional Policy Example

```bash
# Run on vhost orders in a lab or approved pipeline.
rabbitmqctl set_policy -p orders orders-dlx \
  '^orders[.]created[.]q$' \
  '{"dead-letter-exchange":"orders.dlx"}' \
  --priority 10 \
  --apply-to queues
```

This runtime change **does not** create `orders.dlx` or DLQ/bindings, and does not prove DLX delivers at-least-once. Declare the full topology and test rejections/retries. Scope policy names and patterns tightly so unrelated queues never match accidentally.

## 14. Config Changes vs. Topology Changes Carry Different Blast Radii

Deployment risk classification:

| Change | Risk Level | Deployment Approach |
| --- | --- | --- |
| Adding a binding for a new consumer | Usually additive | Apply, test routing, verify fanout |
| Adding a new queue | Usually additive | Provision before consumers; verify queue type |
| Tuning consumer prefetch | App-level | Canary, benchmark, and check business SLOs |
| Changing TTL/DLX policy | Potential data impact | Data-owner review; test expiration/dead-lettering |
| Changing binding key on a live queue | Can drop event stream | Dual-route/cutover, rollback, mandatory returns |
| Changing queue type classic → quorum | **Breaking data migration** | New queue or supported migration; reconcile IDs |
| Deleting a queue or vhost | **Destructive** | Formal approval, drain/backup, explicit delete |
| Rotating AMQP password | Security-sensitive | Coordinated rotation/reconnect |
| Rotating Erlang cookie | Cluster-critical | Dedicated runbook; never rotate one node arbitrarily |
| Changing listener/TLS config | Restart/connection impact | Rolling node updates and client compatibility |
| Upgrading RabbitMQ/Erlang version | Platform-critical | Compatibility matrix, upgrade docs, DR plan |

A Git diff only shows text changes. Your pipeline needs **semantic diffing** for RabbitMQ: adding a queue is worlds apart from deleting a queue or changing `x-queue-type`.

## 15. Queue Migration: Never Use Delete-and-Recreate to Change Declarations

Scenario: migrating `orders.created.q` from classic to quorum.

Safe steps:

1. Document message ID contract, schema, and retention.
2. Declare a **new queue** `orders.created.v2.q` with type quorum.
3. Add the new bindings/routes in reviewed topology.
4. Test producer/consumer on the new path using a synthetic event ID.
5. Choose migration strategy: producer cutover, draining old queue, ACK/confirmed bridge, or dual-read with dedup.
6. Consumers keep an **idempotency key** to handle duplicates during cutover.
7. Reconcile producer confirmed IDs, old queue ready/unacked, new queue ready/unacked, retry/DLQ, and business commits.
8. Only once data-safe conditions hold, delete old bindings/queue under change approval.
9. Keep a rollback window if business SLO requires it.
10. Record topology revision and reconciled data audit.

```mermaid
sequenceDiagram
    participant P as Producer
    participant X as Exchange
    participant Old as orders.created.q (old)
    participant New as orders.created.v2.q (quorum)
    participant C as Idempotent consumer
    P->>X: Publish eventId=evt-42
    X->>Old: Route before cutover
    Note over X: Update routing with controlled overlap/cutover
    P->>X: Publish eventId=evt-43
    X->>New: Route after cutover
    Old->>C: Drain old data
    New->>C: Process new data
    Note over C: Dedup on stable event ID
```

Never enable **two bindings into one queue** just "for extra safety"; separate consumer groups, duplicate paths, and ordering requirements carefully. Routing one event to both old and new queues creates two physical copies requiring deliberate handling.

## 16. Secret Taxonomy: Never Conflate Four Distinct Secrets

| Secret | Used By | Impact If Leaked |
| --- | --- | --- |
| **Erlang cookie** | RabbitMQ nodes and CLI over distribution | Compromises cluster node/CLI trust boundary |
| **AMQP user password** | Producers/consumers | Read/write messages within vhost permissions |
| **Management/provisioner credential** | CI/CD, Topology Operator, monitoring admins | Alters users, queues, policies, or metadata |
| **TLS server private key** | RabbitMQ listeners | Enables endpoint spoofing under combined conditions |
| **TLS client private key** | mTLS clients or management automation | Impersonates authenticated client |
| **OAuth/client secret** | Auth flows or secret providers | Acquires access tokens within granted scope |
| **Shovel/Federation URI secret** | Cross-cluster links | Grants access to both source and destination |

Each secret has its own **owner, lifecycle, scope, and rotation procedure**. Never lump them into one shared ConfigMap or one over-privileged `RABBITMQ_PASSWORD` environment variable.

### Common Mistakes

- Committing Secret YAML containing `stringData.password` or base64 credentials.
- Writing `amqp://user:pass@host` into Terraform plans, CI logs, or tickets.
- Leaving exported RabbitMQ definitions with password hashes on public artifact servers.
- Passing TLS private keys via command-line arguments.
- Sharing one `administrator` account across publishers, consumers, and topology provisioners.
- Sharing the same Erlang cookie across staging and production.
- Letting application Pods read the broker cluster's Kubernetes Secrets.
- Exposing the Management API to the Internet because the GitOps runner lacks internal network access.

## 17. Secret Manager Is the Source of Truth; Git Holds References Only

Recommended flow:

```mermaid
flowchart LR
    VAULT[Vault / Cloud Secret Manager] --> SYNC[External Secrets / CSI / approved agent]
    SYNC --> KS[(Kubernetes Secret or mounted files)]
    KS --> B[RabbitMQ TLS + cookie]
    KS --> A[Application AMQP credentials]
    G[Git manifests: secret references only] --> OP[Operator / Deployment]
    OP --> B
    OP --> A
    B --> R[(RabbitMQ cluster)]
    A --> R
```

Practical patterns:

1. **Kubernetes Secrets synced by an external controller:** apps reference Secret name/key; controller syncs values from Vault.
2. **Secrets Store CSI or agent volume:** mounts secret files at runtime.
3. **VM secret agent:** renders config/secret files with `0600`, correct service user, and rotation.
4. **Short-lived identities/tokens:** where auth plugins, clients, and IdPs support them, shrinking long-lived credential exposure.

**No pattern guarantees automatic hot reload.** A controller can update a Secret while brokers or clients still hold old credentials in memory or open connections. Design explicit re-auth/reconnect, rollouts, and observability.

### Secret Governance Rules

- Least privilege per cluster/environment/service.
- Only approved humans/automation may create/update secrets.
- Enforce encryption at rest and in transit.
- Restrict Pod ServiceAccounts to reading only their own secrets.
- Audit access and alert on anomalous changes.
- Never place raw secrets in metric labels, logs, or exception text.
- Purge/truncate secrets from temporary CI artifacts and caches per policy.
- Rotate on staff offboarding, suspected exposure, or scheduled policy intervals.

## 18. Erlang Cookie: Cluster Secret, Not an AMQP User

Erlang distribution uses the cookie to authenticate RabbitMQ nodes and CLI tools. It is completely distinct from AMQP usernames/passwords.

**Rules:**

- Nodes in the **same cluster** must share a compatible cookie.
- Independent environments must use separate cookies.
- The cookie must exist before cluster startup with tight file permissions (typically `0600` on Linux).
- If a node gets the wrong cookie, it fails to join the cluster and CLI commands fail to connect.
- Never edit the cookie on one node and restart expecting the cluster to auto-sync.
- Rotation is a **planned cluster-wide maintenance operation** with quorum checks, readiness verification, and rollback.
- Never mount the cookie into Spring Boot clients—they authenticate over AMQP.
- Never expose Erlang distribution/EPMD ports to untrusted networks.

**Safe operation:** the secret manager provisions the cookie before startup, the operator/automation manages cluster lifecycle, and monitoring verifies file access and node readiness. For live clusters, follow the official rotation procedure for your version.

## 19. TLS Certificates and Trust Bundles in the Pipeline

Files involved:

- Server certificate chain and private key for the AMQP TLS listener.
- Broker CA trust bundle when verifying mTLS clients.
- Java/Spring CA/truststore to verify the RabbitMQ server.
- Management HTTPS certificate/CA if the API uses a separate TLS endpoint.
- Erlang distribution TLS material if inter-node encryption is enabled.

### Pre-Rollout Certificate Checklist

1. SANs match actual DNS endpoints (service name/LB/nodes).
2. Certificate chain is trusted by clients and remains valid across overlap windows.
3. Private key readable only by the service user.
4. Never enable `trust-all` or disable hostname verification in Java.
5. Rotation provides an overlap/rollback window so neither side drops trust simultaneously.
6. Test TLS handshakes, reconnects, and consumer subscriptions.
7. Set expiry alerts ahead of deadlines with clear ownership.
8. Check reload behavior for your **exact RabbitMQ version**; updating files on disk alone does not guarantee live listeners swapped certificates.

### Phased Certificate Rotation

```text
T0  Distribute new CA to clients (trust old + new during transition)
T1  Verify clients can connect to old server certificate
T2  Rotate server cert/key in controlled node rollout or supported reload
T3  Verify AMQPS connections, publisher confirms, consumer ACK, and quorum
T4  Remove old CA trust only after all endpoints have migrated
T5  Audit secret version and close change ticket
```

**Never** swap CA trust and server certificates simultaneously without overlap, or Java clients will throw `SSLHandshakeException` across the transition window.

## 20. AMQP Credentials: Rotating Without Dropping Traffic

An internal RabbitMQ user normally holds one active credential. Replacing its password prematurely triggers `ACCESS_REFUSED` for new clients or reconnecting connections during rolling deployments.

### Safe Strategy: Dual Identity A/B Versioning

Where IAM policies allow, maintain two service identities with identical permissions during rotation:

```text
Current:
  orders-publisher-v1  -> secret old -> deployed apps

Prepare:
  orders-publisher-v2  -> secret new -> verify permissions

Canary:
  New apps use v2, old apps still use v1
  Both identities can publish to same approved exchange.

Promote:
  Roll all apps to v2 and verify confirms/returns.

Revoke:
  Disable/delete v1 only after connections have drained
  and outbox/ledger has no unresolved attempts.
```

You do not strictly have to create a new user on every rotation; if managing **one user** via automated rotation, coordinate when the broker updates its credential, when apps receive the new secret, and when apps reconnect. Monitor **application login failures** and maintain rollback readiness.

### Protecting Permission Grants

RabbitMQ permissions normally use three regexes—`configure`, `write`, `read`—scoped per vhost:

```bash
# Example after users/vhost are provisioned; regex order: configure write read.
rabbitmqctl set_permissions -p orders orders-publisher-v2 \
  '^$' '^orders[.]events$' '^$'

rabbitmqctl set_permissions -p orders orders-consumer-v2 \
  '^$' '^$' '^orders[.]created[.]q$'
```

If a consumer must publish replies/retries, grant access strictly to the **exact exchange** and audit it. Never assign `.*` across everything "to avoid permission errors" and call it production-ready.

## 21. Secrets Inside Definitions: Password Hashes Are Still Sensitive

RabbitMQ definitions can include:

- Users and `password_hash`.
- Hashing algorithm metadata.
- Runtime parameters (e.g., Shovel/Federation URIs).
- Vhosts and permissions.

**Hashes are not safe to commit publicly.** Hashes are credential material vulnerable to offline brute-forcing if passwords are weak, and runtime parameter URIs can even embed plaintext credentials.

When exporting:

```bash
# Export metadata for controlled backup; file must be protected.
rabbitmqctl export_definitions /secure/backups/rabbitmq-definitions.json

# rabbitmqadmin v2 syntax to export a specific vhost in a lab:
rabbitmqadmin --vhost orders definitions export_from_vhost \
  --file /secure/backups/orders-vhost.json
```

For GitOps, store **sanitized topology-only definitions** and manage users/credentials via your secret/provisioner flow. `rabbitmqadmin` v2 supports transformations to strip or redact sensitive fields; always inspect transformed exports **before uploading artifacts**.

Definitions exports **never back up queued message payloads**. Backup/DR must cover message stores and event reconciliation separately.

## 22. Kubernetes: Cluster Operator Owns the Broker, Topology Operator Owns Topology

The two RabbitMQ operators have distinct scopes:

| Operator | Manages | Do Not Delegate to It |
| --- | --- | --- |
| **RabbitMQ Cluster Operator** | `RabbitmqCluster`, Pods, volumes, cluster config, Services, secret/bootstrap integration | Individual app queue lifecycles outside cluster ops |
| **Messaging Topology Operator** | `Queue`, `Exchange`, `Binding`, `Policy`, `User`, `Permission`, `Vhost`, `Shovel`/`Federation` CRs | Data migration of existing queues or business event reconciliation |
| **External Secrets controller/CSI** | Syncing/mounting secrets to workloads | Ensuring apps/brokers actually reloaded rotated credentials |
| **GitOps controller** | Diffing/applying manifests | Distinguishing destructive data changes without policy gates |

**Critical warning:** Topology Operator manages resources through Kubernetes CRDs and can **delete the RabbitMQ resource when its Kubernetes CR is deleted**. Never let generic GitOps pruning remove a critical queue without checking `deletionPolicy`, owner, and data drain.

### Example `Queue` CR

```yaml
# Example Queue CR; requires a compatible RabbitMQ Topology Operator.
apiVersion: rabbitmq.com/v1beta1
kind: Queue
metadata:
  name: orders-created-queue
  namespace: messaging
spec:
  name: orders.created.q
  vhost: orders
  durable: true
  autoDelete: false
  arguments:
    x-queue-type: quorum
  rabbitmqClusterReference:
    name: orders-rmq
  deletionPolicy: retain
```

`deletionPolicy: retain` is supported from **Messaging Topology Operator v1.17** for selected CR kinds (including `Queue`, `Vhost`, `Federation`, `Shovel`). Check API support on older versions before applying; never assume YAML fields work if absent from your installed CRD.

`retain` preserves the RabbitMQ resource when the **CR is deleted**, yet leaves an orphaned broker object no longer managed by GitOps. Maintain a clean decommission procedure; `retain` does not mean "never delete queues."

### Example `Binding` CR

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: Binding
metadata:
  name: orders-created-binding
  namespace: messaging
spec:
  vhost: orders
  source: orders.events
  destination: orders.created.q
  destinationType: queue
  routingKey: orders.created
  rabbitmqClusterReference:
    name: orders-rmq
```

This CR depends on the Vhost, Exchange, and Queue; when applying all via GitOps, wait for reconciliation and inspect status conditions rather than trusting `kubectl apply` printing "configured." A single typo in `rabbitmqClusterReference` leaves the object uncreated on the broker.

## 23. Messaging Topology Operator and Secret References

In current Topology Operator releases:

- `User` CR can use `importCredentialsSecret` to load username/password from a Kubernetes Secret.
- From **v1.20.0**, Secrets referenced by Topology Operator need label `rabbitmq.com/topology-operator: "true"`; admission webhooks reject unlabeled secrets.
- With `importCredentialsSecret`, v1.20.0+ automatically watches `password`/`passwordHash` changes and reconciles the RabbitMQ user.
- For `User` CRs with operator-generated credentials, editing the generated Secret directly **does not necessarily** update RabbitMQ; operator docs require updating through the authoritative source.
- Cross-namespace secret references impose extra namespace/annotation and RBAC rules; avoid enabling broadly unless needed.

### `User` CR Referencing a Pre-Provisioned Secret

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: User
metadata:
  name: orders-publisher-user
  namespace: messaging
spec:
  rabbitmqClusterReference:
    name: orders-rmq
  importCredentialsSecret:
    name: orders-publisher-credentials
```

**Fragment only:** Secret `orders-publisher-credentials` must be created by an authorized provider in the matching namespace with `username`/`password` (or supported hash) and the **required label** on versions needing it. Never put `stringData.password: my-secret` in Git.

### Labeling Secrets Managed by an External Controller

```yaml
# Desired metadata snippet for a Kubernetes Secret created by a controller.
# Contains no actual secret data or stringData.
metadata:
  name: orders-publisher-credentials
  namespace: messaging
  labels:
    rabbitmq.com/topology-operator: "true"
```

If running Topology Operator older than v1.20 or another setup, verify your exact release docs rather than blindly applying newer label/rotation rules everywhere.

## 24. Never Mix Boot-Time Definitions Import with Uncoordinated Topology Operator

A real trap: Cluster Operator and Topology Operator rely on bootstrap credentials to call the Management API. If a cluster runs boot-time definitions import that alters the default user or overwrites bootstrap credentials, Topology Operator can **lose login access** and stop reconciling topology.

Per official docs, Messaging Topology Operator has limitations when `RabbitmqCluster` deploys with a definitions import modifying the default user Secret the operator depends on. Therefore:

1. Pick **one clear authority** for topology.
2. If using Topology Operator: let it manage queues/exchanges/policies/users via CRs instead of concurrently importing a definitions file with conflicting credentials.
3. If boot-time definitions seeding is required: build a separate bootstrap plan verifying operator auth and stripping conflicting sections.
4. Never hand-edit Topology Operator-generated secrets "to rotate passwords" without inspecting the controlling source.
5. Watch Operator events/status/error logs after rollouts, not just RabbitMQ Pods `Running`.

**Control-plane separation is a technical necessity**, not Git repository aesthetics.

## 25. Deleting a CR Can Delete the Real Queue: Deletion Policies Must Be Explicit

Every GitOps diff containing `delete` or `prune` must pass a safety gate.

| Action | Risk |
| --- | --- |
| Deleting `Queue` CR with default delete policy | RabbitMQ queue and messages can be deleted |
| Deleting `Vhost` CR | Entire vhost topology/data affected |
| Renaming queue in CR and pruning old queue | Does not migrate pending messages automatically |
| Deleting `Binding` CR | Publishers lose routing for events |
| Deleting `User`/`Permission` CR | Applications denied login or operations |
| Deleting `Shovel`/`Federation` CR | Cross-cluster flow halts, causing backlogs and reconciliation issues |

On supporting Topology Operator versions, `deletionPolicy: retain` on `Queue` CRs protects against accidental deletion on CR removal, yet does not replace manual decommissioning.

### Policy Gate for Destructive Diffs

```text
if resource_kind in [Queue, Vhost, Binding, User, Permission]:
    if diff.kind in [DELETE, REPLACE, IMMUTABLE_CHANGE]:
        require change_ticket and approvals

if Queue.delete:
    require data_owner_approval
    require queue_ready == 0 and queue_unacked == 0
    require DLQ/retry and business_ledger reconciliation
    require rollback/recovery plan

Never let automatic GitOps prune bypass this review.
```

This is **policy pseudocode**, not an executable script. Even `ready=0` and `unacked=0` are insufficient if events haven't business-committed or messages sit in DLQs/shovels; verify against the ledger too.

## 26. CI Pipeline: Static Checks Before Touching Any Cluster

```mermaid
flowchart TD
    PR[Pull request] --> SYNTAX[Validate JSON/YAML/INI syntax]
    SYNTAX --> CONTRACT[Validate resource contracts]
    CONTRACT --> SECURITY[Secret scanning + policy-as-code]
    SECURITY --> DIFF[Semantic topology diff]
    DIFF --> DANGER{Destructive / immutable change?}
    DANGER -->|Yes| APPROVE[Data-owner + platform approval]
    DANGER -->|No| TEST[Deploy disposable integration cluster]
    APPROVE --> TEST
    TEST --> FAULT[Routing, ACK/confirm and negative tests]
    FAULT --> ART[Produce signed versioned release artifact]
```

### CI Validation Checks

1. JSON syntax and schema (definitions sections, fields, types).
2. YAML manifest schemas validated against exact Operator/CRD versions.
3. `rabbitmq.conf` keys verified against the pinned RabbitMQ release.
4. Cross-resource references: referenced vhosts/exchanges/queues/bindings/DLXs exist.
5. Queue types, durable flags, and priority arguments consistent.
6. Policy patterns and priorities do not accidentally match unintended queues.
7. User/vhost permissions follow least privilege with zero unnecessary admin rights.
8. Secret scanner checks for AMQP URIs, passwords, tokens, private keys, and hash exports.
9. No `guest` remote access, plaintext bypasses, or disabled TLS verification where banned by policy.
10. No queue deletion/migration lacking a change ticket and reconciliation plan.
11. No mixed ownership controllers targeting the same resource.
12. No `.*` wildcards in permissions outside approved exceptions.
13. No Erlang cookie or node-naming changes without a coordinated maintenance plan.
14. No RabbitMQ/Erlang/Operator version bumps breaking the compatibility matrix.
15. Post-deploy validation and rollback strategy present for every critical change.

### CI Must Never Verify Secrets by Printing Them to Logs

To confirm a secret exists, check **metadata, reference readiness, and access rights** without outputting values. Never run `echo $RABBITMQ_PASSWORD`, `kubectl get secret -o yaml`, or unredacted `terraform show` in public build logs.

## 27. Post-Boot CD: Changing Topology on a Live Cluster

CD pipeline **after cluster readiness**:

```text
1. Verify image/plugin versions and target cluster identity.
2. Verify node membership, majority of critical quorum queues.
3. Verify secret references and Management API identity/permissions.
4. Export protected pre-change definitions for audit.
5. Compare desired topology against actual resources.
6. Block immutable changes and destructive deletes.
7. Apply additive/existing mutable resources with chosen owner.
8. Validate each resource, routes and effective policies.
9. Canary publish (mandatory + confirm) and consume (ACK after commit).
10. Watch queue ready/unacked, DLQ, errors and business latency.
11. Promote traffic progressively; retain incident/rollback plan.
```

### Why Export Before Applying?

If an HTTP API import fails partway through, rolling back is not as simple as "re-import the old file." Yet a pre-change export remains invaluable to:

- Audit exactly what changed.
- Diff desired vs. actual after a failed deployment.
- Restore **mutable** settings where supported.
- Identify queues/policies/bindings needing manual reversal.
- Plan migrations if immutable objects were created under new names.

**Exporting is not an undo transaction**, and never recovers deleted messages. Never advertise "restore definitions" as a full broker backup/recovery solution.

## 28. Broker Config Rollout: Rolling Restarts Respecting Quorum

When `rabbitmq.conf` edits require restarts, the workflow differs from topology updates:

1. Verify versions, restart impact, and SLOs.
2. Confirm RabbitMQ cluster health with no sustained partitions or alarms.
3. Check quorum queue membership/online replicas for every critical queue.
4. Never restart a **quorum-critical** node if doing so breaks majority.
5. Pick one node, keeping its data/PVC and node identity intact.
6. Apply config/restart node per supported workflow.
7. Wait for node rejoin, queue replica catch-up, and listener/certificate checks.
8. Verify publisher confirms, consumer ACKs, reconnects, and backlog.
9. Only once the checkpoint passes, move to the next node.
10. Roll back along supported compatibility paths; never arbitrarily downgrade data stores.

```bash
# Read-only diagnostic steps before and after each rollout step.
rabbitmqctl cluster_status
rabbitmq-diagnostics -q alarms
rabbitmq-diagnostics -q listeners

# Run on the appropriate node/vhost:
rabbitmq-queues quorum_status -p orders orders.created.q

# For maintenance assessment ONLY; NEVER use as a liveness restart trigger:
rabbitmq-diagnostics check_if_node_is_quorum_critical
```

**Never restart all three nodes of a three-replica quorum queue concurrently** just to pick up a small config tweak. If two nodes are already offline, "restarting the last node too" worsens the outage.

## 29. Spring Boot Receiving Secrets: Connections and Reconnects Must Be Tested

Application config sample **containing no real secrets**:

```yaml
spring:
  rabbitmq:
    addresses: rmq-0.internal:5671,rmq-1.internal:5671,rmq-2.internal:5671
    virtual-host: orders
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    ssl:
      enabled: true
      verify-hostname: true
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        concurrency: 3
        max-concurrency: 9
        prefetch: 20
        acknowledge-mode: auto
```

`RABBITMQ_USERNAME`/`RABBITMQ_PASSWORD` are injected at runtime from a secret store. Use Spring property placeholders like this sample, while **never printing resolved values in actuator/env endpoints, logs, or error messages**.

### Rotation and Connection Pooling

A Spring service keeps live AMQP connections inside `CachingConnectionFactory`. When a secret rotates, existing connections **do not re-authenticate with the new password**; on reconnect, they reuse credentials loaded at startup unless the app refreshes them.

Therefore you must:

- Choose between a **rolling application restart** or a tested client credential-refresh mechanism.
- Keep both old and new user/password valid long enough across old and new Pods.
- Monitor login errors, consumer registrations, confirms, and listener restarts.
- Verify SSL truststore/CA updates alongside hostname verification.
- Avoid abruptly running `kill all connections` while many unacked messages are in flight.
- Enforce event IDs/idempotency against duplicates during reconnects.

### Multiple Broker Addresses Do Not Guarantee Quorum

Clients can reconnect to another node while a quorum queue still lacks majority. Publisher confirms may time out and consumer ACKs/redeliveries may pause. Monitoring must track **queue members/leaders**, not just login success.

## 30. Applications Must Preserve Data Safety Across Topology Rollouts

```mermaid
sequenceDiagram
    participant DB as Orders DB + Outbox
    participant P as Spring Publisher
    participant R as RabbitMQ
    participant C as Consumer
    participant I as Idempotency Store
    DB->>P: Pending logical eventId
    P->>R: basic.publish + mandatory flag
    alt Routed and confirmed
        R-->>P: Publisher confirm ACK
        P->>DB: Mark outbox dispatched
    else Unroutable
        R-->>P: basic.return + confirm
        P->>DB: Keep pending / alert topology
    else Timeout or disconnect
        Note over P: IN_DOUBT; retry same eventId
    end
    R->>C: Deliver eventId
    C->>I: Transactional applyOnce
    I-->>C: Commit or duplicate already processed
    C-->>R: Consumer ACK
```

When changing bindings/routing keys, a publisher confirm **ACK does not prove the message landed in the intended queue** unless routing is verified. Use `mandatory=true`/returns and test live topology.

Queue or credential changes can trigger redeliveries. Consumer ACK after business commit and idempotency remain an **invariant contract** during migrations—never turn on AMQP auto-ack "to drain queues quickly."

### Versioned Business Event Contract

Pipelines should verify in parallel:

- Event schema versions and producer/consumer compatibility.
- Vhosts, exchanges, routing keys, and queue bindings.
- TTL, DLQ/retention, and poison-schema handling.
- Duplicate message tolerance; consumers dedupe by stable event ID.
- Whether per-aggregate ordering is required and how cutover preserves it.
- Whether confirmed event IDs reached business commit or sit in valid retries.

## 31. Using Java to Verify Routing/Confirms Post-Deploy

An **illustrative Java smoke test** targeting a **dedicated test exchange/queue**, never injecting test messages into live orders:

```java
package com.example.rabbitmq.smoketest;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicBoolean;

public final class PublishRouteSmokeTest {

    public static void main(String[] args) throws Exception {
        String uri = System.getenv("SMOKE_AMQPS_URI");
        if (uri == null || !uri.startsWith("amqps://")) {
            throw new IllegalStateException("Use a secret-backed AMQPS URI");
        }

        ConnectionFactory cf = new ConnectionFactory();
        cf.setUri(uri);
        cf.enableHostnameVerification();

        try (Connection conn = cf.newConnection("go-live-smoke");
             Channel ch = conn.createChannel()) {
            ch.confirmSelect();
            AtomicBoolean returned = new AtomicBoolean(false);
            ch.addReturnListener(ret -> returned.set(true));

            String eventId = "smoke-" + UUID.randomUUID();
            AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                            .messageId(eventId)
                            .deliveryMode(2)
                            .contentType("text/plain")
                            .build();

            ch.basicPublish(
                    "smoke.events", "smoke.ready",
                    true, props,
                    eventId.getBytes(StandardCharsets.UTF_8));

            ch.waitForConfirmsOrDie(10_000L);
            if (returned.get()) {
                throw new IllegalStateException("Unroutable smoke message");
            }

            // This verifies broker publish + routing only.
            // End-to-end tests require the consumer to receive, commit, and ACK per contract.
        }
    }

    private PublishRouteSmokeTest() {}
}
```

**Limitations:** Smoke exchange, binding, and queue must be pre-provisioned. This snippet omits runtime CA/truststore configuration, secret managers, outboxes, and consumer verification. It does not prove exactly-once, validate business events, or serve as a cluster-wide liveness check.

## 32. Drift Detection and Reconciliation Rules

Drift is any divergence between **reviewed desired state** and **actual RabbitMQ runtime state**.

| Drift Type | Example | Response |
| --- | --- | --- |
| Resource missing | Queue missing despite Git declaration | Alert; investigate reconcile/permissions |
| Immutable mismatch | Actual classic, desired quorum | **Block apply**; schedule migration |
| Mutable policy drift | TTL altered manually | Assess impact; reconcile per owner |
| Binding drift | Different routing key or missing target queue | Check mandatory returns; roll back route |
| Permission drift | User granted `.*` outside allowlist | Security incident/revoke per process |
| Secret drift | Broker rotated password while Pods keep old one | Coordinate rotation/restart; inspect logins |
| Node config drift | Node A uses different TLS CA from B | Staged rollout/restart check |
| Version drift | One node carries incompatible plugins | Halt upgrade; verify support matrix |
| Owner drift | Spring `RabbitAdmin` and Topology Operator both declare queue | Pick one reconciler; fix permissions/contract |

### Reconciliation Needs Clear Boundaries

A GitOps controller must not delete every RabbitMQ object absent from Git: temporary RPC reply queues, plugin-generated resources, or topology owned by another controller may legitimately exist.

Scope **reconciliation by vhost, resource labels, or naming conventions**; auto-reconcile only resources that controller truly owns. Flag out-of-scope resources in drift reports without deleting them.

## 33. What Pipelines Must Observe After Apply

| Layer | Signals | Question |
| --- | --- | --- |
| Broker process | Running nodes, listeners, memory/disk alarms | Did configs load cleanly? |
| Cluster | Membership, partitions, per-queue quorum | Did restarts break majority? |
| Topology | Vhosts/queue types/exchanges/bindings/policies | Do desired resources exist with exact semantics? |
| Security | Login failures, denied permissions, cert expiry | Do clients/Operator hold right access? |
| Publisher | Confirm ACK/NACK, returns, `IN_DOUBT` | Can messages publish and route? |
| Consumer | Registrations, ready/unacked, ACKs, redeliveries | Are messages consumed/processed cleanly? |
| Business | Committed IDs, p95/p99 age, idempotency hits | Are users impacted? |
| GitOps | Reconcile errors, CR status, drift | Was apply partial or stale? |
| Secret sync | Desired vs. observed secret versions, refresh age | Did new credentials reach the right Pods? |

Never substitute `kubectl apply --success` or `RabbitmqCluster READY=true` for all these checks. A broker can run cleanly while bindings are wrong; queues can be empty because messages are returned; consumers can ACK early and fail DB transactions.

### Read-Only CLI Queries

```bash
rabbitmqctl cluster_status
rabbitmq-diagnostics -q status
rabbitmq-diagnostics -q listeners
rabbitmq-diagnostics -q alarms

rabbitmqctl list_queues -p orders \
  name type durable messages_ready messages_unacknowledged consumers

rabbitmqctl list_exchanges -p orders name type durable
rabbitmqctl list_bindings -p orders \
  source_name destination_name destination_kind routing_key
rabbitmqctl list_policies -p orders
rabbitmqctl list_permissions -p orders
```

Exact fields depend on version. The CLI uses the Erlang cookie, not an AMQP password; CLI failure alone does not prove the data plane is down. Target the right node/vhost and protect outputs containing topology/identity details.

## 34. Key Alerts for Deployment Pipelines

Never fire alerts on "queue size > 0" during normal traffic. Production alerts should combine impact and sustained duration.

| Alert | Illustrative Condition | Action |
| --- | --- | --- |
| Topology resource absent | Critical queue/exchange missing post-reconcile | Inspect CR/operator/definitions |
| Immutable declaration mismatch | Actual queue type differs from desired | Halt rollout, schedule migration |
| Operator reconcile errors | CR failing for multiple minutes | Check secrets/RBAC/API |
| AMQP login failures | Spike following secret rotation | Check secret propagation/identities |
| TLS certificate nearing expiry | Remaining validity under policy | Execute overlap rotation plan |
| No consumers with backlog | `consumers=0 && ready>0` sustained | Check app rollout |
| Publisher returns | Critical events unroutable | Inspect bindings and queues |
| Publisher `IN_DOUBT` | Confirm timeouts/connection drops rising | Outbox replay + check quorum/network |
| Quorum queue reduced redundancy | Online members below target | Postpone node restarts |
| Critical queue missing majority | Too few members to commit | Recover replicas/network; never reset |
| DLQ age exceeds SLA | Failed/poison events unprocessed | Review retries, schemas, bounded replay |
| Secret sync stale | New secret version not loaded by workload | Check controller/version and restart policy |

### Missing Metrics Alerts

A Prometheus target showing `up=0` can indicate an exporter/network problem, not necessarily AMQP downtime. Monitor **telemetry availability** separately and rely on synthetic publish/consume checks for data-plane proof.

## 35. Rollback Has Three Separate Layers

| Layer | Rollback Path | Risks |
| --- | --- | --- |
| Node config | Revert `rabbitmq.conf`, rolling restart | Verify release/plugin compatibility |
| Mutable topology | Restore saved policies/bindings/permissions | Can affect in-flight messages/routing |
| Secrets | Fall back to still-valid old credential/CA or alternate identity | Lockout if old secret was already revoked |
| Immutable queue/migration | Cannot just re-import old file; follow migration/dual-read/cutover plan | Messages split across new and old queues |
| Application | Roll back Spring release/config | Manage event schema and consumer compatibility |
| RabbitMQ version | Follow upgrade/downgrade support matrix | Data stores/feature flags may block downgrades |

**Rollback is never "delete the new queue and recreate the old one."** If the new queue already holds confirmed messages, deleting it loses data. Keep both queues alive across the transition window and reconcile logical event IDs.

### Stop Gate Before Rolling Back

1. Verify you can revert to the prior config without breaking data/schemas.
2. Check current Ready/Unacked/DLQ counts and active consumer/producer state.
3. Record confirmed and committed event IDs.
4. Roll back **config**, **traffic**, or **app** deliberately—avoid changing everything at once and obscuring root cause.
5. If quorum is missing, **restore majority first** before migrating data.
6. Keep an incident timeline and re-verify data safety afterward.

## 36. Incident Runbook A — Definitions Applied, Yet Queue Has the Wrong Type

**Symptom:** PR requested a quorum queue, yet `rabbitmqctl list_queues -p orders name type` still shows classic or the app throws `PRECONDITION_FAILED`.

**Common causes:**

- Queue already existed as classic; merge import does not convert it.
- Spring `RabbitAdmin` declares the queue with conflicting x-arguments.
- Pipeline targeted the wrong cluster or vhost.
- Topology Operator CR rejected an immutable update.
- An outdated staging definitions file ran against production.
- Gateway/API import returned success while ignoring the immutable resource.

### Remediation

1. **Halt rollout**; stop scaling producers/consumers onto mismatched topology.
2. Verify target, actual queue type, and queue depth (ready/unacked).
3. Collect logs, reconcile conditions, and desired definitions.
4. Identify the active owner (Definitions/Operator/Spring) and stop conflicting controllers.
5. Plan a queue migration with data reconciliation.
6. Never run `rabbitmqctl delete_queue` or purge "so it can redeclare."
7. Execute the new-queue migration once approved with backups/rollback ready.
8. Verify publisher confirms, routing, DLQ, and business commits.
9. Update contracts and CI policy gates to catch it next time.

**Closure criteria:** queue types, bindings, and policies match; zero unexplained event IDs; business SLOs met.

## 37. Incident Runbook B — Secret Rotated, Yet Consumers Fail to Reconnect

**Symptom:** after secret rotation, Spring listeners hold stale connections or fail reconnects with `ACCESS_REFUSED`/`SSLHandshakeException`, and queue `ready` grows.

### Investigation

1. Compare secret version in the manager vs. observed version on Pods/controllers **without printing plaintext**.
2. Separate username/password auth failures from TLS CA/cert/hostname failures.
3. Check namespace/name/keys and RBAC on secret references.
4. Verify Topology Operator v1.20.0+ label/rotation rules if used.
5. Inspect management permissions/vhost and broker user state.
6. Check whether apps reloaded config or still hold an old `CachingConnectionFactory`.
7. Verify new Pods log in over AMQPS without disabling TLS verification.
8. Monitor consumer registrations, ACK rates, publisher confirms, and DLQ.

### Recovery

- If overlap broke because the old credential was revoked prematurely: restore a temporary legacy identity via incident procedures rather than granting broad admin rights.
- Fix secret references/controller sync, roll Pods incrementally, and watch unacked redeliveries.
- Never delete queued messages or switch to AMQP `autoAck`.
- Verify idempotency as consumers receive redelivered messages after reconnect.
- Revoke the old identity only after all clients migrate and ledgers reconcile.

## 38. Incident Runbook C — GitOps Prune Deleted a Queue

**Symptom:** merging a PR deleted a `Queue` CR; the RabbitMQ queue disappeared, and producers hit mandatory returns or publish elsewhere.

### Priorities

1. **Pause GitOps pruning/automation on the affected scope** per incident policy without blindly disabling unrelated systems.
2. Check CR deletion events, finalizers, `deletionPolicy`, and operator version.
3. Determine whether data remains in any replica/storage or was genuinely deleted; **never assume an "undelete" exists**.
4. Pause/redirect producer routing to stop publishing into black holes; keep logical events in the outbox.
5. Recreate queue/bindings from reviewed definitions—never claim messages are recovered merely from importing definitions.
6. Recover messages from DR/outbox/ledger where feasible using the exact same event IDs.
7. Reconcile consumer business commits and duplicates.
8. Prevent recurrence via approval gates, `retain` where appropriate, and scoped prune rules.
9. Preserve evidence and write the root-cause analysis.

**Never** declare restoration complete just because the queue name reappeared. A recreated queue **does not automatically regain old messages**.

## 39. Rolling Out Secrets/Definitions Across Multi-Cluster and DR

When production has independent Cluster A and Cluster B:

- Both clusters need **distinct Erlang cookies** and separate topology ownership/permissions.
- Producer/consumer secrets across sites can differ; never hardcode URI credentials inside Shovel/Federation definitions.
- Importing definitions recreates metadata only; it does not mirror A's messages onto B.
- Shovel `on-confirm` can duplicate messages if B confirms while A's source ACK is lost.
- Exchange/queue Federation has its own semantics and reconnect rules—not synchronous replication of all queues.
- Dual-publishing A/B can partially succeed; producers must keep the **same event ID** and reconcile outcomes.
- DR credentials and CA trust must support **site recovery**, not just happy-path credential rotations.
- When restoring definitions at another site, verify queue types, policies, vhosts, and client endpoints.
- Keep ownership, deletion policies, and IAM independent per site so one GitOps error never wipes both clusters.

### DR Exercise

```text
Assume Cluster A unavailable.
Bring up Cluster B with pinned software + storage + secrets.
Provision B topology from protected desired definitions.
Point canary producer/consumer to B.
Publish/confirm a new logical event.
Process and ACK idempotently.
Reconcile event IDs already committed on A/B with outbox/ledger.
Measure RPO and RTO.
```

Never claim RPO=0 simply because definitions were copied. Data retention, broker message stores, and business state require their own mechanisms.

## 40. Pipeline Test Matrix Before Production

| Test | Fault / Input | Expected Result |
| --- | --- | --- |
| JSON syntax | Truncated definitions or wrong field type | CI fails, nothing applied |
| Unsupported broker key | `rabbitmq.conf` uses invalid key | Staging config validation fails |
| Unresolved secret reference | Missing Secret name/key | Rollout halts with clear cause |
| Secret exposed in PR | Password hash/URI/private key committed | Secret scanner fails; rotate if exposed |
| Wrong environment | Staging artifact aimed at production | Identity/namespace/cluster guard blocks |
| Missing exchange binding | Queue exists, routing unmatched | Canary catches mandatory return; zero traffic promoted |
| Duplicate binding rule | Two paths to same queue | Never assume two deliveries per publish |
| Immutable queue type change | Classic → quorum same name | Semantic diff gate blocks; migration planned |
| Policy mismatch | TTL or DLX violates contract | Rejected/updated per review |
| Partial HTTP import | HTTP API fails mid-import | Postcondition check fails; recovered from diff |
| Concurrent reconcilers | Spring and Operator both declare queue | Ownership check fails |
| Queue CR deleted | Lab GitOps prune test | `deletionPolicy` honored; alerts and recovery triggered |
| Invalid rotated password | New Pods hit `ACCESS_REFUSED` | Canary fails; secret/identity rolled back |
| TLS CA migration | Client trusts only old CA | Staged overlap/handshake tested |
| Erlang cookie mismatch | Node fails to join cluster | Deployment halts; node not reset |
| One node restart | 3-replica quorum queue | Majority stays intact; zero unplanned data loss |
| Two replicas down | Quorum unavailable | Pipeline halts; no further restarts |
| Consumer crash before ACK | Redelivery occurs | Idempotent business effect |
| Consumer crash after DB commit | Duplicate delivery | Single business commit |
| Publisher confirm timeout | Network fault | Outbox `IN_DOUBT`, retried with same ID |
| Missing DLQ route | Poison message | Post-deploy retry/DLX test fails |
| Missing monitoring target | Prometheus scrape down | Telemetry alert fires without misclassifying data plane |
| Restore definitions only | Messages absent | DR test clearly separates metadata vs. messages |
| Successful release | Canary traffic and metrics normal | Promoted with recorded evidence and owner |

**Run destructive tests only in authorized labs/staging.** Never kill production brokers or delete production queues "to test the pipeline."

## 41. Hands-On Exercise: Promoting the Orders App from Lab to GitOps Staging

**Context:** RabbitMQ uses topic exchange `orders.events`, quorum queue `orders.created.q`, and a Spring Boot consumer. Build a deployment pipeline **containing zero plaintext secrets**.

### Part A — Classify Artifacts

1. List `rabbitmq.conf`, `advanced.config`, `enabled_plugins`.
2. List vhosts, exchanges, queues, bindings, policies, and runtime parameters.
3. List Erlang cookie, AMQP credentials, TLS keys, Management API identities.
4. Assign owners and change reviewers for each artifact.
5. Define queue type/retention and consumer ACK contracts.
6. Document which secrets rotate and their source of truth.

### Part B — Design Repository and Controls

1. Build the section 4 Git layout in a **personal exercise** with zero real secrets.
2. Author non-secret topology definitions or Queue/Exchange/Binding CRDs.
3. Write CI rules blocking queue type swaps, destructive deletes, and weak permissions.
4. Validate syntax, schemas, and reference consistency.
5. Add a secret-scanning checklist and store secret references only.
6. Pin RabbitMQ/Erlang/Operator/client versions.

### Part C — Bootstrap Staging

1. Provision storage/DNS/networking/secret references.
2. Stand up a three-node cluster in lab/staging across simulated/real failure domains.
3. Verify the Erlang cookie and TLS listener without printing secrets.
4. Verify node membership and quorum replicas.
5. Apply topology under **one owner**; if using definitions import, avoid conflicting Operator control planes.
6. Provision service-account permissions and run an AMQP connection check.
7. Verify all bindings, policies, and DLQ via message tests.

### Part D — CI/CD Change Scenarios

1. Add a new queue: post-deploy creates the right type; consumer test passes.
2. Change routing key: canary detects mandatory returns if misrouted.
3. Change TTL/DLX policy: verify expiration/DLQ per contract.
4. Change queue type under the same name: pipeline **blocks** without deleting the queue.
5. Delete a `Queue` CR: verify `deletionPolicy` and destructive approval gate.
6. Rotate password: secret controller updates, app reconnects, ACKs/confirms verified.
7. Rotate TLS CA with overlap; measure connection errors.
8. Simulate partial import and test the rollback plan.

### Part E — Data Safety and Recovery

1. Producer publishes stable event IDs with confirms/returns.
2. Consumer ACKs after transaction with idempotency.
3. Kill consumer after DB COMMIT before ACK; assert one business effect.
4. Stop one quorum node; confirm majority holds and avoid restarting remaining critical nodes.
5. Export definitions, confirm **zero message data**, and test recovery per separate DR plan.
6. Reconcile logical event IDs after every fault.
7. Inspect metrics, alerts, runbooks, and record recovery times.

### Part F — Acceptance Report

Suggested report table:

| Item | Required Submission |
| --- | --- |
| Source of truth | Repo revision + secret manager refs, zero secrets |
| Artifact inventory | Configs, definitions, identities, operator CRs |
| Validation | CI logs, syntax/semantics/security policies |
| Deploy order | Dependency graph, checkpoints, target cluster identity |
| Data safety | Confirm/return/ACK/idempotency tests |
| Secret lifecycle | Rotation drill, failed-login detection, rollback |
| Destructive protection | Queue prune/migration gates, `deletionPolicy` |
| Drift | Actual vs. desired topology/permissions |
| HA | Quorum membership before/after node restart |
| Recovery | Rollback/DR evidence, event ID reconciliation |
| Owner | Approvers, on-call contacts, escalation, and runbooks |

### Passing Criteria

The exercise passes when learners prove **broker config, definitions, and secrets follow separate ownership/lifecycles**, deployments are repeatable, queues holding data are protected, credentials never leak, conflicts/partial imports are handled cleanly, and producers/consumers prove business completion after rollout.

## 42. Concise Go-Live Checklist

### Before Deploy

- [ ] RabbitMQ/Erlang/Operator versions pinned and compatibility checked.
- [ ] SLO/RPO/RTO, failure model, queue types, retention, and owners approved.
- [ ] Non-secret configs peer-reviewed and syntax-validated.
- [ ] Definitions/CRDs passed semantic diffing; vhost/queue/exchange/binding refs valid.
- [ ] Destructive/immutable changes gated by data-owner approval (blocked by default).
- [ ] Zero passwords, certificate private keys, Erlang cookies, or exported user hashes in Git/public artifacts.
- [ ] Secret manager references, permissions, and TLS trust verified.
- [ ] Exactly one reconciler owns each resource.
- [ ] Broker startup dependencies and default user/bootstrap plans clear.
- [ ] Storage/PVCs, node names, Erlang cookie, and quorum placement verified.

### During Deploy

- [ ] Cluster/quorum healthy prior to topology changes or rolling node restarts.
- [ ] Secrets provisioned before dependent services start.
- [ ] Definitions apply includes checkpoints and postcondition checks.
- [ ] Never restart quorum-holding nodes simultaneously.
- [ ] Operator CRs protected from out-of-scope pruning.
- [ ] Never paste plaintext secrets into logs/terminals.
- [ ] Canary publish/confirm/mandatory return and consume/ACK tests pass.
- [ ] Connection errors, consumer registrations, DLQ, and backlog monitored.

### After Deploy

- [ ] Actual topology, policies, queue types/replicas/permissions match desired state.
- [ ] Spring app rollouts carry valid credentials and CA trust.
- [ ] Zero confirmed event IDs left unreconciled.
- [ ] Business p95/p99 latency and DLQ/retries meet SLOs.
- [ ] Secret versions/expirations and config revisions audited without exposing values.
- [ ] Runbooks, quorum alerts, backups, and DR have active on-call owners.
- [ ] Rollback/migration instructions updated with collected evidence.
- [ ] Change summary records drift, approvals, and any outstanding issues.

## 43. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Putting everything into one `rabbitmq.conf` | Mixes node config, topology, and secrets | Split into three artifact streams |
| Committing base64 Secrets to Git | Exposes passwords/tokens | Secret manager + refs, scan and rotate |
| Putting Erlang cookie in Spring config | Blurs trust boundaries | Cookie is for nodes/CLI only |
| Merging app users and admin users | Over-privileged runtime apps | Least-privilege identities |
| Putting passworded AMQP URIs in public Shovel definitions | Exposes both clusters | Protected runtime secret configs |
| Believing `rabbitmqctl import_definitions` restores messages | Zero message data restored | Separate DR/outbox/ledger |
| Thinking import deletes objects missing from JSON | Drift remains | Explicit reconciliation scope |
| Thinking import converts queue types | Classic stays classic | New migration with reconciliation |
| Boot-time importing huge files on every node | Duplicate startup/reconcile work | Single post-boot import |
| Ignoring partial HTTP API import errors | Cluster left half-applied | Preflight diff + postconditions |
| Having Spring `RabbitAdmin` and Topology Operator both declare | Conflicts/loops/permission errors | Single owner |
| Auto-pruning `Queue` CRs | Deletes queues and messages | Deletion policy + approval gate |
| Treating `retain` as a full solution | Orphaned queues/drift accumulate | Explicit decommission workflow |
| Skipping Topology Operator v1.20+ secret label | Admission/reconciliation fails | Label secrets per version |
| Editing generated secrets to rotate users | RabbitMQ user may stay unchanged | Rotate at the managing source |
| Assuming secret arriving on Pod means reloaded | Login fails on reconnect | Rotation + rollout tests |
| Rotating CA/cert together without overlap | TLS outage | Staged trust overlap |
| Restarting whole cluster on config change | Loses quorum and availability | Quorum-safe rolling checkpoints |
| Granting `configure` widely to bypass binding errors | Security exposure | Dedicated provisioner identity |
| Reusing passwords across dev and prod | Widens compromise blast radius | Per-env secrets/identities |
| Checking only HTTP API status codes | May miss ignored immutable/partial imports | Read back actual topology |
| Checking only `queue ready=0` | Ignores unacked, DLQ, and business state | Event ledger reconciliation |
| Setting `autoAck=true` during migration to drain fast | Can lose messages | ACK after commit |
| Retrying timeouts with a fresh event ID | Duplicate business effects | Stable event ID + idempotency |
| No policy gate on TTL/overflow | Messages expire/drop unexpectedly | Data contract review |
| Logging full exported definitions | Leaks password hashes | Secure artifacts/sanitization |
| Upgrading RabbitMQ versions without testing configs/CRDs | Incompatible settings/plugins | Pinned matrix + staging |
| Treating Cluster Operator and Topology Operator as one | Confused ownership | Separate broker vs. topology |

## 44. Self-Check Questions

1. Why must `rabbitmq.conf`, definitions, and secrets deploy as three separate artifact groups?
2. Which node configuration changes usually require a restart to take effect?
3. Can a policy change a queue's type? Why?
4. Do definitions JSON files store queued message bodies or only metadata?
5. During boot-time import on an uninitialized node, are `guest` and `/` created automatically?
6. Why can boot-time importing definitions on every node cause redundant work?
7. What does `definitions.skip_if_unchanged` help with, and what does it not solve?
8. How do boot-time import and HTTP API import differ on overwrites/mutations?
9. What happens when an HTTP API import fails partway through?
10. Why doesn't "import succeeded" prove a queue has the right type?
11. Does changing `x-queue-type` in definitions convert a classic queue to quorum?
12. How does regular policy precedence behave when clients hardcode `x-arguments`?
13. What problem do operator policies solve, and what limits do they have?
14. Why are `password_hash` entries in definitions still sensitive?
15. Do Java AMQP clients use the Erlang cookie?
16. Why should multiple independent clusters never share one Erlang cookie?
17. When a secret manager rotates a password, does Spring `CachingConnectionFactory` automatically update existing connections?
18. How does dual-identity A/B versioning make password rotation safer?
19. Why does CA trust need overlap when rotating server certificates?
20. Why doesn't AMQPS automatically enable TLS for Erlang distribution?
21. How do the roles of RabbitMQ Cluster Operator and Messaging Topology Operator differ?
22. Starting in Topology Operator v1.20+, which label must referenced Secrets carry?
23. When a `User` CR uses `importCredentialsSecret` with a new secret, how does operator version affect auto-rotation?
24. Why might editing a generated password Secret fail to update the RabbitMQ user?
25. What does `deletionPolicy: retain` on a `Queue` CR protect, and what risk remains?
26. Why should GitOps pruning never blindly delete every RabbitMQ resource absent from Git?
27. What does "one owner per resource" mean?
28. How does CI semantic diffing differ from JSON syntax validation?
29. When is data-owner approval required prior to deployment?
30. What is the purpose of the ordering secrets → broker → topology → clients?
31. When a config change forces a node restart, which quorum checks must pass?
32. Does a publisher confirm ACK prove routing hit the right queue?
33. Why are mandatory returns needed after binding changes?
34. Does a publisher confirm timeout mean the event was definitely lost?
35. Why must consumers remain idempotent across rotations and rollbacks?
36. Can "rolling back definitions" restore deleted messages?
37. Why isn't `kubectl apply configured` sufficient as a go-live gate?
38. Should queue-type drift be handled via re-import or migration?
39. If an AMQP user is revoked too early during a rolling deploy, what recovery step is safest?
40. When GitOps deletes a queue, how do you prove business events were recovered?
41. If a DR site is rebuilt purely from definitions, what data is still missing?
42. Which runbooks are needed before automating secret rotation?

## 45. Key Takeaways

**Deploying RabbitMQ properly requires separating three streams:** `rabbitmq.conf` governs **node runtime**; definitions/Topology Operator govern **metadata and topology**; the secret manager governs **credentials and private keys**. Each has distinct owners, restart/reconciliation semantics, permissions, and rollbacks. Never treat Git as a plaintext secret store or definitions import as a "cluster reset" button.

Definitions imports generally **merge** rather than deleting leftover objects or mutating immutable queue attributes. HTTP imports can **partially apply**, while boot-time imports across all nodes duplicate work. On Kubernetes, **Cluster Operator** owns the broker, **Topology Operator** owns topology, and deleting CRs can delete real RabbitMQ resources: verify `deletionPolicy`, version constraints, and ownership before enabling GitOps pruning.

A safe pipeline runs **preflight schema/semantic/security checks → secret injection → cluster/quorum verification → topology provisioning → Java/Spring canary confirms/returns/ACK → business reconciliation → progressive rollout**. Secret rotation needs overlap and reconnect testing; node config changes need quorum-safe rolling updates; queue-type changes need real migrations and cannot roll back via JSON import.

**The final bar is not "green CI" or "queue exists," but accurate broker/topology state, zero leaked secrets, confirmed publishes, consumer ACKs after business commit, zero unexplained logical event IDs, and verified business SLOs.**

## Official References

- [RabbitMQ — Configuration](https://www.rabbitmq.com/docs/configure)
- [RabbitMQ — Schema Definition Export and Import](https://www.rabbitmq.com/docs/definitions)
- [RabbitMQ — HTTP API Reference: Definitions](https://www.rabbitmq.com/docs/http-api-reference)
- [RabbitMQ — rabbitmqadmin v2](https://www.rabbitmq.com/docs/management-cli)
- [RabbitMQ — Policies and Operator Policies](https://www.rabbitmq.com/docs/policies)
- [RabbitMQ — Queues and Optional Arguments](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Authentication and Authorization](https://www.rabbitmq.com/docs/access-control)
- [RabbitMQ — Credentials and Passwords](https://www.rabbitmq.com/docs/passwords)
- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl)
- [RabbitMQ — Clustering](https://www.rabbitmq.com/docs/clustering)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Production Deployment Guidelines](https://www.rabbitmq.com/docs/production-checklist)
- [RabbitMQ — RabbitMQ Cluster Operator](https://www.rabbitmq.com/kubernetes/operator/using-operator)
- [RabbitMQ — Messaging Topology Operator](https://www.rabbitmq.com/kubernetes/operator/using-topology-operator)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Reliability](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Backup and Restore](https://www.rabbitmq.com/docs/backup)
- [RabbitMQ — Upgrading](https://www.rabbitmq.com/docs/upgrade)
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/)
- [Spring Boot — AMQP RabbitMQ](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
