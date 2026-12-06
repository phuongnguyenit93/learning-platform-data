# Search Frontend, Backend, and Search Engine Architecture

## 1. Learning Objectives

In the **DEVOPS_BACKSTAGE** module, Backstage combines **Software Catalog**, ownership metadata, **Software Templates**, and **TechDocs** into a self-service experience for developers. As the number of Components, APIs, technical documents, operational guides, and DevOps tools grows, developers need a unified way to search and discover information across multiple plugins and data sources.

Backstage Search provides an extensible search platform. The Search frontend provides the page, search bar, filters, and result rendering. The Search backend receives queries, indexes content, and connects to a search engine. **Collators** fetch data from Catalog, TechDocs, or external systems; **decorators** can enrich metadata; and the **indexer** writes documents to the chosen engine.

This lesson helps learners:

- Understand why Backstage Search is not a standalone search engine.
- Distinguish between the Search frontend, Search backend, collator, decorator, indexer, and search engine.
- Describe the query and indexing flows in the system.
- Choose Lunr, PostgreSQL, or Elasticsearch/OpenSearch based on scale.
- Install and register the Search frontend/backend along with collators.
- Tune indexing schedules, content filters, and engine configurations.
- Extend Search with custom collators, transformers, and result components.
- Operate, secure, and troubleshoot search in a developer portal.

## 2. Search Is an Integration Platform, Not a Search Engine

Backstage Search creates a unified interface between Backstage plugins and the search engine chosen by the organization. Search can look up entities in the Software Catalog, TechDocs documentation, and content from other sources such as a knowledge base, ADRs, wikis, or internal systems.

This means:

- The **Search frontend** is responsible for accepting queries and presenting results.
- The **Search backend** provides the query API and orchestrates indexing.
- A **Collator** collects content from a source and converts it into indexable documents.
- A **Decorator** enriches documents produced by a collator with additional metadata.
- The **Indexer** writes documents into the search engine's index.
- The **Search engine** stores the index and executes the actual queries.

~~~mermaid
flowchart TB
  subgraph Frontend["Search frontend"]
    Page["Search page / modal"]
    Query["Search API client"]
    Filters["Filters / result types"]
    Results["Result list items"]
    Page --> Query
    Page --> Filters
    Query --> Results
  end
  subgraph Backend["Search backend"]
    API["Search query API"]
    Translator["Query translator"]
    Indexer["Indexer"]
    Collators["Collators"]
    Decorators["Decorators"]
    API --> Translator
    Collators --> Decorators --> Indexer
  end
  Engine[("Search engine<br/>Lunr / PostgreSQL / Elasticsearch / OpenSearch")]
  Sources["Catalog / TechDocs / SCM / Wiki / Internal APIs"]
  Query --> API
  Translator <--> Engine
  Sources --> Collators
  Indexer --> Engine
~~~

Search does not require all content to be a Software Catalog entity. A plugin can provide its own documents as long as they follow the Search contract. An organization can also swap engines while keeping the same frontend and collators, provided the engine module supports the corresponding backend contract.

## 3. Two Main Flows: Query and Indexing

### 3.1. Query Flow — User Searches

When a developer enters keywords:

1. The Search page or Search modal receives keywords, filters, and desired result types.
2. The frontend Search API sends the query to the Search backend.
3. The backend normalizes the query and passes it to the appropriate query translator.
4. The translator builds a query tailored to the search engine.
5. The engine looks up documents in the index and returns results/rankings.
6. The backend returns the documents along with the required metadata to the frontend.
7. The frontend selects the appropriate result list item for the document type and displays a link to the original resource.

~~~mermaid
sequenceDiagram
  actor Developer
  participant UI as Search frontend
  participant API as Search backend API
  participant Translator as Query translator
  participant Engine as Search engine
  Developer->>UI: Enter keywords and filters
  UI->>API: Send query
  API->>Translator: Normalize query
  Translator->>Engine: Engine-specific query
  Engine-->>Translator: Ranked documents
  Translator-->>API: Search results
  API-->>UI: Documents + metadata
  UI-->>Developer: Result items and links
~~~

The frontend does not need to know the query syntax specific to PostgreSQL or Elasticsearch. The query translator maintains a unified query API while the engine module handles the differences of each engine.

### 3.2. Indexing Flow — Putting Content into the Index

The indexing flow typically runs on a schedule:

1. The scheduler triggers collators according to configuration.
2. Collators read data sources, such as Catalog or TechDocs.
3. Collators transform the data into documents containing at least title, text, and location.
4. Decorators can add owner, tags, namespace, or related metadata.
5. The indexer writes document batches to the engine.
6. The engine updates the index and makes the new content queryable.

~~~mermaid
flowchart LR
  Schedule["Scheduler"]
  Catalog["Catalog collator"]
  Docs["TechDocs collator"]
  Custom["Custom collator"]
  Decorator["Decorators"]
  Indexer["Indexer / bulk writer"]
  Engine[("Search index")]
  Schedule --> Catalog
  Schedule --> Docs
  Schedule --> Custom
  Catalog --> Decorator
  Docs --> Decorator
  Custom --> Decorator
  Decorator --> Indexer --> Engine
~~~

An important point of the current architecture: Backstage Search focuses on **scheduled, bulk index management**. The default design does not target per-event index updates or real-time incremental indexing. Therefore, when a change in Catalog or TechDocs appears in Search depends on the collator schedule and indexing completion time.

## 4. Components in the Search Frontend

### 4.1. Search Plugin and Search React Library

Main frontend packages:

| Package | Role |
| --- | --- |
| `@backstage/plugin-search` | Search plugin and Search page experience |
| `@backstage/plugin-search-react` | React components, hooks, Search API, and UI extensions |
| `@backstage/plugin-search-common` | Shared data types and contracts between frontend and backend |

With the new frontend system, install the Search plugin and Search React:

~~~sh
yarn --cwd packages/app add @backstage/plugin-search @backstage/plugin-search-react
~~~

In a new app using the current frontend system, feature discovery automatically detects the Search page and result extensions provided by installed plugins. Users can open the Search page at `/search`, use the Search navigation item, or open the Search modal from the sidebar.

Applications still using the old frontend system need to follow the installation instructions for the old frontend system. Do not mix new frontend system extension blueprint examples with route/component declarations of legacy apps.

### 4.2. Search Page and Search Modal

The Search page typically handles full queries with a keyword input box, filters by document type or metadata, a result list, and result items selected by document type. The Search modal is suited for quick searches from anywhere in the portal. Both interfaces can use the same backend Search API.

### 4.3. Configuring the Search Page

An example configuration in the new frontend system:

~~~yaml
app:
  extensions:
    - page:search:
        config:
          noTrack: true
~~~

`noTrack` can disable tracking of interactions with search results on the Search page. Depending on the version and analytics requirements, decide whether to enable tracking and follow internal data policies.

### 4.4. Result List Items

Each document type can have its own presentation:

- Catalog results display entity name, kind, owner, or description.
- TechDocs results display the documentation page title and path.
- Runbook results can display service, environment, and documentation status.
- ADR results can display decision status and update date.

The Catalog and TechDocs plugins provide their own result list items. The new Search page automatically discovers these extensions when the corresponding plugin is installed. For custom document types, you can create a result component and register an extension using `SearchResultListItemBlueprint`.

### 4.5. Search Filters

Filters let users narrow results by document type, kind, owner, namespace, or metadata indexed in the document. The current Search frontend provides extensions for plugins to add filters and result type filters.

Filters can only filter on fields that have been indexed and are supported by the backend/engine. If you want to filter by owner, the collator/decorator needs to include the owner in the document before indexing.

## 5. Components in the Search Backend

### 5.1. Backend Plugin and Backend Libraries

| Package | Responsibility |
| --- | --- |
| `@backstage/plugin-search-backend` | Search backend plugin, API, and indexing orchestration |
| `@backstage/plugin-search-backend-node` | Abstractions/node APIs for collators, indexers, decorators, and engine integration |
| `@backstage/plugin-search-common` | Shared document/query contracts |
| `@backstage/plugin-search-backend-module-pg` | Search engine module using PostgreSQL |
| `@backstage/plugin-search-backend-module-elasticsearch` | Search engine module using Elasticsearch/OpenSearch |
| `@backstage/plugin-search-backend-module-catalog` | Collator for Software Catalog |
| `@backstage/plugin-search-backend-module-techdocs` | Collator for TechDocs |

The backend plugin provides the query API and indexing framework. Engine modules connect the framework to where the index is stored. Collator modules register document sources. Individual modules can be installed to index only the sources the organization needs.

### 5.2. Search Query API

The Search frontend uses the Search API to send queries and receive documents. The default API communicates with the Search backend. When an organization has a separate search backend, it can implement a custom `SearchApi` and replace the frontend API extension with that implementation.

You should only replace the Search API when you need to connect to an external search service or significantly alter the query protocol. If the requirement is merely adding a data source, a custom collator is usually the right layer for the extension.

### 5.3. Query Translator

The query translator converts Backstage's generic query representation into an engine-specific query. This layer prevents the frontend and plugins from writing separate logic for Lunr, PostgreSQL, or Elasticsearch/OpenSearch.

When implementing a custom engine, there needs to be a way to translate search terms, document types, filters, and supported ranking/score or query options. The frontend should not construct Elasticsearch or SQL queries directly; doing so tightly couples the UI to a single engine and makes infrastructure changes difficult.

## 6. Collators: Bringing Data into Search

A collator is the component that determines **what content can be searched**. Each collator is responsible for one source or one document type.

Backstage provides built-in collators for Catalog and TechDocs. Community collators can index content from Explore, ADR, Announcements, Azure DevOps Wiki, Confluence, GitHub Discussions, Stack Overflow, or other sources depending on maintained packages.

### 6.1. Document Contract

Every document emitted by a custom collator must have at least:

| Field | Meaning |
| --- | --- |
| `title` | Result title |
| `text` | Content used for searching |
| `location` | URL/path to open the original resource |

Documents usually include `type` to identify the result type and metadata fields such as owner, namespace, tags, or entity reference. Data types and optional fields must conform to the `IndexableDocument` contract of the version in use.

Example of a runbook:

~~~ts
const document = {
  title: 'Payments API - Production Runbook',
  text: 'How to check latency, handle payment errors, and roll back deployments.',
  location: '/docs/default/component/payments-api/operations/runbook',
  owner: 'group:commerce/payments-team',
};
~~~

The `runbooks` document type is defined by the `type` property of the collator factory. `location` must point to a resource that users can open. Avoid generating fake links, expired links, or links requiring credentials embedded in the URL.

### 6.2. Catalog Collator

The Catalog collator indexes entities in the Software Catalog. This helps developers find Components, APIs, Resources, Systems, Domains, Groups, or other entity kinds that the organization allows to be indexed.

Example filter configuration to index only production Components and APIs:

~~~yaml
search:
  collators:
    catalog:
      filter:
        kind: ['Component', 'API']
        spec.lifecycle: production
~~~

Conditions within the same filter object are combined with AND. With a list of filter objects, each object is an OR branch. For example:

~~~yaml
search:
  collators:
    catalog:
      filter:
        - kind: ['API']
          spec.type: openapi
        - kind: ['Component']
          spec.lifecycle: experimental
~~~

The example above indexes APIs of type OpenAPI or Components with lifecycle experimental. Filters use the Catalog's `EntityFilterQuery` syntax.

### 6.3. TechDocs Collator

The TechDocs collator indexes documentation content managed by TechDocs. Users can find keywords located in guide, architecture, development, or runbook pages and open the exact documentation page.

Having a TechDocs entity in the Catalog is not enough for Search to show content if the TechDocs collator is not registered, has not run, or cannot read the published site. Check both the TechDocs pipeline and the Search indexing schedule.

### 6.4. Custom Collators

When you want to index a source that does not have an existing collator, you can create a custom collator module. Examples include ADRs from a repository, internal wikis, incident postmortems, release notes, runbooks from an operations management system, or content from an internal CMDB.

A custom collator reads data from the source, transforms each record into an `IndexableDocument`, and emits a document stream for the indexer.

## 7. Scheduler and Indexing Cadence

The Catalog and TechDocs collators have a default schedule running every 10 minutes. This can be adjusted as needed:

~~~yaml
search:
  collators:
    catalog:
      schedule:
        initialDelay:
          seconds: 90
        frequency:
          minutes: 10
        timeout:
          minutes: 15
    techdocs:
      schedule:
        initialDelay:
          seconds: 90
        frequency:
          minutes: 10
        timeout:
          minutes: 20
~~~

Commonly used fields:

- `initialDelay`: how long to wait before the first run.
- `frequency`: interval between runs.
- `timeout`: time limit for a single run.

The schedule should match the rate of source changes, number of documents, and indexing duration. Running too frequently can increase load on the Catalog, TechDocs storage, and search engine; running too infrequently makes new content appear slowly.

For large datasets, collators need cursor-based pagination instead of loading all records into memory. You also need to set API call timeouts, handle rate limits, and log errors by source.

### Bulk Indexing Instead of Event-Driven Indexing

The current Search architecture focuses on collator schedules and batch index updates. A docs commit or entity change does not necessarily produce new Search results immediately. Design freshness expectations based on when the source changes, when the collator schedule starts, data fetch duration, bulk indexing duration, and when the new index is activated for queries.

If business requirements demand near-real-time updates, evaluate a separate event-driven solution or another search service; do not assume the default Backstage scheduler is an event consumer.

## 8. Search Engine: Choosing Where to Store and Query the Index

Backstage supports three common options:

| Engine | Characteristics | Recommendation |
| --- | --- | --- |
| **Lunr** | In-memory, simple configuration, built into Search backend | Local development and experimentation |
| **PostgreSQL** | Uses Backstage's existing PostgreSQL database; avoids operating an extra search service | Small/medium production, when workload and query capabilities fit |
| **Elasticsearch/OpenSearch** | Dedicated search engine, scalable with advanced query/index tuning | Large portals, many documents, or deep tuning needs |

### 8.1. Lunr

Lunr is enabled by default if the scaffolded app has not configured another engine:

~~~ts
const backend = createBackend();

backend.add(import('@backstage/plugin-search-backend'));

backend.start();
~~~

Lunr is suitable for developing other parts of Backstage without needing to spin up a separate search service. Backstage documentation does not recommend Lunr for production because an in-memory engine is not suitable for deployments requiring scalability and high availability.

### 8.2. PostgreSQL

The PostgreSQL Search module uses the PostgreSQL database already configured for Backstage, helping reduce the number of systems to operate. Search requires PostgreSQL version 12 or higher.

~~~sh
yarn --cwd packages/backend add @backstage/plugin-search-backend @backstage/plugin-search-backend-module-pg
~~~

~~~ts
const backend = createBackend();

backend.add(import('@backstage/plugin-search-backend'));
backend.add(import('@backstage/plugin-search-backend-module-pg'));

backend.start();
~~~

PostgreSQL Search is a worthwhile option if the organization already operates PostgreSQL well and the document count falls within the workload the database can handle. According to current documentation, this solution is aimed at deployments needing to search tens of thousands of documents without maintaining a separate Elasticsearch service.

The PostgreSQL engine has a result highlighting option. For example, disable highlighting if `ts_headline` affects performance:

~~~yaml
search:
  pg:
    highlightOptions:
      useHighlight: false
~~~

### 8.3. Elasticsearch and OpenSearch

Backstage supports connecting to Elasticsearch/OpenSearch, including hosted services and self-operated clusters. According to current Search documentation:

- Elasticsearch: version 8.19 and above.
- OpenSearch: versions 1.x and 2.x.
- Elasticsearch 7.x is no longer supported.

~~~sh
yarn --cwd packages/backend add @backstage/plugin-search-backend-module-elasticsearch
~~~

~~~ts
const backend = createBackend();

backend.add(import('@backstage/plugin-search-backend'));
backend.add(import('@backstage/plugin-search-backend-module-elasticsearch'));

backend.start();
~~~

OpenSearch configuration example:

~~~yaml
search:
  elasticsearch:
    provider: opensearch
    node: https://search.example.com
    auth:
      username: search-reader
      password: ${SEARCH_OPENSEARCH_PASSWORD}
~~~

For self-hosted Elasticsearch, you can use the corresponding node URL and credentials. For Elastic Cloud, configure the provider and Cloud ID. For Amazon OpenSearch Service, use the AWS provider and credential chain/SigV4 as documented by the module.

Do not commit passwords/API keys to the repository. Use environment variables or the deployment environment's secret manager.

### 8.4. Comparison for Selection

| Criterion | Lunr | PostgreSQL | Elasticsearch/OpenSearch |
| --- | --- | --- | --- |
| Operations | Very simple | Reuses existing database | Requires search cluster/service |
| Index storage | Memory | PostgreSQL | Search cluster |
| Production | Not recommended | Suitable if workload fits | Suitable for large scale/tuning |
| Advanced search | Limited | Based on PostgreSQL module capabilities | Rich query/index options |
| Scaling | Limited in multi-replica environments | Scales with PostgreSQL capacity | Cluster can be scaled |
| Operational cost | Low for local | Low if DB already exists | Higher due to dedicated infrastructure |

Do not choose an engine solely based on the number of Catalog entities. Estimate total documents, TechDocs text length, bulk indexing frequency, concurrent queries, target latency, ranking/highlighting needs, and the Platform team's operational capacity.

## 9. End-to-End Search Setup

### 9.1. Frontend

~~~sh
yarn --cwd packages/app add @backstage/plugin-search @backstage/plugin-search-react
~~~

With the new frontend system, the Search page is automatically discovered once the packages are installed. If the app uses the old frontend system, register the route/page according to that version's guide.

### 9.2. Backend with PostgreSQL, Catalog, and TechDocs

~~~sh
yarn --cwd packages/backend add @backstage/plugin-search-backend @backstage/plugin-search-backend-module-pg @backstage/plugin-search-backend-module-catalog @backstage/plugin-search-backend-module-techdocs
~~~

~~~ts
const backend = createBackend();

// Other backend plugins

backend.add(import('@backstage/plugin-search-backend'));
backend.add(import('@backstage/plugin-search-backend-module-pg'));
backend.add(import('@backstage/plugin-search-backend-module-catalog'));
backend.add(import('@backstage/plugin-search-backend-module-techdocs'));

backend.start();
~~~

If using Elasticsearch/OpenSearch, replace the `pg` module with the `elasticsearch` module. Do not register two engines just because both packages are installed; select the engine according to your configuration and deployment architecture.

### 9.3. Backend with Elasticsearch/OpenSearch

~~~ts
const backend = createBackend();

backend.add(import('@backstage/plugin-search-backend'));
backend.add(import('@backstage/plugin-search-backend-module-elasticsearch'));
backend.add(import('@backstage/plugin-search-backend-module-catalog'));
backend.add(import('@backstage/plugin-search-backend-module-techdocs'));

backend.start();
~~~

Other backend modules of the application remain intact. After the backend starts, confirm that the Search API is operational and the Catalog/TechDocs collators are registered.

## 10. Extending Indexing: Transformers and Decorators

### 10.1. Entity Transformer

The Catalog collator can customize documents based on entities using `entityTransformer`. For example, adding a `team` field or normalizing display content:

~~~ts
const catalogEntityTransformer = (entity: Entity) => ({
  ...defaultCatalogCollatorEntityTransformer(entity),
  team: entity.spec?.owner,
  text: [
    entity.metadata.description,
    entity.spec?.type,
    entity.spec?.lifecycle,
  ]
    .filter(Boolean)
    .join(' '),
});
~~~

Then pass the transformer to `DefaultCatalogCollatorFactory`. You can customize the TechDocs collator using its corresponding transformer.

Note: `authorization` and `location` cannot be modified via `entityTransformer`; `location` has its own configuration mechanism using `locationTemplate`. Do not modify these two fields in a transformer to avoid breaking contracts or access behavior.

### 10.2. Decorators

A decorator adds metadata to documents provided by a collator. For example, adding owner or team from the Catalog to a TechDocs document, adding namespace/domain/system, source/environment/tag metadata, or fields for filtering/ranking.

Decorators are useful when the document source does not know the related metadata. For example, a TechDocs page can be enriched with the owner from its corresponding Component entity so users can filter by team.

### 10.3. Do Not Put All Metadata into Text

Only put useful content into the text index. Metadata should stay in separate fields if needed for filtering, display, or ranking. Avoid putting secrets, tokens, personal emails, or access-restricted content into the index merely to increase searchability.

## 11. Creating a Custom Collator for an Internal Source

Suppose DEVOPS_BACKSTAGE has an internal runbook system and wants developers to find these documents from Search. You can scaffold a custom collator module:

~~~sh
yarn new --select search-collator-module
~~~

Choose a module ID, such as `runbooks`. Backstage generates a package structured like:

~~~text
plugins/search-backend-module-runbooks/
├── package.json
└── src/
    ├── collator/
    │   ├── RunbooksCollatorFactory.ts
    │   └── RunbooksCollatorFactory.test.ts
    ├── module.ts
    └── index.ts
~~~

### 11.1. Collator Factory

Condensed example:

~~~ts
import { Readable } from 'node:stream';
import { Config } from '@backstage/config';
import { LoggerService } from '@backstage/backend-plugin-api';
import {
  DocumentCollatorFactory,
  IndexableDocument,
} from '@backstage/plugin-search-common';
import { RunbooksApiClient } from '../services/RunbooksApiClient';

type Runbook = {
  id: string;
  title: string;
  body: string;
  url: string;
  owner?: string;
};

type RunbooksApi = {
  listRunbooks(): AsyncIterable<Runbook>;
};

export class RunbooksCollatorFactory implements DocumentCollatorFactory {
  public readonly type = 'runbooks';

  static fromConfig(
    config: Config,
    options: { logger: LoggerService },
  ): RunbooksCollatorFactory {
    const api = new RunbooksApiClient({
      baseUrl: config.getString('runbooks.baseUrl'),
      logger: options.logger,
    });
    return new RunbooksCollatorFactory(api);
  }

  constructor(private readonly api: RunbooksApi) {}

  async getCollator(): Promise<Readable> {
    return Readable.from(this.execute());
  }

  private async *execute(): AsyncGenerator<IndexableDocument> {
    for await (const runbook of this.api.listRunbooks()) {
      yield {
        title: runbook.title,
        text: runbook.body,
        location: runbook.url,
        owner: runbook.owner,
      };
    }
  }
}
~~~

`RunbooksApiClient` is an internal client implemented by the Platform team. The client needs to handle authentication, timeouts, pagination, rate limits, and upstream errors. Use an async iterator/cursor to avoid loading all runbooks into memory.

### 11.2. Registering the Collator via a Backend Module

Example using the backend system:

~~~ts
import {
  coreServices,
  createBackendModule,
  readSchedulerServiceTaskScheduleDefinitionFromConfig,
} from '@backstage/backend-plugin-api';
import { searchIndexRegistryExtensionPoint } from '@backstage/plugin-search-backend-node/alpha';
import { RunbooksCollatorFactory } from './collator/RunbooksCollatorFactory';

const DEFAULT_SCHEDULE = {
  frequency: { minutes: 10 },
  timeout: { minutes: 15 },
  initialDelay: { seconds: 3 },
};

export const searchRunbooksModule = createBackendModule({
  pluginId: 'search',
  moduleId: 'runbooks-collator',
  register({ registerInit }) {
    registerInit({
      deps: {
        config: coreServices.rootConfig,
        logger: coreServices.logger,
        scheduler: coreServices.scheduler,
        indexRegistry: searchIndexRegistryExtensionPoint,
      },
      async init({ config, logger, scheduler, indexRegistry }) {
        const scheduleConfig = config
          .getOptionalConfig('search.collators.runbooks')
          ?.getOptionalConfig('schedule');
        const schedule = scheduleConfig
          ? readSchedulerServiceTaskScheduleDefinitionFromConfig(scheduleConfig)
          : DEFAULT_SCHEDULE;

        indexRegistry.addCollator({
          schedule: scheduler.createScheduledTaskRunner(schedule),
          factory: RunbooksCollatorFactory.fromConfig(config, { logger }),
        });
      },
    });
  },
});
~~~

`RunbooksCollatorFactory.fromConfig` is a factory implemented by the internal module to read the endpoint and create the API client. `searchIndexRegistryExtensionPoint` belongs to the alpha API; check the Backstage workspace package/version before upgrading.

Register the module in the backend entry point:

~~~ts
backend.add(import('@backstage/plugin-search-backend'));
backend.add(import('@internal/plugin-search-backend-module-runbooks'));
~~~

### 11.3. Configuring the Schedule for a Custom Collator

~~~yaml
search:
  collators:
    runbooks:
      schedule:
        initialDelay:
          seconds: 30
        frequency:
          minutes: 15
        timeout:
          minutes: 10
~~~

This schedule is just an example. Choose the frequency based on freshness SLAs, the number of runbooks, and source API limits. Do not set the timeout shorter than the time the collator needs to read the entire data source.

### 11.4. Testing a Custom Collator

Backstage provides `TestPipeline` to run the collator and verify document output:

~~~ts
import { TestPipeline } from '@backstage/plugin-search-backend-node';

const collator = await factory.getCollator();
const { error, documents } = await TestPipeline.fromCollator(collator).execute();

expect(error).toBeUndefined();
expect(documents).toContainEqual(
  expect.objectContaining({
    title: 'Payments API Production Runbook',
    location: 'https://runbooks.example.com/payments/production',
  }),
);
~~~

Also test empty sources, multiple pages/cursors, records missing title or URL, 401/403/429/5xx errors, timeouts/retries, duplicate documents, broken links, and metadata fields containing sensitive data.

## 12. Customizing Result Presentation

If a custom collator only returns the basic document contract, Search can use the default result renderer. When a custom UI is needed for runbooks, you can create a frontend module and `SearchResultListItemBlueprint`.

Registration skeleton example:

~~~tsx
import { createFrontendModule } from '@backstage/frontend-plugin-api';
import { SearchResultListItemBlueprint } from '@backstage/plugin-search-react/alpha';

const runbookResultListItem = SearchResultListItemBlueprint.make({
  name: 'runbooks',
  params: {
    predicate: result => result.type === 'runbooks',
    component: async () => {
      const { RunbookSearchResultListItem } = await import(
        './components/RunbookSearchResultListItem'
      );
      return RunbookSearchResultListItem;
    },
  },
});

export const searchRunbooksFrontendModule = createFrontendModule({
  pluginId: 'search',
  extensions: [runbookResultListItem],
});
~~~

`predicate` needs to match the document `type` from the collator. The result component can display owner, environment, or runbook type, but the link to open the document must come from the `location` validated by the collator.

Custom filters can be created using `SearchFilterBlueprint` or `SearchFilterResultTypeBlueprint`. These blueprints are currently in the alpha API; verify version and compatibility before using them.

## 13. Elasticsearch/OpenSearch: Indexing, Batching, and Retention

When using Elasticsearch/OpenSearch, monitor batch indexing and index storage size.

### 13.1. Batch Size

The Elasticsearch engine has a default batch size of 1000 documents. If the cluster has limited resources, bulk indexing may encounter `429 Too Many Requests` errors due to thread pool or processing capacity limits.

You can reduce the batch size:

~~~yaml
search:
  elasticsearch:
    batchSize: 100
~~~

Reducing the batch size eases pressure per request but can increase the number of requests and total indexing duration. Tune based on logs, CPU, memory, queues, and actual latency.

### 13.2. Index Prefix

You can set a prefix to distinguish indexes per environment:

~~~yaml
search:
  elasticsearch:
    indexPrefix: backstage-prod-
~~~

For example, the Catalog index will take the form prefix + document type + date. Use different prefixes for development, staging, and production if environments share a cluster.

### 13.3. Index Rotation and Retention

The Elasticsearch indexer creates a new index for each indexing run per document type and then switches the alias to the new index. The previous index is retained for one additional run so in-flight queries have time to complete; after the next successful indexing run, the old index is deleted.

Therefore, the cluster needs capacity for the current index, the retained previous index, and potentially a temporary third index while a new indexing run is underway. When sizing, do not calculate storage for only a single index; reserve capacity for shards, replicas, segment merges, and document growth.

### 13.4. Query Tuning

Elasticsearch queries can tune fuzziness and prefix length:

~~~yaml
search:
  elasticsearch:
    queryOptions:
      fuzziness: AUTO
      prefixLength: 2
~~~

Fuzziness enables approximate word matching; prefix length requires a certain number of leading characters to match exactly. Increasing fuzziness can improve search when users make typos, but it also increases irrelevant results. Test real queries and evaluate ranking quality before making changes.

## 14. Security and Access Control

Search increases data discoverability, so indexed content must be chosen carefully:

- Do not index tokens, passwords, private keys, or credentials.
- Do not put restricted content into a shared index without a proper authorization model.
- Ensure collators only read sources that the backend identity is permitted to access.
- Restrict endpoints and credentials of custom collators.
- Do not let the frontend construct arbitrary links or queries to access internal resources.
- Keep `location` pointing to a valid URL/path, without embedding tokens in query strings.
- Review data added by transformers/decorators before indexing.
- Do not treat hiding result items or filters in the frontend as an authorization mechanism.

If a data source has user- or group-level permissions, design how permissions are represented and enforced at the backend/query layer or at the target source. A shared index does not automatically guarantee that each person only finds content they are permitted to read.

Search engine credentials must also be managed separately: use a secret manager/environment injection, an identity with the required permissions for indexing/querying, TLS when connecting to the search cluster, and monitor credential rotation along with authentication errors.

## 15. Observing and Operating Search

Monitor each part of Search rather than only checking whether the `/search` page loads.

| Metric | Meaning | Signs Requiring Investigation |
| --- | --- | --- |
| Collator run duration | Collection time per source | Sudden spikes or exceeding timeout |
| Collator success/failure | Data source stability | API, credential, or schema errors |
| Documents indexed | Document count by type | Abnormal drop or zero |
| Indexing lag | Delay from source update to index | Users seeing stale content |
| Query latency | Time to return results | Overloaded engine or poor queries |
| Query error rate | Search API/engine errors | Authentication, timeout, translator |
| Bulk rejection | Bulk indexing errors | Elasticsearch/OpenSearch returning 429 |
| Index size/shards | Storage size and sharding | Storage growth or insufficient shard capacity |
| Empty-result rate | Ratio of queries with no results | Wrong mapping, overly strict filters, or missing collator |

Log by collator type, task run, document type, and source errors. Avoid logging full document content if it may contain internal data.

### Reference Freshness SLOs

- Catalog entities: target reflecting changes within a few scheduler cycles.
- TechDocs: freshness depends on both the TechDocs publish pipeline and the TechDocs collator.
- Critical runbooks: choose a shorter schedule than infrequently changing sources if fast lookup is needed.
- Large wikis/knowledge bases: use cursor pagination and a schedule aligned with API limits.

These are organization-determined SLOs. Backstage does not guarantee a fixed instant update time for every collator.

## 16. Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Search page not visible | Frontend plugin not installed or feature discovery missed extension | Check packages and frontend system |
| Search page opens with no results | Backend/engine not registered or index not created | Check backend modules and indexer logs |
| Catalog entity not appearing | Catalog collator hasn't run, filter excludes entity, or indexing error | Check schedule, filters, and task logs |
| TechDocs page not found | TechDocs collator hasn't run or site not published | Check TechDocs storage and collator |
| New content not appearing yet | Next indexing cycle hasn't arrived or collator failed | Check the last successful run |
| Custom document not appearing | Custom collator not registered or execute does not yield documents | Check module, factory, and TestPipeline |
| Clicking result returns 404 | Incorrect location or resource moved | Fix location mapping and reindex |
| Search query returns 500 | Backend API, translator, or engine error | Check Search backend and engine logs |
| PostgreSQL engine fails to start | PostgreSQL too old or database config invalid | Check minimum version 12 and connection |
| Elasticsearch returns 401/403 | Invalid credentials/roles | Check auth, TLS, and index/query permissions |
| Elasticsearch bulk returns 429 | Batch size too large or cluster overloaded | Reduce batch size, check thread pool and resources |
| Search results missing metadata | Transformer/decorator did not add fields | Inspect document before indexing |
| Wrong search result renderer | Predicate does not match document type | Align type between collator and frontend blueprint |
| Lunr inconsistent across replicas | In-memory engine/scheduler unsuitable for topology | Use a production engine and consistent indexing schedule |
| Search still shows deleted content | Index hasn't re-run or source still returns old records | Check collator, indexing schedule, and index rotation |

### Diagnostic Procedure

1. Confirm the Search frontend is working.
2. Call the Search API and inspect returned errors.
3. Check the backend Search plugin and engine module.
4. Check that the corresponding collator is registered.
5. Check the most recent indexing run and number of documents created.
6. Verify documents have valid title, text, and location.
7. Check engine index, alias, batch, and query logs.
8. Check frontend filters, result types, and locations.

Do not resolve missing result errors by deleting the entire index before identifying which collator failed to produce documents. If only one result type is failing, isolate the exact collator/type.

## 17. Hands-On Exercise

**Scenario:** DEVOPS_BACKSTAGE has 250 Components, thousands of TechDocs pages, and an internal Runbook system. Developers want to search services, APIs, documentation, and runbooks from a single Search page. The portal currently uses Lunr in local development.

**Requirements:**

1. Diagram the Search frontend, backend, query translator, and engine architecture.
2. Separately describe the query flow and the indexing flow.
3. Choose PostgreSQL or Elasticsearch/OpenSearch for production and explain the trade-offs.
4. Install the Search frontend and backend modules.
5. Register the Catalog and TechDocs collators.
6. Configure appropriate indexing schedules and Catalog filters.
7. Create a custom collator for the Runbook API with cursor pagination.
8. Enrich documents with owner and service metadata.
9. Create a custom result list item for the Runbook type.
10. Write TestPipeline tests for valid data, empty sources, and API errors.
11. Verify credentials, URLs, sensitive data, and access control.
12. Build a dashboard to track indexing lag, query latency, and collator failures.

**Completion Criteria:** A single query can return Catalog, TechDocs, and Runbook results; each result opens the correct resource; collators run on schedule; documents are normalized; the production engine is appropriate; no secrets or restricted content are indexed.

## 18. Pre-Production Checklist

- [ ] Search frontend and Search backend are installed at matching versions.
- [ ] Production search engine is chosen intentionally; default Lunr is not used in production.
- [ ] Engine module and collator modules are registered.
- [ ] Catalog/TechDocs collators have appropriate schedules and filters.
- [ ] Custom collators adhere to the IndexableDocument contract.
- [ ] Documents have valid title, text, and location.
- [ ] `location` leads to existing resources and contains no credentials.
- [ ] Large data sources use cursor pagination.
- [ ] API clients include timeout, retry, and rate-limit handling.
- [ ] Transformers/decorators only add necessary metadata.
- [ ] No secrets or out-of-policy restricted content are indexed.
- [ ] Query result types match result list item predicates.
- [ ] Engine has TLS, credentials, and least-privilege permissions.
- [ ] Monitoring covers collators, indexing lag, query latency, and engine health.
- [ ] Custom collators are tested with TestPipeline.
- [ ] A reindex and recovery plan exists for indexing failures.

## 19. Key Takeaways

Backstage Search is an extensible search platform, not a single search engine. The **frontend** receives queries and displays results; the **backend** orchestrates queries and indexing; **collators** fetch documents from Catalog, TechDocs, or other sources; **decorators** enrich metadata; and the **indexer** writes data to the **search engine**. Lunr suits local development, PostgreSQL leverages an existing database, and Elasticsearch/OpenSearch suits dedicated search clusters and deep tuning needs. The current indexing architecture relies on schedules and bulk updates, so DEVOPS_BACKSTAGE must design freshness, pagination, security, and monitoring per data source.

## References

- [Backstage — Search Overview](https://backstage.io/docs/features/search/)
- [Backstage — Search Architecture](https://backstage.io/docs/features/search/architecture/)
- [Backstage — Getting Started with Search](https://backstage.io/docs/features/search/getting-started/)
- [Backstage — Search Engines](https://backstage.io/docs/features/search/search-engines/)
- [Backstage — Collators](https://backstage.io/docs/features/search/collators/)
- [Backstage — Writing Custom Collators](https://backstage.io/docs/features/search/custom-collators/)
- [Backstage — Search How-To Guides](https://backstage.io/docs/features/search/how-to-guides/)
- [Backstage — Search Backend Node API](https://backstage.io/api/stable/modules/_backstage_plugin-search-backend-node.html)
