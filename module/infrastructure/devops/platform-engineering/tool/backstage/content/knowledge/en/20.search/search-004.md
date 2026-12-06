# Selecting a Search Engine Based on Supported Features and Modules

## 1. Learning Objectives

Backstage Search is an integration layer for searching content in a Developer Portal. It connects the frontend and data-providing plugins to a search engine selected for each Backstage instance. When designing Search, the platform team must make two independent decisions: which engine fits the scale and operational requirements; and which collators/modules will feed the desired data into the index.

For example, PostgreSQL fits when Backstage already uses PostgreSQL and the index is medium-sized. Elasticsearch/OpenSearch fits when an organization needs a dedicated search cluster and wants to fine-tune queries or indexes. Lunr is convenient for local development, though Backstage documentation does not recommend using it as a production engine. Regardless of the chosen engine, searching Software Catalog, TechDocs, Stack Overflow, or an internal wiki still requires the corresponding collator.

This lesson belongs to the **Search** chapter of the **DEVOPS_BACKSTAGE** module. The module combines Software Catalog, ownership metadata, Software Templates, and TechDocs into a self-service experience. After this lesson, you will be able to:

- Distinguish between the Search backend, search engine, collator, document, index, and query translator.
- Compare Lunr, PostgreSQL, and Elasticsearch/OpenSearch by features, scale, and operational cost.
- Select an engine based on existing databases, document volume, relevance requirements, and operational capacity.
- Identify modules that index Software Catalog, TechDocs, and Stack Overflow.
- Distinguish an engine module from a collator module.
- Add data sources using community collators or custom collators.
- Configure the Search backend and frontend, index schedules, filters, and queries.
- Test, monitor, and troubleshoot the search index.

## 2. Search Architecture: Engine Stores Indexes, Collators Provide Data

### 2.1. Components

Backstage Search is not a search engine. It is an integration layer with the following components:

- **Search backend** receives queries from the frontend, manages indexes, and coordinates modules.
- **Search engine** stores indexes and executes queries.
- **Collator** fetches data from a source and converts it into searchable documents.
- **Decorator** adds, transforms, or filters metadata between the collator and the indexer.
- **Query translator** converts Backstage's abstract query into a query understood by a specific engine.
- **Search frontend** renders the search bar, filters, result types, and result list.

A document has at minimum `title`, `text`, and `location` fields. `kind`, `owner`, `tags`, `namespace`, or `lifecycle` can be added to display and filter results.

### 2.2. Data Flow

```mermaid
flowchart TD
    A["Software Catalog"] --> C["Catalog collator"]
    B["TechDocs"] --> D["TechDocs collator"]
    X["Wiki / ADR / Internal API"] --> E["Community or custom collator"]
    C --> F["Documents"]
    D --> F
    E --> F
    F --> G["Decorator / metadata transform"]
    G --> H["Search indexer"]
    H --> I["Lunr / PostgreSQL / Elasticsearch / OpenSearch"]
    U["Search frontend"] --> Q["Search backend API"]
    Q --> T["Query translator"]
    T --> I
    I --> Q
    Q --> U
```

For example, the Catalog collator can create a document for the `payments-api` Component; the TechDocs collator creates a document for each documentation page; and a custom collator can create documents for runbook articles in an internal system.

### 2.3. Engine Modules vs. Collator Modules

| Module | Responsibility | Example |
| --- | --- | --- |
| @backstage/plugin-search-backend | Search API and platform orchestration | Search backend |
| @backstage/plugin-search-backend-module-pg | Connects to the PostgreSQL engine | Stores and queries indexes in PostgreSQL |
| @backstage/plugin-search-backend-module-elasticsearch | Connects to Elasticsearch/OpenSearch | Stores and queries indexes in a search cluster |
| @backstage/plugin-search-backend-module-catalog | Feeds Catalog entities into the index | Component, API, System, Resource |
| @backstage/plugin-search-backend-module-techdocs | Feeds TechDocs pages into the index | Guides, architecture, runbooks |
| @backstage/plugin-search-backend-module-stack-overflow-collator | Feeds Stack Overflow questions into the index | Technical questions |

The engine module determines where documents are stored and how they are queried. The collator module determines which documents are produced from a data source. Installing the Elasticsearch module does not automatically make Confluence or GitHub Discussions content appear in results; you must install a collator for each of those sources.

## 3. Comparing the Three Supported Search Engines

Current Backstage documentation lists Lunr, PostgreSQL, and Elasticsearch/OpenSearch. Elasticsearch/OpenSearch and Lunr are marked as supported; PostgreSQL is marked as community-supported.

### 3.1. Comparison Table

| Criterion | Lunr | PostgreSQL | Elasticsearch / OpenSearch |
| --- | --- | --- | --- |
| Deployment model | In-memory inside the Search backend | Uses Backstage's existing PostgreSQL | Dedicated search cluster or managed service |
| Module | Built into Search backend | search-backend-module-pg | search-backend-module-elasticsearch |
| Support per docs | Supported | Community supported | Supported |
| Version | Bundled with Search backend | PostgreSQL 12 or higher | Elasticsearch 8.19+; OpenSearch 1.x and 2.x |
| Additional service | No | No if PostgreSQL already exists | Dedicated search cluster/service |
| Best suited for | Local development, demos | Medium portals wanting to leverage PostgreSQL | Dedicated search service and tuning capabilities |
| Limitations | In-memory index; not recommended for production | Requires PostgreSQL 12+; docs note good performance for tens of thousands of documents | Requires cluster operations, authentication, index storage, and compatibility upgrades |

Do not select an engine solely by document count. Measure indexing duration, query latency, concurrency, document size, number of backend nodes, data freshness, and the platform team's operational capacity.

### 3.2. Lunr: Local Development

Lunr is an in-memory engine built into the Search backend and is the default in an unmodified scaffolded app. Install the Search backend:

```bash
yarn --cwd packages/backend add @backstage/plugin-search-backend
```

Register in the backend:

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();
backend.add(import('@backstage/plugin-search-backend'));
backend.start();
```

Lunr is suitable for developing the Search UI, demos, or testing collators. The index resides in the process's memory and must be rebuilt on restart. When running multiple backend nodes, each node may hold a different index state if refresh schedules are not coordinated. Backstage documentation recommends using PostgreSQL or Elasticsearch/OpenSearch for production.

### 3.3. PostgreSQL: Leveraging an Existing Database

PostgreSQL Search uses the same database manager used by other Backstage plugins. Documentation requires PostgreSQL 12 or higher and describes performance as suitable for tens of thousands of indexed documents.

Install the module:

```bash
yarn --cwd packages/backend add @backstage/plugin-search-backend @backstage/plugin-search-backend-module-pg
```

Register in the backend:

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();
backend.add(import('@backstage/plugin-search-backend'));
backend.add(import('@backstage/plugin-search-backend-module-pg'));
backend.start();
```

If the application already configures PostgreSQL, the PG module can reuse that database configuration. You do not need to declare a second PostgreSQL server solely for Search.

The module includes highlighting options:

```yaml
search:
  pg:
    highlightOptions:
      useHighlight: true
      maxWord: 35
      minWord: 15
      shortWord: 3
      highlightAll: false
      maxFragments: 0
```

Highlighting uses PostgreSQL's `ts_headline`. If headline generation impacts performance, it can be disabled:

```yaml
search:
  pg:
    highlightOptions:
      useHighlight: false
```

Choose PostgreSQL when the organization already has a stable database, wants to minimize services to operate, and has a moderate index size. If the index grows rapidly, queries become complex, or Search affects the business database workload, benchmark and consider a dedicated engine.

### 3.4. Elasticsearch/OpenSearch: Dedicated Search Service

Backstage supports Elasticsearch and OpenSearch. Current versions listed in documentation:

| Engine | Version |
| --- | --- |
| Elasticsearch | 8.19 and higher |
| OpenSearch | 1.x and 2.x |

Elasticsearch 7.x is no longer supported. Starting from Backstage v1.55.0, the Elasticsearch module uses the v8 client and requires at least Elasticsearch 8.19. The `aws` and `opensearch` providers use the OpenSearch client.

Install and register the module:

```bash
yarn --cwd packages/backend add @backstage/plugin-search-backend @backstage/plugin-search-backend-module-elasticsearch
```

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();
backend.add(import('@backstage/plugin-search-backend'));
backend.add(import('@backstage/plugin-search-backend-module-elasticsearch'));
backend.start();
```

Self-hosted OpenSearch configuration example:

```yaml
search:
  elasticsearch:
    provider: opensearch
    node: https://search.internal.example.com:9200
    auth:
      username: ${SEARCH_USERNAME}
      password: ${SEARCH_PASSWORD}
```

Elastic Cloud example:

```yaml
search:
  elasticsearch:
    provider: elastic
    cloudId: $ELASTIC_CLOUD_ID
    auth:
      username: ${ELASTIC_USERNAME}
      password: ${ELASTIC_PASSWORD}
```

With AWS OpenSearch, configure the `aws` provider and endpoint. Authentication uses the AWS default credential chain or an IAM mechanism appropriate for the runtime:

```yaml
search:
  elasticsearch:
    provider: aws
    node: https://search-example.eu-west-1.es.amazonaws.com
```

Do not store passwords, API keys, or AWS secrets in committed configuration files. Use environment variables, a secret manager, or workload identity.

Elasticsearch/OpenSearch is suited when you need to isolate Search workloads from the business database, have many document types, or need fine-grained control over queries, batch indexing, and index lifecycle. The platform team needs operational capability for clusters, shards, storage, backups, and authentication.

The Search backend has an abstraction to integrate other engines, but Backstage documentation only lists Lunr, PostgreSQL, and Elasticsearch/OpenSearch as engines with built-in supported modules. If using another engine such as Solr, the organization must build its own `SearchEngine` adapter and corresponding query translator; do not assume it is a built-in module.

### 3.5. Engine-Specific Query Features

Elasticsearch allows tuning fuzzy matching and prefix length:

```yaml
search:
  elasticsearch:
    queryOptions:
      fuzziness: AUTO
      prefixLength: 3
```

- `fuzziness` adjusts the allowed character edit distance in approximate matches.
- `prefixLength` specifies the number of leading characters that must match exactly.

The default Elasticsearch batch size is 1000. On small nodes or constrained thread pools, indexing may hit `429 Too Many Requests` on the bulk API. You can reduce the batch size:

```yaml
search:
  elasticsearch:
    batchSize: 100
```

`batchKeyField` allows using a field as a stable `_id` for documents when frequent updates/lookups are needed. This value must be unique; if two documents share the same value, the later document may overwrite the earlier one. Most deployments do not need to configure this field manually.

## 4. Choosing Modules by Data Source to Search

### 4.1. Integrations Announced by Backstage Search

The Search overview page lists Software Catalog, TechDocs, and Stack Overflow as plugins integrated with Backstage Search.

| Data Source | Collator/Module | Indexed Content |
| --- | --- | --- |
| Software Catalog | @backstage/plugin-search-backend-module-catalog | Entity metadata and description content |
| TechDocs | @backstage/plugin-search-backend-module-techdocs | Documentation pages of entities with the TechDocs annotation |
| Stack Overflow | @backstage/plugin-search-backend-module-stack-overflow-collator | Questions from the Stack Exchange API or configured instance |
| Other internal sources | Community module or custom collator | ADRs, wikis, GitHub Discussions, announcements, runbooks |

Stack Overflow is listed among Search overview integrations; the Collators documentation categorizes its collator package under community modules. Community modules may vary in version, maintenance quality, authentication, and compatibility with your Backstage release. Inspect the package, repository, and release history before putting one into production.

Some community collators listed in the documentation:

- @backstage-community/plugin-search-backend-module-explore
- @backstage-community/search-backend-module-adr
- @backstage-community/plugin-search-backend-module-announcements
- @backstage-community/plugin-search-backend-module-azure-devops
- @backstage-community/plugin-search-backend-module-confluence-collator
- @backstage-community/plugin-search-backend-module-github-discussions
- @backstage-community/plugin-search-backend-module-report-portal

### 4.2. Catalog Collator

The Catalog collator feeds entities from the Software Catalog into the index. Users can search Components, APIs, Systems, Resources, Groups, or other entity kinds depending on the data emitted by the collator.

Indexed entities can be filtered:

```yaml
search:
  collators:
    catalog:
      filter:
        kind:
          - component
          - api
        spec.lifecycle: production
```

This example only selects Components/APIs with lifecycle `production`. Filters use `EntityFilterQuery` syntax. Multiple condition branches can be used to include different entity groups.

The default Catalog collator schedule is 10 minutes. It can be changed:

```yaml
search:
  collators:
    catalog:
      schedule:
        initialDelay:
          seconds: 90
        frequency:
          minutes: 15
        timeout:
          minutes: 5
```

Only filter out entities when there is a clear business reason. If experimental entities or APIs are excluded from the index, users will not find them via Search even though they still exist in the Catalog.

### 4.3. TechDocs Collator

The TechDocs collator indexes TechDocs pages belonging to entities in the Catalog. By default, the collator looks for entities with the `backstage.io/techdocs-ref` annotation.

A separate schedule can be configured:

```yaml
search:
  collators:
    techdocs:
      schedule:
        initialDelay:
          seconds: 90
        frequency:
          minutes: 30
        timeout:
          minutes: 10
```

If documentation is published but does not appear in Search, check the annotation, TechDocs storage, collator module, index schedule, and custom filters.

### 4.4. Stack Overflow Collator

The Stack Overflow collator adds questions from the Stack Exchange API into Search. Install the package:

```bash
yarn --cwd packages/backend add @backstage/plugin-search-backend-module-stack-overflow-collator
```

Register the module:

```ts
backend.add(import('@backstage/plugin-search-backend'));
backend.add(
  import('@backstage/plugin-search-backend-module-stack-overflow-collator'),
);
```

The API source is configured per environment:

```yaml
stackoverflow:
  baseUrl: https://api.stackexchange.com/2.2
```

For Stack Overflow for Teams or a private instance, check the module's guide regarding API keys or Personal Access Tokens. Do not assume the public module configuration can access private data without configuring authentication.

### 4.5. When Is a Custom Collator Needed?

If a data source does not have an existing module, you can write a custom collator for internal runbooks, changelogs, deployment history, or technical articles.

The collator converts source data into `IndexableDocument` objects with at least `title`, `text`, and `location`. Create a package using the template:

```bash
yarn new --select search-collator-module
```

The template generates a backend module and a collator factory. Illustrative core logic:

```ts
import { Readable } from 'node:stream';
import type {
  DocumentCollatorFactory,
  IndexableDocument,
} from '@backstage/plugin-search-common';

type Runbook = {
  id: string;
  title: string;
  body: string;
};

export class RunbookCollatorFactory implements DocumentCollatorFactory {
  public readonly type = 'runbooks';

  async getCollator(): Promise<Readable> {
    return Readable.from(this.execute());
  }

  private async *execute(): AsyncGenerator<IndexableDocument> {
    const response = await fetch('https://docs.internal.example/api/runbooks');

    if (!response.ok) {
      throw new Error('Cannot fetch runbooks for search indexing');
    }

    const runbooks = (await response.json()) as Runbook[];

    for (const runbook of runbooks) {
      yield {
        title: runbook.title,
        text: runbook.body,
        location: 'https://docs.internal.example/runbooks/' + runbook.id,
      };
    }
  }
}
```

This is illustrative core logic; a real module also needs to register the collator with `searchIndexRegistryExtensionPoint`, inject logger/config/scheduler, and include tests. For large sources, use cursor pagination instead of loading all records into memory. Add timeouts, bounded retries, and API error handling so one data source does not hang the entire indexing process.

## 5. Configuring the Search Backend and Frontend

### 5.1. Search Frontend

In the new frontend system, install the two packages:

```bash
yarn --cwd packages/app add @backstage/plugin-search @backstage/plugin-search-react
```

The Search page is automatically discovered and provides the `/search` route, the Search sidebar item, and the search modal. Frontend plugins such as Catalog and TechDocs can provide their corresponding result list item extensions.

### 5.2. Backend with PostgreSQL, Catalog, and TechDocs

A starter configuration for a portal that already has PostgreSQL:

```bash
yarn --cwd packages/backend add \
  @backstage/plugin-search-backend \
  @backstage/plugin-search-backend-module-pg \
  @backstage/plugin-search-backend-module-catalog \
  @backstage/plugin-search-backend-module-techdocs
```

In `packages/backend/src/index.ts`:

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-search-backend'));
backend.add(import('@backstage/plugin-search-backend-module-pg'));
backend.add(import('@backstage/plugin-search-backend-module-catalog'));
backend.add(import('@backstage/plugin-search-backend-module-techdocs'));

backend.start();
```

If using Elasticsearch/OpenSearch, replace the `pg` module with `elasticsearch` and declare the connection in `app-config.yaml`. Select one engine according to your architecture and verify the configuration for the running version.

### 5.3. Frontend Result Types and Filters

The Search page automatically discovers result list item extensions provided by installed plugins. You can add custom filters or result renderers using blueprints from `@backstage/plugin-search-react/alpha` in the new frontend system.

Example creating a renderer for the `runbooks` document type:

```ts
import { SearchResultListItemBlueprint } from '@backstage/plugin-search-react/alpha';

export const RunbookSearchResult = SearchResultListItemBlueprint.make({
  name: 'runbook-result',
  params: {
    predicate: result => result.type === 'runbooks',
    component: async () => {
      const { RunbookResultItem } = await import('./RunbookResultItem');
      return RunbookResultItem;
    },
  },
});
```

Keep predicates sufficiently specific. When multiple extensions match, the first matching extension is chosen; a fallback renderer without a predicate should be placed last. For applications using the classic frontend system, installation and customization differ; follow the documentation for the frontend system you are using.

## 6. Queries, Ranking, and Metadata

### 6.1. Query Translator Provides a Compatibility Layer

The frontend sends an abstract query containing search terms, filters, and document types. The query translator converts these components into an engine-specific query. Built-in translators provide basic conversions; organizations may need a custom translator to adjust searching according to internal vocabulary.

Do not embed Elasticsearch- or PostgreSQL-specific query syntax directly into every frontend component. Keeping the frontend on the shared Search API minimizes UI impact when swapping engines or tuning the backend.

### 6.2. Good Ranking Requires Good Data

Relevant results depend on both the engine and the documents produced by collators. Factors that can improve relevance:

- Titles use familiar service/API names.
- Text includes descriptions, tags, and important keywords.
- Documents have valid `location` values to open the source.
- Owner, kind, lifecycle, and namespace are included in metadata when appropriate.
- Document types are clearly distinguished so the frontend renders properly.
- Additional metadata such as usage or quality can be added via decorators.

Decorators run between the collator and indexer and can add fields, filter documents, or add documents. For example, usage metrics can be added to entities so heavily used services are easier to recognize. Do not assume all engines rank identically; evaluate with real developer query sets.

### 6.3. Customizing Documents from Catalog and TechDocs

`DefaultCatalogCollatorFactory` and `DefaultTechDocsCollatorFactory` support transformers to customize indexed data. Example adding tags to an entity:

```ts
const catalogEntityTransformer = (entity: Entity) => ({
  ...defaultCatalogCollatorEntityTransformer(entity),
  text: [
    entity.metadata.description ?? '',
    ...(entity.metadata.tags ?? []),
  ].join(' '),
});
```

With TechDocs, metadata can be added from the entity or from each document. However, `authorization` cannot be modified via `entityTransformer`; `location` can only be customized via `locationTemplate`. Do not delete or alter access-related metadata to make private documents appear to unauthorized users.

### 6.4. Highlighting and Fuzzy Search Are Not Identical

The PostgreSQL module provides highlight options via `ts_headline`. The Elasticsearch module has `fuzziness` and `prefixLength` options. These capabilities are not identical across engines.

When selecting an engine, build a representative query set:

- Service names spelled accurately and misspelled by a few characters.
- Keywords appearing in the title versus appearing in the body.
- Acronyms and internal aliases.
- Filters by kind, owner, or lifecycle.
- Vietnamese queries with and without diacritics if the portal needs to support both.
- Queries returning multiple documents of the same type and across different types.

Compare precision, recall, response time, and snippet quality on your organization's actual data. Do not rely solely on a demo with a few English keywords.

## 7. Index Schedules and Data Freshness

### 7.1. Search Indexes Are Rebuilt on a Schedule

Backstage Search focuses on scheduled bulk indexing, rather than providing event-driven or incremental index management as its default architectural goal. Each collator can have its own schedule. Catalog typically needs more frequent refreshes than slowly changing documentation repositories.

Example:

```yaml
search:
  collators:
    catalog:
      schedule:
        frequency:
          minutes: 10
        timeout:
          minutes: 5
    techdocs:
      schedule:
        frequency:
          minutes: 30
        timeout:
          minutes: 15
```

Choose `frequency` based on data change velocity and how long an indexing run takes to finish. If `timeout` is shorter than the time a collator actually needs, jobs may repeatedly fail or fail to complete.

### 7.2. Multi-Node Backend Deployments

When multiple backend nodes run Search simultaneously, indexing schedules must be coordinated to prevent nodes from rebuilding the same index concurrently. Backstage's distributed scheduler normally handles this coordination. With in-memory Lunr, each process's index is not automatically shared; therefore, multi-node deployments can produce inconsistent results if each node keeps its own schedule and state.

This is another reason to choose a production engine with shared storage instead of Lunr.

### 7.3. Monitoring Index Freshness and Quality

Monitor:

- Most recent successful run of each collator.
- Run duration and number of documents indexed.
- Errors reading source APIs or writing to the engine.
- Zero-result query rate.
- Query latency by document type.
- Storage capacity, memory, connection pools, and bulk queues.
- Lag between updating Catalog/TechDocs and new results appearing.

A fast-responding Search page with stale index data is still a poor search experience. Monitor both the query path and the indexing path.

## 8. Security and Access Control

Search can aggregate multiple data sources into a single interface. Before indexing a source, determine which users are permitted to read it. Especially with wikis, issues, Stack Overflow for Teams, or private runbooks:

- Only index content that Backstage is permitted to access.
- Use a service identity with least-privilege read access.
- Do not put tokens, secrets, private URLs, or sensitive content into `text`.
- Verify read permissions at the destination; a link in Search does not grant access by itself.
- Ensure Search authorization metadata is preserved.
- Do not treat UI filters as a security boundary; permissions must be checked in the backend and at the data source.
- If a source supports user-level permissions, design how permissions are synced or checked accordingly; do not index all private content using a broad-privilege service account and expose it to everyone.

With Elasticsearch/OpenSearch, enable TLS and authentication. Use API keys or service credentials scoped to indexing/querying needs. Rotate secrets and do not commit credentials to the repository.

## 9. Troubleshooting

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Search page does not appear | Frontend plugin not installed or frontend system configured differently | Check Search packages, `plugin-search-react`, and routes |
| Search API returns errors | Search backend not registered or engine module missing | Check `backend.add` and startup logs |
| Catalog works but TechDocs missing | Missing TechDocs collator or entity lacks annotation | Check TechDocs module and `backstage.io/techdocs-ref` |
| Stack Overflow results missing | Collator not installed, wrong base URL, or missing API credentials | Check module and `stackoverflow` configuration |
| Stale results | Collator schedule hasn't run or job failed | Check scheduler, timeout, and indexing logs |
| Lunr returns inconsistent results | Multiple backend nodes hold separate in-memory indexes | Use a shared-storage engine for production |
| PostgreSQL connection error | PostgreSQL version too old or database config invalid | Confirm PostgreSQL 12+ and database manager |
| Elasticsearch 401/403 | Credentials or role lack permissions | Check authentication, index roles, and query roles |
| Elasticsearch 429 on bulk | Batch size too large for thread pool | Lower `search.elasticsearch.batchSize` and re-benchmark |
| Elasticsearch 7 fails to connect after upgrade | Backstage v1.55 requires Elasticsearch 8.19+ | Upgrade cluster or plan migration |
| Results not highlighted | Highlight config disabled or engine handles differently | Check `search.pg.highlightOptions` or query config |
| Custom collator slows indexing | Loading all data at once, slow source API, or poor pagination | Use cursor pagination, timeouts, and measure fetch time |
| Results lack snippets | Document missing `text` or transformer altered content improperly | Check `title`, `text`, and `location` |
| Private documents appear to wrong users | Collator did not preserve permission metadata or improper source indexed | Review authorization and source access method |

## 10. Hands-On Exercise: Choosing an Engine and Modules for a Developer Portal

### Scenario

The internal portal currently uses PostgreSQL for Catalog and Scaffolder. Users need to search Components, APIs, and TechDocs. The platform team also wants to index operational wikis and Stack Overflow for Teams questions. Initial total data is estimated at around 15,000 documents, growing with new services and documentation.

### Steps

1. Record the counts of entities, TechDocs pages, and data sources to index.
2. Verify the running PostgreSQL version is 12 or higher.
3. Use the PostgreSQL Search module as a baseline because the portal already has PostgreSQL and the initial scale is moderate.
4. Install the Search backend, PostgreSQL engine module, Catalog collator, and TechDocs collator.
5. Install the frontend Search plugin and verify the `/search` route.
6. Set Catalog schedule to 10 minutes and TechDocs to 30 minutes; observe actual duration to tune.
7. Build a test query suite covering service names, APIs, owners, tags, and phrases inside TechDocs.
8. Install the Stack Overflow collator and configure API endpoints/credentials suited to Teams.
9. Create a custom collator for operational wikis; each document has `title`, `text`, `location`, and required metadata.
10. Filter wiki data by access permissions and verify unauthorized content is not indexed.
11. Measure query latency, indexing duration, document counts, and result quality.
12. If workload exceeds PostgreSQL capacity or deep search tuning is needed, benchmark Elasticsearch/OpenSearch with the same dataset and query suite.
13. If choosing Elasticsearch/OpenSearch, verify supported versions, authentication, TLS, batch size, index retention, and backups.
14. Document the engine/module decision, rationale, operational requirements, and rollback plan.

### Completion Criteria

- Engine selected based on workload, features, and operational capacity.
- Engine modules and collators clearly distinguished.
- Catalog and TechDocs appear in Search.
- Stack Overflow or wiki appears through its respective collator.
- Index schedule aligns with data freshness.
- Test query suite returns relevant results with measured response times.
- Private data is not indexed beyond permitted scope.
- Procedures exist to monitor indexing errors and data lag.
- Upgrade or engine migration plan exists as scale grows.

### Self-Check Questions

1. Why is Backstage Search not synonymous with a specific search engine?
2. How does a collator differ from an engine module?
3. Why is Lunr suitable for local development but not recommended for production?
4. What minimum PostgreSQL version does PostgreSQL Search require?
5. When should Elasticsearch/OpenSearch be used instead of PostgreSQL?
6. Why does installing an engine module not automatically populate every plugin's data into the index?
7. What are the roles of the Catalog and TechDocs collators?
8. When is a community collator or custom collator needed?
9. How does the query translator help when switching engines?
10. Why do Search indexes usually lag behind source data?
11. How does `batchSize` affect Elasticsearch indexing?
12. Why can frontend filters never replace backend authorization?

## 11. Principles for Selecting Search Engines and Modules

- Choose Lunr for local development and experimentation.
- Consider PostgreSQL when PostgreSQL 12+ is already available and index scale is moderate.
- Consider Elasticsearch/OpenSearch when needing a dedicated search cluster and query tuning capabilities.
- Verify Elasticsearch 8.19+ or OpenSearch 1.x/2.x per current documentation.
- Select engine modules separately from collator modules per data source.
- Install Catalog and TechDocs collators if you want to search entities and documentation pages.
- Use Stack Overflow/community/custom collators for sources outside basic integrations.
- Use query translators and decorators to tune queries and metadata thoughtfully.
- Adjust indexing schedules to match source change velocity.
- Measure query latency, indexing duration, and data freshness before deciding to scale.
- Keep authorization and credentials secure when indexing internal content.
- Check package compatibility and migration notes before upgrading Backstage.

## References

- [Backstage — Search Documentation](https://backstage.io/docs/features/search/): supported features, plugins, and engines.
- [Backstage — Search Engines](https://backstage.io/docs/features/search/search-engines/): Lunr, PostgreSQL, Elasticsearch/OpenSearch, versions, and configuration.
- [Backstage — Search Concepts](https://backstage.io/docs/features/search/concepts/): engine, query translator, document, collator, decorator, and scheduler.
- [Backstage — Collators](https://backstage.io/docs/features/search/collators/): Catalog, TechDocs, Stack Overflow, and community collators.
- [Backstage — Getting Started with Search](https://backstage.io/docs/features/search/getting-started/): installing frontend/backend and configuring modules.
- [Backstage — Writing Custom Collators](https://backstage.io/docs/features/search/custom-collators/): creating collator modules and testing documents.
- [Backstage — Search How-To Guides](https://backstage.io/docs/features/search/how-to-guides/): customizing Catalog/TechDocs indexes, Search API, and frontend.
- [Backstage — Release v1.55.0](https://backstage.io/docs/releases/v1.55.0/): Elasticsearch client changes and minimum version requirements.
