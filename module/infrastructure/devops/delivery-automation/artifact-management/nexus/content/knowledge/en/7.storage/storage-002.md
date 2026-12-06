# Distinguishing Embedded H2 from External PostgreSQL in Sonatype Nexus Repository

## 1. The Nexus Storage Problem

Sonatype Nexus Repository is a service for managing and distributing artifacts in the build/release pipeline: Maven JARs/POMs, npm packages, Docker/OCI images, and many other formats. When installing Nexus, operations teams cannot simply pick a disk size—they must also understand the **database storing metadata** and the **blob store storing artifact content**. These two layers must stay consistent so Nexus can locate, authorize, download, and clean up artifacts properly.

For Nexus Repository 3 versions and editions that support them, the two database options typically evaluated are **embedded H2** and **external PostgreSQL**.

- **Embedded H2** runs inside the same Nexus process and typically persists database data as files on Nexus-managed storage.
- **External PostgreSQL** is an independent database process/service; Nexus connects over the network and uses that database to store application-managed data.

**Core point:** Using PostgreSQL does not mean JARs, npm tarballs, or Docker layers move into PostgreSQL tables; Nexus still stores, looks up, and serves them through the blob store mechanism. The database holds metadata and reference relationships to the content.

### Learning Objectives

After completing this lesson, you will be able to:

1. Explain where the metadata database and blob store sit in the Nexus architecture.
2. Distinguish lifecycle, failure domain, resource requirements, backups, and complexity between H2 and PostgreSQL.
3. Choose an initial deployment direction for learning environments, single-node setups, and systems needing operations/high availability.
4. Identify what to check before changing the database or upgrading Nexus.
5. Diagnose database-related symptoms without directly modifying Nexus internal data.

> **Version limit:** Eligibility for H2/PostgreSQL, configuration, license requirements, clustering/HA support, and database conversion paths **depend on the specific Nexus version, edition, and architecture**. Do not assume every Nexus release supports both options. This lesson explains principles and the decision-making process; before taking action in practice, check Sonatype documentation for your exact release.

## 2. Metadata and Blob Store Are Two Separate Layers

Consider a CI pipeline publishing a Maven artifact:

```text
com.example:checkout-api:2.4.0
  checkout-api-2.4.0.pom
  checkout-api-2.4.0.jar
```

Nexus may need to record details such as the repository holding the artifact, component coordinates, asset paths and properties, checksums, blob links, plus configuration, security, or operational task state. The **metadata database** enables Nexus to query and manage this information.

The binary content of POM files, JARs, or image components belongs to the **blob store** layer. A blob store can reside on a filesystem or a backend supported by the version/edition. A hosted or proxy repository can be assigned a blob store; a group primarily aggregates member repositories for client reads.

```mermaid
flowchart TB
    C["CI/CD, Maven, npm, Docker client"] --> N["Nexus Repository application"]
    N --> R["Repository logic: hosted / proxy / group"]
    R --> M["Metadata: component, asset, config, blob reference"]
    R --> B["Blob content: JAR, POM, npm tarball, image data"]
    M --> D{"Database backend"}
    D --> H["H2 embedded: same Nexus process"]
    D --> P["PostgreSQL: separate service"]
    B --> S[("Blob store: filesystem / supported backend")]
```

The diagram shows **two mutually alternative database options** in a single deployment—not that Nexus writes metadata simultaneously to both H2 and PostgreSQL. Internal physical relationships, metadata types, and paths depend on the product version.

| Data Type | Example | Primary Responsible Component |
| --- | --- | --- |
| Component/asset identity | Maven coordinates, asset path, managed properties | Nexus metadata/database |
| Content relationship | Internal reference from asset to blob | Metadata combined with blob store |
| Artifact bytes | JAR, npm package tarball, Docker/OCI content | Blob store |
| Application config and state | Repository settings, permissions, tasks, operational state | Nexus database/config depending on version |
| Deployment config files | Startup arguments, injected secrets, container/host settings | Deployment system; not stored wholly in database by default |

**Operational consequence:** Restoring only the blob store without matching metadata—or only the database without matching blobs—can leave Nexus seeing assets it cannot download, or holding blobs the application no longer links to. Backup/restore must therefore consider the **entire consistent storage system**.

## 3. How Does Embedded H2 Work?

**H2** is a relational database management system with an embedded mode. In the embedded H2 configuration supported by Nexus, the database engine runs inside the Nexus JVM/process. Persistent data is typically written to files in the Nexus data area, without depending on a separate database daemon.

```mermaid
flowchart LR
    U["Maven / npm / CI client"] --> NX["Nexus container / process"]
    subgraph Host["Host/container runtime"]
      NX --> H["Embedded H2 engine"]
      H --> F[("Database files on persistent storage")]
      NX --> BS[("Blob store")]
    end
```

### 3.1. Advantages

- **Fewer components to operate:** No need to deploy, configure networking, manage accounts, and monitor a separate PostgreSQL server just to start Nexus.
- **Easy to build learning or single-node environments:** Application and data lifecycles can be managed within the same persistent deployment model.
- **No network connection to the database:** One layer of network failure between Nexus and the DB is eliminated; filesystem, storage, and JVM resources still require monitoring.
- **Compact initial setup:** Suitable when the chosen Nexus version allows H2 and actual operational needs do not require another architecture.

### 3.2. Limitations and Responsibilities

- **Shared failure domain with the Nexus process/host:** Host, storage, or recovery failures can affect both the application and the database simultaneously.
- **Database consumes Nexus node resources:** Metadata volume, I/O contention, CPU, and memory can compete with repository and blob store processing.
- **Not a PostgreSQL server allowing external connections:** Not designed for multiple arbitrary Nexus processes to open H2 files concurrently to share a database.
- **Backups must be consistent:** Copying H2 files while Nexus is still writing may not yield a valid backup; use a backup method supported by Sonatype for your version and service state.
- **HA and scale limits depend on product support:** Do not assume mounting the same H2 directory into multiple pods creates a safe Nexus cluster.

### 3.3. Embedded H2 Does Not Mean Ephemeral In-Memory

H2 has multiple modes in its broader ecosystem. **Embedded H2 configured by Nexus for persistent storage** differs from an in-memory database that lives only for the process lifetime.

What happens when a Nexus container is deleted depends on where data resides:

| Data Configuration | Impact When Deleting/Recreating Container |
| --- | --- |
| H2 files and blob store reside on proper **persistent volume/storage** | Can continue to be used when a new container mounts the right data and a compatible version |
| Data resides on the container's ephemeral writable layer | Risk of losing metadata and artifacts when the container is removed |
| A new/empty volume is mounted by mistake | Nexus may initialize as a fresh system even though the old volume still exists |
| H2 files are manually edited/copied while Nexus is running | Risk of inconsistency, corruption, or unsupported state |

For example, Docker can mount `/nexus-data` to a named volume. **Do not infer exact H2 database file paths solely from the `/nexus-data` name:** file layout and storage mechanisms depend on the Nexus version; do not manually edit, move, or lock/delete DB files inside.

## 4. How Does External PostgreSQL Work?

**External PostgreSQL** is a database service independent of the Nexus process. Nexus connects to the database via the driver/protocol supported by the release. PostgreSQL can run on a dedicated VM, a managed database service, or a separate container/service; the word **external** refers to the **process/lifecycle boundary**, not necessarily a separate physical machine.

```mermaid
flowchart LR
    C["Clients / CI/CD"] --> NX["Nexus app service"]
    NX -->|Configured DB connection| PG["PostgreSQL service"]
    NX --> BS[("Blob store")]
    PG --> PD[("PostgreSQL persistent data / backup")]
    OPS["DB operations"] --> PG
    OPS --> PD
```

### 4.1. Architectural and Operational Advantages

- **Separated lifecycle:** DB patches, configuration, resources, logs, backups, and recovery can be managed independently along supported upgrade paths.
- **Mature operational tooling:** The PostgreSQL ecosystem supports monitoring connections, transactions, disk, replication, and backup/PITR when properly designed.
- **Resource isolation:** CPU, RAM, and storage can be dedicated to the DB, reducing direct resource contention on the Nexus node.
- **Fits architectures needing an independent database service:** In supported Nexus versions/editions, PostgreSQL may be a required component for certain production or HA topologies.

### 4.2. Trade-Off: Additional Operational Responsibility

- **Network and DNS dependencies:** Latency, packet loss, firewalls, TLS, connection pools, or PostgreSQL failover can affect Nexus requests.
- **Separate DB administration required:** Supported versions, schema/migrations, disks, WAL, backups, monitoring, vacuum, database permissions, and lifecycle.
- **Additional security boundary:** Requires least-privilege service accounts, a secret manager, TLS if deployment policies require it, and restricted network paths to the DB.
- **More complex backup coordination:** The database and blob store may sit on two different storage platforms; procedures must guarantee a consistent restore point.

**Important:** Having PostgreSQL, replication, or a managed database **does not automatically make Nexus HA**. Application high availability depends on a Sonatype-supported Nexus architecture, edition/license, application nodes, blob store, and database. Do not launch multiple independent Nexus instances pointing to the same PostgreSQL and blob store unless that topology is confirmed as supported.

## 5. Comparison Table: H2 vs. PostgreSQL

| Criterion | Embedded H2 | External PostgreSQL |
| --- | --- | --- |
| Engine location | Inside Nexus process/JVM | Separate DB service, connected over network |
| Where metadata is stored | Persistent database files managed by Nexus | PostgreSQL database on DB service storage |
| Where artifact bytes are stored | Nexus-configured blob store | Still a Nexus-configured blob store |
| Operational components | Few components, easy to start | Must also operate PostgreSQL and connectivity |
| Network dependency to DB | No separate DB network hop | Yes, even when DB is on the same host via service endpoint |
| Resource isolation | Shares resources with Nexus | Dedicated resources can be allocated to DB |
| Metadata backup | Per supported H2/Nexus backup method; watch write state | Per supported PostgreSQL backup workflow, coordinated with Nexus/blobs |
| Restore | Restore Nexus/H2 data together with matching blobs | Restore PostgreSQL and blobs at a consistent point |
| Monitoring | JVM/application, filesystem, database/storage errors | Adds availability, connections, queries, disk, WAL, replication/backup |
| Schema changes | Managed by Nexus during supported upgrades | Still managed by Nexus during upgrades; DB admin does not manually alter schema |
| Scaling model | Typically tied to single-process Nexus; limited by version/edition | Enables certain supported production topologies, but not sufficient alone for HA |
| Version/license dependency | Must verify H2 is supported | Must verify supported PostgreSQL version, entitlement, and configuration |

### Do Not Choose Using a Single Metric

"PostgreSQL is always faster than H2" or "H2 always fits every small load" are both oversimplifications. Performance depends on request rate, components/assets, read/write mix, storage latency, caching, JVM sizing, DB settings, networking, and background tasks. For production decisions, test with a **realistic workload**, including dependency resolution, artifact publishing, search, and maintenance.

A Nexus instance storing many large blobs with few metadata updates may have different bottlenecks from one storing millions of small assets. Therefore, **blob store capacity** and **metadata volume/activity** must be monitored as two distinct dimensions.

## 6. Real Data Flows with Maven, npm, and Docker

### 6.1. Publishing a Maven Hosted Artifact

Suppose CI publishes:

```text
Repository: maven-releases
Component: com.example:checkout-api:2.4.0
Assets: checkout-api-2.4.0.jar, checkout-api-2.4.0.pom
```

Logically, Nexus:

1. Receives the publish request through the Maven hosted endpoint after checking permissions.
2. Manages the asset's byte content in the blob store.
3. Writes/reconciles metadata about repository, component, asset, and storage references in the configured database.
4. Serves subsequent download or lookup requests using metadata and blobs.

H2 and PostgreSQL **change where database operations execute**, not the principle: users still publish/download through the Nexus repository endpoint. Pipelines do not need to know the H2 filename or PostgreSQL hostname to download a JAR.

### 6.2. npm Proxy and Group Repository

A developer runs `npm ci` through `npm-group`. The group can combine npm hosted and npm proxy repositories. When the proxy needs to fetch a package from upstream, Nexus can cache the package/metadata to serve future requests.

The metadata database helps the system manage proxy objects; cached package bytes sit in the blob store. If PostgreSQL is temporarily unreachable, **even packages already present in the blob store are not guaranteed to be served**, because the application still needs metadata and normal operational state.

### 6.3. Docker/OCI Registry

Docker images have manifests, tags, and layer/content blobs under the registry model. Nexus manages objects and links per the Docker/OCI format in the deployed release. Layer/manifest content is stored via the blob store mechanism; related metadata and state are managed by the application via the DB.

If you switch from H2 to PostgreSQL via a **supported migration workflow**, Docker clients still use the Nexus registry endpoint. That switch does not automatically grant new push/pull permissions, does not change image digests, and does not turn the registry into a PostgreSQL blob store.

## 7. Choosing by Deployment Needs

| Environment / Task | Initial Evaluation Direction | Conditions to Verify |
| --- | --- | --- |
| Personal lab, learning hosted/proxy/group, easily recreated data | Embedded H2 if supported by Nexus version | Persistent volume, minimal backup, host resources |
| Single-node Nexus serving a small team | H2 or PostgreSQL depending on operational needs and support | Real load, recovery requirements, permissions/cleanup, backup test |
| Organization standardized on PostgreSQL/managed DB | Evaluate external PostgreSQL | Supported version, latency, TLS/network, cost, DB operational owner |
| Need to separate DB from application | Evaluate PostgreSQL | DB permissions, connectivity, backups coordinated with blob store |
| Require HA, failover, multiple Nexus nodes | Start from a **Sonatype-supported** HA architecture | Edition/license, DB topology, shared storage, load balancer, migration, failover test |
| Migrating from an older Nexus release to a new one | Check upgrade and migration paths of the source version | Current DB may be OrientDB/H2/PostgreSQL; do not switch backend by changing one variable |

For example, if a team runs Nexus under Docker Compose with local named volumes:

- **H2 option:** The Nexus container uses a persistent volume for the data area and blob store. Fewer services, but requires a Nexus-supported backup/restore procedure.
- **PostgreSQL option:** The Nexus container connects to an independently running PostgreSQL instance, while the blob store is still configured separately. The system must monitor the application, database, network, and blob store.

Running a PostgreSQL service on the same VM as Nexus still counts as **PostgreSQL external to the Nexus process**, but it does not eliminate the VM-level failure domain. A production design must distinguish process separation, host separation, replicated DB, and full-service HA.

## 8. Identifying the Current Database Without Modifying Data

Before backing up, upgrading, or migrating, the first step is to **confirm the running configuration**, not guess the backend from image names, container names, or files on disk.

### 8.1. From UI/Logs and Supported Configuration

An administrator can:

1. Record the Nexus version/edition and installation method (container, VM, Kubernetes, etc.).
2. Check the database configuration/documentation supported by that deployment.
3. Inspect startup logs, database/health status, and configuration documentation published by Nexus itself.
4. Inspect volume mounts to locate the actual persistent data area.
5. For PostgreSQL, test connectivity to the approved DB service using read-only tools without printing credentials.

**Do not conclude:** "There is a PostgreSQL port 5432 on the same network, so Nexus is using PostgreSQL." That DB could belong to another application. Also avoid poking H2 files and editing, renaming, or deleting them to see how Nexus reacts.

### 8.2. Checking Container Mounts

If Nexus runs in Docker with container name `nexus3`, you can inspect mount details:

```bash
docker inspect nexus3 \
  --format '{{range .Mounts}}{{println .Type .Name .Source .Destination}}{{end}}'
```

This command only reads Docker metadata. It reveals persistent volumes/bind mounts, which is **not sufficient to confirm H2 vs. PostgreSQL**. A named volume for `/nexus-data` remains important in PostgreSQL deployments because Nexus still needs local data and configuration/blob stores depending on the design.

### 8.3. Checking PostgreSQL Network/Readiness

If operating external PostgreSQL and authorized to check, for example:

```bash
pg_isready -h pg.example.internal -p 5432 -d nexus -U nexus_app
```

This is a **basic PostgreSQL connection-acceptance check**; it does not confirm that Nexus has authenticated, that the database has the proper schema, that storage has enough capacity, or that the application is ready. Substitute the endpoint, DB name, and user for your real system. Check Nexus logs, actual connections, health, and controlled read/publish operations to confirm end-to-end.

Never pass passwords on the command line or commit configuration files containing secrets. Use a secret manager or credential-injection mechanism suited to your deployment.

## 9. Backup and Restore: The Most Critical Difference

The database and blob store must be restored together to a **consistent logical state**. If the two sides are backed up at different timestamps while writes are occurring, assets/components and blob references may no longer match.

```mermaid
flowchart TD
    R["Identify Nexus version / edition / backend"] --> M["Choose maintenance mode and supported backup method"]
    M --> DB["Back up metadata DB consistently"]
    M --> BS["Back up blob store consistently"]
    DB --> V["Ensure same logical recovery point"]
    BS --> V
    V --> T["Test restore in an isolated environment"]
    T --> A["Verify UI/API, components, assets, checksums"]
```

### 9.1. With Embedded H2

- Needs a database file backup mechanism **consistent with transactions** and application state; the exact method depends on what the Nexus version supports.
- **Do not use ad-hoc file copies of H2 files while Nexus is writing** and treat them as verified backups.
- Include the blob store, Nexus metadata/configuration, and necessary supporting resources; data in `/nexus-data` can contain more than just the database.
- For small lab exercises, stopping Nexus cleanly and taking a snapshot/copy per supported guidance can simplify consistency, but still check version/storage requirements.
- Test restore using an isolated copy, verifying artifacts and checksums; never point a test environment at active production data.

### 9.2. With External PostgreSQL

- Use a suitable PostgreSQL backup method (logical backup, physical backup/snapshot, PITR depending on RPO/RTO and platform), coordinated with the **blob store and Nexus state**.
- `pg_dump` can create a logical database backup, but **a PostgreSQL dump alone cannot restore all of Nexus** if the blob store is lost.
- PostgreSQL WAL/replication helps design DB recoverability, yet **does not automatically guarantee a matching point-in-time for the blob store**.
- DB accounts, certificates, secrets/config, and post-restore connection procedures must be preserved/restored per policy.
- Restores must be tested with a Nexus version supported for the database schema at snapshot time.

### 9.3. RPO, RTO, and Success Criteria

| Term | Operational Question | Related To |
| --- | --- | --- |
| **RPO** (Recovery Point Objective) | What is the maximum acceptable data loss after an incident? | Schedule and consistency of DB + blob backups |
| **RTO** (Recovery Time Objective) | How quickly must the service be restored? | Artifact volume, restore time, Nexus startup, DNS/network |
| **Restore verification** | After restoring, can the right artifacts be downloaded? | API, access permissions, components/assets, checksums, test pipelines |
| **Disaster recovery scope** | What happens if the Nexus host, DB, blob storage, or entire site is lost? | Backup location, secrets, configuration, and independent infrastructure |

A backup with a neat filename and timestamp that has never been successfully restored is not enough to prove system recoverability.

## 10. Switching H2 ↔ PostgreSQL and Upgrading Nexus

**Changing the database URL is not a migration.** If Nexus already has metadata in H2, pointing configuration to an empty PostgreSQL database will not automatically transfer users, repositories, components, assets, or blob relationships. The same holds in reverse, and not every conversion direction is supported by Sonatype.

In particular, older Nexus Repository 3 installations may originate from **OrientDB**, while other releases use H2 or PostgreSQL. Migration paths between databases and edition/version constraints can differ; do not mechanically apply OrientDB instructions to H2.

### 10.1. Migration Preparation Process

1. **Inventory:** Record Nexus version/edition, active database, blob stores, repository formats, plugins, component/asset counts, sizes, and dependent CI/CD operations.
2. **Verify upgrade path:** Check official documentation for the **exact source version, target version, edition, and database backend**. Verify PostgreSQL version requirements if PostgreSQL is the target.
3. **Plan downtime and rollback:** Define the maintenance window, write restrictions, RPO/RTO, and pre-change backup recovery plan.
4. **Full, consistent backup:** Include metadata/database, blob store, and required config/secrets. Test restore before migrating.
5. **Test in an isolated environment:** Using a properly secured data copy, run the **Sonatype-supported** migration tool/path per instructions and verify counts.
6. **Execute in production with monitoring:** Pause/gate CI writes as appropriate, run the procedure per official documentation, watch logs and errors, and avoid running two Nexus instances writing to the same data in parallel.
7. **Post-conversion verification:** Check all repositories, permissions, users, components/assets, checksums, Maven/npm/Docker downloads, and controlled test publishes.

### 10.2. Actions to Avoid

- Do not copy H2 DB files into a PostgreSQL directory expecting PostgreSQL to read them.
- Do not directly edit SQL tables/schemas or blob references to "switch backends" without a supported procedure.
- Do not run two Nexus instances of different versions writing to the same database/blob store thinking it will sync data.
- Do not automatically downgrade Nexus to an older image against a schema-migrated database without a supported downgrade path.
- Do not delete old data volumes before proving the new version serves everything and backups are restorable.

**Proper rollback** usually requires restoring **the paired database + blob store from before the change**, because the new Nexus version may have altered schemas and data on startup.

## 11. Security and Operational Observability

### 11.1. Embedded H2

- Restrict OS permissions on the Nexus data area; avoid sharing volumes with unfamiliar containers or processes.
- Monitor filesystem capacity, I/O latency, application logs, database/storage errors, and restart reliability after maintenance.
- Do not open database files with external tools while Nexus is running unless permitted by a product-supported procedure.
- Protect backups because metadata can contain configuration and sensitive details.

### 11.2. External PostgreSQL

- Use a **dedicated database and role for Nexus**, granted only the privileges required by the release documentation; avoid superuser for routine operations unless mandatory.
- Restrict network access to the DB, configure TLS/CA and secrets properly, and never log passwords or full connection strings.
- Monitor CPU/RAM, I/O, free disk, WAL, transactions, active/idle connections, max connections, query latency, and backup/replication status if applicable.
- Check connection pool parameters, timeouts, and connection count requirements for the Nexus version to avoid pool exhaustion at peak hours.
- Schedule PostgreSQL maintenance and upgrades according to the Nexus-supported version matrix; do not upgrade DB major versions on a generic schedule while ignoring app compatibility.

### 11.3. Monitoring Nexus from the User Perspective

Signals to measure together: API response times, asset download availability, Maven resolve errors, npm install, Docker pull/push, publish times, 5xx counts, Nexus logs, blob capacity, and database logs. The DB being "up" is only part of the picture; Nexus can still fail to serve artifacts if the blob store has errors, a repository is offline, or permissions are wrong.

## 12. Layered Incident Diagnosis

| Symptom | Possibly Involved Layer | Appropriate Check |
| --- | --- | --- |
| Nexus H2 fails to start after container restart | Persistent volume, file permissions, disk full, DB integrity, version compatibility | Check Nexus logs, proper data volume mount, storage metrics, backups; do not delete DB files |
| Nexus PostgreSQL reports connection refused/timeout | Network, DNS, firewall, PostgreSQL listener/service | Check endpoint, `pg_isready`, port, network policy, logs on both sides |
| PostgreSQL returns authentication/TLS error | Credentials, role, certificate, `pg_hba.conf`/network auth | Cross-check secrets and SSL/TLS policy, role privileges, cert chain without printing secrets |
| Connection pool exhausted, slow requests | PostgreSQL max connections, pool, transactions, increased load | Check DB and Nexus metrics, tune per documentation, evaluate workload |
| Metadata present but artifact download fails | Blob store, blob reference, checksum, or permissions | Check Nexus logs, blob store status, and download URL; do not edit metadata manually |
| Nexus runs but old repositories are missing | Pointed at wrong DB or wrong volume/storage; account lacks permissions | Verify backend configuration, exact database, data mount, and user |
| CI hits 401/403 after DB switch | Users/roles/realms, repo permissions, proxy/auth config | Compare security metadata and identity provider; do not blame PostgreSQL automatically |
| Disk full despite deleting many snapshots | Blob store cleanup/compact or DB/WAL growth | Distinguish database, WAL, and blob usage; track maintenance per version |
| Running multiple Nexus with H2 causes file lock errors | Multiple processes sharing an embedded DB | Stop unsupported configuration; choose a Sonatype-approved topology |
| After Nexus upgrade, old version cannot read DB | Schema migration/compatibility | Stop changes, check supported downgrade; restore pre-upgrade backup if needed |

### Suggested Investigation Flow

```mermaid
flowchart TD
    A["Maven/npm/Docker request fails"] --> B{"Is Nexus app available?"}
    B -- No --> C["Check startup, JVM, config, database connection, storage"]
    B -- Yes --> D{"Are metadata and repository queryable?"}
    D -- No --> E["Check DB backend, permissions, schema, logs, repo online"]
    D -- Yes --> F{"Can asset bytes be downloaded?"}
    F -- No --> G["Check blob store, path, auth, network, checksum"]
    F -- Yes --> H["Check client config, cache, CI pipeline, and format behavior"]
```

Use logs and Nexus-supported APIs; do not directly modify tables or blobs to treat symptoms before identifying the root cause.

## 13. Scenario Exercises

**Scenario A:** A team runs Nexus in a container with a named volume for `/nexus-data`. They use H2 and just upgraded the image. When the new container mounts an empty volume, the repository list disappears. Did H2 wipe all the data itself?

**Answer:** Not enough evidence to conclude that. The container may have mounted the wrong volume. Check Docker mounts, the real volume name, old volume status, and backups; do not write new data over the old location or touch DB files before confirming.

**Scenario B:** A system uses PostgreSQL. The admin team runs `pg_dump` nightly but does not back up the blob store. Can they fully restore Nexus after losing the artifact bucket?

**Answer:** No. A database dump only holds metadata in PostgreSQL; artifact byte data still requires the corresponding blob backup and related config/secrets. Both must be tested for restore at a consistent point.

**Scenario C:** To run two Nexus pods, the team proposes mounting the same H2 file over NFS. Is that enough to establish HA?

**Answer:** No. Sharing embedded DB files across multiple instances does not create a supported HA architecture and risks contention/inconsistency. Check officially supported HA architecture, edition, DB, and blob storage requirements.

**Scenario D:** A Maven pipeline can still read JARs from the old system's blob store, yet after pointing a new Nexus instance at an empty PostgreSQL DB, the API lists no components. Why?

**Answer:** Metadata and asset/blob relationships in the DB have not been migrated. You cannot change the DB URL to move data. You must restore or migrate using a Sonatype-supported method, ensuring metadata and blobs match.

**Scenario E:** PostgreSQL runs on the same VM as Nexus with a single disk. Does choosing PostgreSQL eliminate host-loss risk?

**Answer:** No. The two processes are separate, but they still share a VM/disk-level failure domain. Improving resilience requires designing storage, backups, replication/failover, and the Nexus service under an appropriate architecture.

**Scenario F:** Does H2 or PostgreSQL automatically store Docker image layers inside the database?

**Answer:** No. In the Nexus storage model, the blob store holds asset content; the database manages metadata, references, and state. A DB backend does not replace the blob store.

## 14. Pre-Decision Checklist

- [ ] Identify exact Nexus version/edition and actual database backend; cross-check the support matrix.
- [ ] Distinguish metadata/database capacity, WAL (if any), and blob store capacity.
- [ ] Assess Maven, npm, Docker workloads, asset/component counts, throughput, latency, peak publishes, and cleanup activity.
- [ ] Define RPO/RTO targets and a **consistent DB + blob + config** backup process.
- [ ] Test isolated restore and verify artifact downloads via checksum/digest.
- [ ] Ensure staffing and tooling to operate PostgreSQL if choosing an external DB.
- [ ] Design secrets, TLS/networking, least-privilege database grants, and monitoring.
- [ ] If HA/multi-node is desired, verify Sonatype-supported architecture and entitlements rather than inferring from PostgreSQL capabilities.
- [ ] If switching backends, establish an official migration path, staging test, downtime window, and backup-based rollback plan.

## 15. Summary

**Embedded H2** prioritizes simplicity because the database runs inside the Nexus process; **external PostgreSQL** separates the database management system into an independent service, offering greater operational control at the cost of increased networking, security, backup, and monitoring requirements. Both serve Nexus **metadata**; JAR, npm package, and Docker image contents still belong to the **blob store**.

The right choice is one **supported by your version/edition**, meeting workload and recovery targets, with a consistent plan for database, blob store, and migration management. Once this boundary is clear, you can operate hosted/proxy/group repositories and CI/CD integrations without confusing metadata database errors, artifact storage errors, and access permission errors.
