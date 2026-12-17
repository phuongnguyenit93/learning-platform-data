# ClickHouse: Experimental Support Status and Version-Specific Verification Requirements

Within the **OBSERVABILITY_TRACING_TOOLING_JAEGER** module, this lesson helps evaluate ClickHouse when considering it as a trace storage backend for Jaeger v2. Jaeger v2 ingests traces via OpenTelemetry/OTLP and runs on an OpenTelemetry Collector pipeline; data must then be written to storage and read back through Jaeger's query layer. ClickHouse is a columnar analytical database that can suit high-volume query and aggregation workloads, yet an integration or plugin appearing in source code does not mean every Jaeger v2 build officially supports it or considers it production-ready.

ClickHouse support status must be verified against the exact Jaeger version, binary/container distribution, packaged integration, and accompanying storage/query configuration. If the documentation of the deployed release marks the feature as experimental, treat that as a real operational constraint: APIs, schemas, migrations, performance, upgradability, and support levels may change. This lesson covers how to verify support scope, inspect write and read paths, evaluate the data model, run load tests, and decide whether to deploy it.

## 1. Understanding What Experimental Status Means

A backend described as **experimental** may already run in certain environments or have an initial integration, yet lacks the stability guarantees of a fully supported backend. Depending on the project and release, experimental status can imply one or more of the following:

- Configuration or schemas may change across versions.
- Some query features, filters, or data types may not be fully supported.
- Data migrations and version upgrades lack guaranteed compatibility workflows.
- Performance and scalability have not been validated across diverse production workloads.
- Documentation, dashboards, operational tooling, or recovery procedures may be limited.
- The integration may belong to a separate distribution, extension, or external project rather than shipping in the official Jaeger binary.

Do not assume ClickHouse can never be used in production simply because of an experimental label. Likewise, do not assume a successful test proves the integration is officially supported. Decisions must rest on release documentation, feature scope, support commitments, and test results from the exact deployment build.

Distinguish three statuses:

| Status | Interpretation | Action |
|---|---|---|
| Fully supported by release | Release documentation declares the backend and needed features supported | Evaluate against production requirements and SLAs |
| Experimental / preview | Testable, yet carries limitations or subject to change | Use for PoC, limit scope, and prepare fallback plans |
| Community/custom integration | Supplied outside the distribution or self-maintained by the organization | Verify ownership, source code, maintenance, security, and compatibility |

Terminology may vary across projects. Use the exact wording from Jaeger documentation and the specific integration under review; never relabel experimental as stable on your own.

## 2. Identifying the Exact Version and Distribution

Before attempting to configure ClickHouse, record the exact software running. Knowing only "Jaeger v2" is insufficient because different releases package different components or alter configuration schemas.

Collect at minimum:

- Jaeger v2 version and build/commit if published.
- Container image name, tag, and digest.
- Collector distribution or Jaeger binary in use.
- List of extensions, receivers, processors, connectors, and exporters built into the binary.
- ClickHouse server version, engine/table features, and connection protocols.
- Integration or storage adapter version connecting Jaeger to ClickHouse.
- Current schema version and migration status.

In Kubernetes, begin by inspecting running workloads and actual images:

~~~bash
kubectl -n <namespace> get deployments,statefulsets,pods
kubectl -n <namespace> get pods -o wide
kubectl -n <namespace> describe pod <jaeger-pod>
~~~

Replace **<namespace>** and **<jaeger-pod>** with your cluster names. Verify the image tag and digest from the pod spec or workload description; do not rely solely on tags in Helm values files, as tags may be overridden or resolve to a different digest.

Then match that release to documentation and source code of the same version. Prefer docs tied to the running tag/release rather than the latest development branch. If ClickHouse only appears in development branch documentation, that does not prove the deployed release binary includes that component.

## 3. Verifying That the Integration Covers Both Write and Read Paths

A trace storage system requires at least two independent capabilities:

1. **Write path:** receive spans, perform required transformations, and write traces into ClickHouse.
2. **Read/query path:** search traces by Trace ID, service, operation, time, duration, and tags, then return results to the Jaeger UI or compatible APIs.

An exporter writing OTLP or spans into ClickHouse does not automatically create a complete storage backend for Jaeger. Without a reader/query adapter understanding that schema, data may sit in the database while Jaeger cannot search or display traces.

Diagram the components of the actual integration:

~~~text
Applications
   |
   | OTLP
   v
Jaeger v2 / OpenTelemetry Collector
   |
   v
Receiver and traces pipeline
   |
   v
Storage writer / adapter
   |
   v
ClickHouse
   ^
   |
Storage reader / query adapter
   |
Jaeger Query / API / UI
~~~

The diagram is a logical model. Component names, wiring, and adapter placement depend on the specific integration. Do not assume any arbitrary ClickHouse exporter can serve as Jaeger's storage backend.

Questions to answer:

- Which component receives spans and which component performs the write?
- Is the writer bundled in the running binary or does it require a separate extension?
- Does a reader/query adapter exist and is it compatible with that Jaeger v2 release?
- Can Jaeger Query search by Trace ID, service, operation, tags, and time range?
- Do trace details preserve parent-child relationships, span links, events, status, and resource attributes?
- Are pagination/limits, timeouts, and concurrent queries supported?
- Are migration and schema verification mechanisms provided?

If only the write path has been verified, record the outcome as "tested data writes", not "Jaeger supports ClickHouse as complete storage".

## 4. Evaluating the Trace Data Model

A span is more than an operation name and duration. The backend must store enough information to reconstruct traces and execute Jaeger's required queries.

Key data groups include:

| Data Group | Examples | Why It Is Needed |
|---|---|---|
| Identifiers | Trace ID, Span ID, Parent Span ID | Group spans into a trace and build the tree |
| Timing | Start timestamp, duration | Time-range search, sorting, and latency analysis |
| Operation identity | Service name, span name, span kind | Filter by service and operation |
| Outcome | Span status, status description | Find error traces and analyze outcomes |
| Attributes | Span attributes, resource attributes | Filter by HTTP, RPC, database, or business data |
| Events | Span events and timestamps | Retain exceptions or milestones inside a span |
| Links | Span links and target context | Represent asynchronous or multi-source relationships |
| Extra context | Tracestate and other needed metadata | Preserve context per backend capabilities |

ClickHouse stores data in a columnar layout suited for analytical workloads and large data scans. However, trace queries typically combine filters on time, service, operation, Trace ID, and attributes of varying cardinality. Table design, sort keys, partitions, indexes, or data skipping must reflect actual queries.

Do not assume a columnar schema is automatically fast for every trace query. Searching traces by rare tags, reconstructing all spans of a Trace ID, or filtering on dynamic attributes can carry very different cost profiles. Inspect how the integration maps attributes into fixed columns, maps, JSON, or other structures, as well as how the reader constructs queries.

## 5. Weighing ClickHouse Strengths and Limitations

ClickHouse is often chosen for large-scale analytical workloads due to columnar storage, compression, and fast aggregations. Those traits can help when analyzing vast span counts or correlating trace data with other telemetry.

Still, trace workloads impose specific demands:

- **Trace ID lookup:** operators often need rapid retrieval of all spans in a specific trace.
- **Service and time search:** trace lists must be filtered within a time window.
- **Tag filtering:** span attributes can be diverse, sparse, and high-cardinality.
- **Detail reads:** the UI must build span trees, events, links, and full metadata.
- **Continuous ingestion:** writes must absorb bursts, retries, and load from multiple Collector replicas.
- **Retention:** old data must be deleted or retained per policy.
- **Upgrades:** schemas and adapters must stay compatible across Jaeger or ClickHouse changes.

Analytical strengths do not guarantee low interactive query latency. Fast writes do not prove fast trace reads; benchmarking a Trace ID lookup does not prove service/tag searches are fast. Benchmark each query type and mixed workloads separately.

## 6. Verifying Schema and Migrations

A storage backend needs a schema that can be created, inspected, and upgraded. Before deploying, determine how the integration manages schemas:

- Auto-creates tables on startup.
- Requires running a standalone migration tool.
- Uses SQL schema files bundled with the release.
- Requires operators to pre-create databases, users, tables, or policies.
- Tracks version metadata to identify the current schema.

Do not invent tables by guessing column names or copying schemas from another version. Writer and reader must agree on the schema; a table that accepts writes can still be incompatible with the query adapter.

Before upgrading:

1. Record Jaeger, adapter, and ClickHouse versions.
2. Identify the active schema version.
3. Read migration instructions for the exact target version.
4. Create backups or snapshots per backend capabilities.
5. Test migration on a representative copy of data.
6. Verify reading old traces and writing new traces post-migration.
7. Prepare a rollback procedure, covering both data and binary compatibility.

If an experimental integration lacks supported migrations or a verified recovery path, that poses substantial production risk. Do not treat a Pod starting cleanly as proof the schema upgraded safely.

## 7. Verifying Configuration for the Exact Release

Jaeger v2 configuration follows the OpenTelemetry Collector component and pipeline model, yet component names, configuration fields, and storage initialization depend on the distribution and built extensions. Therefore, no single generic ClickHouse YAML snippet is guaranteed to work across all Jaeger v2 builds.

Check in order:

1. Storage documentation for the exact Jaeger release.
2. List of components compiled into the running binary or image.
3. Configuration schema of the exact storage adapter.
4. How endpoints, databases, TLS, and authentication are declared.
5. How writer and reader/query are configured.
6. How schema migrations and database permissions are handled.
7. How components wire into the traces pipeline or storage provider.

When validating configs, distinguish syntax accepted by the parser from an operationally runnable setup. Syntactically valid YAML can still reference an unbuilt component, use renamed fields, or omit a query backend.

Connection secrets must be managed securely. Use Secrets or a secret manager for usernames/passwords, certificates, and keys; never commit credentials into values or public configuration files. Verify TLS, authentication, least privilege, and network boundaries between Collectors, Jaeger Query, and ClickHouse.

## 8. Running a Reproducible PoC

A useful PoC tests write paths, read paths, queries, and operations. Create test traces with known structures, including:

- A trace with multiple parent-child spans.
- A trace with span links or asynchronous branches.
- Spans with status `UNSET`, `OK`, and `ERROR`.
- Spans with attributes, events, and resource attributes.
- Multiple services and operations.
- Short-duration, long-duration, and overlapping spans.
- A trace with a higher-than-average span count.

After sending via OTLP, verify sequentially:

| Check | Expected Verification |
|---|---|
| Ingestion | Writer accepts and stores traces without unexpected errors or drops |
| Trace ID lookup | Query returns all spans of the test trace accurately |
| Service/operation search | Traces are discoverable by service and operation |
| Time range | Results fall inside the requested time window |
| Duration filter | Duration filter returns results matching test data |
| Tags/attributes | Key/value queries return the right traces |
| Trace structure | Parent-child, links, events, and status are preserved |
| UI/API | Jaeger renders details and queries work via the real read path |
| Restart/recovery | After restarting components, written traces remain queryable |
| Retention | Expired data is handled per configured policy |

Do not validate solely by running SQL queries directly against ClickHouse. Successful SQL proves data exists in the database, but does not prove Jaeger Query can read and reconstruct traces properly. Final checks must pass through the actual API/UI operators will use.

## 9. Benchmarking Queries and Ingestion

Measure load categories independently rather than relying on one overall throughput figure:

**Ingestion**

- Average and peak spans/second.
- Latency from Collector receipt until data becomes queryable.
- Retries, write errors, queue backlogs, and dropped spans.
- ClickHouse CPU, RAM, disk I/O, and network utilization.

**Queries**

- Lookup by Trace ID.
- Search by service and time range.
- Search by operation and tags.
- Fetching traces with large span counts.
- Concurrent queries from multiple users or dashboards.
- Query p50/p95/p99 latencies and timeout rates.

**Data Lifecycle**

- Daily storage growth.
- Compression ratio and index overhead.
- Time taken for data deletion or expiration.
- Impact of merges, replication, and backups on queries.
- Recovery time after node failure or disconnect.

Use data with production-like distributions. A small dataset with few attributes and one service cannot represent multi-tenant workloads with diverse services, tags, and large traces.

## 10. Safe Rollout and Operations

While an integration remains experimental, start in an isolated environment or a bounded group of services. Avoid shifting all production traces to a new backend before verifying queries, retention, migrations, and rollback.

Operational safeguards:

- Pin images by tag and digest; document Jaeger, adapter, and ClickHouse versions.
- Restrict database privileges for writer, reader, and migration roles.
- Separate ingestion and query credentials if supported by the integration.
- Enable TLS and enforce network policies.
- Monitor write errors, read errors, queues, query latency, and capacity.
- Configure alerts when storage stops accepting spans or queries fail to return data.
- Maintain backups/snapshots and test restores regularly.
- Clearly document integration ownership and upgrade workflows.
- Keep a fallback path to a proven backend.

If running multiple Collector replicas, evaluate concurrent write behavior and retries to prevent duplicate or lost data. If scaling query services independently, verify connection pools and concurrent query load. Do not assume ClickHouse's native scalability automatically overcomes adapter or schema limits.

## 11. Decision Criteria for Production Readiness

Use this table to document evaluation findings:

| Criterion | Meets Bar When | If Not Met |
|---|---|---|
| Release support | Version-matched docs confirm support scope and status | Keep at PoC; do not declare stable |
| Component availability | Actual binary contains required writer and reader/query | Choose another distribution/integration or stop |
| Query completeness | Finds and reconstructs traces accurately across needed fields | Do not use as primary backend |
| Schema lifecycle | Verified migrations, backups, and rollbacks exist | Not yet suitable for production |
| Performance | Ingestion and queries meet SLOs under representative load | Tune or reject |
| Reliability | Clear retry, recovery, and error visibility exist | Restrict testing scope |
| Security | TLS, secrets, least privilege, and network controls verified | Do not ingest sensitive data |
| Operations | Defined owner, runbooks, alerts, and upgrade path | Not operationally ready |
| Data lifecycle | Retention, backup, and restore meet requirements | Do not store critical data |

Conclusions should explicitly state tested versions, commit/image digest, integration used, configuration, benchmark results, known limitations, and the decision. Avoid broad claims like "Jaeger v2 supports ClickHouse" when results apply only to a specific extension or build.

## 12. Version-Specific Verification Workflow

1. Record the Jaeger v2 release, image digest, distribution, and ClickHouse version.
2. Open storage docs for that exact release and check ClickHouse's stated support status.
3. Determine whether the integration is an official component, a distribution extension, or a community adapter.
4. Check the binary for matching writer and reader/query components; confirm config schema.
5. Verify schema, migrations, database privileges, TLS, and secrets.
6. Build a PoC with representative traces and verify both write and read paths through Jaeger.
7. Benchmark ingestion, search, concurrent queries, retention, and recovery.
8. Test upgrades on a data copy and verify rollback.
9. Compare results against SLOs, security requirements, retention, and operational capacity.
10. Document findings tied to the exact release and tested limits; re-evaluate whenever upgrading Jaeger or the integration.

## 13. Checklist Before Accepting ClickHouse as Storage

- [ ] Recorded exact Jaeger v2 version, image digest, and distribution.
- [ ] Read release-specific documentation rather than inferring from the latest dev branch.
- [ ] Verified how the ClickHouse integration is packaged or installed.
- [ ] Confirmed both writer and reader/query adapters exist.
- [ ] Verified schema, migrations, and data compatibility.
- [ ] Tested Trace ID lookup, service search, operation, duration, and tags.
- [ ] Confirmed parent-child relationships, span links, events, status, and resource attributes are preserved.
- [ ] Tested queries via Jaeger API/UI, not just direct SQL queries.
- [ ] Benchmarked ingestion, query latency, concurrent load, and retention.
- [ ] Tested restarts, recovery, backup, restore, and rollback.
- [ ] Credentials stored in Secrets/secret manager; TLS and least privilege enabled.
- [ ] Metrics, logs, alerts, and runbooks in place for storage write/read failures.
- [ ] Conclusion clearly states experimental vs. stable status of the tested release.

ClickHouse can be an option worth evaluating for trace workloads, yet support status and readiness depend on the specific release, distribution, and integration. Only accept the backend after verifying both write and read paths, schemas and migrations, Jaeger queries, performance, and recoverability. Tie conclusions to the exact tested versions so subsequent upgrades can be evaluated on evidence rather than assumed compatibility.
