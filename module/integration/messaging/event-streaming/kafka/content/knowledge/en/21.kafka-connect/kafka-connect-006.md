# Plugin Installation, Classloader Isolation, and Connector Versioning

Kafka Connect runs connectors inside the worker process. For a worker to recognize a source connector or sink connector, the plugin's JARs and dependencies must be installed in the right location, declared in `plugin.path`, and compatible with the running Kafka Connect version. When a worker starts, Kafka Connect scans plugins, creates appropriate classloaders, and publishes connector classes that the REST API can use.

In a distributed cluster, any worker can receive tasks after a rebalance. Therefore, installing a plugin on only one worker is not enough: all workers must have the same set of plugins and compatible versions. Classloader isolation helps plugins avoid Java dependency conflicts, but it is not a security sandbox; connector code still runs inside the JVM with the worker process's permissions. This article covers how to install plugins, verify discovery, manage dependencies/versions, and upgrade safely.

## 1. Distinguishing Kafka Connect worker, connector, and task

Kafka Connect is a runtime for integrating data between Kafka and external systems. A deployment can run in standalone or distributed mode:

- **Worker:** JVM process running the Kafka Connect runtime, managing the REST API, plugins, connectors, and tasks.
- **Connector:** configured instance of a plugin, such as a JDBC source reading from a database or an S3 sink writing data to object storage.
- **Task:** unit of work created by a connector and executed by a worker. A connector can create one or more tasks depending on source/destination splittability and `tasks.max`.
- **Plugin:** Java code package providing connector classes, converters, SMTs, or extensions that Kafka Connect can load.

One connector class can be used to create multiple connector instances with different names and configurations. For example, `io.confluent.connect.jdbc.JdbcSourceConnector` is a plugin class; `orders-db-source` is the name of a connector instance created via the REST API.

Plugins are installed on workers, not on Kafka brokers. Brokers only store and serve Kafka data; workers load connector code and call databases, object storage, or external systems.

## 2. Plugin directory structure

Each plugin should be placed in its own directory to keep JARs and dependencies clearly organized. Example manual installation of the JDBC connector:

```text
/opt/kafka-connect/
  plugins/
    jdbc-source-sink/
      kafka-connect-jdbc-<version>.jar
      postgresql-<version>.jar
      dependency-a.jar
      dependency-b.jar
    s3-sink/
      kafka-connect-s3-<version>.jar
      dependency-c.jar
      dependency-d.jar
```

Required connector dependencies are usually packaged with the plugin per vendor instructions. Some distribution packages use `lib/`, `etc/`, or custom manifests; preserve the layout specified by the release package instead of arbitrarily moving JARs around.

Do not dump all connectors and their dependencies into one shared directory. For example, the JDBC connector and S3 connector may require two different versions of an HTTP or JSON library. Keeping them in separate plugin directories helps Kafka Connect create isolated classloading environments.

## 3. Configuring `plugin.path`

`plugin.path` is a Kafka Connect worker property, not a property of an individual connector instance. It accepts a comma-separated list of paths pointing to directories containing plugins.

Example in worker properties:

```properties
bootstrap.servers=kafka-1:9092,kafka-2:9092
group.id=connect-cluster
config.storage.topic=connect-configs
offset.storage.topic=connect-offsets
status.storage.topic=connect-status

plugin.path=/opt/kafka-connect/plugins,/usr/local/share/kafka/plugins
```

Paths should be absolute, exist on every worker, and be readable by the user running Kafka Connect. Multiple paths can be declared to separate internally managed plugins from vendor plugins.

In Confluent Platform Docker images, the `CONNECT_PLUGIN_PATH` environment variable is typically mapped by the entrypoint to the corresponding worker setting. For other Kafka Connect images, check the image's environment variable conventions; do not assume every image supports the same variable name.

Do not place `plugin.path` in the JSON config sent to `POST /connectors` or `PUT /connectors/{name}/config`. REST connector configs only configure a single connector instance; plugin path belongs to worker startup configuration.

## 4. Installing plugins manually

Manual installation typically follows these steps:

1. Identify the Kafka Connect and Java runtime versions on the worker.
2. Select a connector release supported by the vendor for that runtime.
3. Download the release package from a trusted source.
4. Verify checksums/signatures and artifact provenance per organizational policy.
5. Extract all JARs and dependencies following the exact vendor-prescribed layout.
6. Place the plugin in a directory included in `plugin.path`.
7. Grant read permissions to the user running the worker.
8. Restart the worker so the plugin is discovered.
9. Verify the plugin via the REST API and startup logs.

Example on Linux:

```bash
sudo mkdir -p /opt/kafka-connect/plugins/jdbc-source-sink
sudo tar -xzf kafka-connect-jdbc-package.tar.gz \
  -C /opt/kafka-connect/plugins/jdbc-source-sink
sudo chown -R kafka:kafka /opt/kafka-connect/plugins/jdbc-source-sink
sudo find /opt/kafka-connect/plugins/jdbc-source-sink -type f -name '*.jar' -print
```

Extraction commands depend on the archive structure. If the archive already contains a root folder, check carefully to avoid unexpected nested layouts like `jdbc/jdbc/lib/...` that prevent the plugin scanner from detecting it.

### Installing with Confluent Hub

If the environment uses Confluent Hub Client and the plugin is on Hub, you can install a specifically pinned version:

```bash
confluent-hub install <publisher>/<connector-name>:<connector-version> \
  --component-dir /usr/share/confluent-hub-components
```

Then add the component directory to `plugin.path` in the worker config. Avoid unpinned tags like `latest` in production because the same command can install different artifacts across builds.

Not every plugin is on Confluent Hub. For other plugins, use official packages or controlled internal build pipelines.

## 5. Installing plugins in Docker/Kubernetes

For containers, package connectors into an immutable image instead of downloading random JARs every time a container starts. Conceptual Dockerfile example:

```dockerfile
FROM <kafka-connect-runtime-image>:<pinned-version>

COPY --chown=app:app plugins/jdbc-source-sink/ \
    /opt/kafka-connect/plugins/jdbc-source-sink/

COPY --chown=app:app plugins/s3-sink/ \
    /opt/kafka-connect/plugins/s3-sink/
```

Worker properties inside the image or mounted config:

```properties
plugin.path=/opt/kafka-connect/plugins
```

Replace placeholders with your organization's actual Kafka Connect runtime image. Image name, user, and entrypoint must match the distribution in use; do not use a plain broker image in place of an image with the Kafka Connect runtime.

In Kubernetes, all Connect replicas must use an identical image/plugin set. If using volume mounts, ensure the volume is mounted on all pods, read-only where appropriate, and no pod sees a different plugin directory. Pin image digests for reproducibility and accurate rollbacks.

### Why are immutable images useful?

- Every worker runs the exact same set of JARs and dependencies.
- CVE scanning and SBOM generation can run in the build pipeline.
- Rollbacks use a known image digest.
- Avoids workers booting differently due to runtime downloads from the internet.
- Easy to verify plugin versions via artifacts and deployment manifests.

## 6. When does Kafka Connect discover plugins?

Kafka Connect discovers plugins during worker startup. The worker scans directories in `plugin.path`, locates connector classes and runtime-supported plugin extensions, and registers them with the plugin discovery/classloader infrastructure.

Key points to keep in mind:

- Changing JARs or `plugin.path` requires restarting the worker to re-discover.
- Do not assume you can copy a JAR into a running worker's directory and use it immediately.
- Plugin directories must be readable by the worker process.
- Packages must include all dependencies in a supported layout.
- Plugins must be compatible with the Kafka Connect API/runtime and Java version.
- Too many JARs or oversized plugin directories can increase startup and discovery time.

Startup logs usually report which plugins were discovered and which failed to load. When a plugin does not appear in the REST API, inspect worker logs before creating connector instances.

## 7. Verifying plugins via the REST API

Kafka Connect provides the endpoint:

```http
GET /connector-plugins
```

Example:

```bash
curl -s http://connect-1:8083/connector-plugins
```

Illustrative output:

```json
[
  {
    "class": "io.confluent.connect.jdbc.JdbcSourceConnector",
    "type": "source",
    "version": "<connector-version>"
  },
  {
    "class": "io.confluent.connect.jdbc.JdbcSinkConnector",
    "type": "sink",
    "version": "<connector-version>"
  }
]
```

The endpoint returns the list of connector plugins discovered by the worker handling the request. In a distributed cluster, send requests directly to **each worker's** REST endpoint to verify all nodes have the same plugin set and versions. Do not check only via a load balancer address, because requests may keep hitting the same node or hide which worker is missing a plugin.

The REST API may be protected by TLS, authentication, or a reverse proxy. Use internal URLs and credentials per cluster policy; do not expose management REST listeners to the public internet.

## 8. Validating connector config before creating an instance

Once the plugin is discovered, validate configurations using the validation endpoint:

```http
PUT /connector-plugins/{connector-type}/config/validate
```

Example with the JDBC source connector:

```bash
curl -X PUT http://connect-1:8083/connector-plugins/io.confluent.connect.jdbc.JdbcSourceConnector/config/validate \
  -H 'Content-Type: application/json' \
  -d '{
    "connector.class": "io.confluent.connect.jdbc.JdbcSourceConnector",
    "connection.url": "jdbc:postgresql://db:5432/orders",
    "connection.user": "${file:/opt/connect-secrets/db.properties:username}",
    "connection.password": "${file:/opt/connect-secrets/db.properties:password}",
    "mode": "timestamp",
    "timestamp.column.name": "updated_at",
    "topic.prefix": "db-orders-",
    "tasks.max": "2"
  }'
```

Connector class names, properties, and secret expressions are examples; replace them according to the exact connector version and configured secret provider documentation. Validation results indicate which properties are valid, missing, or mistyped. They do not guarantee the database is reachable, credentials work, or tasks will succeed in production.

Only after validation passes should you create the connector instance via `POST /connectors` or update configuration via `PUT /connectors/{name}/config`. The connector instance name and `connector.class` are two distinct values.

## 9. How does classloader isolation work?

Kafka Connect runs multiple plugins in the same JVM. Each plugin is loaded by its own classloader under the runtime's plugin isolation mechanism. This lets two plugins use different versions of dependent libraries while reducing class conflict risks.

Example:

```text
Kafka Connect worker JVM
  ├── Connect runtime / shared API classes
  ├── Plugin classloader: JDBC connector
  │     ├── JDBC connector classes
  │     └── JDBC driver + dependency versions
  └── Plugin classloader: S3 connector
        ├── S3 connector classes
        └── AWS SDK + dependency versions
```

The JDBC plugin might require one version of an HTTP/JSON library, while the S3 plugin needs another. Classloader isolation keeps those dependencies scoped to each plugin rather than mixing everything on the worker's shared classpath.

API classes that connectors need to communicate with the runtime—such as the Kafka Connect API and Java platform classes—must be shared according to Kafka Connect's rules. Therefore, plugins must be built following the vendor's packaging guidelines, and you must not bundle a different copy of the Connect runtime inside a plugin directory.

## 10. Classloader isolation is not a security sandbox

Classloader isolation solves dependency conflicts and class namespace collisions. It does not run plugins in separate processes/containers and does not establish a strong security boundary.

Connector code still executes with the permissions of the Kafka Connect worker. Whatever files, network endpoints, environment variables, or secrets the worker can access, a malicious or compromised plugin may be able to access depending on how the runtime and OS are configured.

Therefore:

- Only install plugins from trusted, reviewed sources.
- Verify checksums/signatures, dependencies, and security vulnerabilities.
- Restrict filesystem and network permissions of the worker.
- Do not run workers as root unless necessary.
- Do not place plaintext secrets in connector configs or logs.
- Use secret providers and workload identities as provided by the platform.
- Separate workers/clusters for connectors with significantly different trust levels or access privileges.
- Update plugins when vendors release security patches.

Do not assume placing plugins in separate directories is enough to isolate database or secret access. If two connectors require substantially different system privileges, separating worker clusters/processes provides stronger isolation.

## 11. Managing plugin dependencies

A connector plugin typically consists of the connector JAR and runtime dependencies. When installing, distinguish:

| Dependency type | How to manage |
|---|---|
| Kafka Connect API/runtime | Usually provided by the worker; do not package a different version unless explicitly instructed by vendor |
| Kafka client libraries | Must be compatible with the runtime; avoid adding different versions into plugin directories without specific guidance |
| Java platform classes | Provided by the JDK; never repackage |
| JDBC drivers, AWS SDK, HTTP clients, JSON libraries | Usually must be included in the plugin package per connector instructions |
| Shaded/relocated libraries | Follow vendor packaging; do not manually unpack and rename classes |

Do not drop arbitrary dependency JARs into a plugin directory just to silence a `ClassNotFoundException`. Determine which version the connector needs, whether dependencies conflict, and whether the artifact is vendor-supported.

### Common dependency errors

- `ClassNotFoundException`: missing JAR or incorrect installation layout.
- `NoClassDefFoundError`: class was present during discovery or compile time but missing at runtime when needed, or a transitive dependency is missing.
- `NoSuchMethodError`: class loaded, but the dependency version lacks the method expected by the connector.
- `LinkageError`: binary/class definition conflict across libraries.
- `ClassCastException` even though two classes have the same name: the same class name loaded by two different classloaders is not identity-compatible.

Do not fix errors by copying all JARs into the worker's shared `libs/` directory. Doing so can spread conflicts across every connector.

## 12. Connector and Kafka Connect version compatibility

When selecting a connector, verify at least these components:

| Component | Question to verify |
|---|---|
| Kafka Connect runtime | Which Kafka Connect API/runtime versions does the connector support? |
| Kafka distribution | Has the connector been vendor-tested with the running distribution? |
| Java runtime | Which Java version does the connector require, and is it compatible with the worker JDK? |
| Connector version | Does it support the required features, configs, and source/sink semantics? |
| Dependencies | Are bundled JARs the right versions without conflicting with the worker or other plugins? |
| Converters/SMTs | Does the connector assume specific data types, converters, or Single Message Transforms? |
| External system | Are the database JDBC driver/API, cloud service, or storage version supported? |

Do not look only at the connector's version number. A newer connector may require newer Java or Connect APIs; an older connector might load but lack support for current protocols or configurations. Check release notes, support matrices, and Java/Kafka Connect requirements for the exact release.

### Never use the latest version automatically

Production should pin connector and dependency versions. Using `latest` or fetching unpinned artifacts means the same deployment config can produce different plugins across two builds. Pinning versions enables reproducibility, rollbacks, and incident investigation.

## 13. Plugin parity across all workers in distributed mode

In distributed mode, connectors/tasks can be redistributed across workers when new workers join, workers stop, or tasks restart. If one worker lacks a plugin or has a different version, tasks moved to that worker can fail or behave differently.

Example three-worker cluster:

| Worker | JDBC plugin | S3 plugin | Status |
|---|---|---|---|
| `connect-1` | 10.8.x | 10.5.x | Complete plugins |
| `connect-2` | 10.8.x | 10.5.x | Complete plugins |
| `connect-3` | 10.7.x | Missing | Inconsistent |

If a JDBC task moves to `connect-3`, it might run on an older version; an S3 task moved there will fail to find the connector class. This issue may surface only during a rebalance, even if the connector was running fine beforehand.

Operational rules:

- Install identical plugin classes and versions on all workers that can receive tasks.
- Keep directory layouts and dependencies identical.
- Query `GET /connector-plugins` directly on every worker.
- Use the same image digest/configuration across the cluster.
- Never allow a new worker to join the cluster with an incomplete plugin set.
- After swapping plugins, verify task assignments and connector status.

## 14. Safe connector upgrade procedure

Upgrading a plugin can change classes, dependencies, default configs, source offset behavior, or how records are serialized. Never overwrite JARs directly in a running directory.

A controlled procedure:

1. **Inventory:** list current connector instances, connector classes, tasks, configs, worker assignments, and plugin versions.
2. **Compatibility review:** read release notes, support matrices, config changes, dependencies, and migration notes.
3. **Build artifact:** produce a new image/plugin package with pinned versions and checksum/SBOM.
4. **Staging:** test with representative data, verifying source offsets, sink behavior, converters, SMTs, and connection error handling.
5. **Plan pause/maintenance:** identify which connectors need pausing to prevent the same logical connector from running mixed plugin versions.
6. **Deploy workers:** update the plugin set uniformly across all workers using a controlled rolling strategy or cluster swap.
7. **Verify discovery:** call `GET /connector-plugins` on each worker and compare classes/versions.
8. **Resume:** resume connectors after all workers are ready.
9. **Observe:** monitor connector/task state, lag, error rate, throughput, and external systems.
10. **Rollback:** keep the old image/plugin package and pre-upgrade configs ready to revert per runbook.

### Pausing a connector before rollout

Kafka Connect's REST API supports pausing/resuming connectors:

```bash
curl -X PUT http://connect-1:8083/connectors/orders-db-source/pause
curl -s http://connect-1:8083/connectors/orders-db-source/status
```

Wait until the connector/task state transitions to `PAUSED` per your runtime version and confirm no tasks are still processing. After all workers are updated and plugins are discovered properly, resume:

```bash
curl -X PUT http://connect-1:8083/connectors/orders-db-source/resume
```

Pausing stops sources from reading or sinks from writing during maintenance; lag or backlog may grow. For zero-downtime requirements, consider deploying a new Connect cluster (blue/green) and migrating connectors in a planned manner, while explicitly handling source offsets, consumer groups, sink idempotency, and the risk of two clusters reading/writing duplicates.

### Never mix two versions of the same connector class arbitrarily

If the same fully qualified connector class appears in two plugin directories with two different versions, discovery can produce unpredictable results or pick an unintended plugin depending on runtime/version. Never place old and new versions side by side hoping Connect will pick the right one. Keep only one intentional version on each worker during a rollout phase.

## 15. Plugin rollback

Before upgrading, save:

- Old image digest or plugin archive version.
- Checksums and SBOMs of plugins/dependencies.
- Deployed connector configurations.
- Worker properties and `plugin.path`.
- Connector/task states and source offsets to track.
- Any accompanying schema or external system changes.

If the new version fails:

1. Pause affected connectors if still active.
2. Revert all workers uniformly to the old image/plugin set.
3. Restart workers per plan and verify plugin discovery.
4. Verify connector configs are compatible with the old version.
5. Resume connectors and monitor source/sink offsets, lag, duplicates, and data consistency.

Do not delete old plugins or config backups until the post-upgrade observation window passes satisfactorily. If the new version altered offset formats, schemas, or destination data, a binary-only rollback may not suffice; follow the connector's migration/rollback notes.

## 16. Adding a connector instance after plugin installation

Once the plugin is discovered, create a connector instance via the REST API. Example source connector config:

```bash
curl -X POST http://connect-1:8083/connectors \
  -H 'Content-Type: application/json' \
  -d '{
    "name": "orders-db-source",
    "config": {
      "connector.class": "io.confluent.connect.jdbc.JdbcSourceConnector",
      "connection.url": "jdbc:postgresql://db:5432/orders",
      "connection.user": "${file:/opt/connect-secrets/db.properties:username}",
      "connection.password": "${file:/opt/connect-secrets/db.properties:password}",
      "mode": "timestamp",
      "timestamp.column.name": "updated_at",
      "topic.prefix": "db-orders-",
      "tasks.max": "2"
    }
  }'
```

The connector class must exist on the worker and the config must match the plugin version. Secret expressions only work if the corresponding `ConfigProvider` is installed and declared in the worker config. Never send real passwords in shell history or store connector configs containing plaintext secrets if the cluster lacks appropriate protections.

Check status:

```bash
curl -s http://connect-1:8083/connectors/orders-db-source/status
```

The REST API creating a connector instance does not install the plugin. If the class has not been discovered, the request will fail reporting that the connector class cannot be found.

## 17. Managing plugins beyond connector classes

Kafka Connect can be extended with various plugin types, not just source/sink connectors:

| Plugin type | Role |
|---|---|
| Source/Sink Connector | Reads data from external systems into Kafka or writes from Kafka to external systems |
| Converter | Converts keys/values between bytes and representations like JSON/Avro |
| Single Message Transform (SMT) | Transforms individual records within the Connect flow |
| `ConfigProvider` | Retrieves configs/secrets from external sources via supported mechanisms |
| Other predicates/extensions | Adds conditions or capabilities per Kafka Connect version/plugin API |

Not all plugin types appear in `GET /connector-plugins`; that endpoint focuses on listing connector plugins. Verifying converters, SMTs, or `ConfigProvider` implementations may rely on startup logs, worker configurations, and how the components are exercised.

The plugin path can hold multiple runtime-supported plugin types. Versions and dependencies must be controlled for all extension components, not just connector classes.

## 18. Troubleshooting unrecognized plugins

| Symptom | Possible cause | Resolution |
|---|---|---|
| `GET /connector-plugins` lacks connector class | Plugin not in `plugin.path`, wrong layout, or worker not restarted | Check worker config, filesystem, read permissions, and restart |
| Only one worker sees the plugin | Plugin installed on only one node or inconsistent image/volume | Query each worker directly and synchronize deployment artifacts |
| `ClassNotFoundException` | Missing JAR/dependency or archive extracted incorrectly | Install all dependencies with proper vendor package layout |
| `NoClassDefFoundError` | Dependency missing when class is used at runtime | Inspect JARs, classpath/plugin logs, and version matrix |
| `NoSuchMethodError` | Binary incompatibility between connector and dependency | Use vendor-supported dependency version; remove duplicate/conflicting JARs |
| `LinkageError` or `ClassCastException` | Duplicate classes across classloaders or improper bundling of Connect API | Separate plugin directories; do not bundle mismatched API/runtime |
| Connector class found but task `FAILED` | Plugin discovered, but config, credentials, or external system failed | Inspect connector/task trace, validate config, check external system |
| Slow worker startup after adding plugin | Too many JARs, overly broad scan path, or slow dependency initialization | Narrow `plugin.path`, remove unused artifacts, check startup logs |
| Inconsistent task behavior after upgrade | Workers running different plugin versions | Pause connector, synchronize all workers, re-verify plugin lists |
| REST validation passes but task still fails | Validation checks configuration syntax, not runtime dependencies/network | Check credentials, DNS, firewall, drivers, and external system |

## 19. Ordered diagnostic procedure

When a connector class does not appear or tasks fail, inspect in order:

1. Identify the worker handling the request/task and its corresponding REST address.
2. Read the worker's effective `plugin.path`.
3. Verify the plugin directory exists, the worker user has read access, and required JARs are present.
4. Verify archive layout, manifests, and dependencies against plugin documentation.
5. Read startup logs for discovery errors, classloading errors, or version mismatches.
6. Call `GET /connector-plugins` directly on every worker and compare classes/versions.
7. Call the config validation endpoint for the connector class.
8. Inspect connector/task status and runtime error traces.
9. Verify external system connectivity, drivers, secret providers, and Kafka ACLs.
10. If plugins were just changed, confirm every worker has restarted and runs the identical plugin set.

Distinguish discovery errors from task runtime errors. If the class is absent from the plugin list, focus on installation, path, and classloaders. If the class is present but tasks fail, focus on connector configuration, runtime dependencies, external systems, and access permissions.

## 20. Production checklist

**Installation:**

- Verify Kafka Connect runtime, Java version, and connector support matrix.
- Pin connector versions and dependencies; verify checksums/signatures.
- Place each plugin in its own directory, preserving vendor package layout.
- Declare `plugin.path` in worker config using absolute paths.
- Ensure the worker user can read all JARs and dependencies.
- Restart workers after installing or changing plugins.

**Classloader and security:**

- Do not mix dependencies of multiple plugins onto the shared classpath.
- Do not package a Kafka Connect API/runtime different from the worker's runtime.
- Only use plugins from trusted sources with vulnerability scanning/SBOM.
- Remember classloader isolation is not a security sandbox.
- Restrict filesystem, network, secret, and OS permissions of the worker.
- Separate Connect clusters if stronger security boundaries are required.

**Distributed cluster:**

- Install identical plugin classes/versions on all workers.
- Use identical image digests or artifact manifests.
- Call `GET /connector-plugins` directly on every worker.
- Verify the plugin set before allowing a new worker to join the cluster.
- Do not let multiple versions of the same connector class compete on a worker.

**Upgrade/rollback:**

- Review release notes, API compatibility, Java, and dependencies.
- Test source/sink offsets, converters, SMTs, and external systems in staging.
- Pause connectors or use blue/green per availability requirements.
- Update all workers in a controlled manner.
- Validate configs and inspect connector/task status after deployment.
- Retain old image/plugin versions and a rollback runbook.

## 21. Key takeaways

Kafka Connect plugins are installed on workers and discovered at worker startup via `plugin.path`. Each plugin should have its own directory and dependencies. Classloader isolation reduces library conflicts but is not a security sandbox: connector code still runs inside the JVM with worker permissions.

In distributed mode, any worker can receive tasks, so all workers must carry identical plugin sets and compatible versions. Query `GET /connector-plugins` directly on each worker to verify; use the config validation endpoint before creating connector instances. When upgrading, pin versions, test in staging, pause or switch clusters as planned, synchronize plugins across all workers, and keep old artifacts for rollback. Managing plugins as part of the worker image and release pipeline prevents discovery failures, dependency conflicts, and post-rebalance task failures.
