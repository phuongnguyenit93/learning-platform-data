# Feature Flags and Upgrade Conditions Across Versions

Suppose a three-node RabbitMQ cluster runs `4.2.x`, processing orders through exchanges, quorum queues, and Spring AMQP. You want to upgrade node by node to `4.4.x` without halting the whole system. The first node swaps images and starts, yet logs report a **required feature flag is not enabled**, preventing it from rejoining the cluster. Even when the new container starts, flipping flags prematurely can make older nodes **unable to rejoin**. This is not a Kubernetes scheduler bug or missing package: it is a **state and protocol compatibility issue across RabbitMQ versions**.

This lesson belongs to the **Operations and Upgrades** chapter of the RabbitMQ module, explaining **feature flags**, **compatible/unsupported/required** boundaries, upgrade preconditions across release series, flag enablement order, handling the **Mnesia → Khepri** transition, the role of Erlang/OTP and plugins, plus rolling upgrade or blue-green migration runbooks. Examples tie to RabbitMQ on VMs/Docker/Kubernetes, quorum queues, publisher confirms, consumer ACKs, retry/DLQ, Java Client, and Spring AMQP.

> **Safety principle:** Feature flags are not arbitrary config toggles. Once a flag is enabled, RabbitMQ **does not support disabling it**. Verify **supported upgrade paths**, **source-release stable flags**, **cluster health/quorum**, **compatible Erlang/plugins**, **backups/DR**, and **rollback feasibility** *before* swapping binaries or images. Only after **all nodes** reach the target release and the cluster stabilizes should you enable the target release's new stable flags.

## 1. Learning objectives

After this lesson, you can:

1. Explain why RabbitMQ uses feature flags when a cluster temporarily runs **multiple release versions** during a rolling upgrade.
2. Distinguish states `enabled`, `disabled`, `unsupported` and maturity levels `experimental`, `stable`, `required`.
3. Read `rabbitmqctl list_feature_flags` output, identify missing required flags, and predict why a node refuses to start/rejoin.
4. Understand why `rabbitmqctl enable_feature_flag all` enables **stable** rather than **experimental** flags, and why this action **cannot be rolled back by disabling**.
5. Consult **supported upgrade path** tables rather than assuming every release series upgrades directly to the latest version.
6. Build an upgrade gate ordered **preflight → enable source stable flags → rolling node-by-node → validate → enable target stable flags**.
7. Explain why `4.2 → 4.3+` specifically requires checking `khepri_db`, and when a `3.13 + experimental Khepri` cluster must go **blue-green**.
8. Separate **RabbitMQ broker version**, **Erlang/OTP version**, **third-party plugins**, **client libraries**, and **Kubernetes Operator version** into distinct compatibility checks.
9. Write CLI checklists, hold/rollback criteria, and checks for publisher confirms/consumer ACKs, queue member health, and alarms.
10. Design labs/drills with synthetic data, distinguishing "reverting an image tag" from a **truly viable rollback**.

## 2. What is a feature flag, and why does RabbitMQ need it?

During a rolling upgrade, there is a window where the cluster mixes **old and new version** nodes simultaneously:

```mermaid
flowchart TB
  subgraph C["RabbitMQ cluster — rolling upgrade"]
    A["rabbit@a — old version"]
    B["rabbit@b — new version"]
    D["rabbit@c — old version"]
  end
  A <-->|"Protocol/metadata compatibility"| B
  D <-->|"Protocol/metadata compatibility"| B
  F["Shared feature flags\nKeep behavior compatible across nodes"] -.-> A
  F -.-> B
  F -.-> D
```

A release may introduce new metadata formats, change protocol semantics, or optimize queues/streams. If a new node immediately uses behavior an old node **cannot understand**, the cluster might fail to replicate data or elect leaders safely. The **feature flag subsystem** lets nodes agree on which features/behaviors are safe to activate across mixed versions.

| Without feature flags | Using feature flags properly |
|---|---|
| New node immediately activates new protocol/metadata; old node fails to parse | New node retains compatible behavior while new flags stay disabled |
| Hard to run rolling upgrades without full cluster downtime | Nodes swap one by one along a **supported upgrade path** |
| Cannot separate "code exists" from "safe to use new code" | `supported` yet `disabled` means code is present while behavior stays off |
| Hard to track the point where reverting to old release breaks | Enabling flags establishes a clear **irreversible compatibility boundary** |

**However:** Not every change sits behind a feature flag. Release notes may contain **breaking changes, deprecations, protocol changes, or plugin API changes** requiring separate migration. Thus "flags satisfied" is **necessary**, not **sufficient**, for a safe upgrade.

## 3. States: `enabled`, `disabled`, `unsupported`

When running:

```bash
rabbitmqctl list_feature_flags
```

Key states:

| State | Meaning | Can enable right now? |
|---|---|---|
| `enabled` | Feature flag is already active on the cluster per reported state | No need to re-enable |
| `disabled` | Code/feature is supported yet not activated | **Only when all nodes support it**, cluster is healthy, and approved |
| `unsupported` | At least one node in the cluster **does not recognize/support** the flag | **Cannot enable** until compatible |

Detailed listing command (per current CLI):

```bash
rabbitmqctl -q --formatter pretty_table list_feature_flags \
  name state stability provided_by desc doc_url
```

Where:

- `name`: flag name, e.g., `khepri_db` in releases that carry it.
- `state`: enabled/disabled/unsupported.
- `stability`: required/stable/experimental.
- `provided_by`: RabbitMQ core or a plugin providing the flag.
- `desc`, `doc_url`: description and reference URL. Some flags apply only to certain releases.

**Note:** Output is not fixed across `3.13`, `4.0`, `4.2`, and `4.4`. Flags can **graduate to required**, merge, or vanish once legacy compatibility code is removed. Never compare raw line counts between two releases to declare something broken.

### Simulated output example

```text
name                     state         stability    provided_by
some_existing_flag       enabled       required     rabbit
some_new_stable_flag     disabled      stable       rabbit
newer_release_flag       unsupported   stable       rabbit
experimental_demo_flag   disabled      experimental rabbit
```

The `some_*` and `experimental_demo_flag` names **illustrate states only and are not real flags**. In a mixed-version cluster, a flag known to the new node yet unknown to old nodes can appear `unsupported`. Never run enable commands with placeholder names.

## 4. Stability levels: `experimental`, `stable`, and `required`

| Level | Operational definition | How to handle |
|---|---|---|
| **Experimental** | New/trial feature; may be incompatible for production/future upgrades | Do not auto-enable; read dedicated release docs and test in lab |
| **Stable** | Supported and intended to be enabled after **all cluster nodes** finish upgrading | Review impact + enable in an approved maintenance window |
| **Required** | Feature/behavior now mandatory in this release; old compatibility code may be gone | Must be enabled in the **source release** before stepping up to the requiring release |

RabbitMQ does not promise a flag always turns required after exactly one or two versions. Never invent a rule like "skipping two minor releases works if you just run enable all". Always consult **current supported upgrade path** tables plus release notes.

### Typical lifecycle

```mermaid
flowchart LR
  N["Release N\nfeature introduced stable\n(often disabled post-upgrade)"] --> E["All nodes on N\noperator enables stable flag"]
  E --> T["Release N+1 or later\nflag may graduate to required"]
  T --> R["Legacy compatibility code removed\nold nodes no longer supported"]
```

Key point: **an unenabled stable flag in release N can become required in release N+1**. Skipping the post-upgrade enable step from a prior upgrade can cause the next upgrade to fail **right at startup**, not during client publishing.

## 5. Compatibility rules when joining/rejoining a cluster

RabbitMQ enforces these principles:

1. A flag can be enabled only when **every node in the cluster supports it**.
2. A new node can join/rejoin only if it **supports every flag already enabled in the cluster**.
3. Existing cluster members must also **support flags already enabled on the joining node**.
4. Once enabled, a flag **cannot be turned off**.

Two-node illustration:

```text
Running cluster:
  rabbit@old: version V1, supports A, B
  rabbit@new: version V2, supports A, B, C

Before upgrading all nodes:
  enabled: A, B
  C: unsupported because rabbit@old does not know C
  -> mixed-version can be compatible if upgrade path supports it.

If a standalone new node has C ENABLED:
  old node does not know C
  -> cannot assume the new node can join the old cluster.
```

**Never enable a new flag on the first upgraded node while peers remain on the old version.** Never treat `RabbitmqCluster.spec.replicas: 3` or `kubectl get pod Ready` as proof that flags match compatibility states.

## 6. Irreversibility rule: enabling is not toggling

Proper commands:

```bash
# Read-only:
rabbitmqctl list_feature_flags

# Mutates state; requires healthy cluster and change approval:
rabbitmqctl enable_feature_flag <real-flag-name>

# After impact review: enable all unenabled STABLE flags.
rabbitmqctl enable_feature_flag all
```

Once enabled, RabbitMQ **provides no supported equivalent of `disable_feature_flag`** to revert to old state. `all` selects **stable flags only** and **does not** enable experimental flags; nevertheless, in versions where `khepri_db` is stable, `all` **can immediately trigger the Mnesia → Khepri metadata store migration**. That is a major architectural shift—never run it just to "clear dashboard warnings".

**Rollback risk point:** After enabling target-release flags, older nodes lacking support **cannot rejoin**, even if you revert binaries/images. Some metadata/data migrations make downgrades **unsupported** even before enabling target flags. Define your **rollback window** before the enable checkpoint.

## 7. Why do fresh nodes and upgraded nodes have different flag states?

When RabbitMQ initializes a **brand-new node that has never booted before**, it enables **all default stable flags**. When an existing node with a data directory/feature-flag state upgrades its binary, **newly introduced flags absent from the old release typically remain disabled** until the operator explicitly enables them post-rolling-upgrade.

| Scenario | Typical state |
|---|---|
| Freshly initialized `4.2` cluster | Default 4.2 stable flags already enabled |
| `4.1` cluster with existing PVC upgraded to `4.2` | New 4.2 flags may stay disabled post-upgrade |
| Brand-new `4.4` node with empty volume | Default 4.4 stable flags enabled |
| Swapping image on a Pod with a `4.2` PVC to `4.4` | Node retains prior feature flag state on the old data directory |
| Deleting PVC to "refresh flags" | **Data/node identity loss risk**, not a valid flag fix |

### The `RABBITMQ_FEATURE_FLAGS` environment variable

RabbitMQ provides `RABBITMQ_FEATURE_FLAGS` to **customize initial startup** of a **completely fresh node**; it **is evaluated only on first boot** and never alters flag state on nodes with existing persistent data. It exists for special cases like adding a newer-version node to an older cluster, not as a substitute for `rabbitmqctl enable_feature_flag`.

**Never paste arbitrary flag lists into Kubernetes manifests or wipe PVCs to force this variable.** When joining an existing cluster with members/data, rely on real node state and compatibility checks.

## 8. Distinguish four dimensions of compatibility

Upgrading RabbitMQ requires passing **multiple independent check gates**:

| Compatibility type | Must verify | Failure example if skipped |
|---|---|---|
| **RabbitMQ release path** | Can source upgrade directly to target? | Direct `4.0 → 4.4` rolling upgrade unsupported |
| **Feature flags** | Are target's required flags enabled in source? Are new flags held off? | New node refuses to boot; old node fails to rejoin |
| **Erlang/OTP** | Which OTP versions do source and target support? | Broker fails to start despite package/image install |
| **Plugins** | Are bundled/community plugins target- and API-compatible? | Plugin boot failure, missing exchange types |
| **Data/metadata storage** | Khepri, queue types, deprecated features, live data | Khepri migration error or removed classic mirroring |
| **Client/app behavior** | AMQP 0-9-1/1.0, Java Client/Spring AMQP, reconnect/ACK | Client retry storms, duplicate side effects |
| **Deployment operator** | StatefulSet lifecycle, Operator CRD/version, PDB/volumes | Empty new PVCs, stuck Pods, quorum loss |

**Feature flags enabled does not mean release notes were satisfied.** Likewise, a matching Erlang version cannot rescue a quorum queue lacking majority or storage headroom.

## 9. Supported upgrade path matrix across release series

Per RabbitMQ **4.4** **rolling/in-place upgrade** docs, currently supported direct paths include:

| Source release series | Direct supported targets | Notes |
|---|---|---|
| `4.3.x` | `4.4.x` | Check source stable flags, Erlang, plugins, release notes |
| `4.2.x` | `4.3.x` or `4.4.x` | **Khepri must be enabled/migrated** before 4.3+ target |
| `4.1.x` | `4.2.x` | Then upgrade onward to 4.3/4.4 |
| `4.0.x` | `4.1.x` or `4.2.x` | From 4.2 onward to 4.3/4.4 |
| `3.13.x` | `4.0.x`, `4.1.x`, or `4.2.x` | **Experimental Khepri 3.13** cannot upgrade in-place to 4.x |
| `3.12.x` | `3.13.x` | Needs intermediate step before 4.x |
| `3.11.18` | `3.12.x` | Docs list minimum patch for this branch |
| `3.10.x` | `3.11.x` | Step through allowed branches |
| `3.9.x` | `3.10.x` | Very old versions need dedicated planning |
| `3.8.x` | `3.9.x` | Only if still supported/DR ready |
| `3.7.18` | `3.8.x` | Legacy migration; consider blue-green |

**This table is a snapshot of 4.4 release docs, not a perpetual promise.** For real projects, always open [Upgrading RabbitMQ](https://www.rabbitmq.com/docs/upgrade) and release notes for your **exact source/target versions**. Never extrapolate post-4.4 or EOL versions into the table by guesswork.

### Illustrative upgrade paths

```text
Supported:
  4.3.x -> 4.4.x
  4.2.x -> 4.4.x
  3.13.x -> 4.2.x -> 4.4.x
  4.0.x -> 4.2.x -> 4.3.x
  3.12.x -> 3.13.x -> 4.2.x -> 4.4.x

NOT a supported direct rolling path:
  4.0.x -X-> 4.4.x
  4.1.x -X-> 4.3.x
  3.12.x -X-> 4.4.x
```

**Some edges allow skipping release series** (e.g., 4.2→4.4 or 3.13→4.2), so "must increment strictly by one minor" is also inaccurate. **Skip only where an official arrow/edge exists**, never by arithmetic rules on version numbers.

### Patch upgrades

Within the **same release series** (e.g., 4.2.0→4.2.5), RabbitMQ supports rolling upgrades across patch releases without stopping at every intervening patch. Still check **security fixes, Erlang compatibility, plugin binaries, and release notes**; never skip health/quorum checks for patch upgrades.

## 10. Standard feature-flag ordering in a rolling upgrade

```mermaid
flowchart TD
    S["Cluster on SOURCE version"] --> H{"Healthy? quorum, disk, alarms, plugins"}
    H -->|No| FIX["STOP: fix source cluster"]
    H -->|Yes| U{"Supported path & valid Erlang/OTP?"}
    U -->|No| BG["Choose intermediate release or blue-green"]
    U -->|Yes| PRE["List source flags;\nreview & enable missing stable flags"]
    PRE --> VERIFY["Verify source flags enabled,\nall nodes reachable"]
    VERIFY --> ROLL["Rolling upgrade ONE NODE AT A TIME\nwait for rejoin/catch-up"]
    ROLL --> ALL{"All nodes on target + cluster healthy?"}
    ALL -->|No| HOLD["STOP, triage / rollback runbook"]
    ALL -->|Yes| POST["Review & enable TARGET stable flags"]
    POST --> FINAL["Verify states + data correctness + SLO\nRecord irreversible checkpoint"]
```

Two common mistakes:

1. **Before the first node:** the source cluster must have all **stable flags needed for the upgrade** enabled; for 4.2→4.3/4.4, that includes deliberately completing Khepri migration.
2. **While mixed-version:** **do not** enable new target-release feature flags (old nodes may mark them unsupported). Wait until **all nodes** finish upgrading and verify stability/quorum before enabling.

The final step is the **feature-flag activation checkpoint**: past here, downgrades or old-member rejoins may no longer be possible. Execute only once change owners confirm the new release and applications are healthy.

## 11. Khepri: the special flag to understand across 4.2 → 4.3+

`khepri_db` is not a minor optimization flag. It switches the **metadata store** (schemas/definitions metadata) from **Mnesia** to **Khepri**, a Raft-based metadata store. This touches cluster membership, vhosts, exchanges, bindings, and queue metadata, and cannot be undone via normal rollback.

| RabbitMQ version | Khepri status regarding upgrades |
|---|---|
| **3.13** | Khepri is **experimental** only; clusters with experimental Khepri enabled **cannot upgrade in-place to 4.x** |
| **4.0–4.1** | Khepri officially supported under feature flag `khepri_db`; test deliberately before switching |
| **4.2** | Khepri is the **default for newly created clusters**; upgraded clusters may stay on Mnesia until enabled |
| **4.3+** | Khepri is **required/always enabled**; Mnesia-based 4.2 clusters must migrate **before** upgrading |

For a long-lived cluster on 4.2:

```text
Current 4.2 cluster (Mnesia metadata)
        |
        | 1) check quorum/health, backup, maintenance window
        v
rabbitmqctl list_feature_flags
        |
        | 2) enable stable flags, including khepri_db
        v
rabbitmqctl enable_feature_flag all
        |
        | 3) wait for schema/metadata migration to succeed,
        |    verify whole cluster runs Khepri
        v
4.2 Khepri cluster
        |
        | 4) rolling upgrade along supported path
        v
4.3.x or 4.4.x cluster
```

**Do not run this blindly as a script.** On 4.2, if `khepri_db` is disabled, `enable_feature_flag all` can **start migration immediately**, consuming extra CPU/memory/network/IO. Schedule a dedicated maintenance window, test in staging with realistic metadata volumes, have a backup/DR plan, and obtain owner approval.

### Migration mechanism and traffic impact

During Mnesia→Khepri migration, RabbitMQ syncs membership and metadata records. Most work occurs online, yet **there is a brief phase blocking metadata writes / pausing certain operations** to finalize synchronization. Publishers/consumers or declare/binding operations may time out in that window. Never estimate that window as zero simply because queue message throughput is low.

Practical steps:

1. Verify all nodes are 4.2 in the same cluster with zero partitions.
2. Check metadata size: vhosts, connections, exchanges/queues/bindings, policies/users, operator reconciliation activity.
3. Reduce topology declare/delete churn during migration; avoid mass queue creation campaigns.
4. Ensure client retries/backoff and outboxes handle timeouts cleanly.
5. Enable the flag in a **monitored window**; confirm command success and post-state.
6. Monitor RabbitMQ logs, cluster metadata, queue/stream quorum, publisher returns/confirms, and consumer ACKs.
7. Never start a 4.3/4.4 rolling upgrade if migration hit errors or health is unstable.

**Once Khepri is enabled, there is no supported path to "switch back to Mnesia".** Internal rollback handles certain failures *mid-migration*, which **does not allow operators to disable Khepri after migration finishes**. Reverting to Mnesia typically requires a proper **blue-green data migration**.

## 12. Special case: 3.13 with experimental Khepri

RabbitMQ 3.13 offered **experimental** Khepri support, yet major changes in RabbitMQ 4.0's Khepri implementation mean 3.13 clusters with **experimental `khepri_db` enabled** have no **in-place rolling upgrade** path to RabbitMQ 4.x.

```mermaid
flowchart LR
    OLD["3.13 + experimental Khepri ON"] --x BAD["In-place 4.x unsupported"]
    OLD --> NEW["Provision fresh 4.x cluster\n(blue-green)"]
    NEW --> MIG["Import definitions\nFederation/Shovel/relay"]
    MIG --> CUT["Cut over clients, drain, verify"]
```

**Do not try "fixing" it by disabling the flag on 3.13**: RabbitMQ does not support disabling flags. Use **blue-green**: spin up an independent target cluster, import definitions, and move message workloads via Federation/Shovel or application outboxes; design RPO/RTO, retention, ordering, and dedupe explicitly.

### Also check RabbitMQ 4.0 breaking changes

RabbitMQ **4.0 removed classic queue mirroring**. If a 3.13 cluster still uses classic mirrored queues/`ha-mode` policies, "enabling all flags" will not preserve legacy HA. Migrate to **quorum queues or streams** per workload—typically creating new queues and cutting over, since queue types cannot change in place. Test durable routing, TTL/DLX/retries, publisher confirms, and consumer ACKs. This is a **separate breaking change** from `khepri_db`.

## 13. Erlang/OTP: prerequisite outside feature flags

RabbitMQ runs on Erlang/OTP. Each RabbitMQ release supports **a specific OTP version range**. When upgrading from source to target, check the official compatibility matrix **for the target**, never assuming "newest OTP always works" or "current OTP on source works on target".

| Step | Question to check |
|---|---|
| Source | Which OTP version is RabbitMQ running right now? |
| Target | What OTP minimum/maximum does target RabbitMQ require? |
| Overlap | Does one OTP version satisfy both source and target? |
| Packages/images | Do Apt/RPM/Docker images bundle compatible OTP libraries and OpenSSL? |
| Cluster | Were nodes tested across the planned mixed-version window? |
| Rollback | Does the new OTP version still run the old RabbitMQ version? |

```bash
# Read-only diagnostics; exact output varies by CLI/version:
rabbitmq-diagnostics status
rabbitmqctl cluster_status
```

`rabbitmq-diagnostics status` displays broker/Erlang release details, paths, and Erlang VM state. On Docker/Kubernetes, verify **OCI image digests** and image release notes, as images bundle different Erlang and OS builds. Check [Erlang Version Requirements](https://www.rabbitmq.com/docs/which-erlang) before every upgrade.

**Never hardcode an OTP list into multi-year runbooks.** Pin exact versions inside **each specific change record**, alongside the date official sources were checked and image/package checksums/digests.

### Why verify exact patches, not just major OTP

RabbitMQ 4.4's Erlang compatibility docs list differing **Erlang 27, 28, 29** support across 4.2/4.3 patches. Some older 4.2/4.3 patches warn specifically against **rolling-upgrading Khepri clusters from Erlang 27 to Erlang 28**, even though Erlang 28 works for **fresh clusters** on that patch. Checklists must cross-check **exact RabbitMQ patch + Erlang patch + active metadata store**, rather than assuming "RabbitMQ 4.x and Erlang 28" suffices. Where docs state "new clusters only", do not run in-place OTP upgrades ignoring that caveat.

## 14. Plugin compatibility and plugin-provided feature flags

Plugins bundled with the broker distribution are compiled with that release and compatible with it. **Third-party/community plugins** require separate compatible builds and testing; never copy an old `enabled_plugins` file assuming every plugin still loads.

Risk types:

| Plugin/feature | Potential upgrade issue | Prevention |
|---|---|---|
| `rabbitmq_management` | UI/API format changes, stale browser cache | Verify UI/API; clear browser cache post-upgrade |
| `rabbitmq_prometheus` | Metric names/families/labels change | Test PromQL/Grafana alerts |
| `rabbitmq_shovel` / Federation | Link versions, URI/auth/protocol compatibility | Drill relay/backlog/duplicates |
| `rabbitmq_stream`/stream client | Protocol/consumer replay semantics differ | Test stream offsets/retention/ACL |
| Consistent-hash/custom exchange | Plugin type fails to load or binary breaks | Verify plugins pre-restart; topology audit |
| Custom auth/backend | API/OTP dependencies change | Auth/TLS contract and smoke tests |

Feature flags with a plugin in `provided_by` must be tracked in the **plugin inventory**. If a plugin changes or disappears on one node, flag state and compatibility may diverge unexpectedly. Specifically, **never disable a plugin providing an exchange type currently in use** while live traffic flows through those exchanges.

```bash
rabbitmq-plugins list -e
rabbitmqctl -q --formatter pretty_table list_feature_flags \
  name state stability provided_by
```

Pre-upgrade, record a **controlled inventory**: third-party plugin names/versions, artifact checksums, permissions, and vhosts/exchanges using them. Never assume a plugin lacking feature flags is automatically compatible.

### Feature flags differ from deprecated-feature controls

RabbitMQ also provides a **Deprecated Features subsystem** flagging behaviors slated for removal (such as classic queue mirroring on the way to 4.0). It follows a similar concept yet **is not the same check as `list_feature_flags`**:

```bash
# List deprecated features in the current release:
rabbitmq-diagnostics list_deprecated_features

# Nonzero exit code when deprecated features in use are detected
# (detection coverage varies per feature):
rabbitmq-diagnostics check_if_any_deprecated_features_are_used
```

These checks surface pre-upgrade risks, yet **cannot detect every usage** (e.g., certain global QoS uses). Combine them with static config/code reviews and release notes; never treat "no deprecated features detected" as full proof all apps are ready.

## 15. Client compatibility: Java Client and Spring AMQP

During rolling upgrades, RabbitMQ brokers shift endpoints/leaders or close TCP sockets as nodes restart. **Client compatibility** encompasses:

- **AMQP 0-9-1 Java Client** version tested against target RabbitMQ.
- **Spring AMQP/Spring Boot** dependencies and configs for publisher confirms, returns, listener acknowledgements, and retry/DLQ.
- **TLS versions/cipher suites**, certificate CN/SAN, auth mechanisms, and vhost permissions.
- **Connection recovery**: reconnecting to a live RabbitMQ node/Service in the **same cluster**, never mixing endpoints from two independent clusters.
- **Publisher outcome unknown**: losing a socket before confirm does not prove the broker missed the publish.
- **Consumer redelivery**: crashing/restarting before ACK can redeliver; event IDs/idempotency remain mandatory for critical business side effects.
- Queue types, quorum majority/leader election, deprecated semantics (e.g., global prefetch in newer RabbitMQ 4.x), and client-side backpressure.

### Sample Spring Boot 3.5 config for smoke testing

```yaml
spring:
  rabbitmq:
    addresses: ${RABBITMQ_ADDRESSES:rabbitmq-a:5672,rabbitmq-b:5672,rabbitmq-c:5672}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: ${RABBITMQ_VHOST:/}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 20
```

**This is a lab-cluster sample only, not a production security configuration.** In production, enable AMQPS/TLS, verify certificates, and keep credentials out of Git/logs. Client `addresses` must point to **the same RabbitMQ cluster**; in blue-green setups, separate the two clusters into distinct connection factories/service discovery scopes.

### Smoke tests you must not skip

1. Send a synthetic event with a stable `eventId` to the exchange with the right routing key.
2. Await **publisher confirm ACK** while confirming **zero mandatory returns**.
3. Consumer receives, applies an idempotent side effect in test data, and ACKs after commit.
4. Restart **one RabbitMQ node** per runbook; measure reconnects/UNKNOWN confirms/redeliveries.
5. After rejoin, inspect queue/stream status, outbox pending, DLQ/retry backlog, and duplicates.

**Never use `messages_ready=0` or publisher confirm ACK alone** as proof a business event succeeded.

## 16. Pre-upgrade preflight checklist

Never begin by bumping a Docker tag or running `apt upgrade`. A production checklist requires **evidence** for every gate:

| Gate | Must collect | If unmet |
|---|---|---|
| **Version path** | Exact source/target versions, supported upgrade table, release notes | Stop; add intermediate release or blue-green |
| **Erlang/OTP** | Running OTP + target supported range, image/package match | Stop; prepare OTP upgrade |
| **Feature flags** | `list_feature_flags name state stability` on cluster | Enable source stable flags while healthy; investigate any `unsupported` |
| **Metadata store** | Current Mnesia/Khepri; 4.2→4.3 requires Khepri | Plan standalone Khepri migration first |
| **Cluster health** | Running nodes, partitions, alarms, FD/memory/disk | Heal source cluster first |
| **Quorum/streams** | Queue leaders/members, minority/critical nodes, catch-up status | Do not stop nodes needed for majority |
| **Load/headroom** | Publish/ACK rates, backlog/age, disk I/O, node RSS, CPU, connection churn | Shed load/scale capacity first |
| **Plugins** | Bundled + third-party lists/versions, exchange types, auth providers | Halt without compatible builds |
| **Clients** | Java/Spring versions, reconnect strategy, confirms/returns, idempotency | Run tests first |
| **Data safety** | Definitions backup, message backup/DR, outbox replay, verified restore | Do not upgrade |
| **Security** | TLS/secrets, least privilege, changed cipher/auth mechanisms | Fix to avoid mass reconnect failure |
| **Change management** | Owner, maintenance window, alerts, rollback/cutover plan | Insufficient control |

### Saving evidence

```text
Upgrade plan ID : RMQ-UPG-2026-001 (illustrative)
Environment     : staging-3node
Source          : 4.2.x + Erlang OTP <actual>
Target          : 4.4.x + Erlang OTP <supported>
Path verified   : official upgrade table checked on <date>
Source flags    : stable enabled? true/false, attach CLI snapshot
Khepri          : enabled? migration completed?
Nodes           : rabbit@a/rabbit@b/rabbit@c
Queue replicas  : critical queues, 3 members, healthy/critical list
Alarms          : none
Plugins         : inventory + compatible builds
Backups         : restore drill ID + RPO/RTO
App baseline    : confirmed/s, returned/s, ACK/s, p95/p99, DLQ, age
Owner/rollback  : on-call + approved procedure
```

**Never record passwords, Erlang cookies, bearer tokens, TLS private keys, or raw customer payloads in change records.** Logging "source flags" is controlled metadata, while definitions backups contain config/credential-derived data requiring secure storage.

## 17. Read-only commands to collect evidence per node

From a running RabbitMQ node with CLI permissions:

```bash
# Broker + Erlang runtime, memory/disk, ports, paths:
rabbitmq-diagnostics status

# Cluster membership, running nodes, partitions:
rabbitmqctl cluster_status

# Alarms impacting publishers:
rabbitmq-diagnostics alarms

# Feature flags including stability and plugin provider:
rabbitmqctl -q --formatter pretty_table list_feature_flags \
  name state stability provided_by

# Plugin inventory:
rabbitmq-plugins list -e

# Sample quorum queue in vhost /:
rabbitmq-queues quorum_status -p / orders.created.q

# Whether this node is quorum-critical:
rabbitmq-diagnostics check_if_node_is_quorum_critical
```

When deployed on Kubernetes via the RabbitMQ Cluster Operator, do not edit the StatefulSet directly:

```bash
kubectl -n messaging get rabbitmqcluster orders-rmq -o yaml
kubectl -n messaging get statefulset,pods,pvc,pdb -o wide
kubectl -n messaging get events --sort-by=.metadata.creationTimestamp

# Read-only status inside a Ready Pod:
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmqctl -q --formatter pretty_table list_feature_flags \
  name state stability provided_by
```

**Never rely on a single node if the cluster is partitioned or peers are unreachable.** Verify all running members and cross-check outputs; in healthy clusters, feature flags are cluster state, yet disconnected/failed nodes may be incompatible upon rejoin.

### Checking from the UI

In the RabbitMQ Management UI, **Admin → Feature Flags** lists flags and allows enabling them with proper privileges. Production must restrict flag-admin permissions because enabling changes a **permanent compatibility boundary**. Best practice executes via reviewed runbooks rather than ad-hoc clicking on a live critical broker.

## 18. Three-node rolling upgrade: step-by-step workflow

Example cluster `rabbit@a`, `rabbit@b`, `rabbit@c` with 3-member quorum queues and source stable flags already enabled.

### Phase A — Before the first node

1. Verify supported path, Erlang/OTP matrix, and source→target release notes.
2. Verify **source** stable flags are enabled; if missing, **complete enabling/migration first**.
3. Back up definitions and data using a tested RabbitMQ-consistent process; confirm outbox/replay plans.
4. Ensure **3/3 nodes are healthy**, queue/stream members caught up, with **zero** memory/disk alarms or network partitions.
5. Capture baseline metrics over a representative window: publish confirm latency, consumer ACK/s, Ready/Unacked, DLQ/redeliveries, quorum/leaders, node disks.
6. Pick the first node; confirm stopping it **does not cost any queue its majority**.
7. Check cache/temp capacity, PV storage, image tags/checksums, backup credentials, and rollback windows.

### Phase B — One node at a time

```mermaid
sequenceDiagram
    participant O as Operator/On-call
    participant A as rabbit@a (new)
    participant B as rabbit@b (old)
    participant C as rabbit@c (old)
    O->>B: Check healthy, quorum, alarms
    O->>C: Check healthy, quorum, alarms
    O->>A: Stop one node (graceful)
    Note over B,C: 2/3 quorum continues
    O->>A: Install target version + supported Erlang
    A->>B: Rejoin mixed-version cluster
    A->>C: Sync metadata + queue/stream replicas
    O->>A: Verify cluster_status/health/flags
    Note over A,B,C: Only after healthy, repeat for next node
```

At each node:

1. Run quorum-safe drain/preStop checks; where supported, the Operator uses guardrails and commands like `rabbitmq-upgrade await_online_quorum_plus_one` to reduce the chance of stopping a quorum-critical node.
2. **Stop exactly one node** (via your deployment's service manager/Operator); never force-kill the entire cluster together.
3. Preserve **node identity, data directory/PVC, and Erlang cookie** per runbook. Never delete a PVC to "make a clean 4.4 node".
4. Swap RabbitMQ image/package and Erlang if required; **never** upgrade all nodes simultaneously.
5. Start the node; wait for cluster rejoin and queue/stream member catch-up.
6. Inspect `cluster_status`, node logs, alarms, and metrics; verify old nodes remain healthy and clients healthy.
7. **Do not enable new target-release flags** while any old source node remains.
8. Advance to the next node only once both the upgraded node and remaining peers are healthy.

**One upgraded node does not finish the upgrade.** Mixed-version operation is a **bounded transition state**, not something to leave running for weeks. RabbitMQ guarantees compatibility along **supported upgrade paths**, not arbitrary version combinations.

### Phase C — After the final node

1. Read running versions across the entire cluster; confirm **all** nodes run the target release.
2. Check queue/stream leader/member placement, catch-up, alarms, network partitions, and traffic/drain state.
3. Re-run smoke tests for confirmed+routable publishing and consumer ACK+business success.
4. Compare before/after baselines for p95/p99, errors, redeliveries, disk/CPU/memory, and backlog oldest age.
5. **Only after the steps above:** review/enable the target release's **new stable flags**:

   ```bash
   rabbitmqctl -q --formatter pretty_table list_feature_flags \
     name state stability provided_by

   # IRREVERSIBLE CHANGE, only after approval:
   rabbitmqctl enable_feature_flag all

   # Re-read state afterwards:
   rabbitmqctl -q --formatter pretty_table list_feature_flags \
     name state stability provided_by
   ```

6. Record in the change ticket: newly enabled flags, versions, **irreversible checkpoint** timestamp, and evidence.
7. Re-verify traffic, schemas/topology, and producer/consumer correctness post-enable.
8. Close the change only when SLOs and data reconciliation pass; never stop at "all Pods Ready".

### When a node is unhealthy after a step

**STOP.** Never proceed to upgrade a second node hoping "upgrading the whole cluster will clear the error". That can destroy quorum and turn a small fault into an outage. Classify the issue: incompatible flags, Erlang/OTP, plugin crash, peer discovery, node identity, Khepri metadata, disk, TLS, or quorum status. See the troubleshooting runbook below.

## 19. Upgrading on Kubernetes/Cluster Operator

With the RabbitMQ Cluster Operator, edit the **`RabbitmqCluster` custom resource** (image/version field per installed CRD) so the Operator reconciles the StatefulSet; never edit Operator-managed resources directly.

### Illustrative diff example

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: RabbitmqCluster
metadata:
  name: orders-rmq
  namespace: messaging
spec:
  replicas: 3
  image: rabbitmq:4.4-management
  persistence:
    storage: 100Gi
  resources:
    requests:
      cpu: "2000m"
      memory: 4Gi
    limits:
      cpu: "4000m"
      memory: 4Gi
```

This is a **syntax/concept sample**, not a production-ready change: production must pin **exact patch + digest** images and verified Operator/CRD versions; persistence, TLS, affinity, Service, and config specs must never be accidentally stripped by an abbreviated manifest. When upgrading from a source unable to jump directly to 4.4, upgrade through **4.2** first per the matrix.

### Before modifying the resource

```bash
kubectl config current-context
kubectl -n messaging get rabbitmqcluster orders-rmq -o yaml
kubectl -n messaging get statefulset,pods,pvc,pdb -o wide
kubectl -n messaging get events --sort-by=.metadata.creationTimestamp
```

After deploying via your approved pipeline/IaC, monitor **one Pod at a time** (StatefulSet rolling updates typically terminate the highest ordinal Pod first), preStop/quorum guards, readiness, volume reattachment, and member catch-up. With RabbitMQ **4.3+ Khepri**, pay attention to StatefulSet `podManagementPolicy: Parallel` to avoid startup deadlocks if readiness waits on metadata majority; verify Operator versions and upgrade procedures.

### Never ignore PVC lifecycles

Recreated Pods during upgrades must retain the **volumes holding old RabbitMQ state**. Deleting PVCs or renaming the StatefulSet makes the broker treat nodes as brand new, losing quorum membership/data. If a PVC sticks in `Multi-Attach`, resolve CSI/fencing rather than deleting data to push the rollout forward.

### PDBs and quorum

`PodDisruptionBudget` limits **voluntary evictions** yet **does not check Raft majority for every queue**. Pair PDBs with RabbitMQ quorum-aware preStop/checks; never set `maxUnavailable: 2` on a three-node cluster just to speed up rolling upgrades. If one node is already unavailable, **halt the upgrade** to restore headroom first.

## 20. Pause conditions and rollback: before vs. after enable

A rollback plan must separate **two phases**:

| Phase | What is possible? | Constraints |
|---|---|---|
| **Before enabling new target flags** | Can consider reverting to source image/binary **if the release/data/OTP itself supports downgrade** | Not every downgrade is supported; requires consistent backup/snapshot |
| **After enabling new target stable flags** | Usually **impossible** for old nodes to rejoin; cannot disable | Blue-green/restore from pre-checkpoint backup, subject to RPO/RTO |
| **After migrating to Khepri** | Cannot revert to Mnesia via disable | DR/blue-green if metadata store change is needed |
| **After altering topology/queue type** | Swapping images does not restore old queue data/semantics | Versioned topology/dual-run/replay |

Even **before** enabling target flags, binary downgrade may be unsupported due to storage/WAL/schema changes. Production must **validate rollback on a test copy of data**, never promising "just swap 4.4 back to 4.2".

### Rollback decision tree

```mermaid
flowchart TD
    F["Node fails after upgrade"] --> FF{"New target flags enabled yet?"}
    FF -->|No| V{"Downgrade verified by docs + tests?"}
    V -->|Yes| D["Follow node restore/redeploy runbook\nwithout losing quorum"]
    V -->|No| DR["Blue-green/restore/replay\naccept RPO/RTO"]
    FF -->|Yes| DR
    D --> TEST["Verify quorum, confirms, ACK, backlog"]
    DR --> TEST
```

**Never use `rabbitmqctl reset`, `force_reset`, `forget_cluster_node`, or delete PVCs as a feature-flag rollback tool.** These alter membership/data and can destroy data. Use them only under an approved disaster recovery runbook with clear impact and backups.

## 21. Blue-green: when rolling upgrades do not fit

Blue-green fits when:

- No direct supported rolling path exists and intermediate hops are impractical/unsafe.
- A 3.13 cluster enabled experimental Khepri and **cannot upgrade in-place to 4.x**.
- Breaking topology/queue-type/plugin changes need isolated migration.
- Rollback requires routing client traffic back to the old cluster rather than attempting binary downgrades.
- Budget allows running **two clusters** during the migration window.

```mermaid
flowchart LR
    BLUE["BLUE cluster\nRabbitMQ source"] -->|"Definitions export/import"| GREEN["GREEN cluster\nRabbitMQ target"]
    BLUE -.->|"Federation / Shovel / App relay\nmessages + controlled retries"| GREEN
    PUB["Publishers"] -->|"Coordinated cutover"| GREEN
    CON["Consumers"] -->|"Coordinated cutover"| GREEN
```

Reference workflow:

1. Provision a **separate GREEN cluster** on the target version with valid Erlang/plugins; never join GREEN as a node of BLUE.
2. Import **definitions** (vhosts, users/permissions, exchanges/queues/bindings/policies) per schema and queue-type migration plan. **Definitions exclude message data**.
3. Set up Federation/Shovel/app relays flowing **BLUE → GREEN**, preventing loops/duplicates/unroutable drops.
4. Shift consumer traffic to GREEN once bridge/replay is tested; or stop both publishers/consumers if a downtime window is chosen.
5. Drain remaining BLUE backlog, reconciling **unique business eventIds**, DLQs/retries, age, and unacked counts.
6. Switch publishers to GREEN via dedicated configs/Services/LBs; keep confirms + mandatory returns enabled.
7. Keep BLUE recoverable throughout the **rollback window**; never decommission while unconfirmed/UNKNOWN events remain.
8. Retire BLUE only after passing RPO/RTO, ordering, idempotency, and business outcome criteria.

**Never list both BLUE and GREEN endpoints in one client connection list**: they are two clusters with **separate queues and metadata**. Automatic recovery could reconnect to the wrong cluster and read/write the wrong namespace.

**Ordering risk:** Running Federation and Shovel simultaneously to drain can reorder messages relative to the source queue. For key-ordered payments/orders, enforce cutover windows, sequence guards, and idempotency first. Never claim blue-green is automatically exactly-once.

## 22. Halting upgrades when the cluster lacks majority

A three-node cluster hosting a three-member quorum queue requires a **2/3 majority**. Once one node stops, two members remain; stopping a second node before the first rejoins and catches up strips the queue of majority.

| Snapshot | Decision |
|---|---|
| 3/3 nodes healthy, quorum queues 3/3 synced, zero alarms | Can proceed with first node upgrade per plan |
| 2/3 members active, one node upgrading | **Do not stop another node** |
| 3/3 nodes Running yet one quorum member still catching up | Wait for catch-up; do not rely solely on Pod Ready |
| 2/3 members and one node is quorum-critical | **STOP**; recover failed node or resolve critical state |
| Node `disk_alarm` or `memory_alarm` blocking publishers | Resolve alarms first; do not upgrade further |
| Khepri metadata lost majority/leader | Halt upgrade; handle metadata quorum/DR |

### Verification commands

```bash
rabbitmqctl cluster_status
rabbitmq-diagnostics alarms
rabbitmq-queues quorum_status -p / orders.created.q
rabbitmq-diagnostics check_if_node_is_quorum_critical
```

For streams/partitioned streams, inspect leaders/followers and offset/catch-up individually; do not use a regular queue's `quorum_status` to represent streams. A cluster can look healthy at TCP while a queue leader stays unavailable, so **rolling upgrade acceptance = queue/member health + application SLOs**, not just live node processes.

## 23. Docker lab: comparing feature flag states across 4.2 → 4.3

**Lab goal:** on a single RabbitMQ instance using **one persistent volume**, observe the difference between a **fresh node bootstrap** and an **upgraded node preserving old data**; use the Management API to create a synthetic queue/message and read feature flags before and after swapping images. This is a **single-node stop/start upgrade**, **not a rolling upgrade**, provides **zero node-loss tolerance**, and must never be used as proof of production quorum/HA.

### 23.1. Prerequisites

- Docker host with enough memory/disk for both RabbitMQ image versions.
- Host ports `5673` and `15673` free.
- **Synthetic** payloads only, zero real credentials.
- Registry access to `rabbitmq:4.2-management` and `rabbitmq:4.3-management`; in private registries, pin verified **exact patches + image digests**.
- Path 4.2→4.3 chosen per official upgrade matrix. **Never use a production volume**.

### 23.2. Create a named volume and 4.2 node

```bash
# LAB host ONLY; these passwords are unsafe for production.
docker volume create rmq-featureflag-lab-data

docker run -d --rm \
  --name rmq-featureflag-lab \
  --hostname rmq-featureflag-lab \
  -e RABBITMQ_NODENAME=rabbit@rmq-featureflag-lab \
  -e RABBITMQ_DEFAULT_USER=flag_lab \
  -e RABBITMQ_DEFAULT_PASS=flag_lab_only \
  -p 127.0.0.1:5673:5672 \
  -p 127.0.0.1:15673:15672 \
  -v rmq-featureflag-lab-data:/var/lib/rabbitmq \
  rabbitmq:4.2-management

docker exec rmq-featureflag-lab rabbitmq-diagnostics status
docker exec rmq-featureflag-lab rabbitmqctl list_feature_flags
```

On first boot of a brand-new 4.2 node, default stable flags are enabled, including default Khepri. **This lab does not reproduce a Mnesia→Khepri migration on a cluster upgraded from 4.1 or earlier.** To test that migration, build a separate environment with Mnesia history and proper health rather than inferring "zero disruption" from a blank node.

### 23.3. Create a synthetic queue/message via Management HTTP API

```bash
# Create a classic durable queue strictly for the lab.
curl --fail --user flag_lab:flag_lab_only \
  -X PUT 'http://127.0.0.1:15673/api/queues/%2F/lab.upgrade.q' \
  -H 'content-type: application/json' \
  -d '{"durable":true,"auto_delete":false,"arguments":{}}'

# Publish one persistent message via default exchange,
# routing_key matching queue name; entirely synthetic body.
curl --fail --user flag_lab:flag_lab_only \
  -X POST 'http://127.0.0.1:15673/api/exchanges/%2F/amq.default/publish' \
  -H 'content-type: application/json' \
  -d '{
        "properties":{"delivery_mode":2},
        "routing_key":"lab.upgrade.q",
        "payload":"eventId=FAKE-001;order=DEMO",
        "payload_encoding":"string"
      }'

docker exec rmq-featureflag-lab rabbitmqctl list_queues -p / \
  name type messages_ready messages_unacknowledged
```

Management publish API is for **lab/troubleshooting only**, not a replacement for production publisher confirms/correlated returns. The HTTP response should show `routed=true`; never assume HTTP 2xx means business processing occurred. Verify the queue holds a Ready message before stopping.

### 23.4. Stop 4.2 and start 4.3 on the SAME volume

```bash
# Cleanly stop lab node; retain named volume.
docker stop rmq-featureflag-lab

# Start RabbitMQ 4.3 on the exact same data volume,
# same hostname and RABBITMQ_NODENAME.
docker run -d --rm \
  --name rmq-featureflag-lab \
  --hostname rmq-featureflag-lab \
  -e RABBITMQ_NODENAME=rabbit@rmq-featureflag-lab \
  -p 127.0.0.1:5673:5672 \
  -p 127.0.0.1:15673:15672 \
  -v rmq-featureflag-lab-data:/var/lib/rabbitmq \
  rabbitmq:4.3-management

docker exec rmq-featureflag-lab rabbitmq-diagnostics status
docker exec rmq-featureflag-lab rabbitmqctl list_feature_flags
docker exec rmq-featureflag-lab rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged
```

Observe:

1. Does RabbitMQ 4.3 boot cleanly against the 4.2 volume?
2. Which flag names/states does `rabbitmqctl list_feature_flags` show differently from 4.2? New 4.3 stable flags may appear **disabled** on the upgraded node.
3. Does `lab.upgrade.q` still hold the synthetic message? Are there schema/feature-flag errors in logs?
4. If errors appear, **halt** and investigate rather than running "enable all to be sure" without a change plan.

**Note:** on an upgraded 4.3 node with persistent data, flag states differ from a freshly booted 4.3 cluster on an empty volume. That contrast is the main point of this lab.

### 23.5. Enable target stable flags after verification

**In a single-node lab**, there are no mixed-version peers:

```bash
# Mutates state irreversibly (cannot disable); lab only.
docker exec rmq-featureflag-lab \
  rabbitmqctl enable_feature_flag all

docker exec rmq-featureflag-lab \
  rabbitmqctl -q --formatter pretty_table list_feature_flags \
  name state stability provided_by
```

`all` may report **no changes needed** if flags were already enabled. If new flags activate, record before/after states. **Never try downgrading back to the 4.2 image on a volume with 4.3 flags enabled**: that path may be incompatible, lose data, and is not a safe rollback drill.

### 23.6. Clean up lab and data impacts

```bash
# Only the container created by this lab.
docker stop rmq-featureflag-lab

# Delete named volume ONLY if discarding all LAB data.
# Command below is DESTRUCTIVE; never run in production:
docker volume rm rmq-featureflag-lab-data
```

**Demo passwords and HTTP Management publishing are unsafe for production**. Production requires loopback or private binding, digest-pinned images, TLS, zero secrets in shell history, backup encryption, and ACLs.

### 23.7. Limitations of the lab

One 4.2 RabbitMQ node **does not** simulate a three-node rolling upgrade; it cannot prove mixed-version compatibility, quorum-critical checks, leader elections, PDBs, replica catch-up, application reconnects, or cluster-wide flag support. To test those, provision **three RabbitMQ nodes with separate PVs** on lab VMs/Kubernetes/Cluster Operator, follow the supported upgrade table, and use synthetic/QA payloads.

## 24. Advanced lab: designing a three-node drill

Instead of providing a "kill and upgrade" script for production, a three-node lab should be a **test plan with explicit pass criteria**:

| Phase | Action | Must prove |
|---|---|---|
| Baseline | 3 nodes on source release, 3-member quorum queue | Queue majority, confirms/ACKs, metrics/alerts |
| Preflight flags | List stability/state, enable missing source stable flags | Zero required flags missing |
| Upgrade node C | Graceful stop, swap image/package, rejoin | Two nodes keep majority; C catches up |
| Upgrade node B | Only after C healthy | Zero pending replica syncs |
| Upgrade node A | Only after B healthy | 3/3 nodes on target release |
| Target flags | Review then enable new stable flags | No old nodes left; flags enabled |
| Failure drill | Consumer reconnect, unknown publisher confirm, replay | Zero duplicate business side effects |
| Rollback drill | On a **separate clone before activation checkpoint** | Recovery plan/RPO/RTO verified |

### Khepri migration drill

When focusing on `4.1 → 4.2 → 4.3` with older data, test separately:

1. Snapshots/backups created **per RabbitMQ consistency guidance**; never snapshot three live writing PVs at arbitrary offsets.
2. Before enabling Khepri on 4.2, capture baseline metadata counts, traffic, disk/memory, and connection churn.
3. Reduce topology-churn workloads and enable `khepri_db` inside a maintenance window.
4. Observe the metadata write pause/timeout phase; app retries must never cause double charges.
5. Verify migration completes with all definitions intact, healthy queue/stream members, and normal publish/consume.
6. **Only once 4.2 Khepri is healthy**, begin the 4.3/4.4 path.

Never execute in production without approval from the RabbitMQ data owner.

## 25. Troubleshooting: feature flags and upgrade failures

| Symptom | Common hypothesis | Check | Safe mitigation |
|---|---|---|---|
| Target node refuses to start | Required source flag disabled | Logs, source flags, release notes | Recover/migrate in source release per runbook; never reset data |
| New flag shows `unsupported` | Cluster still holds old nodes unaware of flag | `cluster_status`, per-node versions | Wait until all nodes upgrade before enabling |
| `enable_feature_flag all` fails | Node offline, unsupported flag, migration error | Logs, cluster partitions, stability | **STOP**; fix health/compatibility |
| Old node fails to rejoin after flag enable | New target flag enabled; old node lacks support | Flags/versions logs | Cannot disable; use supported recovery/blue-green |
| 4.2→4.3 boot fails | Khepri disabled/migration incomplete | `khepri_db` state, 4.2 migration logs | Finish migration on 4.2 first |
| 3.13 Khepri ON refuses 4.x | Incompatible experimental format | Flags/source docs | **Blue-green**, not in-place |
| Erlang VM crashes on package update | Unsupported OTP version/libraries | `rabbitmq-diagnostics status`, version matrix | Install OTP compatible with target |
| Cluster 3/3 Pods yet 2/3 running nodes | Peer discovery/cookie/TLS/plugin boot | RabbitMQ `cluster_status`/logs | Fix root cause; do not upgrade next node |
| `Plugin not found/failed to start` | Third-party plugin not built for target | `rabbitmq-plugins list -e`, logs | Build/release compatible plugin; never delete exchange data |
| Management UI JS errors post-upgrade | Stale browser cache/localStorage | UI devtools, API health | Clear browser data/cache for origin |
| Confirm latency spikes after node upgrade | Quorum leader election/IO/metadata migration | Disk/leader/alarms/confirms | Wait for catch-up, shed load, do not upgrade further |
| Consumer redeliveries spike | Node restart requeued unacked messages | Unacked, DLQ, app logs | Idempotency/retries; reconcile side effects |
| Queue loses leader when node stops | Quorum queue lacks majority | `quorum_status` / critical checks | Restore replicas, halt rolling |
| Disk alarm/blocked publishers | Tight headroom during replica catch-up | `rabbitmq-diagnostics alarms`, disk metrics | Add capacity/reduce load |
| "Roll back to old image" fails | Irreversible target flags/schema | Activation checkpoint, backups | DR/blue-green restore |
| `RABBITMQ_FEATURE_FLAGS` ignored | Node booted previously; persistent state exists | Data directory/PV state | Use approved CLI/management on healthy cluster |

### Tips to separate startup faults from application faults

- **Node fails to start:** check logs, Erlang/OTP, required flags, metadata store, permissions/PVs first.
- **Node starts yet fails to join:** check bidirectional flag compatibility, Erlang cookie, node name, inter-node networking, and partitions.
- **Node joins yet queue unavailable:** check queue member majority/leader and replica catch-up—not just `cluster_status`.
- **Queue available yet app fails processing:** check routing keys, mandatory returns, consumer permissions, listener exceptions, and DB/outbox.

A ticket saying "RabbitMQ 4.4 broken after upgrade" is unactionable. Include **exact source/target versions, flag states, cluster membership, queue types, Erlang/plugin versions, logs/metrics, and timestamps**.

## 26. Observability and SLOs before/after upgrades

Feature flag activation and metadata migrations are **control-plane events** that can impact the data plane. To confirm upgrade success, compare identical workloads and health before/after:

| Metric | Why inspect? | Bad state requiring stop |
|---|---|---|
| Node versions/health | All nodes on target and rejoined | Prolonged mixed-version or unavailable node |
| Feature flag states | Source/target stable flags match checkpoint | Required disabled or post-rollout unsupported |
| Queue/stream leaders & members | Replicated data holds majority/catch-up? | Missing leader/majority or stalled sync |
| Memory/disk alarms, FD | Did recovery/IO exhaust headroom? | Blocked publishers, `disk_alarm` |
| Publisher confirm p95/p99, NACK/return | Any regression in publish acceptance/routing? | Unexpected timeouts/unroutables spike |
| Connections opened/closed | Reconnect storm per Pod restart? | Client thrash/heartbeat/TLS errors |
| Queue Ready/Unacked, oldest age | Are backlog and in-flight recovering? | Queue drain slower than SLA |
| ACK/s, redelivery/s, DLQ rate | Useful consumer work vs. retry loops? | High redelivery with falling business success |
| App latency/error rates | End-to-end business SLO | Transaction timeouts/double charges |
| Outbox pending/oldest age | Were unconfirmed publishes reconciled? | Outbox age breaches SLO |
| DB audit/inbox duplicates | Business correctness | Duplicate side effects or missing events |
| Prometheus target health | Is monitoring actually reaching every node? | `up=0` mistaken for metric value 0 |

### Minimum dashboard

```text
RabbitMQ cluster versions: 4.4.x / 4.4.x / 4.4.x
Feature flags (target): stable enabled, unsupported none
Node healthy: 3/3; alarms: none
Quorum queue A: leader present; members 3/3
Publisher confirms: p99 <= defined SLO, no unexpected returns
Consumer ACK: successful business commits consistent with ACKs
Backlog oldest age: <= defined SLO
Retry/DLQ: no unexplained spike
Outbox: pending growth controlled
```

**Lines above are target criteria templates, not real measured values.** In RabbitMQ 4.4, production monitoring should scrape every node via Prometheus/Grafana rather than scraping a random Service VIP and summing cluster-wide metrics repeatedly.

### Why performance can shift even with matching flags

A new release can alter scheduling, memory management, queue leader behavior, Khepri metadata paths, or plugin implementations. "No errors in RabbitMQ logs" does not prove identical throughput/latency. Run load tests with **persistent messages, publisher confirms, consumer ACKs, quorum queue members**, and production-like payload distributions; benchmarking with autoAck/non-persistent messages yields non-comparable numbers.

## 27. Case studies: choosing upgrade paths and checkpoints

### Case A — `4.3 → 4.4`, rolling supported

Three-node cluster on 4.3, all 4.3 stable flags enabled, 3-member quorum queues healthy. Target 4.4 sits on the supported rolling table.

**Plan:** check OTP/plugin versions, back up, upgrade C→B→A one by one; await rejoin/catch-up each step; hold off enabling new 4.4 flags until **3/3** nodes run 4.4. Once smoke tests pass, owner approves `enable_feature_flag all` for 4.4 and logs the activation checkpoint.

**Wrong:** upgrading C to 4.4 and immediately enabling all new flags on C; 4.3 nodes A/B may lose compatibility with enabled flags.

### Case B — `4.1 → 4.4`, intermediate step required

An operator wants to swap images directly from 4.1 to 4.4 because "same major version". The official matrix **has no** direct 4.1→4.4 edge.

**Plan:** 4.1 stable flags → upgrade 4.2 → test/enable Khepri and 4.2 stable flags → upgrade 4.4 (4.2→4.4 direct path supported) → enable 4.4 stable flags. Never merge **4.1→4.2 migration and 4.2→4.4 rolling** into one giant change lacking checkpoints/DR.

### Case C — `3.13 + experimental khepri_db ON → 4.x`

This case **cannot rolling-upgrade in-place** due to schema/metadata incompatibilities.

**Plan:** spin up GREEN 4.x, verify queue types/definitions/plugin compatibility, run Federation/Shovel/outbox replay, and cut over consumers then publishers with confirm/eventId reconciliation. Keep BLUE for the rollback window. Never run `enable_feature_flag all` assuming 3.13 Khepri is compatible.

### Case D — `4.2 Mnesia → 4.3`, missing `khepri_db`

A cluster upgraded from 4.1 to 4.2 never enabled `khepri_db`. Upgrading the first node directly to 4.3 hits required flag/metadata incompatibility.

**Plan:** halt rollout, restore source cluster per runbook (no data deletion), ensure all nodes run healthy 4.2, run **Mnesia→Khepri** separately with monitoring and verified backups, wait for migration completion, then upgrade to 4.3. This illustrates why flags act as a **pre-bump gate**.

### Case E — `3.13 → 4.0` with remaining mirrored classic queues

The release edge may be supported, yet workloads still rely on classic queue mirroring `ha-mode` removed in 4.0. **Enabling feature flags does not convert data to quorum queues**.

**Plan:** evaluate/migrate queue types, queue naming, and versioned topology, outbox/inbox, retry/DLQ, member distribution, and client cutover before changing broker binaries. Never try converting queue semantics by redeclaring live queues carrying data.

### Case F — Post-upgrade, Grafana reports queue depth "0"

Detailed Prometheus metrics vanished because endpoints/families/labels changed or scrape targets misconfigured. Absent series **do not mean empty queues**.

**Plan:** cross-check `rabbitmqctl list_queues`/Management API, `/metrics` aggregated vs. `/metrics/detailed`, actual queue labels, and Prometheus `up` targets. Declare data loss only with evidence from queue state, publish/ACK/TTL/DLX, and audits.

## 28. "Go / Hold / Abort" decision runbook

| Stage | **GO** when | **HOLD/ABORT** if |
|---|---|---|
| **T-Preflight** | Path, OTP, plugins, backups, flags, quorum all verified | Any gate lacks evidence |
| **Before node 1** | 3/3 healthy, non-critical, load/headroom sufficient | Partition, disk/memory alarm, sync pending |
| **After node 1** | Rejoined, queue members caught up, SLO okay | Node failed/unsupported flags, quorum degraded |
| **Before node 2** | Node 1 stable, non-critical, two-node majority ready | Any member still catching up |
| **After final node** | 3/3 target, app smoke tests pass | Mixed versions or abnormal queue backlog |
| **Before target flags** | Final acceptance, owner signs irreversible checkpoint | Uncertain rollback or unresolved incident |
| **After target flags** | States enabled, data/metrics checks pass | Failures → DR/blue-green; do not disable |

### Reviewable change record template

```text
CHANGE: RMQ-CHANGE-2026-008
SOURCE / TARGET: RabbitMQ 4.2.latest-patch -> 4.4.latest-patch
UPGRADE PATH: official direct 4.2 -> 4.4
ERLANG/OTP: [actual current] -> [supported target]
PLUGINS: bundled + third-party inventory, compatible builds signed
CLUSTER: 3 nodes / AZ placement / queue quorum 3 members
PRE-FLAGS: all source stable enabled; khepri_db migrated
PRE-SLO: confirm p99, ACK rate, DLQ, oldest age, CPU/disk
STEPS: C -> B -> A (one at a time), wait sync & health
GO/NO-GO: verified at each step
TARGET-FLAGS: enable only after 3/3 target; approval recorded
ROLLBACK: pre-checkpoint tested restore/DR; after-checkpoint blue-green
RECOVERY: outbox/inbox/duplicate reconciliation owner
FINAL: evidence attached, no blocked publishers, SLO pass
```

**Never leave `"latest-patch"` in a live change record**: replace with exact pinned versions/digests on the change date and attach release notes. Never carry the 4.4 matrix into next year's playbook without re-verifying.

## 29. Dangerous upgrade anti-patterns

| Anti-pattern | Why it is wrong | Right practice |
|---|---|---|
| "Enable all flags on the first upgraded node" | Old nodes may not support new flags | Wait until all nodes reach target |
| Skipping stable flags after an upgrade | Flags can become required next release | Enable + verify after each hop |
| Treating feature flags like runtime config toggles | Cannot disable | Use RabbitMQ config/policies for settings |
| Assuming `all` enables only minor flags | Can trigger Khepri migration on 4.2 | Review each flag; use maintenance windows |
| Enabling experimental features in prod to test | May block future upgrade paths | Dedicated lab, docs, and review |
| Treating `unsupported` as a CLI bug | Old peer nodes may not know the flag | Inspect mixed-version membership |
| Expecting fresh-node flags to match upgraded PVC nodes | Fresh boots enable stable defaults; upgraded nodes retain old flags | Check live state, never guess |
| Setting `RABBITMQ_FEATURE_FLAGS` to fix a long-running node | Applies only on initial boot | Use approved enable CLI |
| Jumping 4.0→4.4 directly | Unsupported rolling path | Go through 4.2 or blue-green |
| Ignoring the Erlang OTP matrix | Broker may refuse to start | Check release-specific supported range |
| Copying old third-party plugins to target | Plugin API/binaries can change | Build/test compatible releases |
| Expecting classic mirrored queues on 4.0 to keep HA like 3.x | Mirroring removed in 4.0 | Migrate to quorum/streams |
| `3.13 + Khepri`: "roll back flag then upgrade" | Flags cannot disable; data incompatible | Blue-green |
| Deleting PVCs to get clean new flags | Loses node identity/data/quorum | Preserve PVs and follow proper upgrade |
| Upgrading two quorum members at once | Loses 2/3 majority | One node at a time, await catch-up |
| Ignoring PDB/quorum-critical warnings | Bypasses replica safety | Restore quorum; maintain later |
| Checking only Kubernetes `3/3 Pods Ready` | RabbitMQ queues may lack majority | Cluster/queue metrics + app smoke |
| Treating publisher confirm as DB commit | Two different ACK layers | Consumer audit/idempotency |
| Reverting image tag after enabling target flags | Old node may fail boot/rejoin | Restore/blue-green per runbook |
| Backups containing definitions only | Contain no messages | Queue data/DR/outbox replay |
| Benchmarking autoAck to prove quorum HA throughput | Changes reliability semantics | Test real durability/ACK/confirms |
| Purging queue backlogs to pass post-checks | Loses data/hides bugs | Diagnose TTL/DLQ/handler lag |
| Putting endpoints from two clusters in one client list | Can publish/consume wrong cluster | Separate connection scopes and cutover |
| Enabling flags during cluster partition | Unsafe state propagation | Heal cluster health first |
| Reading only target release notes | Misses intermediate changes/deprecations | Review release notes across the whole path |

## 30. Self-check questions

1. Why does RabbitMQ need feature flags to support mixed-version clusters during rolling upgrades?
2. How do `enabled`, `disabled`, and `unsupported` differ?
3. What values can appear in the `stability` column of `list_feature_flags`?
4. Why is `provided_by` useful when auditing third-party plugins?
5. Can a node enable a flag that a cluster member does not yet support?
6. Once a flag is enabled, can you disable it to roll back?
7. Does `rabbitmqctl enable_feature_flag all` automatically enable experimental flags?
8. When should the target release's stable flags be enabled?
9. Why not enable target flags while older-version nodes remain?
10. When must source stable flags be enabled?
11. Why can a fresh node and an upgraded node show different flag states?
12. Does `RABBITMQ_FEATURE_FLAGS` affect a node already holding persistent data?
13. In the 4.4 upgrade table, can 4.0 upgrade directly to 4.4?
14. Can 4.2 upgrade directly to 4.4 per the current table?
15. Why shouldn't you assume every release must step strictly by one minor increment?
16. What changed in RabbitMQ 4.2 regarding the metadata store on newly created clusters?
17. Which metadata store does RabbitMQ 4.3+ require?
18. What can enabling `khepri_db` trigger on an older 4.2 cluster?
19. Why should Mnesia→Khepri migration happen outside peak load?
20. Can you return to Mnesia by disabling Khepri post-migration?
21. Why does `3.13 + experimental Khepri` lack a rolling path to 4.x?
22. In which version was classic queue mirroring removed?
23. Why must RabbitMQ version and Erlang/OTP version be checked separately?
24. How do bundled and third-party plugins differ in compatibility responsibility?
25. In a three-node cluster with a three-member quorum queue, can two nodes stop simultaneously?
26. Why wait for replica catch-up before upgrading the next node?
27. Does `rabbitmqctl cluster_status` replace `rabbitmq-queues quorum_status` for every queue?
28. Do enabled RabbitMQ feature flags prove client business SLOs pass?
29. When a publisher loses its connection before confirm, what is the outcome?
30. Why must consumers be idempotent after node restarts?
31. Do definitions backups store message bodies?
32. Why does blue-green provide a better rollback window than trying to downgrade images?
33. When moving messages via Federation/Shovel, what must be checked regarding ordering/duplicates?
34. On Kubernetes, why must you never delete a PVC to fix a failing node boot?
35. If per-queue Prometheus series vanish post-upgrade, can you conclude the queue is empty?
36. Once target stable flags are enabled, can older-version nodes always rejoin?
37. Can patch upgrades within the same release series skip intermediate patches?
38. Is a "required" feature flag enabled before the target or only after upgrading?
39. For 4.1→4.4, which intermediate release must you pass through?
40. What evidence proves an upgrade is truly complete?

**Suggested answers:** (1) keep behavior/metadata compatible across old/new nodes; (2) active / inactive / unsupported by an old member; (3) experimental/stable/required; (4) identifies plugin dependencies; (5) no; (6) no; (7) no; (8) after all nodes run target and are healthy; (9) old nodes won't understand/rejoin; (10) before source→target upgrade; (11) fresh boots enable stable defaults, upgraded nodes keep old flags; (12) no; (13) no, go via 4.2; (14) yes per 4.4 table if preconditions hold; (15) supported paths have explicitly approved edges; (16) Khepri default for fresh clusters; (17) Khepri required; (18) migrates metadata Mnesia→Khepri; (19) resource load and operation pauses; (20) no; (21) schema/protocol changes from 4.0; (22) 4.0; (23) separate runtime compatibility; (24) third-party must be built/tested for compatibility; (25) no if preserving majority; (26) prevent losing quorum; (27) no; (28) no; (29) UNKNOWN; (30) redelivery/duplicates; (31) no; (32) source cluster stayed independent with untouched data format; (33) routing, lag, duplicates, sequence IDs; (34) preserves data/node identity; (35) no, metric scraping/labels may have changed; (36) no; (37) yes within the same series if release notes/OTP permit; (38) before the release requiring it; (39) 4.2; (40) healthy flags/versions/quorum + confirms/ACKs/business SLO + logs/DR evidence.

## 31. Key takeaways

- **Feature flags are the compatibility mechanism enabling RabbitMQ rolling upgrades**, not arbitrary config toggles. **Enabled cannot be disabled**.
- Pre-upgrade: check **supported upgrade paths**, Erlang/OTP matrix, release notes, plugins, resource headroom, quorum health, backup/restore, and **source stable flags**.
- In a mixed-version cluster, **never enable new target stable flags** while older members remain un-upgraded. Review and enable new flags only after the final node is healthy.
- Per the RabbitMQ 4.4 upgrade table, **4.2→4.4** direct rolling is supported; **4.0/4.1/3.13→4.4** must go via 4.2. Any path absent from the table must not be assumed valid.
- Khepri is default for fresh clusters from **4.2** and required from **4.3**; 4.2 clusters still on Mnesia must complete `khepri_db` migration **before moving to 4.3+**.
- **3.13 clusters with experimental Khepri enabled** have no in-place rolling path to 4.x and require blue-green. RabbitMQ 4.0 also **removed classic mirrored queues**, requiring separate queue-type migration.
- Fresh nodes typically boot with stable flags enabled, whereas upgraded nodes retain state across data directories/PVCs; **never delete PVCs** to fix flags/versions.
- Upgrade one node at a time, preserve quorum queue/Khepri metadata majorities, and wait for leader/member catch-up; **PDBs/Pod Ready cannot replace RabbitMQ queue health checks**.
- Rollback after target flag activation **is not swapping back to an old image**; it requires DR/blue-green/restore and business event reconciliation.
- Close the change only when **RabbitMQ versions + flags + queue membership + publisher confirms + consumer ACK/business correctness + SLOs + DR evidence** all pass.

## References

- [RabbitMQ — Feature Flags](https://www.rabbitmq.com/docs/feature-flags): states, stability, compatibility rules, CLI, and irreversible enabling.
- [RabbitMQ — Upgrading RabbitMQ](https://www.rabbitmq.com/docs/upgrade): supported rolling upgrade paths per release series, strategies, Erlang/plugins.
- [RabbitMQ — Rolling (in-place) Upgrade](https://www.rabbitmq.com/docs/rolling-upgrade): preflight flags, node-by-node, quorum safety, and post-upgrade target flag enablement.
- [RabbitMQ — Blue-Green Deployment](https://www.rabbitmq.com/docs/blue-green-upgrade): definitions/Federation/Shovel, migration/cutover/rollback windows.
- [RabbitMQ — Grow-Then-Shrink Upgrade](https://www.rabbitmq.com/docs/grow-then-shrink-upgrade): member replacement and warnings against using it for cluster-wide upgrades.
- [RabbitMQ — Erlang Version Requirements](https://www.rabbitmq.com/docs/which-erlang): version matrix for target RabbitMQ.
- [RabbitMQ — 4.2 Khepri: How to Enable](https://www.rabbitmq.com/docs/4.2/metadata-store/how-to-enable-khepri): Mnesia→Khepri migration, data copy/pauses, and initial boot.
- [RabbitMQ — Khepri and Upgrades](https://www.rabbitmq.com/docs/metadata-store/how-to-enable-khepri): Khepri always enabled from 4.3, migration precondition.
- [RabbitMQ — 4.2 Khepri FAQ](https://www.rabbitmq.com/docs/4.2/metadata-store/khepri-faq): disabling Khepri unsupported, migration/definitions.
- [RabbitMQ — 4.0 What's New](https://blog.rabbitmq.com/docs/4.0/whats-new): classic queue mirroring removed and Khepri support.
- [RabbitMQ — Deprecated Features](https://www.rabbitmq.com/docs/deprecated-features): behaviors removed in newer versions.
- [RabbitMQ — rabbitmqctl Manual](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): `list_feature_flags`, `enable_feature_flag`, `cluster_status`.
- [RabbitMQ — rabbitmq-diagnostics Manual](https://www.rabbitmq.com/docs/man/rabbitmq-diagnostics.8): status, alarms, quorum-critical checks.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): leader election, majority, member placement, data safety.
- [RabbitMQ — Backup and Restore](https://www.rabbitmq.com/docs/backup): definitions vs. message data, consistency/restore.
- [RabbitMQ — Clustering](https://www.rabbitmq.com/docs/clustering): membership, partitions, metadata, and Khepri.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): node/queue/connection metrics and upgrade acceptance.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): connection recovery, publisher confirms, consumer ACKs.
- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html): correlated confirms, mandatory returns, RabbitTemplate.
- [RabbitMQ Cluster Operator — Using the Operator](https://www.rabbitmq.com/kubernetes/operator/using-operator): RabbitmqCluster image updates, StatefulSet lifecycle, and PDBs.
