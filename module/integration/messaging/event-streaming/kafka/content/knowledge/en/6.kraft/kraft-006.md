# Cluster ID, Node ID, and Storage Directory Initialization

In Kafka running in KRaft mode, each cluster needs a shared cluster identifier, each Kafka process needs a unique node identifier, and each storage directory must be initialized with appropriate metadata. These three concepts are related but not interchangeable. If the cluster ID, node ID, or storage formatting is misconfigured, a broker or controller may fail to start, fail to join the right cluster, or refuse to use existing data.

KRaft uses a group of controllers to manage cluster metadata and store metadata in the metadata log. Brokers store partition data in log directories. Before starting a node for the first time, operators must prepare the configuration, generate or obtain the cluster ID, assign the right node ID to that machine, and format storage directories using the `kafka-storage` tool matching the deployed Kafka version.

## Lesson Objectives

After this lesson, you will be able to:

- Distinguish between cluster ID, node ID, and directory ID in KRaft.
- Choose stable, unique node IDs for brokers, controllers, or combined nodes.
- Explain the roles of `process.roles`, `node.id`, `log.dirs`, and `metadata.log.dir`.
- Generate a cluster ID and format storage using `kafka-storage.sh` or the corresponding Windows script.
- Prepare multiple nodes in the same cluster using a shared cluster ID and distinct node IDs.
- Inspect formatted metadata and safely troubleshoot identity or directory permission errors.

## 1. Three Identifiers to Distinguish

### 1.1. Cluster ID: Identifier for the Entire Cluster

The cluster ID identifies a Kafka cluster. Every node joining the same KRaft cluster must be formatted with the same cluster ID. The cluster ID is written into the node's storage metadata, including the `meta.properties` file, and is used to verify which cluster the data on disk belongs to.

The cluster ID is not a network address, topic name, or node ID. It does not change with the number of brokers/controllers. When adding a new node to an active cluster, that node must be initialized with the target cluster's cluster ID—never generate a different cluster ID.

Kafka provides the `random-uuid` command in the `kafka-storage` tool to generate a cluster ID for a new cluster. Record the generated value and distribute it accurately to all nodes joining the cluster. Do not invent arbitrary strings or re-run ID generation independently on each host.

### 1.2. Node ID: Identifier for a Kafka Process

`node.id` is the integer identifier of a node in a KRaft cluster. Every Kafka process requires a stable node ID that does not collide with any other node in the same cluster. A node can run the broker role, controller role, or both depending on `process.roles`.

In KRaft configuration, `node.id` identifies the local node. For a combined `broker,controller` node, the same node ID represents the process serving both roles. In a role-separated model, controllers and brokers are distinct nodes, each with its own node ID.

The node ID must remain consistent between `server.properties` and the formatted storage metadata. If `node.id` is changed after formatting, Kafka can detect the metadata mismatch and refuse to start. Never change the ID merely to work around a startup error; determine which node owns which data and follow a controlled node replacement or recovery procedure.

### 1.3. Directory ID: Identifier for a Storage Directory

KRaft stores metadata identifying each storage directory. The `meta.properties` file in each formatted directory can contain `directory.id` alongside `cluster.id` and `node.id`. Directory IDs are managed by Kafka to distinguish storage directories, especially when a broker uses multiple log directories.

A directory ID is neither a cluster ID nor a node ID:

| Identifier | Scope | Rule |
|---|---|---|
| `cluster.id` | Entire cluster | All nodes in the same cluster share one value |
| `node.id` | One Kafka node | Each node in the cluster has a unique value, stable across restarts |
| `directory.id` | One storage directory | Kafka generates and manages the identifier for each formatted directory |

Never copy a `meta.properties` file from another node to initialize a new node. Doing so can give the new node the old storage's node ID or directory ID and cause identity conflicts. Always let the format tool generate metadata for the specific node and its directories.

## 2. Node Roles and Identity Configuration

KRaft uses `process.roles` to declare the role of a Kafka process:

| Value | Role |
|---|---|
| `broker` | Receives and serves data requests, stores partition replicas |
| `controller` | Participates in the controller quorum and manages cluster metadata |
| `broker,controller` | A single process serving both roles |

Each node declares its own `node.id`. In static quorum configurations, `controller.quorum.voters` lists controller node IDs and addresses. In versions supporting dynamic quorum, controller bootstrap configuration and initial bootstrapping may differ. Use the configuration pattern appropriate for your running Kafka version; do not mix quorum properties across different configuration generations.

Example of a single combined KRaft node for learning or single-machine development:

```properties
process.roles=broker,controller
node.id=1

listeners=PLAINTEXT://:9092,CONTROLLER://:9093
advertised.listeners=PLAINTEXT://localhost:9092
controller.listener.names=CONTROLLER
inter.broker.listener.name=PLAINTEXT
listener.security.protocol.map=CONTROLLER:PLAINTEXT,PLAINTEXT:PLAINTEXT

controller.quorum.voters=1@localhost:9093

log.dirs=/var/lib/kafka/data
metadata.log.dir=/var/lib/kafka/metadata
```

This is an illustrative configuration for a static quorum model with one controller. Listeners, advertised addresses, and quorum settings must be adapted to your actual network, security, and Kafka version. Production environments typically separate controllers from brokers to limit impact when brokers experience heavy load or maintenance.

### 2.1. Node ID in the Controller Quorum

With static `controller.quorum.voters`, each entry has the form `nodeId@host:port`. The node ID in the list must match the `node.id` of the corresponding controller. For example:

```properties
# On controller node 1
process.roles=controller
node.id=1
controller.quorum.voters=1@controller-1:9093,2@controller-2:9093,3@controller-3:9093

# On controller node 2
process.roles=controller
node.id=2
controller.quorum.voters=1@controller-1:9093,2@controller-2:9093,3@controller-3:9093
```

The quorum list describes the same set of controllers across relevant nodes; `node.id` varies per node. In a role-separated model, broker-only nodes also need settings to connect to the controller quorum per the corresponding Kafka version's documentation, even though brokers themselves are not in the voter list.

With dynamic quorum, the initial controller list is established through that version's bootstrap/format process. Do not attempt to add or remove voters merely by editing `node.id`; quorum membership changes are a separate administrative operation.

## 3. Storage Directories in KRaft

### 3.1. `log.dirs`: Where Partition Data Is Stored

`log.dirs` specifies one or more directories used by a broker to store partition logs. Multiple paths can be configured, separated by commas:

```properties
log.dirs=/data/kafka-1,/data/kafka-2
```

Kafka distributes partition logs across these directories via its storage management mechanism. When using multiple disks, monitor capacity, I/O latency, permissions, and failure recovery for each path.

Data directories contain log segments, indexes, and partition-related metadata. Do not place these directories on ephemeral locations if data must survive restarts. In production, use durable volumes/disks and configure ownership for the Kafka service account.

### 3.2. `metadata.log.dir`: Where the Metadata Log Is Stored

KRaft controllers store cluster metadata in the metadata log. The `metadata.log.dir` property specifies the directory containing this log. If unconfigured, Kafka uses the first directory in `log.dirs` as the metadata log location according to the version's default rule.

Example separating metadata and partition data:

```properties
metadata.log.dir=/data/kafka-metadata
log.dirs=/data/kafka-data-1,/data/kafka-data-2
```

Separating the metadata directory can keep I/O and storage lifecycles cleaner. However, this remains critical cluster data; it must be backed up/recovered per Kafka procedures, protected from accidental deletion, and placed on durable storage.

### 3.3. Metadata Structure After Formatting

After running the format command successfully, storage directories are initialized and contain a `meta.properties` file. Exact contents can vary by version, but typically include fields similar to:

```properties
version=1
cluster.id=AbCdEfGhIjKlMnOpQrStUv
node.id=1
directory.id=QxYz...
```

This is an illustrative example, not literal values to copy into a file. Kafka writes the appropriate metadata fields automatically during formatting. Do not manually edit `meta.properties`, copy it from another node, or assign `directory.id` yourself.

## 4. Storage Initialization Workflow for a New Cluster

Storage initialization prepares on-disk metadata before starting nodes. The general procedure consists of:

1. Finalize topology: which nodes are controllers, brokers, or combined.
2. Assign a stable, unique `node.id` to each node.
3. Declare `process.roles`, listeners, quorum settings, and storage paths.
4. Generate a single cluster ID for the new cluster and save that value.
5. Format storage on each node with the same cluster ID and that node's configuration.
6. Verify metadata, permissions, and paths before starting Kafka.
7. Start the controller quorum according to your chosen order and deployment flow, then start brokers if roles are separated.

```mermaid
flowchart TD
    A[Design topology and node roles] --> B[Assign unique node.id]
    B --> C[Configure listeners, quorum, and storage paths]
    C --> D[Generate a cluster ID]
    D --> E[Format storage for each node]
    E --> F{Metadata and permissions valid?}
    F -- No --> G[Investigate config and storage]
    G --> E
    F -- Yes --> H[Start controller quorum]
    H --> I[Start brokers and verify cluster]
```

### 4.1. Generating a Cluster ID

On Linux or macOS, run from the Kafka distribution directory:

```bash
KAFKA_CLUSTER_ID="$(bin/kafka-storage.sh random-uuid)"
printf '%s\n' "$KAFKA_CLUSTER_ID"
```

Store this value in deployment records or an appropriate secret/configuration store so it is used consistently across nodes. The generation command produces a new ID every time; do not re-run it separately on each machine in the same cluster.

On Windows PowerShell, scripts are typically located in `bin\windows`:

```powershell
$KAFKA_CLUSTER_ID = .\bin\windows\kafka-storage.bat random-uuid
$KAFKA_CLUSTER_ID
```

Script names and configuration locations may differ by distribution package. Check the `bin` directory of your installed Kafka version.

### 4.2. Formatting a Standalone KRaft Node

The following example illustrates initializing a single KRaft node using dynamic quorum and a prepared `server.properties`. That configuration file must follow the dynamic quorum template of the corresponding Kafka version; do not simultaneously include the static quorum `controller.quorum.voters` property from the earlier example:

```bash
bin/kafka-storage.sh format \
  --cluster-id "$KAFKA_CLUSTER_ID" \
  --config config/kraft/server.properties \
  --standalone
```

With Windows PowerShell:

```powershell
.\bin\windows\kafka-storage.bat format `
  --cluster-id $KAFKA_CLUSTER_ID `
  --config .\config\kraft\server.properties `
  --standalone
```

`--standalone` fits bootstrapping an independent single controller on Kafka versions supporting this option. This is an example for local development/labs; never use the standalone option to accidentally initialize a multi-controller production quorum.

### 4.3. Formatting Multiple Nodes in the Same Cluster

In a multi-node cluster, each node has its own config file and its own `node.id`. The operator generates one cluster ID once, then passes that exact value when formatting each node:

| Host | Example role | `node.id` | Cluster ID |
|---|---|---:|---|
| `controller-1` | controller | 1 | Shared cluster ID |
| `controller-2` | controller | 2 | Shared cluster ID |
| `controller-3` | controller | 3 | Shared cluster ID |
| `broker-1` | broker | 4 | Shared cluster ID |
| `broker-2` | broker | 5 | Shared cluster ID |

On each machine, run the format command matching that Kafka version's config and quorum guidance. KRaft versions supporting dynamic quorum provide initial controller bootstrap procedures, such as `--initial-controllers`; static quorum configurations have their own voter declarations. Flag syntax and requirements vary by version, so inspect `kafka-storage.sh format --help` and distribution documentation before running.

Consistency must be maintained: every node in the cluster must share the same cluster ID, and each node ID must match its node config without duplicates. Never run `--standalone` separately on each controller and expect them to merge into a production quorum. A quorum must be bootstrapped under a shared plan.

### 4.4. Formatting Is Not a Regular Directory Creation Command

The format command initializes metadata storage so Kafka knows which cluster and node own the data. It creates or updates metadata files inside configured paths. Therefore, before running it, verify:

- Are `log.dirs` and `metadata.log.dir` accurate for this node?
- Does the Kafka service account have read/write and file creation permissions?
- Does the directory already hold data from another cluster or node?
- Do the cluster ID and node ID match deployment records?
- Is this fresh storage needing initialization, or existing storage needing recovery?

Never reformat a directory already containing data just because a broker fails to start. Read the error logs, verify the cluster ID/node ID, and check permissions first. Reformatting or deleting storage can destroy data and metadata required for the node to participate in the cluster.

## 5. Pre-Startup Configuration Verification

### 5.1. Checking Identity and Storage Properties

Before formatting, review each node's configuration file:

| Property | What to check |
|---|---|
| `process.roles` | Role matches the designed topology |
| `node.id` | Unique across the cluster and matches the target node |
| `controller.listener.names` | Controller listener name exists in `listeners` |
| `controller.quorum.voters` or quorum bootstrap config | Matches quorum mode and Kafka version |
| `log.dirs` | Partition data paths are accurate, durable, and writable |
| `metadata.log.dir` | Metadata log path is accurate; if omitted, understand the default location |
| `listeners` | Binds the expected interface and port |
| `advertised.listeners` | Address reachable by clients/other brokers; avoid localhost-only addresses in production |

### 5.2. Inspecting Formatted Storage Information

Kafka versions include an `info` subcommand in the storage tool to display information about configured directories. For example:

```bash
bin/kafka-storage.sh info --config config/kraft/server.properties
```

Command names and flags may differ across versions. If your distribution does not support that exact syntax, check `bin/kafka-storage.sh help` or `bin/kafka-storage.sh info --help`. You can inspect `meta.properties` to verify cluster ID, node ID, and directory ID, but only read the file—never edit it manually.

### 5.3. Checking Permissions and Disk Space

The Kafka process needs read/write permissions on storage directories. On Linux, directories are usually owned by the Kafka service user. For example:

```bash
sudo install -d -o kafka -g kafka /data/kafka-data
sudo install -d -o kafka -g kafka /data/kafka-metadata
```

Adjust user/group and paths to match your actual setup. On Windows, the service account needs corresponding permissions on declared drives and directories. Also check free disk space, mount points, and backup/monitoring policies before putting the node into service.

## 6. Starting Nodes After Formatting

Once formatting succeeds and metadata is verified, start the node using the same configuration used for formatting. For example:

```bash
bin/kafka-server-start.sh config/kraft/server.properties
```

On Windows:

```powershell
.\bin\windows\kafka-server-start.bat .\config\kraft\server.properties
```

Kafka must be started with the exact config file and formatted storage directories. When using multiple controllers, follow your Kafka version's quorum bootstrap order; once the controller quorum is ready, brokers can register and serve data according to topology.

After startup, check startup logs, controller quorum state, broker registration, and client connectivity. Do not conclude a cluster is healthy just because a process opened a port; verify the node joined the right cluster and metadata is synchronized.

## 7. Common Identity and Storage Errors

| Symptom | Possible cause | Investigation steps |
|---|---|---|
| `InconsistentClusterIdException` | Storage contains a different cluster ID than the cluster the node is joining | Compare cluster ID in deployment config and `meta.properties`; verify data origin before changing anything |
| Node ID does not match metadata | `node.id` changed after storage was formatted or storage belongs to another node | Check `node.id` in config and metadata of each directory |
| Node fails to join controller quorum | Wrong voter node ID/address, listener failed to bind, or inconsistent quorum config | Verify voter IDs, host/port, listeners, and controller logs |
| Cannot open storage directory | Wrong path, unmounted volume, or missing permissions | Verify path, mount status, owner/group, and read/write permissions |
| Format error because directory is already formatted | Storage already holds metadata or belonged to a prior node/cluster | Verify storage origin; do not bypass warnings or delete data reflexively |
| Broker starts but metadata log is not in expected location | `metadata.log.dir` unset or config differs from formatted config | Verify the actual config file used and default metadata location |
| Two nodes share the same node ID | Copied config without updating ID | Assign unique node IDs per process and format fresh storage for the right node |

### 7.1. Do Not Use `--ignore-formatted` to Mask Errors

Some versions of the storage tool support `--ignore-formatted` to skip already-formatted directories when operating on multiple directories or executing documented workflows. This flag does not fix a wrong cluster ID or node ID and is not a safe way to re-run format when storage state is unclear.

Only use this option when an operational procedure explicitly calls for it, you have confirmed which directories are skipped, and you know exactly which node owns the existing metadata. If unsure, stop and inspect storage first.

## 8. Distinguishing New Cluster Creation, Adding Nodes, and Replacing Nodes

These three operations follow different identity rules:

| Operation | Cluster ID | Node ID | Storage |
|---|---|---|---|
| Create a new cluster | Generate one new unique ID for the cluster | Assign distinct IDs to each node | Format fresh storage for nodes per bootstrap workflow |
| Add a new node to an existing cluster | Use the existing cluster ID | Assign an unused node ID per plan | Format fresh storage with existing cluster ID and new node config |
| Replace a failed node | Keep the cluster's cluster ID | Follow replacement plan and node ID ownership | Recover/format storage per runbook; never casually delete or reuse stale storage |

When replacing a node, determine where replica data still resides, whether the node ID should be reused, whether the metadata quorum needs updating, and whether an old volume might accidentally be attached to the new machine. Node replacement is a cluster recovery operation, not simply generating random IDs and running format.

## 9. Pre-Format Production Checklist

Before running format on any production node, confirm:

1. Cluster ID is issued and recorded in official deployment records.
2. Node ID is uniquely and stably allocated and cross-checked against topology.
3. `process.roles` and quorum settings match the Kafka version.
4. `log.dirs` and `metadata.log.dir` point to the correct node volumes.
5. Storage directories are newly approved targets or part of a concrete recovery plan.
6. Ownership, permissions, disk capacity, and mount points are verified.
7. The format command is verified against `--help` of the exact Kafka version.
8. Cluster ID, node ID, and paths are peer-reviewed before execution.
9. Startup plan for the controller quorum and brokers post-format is ready.
10. Recovery runbook is prepared in case a node fails to start or metadata mismatches.

## 10. Self-Check Exercise

A KRaft cluster has three controllers and two broker-only nodes using IDs 1 through 5. Answer the following:

1. How many cluster IDs need to be generated for all five nodes?
2. Does each node need a unique node ID? Which property must controller IDs in `controller.quorum.voters` match?
3. If `broker-1` uses `node.id=4`, can `broker-2` also use `node.id=4`?
4. Who creates `directory.id` in `meta.properties`, and can it be copied from another controller?
5. If `metadata.log.dir` is not configured, which location should be checked under default rules?
6. Does a new broker joining an existing cluster need a new cluster ID or the existing cluster ID?
7. Why should you not re-run format on a directory containing data merely to fix a startup error?

Hint: cluster ID belongs to the entire cluster; node ID identifies each process; directory ID identifies each storage directory. Creating a new cluster, adding a node, and replacing a node are three distinct procedures.

## Conclusion

Initializing KRaft storage requires three accurate identity layers: a shared cluster ID across the cluster, a unique and stable node ID per node, and Kafka-managed directory IDs per storage directory. `log.dirs` stores partition data; `metadata.log.dir` stores KRaft's metadata log. When roles, listeners, quorum settings, and paths are configured properly, operators can format storage for new nodes consistently. For storage already holding data, verify the cluster ID, node ID, and directory origin before taking any action; reformatting or deleting directories can destroy a node's ability to recover.
