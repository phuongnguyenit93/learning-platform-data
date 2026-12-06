# Recovery Drills, Secret Rotation, and Periodic Access Reviews in RabbitMQ

## 1. Opening scenario: one small change can trigger a major incident

This lesson belongs to the **Operations and Upgrades** chapter of module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**. The module covers building asynchronous messaging systems with RabbitMQ—mastering exchanges, queues, bindings, routing, and Java/Spring AMQP messaging—while practicing publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and cluster operations.

Suppose an order-processing system runs on three RabbitMQ nodes:

- Producer `orders-api` publishes events to exchange `shop.orders.events`.
- Quorum queue `shop.orders.work` has three members A/B/C; a Spring Boot consumer ACKs after DB commits.
- DLQ `shop.orders.dlq` retains events needing triage.
- An external integration uses Dynamic Shovel to forward audit events to a broker in another region.
- The cluster uses AMQPS/TLS, dedicated service accounts, and passwords stored in a secret manager/Kubernetes Secrets.
- On DR drill day, ops discovers the saved `definitions.json` holds zero message payloads.
- That same day, broker certificates near expiration; a legacy service user holds `configure=.*` across the entire vhost while apps retain long-lived connections.

Three seemingly separate activities—**recovery drills**, **secret rotation**, and **access reviews**—actually sit on the exact same risk-control pipeline:

1. Recovery requires admin/backup privileges and valid credentials to rebuild services.
2. Credential rotation closes connections, leaves publisher confirms `UNKNOWN`, and triggers consumer redeliveries.
3. Permission revocation immediately breaks producers or consumers on failover if ACLs were never properly scoped.
4. Checking only Pod Ready or definitions import success misses unrecovered events, stranded DLQ items, and overly broad privileges.

**Operational goal:** prove **business-level recoverability**, **rotate secrets without losing data**, and know **who has access to what on every vhost** at all times.

### 1.1. Learning outcomes

After this lesson, you will be able to:

1. Distinguish HA failover, definitions-only restore, cold data backups, outbox replay, and full cluster DR.
2. Design drills with explicit hypotheses, scope, stop conditions, evidence, owners, RPO/RTO, and postmortems.
3. Verify Khepri metadata, quorum/stream majorities, classic queue placement, and node-identity-matched backups.
4. Build rotation plans for **RabbitMQ internal user passwords**, blue-green service accounts, OAuth/LDAP tokens, TLS server/client certificates, and CAs.
5. Understand why changing passwords or permissions may not immediately cut open AMQP connections, and revoke/close sessions safely per runbook.
6. Apply `ssl:clear_pem_cache()` and differentiate certificate reloads, CA trust rollovers, and Erlang cookie rotation.
7. Interpret per-**vhost** `configure/write/read` regexes, topic permissions, and management user tags.
8. Generate baseline/diff audits via CLI/definitions exports without exposing password hashes or Shovel/Federation URIs.
9. Protect Spring Boot/Java publisher confirms and consumer ACKs/idempotency throughout rotations and DR.
10. Maintain test matrices, dashboards, and periodic audit checklists.

> **Version scope:** Based on RabbitMQ **4.3+/4.4** and Spring AMQP/Boot for **AMQP 0-9-1**. Since RabbitMQ 4.3, Khepri is the sole metadata store; handle Erlang cookies, Kubernetes Operator, and OAuth/LDAP per your exact release and deployment method. Never run `reset` or delete PVCs to "practice" in production.

## 2. Three operational loops and where they intersect

```mermaid
flowchart LR
    A["DR & recovery drill"] --> D["Evidence: RPO/RTO, confirms, business IDs"]
    B["Secret/cert rotation"] --> E["Evidence: new auth works, old sessions revoked"]
    C["Least-privilege review"] --> F["Evidence: expected access, denied unwanted access"]
    D --> G["Release / incident readiness"]
    E --> G
    F --> G
    G --> H["Action items, audit logs, runbook improvements"]
    H --> A
    H --> B
    H --> C
```

All three loops share **identical data criteria**: zero unintended loss of required events, zero double-applied side effects, least privilege enforced, and full change traceability.

| Loop | Typical cadence | Action | Required output evidence |
| --- | --- | --- | --- |
| Recovery drill | Scheduled + post-major topology/upgrade | Recover node/cluster, replay | RPA/RTA, event IDs, queue health |
| Routine secret rotation | Policy schedule + pre-expiry | Cut over new credentials/certs, drop old | New connections succeed, old identities revoked |
| Emergency rotation | Immediate upon suspected leak | Isolate, revoke, rotate, investigate | Incident timeline, zero unauthorized access |
| Access review | Periodic + owner/role changes | Inventory, sign-off, narrow/revoke rights | ACL diffs, approvals, negative tests |
| Restore-after-change | After secret/ACL updates | Test backup restore with updated secrets | Restore passes without relying on revoked secrets |

**Cadence note:** Example internal schedules like monthly canary drills, quarterly full restore drills, and quarterly ACL audits are **illustrative governance policies**, not fixed RabbitMQ rules. Emergency rotations trigger immediately upon suspected compromise regardless of calendar.

## 3. Four failure classes to separate before attempting recovery

### 3.1. Traffic interruption does not automatically equal data loss

| Failure | What remains intact | Recovery path |
| --- | --- | --- |
| One node crashes; quorum still 2/3 | Quorum queues retain majority; producers reconnect | Failover/rejoin preserving PVC/nodename |
| Quorum queue loses 2/3 members | Khepri cluster may stay healthy while queue goes unavailable | Recover original queue members |
| Classic queue owner loses disk | Cluster retains queue definition; payloads may be lost | DR/backup/event replay |
| Invalid TLS/AMQP credential | Queues and cluster data intact | Fix client trust/identity; avoid broker restarts |
| Disk/memory alarms | Broker applies intentional backpressure | Address disk/backlog/ingress capacity |
| Accidental queue delete or purge | Replicas propagate logical deletion | Independent backup + journal replay |
| Total cluster/site loss | Only offsite backup/standby/journal remains | Full DR with measured RPO/RTO |
| Consumer DB outage | Ready/Unacked climbs while broker runs | Fix DB/backoff/prefetch; never wipe broker |
| Legacy secret leaked | Apps stay online while unauthorized access persists | Revoke identity/close sessions + forensics |

Never treat `readinessProbe` or `rabbitmq-diagnostics ping` as proof that queues and business flows work—health probes cover only one narrow layer.

### 3.2. RabbitMQ separates metadata from message data

- **Definitions JSON** holds vhosts, users (under internal auth), permissions, exchanges, queues, bindings, policies, and runtime parameters—**not payloads, backlog, or stream logs**.
- RabbitMQ data directories organize `msg_stores` (classic), `quorum` (quorum queues), and `stream` (append-only stream logs).
- RabbitMQ **4.3+ Khepri** replicates cluster metadata over Raft, **not** all queue payloads.
- Quorum queues/streams maintain independent replica groups and leaders; metadata majority **does not guarantee** every queue/stream has majority.
- Official cold message backups require stopping nodes (or coordinated cluster stops for replicated queues), and raw disk restores require the **exact same node name**.
- Importing definitions into an empty cluster recreates empty queues/exchanges/policies **without historical messages**.

### 3.3. Metrics every drill must capture

- **RPO:** maximum acceptable business event loss/gap or replay window.
- **RTO:** elapsed time from incident onset until business messaging SLO recovers.
- **RPA/RTA:** actual recovery point and time measured during the drill.
- **Publish outcome:** confirmed, nacked, returned/unroutable, or UNKNOWN across disconnects.
- **Consumer outcome:** delivered, ACKed, redelivered, idempotently skipped, dead-lettered.
- **Data reconciliation:** variance across source event journal, broker queue state, consumer inbox, and DB commits.

Never accept "recovery done because all Pods are Ready" without verified event processing/replay evidence.

## 4. Asset inventory: know what you are protecting

### 4.1. Reference asset table

| Asset | Example | Owner / store | Needed for DR/rotation |
| --- | --- | --- | --- |
| RabbitMQ cluster | `rabbitmq-orders-prod` | Platform SRE | Nodes, versions, AZs, disk/PVC mappings |
| Metadata | Khepri, vhosts, policies | Platform/IaC | Export/import, quorum majority |
| Quorum queue | `orders.work` | Order team | Members, majority, delivery-limit/DLX |
| Classic queue | `emails.fast` | Notification team | Owner node, non-replicated trade-offs |
| Stream | `audit.events` | Audit team | Retention, offsets, replica topology |
| Producer identity | `orders-publisher-v1` | Order API | Write ACL, secret location |
| Consumer identity | `orders-consumer-v1` | Order worker | Read ACL, ACK/idempotency |
| Admin identity | `platform-rabbit-admin` | SRE IAM | Approval workflow, IdP MFA |
| Monitoring identity | `rabbit-observer` | Observability | Monitoring UI/API tag, read-only scope |
| Shovel/Federation link | `region-b-mirror` | Integration | Source/dest URI secrets, TLS trust |
| Broker TLS cert | SANs for broker hosts | PKI/Operator | Expiry, CA trust, reload path |
| Client mTLS cert | CN/SAN mapping | App owner/PKI | `EXTERNAL` auth, validity, trust |
| Erlang cookie | Cluster distribution secret | Platform | Uniform across all nodes, disk RBAC |
| Kubernetes Secret | `orders-amqp-credentials` | Secret Manager/Operator | Key mapping, mounted volume vs. env var |
| Backup set | Definitions + cold data/journal | Backup team | Encryption, checksums, exact nodenames |
| App DB/outbox/inbox | Order SQL DB | App team | Event IDs, transaction state, replay |

**Assets external to RabbitMQ** (IdP secrets, DB backups, DNS, CAs, client truststores) require dedicated owners. Restoring the broker alone does not restore business workflows if external dependencies fail.

### 4.2. Secret classes and blast radius

| Secret | Purpose | Rotatable independently? | Impact if mishandled |
| --- | --- | --- | --- |
| Internal RabbitMQ password | AMQP/Management login | Yes, yet clients must sync updates | Auth errors, confirm UNKNOWNs |
| OAuth access token | OAuth 2 / external auth login | Driven by IdP/issuer | 401/403 token rejections |
| LDAP bind credentials | External auth backend | Driven by IAM backend | Authentication outage |
| Broker server cert/key | TLS server identity | Reloadable via PEM cache | Fresh TLS handshakes fail |
| Client cert/key | mTLS / `EXTERNAL` identity | Coordinate broker trust + clients | Rejected handshakes or wrong usernames |
| CA trust bundle | Chain/issuer trust | Needs overlap window | Mutual TLS trust breaks across peers |
| Erlang cookie | Inter-node/CLI Erlang auth | **Never** treat like an app password | Cluster/CLI disconnects on mismatch |
| Shovel/Federation URI creds | Cross-broker links | Coordinate source and destination | Broken bridges, duplicates/gaps |
| TLS private key passphrase | Decrypts key file | Depends on reload/restart path | Broker fails opening TLS listener |
| Definitions JSON backups | May contain password hashes & URIs | Live rotation does not scrub old backups | Leaked older files still expose secrets |

**Keep separate:** changing an application password never touches the Erlang cookie. Never run a naive "rotate everything" script that mutates both.

## 5. Scheduling controlled GameDays

### 5.1. An auditable GameDay ticket

Minimum sections:

1. **Testable objective:** e.g., survive losing one node on a quorum queue with zero loss of confirmed events.
2. **Hypothesis:** three-node 2/3 majority plus idempotent consumers maintain business throughput.
3. **Fault level:** node/Pod, disk/PVC, full cluster, credentials, TLS, or routing.
4. **Environment:** isolated test cluster; never use PII payloads.
5. **Owners:** incident commander, RabbitMQ operator, app owner, security/IAM, observer.
6. **Change window & approvals:** explicit authority to stop nodes, alter ACLs/secrets, or import definitions.
7. **Baseline:** releases, node list, replica members, queues, connections, Ready/Unacked, confirm/ACK rates, DLQ, alarms.
8. **Preconditions:** healthy majority, valid backups, outbox/inbox active, `eventId` tracing.
9. **Fault injection & stop conditions:** strict blast-radius cap and abort triggers.
10. **Recovery procedure:** release-matched runbook; no ad-hoc resets.
11. **Evidence:** timestamped logs, metrics, `eventId` reconciliations, positive/negative auth tests.
12. **Pass/Fail:** RPA/RTA, business SLO, duplicate prevention, credential revocation proof.
13. **Cleanup:** remove temporary test accounts/ACLs and clean lab-only resources.
14. **Postmortem/actions:** owners, due dates, regression tests, next drill date.

### 5.2. Layers to measure in every GameDay

```mermaid
flowchart LR
   A["Ingress: API/DB/outbox"] --> B["Publisher: confirms/returns"]
   B --> C["RabbitMQ: exchange/routing"]
   C --> D["Queue: quorum members/Ready/Unacked"]
   D --> E["Consumer: delivery/ACK/retry"]
   E --> F["Business DB/inbox"]
   G["Secrets + TLS + ACL"] -.-> B
   G -.-> E
   H["Backup/Restore + Journal"] -.-> C
   H -.-> F
```

Confirm ACKs do not prove consumer DB commits. Consumer ACKs do not reveal stuck outboxes or `NO_ROUTE` returns. Successful TLS handshakes do not guarantee proper `write`/`read` permissions.

### 5.3. Unbreakable stop conditions

- Risk of losing quorum queue or Khepri metadata majority.
- Lab actions touching production endpoints or production credentials.
- Disk pressure, memory alarms, or connection storms exceeding approved budgets.
- Spiking publisher nacks/UNKNOWNs without an intact replay source.
- Risk of triggering real external side effects (charging cards, emailing customers, mutating prod DBs).
- Loss of `eventId` traceability, logs, or audit evidence.
- Unavailability of an owner empowered to restore the lab cleanly.

**Strictly forbidden:** practicing via `rabbitmqctl reset`, deleting PVCs, purging production queues, or simultaneously killing two members of a three-node quorum queue merely to see what happens.

## 6. Four drill tiers: progress from light to full DR

| Tier | Exercise | Key takeaway | Mandatory evidence |
| --- | --- | --- | --- |
| 1 — Client reconnect | Drop AMQP network, rotate test identity | Recovery behavior, confirm UNKNOWNs, redeliveries | Publisher/consumer telemetry |
| 2 — Node failover | Stop one node of a three-member quorum | Leader election, N-1 capacity headroom | Raft status, event IDs |
| 3 — Topology rebuild | Import definitions onto an empty cluster | Schema backup differs from message backup | Queue counts=0, replay source |
| 4 — Full DR | Lose entire test cluster; cold restore or replay | Real RPO/RTO and business reconciliation | Point-in-time proof, outbox/inbox audit |

**Also test "irrecoverable gap" paths:** when outbox retention expires or only JSON exists, document the gap honestly instead of pretending RPO=0.

## 7. Runbook GameDay A — Losing one RabbitMQ node under traffic

### 7.1. Baseline and preflight

```bash
# Read-only: run with platform permissions against the test cluster.
rabbitmq-diagnostics cluster_status
rabbitmq-diagnostics check_if_node_is_quorum_critical

# Inspect specific in-scope queues/streams:
rabbitmq-queues quorum_status -p /shop orders.work
rabbitmq-streams stream_status -p /shop audit.events

# Count Ready/Unacked per queue:
rabbitmqctl list_queues -p /shop \
  name type messages_ready messages_unacknowledged consumers
```

Record active members, queue leader placement, confirm p95, and queue depth. On a three-member group, if one node is down, **never stop a second node**.

### 7.2. Execution in test cluster

1. Start a persistent producer with publisher confirms emitting distinct `eventId` values.
2. Run a consumer ACKing **after DB commit** with unique `eventId` inbox deduplication.
3. Cleanly stop one preflight-approved test node (never production).
4. Observe quorum leader re-election, client reconnects, and latency spikes.
5. Classify publisher confirms: ACK, NACK, returned, and UNKNOWN.
6. Log consumer redeliveries/duplicates and confirm zero double DB side effects.
7. Restart the node with its **exact original volume and nodename** and await follower catch-up.
8. Verify all critical queues/streams, Khepri metadata, alarms, and N-1 capacity.
9. Measure RTA/RPA against the event journal rather than Pod Ready alone.
10. Abort fault injection and switch to recovery if majority ever breaks.

### 7.3. Queue-type behavior differences

- **Quorum queues:** Raft replication preserves availability with majority; confirms, retries, and dedup remain application responsibilities.
- **Classic queues:** payloads live on a single owner node; losing that node makes the queue unavailable with no peer replicas.
- **Streams:** segment/partition groups manage independent leaders, offset tracking, and retention; test topology-aware clients and replay windows.

## 8. Runbook GameDay B — Only definitions and event journal survive

### 8.1. What this proves

Definitions rebuild **topology**, not thousands of Ready, Unacked, DLQ, or stream messages. Without cold disk backups, replay requires a durable event source.

### 8.2. Lab sequence

```bash
# TEST source cluster:
rabbitmqctl export_definitions /secure/lab/source-definitions.json

# Fresh TEST target cluster with zero message data:
rabbitmqctl import_definitions /secure/lab/source-definitions.json

# Read-only target check:
rabbitmqctl list_queues -p /shop \
  name type messages_ready messages_unacknowledged consumers
```

1. Publish E-01…E-100 while preserving the source event journal.
2. Export definitions, record checksum, review/scrub users and runtime URI credentials.
3. Stand up an isolated target cluster with matching plugins, CA trust, and separate service accounts.
4. Import definitions and inspect queues, exchanges, bindings, and policies.
5. Verify target queues hold **none of E-01…E-100** despite identical queue names.
6. Replay selectively by `eventId`/journal and consumer inbox checkpoints.
7. Confirm producers track confirms and `mandatory` returns without marking UNKNOWN as delivered.
8. Deduplicate in consumer/DB and ACK post-commit.
9. Record RPA/RTA, replay counts, DLQ counts, skipped duplicates, and any data gaps.
10. Never label `definitions.json` a "complete RabbitMQ message backup."

## 9. Runbook GameDay C — Cold data restore and node identity limits

### 9.1. When needed

Used when recovering raw broker messages or stream segments directly from storage rather than replaying a business journal. RabbitMQ requires **stopping nodes before backing up message stores** (with coordinated cluster stops for replicated queues) and requires **exact nodenames** on disk restore.

### 9.2. Steps

1. Use an isolated test cluster matching RabbitMQ and Erlang versions.
2. Record **exact nodenames** and data-directory/PVC mappings per node.
3. Quiesce producer/consumer traffic and record event IDs and DB checkpoints.
4. Stop nodes via supported stop/backup procedures and confirm disk writes cease.
5. Copy full node data directories into an immutable backup set with checksums.
6. Restore onto an environment bearing the **exact same nodenames** and compatible versions without altering Raft identities.
7. Start enough nodes in coordination for Khepri majority and queue/stream majorities to recover.
8. Check classic queue owners, quorum leaders/members, and stream logs/offsets.
9. Reconcile event IDs against the business journal/DB—restored snapshots can resurface previously committed events.
10. Declare `DR_RESTORED` only after reconciliation and business SLOs pass.

**Never** grab live PVC snapshots and call them RabbitMQ application-consistent backups; a zero exit code from `tar`/`rsync` does not prove consistent Raft checkpoints.

## 10. Runbook GameDay D — Mismatched permissions and expired certificates

### 10.1. Combined fault scenario

- Legacy producer keeps publishing with an old password over an already-open TCP connection;
- Rotated producer authenticates with the new secret yet lacks `write` permission on the target exchange;
- Broker TLS certificate rotates on disk without clearing the PEM cache;
- Consumers keep an older truststore missing the new CA;
- TCP Pod readiness still reports green;
- Queue Ready grows while cluster health dashboards look calm.

### 10.2. Signals to check

```text
TLS:
  connection handshake fails / unknown CA / hostname SAN mismatch

AMQP authN:
  ACCESS_REFUSED during login, user disabled/deleted

AMQP authZ:
  ACCESS_REFUSED / NOT_ALLOWED when publish/consume/declare

RabbitMQ broker:
  listener 5671 accepts TCP, cluster healthy

Application:
  publisher confirm UNKNOWN on disconnect,
  consumer requeue/redelivery after reconnect,
  business success counter stalls
```

### 10.3. Test sequence

1. Confirm baseline valid TLS and working authN/authZ.
2. Create a versioned user/secret with **narrow** vhost permissions.
3. Canary one producer/consumer on the new identity using both positive and negative tests.
4. Replace broker cert/key or CA in the lab and trigger proper reloads on every node.
5. Force safe client reconnects to test fresh TLS handshakes.
6. Revoke old user/certs per runbook and prove old sessions close and old credentials fail login.
7. Capture confirms/returns, redeliveries, outbox backlog, and DB idempotency metrics.
8. Summarize blast radius and rotation sequencing lessons learned.

### 10.4. Pass criteria

- Clients validate target server certificate CA and SANs cleanly.
- New client identities authenticate yet stay restricted to scoped resources.
- Old identities **cannot** open new connections or keep stale sessions alive.
- Zero lost or double-applied event IDs across cutover.
- Documented rollback path that never reverts to compromised secrets.

## 11. Classifying rotations: no single command rotates every secret

### 11.1. Four secret classes

| Class | Examples | Requirements for clean rotation |
| --- | --- | --- |
| **Application credential** | Internal user password, external OAuth token | Valid new credentials, clean client reconnect, old sessions revoked |
| **Transport identity** | TLS server cert, client mTLS cert/private key | Valid CA/SAN/EKU, trust overlap, PEM cache refreshed |
| **Cluster control-plane** | Erlang cookie, peer identity | Uniform shared secret across all nodes and CLIs; Khepri quorum preserved |
| **Integration secret** | Dynamic Shovel/Federation URI, remote broker auth | Both source/dest links and services synced without duplicates or drops |

**Never** update a Kubernetes Secret alone and assume producers, consumers, RabbitMQ nodes, and Shovel bridges picked it up immediately. Some components read env vars **only at process boot**, mounted volumes lag propagation, and Erlang caches TLS PEM files in memory.

### 11.2. Before, during, and after rotation

**Before:**

1. Inventory owner, identity, vhost, scope, storage location, and expiry.
2. Verify cluster/quorum/queue/stream health, Ready/Unacked, and publisher confirms.
3. Capture protected definitions/backup snapshots.
4. Map every dependent client: Spring apps, monitoring, CLI hosts, Shovel, Federation, plugins.
5. Verify whether old and new credentials/CAs/roles can **coexist during overlap**.
6. Define safe rollback credentials (unless compromised).
7. Confirm metrics/event-ID reconciliation and on-call coverage.

**During:**

8. Provision new secret/cert per policy without logging plaintext in Git or CI.
9. Canary one consumer/producer or one broker listener/node.
10. Roll out across apps in batches while watching auth failures, reconnects, confirm UNKNOWNs, and redeliveries.
11. Revoke old identities/credentials/CAs only after verifying active new connections.
12. Hunt down lingering sessions, stale pods, sidecars, and long-lived Java pools.

**After:**

13. Negative test: confirm old credential fails login and holds zero open sessions.
14. Positive test: confirm new credential operates strictly within authorized scope.
15. Verify event IDs, DB commits, DLQ/outbox state, and baseline alerts.
16. Update secret inventory, next rotation date, backup escrow, and incident notes.
17. Revoke temporary elevated accounts granted for the change window.

### 11.3. Distinguish "secret stored" from "rotation complete"

```mermaid
flowchart LR
    A["Generate new secret"] --> B["Secret manager / Kubernetes update"]
    B --> C["Runtime picks up new secret"]
    C --> D["Client opens NEW AMQP/TLS connection"]
    D --> E["AuthN + AuthZ pass / broker accepts"]
    E --> F["Old sessions/credentials revoked"]
    F --> G["Publish confirms + consumer ACKs + business SLO pass"]
```

Stopping at A/B does not finish rotation. Passing D/E while failing F leaves old leaked sessions open. Passing F while breaking G means rotation disrupted business delivery.

## 12. In-place internal rotation: changing the password of an existing RabbitMQ user

### 12.1. When to rotate password in place?

When keeping the username `orders.publisher` unchanged without altering ACLs or ownership. RabbitMQ's internal auth backend stores users and password hashes in its metadata store.

RabbitMQ documentation outlines:

- Change passwords via `rabbitmqctl change_password` or HTTP `PUT /api/users/{user}`;
- Close existing connections (e.g., user-scoped connections) to force re-authentication;
- Ensure applications reload new credentials and reconnect cleanly.

**Crucial detail:** changing a password **does not disconnect** already-authenticated AMQP connections. Legacy connections keep publishing/consuming until closed or reconnected, depending on lifetime and cached grants—coordinate updates across the entire client fleet.

### 12.2. In-place runbook template

**Preflight** (read-only):

```bash
rabbitmqctl list_users
rabbitmqctl list_user_permissions orders.publisher

# Inspect open connections per authenticated user:
rabbitmqctl list_connections name user state vhost
```

**Steps:**

1. Generate a compliant password via your secret manager.
2. Store it in the secret backend without printing plaintext into logs or tickets.
3. Schedule a controlled reconnect window for publishers and consumers.
4. Update the internal user password via approved admin API/CLI using mechanisms that avoid shell history and `argv` exposure.
5. Propagate credentials to apps and roll/reconnect safely per app contract.
6. Verify authentication on **new connections**, confirm/return callbacks, and consumer recovery.
7. Close lingering sessions running on old credentials once new instances are ready.
8. Negative test the old password and verify zero instances retain it.
9. Log auth metrics, reconnect duration, confirm UNKNOWNs, redeliveries, DLQs, and DB counts.

**Reference syntax — NEVER embed real secrets in scripts or logs:**

```text
rabbitmqctl change_password <username> <new_password>
HTTP PUT /api/users/{username}  # HTTP API documentation

# Caution: CLI password arguments can leak into shell history,
# logs, or process lists. Prefer secure secret managers/APIs.
```

Changing the password before clients receive it breaks new logins; closing sessions before clients receive it causes outages. Either synchronize the swap tightly or use blue-green service accounts below.

### 12.3. Close connections per user, never cluster-wide

The RabbitMQ Management HTTP API supports closing all AMQP connections authenticated as a **single user**:

```bash
# Run only in an approved change window after verifying the exact username.
# rabbitmqadmin v2 requires configured HTTPS and secure admin credentials:
rabbitmqadmin close user_connections --username "orders.publisher.old"

# Equivalent rabbitmqadmin v2 command group:
rabbitmqadmin connections close_of_user --username "orders.publisher.old"
```

When rotating **the same username in place**, closing all connections for that user hits active sessions using the new password too—preventing disruption requires careful sequencing or adopting separate usernames. Never run `rabbitmqctl close_all_connections --global` just to rotate one account.

Without the Management API, coordinate rolling app restarts and close specific connection PIDs via `rabbitmqctl close_connection` after confirming ownership. Verify exact CLI command availability against your running RabbitMQ release (e.g., `close_all_user_connections` availability varies by version) and prefer user-scoped Management endpoints where supported.

### 12.4. Why "old password login failed" is not enough

- Existing Java connections do not re-authenticate when passwords change.
- Authorization checks may be cached per connection/channel.
- Stale Pods holding old env vars fail only on their next reconnect, hiding risk temporarily.
- Management UI/HTTP clients may retain separate session cookies/tokens.
- Shovel/Federation bridges can also hold long-lived sessions with old credentials.

**True verification:** new logins with old credentials fail **AND** all old sessions are closed or explicitly terminated, while live connections run approved credentials and preserve business traffic.

## 13. Blue-green service accounts: cut downtime and simplify revocation

### 13.1. Concept

Instead of editing the password of `orders.publisher.v1` used across hundreds of Pods, create `orders.publisher.v2` with equivalent or **narrower** permissions.

```mermaid
sequenceDiagram
    participant SEC as Secret manager / IAM
    participant MQ as RabbitMQ
    participant APP as Publisher fleet
    SEC->>MQ: Create orders.publisher.v2 + least-privilege ACL
    SEC-->>APP: Provision credential v2 (canary)
    APP->>MQ: Open v2 connection, publish E-1
    MQ-->>APP: Publisher confirm / return info
    Note over APP: Roll out remaining Pods to v2
    SEC->>MQ: Close v1 sessions after cutover checks
    SEC->>MQ: Delete v1 user / revoke v1 rights
    Note over APP,MQ: Negative test old identity fails; business stable
```

Pros: cleanly distinguishes old vs. new connections by username, lets you test ACLs beforehand, and shrinks blast radius. Cons: **two identities temporarily coexist**, requiring strict overlap deadlines and auditing.

### 13.2. Narrow publisher permissions example

Suppose platform IaC pre-provisioned `shop.orders.events` and its queues/bindings, so the publisher only needs to write to that exchange.

```bash
# LAB / APPROVED CHANGE ONLY. Deliver password securely;
# never record plaintext passwords in docs or shell history.
# rabbitmqctl add_user orders.publisher.v2 <secure-password>

rabbitmqctl set_permissions -p /shop orders.publisher.v2 \
  '^$' '^shop\.orders\.events$' '^$'

rabbitmqctl list_user_permissions orders.publisher.v2
```

Three regexes in order (`configure`, `write`, `read`):

- `configure=^$`: cannot declare or delete queues/exchanges;
- `write=^shop\.orders\.events$`: allowed to publish solely to that exchange;
- `read=^$`: cannot consume from queues.

Conditional note: if the publisher uses **dynamic topology declarations** or the default exchange `amq.default`, permissions differ. Best practice provisions topology via admin/IaC so runtime publishers do not need `configure=.*`.

### 13.3. Narrow consumer permissions example

```bash
# Consumer reads pre-provisioned queue shop.orders.work.
rabbitmqctl set_permissions -p /shop orders.consumer.v2 \
  '^$' '^$' '^shop\.orders\.work$'

rabbitmqctl list_user_permissions orders.consumer.v2
```

The consumer only `read`s the existing queue; if it auto-declares queues/bindings, specific `configure` or `write` grants would be required for those operations. Prefer **separating provisioning permissions** into deployment jobs/IaC rather than handing `.*` to runtime workers.

### 13.4. Practical blue-green sequence

1. Inventory existing permissions and security owners; never copy `.*` blindly.
2. Create the new user, secret, and vhost-scoped permissions.
3. Canary one publisher/consumer with positive and negative access tests.
4. Roll apps forward while watching confirms, ACKs, retries, and DLQs.
5. Watch v1 connection counts drop toward zero.
6. Past the overlap deadline, force-close remaining v1 user connections.
7. Delete user v1; RabbitMQ docs note **deleting a user** closes its open connections.
8. Verify v1 cannot log in and v2 cannot access out-of-scope vhosts/queues.
9. Purge old secrets from vaults, Kubernetes Secrets, and CI artifacts; revoke temp tokens.
10. Document audit evidence, next rotation date, and regression checks.

**During suspected compromises**, skip convenient long overlaps—revoke/isolate the exposed identity immediately even if brief client interruptions occur.

### 13.5. Rollback plan

- **Routine rotation:** if v2 canary hits overly strict ACLs, pause rollout and fix v2 ACLs per approved requirements; v1 may stay active briefly if uncompromised.
- **Emergency leak:** **never roll back to a compromised v1 credential**. Issue v3, harden IAM, and audit sessions.
- **Message safety:** handle confirm UNKNOWN via outbox retries and lost ACKs via consumer dedup—swapping usernames never guarantees exactly-once delivery.

## 14. Emergency rotation upon suspected credential exposure

### 14.1. How emergency rotation differs from routine rotation

Routine rotation optimizes continuity. Emergency rotation optimizes **cutting off unauthorized access** and preserving forensic evidence under Security leadership.

**Response pattern:**

1. Scope the leak: internal RabbitMQ user, Management admin, Shovel URI, cert private key, or Erlang cookie?
2. Capture audit logs and connection metadata (peer host, user, client properties, TLS stats) without logging secret values.
3. For a **compromised internal user**, create a replacement identity urgently or revoke/delete the compromised user immediately while tracking app impact.
4. Per RabbitMQ docs, **`delete_user`** closes the user's open connections, whereas `clear_permissions` may not kill active cached sessions instantly.
5. If an admin account leaked, inspect definitions drift, rogue users, policies, exchanges, bindings, dynamic Shovel/Federation parameters, and deleted queues.
6. Rotate any downstream secrets embedded in exposed definitions exports, logs, or CI artifacts.
7. Recover apps via outbox/consumer idempotency and audit unauthorized publishes, reads, or exfiltration.
8. Negative test the compromised identity and revoke related API tokens, credentials, or certificates up the trust chain if impacted.
9. Record incident timeline, actions, owners, evidence, and root cause.
10. Never share full definitions exports, raw connection URIs, or credentialed logs publicly for debugging.

### 14.2. Targeted additional actions by leaked secret

| Leaked secret | Additional containment |
| --- | --- |
| Producer password | Delete/revoke user, close sessions, scan for unauthorized publishes |
| Consumer password | Close sessions, investigate unauthorized queue reads/data exfiltration |
| Management admin | Audit entire cluster definitions/users/tags/permissions, revoke excess grants |
| TLS **server private key** | Generate new keypair, rotate certs, consider revoking compromised cert |
| TLS **client key** | Revoke/deny client cert; check mTLS username mapping |
| CA **private key** | Roll trust root and revoke all certificates issued under compromised CA |
| Erlang cookie | Treat as control-plane compromise; execute coordinated cluster security recovery |
| Shovel/Federation URI | Rotate credentials at both source and destination; scrub exported parameters |

Never wipe cluster metadata or delete queues just to "clear permissions" after an admin leak—you risk destroying business payloads without fixing secret leakage.

## 15. Rotating TLS server certificates/keys without full restarts

### 15.1. RabbitMQ TLS PEM cache

Per RabbitMQ documentation:

1. **Replace certificate, private key, and CA bundle files on disk** with valid new contents;
2. **Clear the TLS PEM cache on every node**.

Otherwise, the TLS runtime keeps serving cached key/cert bytes until cache expiration. Official command:

```bash
# CHANGE: run against each node after updated cert/key files land on disk.
rabbitmqctl eval -n rabbit@node-a 'ssl:clear_pem_cache().'
rabbitmqctl eval -n rabbit@node-b 'ssl:clear_pem_cache().'
rabbitmqctl eval -n rabbit@node-c 'ssl:clear_pem_cache().'
```

This **refreshes the PEM cache**; it does not distribute files for you. Ensure updated PEM files exist at the exact paths configured on disk with proper key/cert pairing. **Never substitute this command for validating CAs, SANs, file permissions, and secret mounts.**

### 15.2. Inspecting certificates before and after

```bash
# Inspect public X.509 metadata without printing private keys:
openssl x509 -in /secure/certs/server.crt -noout \
  -subject -issuer -dates -ext subjectAltName

# Check which certificate the broker serves for SNI/host:
openssl s_client -connect rabbit-a.internal:5671 \
  -servername rabbit-a.internal \
  -showcerts
```

`s_client` inspects handshakes; full verification requires clients validating trusted CA chains, peer hostname/SAN checks, EKU, and AMQP login. Never disable `verify_peer` or hostname verification just to make canaries pass.

**Valid path:** CA chain trusted → SAN includes client target hostname → private key matches cert → validity window/EKU intact → AMQP login and vhost ACL succeed.

### 15.3. Do existing connections swap certificates immediately?

No. New TLS server certs take effect for **fresh TLS handshakes** after clearing the PEM cache; established TLS connections do not silently renegotiate certificates.

Therefore:

- Canary a **new connection** against every broker node;
- Roll/reconnect clients cleanly when policy mandates all open sessions switch to the new identity;
- Track served certificate fingerprints/issuers/expiry via live handshakes;
- Avoid cluster-wide broker restarts when live PEM reload applies cleanly;
- If the **old private key leaked**, explicitly sever/revoke active sessions rather than only updating files.

### 15.4. RabbitMQ Cluster Operator TLS Secrets

Under the Operator, broker TLS configuration looks like:

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: RabbitmqCluster
metadata:
  name: orders-rabbitmq
spec:
  tls:
    secretName: rabbitmq-server-tls
    caSecretName: rabbitmq-client-ca
    disableNonTLSListeners: true
```

This is a CR fragment; add production resource, storage, and security fields accordingly.

Per Operator docs, after updating `tls.crt`/`tls.key` inside the Secret, mounted files propagate to Pods after a brief sync delay, and running `ssl:clear_pem_cache()` on **each node** refreshes in-memory certs. Test end-to-end handshakes per Operator release and secret-mount setup.

**Kubernetes Secrets injected as environment variables never auto-update inside running processes.** Applications reading secrets or truststores from env vars require rolling restarts or explicit reloaders.

## 16. CA rollovers and mTLS client certificates: coordinate both sides

### 16.1. Why abrupt CA switches cause outages

If brokers deploy a cert signed by CA-new while Java clients only trust CA-old, TLS chain verification fails even while TCP readiness passes.

Conversely, if mTLS brokers switch their trust bundle exclusively to CA-new before clients renew certs signed by CA-old, legacy mTLS clients get rejected immediately.

### 16.2. Standard CA overlap sequence

```mermaid
flowchart LR
   A["Phase 0: CA-old trusted"] --> B["Phase 1: Trust CA-old + CA-new"]
   B --> C["Phase 2: Issue server/client certs from CA-new"]
   C --> D["Phase 3: Verify fresh TLS handshakes"]
   D --> E["Phase 4: Revoke CA-old / remove old trust"]
```

1. Verify CA private key security, expiry, and chain.
2. Expand trust bundles on both brokers (if validating client certs) and clients (if validating server certs) to **trust both CAs** during overlap.
3. Rotate server/client leaf certificates only after dual-CA trust propagates everywhere.
4. Clear PEM caches per RabbitMQ node or refresh mounts cleanly.
5. Verify SANs, EKUs, chains, and `EXTERNAL` identity extraction where used.
6. Reconnect clients holding stale in-memory truststores/certs and test per-node handshakes.
7. Once zero clients use old certs, **remove CA-old** from trust bundles in a scheduled window.
8. If CA-old was compromised, skip convenient overlap delays and follow incident PKI revocation immediately.

**Gotcha:** `ssl:clear_pem_cache()` updates broker-side PEM caches, not **in-memory Java truststores** inside JVM connection factories or env vars. Clients must reload or restart per framework capabilities.

### 16.3. RabbitMQ mTLS `EXTERNAL` provides authN, NOT automatic authZ

Example TLS + mTLS config:

```ini
listeners.ssl.default = 5671
ssl_options.cacertfile = /etc/rabbitmq/certs/client-ca.pem
ssl_options.certfile = /etc/rabbitmq/certs/server.pem
ssl_options.keyfile = /etc/rabbitmq/certs/server-key.pem
ssl_options.verify = verify_peer
ssl_options.fail_if_no_peer_cert = true

# Requires plugin rabbitmq_auth_mechanism_ssl enabled:
auth_mechanisms.1 = EXTERNAL

# Default Subject DN login extraction; check client identity rules.
ssl_cert_login_from = distinguished_name
```

Enable **`rabbitmq_auth_mechanism_ssl`** for `EXTERNAL`. Validated client certificates extract a username that must still match your RabbitMQ user/authorization store. **Presenting a trusted client certificate never grants blanket publish rights**; vhost and topic permissions still enforce access control.

### 16.4. mTLS negative tests

- Missing client cert with `fail_if_no_peer_cert=true` ⇒ handshake rejected.
- Untrusted issuer ⇒ rejected.
- Expired/not-yet-valid cert ⇒ rejected.
- Mismatched SAN/EKU ⇒ rejected per verification policy.
- Broken `EXTERNAL` username mapping ⇒ AMQP auth failure.
- Valid authN yet missing queue `read` grant ⇒ consume fails.
- Revoked v1 cert with cached TLS sessions ⇒ verify session cache/invalidation behavior.

The trust store plugin manages its own whitelist refresh intervals, and TLS session resumption can bypass whitelist checks for resumed sessions. Where immediate revocation matters, review `ssl_options.reuse_sessions=false` and official TLS guidance.

## 17. Erlang cookie: never rotate it like an application password

### 17.1. What is the Erlang cookie for?

The Erlang cookie authenticates **Erlang distribution** across RabbitMQ cluster peers and CLI tools—it is **not** an AMQP client password for `orders-api`.

Every cluster node must hold the **exact same cookie**, typically in `.erlang.cookie` with owner-only permissions (e.g., `0600` on Unix) or managed by Operator Secrets.

If node A runs cookie-new while B and C hold cookie-old, inter-node distribution and CLI calls fail authentication. With Khepri and quorum groups requiring majority, mismatch errors can stall the cluster.

### 17.2. Controlled cookie rotation runbook

**Never apply "swap cookies Pod-by-Pod like TLS certs."** Blast radius is cluster-wide:

1. Document justification (routine policy vs. suspected compromise) and security plan.
2. Inventory every node, CLI host, backup script, Kubernetes Secret, and peer discovery config.
3. Verify queue/stream majorities, full cluster backup/inventory, replay safety, and approved downtime window.
4. Stage the identical new cookie in your secret manager for **all nodes and CLI runtimes simultaneously**.
5. Follow the **exact release-documented maintenance/restart sequence** (often requiring coordinated cluster stop) to avoid split cookies and majority loss.
6. Test in an isolated lab first; never edit `.erlang.cookie` on a running node casually.
7. Post-restart, check cluster membership, Khepri majority, quorum/stream leaders, publisher confirms, and consumer ACKs.
8. Purge old cookie material from secret stores, backups, and diagnostic artifacts per policy.
9. On suspected cookie compromise, investigate host/CLI access and privilege escalation—don't merely generate a new string.

**Never rely on an "instant zero-downtime Erlang cookie one-liner"** without release-verified compatibility for your exact RabbitMQ/Erlang/Operator stack. Stop for change approval and platform-specific runbooks.

## 18. Kubernetes Secrets and Spring Boot: updating the Secret isn't enough

### 18.1. Common credential injection

A Spring Boot AMQP 0-9-1 app receiving credentials via environment variables:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-worker
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-worker
  template:
    metadata:
      labels:
        app: orders-worker
    spec:
      containers:
        - name: worker
          image: registry.internal/orders-worker:release
          env:
            - name: SPRING_RABBITMQ_USERNAME
              valueFrom:
                secretKeyRef:
                  name: orders-amqp-credentials
                  key: username
            - name: SPRING_RABBITMQ_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: orders-amqp-credentials
                  key: password
```

This YAML fragment illustrates AMQP env bindings; production manifests also require readiness probes, resource limits, volumes, Pod Security settings, TLS truststores, Secret RBAC, and pinned image digests.

**Key points:**

- Kubernetes Secrets mapped into **env vars** are frozen at container startup; updating the Secret **does not refresh env vars** in running containers.
- Projected Secret volumes eventually refresh mounted files, yet Java `SSLContext` and RabbitMQ connection factories generally **do not reload them automatically**.
- Spring `CachingConnectionFactory` pools long-lived AMQP connections and never re-authenticates solely because a Secret updated.
- Execute rolling restarts or framework-supported reloads smoothly so the entire fleet does not disconnect at once.

### 18.2. Secure Spring Boot RabbitMQ configuration

```yaml
spring:
  rabbitmq:
    addresses: rabbit-a.internal:5671,rabbit-b.internal:5671,rabbit-c.internal:5671
    virtual-host: /shop
    ssl:
      enabled: true
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 16
        concurrency: 2
```

Credentials enter via runtime `SPRING_RABBITMQ_USERNAME` / `SPRING_RABBITMQ_PASSWORD`. This configures Spring AMQP 0-9-1; under **Spring Boot 4.x**, choose the AMQP 0-9-1 starter (`spring-boot-starter-rabbitmq`) rather than mistaking it for generic AMQP 1.0.

**Verify post-rotation:**

1. New Pods establish TLS/AMQP connections cleanly using new secrets.
2. Publisher confirms succeed and mandatory returns catch unroutable messages.
3. Consumers commit DB transactions before ACK; idempotency skips redeliveries safely.
4. Old Pods drained/terminated cleanly with zero remaining old AMQP connections.
5. Ready/Unacked, DLQ, and outbox age metrics stay at baseline.
6. Auth and TLS error rates settle back to expected levels.

### 18.3. Operator secret ownership

The RabbitMQ Cluster Operator manages TLS Secret mounts, credential generation, and resource reconciliation. **Never manually patch Operator-managed StatefulSets** for rotations; drive changes through the `RabbitmqCluster` CR and documented Operator Secrets.

- `spec.tls.secretName` and `spec.tls.caSecretName` serve distinct trust roles.
- Enabling TLS may **leave plaintext listeners active** unless `spec.tls.disableNonTLSListeners=true` is configured.
- Updating server TLS Secrets lets Pods pick up mounted files followed by `ssl:clear_pem_cache()`, yet verify behavior per node.
- External cert-manager/CSI inter-node mTLS certs follow a separate rotation lifecycle from client certs.
- External OAuth/LDAP setups shift credential rotation out of RabbitMQ's internal store.

## 19. Rotating secrets in Shovel, Federation, and definitions management

### 19.1. Dynamic Shovel/Federation run real AMQP clients

Shovel and Federation open **outbound AMQP connections** across brokers—they are active clients, not passive metadata.

- Dynamic Shovel parameters can embed `src-uri` and `dest-uri` containing usernames/passwords.
- Federation upstream parameters store `uri` values across endpoints.
- TLS CA/SAN trust must pass on **both source and destination hops**.
- Rotating credentials on one broker leaves existing bridge connections running until reconnect.
- Editing runtime parameters restarts links, making confirm/ACK timing sensitive to duplicates.
- `ack-mode=on-confirm` delays source ACK until destination confirmation, yet does not provide cross-broker exactly-once delivery.

### 19.2. Integration identity runbook

1. Inventory link owner, vhost, source/destination URLs, protocol, TLS setup, and queue/exchange permissions.
2. Never paste unredacted definitions into tickets (`parameters` expose URI credentials).
3. Create new least-privilege service identities on **each endpoint cluster**.
4. Test positive source `read`/dest `write` access and negative unauthorized access.
5. Apply updated runtime parameters/secrets without exposing plaintext URIs in CLI history.
6. Canary one link under bounded volume while monitoring `ack-mode`, link health, source Unacked, dest Ready, and confirms.
7. Close/revoke old identity sessions on both clusters once the new link stabilizes.
8. Delete old users, obsolete URI parameters, and stale Secret revisions.
9. Monitor DLQ, returns, duplicate event IDs, and business state post-cutover.
10. Store **scrubbed** audit records without plaintext passwords in URIs.

### 19.3. Never abuse definitions import for bulk secret rotation

Definitions exports bundle schema (users, queues, exchanges, policies, dynamic parameters) and password hashes. Importing a raw full export across environments risks:

- Zero messages copied;
- Auto-starting Shovel/Federation links aimed back at **production endpoints**;
- Accidentally resurrecting old password hashes and broad permissions;
- Leaving Java truststores, CA files, and Operator Secrets unchanged on target.

For DR builds, export **scrubbed definitions** and inject environment-specific credentials via your secret manager. `rabbitmqadmin` v2 supports:

```bash
# Run only in authorized environments targeting protected output paths.
rabbitmqadmin definitions export \
  --file /secure/review/topology-scrubbed.json \
  --transformations exclude_users,exclude_permissions,exclude_runtime_parameters
```

Treat transformations as a starting filter—still audit queue names, policies, hostnames, and plugin metadata outside those keys.

## 20. Access review: `configure`, `write`, and `read` permissions

### 20.1. RabbitMQ permissions are scoped per virtual host

Internal authorization evaluates **three regexes** per user within **one vhost**:

| Permission | Typical operations | Risk if left as broad `.*` |
| --- | --- | --- |
| `configure` | Declare/delete queues/exchanges and configure resources | Apps create/wipe arbitrary objects or drift topology |
| `write` | Publish to exchanges; certain binding/queue calls | Injection of messages into unrelated resources |
| `read` | `basic.consume`/`basic.get` from queues; certain binding/exchange calls | Unauthorized data reads across queues |

**Do not confuse `configure` with OS filesystem or Kubernetes permissions.** It specifically governs **RabbitMQ resource names inside a vhost**.

`rabbitmqctl set_permissions -p /shop orders.publisher '^$' '^shop\.orders\.events$' '^$'` grants:

- Zero permission to configure resources;
- Write access strictly to the exact exchange name;
- Zero permission to read any queue.

### 20.2. Permissions are regexes, NOT globs

```text
WRONG:
  shop.orders.*        # "." matches any character, "*" repeats the last char

BETTER for one exact resource:
  ^shop\.orders\.events$

BETTER to scope an approved namespace:
  ^shop\.orders\.[a-z0-9_-]+$

DO NOT grant:
  .*                   # every resource in the vhost
unless explicitly approved for an audited administrative role.
```

`^$` matches no standard resource names and is RabbitMQ's idiom to **deny** a permission class. Account explicitly for `amq.default`, server-generated `amq.gen...` names, and RPC reply patterns where applications rely on them.

### 20.3. Vhost isolation and boundaries

Vhosts partition logical AMQP namespaces and ACLs, yet:

- They do not provide hard CPU/disk quotas; multiple vhosts still share cluster capacity.
- A user can hold grants across **multiple vhosts**; audit both `vhost → users` and `user → vhosts`.
- Management `administrator` tags convey UI/API controls beyond AMQP resource regexes and require separate review.
- Dynamic Shovel/Federation bridges can span vhosts and clusters.
- If apps enable auto-declaration, grant narrow deployment/provisioning rights instead of permanent `.*`.

### 20.4. Topic permissions add routing-key filtering

For **topic exchanges**, RabbitMQ supports per-routing-key topic authorization configured by vhost, user, and exchange via `set_topic_permissions`:

```bash
# LAB: restrict producer to routing keys matching orders.created.*.
rabbitmqctl set_topic_permissions -p /shop orders.publisher.v2 \
  shop.orders.events '^orders\.created\..+$' '^$'

rabbitmqctl list_topic_permissions -p /shop
rabbitmqctl list_user_topic_permissions orders.publisher.v2
```

The trailing two regexes constrain topic **write** and **read** routing keys. Topic permissions add an **extra** layer when defined rather than replacing vhost resource ACLs; verify plugin docs for MQTT/STOMP differences during audits.

**Test both allowed and denied paths:**

- Publish `orders.created.eu` ⇒ allowed when both resource write and topic write pass.
- Publish `payments.refunded` ⇒ denied on routing-key mismatch.
- Publish to another exchange ⇒ denied on resource permission.
- Consume another queue ⇒ denied on resource read permission.

### 20.5. User tags differ from vhost permissions

Tags such as `administrator`, `monitoring`, and `management` govern **Management UI/HTTP API access**, never implicitly granting AMQP `read/write/configure` rights inside a vhost.

- Service producers and consumers typically need **zero management tags**.
- Monitoring accounts need only minimal read-only tags/scopes per policy.
- Admin tags represent privileged accounts needing approval and break-glass controls.
- Never assume a `management`-tagged user can publish everywhere, nor assume tagless users cannot publish.
- External OAuth/LDAP plugins map tags/roles per backend rules—audit against the real auth backend.

Removing unnecessary Management tags (run only in lab/approved changes):

```bash
rabbitmqctl list_users

# Clear tags on a runtime service user:
rabbitmqctl set_user_tags orders.publisher.v2
```

## 21. Periodic audits using CLI and definitions diffs

### 21.1. Collect read-only baseline

```bash
# Cluster/user/vhost inventory:
rabbitmq-diagnostics cluster_status
rabbitmqctl list_users
rabbitmqctl list_vhosts

# Per-vhost grants:
rabbitmqctl list_permissions -p /shop

# Topic grants:
rabbitmqctl list_topic_permissions -p /shop

# Per-user grants across vhosts:
rabbitmqctl list_user_permissions orders.publisher.v2
rabbitmqctl list_user_topic_permissions orders.publisher.v2

# Connection metadata to trace active account usage:
rabbitmqctl list_connections name user vhost state peer_host
```

These commands require appropriate CLI privileges. Output exposes usernames and hosts, so **never share raw dumps outside authorized channels**. `list_connections` shows active connections only—it does not prove an idle account isn't used by scheduled batch jobs.

### 21.2. Controlled definitions snapshots and diffs

```bash
# Full definitions may hold password hashes and URI credentials:
rabbitmqctl export_definitions /secure/audit/definitions-full.json

# Never print full contents to terminals or tickets.
# Scrub via approved flags for topology-only review:
rabbitmqadmin definitions export \
  --file /secure/audit/definitions-scrubbed.json \
  --transformations exclude_users,exclude_permissions,exclude_runtime_parameters
```

**Separate snapshot roles:**

1. Full encrypted definitions serve DR and restricted security audits.
2. Scrubbed topology diffs serve IaC drift review (still verify hostnames/policies first).

When **auditing users and permissions**, never scrub those two sections out of your **internal audit dataset** and mistakenly conclude "zero privilege drift." Mask sensitive hashes if needed while retaining identity-to-permission mappings for reviewers.

### 21.3. Questions every access audit must answer

| Question | Evidence | Sample finding |
| --- | --- | --- |
| Who holds `administrator` tag? | `list_users` + owner registry | Runtime service user holds admin tag |
| Who holds `configure=.*`? | `list_permissions` | Worker account allowed to delete queues |
| Who holds broad `read=.*`? | User/vhost matrix | Data exfiltration exposure |
| Who holds wildcard `write=.*`? | Grant regex | Producer permitted to write any exchange |
| Do multiple apps share one user? | Inventory + connection metadata | Missing per-service accountability |
| Are any accounts orphaned? | Owner catalog, deploy configs, login logs | Incomplete offboarding |
| Are topic permissions overlooked? | `list_topic_permissions` | Topic exchange permits arbitrary routing keys |
| Any unintended cross-vhost access? | `list_user_permissions` | Cross-tenant blast radius |
| Any active sessions on rotated credentials? | Connections by user + rotation logs | Incomplete rotation |
| Do secrets have expiry/rotation dates? | Secret manager metadata | Missing rotation schedule |
| Which apps use LDAP/OAuth? | External backend config / IdP | Internal user lists alone miss external users |
| Do Shovel/Federation links use admin users? | Scrubbed parameter inventory | Excessive remote link privileges |
| Are password hashes exposed in CI? | Artifact access logs | Credential leakage in backups |
| Are any TLS CAs/certs expiring soon? | PKI monitoring / handshake scans | Imminent cert expiry outage |
| Where is the Erlang cookie stored? | Platform secret inventory | Overly broad file/Secret permissions |
| Did break-glass accounts close post-incident? | Access logs | Unrevoked emergency session |

### 21.4. Diffing without noisy false alarms

- Canonicalize/sort JSON keys and arrays before diffing.
- Compare tuples of `(vhost, user, configure, write, read)` and `(vhost, user, exchange, topic_read, topic_write)`.
- Separate approved change-ticket diffs from unapproved drift.
- Remember policy changes alter TTL/DLX/delivery limits without altering user regexes.
- Distinguish external LDAP/OAuth users from internal RabbitMQ users.
- Never delete an account solely because zero connections appeared at snapshot time—check cron/DR usage.
- Attach owners, remediation deadlines, negative retests, and audit trails to every finding.

## 22. Designing least-privilege identities

### 22.1. Illustrative role matrix

| Identity | Configure | Write | Read | Management tag | Notes |
| --- | --- | --- | --- | --- | --- |
| `orders.publisher` | `^$` | `^shop\.orders\.events$` | `^$` | None | Publish only |
| `orders.consumer` | `^$` | `^$` | `^shop\.orders\.work$` | None | Consume pre-provisioned queue only |
| `orders.dlq.triage` | `^$` | Scoped if replaying, reviewed | `^shop\.orders\.dlq$` | None unless API needed | No arbitrary delete/purge |
| `topology.provisioner` | Approved name patterns | Per binding ops | Per binding ops | Elevated automation scope if needed | IaC/provisioning job, short-lived |
| `rabbit.observer` | `^$` | `^$` | `^$` | `monitoring` per policy | Dashboards/metrics |
| `platform.admin` | Per governance | Per governance | Per governance | `administrator` | Break-glass/approved changes |
| `federation.source` | `^$` | Per link direction | Per queue/exchange | None | Scoped solely to link |
| `shovel.destination` | `^$` | Destination exchange | `^$` | None | Remote publish only |

Note that certain binding calls require both `read` and `write` permissions on target resources; never apply the table blindly to self-declaring provisioning jobs. Separating runtime accounts from topology provisioners minimizes exceptions.

### 22.2. Why never share one admin user across apps?

If 50 services share `rabbit.admin`:

- You cannot tell which app misrouted messages or read sensitive queues;
- Rotating one password disrupts all 50 services simultaneously;
- Leaking one secret compromises the entire cluster;
- You cannot isolate blast radius by vhost;
- Owner/lifecycle tracking collapses;
- Shovel/Federation links may propagate admin exposure onto peer clusters.

**Standard:** one dedicated service identity per workload/trust boundary with an owner, narrow vhost/regex scope, rotation policy, and clear connection naming.

### 22.3. Pair vhost permissions with network and TLS controls

Defense in depth requires multiple layers:

1. AMQPS/TLS with strict peer verification—never allow `verify_none` in production.
2. Network segmentation, firewalls, and Kubernetes NetworkPolicies.
3. Strong identities stored in secret managers—never hardcode `amqp://user:pass@host`.
4. Vhost isolation plus resource regexes and topic permissions.
5. Minimal Management tags and network-restricted HTTPS Management APIs.
6. Operator policies guarding queue capacity and backpressure.
7. Audit logging and anomaly alerting.
8. Encrypted backups with offsite/restricted access.
9. Business idempotency and durable DR replay sources.

### 22.4. Never test negative permissions by trying to delete a production queue

Keep negative access tests **completely safe**:

- Use test identities trying to publish to an out-of-scope canary exchange ⇒ rejected;
- Try `basic.consume` on an out-of-scope canary queue ⇒ rejected;
- Try declaring a canary queue outside allowed patterns ⇒ rejected;
- Probe a restricted Management API admin endpoint with a service account ⇒ rejected;
- Never touch live business messages, delete production queues, or purge data.

## 23. Audit cadence and sign-off workflow

### 23.1. Sample governance schedule

| Cadence | Activity | Owner |
| --- | --- | --- |
| Daily | Alert on auth spikes, TLS expiry, outbox/DLQ backlog, disk alarms | On-call |
| Weekly | Inspect new accounts, failed logins, privileged sessions | Security/Platform |
| Monthly | Canary recovery + credential reconnect checks, drift report | SRE + App |
| Quarterly | Full ACL recertification per vhost/user/topic + routine secret rotation | IAM + System owner |
| Quarterly / semi-annual | Full DR rehearsal in isolated test cluster; measure RPA/RTA | Platform/DR team |
| Post-upgrade | Re-run backup/restore, TLS, and ACL regression suites | Release owner |
| On compromise | Immediate emergency revoke/rotate + forensics | Incident commander |

Treat these intervals as **governance templates** tuned to business criticality, compliance, change velocity, and incident history.

### 23.2. Traceable audit records

Record per finding:

- Finding ID and severity (Critical/High/Medium/Low);
- Affected identity/role/vhost/resource regex (never store secret values);
- Observed vs. expected policy, owner, reviewer;
- Change ticket, approver, and any exception expiry date;
- Redacted commands/automation runs and timestamps;
- Rollout status across every app fleet;
- Positive and negative access test results;
- Proof old sessions closed and old secrets revoked;
- End-to-end business canary/DR checkpoint results;
- Retest date and security sign-off.

### 23.3. Never review regex strings in isolation

`^foo.*` may be acceptable inside team foo's dedicated vhost yet dangerously broad in a shared multi-tenant vhost. Cross-check:

- Live resource inventories and upcoming resource names;
- Exchange types, routing keys, policies, and alternate exchanges;
- App auto-declaration behavior (what `RabbitAdmin` expects vs. dedicated provisioning);
- Default exchange and RPC reply conventions;
- Dead-letter and retry flows;
- Cross-vhost Shovel/Federation bridges;
- Dynamic `amq.gen...` queues and identity lifecycles.

Never tighten permissions directly in production without canary testing first, or consumers may stop ACKing and spin in retry storms.

## 24. Metrics, logs, and evidence: prove zero message loss

### 24.1. Pre/post-change telemetry to capture

| Group | Signals / events |
| --- | --- |
| Cluster | Running nodes, Khepri majority, queue/stream leaders and members |
| Broker resources | Disk/memory alarms, CPU, network, disk IO, connection counts |
| AMQP authN | Login successes/failures per user (policy-compliant logging), TLS errors |
| AMQP authZ | Denied publish/consume/configure/HTTP attempts |
| Client sessions | Connections split by old vs. new usernames, reconnects, heartbeats |
| Publisher | Confirm ack/nack/UNKNOWN, returns (`NO_ROUTE`), outbox backlog |
| Consumer | Deliveries, Unacked, redeliveries, ACKs, listener errors, DLQ |
| Business | Unique committed `eventId`s, duplicate skips, end-to-end SLO age |
| PKI | Cert expiry, active issuer/SAN, rejected client certs |
| ACL audit | Created/deleted users, tag diffs, per-vhost permission diffs |
| DR | Restore duration, source journal checkpoint, RPA/RTA, replay count |

### 24.2. Never turn metrics into a secret leak channel

Never place into Prometheus labels:

- AMQP passwords, TLS private keys, or full credentialed URIs;
- High-cardinality dynamic message/event IDs;
- Raw payloads, PII, or tenant credentials;
- Unredacted exception messages carrying secrets;
- Erlang cookies or Kubernetes Secret values.

**Do** use bounded labels such as `application`, `environment`, `vhost` (where governed), `listenerId`, and outcome classes. Protect logs containing usernames, IPs, or certificate fingerprints via strict retention, RBAC, and privacy rules.

### 24.3. Actionable alerting

| Alert | Diagnose before acting |
| --- | --- |
| TLS cert expires in N days | PKI owner, SAN/CA chain, reload/overlap window |
| Auth failure spike | Stale Secrets? Wrong vhost? LDAP/OAuth outage? |
| Old user still connected post-rotation | Unrolled pods? Zombie clients? User-scoped close needed |
| Unauthorized resource probe | Permission regex drift or stolen credential |
| Ready/Unacked rises post-rotation | Disconnected consumers, slow DB, redelivery loop |
| Publisher confirm UNKNOWN spike | Forced disconnects, cert swap, broker alarms |
| DLQ jumps after ACL tightening | Missing write/read grant on retry/recoverer path |
| Khepri metadata unavailable | Check majority/nodes/network; avoid blind restarts |
| Restore drill misses RTO | Slow replay, incomplete backup, missing secrets |
| Unapproved `administrator` tag appears | Audit creator and revoke unauthorized privilege |

**Never wire broker liveness probes directly to client TLS errors, disk alarms, backlog, or authZ rejections**—those call for alerts and runbooks rather than killing broker Pods.

## 25. Comprehensive test matrix: recovery, rotation, and access review

### 25.1. Part A — Recovery drills

| ID | Fault injection / action | Required proof |
| --- | --- | --- |
| REC-01 | Lose one node in 3-member quorum queue | 2/3 majority holds; event IDs process cleanly |
| REC-02 | Node loss triggers client reconnect | Confirm UNKNOWN handled by outbox without losing events |
| REC-03 | Consumer ACK lost after DB commit | Redelivery occurs; idempotency avoids double-apply |
| REC-04 | Quorum queue loses 2/3 members | Queue goes unavailable; healthy peers not blindly restarted |
| REC-05 | Classic queue owner loses PV | No message replicas exist on peer nodes |
| REC-06 | Export/import definitions onto blank cluster | Metadata created; Ready=0 and DLQ payloads absent |
| REC-07 | Stream definition imported | Historical stream records and offsets do not transfer |
| REC-08 | Full cold restore preserving nodenames | Backups mount cleanly with healthy Khepri/quorum/streams |
| REC-09 | Attempt raw restore onto renamed node | Flagged unsupported and blocked pre-execution |
| REC-10 | Uncoordinated live PV snapshot | Rejected as inconsistent backup |
| REC-11 | Replay from retained outbox | All business `eventId`s accounted for post-DR |
| REC-12 | Outbox retention expired | Honest data-gap report and measured RPA/RTO |
| REC-13 | DLQ holds poison messages | Recovery/replay avoids infinite hot retry loops |
| REC-14 | Full cluster startup lacking Khepri majority | Recover peers/state without `force_reset` |
| REC-15 | N-1 capacity with one node down | Producer/consumer SLOs stay within budget |
| REC-16 | Broker restored to T0 while DB sits at T1 | Inbox prevents duplicate business commits |

### 25.2. Part B — Credential and TLS rotation

| ID | Scenario | Required proof |
| --- | --- | --- |
| SEC-01 | Rotate internal user password with TCP open | Distinguish failed new logins from lingering active session |
| SEC-02 | Canary new username v2 publish | Scoped write ACL passes; confirms/returns healthy |
| SEC-03 | New consumer v2 reads single queue | Unauthorized queue consume denied |
| SEC-04 | Close old user connections | Zero sessions survive post-revocation |
| SEC-05 | Old password login post-rotation | Authentication fails |
| SEC-06 | Close all v1 user connections | Distinct v2 connections remain untouched |
| SEC-07 | Pod stuck on stale env var secret | Detected on reconnect; rolling restart resolves |
| SEC-08 | Spring publisher disconnects mid-confirm | Outbox marks UNKNOWN and retries safely |
| SEC-09 | Consumer disconnects between DB commit and ACK | Redelivery deduplicated cleanly |
| SEC-10 | New server cert/key on disk without clearing PEM cache | New handshakes still see stale cached cert |
| SEC-11 | PEM cache cleared node-by-node | Fresh handshakes receive new cert across all nodes |
| SEC-12 | Server SAN mismatches SNI | Java client hostname verification fails |
| SEC-13 | CA-new missing from client truststore | TLS fails until trust overlap rolls out |
| SEC-14 | Broker requires mTLS; client sends no cert | Handshake rejected |
| SEC-15 | Valid client cert yet wrong `EXTERNAL` mapping | AMQP auth fails |
| SEC-16 | Valid client cert yet missing queue ACL | AuthN passes; authZ denied |
| SEC-17 | Revoked client cert with cached TLS session | Evaluate session reuse/invalidation and trust store refresh |
| SEC-18 | Mismatched Erlang cookie on one node | Inter-node/CLI auth fails; never confuse with app password |
| SEC-19 | External OAuth/LDAP user rotation | Driven at IdP/backend rather than RabbitMQ internal store |
| SEC-20 | Wrong Shovel destination secret | Bridge errors visibly; backlog and redelivery bounded |
| SEC-21 | Old Federation URI credential inside definitions | Security scanner catches leaked parameter |
| SEC-22 | Emergency deletion of compromised user | Active sessions close immediately; logins fail |
| SEC-23 | Full definitions leak | Related user/URI secrets rotated; admin actions audited |
| SEC-24 | Compromised CA private key | Immediate revocation/CA rollover without indefinite overlap |

### 25.3. Part C — Authorization and audits

| ID | Scenario | Required proof |
| --- | --- | --- |
| ACL-01 | Publisher has `configure=^$` | Cannot declare or delete queues |
| ACL-02 | Publisher limited to `write=shop.orders.events` | Publishing to other exchanges denied |
| ACL-03 | Consumer limited to `read=shop.orders.work` | Consuming other queues denied |
| ACL-04 | `administrator` tag with narrow vhost ACL | Management role distinct from AMQP resource ACL |
| ACL-05 | Runtime service holds unnecessary `administrator` tag | Audit flags and removes under approval |
| ACL-06 | Topic permission restricts `orders.created.*` | Out-of-scope routing keys rejected |
| ACL-07 | `.*` grant inside shared vhost | Caught as excessive wildcard |
| ACL-08 | Permissions cleared while connection stays open | AuthZ cache behavior verified through forced reconnect |
| ACL-09 | User holds access on unexpected vhost | `list_user_permissions` exposes cross-vhost grant |
| ACL-10 | Orphaned user lacking owner | Flagged for offboarding/triage rather than blind deletion |
| ACL-11 | Break-glass admin session post-incident | Closed and temporary grants revoked |
| ACL-12 | JSON audit scrubbed all users | Never used alone to claim "zero privileged users" |
| ACL-13 | Remote Shovel/Federation user holds wildcard rights | Tightened to minimum source read / dest write |
| ACL-14 | Public Management endpoint despite tight AMQP ACL | Flagged as exposed control plane needing network/TLS |
| ACL-15 | Overly permissive K8s Secret RBAC | Tightened RBAC/ServiceAccount mount scope |
| ACL-16 | Negative test aimed at production queue | Blocked by environment safety guard |

### 25.4. Drill stop criteria

If any exercise begins affecting production data, breaking quorum, sparking outbox replay storms, or creating uncontrolled unauthorized access, **stop fault injection immediately and switch to incident response**. Never exceed blast radius just to finish a test case.

## 26. Seven hands-on self-practice labs

### 26.1. Lab 1 — Inventory RabbitMQ and map permissions by workload

**Setup:** test cluster with users `lab.publisher` and `lab.consumer`, vhost `/lab`, exchange `lab.events`, and queue `lab.orders`.

**Steps:**

1. Run `rabbitmqctl list_users`, `list_vhosts`, `list_permissions -p /lab`.
2. For each user, run `list_user_permissions` (and `list_user_topic_permissions` if topic exchanges exist).
3. Record actual vs. required regexes, owners, Management tags, and account age.
4. Separate publisher, consumer, and topology-admin duties in a table.
5. Run canary publish, consume, and ACK verification.
6. Attempt an out-of-scope publish/consume and log the authZ error.
7. Confirm zero lost business events across the run.

**Pass:** audit table justifies every grant by resource name and vhost.

### 26.2. Lab 2 — Blue-green password rotation without leaking secrets

1. Create `lab.publisher.v1` and `lab.publisher.v2` using secret-manager-generated passwords.
2. Grant `write` solely to `lab.events` with zero `read`/`configure`.
3. Run publisher A on v1 and canary B on v2.
4. Send E-01…E-20 with confirms and mandatory returns.
5. Roll A to v2 and confirm active v2 connections.
6. Close v1 connections via user-scoped Management API calls.
7. Delete v1 post-cutover and negative-test old logins.
8. Reconcile E-01…E-20 across outbox and consumer inbox.
9. Log reconnect counts, confirm UNKNOWNs, auth failures, and audit trail.

**Pass:** v2 enforces least privilege, v1 holds zero logins or sessions, zero duplicate side effects.

### 26.3. Lab 3 — TLS server certificates and CA overlap

1. Generate test CA-old, CA-new, and SAN-matched broker certificates.
2. Verify AMQPS 5671 handshakes trusting CA-old.
3. Update client truststore to trust both CA-old and CA-new.
4. Swap broker cert/key on disk to CA-new-signed credentials.
5. Clear PEM caches **per node** without restarting the whole cluster.
6. Open fresh TLS handshakes across every node and verify issuer/SAN/expiry.
7. Remove CA-old from the test client truststore once all endpoints serve CA-new.
8. Negative-test a client trusting only CA-old and confirm rejection.
9. If testing mTLS, validate broker client-cert verification and `EXTERNAL` username mapping.

**Pass:** nodes serve updated certs cleanly, trust chains hold, expired/untrusted CAs rejected.

### 26.4. Lab 4 — Simulating service-user credential compromise

1. Use a **dedicated lab identity**, never real secrets.
2. Keep v1 connected over an open session with scoped ACLs.
3. Verify that updating its password leaves the existing open session functional temporarily.
4. Run documented user revocation/deletion in the lab.
5. Observe immediate connection closure and failed re-login.
6. Switch producer to a new identity using the outbox.
7. Reconcile confirms, consumer ACKs, and event IDs.
8. Document authN vs. authZ caching delays.

**Pass:** demonstrate why `clear_permissions` alone is insufficient for emergency containment.

### 26.5. Lab 5 — Node/quorum recovery and event-ID reconciliation

1. Three-node test cluster, three-member quorum queue, persistent unique-ID events.
2. Capture preflight `check_if_node_is_quorum_critical`, `quorum_status`, and DB/outbox checkpoint.
3. Stop **one** lab node while retaining majority.
4. Observe leader failover, confirm UNKNOWN/errors, and consumer redeliveries.
5. Start the node back with its original PVC and nodename and await catch-up.
6. Reconcile outbox/journal against consumer inbox/DB.
7. Record RPA/RTA, business SLOs, and skipped duplicates.
8. Never stop a second node before followers finish catching up.

**Pass:** prove failover sustains business processing rather than merely Pod Ready.

### 26.6. Lab 6 — Definitions-only DR and journal replay

1. Provision source exchange, binding, quorum queue, DLQ, and stream.
2. Publish E-01…E-100 with confirms; leave some Ready and move a few to DLQ.
3. Export definitions and import into an empty test target.
4. Verify topology matches yet Ready/DLQ/stream data did not transfer.
5. Replay pending events selectively from outbox/test journal.
6. Consumers deduplicate and ACK post-commit.
7. Record measured RPO/RTO and any events outside retention.
8. Save sanitized synthetic event-ID evidence without PII.

**Pass:** prove boundaries between definitions backups, data backups, and business replay.

### 26.7. Lab 7 — Auditing topic permissions and Management tags

1. Provision `/lab` with topic exchange `lab.topic` and two canary queues.
2. Configure a publisher permitted solely to write to `lab.topic`.
3. Add topic permissions matching `orders.created.*`.
4. Positive-test `orders.created.eu`; negative-test `billing.refund.eu`.
5. Grant a consumer `read` strictly on `lab.orders`; negative-test `lab.other`.
6. Strip a mistakenly granted `administrator` tag from the service user.
7. Attempt a Management admin call with the service user and verify rejection.
8. Re-run `list_users`, `list_permissions`, `list_topic_permissions`.
9. Log before/after findings, approver, and verification proof.

**Pass:** prove vhost resource ACLs and topic routing-key ACLs stack together while Management tags remain separate from AMQP rights.

## 27. Decision tree when recovery and rotation collide

### 27.1. Incident priority flow

```mermaid
flowchart TD
    S["RabbitMQ / secret / permission incident"] --> U{"Suspected secret leak or unauthorized access?"}
    U -- Yes --> SEC["Security containment: revoke user/old sessions, preserve evidence"]
    U -- No --> B{"Are business events protected by an outbox/journal?"}
    SEC --> B
    B -- Unclear --> FREEZE["Throttle/halt ingress safely; preserve journal/DB evidence"]
    B -- Yes --> Q{"Do Khepri and queue/stream quorums retain majority?"}
    FREEZE --> Q
    Q -- No --> RESTORE["Recover original replica members/network/identity, keep PVC"]
    Q -- Yes --> AUTH{"Purely TLS/AuthN/AuthZ fault?"}
    AUTH -- Yes --> CREDS["Restore trust/identity/ACLs, validate client reconnects"]
    AUTH -- No --> APP["Inspect topology/routing, DB, prefetch, DLQ/consumers"]
    RESTORE --> REPLAY["Reconcile outbox, confirmed IDs, consumer inbox"]
    CREDS --> REPLAY
    APP --> REPLAY
    REPLAY --> DONE["Business SLO + negative access tests + audit evidence"]
```

**Priority:** protect event sources, stop unauthorized access, preserve quorum/node identity, then restore clients/routing/business flows. Full cluster restarts are never the default first move.

### 27.2. Broker healthy yet TLS server cert nears expiration

- Never reset or restart nodes just for a certificate expiry alarm.
- Prepare matching new cert/key SAN/chain files with CA overlap.
- Update files/Secrets per Operator or platform process.
- Clear PEM caches per node and canary fresh handshakes on every endpoint.
- Reconnect any clients retaining old truststores while monitoring confirms/ACKs.
- Remove the old CA only after every client cuts over (unless compromised, triggering emergency revocation).

### 27.3. Consumer stops receiving messages after permission tightening

- Verify username, vhost, and target queue name.
- Check `rabbitmqctl list_user_permissions` for `read` regex coverage—never infer from `management` tags.
- Check whether Spring `RabbitAdmin` needs `configure`/`write` or should separate provisioning.
- Separate login vs. authZ `ACCESS_REFUSED` causes.
- Inspect Ready/Unacked, registered consumers, and retry/DLQ flows instead of restarting brokers.
- Open a fresh canary connection post-fix so cached authZ state doesn't hide fixes.

### 27.4. Admin credential leaked right before DR

1. Revoke/rotate the compromised admin identity and close old sessions before provisioning new accounts.
2. Diff live definitions/topology against a known clean baseline to spot rogue policies, bindings, or bridges.
3. Verify whether backup sets exposed linked secrets and rotate source/destination URIs.
4. Import scrubbed definitions onto the DR target and inject fresh credentials via secret manager.
5. Never restore the compromised admin password from the old backup.
6. Reconcile events against trusted DB/outbox journals rather than trusting payloads emitted while an attacker controlled producers.
7. Record security/root-cause evidence and sign-off before reopening service.

## 28. Troubleshooting: symptoms, causes, and fixes

| Symptom | Common cause | Verification & fix |
| --- | --- | --- |
| Vault updated yet app still logs in with old password | Env vars / connection pool not reloaded | Rolling restart / new connections; check runtime config |
| Old password fails login yet user keeps publishing | Open AMQP connection already authenticated | List user connections and close/revoke |
| Valid new password rejected | Missing vhost ACL, wrong backend, wrong Secret key | Check authN/backend, vhost, and broker logs |
| Deleted user causes app reconnect storm | Clients retrying with stale credentials | Roll out new secret cleanly to quiet reconnect storms |
| New blue-green user connects yet fails publish | `write` regex misses target exchange | `list_user_permissions` + canary route test |
| V2 consumer connects yet cannot consume | Wrong `read` regex or queue name | Check queue name and consumer ACLs |
| Spring boot fails after tightening ACLs | `RabbitAdmin` auto-declaring topology | Separate provisioning job or scope narrow grants |
| New routing key rejected | Topic permission regex | Inspect `set_topic_permissions` / `list_topic_permissions` |
| UI hides queues | Management tag vs. AMQP ACL mismatch | Audit tags independently from AMQP permissions |
| Old user sessions linger post-rotation | Missing user-scoped close or unrolled Pods | Close v1 sessions and audit Pod inventory |
| New TLS cert on disk yet handshakes serve old cert | Stale PEM cache | `ssl:clear_pem_cache()` per node + test new handshake |
| Handshakes fail post-CA switch | Clients miss CA-new in truststore | Use CA overlap; refresh Java `SSLContext`/truststore |
| TLS hostname mismatch | Server cert SAN omits host/SNI | Reissue cert with proper SAN; keep verification enabled |
| Valid mTLS cert fails AMQP login | Broken `EXTERNAL` plugin or DN mapping | Check cert DN/SAN mapping + user entry |
| mTLS accepts clients without certs | `fail_if_no_peer_cert=false` or listener config | Review TLS listener options + negative tests |
| Revoked client cert resumes cached TLS session | TLS session cache / open sockets | Review `reuse_sessions`, close sessions, refresh truststore |
| CLI refuses connection after cookie swap | Cookie mismatch across CLI/nodes | Sync secret/permissions via coordinated procedure |
| Node fails rejoin after cookie swap | Mixed cookies or DNS/nodename drift | Sync cookie cleanly; never reset PVCs |
| Shovel bridge stops post-rotation | Broken source/dest URI creds or TLS trust | Check both ends and bridge status |
| Federation link pops up in DR pointing at prod | Unscrubbed production `parameters` imported | Sever/disable links, rotate leaked URIs, scrub exports |
| Queue depth grows after rotation | Consumers stalled on DB, auth errors, or retries | Check Ready/Unacked, consumers, app logs |
| Confirm UNKNOWNs spike | Connections closed mid-publish | Outbox retries + consumer deduplication |
| DR imported definitions yet queues stay empty | Metadata carries no message payloads | Replay outbox/journal or restore cold data |
| Full disk restore fails | Nodename, version, or PVC mismatch | Keep backup immutable; match identity and upgrade path |
| Quorum queue lacks majority | Lost replica members/network, not ACLs | Recover members; separate Khepri vs. queue groups |
| Khepri lacks majority after cluster stop | Peer discovery, OrderedReady, or DNS | Bring sufficient peers online cleanly per runbook |
| RPO fails even with Ready=0 | Missing events before DB commit or expired journal | Reconcile event IDs across outbox and inbox |
| Audit spots over-privileged service user | IAM drift or inherited wildcard roles | Owner review, tighten ACLs, run negative tests |
| Audit claims "zero users" | Ran export with `exclude_users` | Pull internal ACL report + inspect external IdP |
| Expiry monitor shows green yet TLS fails | Valid `NotAfter` yet broken CA/SAN | Monitor full chain & hostname checks, not dates alone |
| Pods Ready yet end-to-end messaging fails | TCP check tests listener only, not business path | Run synthetic canary publish/consume + DB checks |

### 28.1. Anti-patterns during urgent fixes

- Never share full `definitions.json` containing password hashes or Shovel/Federation URIs.
- Never apply `.*` grants "temporarily" without owner and expiry.
- Never disable TLS cert/hostname checks to push a rollout through.
- Never delete users randomly in production without checking owners and dependencies.
- Never swap `.erlang.cookie` Pod-by-Pod without cluster/quorum procedures.
- Never run `rabbitmqctl close_all_connections --global` for a single app password change.
- Never wipe PVCs, reset clusters, or purge DLQs before securing recovery sources.
- Never cite "5 minutes of quiet logs" as proof all old accounts were revoked.
- Never measure business recovery purely by connection count or Pod Ready.

## 29. Acceptance checklists across all three themes

### 29.1. Recovery and data integrity

- [ ] Complete asset inventory covering queue types, replica groups, owners, and stream retention.
- [ ] Business-event RPO/RTO defined and backed by measured RPA/RTA drills.
- [ ] Definitions exports and backups checksummed, encrypted, owned, and retention-managed.
- [ ] Team clearly separates definitions-only from broker message stores and app DB/outbox.
- [ ] N-1 node failover and majority checks verified prior to maintenance.
- [ ] Cold restores or journal replays tested in isolated environments.
- [ ] Raw disk restores preserve exact nodenames, versions, and PVC mappings.
- [ ] Khepri cluster majority and individual quorum/stream majorities verified separately.
- [ ] Classic queue data-owning nodes mapped with explicit DR plans.
- [ ] Publishers use confirms and mandatory returns and recover UNKNOWN states.
- [ ] Consumers ACK after DB commit with idempotent deduplication.
- [ ] DLQ, retention, and backlog accounted for during DR.
- [ ] Drills never corrupt or mutate production data.
- [ ] Post-restore validation runs synthetic canaries and reconciles event IDs/business SLOs.
- [ ] Postmortem action items and next drill dates scheduled.

### 29.2. Secret rotation

- [ ] Every secret has an owner, scope, expiry/rotation policy, and revocation runbook.
- [ ] Passwords, TLS certs, CAs, OAuth/LDAP creds, Erlang cookies, and Shovel URIs classified separately.
- [ ] Zero plaintext secrets in Git, CI logs, shell history, or tickets.
- [ ] New credentials/certs canary-tested prior to full cutover (except emergency leaks).
- [ ] Apps implement clean reload/reconfigure/reconnect paths.
- [ ] Existing AMQP sessions using old secrets inventoried and terminated by deadline.
- [ ] Negative tests confirm revoked users/passwords/client certs fail post-rotation.
- [ ] Broker TLS certs/keys reloaded cleanly across all nodes with verified SAN/issuer handshakes.
- [ ] CA rollovers use safe trust overlap and planned removal without skipping peer checks.
- [ ] mTLS `EXTERNAL` identity mapping and vhost ACLs verified.
- [ ] Erlang cookie never rotated casually without quorum-safe procedures.
- [ ] Kubernetes env vs. projected-mount reload behavior tested end-to-end.
- [ ] Shovel/Federation source/dest identities rotated with exports scrubbed.
- [ ] Outbox/retry/ACK pipelines prevent event loss throughout cutover.
- [ ] Retired secret material purged from old backups/stores per security policy.
- [ ] Emergency rotations capture forensic evidence and security sign-off.

### 29.3. Access reviews

- [ ] Registry links `user → owner → service → vhosts → permissions → expiry`.
- [ ] Zero runtime service users hold unwarranted `administrator` tags.
- [ ] Runtime publishers omit `configure` when topology is pre-provisioned.
- [ ] Runtime consumers hold `read` strictly for required queues.
- [ ] Topic permissions reviewed wherever topic exchanges/protocols apply.
- [ ] Regex anchors and escapes verified; zero unapproved `.*` wildcards.
- [ ] Distinct vhosts isolate separate trust boundaries appropriately.
- [ ] External authN/authZ (LDAP/OAuth) audited against upstream IdPs.
- [ ] Permission changes include session cache/reconnect execution plans.
- [ ] Orphaned accounts, stale grants, and break-glass sessions revoked.
- [ ] Management API, TLS listeners, and Prometheus ports protected at network layers.
- [ ] Kubernetes Secret RBAC blocks unauthorized Pod/user reads.
- [ ] Shovel/Federation accounts omit cluster-wide admin privileges.
- [ ] Positive and negative access tests validate updated ACLs.
- [ ] Audit artifacts omit passwords, private keys, and credentialed URIs.
- [ ] Findings carry owners, approvals, due dates, and passing retests.
- [ ] Audit and DR regressions re-run after every major upgrade.

## 30. Self-assessment questions and answers

1. **Do Definitions JSON files contain Ready/Unacked messages?** — No; they capture schema/topology, not queue payloads.
2. **Does Khepri store quorum queue messages?** — No; Khepri stores metadata while queue messages live in separate Raft/storage directories.
3. **Why doesn't quorum replication replace backups?** — Logical deletions, TTL expiry, and cluster-wide disasters impact replicas alike.
4. **What does a cold raw message backup require?** — Coordinated node/cluster stop, exact nodenames, consistency checks, and restore drills.
5. **When does the RTO clock stop?** — When business messaging SLOs recover, not merely when Pods report Ready.
6. **Does hourly definitions export guarantee a 1-hour message RPO?** — No; message RPO requires data backups or replay journals.
7. **Does publisher confirm UNKNOWN prove the broker rejected the message?** — No; the broker may have persisted it before the confirm dropped—rely on outbox + idempotency.
8. **Can a consumer ACK lost after DB commit trigger redelivery?** — Yes; consumers must deduplicate idempotently.
9. **Does changing a password kill open AMQP sessions automatically?** — No; close or reconnect sessions explicitly.
10. **How do you close all connections for one user via `rabbitmqadmin` v2?** — `rabbitmqadmin close user_connections --username <user>`.
11. **Why are blue-green usernames easier to revoke than in-place password edits?** — They isolate old vs. new traffic by identity, enabling canarying and targeted session closure.
12. **On credential compromise, should you keep the old password as a fallback?** — Never; revoke/rotate immediately per incident policy.
13. **Which secrets can appear inside full definitions exports?** — User password hashes and runtime parameter URIs containing credentials.
14. **Must every broker node restart when rotating TLS server certificates?** — Not necessarily; replace PEM files on disk and clear caches per docs.
15. **What command clears the TLS PEM cache?** — `rabbitmqctl eval 'ssl:clear_pem_cache().'` on each node.
16. **Does clearing broker PEM caches update in-memory Java client truststores?** — No.
17. **When is a CA overlap phase appropriate?** — During routine non-compromise rollovers before switching servers and clients to CA-new.
18. **Should you disable TLS peer verification temporarily to get past rollover errors?** — No.
19. **Does a valid mTLS client cert automatically permit publishing to any exchange?** — No; vhost ACLs and topic authZ still govern access.
20. **What does `EXTERNAL` authentication inspect?** — Client X.509 certificates mapped per plugin/broker configuration.
21. **How does the Erlang cookie differ from AMQP passwords?** — The cookie authenticates Erlang nodes and CLIs for distribution, not application logins.
22. **Can Erlang cookies be rotated node-by-node casually on a live cluster?** — No; follow coordinated cluster procedures.
23. **Does updating a Kubernetes Secret automatically refresh env vars in running containers?** — No.
24. **Does Spring `CachingConnectionFactory` re-authenticate automatically when a vault secret rotates?** — Not out of the box; trigger controlled reconnects or reloads.
25. **What is the order of arguments in `set_permissions`?** — `configure`, `write`, `read` regexes.
26. **Do vhosts isolate CPU load across tenants?** — No; vhosts isolate logical namespaces and ACLs rather than hard hardware quotas.
27. **What does `^$` mean in RabbitMQ permission regexes?** — Matches no normal resource name, effectively blocking that permission class.
28. **What do topic permissions filter?** — Routing keys on topic exchanges per user, vhost, and exchange.
29. **Does the Management `administrator` tag automatically allow `basic.consume` on every queue?** — No; AMQP resource permissions apply separately.
30. **Why isn't `list_users` alone sufficient for access audits?** — You must inspect per-vhost grants, topic permissions, external IdPs, and owner mappings.
31. **Why is `clear_permissions` insufficient during urgent revocations?** — Open connections and authZ caches may retain access temporarily.
32. **What happens to open connections when deleting an internal RabbitMQ user?** — RabbitMQ documentation notes deleting the user closes its connections.
33. **Does Shovel `on-confirm` create an immutable backup?** — No; it moves messages and still requires replay/idempotency planning.
34. **Why run negative permission tests?** — To verify new identities genuinely fail out-of-scope operations.
35. **Is `queue depth = 0` enough to pass a GameDay?** — No; verify event IDs, DB commits, DLQs, and business SLOs.
36. **Why watch lingering old connections after TLS cert rotation?** — They may continue using older TLS sessions until closed/reconnected per policy.
37. **If a restored queue matches the source message count, is data integrity proven?** — No; individual event IDs could still be missing or duplicated.
38. **How should `definitions.json` backups be protected?** — Encryption, RBAC, retention, auditing, and never committing secrets to Git.
39. **When should you rely on external checks instead of broker liveness probes?** — For synthetic end-to-end messaging checks, alarms, and quorum/queue SLOs.
40. **What defines a passing rotation and access review?** — New credentials work strictly within scope, old sessions/credentials are revoked, zero events dropped, and complete audit evidence exists.

## 31. Summary and guiding principles

In production RabbitMQ operations, **recovery drills**, **secret rotation**, and **access reviews** should never run as isolated silos:

- Recovery drills must prove event/data recovery with **real RPO/RTO metrics**, never just healthy quorum or definitions imports.
- Secret rotations must cover the full lifecycle from secret manager to **freshly authenticated connections**, closing legacy sessions while verifying confirms/returns and consumer ACKs/idempotency.
- TLS rollovers require managing **broker PEM caches, SAN/CA trust, Java truststores, and lingering sessions**; Erlang cookies require dedicated cluster control-plane care.
- Least privilege spans **user × vhost × configure/write/read × topic keys**, keeps **Management tags** separate from AMQP ACLs, and covers external IdPs and Shovel/Federation links.
- Every change needs **positive + negative access tests**, secret-safe telemetry, verified backup/replay paths, and accountable owners.
- Safe operations both **strip unnecessary privileges** and **protect every confirmed or journaled business event**.

**Ultimate measure:** after every drill or rotation, your pipeline still processes exact event IDs with zero double side effects, zero legacy users or certificates retain unauthorized access, and your team holds complete audit and recovery proof ready for real incidents.

## References

- [RabbitMQ — Backup and Restore](https://www.rabbitmq.com/docs/backup): definitions vs. message data; cold backup, node identity, raw disk restore.
- [RabbitMQ — Schema Definition Export and Import](https://www.rabbitmq.com/docs/definitions): full exports, transformations, sensitive hashes/runtime parameters.
- [RabbitMQ — Metadata Store / Khepri](https://www.rabbitmq.com/docs/metadata-store): Khepri metadata vs. queue/stream data.
- [RabbitMQ — Khepri Clustering](https://www.rabbitmq.com/docs/metadata-store/clustering): cluster metadata majority and startup/recovery.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): quorum membership, leader recovery, replicated queue durability.
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams): retention, replay, stream members.
- [RabbitMQ — Authentication and Access Control](https://www.rabbitmq.com/docs/access-control): internal users, permissions, topic authorization, revoking users, credential rotation.
- [RabbitMQ — rabbitmqctl Manual](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): `list_users`, `list_permissions`, `set_permissions`, `set_topic_permissions`, and connections.
- [RabbitMQ — rabbitmqadmin v2](https://www.rabbitmq.com/docs/management-cli): user-scoped close connections, CLI and HTTP API actions.
- [RabbitMQ — HTTP API Reference](https://www.rabbitmq.com/docs/http-api-reference): `/api/users/{user}`, `/api/connections/username/{username}`.
- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl): certificate/CA/mTLS, `EXTERNAL`, TLS PEM cache rotation, trust store.
- [RabbitMQ — Troubleshooting TLS](https://www.rabbitmq.com/docs/troubleshooting-ssl): certificate chain, SAN, PEM files/permissions.
- [RabbitMQ — Clustering](https://www.rabbitmq.com/docs/clustering): Erlang cookie, node name, network distribution.
- [RabbitMQ — Kubernetes Cluster Operator](https://www.rabbitmq.com/kubernetes/operator/using-operator): TLS Secret, reload cert, inter-node mTLS, and Operator reconciliation.
- [RabbitMQ — Upgrading](https://www.rabbitmq.com/docs/upgrade): quorum-critical checks, graceful drain, maintenance/rolling changes.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): node health checks vs. application/business monitoring.
- [RabbitMQ — Prometheus Monitoring](https://www.rabbitmq.com/docs/prometheus): broker metrics, queue backlog/Unacked/alarms, and alerts.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): publish/ACK semantics and redelivery.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): reconnection, duplicates, idempotency/outcome uncertainty.
- [RabbitMQ — Shovel](https://www.rabbitmq.com/docs/shovel): cross-broker message movement and acknowledgements.
- [RabbitMQ — Federation](https://www.rabbitmq.com/docs/federation): upstream links, remote identity, and data movement.
- [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/): RabbitTemplate confirms/returns, listener ACKs/reconnection.
- [Spring Boot — AMQP 0-9-1 Integration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): Spring RabbitMQ connection configuration.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): env vs. mounted secret behavior and access controls.
- [Kubernetes — Good Practices for Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/): RBAC, encryption, least privilege.
