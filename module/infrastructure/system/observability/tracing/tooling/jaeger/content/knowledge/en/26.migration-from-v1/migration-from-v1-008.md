# Verifying Storage Data Compatibility and Read APIs Used by Existing Tools

When migrating from Jaeger v1 to Jaeger v2, you must validate two independent contracts: whether stored trace data can be accurately read by the new backend, and whether external tools can continue reading traces through the APIs they rely on. A Jaeger v2 deployment starting up cleanly does not prove these two contracts are compatible. The Query service may run yet fail to read legacy schemas/indices; or data may render properly in the Jaeger UI while dashboards, scripts, and internal apps break due to changed endpoints, response schemas, or semantics.

Jaeger v2 adopts an architecture based on the OpenTelemetry Collector with different component/pipeline configuration than v1. Consequently, migration must verify the storage backend, data layout, query config, HTTP/gRPC APIs, and every external consumer separately. This article establishes a process for inventorying, compatibility testing, phased migration, and evidence-backed rollback.

## 1. Two Types of Compatibility That Must Be Tested Separately

**Storage data compatibility** answers whether Jaeger v2 can accurately read traces written by Jaeger v1 from the existing backend or a copy of the data. This covers backend type, schema, index mappings, templates, key/column layouts, timestamps, tag encoding, and storage client versions.

**Read API compatibility** answers whether consumers can continue searching and retrieving traces via the contracts they currently use. Consumers may include Jaeger UI, Grafana, internal dashboards, operational scripts, incident services, reports, or custom applications.

~~~text
                         Jaeger v1
                             |
                 +-----------+-----------+
                 |                       |
                 v                       v
          Stored trace data          Query API v1
                 |                       |
                 |                       +--> Grafana
                 |                       +--> scripts
                 |                       +--> internal tools
                 |                       +--> custom clients
                 |
                 v
          Migration validation
                 |
        +--------+--------+
        |                 |
        v                 v
   Jaeger v2 storage   Jaeger v2 Query/API
        |                 |
        v                 v
  Trace correctness   Consumer contract tests
        |                 |
        +--------+--------+
                 |
                 v
           Cutover decision
~~~

The two compatibility checks can yield different outcomes:

- Storage compatible, API incompatible: old traces load in the new UI, but external tools break.
- API compatible, storage incompatible: endpoints return valid response structures, yet historical traces cannot be found or lack data.
- Both compatible: data correctness, access controls, performance, and error handling must still be validated.
- Neither compatible: data migration and consumer updates are required prior to cutover.

Never use a single smoke test to declare a migration successful.

## 2. Inventorying Jaeger v1 Storage Backends

Before modifying systems, document which backend Jaeger v1 uses and how data is structured. Deployments may use Elasticsearch/OpenSearch, Cassandra, Kafka as a transport tier, Badger, or another backend depending on version and config. Do not infer the backend from chart or Pod names; read active deployment configurations and verify against the storage cluster.

Information to inventory:

| Item | Details to Record |
|---|---|
| Backend type | Backend name and version |
| Endpoint/cluster | Corresponding cluster, namespace, keyspace, or bucket |
| Schema | Index templates, mappings, tables, keyspaces, and versions |
| Retention | TTL, index lifecycle, or cleanup policies |
| Data volume | Trace/span counts, storage size, growth rate |
| Authentication | Users, roles, TLS, secret references |
| Topology | Replication, shards/partitions, zones |
| Client compatibility | Storage plugin/driver version |
| Backup | Snapshot, export, and restore procedures |
| Ownership | Backend admin team and cutover approver |

Archive sanitized configs (with secrets stripped) along with Jaeger v1 and storage client versions. Never place passwords, tokens, or private keys in migration documents.

## 3. Verifying Backend Support in Jaeger v2

Jaeger v2 uses OpenTelemetry Collector component configurations. Packaged storage components, exporters, extensions, and schemas can vary across distributions and images. Do not assume every backend in Jaeger v1 has identical support in Jaeger v2, nor assume v1 component names or configs copy over verbatim.

For your active backend, verify:

1. Does the target Jaeger v2 release provide a component to read/write that backend?
2. Is the component included in the official image or does it require a custom distribution?
3. Is your backend version inside the supported compatibility matrix?
4. Do endpoint, TLS, authentication, or connection pool settings change?
5. Are old schemas/index versions read directly or do they require migration?
6. Do retention, archiving, and cleanup mechanisms remain equivalent?
7. Does the v2 Query service support reading data written by v1 in that backend?

If release documentation does not confirm legacy schema readability, treat it as unverified. Test on a copy of the data and obtain sign-off from the storage owner before cutover.

## 4. Distinguishing Physical Storage from the Logical Trace Model

A trace may be persisted across multiple documents, rows, or records. Physical layout depends on the backend and storage plugin version. The logical model expected by reading tools typically consists of:

- Trace ID and Span ID.
- Parent Span ID and span relationships.
- Service name and operation name.
- Span kind, start time, duration, and status.
- Resource attributes and span attributes.
- Events, links, and process metadata.

Two versions may represent identical logical data while indexing or serializing physical records differently. Conversely, a backend may preserve documents unchanged while the Query service alters how a field is interpreted.

When comparing, check all layers:

| Layer | Question |
|---|---|
| Physical | Are old indices/tables/records read without errors? |
| Logical | Do Trace IDs, spans, parents, timestamps, tags, and statuses retain their meaning? |
| Query | Do searches by service, operation, tags, and time range return equivalent results? |
| Display | Does the UI render timelines, durations, services, and errors accurately? |

Do not check document counts or index counts alone. Data may exist completely while query mappings or timestamp interpretations are wrong.

## 5. Inspecting Schemas, Index Templates, and Mappings

For Elasticsearch/OpenSearch, schemas may involve index templates, mappings, aliases, shard settings, and index naming conventions. Check:

- Are legacy indices recognized by the v2 Query service?
- Do trace ID, span ID, service name, operation, timestamp, and tag fields have compatible types?
- Did mappings change between `text` and `keyword` or vice versa?
- Do new fields have sane default behavior on old documents?
- Do aliases and index patterns point to the intended data?
- Could a new template accidentally apply to old indices or write new data with mismatched mappings?
- Do retention/ILM policies continue executing properly?

Never run template recreation or reindex commands directly in production just to test. Take a snapshot or index clone, test in an isolated namespace/cluster, and compare results. Reindexing can consume substantial I/O, disk, and CPU; create a dedicated capacity plan.

For Cassandra or tabular backends, inspect keyspaces, table schemas, partition keys, clustering columns, TTL, and consistency settings. For file-based backends, inspect data formats, file locks, directory layouts, and version compatibility constraints. Every backend requires its own verification procedure.

## 6. Never Share Storage Between Versions Without Explicit Support

Do not assume Jaeger v1 and v2 can write concurrently to the same backend or open the same data directory. Two versions may:

- Write different document structures or fields.
- Create incompatible indices/templates concurrently.
- Interpret TTL/retention differently.
- Run client versions with conflicting schema migration behaviors.
- Lack lock or transaction coordination on local file backends.

Parallel read comparison is only safe when the backend supports concurrent readers and reads have zero side effects. To test writers, use an isolated cluster or replica. Never allow both versions to write into the production backend during testing unless documentation confirms that setup is supported.

## 7. Checking Retention and Historical Data

A migration may preserve new traces while breaking queries for historical traces if index patterns, TTL, or query time ranges shift.

Pick representative traces:

- Recent traces from the last few minutes.
- Older traces still within retention.
- Traces near the retention boundary.
- Traces with many spans, events, and attributes.
- Both failing and successful traces.
- Multi-service traces.

Record trace IDs and timestamps before migration. Then query those exact trace IDs in Jaeger v2. Do not rely on service/time-range search as sole proof, since results depend on indices and query limits.

Verify retention in the actual backend. If v1 relied on storage TTL while v2 uses a different policy, historical data may expire prematurely or accumulate longer than planned. Adjusting retention alters storage footprint and cost and requires explicit approval.

## 8. Verifying Trace Data Against a Sample Set

Build a test trace suite with fixed IDs and known attributes. For each trace, record:

| Field | Value to Compare |
|---|---|
| Trace ID | Exact value, unchanged |
| Span count | Expected total span count |
| Span IDs | List of IDs or representative sample |
| Parent relationships | Accurate parent/child structure |
| Service names | Accurate resource/service values |
| Operation names | Not missing or altered |
| Start time/duration | Same units and semantics |
| Status | Error/OK and descriptions |
| Attributes | Keys, types, and values |
| Events/links | Counts and critical payloads |

Compare traces field by field rather than raw JSON diffs. Responses may order fields or spans differently while remaining semantically equivalent. However, trace IDs, parent-child relationships, timestamps, and statuses must meet business requirements.

If sampling is enabled, use test traces guaranteed to be retained or explicitly record sampling decisions. Do not blame data loss if a trace was dropped by sampling before reaching storage.

## 9. Read APIs Commonly Used by External Tools

Consumers may call various APIs:

- HTTP Query API for searching traces and fetching traces by ID.
- Service/operation endpoints for populating dropdowns or filters.
- Dependencies API for rendering service graphs.
- gRPC or protobuf services if an organization runs custom clients.
- Metrics API or SPM integration for querying RED metrics.
- Internal endpoints called by a custom dashboard or UI.

Not every endpoint used by Jaeger UI is a public API with compatibility guarantees. Check official Jaeger v1/v2 documentation, release schemas, and API stability status. If a consumer calls an internal endpoint, log the risk and evaluate migrating to a supported interface.

Some Jaeger v1 deployments expose routes such as `/api/traces`, `/api/services`, or `/api/operations`. These are merely common query route patterns; do not treat them as universal contracts across all releases or v2 configurations. Routes, parameters, response schemas, and authentication must be verified against the exact running version.

## 10. Inventorying Consumers Before Migration

Locate all systems reading Jaeger data:

| Consumer | Items to Inventory |
|---|---|
| Jaeger UI | UI version, routes, Query endpoint |
| Grafana datasource | URL, plugin/version, query mode, auth |
| Internal dashboards | HTTP calls, JSON fields, and transforms |
| Operational scripts | Endpoints, parameters, parsing, timeouts |
| Incident portal | Deep links, trace IDs, environments/tenants |
| Custom services | Client libraries, generated protobuf, retries |
| Data exports/reports | Search semantics, pagination, time ranges |

For each consumer, record owner, criticality, client version, API operations, authentication method, call frequency, and test plan. Unowned or untested consumers represent cutover risks to resolve upfront.

## 11. Comparing v1 and v2 API Contracts

An API contract encompasses more than a URL:

- HTTP method or RPC method.
- Path/service name.
- Query parameters and request bodies.
- Data types and timestamp formats.
- Response fields, nested objects, and nullability.
- Error codes and error semantics.
- Pagination, sorting, limits, and defaults.
- Authentication, authorization, and tenant context.
- Timeouts, rate limits, and retry behavior.

Build a table per operation:

| Operation | Consumer | v1 Contract | v2 Contract | Result |
|---|---|---|---|---|
| Search traces | Dashboard | Sample request/response | Sample request/response | Compatible/Needs change |
| Get trace by ID | Incident tool | Trace model | Trace model | Compatible/Needs change |
| List services | UI/custom tool | Service list | Service list | Compatible/Needs change |
| List operations | Dashboard | Parameters/result | Parameters/result | Compatible/Needs change |
| Dependencies | Service map | Graph schema | Graph schema | Compatible/Needs change |

Do not mark an operation compatible solely because both endpoints return HTTP 200. Compare payloads, errors, pagination, and empty-result behavior.

## 12. API Changes Likely to Break Consumers

### Paths and Routing

Reverse proxies, base paths, or Query service deployments can change URLs. Clients hard-coding hosts/paths must be updated or moved to environment-driven config.

### Response Schemas

Fields may be renamed, retyped, nested deeper, or removed. Code parsing JSON via dynamic lookups may silently return empty data instead of throwing errors immediately.

### Timestamps and Durations

Check timestamp units, timezones, precision, and durations. A client expecting milliseconds while the server returns microseconds/nanoseconds will render skewed durations.

### Tags and Attributes

Legacy tag models may map to span/resource attributes. Consumers must know which fields live on resources, spans, events, or processes. Do not flatten everything into one map if semantics differ.

### Pagination and Limits

Default limits or pagination styles may change. Dashboards might display truncated results silently without raising errors. Check cursor/offset handling and behavior at limits.

### Error Semantics

`404`, `400`, `401`, `403`, `429`, `500`, and timeouts require distinct handling. Clients must not treat every error as “trace not found”.

## 13. Testing APIs with Sample Requests

Craft sample requests mirroring actual consumers and record:

- URL or RPC method.
- HTTP method.
- Sanitized query parameters/body.
- Authentication scheme, without storing credentials.
- Status code.
- Summarized response schema.
- Response latency.

Example checking trace retrieval by ID via a verified deployment endpoint:

~~~bash
curl --fail-with-body \
  -H "Accept: application/json" \
  "https://jaeger-v2.example.internal/api/traces/TRACE_ID"
~~~

This path illustrates calling an HTTP Query endpoint; substitute the route confirmed by your Jaeger v2 release docs and config. If the endpoint requires SSO or tokens, use test-environment auth mechanisms and avoid saving secrets in shell history.

Execute identical logical requests against v1 and v2 using the same trace ID, time range, and permissions. Save outputs to compare schemas and semantics. Never compare two requests with differing filters.

## 14. Consumer Contract Tests

Every consumer should have contract tests at the operation level it relies on:

| Test Case | What to Confirm |
|---|---|
| Trace exists | Retrieves exact trace ID and spans |
| Trace does not exist | Empty/404 response matches contract |
| Multi-span trace | Parents, children, events, and links intact |
| Search by service | Service name and time range accurate |
| Search by tag/attribute | Filter semantics equivalent |
| Large result sets | Limits and pagination behave properly |
| Invalid input | Clear validation errors |
| Unauthenticated | 401 or redirect per policy |
| Unauthorized | 403 or designed behavior |
| Backend timeout | Client timeouts/retries work cleanly |
| Rate limited | 429 and retry-after handled if present |

Contract tests must execute against real server and target versions. Mock servers verify client parsing but cannot prove the real Query service shares identical semantics.

## 15. Testing Grafana and Dashboards

Grafana may use the Jaeger datasource or custom dashboards calling the Query API. Before migration:

- Record plugin/datasource versions.
- Check endpoint URLs and authentication.
- Confirm query modes and trace ID linking.
- Test service/operation dropdowns.
- Test time range and tag filters.
- Inspect trace details, span tags, and duration units.
- Verify links from metric exemplars into Jaeger.

A dashboard may load cleanly while panels show "No data" because datasource query types or field mappings are incompatible. Distinguish datasource errors, Query API errors, and genuinely absent traces.

Verify deep links from Grafana to Jaeger UI. URLs must target the right environment and preserve trace IDs intact; SSO logins must redirect back to the exact trace.

## 16. Testing Scripts and Internal Applications

Scripts frequently rely on undocumented quirks:

- Parsing a specific JSON field.
- Relying on array element ordering.
- Assuming service names always follow one format.
- Assuming responses are never empty.
- Retrying every error identically.
- Ignoring pagination.
- Hard-coding routes or ports.

Before cutover, audit each consumer's source/config and centralize endpoints, credentials, timeouts, and limits. Wrap Jaeger APIs behind client adapters to isolate business logic.

If an application uses generated protobuf/gRPC clients, regenerate stubs from schemas released for the target version and check package/service/method compatibility. Never rely on unpublished internal protobuf files as stable contracts.

## 17. Parallel Reads for Comparison

One risk-reduction approach is keeping Jaeger v1 serving reads while testing Jaeger v2 against a data copy or isolated stream. Compare:

- Identical trace IDs across both Query services.
- Identical services/time ranges.
- Span counts and parent-child hierarchies.
- Statuses, durations, tags/attributes, and events.
- Search results and pagination.
- Latency and response byte sizes.

Not all systems support dual-reading the same storage. If both versions cannot act as concurrent readers safely or produce side effects, take a snapshot/copy and run comparisons in an isolated environment.

Never dual-write to the same backend solely to keep two versions in sync unless schema and writer compatibility are confirmed. Dual-writes can introduce duplicates, index conflicts, or data mutations that rollback cannot cleanly undo.

## 18. Storage Transition Strategies

Select a strategy based on your backend and verified compatibility:

### Reuse Existing Backend

Use only when the target Jaeger v2 release supports reading/writing the existing schema and vendor/project docs specify the upgrade path. Requires backups, testing on copies, and a rollback plan.

### Snapshot and Restore to a Test Cluster

Ideal when preserving real data to test Query v2 without impacting production. Check snapshot consistency, version compatibility, index templates, and permissions.

### Reindex or Transform

Use when new schemas cannot read old data directly but a supported conversion process exists. Measure duration, I/O, disk headroom, and consistency; test on a copy first.

### Start Fresh Storage

Suitable when historical data need not be migrated or v1 can remain read-only for a bounded window. Clearly document which historical time ranges are queryable on each system.

Do not pick a strategy solely because deployment looks simpler. Evaluate retention, audit requirements, cost, rollback ability, and historical query needs.

## 19. Phased Cutover

A controlled transition sequence:

1. Freeze unrelated changes during the migration window.
2. Confirm backups/snapshots can be restored.
3. Deploy Jaeger v2 in a test environment against prepared storage.
4. Run storage compatibility tests using historical sample traces.
5. Run API contract tests for all critical consumers.
6. Verify dashboards, deep links, auth, and permissions.
7. Measure latency, error rates, and resource consumption.
8. Schedule cutover timing and notify consumer owners.
9. Shift OTLP traffic per the approved plan.
10. Monitor ingestion, exporter queues, storage writes, and Query.
11. Run smoke tests with both new and historical traces.
12. Close migration only after all acceptance criteria pass.

When possible, roll out by canary or consumer group to limit blast radius. Do not delete Jaeger v1 or legacy data immediately once v2 begins receiving traffic.

## 20. Migration Acceptance Criteria

Define criteria upfront:

| Item | Pass Condition |
|---|---|
| Storage | Backend and schema supported by Jaeger v2 |
| Historical traces | Sample legacy traces read accurately |
| New traces | New traces ingested, persisted, and queryable |
| Trace semantics | IDs, parents, durations, statuses, attributes/events accurate |
| Query API | Consumer contract tests pass |
| Grafana/dashboards | Panels, filters, and deep links function |
| Authentication | SSO, TLS, roles, and tenants enforced |
| Performance | Latency/error rates remain within targets |
| Retention | Historical data policies preserved |
| Recovery | Backup/rollback tested |

Items must have evidence such as test outputs, trace IDs, redacted sample responses, dashboard snapshots, or logs. Never mark criteria passed merely because Pods are Ready or the UI loads.

## 21. Rollback Plan

Design rollback before cutover—do not improvise during an incident.

Clarify:

- Is Jaeger v1 still running and capable of taking traffic back?
- Did v2 modify the storage backend schema?
- Can v1 safely resume reading/writing after v2 has written new data?
- Where will traces generated during the v2 window reside?
- Can consumer endpoints/configs revert quickly?
- Who holds authority to trigger and execute rollback?

If v2 wrote data under a new schema into a shared backend, reverting to v1 may be unsafe. You may need to restore snapshots, use separate backends, or keep v2 online to read newly written data. Never assume rollback is just flipping a Service selector.

During storage migrations, preserve immutable baseline snapshots until the rollback window closes and data owners sign off. Document backup timestamps, backend versions, and tested restore procedures.

## 22. Troubleshooting Storage Compatibility Errors

| Symptom | Possible Cause | How to Verify |
|---|---|---|
| Jaeger v2 fails to start with storage config | Component missing from image or invalid config schema | Inspect component list, config validation, and startup logs |
| Queries for old traces return empty | Index pattern, schema, or retention mismatch | Inspect indices/tables and query directly via supported tools |
| New traces appear but historical traces are missing | Query reads new indices only or old mapping incompatible | Compare index aliases, templates, and backend versions |
| Mapping/type conflict errors | Divergent field schemas between writers | Inspect templates/mappings and sample documents |
| Traces appear but tags are unsearchable | Field mapping or attribute translation changed | Inspect mappings and query semantics |
| Skewed timestamps | Unit/timezone conversion differs | Compare raw start times against responses |
| Slow storage reads | Different index/shard/partition or client settings | Measure backend latency and query plans |
| Rapid data growth post-migration | Retention/TTL policies no longer match | Inspect cleanup jobs and storage growth |

Never edit production index mappings directly to experiment. Clone the data and follow backend-supported migration procedures.

## 23. Troubleshooting Read API Errors

| Symptom | Possible Cause | How to Verify |
|---|---|---|
| 404 after cutover | Route/base path changed or API absent | Check contracts and ingress routing |
| 200 yet consumer displays no traces | Response field/type changed | Capture sample responses and diff schemas |
| Empty service dropdown | Endpoint/response mapping or filter error | Inspect operation lists and resource mappings |
| Grafana No data | Datasource version, query mode, or time range | Run datasource test and inspect live requests |
| Incomplete search results | Pagination, limit, or filter semantics | Compare identical request parameters |
| 401/403 | SSO, token, role, or tenant context | Inspect identity and authorization headers |
| Client timeouts | Query latency, proxy timeouts, or concurrency | Correlate client, proxy, and Query metrics |
| Script parsing failures | JSON schema or timestamp type changed | Run contract tests and update adapters |
| Altered dependency graph | Different API/schema or dependency data | Compare identical time windows and dependency models |

Record Jaeger versions, consumer versions, request operations, statuses, response sizes, and correlation IDs. Never store tokens, cookies, or full trace payloads in tickets.

## 24. Security During Compatibility Testing

Traces can contain URLs, user identifiers, exceptions, database attributes, and internal details. When copying data or responses for testing:

- Use synthetic data or approved snapshots.
- Mask credentials, personal data, and sensitive attributes.
- Restrict read access to storage snapshots.
- Enforce TLS and authentication for both v1 and v2.
- Never expose internal Query APIs to the Internet.
- Avoid logging tokens in shell history or test artifacts.
- Purge test copies per agreed retention schedules.
- Audit queries executed against production data.

Technical compatibility never overrides data protection requirements. An API returning accurate traces while bypassing tenant authorization is still a failed migration.

## 25. Migration Report

The report should cover:

- Jaeger v1 and v2 versions.
- Storage backend, version, and schema.
- Chosen approach: reuse, snapshot/restore, reindex, or fresh storage.
- List of test trace IDs and comparison outcomes.
- List of consumers and API operations.
- Contract test results per consumer.
- Dashboard/deep link/authentication outcomes.
- Before/after Query latency and error rates.
- Retention settings and preserved historical data.
- Backup/restore and rollback evidence.
- Known gaps, owners, and remediation plans.

Distinguish **compatible**, **compatible with configuration change**, **requires migration**, and **not supported**. Never roll everything up as PASS if any consumer remains untested.

## 26. Pre-Cutover Checklist

- Inventoried v1 backend, schemas, indices/tables, and retention.
- Confirmed target Jaeger v2 release ships the required storage component.
- Verified historical data readability via docs or testing.
- Test-restored backups/snapshots.
- Ensured no two incompatible writers access storage simultaneously.
- Queried and compared the historical sample trace suite.
- Inventoried all consumers and API operations.
- Compared API contracts across paths, requests, responses, and error semantics.
- Tested Grafana, dashboards, scripts, and incident links.
- Verified authentication, authorization, tenancy, and TLS.
- Verified performance and query limits meet targets.
- Confirmed rollback readiness and safe retention of baseline data.
- Obtained sign-off from each consumer owner.

## 27. Post-Cutover Checklist

- OTLP receiver ingests new traces.
- Exporter writes cleanly to backend.
- New traces are queryable by trace ID.
- Historical traces remain queryable within committed windows.
- Span counts, parent relationships, and attributes verified.
- Consumer contract tests pass.
- Grafana and dashboards render cleanly.
- Deep links open the right environment and tenant.
- Query latency/error rates stay within targets.
- Retention and storage growth behave as expected.
- Alerts and runbooks reflect the new topology.
- Jaeger v1 shut down only after the rollback window ends and owners sign off.

## 28. Conclusion

Migrating from Jaeger v1 to Jaeger v2 requires proving compatibility for both historical stored data and the read APIs consumed by external tools. Storage compatibility depends on backends, schemas, indices/mappings, retention, and component capabilities in the Jaeger v2 release. API compatibility depends on paths, request/response schemas, timestamps, filters, pagination, error semantics, authentication, and each specific consumer.

Inventory backends and consumers upfront, test on snapshots or isolated environments, compare traces by ID and semantics, and execute contract tests for Grafana, dashboards, scripts, and internal apps. Only cut over with evidence covering legacy data, new traces, APIs, performance, and rollback. Never treat Jaeger v2 booting cleanly or loading its UI as sufficient proof of a safe migration.