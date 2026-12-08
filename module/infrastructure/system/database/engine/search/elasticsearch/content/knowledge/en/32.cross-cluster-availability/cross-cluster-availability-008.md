# Security, Version, and License Constraints When Linking Clusters

Linking multiple Elasticsearch clusters enables searching data across regions, distributing read loads, and maintaining disaster recovery data copies. However, a remote cluster connection operates reliably only when clusters simultaneously satisfy requirements for security, version compatibility, subscription tier, and access permissions. Open network connectivity alone is not enough to conclude two clusters can use Cross-Cluster Search (CCS) or Cross-Cluster Replication (CCR).

This lesson focuses on the constraints to verify before connecting clusters: authentication models between both ends, TLS and the remote cluster interface, cross-cluster API keys, user privileges, differing version matrices between CCS and CCR, subscription requirements, deployment-type limitations, and security data not replicated by CCR.

## 1. Distinguishing CCS, CCR, and remote clusters

A **remote cluster** is a cluster to which another Elasticsearch cluster connects to perform cross-cluster operations. The cluster initiating connections and sending requests is called the *local cluster*; the cluster receiving requests is the *remote cluster*. A remote cluster can serve CCS, CCR, or both, depending on version, license, privileges, and deployment type.

| Capability | Cross-Cluster Search (CCS) | Cross-Cluster Replication (CCR) |
|---|---|---|
| Purpose | Search indices across local and remote clusters in one request | Replicate data from a leader index to a follower index |
| Data direction | Query results travel from remote back to coordinating node | Follower actively pulls changes from leader over remote connection |
| Data writes | Does not write data to remote indices | Writes go to leader; follower is a read-only copy while following |
| Use cases | Multi-region log search, centralized reporting, federated queries | Disaster recovery, data locality, offloading reads from ingest cluster |
| Key prerequisites | Remote connection, search privileges, compatible versions and subscription | Remote connection, replication privileges, compatible versions, subscription, and eligible indices |

A cluster can use CCS without CCR. Conversely, configuring CCR does not automatically create unified querying across clusters. Both use remote cluster connections, yet have different permissions, goals, and data boundaries.

```mermaid
flowchart TB
    subgraph CCS[Cross-Cluster Search]
        App[Application / Kibana] --> Local[Local coordinating cluster]
        Local --> RemoteA[Remote cluster A]
        Local --> RemoteB[Remote cluster B]
        RemoteA --> Results[Shard results]
        RemoteB --> Results
        Results --> Local
        Local --> App
    end
    subgraph CCR[Cross-Cluster Replication]
        Writer[Write application] --> Leader[Leader index on source cluster]
        Leader -. Pull changes .-> Follower[Follower index on target cluster]
        Reader[Read application / DR] --> Follower
    end
```

## 2. Layers that must be compatible

Before establishing a remote connection, check the following layers:

1. **Elasticsearch version:** determines remote protocols, APIs, security models, and CCS/CCR compatibility.
2. **Security model:** API key authentication or TLS certificate authentication. The older model is deprecated and carries broader trust scope.
3. **TLS and networking:** remote cluster interface, certificate authority, DNS, firewalls, proxies, and node roles.
4. **Subscription:** CCS/CCR features and security models require appropriate tiers; clusters participating in cross-cluster operations must hold compatible subscription levels.
5. **Authorization:** cross-cluster API keys cap maximum access on the remote side; local roles govern which users can access that slice of data.
6. **Deployment type:** Serverless uses Cross-Project Search (CPS) instead of remote cluster connections; CCR is not yet supported on Serverless.

A connection failure can originate at any layer. For instance, a successful TLS handshake does not prove the API key holds sufficient privileges; a valid API key also cannot make an incompatible version pair compatible.

## 3. Two inter-cluster security models

Elasticsearch offers two remote cluster authentication models. For new deployments, use **API key authentication**. The older TLS certificate-based model was deprecated starting in Elastic Stack 9.0.0.

### 3.1. API key authentication

The local cluster authenticates to the remote cluster using a **cross-cluster API key** created by an administrator on the remote cluster. The local cluster sends the key on cross-cluster requests; the remote cluster validates the key and grants only permissions declared within the key's `access` scope.

This model enforces two-layer authorization:

- The remote cluster caps the maximum indices and actions the local cluster can perform via the cross-cluster API key.
- The local cluster further restricts specific users via roles holding remote privileges.

A user's effective permissions are the intersection of their local role and the cross-cluster API key's permissions. Even a local superuser cannot escalate privileges beyond the remote API key's scope. This allows remote administrators to strictly control what data leaves their cluster.

A cross-cluster API key is not an ordinary REST API key. It has type `cross_cluster` and cannot authenticate directly against REST endpoints. Key permissions are defined explicitly by the `access` field rather than automatically inheriting all privileges of the user who created it.

### 3.2. TLS certificate authentication

The legacy model uses mutual TLS on the transport interface. Clusters must trust each other via CA/certificates. Users are authenticated locally; user role names are forwarded to the remote cluster, which evaluates identically named roles defined in its own configuration.

This model carries operational risks and overhead:

- Requires maintaining mutual trust and certificates on relevant nodes across all clusters.
- Requires creating identically named roles on both local and remote clusters, even if each side defines permissions differently.
- A local superuser may gain broad read access on the remote cluster via role forwarding; this model fits only clusters within the same security domain.
- Certificate-based remote cluster authentication was deprecated in Elastic Stack 9.0.0. Plan a migration to API key authentication.

Never mix permission setups from both authentication models. When using API keys, create remote privileges locally and cross-cluster API keys remotely. When using certificate-based authentication, role names must align consistently on both sides.

### 3.3. Quick comparison

| Criterion | API key-based | TLS certificate-based |
|---|---|---|
| Status | Recommended | Deprecated as of 9.0.0 |
| Minimum version | Elastic Stack 8.14 on both clusters | Depends on version's CCS/CCR compatibility matrix |
| Connection channel | Remote cluster interface, default port 9443 | Transport interface, typically transport port 9300 |
| TLS trust | Local trusts remote's CA; mutual TLS not required | Mutual TLS and bidirectional trust |
| Authorization | Cross-cluster API key caps max permissions; local roles narrow further | Forwards role names from local; remote requires identically named roles |
| Trust boundary | Granular authorization per index and operation | Better suited for clusters in the same security domain |
| Credential operations | Store encoded key in local Elasticsearch keystore | Manage CAs, certificates, trust, and roles on both clusters |

## 4. TLS, remote cluster interface, and connection modes

### 4.1. Remote cluster interface

The API key-based model uses a dedicated remote cluster interface, defaulting to port `9443`. The remote cluster must expose and secure this interface; the local cluster must trust the CA signing the remote server's certificate. TLS verifies server identity and encrypts traffic in transit. Mutual TLS is optional in the API key-based model; strong identity verification can be added where supported by version.

On self-managed remote clusters, enable the remote cluster server on eligible nodes and configure bind/publish addresses and TLS certificates for the interface. On Elastic Cloud Hosted, the remote cluster server is enabled by default using public certificates provided by the platform proxy, eliminating several manual CA setup steps.

Every local node capable of executing cross-cluster communication must be able to validate the remote certificate and reach the endpoint. Opening ports only for a single coordinating node is insufficient if other nodes can be selected to execute cross-cluster requests.

### 4.2. Sniff mode and proxy mode

The two connection modes operate independently of the security model:

- **Sniff mode:** the local cluster connects to seed nodes and discovers remote gateway/coordinating nodes. Network policies must allow local nodes to reach the addresses advertised by the remote cluster.
- **Proxy mode:** the local cluster connects to a single `proxy_address`; the proxy must route to remote gateway/coordinating nodes. This suits environments allowing only a single endpoint through firewalls or load balancers.

In both modes, local coordinating nodes need the `remote_cluster_client` node role. For sniff mode, check remote nodes' publish addresses and DNS. For proxy mode, check proxy routing, health checks, idle connection timeouts, and support for long-lived TCP connections.

### 4.3. Configuring remote cluster options

Example configuring alias `remote_prod` via sniff mode on the local cluster:

```http
PUT _cluster/settings
{
  "persistent": {
    "cluster.remote.remote_prod.mode": "sniff",
    "cluster.remote.remote_prod.seeds": [
      "remote-gateway-1.example.net:9443",
      "remote-gateway-2.example.net:9443"
    ],
    "cluster.remote.remote_prod.skip_unavailable": false
  }
}
```

For proxy mode, replace `mode` and `seeds` with `mode: "proxy"` and `proxy_address` pointing to the provided proxy endpoint. The alias name is the identifier used in `remote_indices` roles and CCS query expressions.

Set `skip_unavailable` explicitly. Starting in Elasticsearch 8.15, the default switched from `false` to `true`. If `true`, queries can return HTTP 200 while skipping an unavailable or failing remote cluster; results may then be partial. For financial reports or queries requiring completeness, set `false` so requests fail when a required remote cluster is unreachable. For dashboards tolerating a missing optional log source, `true` may work, provided applications read `_clusters` in responses.

## 5. Creating cross-cluster API keys and assigning permissions

### 5.1. Creating the key on the remote cluster

A remote administrator creates the key using a user holding `manage_security`. User credentials or a supported authentication mechanism must be used; an ordinary API key cannot create a cross-cluster API key, even if it holds equivalent privileges.

Example key allowing search only on `logs-*` indices:

```http
POST _security/cross_cluster/api_key
{
  "name": "local-prod-search-logs",
  "expiration": "30d",
  "access": {
    "search": [
      {
        "names": [ "logs-*" ]
      }
    ]
  }
}
```

Example key allowing CCR only from `orders-*` leader indices:

```http
POST _security/cross_cluster/api_key
{
  "name": "dr-cluster-replicate-orders",
  "expiration": "30d",
  "access": {
    "replication": [
      {
        "names": [ "orders-*" ]
      }
    ]
  }
}
```

Both `search` and `replication` can be granted in the same `access` block if your architecture truly needs both. Create dedicated keys per purpose and restrict index patterns. Never grant `*` simply to avoid managing multiple keys.

Cross-cluster API keys do not expire by default unless an expiration is specified. Set expirations, track key IDs/owners, monitor expiry dates, and schedule rotation prior to expiration.

### 5.2. Storing the key in the local Elasticsearch keystore

The key creation response includes an `encoded` field. Store this value in the secure setting on every local node:

```shell
bin/elasticsearch-keystore add cluster.remote.remote_prod.credentials
```

The alias name in the secure setting must match the remote cluster alias. Never place encoded keys in `elasticsearch.yml`, cluster settings APIs, Git, shell scripts, logs, or source code. This secure setting is reloadable; after updating the keystore across nodes, use the Nodes reload secure settings API to load the new credentials. Ensure every node handling cross-cluster requests receives the same valid key.

Example reloading secure settings when the keystore is password-protected:

```http
POST _nodes/reload_secure_settings
{
  "secure_settings_password": "<keystore-password>"
}
```

Never record real passwords in shell history or documentation. Active connections may continue using old credentials; check remote connections once reload completes.

### 5.3. Local roles for CCS

The cross-cluster API key caps the maximum remote indices the local cluster can read. On the local cluster, create roles to grant access to specific users:

```http
POST _security/role/remote-logs-reader
{
  "cluster": [ "monitor" ],
  "remote_indices": [
    {
      "clusters": [ "remote_prod" ],
      "names": [ "logs-*" ],
      "privileges": [
        "read",
        "read_cross_cluster",
        "view_index_metadata"
      ]
    }
  ]
}
```

`monitor` locally helps async search and certain Kibana features like Discover/Dashboards. If calling synchronous `_search` directly without those features, `monitor` may be omitted. `view_index_metadata` supports operations needing index metadata. Effective remote permissions remain bounded by the cross-cluster API key on the remote cluster.

### 5.4. Local roles for CCR

For a local user to create a follower index from a remote leader index, the local role needs `manage_ccr` and `cross_cluster_replication` on allowed remote indices:

```http
POST _security/role/remote-orders-replicator
{
  "cluster": [ "manage_ccr" ],
  "remote_indices": [
    {
      "clusters": [ "remote_prod" ],
      "names": [ "orders-*" ],
      "privileges": [ "cross_cluster_replication" ]
    }
  ]
}
```

This user and role are created on the local cluster. The remote cross-cluster API key must hold `replication` access covering the target leader indices. There is no need to create the same user on the remote cluster under the API key model.

## 6. Strong identity verification

Starting in Elastic Stack 9.3, the API key-based model supports strong identity verification. A cross-cluster API key on the remote cluster can attach a `certificate_identity` pattern. The local cluster signs requests with a private key and presents its certificate identity; the remote cluster checks the API key, CA trust, subject Distinguished Name (DN), signature, and certificate validity.

Example creating a key restricted to a specific certificate identity:

```http
POST _security/cross_cluster/api_key
{
  "name": "local-prod-search-logs",
  "expiration": "30d",
  "access": {
    "search": [
      { "names": [ "logs-*" ] }
    ]
  },
  "certificate_identity": "CN=local-prod.example.net,O=Example Corp,C=VN"
}
```

The DN pattern supports regular expressions. Avoid overly broad patterns like `CN=.*` in production without a risk-assessed justification. Each remote alias can have its own signing configuration. Strong identity verification adds caller cluster identity checks without replacing TLS trust or API key permission scopes.

## 7. Version compatibility for CCS

CCS has its own compatibility matrix. According to current Elastic documentation:

- A local cluster can search a remote cluster running the immediately preceding minor version, the same version, or any newer minor within the same major version.
- A local cluster on the final minor of a major version can search minors of the next major version. For example, local 8.19 can search remote 9.x; local 8.18 is compatible only with remote 9.0 within the 9.x branch.
- Do not assume a local cluster on a newer major version can always search a remote cluster on an older major version. For example, local 9.0 does not support searching remote 8.17 or 7.17.
- Use only features present on all queried clusters. Queries invoking features unsupported on the remote cluster can exhibit undefined behavior.

Examples from current versions:

| Local cluster | Remote cluster | Result per CCS matrix |
|---|---|---|
| 8.19 | 8.18 or 8.19 | Supported |
| 8.19 | 9.0, 9.1, or newer 9.x minors | Supported |
| 8.18 | 9.0 | Supported |
| 8.18 | 9.1 and above | Not supported |
| 9.0 | 8.17 or 7.17 | Not supported |
| 9.3 | 9.2, 9.3, or newer minors in 9.x | Supported |

These are examples from the matrix at the time of writing, not a substitute for versioned documentation. During upgrades, check both local coordinating nodes and remote gateway nodes. If using EQL on versions older than 7.17.7 or 8.5.1, both clusters must run the exact same version per EQL's separate constraints.

## 8. Version compatibility for CCR

CCR follows different rules than CCS. In a unidirectional setup, the cluster hosting the follower index (local cluster) must run the same version as or newer than the cluster hosting the leader index (remote cluster), including patch versions.

Key rules in the current matrix:

- Within the same major version, minor versions are compatible per the CCR matrix.
- Local 8.x can follow remote 7.17 and above.
- Local 9.0 can follow remote 8.18 and above.
- Local 9.1 and above can follow remote 8.19 and above.
- Local patch version must equal or exceed the remote patch version. For instance, remote 9.4.3 requires local at least 9.4.3; local 9.4.1 does not qualify.

| Local follower | Minimum remote leader across major versions |
|---|---|
| 8.x | 7.17 |
| 9.0 | 8.18 |
| 9.1 and above | 8.19 |

Do not apply CCS rules to CCR. Before upgrading leader or follower, consult the CCR matrix and sequence upgrades properly. If upgrading both clusters, ensure the follower never drops below a compatible version during the transition.

## 9. Subscriptions and licenses

Cross-cluster operations depend on subscription tier. Elastic's current matrix distinguishes legacy CCS, advanced CCS, and CCR:

| Feature | Basic | Platinum | Enterprise |
|---|---|---|---|
| CCS with certificate-based security model, `_search` only | Yes | Yes | Yes |
| CCS with advanced API-key security model, including ES\|QL | No | No | Yes |
| CCR | No | Yes | Yes |

Conditions to remember:

- Cross-cluster API keys require an Enterprise license; the key creation/update APIs also require `manage_security`.
- CCR is listed under Platinum and Enterprise. However, if using the recommended API key authentication model, creating cross-cluster API keys still requires an Enterprise license. Therefore, do not infer from the CCR row alone that API-key-based CCR can run on Platinum.
- Clusters participating in cross-cluster operations must share the same subscription level. Never check only the local or remote cluster in isolation.
- Gold is a discontinued tier; Platinum is currently for existing customers per the public matrix. Tier names and entitlements may vary by contract or purchase date.
- For Elastic Cloud, verify the actual plan/subscription of every deployment. An organization-level trial or subscription does not automatically prove every deployment runs the same tier.

Legacy certificate-based CCS has feature limitations compared to advanced API-key-based CCS. Consequently, if you need ES|QL or newer cross-cluster capabilities, verify an Enterprise subscription and the API key model rather than assuming everything works because basic CCS `_search` runs on Basic.

## 10. Constraints by deployment type

| Deployment type | CCS | CCR | Notes |
|---|---|---|---|
| Self-managed | Yes | Yes | Manually configure remote interface, TLS, certificates, keystores, firewalls, and upgrades |
| ECK | Yes | Yes | Use Custom Resources, Secrets, and operator-managed certificates; check ECK/Elasticsearch compatibility |
| Elastic Cloud Enterprise (ECE) | Yes | Yes | Verify remote endpoints, network policies, subscriptions, and orchestrator configuration |
| Elastic Cloud Hosted (ECH) | Yes | Yes | Remote cluster server enabled by default on ECH; check proxies/private links and data transfer costs |
| Elastic Cloud Serverless | Uses Cross-Project Search (CPS) | Not yet supported | No remote cluster connections; CPS requires project linking within the same organization |

### 10.1. Cross-Project Search on Serverless

Serverless does not provide remote cluster connections. To query across multiple Serverless projects, use Cross-Project Search (CPS). CPS differs from CCS in syntax, default scope, and configuration:

- CPS requires linking projects in the Elastic Cloud UI; no transport remote interface configuration is needed.
- CPS links projects only within the same Elastic Cloud organization.
- CPS searches the origin project and linked projects by default scope; CCS typically searches only the local cluster unless a remote alias is specified.
- Use project aliases in CPS expressions instead of remote cluster aliases.
- CCR is currently noted as unavailable on Serverless; do not design DR replication using CCR between Serverless projects.

Do not apply `cluster.remote.*`, `remote_cluster_server`, or cross-cluster API key instructions to Serverless projects. Use CPS and the HA/DR mechanisms provided by the Serverless service.

## 11. Security data not replicated by CCR

CCR focuses on user-generated indices. It does not replicate full cluster configuration or system data. The following components must be managed separately:

- System indices and system data streams.
- Machine learning jobs.
- Index templates.
- ILM and SLM policies.
- User permissions, roles, and role mappings.
- Snapshot repository settings.
- Cluster settings.
- Searchable snapshot data.

This is especially critical for disaster recovery. When a follower cluster is promoted to serve applications, you cannot assume users, roles, API keys, SSO realms, role mappings, audit settings, ILM, or repository configurations were synced from the leader. Deploy security configurations independently on every cluster and use snapshots to protect Security feature states when needed.

A failover runbook should verify identities and permissions on the DR cluster, application endpoints, network policies, aliases, templates, lifecycle policies, secrets, certificates, and integrations. Replicated index data is only part of service recovery.

## 12. Operating keys, certificates, and access permissions

### 12.1. Cross-cluster API key rotation

Cross-cluster API keys can carry expirations. Track key lifetimes and owners; never let one non-expiring key serve multiple environments.

- Create a new key with an equivalent or narrower `access` scope.
- Update the `cluster.remote.<alias>.credentials` secure setting across all local nodes.
- Reload secure settings and verify the remote connection.
- Confirm CCS/CCR works with the new key.
- After confirmation, invalidate the old key per key-management procedures.

Cross-cluster API keys have a dedicated update API: `PUT _security/cross_cluster/api_key/{id}`. Do not use the standard REST API key update API to modify `cross_cluster` keys. Expired or invalidated keys cannot be updated; create a new key instead.

### 12.2. Certificate and CA rotation

When the remote CA or server certificate changes, the local cluster must trust the new CA before the old certificate is retired. Under the API key model, this is unidirectional trust from local to the remote server certificate. Under the legacy certificate-based model, coordinate bidirectional trust and node certificates across all clusters.

Perform rotation in stages:

1. Issue the new CA/certificate and validate subject/SAN, lifetime, and key usage.
2. Update the trust bundle on local nodes.
3. Reload or restart as required by the setting in your running version.
4. Verify the remote connection and inspect TLS logs.
5. Only after all nodes use the new trust, revoke the old CA/certificate.

### 12.3. Least privilege

- Create separate cross-cluster API keys for CCS and CCR if the two workflows have different owners or retention needs.
- Restrict index patterns; avoid `*` on remote clusters.
- Separate local roles for log readers, CCR operators, and remote connection administrators.
- Never run applications or scheduled jobs as superuser.
- Periodically review API keys, expirations, key owners, remote privileges, and role assignments.
- Audit changes to remote connections, certificates, API keys, and roles where audit logging is supported by your deployment.

## 13. Monitoring and troubleshooting

### 13.1. Monitoring APIs

Check remote connection status:

```http
GET _remote/info
```

The response displays remote aliases, modes, connection addresses, and connection states. Cross-check DNS, firewalls, TLS, ports, and node roles if an alias is not connected.

For CCR, inspect replication stats:

```http
GET _ccr/stats
```

Additionally, inspect follower indices, auto-follow patterns, and active tasks using corresponding CCR APIs. Monitor replication lag, read/write exceptions, follower states, shard tasks, and checkpoint timestamps. Never consider a follower `active` status sufficient if checkpoints stop advancing.

### 13.2. Symptoms and causes

| Symptom | Possible cause | Verification method |
|---|---|---|
| Remote alias not connected | DNS, firewall, port, remote interface disabled, or proxy routing issue | `GET _remote/info`, test TCP to port 9443 or transport port per security model |
| TLS handshake/certificate error | Local does not trust remote CA, SAN/hostname mismatch, or expired certificate | Check CA bundle, server certificate, TLS logs, and expiration |
| `security_exception` on search | Cross-cluster API key lacks `search` access or local role lacks remote privileges | Check key scope, alias in role, index pattern, and `read`/`view_index_metadata` |
| API key creation rejected | Missing `manage_security`, incompatible license, or calling API with a regular API key | Check principal, license, and credential type calling the API |
| `remote_cluster` API key expired | Key expired, invalidated, or secure settings out of sync | Create new key, update keystore on all nodes, and reload secure settings |
| CCS returns HTTP 200 with missing data | `skip_unavailable: true`, remote cluster skipped, or partial shard failures | Check `_clusters` and `failures`, set `skip_unavailable` appropriately |
| CCS query errors on missing feature | Local/remote version mismatch or query uses API unsupported on remote | Check version matrix and features used in request |
| CCR fails to create follower | Missing `manage_ccr`, missing remote replication scope, wrong leader index, or incompatible version | Check local role, API key `replication`, leader index, and CCR version matrix |
| Rising CCR lag | Slow network, high leader load, under-provisioned follower, or task error | Inspect `_ccr/stats`, node stats, tasks, network, and follower exceptions |
| DR failover succeeds yet users cannot log in | CCR does not replicate users, role mappings, or Security feature state | Deploy security config independently or restore Security snapshot per runbook |

### 13.3. Troubleshooting sequence

1. Record local/remote aliases, versions, deployment types, subscriptions, and incident start time.
2. Run `GET _remote/info`; distinguish connectivity errors from authorization errors.
3. For connectivity errors, inspect remote interface, sniff/proxy mode, DNS, firewalls, ports, and TLS trust.
4. For authorization errors, inspect remote API key scope, local role, and calling principal.
5. For missing CCS results, inspect `_clusters`, `skip_unavailable`, and shard failures.
6. For CCR lag, inspect follower state, checkpoints, replication stats, networking, and both clusters' resources.
7. If versions or licenses changed, re-verify official CCS/CCR matrices and subscriptions across all clusters.
8. After remediation, verify with a test query/follower index and observe long enough to confirm connection stability.

## 14. Design example: CCS and CCR across two regions

Suppose a system has cluster `region_a` ingesting logs and cluster `region_b` serving users in another region. Requirements are to search logs across both regions and maintain a copy of the orders index in region B to recover if region A goes down.

**CCS for logs:** the `region_a` administrator creates a cross-cluster API key with `search` access scoped solely to `logs-*`. `region_b` stores the encoded key in its keystore and configures remote alias `region_a`. A role on `region_b` grants remote search only to the SRE team; this role grants no access to other indices on `region_a`.

**CCR for orders:** `region_a` is the leader, `region_b` is the follower. The remote API key on `region_a` grants only `replication` access for `orders-*`. Users on `region_b` hold `manage_ccr` and `cross_cluster_replication` for alias `region_a`. The follower is continuously monitored for checkpoints and replication lag.

**Disaster recovery:** the DR runbook deploys roles, users, API keys, SSO, templates, ILM, cluster settings, and application endpoints independently on `region_b`. CCR ensures only user-generated index data is replicated; it does not carry the full security configuration to region B. If older Security feature states must be recovered, use snapshot/restore per a dedicated procedure alongside backup admin accounts.

Before deploying, both clusters must share the appropriate subscription tier, meet respective CCS/CCR version rules, and have networking/TLS tested from the exact nodes participating in connections.

## 15. Pre-linking checklist

**Versions and subscriptions**

- [ ] Clearly identified whether the goal is CCS, CCR, or both.
- [ ] Recorded exact versions of local and remote clusters, including patch versions.
- [ ] Checked CCS or CCR compatibility matrices separately.
- [ ] Confirmed clusters share the same subscription tier and required features are licensed.
- [ ] Identified deployment type: self-managed, ECK, ECE, ECH, or Serverless.
- [ ] If Serverless, used CPS and avoided remote cluster/CCR configurations.

**Security and connectivity**

- [ ] Security enabled on all involved clusters and nodes.
- [ ] Selected API key-based model for new connections.
- [ ] Verified remote cluster interface and TLS CA trust.
- [ ] Opened ports, DNS, and proxy routes per sniff/proxy mode.
- [ ] Local coordinating nodes carry the `remote_cluster_client` role.
- [ ] Cross-cluster API keys have narrow scopes and suitable expirations.
- [ ] Encoded keys stored in secure settings on all local nodes.
- [ ] Local roles grant only required remote privileges.
- [ ] Explicitly set `skip_unavailable` per data completeness requirements.

**Operations and DR**

- [ ] Key/certificate rotation schedule and owners assigned.
- [ ] Monitoring configured for remote connections, CCS partial results, and CCR lag.
- [ ] Audited Security feature states, roles, users, SSO, and policies needing independent DR deployment.
- [ ] Rehearsed failover/failback and verified application access to promoted followers.
- [ ] Rollback runbook prepared in case connectivity or permissions impact production.

## 16. Conclusion

Cluster linking establishes a security and compatibility boundary between two systems. API key-based authentication provides explicit permission scoping, allowing remote clusters to cap maximum indices and actions while local roles further narrow user privileges. TLS on the remote cluster interface still requires verification, even though the API key model does not mandate mutual TLS. Certificate-based authentication was deprecated in 9.0 and should be replaced on a tested migration path.

CCS and CCR have distinct version matrices and subscription requirements. CCS supports federated queries; CCR replicates user-generated indices without syncing security configurations. Serverless uses Cross-Project Search instead of remote cluster connections and does not currently support CCR. Before deploying, verify versions, subscriptions, deployment types, TLS, key scopes, local privileges, and DR workflows; once connected, continuously monitor remote status, CCS outcomes, and replication lag.

## Official references

- [Remote clusters](https://www.elastic.co/docs/deploy-manage/remote-clusters)
- [Remote cluster security models](https://www.elastic.co/docs/deploy-manage/remote-clusters/security-models)
- [Add remote clusters using API key authentication](https://www.elastic.co/docs/deploy-manage/remote-clusters/remote-clusters-api-key)
- [Cross-cluster search](https://www.elastic.co/docs/explore-analyze/cross-cluster-search)
- [Cross-cluster replication](https://www.elastic.co/docs/deploy-manage/tools/cross-cluster-replication)
- [Configure privileges for cross-cluster replication](https://www.elastic.co/docs/deploy-manage/tools/cross-cluster-replication/_configure_privileges_for_cross_cluster_replication_2)
- [Create a cross-cluster API key](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-security-create-cross-cluster-api-key)
- [Elastic Stack subscriptions](https://www.elastic.co/subscriptions)
- [Detailed deployment comparison](https://www.elastic.co/docs/deploy-manage/deploy/deployment-comparison)
- [Compare Cross-Project Search and Cross-Cluster Search](https://www.elastic.co/docs/explore-analyze/cross-project-search/cps-compared-to-ccs)
