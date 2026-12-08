# Testing Node Failures, Timeouts, Retries, and Snapshot Recovery

An Elasticsearch cluster can continue serving traffic when a node stops, yet fault tolerance depends on node count, node roles, replicas, cluster-manager election quorum, and shard states at the time of failure. On the application side, a timeout does not always mean a write did not happen: the server may have received and processed the request while the response was lost in transit. Testing only against a single-node cluster and happy-path requests will miss these critical failure modes.

Resilience testing requires actively injecting faults in an isolated environment, observing cluster and application behavior, and verifying data remains accurate after recovery. For Elasticsearch, core areas to test include node failures, quorum loss, unassigned shards, multi-layer timeouts, idempotent retries, snapshot failures, and restores into another environment.

## 1. Testing objectives and scope

A solid test suite should answer four questions:

1. **Availability:** when a node or component fails, which read and write operations continue working? Which state does the cluster transition into?
2. **Correctness:** after retries or a node returning, are any documents lost, duplicated, reverted to an older version, or updated twice?
3. **Recoverability:** do shards recover and can snapshots restore successfully within target time objectives?
4. **Operability:** does the system produce enough logs, metrics, alerts, and checkpoints to assess impact and resume synchronization?

Define pass criteria before running tests. For example: losing one data node does not lose primaries that have replicas; a timed-out request retried by the client produces no duplicate documents; after the node returns, shards return to the expected state; a snapshot reporting `SUCCESS` can be restored and pass data reconciliation.

Never use a production cluster to test stopping nodes, severing networks, filling disks, or deleting indices. Use a dedicated test cluster, synthetic data, and an isolated snapshot repository. Fault-injection actions can block writes or leave shards unassigned for extended periods.

## 2. Preparing a fault-tolerant test topology

A single-node cluster only suits basic functional testing. It cannot demonstrate failover or shard recovery from replicas. Testing quorum and node failures requires multiple nodes with appropriate roles.

A common lab topology uses three master-eligible nodes and at least two or three nodes holding the data role. In small environments, nodes can hold multiple roles. The essential requirement is having at least three master-eligible nodes to test maintaining quorum on a single-node loss, alongside replicas allocated on different nodes from primaries.

Conceptual configuration example:

| Node | Illustrative roles | Testing purpose |
|---|---|---|
| `es-node-1` | master, data, ingest | Holds data and participates in cluster-manager election |
| `es-node-2` | master, data, ingest | Tests single-node loss and replica promotion |
| `es-node-3` | master, data, ingest | Preserves quorum when one node stops |

For the test index:

```http
PUT /products-fault-test
Content-Type: application/json

{
  "settings": {
    "number_of_shards": 3,
    "number_of_replicas": 1,
    "refresh_interval": "1s"
  },
  "mappings": {
    "properties": {
      "tenant_id": { "type": "keyword" },
      "product_id": { "type": "keyword" },
      "source_version": { "type": "long" },
      "name": { "type": "text" },
      "price": { "type": "scaled_float", "scaling_factor": 100 },
      "updated_at": { "type": "date" }
    }
  }
}
```

Choose shard and replica counts matching the test topology. A replica must reside on a different node than its primary; Elasticsearch never places primary and replica copies of the same shard on the same node. For an index with one replica, the cluster needs at least two eligible data nodes to reach `green`.

Before injecting faults, record the baseline state:

```http
GET /_cluster/health?pretty
GET /_cat/nodes?v
GET /_cat/shards/products-fault-test?v
GET /_cluster/pending_tasks
```

Begin only once the cluster is stable, shards are fully allocated, and baseline data is recorded. Save document counts, test key sets, source versions, and sample documents to reconcile after recovery.

## 3. Understanding cluster and shard states under failure

The three health colors carry distinct meanings:

| Status | Meaning | How to interpret during tests |
|---|---|---|
| `green` | All primaries and replicas are allocated | Cluster has all configured shard copies |
| `yellow` | All primaries are allocated, but some replicas remain unassigned | Primary data is accessible, redundancy is reduced |
| `red` | At least one primary shard is unassigned | Part of the data may be unreadable or unwritable |

Losing a data node can move the cluster from `green` to `yellow` if primaries or replicas on that node lose redundancy. If a primary is lost while a replica remains healthy, Elasticsearch can promote the replica to become the new primary. During transition, some requests may fail or time out.

Losing master-eligible quorum impacts the cluster's ability to elect and retain a cluster manager. With three master-eligible nodes, the majority is two. Losing one node preserves quorum; losing two nodes prevents the remaining node from sustaining a cluster manager on its own. Data nodes may still have running processes and local data, but that does not mean the cluster can continue accepting normal cluster-state changes.

Do not conclude data is lost solely from `yellow` or `red` status. Inspect the specific shard, departed node, allocation explanation, and snapshots. Equally, do not treat `yellow` as a healthy long-term state when SLAs require full replica redundancy.

## 4. Testing data node failure and replica promotion

The goal of this test is to verify that an abrupt data node stop does not lose acknowledged data when an eligible shard copy remains available.

### Execution steps

1. Write a set of documents with deterministic IDs into an index with at least one replica.
2. Wait for refresh and record counts, IDs, and source versions.
3. Stop one data node in the lab cluster. Use a service/container stop operation to simulate a controlled shutdown; use kill or VM termination in a separate test to simulate an abrupt crash.
4. Monitor cluster health, node list, and shard allocation.
5. Attempt reading written documents, running search queries, and writing new documents per your desired availability policy.
6. Restart the node and wait for shard recovery to complete.
7. Reconcile document counts, ID sets, versions, and checksums against the baseline.

Example when running the cluster with Docker Compose (replace the service name with your lab compose file's service):

```bash
docker compose stop es-node-2
docker compose ps

# After completing failure observation:
docker compose start es-node-2
```

Run these commands only inside a dedicated lab project. To simulate a crash, use container kill or your test platform's fault injector; note explicitly that this is a different scenario from a graceful shutdown.

### What to verify

- The stopped node disappears from the active node list.
- Cluster health transitions appropriately based on primary/replica placement.
- If a primary is lost and an eligible replica exists, a replica is promoted.
- Documents acknowledged before the incident remain readable per the test's durability criteria.
- When the node returns, shards recover or resync without creating two primaries.
- Once recovery finishes, the cluster returns to its expected state and reconciliation figures match.

A write request may succeed while a node is absent if the primary and required shard copies remain available. However, do not assume every request succeeds during failover. Record error rates, latencies, and retry counts to measure the actual disruption window.

## 5. Testing primary loss, replica loss, and quorum loss

These three scenarios have different outcomes and should be tested independently.

### Losing a node holding a primary

Pick a shard whose primary resides on the target node, verify which node holds its replica, then stop the primary node. Verify the replica is promoted and documents remain readable. When the old node returns, Elasticsearch may recover it as a replica or rebalance shards per allocation policy.

If no eligible replica exists, the primary can become `unassigned` and cluster health turns `red`. Never automatically allocate an empty shard just to turn the cluster `green`, as that causes data loss. Recover the node holding the data, restore from an appropriate copy, or restore a snapshot per your runbook.

### Losing a node holding a replica

When a replica is lost while the primary remains intact, the cluster typically turns `yellow`. Verify reads and writes continue according to policy, then confirm the replica is recreated when the node returns or allocated onto another node. This tests service continuity under degraded redundancy.

### Losing cluster-manager quorum

With three master-eligible nodes, stop two nodes to verify the remaining node cannot maintain quorum. Never force an isolated node to form a new cluster or re-bootstrap over existing data. Restart the stopped nodes and wait for the cluster to reform from persisted metadata.

Required assertions:

- A cluster manager is re-elected while quorum holds.
- Under quorum loss, the cluster does not form two independent cluster managers for the same cluster.
- After quorum returns, index metadata, mappings, aliases, and allocation policies remain consistent.
- Write operations attempted during quorum loss have well-defined outcomes: success, failure, or unknown due to timeout requiring reconciliation.

Do not inspect only an HTTP endpoint. Examine cluster-manager logs, node membership, pending tasks, and shard states to distinguish client connectivity failures from cluster-manager election failures.

## 6. Testing shard allocation and recovery

After a node stops, Elasticsearch decides which shards to allocate, which to recover, and which nodes are eligible targets. Outcomes depend on replica counts, allocation awareness, disk watermarks, shard allocation filtering, and cluster settings.

Useful APIs:

```http
GET /_cat/shards?v
GET /_cat/recovery?v
GET /_cluster/health?wait_for_no_relocating_shards=true&timeout=60s
GET /_cluster/allocation/explain
```

To explain a specific shard, pass shard and index details in the request body:

```http
POST /_cluster/allocation/explain
Content-Type: application/json

{
  "index": "products-fault-test",
  "shard": 0,
  "primary": false
}
```

Allocation explain reports whether a node was excluded due to disk watermarks, allocation filtering, awareness, shard limits, or other conditions. Read the reason before changing settings. Never disable allocation safeguards broadly just to force green health.

### Testing disk watermarks

Elasticsearch uses disk watermarks to restrict shard allocation when nodes run low on space and can apply read-only blocks to indices upon hitting the flood-stage watermark. In a lab, test using an isolated small volume or temporarily adjusted thresholds matching your Elasticsearch version.

Never fill a real workstation or host disk to simulate this. Record settings before and after the test, verify allocation explain, and confirm read-only blocks are cleared properly once disk headroom is restored. Also test application behavior when writes are rejected and disk alerts fire.

### Testing allocation awareness

If a cluster spans multiple zones or racks, awareness attributes distribute shard copies across distinct failure domains. Tests should stop an entire zone or group of nodes sharing an awareness attribute, then verify primaries and replicas are not collapsed onto the same remaining failure domain outside allowed policy.

If forced awareness is enabled, some replicas may remain unassigned when a zone goes down. `yellow` in that scenario may be the intended behavior to preserve distribution once the zone returns. Evaluate against your availability design rather than health color alone.

## 7. Testing timeouts at client and server layers

Timeouts occur at multiple layers. Distinguishing them guides proper retry design.

| Timeout type | Where it occurs | What to verify |
|---|---|---|
| Connect timeout | Client cannot establish a connection | DNS, TCP, TLS, endpoint, and node listener readiness |
| Client/request timeout | Client waits past deadline for a response | Server may still be processing; write outcome may be unknown |
| Search timeout | Query exceeds execution budget | Response may set `timed_out` or return incomplete shard results |
| Shard availability timeout | Insufficient active shard copies as requested | `wait_for_active_shards` and replica states |
| Cluster manager timeout | API needs cluster state but does not receive it in time | Quorum, pending tasks, and cluster manager health |
| Application deadline | Request exceeds total service SLA | Combined queue, retry, Elasticsearch, and post-write time |

### Search timeout

You can use the `timeout` parameter to bound search execution in Elasticsearch:

```http
GET /products-fault-test/_search?timeout=100ms&allow_partial_search_results=false
Content-Type: application/json

{
  "query": {
    "match": {
      "name": "keyboard"
    }
  }
}
```

Inspect `timed_out`, `_shards.total`, `_shards.successful`, `_shards.skipped`, and `_shards.failed`. If the application requires complete results, explicitly decide whether partial results are acceptable or must fail. Never interpret a response with `timed_out: true` as a complete search result.

### Timeout waiting for active shards

`wait_for_active_shards` controls how many shard copies must be active before a write proceeds. Test with `all` while a replica is stopped:

```http
PUT /products-fault-test/_doc/timeout-case-1?wait_for_active_shards=all&timeout=5s
Content-Type: application/json

{
  "tenant_id": "tenant-7",
  "product_id": "timeout-case-1",
  "source_version": 1,
  "name": "Timeout test",
  "price": 100000
}
```

When insufficient shard copies are active within the deadline, the request can fail before writing begins. Inspect the response and read back the document to confirm its state. `wait_for_active_shards` is a pre-write readiness check; it does not replace verifying replication outcomes afterward.

### Client timeout after the server received the request

This is the trickiest scenario: Elasticsearch may have indexed the document while the response was delayed or dropped in transit. The client sees a timeout and cannot know immediately whether the operation completed.

Simulate this with a proxy that delays or drops responses after forwarding the request. Following the timeout, check the document by `_id` or business key, read `source_version`, and decide how to retry. For full-state writes, use deterministic document IDs and source versions. For additive updates, use an event ID or deduplication mechanism to avoid double-applying changes.

## 8. Testing retries and idempotency

Retries are necessary for transient errors, but retries must never alter business outcomes. Test multiple scenarios instead of checking only whether the client resends requests.

| Scenario | Expected outcome |
|---|---|
| Connection reset before server receives request | Retry safely re-executes the operation |
| Timeout after server already wrote | Retry creates no duplicates or repeated side effects |
| HTTP 429 due to overload | Backoff, jitter, and throttling; no aggressive retry bursts |
| HTTP 503 during node failover | Retry within budget, then succeed or fail clearly |
| Mapping error 400 | Do not retry indefinitely; quarantine or return data error |
| Version conflict 409 | Compare source version/event ID and apply policy |
| Bulk response with mixed successes and failures | Retry only retryable items |

### Using deterministic document IDs and external versioning

For events carrying full entity state, write using deterministic `_id` and external versioning:

```http
PUT /products-fault-test/_doc/product-1007?version=42&version_type=external
Content-Type: application/json

{
  "tenant_id": "tenant-7",
  "product_id": "product-1007",
  "source_version": 42,
  "name": "Mechanical Keyboard",
  "price": 1290000
}
```

Resending the exact same version with `version_type=external` can return a version conflict. That does not automatically indicate corrupt data; read the current document to confirm whether the event was already applied or state moved to a newer version. With `external_gte`, the same version can overwrite; use it only when identical versions always carry identical payloads.

Never retry a non-idempotent increment script (such as `quantity += 1`) blindly. If the first request succeeded and the response was lost, retrying increments twice. Track applied event IDs, use conditional sequences, or materialize state from the source.

### Bounded retries with backoff

A retry policy needs a max attempt cap, max total duration, exponential backoff, and jitter. Illustrative logic:

```text
attempt = 0
while attempt < max_attempts:
    result = send_request()
    if result.success:
        return SUCCESS
    if not is_retryable(result):
        return PERMANENT_FAILURE
    delay = min(max_delay, base_delay * 2^attempt)
    sleep(random(0, delay))
    attempt += 1
return RETRY_EXHAUSTED
```

Errors like connection resets, 429, 502, 503, or 504 are often retryable depending on context. Mapping errors (400), authorization errors (401/403), or missing index (404) require addressing root causes. Version conflicts (409) must be classified by application logic. Avoid stacking independent retries across multiple layers without a shared retry budget, or total request amplification grows exponentially.

## 9. Testing the Bulk API under per-item errors

The Bulk API can return an HTTP success status while rejecting individual items. Tests must inspect `errors` and each item response.

```http
POST /products-fault-test/_bulk
Content-Type: application/x-ndjson

{"index":{"_id":"bulk-ok-1"}}
{"product_id":"bulk-ok-1","name":"Valid item","price":100000}
{"index":{"_id":"bulk-bad-1"}}
{"product_id":"bulk-bad-1","name":"Invalid item","price":"not-a-number"}
```

With `price` mapped as numeric, the invalid item returns a mapping error while the valid item is indexed. Verify that the consumer retries only transient failures, routes malformed items to error handling, and avoids needlessly re-sending successful items.

If a client times out during an in-flight bulk request, per-item outcomes may be unknown to the client. Batch retries must rely on deterministic IDs, source versions, and idempotency. Never assume an entire batch either fails or succeeds atomically.

## 10. Testing snapshot repositories

A snapshot is a logical backup of indices and metadata managed by Elasticsearch inside a repository. Snapshots are incremental at the segment level; multiple snapshots can share segment files to save space. Never back up a running cluster by copying node data directories directly.

For a filesystem repository in a lab, configure the repository path in `path.repo` across all relevant nodes and mount the same shared directory. After configuring, restart nodes per standard procedure and register the repository:

```http
PUT /_snapshot/lab-repo
Content-Type: application/json

{
  "type": "fs",
  "settings": {
    "location": "/mnt/es-snapshots",
    "compress": true
  }
}
```

Verify the repository:

```http
POST /_snapshot/lab-repo/_verify
```

Then take a snapshot of the test index:

```http
PUT /_snapshot/lab-repo/products-before-failure?wait_for_completion=true
Content-Type: application/json

{
  "indices": "products-fault-test",
  "include_global_state": false,
  "ignore_unavailable": false
}
```

Check snapshot status:

```http
GET /_snapshot/lab-repo/products-before-failure
GET /_snapshot/lab-repo/products-before-failure/_status
```

Consider a snapshot valid only when it finishes with a successful state and zero failed shards per your test requirements. Record timestamp, shard count, expected document count, repository, and snapshot name.

### Repository failures to simulate

- Repository path missing from `path.repo`.
- Nodes lacking read/write permissions on the repository directory.
- Shared filesystem not mounted identically across nodes.
- Repository temporarily unreachable.
- Node or cluster manager stopping mid-snapshot.
- Snapshot aborted or failing mid-execution.

After each failure, inspect snapshot state and repository health. Never treat an in-progress or failed snapshot as a valid restore point. Fix the cause, take a fresh snapshot, and verify again. Never manually delete files inside the repository via filesystem commands, as that can corrupt metadata and incremental snapshot chains.

Only one cluster should write to a repository at any time. To test restoring from another cluster, register the repository on the recovery cluster in `readonly` mode. Never let two clusters write to the same filesystem repository.

## 11. Testing snapshot restore to another index or cluster

Backup testing is incomplete until a restore succeeds. Run restore tests in an isolated environment or recovery cluster to avoid overwriting live data.

When restoring into the same cluster, no open index with the same name can exist. To minimize risk, rename the index during restore:

```http
POST /_snapshot/lab-repo/products-before-failure/_restore?wait_for_completion=true
Content-Type: application/json

{
  "indices": "products-fault-test",
  "include_global_state": false,
  "ignore_unavailable": false,
  "rename_pattern": "(.+)",
  "rename_replacement": "restored-$1",
  "index_settings": {
    "index.number_of_replicas": 0
  }
}
```

Changing replicas in the example only fits a small restore cluster; do not treat this as a production default. When restoring into another cluster, register the shared repository as read-only and verify version compatibility under your Elasticsearch policy.

After restore, verify:

1. Restore response and shard states show no unexpected errors.
2. Index is created with the expected name and `open` status.
3. Mappings, analyzers, required settings, and aliases are restored accurately.
4. Document counts, key sets, versions, and sample payloads match the baseline.
5. Representative queries, aggregations, and read flows work properly.
6. If writes will resume, verify write aliases, routing, and permissions before opening traffic.

`include_global_state: false` prevents pulling the entire repository cluster state into the restore cluster, meaning cluster-level artifacts may need to be recreated separately. Inventory index templates, component templates, ingest pipelines, ILM policies, aliases, security configs, and feature states needing recovery. If tests require restoring global state or feature states, test that explicitly in a controlled lab cluster.

Snapshots capture shard states at snapshot time. If business consistency spans multiple indices or external systems, Elasticsearch snapshots do not form a distributed transaction with source databases. Coordinate checkpoints, CDC, or pause/flush mechanisms to achieve required cross-system consistency.

## 12. Testing snapshots during cluster failures

Snapshots can run while a cluster serves reads and writes, yet unavailable shards or node failures can prevent a snapshot from completing cleanly. Design dedicated tests:

| Scenario | What to observe | Acceptance criteria |
|---|---|---|
| Snapshot while cluster is green | Duration, shard count, and snapshot status | Snapshot succeeds with zero missing shards |
| Snapshot while a replica is unavailable | How the snapshot handles active primary shards | Outcomes verified per shard; do not assume every copy is required |
| Snapshot while a primary shard is unavailable | Whether snapshot reports failed shards | Never mark backup passing if required shards are missing |
| Node stops mid-snapshot | Snapshot state and internal retries | Accept only snapshots completing cleanly |
| Repository disconnects | Errors, retries, and ability to take new snapshots | Never treat a failed snapshot as valid |
| Restore onto another cluster | Version compatibility, metadata, and documents | Restore finishes and data passes reconciliation |

Once nodes return, take a new snapshot if the prior one failed criteria. Never rely on files existing in the repository directory as proof of a complete backup; rely on Elasticsearch snapshot metadata and status.

## 13. Test automation and assertions

Tests should wait on actual cluster conditions instead of fixed `sleep` calls. For example, after starting a node, poll cluster health and recovery until the condition holds or a deadline expires. Fixed sleeps slow tests when recovery is fast and flake when recovery runs slowly.

A test harness can follow this structure:

```text
arrange:
    start isolated elasticsearch cluster
    create test index with replicas
    index deterministic fixture documents
    wait until expected documents are searchable
    record baseline IDs, versions and checksums

act:
    stop one selected node
    send reads and writes during failover
    inject client timeout for selected requests
    retry requests using the production retry policy
    restart the node
    wait for shard recovery

assert:
    verify cluster health and shard allocation
    compare document IDs, versions and checksums
    verify no duplicate side effects
    create and restore a snapshot
    compare restored data with the baseline
```

In test code, separate fault injectors from assertions. Tests must track precisely which node was stopped, when requests were sent, and how to restore nodes even if assertions fail. Use cleanup hooks or `try/finally` to restart lab resources and close clients.

Key assertions include:

- Cluster maintains expected nodes and quorum for the scenario.
- Primary/replica allocation aligns with replica count and failure domains.
- Document count and `_id` set match after retries and recovery.
- Source versions never regress when old events replay.
- Delta updates are never applied multiple times.
- Search responses are not `timed_out` or partial outside policy.
- Bulk item errors are classified accurately.
- Snapshot state succeeds with zero failed shards, and restored data is verified.
- Failover, recovery, snapshot, and restore durations meet target thresholds.

With Testcontainers or Docker Compose, each suite should spin up a dedicated cluster and clean up only its own resources. Never share a snapshot repository across concurrent writing clusters. For network fault injection, place a proxy such as Toxiproxy between the client and Elasticsearch to inject controlled latency, resets, or disconnects.

## 14. Recommended test matrix

The following matrix can serve as a baseline suite for an ingest pipeline:

| ID | Scenario | Expected outcome |
|---|---|---|
| NODE-01 | Stop a data node with replicas | Replica promotion or allocation occurs; acknowledged data stays readable |
| NODE-02 | Stop a node holding a primary | Eligible replica promotes; no split-brain primaries |
| NODE-03 | Stop a node holding a replica | Cluster may turn yellow; primaries serve per policy |
| NODE-04 | Lose master-eligible quorum | No independent cluster manager forms; metadata intact when quorum returns |
| SHARD-01 | Node returns after failure | Shard recovery completes and cluster reaches expected state |
| SHARD-02 | Allocation blocked by disk watermark | Allocation explain states exact reason; alerts and recovery work |
| TIMEOUT-01 | Search timeout | Client recognizes `timed_out` or partial failure per policy |
| TIMEOUT-02 | Client timeout after write processed | Retry causes no duplicates or repeated side effects |
| TIMEOUT-03 | Insufficient active shard copies | Request waits then returns appropriate result; document state verified |
| RETRY-01 | HTTP 429/503 | Backoff, jitter, retry budget, and backpressure operate properly |
| RETRY-02 | Mapping error 400 | No infinite retries; message classified as data error |
| RETRY-03 | Bulk response with mixed success/failure | Retries only eligible items, preserving ID/version |
| SNAP-01 | Valid snapshot repository | Snapshot succeeds with zero failed shards |
| SNAP-02 | Repository permission or mount error | Snapshot fails clearly, never marked valid |
| SNAP-03 | Node stops during snapshot | Snapshot status inspected; new snapshot taken if needed |
| RESTORE-01 | Restore to a new index name | Mappings, data, and required aliases verified |
| RESTORE-02 | Restore to another cluster | Read-only repository, version compatibility, and accurate data |
| RECOVERY-01 | Restore after lab data loss | RTO/RPO measured and data passes reconciliation |

Not every product needs the full matrix on every commit. Run functional and short retry tests in CI; schedule node failures, snapshot/restore, and network partitions in nightly integration or pre-release pipelines. Retain logs, cluster states, and reconciliation reports as artifacts for long runs.

## 15. Measuring RTO, RPO, and recoverability

Two metrics turn recovery testing into measurable criteria:

- **RTO (Recovery Time Objective):** maximum acceptable time for the service to return to required operating levels after an incident.
- **RPO (Recovery Point Objective):** maximum acceptable data volume or time window of data loss during recovery.

Measure RTO from incident onset until critical operations regain target availability and latency. Do not measure process startup time alone; shard recovery, cluster-state publication, cache warm-up, and consumer catch-up can take longer.

Measure RPO by comparing acknowledged source data against data recoverable after failure. For snapshots, RPO depends on snapshot cadence and the latest successful snapshot state. For CDC/outbox pipelines, RPO also depends on retention and saved checkpoints. An incomplete snapshot taken near the incident does not improve RPO.

Example recording table:

| Run | Scenario | Measured RTO | Measured RPO | Result |
|---|---|---:|---:|---|
| `run-001` | Loss of one data node | 42 seconds | 0 acknowledged documents | PASS |
| `run-002` | Lab snapshot restore | 6 minutes 20 seconds | 15 minutes | PASS per illustrative threshold |

Values in the table only illustrate reporting format. Every system must derive RTO/RPO targets from business requirements and measure on data, hardware, topology, and load close to production.

## 16. Common testing mistakes

- **Using only a single-node cluster:** cannot verify quorum, failover, or replica recovery. Build a multi-node topology for resilience tests.
- **Having no replicas yet expecting zero data loss on node failure:** if a primary is the sole copy and its node drops, the cluster turns `red`. Test according to your actual durability policy.
- **Checking only cluster health:** `green` does not prove payloads are accurate or duplicate-free. Reconcile IDs, versions, and checksums.
- **Assuming timeouts mean the request never ran:** the server may have completed the write. Inspect document state and use idempotent retries.
- **Retrying every error:** mapping, permission, and business errors do not heal on retry. Classify errors properly.
- **Retrying the entire Bulk request:** may resend already successful items. Handle per-item responses.
- **Using fixed sleeps:** makes tests flaky and slow. Poll real conditions with deadlines.
- **Taking snapshots without restoring:** does not prove backups can actually recover. Run periodic restore drills.
- **Sharing one writable repository across multiple clusters:** risks repository corruption. Only one cluster writes; others attach read-only.
- **Restoring global state indiscriminately:** can overwrite target cluster settings. Specify whether only indices or full state should restore.
- **Skipping post-recovery reconciliation:** shards may turn `green` while data is still missing due to application-layer bugs. Compare against baselines or canonical sources.
- **Running fault injection in production:** causes unplanned outages. Confine tests to isolated environments with cleanup.

## 17. Pre-completion checklist

1. Does the topology have enough master-eligible nodes, data nodes, and replicas for the target failure modes?
2. Are baseline document IDs, source versions, counts, and checksums recorded?
3. Were data node loss, primary loss, replica loss, and quorum loss tested separately?
4. Were shard allocation, recovery, pending tasks, and allocation explain observed?
5. Were connect timeouts, client timeouts, search timeouts, and shard availability timeouts distinguished?
6. Do retries enforce budgets, backoff, jitter, and idempotency?
7. Are Bulk API responses inspected per item?
8. Was the snapshot repository verified, and did snapshots finish cleanly with zero failed shards?
9. Was a snapshot restored in an isolated environment and verified for mappings, aliases, counts, keys, and versions?
10. Were RTO/RPO measured and data reconciled after recovery?
11. Are fault injectors and lab resources cleaned up even when tests fail?
12. Are logs, metrics, alerts, and test outputs sufficient to reproduce incidents?

Testing node failures, timeouts, retries, and snapshots is valuable only when it proves both service continuity and post-recovery data correctness. Combining multi-node topologies, controlled fault injection, idempotent retries, real snapshot restores, and ID/version reconciliation verifies that Elasticsearch meets your system's availability, durability, and recovery goals.
