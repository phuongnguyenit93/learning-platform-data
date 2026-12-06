# Upgrading Brokers, Clients, Configuration Schemas, and Rollback Plans

> **Chapter:** Operations  
> **Scope:** Apache ActiveMQ Classic and Artemis in Java/JMS systems; upgrading broker versions, client libraries, protocols, broker configurations, and payload schemas; organizing controlled cutovers/rollbacks.  
> **Goal:** Build a pre-upgrade compatibility matrix; choose in-place, rolling, or blue-green based on supported capabilities; maintain producer/consumer compatibility during transitions; preserve durable messages and transactions; define clear stop triggers, rollback criteria, and data recovery steps.

## 1. Upgrading Messaging Means Modifying a Stateful System

A broker is not merely a stateless process whose binary can be swapped and restarted. It manages journals/stores, durable queues, subscriptions, scheduled messages, paging, in-flight deliveries, security identities, client connections, and topology links. A single upgrade can simultaneously alter:

- **Broker runtime:** Java version, broker binaries, protocol handlers, persistence implementation, HA/cluster behavior.
- **Client runtime:** JMS API namespace, provider client, connection factory, transport/protocol, failover/reconnect behavior.
- **Configuration schema:** option names, defaults, valid values, XML elements, plugins, and secret loading.
- **Message contract:** payload schema, application properties, event versions, selectors/filters, and routing assumptions.
- **Operational behavior:** logs/metrics, management APIs, startup scripts, service units, container images, and runbooks.

A successful upgrade must answer four questions:

1. **What is compatible with what?** Which protocols and JMS namespaces can old/new brokers serve to old/new clients?
2. **What data changed?** Will the new broker write its store in a format the old version cannot read?
3. **Which components can roll back independently?** Do producers, consumers, the broker, and payload schemas roll back in lockstep or independently?
4. **What forces a stop or rollback?** Measurable thresholds must be set before widening cutover.

```mermaid
flowchart TD
    I["Inventory broker, client, protocol,<br/>store, config, message schema"] --> C["Compatibility matrix<br/>old/new combinations"]
    C --> R["Rehearse backup + restore<br/>and rollback"]
    R --> E["Expand schema / tolerant consumers"]
    E --> B["Upgrade broker/client<br/>by approved topology"]
    B --> V["Canary + functional / durability checks"]
    V --> G{"SLO and invariants pass?"}
    G -->|"Yes"| W["Widen traffic / complete cutover"]
    G -->|"No"| F["Freeze writes, preserve evidence,<br/>execute rollback or forward-fix"]
```

**Principle:** old binaries, old configuration, and the old data store must be preserved as a **verified recovery bundle**. Having a backup that has never been restore-tested is not a reliable rollback plan.

## 2. Inventory Before Choosing an Upgrade Approach

Do not start by bumping version numbers in Maven or container tags. First assemble an inventory with owners and data sources for each broker/service.

### 2.1. Broker Inventory

| Group | What to Record | Why It Affects Upgrades |
|---|---|---|
| Product/version | Classic vs. Artemis, exact version/build, Java runtime | Dictates upgrade paths and module compatibility |
| Node/topology | Broker name/ID, primary/backup, cluster/network connectors, bridges | Determines rolling capability, maintenance order, and fencing |
| Protocols | OpenWire, Core, AMQP, STOMP, MQTT, HTTP/Jolokia if enabled | Old/new clients may not support the same features |
| Persistence | KahaDB or Artemis journal, paging, large messages, bindings | Dictates backup, store compatibility, and restore |
| Destinations | Queues, topics, anycast/multicast, durable subscriptions | Requires post-upgrade provisioning and routing checks |
| Delivery policies | Redelivery, DLQ, expiry, TTL, scheduled messages | Default changes can alter message behavior |
| Security | JAAS, LDAP, users/roles, ACLs, TLS, certificates | Broker may start while clients fail to connect/send |
| Extensions | Broker plugins, interceptors, transformers, custom login modules | Binaries/APIs may change or break compatibility |
| Runtime | Heap, GC, disk, file descriptors, ports, systemd/container args | Common source of post-upgrade failures even when XML is valid |
| Observability | JMX, management APIs, log formats, exporters, alert rules | Dashboards/automation may break on metric/API changes |

### 2.2. Client and Workload Inventory

For every producer/consumer application, record:

- Spring Boot and Spring Framework versions; Java runtime.
- JMS namespace: `javax.jms` vs. `jakarta.jms`.
- Provider artifact and version; actual protocol in use.
- Broker endpoints, connection factories, and credential/secret sources.
- Connection/session caching or pooling, reconnect/failover options.
- Transaction model: local JMS, separate DB transactions, JTA/XA if used.
- Message types: Text/Bytes/Map/Object, custom converters, headers, and properties.
- Destinations, selectors, durable subscriptions, message groups, and ordering requirements.
- Throughput, concurrency, message size, persistence mode, TTL, and scheduled delivery.
- Business idempotency keys, outbox/inbox, and replay capability.

Never just ask "does the app use JMS?" Two applications both using JMS can differ in namespace, provider, wire protocol, transaction semantics, and extension properties.

### 2.3. Versioned Deployment Manifest

Example of an **internal operations-defined manifest**, not a Kubernetes API or default ActiveMQ schema:

```yaml
service: billing-worker
environment: staging

messaging:
  brokerFamily: artemis
  brokerVersion: "2.x.y"
  clientArtifact: artemis-jakarta-client
  clientVersion: "2.x.y"
  jmsNamespace: jakarta.jms
  protocol: CORE
  destinations:
    - name: billing.commands
      type: ANYCAST
      durable: true
  delivery:
    transactionMode: transacted
    maxDeliveryAttempts: 5
    deadLetterAddress: DLQ
  messageContract:
    schemaName: BillingCommand
    schemaVersion: 3
    eventIdRequired: true

rollout:
  strategy: blue-green
  rollbackWindowMinutes: 30
```

Manifests help review **components that must stay mutually compatible**. Never embed passwords, private keys, LDAP bind secrets, or truststore passwords here; reference secret names/versions in the secret manager instead.

## 3. Compatibility Matrix: Verify Before Changing

### 3.1. Product, Client, and JMS Namespace

A common upgrade failure occurs when code compiles successfully yet fails at runtime to load the provider due to a JMS namespace mismatch.

| Application/Runtime | Common JMS API | What to Check |
|---|---|---|
| Spring Boot 2 / Spring Framework 5 | `javax.jms` | Use a provider client exposing `javax.jms.ConnectionFactory` |
| Spring Boot 3 / Spring Framework 6 | `jakarta.jms` | Use a Jakarta-compatible provider client; never mix `javax.jms`-only clients |
| ActiveMQ Classic 5.x legacy | Typically `javax.jms` | Confirm exact artifact/build and Java baseline |
| ActiveMQ Classic 6.x | Jakarta-based | Check plugin/protocol compatibility and release migration notes |
| Legacy Artemis client | `javax.jms` artifacts/APIs depending on release line | Do not infer from broker version alone |
| Artemis Jakarta client | `jakarta.jms` | Select the artifact released alongside the matching client/broker line |

Artifact names and Java baselines can shift across releases. **Do not use the table above to replace exact-version compatibility checks**; read release notes/migration guides for both sides and compile/integration-test with actual dependencies.

Spring Boot 3 example with the Artemis starter managed by Boot's BOM:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-artemis</artifactId>
</dependency>
```

Spring Boot example with ActiveMQ Classic starter:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-activemq</artifactId>
</dependency>
```

When using Spring Boot dependency management, let the BOM manage versions whenever possible. If overriding a client version, inspect the dependency tree to guarantee **only one JMS API namespace** and the right provider implementation are present.

### 3.2. Broker/Client Matrix

Build an empirical test matrix rather than assuming "same major version":

| Broker | Client | Protocol | State to Prove |
|---|---|---|---|
| Old broker | Old client | Current protocol | Pre-change baseline |
| New broker | Old client | Supported protocol | Ability to keep old clients during rollout |
| Old broker | New client | Supported protocol | Whether clients can deploy ahead of the broker |
| New broker | New client | New/target protocol | Final target state |
| New broker | Old client | Legacy protocol/extensions | Verify headers, auth, transactions, failover |
| Old broker | New client | Legacy protocol/extensions | Verify downgrade/compatibility before cutover |

Each cell needs results covering **real flows**: connect, authenticate, persistent send, receive, commit, rollback, redelivery, selectors, TTL, scheduled messages, DLQ, reconnect, and management. A successful TCP connection only proves transport handshake.

### 3.3. Mixed-Version Clusters Are Not Safe by Default

Never pair brokers of different versions in a cluster/replication pair just because a node "connects." Check version-specific documentation for:

- Broker-to-broker protocol compatibility.
- Cluster topology and bridge compatibility.
- Replication journal compatibility.
- HA activation/failback behavior.
- Rolling upgrade support and allowed concurrent version skew.

Without explicit confirmation, choose a **coordinated maintenance window** or **blue-green migration to a new cluster** rather than guessing with a mixed-version production cluster.

## 4. Choosing a Strategy: In-Place, Rolling, or Blue-Green

| Strategy | Approach | Suitable When | Primary Risk |
|---|---|---|---|
| **In-place** | Stop broker, back up, swap binary/config, restart same instance/store | Single broker, clear maintenance window, supported upgrade path | Downtime; store rollback may be hard if format changed |
| **Rolling** | Upgrade nodes one by one in a topology supporting rolling and documented mixed-version windows | Cluster/HA explicitly supports node-by-node upgrades | Mixed-version incompatibility, client reconnects, topology shifts |
| **Blue-green** | Stand up new broker/cluster in parallel, sync or cut over traffic by plan | Major upgrades, product/protocol changes, DC moves, or large schema changes | Two systems coexisting; requires dual-write/replay control |
| **Client-first** | Upgrade apps/clients before broker | Only when new clients support old broker and protocol | New clients may invoke features unsupported by old broker |
| **Broker-first** | Upgrade broker first, keep old clients | Only when new broker is backward-compatible with all active clients | Runtime/feature differences and client reconnects |

### 4.1. Decision Tree

- **Patch/minor within same product, compatible store format, upgrade guide available:** consider in-place or rolling per HA support.
- **Major version or config/store migration:** prefer environment cloning and rehearsal; consider blue-green.
- **Classic to Artemis:** treat as a **migration between two distinct broker products**, never an in-place binary swap. Verify protocols, destination models, selectors, security, schedulers, DLQs, message properties, and store migration.
- **Mixed-version support uncertain:** do not roll; schedule controlled downtime or blue-green.
- **Unable to restore backup:** not eligible for production upgrade.

## 5. Payload Schemas: Use Expand-and-Contract

Message payload schemas often outlive individual deployments. Consumers may read older messages after producers emit a new version; DLQs may hold messages for weeks; replays may execute with different code versions.

### 5.1. Compatibility Rules When Extending Schemas

Suppose version 1 is:

```json
{
  "eventId": "evt-101",
  "orderId": "ORD-42",
  "amount": 125000
}
```

Version 2 adds `currency` and `source`:

```json
{
  "eventId": "evt-101",
  "orderId": "ORD-42",
  "amount": 125000,
  "currency": "VND",
  "source": "mobile"
}
```

Safe rollout order:

1. **Expand consumers first:** updated consumers read both v1 and v2 schemas; new fields have clear default/optional handling.
2. Deploy updated consumers to all instances, monitoring unknown fields and conversion failures.
3. **Expand producers:** start emitting new fields; keep old fields until no old consumers or old backlogs remain.
4. Watch DLQ, scheduled backlog, retries, and replays; old messages must remain readable.
5. **Contract later:** remove old fields or alter semantics only when no consumer, retention window, or replay path depends on them.

### 5.2. Changes That Commonly Break Compatibility

| Change | Risk | Mitigation |
|---|---|---|
| Adding an optional field | Usually compatible if consumers ignore unknown fields | Provide defaults and test both v1/v2 |
| Adding a required field | Old consumers fail to supply/read it | Expand first, enforce required later |
| Renaming a field | Old consumers cannot find it | Dual-read/dual-write during transition |
| Changing `amount` from number to string | Deserialization/conversion failures | New field/version with controlled migration |
| Changing enum values | Old consumers may reject | Unknown enum fallback or schema versioning |
| Changing field meaning while keeping name | Silent data corruption | Introduce new field/version; never change semantics silently |
| Removing an old field | Replays/old DLQ items fail to parse | Keep backward reader throughout retention window |

**Message schema version is separate from broker version.** Upgrading a broker does not transform JSON payloads or application properties; schema evolution belongs to the producer/consumer contract.

### 5.3. Tolerant Consumer Example with Jackson

```java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

public final class EventCodec {
    private final ObjectMapper mapper = new ObjectMapper()
        .configure(
            DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES,
            false
        );

    public OrderCreated decode(String json) throws Exception {
        return mapper.readValue(json, OrderCreated.class);
    }
}
```

Ignoring unknown fields lets older consumers tolerate newer fields, but it does **not** solve type or semantic changes. For required fields, validate after deserialization and classify permanent schema failures to avoid infinite poison retries.

## 6. Upgrading Broker Configuration as a Versioned Migration

Broker configuration is part of the release artifact and requires review and testing independent of binaries.

### 6.1. Separating Configuration by Product and Version

Example repository layout:

```text
messaging/
  classic/
    5.x/
      activemq.xml
      users.properties.template
    6.x/
      activemq.xml
      users.properties.template
  artemis/
    2.x/
      broker.xml
      bootstrap.xml
      login.config.template
  environments/
    staging/
    production/
  manifests/
    broker-release.yaml
  migrations/
    2026-11-add-expiry-address.md
```

This is a suggested layout, not a broker requirement. Each release should record:

- Binary/image digest and version.
- Deployed config commit/hash.
- Secret references/versions, certificate fingerprints/expiry.
- Java runtime and JVM flags.
- Data directory/store snapshot identifier.
- Client artifact versions and schema contract versions.
- Preflight/rollback rehearsal results.

### 6.2. Config Changes Have Their Own Expand/Contract

Example adding an expiry address in Artemis:

```xml
<!-- broker.xml: EXPAND phase -->
<address-settings>
    <address-setting match="orders.#">
        <expiry-address>ExpiryOrders</expiry-address>
        <max-delivery-attempts>5</max-delivery-attempts>
        <dead-letter-address>DLQ</dead-letter-address>
    </address-setting>
</address-settings>

<addresses>
    <address name="ExpiryOrders">
        <anycast>
            <queue name="ExpiryOrders" durable="true"/>
        </anycast>
    </address>
</addresses>
```

Rollout sequence:

1. Provision the expiry address/queue and required permissions.
2. Deploy new config in staging, send a short-TTL message, and verify expiry routing.
3. Deploy production broker config using the version's supported reload/restart method.
4. Enable producer TTLs after the expiry path is active.
5. Monitor expiry counts/queue age and retention.
6. Only remove old policies once no messages depend on them.

Do not simultaneously alter `max-delivery-attempts`, DLQ, expiry, schedulers, and broker binaries in one shot without tests isolating each cause. Each change needs its own config diff and acceptance criteria.

### 6.3. Validating Configuration Before Starting

There is no single universal validator across all Classic and Artemis versions. Instead:

- Parse/validate XML with tools/schemas shipped with that exact broker version if available.
- Start a **staging instance with the new config and a safe data copy**.
- Read full startup logs for unknown/deprecated options, plugin load failures, missing classes, and permission errors.
- Inspect the management view: acceptors, connectors, addresses, queues, security settings, and HA/cluster status.
- Run send/receive/rollback/TTL/DLQ smoke tests.
- Compare effective runtime config/state against Git config; do not check text files alone.

A broker may ignore or apply defaults for misspelled options depending on parser/version. **Error-free startup does not prove configuration took effect.**

## 7. Upgrading Clients and Dependencies Safely

### 7.1. Managing Dependencies with a BOM

Maven example using Spring Boot parent/BOM:

```xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.x.y</version>
    <relativePath/>
</parent>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-artemis</artifactId>
    </dependency>
</dependencies>
```

Never copy literal `3.x.y` into production; use an approved Spring Boot release. Avoid pinning conflicting `jakarta.jms-api`, provider client, and transitive JMS API versions simultaneously.

For Classic, substitute `spring-boot-starter-activemq` when using the Classic provider and your Boot version supports it. If customizing provider artifacts, inspect the dependency tree and properly exclude duplicate APIs.

### 7.2. Inspecting the Dependency Tree

Maven example:

```bash
mvn -q dependency:tree
```

Review for:

- Only the JMS namespace expected at runtime.
- No two provider implementations competing for auto-configuration.
- No client jars overridden outside the BOM without reviewing release notes.
- No version conflicts across logging/Netty/SSL libraries.
- Custom broker plugins compiled against the right API version.

Gradle equivalents include `./gradlew dependencies` and `dependencyInsight` on JMS/provider modules. Run these in application CI, not on broker hosts.

### 7.3. Never Switch Namespaces Halfway

Spring Boot 2 uses `javax.jms`; Spring Boot 3 uses `jakarta.jms`. This is a package boundary at compile and runtime. Classes like `javax.jms.Message` and `jakarta.jms.Message` are distinct types despite sharing names.

An application cannot "just upgrade the broker" to convert client bytecode from `javax` to `jakarta`. You must rebuild/recompile clients against compatible providers and frameworks, then run integration tests.

### 7.4. Client Config Must Be Rollback-Ready

Spring Boot Artemis configuration example with environment-injected secrets:

```yaml
spring:
  artemis:
    mode: native
    broker-url: tcp://mq.internal.example:61616
    user: ${JMS_USERNAME}
    password: ${JMS_PASSWORD}
```

Classic client uses its own property prefix:

```yaml
spring:
  activemq:
    broker-url: tcp://mq.internal.example:61616
    user: ${JMS_USERNAME}
    password: ${JMS_PASSWORD}
```

Never put both property groups into the same profile and let auto-configuration pick a provider unexpectedly. Each deployment profile needs one explicit provider, and secret versions must be tracked for clean rollback.

## 8. Broker Upgrade Plan: Phases and Gates

### Phase 0 — Lock Scope and Objectives

Document:

- Exact source/target products and versions.
- Upgrade motivation: security fixes, Java baseline, performance, protocols, or features.
- Affected destinations, producers/consumers, and clients.
- Allowed downtime, RTO/RPO, and maintenance window.
- Used features with migration notes: persistence, HA, clusters, plugins, auth, DLQ, schedulers.
- Release owner and stop/rollback authority.

Never upgrade solely because a newer image tag exists; define clear goals and review release notes.

### Phase 1 — Baseline and Backup

1. Record queue depth, in-flight/delivering, consumer counts, DLQ/expiry depth, and oldest message age.
2. Record p50/p95/p99 throughput/latency, broker CPU/heap/GC, free disk/IOPS, and network metrics.
3. Save broker/client configs, plugin artifacts, Java args, TLS certificates, and secret references.
4. Create a store backup using the appropriate broker/filesystem procedure.
5. Test restoring the backup into an isolated instance, verifying destinations and message inventory.
6. Freeze unrelated configuration changes.

### Phase 2 — Staging Rehearsal

Use a production-equivalent snapshot or dataset while handling credentials and sensitive data per policy.

- Upgrade the broker following the exact planned runbook.
- Run the old/new client compatibility matrix.
- Test persistent sends, transaction commit/rollback, selectors, and durable subscriptions.
- Test redelivery, DLQ, expiry, scheduled delivery, paging/large messages.
- Test security: valid/invalid credentials, send/consume ACLs, TLS hostname/trust.
- Test HA/clusters/bridges/failover if used in topology.
- Measure startup, initial recovery, catch-up, and reconnect durations.
- Execute a rollback rehearsal from the new broker back to the old binary/config/store bundle.

**Do not proceed to production without passing the restore rehearsal.**

### Phase 3 — Expand Application Compatibility

- Deploy updated consumers able to read both old and new schemas.
- Wait for all consumer instances to report healthy.
- Deploy updated producers with new fields/features disabled if needed.
- Verify outbox, event IDs, retries, and idempotency.
- Only then enable the new message schema/features.

### Phase 4 — Broker Cutover

Depending on the approved strategy:

- In-place: drain/stop per maintenance plan, back up, swap binary/config, start, verify, open traffic.
- Rolling: only when the exact version pair and topology are **explicitly documented as supported**; upgrade in specified order, verifying each node before proceeding.
- Blue-green: build new cluster, verify security/destinations, sync/replay per plan, shift producers/consumers in batches, keep old cluster read-only or drained per design.

### Phase 5 — Canary and Widen

Shift a subset of traffic or one measurable consumer group:

- Connection/authentication success.
- Publish/consume rates and latency.
- Queue depth/oldest age.
- Redelivery/DLQ/expiry rates.
- DB duplicate/idempotency conflicts.
- Client reconnects and transaction failures.
- Broker CPU/heap/GC/disk/network.
- Cluster/HA state and persistence errors.

Only widen once metrics stay stable across an **observation window long enough** to cover peak load, scheduled messages, and retry windows.

### Phase 6 — Finalize and Close Rollback Window

- Confirm no legacy clients or queue backlogs remain requiring old binaries.
- Lock down schema contracts once retention/replay windows allow.
- Archive snapshot/config hashes, versions, evidence, and post-upgrade baselines.
- Retain rollback artifacts and store backups per retention policy; do not delete them right after canary success.
- Update runbooks, alerts, dashboards, and owners.

## 9. Blue-Green Broker Migration: Cutover Without Unintended Dual-Consume

Blue-green fits major version changes, replacing Classic with Artemis, protocol switches, or infrastructure migrations. However, the new broker **does not automatically hold** pending messages from the old broker.

### 9.1. Choosing a Data Migration Strategy

| Strategy | Transfer Method | Use When | Risks |
|---|---|---|---|
| Drain and switch | Stop producers, wait for old queues to drain, shift consumers/producers to green | Maintenance window exists and backlog can drain | Downtime/long queue drain |
| Bridge/forward | Move messages from old to new broker via supported bridge/connector | Destination-by-destination cutover needed | Duplicates, ordering, loops, and header mapping |
| Outbox replay | Re-emit logical events from durable outbox/event store to green | Authoritative source of truth exists outside broker | Replay volume, duplicates, and ordering |
| Dual publish | Producers send to both brokers briefly | Clear dedupe and reconciliation exist | Two consumers may execute side effects twice |
| Snapshot/store migration | Migrate data store via official tooling and migration path | Only when product/version explicitly supports | Store format, downtime, and consistency |

Never use dual publish merely to "guarantee nothing is lost." If consumers on both blue and green process events, business logic can run twice. Maintain a single consumer owner per logical event, or isolate side effects using idempotency keys and a clear ownership strategy.

### 9.2. Verifiable Drain-and-Switch Sequence

1. Pause/throttle producers via a verifiable control plane.
2. Wait for open producer transactions to finish; record any UNKNOWN publish outcomes.
3. Wait for old queues to drain or transfer backlog using a rehearsed tool.
4. Shut down old consumers once commits/acks finish.
5. Provision green destinations, ACLs, DLQs, expiry, schedulers, and subscriptions.
6. Shift a canary producer to green, send a test event ID, and verify the green consumer.
7. Enable green consumers, then gradually ramp up producers.
8. Keep the old broker closed to writes; never let both sides concurrently own the same business queue.
9. Reconcile event inventory, outbox, and DB side effects before closing cutover.

### 9.3. Bridges Must Prevent Loops and Control Mapping

If using broker bridges/network connectors:

- Explicitly define source → target direction per phase.
- Never accidentally create bidirectional bridges on the same destination without loop prevention.
- Check message properties, JMS headers, priority, expiration, scheduled metadata, and transaction semantics.
- Preserve business `eventId`; do not rely on provider `JMSMessageID` when bridges/re-publishing may generate new IDs.
- Measure bridge pending queues, reconnects, duplicates, and throughput.
- Have a procedure to stop the bridge and reconcile in-flight messages.

Never claim bridges guarantee exactly-once delivery. A forwarded send whose response is lost can still produce duplicates on retry; consumers must be idempotent.

## 10. Store Backups and Data Rollback Boundaries

### 10.1. Backups Must Be Consistent

A broker store may span multiple directories/segments. For Artemis, components typically include journal, bindings, paging, and large messages; for Classic, the persistence adapter/store (e.g., KahaDB) and related configuration.

**Never copy store directories while the broker is writing** with arbitrary filesystem commands and treat it as a consistent backup. Use supported backup/snapshot mechanisms, or cleanly stop the broker and capture all required data plus configs/identity per runbook. Verify restores on an isolated copy.

### 10.2. Rolling Back Binaries Does Not Roll Back the Store

A new version may alter metadata/store state or write records the old version cannot parse. Therefore:

- Keep **old binary + old config + old store snapshot** together as one unit.
- Never start the old binary against a data directory mutated by the new version unless release notes confirm downgrade is supported.
- If rolling back after green/new has accepted writes, explicitly decide how to handle new writes: replay from outbox, reverse-bridge on an allowlist, or manual reconciliation.
- Never blindly restore an old snapshot after production writes have occurred; snapshot rollback can wipe messages committed after backup time.

### 10.3. Restore Rehearsal

A restore test must verify:

1. Spin up an isolated instance matching the snapshot's broker version.
2. Restore data and appropriate config/secret references.
3. Start up and confirm clean store recovery with no corruption.
4. Count destinations, durable subscriptions, and sample message IDs/business IDs.
5. Consume a test set and verify properties/headers.
6. Verify security/ACLs and protocol clients.
7. Record restore duration, errors, and any unrecoverable data.

If message inventory cannot be verified directly, reconcile against an outbox/source of truth before declaring RPO met.

## 11. Rollback: Define Triggers Before Deployment

Rollback is not "if something breaks, revert." It requires pre-agreed triggers, owners, actions, and known data consequences.

### 11.1. Sample Stop/Cutback Triggers

These thresholds are **examples for project teams to calibrate to SLOs**, not ActiveMQ defaults:

| Metric | Sample Trigger | Action |
|---|---|---|
| Connection/auth failures | > 2% over 5 minutes after canary | Stop widening; check credentials/TLS/clients |
| Publish/commit errors | 3× baseline or exceeding error budget | Halt producer rollout; classify UNKNOWN outcomes |
| Consumer processing latency | p99 breaches SLO for 10 consecutive minutes | Stop scaling; inspect broker/DB/GC |
| Queue oldest age | Rising continuously, failing to drain after expected window | Halt cutover; inspect consumers/bridges |
| DLQ/expiry rate | Abnormal spike over baseline | Hold traffic; investigate schema/TTL/redelivery |
| Broker store | Disk/I/O errors or persistence warnings | Freeze writes per runbook; preserve store |
| HA/cluster | Dual active nodes, abnormal replication/bridge state | Trigger incident procedure; do not continue rollout |

Never wait out an observation timer if you detect **split-brain, store corruption, unauthorized access, or data loss**. Those are immediate emergency stop triggers.

### 11.2. Decision Tree

```mermaid
flowchart TD
    A["Post-upgrade canary"] --> B{"Data/security/HA<br/>invariant violated?"}
    B -->|"Yes"| S["Freeze writes / isolate affected node"]
    B -->|"No"| C{"SLO breached?"}
    C -->|"No"| G["Continue widening with monitoring"]
    C -->|"Yes"| D{"Safe to forward-fix<br/>within rollback window?"}
    D -->|"Yes, safe"| F["Fix config/client, preserve evidence"]
    D -->|"No"| S
    S --> R{"Did new store accept writes?"}
    R -->|"No"| RB["Restore old binary + config + store snapshot"]
    R -->|"Yes"| M["Reconcile new writes / outbox / bridge replay"]
    M --> RB2["Roll back only after data reconciliation"]
```

### 11.3. Application Rollback Differs From Broker Rollback

- **Client rollback:** revert app image/libraries/config, verifying namespaces and old broker endpoints still work.
- **Broker config rollback:** restore prior config revision, only if options remain compatible with the running binary.
- **Broker binary rollback:** only when store format permits or paired with restoring the matching store snapshot.
- **Schema rollback:** old consumers must still read emitted payloads; if new producers already emitted required fields/enums, use dual-format/adapters or keep new consumers running.
- **Data rollback:** requires reconciling messages committed since the snapshot; you cannot "undo" broker writes simply by changing a container tag.

## 12. Sample Cutover Runbook

A release ticket should list sequential checkpoints, owners, and evidence.

### Pre-Window

- [ ] Compatibility matrix signed off for broker/client/protocol/Java/JMS namespace.
- [ ] Release notes/migration guides for source and target versions reviewed.
- [ ] Store backup and restore rehearsal PASS.
- [ ] Old binaries, configs, secret refs, certs, and deployment manifests preserved.
- [ ] Old/new client integration tests PASS.
- [ ] Schema expand deployed; consumers tolerant of old/new messages.
- [ ] DLQ, expiry, scheduled messages, and outbox/replay tested.
- [ ] Rollback triggers, decision owner, and maintenance comms finalized.

### During Window

1. Freeze unrelated changes; capture baseline metrics.
2. Trigger producer pause/throttle per control plane.
3. Verify active broker/HA/cluster/bridge state.
4. Take backup/snapshot per runbook; record identifier and checksum.
5. Execute the single selected strategy (in-place, supported rolling, or blue-green).
6. Start new broker; verify logs, store recovery, acceptors/connectors, auth, and topology.
7. Run canary: persistent send, receive, commit, rollback/redelivery, TTL/DLQ/schedule.
8. Cut over producer/consumer groups incrementally; watch queue depth, commit errors, and duplicate effects.
9. If a trigger fires, freeze widening and follow the decision tree.
10. Record timestamps and sign-offs at each gate.

### Post-Window

- [ ] Reconcile `eventId`/outbox against consumer DB side effects.
- [ ] Queue depth, DLQ, expiry, and scheduled backlogs within thresholds.
- [ ] No stray old clients outside approved exemptions.
- [ ] Dashboards/alerts updated for new broker version/config.
- [ ] Capture release evidence and rollback-window owner.
- [ ] Close rollback window only after replay/retention/schema constraints are evaluated.

## 13. Pre-Production Verification Exercises

### Exercise A — Old/New Compatibility

1. Stand up staging brokers on source and target versions per matrix.
2. Run old client against old broker for baseline.
3. Test old client against new broker; check connect/auth/send/receive/commit.
4. Test new client against old broker if required by rollout plan.
5. Test new client against new broker; run all active messaging semantics.

**PASS:** every permitted rollout combination has evidence; unsupported combinations are excluded from the plan.

### Exercise B — Namespace and Dependencies

1. Build the Spring Boot app with the right BOM and provider artifact.
2. Export the dependency tree.
3. Verify zero `javax.jms`/`jakarta.jms` API conflicts.
4. Start the context and verify the right `ConnectionFactory` bean.
5. Send/receive messages against the target broker.

**PASS:** compile/runtime use the exact expected namespace, provider, and protocol.

### Exercise C — Config Migration

1. Copy source config to the target version branch/release folder.
2. Validate schema/options against target version tools/documentation.
3. Start the target broker on an isolated data copy.
4. Compare acceptors, connectors, queues, ACLs, redelivery, expiry, and HA state.
5. Send test messages exercising each changed policy.

**PASS:** effective runtime state matches reviewed config, not merely valid XML parsing.

### Exercise D — Store Restore and Rollback

1. Take a consistent backup from the source broker.
2. Restore into an isolated instance running the source version.
3. Repeat with the target version if the upgrade path allows.
4. Perform the target upgrade on the copy.
5. Test rollback properly: old binary with old store snapshot, never arbitrarily opening the mutated new store.
6. Record restore duration and reconciled event IDs.

**PASS:** able to recover old binary/config/store bundle within RTO and prove sample data intact.

### Exercise E — Schema Expand-and-Contract

1. New consumer reads v1 and v2 schemas.
2. Old producer emits v1; new producer emits v2.
3. Test both old and new consumers in an isolated environment per compatibility matrix.
4. Route a v1 message to DLQ and replay after deploying the new consumer.
5. Test contract (removing fields) only after proving no readers still depend on them.

**PASS:** rollout does not turn old backlog messages into poison messages.

### Exercise F — Redelivery, DLQ, TTL, and Scheduled

1. Roll back a transacted message; measure redelivery delay/count.
2. Exceed retry limit; verify proper DLQ routing.
3. Send a short-TTL message; verify expiry handling.
4. Send a scheduled message; verify it is not dispatched before due time.
5. Restart the broker per failure model; inspect scheduled/pending state.

**PASS:** pre/post-upgrade policies match agreed behavior with no unintended default shifts.

### Exercise G — Blue-Green Cutover Without Dual-Processing

1. Freeze producers and record event ID inventory.
2. Drain or bridge backlog in one designed direction.
3. Cut over consumers/producers via canary.
4. Verify no single logical event is processed concurrently by blue and green.
5. Reconcile outbox/DB and keep blue read-only/drained.

**PASS:** single owner processes each logical event; zero lost or doubled business side effects in tests.

### Exercise H — Rollback After Green Accepted Writes

1. Let green ingest a batch of test events and write DB effects.
2. Simulate a rollback trigger (e.g., commit errors exceeding threshold).
3. Freeze producers and identify committed vs. UNKNOWN events.
4. Reconcile outbox/DB; decide between replay or forward-fix.
5. Only revert to blue after green data is reconciled.

**PASS:** never restore an old snapshot wiping newly committed events; rollback decisions have evidence and ownership.

## 14. Common Operational Pitfalls

| Symptom | Common Cause | Resolution |
|---|---|---|
| App compiles but fails to start | JMS namespace or provider client mismatch with Spring/runtime | Check imports, dependency tree, `ConnectionFactory` type |
| New client connects to old broker but send fails | Protocol features/headers/security mismatch | Check wire protocol and feature matrix |
| Broker starts without loading plugins | Plugin jar/API incompatible with target | Rebuild plugin against target API, check classpath/logs |
| Valid XML yet runtime uses defaults | Renamed/deprecated option or wrong XML section | Compare effective config and startup warnings |
| Old broker cannot open store after rollback | New version mutated/upgraded store format | Restore old store snapshot; never run old binary on new store |
| Queues empty after cutover | Messages still on old broker or bridge/drain incomplete | Inventory source/target, reconcile `eventId` |
| Messages processed twice | Dual consumers, dual publish, bridge retries, or unknown commits | Durable deduplication and single consumer owner |
| Scheduled messages vanish or fire at wrong time | Different scheduler extension/config/clock or persistence | Test provider-specific properties, clocks, and restarts |
| DLQ spikes post-upgrade | Schema/config default/exception behavior changed | Classify poison vs. transient, compare delivery policies |
| Auth failures after cutover | JAAS/LDAP/TLS/role mapping or secret version drift | Test login and send/consume ACLs independently |
| HA pair out of sync | Unsupported mixed versions, network/credentials/disk | Check upgrade matrix and HA pairing |
| Cluster links reconnect continuously | Wrong advertised connector, protocol/security mismatch | Check topology endpoints, TLS, cluster credentials |
| Throughput drops after upgrade | JVM/GC, journal sync, paging, bridge/client pooling | Compare to identical-workload baseline, measure p95/p99 |
| App rollback does not clear errors | Broker/schema changed incompatibly with old clients | Roll back together or maintain compatibility adapters |

## 15. Production Checklist and Official References

### Checklist

- [ ] Exact source/target versions and release notes documented.
- [ ] Broker/client/protocol/JMS namespace matrix executed in staging.
- [ ] Mixed-version cluster/replication used only if explicitly confirmed by target docs.
- [ ] Consistent backup taken covering store, config, plugins, secret references, and certificates.
- [ ] Restore rehearsal PASS with verifiable event inventory.
- [ ] Old binary/config/store snapshot retained as a recovery bundle.
- [ ] Client dependencies managed via BOM with zero JMS API conflicts in dependency tree.
- [ ] Producers/consumers compatible with old/new schemas via expand-and-contract.
- [ ] DLQ, redelivery, TTL, scheduled delivery, selectors, transactions, and durable subscriptions tested.
- [ ] Config schema migration verified via diffs, validation, and runtime effective-state checks.
- [ ] Blue-green bridge/replay has loop prevention, `eventId` idempotency, and single processing owner.
- [ ] Rollback triggers, thresholds, decision owner, and data reconciliation finalized.
- [ ] Old binary never started on a new store without explicit downgrade support.
- [ ] Queue backlog, in-flight, UNKNOWN commits, and outbox reconciled post-cutover.
- [ ] Monitoring/alerts/runbooks updated for new versions, metrics, and management endpoints.
- [ ] Rollback window closed only after replay/retention/schema constraints are evaluated.

### Official References

1. [Apache ActiveMQ Classic — Upgrade Guide](https://activemq.apache.org/components/classic/documentation/upgrading): broker/client upgrades and version-specific compatibility notes.
2. [Apache ActiveMQ Classic — Release Notes](https://activemq.apache.org/components/classic/documentation/): changes, bug fixes, and migration notes per release.
3. [Apache ActiveMQ Artemis — Upgrading the Broker](https://artemis.apache.org/components/artemis/documentation/latest/upgrading.html): upgrade paths, config/data considerations, and compatibility.
4. [Apache ActiveMQ Artemis — Configuration Reference](https://artemis.apache.org/components/artemis/documentation/latest/configuration-index.html): version-specific broker configuration.
5. [Spring Boot — Messaging](https://docs.spring.io/spring-boot/reference/messaging/index.html): starters, JMS configuration, and dependency management.
6. [Jakarta Messaging Specification](https://jakarta.ee/specifications/messaging/3.1/): JMS APIs, headers, transactions, and provider behavior.
7. [Apache ActiveMQ Artemis — Migration](https://artemis.apache.org/components/artemis/documentation/latest/migration.html): considerations when migrating from other brokers/versions to Artemis.

> **Remember:** Upgrading brokers, clients, and message schemas are three coupled changes with different rollback boundaries. Before deploying, prove the **compatibility matrix**, **store restorability**, **consumer compatibility across old/new schemas**, and **cutover without dual-processing**. Once the new broker has accepted writes, a bare binary rollback can lose data or fail to read the store; freeze writes, classify UNKNOWN commits, and reconcile `eventId`/outbox before choosing restore, replay, or forward-fix.
