# Cross-Cluster Search and Remote Cluster Configuration

Cross-cluster search (CCS) enables one Elasticsearch cluster to query data stored on other clusters without copying entire indices locally. The cluster sending the query is called the **local cluster**; the cluster holding the queried data is the **remote cluster**. The local cluster opens a connection to the remote cluster, identifies it with an alias, sends the query to eligible shards, and aggregates results to return to the client.

CCS is useful when an organization separates data by region, environment, or business unit while still needing a unified query point. For example, an analytics cluster can search logs from production clusters across multiple regions while data remains managed at each source cluster. For safe deployment, you must configure remote cluster connections, network transport, TLS, cross-cluster API key permissions, unavailable remote cluster handling, and partial search result monitoring.

## 1. Cross-cluster search architecture

In CCS, the client sends a request to the local cluster. The local cluster parses index names containing a remote alias, dispatches the corresponding query portion to the remote cluster, receives results, and merges them with local data or other remote clusters.

```mermaid
flowchart TD
    C[Search client / Dashboard] --> L[Local Elasticsearch cluster]
    L -->|local index query| LD[Local data shards]
    L -->|remote alias:index query| R1[Remote cluster A]
    L -->|remote alias:index query| R2[Remote cluster B]
    R1 --> A[Remote data shards]
    R2 --> B[Remote data shards]
    LD --> M[Local coordinating node reduce]
    A --> M
    B --> M
    M --> C
```

The local cluster acts as coordinator and returns the response. Documents stay on the remote cluster; CCS does not create index copies and does not replace backup or replication. Consequently, when a remote cluster loses connectivity, the local cluster cannot query the data stored there on its own.

Key components:

| Component | Role |
|---|---|
| Local cluster | Receives requests, resolves remote aliases, coordinates queries, and aggregates results |
| Remote cluster | Stores indices/data streams and executes its portion of the query on its shards |
| Remote cluster alias | Logical name used in the `alias:index-pattern` expression |
| Remote cluster client node | Node with the `remote_cluster_client` role that participates in maintaining remote connections |
| Transport connection | Node-to-node channel used for remote cluster communication; typically uses the transport port, default `9300` |

Do not confuse the transport connection with the HTTP endpoint applications use to call the Search API. Clients normally send HTTP to the local cluster (default port `9200`); the local cluster uses the transport protocol to communicate with the remote cluster.

## 2. Prerequisites and required roles

Before configuring CCS, verify the following prerequisites:

- Both clusters can communicate over the transport network and firewalls allow the necessary connections.
- Cluster names and node identities are configured properly; the remote alias is a unique logical name within the local cluster.
- The local cluster has nodes carrying the `remote_cluster_client` role to establish remote connections.
- Transport TLS and authentication between the two clusters are configured per the Elasticsearch version's security model.
- Local and remote versions fall within the Cross-cluster search compatibility matrix. Typically, the local cluster must be at the same version or newer than the remote cluster; check the specific version matrix before upgrading or connecting across major versions.
- Users or API keys used for CCS only have read permissions on the exact indices/data streams being queried.

Check node roles:

```http
GET _cat/nodes?v&h=name,ip,node.role,master
GET _nodes?filter_path=nodes.*.name,nodes.*.roles
```

If using a coordinating-only node as a dedicated search gateway, that node also needs the `remote_cluster_client` role to initiate remote connections. Example configuration for a coordinating node with the remote cluster client role:

```yaml
node.name: es-search-coord-01
node.roles: [ remote_cluster_client ]
```

This node still performs the default coordinating role, without storing data shards or holding the master role. If the node needs additional roles, list all required roles in the same list. In smaller clusters, you can assign `remote_cluster_client` to existing nodes rather than creating a dedicated pool.

If a load balancer can route CCS requests across multiple coordinating nodes, ensure every node capable of receiving these requests has `remote_cluster_client`, or route CCS traffic separately to a pool configured with that role. If only some nodes hold the role, requests landing on nodes without the proper role may fail to use remote connections as expected.

## 3. Choosing connection mode: sniff or proxy

Elasticsearch supports two common remote cluster connection modes:

| Mode | How it works | Network requirements | Suitable use cases |
|---|---|---|---|
| `sniff` | Uses seed nodes to discover remote cluster nodes, then connects directly to eligible nodes | Local remote-cluster client nodes must be able to reach transport endpoints of discovered remote nodes | Flat internal networks between nodes without complex NAT or firewalls |
| `proxy` | Routes connections through a dedicated transport proxy to the remote cluster | Local cluster only needs access to the proxy endpoint; the proxy must support Elasticsearch's remote cluster protocol | Partitioned networks, NAT, Kubernetes, or environments unable to connect directly to every remote node |

`sniff` is the default mode in standard configurations. `proxy` is not an ordinary HTTP reverse proxy; the proxy must be designed to forward Elasticsearch's remote cluster transport protocol.

### Sniff mode

In sniff mode, `seeds` is a list of transport addresses for a few remote nodes used to initiate cluster discovery. After connecting, the local cluster can obtain the list of eligible nodes and open required connections. Therefore, opening firewall rules only to one seed node is insufficient if discovered nodes are unreachable from the local cluster.

Example seed endpoints:

```text
remote-es-01.example.internal:9300
remote-es-02.example.internal:9300
```

Do not use HTTP addresses like `https://...:9200` as seeds. These are transport addresses, not REST API endpoints.

### Proxy mode

Proxy mode uses a transport proxy address:

```text
ccs-proxy.example.internal:9400
```

The proxy must forward connections to the remote cluster according to Elasticsearch's protocol and requirements. Verify proxy version, routing capability to remote nodes, TLS, and timeouts. An HTTP load balancer that only forwards REST requests will not meet this requirement.

## 4. Configuring a remote cluster via Cluster Settings API

Remote clusters can be configured dynamically using the Cluster Settings API. This is convenient when adding, modifying, or removing connections without editing configuration files and restarting nodes.

Example adding remote cluster `logs_eu` in sniff mode:

```http
PUT _cluster/settings
{
  "persistent": {
    "cluster.remote.logs_eu.seeds": [
      "es-eu-remote-01.internal:9300",
      "es-eu-remote-02.internal:9300"
    ],
    "cluster.remote.logs_eu.skip_unavailable": false
  }
}
```

`logs_eu` is the alias defined by the local cluster. This alias appears in index names when searching, such as `logs_eu:logs-*`. Use clear, stable names that do not collide with other remote cluster aliases.

If you need to explicitly declare sniff mode:

```http
PUT _cluster/settings
{
  "persistent": {
    "cluster.remote.logs_eu.mode": "sniff",
    "cluster.remote.logs_eu.seeds": [
      "es-eu-remote-01.internal:9300"
    ]
  }
}
```

For proxy mode:

```http
PUT _cluster/settings
{
  "persistent": {
    "cluster.remote.archive.mode": "proxy",
    "cluster.remote.archive.proxy_address": "ccs-proxy.internal:9400",
    "cluster.remote.archive.skip_unavailable": true
  }
}
```

Do not configure `seeds` and `proxy_address` as two concurrent connection sources for the same alias. Choose one mode suited to your network topology and keep settings consistent.

### Persistent and transient settings

`persistent` settings are stored in the cluster state and survive cluster restarts. `transient` settings are temporary and can be lost on cluster restart or overwritten by other configuration changes. For production remote cluster configurations, generally use `persistent` to avoid losing connections after restarts.

View current settings:

```http
GET _cluster/settings?include_defaults=true&flat_settings=true
```

Remove a remote cluster from configuration by setting the corresponding settings to `null`:

```http
PUT _cluster/settings
{
  "persistent": {
    "cluster.remote.logs_eu.seeds": null,
    "cluster.remote.logs_eu.mode": null,
    "cluster.remote.logs_eu.skip_unavailable": null
  }
}
```

If the alias uses proxy mode, unset `cluster.remote.<alias>.proxy_address` instead of `seeds`. Before removing a configuration, confirm that no dashboards, query templates, or applications still depend on that alias.

## 5. Securing remote connections with cross-cluster API keys

When security is enabled, the remote cluster must authenticate the local cluster before allowing queries. With the cross-cluster API key model supported in modern Elasticsearch versions, the API key is created on the **remote cluster** and stored as a secure setting on the local cluster.

### Step 1: Create the API key on the remote cluster

On the remote cluster, create a cross-cluster API key with search privileges scoped to the indices to share:

```http
POST _security/cross_cluster/api_key
{
  "name": "ccs-from-analytics",
  "access": {
    "search": [
      {
        "names": ["logs-*", "metrics-*"]
      }
    ]
  }
}
```

The response returns API key details, including the `encoded` value. This is the credential the local cluster uses for the remote connection. Store that value immediately in a secret manager or secure deployment process; never write it to Git, tickets, or logs.

Permissions in the API key must be restricted to the necessary index patterns and actions. Never use superuser credentials or overly broad API keys for read-only CCS.

### Step 2: Store the credential in the local Elasticsearch keystore

On local nodes with the `remote_cluster_client` role, add the secure setting keyed by alias:

```bash
bin/elasticsearch-keystore add cluster.remote.logs_eu.credentials
```

When prompted by the CLI, enter the `encoded` value received from the remote cluster. This secure setting is node-local data; do not assume Elasticsearch automatically syncs keystore files to other nodes. Use automation to distribute credentials to every node capable of establishing remote connections.

After updating the keystore, reload secure settings if the version and setting support it:

```http
POST _nodes/reload_secure_settings
```

If the keystore is password-protected, supply the password via your environment's secure mechanism. Inspect each node's response to confirm a successful reload.

### Step 3: Verify TLS and access permissions

Transport connections must be protected by TLS and authenticated according to both clusters' security configurations. Configure proper CA trust, ensure certificate SANs match the hostnames/IPs used in connections, and align certificate lifetimes. Never disable certificate verification to work around handshake errors.

Cross-cluster API keys restrict data access privileges; TLS protects the transport channel and authenticates endpoints. These two layers complement each other rather than replacing one another.

If you are using the older certificate-based remote cluster security model, follow that version's documentation and plan an upgrade to the cross-cluster API key model when appropriate. Do not mix configurations from both models without clearly verifying which security mode the cluster uses.

## 6. Verifying remote cluster connections

After configuration, use the remote info API to inspect connection status:

```http
GET _remote/info
```

The response provides per-alias details, typically including:

| Field | Meaning |
|---|---|
| `connected` | Whether the local cluster has established the remote connection |
| `mode` | `sniff` or `proxy` mode |
| `seeds` | List of seed nodes if using sniff mode |
| `proxy_address` | Proxy address if using proxy mode |
| `num_nodes_connected` | Number of connected remote nodes |
| `skip_unavailable` | Behavior when the remote cluster is unavailable |

Specific fields may vary by version and mode. If `connected` is `false`, check networking, transport TLS, remote cluster availability, the API key, and node roles before running business queries.

Also inspect cluster settings and node roles:

```http
GET _cluster/settings?include_defaults=true&flat_settings=true
GET _cat/nodes?v&h=name,ip,node.role,master
```

A `connected: true` status only proves the remote connection was active at the time of inspection. It does not prove every index is authorized, mappings are compatible, or queries will return complete data.

## 7. Querying data from remote clusters

Once the remote alias is configured, use the `cluster_alias:index_pattern` syntax in the Search API.

Example searching logs on remote cluster `logs_eu`:

```http
GET logs_eu:logs-*/_search
{
  "query": {
    "range": {
      "@timestamp": {
        "gte": "now-24h"
      }
    }
  },
  "sort": [
    { "@timestamp": "desc" }
  ],
  "size": 20
}
```

You can query local and remote indices in the same request:

```http
GET orders-local,logs_eu:logs-*,logs_us:logs-*/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "environment": "production" } },
        { "range": { "@timestamp": { "gte": "now-1d" } } }
      ]
    }
  }
}
```

You can search across all configured remote clusters using a wildcard alias where appropriate:

```http
GET *:logs-*/_search
{
  "query": {
    "match": {
      "message": "connection timeout"
    }
  }
}
```

Wildcard remote aliases can expand query scope to many clusters. Restrict index patterns and API key permissions to avoid unintended queries or generating heavy load across many clusters at once.

### Minimize round trips

The Search API provides the `ccs_minimize_roundtrips` parameter to adjust how the local cluster communicates with remote clusters:

```http
GET logs_eu:logs-*/_search?ccs_minimize_roundtrips=true
{
  "query": {
    "match_all": {}
  }
}
```

When enabled, the remote cluster can perform additional processing/fetching remotely to reduce network round trips. When disabled, the local cluster executes a more multi-phase process. Defaults and specific trade-offs depend on version; benchmark with realistic queries, shard counts, result sizes, and cross-region latency.

## 8. Handling unavailable remote clusters

The `cluster.remote.<alias>.skip_unavailable` setting determines how the local cluster behaves when a remote cluster is unreachable:

| Value | Behavior | When appropriate |
|---|---|---|
| `false` | Search request fails if the required remote cluster is unavailable | Remote data is mandatory; partial results are unacceptable |
| `true` | Skips the unavailable remote cluster and continues returning results from reachable sources | Multi-region aggregate dashboards where partial results are acceptable |

The typical default value is `false`. Configuration should reflect business requirements rather than merely aiming to keep requests succeeding.

Example enabling skip for an optional remote cluster:

```http
PUT _cluster/settings
{
  "persistent": {
    "cluster.remote.logs_eu.skip_unavailable": true
  }
}
```

When using `skip_unavailable: true`, clients must recognize that results may be incomplete. The search response includes a `_clusters` section describing total clusters, and how many succeeded, were skipped, failed, or returned partial results. Applications should inspect these fields alongside `timed_out` and `_shards.failed` before presenting results as complete data.

Example structure of the `_clusters` section:

```json
{
  "_clusters": {
    "total": 3,
    "successful": 2,
    "skipped": 1,
    "failed": 0
  }
}
```

This is an illustrative response. Exact field names and numbers depend on the query scenario and version. If the business requires complete data from all regions, do not ignore `skipped` warnings.

## 9. Mappings, field capabilities, and aggregated results

CCS can query multiple indices across multiple clusters in a single request. If the same field has different mappings across clusters, queries or aggregations can return inconsistent results or fail.

For instance, `@timestamp` should consistently use `date` or `date_nanos` by design; `status` should consistently be `keyword`; numeric fields used for aggregations need consistent data types. If one cluster defines `customer_id` as `keyword` while another defines it as `long`, term queries or aggregations on that field can error out or yield hard-to-interpret results.

Check field capabilities across local/remote indices:

```http
GET logs_eu:logs-*,logs_us:logs-*/_field_caps?fields=@timestamp,status,customer_id
```

The Field Capabilities API shows field types and search/aggregation support across the selected indices. Use this output to detect mapping conflicts before building shared dashboards or query templates.

Guiding principles:

- Standardize mapping templates and ingest pipelines across clusters.
- Keep data types, analyzers, normalizers, and field names consistent.
- Use `keyword` fields for filters/terms aggregations and numeric fields for arithmetic operations.
- Verify timezones, timestamp precision, and data normalization before comparing cross-region results.
- Avoid assuming identical field names always carry identical semantics across every cluster.

## 10. How does CCS differ from Cross-cluster replication?

CCS and Cross-cluster replication (CCR) both involve multiple clusters but serve different goals:

| Criterion | Cross-cluster search (CCS) | Cross-cluster replication (CCR) |
|---|---|---|
| Purpose | Query data at source clusters | Replicate data from a leader index to a follower index |
| Data location | Data remains on the remote cluster | A copy of data exists on the follower cluster |
| Usage | Search request with `alias:index` | Read from the follower index after replication |
| Connectivity dependency | Requires remote cluster connection at query time | Requires replication connection to sync data |
| Suitable scenarios | Cross-region search, aggregate dashboards | Local reads, disaster recovery, or data distribution |

If dashboards need to query the latest data directly across multiple regions and can tolerate network dependency, CCS fits well. If applications must read data locally even when the remote cluster temporarily disconnects, CCR may be more suitable because data has already been replicated beforehand. CCR introduces replication lag and its own operational requirements; it is not an instant cache.

## 11. Monitoring and troubleshooting CCS

When remote queries fail or run slowly, investigate layer by layer:

1. **Remote connection:** call `GET _remote/info`, verify alias `connected` status, mode, and connected node count.
2. **Node roles:** verify local nodes have the `remote_cluster_client` role and can reach remote endpoints.
3. **Network:** check DNS, routing, firewalls, NAT, transport ports, and proxies if using proxy mode.
4. **TLS:** verify CA trust, certificate validity, SAN/hostname matching, and transport TLS configurations on both clusters.
5. **Authentication/authorization:** check the cross-cluster API key, expiration, and search permissions on index patterns; verify keystores on all relevant nodes.
6. **Indices and mappings:** confirm indices/data streams exist, are open, and have compatible field capabilities.
7. **Remote workload:** check shard availability, search thread pools, CPU, heap, and search latency on the remote cluster.
8. **Partial responses:** inspect `_clusters`, `timed_out`, `_shards.failed`, and `skip_unavailable` to identify what data was omitted.

Diagnostic APIs:

```http
GET _remote/info
GET _cluster/settings?include_defaults=true&flat_settings=true
GET _cat/nodes?v&h=name,ip,node.role,master
GET _cluster/health?pretty
GET logs_eu:logs-*/_field_caps?fields=@timestamp,status
```

If `connected` is false, resolve connectivity before investigating Query DSL. If the connection works but searches return authorization errors, inspect the API key and index privileges. If requests return partial results, do not look only at hit counts; identify which remote cluster or shard failed to respond.

### Common errors

| Symptom | Common cause | Resolution |
|---|---|---|
| Remote alias missing from `_remote/info` | Cluster setting was not saved or alias is misspelled | Check persistent settings and alias name |
| `connected: false` | Transport network, TLS, API key, or node role issue | Check each connection layer and reload secure settings |
| Sniff mode connects to seed then fails | Discovered remote nodes are unreachable | Open network paths to remote transport endpoints or switch to proxy mode as appropriate |
| Proxy mode times out | Proxy lacks transport protocol support or misroutes | Check transport proxy, backends, and timeouts |
| Search returns `security_exception` | API key lacks privileges or credentials are not loaded | Check cross-cluster API key and keystores on remote client nodes |
| Search returns missing clusters | `skip_unavailable` is enabled and a remote cluster was skipped | Inspect `_clusters`, remote info, and decide business policy on partial results |
| Field/aggregation conflicts | Mappings differ across clusters | Check `_field_caps`, standardize mappings and data |
| Slow queries despite stable connection | Slow remote shards, wide query fan-out, or high network latency | Narrow index patterns, optimize queries, and measure per-cluster latency |

## 12. Production deployment checklist

- [ ] Identify local cluster, remote clusters, aliases, and shared index patterns.
- [ ] Confirm Elasticsearch versions fall within the CCS compatibility matrix.
- [ ] Assign the `remote_cluster_client` role to nodes maintaining remote connections.
- [ ] Choose sniff or proxy mode based on topology and firewalls.
- [ ] Open transport network access to the proper scope; do not substitute HTTP ports for transport.
- [ ] Configure TLS, CA trust, and certificate hostname validation.
- [ ] Create cross-cluster API keys on remote clusters with least-privilege search rights.
- [ ] Distribute the `cluster.remote.<alias>.credentials` secure setting to all relevant nodes.
- [ ] Configure `skip_unavailable` based on full-data vs. partial-result requirements.
- [ ] Verify `_remote/info` and test searching a representative index.
- [ ] Inspect `_clusters`, `_shards.failed`, `timed_out`, and field capabilities.
- [ ] Monitor connections, network latency, remote search load, and API key rotation.
- [ ] Maintain runbooks for remote outages and plans for credential/certificate rotation.

Cross-cluster search establishes a unified query layer across multiple clusters while data remains managed where it originates. Stable remote connections, transport TLS, least-privilege API keys, consistent mappings, and clear handling of partial results are the prerequisites for reliable CCS operation in production.
