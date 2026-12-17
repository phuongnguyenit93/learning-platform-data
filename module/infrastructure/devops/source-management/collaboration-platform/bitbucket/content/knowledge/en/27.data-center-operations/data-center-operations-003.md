# Evaluating Bitbucket Mesh for Version-Specific Distributed Git Storage

## 1. Lesson Objectives

Bitbucket Data Center requires high-availability, low-latency Git repository storage capable of serving many development teams concurrently. In the traditional model, application nodes in a Bitbucket cluster share a network filesystem (typically NFS) to access Git repositories. As the number of repositories, branches, push/pull operations, and users grows, network filesystem I/O latency can become a bottleneck.

**Bitbucket Mesh** is a distributed, replicated, horizontally scalable Git storage system for Bitbucket Data Center. Mesh moves Git repository data onto Mesh nodes with dedicated local disks, brings Git processing close to the data, and maintains multiple replicas to improve fault tolerance.

This lesson belongs to the **Data Center Operations** chapter of the `COLLABORATION_BITBUCKET` module. It equips system architects, Bitbucket administrators, and infrastructure engineers to evaluate Mesh based on workload, performance, availability, cost, operations, and recoverability.

After this lesson, you will be able to:

- Explain what Mesh, Mesh nodes, shards/partitions, replication, and the control plane are.
- Compare Git storage on NFS versus Mesh regarding I/O latency, performance, fault tolerance, and complexity.
- Understand the default replication factor of **3**, the minimum requirement of **3 Mesh nodes**, and write quorum rules.
- Evaluate when Mesh delivers value and when an existing shared filesystem remains suitable.
- Estimate disk capacity, CPU, RAM, I/O, network, and cost by replication factor.
- Design multi-availability-zone topologies, understand network latency requirements, and recognize constraints when changing zones.
- Verify licenses, version compatibility, Git, operating systems, home directories, and NTP prior to installation.
- Install, start, connect, and manage Mesh nodes through the Bitbucket Data Center UI.
- Plan repository migration to Mesh by fork hierarchy, batches, and migration status.
- Distinguish Git LFS objects from Git repositories during migration.
- Monitor replica consistency, repair operations, migrations, gRPC calls, and ticket utilization.
- Design consistent backup/restore for the database, shared home, and each Mesh node.
- Troubleshoot offline nodes, inconsistent replicas, quorum loss, connectivity failures, and sidecar startup issues.
- Assess risks before upgrading, adding nodes, or removing nodes.
- Draft a Mesh proposal complete with acceptance criteria and an operational plan.

> **Scope:** Bitbucket Data Center, not Bitbucket Cloud. Content references Atlassian Data Center 10.5 documentation and the Mesh compatibility matrix verified on **December 15, 2026**. Bitbucket and Mesh maintain separate compatibility matrices; look up the exact patch version of your environment before installing or upgrading. Do not treat Mesh as a standalone storage service capable of replacing the database, shared home, or backup procedures for Bitbucket as a whole.

## 2. What Problem Does Bitbucket Mesh Solve?

### 2.1. Traditional Git Storage Model

In a clustered Bitbucket Data Center deployment, multiple application nodes process user requests. Git repositories typically reside on a shared filesystem mounted by all application nodes.

```text
Developer / CI clients
        |
   Load balancer
        |
  +-----+-----+-----+
  |           |     |
App node 1  App 2  App 3
  |           |     |
  +-----------+-----+
              |
       Shared filesystem
             (NFS)
              |
        Git repositories
```

The advantage of a shared filesystem is a familiar deployment model: application nodes see the same repository store. However, Git operations perform many small I/O operations such as reading refs, loose objects, metadata, and updating objects. When data sits on NFS, each operation may traverse the network and incur added latency.

Atlassian explains that increased I/O latency disproportionately impacts Git because Git relies on fast filesystem operations. A single request listing branches/tags can trigger thousands of object/ref accesses; total duration rises sharply when every access crosses a network filesystem.

### 2.2. Mesh Model

Mesh moves repository data and Git processing onto Mesh nodes. Each node has dedicated CPU, RAM, and storage. Repositories are distributed and replicated across a set of nodes matching the replication factor.

```text
Developer / CI clients
        |
   Load balancer
        |
  +-----+-----+-----+
  |           |     |
App node 1  App 2  App 3
  |           |     |
  +-----------+-----+
              |
      Mesh control plane
              |
       +------+------+------+
       |             |      |
    Mesh A         Mesh B  Mesh C
    local disk     local   local
       |             |      |
       +--- replicas-+------+
              |
       Distributed Git data
```

Application nodes call Mesh via RPC/gRPC communication. The Mesh node executes Git against data on local disk, rather than having application nodes perform numerous remote filesystem operations over NFS.

**Core difference:** Mesh distributes both **storage and Git processing**. Simply adding application nodes to an NFS cluster does not necessarily resolve the shared filesystem I/O bottleneck.

## 3. Components in the Mesh Architecture

| Component | Role |
| --- | --- |
| Bitbucket application node | Handles web/API, PRs, permissions, request orchestration, and application logic |
| Mesh node | Runs the Mesh application, providing RPCs to read, write, and manage Git repositories |
| Replica | A copy of repository data on a Mesh node |
| Replication factor | Number of replicas maintained for a repository/partition |
| Partition | Aggregation unit used to distribute and manage groups of repository replicas |
| Control plane | Component inside the Bitbucket application managing nodes, topology, replica placement, and routing |
| Sidecar | Local Mesh process running alongside an application node to handle Git; not a remote replicated Mesh node |
| Shared home | Storage for shared Bitbucket data and components not migrated to Mesh |

### 3.1. Control Plane and Data Plane

The architecture can be understood through two roles:

- **Control plane:** knows which nodes are active, which replicas are consistent, where repositories reside, and where requests should be routed.
- **Mesh nodes/data plane:** execute Git operations on replicas assigned to each node.

The control plane handles configuration distribution, allocating repository replicas, routing requests to consistent replicas, and managing replica state.

If a Mesh node is online yet a repository's replica has not been repaired and is marked inconsistent, the control plane does not treat that replica as eligible to serve every transaction.

### 3.2. Mesh Sidecar Does Not Equal a Mesh Cluster

Since Bitbucket 8.0, Git SCM logic was separated from the main Bitbucket process into a sidecar process running the Mesh application. The sidecar serves repository access under an isolated process architecture.

Distinguish clearly:

- **Remote Mesh nodes:** store repository replicas, support replication, and distribute data.
- **Mesh sidecar:** local process paired with a Bitbucket application node to handle Git; it does not provide replication/partitioning like a remote Mesh cluster.

Thus, having a running sidecar does not mean repositories have been moved to remote Mesh nodes. Conversely, a sidecar startup failure can break Git operations in Bitbucket even if you have not configured remote Mesh.

## 4. Replication Factor and Write Quorum

### 4.1. Default Replication Factor

Bitbucket Mesh sets the default replication factor to **3**. This means repository data is maintained across three Mesh nodes according to system-managed topology.

The minimum requirement of **3 Mesh nodes** satisfies the minimum replication factor while preserving write availability when one node is lost.

Example with three nodes:

```text
Repository R
   |
   +---- Replica R1 on Mesh A
   |
   +---- Replica R2 on Mesh B
   |
   +---- Replica R3 on Mesh C
```

Replicas can serve both reads and writes. Having multiple replicas allows the system to keep operating when one node fails, provided enough consistent replicas remain to satisfy quorum.

### 4.2. Quorum Rule

With replication factor `n`, a write transaction requires a quorum of:

```text
Write quorum = floor(n / 2) + 1
```

Examples:

| Replication Factor | Minimum Consistent Replicas to Write |
| ---: | ---: |
| 3 | 2 |
| 4 | 3 |
| 5 | 3 |
| 6 | 4 |

With a replication factor of 3, the system needs at least **2 consistent replicas** to complete a write transaction. An offline or inconsistent replica does not count toward quorum.

Reads follow a different rule: one available and consistent replica suffices to serve read operations.

### 4.3. Failure Scenario Example

Suppose repository R has three replicas:

| Mesh Node | State | Participates in Write Quorum? |
| --- | --- | --- |
| Mesh A | Online, consistent | Yes |
| Mesh B | Online, consistent | Yes |
| Mesh C | Offline | No |

The two remaining consistent replicas meet quorum so writes can continue.

If Mesh C comes back online without yet synchronizing missed updates, the node may be online while its replica remains inconsistent. Mesh must repair the replica before it becomes eligible to participate in relevant transactions.

If only one consistent replica remains, the system fails to reach write quorum for replication factor 3. Administrators must resolve the node, network, or consistency issue; do not arbitrarily change the quorum mode to force write transactions to succeed.

### 4.4. Quorum Mode

The default setting for `replication.quorum-mode` is `majority`:

| Mode | Behavior | Trade-off |
| --- | --- | --- |
| `majority` | Commits only when a majority of replicas agree; dissenting replicas on a committed transaction are marked inconsistent and scheduled for repair | Balances consistency and availability |
| `unanimous` | Commits only when all replicas agree | Stricter consistency, but easily rolls back if one replica errors |
| `always` | Commits if the leader prepares the transaction successfully, even if other replicas vote no | Increases write availability, but can leave replicas inconsistent more often |

Never change the quorum mode merely because a node goes offline frequently. First investigate root causes in hardware, disk, network, time sync, configuration, and repair backlogs. This setting directly governs distributed data handling; changes require testing and approval.

## 5. Benefits and Limitations of Mesh

### 5.1. Performance

Mesh improves the Git execution path:

- Git processes run close to local repository data.
- Reduces small I/O operations traversing NFS.
- Mesh nodes add dedicated CPU, RAM, IOPS, and network capacity.
- Replicas can serve both reads and writes.
- Pack caching for clones reduces repeated pack-generation costs.

Mesh is especially valuable for environments with many repositories, large/heavily active repositories, or high Git concurrency.

### 5.2. Fault Tolerance

In the NFS model, the shared filesystem can become a centralized point of failure. Mesh maintains repository replicas across independent nodes. If one node is lost, remaining replicas can continue serving repositories as long as quorum/consistency holds.

When the node returns, Mesh can automatically repair missed updates on the replica and return it to service.

### 5.3. Horizontal Scaling

Mesh adds storage and processing capacity by adding nodes. Each replica has its own CPU, RAM, and disk, expanding both Git processing power and storage space.

However, adding a node does not mean repositories already migrated to Mesh will automatically replicate onto the new node. Atlassian recommends configuring all planned Mesh nodes before migration; previously migrated repositories are not automatically replicated to nodes added later.

### 5.4. Trade-Offs

| Benefit | Associated Cost/Risk |
| --- | --- |
| Reduces NFS-induced I/O latency | Requires high-speed, low-latency networking between nodes |
| Multiple replicas | Disk capacity grows by the replication factor |
| Adds capacity via new nodes | Requires recalculating repository distribution and migration planning |
| Tolerates one node failure at RF=3 | Requires maintaining quorum, replica consistency, and repair capacity |
| Supports multiple availability zones | More complex topology and operations |
| Git processing close to storage | Adds another application tier to install, upgrade, back up, monitor, and troubleshoot |

Mesh is not a default fit for every Bitbucket instance. A small deployment with low workload, well-performing NFS, and modest redundancy requirements may not see enough benefit to offset operational overhead.

## 6. Assessing When to Adopt Mesh

### 6.1. Signs Warranting Mesh Evaluation

- NFS exhibits high latency or IOPS insufficient for Git workloads.
- Users regularly experience slow clones/fetches/pushes despite ample resources on application nodes.
- Repositories have many branches/tags and frequent ref reads.
- Very large or heavily active repositories exist.
- User counts and CI jobs are growing rapidly.
- HA requirements demand removing the shared filesystem as a single point of failure.
- Infrastructure can provide multiple independent nodes, fast disks, and low-latency networking.

### 6.2. Signs Mesh Is Not Yet Needed

- Current NFS has low latency and is not a bottleneck.
- System has few repositories and light concurrent Git activity.
- Operations team lacks capacity to manage an additional node/application tier.
- Infrastructure cannot provide low-latency networking between application nodes and Mesh nodes.
- Insufficient disk space for multiple replicas plus repair/rebalance headroom.
- Lack of tested per-node backup/restore procedures for Mesh nodes.
- Added complexity yields no measurable improvement.

### 6.3. Pre-Investment Assessment Table

| Criterion | Question to Answer | Evidence |
| --- | --- | --- |
| NFS latency | Are I/O wait and latency the Git bottleneck? | NFS metrics, application logs, Git request latency |
| Workload | Which repositories are hot, push/pull heavy, or ref-heavy? | Access logs, repository sizes, request counts |
| Capacity | Is disk sufficient after replication? | Total Git data, replication factor, growth rate |
| Network | Do RTT and throughput between app/Mesh nodes meet requirements? | Ping, network monitoring, packet loss |
| Availability | Are node or zone fault tolerance required? | RTO/RPO, topology, failure-domain plan |
| Operations | Are staff available to manage Mesh, backups, upgrades, and repairs? | Runbooks, on-call, monitoring |
| Cost | Total TCO of Mesh compared to current NFS? | Hardware/cloud cost, licenses, staffing |
| Migration | Have fork hierarchies, LFS, and large repos been assessed? | Preview reports, staging tests |

**Do not decide based solely on repository count.** A large but rarely accessed repository may not be the priority; a medium monorepo hammered continuously by CI jobs and developers can easily become a hot repository.

## 7. Capacity and Resource Estimation

### 7.1. Capacity by Replication Factor

With a replication factor of 3, storage needed for repository data on Mesh increases to roughly three copies compared to a single repository store.

Initial estimation formula:

```text
Replicated Git capacity ≈ total repository data × replication factor

Required disk capacity ≈ replicated Git capacity
                        + cache capacity
                        + temporary/export capacity
                        + operational headroom
```

Hypothetical example:

- Total Git repository data: 2 TB.
- Replication factor: 3.
- Total replica data to distribute: roughly 6 TB.

This is the logical total across the Mesh cluster, not a requirement that every single node hold 6 TB. Data is distributed by topology and partitions. Actual capacity must add room for caches, temporary files, migration/exports, repairs, and operational headroom.

Do not size disks assuming 100% utilization of purchased capacity. Nodes need free space to receive data during rebalancing or when removing another node.

### 7.2. CPU, RAM, and I/O

Mesh nodes execute Git operations and replication. When sizing, measure:

- Peak CPU during concurrent clones/fetches/pushes.
- RAM and JVM heap/direct memory under workload.
- Disk latency, IOPS, throughput, and queue depth.
- Cache read performance.
- Network bandwidth, RTT, and packet loss.
- Repair workload when a node returns after an outage.

Atlassian recommends provisioning Mesh nodes with sufficient CPU, memory, and I/O for peak workloads, and sizing Mesh nodes similarly to Bitbucket application instances as a starting point.

Do not use a fixed sizing template for every system. Repository counts, Git object sizes, concurrent clones/pushes, CI traffic, cache hit rates, and hot repositories create vastly different workloads.

### 7.3. Hot Repositories and Replication Factor

Mesh has a key scaling constraint: a Mesh node can only serve a repository if it holds a replica of it.

For example, with 20 Mesh nodes and replication factor 3, a hot repository can only be served by the three nodes hosting its replicas. The other 17 nodes cannot automatically handle requests for that hot repository.

You can raise the replication factor so a repository has more copies, though storage requirements rise proportionally.

**Do not increase the global replication factor just to handle one hot monorepo.** Analyze access logs, repository distribution, and storage costs to choose an appropriate replication strategy.

## 8. Infrastructure Requirements and Version Compatibility

### 8.1. Licensing and Platforms

Per the Mesh installation guide:

- You must have a valid, up-to-date licensed Bitbucket Data Center instance.
- The Bitbucket application does not have to run multiple nodes to use Mesh, though a Data Center license is still required.
- Bitbucket and Mesh have independent version numbers, but must be compatible per the compatibility matrix.
- Mesh nodes must run on matching supported platforms.
- A supported Git version is required; Data Center 10.5 installation documentation specifies a minimum of Git 2.31 for Bitbucket and Mesh nodes.

Do not install a Mesh distribution merely because its version number looks close to Bitbucket's. Always check the compatibility matrix down to the exact patch version.

### 8.2. Example Compatibility Matrix at Time of Reference

Atlassian's matrix updated December 8, 2026 lists example pairings:

| Bitbucket Data Center | Mesh |
| --- | --- |
| 10.5.4 | 4.6.3 |
| 10.5.3 | 4.6.2 |
| 10.5.2 | 4.6.1 |
| 10.5.1 | 4.6.0 |
| 10.5.0 | 4.6.0 |
| 11.0.0 | 5.0.0 |

This table illustrates that Bitbucket patch releases may require corresponding Mesh patch releases. It does not replace checking the latest compatibility matrix at deployment time.

### 8.3. Home Directory and Filesystem

Each Mesh node must have its own dedicated home directory:

- Do not share a home directory between two Mesh nodes.
- Do not share a Mesh home with Bitbucket Data Center shared home.
- Keep the installation directory and home directory separate.
- The service account running Mesh must have full permissions on configured directories.
- Avoid spaces or special characters in installation paths per installation guidance.

Do not place multiple Mesh nodes' repository data on the same shared folder as if they were cluster application nodes. Each Mesh node is an independent storage/processing unit.

### 8.4. Networking and Time Synchronization

- Mesh nodes require fast, low-latency connectivity with one another.
- Application nodes require stable connectivity to Mesh nodes.
- Use NTP to synchronize clocks across all nodes.
- Check firewalls, DNS, routing, and packet loss.
- Test gRPC connectivity from Bitbucket to Mesh.
- Use TLS/HTTPS for Bitbucket–Mesh communication when environment security requires transport encryption.

A Mesh node placed across a distant network increases RTT and erodes performance gains. Never place a node in another location solely for a remote copy without verifying latency and availability-zone prerequisites.

## 9. Availability Zone Design

### 9.1. Why Multiple Zones?

Three Mesh nodes sitting in the same server room or availability zone remain jointly exposed to:
- Power outages.
- Cooling failures.
- Switch/router or local network failures.
- Physical data center incidents.
- Cloud availability zone outages.

Availability zones allow distributing Mesh nodes across multiple failure domains. When one zone experiences an outage, replicas in other zones can maintain repository access provided quorum holds.

### 9.2. Deployment Conditions

Per Bitbucket Mesh 10.5 documentation:

- RTT between Mesh nodes and core Bitbucket application nodes should be under **5 ms** to assign availability zones.
- More than the minimum of three Mesh nodes must be registered with Bitbucket Data Center.
- AWS, Azure, or organization-defined on-premises zones can be used.
- When distributing application nodes across multiple zones, account for extra latency between the application, Mesh, and database.

### 9.3. Zone Configuration Constraints

| Rule | Operational Impact |
| --- | --- |
| Zone assigned at Mesh node registration | Plan zone names and topology prior to registration |
| No zone declared | Bitbucket treats the node as belonging to its own separate zone |
| Zones are not auto-discovered | Bitbucket does not verify physical location/cloud region; administrators supply zone names |
| Changing zone after registration | Cannot change directly; must delete the node and re-register it with the new zone |
| Rebalance when adding zones | Background processing occurs to redistribute repository data |
| During rebalance | Cannot add or delete Mesh nodes during this processing window |
| First node in a new zone | May receive full Git repository data to ensure HA; requires sufficient disk |

Mislabeling zones can place replicas into the same physical failure domain even while the system thinks they are distributed. Use zone names reflecting real infrastructure, such as `dc-a`, `dc-b`, or `aws-ap-southeast-1a`, and keep physical diagrams in operational docs.

## 10. Installing and Registering Mesh Nodes

### 10.1. Preparation

Before installing:

1. Confirm the Bitbucket Data Center license.
2. Check the Bitbucket/Mesh compatibility matrix.
3. Prepare at least three machines/VMs for Mesh nodes.
4. Allocate appropriate CPU, RAM, disk, and network.
5. Prepare a supported Git version and platform.
6. Synchronize time via NTP.
7. Create separate installation and home directories for each node.
8. Prepare DNS/hostnames, firewalls, certificates, and gRPC access.
9. Verify Bitbucket application nodes can connect to Mesh nodes.

### 10.2. Installing Mesh on Each Node

Download the compatible Mesh distribution from Atlassian, extract it into the installation directory, and create a separate home directory.

Example structure:

```text
/opt/atlassian/mesh/
  install/
    bin/
    lib/
  home/
    config/
    log/
    repositories/
```

The path above is only an example. Actual directories depend on OS, service user, and infrastructure conventions.

Configure the home directory via `bin/set-mesh-home.sh` inside the installation directory:

```bash
# Example on Linux:
MESH_HOME=/var/atlassian/application-data/mesh-node-a
```

Ensure each node uses a distinct home path, for example:
- Mesh A: `/var/atlassian/application-data/mesh-a`.
- Mesh B: `/var/atlassian/application-data/mesh-b`.
- Mesh C: `/var/atlassian/application-data/mesh-c`.

### 10.3. Configuring TLS for gRPC

Mesh and Bitbucket communicate over gRPC. If the network is not an entirely trusted zone, configure SSL/TLS for Mesh.

Example configuration in `mesh.properties`:

```properties
grpc.server.ssl.cert-chain-path=/var/atlassian/mesh/config/ssl/cert.pem
grpc.server.ssl.private-key-path=/var/atlassian/mesh/config/ssl/key.pem
```

Certificates should be signed by a trusted CA and contain the full required certificate chain. Keep private keys under minimal permissions; never commit keys into repositories or logs.

After modifying `mesh.properties`, Mesh must be restarted for changes to take effect.

### 10.4. Starting Mesh

On each node:

```bash
cd /opt/atlassian/mesh/install
bin/start-mesh.sh
```

Inspect startup logs to confirm the Mesh application and gRPC server are ready. For example, logs may show the gRPC server started and a Ready to serve status.

The default gRPC port is typically shown as **7777** in installation logs. Check the actual version configuration and firewalls rather than assuming every environment uses the same port.

### 10.5. Registering Nodes in Bitbucket

In Bitbucket Data Center:

1. Open **Administration → Git → Bitbucket Mesh**.
2. Select **Add Mesh node**.
3. Enter the Mesh node's Node URL.
4. If TLS is configured, use an HTTPS URL.
5. Set a recognizable Node name.
6. If deploying availability zones, assign the correct zone at registration time.
7. Save and confirm the node appears in the administration list.

Repeat for at least three nodes. Only once at least three Mesh nodes are present does the system allow starting repository migrations.

### 10.6. Restarting a Node by Procedure

To restart a Mesh node:

1. Disable the node via UI or REST API.
2. Stop the Mesh process.
3. Start the Mesh process.
4. Re-enable the node in Bitbucket.

Do not kill processes or restart multiple Mesh nodes concurrently without assessing quorum, replica state, and impact on actively served repositories.

## 11. Planning Repository Migration

### 11.1. Conditions to Verify

Before migration:

- Registered at least three Mesh nodes.
- Configured all planned Mesh nodes prior to migration.
- Checked disk space and temporary export capacity.
- Tested migration in staging.
- Checked fork hierarchies and repository owners.
- Checked Git LFS objects and shared home.
- Prepared backups, monitoring, and an escalation plan.

**Important note on Git LFS:** migrating to Mesh moves Git repository data; Git LFS objects are not moved to Mesh under current Atlassian documentation. LFS objects remain on Bitbucket's shared home even after the Git repository is migrated. Therefore, shared home must continue to be maintained and backed up.

### 11.2. Fork Hierarchies Migrate Together

If a repository has forks, selecting any repository in a fork hierarchy migrates the entire hierarchy, including origin and associated personal forks.

If one fork in the hierarchy fails migration, migration of the entire hierarchy fails.

Therefore, preview migration scope and verify:
- Origin repository.
- Project forks.
- Personal forks.
- Repositories with different owners.
- Repositories actively used by CI or automation.

### 11.3. Space During Migration

Atlassian notes that disk space required during export approximates the size of the Git data being exported. Reserve extra space for temporary files, caches, and operations.

Migration duration cannot be predicted strictly from repository size. It depends on the dataset, workload, and traffic. Atlassian provides a benchmark example where 10 GB took roughly 10–15 minutes, though actual times vary significantly.

Best practices:
- Test in staging.
- Migrate smaller/less active repositories first.
- Migrate in batches.
- Wait for garbage collection to settle after each batch.
- Monitor disk usage during migration and after completion.

### 11.4. Migration Has No Direct Rollback Operation

Once a repository has migrated to Mesh, Bitbucket provides no standard operation to move it back to the shared filesystem. If a migration was accidental and must be reversed, contact Atlassian Support.

Therefore, assess beforehand, test in staging, inspect previews, and establish a contingency plan before migrating production.

## 12. Executing and Monitoring Migration

### 12.1. Via the Administration UI

Once at least three Mesh nodes exist:

1. Open **System Settings → Git → Bitbucket Mesh**.
2. Select **Migrate repositories**.
3. Review the list of repositories in the READY state.
4. Select projects/repositories to migrate.
5. Select **Migrate**.
6. Monitor progress on the Repository migrations page.
7. Verify which Mesh nodes host the repository under **Repository Settings → Repository details** upon completion.

Migration states:

| State | Meaning |
| --- | --- |
| QUEUED | Queued waiting for migration |
| MIGRATING | Repository currently being moved |
| FAILED | Migration failed |
| COMPLETE | Repository migrated successfully |

### 12.2. Previewing Migration via REST API

You can preview which repositories will be migrated before running a job.

Endpoint:

```http
POST /rest/api/latest/migration/mesh/preview
Content-Type: application/json
```

Example body:

```json
{
  "projectIds": [101, 102],
  "repositoryIds": [501, 502]
}
```

The preview returns repositories within the requested scope, accounting for fork hierarchies.

Never use dummy project/repository IDs in production. Retrieve IDs from the API or administration UI of the target system itself.

### 12.3. Starting Migration via REST API

Endpoint:

```http
POST /rest/api/latest/migration/mesh
Content-Type: application/json
```

The body uses the same `projectIds`/`repositoryIds` structure as the preview. The response returns a job ID for tracking progress.

Query job status:

```http
GET /rest/api/latest/migration/mesh/<jobId>/summary
```

Cancel job:

```http
POST /rest/api/latest/migration/mesh/<jobId>/cancel
```

Use an appropriately privileged admin account and store credentials securely via mechanisms like `.netrc` per Atlassian guidelines. Never hardcode passwords or tokens in scripts, shell history, or unprotected configuration files.

### 12.4. Canceling Migration Has Limits

Cancel only stops migration for incomplete repositories. Fork hierarchies already completely migrated remain on Mesh and do not automatically return to shared home.

Thus, Cancel is not a rollback. Before clicking Cancel, know which repositories are already COMPLETE and which remain QUEUED/MIGRATING.

## 13. Post-Migration Verification

After each batch, verify:

- Repositories are marked COMPLETE.
- Repository details show the Mesh nodes holding replicas.
- Developers can clone/fetch/push with normal permissions.
- Branches, tags, and commit history remain accessible.
- Pull requests and code reviews continue operating.
- Pipelines and webhooks suffer no disruption.
- Entire fork hierarchies migrated completely.
- Git LFS objects still download from shared home.
- Disk usage on shared home and Mesh nodes matches expectations.
- Replica states are consistent; repair backlogs are not growing abnormally.
- Clone/push/fetch latency meets target objectives.

Run controlled read/write tests on lab or canary repositories. Do not treat a single successful clone as sole proof that the entire Mesh topology is ready.

### 13.1. Enabling Creation of New Repositories on Mesh

In Mesh administration, there is an option **Create new repositories on Mesh**.

- When enabled, new repositories are created on Mesh.
- When disabled, new repositories are created in shared home.

The operations team should explicitly decide when to enable this setting based on capacity and stability of the Mesh cluster.

## 14. Managing the Mesh Node Lifecycle

### 14.1. Adding a Node

Before adding:
- Check version compatibility.
- Provision CPU/RAM/disk/network.
- Create separate installation/home directories.
- Configure NTP and TLS.
- Determine the availability zone.
- Check capacity of existing nodes.

If repositories were migrated before the new node was added, do not assume repositories will automatically replicate onto the new node. Evaluate topology and data redistribution plans per your running version's documentation.

### 14.2. Removing a Node

Per Mesh 10.5 guidance, a Mesh node can only be removed when the cluster has **more than three nodes**.

Before removing:
1. If replacing a node, add the new node first.
2. Ensure remaining Mesh nodes have sufficient disk to receive data from the node being removed.
3. Open Administration → Git → Bitbucket Mesh.
4. Select the node to remove and choose Delete.
5. Monitor the deleting state until data has migrated to remaining nodes.

Do not shut down or delete the node's home directory before Bitbucket completes data migration.

### 14.3. Replacing a Failed Node

High-level procedure:

1. Identify the failed node and the list of affected repository replicas.
2. Check remaining consistent replica counts and quorum.
3. Assess disk/network capacity on remaining healthy nodes.
4. Provision a replacement node at a compatible version.
5. Register the new node and configure the appropriate zone.
6. Execute data transfer/repair as managed by Mesh.
7. Verify replica consistency and capacity.
8. Remove the old node only after data has been safely redistributed.

If the failed node causes quorum loss or widespread inconsistent replicas, contact Atlassian Support instead of manually copying repository directories between nodes using filesystem commands.

## 15. Monitoring Performance and Consistency

### 15.1. Key Metric Groups

Atlassian supports exporting Mesh metrics to systems such as Datadog, Dynatrace, InfluxDB, JMX, New Relic, SignalFX, and StatsD.

Metric groups to track:

| Group | Metrics | Meaning |
| --- | --- | --- |
| gRPC calls | Failed, Running, Successful, Total | Errors and active RPC counts |
| Mesh nodes | InconsistentCount, OfflineCount, TotalCount, UnavailableCount | Node and replica state |
| Partition migration | FailedMigrations, InProgressMigrations, LongRunningMigrations | Data migration progress |
| Repair duration | CompareReflogs, CompareRefs, FetchObjects, Total | Time spent repairing replicas |
| Repair calls | Failed, Running, Successful, Total | Status of repair operations |
| Tickets | Available, Used, Total | Load level and concurrency limits |

### 15.2. Tickets and Back Pressure

Mesh uses tickets to cap concurrent operations, protecting against CPU/RAM exhaustion:

- **Hosting tickets:** limit concurrent pushes/pulls/clones in flight.
- **Mirror hosting tickets:** limit SCM operations serving mirrors.
- **Command tickets:** limit commands such as `git diff`, `git blame`, and `git rev-list`.
- **Ref advertisement tickets:** limit concurrent ref advertisement operations.

When tickets near exhaustion, requests may queue. If tickets remain continuously saturated and queues grow, examine CPU, memory, disk I/O, request patterns, and concurrency before raising limits.

### 15.3. Enabling Performance Monitoring

In `mesh.properties`, enable the exporter matching your monitoring backend. Example JMX configuration:

```properties
management.jmx.metrics.export.enabled=true
metrics.tags.application=Mesh
metrics.tags.environment=production
```

Exporter property names can vary by backend and version; check Mesh configuration properties for your exact version. After modifying configuration, restart Mesh per procedure.

Never place monitoring API keys, passwords, or tokens in public documentation or source repositories. Use a secret manager or organizational configuration protection mechanism.

### 15.4. Recommended Internal Alert Thresholds

The thresholds below are operational examples set by an organization, not Atlassian default alert values:

| Signal | Suggested Internal Alert | Action |
| --- | --- | --- |
| Mesh node offline | Any node offline outside maintenance | Assess replica/quorum impact |
| Inconsistent replicas | Count > 0 sustained | Check repair, disk/network, and gRPC errors |
| Failed repair | Consecutive failures | Collect logs, check source replicas, contact Support |
| Failed migrations | Any repository migration FAILED | Inspect fork hierarchy, disk, and logs |
| Long-running migrations | Exceeds expected batch duration | Investigate load, I/O, GC, and network |
| Hosting tickets | Used persistently near Total | Inspect request concurrency and resources |
| Disk free | Below internal headroom | Halt new migrations/rebalances, expand storage |
| gRPC failed | Abnormal spike over baseline | Check DNS, TLS, firewalls, and network |

Track trends rather than single scrapes. A node can be online while hosting inconsistent replicas; dashboards should show both node availability and replica consistency.

## 16. Backup, Restore, and Disaster Recovery

### 16.1. Mesh Does Not Replace Backups

Replication preserves availability when a node fails, but does not replace backups.

For example:
- Logic bugs or accidental deletions can be replicated.
- Data corruption can affect multiple replicas without proper recovery mechanisms.
- Regional outages can hit multiple nodes simultaneously.
- Losing the database can desynchronize PRs, comments, users, and permissions from repository state.

Therefore, separate backup and disaster recovery plans remain mandatory.

### 16.2. Three Data Sources That Must Be Backed Up Consistently

With Bitbucket Data Center using Mesh, backups must cover:

1. **Bitbucket home/shared home:** unmigrated repository data, logs, plugins, configuration, and instance components.
2. **Each Mesh node home directory:** repository data and Mesh logs of that node.
3. **Database:** PRs, comments, users, groups, permissions, and metadata.

Additionally, protect critical encryption/configuration files in shared home:
- `shared/keys`.
- `shared/secured`.
- `shared/secrets-config.yaml`.

Snapshots must be point-in-time consistent. If the database and filesystem are captured at misaligned times, inconsistencies between repositories and PRs can arise.

### 16.3. Practical Backup Policy

Atlassian recommends considering:
- Backing up at least daily.
- Retaining backups for at least one month.
- Storing one copy in an offsite location.
- Periodically testing restores in staging.
- Setting RPO/RTO per business needs.
- Testing backups of the database, Bitbucket home, and each Mesh node home.

These are general baseline recommendations. Organizations with stricter RPO/RTO requirements must design snapshot and replication frequencies accordingly.

### 16.4. Post-Restore Integrity Checks

Bitbucket Data Center can run integrity checks to detect and resolve mismatches between the database and Bitbucket home, such as a PR merged between two snapshot timestamps.

However, integrity checks do not replace internal Git repository verification. If repository object corruption is suspected, evaluate separately and consider `git fsck` per Atlassian guidance.

With Mesh, check replica consistency after restore and follow the version-specific runbook. Never assume restoring home directories automatically proves every replica is consistent.

### 16.5. Multi-Region Disaster Recovery

If using a standby Data Center instance:
- The database must be replicated to meet RPO requirements.
- Shared home must be synchronized consistently.
- Each Mesh node requires a corresponding standby home.
- Filesystem replication technology must support atomic snapshots.
- During failover, confirm standby Mesh nodes receive no further updates from primary before promotion.
- Update Mesh node URLs/availability zones in standby configuration per runbook.
- After starting standby, monitor Bitbucket logs, failed pushes, and replica consistency.

Mesh availability zones within one cluster and disaster recovery to another Data Center instance are two distinct designs. Never treat multi-AZ as automatically replacing cold standby or backups.

## 17. Upgrading Bitbucket and Mesh

Bitbucket Data Center and Mesh have tightly coupled version lifecycles. Each Bitbucket release must pair with a compatible Mesh version.

Before upgrading:

1. Check the compatibility matrix down to the exact patch release.
2. Read release notes and known issues.
3. Verify node health, replica consistency, repairs, and migrations.
4. Confirm backups/restores have been tested.
5. Test the upgrade in staging with production-like topology.
6. Prepare a maintenance window and follow the version-specific upgrade sequence.
7. After upgrading, verify Mesh nodes, sidecar, gRPC, Git operations, and metrics.

Never arbitrarily upgrade Mesh nodes before or after the Bitbucket application based on guesswork. Follow the upgrade guide for your deployed version pair.

## 18. Troubleshooting Common Issues

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| Repository fails to migrate | Fewer than 3 nodes, insufficient disk, or fork hierarchy error | Migration preview, node status, disk, and job summary |
| Migration runs slowly | Large repositories, high workload, filesystem GC, or network | Migration metrics, disk I/O, traffic, and batch size |
| Push fails when one node is offline | Write quorum not met | Count of remaining consistent replicas |
| Node online yet replica refuses writes | Inconsistent replica | Repair operations, failed repairs, and source replicas |
| Slow clone/fetch | Disk latency, CPU, cache misses, ticket pressure | Hosting tickets, cache, I/O, gRPC |
| Node cannot connect to Bitbucket | DNS, firewall, TLS certificate, or wrong gRPC URL | Node URL, port, certificate chain, network route |
| Mesh startup failure | Unsupported Git version, process killed, or home permissions | Mesh startup logs, supported platforms, and directory permissions |
| Bitbucket reports "Sidecar failed to start" | Mesh sidecar failed to boot | `BITBUCKET_HOME/mesh/log/atlassian-mesh.log` |
| Node removal does not finish | Data is migrating to remaining nodes | Disk capacity, deleting state, and rebalance |
| Repositories absent on new node | Node was added after migration | Distribution plan/replication topology |
| LFS files not on Mesh | LFS objects remain stored in shared home | Shared home storage and LFS service |
| Backup restore shows mismatch | Inconsistent database and filesystem snapshots | Snapshot timestamps and integrity checks |
| Corrupt repository object | Internal Git object error | `git fsck`, backups, and Atlassian Support |
| Availability zone loses a node | Replicas concentrated in one failure domain or lost quorum | Zone assignment, replica placement, and RTT |
| Ticket exhaustion | Too many concurrent hosting/SCM commands | Used/Available/Total, concurrency, and capacity |

### 18.1. Investigating Sidecar Startup

If the Bitbucket application starts with **Sidecar failed to start**, inspect the log:

```text
$BITBUCKET_HOME/mesh/log/atlassian-mesh.log
```

Common causes:
- Unsupported Git version.
- Sidecar process killed before Bitbucket finishes startup.
- Incorrect home directory or access permissions.
- Insufficient JVM resources.

Do not repeatedly restart Bitbucket without reading logs. If root cause is unclear, collect logs and contact Atlassian Support.

## 19. Organizational Mesh Decision Process

### 19.1. Workload Example

Suppose an organization has:
- 2 TB of Git repository data.
- 3 application nodes.
- 1 NFS shared filesystem.
- 2,000 developer accounts.
- Many CI workers cloning/fetching concurrently.
- One monorepo accessed by many teams.
- Noticeably rising NFS latency during peak hours.

Mesh can reduce I/O latency, distribute storage, and improve fault tolerance. However, the hot monorepo must be evaluated separately because with replication factor 3 only the three Mesh nodes holding replicas of that repository serve its requests.

### 19.2. Reference Design Option

Assuming the organization deploys the minimum three Mesh nodes:

| Component | Hypothetical Design |
| --- | --- |
| Bitbucket application | Three application nodes behind a load balancer |
| Mesh nodes | Three initial nodes |
| Replication factor | 3 |
| Repository data | 2 TB |
| Estimated total replica capacity | Around 6 TB before cache/temp/headroom |
| Network | High-speed LAN, low RTT |
| Availability zones | Distributed per failure domains and RTT conditions |
| Monitoring | gRPC, nodes, migrations, repairs, tickets |
| Backup | Shared home, database, each Mesh home |

If three availability zones are needed, more than three Mesh nodes are required per Atlassian documentation, and RTT under 5 ms between Mesh nodes and application nodes must be verified. Real designs must account for the first node in a new zone potentially receiving all Git data to maintain HA.

### 19.3. Acceptance Criteria

Do not evaluate Mesh solely by whether nodes show Online. Establish quantitative criteria:

| Group | Acceptance Criterion |
| --- | --- |
| Performance | Clone/fetch/push latency decreases or meets agreed SLO |
| Capacity | Disk headroom remains sufficient during migration, repair, and rebalance |
| Resilience | Simulating one node loss retains write capability at RF=3 |
| Consistency | Inconsistent replicas are detected and repaired successfully |
| Migration | Target repositories/fork hierarchies reach COMPLETE state |
| LFS | LFS continues functioning on shared home |
| Security | gRPC TLS, certificates, and firewalls verified |
| Monitoring | Dashboards alert on node, repair, migration, and ticket saturation |
| Backup | Restore drill includes Mesh homes, shared home, and database |
| Operations | Restart/add/remove/upgrade/incident runbooks approved |

## 20. Hands-on Exercise: Evaluating Mesh for a Bitbucket Data Center System

### 20.1. Lab Context

A hypothetical enterprise runs Bitbucket Data Center with shared NFS. Operations observes slow clones during peak hours, a monorepo with many refs, and the NFS server acting as a single point of failure.

Hypothetical metrics:

| Attribute | Value |
| --- | ---: |
| Total Git repository data | 1.5 TB |
| Application nodes | 3 |
| Planned Mesh nodes | 3 |
| Replication factor | 3 |
| LFS data on shared home | 300 GB |
| App–Mesh network RTT | 2 ms |
| Peak NFS latency | 1.2 ms |
| Repository count | 1,200 |

### 20.2. Part A — Calculating Capacity

Calculate total Git data after replication:

```text
1.5 TB × 3 = 4.5 TB
```

This is total replica data distributed across the Mesh cluster, excluding cache, temporary files, exports, repairs, and operational headroom.

The 300 GB of LFS data remains on shared home per migration documentation. Therefore, do not add 300 GB of LFS into Mesh capacity and assume shared home can be deleted.

Create a table of per-node disk capacity and remaining free space to ensure nodes can be removed/replaced.

### 20.3. Part B — Checking Quorum

With replication factor 3:
- One replica offline, two consistent replicas remaining: writable.
- One replica online yet inconsistent, two remaining replicas consistent: the inconsistent replica does not count toward quorum.
- Only one consistent replica remaining: write quorum not met.

Explain how the system handles the node returning and why repair metrics must be monitored.

### 20.4. Part C — Designing Availability Zones

At 2 ms RTT, the lab satisfies the under-5 ms RTT condition noted in documentation.

Design:
- Three Mesh nodes in independent failure domains.
- Application nodes with low-latency connectivity to Mesh.
- Zone names reflecting real infrastructure locations.
- Disk capacity for the first node in any new zone.
- A rebalance plan when adding zones and the rule against adding/removing nodes during rebalance.

### 20.5. Part D — Creating a Migration Plan

Write the plan in sequence:

1. Verify license, version compatibility, and Git version.
2. Install Mesh in staging.
3. Register three nodes.
4. Preview repository IDs and fork hierarchies.
5. Migrate small/low-activity repositories first.
6. Monitor QUEUED/MIGRATING/COMPLETE/FAILED.
7. Wait for GC to settle.
8. Verify LFS on shared home.
9. Migrate subsequent batches.
10. Accept clone/fetch/push, PR, and pipeline behavior.

### 20.6. Part E — Incident Check

Simulate one Mesh node offline and one inconsistent replica. Answer:

- Which repositories are affected?
- Do remaining replicas satisfy quorum?
- Does an online yet inconsistent node count toward quorum?
- Which metrics should be monitored?
- When should you repair, restart, or call Support?
- How do you verify repository data remains safe?

Do not delete nodes or directly manipulate repository data in production during this exercise.

### 20.7. Assessment Record

```text
Bitbucket Data Center version: [version]
Compatible Mesh version: [version]
License: [valid / needs review]

Current storage:
  Git data: [TB]
  Git LFS data: [GB]
  Shared home capacity: [value]
  NFS latency/IOPS: [metrics]

Mesh topology:
  Node count: [count]
  Replication factor: [value]
  Availability zones: [zones]
  Application-to-Mesh RTT: [ms]
  Mesh-to-Mesh RTT: [ms]

Capacity:
  Replicated Git data: [value]
  Cache/temp/export: [value]
  Operational headroom: [value]
  Per-node capacity: [value]

Migration:
  Preview scope: [repositories/fork hierarchies]
  Batch plan: [small to large]
  LFS handling: [shared home]
  Status: [QUEUED/MIGRATING/FAILED/COMPLETE]

Operations:
  Monitoring backend: [name]
  Backup scope: [database/shared home/each Mesh home]
  Restore test: [date/result]
  RTO/RPO: [target]
  On-call owner: [role]

Decision:
  [adopt / pilot / defer]
  Evidence: [performance, HA, capacity]
  Risks: [list]
  Next review: [date]
```

## 21. Self-Check Questions

1. What is Bitbucket Mesh and what problem does it solve in Bitbucket Data Center?
2. Why can NFS latency heavily impact Git operations?
3. How does a Mesh node differ from an application node?
4. What is the control plane responsible for?
5. Is the Mesh sidecar a remote replicated Mesh node?
6. What is the default replication factor?
7. Why are at least three Mesh nodes required?
8. With RF=3, how many consistent replicas does write quorum require?
9. Does an online but inconsistent replica count toward quorum?
10. How many consistent replicas are needed for reads?
11. How do `majority`, `unanimous`, and `always` differ?
12. Why does adding Mesh nodes not automatically increase serving capacity for one hot repository?
13. When might Mesh not be worth the investment?
14. Why does Mesh require more storage than a single shared filesystem?
15. Why must you check the compatibility matrix by exact patch version?
16. Why does each Mesh node need its own home directory?
17. How are Git LFS objects handled during migration?
18. When migrating a repository with forks, what does the migration scope cover?
19. Why are previews and staging required before production migration?
20. Does canceling a migration move COMPLETE repositories back to shared home?
21. What is the documented RTT requirement for availability zones?
22. Why must zone assignment be decided when registering a node?
23. Why must you not delete a node before data transfer finishes?
24. Which metrics help detect inconsistent replicas and repair backlogs?
25. Why can ticket saturation cause requests to queue or be rejected?
26. Which data sources must Mesh backups cover?
27. Do integrity checks replace `git fsck`?
28. Why does multi-AZ not replace backups and disaster recovery?
29. What must be verified after upgrading Bitbucket/Mesh?
30. Which criteria prove Mesh delivers tangible value to the system?

## 22. Completion Checklist

- [ ] I can explain Mesh and the role of Mesh nodes.
- [ ] I distinguish control plane, replica, partition, and sidecar.
- [ ] I understand the pros/cons of NFS-based storage versus Mesh.
- [ ] I understand replication factor 3, minimum 3 nodes, and write quorum.
- [ ] I know inconsistent replicas do not count toward quorum.
- [ ] I can evaluate hot repositories and trade-offs of raising the replication factor.
- [ ] I can calculate Git data capacity by replication factor.
- [ ] I know Git LFS objects remain on shared home after migration.
- [ ] I verify licenses, Git/platforms, and compatibility matrices.
- [ ] I know each Mesh node requires a dedicated home, NTP, and low-latency networking.
- [ ] I know how to configure gRPC TLS and verify Node URLs.
- [ ] I know to register at least three Mesh nodes.
- [ ] I understand availability zones, under-5 ms RTT, and the >3-node requirement.
- [ ] I know migration preview, fork hierarchy, and batch migration.
- [ ] I understand canceling migration is not a rollback.
- [ ] I know removing a node requires >3 nodes and disk headroom for redistribution.
- [ ] I monitor gRPC, replica, repair, migration, and ticket metrics.
- [ ] I have consistent backups for the database, shared home, and each Mesh home.
- [ ] I have restore testing, RTO/RPO, and disaster recovery plans.
- [ ] I have troubleshooting runbooks and post-migration acceptance criteria.

**Conclusion:** Bitbucket Mesh enables Bitbucket Data Center to distribute Git storage and Git processing across multiple nodes, lowering I/O latency and improving fault tolerance. Mesh's value depends on real workloads, topology, replication factor, networking, disk capacity, and operational capability. A solid deployment must account for quorum, hot-repository distribution, keeping LFS on shared home, migrating in batches, monitoring replica repairs, and backing up every Mesh node alongside the database. Base decisions on performance measurements and staging failure tests—not merely on having more nodes.

## Official Reference Documentation

- [Bitbucket Mesh — Bitbucket Data Center 10.4](https://confluence.atlassian.com/bitbucketserver104/bitbucket-mesh-1822591860.html)
- [Bitbucket Mesh whitepaper — Bitbucket Data Center 10.2](https://confluence.atlassian.com/bitbucketserver102/bitbucket-mesh-whitepaper-1791788448.html)
- [Set up and configure Mesh nodes — Bitbucket Data Center 10.5](https://confluence.atlassian.com/bitbucketserver105/set-up-and-configure-mesh-nodes-1904481512.html)
- [Migrate repositories to Bitbucket Mesh — Bitbucket Data Center 10.5](https://confluence.atlassian.com/bitbucketserver105/migrate-repositories-to-bitbucket-mesh-1904481526.html)
- [Bitbucket Mesh availability zones — Bitbucket Data Center 10.5](https://confluence.atlassian.com/bitbucketserver105/bitbucket-mesh-availability-zones-1904481514.html)
- [Mesh configuration properties — Bitbucket Data Center 10.5](https://confluence.atlassian.com/bitbucketserver105/mesh-configuration-properties-1904481531.html)
- [Enable performance monitoring for Bitbucket Mesh — Bitbucket Data Center 10.5](https://confluence.atlassian.com/bitbucketserver105/enable-performance-monitoring-for-bitbucket-mesh-1904481530.html)
- [Bitbucket Mesh compatibility matrix — Atlassian Documentation](https://confluence.atlassian.com/bitbucketserver/bitbucket-mesh-compatibility-matrix-1127254859.html)
- [Bitbucket Data Center requirements — Bitbucket Data Center 10.5](https://confluence.atlassian.com/bitbucketserver105/bitbucket-data-center-requirements-1904481863.html)
- [Supported platforms — Bitbucket Data Center 10.5](https://confluence.atlassian.com/bitbucketserver105/supported-platforms-1904481785.html)
- [Data recovery and backups — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/data-recovery-and-backups-776640050.html)
- [Bitbucket DIY Backup — Bitbucket Data Center 10.5](https://confluence.atlassian.com/bitbucketserver/bitbucket-diy-backup-776640056.html)
- [Running integrity checks in Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserverm0930/running-integrity-checks-in-bitbucket-data-center-1431541867.html)
- [Disaster recovery guide for Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver100/disaster-recovery-guide-for-bitbucket-data-center-1680279545.html)
- [Troubleshoot sidecar startup — Bitbucket Data Center 10.0](https://confluence.atlassian.com/bitbucketserver100/troubleshoot-sidecar-startup-1680279205.html)