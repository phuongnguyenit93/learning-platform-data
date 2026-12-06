# Compatibility Matrix for RabbitMQ, Erlang, Plugins, and Java Clients

> **Chapter:** Operations and Upgrades  
> **Scope:** RabbitMQ clusters using AMQP 0-9-1, quorum/classic queues, official and community plugins, direct Java client or Spring AMQP/Spring Boot. This lesson guides building and maintaining a **multi-dimensional compatibility matrix**, verifying upgrade paths, testing before production, and preparing recovery for incompatible versions.
>
> **Reference date:** 2026-11-28. Examples for RabbitMQ 4.2–4.4 and Erlang/OTP below follow official documentation published at that time. **Version matrices may change after this date; before every deployment, re-verify RabbitMQ, Erlang, plugin, Spring documentation, and release notes for the exact patch version.** Do not treat numbers in this lesson as a sufficient deployment lockfile.

## 1. Why can upgrading one component bring down the entire system?

An order service uses:

- A three-node RabbitMQ cluster, quorum queue `orders.created.q`, exchange `orders.events`.
- Erlang/OTP supplied by a package manager or container image.
- `rabbitmq_management`, `rabbitmq_prometheus`, and community plugin `rabbitmq_delayed_message_exchange`.
- A Java producer using `com.rabbitmq:amqp-client`, and a consumer written in Spring Boot/Spring AMQP.
- TLS/AMQPS, publisher confirms, consumer ACKs, retries, DLX/DLQ, and database idempotency.

When upgrading RabbitMQ from 4.1 to 4.4, someone merely changes the Docker image tag and restarts nodes one by one. Several issues can occur:

1. **There is no direct rolling upgrade path** from RabbitMQ 4.1.x to 4.4.x; you must pass through supported intermediate release series.
2. Erlang/OTP is too old or too new for the **exact RabbitMQ patch**, causing the node to refuse to start or join the cluster.
3. An old community plugin compiled for another RabbitMQ version fails to load or behaves differently.
4. Feature flags were overlooked; the new version requires flags enabled prior to the upgrade step.
5. Java client or Spring dependencies still open TCP yet retry, TLS, confirm, converter, or message-property behaviors shift.
6. When one node is already offline, restarting another node can strip quorum queues of majority.
7. If migration needs rollback, **RabbitMQ data downgrades are not guaranteed to be supported**.
8. Queues hold messages or producers have `IN_DOUBT` events; a "connect OK" test does not prove data safety.

**The problem is not picking a single "latest version".** You must verify the entire version tuple, state-transition paths, and business invariants.

### Learning outcomes

After this lesson, learners can:

1. Identify four compatibility axes: **RabbitMQ ↔ Erlang/OTP**, **RabbitMQ ↔ plugins**, **Java/JDK ↔ client/framework**, and **AMQP client ↔ RabbitMQ protocol/features**.
2. Read Erlang support tables **by exact RabbitMQ patch**, not guessing from major numbers.
3. Distinguish **version technically runs**, **officially supported**, **tested by team**, and **approved for production**.
4. Find supported rolling upgrade paths, understand feature flags, and manage mixed-version clusters.
5. Assess risks of bundled plugins, third-party `.ez` files, and unmaintained plugins.
6. Align Java client/Spring AMQP/Spring Boot versions with JDK, protocol, and dependency management.
7. Build bills of materials, CI matrices, integration tests, fault tests, and acceptance criteria.
8. Write runbooks for startup failures, plugin load errors, channel exceptions, and TLS incompatibilities.
9. Decide when a rolling upgrade fits vs. when a blue-green migration is safer.
10. Maintain a matrix update process with sources, verification dates, owners, and evidence.

## 2. A compatibility matrix is not a single version pair

A real RabbitMQ stack spans multiple axes:

```mermaid
flowchart TD
    R[RabbitMQ exact patch] --> E[Erlang/OTP and OpenSSL]
    R --> M[Cluster mixed-version + feature flags]
    R --> P[Bundled / third-party plugins]
    R --> Q[Queue type, metadata store, policies]
    J[JDK + OS/architecture] --> C[AMQP Java client version]
    C --> SP[Spring AMQP / Spring Boot BOM]
    SP --> APP[App serialization, retry, ACK semantics]
    C --> PROTO[Protocol AMQP 0-9-1, AMQP 1.0, Stream]
    PROTO --> R
    APP --> SLO[End-to-end business SLO + idempotency]
    Q --> SLO
```

**Even with the same RabbitMQ version**, outcomes can differ because:

- Nodes run different Erlang/OTP releases or differ on Khepri metadata store.
- In-place cluster upgrade vs. creating a fresh cluster.
- Third-party plugins built for another RabbitMQ release.
- Java client 5.x using AMQP 0-9-1 vs. Java AMQP 1.0 client vs. Stream Java Client.
- Spring Boot managing dependencies via BOM vs. an app overriding versions manually.
- RabbitMQ supporting a protocol while deprecating/removing optional arguments or features.
- Queues differing in replication, consumer prefetch, Single Active Consumer, retry/DLX, or publisher confirms.
- Incompatible TLS client certificates, cipher suites, OpenSSL, and hostname verification.

Therefore, you need a **multi-layer matrix**, not merely `rabbitmq_version` and `erlang_version` columns.

## 3. Clearly define compatibility labels

| Matrix label | Meaning | Ready for immediate production deploy? |
| --- | --- | --- |
| **SUPPORTED** | Vendor states the combination is supported for this version/scope | Not yet; still needs application testing |
| **CONDITIONALLY_SUPPORTED** | Supported under conditions (e.g., fresh cluster only, specific plugin, dedicated migration path) | Only after proving conditions hold |
| **UNSUPPORTED** | Vendor does not support it or version is EOL | No, barring an approved risk exception |
| **UNVERIFIED** | Missing authoritative source or tests haven't run | Blocked from production by default |
| **TESTED_PASS** | Team tested a specific combination cleanly | Does not automatically mean vendor-supported or EOL-safe |
| **TESTED_FAIL** | CI/staging caught failures | Blocks rollout |
| **APPROVED** | Combination approved for a specific workload and failure model | Deployable under change procedure |

**A plugin might "run on a dev laptop" yet not be officially supported.** A Java client might connect and publish while remaining untested for consumer cancellation, TLS rotation, channel recovery, or quorum failover. A patch valid on a **fresh** cluster may lack a **rolling upgrade** path from your running patch.

### Metadata for every matrix row

Each decision row should capture:

```text
component
current_exact_version
target_exact_version
scope (cluster/node/VM/container/K8s/app)
status (supported/conditional/unsupported/unverified)
source_url + verified_at
conditions/known_issues
test_run_id + environment
owner + approval
rollback_or_migration_plan
```

Never record a generic `yes` without knowing its source, scope, or verification date.

## 4. Prioritize authoritative sources

| Decision | Authoritative source | Question |
| --- | --- | --- |
| RabbitMQ ↔ Erlang/OTP | [Erlang Version Requirements](https://www.rabbitmq.com/docs/which-erlang) | Which OTP fits the exact patch? |
| RabbitMQ upgrade path | [Upgrading RabbitMQ](https://www.rabbitmq.com/docs/upgrade) | Is direct rolling allowed? |
| Mixed-version rules | [Rolling Upgrade](https://www.rabbitmq.com/docs/rolling-upgrade) | How long can two release series coexist? |
| Feature flags | [Feature Flags](https://www.rabbitmq.com/docs/feature-flags) | Which flags must be enabled pre-upgrade? |
| Built-in plugins | [Plugins](https://www.rabbitmq.com/docs/plugins) | Does the plugin ship with the RabbitMQ release? |
| Community plugins | [Community Plugins](https://www.rabbitmq.com/community-plugins) | Which artifact targets this release? |
| Java AMQP 0-9-1 | [Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide) | JDK, recovery, confirms, APIs? |
| Java library support | [Java Libraries](https://www.rabbitmq.com/client-libraries/java-versions) | Which branch is currently supported? |
| Spring framework integration | [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/) | Listeners, converters, dependencies, ACKs? |
| Spring Boot integration | [Spring Boot AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html) | Did starter/protocol/config keys change? |
| Actual release changes | RabbitMQ/Spring/GitHub release notes | Breaking changes, removals, security fixes? |

Never rely on an old blog post or Stack Overflow answer as the **sole source** for a production matrix. Documentation updates over time; record the review timestamp and reviewed source reference.

## 5. RabbitMQ runs on Erlang/OTP: two separate lifecycles

RabbitMQ server runs on the Erlang VM (BEAM). Erlang/OTP supplies the runtime, distributed systems primitives, TLS/crypto libraries, and subsystems RabbitMQ depends on.

**A RabbitMQ version does not guarantee every newer OTP release works.** For instance, Erlang distribution/TLS changes in a new OTP major can break mixed-version clusters or plugins.

```mermaid
flowchart LR
    OS[OS / container base + OpenSSL] --> OTP[Erlang/OTP]
    OTP --> RMQ[RabbitMQ broker]
    RMQ --> PL[Server plugins]
    RMQ --> QC[Quorum / classic / streams]
    JVM[Java runtime] --> CLI[Java AMQP client]
    CLI -->|AMQP over TCP/TLS| RMQ
```

Notes:

- **The Erlang/OTP runtime lives on the broker side**, not as a dependency Java producers embed into the JVM.
- **The JDK runtime lives on the Java application side**, not as a RabbitMQ node startup requirement.
- Java clients speak to RabbitMQ over the AMQP wire protocol and TLS; they **do not join the RabbitMQ cluster via Erlang distribution**.
- The Erlang cookie is for nodes/CLIs, not AMQP usernames/passwords.

### Why pin patches, not just major versions?

`4.3.5` and `4.3.7` share the 4.3 release series yet **differ in OTP support**. For Erlang 29, official support in RabbitMQ 4.3 begins at `4.3.7`. That proves matrices must track **exact patches**, not just `4.3.x`.

## 6. RabbitMQ ↔ Erlang/OTP reference matrix as of 2026-11-28

The table below summarizes **part** of the official RabbitMQ 4.4 compatibility docs. It illustrates the principle and **must not replace checking the latest matrix before deploying**.

| Exact RabbitMQ / patch range | Min Erlang/OTP in table | Max Erlang/OTP in table | Operational notes |
| --- | --- | --- | --- |
| **4.4.0–4.4.1** | **27.0** | **29.x** | Erlang 28 and 29 supported; pick a supported OTP patch with security fixes |
| **4.3.7–4.3.8** | **27.0** | **29.x** | OTP 29 support begins at `4.3.7` |
| **4.3.6** | **27.0** | **28.x** | Full OTP 28 support begins at `4.3.6` |
| **4.3.3–4.3.5** | **27.0** | **27.x** | Do not pick OTP 29; OTP 28 carries caveats with Khepri/mixed-version |
| **4.3.0–4.3.2** | **26.2** | **27.x** | OTP 26 is EOL; plan upgrading both broker and OTP |
| **4.2.9** | **27.0** | **27.x** | Docs note OTP 28 conditional for fresh clusters; do not assume rolling is supported |
| **4.2.0–4.2.8** | **26.2** | **27.x** | OTP 28 only partially/specially supported; evaluate Khepri |
| **4.1.0–4.1.8** | **26.2** | **27.x** | OTP 28/29 unsupported for this range |
| **4.0.4–4.0.9** | **26.2** | **27.x** | OTP 27 supported from 4.0.4 |
| **4.0.1–4.0.3** | **26.2** | **26.2.x** | Legacy range; do not upgrade OTP to 27 while staying on these patches |
| **3.13.0–3.13.7** | **26.0** | **26.2.x** | Reference only for legacy migration paths, not new deployments |

Source: [RabbitMQ — Erlang Version Requirements, compatibility matrix](https://www.rabbitmq.com/docs/which-erlang) at check date.

**Distinguish "technically listed in table" from "maintained OTP release":** Erlang 26 reached end-of-life per current RabbitMQ docs even though it still appears in legacy rows. Do not choose OTP 26 for new production deployments simply because it satisfies an old minimum.

### How to use the table when choosing versions

Suppose you run RabbitMQ `4.3.5` + Erlang `27.x` and want Erlang `29.x`:

- **Do not** upgrade Erlang alone to 29 while keeping RabbitMQ 4.3.5.
- Choose a RabbitMQ patch compatible with OTP 29 (e.g., at least 4.3.7 per the matrix at check time).
- Read upgrade paths and release notes; verify cluster metadata store, plugins, and mixed-version node behavior.
- Run staging with data/queue topologies matching production.
- Roll out to production only after SLO/failover and plugin tests PASS.

## 7. Erlang 28 and Khepri: an especially error-prone edge case

RabbitMQ 4.2/4.3 docs highlight an important caveat: Erlang 28 introduced changes affecting the **Khepri metadata store** and mixed-version clustering. Several 4.2 releases support Erlang 28 **only for brand-new clusters** or with caveats, without guaranteeing in-place rolling Erlang upgrades on live Khepri clusters.

**Decision logic lesson:**

```text
Compatible with a fresh standalone cluster
    !=
Supported for rolling upgrade of an existing cluster
    !=
Safe with Khepri, 3rd-party plugins and live quorum queues
```

Explicitly capture these questions in the matrix:

1. Does the cluster use Mnesia or Khepri as its metadata store?
2. Is the cluster **newly created** or an **in-place upgrade**?
3. Will OTP 27 and OTP 28 nodes coexist during transition?
4. Did the target RabbitMQ patch resolve the known issue?
5. Is the Erlang distribution protocol compatible across nodes?
6. Do any features/plugins depend on changed internal APIs?

Whenever docs list caveats, mark status as **CONDITIONALLY_SUPPORTED**, never blanket SUPPORTED for all clusters.

### Warning regarding Khepri on RabbitMQ 3.13

RabbitMQ 3.13 had experimental Khepri support; upgrade docs state that **3.13 clusters with Khepri enabled cannot upgrade in-place to 4.x** via standard paths. Plan a **blue-green migration** to a fresh cluster; that is a system migration, not a rolling shortcut.

## 8. Keep Erlang uniform across the cluster, not just valid per node

Even when nodes run OTP versions inside the supported range, RabbitMQ recommends the **same Erlang major** cluster-wide. Outside brief upgrade windows, keep the **exact same OTP patch**.

| State | Assessment |
| --- | --- |
| 3 nodes on exact same pinned RabbitMQ/OTP patch | Stable, easily supportable configuration |
| 3 nodes on same RabbitMQ, OTP 27.2 and 27.3 | May not be blocked, still requires verification/testing; do not leave drifted |
| Mixed RabbitMQ series during a brief rolling window | Acceptable only along a supported upgrade path |
| Long-lived mixed OTP 27/28 with Khepri active | Not a supported steady state |
| One node on OTP 29 while RabbitMQ patch lacks support | Block deployment |
| Erlang distribution rejects joining node | Likely version/cookie/nodename/TLS conflict; do not reset data blindly |

RabbitMQ checks Erlang distribution compatibility when nodes join; a node can be **refused join** even if its Erlang version number looks "higher".

### Inspect runtime on each node

```bash
# Run with authorized identity on each RabbitMQ node.
rabbitmq-diagnostics -q status
rabbitmqctl cluster_status

# Inspect CLI/package/container image versions per platform:
rabbitmqctl version
rabbitmq-diagnostics --version
```

`rabbitmq-diagnostics status` reports RabbitMQ/Erlang runtime details; inspect every node rather than querying behind a load balancer. CLI binary and broker versions can diverge if packages/paths mix, so verify **runtime info** against **artifact digests/package inventories**.

## 9. RabbitMQ 4.x rolling upgrade matrix

[Upgrading RabbitMQ](https://www.rabbitmq.com/docs/upgrade) as of 2026-11-28 publishes these **direct rolling upgrade edges between release series**:

| From release series | Can rolling-upgrade directly to | Must NOT infer |
| --- | --- | --- |
| **4.3.x** | **4.4.x** | Do not assume 4.4 → 4.3 downgrade is supported |
| **4.2.x** | **4.3.x, 4.4.x** | Still verify Erlang, flags, plugins, and release notes |
| **4.1.x** | **4.2.x** | **No** direct rolling 4.1 → 4.4 |
| **4.0.x** | **4.1.x, 4.2.x** | **No** direct rolling 4.0 → 4.3/4.4 |
| **3.13.x** | **4.0.x, 4.1.x, 4.2.x** | Khepri 3.13 is a critical exception |
| **3.12.x** | **3.13.x** | Cannot jump straight to 4.4 |
| **Patches within same series** | Can skip intermediate patches per support rules | Still read release notes for all intervening patches |

```mermaid
flowchart LR
    A["RabbitMQ 3.13.x"] --> B["4.2.x"]
    C["4.0.x"] --> B
    D["4.1.x"] --> B
    B --> E["4.3.x"]
    B --> F["4.4.x"]
    E --> F
    A -.->|Khepri 3.13 needs separate migration| G["Blue-green fresh cluster"]
```

This diagram shows **a subset of supported edges**, not every possible one. Always check the current upgrade docs rather than treating any static diagram as a permanent contract.

### Example: 4.1.x → 4.4.x

```text
Source: 4.1.x + compatible Erlang/OTP
Hop 1:  4.1.x -> 4.2.x  [supported rolling edge]
        verify health + enable stable flags after completion
Hop 2:  4.2.x -> 4.4.x  [supported rolling edge]
        verify Erlang/OTP version for exact 4.4 patch
        verify plugins, quorum, apps and SLO
Final:  enable new stable flags after all nodes upgraded
```

Never enable flags introduced in the new version **before older nodes have exited the mixed-version phase**.

## 10. Feature flags: version prerequisites, not arbitrary feature toggles

RabbitMQ feature flags let nodes on different versions coexist **during a supported upgrade window**. A flag can be enabled only when all relevant members support it, and once enabled **cannot be disabled**.

Key points:

- All **source** stable flags must be enabled **before** upgrading to a release requiring them.
- During a mixed-version window, **do not** enable target-only flags.
- After **all nodes** reach the target and the cluster stabilizes, enable new stable flags.
- `rabbitmqctl enable_feature_flag all` enables **stable flags only**, not experimental ones.
- Once enabled, a flag can block old nodes from rejoining, impacting rollback.
- Many feature flags become **required** in subsequent releases.
- Feature flags **do not replace** reading release notes for every upgrade hop.

```bash
rabbitmqctl list_feature_flags

# View status table, depending on CLI version.
rabbitmqctl -q --formatter pretty_table list_feature_flags \
  name state provided_by desc doc_url

# Run ONLY after verifying version state and maintenance procedure:
rabbitmqctl enable_feature_flag all
```

The last command **modifies cluster state irreversibly**. Never put it inside a `liveness` probe or run it haphazardly across nodes mid-rolling-upgrade. Place it behind a **human-verified maintenance gate** in the supported phase.

## 11. Mixed-version cluster is a short transition state

A rolling upgrade proceeds cyclically:

```mermaid
sequenceDiagram
    participant OP as Operator
    participant A as Node A
    participant B as Node B
    participant C as Node C
    participant AP as Java / Spring Clients
    OP->>A: Check not quorum-critical, stop A
    A-->>AP: Connections close, clients recover
    OP->>A: Upgrade RabbitMQ/Erlang and restart
    A-->>OP: Rejoin + replica health
    OP->>B: Only after A healthy, upgrade B
    B-->>OP: Rejoin + replica health
    OP->>C: Only after B healthy, upgrade C
    C-->>OP: Rejoin + replica health
    OP->>A: Enable stable flags after full cluster upgrade
    OP->>AP: Confirm/ACK and business SLO verification
```

**Diagram limits:** queue leadership may shift, connections move to peer nodes, and not every node is safe to stop at every moment. Check quorum queues/streams and alarms before **every single step**, not just once upfront.

### During the mixed-version window, avoid

- Destructive topology or queue-type changes.
- Enabling target-only feature flags prematurely.
- Scaling down/restarting a second node before the first rejoins and replicas recover.
- Adding new plugins unverified on all node versions.
- Turning off publisher confirms or consumer acknowledgements to reduce latency temporarily.
- Assuming all APIs/metrics behave identically across old/new nodes.
- Leaving a mixed-version cluster running for days as a steady state.

## 12. Should Erlang and RabbitMQ upgrade together or separately?

Rolling upgrade docs allow **keeping Erlang unchanged** if the current exact Erlang is supported by both source and target RabbitMQ. Alternatively, you can upgrade Erlang alongside RabbitMQ to use a supported patch and save a restart cycle, once tested.

| Scenario | Decision |
| --- | --- |
| Current OTP sits within both source and target supported ranges | Can keep across the hop; evaluate security/maintenance |
| Target requires newer OTP unsupported by source | Design a multi-hop rolling bridge or blue-green |
| Want OTP 29 on RabbitMQ 4.3.5 | Upgrade RabbitMQ patch to one supporting OTP 29 first/together per path |
| Using Khepri with OTP 28 partial support | Avoid guessing; check exact known issues |
| Using third-party Erlang plugins | Build/test plugins against exact target RabbitMQ/OTP |
| Using TLS/mTLS/Shovel/LDAP | Re-run crypto/cert verification tests after changing OTP |

A practical test: build a staging cluster on **source RabbitMQ+OTP**, then upgrade through the **exact planned hops**. Never install a fresh target RabbitMQ+OTP and claim "upgrade tested"; a clean install will not reproduce existing metadata/flag/migration states.

## 13. Bundled RabbitMQ plugins vs. community plugins

RabbitMQ ships with bundled server plugins, such as:

- `rabbitmq_management`: UI/HTTP API.
- `rabbitmq_prometheus`: Prometheus metrics.
- `rabbitmq_federation` and `rabbitmq_federation_management`.
- `rabbitmq_shovel` and `rabbitmq_shovel_management`.
- `rabbitmq_stream`: RabbitMQ stream protocol.
- `rabbitmq_mqtt`, `rabbitmq_stomp`, and web protocol adapters where supported.

Plugins **bundled with a RabbitMQ release** are guaranteed by the vendor to match that exact release. **Never copy built-in `.ez` files from RabbitMQ 4.1 into RabbitMQ 4.4's plugin directory** to "preserve old behavior".

### Plugin matrix by source

| Plugin category | Version rule | Minimum test |
| --- | --- | --- |
| Bundled core plugin | Take artifact bundled with exact RabbitMQ release | Enable/startup/API/routing/metrics |
| Third-party community plugin | Needs artifact built/verified for target RabbitMQ/OTP | Startup, topology import, actual message behavior |
| Custom in-house plugin | Rebuild from source against target API/OTP/toolchain | Integration/failure/security tests |
| Discontinued plugin | May be absent from distro/API | Migrate functionality or adopt replacement |
| Protocol adapter plugin | Needs client/protocol-specific tests | MQTT/STOMP/Streams handshakes and semantics |

Community plugins **carry no automatic guarantee** simply by appearing on the official website. RabbitMQ's Community Plugins page notes new builds usually target recent releases; bugfix releases rarely break plugins yet **no universal compatibility guarantee exists**.

## 14. Risk of `rabbitmq_delayed_message_exchange`

`rabbitmq_delayed_message_exchange` is widely used in tutorials for delayed events via exchange type `x-delayed-message`. Per the current [RabbitMQ Community Plugins](https://www.rabbitmq.com/community-plugins) page, this plugin is marked **unmaintained**.

Therefore, avoid:

- Seeing an old `.ez` binary load on dev and assuming it belongs in production RabbitMQ 4.4.
- Letting production depend on a plugin lacking maintainers/security updates without formal risk acceptance.
- Moving all retries/DLX onto this plugin just because it "looks simpler", ignoring version roadmaps.
- Downgrading or blocking RabbitMQ upgrades to keep an old plugin running at the expense of RabbitMQ security support.

Alternatives depend on required semantics: bounded TTL/DLX retry queues, application schedulers/outboxes, or dedicated scheduling services. Test ordering, duplicates, delay accuracy, and poison-message handling; never assume every alternative shares identical semantics.

### What does a plugin `.ez` binary require?

A RabbitMQ plugin is compiled Erlang bytecode + metadata, potentially calling internal RabbitMQ modules and OTP libraries. Renaming an `.ez` file or copying an artifact from another version **does not create binary compatibility**. Check:

1. Maintainer, release/tag, commit, and checksum/signature.
2. Plugin's declared RabbitMQ/OTP compatibility.
3. Artifact built for target, never untrusted binaries of unknown provenance.
4. Run `rabbitmq-plugins list`/enable in staging on the exact image.
5. Test exchange/queue/adapter behavior and recovery.
6. Scan CVEs and track lifecycle/EOL.
7. Rollback/migration plan if the plugin fails to load.

## 15. Inventorying plugins at runtime and in packaged artifacts

```bash
# On each node, with authorized identity.
rabbitmq-plugins list
rabbitmq-plugins list -e

# For a specific plugin in lab/staging (mutates state):
rabbitmq-plugins enable rabbitmq_prometheus
```

`rabbitmq-plugins list -e` lists enabled plugins; cross-check against `enabled_plugins` files/Operator config and image contents. Plugin names can appear in release notes as changed/deprecated/discontinued.

**Inspect every node**, because skewed image/plugin rollouts can leave one node failing to load a plugin even while the Management UI behind a load balancer looks healthy.

### Never put credentials into public plugin configuration artifacts

Dynamic Shovel/Federation parameters can embed AMQP URIs with usernames/passwords. Definitions exports include runtime parameters. Never upload unredacted `definitions.json` or print raw plugin runtime parameters in CI logs.

## 16. Example evidence-backed plugin matrix

| Plugin | Source | Target RabbitMQ | Artifact/condition | Test result |
| --- | --- | --- | --- | --- |
| `rabbitmq_management` | Bundled | 4.4.1 | Distro 4.4.1, valid plugin enablement | HTTP API/UI/login; clear browser cache if UI breaks |
| `rabbitmq_prometheus` | Bundled | 4.4.1 | Server-bundled plugin | `/metrics` scrape, expected metric families |
| `rabbitmq_shovel` | Bundled | 4.4.1 | Configured shovel links | ACK mode, reconnect, duplicate scenario |
| `rabbitmq_stream` | Bundled | 4.4.1 | Stream protocol ports/feature enabled | Stream publish/offset/replay |
| `rabbitmq_delayed_message_exchange` | Third-party, unmaintained | 4.4.1 | **UNVERIFIED**, needs compatible build or replacement plan | Block until documented support + tests |
| `company.custom_exchange` | In-house | 4.4.1 | Rebuild from source against target API | Routing, persistence, upgrade failure tests |

**This table is an assessment template**, not a claim that the `4.4.1` rows were executed by the author. Third-party/in-house plugin rows must stay `UNVERIFIED` until CI/staging records PASS.

## 17. AMQP protocol is a distinct compatibility axis

Never say "Java client" as if there were only one library/protocol:

| Java library | Protocol | Typical API | Purpose |
| --- | --- | --- | --- |
| `com.rabbitmq:amqp-client` 5.x | **AMQP 0-9-1** | `ConnectionFactory`, `Channel`, `basicPublish`, `basicAck` | Exchanges/queues/bindings, confirms, ACKs, RPC, Spring RabbitTemplate foundation |
| RabbitMQ AMQP 1.0 Java Client 1.x | **AMQP 1.0** | RabbitMQ AMQP 1.0-specific API | Different protocol client, different API/semantics |
| RabbitMQ Stream Java Client 1.x | **RabbitMQ Stream protocol** | `Environment`, stream producers/consumers | Offsets/replay/retention, stream clients |
| Spring AMQP Rabbit 0-9-1 | **AMQP 0-9-1** | `RabbitTemplate`, `@RabbitListener` | Integration via Spring listener containers |
| Spring AMQP RabbitMQ 1.0 integration | **AMQP 1.0** | `RabbitAmqpTemplate` and matching APIs | Different API/framework from AMQP 0-9-1 |
| JMS client | JMS API over matching transport | `JMSContext`, producers/consumers | Depends on JMS implementation, not identical to Spring Rabbit |

**AMQP 0-9-1 and AMQP 1.0 are not "minor versions" of the same wire protocol.** Do not swap Maven dependencies expecting `RabbitTemplate`, acknowledgements, prefetch, and queue arguments to behave identically.

Current Spring Boot 4.x docs separate RabbitMQ AMQP 0.9, RabbitMQ AMQP 1.0, and generic AMQP 1.0 starters. Pin the exact starter, dependency/version, and configuration prefix for **the protocol your app actually speaks**.

## 18. Java client branch ↔ JDK matrix

Per RabbitMQ [Java Libraries Support](https://www.rabbitmq.com/client-libraries/java-versions) as of 2026-11-28:

| Library/branch | Minimum JDK per guide | Listed compatible Java LTS | Notes |
| --- | --- | --- | --- |
| **AMQP 0-9-1 Java Client 5.x** | **JDK 8** | 8, 11, 17, 21, 25 | 5.x branch currently supported |
| **RabbitMQ AMQP 1.0 Java Client 1.x** | **JDK 11** | 11, 17, 21, 25 | Protocol differs from AMQP 0-9-1 |
| **RabbitMQ Stream Java Client 1.x** | **JDK 11** | 11, 17, 21, 25 | Stream offset/semantics differ |
| **JMS Client 3.x** | **JDK 11** | 11, 17, 21, 25 | Check JMS/API level |
| **JMS Client 2.x** | **JDK 8** | 8, 11, 17, 21, 25 | Different branch/API |
| **PerfTest 2.x** | **JDK 8** | 8, 11, 17, 21, 25 | Benchmark tool, not a production client |

Intermediate JDK versions receive **best-effort** support, not necessarily equal guarantees to LTS; check the latest table and JDK vendor support. **RabbitMQ Java Client's minimum JDK is not a Spring Boot project's minimum JDK**: Spring Boot/Spring Framework impose their own minimums.

### Selection example

A **Spring Boot 4.2** app requires **Java 17 or higher** per current system requirements, even though the RabbitMQ AMQP 0-9-1 Java client 5.x dependency supports JDK 8. Therefore:

```text
effective_min_java_for_application
  = max(min_java_for_boot,
        min_java_for_spring_amqp,
        min_java_for_rabbitmq_client,
        min_java_for_other_libraries)
```

Never lower a Spring Boot 4.2 project's Java target to 8 just because `amqp-client` 5.x advertises JDK 8 support.

## 19. Must RabbitMQ broker and AMQP 0-9-1 Java client share the same version number?

**No.** RabbitMQ Java client 5.x does not imply "RabbitMQ server 5.x". They are separate projects/branches communicating over AMQP 0-9-1.

Example stack:

```text
RabbitMQ server: 4.4.x
Erlang/OTP: version supported by exact RabbitMQ patch
Java client: amqp-client 5.x
Application JDK: 17 or 21
Protocol: AMQP 0-9-1 over TLS
```

This is a **reasonable shape to evaluate**, not a certification that all plugins/TLS/queue features work. Run integration/chaos tests for app-specific behavior.

### Compatibility has multiple layers

1. **TCP/TLS:** can the client connect and verify the certificate?
2. **Protocol:** do AMQP handshake/tune/auth/vhost succeed?
3. **Topology:** are exchanges, queue types, and optional arguments valid?
4. **Features:** confirms, mandatory returns, consumer ACKs, QoS, SAC, retry/DLX, stream plugin?
5. **Recovery:** connection/channel recovery, cancellations, leader failover?
6. **Data safety:** zero lost event IDs and zero double business commits?
7. **Performance:** do throughput and p95/p99 meet SLOs?

`ConnectionFactory.newConnection()` succeeding tests only the top layers.

## 20. Spring AMQP/Spring Boot sits between the app and the Java client

A Spring application spans two lifecycles:

- **Spring Boot/Spring AMQP:** container factories, `RabbitTemplate`, `@RabbitListener`, retry advice, converters, observation, transactions.
- **RabbitMQ Java client:** AMQP sockets/channels, automatic recovery, confirms, consumer delivery callbacks, TLS.

```mermaid
flowchart TB
    API[Business code] --> SPRING[Spring Boot + Spring AMQP]
    SPRING --> CLIENT[com.rabbitmq:amqp-client 5.x]
    CLIENT --> TLS[TLS/AMQP 0-9-1]
    TLS --> BROKER[RabbitMQ 4.x]
    API --> DATA[(Database + outbox + idempotency)]
```

**A library upgrade can alter framework behavior** even when the RabbitMQ server stays unchanged:

- `CachingConnectionFactory` connection/channel lifecycle.
- Listener container concurrency/prefetch/acknowledgement mode.
- Message converter trust/type headers and JSON serialization.
- Default retry/recoverer and DLQ requeue decisions.
- Micrometer/observation/metrics labels.
- Publisher confirm/return callbacks.
- TLS/Hostname verification and dependencies.
- Spring Boot autoconfiguration/properties/starter layout.

Do not override `com.rabbitmq:amqp-client` too high or too low in Maven/Gradle bypassing Spring Boot dependency management. **Prefer the Spring Boot BOM**, overriding only for a documented compatible requirement with full testing.


## 21. Maven/Gradle dependency management

Never infer RabbitMQ Java client versions from direct `pom.xml` entries alone; they can enter via starters, dependency management, or transitive libraries.

### Maven

```bash
# Reference commands only; do not execute while authoring docs.
./mvnw dependency:tree \
  -Dincludes=com.rabbitmq:amqp-client

# Inspect Spring AMQP/Spring Rabbit transitive dependencies.
./mvnw dependency:tree \
  -Dincludes=org.springframework.amqp:spring-rabbit

# Check whether plugins/parents/BOMs override dependencies.
./mvnw help:effective-pom
```

Example Spring Boot app using BOM-managed dependencies:

```xml
<dependencies>
  <!-- For Spring Boot 4.x with the RabbitMQ AMQP 0-9-1 starter.
       Verify the exact starter name in your Boot version. -->
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-rabbitmq</artifactId>
  </dependency>
</dependencies>
```

In **Spring Boot 3.x**, the RabbitMQ starter is typically `spring-boot-starter-amqp`. **Never copy a Boot 4.x artifact name into a Boot 3.x project without checking docs/BOM.** `RabbitTemplate`/`@RabbitListener` look familiar, yet starter packaging, autoconfiguration, and dependencies change across major versions.

### Gradle

```bash
./gradlew dependencyInsight \
  --dependency amqp-client \
  --configuration runtimeClasspath

./gradlew dependencies \
  --configuration runtimeClasspath
```

**Check point:** inspect effective resolved artifacts, not merely declared versions. A `dependencyManagement` block or Gradle version catalog can pin a different Java client branch; tests must run against the resolved artifact.

### When is overriding `amqp-client` justified?

Only for a specific reason such as an upstream-documented security/bug fix confirmed compatible with your Spring AMQP version via CI tests. Overriding simply because "newer Java client is always better" risks binary/behavior incompatibilities unverified by the BOM.

## 22. Spring Boot ↔ JDK ↔ client matrix needs dedicated cells

An illustrative **decision matrix**—not claiming every combination has been tested:

| Application line | JDK | AMQP library | Broker | Decision |
| --- | --- | --- | --- | --- |
| Spring Boot 4.2.x | JDK 17 | Boot-managed AMQP 0-9-1 Java client | RabbitMQ 4.4.x | **Candidate**; verify BOM, tests, and plugins |
| Spring Boot 4.2.x | JDK 21 | Boot-managed AMQP 0-9-1 Java client | RabbitMQ 4.4.x | **Candidate**; verify runtime/metrics/TLS |
| Spring Boot 4.2.x | JDK 8 | Any | Any | **Unsupported** since Boot 4.2 requires JDK ≥17 |
| Raw Java AMQP 0-9-1 client 5.x | JDK 8 | `amqp-client` 5.x | RabbitMQ 4.x | **Protocol candidate**; still needs deployment tests |
| Stream Java Client 1.x | JDK 8 | Stream client | RabbitMQ Stream protocol | **Unsupported** under current JDK requirements |
| Spring Boot 3.x | Per exact Boot release | BOM-managed Java client | RabbitMQ 4.x | **Review** compatibility docs/target release |

Never declare the first row "SUPPORTED" solely from three version columns. Verify RabbitMQ feature/queue semantics, Spring Boot release notes, framework dependency trees, and **your application's actual test suite**.

### What should be pinned?

- Exact RabbitMQ patch **and image digest/package build**.
- Exact Erlang/OTP release/patch and OS/OpenSSL baseline.
- Third-party plugin artifact versions/hashes.
- JDK vendor, patch, and image digest.
- Spring Boot parent/BOM version, resolved Spring AMQP version, and resolved AMQP Java client version.
- Active AMQP protocols and queue types.
- Schema converter/Jackson/Protobuf dependencies for stable message parsing.
- CI Testcontainers/container images if used.
- Deployment configuration/feature flags snapshot.

**Version incompatibilities cannot be debugged reliably** when production runs `rabbitmq:latest` or `spring-boot:latest`.

## 23. Compatibility matrix as a reviewable artifact

An **illustrative CI data file**:

```yaml
compatibility_decision:
  review_date: "2026-11-28"
  owner: "platform-messaging"
  stack:
    rabbitmq:
      version: "4.4.1"
      deployment: "cluster"
      metadata_store: "review_actual"
      protocol: "AMQP_0_9_1"
    erlang:
      major: "27"
      exact_patch: "RESOLVE_FROM_PINNED_IMAGE"
    plugins:
      - name: "rabbitmq_management"
        source: "bundled"
        artifact: "same-server-distribution"
      - name: "rabbitmq_prometheus"
        source: "bundled"
        artifact: "same-server-distribution"
      - name: "company_custom_exchange"
        source: "third-party"
        support_status: "UNVERIFIED"
    application:
      framework: "Spring Boot"
      framework_version: "VERIFY_BOM_VERSION"
      jdk: "17"
      amqp_client_branch: "5.x"
  sources:
    erlang_matrix: "https://www.rabbitmq.com/docs/which-erlang"
    upgrade_paths: "https://www.rabbitmq.com/docs/upgrade"
    java_support: "https://www.rabbitmq.com/client-libraries/java-versions"
  gates:
    official_support: "CHECK"
    plugin_compatibility: "BLOCKED_UNTIL_TESTED"
    rolling_upgrade_path: "CHECK_SOURCE_VERSION"
    integration_tests: "NOT_RUN"
    security_review: "NOT_RUN"
    production_approval: "NOT_GRANTED"
```

Values like `VERIFY_...`/**CHECK** are **pending action states for the exercise**, not secrets or real version pins. Production pipelines must reject `UNVERIFIED`, `NOT_RUN`, and `NOT_GRANTED` before sending traffic.

**The matrix must include `current_version`**, not just target. Upgrading 4.1 → 4.4 differs from a clean 4.4 install despite ending on the same version.

## 24. Think of matrix verification as a graph, not version-number comparison

A CI algorithm can model supported release series as nodes and upstream-published rolling edges as directed edges:

```text
function approveUpgrade(current, target, stack):
    assert exactRabbitMQArtifactsArePinned(current, target)
    assert currentAndTargetAreNotEOLWithoutApproval()
    path = findSupportedRollingPath(current, target)
    if path is null:
        return BLOCK_WITH_BLUE_GREEN_PLAN

    for each hop in path:
        assert erlangSupportedAtEachHop(hop, exactOtpVersion)
        assert requiredStableFeatureFlagsEnabledBeforeHop(hop)
        assert noKnownKhepriOrMetadataStoreBlocker(hop)
        assert pluginArtifactsVerifiedForHop(hop)
        assert releaseNotesReviewedForHop(hop)

    assert testMatrixPasses(appJdk, springBom, javaClient, protocols)
    assert securityAndDataSafetyTestsPass()
    assert queueQuorumHealthy()
    return READY_FOR_HUMAN_CHANGE_APPROVAL
```

This is **pseudocode**, not a runnable script. A naive rule like `target major >= current major => supported` falsely approves a direct 4.1 → 4.4 rolling upgrade and can prevent nodes from joining the cluster.

### What pipelines cannot infer from regexes alone

- Whether `.ez` plugins actually work with target internal APIs.
- How long data migration will take.
- Which Khepri/feature flags the live cluster uses.
- Whether consumer business event schemas remain compatible.
- Whether Docker/Kubernetes storage preserves exact node identity.
- Whether downgrade is valid.
- Whether application RPO/RTO holds across failover.

These require evidence from staging, runtime inventories, and human review.

## 25. Test compatibility by layer, not merely AMQP port connectivity

| Test layer | Action | PASS when |
| --- | --- | --- |
| Package/startup | Boot node with exact RabbitMQ/OTP/plugins | Zero crashes, expected runtime versions |
| Cluster | Nodes join; metadata/feature flags compatible | Full membership and quorum |
| Authentication/TLS | AMQPS, hostname verification, permissions | No `trust-all`, no `ACCESS_REFUSED` |
| Plugin availability | Enable/read plugin states and endpoints | Plugins loaded, configs/ports valid |
| Topology | Declare/passive-check exchanges, quorum queues, bindings | Resource types/arguments match |
| Publisher routing | Publish `mandatory`, check `basic.return` | Zero unroutable events outside contract |
| Publisher confirms | Positive/negative/in-doubt tests | ACK/NACK/timeout classified accurately |
| Consumer ACK | Manual/Spring AUTO, prefetch/concurrency | ACK after business commit |
| Consumer recovery | Broker node failure, reconnect, cancellations | Consumption resumes, zero double side effects |
| Retry/DLQ | Permanent/transient errors | Bounded retries, accurate DLQ routing |
| Serialization | JSON/schema/message headers, content type | Producer/consumer parse same contract |
| Streams/MQTT/STOMP | Use matching protocol-specific client | Reconnect, offsets/sessions/QoS behave properly |
| Performance | Peak/burst tests with realistic payload distributions | p95/p99/throughput/headroom meet SLO |
| DR | Restore/blue-green cutover | RPO/RTO and event reconciliation pass |

Note that during upgrades, several tests must run **twice**: once during the **mixed-version cluster** window and again after all nodes reach target.

## 26. Java AMQP 0-9-1 smoke test for new client against new broker

This example uses Java client 5.x assuming provisioning already created a **dedicated test exchange/queue**, never publishing onto production payment or order queues.

```java
package com.example.rabbitmq.compat;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicBoolean;

public final class CompatibilitySmokeTest {

    public static void main(String[] args) throws Exception {
        String uri = System.getenv("COMPAT_AMQPS_URI");
        if (uri == null || !uri.startsWith("amqps://")) {
            throw new IllegalArgumentException(
                    "Use a secret-backed AMQPS URI, not plaintext credentials");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);
        factory.enableHostnameVerification();

        try (Connection conn = factory.newConnection("compat-smoke");
             Channel channel = conn.createChannel()) {

            // Vhost/exchange/queue/binding must exist before test.
            channel.queueDeclarePassive("compat.smoke.q");
            channel.confirmSelect();

            AtomicBoolean returned = new AtomicBoolean(false);
            channel.addReturnListener(ret -> returned.set(true));

            String id = "compat-" + UUID.randomUUID();
            AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                            .messageId(id)
                            .contentType("text/plain")
                            .deliveryMode(2)
                            .build();

            channel.basicPublish(
                    "compat.smoke.events",
                    "compat.created",
                    true, // mandatory: detect unroutable messages
                    props,
                    id.getBytes(StandardCharsets.UTF_8));

            channel.waitForConfirmsOrDie(10_000L);

            if (returned.get()) {
                throw new IllegalStateException(
                        "Publisher confirm arrived but routing was missing");
            }

            System.out.println("Publish and routing smoke PASS");
            // This evidence does not cover consumer business COMMIT/ACK yet.
        }
    }

    private CompatibilitySmokeTest() {
    }
}
```

**Limits and test contract:**

- Exchange/binding/queue are pre-provisioned; secrets stay out of source code.
- `COMPAT_AMQPS_URI` must be injected securely; never log the full URI.
- Certificate trust/CA must be configured in the Java runtime; `enableHostnameVerification` **does not build a valid truststore automatically**.
- The test uses one channel and one synchronous publish/confirm; high-throughput production should use async confirms/bounded in-flight and outboxes.
- `basic.return` from `mandatory=true` detects broken routing; publisher ACK **alone** does not prove the message entered a queue.
- This smoke test does not consume/ACK the published message; a dedicated test consumer must drain the queue and commit the test event ID.
- Java client `Channel` must not be shared across concurrent publishing threads without synchronization.
- On timeout/connection close before confirm, outcome is **IN_DOUBT**; never assume the message was not persisted.

### Follow-up consumer test

A dedicated test consumer should:

1. Subscribe with `autoAck=false` on `compat.smoke.q`.
2. Receive the message with the test ID; validate body, content type, and headers.
3. Write a test ledger entry idempotently.
4. Send `basicAck` **after** the ledger COMMIT.
5. Measure time from publisher confirm to commit/ACK.
6. Kill the consumer before ACK to verify redelivery does not create a duplicate ledger entry.

Never use `basicGet`/auto-ack in a smoke test and conclude the production listener has exactly-once semantics.

## 27. Spring AMQP contract tests when changing client or Boot

Example configuration for a Spring Boot-style **AMQP 0-9-1 starter**; verify exact properties in your Boot release:

```yaml
spring:
  rabbitmq:
    addresses: rmq-a.internal:5671,rmq-b.internal:5671,rmq-c.internal:5671
    virtual-host: orders
    username: orders_service
    password: ${RABBITMQ_PASSWORD}
    ssl:
      enabled: true
      verify-hostname: true
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      type: simple
      simple:
        concurrency: 2
        max-concurrency: 6
        prefetch: 20
        acknowledge-mode: auto
        default-requeue-rejected: false
```

**Mandatory tests:**

- `@RabbitListener` registers on the expected queue/vhost with expected consumer count.
- **Spring** `AcknowledgeMode.AUTO` ACKs after the listener completes synchronously; it **differs** from AMQP `autoAck=true`.
- When `default-requeue-rejected=false`, DLX/DLQ must exist and rejection behavior must be tested.
- `publisher-confirm-type=correlated` does not by itself mean the app handles confirm callbacks; verify actual futures/outcomes.
- `publisher-returns=true` and `mandatory=true` must be properly handled by the application.
- Message converters accept expected `contentType` and schema headers without `ClassNotFoundException`/serialization errors.
- Retry policies enforce bounded attempts; poison messages never loop infinitely.
- App reconnects during node rolling upgrades and credential/TLS rotations.
- If a listener returns futures/async tasks, ACK semantics must use the proper framework mode instead of returning early.
- Metrics/observations and tracing preserve business outcome meaning.

### Two common framework mistake examples

**Mistake 1:** a Boot 3 project uses `spring-boot-starter-amqp`, and a developer copies a Boot 4 BOM/starter without reading the migration guide. CI must verify dependency resolution and compile/integration tests, not just version properties.

**Mistake 2:** an application bumps `amqp-client` directly without testing the Spring AMQP container against that binary; connections open cleanly yet callback/return/recovery behaviors shift. Prefer managed dependencies and upgrade per framework support matrices.

## 28. Plugins with separate protocols need separate tests

| Plugin/feature | Test that AMQP 0-9-1 publish cannot replace |
| --- | --- |
| `rabbitmq_mqtt` | MQTT CONNECT, sessions, QoS1/QoS0, shared subscriptions, reconnect |
| `rabbitmq_stomp` | STOMP handshake, destination mapping, client ACK/NACK |
| `rabbitmq_stream` | Stream producer confirms, offset tracking, retention/replay, filtering |
| `rabbitmq_federation` | Upstream link reconnect, routing/fanout, duplicate behavior |
| `rabbitmq_shovel` | Source ACK mode, destination confirms, reconnect-delay, duplicate window |
| `rabbitmq_prometheus` | Endpoint scrape, metric completeness, versioned metric names |
| `rabbitmq_management` | HTTP API, auth, object metrics, definitions export/import |
| Custom exchange plugins | Routing semantics, binder arguments, error handling, and queue targets |

An enabled plugin does not prove message semantics work. For instance, Shovel moving messages across clusters can duplicate if destination confirms while source ACK is lost; new plugins still need consumer idempotency. Stream consumers track separate offset lag and cannot be measured by AMQP queue consumer counts.

### Must test deprecated feature changes

For example, RabbitMQ 4.0 **removed classic queue mirroring**; RabbitMQ 4.3 introduced new defaults/limits for several deprecated classic queue options. Never carry `ha-mode` policies or arguments from RabbitMQ 3.x to 4.x expecting the metadata importer to "convert" them to quorum.

Use [Deprecated Features](https://www.rabbitmq.com/docs/deprecated-features) and [List of Deprecated Features](https://www.rabbitmq.com/release-information/deprecated-features-list) as part of your compatibility gate.

## 29. TLS and crypto: failure points between OTP and JVM

Upgrading Erlang can change TLS/PKI implementations or default certificate verification; upgrading the JDK can also alter truststores, enabled cipher suites, and certificate chain behavior.

```mermaid
flowchart LR
    J[JDK security providers / truststore] --> TLS1[TLS handshake]
    OTP[Erlang/OTP ssl + crypto] --> TLS1
    TLS1 --> RMQ[RabbitMQ AMQPS listener]
    OTP --> DIST[Erlang distribution TLS if configured]
    CERT[CA + SAN + certificates] --> TLS1
    CERT --> DIST
    TLS1 --> APP[Spring AMQP reconnect]
```

### Tests to include

1. Server certificate SAN matches DNS over both LB and direct node endpoints.
2. Java truststore contains the right CA, with zero `trust-all`.
3. TLS protocol/cipher suites intersect between the selected JDK and Erlang.
4. mTLS client certificates still pass if `fail_if_no_peer_cert=true` is enabled.
5. Overlapping certificate rotation does not break consumer reconnections.
6. Shovel/Federation/LDAP TLS links are also tested after upgrading Erlang.
7. Erlang distribution TLS **is separate from** Java application AMQPS TLS.
8. OAuth/JWT/JWKS refresh and token expiry if auth plugins are involved.

**Historical note:** Erlang 26 tightened defaults around TLS peer verification, which can require fuller trust/certificate config on TLS-enabled Shovel/Federation/LDAP links. Always test peripheral links after upgrading Erlang, not just AMQP producers/consumers.

## 30. Queue semantics and data feature compatibility

A newer RabbitMQ release can let Java clients connect while altering queue behavior:

- Classic queue v1 was removed in RabbitMQ 4.0; migrate storage implementations per docs.
- Classic mirrored queues were removed in 4.0; quorum queues/streams replace old replication.
- Quorum queue message delivery limits and dead-lettering changed across releases.
- Stream offsets/replay and consumer coordination can evolve independently of AMQP 0-9-1.
- Consumer acknowledgement timeouts and prefetch limits can change by queue type/version.
- Topic/headers exchange matching and plugin exchange types carry their own compatibility nuances.
- Immutable queue arguments (e.g., `x-queue-type`) cannot be "upgraded in place" via redeclaration.
- Policies/direct-argument precedence and deprecated settings must be checked.

### Semantics test matrix

| Feature | Expected contract | Acceptance |
| --- | --- | --- |
| Publisher confirms | Broker ACK/NACK per attempt | Positive, NACK/in-doubt tests |
| Mandatory returns | Unroutable messages reported | Unroutable routing key test |
| Consumer manual ACK | ACK after business COMMIT | Kill-after-commit-before-ACK |
| Quorum durability | Majority replication per failure model | Kill follower/leader test |
| Dead-lettering | Permanent errors route to DLQ | Retry limit and DLQ binding |
| TTL/overflow | Retention/byte caps match business policy | Expiry and overflow tests |
| SAC/ordering | Only active consumer processes concurrently with SAC | Active count/failover |
| Streams | Offsets/retention and replay match contract | Restart/replay tests |
| Authentication | Vhost permissions/TLS/mTLS | Negative auth/routing tests |

Every contract must be measured by **event IDs and business outcomes**, not merely queue `messages_ready` or node `running`.

## 31. CI matrix: broad coverage focused on risk

Testing every RabbitMQ × OTP × plugin × JDK × Spring permutation could generate hundreds of runs. Prioritize:

- **Production pinned tuple:** mandatory full regression, performance, and failure suites.
- **Next target patch:** pre-upgrade validation.
- **Source→target mixed-version path:** mandatory rolling/fault tests when upgrading in place.
- **Supported JDK LTS variants:** appropriate smoke/integration subset.
- **Third-party plugin builds:** dedicated tests per target RabbitMQ/OTP.
- **Alternative protocols:** test only when actually used.
- **Legacy/unsupported tuples:** negative tests or excluded from deployment.

### Illustrative CI matrix

```yaml
strategy:
  fail-fast: false
  matrix:
    include:
      - scenario: "current"
        rabbitmq: "4.2.9"
        erlang: "27.x-pinned-patch"
        java: "17"
        suite: "smoke-and-fault"
      - scenario: "target"
        rabbitmq: "4.4.1"
        erlang: "27.x-pinned-patch"
        java: "17"
        suite: "smoke-and-fault"
      - scenario: "target-jdk21"
        rabbitmq: "4.4.1"
        erlang: "27.x-pinned-patch"
        java: "21"
        suite: "smoke"
      - scenario: "negative-unsupported"
        rabbitmq: "4.3.5"
        erlang: "29.x"
        java: "17"
        suite: "expect-preflight-rejection"
```

This is **illustrative matrix YAML**, not a runnable GitHub Actions workflow. Pin **exact** Erlang patches, lock Docker images by artifact digest, and **never let negative scenarios try booting a production cluster**. Negative cases should fail at policy validation before touching any system.

### Test the edges, not just the vertices

A fresh RabbitMQ 4.4.1 install might PASS while the 4.2.9 → 4.4.1 path fails due to feature flags, deprecated queue arguments, or active plugins. Alongside single-version tests, run **upgrade-path tests** reproducing the source cluster's data-dir/metadata state.

## 32. CI gates before opening an upgrade pull request

```mermaid
flowchart TD
    PR[Upgrade PR with exact versions] --> S[Check upstream support and EOL]
    S --> ER[Verify Erlang matrix + mixed-version constraints]
    ER --> PATH[Verify rolling edges and feature flag state]
    PATH --> PL[Verify plugin artifacts/maintainers]
    PL --> DEP[Resolve JDK / Spring BOM / Java client versions]
    DEP --> SEC[Security: CVEs, TLS, secrets, OS support]
    SEC --> STAGE[Stage source-to-target upgrade]
    STAGE --> TEST[AMQP/Plugin/Data safety + fault + load tests]
    TEST --> GATE{All gates PASS?}
    GATE -->|No| BLOCK[Block rollout; fix or choose blue-green]
    GATE -->|Yes| APPROVE[Human approval and maintenance plan]
```

**Blocking criteria:**

- Exact RabbitMQ or Erlang version lacks upstream support.
- No direct rolling edge exists yet pipeline attempts in-place upgrade.
- Required feature flags are disabled with no safe handling step.
- Community plugin lacks verified binary/source for target.
- Java client or JDK violates Spring Boot requirements.
- Critical queue already lost quorum/syncing replicas or node is quorum-critical.
- Payload lost in replay/DR tests or double business effects after consumer crash.
- No data-appropriate rollback/blue-green plan exists.
- Unknown version/container digest or unverified source artifact.
- Release notes list a known issue hitting a feature in use.

Store a **report linking test run IDs, version snapshots, and approvals**, not just a "build passed" badge.


## 33. Pre-rolling-upgrade checks: actual runtime inventory

An upgrade plan must start from **live running state**, not just Git manifests. Before maintenance:

1. Record exact RabbitMQ patch and exact Erlang/OTP patch on **each node**.
2. Record RabbitMQ cluster names, node names, metadata store, and feature flags.
3. Inventory enabled/available plugins, binary artifact hashes, and dependencies.
4. Capture Java/JDK/Spring Boot/client dependency trees of critical producers/consumers.
5. Inspect queue types, quorum members, leaders, and node placement.
6. Check active disk/memory alarms, partitions, replication catch-up, and capacity headroom.
7. Check whether TTL, DLX, max-length/overflow, SAC, or retry policies rely on deprecated features.
8. Verify TLS certs/trust, Erlang distribution, and that secrets rotation does not collide.
9. Hold a protected pre-change definitions export, data recovery/DR plan, and event reconciliation ledger.
10. Have a rollback decision tree along supported paths rather than assuming downgrade.
11. Complete a staging source→target run and record build IDs.
12. Confirm on-call, maintenance window, escalation, and blast-radius limits.

### Read-only diagnostic commands

```bash
# Read-only diagnostics. Run with matching node, cookie, and permissions.
rabbitmqctl cluster_status
rabbitmq-diagnostics -q status
rabbitmq-diagnostics -q alarms
rabbitmq-diagnostics -q listeners

rabbitmqctl list_feature_flags
rabbitmq-plugins list -e

# Application's specific quorum queue:
rabbitmq-queues quorum_status -p orders orders.created.q

# Check before stopping a specific node:
rabbitmq-diagnostics check_if_node_is_quorum_critical
```

**Never use `check_if_node_is_quorum_critical` as a Kubernetes liveness probe**. If the check reports the node is critical to quorum, the right action is **do not stop that node** until redundant members recover.

### Inventories can contain sensitive data

Avoid dumping raw Erlang cookies, TLS private keys, AMQP passwords, or full definitions with password hashes into tickets/logs. Save only versions, plugin names, sanitized topology, and secret references.

## 34. Rolling upgrade process with per-node checkpoints

```mermaid
flowchart TD
    A[Check supported edge + Erlang overlap] --> B[Cluster healthy + source stable flags enabled]
    B --> C[Verify node safe to stop]
    C --> D[Optional drain / maintenance mode]
    D --> E[Stop one node; deploy pinned RabbitMQ/OTP/plugins]
    E --> F[Start and rejoin node]
    F --> G{Quorum, metrics, plugin, clients healthy?}
    G -->|No| H[Stop progression; investigate/recovery runbook]
    G -->|Yes| I{Nodes remaining?}
    I -->|Yes| C
    I -->|No| J[Full cluster smoke + enable stable target flags]
    J --> K[Business SLO, reconciled events, release close]
```

Per current upgrade docs, RabbitMQ provides maintenance helpers:

```bash
# Check if node is safe to stop:
rabbitmq-diagnostics check_if_node_is_quorum_critical

# Wait for sufficient online quorum members (tool/usage depends on release):
rabbitmq-upgrade await_online_quorum_plus_one

# Place a node into planned maintenance/drain mode:
rabbitmq-upgrade drain

# To abort maintenance before restarting:
rabbitmq-upgrade revive
```

`rabbitmq-upgrade drain` sheds client connections/responsibilities where supported to make rolling upgrades less disruptive. Restarting the node clears maintenance mode. **Do not automate `drain` blindly inside lesson exercises**, as it mutates live cluster state.

### Per-node checkpoint

- Node's target RabbitMQ/Erlang patches match pinned artifacts.
- Node rejoined cluster cleanly; zero partitions.
- Quorum queue/stream members caught up; majority online.
- Plugins enabled and startup logs free of incompatibility errors.
- AMQPS/TLS handshakes and application reconnections succeed normally.
- Publisher confirms/returns, consumer ACKs, and retry/DLQ work.
- Zero abnormal memory/disk alarms, CPU, or disk I/O spikes.
- Business committed event rate and pending age stay within SLO.

**Advance to the next node only after the checkpoint PASSES.** If it fails, halt and remediate; never "upgrade everything so the cluster sorts itself out".

## 35. Protecting quorum and clients during the mixed-version window

When a node restarts:

- Clients connected to that node disconnect; Java client/Spring have recovery mechanisms that must be configured and tested.
- The broker may elect new queue leaders, causing confirm latency/ACK jitter.
- Quorum queues require a majority of **queue members**, not merely a majority of cluster node count.
- A 3-member queue at 2/3 online **must not** lose another member.
- A fresh TCP connection to another node does not guarantee the target queue has majority.
- Consumer crashes/reconnects can trigger redeliveries; idempotency stays mandatory.
- Publishers losing confirms on disconnect yield `IN_DOUBT`; retry with the same event ID.

### Why "many RabbitMQ nodes" does not automatically guarantee HA

A three-node cluster can still hold unreplicated classic queues. A quorum queue placed partly on offline nodes can lose majority even while sibling nodes stay healthy. **Verify per-queue membership and placement** against your failure model.

### Canary client in the rolling window

Use a non-destructive application workload producer/consumer to check:

1. TLS login with the exact JDK/truststore.
2. Publish event ID; verify mandatory returns catch unroutable messages.
3. Await correlated confirm or record `IN_DOUBT` on timeout.
4. Consumer receives and ACKs after DB commit.
5. Simulate connection failover and verify duplicate handling.
6. Confirm zero dead-letter loops, queue type mismatches, or permission errors.
7. Traces/metrics carry expected cluster/environment labels.

## 36. When to choose blue-green instead of rolling

**Blue-green** builds an independent target cluster, provisions topology, and shifts traffic in stages. It fits when:

- No direct supported rolling path exists or multi-hop risk is too high.
- Legacy plugins fail on target and require architectural changes.
- Metadata/Khepri/migration states block in-place upgrades.
- You need to test target under real load with the option to switch traffic back **before turning off the old cluster**.
- Capacity exists to run two clusters in parallel during transition.
- RPO/RTO/ordering/idempotency are explicitly designed for the switchover.

```mermaid
flowchart LR
    P[Producers] --> OLD[(Old RabbitMQ cluster)]
    OLD --> C1[Old consumers]
    OLD -.->|Controlled Shovel/Federation/migration| NEW[(New RabbitMQ cluster)]
    P -.->|Cutover controlled| NEW
    NEW --> C2[New consumers]
    C1 --> LEDGER[(Business ledger / dedup)]
    C2 --> LEDGER
```

**This is not "spin up a new cluster, copy definitions, and finish".** Definitions contain metadata only, not messages. Shovel/Federation or dual-publishing introduce duplicate/partial-success windows requiring outboxes, stable event IDs, and reconciliation.

### Comparing the two strategies

| Criterion | Rolling | Blue-green |
| --- | --- | --- |
| Extra infrastructure | Usually lower | Requires parallel target cluster |
| Source/target versions | Needs supported rolling edges | Avoids mixed-version clustering |
| Impact on old data store | Upgraded in place; metadata migration may run | Old cluster untouched until cutover |
| Rollback | **Downgrade cannot be assumed** | Can route traffic back to old cluster before closing migration window |
| Data in transit | Preserved in place via queue replicas/storage if upgrade succeeds | Must transfer/reconcile messages separately |
| App requirements | Client reconnect/failover | Endpoint switching, idempotency/ordering/replay |
| Data safety | Depends on release path, quorum, DR | Depends on migration correctness and cutover |
| Testing | Upgrade from real source state | Fresh target + migration/load/cutover tests |

For critical payment systems, pick the lower-risk strategy **based on failure models and tests**, not simply because blue-green looks "green" on a dashboard.

## 37. RabbitMQ downgrades and rollbacks: irreversible boundaries

Per [RabbitMQ — Upgrading](https://www.rabbitmq.com/docs/upgrade), **downgrades are not officially supported** or tested as a reliable operational path.

Some patch-to-patch downgrades **might** work case by case, with zero guarantee. Even a single patch may refuse downgrading cleanly to the previous patch. Therefore:

- **Never** write a runbook saying "if upgrade fails, just roll back the image tag".
- **Never** enable target-only feature flags expecting old nodes to rejoin.
- **Never** delete RabbitMQ data directories/PVCs just to boot an older version.
- **Never** reset/forget nodes to fix version-join errors without understanding storage/metadata.
- Protect the source cluster with staging rehearsals and pre-change data/DR plans.
- If clean traffic fallback to the old version is required, choose blue-green and keep the source cluster intact.

### Classify rollback actions

| Scenario | Viable option |
| --- | --- |
| New client release broken, broker unchanged | Roll back application/BOM per schema compatibility |
| Third-party plugin fails to load, broker state largely untouched | Stop rollout, fix artifact/build; downgrade only if explicitly supported |
| Target node fails to rejoin | Halt upgrade, diagnose Erlang/cookie/flags/plugins; follow recovery docs |
| New feature flags enabled | Cannot disable flags; follow supported path/blue-green |
| Queue type migrated to a new queue | Roll back traffic and run reverse data migration/reconciliation; do not just re-import old defs |
| Blue-green cutover fails | Route traffic back to source if old cluster stays valid and in-flight messages are reconciled |
| Site disaster | Rehearsed DR/restore procedure measuring RPO/RTO |

Any rollback incident requires **business ledger reconciliation** if publisher confirms or consumer commits occurred before halting.

## 38. Runbook A — Node fails to start after Erlang upgrade

**Scenario:** a target RabbitMQ node starts and exits, or fails to join the cluster while peer nodes stay running.

### Ordered investigation

1. **Halt upgrading remaining nodes.**
2. Verify exact deployed RabbitMQ/OTP package/image digests.
3. Compare source/target patches against the RabbitMQ–Erlang matrix, especially OTP major 28/29.
4. Read boot logs to separate `unsupported Erlang version`, missing plugins, config syntax, cookies, or node name conflicts.
5. Check Erlang cookie **via metadata/ACLs**, without printing its value.
6. Check DNS/nodename/EPMD/distribution TLS/ports and firewalls.
7. Inspect enabled feature flags for target-only flags blocking older nodes.
8. Identify Khepri/Mnesia metadata store and check release-note known issues.
9. Check PVC/data directory/permissions without deleting data.
10. Consult version-specific recovery docs; protect surviving quorum nodes.

### Illustrative diagnosis

```text
Node A: RabbitMQ 4.3.5 + Erlang 29.x
Expected: FAIL version support gate before deployment
Reason: OTP29 support starts at RabbitMQ 4.3.7 / 4.4.0

Safe action:
  stop rollout
  choose supported RabbitMQ patch or supported OTP version
  test exact combination in staging
  DO NOT delete node data to hide the mismatch
```

A node failing to join can stem from cookies/networking rather than Erlang mismatch. **Read actual logs and errors** before concluding.

## 39. Runbook B — `.ez` plugin fails to load or exchange type missing

**Scenario:** after upgrading RabbitMQ, `rabbitmq-plugins list` omits a community plugin; apps declaring `x-delayed-message` hit `COMMAND_INVALID` or unknown exchange type errors.

### Checks

1. Determine whether the plugin is bundled or third-party.
2. Compare artifact version/hash against the target RabbitMQ/OTP build.
3. Read startup logs for missing dependencies, incompatible BEAM modules, or signature/metadata errors.
4. Check `enabled_plugins` and `RABBITMQ_PLUGINS_DIR`; avoid copying into versioned built-in dirs.
5. Check maintainer status; `rabbitmq_delayed_message_exchange` is currently unmaintained.
6. Verify plugin enablement on **every node**, not just one.
7. Check whether imported definitions reference plugin-dependent exchange types or runtime parameters.
8. Assess messages awaiting delayed/retry handling; never delete queues to "let the plugin reload".

### Safe recovery

- Obtain a **confirmed compatible artifact** from the maintainer/trusted build and test in staging.
- If none exists, migrate to an alternative with clear contracts: bounded retry queues, scheduler/outbox, or redesign.
- If a critical feature lacks an immediate replacement, halt the upgrade/cutover and keep workloads on the supported old cluster or use a blue-green plan.
- Never copy `.ez` files from an older RabbitMQ blindly into a new version.
- Re-test routing, confirms, DLQ, delay accuracy, and business events post-recovery.

## 40. Runbook C — Spring AMQP connects yet messages fail processing

**Scenario:** CI bumped Boot/Java client; connections to RabbitMQ succeed, yet queues hit redelivery loops, JSON converter errors, or consumers ACK before side effects.

### Error classification

| Symptom | Likely cause |
| --- | --- |
| `ACCESS_REFUSED` | Wrong credentials/vhost/permissions; auth plugin behavior |
| `SSLHandshakeException` | CA/cert/SAN/cipher/TLS mismatch |
| `PRECONDITION_FAILED` | Mismatched queue/exchange declare arguments (e.g., queue type) |
| `NOT_FOUND` on passive declare | Wrong queue or vhost/routing |
| `unknown exchange type` | Plugin failed to load or plugin incompatibility |
| Java `NoSuchMethodError` | Dependency version conflict across libraries |
| JSON deserialize failure | Converter/schema/type headers/Jackson changes |
| High consumer ACK lag | Downstream/DB/prefetch or listener processing |
| Redelivery surge | Requeue loops, consumer crashes/recovery, retry config |
| Return/confirm mismatch | Unhandled mandatory returns or routing changes |
| Duplicate business events | ACK-after-commit gap, missing idempotency |

### Remediation steps

1. Halt application rollout; keep broker/quorum steady.
2. Inspect effective resolved dependency tree/BOM/JDK of the running app.
3. Diff listener config (type, ack mode, concurrency, prefetch) before/after upgrade.
4. Test the exact message ID/schema in an isolated environment.
5. Audit consumer commit and ACK ordering; never swallow exceptions.
6. Check outbox/confirm/return semantics and retry policies.
7. If caused by app libraries/framework, roll back the app where schema/data compatibility allows.
8. Reconcile logical IDs and monitor backlog drain and DLQ age before closing the incident.

**Never "fix" by switching to `AcknowledgeMode.NONE` to empty queues faster.** That risks losing messages on processing errors.

## 41. Runbook D — Feature flags/mixed versions block node rejoin

**Scenario:** during a rolling upgrade window, an older node fails to rejoin after a new flag was enabled.

### Actions

- Halt upgrading remaining nodes and preserve majority.
- Collect running versions/flags from surviving nodes.
- Check whether any **target-only** flag was enabled.
- Compare against supported rolling edges, metadata stores, and release notes.
- Never attempt `disable_feature_flag`: **feature flags cannot be disabled once enabled**.
- Never reset cookies/cluster membership or wipe volumes to force a node to join.
- Follow version-specific RabbitMQ recovery docs—either completing the supported upgrade cleanly if safe, or executing blue-green if not.
- Afterward, add CI policy checks blocking flag enablement while mixed versions exist.

**Lesson:** enabling feature flags is a long-lived cluster compatibility mutation requiring approval, proper timing, and test evidence.

## 42. Post-upgrade observability: beyond the version string

A rollout passes acceptance only when both **data plane and business plane** are healthy:

| Layer | Metrics/evidence |
| --- | --- |
| Broker node | Exact RabbitMQ/OTP patches, uptime, memory/disk alarms, CPU/disk I/O |
| Cluster | Node membership, partitions, mixed-version duration, feature flags |
| Queue | Queue type, quorum leader/members online, ready/unacked, DLQ/retry |
| Plugins | Enabled state on every node; Shovel/Federation/Streams health |
| Publisher | Confirm ACK/NACK, mandatory returns, confirm p95/p99, `IN_DOUBT` |
| Consumer | Registrations, ACK rate, redeliveries, processing p95/p99 |
| Java/Spring | JDK, resolved dependencies, connection recovery, exceptions |
| Business | Unique event IDs committed/s, oldest pending age, processing SLO |
| Operations | Alertmanager owners/runbooks, upgrade checkpoints, rollback/DR readiness |

### Observation milestones

- Pre-upgrade: baseline under representative normal/peak load.
- Post node A: quorum/performance, reconnections, and errors.
- Post nodes B/C: full cluster metrics and feature flags.
- Post app rollout: confirms/returns, listener ACK/DB COMMIT, DLQ.
- After a representative soak window: SLOs, capacity headroom, and stability.

If the Management UI throws JavaScript errors after upgrading, RabbitMQ docs advise **clearing browser cache/storage/cookies** for the Management origin; that is distinct from an AMQP data-plane outage. Never restart the broker before verifying whether it is purely a UI cache issue.

## 43. Practice exercise: designing a matrix to upgrade from 4.1 to 4.4

**Context:** production-like staging:

```text
Current:
  RabbitMQ 4.1.x on 3 nodes
  Erlang 27.x
  Quorum queue orders.created.q with 3 replicas
  rabbitmq_management and rabbitmq_prometheus
  Community delayed-message plugin still enabled
  Spring Boot app with Java 17 and AMQP 0-9-1 Java client
  Publisher confirms + consumer manual/AUTO ACK + DLQ

Goal:
  Upgrade to RabbitMQ 4.4.x
  Preserve business correctness, failover and SLO
```

### Part A — Read official matrices

1. Verify `4.1.x → 4.4.x` is not a supported direct rolling edge.
2. Select path `4.1.x → 4.2.x → 4.4.x`.
3. Verify **exact source/target patches** and OTP versions at each hop.
4. Record source feature flags required before each hop.
5. Inspect target release notes for deprecated/removed queue features.
6. Check Khepri/migration restrictions if the metadata store changes.

### Part B — Plugins/JDK

1. Inventory enabled plugins on each node.
2. Verify bundled plugins come from the matching target distribution.
3. For the delayed-message plugin: check maintainer status and pick a replacement or approved risk exception.
4. Run Maven dependency tree to inspect the resolved Java client.
5. Check Spring Boot starter/BOM and JDK compatibility.
6. Record the effective dependency graph and test identities.

### Part C — Execute in staging cluster

1. Use a supported snapshot/restore to seed staging close to source state.
2. Test confirms/returns/ACKs, retry/DLQ, and duplicate idempotency.
3. Run preflight: zero alarms, healthy quorum members/feature flags.
4. Upgrade node by node to 4.2.x, waiting for recovery each time.
5. Once all nodes run 4.2.x, verify and enable phase stable flags per docs.
6. Upgrade node by node to 4.4.x; verify plugins and runtime.
7. Once all nodes run 4.4, enable new stable flags.
8. Run full end-to-end tests, backlog drain, and load tests.

### Part D — Failure tests

1. Inject 1 node failure **in lab**, verifying quorum and Java reconnection.
2. Kill a consumer after DB COMMIT yet before ACK, verifying dedupe.
3. Sever publisher connection near confirm, recording `IN_DOUBT` and retrying with same event ID.
4. Fail a third-party plugin load in a disposable environment, verifying preflight blocks rollout.
5. Test TLS certificate chain mismatch without using `trust-all`.
6. Test queue declaration mismatch or removed deprecated features.
7. Verify alerts: no-consumers, DLQ growth, missing majority.

### Part E — Report

Include:

- Exact versions, artifact digests, JDK vendor/patch, plugin hashes.
- Official source links and verification dates.
- All upgrade edges and flag checkpoints.
- CI integration/fault/performance test run IDs.
- Quorum/leader/member health before and after.
- Confirm/return/ACK and unique committed event outcomes.
- Remaining breaking changes/risks.
- Go/no-go decision, owner, rollback/blue-green plan.

Never mark "PASS" after merely spinning up a fresh RabbitMQ 4.4 and connecting. **You must test upgrading from a 4.1 state carrying real data/messaging topology.**

## 44. Per-release version decision sheet template

| Field | Value to record |
| --- | --- |
| Service | `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` |
| Current RabbitMQ/OTP | Exact patches + node-by-node inventory |
| Target RabbitMQ/OTP | Exact patches + artifact digests |
| Upgrade edges | Source→intermediate→target per official docs |
| Metadata store | Mnesia/Khepri + known issues |
| Feature flags | Source stable enabled, target post-upgrade plan |
| Plugins | Bundled vs. third-party, build hashes + ownership |
| Java app | JDK vendor/patch, effective Spring Boot/Spring AMQP/Java client versions |
| Protocol | AMQP 0-9-1/1.0/Stream/MQTT/STOMP; actual required set |
| Queue/data contract | Quorum/classic/stream, confirms, ACKs, retry/DLX, idempotency |
| Security | CVEs, TLS, auth, cert/secret compatibility |
| Capacity | Peak/burst, one-node-down headroom, p99 confirm/processing |
| Tests | Syntax, startup, integration, failover, business reconciliation |
| Approval | Platform, app owner, on-call, security as needed |
| Fallback | Stop conditions, app rollback vs. blue-green vs. DR |
| Evidence | Sanitized logs, metrics, run IDs, timestamps, and release notes |

### Decision rule

```text
A deployment is GO only when:
  officially supported version/path
  AND all third-party plugins verified or replaced
  AND exact JDK/framework/client dependencies tested
  AND quorum and data-safety tests pass
  AND security and SLO gates pass
  AND approved recovery/cutover plan exists.
Otherwise: NO-GO or formally approved exception.
```

## 45. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| "Newest OTP always works with older RabbitMQ" | Node fails to start/join | Use exact patch compatibility matrix |
| Writing `RabbitMQ 4.3 supports OTP 29` for all patches | Misstates 4.3.5 support | OTP 29 starts at 4.3.7 |
| Using Erlang 28 across all 4.2 clusters | Known Khepri rolling issue | Check fresh-cluster-only caveats |
| Treating OTP 26 as production-supported for new builds | EOL/security exposure | Pick maintained Erlang per docs |
| Direct 4.1 → 4.4 rolling upgrade | Unsupported mixed-version | Go through 4.2 or blue-green |
| Skipping stable feature flags | New nodes may refuse to start | Enable at proper phases per upgrade docs |
| Enabling new flags in a mixed cluster | Old nodes fail to rejoin | Enable only after all nodes upgraded |
| Assuming downgrade always works | Data store/metadata incompatibility | Blue-green/DR plan |
| Copying bundled `.ez` plugin from old server | Bytecode mismatch | Use bundled plugin from matching distro |
| Copying arbitrary community plugins | Startup/routing failure | Verified artifacts + tests |
| Relying on unmaintained delayed-message plugin | Zero security/compat guarantees | Replace or obtain formal risk acceptance |
| Enabling plugins on one node only | Divergent node behavior | Inventory/validate across all nodes |
| Java client 5.x means broker must be 5.x | Wrong version selection | Separate client branch from server version |
| Confusing AMQP 0-9-1 with AMQP 1.0 | Incompatible APIs/semantics | Pick matching starter/client/protocol |
| "amqp-client supports JDK 8 so Boot 4.2 runs on Java 8" | App fails to run | Take maximum of minimum requirements |
| Overriding transitive `amqp-client` by gut feel | Breaks binary/framework behavior | Follow BOM + integration tests |
| Not pinning Docker image digests | Poor reproducibility | Lock versions/digests |
| CI tests fresh target install only | Misses migration failures | Test source-to-target path |
| Testing TCP connectivity only | Misses confirm/ACK/DLQ bugs | Multi-layer contract tests |
| Restarting a quorum-critical node | Majority loss | Pre-stop quorum safety check |
| Rolling back by deleting PVCs | Data loss | Recovery runbook/data protection |
| Purging queues on plugin failure | Business data loss | Preserve source/proper cutover |
| Assuming publisher confirm = consumer success | Wrong business SLO | Track unique committed IDs |
| Ignoring return callbacks | Unroutable events marked success | Mandatory + return handling |
| Retrying publisher timeouts with new event IDs | Duplicate side effects | Stable IDs + outbox/idempotency |
| Skipping TLS tests after Erlang/JDK upgrades | `SSLHandshakeException` | Full cert/crypto matrix |
| Metrics scraping works ≠ broker healthy | SLO may still fail | Synthetic + business metrics |
| Failing to update matrix after security patches | Stale knowledge | Record `verified_at` + ownership |

## 46. Self-check questions

1. Must RabbitMQ server version and RabbitMQ Java client version share the same number?
2. Why build a matrix mapping **exact RabbitMQ patches ↔ Erlang/OTP**, not just major/minor?
3. Does RabbitMQ 4.3.5 support Erlang 29?
4. Which RabbitMQ versions started supporting Erlang 29 as of this lesson's reference date?
5. What caveat applies to Erlang 28 on RabbitMQ 4.2/Khepri rolling upgrades?
6. Is OTP 26 still a long-term supported choice for new production deployments?
7. Should a cluster stay on mixed OTP majors long-term?
8. Which hops form the rolling path from RabbitMQ 4.1.x to 4.4.x?
9. Can RabbitMQ 4.2.x rolling-upgrade directly to 4.4.x?
10. Why can't you approve rolling upgrades solely by comparing version numbers?
11. At what points must feature flags be enabled?
12. Once enabled, can a feature flag be disabled?
13. When a target-only feature flag is enabled, what happens to older nodes?
14. How does Khepri in RabbitMQ 3.13 affect upgrading to 4.x?
15. How do bundled and community plugins differ in compatibility guarantees?
16. Why does `rabbitmq_delayed_message_exchange` need separate risk evaluation?
17. Why does copying `.ez` files from an older RabbitMQ to a newer one not guarantee execution?
18. What is the minimum JDK for AMQP 0-9-1 Java client 5.x?
19. What is the minimum JDK for RabbitMQ Stream Java Client 1.x?
20. Why won't Spring Boot 4.2 run on JDK 8 even though `amqp-client` 5.x supports JDK 8?
21. Why keep dependency versions aligned with Spring Boot's BOM?
22. Across what boundaries do AMQP 0-9-1 and AMQP 1.0 differ?
23. Which layers must be tested beyond an open AMQP TCP port?
24. What does `rabbitmqctl list_feature_flags` show?
25. Why is `check_if_node_is_quorum_critical` not a Kubernetes liveness probe?
26. During a rolling upgrade, when may you stop the second node?
27. Are RabbitMQ downgrades officially supported?
28. What mechanisms does blue-green need to avoid losing or duplicating logical events?
29. When the Java client reconnects after a broker restart, why can redeliveries occur?
30. Does a publisher confirm timeout prove the broker never received the message?
31. When a plugin fails to load, why must you not delete queues/exchanges?
32. Why must a compatibility matrix store sources and `verified_at`?
33. At which step must CI block the negative case `4.3.5 + OTP29`?
34. Why run stress/fault tests during both the mixed-version window and full target state?
35. Before declaring an upgrade complete, what data must be reconciled?

## 47. Key takeaways

**The RabbitMQ compatibility matrix is multi-dimensional: exact broker patch, Erlang/OTP, plugin artifacts, queue/metadata features, Java client branch, Spring Boot/Spring AMQP, JDK, and wire protocol.** A combination that "boots" is not necessarily "upstream-supported"; "upstream-supported" does not prove your app passed integration/chaos tests; "tests PASS" only clears go-live alongside owners, SLOs, security, and recovery plans.

Per official documentation as of **2026-11-28**, RabbitMQ **4.4.0–4.4.1** supports Erlang/OTP **27.0–29.x**; OTP 29 support in the 4.3 line starts at **4.3.7**, and full OTP 28 support starts at **4.3.6**. **RabbitMQ 4.1.x has no direct rolling path to 4.4.x**; it must pass through **4.2.x** or choose an appropriate migration strategy. All values **must be re-verified prior to any future upgrade**.

**Bundled** plugins ship tested with their exact RabbitMQ release; **community/in-house** plugins require verified binaries, maintenance/support checks, and independent tests. RabbitMQ **AMQP 0-9-1 Java client 5.x** supports JDK 8+, yet **Spring Boot 4.2** requires JDK 17+ and matching dependency trees/BOMs. AMQP 0-9-1, AMQP 1.0, and Stream protocol APIs are not interchangeable merely by bumping versions.

When upgrading clusters, **enable stable feature flags at the right phases, check quorum before every node, never assume downgrades are supported, preserve publisher confirms and consumer ACK-after-COMMIT, test reconnect/redelivery, and reconcile stable event IDs**. True success means the RabbitMQ cluster, plugins, and Java/Spring applications operate together within SLOs **and business semantics**, not simply running `rabbitmqctl status`.

## Official references

### RabbitMQ server, Erlang, and upgrades

- [RabbitMQ — Erlang Version Requirements (Compatibility Matrix)](https://www.rabbitmq.com/docs/which-erlang)
- [RabbitMQ — Upgrading RabbitMQ (Supported Paths, Plugins, Downgrades)](https://www.rabbitmq.com/docs/upgrade)
- [RabbitMQ — Rolling (In-place) Upgrade](https://www.rabbitmq.com/docs/rolling-upgrade)
- [RabbitMQ — Feature Flags](https://www.rabbitmq.com/docs/feature-flags)
- [RabbitMQ — Blue-Green Deployment](https://www.rabbitmq.com/docs/blue-green-upgrade)
- [RabbitMQ — Deprecated Features](https://www.rabbitmq.com/docs/deprecated-features)
- [RabbitMQ — Deprecated Features List](https://www.rabbitmq.com/release-information/deprecated-features-list)
- [RabbitMQ — Release Information](https://www.rabbitmq.com/release-information)

### Plugins and protocols

- [RabbitMQ — Plugins](https://www.rabbitmq.com/docs/plugins)
- [RabbitMQ — Community Plugins](https://www.rabbitmq.com/community-plugins)
- [RabbitMQ — Installing Third-party Plugins](https://www.rabbitmq.com/docs/community-plugins)
- [RabbitMQ — AMQP 0-9-1 Concepts](https://www.rabbitmq.com/tutorials/amqp-concepts)
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues)
- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl)

### Java, Spring, and business data

- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Java Client Support Timeline](https://www.rabbitmq.com/client-libraries/java-versions)
- [RabbitMQ — Java Client API Reference](https://rabbitmq.github.io/rabbitmq-java-client/api/current/)
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/)
- [Spring Boot — AMQP/RabbitMQ](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Spring Boot — System Requirements](https://docs.spring.io/spring-boot/system-requirements.html)
- [Spring Boot — Dependency Versions](https://docs.spring.io/spring-boot/appendix/dependency-versions/coordinates.html)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
