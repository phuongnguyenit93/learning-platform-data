# Configuring elasticsearch.yml, Environment Variables, and Keystore

In the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, Elasticsearch is an engine for indexing, full-text search, and document analytics: from mappings, analyzers, Query DSL, and relevance scoring to aggregations and vector search. For those capabilities to operate reliably in Java/Spring Data Elasticsearch applications, administrators must understand **where settings are read from, when they take effect, and how sensitive values are protected**.

Three commonly used mechanisms are:

1. **`elasticsearch.yml`**: declares node and cluster settings such as cluster name, data paths, networking, and discovery.
2. **Environment variables**: parameterize configuration across multiple environments, especially with Docker or container orchestrators.
3. **Elasticsearch keystore**: stores values belonging to the **secure settings** supported by Elasticsearch.

This lesson belongs to the **Environment** chapter, progressing from a single-node test machine to organizing configuration in a multi-node cluster.

## 1. Elasticsearch Configuration Layers

A setting does not necessarily come from a single file:

~~~mermaid
flowchart TD
    A["elasticsearch.yml: node settings"] --> E["Elasticsearch at startup"]
    B["Environment variables and startup options"] --> E
    C["Elasticsearch keystore: secure settings"] --> E
    E --> F["Active node in cluster"]
    D["Cluster Settings API: dynamic settings"] --> F
~~~

| Mechanism | Best Suited For | When It Takes Effect | Notes |
| --- | --- | --- | --- |
| `elasticsearch.yml` | Node/cluster name, networking, data directories, discovery | Read when node starts; many changes require restart | Avoid writing secrets directly |
| Environment variables | Values varying across dev/staging/production; container config | When the process/container starts | Not inherently a secret store |
| `elasticsearch-keystore` | Settings marked `Secure` | At startup; some values support reload | Only accepts supported setting names |
| Cluster Settings API | Cluster-level settings marked `Dynamic` | Can be changed while the cluster is running | Can override underlying configuration values |

**Static** means a restart is required to apply; **dynamic** means it can be changed at runtime; **secure** means the value is managed via the keystore. These attributes describe each setting's capabilities, not an absolute classification by tool name. Changing an environment variable after a node has started does not automatically trigger a dynamic update.

Some settings are valid only at the node scope, some at the cluster scope, and index settings (such as shard or analyzer configuration) belong to index management. Place them in the right scope rather than dumping every value into `elasticsearch.yml`.

## 2. Locating elasticsearch.yml

Typical configuration directories depend on the installation method:

| Installation Method | Typical Directory |
| --- | --- |
| Debian/RPM packages | `/etc/elasticsearch/` |
| Linux/Windows archives | `$ES_HOME/config/` |
| Official Docker image | `/usr/share/elasticsearch/config/` |

The `ES_PATH_CONF` variable can specify the configuration directory in an appropriate startup mechanism. For services managed by systemd, changing variables in a separate interactive terminal does not normally affect the service's environment; configure the service unit properly instead.

Before editing, verify the Elasticsearch version, the path the process is actually reading, file permissions, data/log locations, and existing security entries. Many modern installations run **automatic security configuration**, generating certificates and adding `xpack.security.*` entries; do not overwrite the entire file with a minimal example and wipe out those settings.

## 3. Writing Basic Configuration in elasticsearch.yml

The example below targets a **single-node practice environment** installed via Linux packages. Data and log paths must be adjusted for Docker or archive installs.

~~~yaml
# elasticsearch.yml - example for a single learning machine
cluster.name: lab-search
node.name: es-lab-01

# Strictly for a cluster that truly has one node
discovery.type: single-node

# Listen only on host loopback
network.host: 127.0.0.1
http.port: 9200

# Illustrative paths for Debian/RPM installs
path.data: /var/lib/elasticsearch
path.logs: /var/log/elasticsearch
~~~

- **`cluster.name`**: logical name of the cluster.
- **`node.name`**: name used to identify the node in logs, admin tools, and bootstrap settings.
- **`discovery.type: single-node`**: simplifies discovery for a single-node environment; do not use when other nodes need to join the cluster.
- **`network.host`**: network binding setting for the node. Loopback is appropriate for local practice.
- **`http.port`**: port for the HTTP(S) REST API.
- **`path.data`** and **`path.logs`**: locations for data and logs; must have proper permissions, capacity, and storage backing.

YAML requires consistent indentation with spaces, exact setting names, and no duplicate keys. For example:

~~~yaml
# Valid
cluster.name: lab-search
node.name: "es-lab-01"

# Do not declare duplicate cluster.name keys in the same file:
# cluster.name: lab-search
# cluster.name: other-cluster
~~~

Do not set `network.host: 0.0.0.0` just to "connect from anywhere" without a security design. Listening on broader network interfaces must be paired with network segmentation, firewalls, HTTPS/TLS, authentication, and proper authorization.

## 4. Using Environment Variables in elasticsearch.yml

Elasticsearch can substitute **placeholders** in the configuration file with environment variable values:

~~~yaml
# elasticsearch.yml
cluster.name: ${ES_CLUSTER_NAME}
node.name: ${ES_NODE_NAME}
path.data: ${ES_DATA_PATH}
~~~

Example in a Bash-compatible shell:

~~~bash
export ES_CLUSTER_NAME="search-staging"
export ES_NODE_NAME="es-staging-01"
export ES_DATA_PATH="/srv/elasticsearch/data"
~~~

When the process starts in this environment, Elasticsearch reads the variables to resolve the placeholders. If a required variable is unset, startup can fail with an unresolved setting error. Where appropriate, a default-value syntax such as `${VAR_NAME:default_value}` may be used.

Distinction: merely running `export ES_CLUSTER_NAME=...` **does not automatically change `cluster.name`** across all install types. The configuration file must reference `${ES_CLUSTER_NAME}`, or the startup mechanism must support direct setting mapping such as Docker.

Never place secrets in template files, for example:

~~~yaml
# Do not store plaintext secret values:
# some.password: "real-password"
~~~

Sensitive Elasticsearch settings must use **supported secure setting names** provided via the keystore; an environment variable containing a password can also be exposed through deployment manifests, process inspection, or host admin access.

## 5. Passing Settings with Docker Compose

The official Docker image supports setting many Elasticsearch settings via environment variables directly in the container definition. The following example runs a single node and persists data in a volume:

~~~yaml
services:
  elasticsearch:
    image: docker.elastic.co/elasticsearch/elasticsearch:${ELASTIC_VERSION}
    environment:
      - cluster.name=lab-search
      - node.name=es-lab-01
      - discovery.type=single-node
    ports:
      - "127.0.0.1:9200:9200"
    volumes:
      - es-data:/usr/share/elasticsearch/data

volumes:
  es-data:
~~~

In this example:

1. `${ELASTIC_VERSION}` is interpolated by **Docker Compose** from environment variables or Compose run configuration; provide an existing image tag and pin versions intentionally.
2. `cluster.name=lab-search` and similar lines are translated by Elasticsearch's Docker entrypoint into the corresponding settings.
3. The HTTP port is published only on host loopback; the `es-data` volume preserves data across container recreation, though it **does not replace snapshots**.
4. This Compose snippet is **not a production deployment**; handle security bootstrapping, credentials, TLS, resources, backups, and monitoring according to your exact version.

If your deployment platform disallows dots in variable names, you can use the **`ES_SETTING_`** form:

~~~yaml
environment:
  ES_SETTING_CLUSTER_NAME: lab-search
  ES_SETTING_NODE_NAME: es-lab-01
  ES_SETTING_DISCOVERY_TYPE: single-node
~~~

Rule: add the `ES_SETTING_` prefix, uppercase the name, replace dots with underscores, and **double any underscores already present in the setting name**. For example:

~~~text
bootstrap.memory_lock
  -> ES_SETTING_BOOTSTRAP_MEMORY__LOCK
~~~

This is strictly a variable-name mapping; it does not mean `bootstrap.memory_lock` will work without configuring host/container memory-locking privileges. Avoid declaring the same setting across multiple sources with conflicting values; keep ownership and verification clear.

## 6. Elasticsearch Keystore and Secure Settings

The **Elasticsearch keystore** manages secret values required by Elasticsearch for certain features. For instance, when integrating an S3 snapshot repository with static access keys, supported settings may include:

| Setting | Recommended Mechanism | Purpose |
| --- | --- | --- |
| `s3.client.default.access_key` | Keystore | S3 access identifier |
| `s3.client.default.secret_key` | Keystore | Secret key for S3 access |
| `cluster.name` | YAML or appropriate startup config source | Cluster identifier, not a secret |
| `node.name` | YAML or appropriate startup config source | Node identifier, not a secret |

The keystore is **not an arbitrary key–value store**: you cannot insert any custom password string and expect Elasticsearch to consume it. Only add settings recognized as `Secure` by the target version and feature. An invalid setting can prevent the node from starting.

### 6.1. Basic Commands

The examples use binaries from an archive installation directory. For Debian/RPM and Docker, adjust the binary path, `ES_PATH_CONF`, and execution user to match the environment:

~~~bash
# List existing setting NAMES (does not print secrets)
bin/elasticsearch-keystore list

# Create only if a keystore does not yet exist
bin/elasticsearch-keystore create

# Enter values interactively; example for an S3 snapshot repository
bin/elasticsearch-keystore add s3.client.default.access_key
bin/elasticsearch-keystore add s3.client.default.secret_key

# Remove only when the entry is no longer needed
bin/elasticsearch-keystore remove s3.client.default.access_key
~~~

These commands are **independent operation examples**, not a script to execute top-to-bottom: do not re-create an existing keystore and do not remove a key you still use. The `add` command prompts interactively for values, avoiding typing secrets directly on the command line where shell history could record them.

If your cloud platform supports workload identities/roles instead of static keys, consider that mechanism before issuing long-lived access keys.

### 6.2. Why Must the Keystore Be Managed Per Node?

The keystore belongs to **each individual node**, not a cluster-wide secret table that synchronizes automatically. If multiple nodes need the same secure setting, your deployment workflow must provision the appropriate value to every node. File permissions and host access controls remain critical; the keystore does not replace a secret manager, OS account hygiene, or key rotation plans.

After editing:

- For secure settings that support **reloading**, call `POST /_nodes/reload_secure_settings` according to your version and keystore password requirements.
- For secure settings that are **not reloadable**, restart the affected nodes.
- If the keystore is password-protected, startup/reload workflows must supply the password securely and keep it out of logs and command history.

Never assume every secure setting is reloadable. In Docker, a keystore file stored inside the container's ephemeral filesystem can be lost on recreation; design mounts or secure re-provisioning in your deployment pipeline. When mounting an entire config directory, make sure not to shadow previously generated files or certificates.

## 7. Keystore vs. Authentication and TLS

Three easily confused concepts:

- **Keystore** provides secure settings, such as credentials for snapshot repository integrations.
- **Users, roles, API keys, and privileges** control who may call Elasticsearch and which actions they can perform.
- **TLS/HTTPS** protects connections in transit; multi-node clusters also need transport-layer protection per deployment configuration and requirements.

If Elasticsearch is configured with HTTPS, you can verify the API with `curl` using the CA and issued credentials:

~~~bash
# curl prompts for password interactively, keeping it out of the command line
curl --cacert /path/to/http_ca.crt -u elastic https://localhost:9200
~~~

CA paths, usernames, and endpoints vary by environment. Never rely on `--insecure` as a default workaround for certificate errors; verify the CA, hostname, and actual access permissions.

## 8. Which Settings Require Restart vs. Dynamic Changes?

| Category | Examples | Typical Application Method |
| --- | --- | --- |
| Static node settings | `node.name`, `network.host`, `path.data` | Edit file/startup variables, then restart node |
| Discovery / cluster bootstrap | `discovery.seed_hosts`, bootstrap parameters | Verify topology; apply via startup process |
| Dynamic cluster settings | Certain recovery or shard allocation limits | Use Cluster Settings API, if supported by setting |
| Reloadable secure settings | Certain integration credentials | Update keystore and call reload API |
| Other secure settings | Depends on feature and version | Update keystore and restart appropriately |

REST APIs for verifying live state:

~~~http
# Node info and cluster name
GET /

# Effective settings on each node
GET /_nodes/settings

# Cluster settings and defaults if requested
GET /_cluster/settings?include_defaults=true
~~~

`/_nodes/settings` is helpful to confirm all nodes received consistent configuration. `/_cluster/settings` shows cluster settings, including those set via API if any. These APIs do not expose plaintext keystore values; `elasticsearch-keystore list` likewise prints only setting names.

Values applied via the Cluster Settings API can take precedence over underlying `elasticsearch.yml` values for those settings. Thus, if editing the file produces no apparent effect, check whether cluster settings were previously persisted via the API.

## 9. Discovery and Initial Configuration for Multiple Nodes

When running multiple nodes, remove `discovery.type: single-node`. The example below illustrates only the discovery portion for node `es-01` in a **brand-new cluster**:

~~~yaml
cluster.name: prod-search
node.name: es-01
network.host: 10.0.10.11

discovery.seed_hosts:
  - 10.0.10.11
  - 10.0.10.12
  - 10.0.10.13

# Used only during initial bootstrap of a brand-new cluster
cluster.initial_master_nodes:
  - es-01
  - es-02
  - es-03
~~~

`cluster.initial_master_nodes` must match the node names of the master-eligible nodes chosen to bootstrap and **applies only when forming a brand-new cluster**. Once the cluster has formed, remove this setting from configuration per bootstrap guidance. Never re-enable it arbitrarily in an existing cluster or during routine node restarts, as doing so risks forming an unintended split cluster.

This is not yet a complete production configuration. You must design transport TLS, authorization, node role separation, shards/replicas, fault tolerance, capacity, backup/snapshots, and monitoring. Never copy the exact same `node.name` and IP across all nodes.

## 10. Strategy by Deployment Environment

| Item | Local / Lab | Staging | Production |
| --- | --- | --- | --- |
| Node count | Typically one node | Close to production where possible | Sized for HA and real workload |
| Cluster name | `lab-search` | `staging-search` | `prod-search` |
| Network | Loopback | Controlled internal network | TLS, firewall, private network |
| Data | Synthetic sample data | Test datasets | Governed business data |
| Secure settings | Never commit secrets | Provided via keystore | Keystore and secrets management process |
| Storage | Minimal | Restore drills practiced | Snapshots, retention, disk monitoring |

Configuration management should follow a clear order:

1. Store **secret-free configuration templates** in version control per policy.
2. Supply environment-specific values via environment variables or configuration management tools.
3. Supply secure settings through the keystore and proper secret sources; govern access permissions.
4. Start/restart or reload according to setting properties; inspect startup logs and verify APIs.
5. Audit differences across nodes, record changes, and prepare rollback plans.

Elasticsearch versions may change setting names, defaults, or support levels. Always consult documentation for the **exact running version**, especially before upgrading or copying older configurations.

## 11. Troubleshooting Configuration Issues

| Symptom | Possibilities to Check | Action |
| --- | --- | --- |
| Startup reports `unknown setting` | Wrong/removed key, secure setting placed in wrong location | Check logs and version-specific docs; move to the right location |
| Unresolved `${...}` error | Environment variable not passed to the process | Check `ES_PATH_CONF`, startup environment, and placeholders |
| Edited YAML with no effect | Forgot restart, edited wrong file, or API setting overrides it | Verify actual config directory and API settings |
| Added keystore on node A but node B fails | Keystore does not auto-sync | Provision secure setting on every node; reload/restart |
| Container recreation loses secrets | Keystore resided in ephemeral filesystem | Mount or securely re-provision keystore |
| Cannot reach REST API | Bound IP/port, HTTPS, firewall, certificates, credentials | Isolate network, TLS, and authentication failures |
| Node does not join cluster | Cluster name, discovery, transport TLS, or bad bootstrap config | Read each node's logs and inspect topology |
| Cannot write data | Permissions on `path.data`, `path.logs`, disk space | Check the OS user running Elasticsearch and storage |

Practical diagnostic sequence: **startup logs → actual config path → environment variables → keystore state → API settings → network, TLS, and OS permissions**. Always scrub sensitive values before sharing logs.

## 12. Self-Check Practice Exercises

**Scenario A — Two environments from one config.** Write an `elasticsearch.yml` using `${ES_CLUSTER_NAME}` and `${ES_NODE_NAME}`. Explain the steps to set the variables before startup and how to verify results using `GET /` and `GET /_nodes/settings`. Why does changing a variable in another terminal not rename a running node?

**Scenario B — Docker.** Compare `cluster.name=lab-search` under `environment` in Compose with `cluster.name: ${ES_CLUSTER_NAME}` in `elasticsearch.yml`. Convert `bootstrap.memory_lock` into an `ES_SETTING_` variable name and list the host/container conditions required when enabling memory locking.

**Scenario C — S3 snapshots.** Your operations team plans to use access keys for S3. Identify where `s3.client.default.secret_key` should be stored, how to update it across multiple nodes, and what is required to reload without restarting. If the platform supports workload identity/roles, evaluate that option against static keys.

**Scenario D — Bootstrap.** An engineer leaves `cluster.initial_master_nodes` in every configuration file and copies it to three new nodes. Explain why this is inappropriate for an existing cluster and state when this setting is actually needed.

## 13. Key Takeaways

- **`elasticsearch.yml`** is the foundational node configuration source; verify which file is loaded, the running version, and existing security settings.
- **Environment variables** help deploy one configuration template across multiple environments; Docker has its own setting mapping mechanism.
- **Keystore** is strictly for **supported secure settings**, managed per node; updates may require reloading or restarting.
- **Dynamic cluster settings** are applied via API and must be inspected when runtime behavior differs from YAML.
- **TLS, authorization, snapshots, and resource monitoring** are essential when moving from labs to clusters holding real data.

Mastering these mechanisms builds a solid operational foundation before practicing mappings, analyzers, Query DSL, aggregations, vector search, shard optimization, security, backups, and Java/Spring Data Elasticsearch integration.
