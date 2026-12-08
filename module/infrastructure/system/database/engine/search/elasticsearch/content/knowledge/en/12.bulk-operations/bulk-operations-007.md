# Reindexing from Another Cluster and Safe Access Conditions in Elasticsearch

When migrating data between two Elasticsearch clusters, you may need to upgrade versions, isolate environments, move workloads to new infrastructure, change mappings/analyzers, or consolidate data. **Remote reindex** allows the destination cluster to read documents from a source cluster over HTTP and write them into a destination index. This is powerful, but it requires properly configuring **networking, allowed host lists, TLS, authentication, permissions, destination mappings, and data synchronization workflows**.

This lesson belongs to the **Bulk Operations** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. It connects the REST API, bulk indexing, mappings, analyzers, Query DSL, shard management, security, backups, and Java/Spring Data Elasticsearch integration. The goal is to help you execute controlled migrations with observable progress and thorough verification before switching applications to the new cluster.

After this lesson, you will be able to:

1. Explain how remote reindex connects from the **destination cluster to the source cluster**, and distinguish it from Cross-cluster Search (CCS), Cross-cluster Replication (CCR), and snapshot/restore.
2. Properly prepare networking, `reindex.remote.whitelist`, TLS, and Basic/API key authentication.
3. Grant least-privilege permissions for both the remote source account and the destination API caller.
4. Create the destination index with required settings, mappings, and templates before copying data.
5. Run `_reindex` from a remote source with query filters, batch sizes, timeouts, throttling, async tasks, and error checks.
6. Understand version conflicts, `op_type`, external versioning, routing, slicing limitations, and data stream requirements.
7. Design catch-up sync for ongoing writes during migration, verify data, and cut over applications safely.

> **Version scope:** Basic REST API examples apply to Elasticsearch 8.19 and corresponding 9.x versions. The setting name `reindex.remote.whitelist` remains in current Elastic documentation. Certain pagination details, API key authentication options, and Elastic Cloud Serverless limits vary by version and deployment; this lesson highlights what to double-check. Never assume every self-managed configuration works on Serverless.

## 1. What Is Remote Reindex?

The Reindex API retrieves document `_source` content from a source and indexes those documents into a destination. With remote reindex, **the `_reindex` request is sent to the destination cluster**; the destination nodes themselves open HTTP connections to the source cluster to read data.

```text
               Application / Admin
                        |
                        | POST /_reindex
                        v
               DESTINATION CLUSTER
             (cluster receiving new data)
                        |
            +-----------+-----------+
            |                       |
    Check allowlist          TLS/HTTP auth
    + dest permissions       to source endpoint
            |                       |
            +-----------+-----------+
                        |
                        | HTTPS / REST API
                        v
                  SOURCE CLUSTER
             (cluster holding existing data)
                        |
                  Read _source
                  by snapshot/query
                        |
                        v
               DESTINATION CLUSTER
               writes via Bulk/index API
                        |
                        v
              DESTINATION INDEX / ALIAS
```

Key points:

- The admin client only needs to call the API on the **destination cluster**. You do not need to run a loop pulling documents onto a local workstation and pushing them back.
- The destination cluster must be able to reach the source's **HTTP endpoint**, typically on port 9200 or a provider-managed HTTPS endpoint. This is a REST/HTTP connection, not transport port 9300 used for remote cluster search or replication.
- Source read credentials are sent inside `source.remote`; destination write privileges belong to the principal calling the API on the destination cluster.
- Reindex is a batched copy operation; it does not continuously replicate changes arriving after the snapshot.
- The source must have `_source` enabled and accessible for the documents being copied.

### 1.1. Comparison with Other Data Migration Methods

| Mechanism | Purpose | Is data copied? | Best suited when |
|---|---|---|---|
| **Remote `_reindex`** | Reads documents from another cluster and indexes them into destination | Yes, from a snapshot/query | You need filtering, mapping changes, transforms, ID changes, or version upgrades |
| **Cross-cluster Search (CCS)** | Queries data on a remote cluster without copying it locally | No local index copy created | You need cross-cluster search during live operations |
| **Cross-cluster Replication (CCR)** | Continuously syncs indices from leader to follower | Yes, via replication | You need near real-time replicas, DR, or read locality |
| **Snapshot/restore** | Backs up and restores shards/indices via a repository | Yes, at snapshot/index level | Moving or recovering compatible indices without per-document transforms |
| **App-driven Bulk API** | Application reads source and sends bulk writes to destination | Yes | You need complex business transforms or a non-Elasticsearch source |

**Choose remote reindex** when you need per-document operations: Query DSL filtering, renaming/reshaping fields, changing `_id`, adjusting routing, running an ingest pipeline, or migrating mappings. If you only need to copy compatible indices without transforming data, snapshot/restore can be more efficient. If you need continuous sync while systems remain live, consider CCR or an appropriate CDC pipeline; a standalone remote reindex is not continuous replication.

## 2. Prerequisites Before Running

Remote reindex usually fails when one of several layers is unready: source rejects access, destination cannot reach source, TLS is untrusted, permissions are missing, `_source` is disabled, or the destination index is unprepared.

### 2.1. Checking the Source Cluster

- The source HTTP(S) address is reachable from **the destination nodes**.
- You have the exact hostname and port; if behind a reverse proxy, you know the path prefix.
- The HTTP endpoint uses TLS if passing Basic credentials or an API key.
- The remote account has the `monitor` cluster privilege and `read` privilege on source indices, aliases, or data streams.
- `_source` is enabled for the documents to be copied.
- The source index is not in a state that prevents reading; resolve cluster health and shard allocation issues before migrating.
- You have estimates of document count, index size, largest document size, index count, and current write rate.

### 2.2. Checking the Destination Cluster

- The destination cluster has sufficient disk, CPU, heap, network, and shard capacity.
- Nodes that can coordinate reindex have the remote host allowlist configured.
- TLS trust/certificates for the remote source are configured if using a private CA or mutual TLS.
- The caller account has write privileges on the destination; if the API will auto-create an index/data stream, it also has the required creation privileges.
- The destination index is pre-created with the required settings, mappings, shard count, replicas, analyzers, aliases, and lifecycle policies.
- Any ingest pipeline referenced by reindex already exists on the destination cluster.
- A plan is ready for monitoring tasks, retrying, handling conflicts, and cleaning up an incomplete destination index if migration fails.

### 2.3. Checking Version Compatibility

Remote reindex supports many source versions and is commonly used to migrate from an older Elasticsearch cluster to a newer one. However, **Elasticsearch does not support forward compatibility across major versions**: you cannot assume you can reindex from a newer major version back to an older major version. Confirm the upgrade direction and consult the official compatibility matrix before proceeding.

When queries are sent to an older source, `source.query` may be forwarded directly without being validated or rewritten by the destination cluster. Thus, the Query DSL syntax must be compatible with the source version; do not test the query only against the newer destination.

## 3. Networking and Remote Host Allowlist

### 3.1. Actual Connection Path

The connection flow is:

1. An administrator sends `POST /_reindex` to the destination cluster.
2. The coordinating destination node opens an HTTP connection to `source.remote.host`.
3. The source authenticates the credentials in `source.remote` and checks privileges.
4. The source returns document batches; the destination indexes them into the target index.

Therefore, test connectivity from the **destination cluster's nodes/network** to the source endpoint. Opening Kibana or running curl from your personal laptop proves nothing about whether destination nodes have network routes and firewall access.

If the source sits in a private network, VPN, VPC peering setup, or behind a proxy, configure firewalls, routing, and DNS so destination nodes reach the right endpoint. Opening ports solely from a laptop or admin subnet is not enough.

### 3.2. `reindex.remote.whitelist` on Self-Managed Elasticsearch

On self-managed Elastic Stack, remote hosts must be permitted in the **destination cluster's** `elasticsearch.yml` configuration:

```yaml
reindex.remote.whitelist:
  - "source-es.internal.example:9200"
  - "source-cloud.example.net:9243"
```

The setting name containing `whitelist` is the official remote reindex configuration name. Its value is a list of `host:port` entries or patterns. **The scheme is not used for matching**: `https://source-es.internal.example:9200` is matched against `source-es.internal.example:9200`.

Wildcard example:

```yaml
reindex.remote.whitelist:
  - "*.example.net:9243"
```

In production, prefer explicit hostnames and ports. Broad wildcards or `*:*` widen the set of hosts the cluster can be instructed to call. Treat this as a security boundary requiring security review, not a casual temporary toggle.

**This setting is static** and must be present on every node that can coordinate reindex requests. After updating `elasticsearch.yml`, apply it via the destination cluster's restart or rolling-restart procedure; it cannot be updated via `PUT /_cluster/settings`.

Current versions also offer `reindex.remote.blocklist` to deny specific hosts even when matched by a whitelist pattern. Verify exact capabilities and setting names for your running version. Some Elastic Cloud Hosted deployments use broader defaults; never assume those defaults apply to self-managed clusters.

### 3.3. Differences on Elastic Cloud Serverless

On Elastic Cloud Serverless, remote reindex does not permit connecting to arbitrary Internet endpoints as in self-managed deployments. Current documentation restricts remote hosts to Elastic Cloud Hosted and Elastic Cloud Serverless endpoints. Verify that both source and destination belong to supported deployment types.

Do not attempt to apply `elasticsearch.yml` snippets to Serverless: users do not manage node configuration files there. If your source endpoint is self-managed or outside supported targets, choose a supported migration approach.

## 4. TLS, Authentication, and Access Privileges

Remote reindex involves two distinct authentication layers:

- **HTTP/TLS auth from destination to source:** proves the destination is authorized to read data from the source.
- **Authorization on the destination:** proves the `_reindex` caller is permitted to write to the destination index and create resources if needed.

Do not share a single superuser account across both clusters just to make migration work.

### 4.1. Basic Authentication: Use HTTPS Only

The request body can pass `username` and `password` inside `source.remote`:

```json
{
  "remote": {
    "host": "https://source-es.example.net:9243",
    "username": "<REMOTE_READ_USER>",
    "password": "<SECRET_FROM_SECRET_STORE>"
  }
}
```

**Never use unencrypted HTTP** when sending Basic authentication. Usernames and passwords cross the network in readable form without TLS. Never commit passwords to Git, store them in documentation, or paste real secrets into shared examples or logs.

The source account should be dedicated to the migration, scoped to read only the required indices/aliases, and granted the `monitor` cluster privilege required for remote reindex. Once migration finishes, revoke or rotate the credential if no longer needed.

### 4.2. API Keys Where Supported

Some Elastic Cloud environments allow passing an API key via the `Authorization` header:

```json
{
  "remote": {
    "host": "https://source-es.example.net:9243",
    "headers": {
      "Authorization": "ApiKey <ENCODED_API_KEY>"
    }
  }
}
```

The API key must be created with least-privilege permissions for the remote source and used strictly over HTTPS. Newer API docs also include a dedicated `api_key` field in `source.remote` in certain versions; do not assume that field exists on all Elasticsearch 8.x releases. The `headers` form is documented for supported environments.

Do not supply two authentication mechanisms simultaneously if the API treats them as mutually exclusive. Never use a cluster-admin API key merely to read a single index.

### 4.3. Required Privileges

| Principal | Where applied | Reference privileges | Why |
|---|---|---|---|
| User/API key in `source.remote` | Source cluster | Cluster privilege `monitor`; index privilege `read` on source index/alias/data stream | Read required metadata and source documents |
| User calling `POST /_reindex` | Destination cluster | Index privilege `write` on destination | Write documents to destination |
| API caller if destination does not yet exist | Destination cluster | `auto_configure`, `create_index`, or `manage` on destination, per API | Auto-create target index or data stream |
| User deploying mappings/templates/pipelines | Destination cluster | Corresponding admin privileges for index templates, mappings, and ingest pipelines | Prepare schema before migration |
| User verifying results | Destination cluster | `read`, `view_index_metadata`, or equivalent API privileges | Count documents, inspect mappings, and reconcile data |

Per Reindex API prerequisites, `read` on source, `write` on destination, and creation privileges if auto-creating are specified separately; for remote sources, `source.remote.user` requires `monitor` cluster privilege and `read` index privilege. Keep the API caller identity and remote identity separate so permissions are not over-granted.

### 4.4. Configuring TLS for Remote Connections

Remote reindex supports TLS configuration on the **destination cluster**. Standard settings go into `elasticsearch.yml`; passwords and passphrases are secure settings that belong in the **Elasticsearch keystore**. You cannot configure full SSL trust solely inside the `_reindex` JSON body.

Example where the destination trusts the source's CA:

```yaml
reindex.ssl.certificate_authorities:
  - "/etc/elasticsearch/certs/source-ca.pem"

reindex.ssl.verification_mode: full
```

If the source requires mutual TLS, the destination may also need a client certificate and private key, or an appropriate keystore. Formats (PEM/JKS/PKCS#12) must follow your version's documentation. Store keystore and private key passwords as secure settings in the Elasticsearch keystore—never in plaintext inside `elasticsearch.yml`.

Keep `verification_mode: full` in production to verify both the certificate chain and hostname. Never set `none` as a "quick fix" for TLS errors, as it disables certificate verification and exposes connections to man-in-the-middle attacks. If TLS handshake errors occur, inspect the CA chain, SAN/hostname, expiration, system clock, client certificates, and truststore first.

## 5. Remote Reindex API: Request Structure

General request structure:

```http
POST /_reindex
{
  "source": {
    "remote": {
      "host": "https://source-es.example.net:9243",
      "username": "<REMOTE_READ_USER>",
      "password": "<SECRET>"
    },
    "index": "courses-v1"
  },
  "dest": {
    "index": "courses-v2"
  }
}
```

| Property | Location | Meaning |
|---|---|---|
| `source.remote.host` | `source.remote` | URL with scheme, host, port, and optional path prefix |
| `source.remote.username/password` | `source.remote` | Basic authentication if used |
| `source.remote.headers` | `source.remote` | HTTP headers, e.g., API key `Authorization` |
| `source.index` | `source` | Index, alias, or data source to read from |
| `source.query` | `source` | Query DSL filtering source documents |
| `source.size` | `source` | Documents per batch; default is typically 1000 |
| `source.socket_timeout` | `source.remote` | Timeout reading responses from remote |
| `source.connect_timeout` | `source.remote` | Timeout establishing remote connection |
| `dest.index` | `dest` | Target index or alias |
| `dest.op_type` | `dest` | `index` to overwrite by ID or `create` to create new documents only |
| `dest.version_type` | `dest` | Version-handling strategy on destination writes |
| `dest.pipeline` | `dest` | Ingest pipeline on the destination cluster |
| `dest.routing` | `dest` | Keep, discard, or assign routing |

`host` requires scheme, hostname/IP, and port, and may include a path if routed through a reverse proxy (e.g., `https://source.example.net:9243/es-proxy`). The allowlist matches host/port, not scheme or path.

### 5.1. `source._source` and Source Data Requirements

Reindex requires `_source` to be enabled for the documents being copied. If `_source` is disabled on the source index, the Reindex API has no original JSON to re-index and cannot operate as intended.

You can filter which source fields are transferred:

```json
{
  "source": {
    "remote": {
      "host": "https://source-es.example.net:9243",
      "username": "<REMOTE_READ_USER>",
      "password": "<SECRET>"
    },
    "index": "courses-v1",
    "_source": [
      "course_id",
      "title",
      "description",
      "category",
      "published_at"
    ]
  },
  "dest": {
    "index": "courses-v2"
  }
}
```

Filter `_source` only when destination mappings and pipelines do not require the omitted fields. Accidentally omitting a business field leaves destination documents missing that data even though the request finishes cleanly.

### 5.2. Filtering a Subset of Data Using Query DSL

Example copying only published courses:

```http
POST /_reindex
{
  "source": {
    "remote": {
      "host": "https://source-es.example.net:9243",
      "username": "<REMOTE_READ_USER>",
      "password": "<SECRET>"
    },
    "index": "courses-v1",
    "query": {
      "term": {
        "status": "PUBLISHED"
      }
    }
  },
  "dest": {
    "index": "courses-published-v2"
  }
}
```

The query executes on the source cluster. `status` needs an appropriate mapping (typically `keyword` or a `.keyword` subfield). Do not assume the destination cluster rewrites or re-analyzes queries before sending them to an older source.

## 6. Preparing the Destination Index Before Reindexing

A common misconception is that `_reindex` copies all index settings and mappings from the source. **That is false.** Reindex copies document `_source` and indexes it into the destination; it does not automatically copy:

- `index.number_of_shards`, `number_of_replicas`, refresh interval, or other index settings;
- mappings, analyzers, normalizers, or runtime fields;
- index templates or component templates;
- aliases;
- ingest pipeline definitions;
- ILM policies or data stream lifecycles;
- security roles, API keys, users, stored scripts, or cluster settings.

Create the destination with your desired configuration **before** running reindex. If you rely on auto-creation, the index may be created with inappropriate template defaults and dynamic mapping may infer wrong field types.

### 6.1. Creating a Destination Index with Explicit Mapping

```http
PUT /courses-v2
{
  "settings": {
    "number_of_shards": 2,
    "number_of_replicas": 1,
    "refresh_interval": "5s"
  },
  "mappings": {
    "properties": {
      "course_id": {"type": "keyword"},
      "title": {"type": "text"},
      "description": {"type": "text"},
      "category": {"type": "keyword"},
      "status": {"type": "keyword"},
      "published_at": {"type": "date"}
    }
  }
}
```

Shard and replica counts here are illustrative. Choose shard counts based on volume, throughput, recovery, and deployment architecture rather than blindly copying source settings. Inspect the source mapping before creating the destination, especially when changing `text`/`keyword`, date formats, analyzers, nested/object fields, or vector fields.

### 6.2. Verifying the Destination Index

```http
GET /courses-v2/_mapping
GET /courses-v2/_settings
GET /_cluster/health/courses-v2
```

Verify:

- All key fields have the right types.
- Analyzers, normalizers, and multi-fields match the intended version.
- Primary shard count, replicas, and refresh interval are appropriate.
- The destination has sufficient disk space and no unexpected unassigned shards.
- Templates, ingest pipelines, and aliases have been created separately if the migration uses them.

## 7. Running Remote Reindex Under Control

### 7.1. Dry Run with a Small Document Count

Before migrating everything, use `max_docs` and a bounded query to test networking, auth, mapping, pipelines, and data:

```http
POST /_reindex
{
  "max_docs": 100,
  "source": {
    "remote": {
      "host": "https://source-es.example.net:9243",
      "username": "<REMOTE_READ_USER>",
      "password": "<SECRET>",
      "connect_timeout": "10s",
      "socket_timeout": "1m"
    },
    "index": "courses-v1",
    "query": {
      "match_all": {}
    },
    "size": 100
  },
  "dest": {
    "index": "courses-v2"
  }
}
```

This request shows structure; replace endpoints and credentials with securely configured environment values. `max_docs: 100` caps the number of processed documents. If the destination already contains matching IDs and uses the default `op_type: index`, those documents may be overwritten.

After the dry run, inspect the response, mapping, representative documents, and query results. If the test destination accumulated trial data, clean it or switch to a fresh index before the full migration.

### 7.2. Running Full Reindex Asynchronously

For large indices, prefer `wait_for_completion=false` so you receive a task ID and can track progress:

```http
POST /_reindex?wait_for_completion=false&requests_per_second=500
{
  "source": {
    "remote": {
      "host": "https://source-es.example.net:9243",
      "username": "<REMOTE_READ_USER>",
      "password": "<SECRET>",
      "connect_timeout": "10s",
      "socket_timeout": "2m"
    },
    "index": "courses-v1",
    "size": 250,
    "query": {
      "match_all": {}
    }
  },
  "dest": {
    "index": "courses-v2"
  },
  "conflicts": "abort"
}
```

Values of `500` docs/s and batch size `250` are starting examples, not universal optima. Measure real load on the destination. If the source contains very large documents, lower `source.size` to reduce on-heap memory usage for remote batches. Per documentation, remote reindex uses an on-heap buffer capped by default around **100 MB**; the default batch size is typically **1000** documents. Base batch size on average and large document sizes, not just total document count.

The async response returns a `task` ID, e.g.:

```json
{
  "task": "destination-node-id:123456"
}
```

Persist the task ID in your operations tracking system so you can monitor or cancel it if needed. The task is managed by the destination cluster.

### 7.3. Monitoring the Task

```http
GET /_tasks/destination-node-id:123456
```

The task response shows progress and final outcomes. Upon completion, pay close attention to:

| Field | Meaning |
|---|---|
| `total` | Number of documents processed per the response |
| `created` | Number of newly created documents |
| `updated` | Number of existing destination documents updated |
| `batches` | Number of search batches fetched from source |
| `version_conflicts` | Number of version conflicts |
| `retries.bulk` / `retries.search` | Internal retry counts for bulk/search |
| `throttled_millis` | Total time waited due to throttling |
| `timed_out` | Whether any sub-requests timed out |
| `failures` | List of unrecoverable failures that halted the task |

`total` need not equal total source documents if query filters, `max_docs`, noops, or conflicts occurred. Inspect `created`, `updated`, `noops`, `version_conflicts`, and `failures` together, and compare against expected counts.

### 7.4. Adjusting Speed While Running

You can adjust throttling dynamically via the Reindex Rethrottle API:

```http
POST /_reindex/destination-node-id:123456/_rethrottle?requests_per_second=200
```

Increasing the rate typically takes effect quickly; slowing down may wait for the current batch to finish. Use throttling to protect active search and indexing workloads. Do not default to `requests_per_second=-1` on a busy production cluster just to finish faster.

### 7.5. Canceling a Task When Needed

```http
POST /_tasks/destination-node-id:123456/_cancel
```

Canceling a task does not roll back documents already written successfully. The destination may hold a **partially populated index**. Before retrying, decide whether to wipe the partial destination index, continue using `op_type: create`, apply versioning, or reconcile/catch up per plan. Never use `conflicts: proceed` to mask errors.

## 8. Batch Size, Timeouts, Throttling, and Slicing Limitations

### 8.1. Batch Size for Remote Sources

`source.size` controls how many documents are fetched per remote batch. The default is commonly 1000. Remote reindex uses an on-heap buffer with a typical default cap around 100 MB; large documents can make the default batch too heavy.

Guidance:

- Start with small batches, e.g., 100–250, and measure heap, GC, throughput, and network.
- If documents carry large payloads or many `_source` fields, shrink the batch size.
- If documents are small, test larger batches in staging while monitoring closely.
- Do not raise batch size purely to cut request counts; oversized batches create write bursts and memory pressure.
- Use `source._source` to pull only required fields if the destination mapping drops unused fields.

### 8.2. Connection and Socket Timeouts

The `remote` object supports:

- `connect_timeout`: time to wait while establishing the connection; default is typically 30 seconds.
- `socket_timeout`: time to wait for a response from the remote cluster; default is typically 30 seconds.

Example:

```json
{
  "remote": {
    "host": "https://source-es.example.net:9243",
    "connect_timeout": "10s",
    "socket_timeout": "2m"
  },
  "index": "courses-v1",
  "size": 100
}
```

Raising timeouts will not fix broken DNS/networking or an overloaded source. If timeouts occur frequently, inspect network latency, source search thread pools, batch size, GC, and response times. Timeouts should be generous enough for normal batches and network transit, never infinite.

### 8.3. Remote Reindex Does Not Support Slicing

Local reindex within the same cluster can use sliced scroll to parallelize work. **Remote reindex does not support manual or automatic slicing** according to Reindex API documentation. Therefore, do not include `slices: auto` in a remote request expecting Elasticsearch to parallelize it.

To split a massive migration, you can launch multiple requests with **non-overlapping** source query filters (such as time ranges or partition keys) and track each task separately. Ensure partitions cover 100% of the data without unintended overlap, and plan how ongoing writes are synced. Do not partition via `sort` plus `max_docs` assuming stable ordering; `sort` in reindex is deprecated and does not guarantee index order.

## 9. Version Conflicts, IDs, Routing, and Data Streams

### 9.1. By Default, the Destination Can Be Overwritten

If `version_type` is omitted or set to `internal`, the Reindex API writes using internal versioning and can **overwrite destination documents sharing the same `_id`**. This is dangerous if the destination already holds distinct data.

| `dest` option | Behavior | When to use |
|---|---|---|
| Default / `version_type: internal` | Writes by ID; can overwrite existing IDs | Clean destination with no existing data to protect |
| `version_type: external` | Preserves version from source; creates or updates destination only if source version is higher | Syncing from a source with compatible version semantics |
| `op_type: create` | Creates only absent IDs; existing IDs raise a version conflict | Protecting existing destination documents from accidental overwrites |
| `conflicts: proceed` | Skips version conflicts and continues the batch | Only when skipped conflicts are intentionally tracked and reconciled later |

**Do not confuse `conflicts: proceed` with "auto-merge."** It allows execution to continue on version conflicts and increments `version_conflicts`; conflicting documents are not merged. Other errors can still halt the task.

### 9.2. `external` Versioning

If source documents carry meaningful versions whose order must be preserved, you can use:

```http
POST /_reindex
{
  "source": {
    "remote": {
      "host": "https://source-es.example.net:9243",
      "username": "<REMOTE_READ_USER>",
      "password": "<SECRET>"
    },
    "index": "courses-v1"
  },
  "dest": {
    "index": "courses-v2",
    "version_type": "external"
  }
}
```

With external versioning enabled, a source document writes only if its version exceeds the destination's current version. This helps when the destination already receives data from a versioned source. However, Elasticsearch's internal `_version` **is not automatically a business revision number**. Use this only when source and destination version semantics are deliberately controlled and compatible.

### 9.3. `op_type: create` and Data Streams

```http
POST /_reindex
{
  "source": {
    "remote": {
      "host": "https://source-es.example.net:9243",
      "username": "<REMOTE_READ_USER>",
      "password": "<SECRET>"
    },
    "index": "events-v1"
  },
  "dest": {
    "index": "events-destination",
    "op_type": "create"
  },
  "conflicts": "proceed"
}
```

`op_type: create` creates only missing documents; existing IDs trigger conflicts. When the destination is a **data stream**, `op_type` must be `create` because data streams are append-only: reindex can only append new documents, not update existing documents inside backing indices. Prepare the right data stream template beforehand.

### 9.4. ID Collisions and Routing

Reindex does not resolve collisions if multiple source indices contain duplicate `_id` values written into a single destination. Later writes may win in non-deterministic order. When merging indices, ensure IDs are unique or use a script to derive deterministic unique `_id` values.

By default, source document routing is preserved when present. You can configure `dest.routing`:

- `keep`: keeps routing from the source document (default).
- `discard`: drops routing and uses default routing.
- `=<value>`: assigns a fixed routing value.

If the source uses custom routing while the destination expects a different distribution, review the routing strategy before copying; wrong routing can prevent ID/routing lookups from finding documents or cause hot shards.

## 10. Does Reindex Catch Up with New Writes During Migration?

**No.** `_reindex` reads a snapshot/consistent view of the source. Documents created or updated after that snapshot are not automatically copied afterward, and deletes on the source after the snapshot do not automatically delete records at the destination.

This is the single biggest risk when migrating clusters while applications remain actively writing.

### 10.1. Option A — Maintenance Window with Paused Writes

Appropriate when write downtime is acceptable:

1. Pause writers or switch the system to read-only/maintenance mode.
2. Wait for in-flight write requests to complete.
3. Run remote reindex across the entire source.
4. Reconcile document counts, sample data, and queries.
5. Switch application endpoints/connections to the destination cluster.
6. Re-enable writers against the destination cluster.

This is the simplest path for consistency, though downtime depends on data volume and measured reindex throughput.

### 10.2. Option B — Initial Copy + CDC/Catch-Up

Appropriate when minimizing downtime:

1. Run the initial reindex while the source continues serving live traffic.
2. Capture new changes via CDC, a transactional outbox, an event log, or an ordered sync pipeline.
3. Apply create/update/delete events onto the destination using appropriate IDs and versioning/idempotency.
4. At cutover, briefly gate or coordinate writers, drain event backlog to zero, and run final reconciliation.
5. Switch applications to the destination, verify health, and resume writes.
6. Monitor sync errors and keep the source available under controlled rollback readiness.

Only rely on `updated_at` delta queries if you fully account for timestamp precision, ingest lag, late-arriving events, and **deletes**. Without a tombstone or delete change log, documents deleted from the source can linger on the destination.

### 10.3. Option C — Controlled Dual-Write

Applications write to both source and destination during transition. While this can reduce downtime, it introduces split failures where one write succeeds and the other fails; retries can cause duplicates or out-of-order updates. You need outbox/CDC, idempotency keys, versioning, and reconciliation. Never implement ad-hoc dual-writes simply by firing two sequential HTTP calls.

### 10.4. Cutover Process Between Two Clusters

Aliases exist **within a single cluster**. When migrating from cluster A to cluster B, you cannot swap an alias atomically across two separate clusters. Aliases on cluster B help applications keep stable index names **once connected to B**, but switching application endpoints/connections from A to B is a separate step.

Diagram:

```text
Cluster A (source)                         Cluster B (destination)
------------------                         -----------------------
courses-v1                                  courses-v2
    |                                           ^
    |-------- remote _reindex -----------------|
    |
    +-- CDC / catch-up events ----------------->|
                                                |
                                       Validate count + sample
                                                |
                                      Switch app endpoint to B
                                                |
                                     Keep A read-only for rollback
```

After cutover, do not route write traffic back to A unless new changes written on B have been synced back. Rollback requires a bidirectional data strategy or replay from event logs/backups, not merely flipping DNS.

## 11. Verifying Reindex Results

Never stop at HTTP 200 or task `completed`. A migration is accepted only after verifying **counts, contents, semantics, and operational health**.

### 11.1. Inspecting the Response

Key fields in a synchronous response:

```json
{
  "took": 12000,
  "timed_out": false,
  "total": 10000,
  "created": 10000,
  "updated": 0,
  "deleted": 0,
  "batches": 10,
  "version_conflicts": 0,
  "noops": 0,
  "retries": {
    "bulk": 0,
    "search": 0
  },
  "throttled_millis": 0,
  "failures": []
}
```

These are illustrative metrics. Verify:

- `timed_out` matches expectations; if `true`, investigate.
- `failures` is empty, or every recorded error is understood and deliberately handled.
- `version_conflicts` is 0 if none were expected; if non-zero, reconcile skipped documents.
- `created`, `updated`, `deleted`, and `noops` align with write settings and scripts.
- `total` matches the **filtered** source subset and expected count, not necessarily the entire source index count.

### 11.2. Comparing Document Counts

```http
GET /courses-v1/_count
GET /courses-v2/_count
```

If reindex used a query filter, compare destination count against source count **using the exact same query**. If the source kept accepting writes during migration, counts may legitimately differ until catch-up finishes. Equal counts alone still do not prove identical document contents.

### 11.3. Comparing Mappings and Settings

```http
GET /courses-v1/_mapping
GET /courses-v2/_mapping

GET /courses-v2/_settings
GET /_cluster/health/courses-v2
GET /_cat/shards/courses-v2?v=true
```

Destination mapping may differ intentionally—for example, new analyzers or shard counts. Validate against the **intended target schema** rather than expecting identical JSON. Inspect date formats, nested/object fields, vector dimensions/similarity, keyword subfields, dynamic settings, and index sorting closely.

### 11.4. Verifying Sample Data and Business Queries

- Sample random documents by ID from source and destination and compare key fields.
- Compare aggregations by date, category, status, and business metrics.
- Run a standard Query DSL suite: match, term, range, aggregations, and vector queries if applicable.
- Verify routing, `_id`, `_source`, transformed fields, and pipeline outputs.
- Evaluate search quality/relevance where mappings or analyzers changed.
- Verify read-after-write behavior and new events post-catch-up.
- Record all failed, skipped, or conflicted documents with remediation steps.

Avoid downloading the entire source to an admin laptop for comparison if data is large or sensitive. Reconcile using partitions, ID ranges, aggregate counts, application-generated checksums, or controlled verification jobs.

## 12. Snapshot/Restore or Remote Reindex?

| Criterion | Remote reindex | Snapshot/restore |
|---|---|---|
| Move documents across clusters | Yes | Yes, via a snapshot repository |
| Change mappings/analyzers while copying | Can pre-create new destination mapping and transform documents | Typically restores indices with snapshotted structure, requiring extra steps to alter schemas |
| Filter a subset via Query DSL | Yes | Not its primary purpose |
| Modify `_id`/routing via script | Yes | Not a standard operation |
| Preserve exact shard/index layout | No; destination configured independently | Can restore index settings/mappings from snapshot depending on restore options |
| Network impact | Destination reads HTTP from source | Requires a shared repository accessible by both clusters |
| Very large volume, no transforms needed | Can be slower since every document is read and re-indexed | Often worth considering when versions/configs are compatible |
| Continuous synchronization needed | No | No; requires repeated snapshots or proper replication |

Remote reindex does not replace backups, nor does it guarantee cross-system consistency outside Elasticsearch. For disaster recovery, still maintain snapshot repositories and test restores separately.

## 13. Common Errors and Troubleshooting

| Error / symptom | Possible cause | Check / fix |
|---|---|---|
| `remote_cluster_exception` or host not allowed | Host/port missing from `reindex.remote.whitelist` | Check config on coordinating destination nodes; scheme is ignored during match |
| `UnknownHostException` / DNS failure | Destination node cannot resolve source hostname | Check DNS from the destination node's network |
| `ConnectException` / connection timeout | Firewall, route, port, or wrong endpoint | Test HTTP(S) reachability to source from the destination network |
| HTTP 401 | Wrong or expired username/password/API key | Verify source auth; never paste secrets into logs |
| HTTP 403 | Remote user lacks `monitor`/`read`, or caller lacks destination write rights | Check separate roles on source and destination |
| SSL handshake / PKIX path building failed | Untrusted CA, broken chain, or hostname mismatch | Configure `reindex.ssl.certificate_authorities` or truststore; keep `verification_mode: full` |
| HTTP 404 | Missing index/alias or wrong reverse-proxy path prefix | Verify source index, host path, and endpoint |
| `_source` unavailable | Source index disabled `_source` or documents lack it | Reindex cannot copy documents this way; ingest from another source |
| `mapper_parsing_exception` | Destination mapping rejects source data | Fix mapping/pipeline or transform before writing |
| `version_conflict_engine_exception` | ID exists at destination, lower external version, or `op_type:create` hit duplicate ID | Inspect `version_conflicts` and choose overwrite/create/merge/skip policy |
| Task stopped with `failures` | Batch failure, node shutdown, mapping, disk, or network error | Inspect task/cluster logs, fix root cause, handle partial destination carefully |
| Destination `yellow`/`red` | Unassigned replicas or failed primaries | Check health, shard allocation, disk capacity, and nodes |
| Slow reindex | Suboptimal batch size, overloaded source/network/destination, or low throttle | Measure CPU, heap, GC, disk, search/index thread pools; tune size/throttle |
| Missing recent documents post-migration | Source kept receiving writes after snapshot | Run catch-up/CDC or use a maintenance window |
| Unexpected overwrites | Default `op_type:index` with matching IDs | Use a clean destination, `op_type:create`, or appropriate versioning |
| Items missing after `conflicts: proceed` | Conflicts were skipped to continue | Reconcile conflicted IDs/versions; never treat `completed` as complete |
| Serverless rejects source endpoint | Remote host is outside allowed deployment types | Check Serverless remote reindex rules; pick another migration path |

### 13.1. Quick Diagnostic Order

1. Check the `source.remote.host` URL: scheme, hostname, port, and path.
2. Check the allowlist on destination nodes.
3. Check DNS and network connectivity from destination to source.
4. Check TLS trust, hostname verification, and certificate expiration.
5. Verify the remote user has `monitor` and `read`.
6. Verify the caller has destination `write` (and creation rights if needed).
7. Verify source `_source`, index/alias existence, mappings, and oversized documents.
8. Inspect `failures`, `version_conflicts`, task state, and logs on both clusters.

Never disable TLS verification, open `*:*` allowlists, grant permanent superuser privileges, or crank heap/batch size infinitely to mask transient errors.

## 14. Comprehensive Lab: Migrating Data from a Source Cluster to a Destination Cluster

This lab requires **two separate Elasticsearch clusters** or two test endpoints you administer. A single cluster cannot simulate real `source.remote` behavior. Replace placeholders with your lab hosts, ports, and credentials; never put real secrets in code or docs.

### Step 1 — On Source: Create Index and Sample Data

Run in **Kibana Dev Tools on the source cluster**:

```http
PUT /lab_courses_v1
{
  "mappings": {
    "properties": {
      "course_id": {"type": "keyword"},
      "title": {"type": "text"},
      "category": {"type": "keyword"},
      "status": {"type": "keyword"},
      "updated_at": {"type": "date"}
    }
  }
}

PUT /lab_courses_v1/_doc/1?refresh=wait_for
{
  "course_id": "java-core",
  "title": "Java Core căn bản",
  "category": "programming",
  "status": "PUBLISHED",
  "updated_at": "2026-11-29T09:00:00+07:00"
}

PUT /lab_courses_v1/_doc/2?refresh=wait_for
{
  "course_id": "spring-ai",
  "title": "Tích hợp AI với Spring",
  "category": "ai",
  "status": "PUBLISHED",
  "updated_at": "2026-11-29T09:30:00+07:00"
}

PUT /lab_courses_v1/_doc/3?refresh=wait_for
{
  "course_id": "draft-course",
  "title": "Khóa học đang soạn",
  "category": "programming",
  "status": "DRAFT",
  "updated_at": "2026-11-29T10:00:00+07:00"
}
```

Create a dedicated user or API key on the source with `monitor` and `read` privileges on `lab_courses_v1`. The source endpoint must have valid TLS and be reachable from destination nodes.

### Step 2 — On Destination: Configure Allowlist and TLS

On self-managed Elastic Stack, configure `elasticsearch.yml` on the destination cluster:

```yaml
reindex.remote.whitelist:
  - "source-es.lab.example:9200"
```

If using a private CA, configure `reindex.ssl.certificate_authorities` and required TLS settings on the destination cluster; place passwords/passphrases into the Elasticsearch keystore. Apply static settings using the appropriate restart workflow. This step is performed by the destination cluster administrator.

On Elastic Cloud/Serverless, follow the remote endpoint rules for your deployment type rather than editing `elasticsearch.yml` per the self-managed example.

### Step 3 — Create the Destination Index

Run in **Kibana Dev Tools on the destination cluster**:

```http
PUT /lab_courses_v2
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "course_id": {"type": "keyword"},
      "title": {"type": "text"},
      "category": {"type": "keyword"},
      "status": {"type": "keyword"},
      "updated_at": {"type": "date"}
    }
  }
}
```

`number_of_replicas: 0` merely keeps a single-node lab from turning `yellow` due to unassigned replicas; never use this by default for fault-tolerant production indices. The destination must be created by a principal with index administration privileges.

### Step 4 — Run Filtered Remote Reindex

Run on the **destination cluster**:

```http
POST /_reindex?wait_for_completion=true
{
  "source": {
    "remote": {
      "host": "https://source-es.lab.example:9243",
      "username": "<REMOTE_READ_USER>",
      "password": "<SECRET>"
    },
    "index": "lab_courses_v1",
    "query": {
      "term": {
        "status": "PUBLISHED"
      }
    },
    "size": 100
  },
  "dest": {
    "index": "lab_courses_v2",
    "op_type": "create"
  }
}
```

If your lab source uses a different URL/port, update it accordingly; with Basic authentication, **HTTPS is mandatory**. If using an API key, pass the appropriate `Authorization` header. Expected outcome: the two documents `java-core` and `spring-ai` are created on the destination, while `draft-course` is excluded by the query.

### Step 5 — Reconcile Results on Destination

```http
GET /lab_courses_v2/_count

GET /lab_courses_v2/_search
{
  "query": {
    "match_all": {}
  },
  "sort": [
    {"course_id": "asc"}
  ]
}

GET /lab_courses_v2/_mapping
GET /_cluster/health/lab_courses_v2
```

Expect `_count` equal to 2, both documents with `status=PUBLISHED`, exact mapping as created, and index health matching your lab node/replica setup. Also inspect each document's ID and `_source`.

### Step 6 — Trigger an Intentional Conflict

Pre-create a document with the same `_id` on the destination:

```http
PUT /lab_courses_v2/_doc/1?refresh=wait_for
{
  "course_id": "existing-course",
  "title": "Dữ liệu có sẵn tại đích",
  "category": "test",
  "status": "DRAFT",
  "updated_at": "2026-11-29T11:00:00Z"
}
```

Re-run a small request with `op_type: create` targeting document ID 1. Elasticsearch hits a version conflict because the ID already exists. With `conflicts: proceed`, the task continues to other documents and counts the conflict; document ID 1 **is not merged**. Without `op_type: create`, the default `index` mode can overwrite the existing document.

This lab highlights why knowing whether the destination already holds data before reindexing is essential.

### Step 7 — Clean Up Lab Data

Run only on the two test clusters you administer:

```http
DELETE /lab_courses_v1
```

```http
DELETE /lab_courses_v2
```

Double-check the cluster endpoint before deleting. These commands delete the indices and all documents inside them.

## 15. Pre-Cutover Checklist

### Source and Destination

- [ ] Verified exact source/destination clusters, versions, indices/aliases/data streams, and compatibility direction.
- [ ] Confirmed `_source` is enabled for documents to be copied.
- [ ] Explicitly created destination mappings, settings, templates, pipelines, aliases, and lifecycle policies.
- [ ] Confirmed destination has sufficient disk, shard capacity, CPU, heap, and replica allocation.
- [ ] Decided handling for ID collisions, routing, external versions, and conflicts.

### Network and Security

- [ ] Destination nodes reach source HTTP(S) through networking, DNS, and firewalls.
- [ ] Remote host/port placed in a narrow allowlist configured on required coordinating nodes.
- [ ] Full TLS certificate/CA/hostname verification enabled; `verification_mode: none` not used.
- [ ] Remote user granted only required `monitor` and `read` privileges on source.
- [ ] Caller granted destination `write` (and index creation privileges if required).
- [ ] API keys/passwords stored in an appropriate secret store or keystore, never committed or logged.
- [ ] Plan in place to rotate/revoke credentials post-migration.

### Execution and Verification

- [ ] Tested on a small subset and verified queries, mappings, and pipelines.
- [ ] Sized batches based on document size and remote buffer limits.
- [ ] Set throttling appropriate for production workload.
- [ ] Used async execution for long migrations and persisted the task ID.
- [ ] Checked `failures`, `version_conflicts`, `timed_out`, `created`, `updated`, and `noops`.
- [ ] Reconciled document counts using identical queries and verified samples/aggregations.
- [ ] Implemented catch-up for creates/updates/deletes arriving after snapshot.
- [ ] Defined cutover window, application endpoint switches, rollback plan, and source retention period.
- [ ] Verified search/aggregation outcomes and SLOs after switching.

## 16. Self-Check Questions

**Question 1.** Which cluster receives the remote reindex call, and which nodes open HTTP connections to the source?  
*Answer:* `POST /_reindex` is called on the **destination** cluster; the destination nodes coordinating reindex connect to the source.

**Question 2.** Why is opening the source port from an admin laptop insufficient?  
*Answer:* Remote connections originate from the **destination cluster's nodes/network**, not from a browser or laptop.

**Question 3.** On self-managed clusters, where is `reindex.remote.whitelist` configured, and does it support wildcards?  
*Answer:* Inside the destination's `elasticsearch.yml`; wildcards are supported, though production should restrict entries to explicit hosts and ports.

**Question 4.** What privileges does the remote source user need?  
*Answer:* The `monitor` cluster privilege and `read` index privilege on the source index, alias, or data stream.

**Question 5.** Does `_reindex` automatically copy mappings, settings, and aliases from the source?  
*Answer:* No. You must prepare the destination and related resources beforehand.

**Question 6.** Why must HTTPS be used with Basic authentication or API keys?  
*Answer:* So credentials and request payloads are encrypted in transit; plain HTTP risks leaking secrets.

**Question 7.** Does remote reindex support `slices: auto`?  
*Answer:* Neither manual nor automatic slicing is supported for remote sources. You can split work into non-overlapping query partitions if managed carefully.

**Question 8.** When the destination already has the same `_id`, what can default reindex do?  
*Answer:* With the default `op_type: index`, the destination document can be overwritten. `op_type: create` creates only missing IDs and reports a conflict if the ID exists.

**Question 9.** Does `conflicts: proceed` merge conflicting data?  
*Answer:* No. It lets the task continue and counts conflicts; conflicting documents are not merged.

**Question 10.** Why is an initial reindex insufficient for cluster migration while the source keeps taking writes?  
*Answer:* Reindex reads a snapshot; later writes and deletes are not transferred automatically. Catch-up/CDC or a write-freeze window is required.

**Question 11.** Can an alias be swapped atomically across two separate clusters?  
*Answer:* No. Aliases belong to a single cluster; moving an application between clusters requires switching its endpoint/connection separately.

**Question 12.** When should snapshot/restore be considered instead of remote reindex?  
*Answer:* When migrating compatible indices without per-document filtering or transforms, and when a shared repository and compatible versions are available.

## 17. Official References

1. [Reindex API — Elasticsearch 8.19](https://www.elastic.co/guide/en/elasticsearch/reference/8.19/docs-reindex.html).
2. [Reindex documents API — Current Elasticsearch](https://www.elastic.co/docs/api/elasticsearch/operation/operation-reindex).
3. [Reindex indices — examples, async tasks, conflicts, and operations](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/reindex-indices).
4. [Index management settings — `reindex.remote.whitelist`, blocklist, and TLS](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/index-management-settings).
5. [Security privileges — cluster and index privileges](https://www.elastic.co/docs/reference/elasticsearch/security-privileges).
6. [Elasticsearch secure settings and keystore](https://www.elastic.co/docs/deploy-manage/security/secure-settings).
7. [TLS/SSL settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/security-settings).
8. [Bulk API — batch write mechanics](https://www.elastic.co/docs/api/elasticsearch/operation/operation-bulk).
9. [Task management API — monitoring and canceling tasks](https://www.elastic.co/docs/api/elasticsearch/group/endpoint-tasks).
10. [Reindex rethrottle API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-reindex-rethrottle).
11. [Cross-cluster search](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/cross-cluster-search).
12. [Cross-cluster replication](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/cross-cluster-replication-settings).
13. [Snapshot and restore](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore).
14. [Elastic Cloud Serverless — deployment limits and behavior](https://www.elastic.co/docs/deploy-manage/deploy/elastic-cloud/serverless).

Setting names, privileges, and remote host restrictions can evolve across versions and deployment models. For real migrations, verify the Reindex API, Index Management Settings, and Security Privileges docs for the exact source and destination versions.

## 18. Cleaning Up Lab Data

Once verification is complete, delete only the lab indices on the appropriate test clusters:

```http
DELETE /lab_courses_v1
```

```http
DELETE /lab_courses_v2
```

These commands delete the indices and all contained documents. Never run them in production or on shared resources.
