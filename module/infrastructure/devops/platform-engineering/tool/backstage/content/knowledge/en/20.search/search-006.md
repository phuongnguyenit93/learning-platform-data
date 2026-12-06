# Creating a Collator for a Custom Data Source

## Learning Objectives

After this lesson in the **Search** chapter of **DEVOPS_BACKSTAGE**, you will be able to:

1. Explain the role of a collator in the Backstage Search architecture and distinguish collators from search engines, indexers, and decorators.
2. Identify when to create a custom collator rather than reusing the Catalog or TechDocs collator.
3. Design documents with the required fields to ingest data from a custom system into the Search index.
4. Create a backend module and register a collator through the Search index registry.
5. Fetch data from an internal API using pagination, transform records into IndexableDocument objects, and generate openable locations.
6. Configure indexing schedules, timeouts, credentials, and data sources in `app-config.yaml`.
7. Test collators using `TestPipeline`, mock APIs, and verify output documents.
8. Customize result items in the frontend when the default presentation is insufficient.
9. Protect access-restricted content, operate indexes, and troubleshoot data synchronization errors.

## 1. When Do You Need a Custom Collator?

Backstage Search can search many types of data in a developer portal. Built-in collators index Software Catalog entities and TechDocs pages. However, organizations often have additional knowledge sources outside those two systems:

- Runbooks in an operations management system.
- Technical articles in an internal knowledge base.
- Incident troubleshooting guides in Incident Management.
- Release notes in a release management system.
- FAQs or developer support articles.
- Process documentation from an internal service management system.
- Pipeline or deployment environment metadata from a custom API.

If you want users to search this content directly on the Search page of DEVOPS_BACKSTAGE, you can create a **custom collator** to read the data source and convert each record into a Search document.

For example, the Platform team has a Knowledge Base API returning articles with ID, title, body, author, and last updated timestamp. The collator reads articles, normalizes title/content/path, and puts them into the Search index. Developers search for a keyword like "rollback payment service" and receive results pointing to the corresponding runbook article.

A custom collator is solely responsible for supplying data to Search. It is not where you build a search UI, does not replace the source system's API, and does not create a search engine on its own.

## 2. Where Collators Fit in the Search Architecture

Backstage Search decouples indexing from search engine technology. Collators provide documents; the Search backend orchestrates indexing; the search engine stores indexes and executes queries; the frontend submits queries and renders results.

~~~mermaid
flowchart LR
    SRC["Custom data source<br/>Knowledge Base API"] --> COL["Custom Collator<br/>DocumentCollatorFactory"]
    CAT["Software Catalog"] --> CC["Catalog Collator"]
    DOC["TechDocs"] --> TC["TechDocs Collator"]
    COL --> PIPE["Search indexing pipeline"]
    CC --> PIPE
    TC --> PIPE
    PIPE --> DEC["Decorator (optional)"]
    DEC --> IDX["Indexer"]
    IDX --> ENG["Search Engine<br/>Lunr / Postgres / Elasticsearch / OpenSearch"]
    UI["Search UI"] --> API["Search Backend API"]
    API --> ENG
    ENG --> API
    API --> UI
~~~

Each component has a distinct responsibility:

| Component | Responsibility |
| --- | --- |
| Source system | Stores original data and provides an API/connector for reading |
| Collator | Reads data and converts it into a stream of Search documents |
| Decorator | Adds, modifies, or filters metadata on documents during indexing |
| Indexer | Receives processed documents and writes them to the index |
| Search engine | Stores the index and handles queries |
| Search backend | Orchestrates collators, decorators, indexers, and query API |
| Search frontend | Collects keywords/filters and displays results |

A collator is associated with one document type. The factory's `type` property identifies the category/index Search uses for that document set. Choose a stable, unique name such as `knowledge-base`, `internal-runbooks`, or `release-notes`.

### 2.1. Collator vs. Search Engine

A collator does not need to know whether the index is stored in Lunr, Postgres, Elasticsearch, or OpenSearch. It only returns documents adhering to the Search interface. Engine selection resides in Search backend configuration.

This allows the Platform team to swap search engines without rewriting Knowledge Base ingestion logic. Conversely, if a data source changes its API, changes are largely isolated to the collator.

### 2.2. Collator vs. Decorator

Use a custom collator when introducing a new set of content into Search, such as articles from Incident Management.

Use a decorator or transformer when enriching metadata on documents already created by another collator. For instance, if you only need to add tags or quality fields to Catalog entities or TechDocs pages, inspect `entityTransformer`/`documentTransformer` of the built-in collators before building a second document source.

Avoid indexing the same content via both a custom collator and a built-in collator because duplicate results confuse users.

### 2.3. Backstage Search Updates on a Schedule

The Search architecture focuses on scheduled, bulk index management. A collator typically runs on a schedule, reads the data source, and rebuilds the document set for its document type.

This means:

- New records appear in Search after the next indexing run.
- Modified records are reflected after the next indexing run.
- Records deleted from the source disappear from the index after the next successful sync run.
- A collator does not automatically create event-driven or incremental indexing merely by emitting a document when a source changes.

If data requires near-real-time freshness, evaluate appropriate schedule intervals, source scale, and Search architecture capabilities; do not assume a custom collator is a streaming event consumer by default.

## 3. Search Document Structure

A document needs at least three fields:

| Field | Role | Example |
| --- | --- | --- |
| title | Title displayed as the result heading | Runbook: Rollback Payments API |
| text | Text content to be searched | Steps to inspect deployment, roll back, and verify health |
| location | Target path when the user opens the result | https://knowledge.example.internal/runbooks/payments-rollback |

Additional metadata can be included if needed for result types or search mechanics. However, `title`, `text`, and `location` form the foundation for useful results.

### 3.1. Choosing Content for title

`title` should be concise and distinguish documents. Avoid generic names like "Documentation" or "Article 1".

Good examples:

- Rollback Payments API after failed deploy.
- Credential rotation procedure for GitHub App.
- Investigating Kafka consumer lag.
- Restoring database from latest backup.

### 3.2. Normalizing text

`text` is the content the Search engine searches against. It can combine:

- Summary.
- Main body.
- Keywords.
- Related system or service names.
- Environment labels or document categories if users search by those attributes.

Avoid dumping raw JSON responses or raw HTML into `text`. Convert data into meaningful plain text, strip unnecessary markup, and cap length if sources contain oversized documents.

Example:

~~~ts
const text = [
  article.summary,
  article.body,
  article.tags?.join(' '),
]
  .filter(Boolean)
  .join('\n\n');
~~~

### 3.3. location Must Open the Right Document

`location` is the destination when a user clicks a result. It can be a relative path inside Backstage or an absolute URL to the source system.

Do not use a JSON-returning API endpoint as `location` if developers need to open the article's web UI. Do not construct URLs from `title` because titles can change; use an immutable ID or canonical URL provided by the source.

If the data source returns URLs, validate allowed hosts before indexing. This prevents untrusted data from generating links to unintended schemes or hosts.

### 3.4. Identity and Document Type

The factory declares:

~~~ts
public readonly type = 'knowledge-base';
~~~

This value represents the document set. Frontend result extensions can rely on `type` to select presentation. Do not arbitrarily rename `type` after going live because the type name is tied to indexes and frontend result matching.

Each document should have a stable, unique `location` within the dataset. If the source API can have multiple records with the same ID across tenants or namespaces, include the namespace in the path or identifier.

## 4. Creating a Collator Module

Backstage provides a template to generate a backend module for a custom collator. From the Backstage root directory, run:

~~~bash
yarn new --select search-collator-module
~~~

When prompted for module ID, enter a name such as:

~~~text
knowledge-base
~~~

The template generates a package structured like:

~~~text
plugins/
  search-backend-module-knowledge-base/
    config.d.ts
    package.json
    src/
      collator/
        KnowledgeBaseCollatorFactory.ts
        KnowledgeBaseCollatorFactory.test.ts
      index.ts
      module.ts
~~~

The template also updates the backend package to add the generated module. Inspect the import in `packages/backend/src/index.ts` to confirm the package name and module path are accurate.

### 4.1. Two Important Parts

- `KnowledgeBaseCollatorFactory.ts` implements `DocumentCollatorFactory`, reads the API, and yields documents.
- `module.ts` registers the factory with the Search index registry and attaches the run schedule.

`index.ts` exports the module so the backend can import the package. The test file uses `TestPipeline` to verify collator output.

### 4.2. Dependencies

The module typically requires these packages:

~~~bash
yarn workspace @internal/plugin-search-backend-module-knowledge-base add @backstage/plugin-search-common @backstage/plugin-search-backend-node
~~~

Actual workspace/package names depend on `package.json` generated by the template. Use the exact package name in your workspace instead of copying the example name if your project's module ID differs.

## 5. Implementing DocumentCollatorFactory

The example below indexes articles from a Knowledge Base API. The API returns a cursor-paginated list:

~~~json
{
  "items": [
    {
      "id": "runbook-payments-rollback",
      "title": "Rollback Payments API",
      "summary": "Restore previous Payments API version",
      "body": "Check deployment, select stable image, and verify health..."
    }
  ],
  "nextCursor": null
}
~~~

The factory transforms each article into a Search document.

~~~ts
import { LoggerService } from '@backstage/backend-plugin-api';
import { Config } from '@backstage/config';
import {
  DocumentCollatorFactory,
  IndexableDocument,
} from '@backstage/plugin-search-common';
import { Readable } from 'node:stream';

type KnowledgeArticle = {
  id: string;
  title: string;
  summary?: string;
  body: string;
};

type KnowledgeResponse = {
  items: KnowledgeArticle[];
  nextCursor?: string;
};

type KnowledgeBaseCollatorFactoryOptions = {
  logger: LoggerService;
};

export class KnowledgeBaseCollatorFactory
  implements DocumentCollatorFactory
{
  public readonly type = 'knowledge-base';

  private readonly apiBaseUrl: string;
  private readonly contentBaseUrl: string;
  private readonly token?: string;
  private readonly logger: LoggerService;

  static fromConfig(
    config: Config,
    options: KnowledgeBaseCollatorFactoryOptions,
  ): KnowledgeBaseCollatorFactory {
    return new KnowledgeBaseCollatorFactory(
      {
        apiBaseUrl: config
          .getString('search.collators.knowledgeBase.apiBaseUrl')
          .replace(/\/$/, ''),
        contentBaseUrl: config
          .getString('search.collators.knowledgeBase.contentBaseUrl')
          .replace(/\/$/, ''),
        token: config.getOptionalString(
          'search.collators.knowledgeBase.token',
        ),
      },
      options,
    );
  }

  private constructor(
    settings: {
      apiBaseUrl: string;
      contentBaseUrl: string;
      token?: string;
    },
    options: KnowledgeBaseCollatorFactoryOptions,
  ) {
    this.apiBaseUrl = settings.apiBaseUrl;
    this.contentBaseUrl = settings.contentBaseUrl;
    this.token = settings.token;
    this.logger = options.logger;
  }

  async getCollator(): Promise<Readable> {
    return Readable.from(this.execute());
  }

  private async *execute(): AsyncGenerator<IndexableDocument> {
    this.logger.info('Collating Knowledge Base documents');

    let cursor: string | undefined;
    const seenCursors = new Set<string>();

    do {
      const url = new URL(this.apiBaseUrl + '/articles');
      if (cursor) {
        url.searchParams.set('cursor', cursor);
      }

      const response = await fetch(url, {
        headers: this.token
          ? { Authorization: 'Bearer ' + this.token }
          : undefined,
      });

      if (!response.ok) {
        throw new Error(
          'Knowledge Base API returned HTTP ' + response.status,
        );
      }

      const payload = (await response.json()) as KnowledgeResponse;

      if (!Array.isArray(payload.items)) {
        throw new Error('Knowledge Base API returned an invalid items list');
      }

      for (const article of payload.items) {
        if (!article.id || !article.title) {
          throw new Error('Knowledge Base article is missing id or title');
        }

        const location = new URL(
          'articles/' + encodeURIComponent(article.id),
          this.contentBaseUrl + '/',
        ).toString();

        yield {
          title: article.title,
          text: [article.summary, article.body]
            .filter(Boolean)
            .join('\n\n'),
          location,
        };
      }

      if (payload.nextCursor && seenCursors.has(payload.nextCursor)) {
        throw new Error('Knowledge Base API returned a repeated cursor');
      }

      if (payload.nextCursor) {
        seenCursors.add(payload.nextCursor);
      }

      cursor = payload.nextCursor;
    } while (cursor);
  }
}
~~~

### 5.1. Explaining the Key Parts

- `type` is the document set name provided by the collator.
- `fromConfig` reads the API URL, content URL, and token from app-config.
- `getCollator` returns a `Readable` constructed from the async generator.
- `execute` reads each API page and yields documents.
- `title` is the article title.
- `text` contains summary and body so Search can index the content.
- `location` opens the article UI on the Knowledge Base.

This example assumes the API has a `GET /articles` endpoint supporting a `cursor` query parameter. If the actual API uses page/offset, GraphQL connections, or another continuation token, adapt pagination logic to the source contract.

### 5.2. Why Use an Async Generator?

An async generator allows emitting each document as it is read, rather than holding the entire source dataset in a large array. The Search indexing pipeline can consume the stream sequentially.

With tens of thousands of articles, pagination helps:

- Bound backend memory usage.
- Avoid fetching an overly large response.
- Support APIs with per-request record limits.
- Record errors per page.
- Terminate cleanly when the cursor ends.

Do not collect all documents into an array before returning `Readable` if the data source can grow large.

### 5.3. Handling HTTP Errors

The example checks `response.ok` and throws an error when the API returns an unsuccessful status. This ensures the scheduled indexing run records a failure instead of silently indexing a partial dataset.

In production, you can add:

- Request timeouts.
- Bounded retries for transient errors like 429 or 5xx.
- Backoff and honoring `Retry-After`.
- Maximum page limits or repeated-cursor detection.
- Response schema validation.
- Metrics for document count, page count, duration, and errors.

Do not retry indefinitely as that can push the task past its timeout and overload the source system.

### 5.4. Do Not Log Tokens or Sensitive Content

The logger should only record source name, page count, document count, and status. Do not log `Authorization` headers, tokens, full responses, or access-restricted document content.

If a source error includes a request URL or query string, strip tokens and sensitive parameters before logging.

## 6. Registering the Collator in the Backend Module

The factory must be registered with the Search index registry extension point. The backend module uses the scheduler to run indexing on a schedule.

Example `module.ts`:

~~~ts
import {
  coreServices,
  createBackendModule,
  readSchedulerServiceTaskScheduleDefinitionFromConfig,
} from '@backstage/backend-plugin-api';
import { searchIndexRegistryExtensionPoint } from '@backstage/plugin-search-backend-node/alpha';
import { KnowledgeBaseCollatorFactory } from './collator/KnowledgeBaseCollatorFactory';

const DEFAULT_SCHEDULE = {
  frequency: { minutes: 10 },
  timeout: { minutes: 15 },
  initialDelay: { seconds: 3 },
};

export const searchModuleKnowledgeBase = createBackendModule({
  pluginId: 'search',
  moduleId: 'knowledge-base-collator',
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
          .getOptionalConfig('search.collators.knowledgeBase')
          ?.getOptionalConfig('schedule');

        const schedule = scheduleConfig
          ? readSchedulerServiceTaskScheduleDefinitionFromConfig(
              scheduleConfig,
            )
          : DEFAULT_SCHEDULE;

        indexRegistry.addCollator({
          schedule: scheduler.createScheduledTaskRunner(schedule),
          factory: KnowledgeBaseCollatorFactory.fromConfig(config, {
            logger,
          }),
        });
      },
    });
  },
});
~~~

File `index.ts`:

~~~ts
export { searchModuleKnowledgeBase as default } from './module';
~~~

### 6.1. Role of the Index Registry

`searchIndexRegistryExtensionPoint` lets backend modules register collators with the Search backend. The registry accepts:

- `schedule`: the schedule used by the Scheduler Service to run the collator.
- `factory`: the factory producing the document stream.
- `type`: provided by the factory to categorize the document set.

The module uses `pluginId: 'search'` because it extends the Search backend. `moduleId` must be unique within the plugin scope.

### 6.2. Why Is There a Schedule?

Search does not need to call the source API every time a developer types a keyword. The collator runs in the background on a schedule to build the index; user queries read from the indexed data.

An overly frequent schedule can increase load on the source API and indexing engine. An overly sparse schedule makes Search data stale. Choose `frequency` based on change rate and the data source's freshness requirements.

## 7. Configuring Data Source and Run Schedule

Example `app-config.yaml`:

~~~yaml
search:
  collators:
    knowledgeBase:
      apiBaseUrl: https://knowledge-api.example.internal
      contentBaseUrl: https://knowledge.example.internal
      token: ${KNOWLEDGE_BASE_TOKEN}
      schedule:
        initialDelay:
          seconds: 30
        frequency:
          minutes: 30
        timeout:
          minutes: 10
~~~

Fields:

| Config | Meaning |
| --- | --- |
| apiBaseUrl | Base URL of the API providing data |
| contentBaseUrl | Base URL of the UI opened when clicking a result |
| token | Credential to read the source if the API requires it |
| initialDelay | Wait time before the first run |
| frequency | Interval between indexing runs |
| timeout | Maximum duration for a single run |

Tokens should be injected via environment variables or a secret manager. Do not commit real tokens into `app-config.yaml` in the repository.

### 7.1. Environment-Specific Configuration

You can use `app-config.yaml` for shared defaults and `app-config.production.yaml` for production. Keep endpoints and credentials separated per environment so local development does not accidentally read production data.

Example:

~~~yaml
search:
  collators:
    knowledgeBase:
      apiBaseUrl: https://knowledge-api.staging.example.internal
      contentBaseUrl: https://knowledge.staging.example.internal
~~~

### 7.2. Default Schedule

The example module uses a default of 10 minutes, a 15-minute timeout, and a 3-second initial delay. If `schedule` is declared in config, those values override the default schedule.

Cron, ISO duration, or human duration formats can be used per Scheduler Service Task Schedule Definition. Verify the syntax supported by your application's Backstage version.

## 8. Registering the Module in the Backstage Backend

Add the custom module package to backend dependencies. For scaffolded internal packages, the name typically looks like:

~~~bash
yarn --cwd packages/backend add @internal/plugin-search-backend-module-knowledge-base
~~~

Then register the Search backend and module:

~~~ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-search-backend'));
backend.add(
  import('@internal/plugin-search-backend-module-knowledge-base'),
);

backend.start();
~~~

If the app already installs the Catalog and TechDocs collators, keep the existing modules:

~~~ts
backend.add(import('@backstage/plugin-search-backend'));
backend.add(import('@backstage/plugin-search-backend-module-catalog'));
backend.add(import('@backstage/plugin-search-backend-module-techdocs'));
backend.add(
  import('@internal/plugin-search-backend-module-knowledge-base'),
);
~~~

The custom collator adds the `knowledge-base` document type alongside Catalog and TechDocs indexes. It does not require replacing the two built-in collators.

### 8.1. Verifying Backend Startup

After adding the module:

- Verify the package is present in dependencies.
- Check the module import in the backend index.
- Check startup logs for module registration errors.
- Verify required config values are present.
- Confirm the Search backend initializes the engine.
- Monitor logs from the scheduled task on its first run.

If the module is not loaded, the collator will not be registered and the `knowledge-base` index will not be created.

## 9. Search Engines and Custom Collators

A collator does not depend on a specific search engine. Backstage offers these options:

| Engine | Characteristics | Usage Guidance |
| --- | --- | --- |
| Lunr | In-memory, simple configuration | Local development and experimentation |
| Postgres | Uses Backstage's Postgres database; Search module requires Postgres 12 or higher | Organizations wanting to avoid operating an extra search cluster |
| Elasticsearch/OpenSearch | Dedicated search service with scaling and index tuning | Production systems needing a dedicated search cluster |

Lunr is useful during development, but Backstage recommends against using it in production. Postgres is supported through the Search platform's community module. Elasticsearch/OpenSearch has an official backend module with its own configuration.

A custom collator yields the exact same `IndexableDocument` type regardless of engine changes. Benchmark your source and engine with realistic document counts, text sizes, indexing frequencies, and query volumes.

## 10. Testing the Collator with TestPipeline

The template pre-generates a test file for the collator. Backstage provides `TestPipeline` in `@backstage/plugin-search-backend-node` to execute the stream and verify yielded documents.

Test example:

~~~ts
import { mockServices } from '@backstage/backend-test-utils';
import { TestPipeline } from '@backstage/plugin-search-backend-node';
import { KnowledgeBaseCollatorFactory } from './KnowledgeBaseCollatorFactory';

describe('KnowledgeBaseCollatorFactory', () => {
  afterEach(() => {
    jest.restoreAllMocks();
  });

  it('maps Knowledge Base articles to search documents', async () => {
    jest.spyOn(global, 'fetch').mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({
        items: [
          {
            id: 'payments-rollback',
            title: 'Rollback Payments API',
            summary: 'Restore stable version',
            body: 'Check deployment and verify health.',
          },
        ],
      }),
    } as Response);

    const factory = KnowledgeBaseCollatorFactory.fromConfig(
      mockServices.rootConfig({
        data: {
          search: {
            collators: {
              knowledgeBase: {
                apiBaseUrl: 'https://kb-api.example.internal',
                contentBaseUrl: 'https://kb.example.internal',
              },
            },
          },
        },
      }),
      { logger: mockServices.logger.mock() },
    );

    const collator = await factory.getCollator();
    const { error, documents } = await TestPipeline.fromCollator(
      collator,
    ).execute();

    expect(error).toBeUndefined();
    expect(documents).toHaveLength(1);
    expect(documents[0]).toMatchObject({
      title: 'Rollback Payments API',
      text: 'Restore stable version\n\nCheck deployment and verify health.',
      location: 'https://kb.example.internal/articles/payments-rollback',
    });
  });
});
~~~

### 10.1. Cases to Test

| Case | Expected Result |
| --- | --- |
| API returns one page with data | Each item becomes a Search document |
| API returns multiple pages | Collator reads through all cursors without missing items |
| API returns empty list | Collator completes with 0 documents |
| API returns 401/403 | Indexing run fails with authentication error |
| API returns 429/5xx | Error is recorded; retries/backoff if implemented |
| API returns malformed JSON schema | Collator throws clear error |
| Repeated cursor | Collator stops and throws error instead of looping infinitely |
| Article deleted from source | Document disappears after next successful bulk index |
| Invalid location host/path | Test catches invalid links |
| Text contains HTML or sensitive data | Normalizer strips markup/secrets before indexing |

### 10.2. Testing Pagination

For APIs returning `nextCursor`, write a test with at least two pages. Mock the first page returning `nextCursor` and the next page returning `null`. Verify the total documents equal the sum of items across both pages and that the cursor is passed properly.

### 10.3. Testing API Errors

Do not catch errors and return an empty stream as if the source had no data. Doing so can cause a failed indexing run to be mistaken for a valid empty dataset. Let critical errors bubble up so the scheduler/indexer marks the run as failed and operations can investigate.

## 11. Rendering Results in the Frontend

Custom collator documents appear on the Search page using the default result list item if no custom renderer is installed. Thus, getting started only requires the backend module and a working Search frontend.

If the app does not have the Search frontend installed yet, add the packages:

~~~bash
yarn --cwd packages/app add @backstage/plugin-search @backstage/plugin-search-react
~~~

In the new frontend system, the plugin is automatically discovered and provides the search page at `/search` along with the Search navigation item. For apps using the old frontend system, follow the corresponding installation guide for that version.

If you want to display a "Knowledge Base" label, custom icon, or extra metadata, create a frontend module providing `SearchResultListItemBlueprint`.

### 11.1. Creating a Frontend Module

From the Backstage root directory:

~~~bash
yarn new --select frontend-plugin-module
~~~

When prompted for plugin ID, enter `search`; module ID can be `knowledge-base`. The template creates a frontend module package and adds it to the app per your frontend system configuration.

### 11.2. Registering Result Items by Document Type

Frontend module example:

~~~tsx
import { createFrontendModule } from '@backstage/frontend-plugin-api';
import { SearchResultListItemBlueprint } from '@backstage/plugin-search-react/alpha';

const knowledgeBaseResultItem = SearchResultListItemBlueprint.make({
  name: 'knowledge-base',
  params: {
    predicate: result => result.type === 'knowledge-base',
    component: () =>
      import('./components/KnowledgeBaseSearchResultListItem').then(
        module => module.KnowledgeBaseSearchResultListItem,
      ),
  },
});

export const searchModuleKnowledgeBase = createFrontendModule({
  pluginId: 'search',
  extensions: [knowledgeBaseResultItem],
});
~~~

The predicate checks that `result.type` matches the factory type. If they do not match, the custom renderer is not selected.

When multiple result item extensions are installed, the Search page uses predicates to find a matching renderer. The first matching extension is used; an extension without a predicate acts as a fallback and must be ordered after specialized renderers.

### 11.3. When Is a Custom Result Item Needed?

Create a custom renderer when users need to see domain-specific details such as:

- Document category: runbook, FAQ, release note.
- Source system.
- Updated date.
- Owning team or domain label.
- Icon to distinguish the source.

If only `title`, `text`, and a link are needed, the default renderer is usually sufficient. Do not create a frontend module just to change a label if custom result structure is unnecessary.

## 12. Data Security and Visibility Permissions

Collators usually read data using backend credentials. If the source contains internal content or per-user/group permissions, design visibility controls before indexing.

Do not assume ACLs from the source system are automatically carried over to Search. If a collator reads a document using a service token and indexes that content, the document can appear in search results unless Search is configured with corresponding authorization.

### 12.1. Only Index Searchable Data

If all documents are permitted to be seen by every Backstage user, they can be indexed as a regular document set.

If documents are intended only for a specific group:

- Filter the source inside the collator per an explicit policy if only a shared subset should be indexed.
- Do not put sensitive content into `text` or metadata.
- Use Search permission integration if view access control is required.
- Test with both authorized group members and unauthorized users.

### 12.2. Document-Set-Level and Per-Document Permissions

`DocumentCollatorFactory` supports `visibilityPermission` to specify a permission controlling visibility of resources belonging to the collator's document set.

`IndexableDocument` can also carry `authorization.resourceRef` to associate a result with a specific resource reference. This requires a corresponding permission resource model, policy, and authorization workflow.

These two mechanisms do not automatically construct ACLs from the source system. The organization must define appropriate permissions, resource references, and policies, then verify results with real identities.

### 12.3. Collator Credentials

- Use read-only tokens.
- Store tokens in a secret manager or environment variables.
- Do not write tokens to logs.
- Do not put tokens into Search documents.
- Do not allow user-supplied arbitrary URLs that could cause the backend to send credentials to untrusted hosts.
- Restrict allowed hosts/API endpoints via configuration.
- Rotate tokens according to the source system's policy.

### 12.4. Personal Data and Sensitive Content

Do not index passwords, API keys, access tokens, private keys, customer data, or incident content containing personal information if Search users are not permitted to view them. If you need to make metadata of sensitive documents searchable, index only approved metadata and keep the content in the access-controlled source system.

## 13. Operating and Optimizing Collators

### 13.1. Choosing Frequency by Data

| Data Source | Suggested Initial Schedule | Rationale |
| --- | --- | --- |
| Release notes | Every 1–6 hours | Content changes per release |
| Knowledge Base | Every 15–60 minutes | May update throughout the day |
| Operational runbooks | Every 10–30 minutes | Needs relatively fast updates |
| Infrequently changing FAQs | Every 6–24 hours | Reduces API and indexer load |

These are starting points for benchmarking, not fixed values. Monitor run duration, document counts, change frequency, and API limits to adjust.

### 13.2. Avoiding Source Overload

For large data sources:

- Use cursor pagination.
- Fetch only needed fields.
- Limit concurrency if the API is rate-limited.
- Do not download binaries or attachments into `text`.
- Use reasonable timeouts.
- Leverage source `ETag`/`Last-Modified` if the API supports caching, while remembering Search indexing currently focuses on scheduled bulk rebuilds.
- Avoid running multiple collators on overlapping schedules against the same heavy API.

### 13.3. Monitoring Index Quality

Metrics to observe:

- Duration of each run.
- Number of API pages read.
- Number of documents yielded.
- Number of HTTP/parse errors.
- Ratio of documents with valid `title`/`text`/`location`.
- Time from source update until results appear.
- Index storage size and query duration.
- Duplicate results or unopenable locations.

If document counts drop unexpectedly, check the source API and pagination before concluding data was deleted.

### 13.4. Source Schema Changes

When the source API changes its response shape, the collator may fail to read fields properly. Version API contracts or validate response schemas before yielding.

If you need to change document `type` or `location` format, update in sync:

- Factory `type` and mapping.
- Frontend result predicate.
- Test fixtures.
- Schedules/monitoring if source scale changes.
- Operations and troubleshooting documentation.

## 14. Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Search has no results from custom source | Module not registered or task hasn't run | Check backend index and scheduled tasks |
| Backend reports unknown module | Package not installed or wrong import | Check package name and backend registration |
| API returns 401/403 | Token lacks permissions or expired | Check secret and read-only scopes |
| Index run times out | Large source, slow pagination, or low timeout | Optimize page size, API latency, and schedule timeout |
| Only first page indexed | Cursor not read or passed incorrectly | Inspect `nextCursor` and test pagination |
| Duplicate results | API returns duplicate items or multiple collators index same content | Use stable IDs/locations and eliminate duplicate sources |
| Clicking result returns 404 | `location` uses wrong base URL or ID | Check `contentBaseUrl` and canonical URLs |
| Stale results still appear | New index run hasn't succeeded or schedule not reached | Check scheduler/indexer logs |
| Some documents disappear | Source filter changed or API pagination missed data | Compare source count and yielded document count |
| Text misses keywords | Text mapping omits body or contains unnormalized HTML | Inspect `text` field before yielding |
| Frontend uses wrong renderer | Predicate does not match `result.type` | Compare Search document `type` with predicate |
| Users see unauthorized documents | Permissions not configured or collator indexes overly broad data | Check `visibilityPermission`, `resourceRef`, and policy |
| Search index too large | Indexing excess fields/binaries or duplicate content | Index only searchable content and filter the source |
| Collator loops cursor infinitely | API returns unchanging cursor | Detect repeated cursors and abort task |

### 14.1. Collator Does Not Run

Check in order:

1. Is the Search backend registered?
2. Is the custom module imported into the backend?
3. Does `moduleId` conflict with another module?
4. Does app-config have the right key `search.collators.knowledgeBase`?
5. Was the schedule created successfully?
6. Do scheduler logs show runs?
7. Can the factory read required configuration?

### 14.2. Collator Runs but Index Is Empty

Inspect the API response first. Then verify:

- Does the response have `items`?
- Does the cursor advance properly?
- Is a source filter excluding all items?
- Does the factory `yield` inside the loop?
- Are documents created with `title`/`text`/`location`?
- Are task logs swallowing and ignoring errors?

### 14.3. Search Returns Results but Clicking Fails to Open

`location` must be a URL to an accessible user interface. If using a relative path, the path must resolve properly in the Backstage frontend. If using an absolute URL, the host must be reachable from developers' browsers without relying on a backend session.

### 14.4. Documents Leaked via Search

Inspect which documents are in the Search index and which sources the collator's credentials can read. Define permissions at the collator/document level, `resourceRef`, and policy. After fixing, re-run indexing and test with an unauthorized user.

If sensitive data has already been indexed, updating the UI or hiding links is not enough. Remove the content from the index source and verify the index has been rebuilt successfully.

## 15. Hands-On Exercise for DEVOPS_BACKSTAGE

Platform Engineering has an internal Knowledge Base API containing service runbooks. The API returns cursor-paginated data with `id`, `title`, `summary`, `body`, `serviceName`, and `updatedAt` fields.

Create a collator named `knowledge-base` to bring runbooks into Backstage Search:

1. Scaffold the module with `yarn new --select search-collator-module`.
2. Create `KnowledgeBaseCollatorFactory` implementing `DocumentCollatorFactory`.
3. Declare `type` as `knowledge-base`.
4. Read `apiBaseUrl`, `contentBaseUrl`, and `token` from app-config.
5. Call the API with cursor pagination.
6. Map each article to `title`, `text`, and `location`.
7. Register the factory using `searchIndexRegistryExtensionPoint`.
8. Configure a 30-minute schedule and appropriate timeout.
9. Register the custom backend module alongside the Search backend.
10. Write `TestPipeline` tests for single-page data, multi-page data, and API errors.
11. Open the Search page and search for a runbook by keyword.
12. If needed, create a `SearchResultListItemBlueprint` for type `knowledge-base`.
13. Define permissions if certain runbooks are restricted to operations teams.
14. Verify documents removed from the source are removed from the index after a successful sync.

**Reference Hints:**

- The factory needs `getCollator()` returning a `Readable`.
- `execute()` can be an async generator yielding `IndexableDocument`.
- Each document needs `title`, `text`, and `location`.
- The factory `type` is the document set name and must match `result.type` in the frontend predicate.
- The backend module registers the collator via `searchIndexRegistryExtensionPoint`.
- Schedules are created using Scheduler Service.
- `TestPipeline.fromCollator` helps test the document stream.
- The Search frontend renders custom results using the generic renderer by default.
- Do not treat the token used to read the Knowledge Base as permission for every Backstage user to view its content.

## 16. Production Checklist

- [ ] Identify the data source and purpose of bringing it into Search.
- [ ] Confirm content is not already duplicated by Catalog/TechDocs collators.
- [ ] Choose a stable, unique document type.
- [ ] Every document has valid `title`, `text`, and `location`.
- [ ] `location` opens cleanly from developers' browsers.
- [ ] Use stable IDs and avoid duplicate documents.
- [ ] Pagination processes all data without holding the entire source in memory.
- [ ] HTTP errors and response schemas are checked.
- [ ] Timeouts, retries/backoff, and rate limiting are in place.
- [ ] Secrets are read solely from secure configuration.
- [ ] Logs contain no tokens or sensitive content.
- [ ] Visibility/authorization policy exists if the source is access-restricted.
- [ ] Backend module is registered with the Search backend.
- [ ] Schedule aligns with freshness and source system load.
- [ ] `TestPipeline` verifies document mapping and error handling.
- [ ] Pagination and repeated-cursor handling are tested.
- [ ] Search result type matches frontend predicate if a custom renderer exists.
- [ ] Indexing duration, document counts, and errors are monitored.
- [ ] Tested against sandbox data before production.
- [ ] Deleted/modified documents are confirmed to reflect after a successful indexing run.

## 17. Key Takeaways

- A collator supplies Search documents; it is not a search engine.
- Custom collators bring data from internal/custom systems into Backstage Search.
- Documents require at minimum `title`, `text`, and `location`.
- `DocumentCollatorFactory` declares `type` and returns a `Readable` from `getCollator()`.
- Async generators read large sources page by page and yield documents incrementally.
- `searchIndexRegistryExtensionPoint` registers the factory with the Search backend.
- Scheduler Service controls when the collator runs.
- Backstage Search currently focuses on scheduled bulk indexing, not event-driven/incremental updates by default.
- Catalog and TechDocs already have built-in collators; avoid duplicate indexing.
- Decorators/transformers are appropriate when you only want to enrich existing documents.
- Custom result items are optional; result `type` must match the factory `type`.
- Credentials to read the source and permissions to view results are separate concerns.
- Do not index access-restricted content without designing proper authorization.
- Use `TestPipeline` and verify pagination, locations, API errors, and document counts before production.

## References

1. [Backstage — Writing Custom Collators](https://backstage.io/docs/features/search/custom-collators/) — module scaffolding, DocumentCollatorFactory, async generator, pagination, TestPipeline, schedules, and custom result items.
2. [Backstage — Collators](https://backstage.io/docs/features/search/collators/) — Catalog/TechDocs collators, schedule configuration, and filters.
3. [Backstage — Search Architecture](https://backstage.io/docs/features/search/architecture/) — collator, decorator, indexer, search engine, and scheduled bulk indexing.
4. [Backstage — Search Concepts](https://backstage.io/docs/features/search/concepts/) — documents, indices, query translators, collators, and decorators.
5. [Backstage — Search Getting Started](https://backstage.io/docs/features/search/getting-started/) — registering Search backend, collators, and index schedules.
6. [Backstage — Search Engines](https://backstage.io/docs/features/search/search-engines/) — Lunr, Postgres, Elasticsearch, and OpenSearch.
7. [Backstage — Search How-To Guides](https://backstage.io/docs/features/search/how-to-guides/) — customizing Catalog/TechDocs documents and frontend result extensions.
8. [Backstage — DocumentCollatorFactory API](https://backstage.io/api/next/interfaces/_backstage_plugin-search-common.DocumentCollatorFactory.html) — type, getCollator, and visibilityPermission.
9. [Backstage — Search Glossary](https://backstage.io/docs/references/glossary/) — definitions of collator, document, decorator, and indexer.
