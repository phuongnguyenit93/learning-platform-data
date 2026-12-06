# Packaging Image, Configuration, and Broker Data Independently

> **Chapter:** Operations  
> **Scope:** Packaging and deploying Apache ActiveMQ Classic/Artemis in containers so that the **image holds an immutable runtime**, **configuration is managed separately**, **broker data is persisted independently**, and **secrets have their own lifecycle**. This guide focuses on directory structure, storage paths, Docker Compose/Kubernetes, backup/restore, upgrades, and rollbacks. Do not use a shared data volume across multiple active brokers.

## 1. Why Separate Image, Config, and Data?

A broker has three types of assets with different lifecycles:

1. **Image/runtime:** broker binaries, JRE, libraries, startup scripts, and OS users/permissions. This component needs to be versioned, scanned, and promoted across environments.
2. **Configuration:** `broker.xml` or `activemq.xml`, acceptors/connectors, queue/address policies, persistence settings, security policies, log levels, and resource limits. Configuration requires review, version control, and controlled changes.
3. **Data:** persistent messages, journals, bindings, paging, large messages, KahaDB index/store, transaction recovery, and metadata. Data must outlive containers and images.

**Secrets** (passwords, keystore private keys, certificate key passwords) are the fourth layer: provisioned, permissioned, audited, and rotated separately. Do not bake them into the image or repository.

~~~mermaid
flowchart TB
    I["OCI Image\nBroker binary + JRE + startup"] --> R["Broker Container"]
    C["Config version\nbroker.xml / activemq.xml"] -->|"read-only mount"| R
    S["Secrets\npassword / keystore / cert"] -->|"protected mount"| R
    D[("Persistent data volume\njournal / KahaDB / paging")] <-->|"read + write"| R
    L["Logs / metrics / traces"] <-->|"stdout / collector"| R
~~~

When deploying a new image, the container can be replaced. **The data volume remains preserved**; configuration is mounted by approved version; secrets are injected from a secret manager. When changing configuration, there is no need to rebuild the broker binary image. When upgrading the broker version, you should not simultaneously make uncontrolled changes to data layout and security.

### 1.1. What Happens If All Three Are Combined in the Container Filesystem?

| Practice | Consequence |
|---|---|
| Broker writes journal to the container's writable layer | Deleting/replacing the container can lose persistent messages |
| Copying `broker.xml` into the image and editing it directly inside the container | Replacing the container loses edits; no reproducible config source |
| Baking passwords/private keys into the image | Secrets persist in image layers, registry, cache, and build history |
| Mounting the same data directory into multiple active brokers | Two processes can write to the same store, causing corruption or lock violations |
| Upgrading the image and deleting the volume at the same time | Cannot distinguish a runtime error from data loss |
| Backing up by copying store files while the broker is actively writing | Snapshot may be inconsistent across journal/index/metadata |

**Operational goal:** be able to replace containers, redeploy configuration, and rotate secrets without accidentally deleting broker data.

## 2. Directory Contract of a Broker Instance

An easy-to-understand layout for a single instance:

~~~text
/opt/broker/                 # runtime belonging to the image, contains no message state
  bin/
  lib/
  ...

/etc/broker/                 # config mounted read-only
  broker.xml                 # Artemis
  activemq.xml               # Classic
  login.config               # if using JAAS

/run/secrets/broker/         # secret mount, read-only
  jms-user
  jms-password
  keystore.p12
  keystore-password
  truststore.p12

/var/lib/broker/             # instance-specific persistent volume
  journal/
  bindings/
  paging/
  large-messages/
  kahadb/

/var/log/broker/             # logs if not writing to stdout
~~~

This is an **organization-defined deployment layout**, not a mandatory path for both brokers. You must map to the exact paths that the actual distribution/image and config use. Some images place the Artemis instance at `/var/lib/artemis-instance`; Classic distributions typically use `$ACTIVEMQ_HOME/conf` and `$ACTIVEMQ_DATA`. Check the image contract before mounting.

| Component | Lifecycle | Storage Method |
|---|---|---|
| Broker binary/JRE | Follows image release | OCI image, tag + digest |
| `broker.xml`/`activemq.xml` | Follows config release | ConfigMap, bind mount, or config artifact |
| JAAS/user store/keystore | Follows secret/certificate version | Secret manager/secret volume |
| Journal/KahaDB/paging | Follows broker data lifecycle | Persistent volume/disk |
| Logs | Follows retention/observability | stdout/stderr or separate log volume |
| Metrics/traces | Follows monitoring platform | Exporter/collector, not inside the journal |

Do not mount the entire `/opt/broker` or the entire broker instance onto a single PVC if the goal is to separate lifecycles. Mounting the whole directory can shadow binaries/configs inside the image and make upgrades unpredictable.

## 3. Image: Immutable, Clearly Identified, and Reproducible

A broker image should contain:

- A verified, compatible broker version and JRE.
- Necessary runtime libraries and startup/health scripts.
- Non-root OS user/group if supported by the image.
- Release metadata, SBOM, scan results, and source provenance.
- No message data, production-specific environment settings, passwords, or private keys.

### 3.1. Pin Images by Version and Digest

Compose example using an image reference variable:

~~~yaml
services:
  broker:
    image: ${BROKER_IMAGE:?set an immutable broker image reference}
~~~

The production value should include a specific version and **digest**:

~~~text
BROKER_IMAGE=registry.example.internal/messaging/artemis:2.37.0@sha256:<approved-digest>
~~~

The digest string is a placeholder; replace it with the actual digest provided by the registry/build pipeline. Tags help humans read versions; digests pin the exact artifact. Do not use `latest` for production because the same manifest may pull a different image on a subsequent deployment.

For Classic and Artemis, build/promote two separate image artifacts. Do not pack both brokers into one image and select the provider via an environment variable; their binaries, config schemas, client compatibility, and data formats differ.

### 3.2. Minimal Wrapper Dockerfile When Standardizing Metadata

If an organization needs an image promotion layer to attach metadata or policy, a wrapper can be created from a pinned broker image:

~~~dockerfile
ARG BROKER_BASE_IMAGE
FROM ${BROKER_BASE_IMAGE}

LABEL org.opencontainers.image.title="messaging-broker-runtime"
LABEL org.opencontainers.image.description="Pinned broker runtime; config and data are external"
~~~

Build with the approved base image:

~~~bash
docker build \
  --build-arg BROKER_BASE_IMAGE="registry.example.internal/base/artemis:2.37.0@sha256:<digest>" \
  -t registry.example.internal/platform/artemis-runtime:2.37.0 .
~~~

This Dockerfile intentionally does not COPY broker config, secrets, or data into the image. If a custom entrypoint/health script is needed, only add operational scripts containing no production environment details; verify UID, file permissions, signal handling, and health semantics of the base image before overriding the entrypoint.

**Do not use** build arguments for passwords or private keys: build args can appear in metadata/cache/history depending on the builder. Secrets must be provided at runtime via secret integration.

## 4. Artemis: Separating broker.xml from Journal and Paging Data

Artemis stores multiple types of data. For a single broker instance:

- **Bindings:** metadata about addresses/queues/bindings.
- **Journal:** persistent messages and transaction records per journal configuration.
- **Paging:** data when an address exceeds its memory limit and enters paging.
- **Large messages:** large bodies stored separately via the large-message mechanism.
- **Configuration:** `broker.xml`, `bootstrap.xml`, `login.config`, and logging config belong to instance configuration.

In `broker.xml`, set data directories to absolute paths on a separate volume. Example fragment inside `<core>`:

~~~xml
<core xmlns="urn:activemq:core">
  <name>artemis-a</name>
  <persistence-enabled>true</persistence-enabled>

  <bindings-directory>/var/lib/broker/artemis-a/bindings</bindings-directory>
  <journal-directory>/var/lib/broker/artemis-a/journal</journal-directory>
  <paging-directory>/var/lib/broker/artemis-a/paging</paging-directory>
  <large-messages-directory>/var/lib/broker/artemis-a/large-messages</large-messages-directory>

  <journal-type>NIO</journal-type>
  <!-- Acceptor, address, security, limits configurations... -->
</core>
~~~

This is a **fragment**, not a complete `broker.xml`. When integrating into the real file, keep the proper namespace and element ordering according to the Artemis version's XSD. `NIO` is the portable choice; if using `ASYNCIO`, the image/host needs native libraries and a compatible kernel/filesystem.

All paths above must reside on broker A's data volume. Do not let any directory fall back to the writable layer because of a forgotten mount.

### 4.1. One Broker Instance, One Independent Data Volume

Volume mount example:

~~~yaml
services:
  artemis-a:
    image: ${ARTEMIS_IMAGE:?set approved image digest}
    volumes:
      - ./config/artemis-a/broker.xml:/var/lib/artemis-instance/etc/broker.xml:ro
      - artemis-a-data:/var/lib/broker/artemis-a
      - ./secrets/artemis-a:/run/secrets/broker:ro
    stop_grace_period: 60s

volumes:
  artemis-a-data:
~~~

This example assumes the image places instance config at `/var/lib/artemis-instance/etc`; data directories are configured with absolute paths as in the fragment above. If the image uses a different instance path, mount the exact path that startup/bootstrap actually reads.

Do not mount `artemis-a-data` into two active brokers. Broker A and B need separate data directories, node identities, and storage lifecycles. Cluster forwarding is not a reason to share a journal.

### 4.2. Not Every File in the Instance Is Data

There is no need to put the entire `etc/` directory onto a PVC. Doing so would cause old configs to persist across image upgrades and could shadow new default configurations of a newer version. Only mount **managed configuration files**, keep data on a separate volume, and keep secrets on a separate mount.

If the image entrypoint auto-generates `broker.xml` on first startup, determine the bootstrap mechanism: the read-only config mount must exist when the entrypoint needs to read it; do not let the entrypoint attempt to write to a ConfigMap or read-only file.

## 5. Classic: Separating activemq.xml from KahaDB

ActiveMQ Classic commonly uses the KahaDB persistent store. Configure KahaDB to explicitly point its directory to a persistent volume:

~~~xml
<broker xmlns="http://activemq.apache.org/schema/core"
        brokerName="classic-a"
        persistent="true">

  <persistenceAdapter>
    <kahaDB directory="/var/lib/broker/classic-a/kahadb"/>
  </persistenceAdapter>

  <!-- transportConnectors, destinationPolicy, systemUsage,
       plugins, and other broker elements -->
</broker>
~~~

This is an `activemq.xml` fragment; keep other elements/configurations and the schema of the exact Classic release. `directory` must be a mounted persistent path, not a temporary directory inside the container.

Classic may also store scheduler/job metadata or plugin state in other directories depending on configuration. Inventory **every enabled store**, not just KahaDB, before deciding which volumes require backup.

### 5.1. Classic Container Mapping Example

~~~yaml
services:
  classic-a:
    image: ${CLASSIC_IMAGE:?set approved image digest}
    volumes:
      - ./config/classic-a/activemq.xml:/opt/activemq/conf/activemq.xml:ro
      - classic-a-data:/var/lib/broker/classic-a
      - ./secrets/classic-a:/run/secrets/broker:ro
    stop_grace_period: 60s

volumes:
  classic-a-data:
~~~

This example assumes the image places configuration at `/opt/activemq/conf`; this path must match the actual image. `activemq.xml` must point KahaDB to `/var/lib/broker/classic-a/kahadb` (or the corresponding path inside the data volume). Do not mount `/var/lib/broker/classic-a` while leaving KahaDB writing to `$ACTIVEMQ_HOME/data` in the writable layer.

### 5.2. Do Not Copy a Running KahaDB Like Ordinary Files

KahaDB has a journal, index/lock, and file lifecycle. Copying the directory while the broker is actively writing can produce an inconsistent snapshot. Use a supported backup/snapshot procedure, perform a clean broker stop, or take a consistent storage snapshot per the version's guidance. Backups must include the metadata/config needed to restore with the same store version.

## 6. Configuration and Secrets: Mounted Separately, Read-Only

Configuration generally should not contain private secrets. You can manage `broker.xml`/`activemq.xml` as code, review and version it, and mount it read-only into the container. Secrets are provisioned separately:

~~~text
config/
  artemis-a/
    broker.xml
    logging.properties
  classic-a/
    activemq.xml
    login.config

secrets/                 # do not commit to Git
  artemis-a/
    jms-user
    jms-password
    broker-keystore.p12
    broker-keystore-password
  classic-a/
    jms-user
    jms-password
    broker-keystore.p12
    broker-keystore-password
~~~

Filenames are example conventions. The broker only reads secret files if the security/SSL configuration actually references them. Do not assume the broker automatically supports `${ENV_VAR}` syntax or automatically reads every file in `/run/secrets`.

### 6.1. Classic User Store/JAAS and Artemis Security

Classic can use JAAS, properties login modules, LDAP, or plugins. Artemis also has JAAS/security domains, properties login modules, or LDAP. Exact configuration depends on version and backend; **separate user/role files containing passwords from the image**, providing files via secret mounts or integrating an identity provider.

Secret file permissions should allow read access only for the broker UID/GID. Do not grant read access to every container in the same pod/task. Do not log the contents of `users.properties`, `roles.properties`, keystores, or environment dumps.

### 6.2. Configuration Changes Require Controlled Rollout

- Some properties can be reloaded; some require restarting the broker or listener.
- Mounting a ConfigMap read-only does not mean the broker automatically reloads the file.
- If mounting a file via `subPath`, updating the ConfigMap typically does not update the file contents inside an existing container; a pod/container rollout is required.
- Tag each config change with a version/hash, review the diff, test in staging, and then roll out.
- Do not change `broker.xml` and broker data format in the same upgrade without a migration/rollback plan.

## 7. Docker Compose: Three Independent Mount Types

Example deployment of an Artemis node in a lab/staging environment:

~~~yaml
services:
  artemis:
    image: ${ARTEMIS_IMAGE:?set approved image ref}
    restart: unless-stopped
    ports:
      - "61616:61616"
    volumes:
      # Configuration: read-only, managed by pipeline.
      - ./config/artemis/broker.xml:/var/lib/artemis-instance/etc/broker.xml:ro

      # Data: persistent, outlives the container.
      - artemis-data:/var/lib/broker/artemis-a

      # Secrets: mounted read-only, outside the image/config repo.
      - ./runtime-secrets/artemis-a:/run/secrets/broker:ro

    stop_grace_period: 60s

volumes:
  artemis-data:
~~~

Compose only creates the mounts; it **does not automatically make the broker read secrets** or create the right data paths. `broker.xml` must set journal/bindings/paging/large-message directories matching the volume mounts. Ports, acceptors, and health checks must match the actual config.

A `.env` file used to pass `ARTEMIS_IMAGE` should contain non-secret image references; do not use `.env` as a production password store. For secrets, prefer Docker secrets/secret manager integration; bind mounts in this example are only for lab/staging with strict filesystem permissions.

### 7.1. Separating Config Releases from Image Releases

A release can be represented as:

~~~text
broker-runtime:  artemis 2.37.0 @ sha256:...
broker-config:   artemis-a-config v12
broker-secrets:  secret versions user-v8 / tls-v4
broker-data:     volume artemis-a-data (unchanged when deploying config)
~~~

When changing `broker.xml`, bump the config version and roll out. When rotating passwords/certificates, bump the secret version and perform rotation. When upgrading the broker, promote the new image after data compatibility testing. **Do not build a new image just to change a queue policy**, and do not delete the volume just to "reinstall the broker."

## 8. Kubernetes: ConfigMap, Secret, and PVC Have Different Lifecycles

A StatefulSet is the appropriate choice when stable network identity and per-ordinal dedicated volumes are needed. Condensed example for **a single Artemis replica**:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: artemis-a-config-v12
data:
  broker.xml: |
    <!-- Reviewed broker.xml content matching image/version -->
---
apiVersion: v1
kind: Service
metadata:
  name: artemis
spec:
  clusterIP: None
  selector:
    app: artemis
  ports:
    - name: core
      port: 61616
      targetPort: 61616
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: artemis
spec:
  serviceName: artemis
  replicas: 1
  selector:
    matchLabels:
      app: artemis
  template:
    metadata:
      labels:
        app: artemis
    spec:
      containers:
        - name: broker
          image: registry.example.internal/messaging/artemis:2.37.0@sha256:<digest>
          ports:
            - name: core
              containerPort: 61616
          volumeMounts:
            - name: config
              mountPath: /var/lib/artemis-instance/etc/broker.xml
              subPath: broker.xml
              readOnly: true
            - name: data
              mountPath: /var/lib/broker/artemis-a
            - name: secrets
              mountPath: /run/secrets/broker
              readOnly: true
      volumes:
        - name: config
          configMap:
            name: artemis-a-config-v12
        - name: secrets
          secret:
            secretName: artemis-a-secret-v8
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes: ["ReadWriteOnce"]
        resources:
          requests:
            storage: 50Gi
~~~

This is an illustrative manifest; you need to supply the real `broker.xml` ConfigMap, Secret, storage class, resource limits/requests, security context, probes, and service ports per your environment. The config path assumes instance path `/var/lib/artemis-instance`; it must match the image. Data paths in `broker.xml` must reside under `/var/lib/broker/artemis-a`.

**Note:** the example uses `subPath`, so ConfigMap updates do not automatically replace the file in running pods. Version-name the ConfigMap (`v12`) and update the reference to trigger a controlled rollout. PVC `ReadWriteOnce` is only a storage access mode, not a full HA or fencing mechanism.

### 8.1. Why StatefulSet Instead of Deployment for a Broker with Local Store?

StatefulSet provides stable pod identity/ordinal and bound PVCs. It **does not automatically create a cluster, replication, or backups**. If running multiple replicas, each node must be configured with its own node identity, proper connectors/acceptors, separate data volume, and a designed cluster/HA policy. Do not scale a single broker image to `replicas: 3` and mount the same PVC across all three.

## 9. Every Active Broker Must Have Its Own Data Directory

Example of two Artemis nodes A/B:

~~~text
artemis-a:
  image: artemis@sha256:...
  config: artemis-a/broker.xml
  secret: artemis-a-secrets
  data: pvc-artemis-a

artemis-b:
  image: artemis@sha256:...
  config: artemis-b/broker.xml
  secret: artemis-b-secrets
  data: pvc-artemis-b
~~~

Classic follows the same principle: each active broker has its own store. Nodes exchange messages via cluster bridge/load balancing, or participate in an explicit HA design. **Do not share a single KahaDB or Artemis journal path across multiple active broker processes** to save disk space.

HA modes such as shared store or replication are specialized architectures that must follow broker and storage lock/fencing/primary-backup rules. Do not assume that two StatefulSet replicas can mount the same volume and safely elect a single writer on their own.

## 10. Health Checks: Liveness Is Different from Readiness

An open TCP port does not mean the broker is ready to serve business traffic. Distinguish:

- **Liveness:** process/VM is alive and not deadlocked; if it fails repeatedly, the orchestrator may restart it.
- **Readiness:** the broker has loaded config, opened acceptors, its store is ready, and it can accept traffic according to policy.
- **Business probe:** a client attempts to authenticate and operate on a permitted test/management queue; run in a controlled way to avoid generating junk messages.

Do not make health checks depend on an unrelated external system (such as an unrelated DB) causing continuous broker restarts. Probes need short timeouts, reasonable intervals, dedicated test credentials, and must not log secrets.

For a broker cluster, readiness may differ between "node is listening" and "cluster topology is formed." If producers are routed to a node before the cluster is ready, messages may be stored locally and forwarded later; tests and SLOs need to define this clearly.

## 11. Logging and Observability Should Not Share the Journal Volume

Prefer logging to stdout/stderr for runtime collection, or use a dedicated log volume with retention. Do not write operational logs to the same partition/directory as the journal if avoidable; sudden log growth must not fill the disk holding the message store.

| Signal | What You Need to Know |
|---|---|
| Queue/address pending count | Is backlog growing or shrinking? |
| Delivering/in-flight count | How many unacknowledged messages are consumers holding? |
| Oldest message age | How old is the longest-waiting job? |
| Producer send errors/latency | Is the broker/cluster rejecting or slowing down? |
| Consumer count/reconnects | Is the worker pool active? |
| Redelivery/DLQ | Are there poison messages or crash loops? |
| Journal/KahaDB disk usage | Is the store nearing capacity? |
| Paging/large-message usage | Is an address offloading data to disk? |
| Open files/file descriptors | Is the process approaching OS limits? |
| Certificate expiry/auth failures | Are there issues with security rotation? |

Set alerts based on capacity and growth rate, not just a fixed threshold. Having 20% free volume space may already be too late if producers are generating backlog rapidly.

## 12. Backup/Restore: Broker Data Is Not an Arbitrarily Reconstructible Cache

Persistent messages, transaction records, bindings, and metadata require consistency. Proper backup must determine:

1. Which stores are active (Artemis journal/bindings/paging/large messages; Classic KahaDB and any auxiliary stores).
2. Which backup/replication/snapshot methods the broker supports in the current version.
3. Whether snapshots are consistent across multiple directories/volumes.
4. Which config and secret versions are needed to open the backed-up store.
5. Whether it can restore into the same broker version or requires migration.
6. RPO/RTO, retention, encryption, and backup access controls.

**Do not copy individual journal/KahaDB files while the broker is actively writing** and call it a valid backup. Use a clean broker stop, supported backup tools, or consistent storage snapshots per official version guidelines. When snapshotting multiple volumes, a common consistency point is required.

### 12.1. Restore Tests Must Run Periodically

- Produce a batch of messages with identifiable business IDs.
- Commit the producer and record the expected message count.
- Perform backup per the runbook.
- Restore into an isolated environment, preventing production producers from connecting.
- Start the compatible broker version/config.
- Consume/reconcile bodies, headers/properties, and transaction state as required.
- Measure restore duration; record any lost/duplicate message count.
- Only when the restore test succeeds should the backup be considered usable.

A backup sitting on object storage that has never been restored **is not proof of recoverability**.

## 13. Upgrading Image and Config While Keeping Data Safe

Upgrade procedure:

1. Pin the new image by version + digest; read release notes and check store/protocol/client compatibility.
2. Take a consistent data backup; test restoring on a copy.
3. Review config diffs and default value changes in `broker.xml`/`activemq.xml`.
4. Run the new broker against a **data copy** in staging—do not test on the production volume.
5. Run smoke tests: connect, send/consume persistent messages, transactions, redelivery, DLQ, management/metrics.
6. Choose a maintenance/rolling strategy suitable for HA; do not restart all nodes simultaneously if the design requires a node to stay serving.
7. After the new node is healthy, verify queue counts, journal, DLQ, and client reconnects.
8. Only clean up old images/configs after the rollback window expires.

### 13.1. Image Rollback Is Not Always Simple

A broker may upgrade its store or metadata in a **non-backward-compatible** way. Once the new version has written to the data volume, reverting to the old image may fail to start or misread state.

A safe rollback typically involves:

- Stopping/isolating the new broker.
- Preserving the failed volume for investigation—do not delete it.
- Restoring the **pre-upgrade snapshot** onto a new/controlled volume.
- Running the old image/config version matching the snapshot.
- Reconciling messages sent by producers or processed by consumers during the cutover window using business IDs/outbox/inbox.

**Do not** simply swap back the old image tag and mount a volume already mutated by the new version without checking compatibility.

## 14. Resource Limits and Disk: Broker State Must Be Accounted for Like Data

Brokers use heap, direct/native memory, file descriptors, and disk I/O. When containerizing:

- Set memory limits large enough for heap **plus** native/direct buffers, thread stacks, and OS page cache per workload.
- Do not set heap equal to the entire container memory limit.
- Set CPU requests/limits based on measured latency/throughput; excessive throttling slows down journal/dispatch.
- Ensure volumes provide sufficient IOPS/throughput for persistence SLAs.
- Monitor disk space, inodes, journal growth, paging, and large-message usage.
- Set `ulimit`/file descriptors according to actual connections/queues/files.
- Do not use ephemeral container filesystems for persistent stores.
- Do not let logs or dumps fill the data volume.

A broker can block when disk is full or the journal is slow. A container remaining `Running` does not mean the broker is still serving producers/consumers normally.

## 15. Hands-On Practice: Verifying Three Independent Lifecycles

### Exercise A — Replace Container, Preserve Data

1. Use a pinned broker image, configure a durable queue and KahaDB/Artemis journal on a dedicated volume.
2. Send 10 persistent messages and commit the transaction.
3. Record business IDs and queue count.
4. Cleanly stop the container; delete/recreate the **container**, without deleting the volume.
5. Start the new container with the same image/config/data volume.
6. Consume all 10 messages and reconcile IDs.

**Conclusion:** data is stored outside the writable layer. This test does not prove HA or disk failure recovery.

### Exercise B — Change Config Without Rebuilding Image

1. Keep the same image digest.
2. Change a config version (e.g., `redistribution-delay`, acceptor, or log level) in the config artifact.
3. Deploy the new mount/config version and restart/reload per semantics.
4. Verify the broker's effective config.
5. Check that the image digest is unchanged and the data volume remains intact.

**Conclusion:** config has a lifecycle independent of the binary image.

### Exercise C — Rotate Secrets Without Baking Into Image

1. Provision secret version B via the secret manager/secret volume.
2. Recreate broker/client connections using the supported mechanism.
3. Test fresh authentication with B; after cutover, testing A must fail.
4. Verify image layers and the config repo contain no secrets.
5. Audit-log the deployed secret version.

**Conclusion:** secrets have their own lifecycle and access control.

### Exercise D — Separate Volumes for Two Brokers

1. Run two active brokers A/B with separate PVCs/data directories.
2. Send one batch to A and a different batch to B.
3. Verify each store has its own owner/process.
4. Cluster-forward messages per config and reconcile business IDs.
5. Verify no two processes open the same journal/KahaDB directory.

**Conclusion:** cluster message flow does not mean sharing a persistent store.

## 16. Pre-Production Checklist

- [ ] Broker image pinned by version + digest, with scan/SBOM/provenance?
- [ ] Image contains no message data, passwords, private keys, or production configs?
- [ ] `broker.xml`/`activemq.xml` versioned, reviewed, and mounted read-only?
- [ ] All actual storage paths reside on mounted persistent volumes?
- [ ] Artemis separates bindings/journal/paging/large messages?
- [ ] Classic KahaDB (and auxiliary stores if any) uses durable storage?
- [ ] Secret mounts separated, read-only, with ownership/rotation/audit?
- [ ] Broker runs non-root with appropriate UID/GID and file permissions?
- [ ] Each active broker has its own data directory/PVC; no arbitrary shared writers?
- [ ] Logs, metrics, and traces do not consume the journal volume?
- [ ] Liveness/readiness probes accurately reflect broker state?
- [ ] Resource limits, disk/IOPS, file descriptors, and memory tested?
- [ ] Consistent backups taken, restore-tested, with defined RPO/RTO?
- [ ] Upgrade tested on a data copy, with rollback snapshot and reconciliation plan?
- [ ] Verified container replacement preserving data, config updates without image rebuild, and independent secret rotation?

## 17. Conclusion

A well-packaged broker has an **immutable image**, **configuration managed as code**, **secrets provisioned with their own lifecycle**, and a **data store on a persistent volume**. ActiveMQ Artemis needs to separate bindings, journal, paging, and large messages; ActiveMQ Classic needs to place KahaDB on durable storage. Paths must be explicitly configured and mapped accurately to the actual container image.

Replacing a container must not lose messages; changing configuration must not require rebuilding the binary image; rotating secrets must not leave private keys/passwords in the registry. Each active broker has its own data store, while HA/replication/shared-store are specialized designs with explicit lock/fencing and failure models. Backups must be consistent and restorable; upgrades must be tested on a data copy before touching production volumes.

When the three lifecycles—image, config, and data—are cleanly separated, operations teams can release reproducible brokers, make controlled configuration changes, and recover data without relying on the container's writable layer.
