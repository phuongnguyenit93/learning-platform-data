# Managing Quorum Membership by Kafka Version Capabilities

## Objectives

KRaft stores Kafka metadata in a metadata log replicated across controllers. Controllers participate in a Raft quorum; for the quorum to keep electing leaders and writing metadata, a majority of voters must remain active. Therefore, adding or removing a controller changes the membership of a consensus system—it is not simply starting or stopping a process.

Membership management capabilities depend on the Kafka version and the quorum type with which the cluster was initialized. This lesson distinguishes static quorum from dynamic quorum, outlines key version milestones from Kafka 3.9 to 4.1, and explains how to inspect, add, and remove controllers safely.

After this lesson, you will be able to:

- Identify whether a cluster uses a static or dynamic KRaft quorum.
- Explain the difference between `controller.quorum.voters` and `controller.quorum.bootstrap.servers`.
- Determine membership modification capabilities based on version and `kraft.version`.
- Initialize a dynamic quorum, add new controllers, and monitor metadata replication.
- Remove a controller following the exact workflow for your running version.
- Plan an upgrade from a static quorum to a dynamic quorum once the cluster reaches Kafka 4.1 or later.

## 1. Controller Quorum and the Majority Principle

In KRaft, controllers manage metadata such as topics, partitions, broker registrations, and cluster configurations. Controllers jointly maintain the metadata log. One controller serves as leader of the metadata quorum; the remaining controllers act as followers/standbys and replicate the metadata log.

The quorum requires a majority of voters to keep operating. With `N` controller voters, the number of simultaneous failures that can be tolerated is:

`f = floor((N - 1) / 2)`

| Controller voters | Voters needed for majority | Controllers that can fail while quorum keeps working |
|---:|---:|---:|
| 1 | 1 | 0 |
| 3 | 2 | 1 |
| 5 | 3 | 2 |

Hence, production typically deploys 3 or 5 controller voters. Odd counts increase fault tolerance efficiently compared to adding one voter to make an even count. A single controller works for development or labs, but offers no controller fault tolerance.

Controllers should run on dedicated nodes separate from brokers in critical systems. Combined mode (`process.roles=broker,controller`) is convenient for small environments, but does not allow scaling or rolling-restarting controllers independently from brokers and reduces resource and operational isolation.

## 2. Static Quorum vs. Dynamic Quorum

KRaft provides two ways to define the set of controller voters:

| Attribute | Static quorum | Dynamic quorum |
|---|---|---|
| Identifying config | `controller.quorum.voters` | `controller.quorum.bootstrap.servers` and feature `kraft.version=1` |
| Voter membership | Statically declared in node configurations | Stored and updated inside the metadata quorum |
| Adding/removing voters | Requires version-specific static reconfiguration workflow; dynamic membership commands cannot be used | Provides `add-controller` and `remove-controller` commands |
| Meaning of configured list | IDs, hosts, and ports of all controller voters | Bootstrap endpoints for nodes to locate the quorum; not the authoritative membership list |
| Static-to-dynamic migration | Unsupported in Kafka 3.9 and 4.0 | Kafka 4.1 adds feature and node config upgrade workflow |

### 2.1. Static Quorum

Static quorum uses `controller.quorum.voters`. Every broker and controller must declare the same list of controllers with IDs, hostnames, and ports:

```properties
process.roles=controller
node.id=1
listeners=CONTROLLER://controller-1.example.com:9093
controller.listener.names=CONTROLLER
controller.quorum.voters=1@controller-1.example.com:9093,2@controller-2.example.com:9093,3@controller-3.example.com:9093
```

In static quorum, the voter list is defined when formatting storage and configuring the cluster. When the controller set needs to change, you cannot simply run `add-controller` or `remove-controller` as in dynamic quorum. You must follow a reconfiguration/rolling-restart procedure appropriate for the version and ensure all nodes share consistent configuration.

### 2.2. Dynamic Quorum

Dynamic quorum uses `controller.quorum.bootstrap.servers`:

```properties
process.roles=controller
node.id=1
listeners=CONTROLLER://controller-1.example.com:9093
controller.listener.names=CONTROLLER
controller.quorum.bootstrap.servers=controller-1.example.com:9093,controller-2.example.com:9093,controller-3.example.com:9093
```

This property gives brokers and controllers addresses to discover the metadata quorum, similar to `bootstrap.servers` for Kafka clients. The list should include multiple active controller endpoints for discovery resilience, though it is not the authoritative source of voter membership. Dynamic quorum stores the voter set in metadata; membership administration commands update that set.

When using dynamic quorum, do not configure `controller.quorum.voters` at the same time. Every broker and controller needs `controller.quorum.bootstrap.servers` to locate the controller quorum.

## 3. Capabilities by Kafka Version

Dynamic quorum was introduced via KIP-853 in Kafka 3.9. However, having dynamic quorum for new clusters and converting an existing running static cluster to dynamic are two different things.

| Version | Membership-related capability |
|---|---|
| Kafka 3.8 and earlier | KRaft uses static quorum with `controller.quorum.voters`; no KIP-853 dynamic membership |
| Kafka 3.9 | Can create new clusters with dynamic quorum and use add/remove controller commands; existing static clusters cannot yet convert to dynamic |
| Kafka 4.0 | KRaft is the sole metadata mode; dynamic quorum works for clusters initialized dynamically, but static-to-dynamic conversion is still unsupported |
| Kafka 4.1 and later | Adds upgrading static clusters to dynamic via `kraft.version=1` and node configuration updates; dynamic membership can then be used |

Two key milestones to remember:

- **Kafka 3.9:** introduces dynamic quorum for properly initialized new clusters.
- **Kafka 4.1:** adds an upgrade path from existing static clusters to dynamic quorum.

Do not assume a cluster is dynamic simply because Kafka binaries have been upgraded to 4.1 or newer. Quorum mode depends on the finalized feature level and how storage/cluster were initialized or upgraded.

## 4. Checking Quorum Type and Feature Level

Before modifying controllers, determine the current quorum type. Use `kafka-features.sh` against a controller endpoint:

```bash
bin/kafka-features.sh --bootstrap-controller controller-1.example.com:9093 describe
```

Read the `Feature: kraft.version` line:

- If `FinalizedVersionLevel` is `0`, the cluster is using static quorum.
- If the `kraft.version` feature does not appear, the cluster is likewise in static mode under this check.
- If `FinalizedVersionLevel` is `1` or higher, the cluster uses dynamic quorum.

Example static output:

```text
Feature: kraft.version  SupportedMinVersion: 0  SupportedMaxVersion: 1  FinalizedVersionLevel: 0  Epoch: 7
Feature: metadata.version  SupportedMinVersion: ...  SupportedMaxVersion: ...  FinalizedVersionLevel: ...
```

Example dynamic output:

```text
Feature: kraft.version  SupportedMinVersion: 0  SupportedMaxVersion: 1  FinalizedVersionLevel: 1  Epoch: 8
Feature: metadata.version  SupportedMinVersion: ...  SupportedMaxVersion: ...  FinalizedVersionLevel: ...
```

`kraft.version` is the feature level controlling KRaft quorum capabilities. `metadata.version` is the feature level for other metadata changes. Both relate to compatibility, yet they are not interchangeable.

Next, inspect quorum status:

```bash
bin/kafka-metadata-quorum.sh --bootstrap-controller controller-1.example.com:9093 describe --status
bin/kafka-metadata-quorum.sh --bootstrap-controller controller-1.example.com:9093 describe --replication
```

`describe --status` displays the metadata quorum leader, high watermark, current voters, and observers depending on version. `describe --replication` reports metadata log replication progress across members. These are essential checks before and after any membership change.

## 5. Initializing a Dynamic Quorum for a New Cluster

In Kafka 3.9 and later, dynamic quorum is enabled during storage formatting without configuring `controller.quorum.voters` and by using one of the dynamic bootstrap options such as `--standalone`, `--initial-controllers`, or `--no-initial-controllers`.

### 5.1. Initializing the First Controller

Generate a cluster ID and format the first controller:

```bash
CLUSTER_ID=$(bin/kafka-storage.sh random-uuid)

bin/kafka-storage.sh format \
  --cluster-id "$CLUSTER_ID" \
  --standalone \
  --config config/controller-1.properties
```

`--standalone` creates the initial metadata quorum with this controller as the sole voter. Then start the controller. Once the quorum is ready, additional controllers can be added via dynamic membership.

### 5.2. Initializing Multiple Controllers from the Start

You can format multiple controllers with `--initial-controllers`. Each controller must use the same cluster ID and the exact same initial controllers list. Each controller has its own node ID, host, port, and directory ID:

```bash
CLUSTER_ID=$(bin/kafka-storage.sh random-uuid)
C1_UUID=$(bin/kafka-storage.sh random-uuid)
C2_UUID=$(bin/kafka-storage.sh random-uuid)
C3_UUID=$(bin/kafka-storage.sh random-uuid)

bin/kafka-storage.sh format \
  --cluster-id "$CLUSTER_ID" \
  --initial-controllers "1@controller-1:9093:$C1_UUID,2@controller-2:9093:$C2_UUID,3@controller-3:9093:$C3_UUID" \
  --config config/controller.properties
```

Run the format command on each controller with the same cluster ID and identical `--initial-controllers` string. The example above shows the syntax; in practice, record the generated UUIDs and use them consistently across all three nodes. Never generate different UUIDs for the same controller across format runs.

Initializing one voter first and adding controllers afterward is often easier to scale and observe. If using `--initial-controllers`, ensure all controllers are formatted and started according to the chosen bootstrap plan.

## 6. Adding a Controller to a Dynamic Quorum

Adding a controller consists of three stages: provisioning storage, letting the node sync metadata, and only then promoting the node to voter.

### 6.1. Preparing the New Controller Configuration

Example new controller with node ID `4`:

```properties
process.roles=controller
node.id=4
listeners=CONTROLLER://controller-4.example.com:9093
controller.listener.names=CONTROLLER
controller.quorum.bootstrap.servers=controller-1.example.com:9093,controller-2.example.com:9093,controller-3.example.com:9093
log.dirs=/var/lib/kafka/controller-4
```

Key points to verify:

- Use the same cluster ID as the existing cluster.
- Pick an unused `node.id` in the cluster.
- Use a fresh, durable storage directory for the new controller.
- `controller.quorum.bootstrap.servers` must contain at least one controller currently in the quorum; listing multiple existing endpoints is recommended.
- Do not declare `controller.quorum.voters` in dynamic quorum.

Format storage for the new controller:

```bash
bin/kafka-storage.sh format \
  --cluster-id <CLUSTER_ID> \
  --config config/controller-4.properties \
  --no-initial-controllers
```

`--no-initial-controllers` is used when adding a node to an existing cluster. It prevents the new controller's storage from bootstrapping a separate voter set independent of the existing cluster.

### 6.2. Starting and Waiting for Metadata Replication

Start the new controller using your environment's service/orchestrator workflow. Then check replication from an existing controller:

```bash
bin/kafka-metadata-quorum.sh \
  --bootstrap-controller controller-1.example.com:9093 \
  describe --replication
```

The new controller must catch up to the active controller's metadata log before being added to the voter set. During this period, the new controller may appear as an observer. Wait until lag reaches 0 or caught-up status matches your version's indicators.

### 6.3. Adding the Controller to the Voter Set

Once the new controller has caught up, run `add-controller`. `--command-config` points to the configuration of the controller being added; that file supplies connection and `AdminClient` authentication settings:

```bash
bin/kafka-metadata-quorum.sh \
  --command-config config/controller-4.properties \
  --bootstrap-controller controller-1.example.com:9093 \
  add-controller
```

You can use `--bootstrap-server broker-1.example.com:9092` instead of `--bootstrap-controller` if operating via a broker endpoint. With SASL/SSL or other `AdminClient` settings, ensure `controller-4.properties` contains all required security properties.

After the command succeeds, inspect the quorum again:

```bash
bin/kafka-metadata-quorum.sh \
  --bootstrap-controller controller-1.example.com:9093 \
  describe --status
```

Verify the new controller ID appears in `CurrentVoters`, the quorum maintains a healthy voter majority, and replication lag does not spike abnormally.

## 7. Removing a Controller from a Dynamic Quorum

Before removing, obtain the exact controller ID and directory ID. You can read them from `CurrentVoters` in the output of:

```bash
bin/kafka-metadata-quorum.sh \
  --bootstrap-controller controller-1.example.com:9093 \
  describe --status
```

For example, a voter may appear as:

```text
CurrentVoters: [{"id": 1, "directoryId": "...", "endpoints": ["CONTROLLER://controller-1:9093"]}, ...]
```

`controller-id` is the controller's node ID; `controller-directory-id` is the directory ID generated when formatting storage. Never guess or reuse another controller's directory ID.

### 7.1. Removal Order Depends on Version

Kafka 4.1 documentation notes that prior to KIP-996 pre-vote implementation, you should shut down the controller being removed before running `remove-controller`. Newer Kafka documentation (e.g., Kafka 4.4) instructs removing the controller from the voter set first and then shutting it down. Therefore, do not copy the operation order from a different version; verify the exact documentation/CLI for your running cluster's version.

Example syntax for removing a controller in dynamic quorum:

```bash
bin/kafka-metadata-quorum.sh \
  --bootstrap-controller controller-1.example.com:9093 \
  remove-controller \
  --controller-id 4 \
  --controller-directory-id <DIRECTORY_ID>
```

On supporting versions, you can add `--unregister` to both remove the voter and unregister the controller from cluster metadata. Without that flag, a controller removed from the voter set can be unregistered separately with `kafka-cluster.sh unregister-controller` after the controller has stopped. Check `kafka-metadata-quorum.sh remove-controller --help` and `kafka-cluster.sh unregister-controller --help` on your exact binary before executing.

### 7.2. Verification After Removal

After removing and shutting down the controller in your version's required order:

1. Run `describe --status` and confirm the controller is no longer in `CurrentVoters`.
2. Verify the remaining voter count still holds majority and meets fault tolerance goals.
3. Run `describe --replication` to confirm remaining controllers replicate the metadata log cleanly.
4. Inspect controller and broker logs for unexpected elections or connection errors.
5. Decommission old host/storage only after confirming cluster stability and completing unregistration (if required).

Never delete a controller's metadata directory before completing membership operations. If the quorum has already lost majority, restore enough controllers to regain quorum before making membership changes; you cannot rely on a remove command to fix a quorum that cannot elect a leader.

## 8. Upgrading Static Quorum to Dynamic Quorum with Kafka 4.1+

Kafka 3.9 and 4.0 support creating new dynamic quorums but lack a procedure to convert existing static quorums to dynamic. Kafka 4.1 adds this capability by upgrading `kraft.version` and updating configurations across all nodes.

This is a cluster feature upgrade, not just a one-line config edit. Perform it only after Kafka software across the cluster has been upgraded to a supported version (4.1 or later), following the cluster upgrade guide.

### 8.1. Inspecting Current State

```bash
bin/kafka-features.sh \
  --bootstrap-controller controller-1.example.com:9093 \
  describe
```

If `kraft.version` shows `FinalizedVersionLevel: 0` or is absent, the cluster is still a static quorum. Record `metadata.version`, binary versions, controller voter list, and current configs before making changes.

### 8.2. Upgrading the Feature Level

On a cluster already running Kafka 4.1 or later, upgrade only the KRaft feature:

```bash
bin/kafka-features.sh \
  --bootstrap-server broker-1.example.com:9092 \
  upgrade --feature kraft.version=1
```

You can upgrade all release features together using `--release-version 4.1`, though that also updates other feature versions for the release. If the goal is solely enabling dynamic controller quorum, upgrading `kraft.version=1` specifically makes the change scope clearer.

Re-read feature state and confirm `FinalizedVersionLevel: 1` before changing node configurations.

### 8.3. Updating Configurations on All Brokers and Controllers

Once the feature version upgrade succeeds, update every broker and controller:

```properties
# Remove the old static configuration:
# controller.quorum.voters=1@controller-1:9093,2@controller-2:9093,3@controller-3:9093

# Add the endpoint list used for bootstrap/discovery:
controller.quorum.bootstrap.servers=controller-1:9093,controller-2:9093,controller-3:9093
```

`controller.quorum.voters` is deprecated in KRaft version 1. Do not keep that static setting while transitioning to dynamic. Every node must be updated consistently; apply changes using a validated rolling restart/reconfiguration workflow for your deployed version.

### 8.4. Post-Upgrade Verification

Re-check feature levels:

```bash
bin/kafka-features.sh --bootstrap-controller controller-1:9093 describe
```

Verify node configurations and metadata quorum:

```bash
bin/kafka-metadata-quorum.sh --bootstrap-controller controller-1:9093 describe --status
bin/kafka-metadata-quorum.sh --bootstrap-controller controller-1:9093 describe --replication
```

Only after `kraft.version` is finalized at level 1, all nodes use `controller.quorum.bootstrap.servers`, and the quorum is healthy should you begin managing membership with `add-controller`/`remove-controller`.

## 9. Safety Principles When Changing Membership

- Change one controller at a time; wait for replication and quorum to stabilize before the next step.
- Never reduce voter count below the required majority. For example, in a 3-voter quorum, do not remove another controller if one voter is already down.
- Prefer keeping an odd voter count (3 or 5) for sensible fault tolerance.
- Newly added controllers must synchronize metadata before being promoted to voter.
- Use a unique `node.id` and the exact directory ID matching the controller's storage.
- Never copy an entire metadata directory from another controller to spin up a new controller.
- Ensure networking, DNS, listeners, and TLS/SASL for controller endpoints work before making changes.
- Capture `describe --status`, `describe --replication`, and feature levels before and after operations as verification evidence.
- Do not confuse `controller.quorum.bootstrap.servers` with the voter list: editing the bootstrap list does not automatically add or remove voters from the quorum.
- Never run dynamic membership commands on a static quorum; verify `kraft.version` first.
- In combined mode, controller and broker share the same node; changing controller membership directly affects broker capacity as well. Production should use dedicated controllers when independent scaling is needed.

## 10. Common Troubleshooting

| Symptom | Common cause | Remediation |
|---|---|---|
| `add-controller` unsupported | Cluster is on static quorum or `kraft.version` not finalized at level 1 | Check `kafka-features.sh describe`; only convert static to dynamic on Kafka 4.1+ via upgrade procedure |
| New controller fails to catch up | Wrong cluster ID, wrong bootstrap endpoint, listener/firewall/DNS, or interrupted metadata replication | Check storage formatting, listener config, and `describe --replication`; inspect controller logs |
| `add-controller` rejects request | `--command-config` does not point to the new controller or lacks an active quorum endpoint | Pass the new controller's config and ensure `controller.quorum.bootstrap.servers` includes existing controllers |
| `remove-controller` fails | Wrong controller ID/directory ID, unhealthy quorum, or wrong shutdown order for version | Read `describe --status`, verify ID and directory ID, check version-specific docs |
| Quorum has no leader after removal | Remaining voters do not form majority or multiple controllers failed simultaneously | Restore enough controllers to regain majority; never continue membership edits while quorum is unstable |
| Brokers fail to connect to controllers after config change | Some nodes still have `controller.quorum.voters` or wrong bootstrap endpoints | Audit config across all brokers/controllers and perform planned rolling restarts |
| Old controller reappears after decommissioning | Not unregistered or old process still running and re-registering | Stop the exact process, verify removal from voter set, then unregister per version capability |

## 11. Practice Labs and Self-Check

### Lab A — Identifying Static and Dynamic Quorum

1. Run `kafka-features.sh describe` to read `kraft.version`.
2. Run `kafka-metadata-quorum.sh describe --status` and record `CurrentVoters`.
3. Inspect node configs to see whether they use `controller.quorum.voters` or `controller.quorum.bootstrap.servers`.
4. Conclude the quorum type and explain why you cannot rely solely on configuration file names.

### Lab B — Adding a Controller to a Dynamic Quorum

1. Bootstrap a dynamic quorum with one initial controller using `--standalone`.
2. Prepare a second controller with its own node ID and storage.
3. Format the new controller using `--no-initial-controllers` and the same cluster ID.
4. Start the new controller and monitor `describe --replication`.
5. Once the new controller catches up, run `add-controller` with the proper `--command-config` file.
6. Read `describe --status` and verify the new controller appears in `CurrentVoters`.

### Lab C — Analyzing an Upgrade Plan

A static KRaft cluster currently runs Kafka 3.8 with three controllers. Plan the conversion to dynamic quorum and answer:

- Why can't `add-controller` be run directly on the 3.8 cluster?
- Which minimum version must binaries be upgraded to before upgrading `kraft.version`?
- Which command checks feature levels and which command upgrades `kraft.version`?
- Which configuration settings must change across all brokers/controllers?
- What checks are required before and after rolling restarts?

### Self-Check Questions

1. How many controller failures can a three-controller quorum tolerate? Why?
2. How does `controller.quorum.voters` differ in meaning from `controller.quorum.bootstrap.servers`?
3. Under what conditions does Kafka 3.9 support dynamic quorum? What limitation applies to older static clusters?
4. What membership-related upgrade capability does Kafka 4.1 add?
5. Why must a new controller sync metadata before running `add-controller`?
6. Why must you provide both controller ID and directory ID when removing a controller?
7. Why might shutdown/remove ordering differ between Kafka 4.1 and newer Kafka documentation?
8. If the quorum has lost majority, why should you not proceed with membership changes?

## Conclusion

KRaft quorum membership management capabilities are governed by the quorum type and cluster feature version. Kafka 3.9 introduces dynamic quorum for new clusters; Kafka 4.1 adds an upgrade path from static to dynamic quorum via `kraft.version=1`. In dynamic quorum, a new controller must be formatted, synchronize metadata, and only then be promoted to voter; when removing a controller, use the exact ID, directory ID, and version-specific sequence. Always verify feature levels, the voter set, and replication state before and after every change to preserve quorum majority and avoid losing metadata management capability.

## References

- [Apache Kafka 3.9 — KRaft operations](https://kafka.apache.org/39/operations/kraft/)
- [Apache Kafka 4.0 — KRaft operations](https://kafka.apache.org/40/operations/kraft/)
- [Apache Kafka 4.1 — KRaft operations and static-to-dynamic upgrade](https://kafka.apache.org/41/operations/kraft/)
- [Apache Kafka 4.4 — KRaft operations and controller membership changes](https://kafka.apache.org/44/operations/kraft/)
- [Apache Kafka 3.9 release announcement — Dynamic KRaft Quorums](https://kafka.apache.org/blog/2024/11/06/apache-kafka-3.9.0-release-announcement/)
