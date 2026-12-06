# Evaluating Regional Proxies, Replication, and Failover by Available Features

In a distributed build and release pipeline, Nexus Repository can become a bottleneck when remote teams must download artifacts across inter-region links, when an upstream repository suffers a temporary outage, or when an entire deployment region experiences an incident. A sound architecture must answer three distinct questions: how fast users in each region can fetch artifacts, whether required artifacts are already present in that region, and how the service recovers when a node or region is lost.

These questions map to distinct Sonatype Nexus Repository mechanisms: proxy repositories for on-demand caching, Content Replication to proactively push artifacts to another instance, High Availability (HA) to sustain service when a node fails, and Disaster Recovery (DR) to recover at a standby location. Do not treat these mechanisms as different names for the same kind of copying. They protect different layers and carry different deployment prerequisites.

After this lesson, learners will be able to:

- Distinguish regional caching, content replication, HA, and DR by objective, data flow, and limitations.
- Choose an artifact distribution model for single- or multi-region deployments.
- Evaluate the impact of cache TTL, negative caching, bandwidth, and storage capacity.
- Cross-check requirements against edition, Nexus Repository version, and underlying data infrastructure.
- Build test, failover, and recovery scenarios with measurable RPO/RTO.

## 1. Distinguishing Availability Layers

Before choosing an architecture, pinpoint exactly which components must keep operating during an incident.

| Mechanism | Primary objective | How data reaches the serving location | Protection scope | Key limitations |
|---|---|---|---|---|
| Regional proxy repository | Reduce latency and cross-region read load | Downloads artifacts when clients request them; caches at the regional instance | Artifact read path, especially cached dependencies | Cold caches or unrequested artifacts still require upstream; does not replicate the entire database and config |
| Content Replication | Make artifacts available ahead of time at the target instance | Target instance proactively pulls artifacts from a source hosted repository on a schedule | Pre-distribution of selected artifacts across multiple instances | Requires Nexus Repository Pro, PostgreSQL on both ends, and high-bandwidth networking; not a DR mechanism |
| High Availability (HA) | Maintain endpoint availability when an application node fails | Multiple active nodes sharing a database and blob store | Node failures within an HA cluster | Nexus Repository HA is designed within a single data center/region; do not stretch a cluster across multiple regions |
| Disaster Recovery (DR) | Recover from major incidents at the primary site or region | Backup/restore or data replication to a standby site, followed by service cutover | Loss of site, region, data, or primary infrastructure | Requires runbooks, database/blob store synchronization, and failover/failback testing |

A proxy cache can allow users to continue downloading already-cached artifacts during an upstream outage, depending on cache state and freshness policies. That does not prove the instance is fully backed up: never-downloaded artifacts, expired metadata, publish operations, or administrative data may still depend on the primary system. Similarly, HA handles node failures within the cluster but cannot replace backups against accidental deletion or DR when a whole region is lost.

## 2. Hub-and-Spoke Model with Regional Proxies

When an organization operates a central Nexus Repository alongside teams in multiple locations, the star (hub-and-spoke) pattern is often a sensible starting point. The central region serves as the authoritative artifact source where write operations occur. Each remote region runs a Nexus Repository instance acting primarily as a proxy to the central repositories or group repositories.

```mermaid
flowchart LR
  subgraph A[Region A - central region]
    CI_A[CI/CD and release teams]
    HOST_A[Hosted repositories\ninternal artifacts]
    EXT_A[Proxy repositories\nexternal sources]
    GROUP_A[Group repositories\nshared read endpoints]
    CI_A --> HOST_A
    HOST_A --> GROUP_A
    EXT_A --> GROUP_A
  end

  subgraph B[Region B - user region]
    CI_B[Build agents and developers]
    PROXY_B[Proxy repository\npointing to Region A group]
    GROUP_B[Local group repository]
    CI_B --> GROUP_B
    GROUP_B --> PROXY_B
  end

  subgraph C[Region C - user region]
    CI_C[Build agents and runtime]
    PROXY_C[Proxy repository\npointing to Region A group]
    GROUP_C[Local group repository]
    CI_C --> GROUP_C
    GROUP_C --> PROXY_C
  end

  PROXY_B -->|cache miss or refresh needed| GROUP_A
  PROXY_C -->|cache miss or refresh needed| GROUP_A
```

In this model, clients in Region B access their local endpoint. If the artifact is already in Proxy B's cache and remains valid per cache policy, Nexus serves content from Region B. If absent, Proxy B sends a request to Region A's group, retrieves the artifact, and caches it for future downloads. Region C works identically. Group repositories give clients a single format-specific endpoint while hosted and proxy member repositories are managed underneath.

For example, Region A might expose `maven-public`, `npm-public`, and `docker-public` endpoints. Region B creates matching proxies pointing to these endpoints, then wraps them in local groups so clients only need Region B URLs. Maven, npm, and Docker still require format-matched repositories; a Maven group cannot substitute for an npm or Docker group.

### 2.1. When Are Regional Proxies Appropriate?

Regional proxies fit when traffic is predominantly reads, many teams repeatedly download the same dependencies, or network paths from remote regions to the central repository suffer high latency. This model reduces repeated cross-region downloads, distributes read load, and preserves a single authoritative release source at the hub. It also benefits deployments with restricted internet access: workloads only need to reach a controlled local Nexus.

Sonatype documentation describes the star pattern as a central server with regional servers pulling artifacts from it. For proxy nodes used to scale read load within the same data center or availability zone, Sonatype recommends placing proxy nodes near the primary node to minimize latency. These are two ways to apply proxies for two different needs: cross-region distribution and intra-region read scaling.

### 2.2. Limitations of Caching

A proxy repository is an on-demand cache, not a full replica created immediately upon configuration. An artifact is only cached after a request or when proactively brought to the instance by another mechanism. Therefore, evaluate two states:

- **Warm cache:** frequently used artifacts have been downloaded and retained. Subsequent requests can be served near clients.
- **Cold cache:** a new instance, recently purged cache, or never-requested artifact. The first request must traverse upstream; if upstream is unreachable, that artifact cannot be retrieved via the proxy alone.

Caches on independent proxy nodes are not automatically shared. If a load balancer routes a request to a node with a cold cache, that node must download the artifact from the primary even if another node in the pool already holds a cached copy. When scaling out or adding proxy nodes, account for cache warm-up time, request distribution, and disk capacity. Sonatype describes cloning a pre-warmed proxy node via backup/restore or infrastructure snapshots as a way to reduce warm-up time; test this procedure against your active version and platform.

Proxy nodes in a scaling architecture must remain independent of the primary and peer proxies. Do not share blob storage, application folders, or external databases across proxy nodes in this model. Each proxy needs repository configurations matching the endpoints users are permitted to access on the primary. If the primary modifies repositories, proxies must be updated in sync; the Repositories REST API can be used to automate adding, editing, and deleting configurations.

### 2.3. Tuning Cache Age and Negative Caching

Three cache settings must be understood before configuring TTLs:

| Setting | Meaning | Consequence when set too long | Consequence when set too short |
|---|---|---|---|
| Maximum Component Age | Duration Nexus can reuse a cached component before rechecking remote | Upstream changes may be noticed late | Increases upstream check requests and network dependency |
| Maximum Metadata Age | Duration to reuse cached metadata, such as version lists or package indices | Newly published versions may not yet appear to clients | Metadata is re-queried frequently, increasing load and latency |
| Not Found Cache / Negative Cache TTL | Duration to cache artifact-not-found results (HTTP 404) | Recently published artifacts may keep appearing missing until cache expires or is invalidated | Repeated requests for nonexistent artifacts reach upstream |

No single TTL fits every repository. Rarely changing third-party dependencies can tolerate longer metadata lifetimes. Internal release repositories, where new versions appear frequently, require faster metadata refresh. If a pipeline just published a version but another build still receives a 404, check negative caching and metadata age before concluding the artifact was lost.

In the proxy nodes architecture described by Sonatype, negative caching is typically left at default values; when new versions are published frequently, Maximum Metadata Age can be lowered or set to 0 so proxies check the primary more often. After changing TTLs, measure outbound requests, cache hit/miss ratios, latency, and error rates to verify the effect. Never set all TTLs to 0 out of habit, as doing so turns the cache into a pass-through generating extra upstream requests.

### 2.4. Cleanup and Availability During Upstream Outages

Regional proxies are typically not the system of record for artifacts. Consequently, more aggressive cleanup policies can be applied to proxies than to central hosted repositories. However, if the goal is maintaining download capability during an upstream outage, cleanup must not delete critical dependencies before they are replaced or covered by another distribution plan.

Identify the artifact set that must stay available during incidents: dependencies of active release branches, base images for production workloads, build plugins, and deployment tools. You can use representative build schedules to warm caches, or consider Content Replication when proactively delivering a selected artifact set to a target region. Test both warm-cache and cold-cache cases; never assume a proxy will always serve stale content when remote connectivity drops. Handling of expired artifacts must be verified on your running version.

## 3. Content Replication: Delivering Artifacts Ahead of Time

Standard proxy caches only fetch artifacts upon request. Content Replication solves the scenario where an artifact must already exist in a target region before builds or deployments begin. Under Sonatype's model, new artifacts are published to a source hosted repository; a scheduled replication task on the target instance detects new assets and sends proxy requests to pre-pull them. Clients in the target region then read artifacts from their local repository.

```mermaid
sequenceDiagram
  participant CI as CI/CD Region A
  participant S as Source hosted repository
  participant T as Target proxy repository Region B
  participant B as Build/Deploy Region B
  CI->>S: Publish verified artifact
  Note over T: Scheduled replication task runs
  T->>S: Request new assets needing replication
  S-->>T: Return artifact over HTTP
  T->>T: Store artifact in local cache
  B->>T: Pull dependency or image
  T-->>B: Serve artifact in Region B
```

Content Replication is especially useful for large internal release artifacts, container images deployed concurrently at scale, or dependency bundles needed ahead of a release window. It reduces the risk of remote builds/deployments waiting on large cross-region transfers during peak load.

### 3.1. Prerequisites and Limitations

Per Sonatype's Content Replication Pattern documentation, verify these conditions before designing:

- The feature requires Nexus Repository Pro; Pro+ and Enterprise editions also include equivalent Pro capabilities.
- Both source and target instances must use PostgreSQL.
- Both instances must run the same Nexus Repository version.
- The source repository must be a hosted repository and must not be a writable member of a group repository.
- The target repository must be a proxy repository.
- Network connectivity between the two instances requires high bandwidth; selectively choose repositories for replication because large datasets can consume substantial bandwidth.

Feature documentation describes the target task running periodically (for example, every minute) to discover new assets. This is scheduled proactive distribution, meaning changes at the source do not appear instantaneously at the target. When deployments must run immediately after publishing, pipelines must verify the artifact has arrived at the target or wait for the task to complete before proceeding.

Content Replication is not DR. It does not replace database backups, configurations, permissions, repository states, or full Nexus recovery procedures. Sonatype documentation explicitly states this pattern is unsuitable for disaster recovery. If the goal is recovering from region loss, a dedicated DR design for the database and blob store is required.

### 3.2. Distinguishing Types of Replication

The word "replication" can refer to several distinct data flows. Explicitly specify what is being replicated and its objective in operational documentation.

| Type | Data replicated | Used for | Does not automatically solve |
|---|---|---|---|
| Proxy cache | Artifacts requested from upstream | Reducing repeated downloads and read latency | Pre-staging unrequested artifacts |
| Content Replication | Selected assets from a source hosted repository to a target proxy repository | Preparing artifacts for teams in another region | Recovering the database, configuration, identity, or an entire site |
| Blob/object storage replication | Objects/blobs at the storage layer, e.g., S3 buckets | Having a stored data copy in another region | Syncing PostgreSQL metadata or automatically switching application endpoints |
| PostgreSQL replication | Metadata and database state | Preparing a database replica for DR | Guaranteeing the blob store is synchronized to the exact same point in time |
| HA cluster | Nodes accessing a shared database and shared blob store | Shifting requests away from a failed application node | Protecting against full-region loss or logic errors/accidental deletion |

Cross-region DR requires both the database and blob store to reach a sufficiently consistent state to start the service. Blobs may be replicated before the database updates, or the database may record an asset whose corresponding blob has not yet arrived in the target region. That is why replication lag must be monitored and consistency check/repair tasks executed per Sonatype guidance after failover.

## 4. High Availability Within a Single Region

HA keeps Nexus accepting requests when an application node fails. The current HA deployment model uses multiple Nexus Repository nodes, a load balancer, external PostgreSQL, and a blob store accessed by all active nodes. Nodes must meet resource requirements, run the same version, and carry compatible configurations. When a node goes down, the load balancer shifts traffic to healthy nodes.

```mermaid
flowchart TB
  CLIENT[CI/CD, developers, runtime]
  LB[Load balancer]
  subgraph DC[Single region / data center]
    N1[Nexus node 1]
    N2[Nexus node 2]
    N3[Nexus node 3]
    DB[(External PostgreSQL)]
    BLOB[(Shared blob store)]
    N1 --- DB
    N2 --- DB
    N3 --- DB
    N1 --- BLOB
    N2 --- BLOB
    N3 --- BLOB
  end
  CLIENT --> LB
  LB --> N1
  LB --> N2
  LB --> N3
```

Per Sonatype's published HA requirements, an HA deployment needs Nexus Repository Pro, a load balancer, external PostgreSQL, and a blob store accessible from all nodes. Nodes are deployed on separate servers. HA is restricted to a single data center; deploying nodes of the same cluster across multiple regions can introduce severe database latency and risk of data loss. To serve other regions, use regional distribution models, federation, or appropriate DR architectures rather than stretching an HA cluster across geographic distance.

HA reduces outage impact when application nodes fail, yet the database, blob store, network, and load balancer remain components requiring redundancy design. If the shared database or storage fails, multiple application nodes can lose serving capability together. Separate backups are also required because HA can propagate accidental deletions or corrupted data to every node.

## 5. Disaster Recovery Across Sites or Regions

DR addresses incidents exceeding the scope of a single node or cluster, such as losing a data center, losing a cloud region, database corruption, or blob store loss. Two metrics must be agreed upon with the service owner before selecting a solution:

- **RPO (Recovery Point Objective):** maximum acceptable data loss, typically measured as the time since the most recent recoverable data point.
- **RTO (Recovery Time Objective):** target duration to restore the service to a usable state, which may include a read-only phase before full restoration.

For example, if pipelines publish artifacts continuously and RPO is 5 minutes, daily backups will not meet the requirement. If RTO is 15 minutes, a manual single-server recovery procedure may fall short of the target. RPO/RTO must drive backup frequency, acceptable replication lag, automation level, and infrastructure cost.

### 5.1. Backup and Restore

Nexus Repository stores artifact content in the blob store and metadata/configuration in the database. Backing up only the database or only the blob store is insufficient. Both must be protected at close points in time so upon restore, metadata does not reference missing blobs and blobs do not lack matching metadata.

A backup plan should include:

1. The active database, following the backup procedure appropriate for PostgreSQL or H2.
2. Blob stores holding artifacts, covering file storage or object storage depending on deployment infrastructure.
3. Nexus configuration, deployment details, certificates, secrets, and auxiliary components required to rebuild the service.
4. Backup copies stored separately from the primary site, with access controls and retention periods.
5. Scheduled restore tests to measure actual RTO and verify artifact readability post-recovery.

For PostgreSQL, use native PostgreSQL backup/restore tools or the corresponding cloud service. For H2, follow supported backup procedures; some operations require stopping Nexus or pausing writes. When backing up blob stores separately, avoid duplicate backups if the blob directory is already excluded from overall data directory backups.

### 5.2. Cold Standby Site

The DR site pattern maintains a standby node in another data center or cloud region. When the primary site fails, operations provisions or starts Nexus at the standby site, restores the appropriate database and blob store, and shifts traffic to the new endpoint. This model is straightforward and cost-controllable, though RTO can be lengthy because many steps occur after the incident strikes. Sonatype documentation cites external PostgreSQL as a prerequisite for the described DR site pattern and requires testing before production use.

### 5.3. Cross-Region DR with PostgreSQL and Object Storage

A concrete example in Sonatype documentation uses AWS: the primary region runs an active Nexus cluster with RDS PostgreSQL; the secondary region holds a passive cluster, a PostgreSQL read replica, and a corresponding S3 bucket. S3 replication and PostgreSQL replication maintain data copies in the secondary region. During failover, the runbook must verify database replication has caught up, confirm S3 has no pending objects, stop the primary system to prevent split-brain writes, promote the database replica, and only then start Nexus in the secondary region.

After startup, database and blob store state still need verification. Sonatype instructs running the Verify and Repair Data Consistency task to compare the database against the blob store across the incident window and plan discrepancy repairs. After synchronization, you may need to run browse/search rebuild tasks or reconcile metadata for formats such as npm and Yum. Task names can vary across versions; starting in Nexus Repository 3.84.0, Sonatype renamed several data repair tasks, so cross-check the UI and documentation for your exact version.

This AWS architecture is an implementation example using specific infrastructure services, not an automatic DR configuration applicable verbatim to every cloud or on-premises setup. For other providers, design equivalents for PostgreSQL, object storage, networking, secrets, DNS, and promote/failback workflows. If using bidirectional S3 replication, verify versioning, replication metrics, and delete-marker replication; omitting delete markers can leave deleted objects behind in the standby bucket.

## 6. Choosing a Model by Need and Edition

No single architecture is optimal for every organization. Start from the failure scope to survive and the data flows to serve.

| Need | Model to evaluate | What to verify |
|---|---|---|
| Remote teams frequently download the same dependencies | Star pattern with regional proxy repositories | Cache hit rate, latency to primary, cold caches, and cleanup policies |
| A release requires artifacts pre-staged across multiple regions before rollout | Content Replication | Pro, PostgreSQL on both ends, matching versions, source hosted, target proxy, bandwidth, and task lag |
| One Nexus node fails but service in the same data center must continue | HA cluster | Pro, external PostgreSQL, shared blob store, load balancer, capacity, and failover testing |
| Loss of an entire data center or cloud region | DR site or cross-region DR | RPO/RTO, database and blob replication, failover/failback runbooks, data repair |
| Multiple regions publish and need to share a subset of artifacts | Bi-directional proxying or federated repositories | Write permissions, namespaces, repository structure, cleanup, and independent per-region recovery |

Edition and version directly govern deployment capabilities. Sonatype's current matrix lists HA/clustering and Disaster Recovery Replication under Pro, Pro+, and Enterprise; Community Edition lacks both capabilities. Content Replication is described by Sonatype as a Pro feature. Proxy repositories are a core caching function; the feature matrix does not list "regional proxy" as a separate entitlement. Even so, verify repository types, versions, and usage limits of your actual installation before finalizing a design.

| Capability | Community Edition | Pro | Pro+ / Enterprise |
|---|---|---|---|
| Proxy repositories and regional caching model | Can be built from basic proxy repositories; check format/version | Yes | Yes |
| Content Replication | No | Yes | Yes |
| HA and clustering | No | Yes | Yes |
| Disaster Recovery Replication per edition matrix | No | Yes | Yes |

Do not evaluate based solely on license tier names. Record the exact edition, version, database type, blob store type, and deployment model. Feature documentation is updated by Sonatype over time; the current matrix referenced at the end of this lesson bears a modified date of 2026-11-05. When upgrading or changing editions, cross-check release notes and the feature matrix at deployment time.

If multiple teams across different regions publish concurrently, a one-way star pattern may not suffice. Bi-directional proxying or federated repositories allow sites to pull content from each other on demand and share selected artifacts. Federation models require matching repository structures across sites, separate permission and user token management, independent cleanup, and increased complexity across multiple formats or regions. Each region still needs its own resiliency and recovery plan.

## 7. Design Example for a Multi-Region CI/CD Pipeline

Suppose an organization has one central release region and two build/deploy regions. The central Nexus manages internal Maven artifacts, npm packages, and Docker images while proxying approved public sources. The two remote regions have high read demand, while only the central region holds permission to publish official releases.

A design can be implemented through these steps:

1. **Standardize endpoints at the hub.** Create hosted repositories for internal artifacts per format; create proxy repositories for public sources; aggregate readable repositories into format-specific group endpoints. Configure routing rules and permissions to control namespaces and download sources.
2. **Create proxies in each region.** Create corresponding proxy repositories pointing to the central group endpoints. If clients need a simplified endpoint, wrap them in local format-specific groups. Configure DNS/TLS and firewalls so clients only hit regional endpoints.
3. **Configure clients by region.** Maven, npm, and Docker point to the nearest regional URL. For example, Maven can configure a mirror in `settings.xml`:

   ```xml
   <settings>
     <mirrors>
       <mirror>
         <id>nexus-region-b</id>
         <mirrorOf>*</mirrorOf>
         <url>https://nexus-b.example.net/repository/maven-public/</url>
       </mirror>
     </mirrors>
   </settings>
   ```

   Actual configurations must account for plugin repositories, internal repositories, and project mirror policies; do not copy this example blindly into every build without checking.
4. **Select artifacts to pre-stage.** If an image or release artifact must be present in Region B prior to rollout, evaluate Content Replication with a hosted source repository and proxy target repository. Select only repositories and artifacts with clear demand to avoid replicating unnecessary content.
5. **Separate HA and DR requirements.** If central Nexus is a critical service, evaluate HA within the same region and DR to a second region. Regional proxies speed up reads, but do not replace a DR endpoint if the central region goes completely offline.
6. **Measure before scaling.** Collect cache hits/misses, inbound/outbound requests, p50/p95 download times, error rates, blob store capacity, database latency, and replication lag. Use this data to decide proxy node count, cache capacity, TTLs, and replication frequency.

For Docker, test both image manifests and layers; a cached manifest does not guarantee all required layers exist in the target region. For Maven and npm, inspect metadata/version lists alongside artifact files. A build passing on a warm cache yet failing on a cold cache signals a need to review upstream dependencies or prefetch plans.

## 8. Failover and Operational Testing

An architecture is only considered compliant once proven through testing. Every test should record start time, failure scope, actions taken, recovery time, potential data loss, and artifact verification results.

| Scenario | How to test | Observations required |
|---|---|---|
| New regional proxy, cold cache | Create a test proxy or clear cache in a test environment, then run a representative build | First request traverses upstream; record download duration and errors when upstream is unavailable |
| Regional proxy, warm cache | Pre-download dependencies/images then temporarily block upstream in a test environment | Identify which artifacts remain readable and which fail due to cache age or missing metadata |
| Single proxy node failure | Stop one node in the pool and continue downloading artifacts | Load balancer removes failed node; measure disruption and cache miss rate on remaining nodes |
| Primary repository outage | Block connectivity from regional proxy to primary | Confirm actual cache limits and build capability; do not assume all artifacts stay available |
| Content Replication lag | Create a new artifact at source and observe target before/after task run | Measure time from publish until downloadable at target; check alerts when exceeding threshold |
| Single HA cluster node failure | Stop one node per test procedure | Load balancer shifts traffic; valid read/write operations resume within target outage window |
| Primary region loss | Run a DR game day following the approved runbook | Measure RPO/RTO, verify database/blob store, permissions, TLS, endpoints, and pipelines work at standby site |
| Restore from backup | Restore into an isolated environment | Check database/blob integrity, search, browse, download, and format-specific metadata |

### 8.1. Metrics to Monitor

- **Endpoint availability:** health check success rate, response times, and failover count.
- **Cache efficiency:** cache hits/misses, inbound versus outbound requests, capacity used, and cache growth rate. Sonatype describes calculating cache hit/miss rates from data at the metrics endpoint `./service/metrics/data`.
- **Connectivity quality:** latency between clients and regional proxies, between regional proxies and primary, timeouts, HTTP 4xx/5xx, and DNS/TLS errors.
- **Database and storage:** PostgreSQL status, connection pools, blob store capacity, I/O errors, pending object replication, and database replica lag.
- **Distribution lag:** time from publish at source until availability at target; count of critical artifacts missing in target regions.
- **Target compliance:** RPO/RTO measured during the latest drill and scheduled date of the next drill.

### 8.2. Incident Response Runbook

When builds or deploys fail to download artifacts, first determine whether the fault lies in the client, regional proxy, primary, remote source, or database/storage layer. Inspect DNS, TLS, permissions, health endpoints, logs, and request IDs before shifting traffic. If a regional proxy fails, redirect clients to another healthy proxy or the central endpoint per established procedure; account for cold caches and induced load on the primary.

If the primary loses connectivity, identify which artifacts are already cached and whether metadata remains valid. Avoid bulk TTL changes during an incident without understanding the impact, as doing so can trigger a surge of requests hitting upstream. For missing critical artifacts, use a verified fallback release procedure or await restoration of the authoritative source.

If failing over to a DR region, follow the exact order: halt writes at the primary site, confirm replication meets thresholds, promote the database, verify the blob store, start Nexus, run data consistency repair, and switch endpoints. Before failback, synchronize data in the reverse direction and ensure no active writers remain at the secondary site. Only route traffic back to the primary site once the database and blob store are consistent and read/write checks pass.

## 9. Common Design Mistakes

1. **Treating a proxy cache as a full backup.** Caches only hold what has been downloaded or pushed; they exclude the full Nexus database, configurations, and permissions.
2. **Using Content Replication instead of DR.** Content Replication serves artifact distribution; it does not restore full system state and is explicitly noted by Sonatype as unsuitable for DR.
3. **Deploying an HA cluster across regions.** Nexus Repository HA requires nodes in the same data center due to low-latency database dependencies. Use proxies/federation for regional distribution and separate DR designs for cross-region outages.
4. **Backing up only the database or only the blob store.** The two share metadata links; back them up close together in time and perform real restore tests.
5. **Setting identical TTLs across all repositories.** Stable dependency metadata and continuously publishing repository metadata have different requirements.
6. **Purging caches without considering outage windows.** Overly aggressive cleanup can delete needed artifacts right when upstream becomes unreachable.
7. **Enabling replication for every repository.** This increases bandwidth usage, sync duration, and storage cost. Select artifact sets based on deployment need.
8. **Skipping database/blob store consistency after failover.** Replication across the two layers can have different lag; run data repair and metadata checks post-recovery.
9. **Failing to check permissions and configs across sites.** A new proxy node or region may lack matching roles, privileges, content selectors, user tokens, certificates, or repository configs.
10. **Testing only node failures.** Also test upstream loss, primary loss, region loss, database failure, storage failure, restore, and failback.

## 10. Decision-Making Workflow

When evaluating a proposal for regional proxies, replication, or failover, follow this sequence:

1. Identify what needs protection: artifact read path, publish path, application node, database, blob store, or entire region.
2. Lock in RPO/RTO per service tier and define maximum tolerable pipeline downtime.
3. Determine the write model: one central region as system of record, or multiple regions publishing and sharing artifacts.
4. Choose regional proxies to accelerate reads; Content Replication to prefetch artifacts; HA for intra-region node failures; DR for site/region disasters.
5. Check edition, Nexus version, PostgreSQL, blob store, bandwidth, DNS, TLS, IAM, and infrastructure requirements.
6. Design cache/cleanup/replication scope and document which artifacts must be available in each region.
7. Write failover, failback, and data repair runbooks; assign owners and traffic cutover criteria.
8. Run a game day, measure RPO/RTO, test builds/deploys with Maven, npm, and Docker, and then update the design based on findings.

A solid decision clearly states which outages the architecture protects against, which artifacts remain accessible, whether publish operations keep working, and what conditions trigger DR failover. When these answers are captured as measurable criteria, operations can balance delivery speed, availability, complexity, and cost against the real needs of the build and release pipeline.

## References

- [Sonatype - Repository Types](https://help.sonatype.com/en/repository-types.html): how hosted, proxy, and group repositories work.
- [Sonatype - Scaling with Proxy Nodes](https://help.sonatype.com/en/scaling-with-proxy-nodes.html): proxy node placement, independence, caching, load balancers, and search limits.
- [Sonatype - Star Pattern](https://help.sonatype.com/en/star-pattern.html): hub-and-spoke model across geographic regions.
- [Sonatype - Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): Maximum Component Age, Maximum Metadata Age, and negative cache.
- [Sonatype - Content Replication Pattern](https://help.sonatype.com/en/content-replication-pattern.html): prerequisites, objectives, and limits of Content Replication.
- [Sonatype - Nexus Repository Professional Features](https://help.sonatype.com/en/nexus-repository-pro-features.html): descriptions of Content Replication and HA in Pro.
- [Sonatype - Requirements for High Availability](https://help.sonatype.com/en/system-requirements-for-high-availability-deployments.html): licensing, database, storage, load balancer, and data center scope for HA.
- [Sonatype - Nexus Repository Editions and Feature Availability](https://help.sonatype.com/en/nexus-repository-tiers-and-feature-availability.html): capability matrix by edition; page updated 2026-11-05.
- [Sonatype - Resiliency](https://help.sonatype.com/en/resiliency-and-high-availability.html): RPO, RTO, HA, backups, monitoring, and failure scenarios.
- [Sonatype - Backup and Restore](https://help.sonatype.com/en/backup-and-restore.html) and [Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html): database and blob store backup scope.
- [Sonatype - Cross-Region Disaster Recovery](https://help.sonatype.com/en/cross-region-disaster-recovery.html): cross-region DR example using PostgreSQL and S3 on AWS.
- [Sonatype - Data Repair Tasks](https://help.sonatype.com/en/verify-and-repair-data-consistency-tasks.html): verifying and repairing discrepancies between the database and blob store.
