# Configuring Update Schedules and Monitoring Index Freshness

## Learning Objectives

After this lesson in the **Search** chapter, you will be able to:

1. Explain how Backstage Search collects data and builds indexes.
2. Distinguish update schedules for Catalog, TechDocs, and custom collators.
3. Configure `frequency`, `timeout`, `initialDelay`, and `scope` in the scheduler.
4. Select a search engine suited to scale and backend deployment topology.
5. Track collator runs, duration, errors, and last updated timestamps.
6. Estimate latency from source data modification to when search finds the new results.
7. Troubleshoot stale indexes, task timeouts, slow indexing, and inconsistencies across backend nodes.

In the **DEVOPS_BACKSTAGE** module, Search helps developers find Components, APIs, TechDocs documentation, and content from DevOps systems. Data in the Catalog or repositories can change continuously, while Search needs time to collect, build, and publish indexes. Therefore, operating Search requires an appropriate refresh schedule and verifiable freshness measurements.

## 1. What Is Index Freshness?

Index freshness represents the elapsed time between when source data changes and when the new content becomes searchable in Backstage Search.

Example:

- 09:00, the Platform team updates the description of the `invoice-api` Component in the Catalog.
- 09:05, the Catalog collator starts running.
- 09:07, the new Catalog index is written successfully.
- 09:08, a developer searches for `invoice-api` and sees the updated description.

In this example, the observed delay is roughly 8 minutes from when the source data changed. If the TechDocs pipeline publishes documentation at 09:00, but the TechDocs collator only runs at 09:20 and finishes at 09:25, search results for documentation content may lag behind the currently open TechDocs page.

Total delay can be broken down as:

`Search freshness delay = source propagation + schedule wait + collation/indexing duration + visibility/cache delay`

Where:

- **Source propagation:** time for new data to become available at the system read by the collator, such as the Catalog API or TechDocs storage.
- **Schedule wait:** wait time until the next scheduled collator run.
- **Collation/indexing duration:** time spent fetching data, transforming into documents, and writing the index.
- **Visibility/cache delay:** time for the new index to become queryable and related caches to expire.

Do not equate task execution time with freshness latency. A task may run very quickly yet start right before the source updates; or a task may succeed while users still query an older index due to engine configuration, caching, or backend nodes.

## 2. How Does Search Indexing Work?

Backstage Search is an integration layer between the Search UI, plugin data, and a search engine. It does not automatically know what content needs to be searched; each data source requires a collator to supply documents.

```mermaid
flowchart LR
  CAT["Software Catalog"]
  DOCS["TechDocs storage"]
  EXT["External systems"]
  C1["Catalog collator"]
  C2["TechDocs collator"]
  C3["Custom collator"]
  SCH["Scheduler"]
  IDX["Index builder"]
  ENG[("Search engine<br/>Postgres / Elasticsearch / OpenSearch")]
  API["Search backend API"]
  UI["Search UI"]
  CAT --> C1
  DOCS --> C2
  EXT --> C3
  SCH --> C1
  SCH --> C2
  SCH --> C3
  C1 --> IDX
  C2 --> IDX
  C3 --> IDX
  IDX --> ENG
  UI --> API
  API --> ENG
```

Each component has a distinct responsibility:

| Component | Role |
| --- | --- |
| **Search engine** | Stores and executes queries on indexed documents |
| **Collator** | Reads a data source and converts each item into a searchable document |
| **Decorator** | Adds, filters, or transforms metadata in the indexing pipeline |
| **Index builder** | Orchestrates collators and writes documents to the search engine |
| **Scheduler** | Triggers indexing on a schedule and coordinates runs |
| **Search backend** | Receives queries from the frontend, forwards them to the search engine, and returns results |
| **Search frontend** | Accepts keywords, renders results, filters, and pagination |

A document contains at minimum `title`, `text`, and `location`. Collators can supply additional metadata such as document type, entity reference, owner, or filter fields. Each collator is responsible for its own document type/index.

### Backstage Uses Scheduled Bulk Indexing

Backstage Search currently maintains indexes by **rebuilding indexes on a schedule**. Each collator can have its own cadence depending on how frequently the data source changes. The Search architecture focuses on scheduled, bulk index management; do not assume a Catalog event or a TechDocs publish will automatically update the Search index via incremental/event-driven indexing.

This leads to two operational implications:

1. To make data appear faster, adjust the schedule of the specific collator or trigger the task via supported mechanisms.
2. To avoid excessive load, measure full-refresh duration and choose a frequency aligned with data scale.

The Search schedule is an independent layer. For instance, Catalog ingestion might update an entity nearly instantaneously, yet the Search Catalog collator still waits until its next run to index the updated metadata.

## 3. Selecting a Search Engine Before Designing Schedules

A refresh schedule cannot compensate for a search engine unsuitable for the deployment scale. Backstage currently offers three primary options:

| Engine | Characteristics | Operational Recommendation |
| --- | --- | --- |
| Lunr | In-memory, simple configuration, suited for local development | Not recommended for production; index data resides in per-process memory |
| PostgreSQL | Community-maintained search engine module, uses Backstage's existing PostgreSQL database and suits tens of thousands of documents per current docs | Reasonable choice to avoid operating an extra search cluster; requires PostgreSQL 12 or higher |
| Elasticsearch / OpenSearch | Dedicated search cluster with its own bulk indexing settings, aliases, and scaling | Suitable when needing a dedicated search cluster; verify versions and shard/index resources |

Current Backstage documentation lists Elasticsearch 8.19+ and OpenSearch 1.x/2.x as supported versions. Elasticsearch 7.x is no longer supported. Check the compatibility matrix for your exact Backstage version before upgrading engines.

### Configuring the PostgreSQL Search Engine

If Backstage already uses PostgreSQL as its database, add the Postgres search module:

```bash
yarn --cwd packages/backend add @backstage/plugin-search-backend @backstage/plugin-search-backend-module-pg @backstage/plugin-search-backend-module-catalog @backstage/plugin-search-backend-module-techdocs
```

Register the modules in the backend:

```ts
const backend = createBackend();

backend.add(import('@backstage/plugin-search-backend'));
backend.add(import('@backstage/plugin-search-backend-module-pg'));
backend.add(import('@backstage/plugin-search-backend-module-catalog'));
backend.add(import('@backstage/plugin-search-backend-module-techdocs'));

backend.start();
```

The Postgres module uses Backstage's database manager. Search documentation lists Postgres as community-supported; Postgres search requires PostgreSQL 12 or higher. If highlighting is enabled and `ts_headline` impacts performance, consider disabling `search.pg.highlightOptions.useHighlight` after measuring load and verifying impact on result display.

### Configuring Elasticsearch / OpenSearch

Install the module:

```bash
yarn --cwd packages/backend add @backstage/plugin-search-backend-module-elasticsearch
```

OpenSearch connection example:

```yaml
search:
  elasticsearch:
    provider: opensearch
    node: https://search.internal.example
    auth:
      username: ${SEARCH_USERNAME}
      password: ${SEARCH_PASSWORD}
```

For Elastic Cloud, you can use Cloud ID and credentials. For AWS OpenSearch, configure the corresponding provider and use the environment's credential chain/identity. Do not commit passwords or API keys to the repository.

If bulk indexing encounters `429 Too Many Requests` due to constrained thread pools or cluster resources, lower `search.elasticsearch.batchSize` and re-monitor throughput. The current default is 1000; example lowering to 100:

```yaml
search:
  elasticsearch:
    batchSize: 100
```

Do not pick a batch size solely based on document count. Measure cluster CPU, memory, bulk latency, shard count, and error rate.

## 4. Built-In Collators

Backstage provides collators for Software Catalog and TechDocs. These modules can be added to the backend separately and scheduled independently.

### Catalog Collator

The Catalog collator collects entities from the Software Catalog. Per current documentation, the default schedule is every 10 minutes. Indexed entities can be restricted using `search.collators.catalog.filter`.

Example indexing only production Components and APIs:

```yaml
search:
  collators:
    catalog:
      schedule:
        initialDelay: { seconds: 90 }
        frequency: { minutes: 10 }
        timeout: { minutes: 15 }
      filter:
        - kind: ['Component']
          spec.lifecycle: production
        - kind: ['API']
```

The filter list in this example represents OR condition branches; within each branch, properties are combined with AND. This example indexes Components with lifecycle `production` or any API. Use `EntityFilterQuery` to design complex filters and test carefully because filters can prevent an entity from appearing in Search even though it exists in the Catalog.

### TechDocs Collator

The TechDocs collator indexes TechDocs documentation of entities in the Catalog. By default, the collator only considers entities with the `backstage.io/techdocs-ref` annotation. Its default schedule is also every 10 minutes.

Example setting a 30-minute schedule:

```yaml
search:
  collators:
    techdocs:
      schedule:
        initialDelay: { seconds: 120 }
        frequency: { minutes: 30 }
        timeout: { minutes: 25 }
```

When CI/CD publishes a TechDocs site, Search is not necessarily refreshed at the exact moment of publish. The TechDocs page may already display new content while search results for documentation content still use the index from the previous run. Factor this lag into the portal's freshness target.

### Why Use Separate Schedules?

Catalog metadata is usually small and changes frequently; TechDocs can consist of many pages, images, and large content. Using the same cadence for all collators can create unnecessary load or cause critical sources to update too slowly.

| Data Type | Reference Starting Cadence | Rationale |
| --- | --- | --- |
| Catalog | 5–10 minutes | Owner, lifecycle, name, and description metadata may change frequently |
| TechDocs | 15–30 minutes | Content is usually published by pipelines and can be larger than Catalog |
| Internal FAQ/ADR/knowledge base | 30–60 minutes | Depends on source update frequency |
| Slowly changing data | 2–6 hours or cron | Reduces number of full refreshes |

These are starting points for measurement, not default Backstage SLAs. Adjust based on your freshness target, p95 run duration, and actual data source load.

## 5. Designing Schedules: frequency, timeout, initialDelay, and scope

Backstage uses `SchedulerServiceTaskRunner` to run collators on a schedule. A schedule has key properties:

| Property | Meaning | How to Choose |
| --- | --- | --- |
| `frequency` | Expected interval between runs | Choose based on freshness target and full-refresh duration |
| `timeout` | Maximum duration a single run is allowed to last before being considered timed out | Reasonably larger than p95/p99 runtime, with buffer |
| `initialDelay` | Wait time before the first run per worker | Used to let the backend stabilize and avoid piling up heavy tasks at startup |
| `scope` | Task execution coordination scope across workers | Use `global` for a single refresh cluster-wide; only use `local` when each node truly needs to run independently |

`frequency` can be declared as a duration, ISO duration, or cron expression. For recurring tasks, the scheduler tries to avoid overlapping runs. If runtime exceeds `frequency`, the next run may be deferred until the previous one completes. `timeout` is the threshold at which a task is deemed overdue and released for the next attempt; do not set it too short or a normal indexing run may be marked as timed out.

Example setting Catalog refresh every 10 minutes and TechDocs every 30 minutes:

```yaml
search:
  collators:
    catalog:
      schedule:
        initialDelay: { seconds: 60 }
        frequency: { minutes: 10 }
        timeout: { minutes: 20 }
        scope: global
    techdocs:
      schedule:
        initialDelay: { seconds: 120 }
        frequency: { minutes: 30 }
        timeout: { minutes: 45 }
        scope: global
```

This is an example configuration, not values applicable to every deployment. Measure runtime on real data before finalizing `timeout`. If TechDocs indexing takes 35 minutes at p95, a 20-minute timeout will cause repeated timeouts and prevent the index from updating reliably.

### Avoiding Multiple Collators Starting Simultaneously

If Catalog, TechDocs, and custom collators all start immediately after the backend boots, they can simultaneously hit the Catalog API, storage, and search engine. You can set staggered `initialDelay` values to spread out startup:

| Collator | Illustrative Initial Delay | Frequency |
| --- | --- | --- |
| Catalog | 30 seconds | 10 minutes |
| TechDocs | 2 minutes | 30 minutes |
| Blog posts | 4 minutes | 1 hour |

`initialDelay` applies per worker. For tasks with `scope: global`, other workers in the cluster can still execute the task while a new worker waits through its initial delay. This is not a cluster-wide pause mechanism.

### Choosing scope with Multiple Backend Nodes

- `global` is the default. The scheduler attempts to let only one worker in the cluster execute the task at a time. Use this for collators reading shared sources and writing to a shared search index.
- `local` does not lock across hosts. Each host runs the task on its own cadence, without overlapping on the same host. Only choose this when each host maintains an independent index and needs its own refresh.

With shared Postgres or Elasticsearch/OpenSearch, usually choose `global` to prevent multiple backend nodes from performing redundant full refreshes of the same index type. Do not switch to `local` merely to make indexes update faster; doing so can multiply load on source APIs and the search engine.

### Special Note for Lunr

Lunr keeps its index in process memory. When running multiple Search backend nodes, a distributed `global` scheduler may refresh only one node's index while other nodes retain stale or empty local indexes. The Getting Started documentation recommends using a non-distributed `SchedulerServiceTaskRunner` for multi-node Lunr cases, or using a suitable non-distributed database/search engine such as SQLite per the guide. For production, Backstage recommends Postgres or Elasticsearch/OpenSearch instead of Lunr.

## 6. Scheduling Custom Collators

When you need to search content from internal systems such as FAQs, ADRs, knowledge bases, or operational data, you can create a custom collator module. Backstage provides a template to generate the initial structure:

```bash
yarn new --select search-collator-module
```

The template creates a backend module and a collator factory. The backend module registers the collator with the Search index registry and reads the schedule from `app-config.yaml`. The factory fetches source data and yields `IndexableDocument` records.

Example schedule configuration for a blog source:

```yaml
blogPosts:
  baseUrl: https://engineering.example.internal
search:
  collators:
    blogPosts:
      schedule:
        initialDelay: { seconds: 90 }
        frequency: { hours: 1 }
        timeout: { minutes: 20 }
        scope: global
```

The module can read the schedule and register the collator as follows:

```ts
import {
  coreServices,
  createBackendModule,
  readSchedulerServiceTaskScheduleDefinitionFromConfig,
} from '@backstage/backend-plugin-api';
import { searchIndexRegistryExtensionPoint } from '@backstage/plugin-search-backend-node/alpha';
import { BlogPostsCollatorFactory } from './collator/BlogPostsCollatorFactory';

const DEFAULT_SCHEDULE = {
  frequency: { minutes: 10 },
  timeout: { minutes: 15 },
  initialDelay: { seconds: 3 },
};

export const searchModuleBlogPosts = createBackendModule({
  pluginId: 'search',
  moduleId: 'blog-posts-collator',
  register({ registerInit }) {
    registerInit({
      deps: {
        config: coreServices.rootConfig,
        logger: coreServices.logger,
        scheduler: coreServices.scheduler,
        indexRegistry: searchIndexRegistryExtensionPoint,
      },
      async init({ config, logger, scheduler, indexRegistry }) {
        const scheduleConfig = config.getOptionalConfig(
          'search.collators.blogPosts.schedule',
        );
        const schedule = scheduleConfig
          ? readSchedulerServiceTaskScheduleDefinitionFromConfig(scheduleConfig)
          : DEFAULT_SCHEDULE;

        indexRegistry.addCollator({
          schedule: scheduler.createScheduledTaskRunner(schedule),
          factory: BlogPostsCollatorFactory.fromConfig(config, { logger }),
        });
      },
    });
  },
});
```

Register this module in the backend app with `backend.add(import('@internal/plugin-search-backend-module-blog-posts'))`. `searchIndexRegistryExtensionPoint` belongs to the alpha API of Search backend node in current documentation; verify the API and package version in your Backstage app before using.

### Document Requirements

The factory implements `DocumentCollatorFactory`. Each document needs at minimum:

- `title`: result title.
- `text`: searchable content.
- `location`: URL or path that users can open.

Example:

```ts
yield {
  title: post.title,
  text: post.body,
  location: '/blog-posts/' + post.id,
};
```

Do not put secrets, tokens, operator-only content, or personal data not permitted for search into documents. If a source has thousands of items, use cursor-based pagination in an async generator instead of loading all data into memory. Check HTTP status, timeouts, and source rate limits; if fetching fails midway, let the run fail clearly and remain retryable.

## 7. Checking Scheduler Status and Triggering Refreshes

Backstage Scheduler Service provides a REST API to inspect task status per plugin. For the Search backend, the base URL is usually `/api/search`.

### Listing Search Tasks

Send a request:

```bash
curl https://backstage.example.com/api/search/.backstage/scheduler/v1/tasks
```

In the response, find the task belonging to the `search` plugin corresponding to the collator you want to inspect. Do not guess `taskId` from display names; take the exact ID returned by the backend.

Useful fields:

| Field | Meaning |
| --- | --- |
| `taskId` | Registered task ID |
| `pluginId` | Plugin owning the task, e.g., `search` |
| `scope` | `global` or `local` |
| `settings.cadence` | Cadence or cron expression |
| `settings.initialDelayDuration` | Initial delay |
| `settings.timeoutAfterDuration` | Timeout threshold |
| `taskState.status` | `idle` or `running` |
| `taskState.startedAt` | Start time of the current run |
| `taskState.startsAt` | Scheduled next start time when task is idle |
| `taskState.lastRunEndedAt` | End time of the last run |
| `taskState.lastRunError` | Error of the last run, if any |
| `workerState.status` | Whether worker is waiting, running, or idle |

If `lastRunError` has a value, do not just increase `frequency` to retry. First identify whether the issue is a source error, timeout, permissions, or search engine failure.

### Triggering a Task Immediately

When you need to verify after a config change or want to refresh before the next scheduled run, you can trigger the task:

```bash
curl -X POST "https://backstage.example.com/api/search/.backstage/scheduler/v1/tasks/<taskId>/trigger"
```

Replace `<taskId>` with the ID retrieved from the task list. If the ID contains special characters such as colons, URL-encode it before placing it in the path. The scheduler may return:

- `200 OK`: trigger request accepted.
- `404 Not Found`: task ID does not exist in the plugin.
- `409 Conflict`: task is currently running and cannot be triggered again.

Triggering only initiates a run; monitor the task until completion and verify search results. Do not treat a `200` response as proof that the index has refreshed successfully.

### Using Manual Schedule for Controlled Operations

The scheduler supports `frequency: { trigger: 'manual' }` for tasks that only run when triggered. This can be useful for rarely changing data sources or controlled reindex workflows, but is unsuitable when automatic freshness is required. Verify that the collator and your Backstage version accept manual schedules before applying.

## 8. Measuring Freshness and Setting Freshness Targets

The Backstage Scheduler API provides run status, end times, and errors. It does not automatically provide a single unified metric representing source-update-to-Search-result latency across all collators. The Platform team should combine scheduler state with source timestamps and a verification query.

### Timestamps to Collect

| Milestone | Measurement Source | Purpose |
| --- | --- | --- |
| `source_updated_at` | Catalog entity, TechDocs publish pipeline, or source API | When the origin data changed |
| `collation_started_at` | Collator or scheduler task logs/metrics | When data reading began |
| `indexing_completed_at` | Logs/metrics after index write succeeds | When the refresh finished |
| `query_visible_at` | Synthetic search or manual check | When new results actually become queryable |

From these, compute:

- **Schedule lag:** `collation_started_at - source_updated_at`.
- **Indexing duration:** `indexing_completed_at - collation_started_at`.
- **End-to-end freshness:** `query_visible_at - source_updated_at`.

If the source lacks reliable timestamps, create a canary record with a unique value and update timestamp. For example, update an entity description to a timestamped string, then query that string via the Search API/UI and record when it appears. Do not treat the task run timestamp as an absolute proxy for source update time.

### Choosing Freshness Targets

Illustrative operational targets for a portal:

| Source | Illustrative Freshness Target | Verification Method |
| --- | --- | --- |
| Catalog metadata | 15 minutes | Canary Component or source-provided update timestamp |
| TechDocs content | 45 minutes | Publish canary page, query a phrase unique to the new version |
| Internal FAQ/ADR | 2 hours | Canary record in custom collator |

These are organization-chosen SLOs, not default Backstage guarantees. If a collator runs every 30 minutes and takes 10 minutes to complete, a 5-minute target is not feasible under that schedule.

An initial estimate for the normal bound is:

`freshness budget ≈ frequency + p95 indexing duration + visibility delay`

In practice, there is also queue delay, source propagation time, and errors/retries. Set alerts based on observed data, such as freshness exceeding 2x the target or a task having no successful run across consecutive cycles.

### Minimum Logs/Metrics for Custom Collators

When implementing a custom collator, record:

- Start and end timestamps.
- Total documents read from the source.
- Number of documents yielded successfully.
- Last processed cursor/page or source watermark.
- API call duration and indexing duration.
- Retry counts, HTTP statuses, and normalized errors.

Do not log tokens, passwords, raw responses, or sensitive document content. Use request IDs/correlation IDs to correlate collator logs with source system logs.

## 9. Understanding Index Rotation and Refresh Impact

With Elasticsearch, each indexing run creates a new index for the document type, then switches the search alias to the new index. This allows in-flight queries to continue reading the previous index while the alias is swapped.

Per current Backstage documentation:

- Both the current index and the previous index are retained per document type.
- The previous index is deleted after the next successful indexing run for that document type.
- The cluster needs enough capacity for at least two indexes per document type between runs, and temporarily up to three indexes while an indexing run is in progress.

Therefore, when increasing refresh frequency or document count, account for temporary index and shard capacity. Do not look only at the size of the index currently pointed to by the alias.

If bulk indexing on Elasticsearch/OpenSearch becomes overloaded:

1. Check bulk errors, CPU, memory, heap, and thread pools.
2. Check `batchSize`; lower it if `429` errors or queue saturation appear.
3. Review p95 indexing duration after tuning.
4. Check shard counts and document counts per collator.
5. Scale cluster resources or shard distribution when lowering batch size is insufficient.

With PostgreSQL, monitor database CPU, I/O, locks, connection pools, storage, and query duration. Disable highlighting if `ts_headline` is a confirmed bottleneck; do not change configuration solely based on a vague impression that Search is slow.

## 10. Coordinating Search with Catalog and TechDocs

Portal freshness is the outcome of multiple independent pipelines:

```mermaid
sequenceDiagram
  participant Repo as Source repository
  participant CI as CI/CD TechDocs
  participant Store as TechDocs storage
  participant Cat as Catalog
  participant Search as Search collator
  participant User as Developer
  Repo->>CI: Commit new documentation
  CI->>Store: Generate and publish site
  Repo->>Cat: catalog-info.yaml / entity metadata
  Cat->>Cat: Ingest entity
  Note over Cat,Search: Catalog and TechDocs have separate collator schedules
  Search->>Cat: Read entities
  Search->>Store: Read TechDocs content
  Search->>Search: Build and publish index
  User->>Search: Query
  Search-->>User: New results after index completes
```

When a developer reports that new documentation is published but Search cannot find it yet:

1. Open the TechDocs page and confirm the new content is actually published.
2. Check that the entity has the `backstage.io/techdocs-ref` annotation and appears in the Catalog.
3. Check whether the TechDocs collator ran after the publish timestamp.
4. Inspect task state, `lastRunError`, and indexing duration.
5. Query a new, distinctive phrase in Search.
6. If the task ran prior to publish, wait for the next cycle or trigger the task after confirming the source is ready.

A Catalog entity appearing in Search does not mean that entity's TechDocs content has also been indexed. These are two distinct collators and two distinct document types.

## 11. Security and Data Quality in Indexes

The Search index can replicate partial content from Catalog, TechDocs, and internal systems. Treat indexed data as a queryable copy that may outlive the source during failed refresh windows.

Operational principles:

1. Never index tokens, passwords, private keys, secrets, or authentication payloads.
2. Use filters to scope entity/document types to be searched, but do not treat filters as user authorization.
3. For data requiring user/resource authorization, use Backstage's permission framework and test search queries with differently privileged users.
4. When a custom collator fetches from external systems, only index content that portal users are permitted to search.
5. When a source record is deleted or access permissions change, verify the next full refresh removes stale documents from the index.
6. Do not log the entire document stream if content contains internal data.

The `entityTransformer` of Catalog/TechDocs collators can add or adjust certain document fields, but must not be used to alter `authorization`; `location` may only be changed via `locationTemplate`. If you need to modify access controls, follow the permission/search guide for your exact Backstage version.

### Checking Stale Documents After Source Changes

When an entity or document is deleted:

- Confirm the source deletion or update succeeded.
- Wait for the collator to run successfully after the change.
- Search again using the old title or a distinctive phrase to confirm the document no longer appears.
- If the result persists, inspect index type, alias, filters, and task errors before manually deleting an index.

Do not delete an index currently referenced by an alias to clean up a stale result without understanding rotation. With Elasticsearch, the next indexing run switches the alias after creating the new index successfully; the previous index is kept for one more cycle so in-flight queries finish.

## 12. Troubleshooting

| Symptom | Possible Cause | Inspection and Resolution |
| --- | --- | --- |
| New entity in Catalog not yet searchable | Catalog collator hasn't run since change | Check `lastRunEndedAt`, trigger task, and re-query |
| TechDocs page updated but Search returns old content | TechDocs collator ran before publish pipeline | Confirm site is published, then wait or trigger TechDocs collator |
| Task does not run on schedule | Misconfigured schedule, task unregistered, or scheduler worker error | Check scheduler task list, cadence, `startsAt`, and backend logs |
| Task repeatedly times out | Timeout shorter than runtime or source too slow | Measure p95 runtime, increase timeout appropriately, and optimize fetch/pagination |
| Task reports access denied error | Source or search engine credentials/permissions insufficient | Check identity, token scopes, and endpoints |
| Search backend returns inconsistent results across nodes | Using in-memory Lunr or each node has its own index | Check engine, scheduler scope, and backend topology |
| Elasticsearch returns 429 during bulk index | Batch size too large or cluster/thread pool overloaded | Reduce `search.elasticsearch.batchSize`, monitor bulk queue and resources |
| Some documents disappear from Search | Collator filter too narrow or transformer dropped documents | Check `search.collators.*.filter` and custom transforms |
| Deleted source documents remain in Search | Refresh failed or alias/index not yet replaced | Check last successful run and index/alias |
| Search does not index TechDocs | Entity missing `backstage.io/techdocs-ref` or TechDocs collator not installed | Check annotation and backend modules |
| Next run is delayed | Runtime exceeds `frequency` or task still running | Inspect `startedAt`, timeout, and cadence; optimize full rebuild |
| Custom collator consumes high memory | Loading entire source into an array before yielding | Use async generator and cursor-based pagination |

### Quick Investigation Workflow

When receiving a report that "new data is not searchable yet", check in order:

1. Has the source actually updated?
2. Which collator is responsible for indexing that document type?
3. Is the task registered and scheduled?
4. Did the most recent run succeed?
5. Are document counts and runtime abnormal?
6. Did the search engine accept the new index and switch the alias?
7. Does the query use the right type/filters and does the user have permission to view the document?

This sequence distinguishes source, scheduler, collator, index engine, and query/UI issues.

## 13. Production Operations Checklist

- [ ] Production uses Postgres or Elasticsearch/OpenSearch instead of in-memory Lunr.
- [ ] Search engine version is compatible with the Backstage release.
- [ ] Catalog and TechDocs collators are installed and appear in the scheduler task list.
- [ ] Each collator has `frequency`, `timeout`, and `initialDelay` tailored to measured runtime.
- [ ] Tasks use `scope: global` when writing to a shared index across multiple backend nodes.
- [ ] If running multi-node Lunr, in-memory index consistency is addressed.
- [ ] Custom collators implement pagination, timeouts, retries, and clear logs/metrics.
- [ ] `lastRunEndedAt`, `lastRunError`, runtime, and document counts are monitored.
- [ ] Synthetic searches exist to measure end-to-end freshness.
- [ ] Separate freshness targets exist for Catalog, TechDocs, and external sources.
- [ ] Filters only exclude unneeded data and do not replace permission policies.
- [ ] No secrets or sensitive data appear in documents/logs.
- [ ] Elasticsearch/OpenSearch has sufficient storage for index rotation and batch indexing.
- [ ] Alerts trigger when tasks fail across multiple cycles, time out, or freshness exceeds target.
- [ ] A runbook exists for triggering tasks and verifying results post-trigger.

## 14. Hands-On Exercise

**Scenario:** A developer updates a Component description and publishes a new TechDocs page. The Catalog page and TechDocs page already show the new content, yet Search still returns stale data. The Platform team needs to configure schedules and a freshness measurement process.

**Requirements:**

1. Register Search backend, Catalog collator, and TechDocs collator.
2. Choose Postgres or Elasticsearch/OpenSearch as the production engine.
3. Configure the Catalog collator to run every 10 minutes and the TechDocs collator every 30 minutes.
4. Set timeouts based on measured refresh duration; use `scope: global` if the index is shared.
5. Build a custom collator for an FAQ source with its own schedule and cursor pagination.
6. Call the Scheduler REST API to inspect task state, cadence, `lastRunEndedAt`, and `lastRunError`.
7. Modify a Catalog entity and a TechDocs page; record the source update timestamps.
8. Measure when Search begins returning the new data and calculate end-to-end freshness.
9. Manually trigger a task, wait for completion, and verify results.
10. Simulate a task timeout or source API error; verify alerts and runbooks point to the root cause.
11. Verify documents deleted from the source no longer appear after a successful refresh.

**Completion Criteria:** Schedules per collator are clear; task state is observable; freshness is measured via source timestamps and synthetic queries; errors/timeouts trigger alerts; refreshes do not create excessive load; sensitive data is not indexed.

## 15. Self-Check Questions

1. What does it mean that Backstage Search maintains indexes via scheduled bulk rebuilds?
2. Why can Catalog ingestion and the Search Catalog collator reflect updates at different times?
3. How do `frequency`, `timeout`, and `initialDelay` differ?
4. When should `scope: global` be used, and when should `local` be considered?
5. Why does in-memory Lunr have issues when running multiple Search backend nodes?
6. By default, under what condition does the TechDocs collator filter entities?
7. What information does the Scheduler REST API provide to investigate freshness?
8. Why is `lastRunEndedAt` insufficient on its own to prove new data is searchable?
9. Why does Elasticsearch index rotation require temporary extra storage?
10. What must a custom collator do when a source has hundreds of thousands of records?

**Hints:** Search rebuilds indexes on a schedule; Catalog and Search are two separate pipelines; frequency is cadence, timeout is runtime limit, initialDelay is startup delay; global coordinates one worker cluster-wide; Lunr stores indexes in per-process memory; TechDocs requires the techdocs-ref annotation; scheduler returns cadence, status, run timestamps, and errors; synthetic queries are needed to measure actual visibility; Elasticsearch keeps the previous index during alias swap; custom collators should yield via cursor pagination.

## References

- [Backstage – Search Getting Started](https://backstage.io/docs/features/search/getting-started/) — installing Search, registering collators, and configuring SchedulerServiceTaskRunner.
- [Backstage – Search Concepts](https://backstage.io/docs/features/search/concepts/) — documents, indices, collators, decorators, and scheduled full rebuilds.
- [Backstage – Search Collators](https://backstage.io/docs/features/search/collators/) — default schedules, Catalog filters, and TechDocs collator.
- [Backstage – Writing Custom Collators](https://backstage.io/docs/features/search/custom-collators/) — module scaffolding, schedules, document factories, pagination, and tests.
- [Backstage – Search Engines](https://backstage.io/docs/features/search/search-engines/) — Lunr, Postgres, Elasticsearch/OpenSearch, batch size, and index retention.
- [Backstage – Scheduler Service](https://backstage.io/docs/backend-system/core-services/scheduler/) — REST API task list, trigger/cancel, task state, and scope.
- [Backstage – SchedulerServiceTaskScheduleDefinition](https://backstage.io/api/stable/interfaces/_backstage_backend-plugin-api.index.SchedulerServiceTaskScheduleDefinition.html) — frequency, timeout, initialDelay, and scope.
- [Backstage – Search How-To Guides](https://backstage.io/docs/features/search/how-to-guides/) — customizing Catalog/TechDocs index fields and Search API.

Examples in this lesson reflect current Backstage documentation on scheduled indexing, the scheduler, and search engines. Packages, alpha APIs, engine versions, and configurations may change across releases; verify documentation matching your portal's Backstage version before applying.
