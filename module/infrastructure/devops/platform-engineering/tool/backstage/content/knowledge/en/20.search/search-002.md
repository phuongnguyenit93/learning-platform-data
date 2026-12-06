# Roles of Document, Collator, Index, and Search Results

## Learning Objectives

After this lesson, you will be able to:

- Explain how Backstage Search turns content from multiple sources into searchable data.
- Distinguish between document, collator, decorator, indexer, index, and search engine.
- Describe the index creation flow and query flow from frontend to search engine.
- Explain the roles of document type, query translator, and scheduler.
- Identify the default collators for Software Catalog and TechDocs.
- Choose Lunr, PostgreSQL, or Elasticsearch/OpenSearch according to the deployment environment.
- Build a collator for a custom data source and verify search results in the DEVOPS_BACKSTAGE portal.

## 1. What Problem Does Backstage Search Solve?

A developer portal holds many kinds of information: Components in the Software Catalog, API contracts, TechDocs documentation, operational runbooks, onboarding guides, technical articles, and data from internal plugins. If each plugin builds its own search box, users must know where content lives before searching.

Backstage Search provides a shared search layer so plugins can contribute their content into a unified experience. Search is not a specific search engine. It provides a common contract between Backstage and the storage/query engine, while allowing plugins to contribute data via collators.

For example, in DEVOPS_BACKSTAGE:

- Catalog brings Components, APIs, Systems, and Resources into search.
- TechDocs brings built guide pages and runbooks into search.
- An internal plugin can bring environment provisioning workflows or technical articles into search.

A user enters a keyword on the Search page. The system returns results that may come from multiple sources, with each result having a title, description snippet, and location to open the original content.

```mermaid
flowchart TD
    A[Content source] --> B[Collator]
    B --> C[Document stream]
    C --> D[Optional decorator]
    D --> E[Indexer]
    E --> F[Index by document type]
    F --> G[Search engine]
    H[User enters query] --> I[Search frontend]
    I --> J[Search backend]
    J --> K[Query translator]
    K --> G
    G --> L[Search results]
    L --> M[Result item matching each type]
```

## 2. Document: The Searchable Unit of Content

### 2.1. What Does a Document Represent?

In Backstage Search, a document is a standardized representation of a searchable content item. A document can represent:

- An entity in the Software Catalog.
- A Markdown page built by TechDocs.
- An article in a knowledge base.
- A runbook or deployment guide.
- A question and answer from a support system.

A document does not have to be a physical file. It is a record produced by a collator for the search engine to index.

### 2.2. Minimum Fields

A document has at least three fields:

| Field | Meaning | Example |
| --- | --- | --- |
| `title` | Result title displayed to the user. | `Deploy Orders API` |
| `text` | Text content used for searching and generating the result snippet. | `Steps to deploy Orders API to Kubernetes...` |
| `location` | Path or URL to open the original content. | `/docs/default/component/orders-service/deploy` |

A document may contain additional fields depending on the data source, such as `owner`, `tags`, `entityRef`, `author`, or `updatedAt`. These extra fields help filter, display, or enrich results; they do not replace the three base fields.

Example of a runbook document:

```ts
const document = {
  title: 'Deploy Orders API',
  text: 'Guide to deploying Orders API to Kubernetes...',
  location: '/runbooks/orders-api/deploy',
  owner: 'group:default/team-orders',
  tags: ['kubernetes', 'deployment', 'orders'],
};
```

### 2.3. What Makes a Good Document?

A good document needs to meet three requirements:

1. **Meaningful title:** users can recognize the content just from the title.
2. **Text with sufficient context:** contains key terminology, descriptions, and important content users might search for.
3. **Valid location:** clicking the result opens the corresponding source page.

Avoid putting all raw data or large payloads into text. Extract content useful for search, strip unnecessary markup, and keep data size reasonable. Do not put tokens, passwords, private keys, or sensitive information into documents.

### 2.4. One Source Item Can Produce Multiple Documents

A TechDocs repository can contain dozens of Markdown pages. The TechDocs collator creates a document for each page so users can find the exact content, rather than creating a single result representing the entire repository.

Similarly, a knowledge base with multiple articles should produce one document per article. This granularity helps:

- Find the exact page or article.
- Open results directly at the relevant content.
- Generate snippets closely matching the query.
- Categorize or filter results by item.

Document boundaries should correspond to the unit users want to open and read independently.

## 3. Collator: Collecting and Normalizing Documents

### 3.1. What Is a Collator Responsible For?

A collator is the component that determines **which sources can be searched** and converts data from those sources into documents in a structure Search understands.

A collator typically performs these tasks:

1. Connects to a data source such as the Catalog API, TechDocs storage, or an internal REST API.
2. Reads the records or pages to be indexed.
3. Normalizes data into documents.
4. Emits each document via a readable stream for the Search backend to process.

One collator is usually responsible for one type of content. For example:

| Collator | Data Source | Documents Produced |
| --- | --- | --- |
| Catalog collator | Software Catalog | Components, APIs, Systems, Resources, and other entities. |
| TechDocs collator | TechDocs | Built documentation pages. |
| Runbooks collator | Internal runbook management API | Each runbook or runbook page. |
| FAQ collator | Knowledge base | Each question or answer article. |

### 3.2. Document Type of a Collator

A collator factory declares a `type` property to identify the type of document it produces. For example:

```ts
export class RunbooksCollatorFactory implements DocumentCollatorFactory {
  public readonly type = 'platform-runbooks';

  // Factory implementation...
}
```

The type value is used to distinguish document groups/indexes. The frontend can rely on `result.type` to select the corresponding display component. Therefore, the collator's type and the result item's predicate must be consistent.

Do not confuse document type with content format. For example, `platform-runbooks` is a content type in Search; it does not mean runbook files must be in Markdown or YAML format.

### 3.3. Collator Factory and Document Stream

In the Search API, a collator factory implements `DocumentCollatorFactory`. The factory provides a `getCollator()` method that returns a readable stream. Each element of the stream is an `IndexableDocument`.

The `execute()` method is typically written as an async generator to fetch data and `yield` each document. This approach suits sources with many records because it avoids holding the entire dataset in memory at once.

Condensed example:

```ts
import { Readable } from 'node:stream';
import {
  type DocumentCollatorFactory,
  type IndexableDocument,
} from '@backstage/plugin-search-common';

export class RunbooksCollatorFactory implements DocumentCollatorFactory {
  public readonly type = 'platform-runbooks';

  async getCollator(): Promise<Readable> {
    return Readable.from(this.execute());
  }

  private async *execute(): AsyncGenerator<IndexableDocument> {
    const runbooks = await loadRunbooks();

    for (const runbook of runbooks) {
      yield {
        title: runbook.title,
        text: runbook.summary + ' ' + runbook.body,
        location: '/runbooks/' + runbook.id,
        owner: runbook.owner,
      };
    }
  }
}
```

This is the core of the factory; the `loadRunbooks()` function represents the client fetching the actual data source. In a real application, you must handle timeouts, HTTP errors, pagination, and authentication with the source system.

### 3.4. Pagination When a Source Has Large Datasets

Do not load hundreds of thousands of records into an array before creating documents. Use a cursor or page token from the source API:

```ts
private async *execute(): AsyncGenerator<IndexableDocument> {
  let cursor: string | undefined;

  do {
    const page = await fetchRunbookPage(cursor);

    for (const item of page.items) {
      yield {
        title: item.title,
        text: item.summary + ' ' + item.body,
        location: '/runbooks/' + item.id,
      };
    }

    cursor = page.nextCursor;
  } while (cursor);
}
```

If the source lacks a cursor, offset/page numbers can be used, but you must handle data changing between page fetches to avoid missing or duplicating documents.

## 4. Index and Indexer: Where Documents Are Organized and Written

### 4.1. What Is an Index?

An index is a collection of documents organized for fast querying. The search engine builds data structures suited to searching, such as inverted indexes, token maps, postings, or engine-specific structures.

In Backstage Search, documents are typically grouped by the collator's type. For example:

| Document type | Index Contents |
| --- | --- |
| `software-catalog` | Software Catalog entities. |
| `techdocs` | TechDocs pages. |
| `platform-runbooks` | Runbooks provided by an internal collator. |

An index is not a verbatim copy of the source database. It is a query-ready representation, rebuilt on a schedule or by the engine's indexer mechanism.

### 4.2. What Does the Indexer Do?

The indexer is the process that receives normalized documents and writes them to the search engine. In Backstage, this is not a component developers normally implement themselves. The Search backend orchestrates the data flow from collator, through decorators if any, to the indexer writing to the engine.

Indexing workflow:

1. The scheduler triggers a collator run.
2. The collator reads the source and emits documents.
3. Decorators can transform or enrich metadata.
4. The indexer sends documents in batches to the search engine.
5. The search engine updates the index corresponding to the document type.

### 4.3. Indexing by Type Separates Data Sources

Separating indexes by document type helps Search:

- Manage rebuild schedules independently per source.
- Apply custom presentation per result type.
- Filter results by document type.
- Optimize queries or engine configuration per data group.

Do not create a new type for each team if the documents share the same semantics and presentation. For example, if all internal runbooks share a common structure, use a single `platform-runbooks` type and put team/owner into metadata.

### 4.4. Document Identity and Avoiding Overwrites

Each document should have a stable `location` pointing to the exact source content. With Elasticsearch, the indexer can generate document IDs automatically by default; the `batchKeyField` configuration lets you choose a field as a stable ID when needed. That value must be unique across the index's document set; otherwise, another document may be overwritten.

Do not use title as an identifier because titles can change or collide. Use an immutable ID from the source system or a controlled unique key.

## 5. Decorator: Enriching Documents Before Indexing

### 5.1. When Is a Decorator Needed?

A collator knows about its data source, but it does not always have full context. For example:

- The TechDocs collator knows the documentation page and source entity, but needs owner information from the Catalog.
- A runbook collator knows content and path, but needs the owning system or team added.
- An article source has author data, but the portal wants to add tags by product domain.

A decorator is a transform stream placed between the collator and the indexer. It can:

- Add metadata fields.
- Modify or normalize existing fields.
- Remove unnecessary fields.
- Filter out documents not permitted to be indexed.
- In some cases, append related documents.

### 5.2. Difference Between Collator and Decorator

| Component | Primary Responsibility | Question It Answers |
| --- | --- | --- |
| Collator | Reads source and creates documents. | What content needs to be searched? |
| Decorator | Transforms/enriches created documents. | What context should be added before indexing? |
| Indexer | Writes processed documents to the engine. | How should the index be stored and updated? |

If a data source can already provide complete title, text, location, and owner, there is no need to create a decorator merely to pass data through another layer. Decorators are suited when metadata comes from a different source or needs to be applied across multiple collators.

## 6. Search Engine: Where Queries Execute

### 6.1. The Search Plugin Is Not a Search Engine

Backstage Search separates the API and indexing workflow from a specific engine. The Search backend communicates with a Search Engine via an abstraction. As a result, an application can change engines without rewriting all collators and the frontend.

Engines supported in current Backstage documentation:

| Engine | Characteristics | Suitable Environment |
| --- | --- | --- |
| Lunr | In-memory engine, simple config, built into the Search backend. | Local development or experimentation. |
| PostgreSQL | Uses Backstage's existing PostgreSQL database, no extra search cluster to operate. | Medium portals wanting to minimize infrastructure components. |
| Elasticsearch | Dedicated search engine, supporting large-scale indexing/querying and advanced configuration. | Systems needing specialized search capabilities and cluster operations. |
| OpenSearch | Engine compatible with Backstage's Elasticsearch module. | Systems already operating OpenSearch or needing a separate search service. |

Lunr is suitable for local development, though Backstage documentation recommends against using it in production. PostgreSQL Search requires PostgreSQL 12 or higher. Current Search Engines documentation lists Elasticsearch 8.19+ and OpenSearch 1.x/2.x; verify compatibility when upgrading.

### 6.2. Choosing an Engine by Need

When choosing an engine for DEVOPS_BACKSTAGE, consider:

- Document volume and data growth rate.
- Collator index rebuild frequency.
- CPU, RAM, storage, and connection pool resources.
- Operational, backup, monitoring, and upgrade capabilities.
- Concurrent query load capacity.
- Fuzzy search, highlighting, and query tuning needs.

If the portal only has Catalog and a few thousand TechDocs pages, PostgreSQL can be a simple choice if the existing database handles the load. If there are many sources, hundreds of thousands of documents, or deep search tuning requirements, consider Elasticsearch/OpenSearch and load test before deployment.

### 6.3. Configuring Lunr for Local Development

Lunr is built into the search backend:

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-search-backend'));

backend.start();
```

With this configuration, Backstage can run Search without installing a separate engine. Use this configuration for local development and testing document flows; select an appropriate engine before production deployment.

### 6.4. Configuring PostgreSQL

If Backstage already uses PostgreSQL and you want to use this database for Search:

```bash
yarn --cwd packages/backend add @backstage/plugin-search-backend @backstage/plugin-search-backend-module-pg
```

Register the plugin/module:

```ts
const backend = createBackend();

backend.add(import('@backstage/plugin-search-backend'));
backend.add(import('@backstage/plugin-search-backend-module-pg'));

backend.start();
```

The PostgreSQL module uses Backstage's database manager. If PostgreSQL is not configured for the backend, Search may fall back to in-memory Lunr under default settings.

### 6.5. Configuring Elasticsearch/OpenSearch

Install the module:

```bash
yarn --cwd packages/backend add @backstage/plugin-search-backend @backstage/plugin-search-backend-module-elasticsearch
```

Register:

```ts
const backend = createBackend();

backend.add(import('@backstage/plugin-search-backend'));
backend.add(import('@backstage/plugin-search-backend-module-elasticsearch'));

backend.start();
```

OpenSearch configuration example:

```yaml
search:
  elasticsearch:
    provider: opensearch
    node: http://localhost:9200
    auth:
      username: opensearch
      password: ${OPENSEARCH_PASSWORD}
```

This example uses an environment variable to keep credentials out of the config file. Do not commit real passwords or API keys to the repository.

## 7. Query Translator: Converting Generic Queries to Engine Queries

### 7.1. Why Is a Query Translator Needed?

Users enter queries in an engine-agnostic way: keywords, filters, and desired document types. However, Lunr, PostgreSQL, Elasticsearch, and OpenSearch have different query syntaxes and capabilities.

The query translator converts an abstract search query into a concrete query understood by the active engine. It frees the frontend and plugins from knowing Elasticsearch DSL details or how Lunr tokenizes content.

Conceptual query example:

```yaml
term: deployment
filters:
  type: platform-runbooks
  owner: group:default/team-platform
```

The translator and search engine interpret these conditions according to the engine's capabilities. Built-in Backstage engines include basic translators; organizations can customize translators if tuning is needed for scoring, fuzziness, or filter application.

### 7.2. Query Translators Do Not Create Documents

Distinguish clearly:

- The Collator decides what content enters the index.
- The Decorator enriches or filters documents before indexing.
- The Query translator converts user queries into the engine's language.
- The Search engine executes queries against the index.

If a document is missing content, fix the source or collator. If documents have complete content but result ranking is suboptimal, inspect the query translator, engine configuration, field mapping, and how users filter.

## 8. Scheduler and Index Build Cadence

### 8.1. Search Uses Scheduled Bulk Indexing

Backstage Search focuses on rebuilding indexes on a schedule. Each collator can have its own run schedule because data sources change at different frequencies.

For example:

- Catalog metadata changes relatively frequently.
- TechDocs may change after each CI build.
- Internal runbooks may be updated less frequently.

Catalog and TechDocs collators are configured by default to run every 10 minutes in current documentation. Scaffolded custom collators also default to 10 minutes unless overridden.

### 8.2. Configuring Schedules per Collator

Example adjusting Catalog and TechDocs schedules:

```yaml
search:
  collators:
    catalog:
      schedule:
        initialDelay: { seconds: 90 }
        frequency: { minutes: 10 }
        timeout: { minutes: 3 }
    techdocs:
      schedule:
        initialDelay: { seconds: 90 }
        frequency: { minutes: 30 }
        timeout: { minutes: 15 }
```

Fields:

- `initialDelay`: wait time before the first run.
- `frequency`: interval between runs.
- `timeout`: time limit for a single run.

Actual schedules should be based on how long the collator takes to finish and the freshness users require. Do not set the timeout lower than the normal rebuild duration.

### 8.3. Why Is There a Delay Between Source and Results?

Suppose a TechDocs page is published at 10:02, while the collator runs at 10:10. The page may only appear in Search after that successful rebuild. This is indexing schedule lag.

The current architecture does not aim for event-driven index management or direct incremental updates. Source changes are typically reflected when the next collator run completes. Therefore, clearly communicate expected synchronization latency to portal users.

### 8.4. Multiple Backend Instances and the Scheduler

When deploying multiple backend instances, configure a scheduler with distributed coordination to avoid multiple nodes running the same rebuild unnecessarily. With in-memory Lunr, each process has its own in-memory index; this can lead to inconsistent results across instances. Lunr is also not a recommended production choice.

With shared engines like PostgreSQL or Elasticsearch/OpenSearch, the index is stored centrally, though you still need proper scheduler and backend worker configuration to avoid duplicate indexing load.

## 9. Search Result: Documents After Being Queried

### 9.1. How Are Search Results Produced?

Once the index contains documents, the user enters keywords in the frontend. The Search context manages the term, filters, document types, results, and pagination. The Search API sends the query to the backend; the backend passes the query through the translator and calls the engine.

The engine finds matching documents and returns results. The Search frontend renders the list by result type, optionally with text snippets, rank, or highlights depending on the engine and configuration.

```mermaid
sequenceDiagram
    participant U as User
    participant F as Search Frontend
    participant B as Search Backend
    participant T as Query Translator
    participant E as Search Engine
    U->>F: Enter keywords and select filters
    F->>B: Search query
    B->>T: Abstract query
    T->>E: Engine-specific query
    E-->>B: Matched documents
    B-->>F: Search results
    F-->>U: Result list by type
    U->>F: Open a result
    F-->>U: Navigate to location
```

### 9.2. What Users See

A result item typically displays:

- Title: clickable content name to open it.
- Text: description or snippet.
- Icon: icon representing the content type.
- Additional metadata: owner, tags, document type, or source if supported by a custom component.

The `location` field determines where the link leads. If the location is wrong or no longer exists, the document can still be found, but the user cannot open the content.

### 9.3. Result Type Determines Presentation

The Search page can use different result items per document type. The Catalog plugin provides a dedicated result item for Catalog; the TechDocs plugin provides a dedicated result item for TechDocs. These extensions are automatically discovered when the respective plugins are installed.

For custom collators, results can use the default list item. If you want to show additional owner, tags, or runbook status, you can create a custom result list item and register a predicate matching `result.type`.

Example:

```ts
const runbookResultItem = SearchResultListItemBlueprint.make({
  name: 'platform-runbooks',
  params: {
    predicate: result => result.type === 'platform-runbooks',
    component: async () => {
      const { RunbookSearchResultListItem } = await import(
        './components/RunbookSearchResultListItem'
      );
      return RunbookSearchResultListItem;
    },
  },
});
```

The predicate condition must match the collator factory's type exactly. If the types differ, the custom component will not be selected and the frontend may render using the default result item.

## 10. Backstage's Built-In Collators

### 10.1. Catalog Collator

The Catalog collator brings entities from the Software Catalog into Search. As a result, developers can find Components, APIs, Systems, Groups, and other entities directly from the Search page.

The Catalog collator supports filter configuration. For example, indexing only OpenAPI APIs and production Components:

```yaml
search:
  collators:
    catalog:
      filter:
        - kind: ['API']
          spec.type: openapi
        - kind: ['Component']
          spec.lifecycle: production
```

Filter groups in a list are combined with OR between groups; conditions within the same group are combined with AND. Thus, the example above selects APIs with type openapi or Components with lifecycle production.

### 10.2. TechDocs Collator

The TechDocs collator brings TechDocs pages recognized by the Catalog into Search. By default, the collator filters entities having the `backstage.io/techdocs-ref` annotation.

This means only a Component with a TechDocs source annotation is considered for documentation indexing. If a TechDocs page does not appear in Search, check:

- Has the entity been ingested into the Catalog?
- Does the `backstage.io/techdocs-ref` annotation exist and is it valid?
- Has the TechDocs site been built/published?
- Has the TechDocs collator run successfully?

### 10.3. Installing Default Collators

In the new backend, you can register the Search backend and the two Catalog/TechDocs modules:

```ts
const backend = createBackend();

backend.add(import('@backstage/plugin-search-backend'));
backend.add(import('@backstage/plugin-search-backend-module-catalog'));
backend.add(import('@backstage/plugin-search-backend-module-techdocs'));

backend.start();
```

Check your existing application structure before adding modules because some scaffolds already include these modules. Avoid registering the same module twice.

## 11. Setting Up the Search Frontend

### 11.1. Adding the Search Plugin

In the New Frontend System, install:

```bash
yarn --cwd packages/app add @backstage/plugin-search @backstage/plugin-search-react
```

Once installed and recognized by app feature discovery, Search provides:

- The search page at `/search`.
- The Search navigation item in the sidebar.
- A Search modal openable from the sidebar.
- Search result list item extensions from installed plugins.

### 11.2. Configuring the Search Page

Example disabling search result tracking:

```yaml
app:
  extensions:
    - page:search:
        config:
          noTrack: true
```

The Search page can be customized via frontend extensions, result list items, filters, and result type filters. The exact UI depends on portal needs; the Search plugin manages state and query logic, while the app can decide how to arrange and present components.

## 12. Building a Custom Collator for DEVOPS_BACKSTAGE

Suppose the Platform Engineering team has an internal API providing a list of runbooks. Each runbook has an ID, title, summary, body, and owner. The goal is to bring runbooks into Search so developers can find operational guides.

### 12.1. Generating the Backend Module

At the Backstage root directory, run:

```bash
yarn new --select search-collator-module
```

Choose a module ID, such as `platform-runbooks`. The CLI creates a package similar to:

```text
plugins/
└── search-backend-module-platform-runbooks/
    └── src/
        ├── collator/
        │   ├── PlatformRunbooksCollatorFactory.ts
        │   └── PlatformRunbooksCollatorFactory.test.ts
        ├── index.ts
        └── module.ts
```

The CLI may automatically add the module to the backend entry point. Inspect the generated files and keep imports/APIs aligned with the project's Backstage version.

### 12.2. Configuring the Data Source

In `app-config.yaml`:

```yaml
platformRunbooks:
  baseUrl: https://platform-api.acme.example.com

search:
  collators:
    platformRunbooks:
      schedule:
        initialDelay: { seconds: 30 }
        frequency: { minutes: 30 }
        timeout: { minutes: 5 }
```

In a real application, the source URL and credentials must be configured per environment. Do not put real tokens into committed configuration files.

### 12.3. Writing the Collator Factory

Core example:

```ts
import { type LoggerService } from '@backstage/backend-plugin-api';
import { type Config } from '@backstage/config';
import {
  type DocumentCollatorFactory,
  type IndexableDocument,
} from '@backstage/plugin-search-common';
import { Readable } from 'node:stream';

type Runbook = {
  id: string;
  title: string;
  summary: string;
  body: string;
  owner: string;
};

export class PlatformRunbooksCollatorFactory
  implements DocumentCollatorFactory
{
  public readonly type = 'platform-runbooks';

  private constructor(
    private readonly baseUrl: string,
    private readonly logger: LoggerService,
  ) {}

  static fromConfig(
    config: Config,
    options: { logger: LoggerService },
  ) {
    return new PlatformRunbooksCollatorFactory(
      config.getString('platformRunbooks.baseUrl'),
      options.logger,
    );
  }

  async getCollator(): Promise<Readable> {
    return Readable.from(this.execute());
  }

  private async *execute(): AsyncGenerator<IndexableDocument> {
    this.logger.info('Indexing platform runbooks');

    const response = await fetch(this.baseUrl + '/runbooks');
    if (!response.ok) {
      throw new Error('Unable to fetch platform runbooks');
    }

    const runbooks = (await response.json()) as Runbook[];

    for (const runbook of runbooks) {
      yield {
        title: runbook.title,
        text: runbook.summary + ' ' + runbook.body,
        location: '/runbooks/' + runbook.id,
        owner: runbook.owner,
      };
    }
  }
}
```

In production, add timeouts, API authentication, pagination, error handling, and removal of sensitive data. If the API returns many runbooks, use an async generator and cursor to avoid loading all content at once.

### 12.4. Registering the Collator in the Backend Module

The backend module connects the factory to the Search index registry:

```ts
import {
  coreServices,
  createBackendModule,
  readSchedulerServiceTaskScheduleDefinitionFromConfig,
} from '@backstage/backend-plugin-api';
import { searchIndexRegistryExtensionPoint } from '@backstage/plugin-search-backend-node/alpha';
import { PlatformRunbooksCollatorFactory } from './collator/PlatformRunbooksCollatorFactory';

const DEFAULT_SCHEDULE = {
  frequency: { minutes: 10 },
  timeout: { minutes: 15 },
  initialDelay: { seconds: 3 },
};

export const searchModulePlatformRunbooks = createBackendModule({
  pluginId: 'search',
  moduleId: 'platform-runbooks-collator',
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
          .getOptionalConfig('search.collators.platformRunbooks')
          ?.getOptionalConfig('schedule');

        const schedule = scheduleConfig
          ? readSchedulerServiceTaskScheduleDefinitionFromConfig(
              scheduleConfig,
            )
          : DEFAULT_SCHEDULE;

        indexRegistry.addCollator({
          schedule: scheduler.createScheduledTaskRunner(schedule),
          factory: PlatformRunbooksCollatorFactory.fromConfig(config, {
            logger,
          }),
        });
      },
    });
  },
});
```

This example uses the extension point as illustrated in current custom collator documentation. Export paths may vary by package version; if TypeScript cannot find the export, verify the exact release of `@backstage/plugin-search-backend-node`.

### 12.5. Testing the Collator

Backstage provides `TestPipeline` from `@backstage/plugin-search-backend-node` to verify the output stream:

```ts
const collator = await factory.getCollator();
const { error, documents } = await TestPipeline.fromCollator(
  collator,
).execute();

expect(error).toBeUndefined();
expect(documents).toHaveLength(1);
expect(documents[0]).toMatchObject({
  title: 'Deploy Orders API',
  location: '/runbooks/orders-api',
});
```

Tests should verify title, text, location, type, and additional metadata. Also test API timeouts, error responses, empty data, records missing IDs, and pagination.

## 13. Customizing Result Items for Runbooks

A custom collator can use the default result item. If you want to present runbooks with owner and tags, create a frontend module and register a result item by type.

Basic display component example:

```tsx
import { Link } from '@backstage/core-components';
import ListItemText from '@material-ui/core/ListItemText';
import { type SearchDocument } from '@backstage/plugin-search-common';

type Props = {
  result?: SearchDocument;
};

export function RunbookSearchResultListItem({ result }: Props) {
  if (!result) {
    return null;
  }

  return (
    <ListItemText
      primary={
        <Link to={result.location}>
          {result.title}
        </Link>
      }
      secondary={result.text}
    />
  );
}
```

Result items should only display metadata genuinely useful to the reader. Do not include internal information or sensitive data in snippets merely to make results look richer.

### 13.1. Registering the Result Item in a Frontend Module

With the New Frontend System, you can create a frontend module to register a Search result list item:

```ts
import { createFrontendModule } from '@backstage/frontend-plugin-api';
import { SearchResultListItemBlueprint } from '@backstage/plugin-search-react/alpha';

const platformRunbooksResultItem = SearchResultListItemBlueprint.make({
  name: 'platform-runbooks',
  params: {
    predicate: result => result.type === 'platform-runbooks',
    component: () =>
      import('./components/RunbookSearchResultListItem').then(
        module => module.RunbookSearchResultListItem,
      ),
  },
});

export const searchModulePlatformRunbooks = createFrontendModule({
  pluginId: 'search',
  extensions: [platformRunbooksResultItem],
});
```

The predicate selects results based on the collator's type. When the type matches, Search uses the custom component; other document types continue using their respective plugin's result item or the default item.

## 14. Security and Search Data Governance

The search index is a representation of content from multiple sources. Before indexing internal data, determine who has permission to view that content and whether source access policies are enforced in the Search flow.

Principles to follow:

- Do not index tokens, passwords, private keys, cookies, or credentials.
- Do not put restricted content into a shared index if the query/result layer lacks a corresponding permission filtering mechanism.
- Custom collators must verify the source and only read records that the service account is permitted to access.
- Do not trust user-submitted URLs or filters if they are used to access external sources.
- Restrict hosts, timeouts, record counts, and document sizes.
- Only log document counts, duration, and status; do not log full sensitive content.
- When a source deletes or revokes content, ensure the next rebuild removes old documents from the index.

Do not assume read permissions on a Git host, wiki, or knowledge base automatically translate into permissions on Search results. Design and test an explicit authorization flow before indexing permissioned content.

## 15. Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Search item missing in portal | Frontend plugin not installed or feature discovery hasn't detected it. | Check frontend packages, app configuration, and routes. |
| Search page opens with no results | Search backend, engine, or collator not registered. | Check backend modules and startup logs. |
| Catalog entity missing from Search | Catalog collator hasn't run, filtered out, or indexing failed. | Check Catalog collator module, schedule, and filters. |
| TechDocs not appearing | Entity lacks techdocs-ref or TechDocs not published. | Check annotation, build/publish, and TechDocs collator. |
| Custom source not indexed | Module not registered with searchIndexRegistryExtensionPoint. | Check backend module, pluginId, moduleId, and startup logs. |
| Collator runs but yields no documents | Source API returns empty or mapping is wrong. | Check response, pagination, and yield logic. |
| Document exists but result opens 404 | Incorrect location or source route changed. | Verify location directly and update mapping. |
| Custom result item not used | Predicate does not match result.type. | Align collator type and predicate. |
| New content not appearing immediately | Collator has not reached its next run cycle. | Check schedule, last run, and rebuild time. |
| Indexing timeout | Large dataset, slow API, or timeout too low. | Paginate, optimize source queries, and set an appropriate timeout. |
| High memory usage during indexing | Collator loads all data into memory. | Use async generator and cursor-based pagination. |
| PostgreSQL Search not working | PostgreSQL not configured or version below requirement. | Check database connection and PostgreSQL 12 or higher. |
| Elasticsearch bulk returns 429 | Batch size exceeds thread pool capacity or cluster overloaded. | Reduce batchSize, inspect resources, and adjust indexing schedule. |
| Results differ across backend instances | Using in-memory Lunr across multiple nodes. | Use a shared-storage engine and properly coordinated scheduler. |
| Old documents remain in results | Most recent rebuild failed or source hasn't been re-collated. | Check schedule, collator errors, and current index alias. |
| Results contain content user is not allowed to see | Collator indexed restricted content without corresponding authorization. | Fix collator scope and permission filtering before continuing to index. |

## 16. Hands-On Exercise: Bringing Runbooks into Search

### Problem Statement

DEVOPS_BACKSTAGE has an internal API storing operational runbooks. Bring this content into Backstage Search so developers can search for deployment, troubleshooting, and service recovery guides.

### Step 1. Define Documents

Each runbook produces one document. Specify:

- Title: runbook name.
- Text: summary and searchable body content.
- Location: path to open the runbook in the portal.
- Additional metadata: owner, system, tags.

### Step 2. Create the Collator

- Scaffold a search collator backend module.
- Read the list of runbooks from the internal API.
- Convert each record into an IndexableDocument.
- Use type `platform-runbooks`.
- Paginate if the API returns many records.

### Step 3. Register and Schedule

- Add the backend module to the backend entry point.
- Register the factory via `searchIndexRegistryExtensionPoint`.
- Configure a schedule suited to runbook update frequency.

### Step 4. Test

- Use `TestPipeline` to verify output.
- Verify documents have valid title, text, and location.
- Test API errors and records with missing fields.
- Verify logs contain no sensitive information.

### Step 5. Display Results

- Open the `/search` page.
- Search for a term present in a runbook.
- Confirm the result has the right title and snippet.
- Open the result to verify the location.
- If needed, create a custom result item with a predicate for `platform-runbooks`.

### Completion Criteria

- [ ] Distinguish between document, collator, indexer, and index.
- [ ] Each runbook maps to an appropriate document.
- [ ] Documents have valid title, text, and location.
- [ ] Collator factory has a stable type.
- [ ] Backend module registers the collator and schedule.
- [ ] TestPipeline confirms the stream produces correct documents.
- [ ] Search result opens the correct runbook.
- [ ] No credentials or restricted content without proper authorization are indexed.

### Self-Check Questions

**1. What is a Document in Backstage Search?**

It is a standardized representation of a searchable content item, containing at least title, text, and location.

**2. How does a Collator differ from an Indexer?**

A collator reads a source and creates documents. An indexer receives processed documents and writes them into the search engine.

**3. What role does an Index play?**

An index is a collection of documents organized for fast engine querying, usually grouped by document type.

**4. Where does a Decorator sit in the indexing flow?**

A decorator sits between the collator and the indexer, and can add, modify, remove, or filter metadata/documents.

**5. Why is a Query Translator needed?**

To convert Backstage's abstract queries into queries compatible with the syntax and capabilities of a specific engine.

**6. Why can new results appear with a delay?**

Because Search primarily rebuilds indexes on a schedule. New content is only reflected after the next collator/indexing run completes.

**7. What happens if the result type does not match the predicate?**

The custom result item is not selected; the result may render using the default list item.

**8. Is Lunr suitable for production?**

Backstage documentation recommends Lunr for local development and does not recommend it for production. Choose PostgreSQL or Elasticsearch/OpenSearch depending on scale and operational requirements.

## References

- [Backstage — Search Overview](https://backstage.io/docs/features/search/): scope and capabilities of Search in Backstage.
- [Backstage — Search Concepts](https://backstage.io/docs/features/search/concepts/): Search Engine, Query Translator, Document, Index, Collator, Decorator, Scheduler, and Search Context.
- [Backstage — Search Architecture](https://backstage.io/docs/features/search/architecture/): overall architecture and scheduled bulk indexing model.
- [Backstage — Getting Started with Search](https://backstage.io/docs/features/search/getting-started/): installing frontend/backend, Search page, modules, and configuration.
- [Backstage — Search Engines](https://backstage.io/docs/features/search/search-engines/): Lunr, PostgreSQL, Elasticsearch, and OpenSearch.
- [Backstage — Collators](https://backstage.io/docs/features/search/collators/): Catalog/TechDocs collators, schedules, and filters.
- [Backstage — Writing Custom Collators](https://backstage.io/docs/features/search/custom-collators/): creating backend modules, document streams, pagination, TestPipeline, and custom result items.

## Conclusion

Backstage Search transforms content from multiple plugins into structured documents for unified indexing and querying. Collators collect sources and create documents; decorators enrich data; indexers write documents to the search engine's index; query translators convert generic queries to engine-specific ones; and the frontend presents results by document type. When DEVOPS_BACKSTAGE clearly understands each component's role, the platform team can integrate Catalog, TechDocs, and internal runbooks into a single search experience while controlling update schedules, result quality, and data access permissions.
