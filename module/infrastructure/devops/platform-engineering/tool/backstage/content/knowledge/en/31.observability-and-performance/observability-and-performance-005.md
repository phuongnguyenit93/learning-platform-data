# Monitoring Discovery, Processing, Indexing, and Documentation Publishing Failures

A Backstage portal runs multiple independent yet interconnected pipelines. The Software Catalog must discover metadata sources, read descriptors, process entities, and build relations; Search must collect content from collators and update the index; TechDocs must locate documentation, build sites, and publish output so users can read it. A portal page can still load normally even when one of these pipelines has stopped working. For instance, the catalog may show stale data, new entities may not be ingested, search results may miss components, or TechDocs builds may succeed without documentation appearing on the entity page.

For reliable operations, monitor each stage rather than checking backend HTTP health alone. This lesson explains how to map data flows, design SLIs/SLOs, collect logs/metrics/traces, distinguish discovery, processing, indexing, and publishing errors, and isolate issues by timestamp and specific entity/release. Examples use Backstage running on Kubernetes or containers; illustrative metric names represent organization-instrumented metrics rather than default metrics guaranteed in every Backstage version.

## Learning Objectives

After this lesson, you will be able to:

1. Describe the pipeline from Catalog location/provider through entity processing, stitching, and database storage.
2. Distinguish discovery failures, descriptor validation issues, processor failures, stitching issues, and stale entities.
3. Monitor Search collators, indexing schedules, indexing errors, and result freshness.
4. Distinguish TechDocs build failures from publish/storage/read failures.
5. Design metrics, structured logs, and trace context to correlate across pipelines.
6. Define SLIs/SLOs around freshness, success rate, duration, and user-visible availability.
7. Use dashboards and alerts to catch failures before developers report incidents.
8. Diagnose failures using Kubernetes events, Pod logs, API health, and per-pipeline data.
9. Handle retries, backlogs, rate limits, permissions, and dependency saturation safely.
10. Write incident reports backed by evidence and action items to prevent recurrence.

## 1. Pipeline Map to Observe

### 1.1. Software Catalog

The Catalog does more than read a single `catalog-info.yaml` file. Entities can enter the system via static locations, entity providers, or integrations such as SCM. The Catalog processing engine then reads locations, parses descriptors, runs processors, validates entities, and updates processed relations and metadata. The Catalog persists entity state for the frontend and other plugins to query.

```mermaid
flowchart LR
    A[Git / URL / Static Location] --> B[Location or Entity Provider]
    B --> C[Discovery / Read descriptor]
    C --> D[Parse + Validate]
    D --> E[Entity Processors]
    E --> F[Stitching / Relations]
    F --> G[Catalog Database]
    G --> H[Catalog API / Entity page]
    G --> I[Search Catalog Collator]
```

Different stages fail differently:

- **Discovery:** location not found, provider not running, SCM API returns no data, or URL is unreachable.
- **Read/parse:** missing file, invalid YAML syntax, encoding issue, or unreadable descriptor.
- **Validation:** missing required field, malformed entity reference, or invalid metadata.
- **Processing:** processor throws while normalizing entities, resolving relations, or calling dependencies.
- **Stitching:** entity is saved, but computed relations/metadata are wrong or not updated.
- **Persistence/API:** entity was processed, but the database, API, or cache prevents expected display.

### 1.2. Search Indexing

Search typically pulls data from collators—such as catalog entities or TechDocs—transforms them into documents, and updates the search engine/index. Having an entity in the Catalog does not mean the Search index holds the updated document. Similarly, a successful TechDocs publish does not automatically prove the collator collected the docs and updated the index.

```mermaid
flowchart TD
    C[Catalog API] --> CC[Catalog Search Collator]
    T[TechDocs Storage / Metadata] --> TC[TechDocs Search Collator]
    CC --> N[Normalize documents]
    TC --> N
    N --> S[Search indexing task]
    S --> E[Search engine / index]
    E --> Q[Search API]
    Q --> U[Portal search UI]
```

Search can use different engines and collators depending on configuration. Identify which collators are actually enabled, their schedules, index targets, and document update/delete mechanisms in your deployment.

### 1.3. TechDocs Build and Publish

TechDocs involves reading source documentation, building the site, and publishing output to storage. The frontend TechDocs reader then retrieves published content through the backend/storage integration. TechDocs search indexing is a related but separate flow.

```mermaid
flowchart LR
    R[Repository: docs + mkdocs.yml] --> B[TechDocs Builder]
    B --> O[Static site output]
    O --> P[TechDocs Publisher]
    P --> S[Object storage / local storage]
    S --> API[TechDocs backend API]
    API --> UI[TechDocs Reader]
    S --> C[TechDocs Search Collator]
    C --> I[Search Index]
```

A build can pass while publishing fails due to credentials, bucket permissions, or storage endpoints. Publishing can pass while the reader still fails due to URLs, proxies, or permissions. A working reader with missing search results points to a collator/index freshness failure.

### 1.4. Backend Health Does Not Equal Pipeline Health

A backend process returning healthy HTTP status only proves the process is running and answering that health endpoint. It does not prove:

- Catalog providers refreshed successfully.
- Entity processing has no errors.
- The Search index is up to date.
- The TechDocs builder/publisher is working.
- Developers can search for and open new documentation.

Design health across multiple layers: process health, dependency health, pipeline progress, and user-visible workflows.

## 2. Defining SLIs and SLOs per Pipeline

### 2.1. Freshness Is a Critical Operational Metric

For a developer portal, stale data is often riskier than visible errors. A new Component may be missing from the catalog; ownership may have changed while the entity page still displays the old owner; TechDocs may have published while Search has not yet indexed the new pages.

Define freshness as the time from when a source changes until that change appears where users rely on it:

- Catalog freshness: from source update to updated entity state in the Catalog.
- Search freshness: from catalog/document update to searchable results.
- TechDocs freshness: from docs commit to readable updated documentation.

Do not use task start time in place of when data actually becomes ready. Record timestamps for source change, processing, publish/index, and user-visible verification.

### 2.2. Suggested SLIs

| Pipeline | SLI | How to measure |
|---|---|---|
| Discovery | Location/provider refresh success rate | Successes over total refresh runs |
| Discovery | Discovery freshness | Age of most recent successful source scan/refresh |
| Processing | Entity processing success rate | Successfully processed entities over total attempted |
| Processing | Processing duration | Time from receiving source to updated entity state |
| Processing | Entity error backlog | Count of entities currently in error or awaiting retry |
| Catalog | Entity freshness | Entity age relative to source revision/update time |
| Search | Indexing success rate | Batches/documents indexed successfully |
| Search | Search freshness | Lag from source change to query returning new content |
| TechDocs | Build success rate | Successful builds over total builds |
| TechDocs | Publish success rate | Outputs published successfully over total build outputs |
| TechDocs | Docs availability | Ratio of documentation reads succeeding via reader |
| Cross-pipeline | User workflow success | Developer searches Component and opens TechDocs successfully |

### 2.3. SLO Examples

These numbers are examples illustrating how to define targets. Platform teams should choose thresholds based on developer needs, volume, refresh schedules, and dependency capacity:

| SLI | Target example |
|---|---|
| Catalog source freshness | 95% of source changes appear within 10 minutes |
| Catalog processing | 99% of entity updates have no processing errors within 30 minutes |
| Search freshness | 95% of changes are searchable within 15 minutes |
| TechDocs publish | 99% of builds publish successfully within the defined window |
| TechDocs availability | 99.9% of documentation read requests succeed |
| Cross-pipeline workflow | 99% of synthetic entity-search and docs-open journeys succeed |

SLOs must specify the measurement window, denominator, planned maintenance exclusions, timestamp source, and stale data handling. Do not base SLOs solely on cron intervals when queues/backlogs can delay data further.

### 2.4. Reading Freshness and Success Rate Together

A pipeline with a 100% success rate whose last successful run was two days ago is still unhealthy. Conversely, a batch with a few failing items where most new data reaches users may warrant scoped warnings rather than a full-system outage alert.

Dashboards should display:

- Last successful run timestamp.
- Age of the newest data.
- Time from source update to user-visible update.
- Success/failure counts and backlog.
- Count of items failing longer than threshold.
- Sample count and telemetry freshness.

## 3. Unified Observability Design

### 3.1. How Metrics, Logs, and Traces Complement Each Other

| Signal | Question answered | Example |
|---|---|---|
| Metrics | Is there an issue, how severe is it, and what is the trend? | Error rate, duration, backlog, freshness |
| Logs | Which specific item or step failed and why? | Entity ref, location, processor, task ID, error class |
| Traces | Which components did the request/task traverse and where was it slow? | Provider call, DB query, object storage publish |
| Events | What operational changes happened around the same time? | Deploys, secret rotation, provider config, restarts |

Metrics use labels with controlled cardinality. Never put raw entity payloads, user IDs, repository URLs containing credentials, or document bodies into metric labels.

### 3.2. Correlation Fields

Standardize the following fields in logs/traces where feasible:

- UTC timestamp.
- Service/component and environment.
- Release ID, commit, or image digest.
- Pipeline name and stage.
- Normalized Catalog entity ref or location ID.
- Provider/collator/processor name.
- Task/run ID.
- Correlation ID/trace ID.
- Error class and retry attempt.
- Source revision or content version.

Never log access tokens, OAuth codes, cookies, secrets, or PII-bearing payloads. Use identifiers needed for traceability while complying with retention and access policies.

### 3.3. Metric Naming Convention

Backstage does not guarantee that every deployment comes with the same metrics for Catalog, Search, and TechDocs. You can instrument additional metrics following internal conventions. Suggested example names:

| Example metric | Type | Meaning |
|---|---|---|
| backstage_catalog_refresh_total | Counter | Refresh count by outcome |
| backstage_catalog_processing_total | Counter | Entity processing count by outcome |
| backstage_catalog_processing_duration_seconds | Histogram | Entity processing duration |
| backstage_catalog_processing_backlog | Gauge | Entities awaiting processing/retry |
| backstage_catalog_oldest_pending_age_seconds | Gauge | Age of oldest pending item |
| backstage_search_index_runs_total | Counter | Indexing runs by outcome |
| backstage_search_index_duration_seconds | Histogram | Duration of an indexing run |
| backstage_search_documents_total | Gauge | Document count by index/collator |
| backstage_techdocs_builds_total | Counter | Build outcome |
| backstage_techdocs_publish_total | Counter | Publish outcome |
| backstage_techdocs_build_duration_seconds | Histogram | Build duration |
| backstage_techdocs_publish_duration_seconds | Histogram | Publish duration |
| backstage_techdocs_oldest_unpublished_age_seconds | Gauge | Age of unpublished docs |

This is a suggested metric contract. If you use different names, preserve the semantics and dashboard mappings. Do not assume these metrics appear automatically just from installing Backstage; verify existing instrumentation or add it via plugins/telemetry layers.

### 3.4. Structured Logs

Example Catalog processing log:

```json
{
  "timestamp": "2026-11-30T08:15:21Z",
  "level": "error",
  "service": "backstage-backend",
  "pipeline": "catalog",
  "stage": "processing",
  "entityRef": "component:default/orders-api",
  "locationKey": "url:https://github.com/acme/orders-api/blob/main/catalog-info.yaml",
  "processor": "catalog-model",
  "errorClass": "EntityValidationError",
  "retryable": false,
  "releaseId": "portal-2026-11-30.2",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

Example TechDocs publish log:

```json
{
  "timestamp": "2026-11-30T08:17:04Z",
  "level": "error",
  "service": "backstage-backend",
  "pipeline": "techdocs",
  "stage": "publish",
  "entityRef": "component:default/orders-api",
  "sourceRevision": "8f21d6a",
  "publisher": "object-storage",
  "errorClass": "AccessDenied",
  "retryable": false,
  "releaseId": "portal-2026-11-30.2"
}
```

These examples are illustrative schemas. Detailed error messages should be redacted; logs carry `entityRef` and `sourceRevision` for traceability without containing secrets or document content.

### 3.5. Tracing a Workflow Across Pipelines

A developer updates `catalog-info.yaml` and docs in the same repository. You can correlate traces/events by source revision:

1. SCM provider detects the commit.
2. Catalog refresh reads the descriptor.
3. Processing/stitching updates the entity.
4. Catalog search collator indexes the entity.
5. TechDocs builder builds docs for the revision.
6. Publisher writes output.
7. TechDocs collator updates the search index.
8. Synthetic check searches for the entity and opens docs.

Not every Backstage component shares a single distributed trace automatically. When traces cannot span across boundaries, use release/source revision, `entityRef`, and task ID as correlation keys in logs/metrics.

## 4. Monitoring Catalog Discovery

### 4.1. Observation Points

Discovery starts where Backstage learns about entity sources:

- Static catalog locations in config.
- Location entities registered via API/import.
- Entity providers from SCM or other systems.
- Repository/event providers detecting new descriptors.
- URLs and file paths pointing to catalog descriptors.

Monitor:

- Number of configured and active locations/providers.
- Timestamp of most recent successful refresh/scan.
- Refresh duration and error rate.
- SCM/API request status, rate limits, and latency.
- Number of discovered descriptors.
- Number of lost locations or locations marked invalid.
- Expected entity count vs. discovered entity count.

### 4.2. Distinguishing Discovery from Processing

If a new repository does not appear:

- If the provider did not call the SCM or failed to detect the repo, investigate discovery.
- If the location was created but the descriptor URL returns 404, investigate source path/permissions.
- If the descriptor was read but the entity was rejected, investigate parsing/validation.
- If the entity exists in the Catalog but relations are wrong, investigate processors/stitching.

Do not debug processors when the provider has never discovered the repository. Use source events and location keys to pinpoint the first stage without output.

### 4.3. Discovery Health Checks

A synthetic check can:

1. Read a configured test repository.
2. Verify the provider/location sees the descriptor.
3. Verify the test entity is in the Catalog within the freshness budget.
4. Verify the corresponding source revision has been processed.

Do not create swarms of production repositories or entities for synthetic tests. Use a dedicated fixture/tenant/namespace for monitoring with a cleanup policy.

## 5. Monitoring Catalog Processing and Stitching

### 5.1. Processing Failure Classes

| Class | Symptom | Example |
|---|---|---|
| Parse | Descriptor unreadable | YAML syntax/encoding error |
| Validation | Invalid entity | Missing name, kind, or spec field |
| Processor | Error while processing entity | Relation/metadata processor throws exception |
| External lookup | Dependency unresponsive | SCM API, identity provider, or HTTP lookup timeout |
| Stitching | Incorrect relations/metadata | Missing or stale owner/system relation |
| Persistence | Entity state not updated | DB connection/transaction error |

A validation error should generally not be retried continuously if the descriptor has not changed. An SCM timeout can be retried with backoff. Classify retryable vs. non-retryable errors to prevent pointless backlogs.

### 5.2. Tracking Backlog and Age

Growing backlogs can stem from:

- Providers discovering more sources than processing capacity can handle.
- Slow processors or per-entity external API calls.
- Exhausted database connection pools.
- SCM rate limits.
- Retry loops creating extra work.
- A group of persistently failing entities occupying worker time.

Track both backlog size and oldest pending age. A small backlog with items hours old can still breach freshness SLOs.

### 5.3. Entity Error Budgets

Do not measure only the catalog-wide success rate. Slice by kind, provider, processor, and namespace. A critical provider failing completely can be masked by thousands of other entities continuing to update cleanly.

Questions to answer:

- Which entity failed and from which source?
- After which commit/deploy did the error start?
- Does the error repeat in the same processor?
- How many entities are affected?
- Are critical entities such as System/Group/Component owners stale?
- Are retries helping or only adding load?

### 5.4. Inspecting Entities via the Catalog API

You can use the Catalog read API to verify specific entities. Example:

```bash
curl -sS \
  'https://portal.example.com/api/catalog/entities/by-name/component/default/orders-api' \
  -H 'Accept: application/json'
```

Endpoints, auth, and query syntax may differ across Backstage versions/proxies. Use an organization-approved read-only endpoint and verify the exact `entityRef`. Never put tokens in command history; use your environment's secure authentication mechanism.

When investigating, compare metadata in the response against the `catalog-info.yaml` source. If the source is newer while entity state is old, trace refresh/processing timing. If the entity response is fresh while the UI is stale, inspect caches/frontend/API routes.

## 6. Monitoring Search Indexing

### 6.1. Stages to Observe

Search has at least these logical steps:

1. Collators are registered and invoked on schedule by the scheduler.
2. Collators fetch source documents from Catalog, TechDocs, or other sources.
3. Documents are normalized and tagged with metadata.
4. Indexing tasks write or update documents in the search engine/index.
5. Deletes/updates are applied for documents that no longer exist.
6. Search API returns documents and the frontend displays results.

A collator may finish cleanly while the search engine rejects bulk writes. The index may update while frontend queries use wrong filters or permissions. Monitor every step.

### 6.2. Search Metrics

- Last successful collator run.
- Collator run duration and outcome.
- Documents read, created, updated, and deleted.
- Bulk indexing failure/retry counts.
- Index document count per collator.
- Search engine write latency and health.
- Search query latency/error rate.
- Test document freshness.
- Percentage of synthetic queries returning expected results.

Do not treat an unchanged document count as an error if sources have not changed. Combine document counts with source revisions, run outcomes, and synthetic queries.

### 6.3. Verifying Index Freshness

Create a dedicated test Component with a unique name and description for monitoring. On source update:

1. Verify the Catalog entity updated.
2. Wait for the collator's scheduled run or trigger it via a supported mechanism.
3. Query the Search API with the test entity's unique term.
4. Verify the result contains the expected `entityRef` and updated metadata.
5. Record source update time, catalog update time, and search visible time.

If the new entity exists in the Catalog but not in Search, discovery and processing succeeded, while the Search collator/index has not completed.

### 6.4. Controlled Reindexing

When index corruption is suspected:

- Inspect search engine health, index mappings, and bulk errors.
- Identify which collator is failing.
- Verify credentials, network connectivity, and index permissions.
- Confirm the full rebuild/reindex mechanism supported on your running version.
- Estimate load and reindex duration before running.
- Pick a maintenance window if reindexing impacts queries or resources.

Never delete production indices or run repeated full reindexes just to experiment. Save index config, document counts, and error samples before taking action. If your engine supports index aliases/swaps, follow your platform's blue-green index procedure.

## 7. Monitoring TechDocs Build and Publish

### 7.1. Separating Build, Publish, and Read

| Stage | Check | Typical failure |
|---|---|---|
| Source discovery | Repository, docs path, mkdocs.yml | Missing repo/path, SCM permissions |
| Build | MkDocs, plugins, dependencies | Syntax error, missing plugin, broken link |
| Artifact | Static site output | Missing index page, empty output |
| Publish | Publisher/storage | IAM denied, bucket/network, path conflict |
| Read | TechDocs backend/reader | URL, permission, proxy, or storage read failure |
| Search | TechDocs collator/index | Stale collator, document not indexed |

A dashboard showing only a "TechDocs successful" metric is insufficient if it does not show which step succeeded or failed.

### 7.2. TechDocs Metrics

- Build count/success/failure by repository/entity.
- Build duration p50/p95/p99.
- Queue depth and oldest queued build age.
- Publisher success/failure and duration.
- Output artifact size.
- Storage write/read latency and error rate.
- Docs availability synthetic check.
- Docs search indexing freshness.

If using an external builder, monitor both the external queue/service and status callbacks to Backstage. If using a local builder, monitor backend worker CPU/memory so builds do not degrade API requests.

### 7.3. Checking TechDocs Annotations and Sources

A Component typically needs a TechDocs annotation pointing to its source, e.g.:

```yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:.
```

The annotation value must match the actual documentation location. If docs live in a subdirectory, use a reference matching your layout and TechDocs configuration. Verify:

- The Component entity has the annotation.
- The repository contains `mkdocs.yml` and the right docs path.
- The builder sees the new source revision.
- The publisher writes output to the path corresponding to the entity.
- The reader can access the output.

### 7.4. Build Passes, Publish Fails

Symptoms:

- Build log ends successfully.
- Static output is generated.
- Publish step reports permission denied, bucket not found, or network timeout.
- TechDocs reader still shows the old version or 404.

Inspect publisher credentials/roles, bucket/container, prefix/path, endpoint, encryption policies, and network egress. Do not grant broader bucket permissions merely to make a task pass; grant least-privilege permissions for the path TechDocs publisher needs.

### 7.5. Publish Passes, Reader Fails

If the publisher reports success:

1. Verify the object/output exists using read-only access.
2. Check the URL/path generated for the entity.
3. Inspect TechDocs backend storage configuration.
4. Check ingress/proxy and browser network requests.
5. Check documentation access permissions and entity identity.
6. Inspect caches/CDN if present.

Do not confuse storage write success with user-visible availability.

## 8. Per-Pipeline Dashboards

### 8.1. Overview Dashboard

A portal-level dashboard should include:

- Backend availability and API latency.
- Catalog discovery refresh age.
- Catalog processing successes/errors/backlog.
- Search collator last run, index errors, and freshness.
- TechDocs build/publish success and oldest pending age.
- Database health, connection pool, and query latency.
- SCM/provider API latency, errors, and rate limits.
- Release/deploy markers.
- Synthetic user journey status.

### 8.2. Catalog Dashboard

Suggested panels:

1. Provider/location refresh rate and last success.
2. Discovered descriptor count.
3. Entity processing success/failure by processor.
4. Processing duration histogram.
5. Oldest pending/error entity age.
6. Entity count by kind/namespace.
7. Missing entity relation/owner count.
8. Source revision vs. catalog update revision.

### 8.3. Search Dashboard

Suggested panels:

1. Collator run outcome and duration.
2. Documents fetched/upserted/deleted.
3. Bulk indexing errors and retries.
4. Index document count by collator.
5. Search engine health/write latency.
6. Query p95/p99 and error rate.
7. Synthetic query freshness.

### 8.4. TechDocs Dashboard

Suggested panels:

1. Build queue depth/age.
2. Build success/failure by repo/entity.
3. Build duration and artifact size.
4. Publish success/failure by publisher.
5. Storage write/read latency.
6. Reader availability synthetic check.
7. TechDocs search freshness.

### 8.5. Cross-Pipeline Dashboard

A combined dashboard should visualize the chain:

Source changed → Catalog discovered → Entity processed → Search indexed → TechDocs built → TechDocs published → User can find and read.

Add deploy markers whenever Backstage backend, frontend, plugins, config, providers, or builders change. When freshness drops after a deploy, reviewers can correlate directly with the release marker.

## 9. Context-Rich Alerting

### 9.1. Alerts by Symptom and Impact

| Alert | Example condition | Suggested severity |
|---|---|---|
| Catalog provider stale | No successful refresh within freshness budget | Warning/Critical by provider |
| Entity processing errors spike | Error rate exceeds baseline and persists | Warning |
| Critical entity stale | Critical Group/System/Component owner not updating | Critical |
| Search indexing stale | Search test document absent within budget | Warning/Critical |
| Search engine unavailable | Health check or write/query failures | Critical |
| TechDocs build failure spike | Build failures exceed threshold | Warning |
| TechDocs publish backlog | Oldest unpublished age exceeds SLO | Warning/Critical |
| Docs reader unavailable | Synthetic reads fail consecutively | Critical |
| Cross-pipeline journey failed | Developers cannot search entity and open docs | Critical |

### 9.2. Avoiding Alert Noise

- Use `for` durations aligned with refresh and retry schedules.
- Alert on oldest age and freshness, not just a single error log.
- Separate transient retryable errors from permanent errors like validation failures.
- Group alerts by provider/collator to avoid firing hundreds of identical incidents.
- Include runbook links and owners on every alert.
- Use inhibition so a single dependency outage does not trigger floods of secondary alerts.

### 9.3. Illustrative PromQL Examples

The metrics below assume an internal metric contract instrumented by the team. Adapt metric/label names to your actual system.

```promql
sum(rate(backstage_catalog_processing_total{outcome="error"}[5m]))
/
clamp_min(sum(rate(backstage_catalog_processing_total[5m])), 1)
```

Entity processing error ratio over a 5-minute window.

```promql
max(backstage_catalog_oldest_pending_age_seconds)
```

Age of the oldest pending item. Alert when exceeding the configured freshness budget.

```promql
sum(rate(backstage_techdocs_publish_total{outcome="error"}[15m]))
/
clamp_min(sum(rate(backstage_techdocs_publish_total[15m])), 1)
```

Publish failure ratio. Do not alert solely on ratio when publish volume is very low; add a minimum sample count or an oldest unpublished age condition.

## 10. Ordered, Evidence-Based Diagnosis

### 10.1. Identify What the User Cannot Do

Start from the workflow:

- Is a new repository missing from the Catalog?
- Is the entity in the Catalog with the wrong owner/relations?
- Is the entity correct, yet unsearchable?
- Is TechDocs failing to build, failing to publish, or unreadable?
- Is Search returning stale results even though the Catalog updated?

Record the `entityRef`, repository/source revision, time of change, user-visible URL, and release ID. Avoid starting by restarting the entire backend, as doing so can wipe out error clues without fixing the cause.

### 10.2. Find the First Stage Without Output

For a source change, construct a timeline:

| Stage | Required evidence | If missing |
|---|---|---|
| Source changed | Commit/revision/timestamp | Check SCM source |
| Discovery | Provider/location scan saw the source | Provider, schedule, SCM auth |
| Descriptor read | File fetch succeeded | URL/path/permissions/network |
| Processing | Entity parsed/validated/processed | YAML, schema, processor logs |
| Catalog persistence | Entity API returns new state | DB, transactions, refresh state |
| Search collator | Document collected | Collator schedule/source query |
| Search index | Document upserted cleanly | Engine, mapping, bulk errors |
| TechDocs build | Site artifact built cleanly | MkDocs, plugins, dependencies |
| TechDocs publish | Artifact written to storage | Publisher/IAM/network/path |
| User-visible | Query and reader return new content | API/proxy/cache/permissions |

The first stage lacking evidence is normally where deep investigation starts. Still check shared dependencies and upstream errors that may affect multiple stages.

### 10.3. Distinguishing Stale Data from Missing Data

- **Missing:** entity/document was never created or was deleted.
- **Stale:** entity/document exists but does not reflect the new source revision.
- **Partial:** some fields/relations/documents updated while others did not.
- **Unavailable:** data exists, but API/storage/search engine cannot serve it.

Each state calls for a different response. Recreating entities or reindexing everything is rarely the right first move if only one provider or processor is failing.

## 11. Kubernetes and Container Diagnostics

### 11.1. Inspecting Pods and Rollouts

```bash
kubectl -n backstage get pods -l app=backstage -o wide
kubectl -n backstage get deployment backstage
kubectl -n backstage rollout status deployment/backstage
kubectl -n backstage get events --sort-by=.lastTimestamp
```

Check restart count, readiness, `OOMKilled`, image digest, Pod age, node placement, and rollout markers. One unhealthy replica can cause intermittent errors as requests spread across Pods.

### 11.2. Reading Bounded Logs

```bash
kubectl -n backstage logs deployment/backstage --since=30m
kubectl -n backstage logs <pod-name> -c backend --since=30m
kubectl -n backstage logs <pod-name> -c backend --previous
```

Container names must match the deployment. `--previous` has logs only if the container restarted and the runtime retained prior logs. Use log aggregation to filter by pipeline, `entityRef`, and task ID; do not stream unbounded logs into your terminal.

### 11.3. Checking Resources and Dependencies

```bash
kubectl -n backstage top pods -l app=backstage
kubectl -n backstage describe pod <pod-name>
kubectl -n backstage get service,endpointslice
```

`kubectl top` requires Metrics Server. Check CPU throttling, memory pressure, DB connection pools, DNS, egress, object storage, and SCM APIs. If TechDocs builds run inside the same backend process, CPU/memory pressure can raise API latency; consider external builders or worker separation depending on your architecture.

### 11.4. Checking Config and Secret References

Compare config mounts, environment variable names, secret versions, and service account permissions. Never print secret values. When updating Secrets injected via environment variables, Pods must be recreated for processes to pick up new values.

## 12. Common Scenarios

### 12.1. New Repository Does Not Appear in Catalog

**Likely causes:** stopped provider schedule, GitHub token lacking permissions, rate limits, wrong location URL, or non-existent descriptor path.

**Checks:** provider last success, SCM API status, location key, source revision, and discovery logs. If the provider has not discovered the repository, there is no need to inspect processors yet.

### 12.2. Entity in Catalog Has Wrong Owner/Relations

**Likely causes:** owner entity does not exist, wrong `entityRef` namespace/kind, un-updated processor/stitching, or unrefreshed source descriptor.

**Checks:** raw descriptor, entity API response, owner/group entity, relations, and processing errors. Do not assign a default owner just to silence metadata errors.

### 12.3. Catalog Is Right, Search Misses Component

**Likely causes:** collator has not run, entity kind filter, bulk indexing error, search engine unavailable, or permission/query filter.

**Checks:** last collator run, document count, collator filters, bulk errors, index health, and synthetic queries.

### 12.4. Search Returns Old Description

**Likely causes:** Catalog state is updated, but the index document was not upserted, collator cache, or wrong index target.

**Checks:** compare source revision, Catalog entity update time, collator run ID, and document version. Reindex only the needed scope after finding the cause.

### 12.5. TechDocs Build Fails

**Likely causes:** invalid `mkdocs.yml`, missing plugin, wrong docs path, incompatible pinned dependencies, or broken builder image.

**Checks:** source revision, build logs, MkDocs config, plugin versions, dependency installs, and artifact output. Reproduce the build using the exact builder image.

### 12.6. TechDocs Build Passes, Publish Fails

**Likely causes:** publisher credentials, IAM/bucket permissions, storage endpoint, network, or object path.

**Checks:** publisher outcome, storage errors, identity/role, bucket prefix, and network egress. Do not grant bucket admin permissions to the backend.

### 12.7. TechDocs Publish Passes, Page Returns 404

**Likely causes:** wrong entity annotation/path, reader backend cannot access storage, proxy rewrite, or entity ref namespace mismatch.

**Checks:** annotation, publish path, storage objects, TechDocs API requests, and browser network calls.

### 12.8. TechDocs Readable, Not Found in Search

**Likely causes:** TechDocs collator has not indexed yet, collator filter, document mapping, or stale index.

**Checks:** build/publish timestamps, collator last run, docs document count, index errors, and synthetic queries.

### 12.9. Error Spike After Deploy

**Likely causes:** plugin/config/schema change, lost credentials, runtime incompatibility, migrations, or changed endpoints.

**Checks:** release markers, config revision, package versions, startup logs, provider health, and the first failing stage. Pause the rollout if multiple workflows are affected; roll back only when schema/data remain compatible.

## 13. Recovery and Backlog Operations

### 13.1. Pause Before Bulk Retrying

When a provider or collator generates massive failures:

1. Identify the failing source and stage.
2. Pause expanding ingestion/reindexing/builds if they add load.
3. Preserve error samples and source revisions.
4. Check dependency rate limits, DB pools, and storage quotas.
5. Fix the root cause before increasing concurrency/retries.
6. Test on a small entity/repository/document first.
7. Monitor backlog drain and user-visible freshness.

### 13.2. Retries and Dead-Letter/Quarantine

Retries suit transient errors such as network timeouts or HTTP 429s after backoff. Permanent errors like invalid YAML, missing owners, or MkDocs syntax errors require fixing the source before retrying. If your system has a quarantine/dead-letter mechanism, retain failed items with context and provide controlled reprocessing.

Never create infinite retry loops. Use exponential backoff, jitter, maximum attempts, and concurrency limits. Separate retryable from non-retryable errors so a single broken descriptor cannot monopolize workers continuously.

### 13.3. Reprocessing a Single Entity/Document

After fixing a source:

- Verify the new source revision is present.
- Trigger a refresh via an allowed API/UI or wait for the schedule.
- Watch entity processing until the new state appears.
- Run the Search collator/index update for the affected document via supported mechanisms.
- Rebuild/republish TechDocs if docs changed.
- Run synthetic user journeys.

Do not trigger full catalog refreshes or full search reindexes for isolated single-item errors if your system supports narrower processing.

### 13.4. When to Roll Back?

Rollback may fit when a new deploy causes processing/indexing/publishing errors and the prior version remains compatible with the database/schema/storage. If migrations or output formats changed, rollback may not suffice; roll forward or repair instead. Before rolling back, save release/config revisions, pipeline error samples, and data state.

## 14. Synthetic Monitoring for Developer Journeys

### 14.1. Catalog Journey

A synthetic journey can use an approved test Component:

1. Query a fixed `entityRef`.
2. Verify the entity exists and has the right owner.
3. Verify the relation to its System.
4. Record response time and source revision.

### 14.2. Search Journey

1. Send a unique query for the test Component.
2. Verify results contain the expected `entityRef`.
3. Verify the updated title/description version.
4. Record time from catalog update to search visibility.

### 14.3. TechDocs Journey

1. Open the test Component's TechDocs page.
2. Verify the HTTP response and expected content marker.
3. Check critical assets/links.
4. Record source revision/published version if available.

### 14.4. Cross-Pipeline Journey

An end-to-end journey can measure:

Source marker → Catalog entity marker → Search result marker → TechDocs page marker.

If any step is stale or fails, record the exact stage. Synthetic tests must have timeouts, rate limits, dedicated accounts, and create no side effects such as publishing to production repositories.

## 15. Backstage Observability Incident Runbook

| Step | Action | Evidence to capture |
|---|---|---|
| 1. Detect | Identify which developer workflow failed/went stale | URL, entityRef, timestamp, release ID |
| 2. Scope | Identify Catalog, Search, TechDocs, or multiple pipelines | Dashboards and synthetic results |
| 3. Timeline | Compare source change, provider, processing, indexing, build/publish | UTC timestamps and source revisions |
| 4. Locate stage | Find the first stage missing output or reporting errors | Logs, metrics, traces, task/provider IDs |
| 5. Check dependency | SCM, DB, search engine, builder, object storage | Health, latency, rate limits, IAM |
| 6. Contain | Pause load-inducing retries/reindexing/builds, keep failing data | Controller/task state |
| 7. Recover | Fix source/config/permissions or reprocess narrow scope | Change record and test results |
| 8. Verify | Run Catalog/Search/TechDocs synthetic journeys | Freshness, responses, and content markers |
| 9. Close | Document root cause, impact, and action owners | Incident report |

### 15.1. Incident Closure Criteria

- Source changes are being detected.
- Entity processing has no critical errors and freshness meets SLO.
- Search index returns updated data for verification queries.
- TechDocs build/publish/read pass if documentation was affected.
- Backlog and oldest pending age return within thresholds.
- Dependency saturation/rate limits are resolved.
- No stuck retry loops or abandoned error items remain.
- Synthetic journeys pass across an observation window.

### 15.2. Root Cause Reports

Classify findings as:

- **Confirmed:** proven by logs, metrics, traces, source revisions, or config diffs.
- **Contributing factor:** worsened the failure but was not the initial cause.
- **Hypothesis:** requires additional telemetry or reproduction.
- **Unknown:** insufficient evidence to conclude.

Example: "The Catalog provider detected the new commit and the entity processed cleanly. The Catalog Search collator stopped running after a scheduler misconfiguration, leaving the entity API updated while the index retained old documents. Fixed the collator schedule, reindexed the affected scope, and verified synthetic queries return updated metadata." Use such a conclusion only when run logs and query evidence confirm it.

## 16. Observability Design Checklist

### Catalog

- [ ] Providers/locations have a last-success timestamp.
- [ ] Discovery counts and source API errors are tracked.
- [ ] Parse/validation/processor errors are categorized.
- [ ] Backlog size and oldest pending age have dashboards.
- [ ] Entity freshness and critical ownership relations are checked.
- [ ] Synthetic Catalog entity tests exist.

### Search

- [ ] Every collator tracks run status and duration.
- [ ] Documents fetched/upserted/deleted and bulk errors are measured.
- [ ] Search engine health and query latency are monitored.
- [ ] Synthetic queries verify index freshness.
- [ ] Reindexing has a runbook, capacity estimate, and approval if required.

### TechDocs

- [ ] Build queue, success/failure, and duration are measured.
- [ ] Publish outcomes, storage latency, and permission errors are tracked.
- [ ] Reader availability is checked from the user perspective.
- [ ] TechDocs search freshness is monitored separately.
- [ ] Source revision/published version can be compared.

### Cross-Pipeline

- [ ] Logs include UTC timestamp, `entityRef`, stage, release ID, and correlation.
- [ ] Metrics avoid high-cardinality labels or sensitive data.
- [ ] Dashboards include deploy markers and dependency health.
- [ ] Alerts include owners, severity, and runbooks.
- [ ] SLOs define samples, windows, freshness, and user impact.
- [ ] Synthetic journeys run end-to-end from source to user-visible result.

## 17. Hands-On Exercises

### Exercise 1 — Repository Does Not Appear

A new repository has a valid `catalog-info.yaml`, but the Component does not appear after 30 minutes. Identify the evidence to collect before concluding a processor failed.

**Hint:** check SCM provider schedule/last success, token scope, repository discovery, location creation, descriptor URL/path, and fetch status. If the provider has not discovered the repo, the issue lies in discovery or integration.

### Exercise 2 — Catalog Correct, Search Stale

The Entity API returns the new description, yet Search UI still displays the old description. Identify the steps to inspect.

**Hint:** inspect collator last run, documents fetched/upserted, bulk indexing errors, index target, and query filters. Measure catalog update time vs. search visibility.

### Exercise 3 — TechDocs Build Passes, Users Get 404

CI reports build success and the publisher reports success, yet TechDocs reader returns 404. List at least four layers that could be misconfigured.

**Hint:** entity annotation/path, publisher prefix, storage object path, TechDocs backend config, permissions, ingress/proxy route, and `entityRef` namespace.

### Exercise 4 — Backlog Grows Due to Rate Limits

A Catalog provider receives HTTP 429 from the SCM; the system keeps retrying and the backlog grows. Propose a recovery plan.

**Hint:** lower concurrency, apply exponential backoff + jitter, honor `Retry-After`, classify errors, avoid full refreshes, watch oldest age, and test a small provider after rate limits ease.

### Exercise 5 — Setting a Cross-Pipeline SLO

The platform team wants to ensure developers can search for a new Component and read its TechDocs within 20 minutes of merge. Identify the timestamps, SLIs, and synthetic checks required.

**Hint:** source commit time, discovery time, entity update time, search visible time, docs build/publish/read time. Define end-to-end freshness, minimum samples, and journey checks for catalog, search, and TechDocs.

## Key Takeaways

- Backstage homepage/API health does not prove Catalog, Search, and TechDocs pipelines are healthy.
- Catalog discovery, entity processing/stitching, Search indexing, and TechDocs build/publish/read are distinct stages.
- Locate the first stage lacking output using timestamps, source revisions, `entityRef`, and task/provider IDs.
- Monitor freshness, oldest backlog age, and user-visible success alongside error rates.
- Search collators/indices can go stale even when the Catalog has updated.
- TechDocs build success does not guarantee publish success or reader availability.
- Example metric names represent a metric contract to instrument, not default metrics provided by every Backstage release.
- Retry transient failures with backoff; fix sources for permanent errors before reprocessing.
- Run full reindexes/rebuilds only when necessary and capacity-planned, never as casual trial actions.
- Incident conclusions require per-pipeline evidence and end-to-end synthetic journeys from source to developer.
