# Retention, Archiving, Backups, and Data Protection Requirements Across the Lifecycle

This lesson belongs to the **OBSERVABILITY_TRACING_TOOLING_JAEGER** module, focusing on Jaeger v2 as a distributed tracing backend that receives traces over OpenTelemetry/OTLP, processes pipelines, stores, and queries data. Once Jaeger is running in operations, successfully ingesting traces is only the start of the journey. Operations teams must also decide how long data is kept, which traces must be retained longer, how to recover when a backend fails, and how to protect sensitive data from collection through deletion.

## 1. Trace Data Lifecycle

A trace typically passes through several stages: applications create spans, SDKs or Collectors transmit data, pipelines process it, backends store it, users query it, select traces are saved separately for investigation, data is backed up, and eventually it expires or is deleted per policy.

~~~mermaid
flowchart TD
    A["Applications and OpenTelemetry SDKs"]
    B["OTLP Receiver"]
    C["Processors: filter, normalize, redact sensitive data"]
    D["Primary storage"]
    E["Jaeger Query API / UI"]
    F["Archive storage"]
    G["Backup repository"]
    H["Controlled restore"]
    X["Expiration and policy-based deletion"]

    A --> B
    B --> C
    C --> D
    D --> E
    E -->|"User explicitly saves trace"| F
    D -->|"Scheduled snapshot / backup"| G
    F -->|"Scheduled backup"| G
    G --> H
    D -->|"TTL / lifecycle policy"| X
    F -->|"Archive retention"| X
~~~

Three concepts must be distinguished from the outset:

- **Retention** governs how long data remains queryable in the primary system before expiring or being deleted.
- **Archive** keeps selected important traces longer for incident investigation, performance comparison, or technical evidence.
- **Backup** creates copies of data and configuration to recover from operator mistakes, hardware failure, accidental deletion, or disasters.

Archive serves re-querying selected traces. Backup serves restoring the system or data at a point in time. A trace may exist in archive without an adequate backup yet; conversely, a backup snapshot may contain primary-storage traces that users never marked for archiving.

## 2. Designing a Retention Policy

Trace retention periods should not be chosen based solely on disk capacity. Policies must balance diagnostic value, cost, regulatory requirements, privacy, and the time required to investigate incidents.

Before choosing a TTL, answer these questions:

1. Over what time window do operations teams typically need to review traces for debugging and trend analysis?
2. Do traces contain personal data, customer identifiers, transaction details, or specially regulated data?
3. Are there contractual, internal policy, or legal requirements governing data retention and deletion periods?
4. Which traces must be retained longer due to incidents, audits, or ongoing investigations?
5. During recovery, what maximum data loss is acceptable, and how fast must the system be restored?

A reference policy matrix:

| Data Group | Purpose | Storage Approach | Termination Condition |
|---|---|---|---|
| Regular traces | Diagnose errors close to occurrence | Primary storage with short, clearly bounded TTL | TTL or lifecycle policy expires |
| Incident-related traces | Root-cause analysis, post-fix verification | Explicitly saved into archive | End of investigation period or legal hold |
| Performance-testing traces | Compare before and after changes | Archived per campaign or selected dataset | End of evaluation window |
| Backup data | Recover from failure or disaster | Snapshots or independent copies, encrypted | Scheduled backup retention expires |
| Operational config and metadata | Rebuild Jaeger and backends | Backed up alongside recovery plan | When system and retention obligations end |

Intervals in a policy must be approved based on real requirements. For instance, keeping regular traces for 14 days and incident traces for 180 days is only an illustrative example, not a mandatory Jaeger default.

### 2.1. Retention Differs from Sampling

Sampling decides which spans are collected or kept in the pipeline. Retention decides how long data already written to the backend persists.

The two mechanisms operate at different stages:

- If sampling drops a span before writing, the backend never has that span to query or archive.
- If a span was stored and its TTL expires, the span is removed from queryable data per storage policy.
- Extending retention cannot recover traces already dropped by sampling.
- Increasing sampling rates increases ingest and storage cost; increasing retention increases accumulated data over time.

Therefore, when investigating missing traces, check sampling at the SDK/Collector, export errors, and backend retention policies alike.

### 2.2. Capacity Estimation

An initial estimate can use the formula **D_raw = V_daily × T_retention**.

Where:

- **V_daily** is the average trace data volume written per day.
- **T_retention** is the number of retention days.
- **D_raw** is logical data size before accounting for replicas and overhead.

Actual provisioned capacity also depends on replication factor, index size, metadata, compression, shards, compaction, and traffic spikes. A system writing 40 GB of traces per day with 14-day retention holds roughly 560 GB of logical data before those factors.

Measure real data during representative load windows, then provision headroom for growth and peak traffic. Never rely on a single average figure to size production capacity.

## 3. Primary Storage in Jaeger v2

Jaeger v2 uses the **jaeger_storage** extension to declare trace backends. Writers and readers reference backends by name: **jaeger_storage_exporter** writes spans, while **jaeger_query** reads traces to serve the API and UI.

The primary distributed backends listed in Jaeger 2.23 documentation are Cassandra, Elasticsearch, and OpenSearch. ClickHouse is supported in an experimental state. Jaeger also supports Remote Storage API v2 over gRPC to integrate externally provided backends. Memory is suited for testing; Badger is a local single-instance option for moderate volumes and cannot scale horizontally like distributed backends.

### 3.1. Retention with Elasticsearch and OpenSearch

For Elasticsearch, Jaeger supports three index management strategies:

| Strategy | How New Indices Are Created | How Old Data Is Deleted |
|---|---|---|
| Time-based index | Jaeger creates indices daily or hourly | Run **jaeger-es-index-cleaner** on a schedule |
| Manual rollover | Rollover tool creates new index and switches alias | Lookback and scheduled index-cleaner |
| Rollover with ILM | Elasticsearch rolls over automatically per policy | ILM transitions states and deletes expired indices |

Jaeger recommends using rollover combined with Elasticsearch Index Lifecycle Management (ILM) where appropriate. When using ILM, create a policy named **jaeger-ilm-policy**, run the rollover initializer to create templates, indices, and aliases, and configure Jaeger with **use_ilm: true** and **use_aliases: true**. **create_mappings** must be set to **false** because the initializer has already created the template.

Backend configuration excerpt example:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      primary:
        elasticsearch:
          server_urls:
            - https://elasticsearch.example.internal:9200
          use_aliases: true
          use_ilm: true
          create_mappings: false
~~~

This snippet illustrates only index-management fields. Add TLS, authentication, index names, and backend parameters per environment. Create the ILM policy in Elasticsearch before running the initializer; if the policy does not yet exist, initialization fails.

A sample policy can roll over an index when it reaches a certain age or size, move indices to cheaper storage tiers if supported by the architecture, and delete indices after an approved period. Timing in each phase must match data policy. Never set deletion shorter than investigation windows or mandatory retention periods.

With time-based indices, ensure **jaeger-es-index-cleaner** runs regularly and alerts if the job fails. If the cleaner stops running, old indices continue accumulating even while Jaeger runs normally.

OpenSearch shares the same storage implementation as Elasticsearch in Jaeger across many configuration fields. However, index lifecycle management must follow the mechanisms and version of OpenSearch running, typically Index State Management (ISM). Check ISM policies, policy attachment status on indices, and post-restore behavior; never copy an Elasticsearch ILM policy verbatim into OpenSearch without converting it.

### 3.2. Retention with Cassandra

Cassandra supports TTL for trace and dependency data through Jaeger's schema. The following example illustrates configuring 14-day trace retention and 30-day dependency data retention:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      primary:
        cassandra:
          schema:
            create: true
            keyspace: jaeger_dc1
            datacenter: dc1
            trace_ttl: 336h
            dependencies_ttl: 720h
            compaction_window: 2h
            replication_factor: 3
~~~

In this example:

- **trace_ttl** sets the time-to-live of trace data.
- **dependencies_ttl** sets the time-to-live of aggregated dependency data.
- **compaction_window** affects how Cassandra organizes compaction by time windows.
- **replication_factor** must fit the topology and availability requirements of the keyspace.
- **schema.create** lets Jaeger create the schema automatically at startup; production environments may manage schemas via separate procedures.

Values `336h` and `720h` are examples only. Coordinate with Cassandra administrators to determine TTLs, replication strategies, compaction, and recoverability. TTL expires data logically; reclaiming physical disk space also depends on Cassandra compaction and tombstone handling.

### 3.3. Memory and Badger Do Not Replace Backup Policies

The memory backend keeps data in process memory and caps by trace count. Restarting a Pod or process loses data. This is an option for demos, testing, or ephemeral environments.

Badger stores data on local disk and works for moderate volumes, yet a single-instance architecture limits horizontal scaling and availability. If using Badger, design persistent volumes, consistent backups, and recovery procedures for on-disk data.

Never treat database replicas as backups. Replicas provide node fault tolerance in certain scenarios, yet accidental deletions or logic bugs replicate across all replicas.

## 4. Archive: Preserving Important Traces

Jaeger supports two trace storage roles: **primary** and **archive**. Primary receives all ingested traces and usually has relatively short retention. Archive preserves select traces longer—for example, traces tied to an incident or a future performance analysis task.

Archive does not automatically receive all traces from primary. Users must explicitly trigger saving a trace from the Jaeger UI. Consequently, archive can have much longer retention, or even no automatic TTL if organizational policy permits.

### 4.1. Declaring an Archive Backend

Two separate backends can be used. For example, primary stored on one Elasticsearch cluster and archive stored on a separate Elasticsearch cluster:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      primary:
        elasticsearch:
          server_urls:
            - https://es-primary.example.internal:9200
      archive:
        elasticsearch:
          server_urls:
            - https://es-archive.example.internal:9200

  jaeger_query:
    storage:
      traces: primary
      traces_archive: archive

service:
  extensions: [jaeger_storage, jaeger_query]
~~~

This is an abbreviated example showing how backends are referenced. Add TLS, authentication, indices, resources, and retention policies for each backend per environment. Backend names in **jaeger_query.storage.traces** and **jaeger_query.storage.traces_archive** must match names declared under **jaeger_storage.backends**.

You can use the same backend type for primary and archive while separating indices, clusters, or administrative accounts. You can also choose two different backend types if suited to query needs, costs, and retention durations.

### 4.2. Workflow for Archiving Traces

When identifying a trace that must be preserved:

1. Open the trace in Jaeger UI and confirm the exact trace ID, services, timestamps, spans, and incident context.
2. Check whether the trace contains sensitive data or information prohibited from long-term storage.
3. Use the save/archive trace action provided in the UI.
4. Record the retention reason, incident ID, owner, and review date.
5. Reopen the trace from archive to verify it is queryable.
6. When no longer needed, delete it per approved procedures and archive backend retention.

Never use archive as an indefinite store for all traces. Trace selection must have criteria, ownership, and review dates. If the organization needs to retain a large dataset for legal or long-term analytics, design a dedicated repository and corresponding governance process.

## 5. Backups and Recovery

Backups must cover trace data, archive data, and configurations needed for the system to read data after recovery. A snapshot containing only indices without templates, aliases, or policies may prevent Jaeger from querying data as it did before the incident.

### 5.1. Components Requiring Backup

| Component | Contents to Protect | Why It Is Needed |
|---|---|---|
| Primary trace storage | Indices, tables, keyspaces, or backend data | Recover ingested traces |
| Archive storage | Manually saved trace data | Recover incident-related traces |
| Metadata and schemas | Index templates, aliases, schemas, shard/replica settings | Allow the backend to read and write with the right structure |
| Lifecycle policies | ILM/ISM policies, rollover, and retention configs | Continue enforcing policies after restore |
| Jaeger configuration | YAML files, Helm values, manifests, and image versions | Rebuild pipelines and storage connections |
| Secrets and certificates | Credentials, CAs, client certificates, keys | Restore secure connections |
| Supporting infrastructure | Kafka topics/configs, DNS, network policies, RBAC, and required resources | Restore ingest flows and access permissions |

Secrets and private keys must be backed up using encryption and separate access controls. Never store plaintext copies in repositories, logs, tickets, or alongside public config files.

### 5.2. Backing Up Elasticsearch and OpenSearch

For Elasticsearch, use the Snapshot and Restore API and a supported snapshot repository, such as object storage. Snapshots can capture indices/data streams together with cluster state, templates, ingest pipelines, and ILM policies depending on snapshot scope. Back up components outside snapshots separately, such as node config files, credentials, certificates, snapshot repository registration details, and infrastructure configs.

Never copy individual Elasticsearch node data directories as a replacement for snapshots. That is not a supported consistent backup method. Always use the backend's native snapshot mechanism.

For OpenSearch, use the Snapshot API and store the repository outside the cluster. If using ISM, ensure policies and index management state are backed up. During restore, OpenSearch requires restoring managed indices first and then restoring the ISM config index **.opendistro-ism-config** so policies can rematch indices by name and creation timestamp.

The following commands illustrate checking snapshot repositories and snapshot lists in Elasticsearch:

~~~http
GET _snapshot
GET _snapshot/jaeger-backup/_all
GET _cat/indices/jaeger-*?v
~~~

The name **jaeger-backup** is an example; repositories must be registered and tested before execution. Never put real credentials into operational examples or scripts committed to repositories.

### 5.3. Backing Up Cassandra

For Cassandra, the backup plan must include snapshots of the Jaeger keyspace, schemas, necessary metadata, and incremental backups if used by the organization. Follow a cluster-consistent procedure aligned with the running Cassandra version's guidance. Verify snapshot sizes, replica locations, access permissions, and recoverability upon node loss or full-cluster loss.

Local snapshots on the same cluster do not adequately protect against total cluster or storage-zone failure. Copy backups to an independent fault domain, such as object storage or a separate infrastructure account. Protect both trace data and schemas; having SSTables without schemas or keyspace metadata makes restoration difficult.

### 5.4. Backing Up Kafka When Using a Buffer Architecture

In a Jaeger architecture with Kafka, Collector writes spans to Kafka and Ingester reads from Kafka into storage. Kafka is a durable queue that absorbs temporary outages between ingest and storage while allowing data replay within topic retention windows.

Kafka is neither a trace archive nor a substitute for storage backups. Define topic retention, replication factors, broker policies, offset positions, and recovery procedures. If an outage exceeds Kafka's message retention window, trace copies in primary storage or backups remain critical for historical recovery.

## 6. Restoring and Validating Backups

A backup job finishing successfully proves only that the copy operation ran. It does not prove data can be restored or that Jaeger can read data post-restore.

Every backup plan must define:

- **RPO (Recovery Point Objective):** maximum acceptable data loss measured in time.
- **RTO (Recovery Time Objective):** target time to restore query or ingest services.
- Data scope: primary, archive, schemas, metadata, configs, and supporting components.
- Owner, backup schedule, backup retention period, and alerting on job failures.
- Personnel authorized to perform restores and approval workflows for production actions.

Recovery drills should be executed in an isolated environment:

1. Select a snapshot meeting the required RPO and confirm the snapshot repository is reachable.
2. Prepare a recovery backend compatible with the data's version and schema.
3. Restore indices or keyspaces, metadata, aliases, templates, and lifecycle policies in the backend's proper order.
4. Restore Jaeger configurations, secrets, and certificates from secure vaults.
5. Start Jaeger Query and verify connectivity to storage.
6. Query a set of known trace IDs; cross-check services, timestamps, span counts, parent-child relationships, and key attributes.
7. Send a new test trace if testing ingest as well; confirm the trace appears and is queryable.
8. Record actual timings, missing data, configuration errors, and remediation steps.

Checking only that snapshots exist without practicing restores leaves the organization without proof that it can recover from a disaster.

## 7. Protecting Data Throughout the Lifecycle

Traces often contain richer context than ordinary logs: URLs, request attributes, database queries, user identifiers, tenants, service names, and error details. Some attributes can inadvertently carry tokens, cookies, emails, account numbers, or business content. Once data is written to storage, backups, and archives, scrubbing it from every copy becomes far more complex.

### 7.1. Minimizing and Redacting Data Early

The best principle is avoiding collecting sensitive data unless needed for diagnosis. Avoid recording entire request/response bodies, authentication headers, cookies, passwords, access tokens, or SQL statements containing user data.

You can use the OpenTelemetry Collector Attributes Processor in the pipeline to remove attributes prohibited from storage. Example:

~~~yaml
processors:
  attributes/redact:
    actions:
      - key: http.request.header.authorization
        action: delete
      - key: http.request.header.cookie
        action: delete
      - key: user.email
        action: delete
      - key: db.statement
        action: delete

  batch: {}

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [attributes/redact, batch]
      exporters: [jaeger_storage_exporter]
~~~

Examples must be adapted to the actual attribute names emitted by SDKs and applications. Inspect span attributes, resource attributes, and span events alike; a sensitive field can appear in multiple places or under varying names. Never treat a single attribute-deletion rule set as proof that all sensitive data has been eliminated.

### 7.2. Protecting Transport and Backends

- Enable TLS for OTLP endpoints and connections from Jaeger to Elasticsearch, OpenSearch, or Cassandra.
- Use Secrets or secret management systems to supply passwords, API keys, and certificates; restrict secret read permissions to the right workloads.
- Enable encryption at rest in backends and snapshot repositories/object storage; manage keys via KMS or equivalent systems.
- Restrict network policies so only authorized applications or Collectors send OTLP, and only Jaeger reaches backends on the right ports.
- Place Jaeger UI behind an authenticating gateway or reverse proxy; authorize users by role and query need.
- Use least-privilege backend accounts. Separate Collector write permissions, Query service read permissions, and operator admin permissions when supported by the backend.
- Log administrative actions, backup access, and restore operations to support investigation.

Jaeger UI should not be published directly to the Internet without appropriate authentication and access controls. TLS protects transport, yet does not replace authorization.

### 7.3. Isolating Data by Environment and Tenant

When multiple teams or tenants share a tracing platform, define clear data boundaries. Options can include separate backends, separate indices/keyspaces, separate namespaces and workloads, or gateway and storage tenancy mechanisms where supported by the architecture.

Never assume adding a **tenant.id** attribute to spans automatically creates data isolation. If the backend does not enforce per-tenant authorization, users can query other teams' data even when traces carry tenant labels. Test with accounts across each role and confirm queries cannot cross designed boundaries.

### 7.4. Data Deletion and Legal Hold

When traces expire, ensure deletion policies cover:

- Primary storage and archive storage.
- Corresponding indices, tables, or keyspaces.
- Scheduled snapshots and backup copies.
- Copies exported to analytics systems or other data stores.
- Caches, test copies, and temporary data created during investigations.

If a legal hold requirement applies, there must be a mechanism to pause deletion specifically for the designated dataset while recording the approver, justification, scope, and end date. Never halt the entire lifecycle policy just because a single trace needs longer retention.

Immutable backups or unmodifiable snapshots may continue holding data already deleted from primary until the backup expires. Policies must define how deletion requests apply to backups—such as restricting access, marking backups superseded, and ensuring deleted data does not return upon restore. After a restore, active deletion requests and legal holds must be reapplied.

## 8. Monitoring and Operating Policies

Retention and backup are continuous operational processes requiring metrics and alerts. Useful checks include:

| Item | Signals to Monitor | Action on Anomaly |
|---|---|---|
| Primary capacity | Index/keyspace size, daily growth rate | Review ingest, sampling, shards, and TTL |
| Retention | Oldest index age, ILM/ISM status, last cleaner run | Fix policies or restore index management jobs |
| Cassandra TTL | TTL settings and compaction/tombstone rate | Check schema, compaction, and cluster load |
| Archive | Saved trace count, oldest trace age, archive size | Review saving criteria and retention periods |
| Backups | Latest snapshot timestamp, job status, size, and errors | Investigate job, repository, and access permissions |
| Restore drills | Actual RPO/RTO and query success rate | Update runbooks and drill schedule |
| Security | TLS, access permissions, secret rotation, and audit logs | Revoke credentials or adjust policies |

Maintain dashboards or periodic reports showing the latest backup time, latest restore test time, oldest data age, archive capacity, and lifecycle policy health. Alerts must route to accountable owners with clear severity and remediation steps.

## 9. Practical Scenario

An e-commerce system writes an average of 40 GB of traces per day. The operations team wants to query regular traces for 14 days, retain incident-linked traces for up to 180 days, and be able to recover the system after losing a storage cluster.

A design could include:

1. Jaeger Collector writes traces to primary Elasticsearch or OpenSearch.
2. ILM/ISM manages rollover and deletes primary data after 14 days.
3. When a trace relates to an incident, the responder saves that trace into archive and tags the incident ID in the incident management system.
4. Archive has a 180-day retention policy, deleting afterward unless under legal hold.
5. Backend takes periodic snapshots and stores copies in object storage isolated from the production cluster.
6. Jaeger configs, ILM/ISM policies, index templates, secrets, and manifests are backed up separately through secure workflows.
7. Operations runs restore drills, queries known trace IDs, and measures actual RPO/RTO.

Logical primary capacity in this example is roughly 560 GB before replicas and overhead (40 GB/day × 14 days). Archive capacity depends on selected trace counts and individual trace sizes; do not assume archive always remains small without limits and review procedures.

If traces go missing after a deployment, the team must isolate where loss occurred: SDK dropped due to sampling, Collector failed to export, backend rejected writes, lifecycle policy deleted early, or backup is insufficiently recent. Separating each layer guides the right recovery action and prevents extending retention unnecessarily.

## 10. Pre-Production Checklist

- [ ] Approved retention policies exist for primary, archive, and backups.
- [ ] TTL or ILM/ISM is configured, tested, and alerted if not running.
- [ ] Archive backend is declared separately and users know traces must be saved explicitly.
- [ ] Sensitive data is minimized or stripped before writing to storage.
- [ ] OTLP and backend connections use TLS; secrets are securely managed.
- [ ] Jaeger UI and backends have appropriate authentication, authorization, and network isolation.
- [ ] Backups cover traces, archives, schemas, metadata, lifecycle policies, and recovery configs.
- [ ] Backups are stored outside the production fault domain with dedicated retention.
- [ ] Restore drills have been executed in an isolated environment, measuring RPO/RTO and verifying real traces.
- [ ] Procedures for data deletion, legal holds, and handling data in backups are documented.
- [ ] Accountable owners exist for retention, archiving, backups, restores, and access reviews.

## References

- [Jaeger 2.23 — Storage Backends and Archive Storage](https://www.jaegertracing.io/docs/2.23/storage/)
- [Jaeger 2.23 — Elasticsearch: Index Management and ILM](https://www.jaegertracing.io/docs/2.23/storage/elasticsearch/)
- [Jaeger 2.23 — Cassandra TTL and Schema](https://www.jaegertracing.io/docs/2.23/storage/cassandra/)
- [Jaeger 2.23 — OpenSearch Storage](https://www.jaegertracing.io/docs/2.23/storage/opensearch/)
- [Jaeger 2.23 — Architecture and Kafka Buffer](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger 2.23 — Configuration and Storage Extension](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Elasticsearch — Snapshot and Restore](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore)
- [OpenSearch — Snapshot and Restore](https://docs.opensearch.org/latest/tuning-your-cluster/availability-and-recovery/snapshots/snapshot-restore/)
- [OpenSearch — Restoring ISM from a Snapshot](https://docs.opensearch.org/latest/im-plugin/ism/restore/)
