# Customizing Filters, Result Types, and Result Rendering

## 1. Purpose of Search in Backstage

A developer portal is only useful when users can find the right services, APIs, documentation, and procedures they need. When the Catalog holds hundreds of Components, APIs, Resources, and Systems, TechDocs holds many runbooks, and DevOps systems store additional pipelines or guides, a unified search box helps users reach information from a single entry point.

Backstage Search provides an extensible search platform. It connects the Search frontend to the search backend and search engine; plugins supply data via collators; and the frontend enables filtering by metadata, selecting result types, and customizing components that render individual results.

In the **DEVOPS_BACKSTAGE** module, Search helps developers find Software Catalog entities, API definitions, TechDocs, runbooks, and integrated DevOps content. This lesson focuses on three user-facing customization points: **filters, result types, and renderers (result list items)**, while explaining the backend components needed for those customizations to work.

## 2. Architectural Overview: Frontend, Backend, and Search Engine

Backstage Search is not a standalone search engine. It provides an integration layer so Backstage can use a search engine suited to the organization's scale and infrastructure.

```mermaid
flowchart TD
    UI[Search Page / Search Modal] --> API[SearchApi]
    API --> BE[Search Backend]
    BE --> Q[Query Translator]
    Q --> ENG[(Search Engine)]
    COLL[Catalog / TechDocs / Custom Collators] --> IDX[IndexBuilder]
    DEC[Decorators / Transformers] --> IDX
    IDX --> ENG
    SCH[Scheduler] --> IDX
    ENG --> BE
    BE --> API
    API --> UI
```

| Component | Role |
| --- | --- |
| Search frontend | Accepts keywords, filters, and result types; renders result list and pagination |
| `SearchApi` | Sends queries from the frontend to the search backend |
| Search backend | Orchestrates queries and accesses the search engine |
| Search engine | Stores indexes and executes queries |
| Collator | Collects documents from a source and converts them into search documents |
| IndexBuilder | Runs collators, processes streams, and writes documents to the engine |
| Decorator/Transformer | Adds, transforms, or removes metadata/documents during indexing |
| Scheduler | Schedules periodic index rebuilds |
| Query translator | Converts abstract queries into engine-specific queries |

A frontend filter only works if documents in the index contain the corresponding field and the backend/engine understands that query. Adding a dropdown in the UI does not automatically create metadata or make a new data source appear in results.

## 3. Core Concepts

| Concept | Meaning | Example in DEVOPS_BACKSTAGE |
| --- | --- | --- |
| Search document | A searchable object; has at minimum `title`, `text`, `location` | Component, TechDocs page, runbook article |
| Document type | Group/source of documents, typically the collator's `type` | `software-catalog`, `techdocs`, `runbooks` |
| Index | Collection of documents of one type | Catalog index or TechDocs index |
| Collator | Reads data from a source and emits documents | Catalog collator, TechDocs collator, custom pipeline collator |
| Filter | Condition restricting documents by metadata | Owner, lifecycle, kind, environment |
| Result type filter | Selects the source/group of documents to view | View only APIs or only TechDocs |
| Result list item | Component rendering a single result | Catalog result card or runbook result row |
| Decorator | Adds or modifies metadata during indexing | Attaches team tags or priority level |

Distinguishing `filter` and `type`: a filter restricts documents by field/value; `type` selects the index or document group. For example, `type=techdocs` restricts results to TechDocs documentation, while `owner=group:default/platform-team` filters only documents having that owner if the collator has indexed that field.

## 4. Installing the Search Frontend

For applications using the **New Frontend System**, add two packages:

```bash
yarn --cwd packages/app add @backstage/plugin-search @backstage/plugin-search-react
```

Once installed, default feature discovery automatically detects the Search plugin. The app gets the `/search` page, the Search sidebar item, and the Search modal per plugin configuration.

Example disabling result tracking in `app-config.yaml`:

```yaml
app:
  extensions:
    - page:search:
        config:
          noTrack: true
```

`noTrack` controls analytics tracking on the Search page; it does not affect indexing or document read permissions. If you want to change the page title or route, use the extension configuration supported by your installed Search plugin version.

## 5. Installing the Search Frontend in the Classic Frontend System

For applications using the classic frontend, install the Search packages:

```bash
yarn --cwd packages/app add @backstage/plugin-search @backstage/plugin-search-react
```

Add `SearchPage` to `FlatRoutes` in `packages/app/src/App.tsx` per the guide for your installed plugin version:

```tsx
import { SearchPage } from '@backstage/plugin-search';

// Inside existing FlatRoutes
<Route path="/search" element={<SearchPage />} />
```

Classic apps typically compose the Search page layout from `SearchBar`, `SearchFilter`, `SearchResult`, and `SearchResultPager` components in `@backstage/plugin-search-react`. Do not mix New Frontend System extension IDs with classic app route/component registration.

## 6. Installing the Search Backend and Core Collators

The Search backend needs the query-handling plugin, a search engine, and collators supplying data. For Catalog and TechDocs, install the modules:

```bash
yarn --cwd packages/backend add \
  @backstage/plugin-search-backend \
  @backstage/plugin-search-backend-module-catalog \
  @backstage/plugin-search-backend-module-techdocs
```

Register them in the backend entrypoint:

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-search-backend'));
backend.add(import('@backstage/plugin-search-backend-module-catalog'));
backend.add(import('@backstage/plugin-search-backend-module-techdocs'));

backend.start();
```

These two collators build indexes for Catalog entities and TechDocs. If the app already has Search modules or packages installed via a template, do not register duplicates. Verify the backend plugin graph for your Backstage version before adding modules.

## 7. Choosing a Search Engine

Backstage currently supports the following main engines:

| Engine | Characteristics | Suitability |
| --- | --- | --- |
| Lunr | In-memory, minimal configuration, bundled with Search backend | Local development and testing; not recommended for production |
| PostgreSQL | Uses Backstage's existing PostgreSQL database; Search requires PostgreSQL 12 or higher | Organizations wanting fewer services to operate with a moderate document volume |
| Elasticsearch / OpenSearch | Dedicated search engine with scalability and fine-grained query/index configuration | Large portals, many data sources, or needing independent scaling |

Add the PostgreSQL module:

```bash
yarn --cwd packages/backend add @backstage/plugin-search-backend-module-pg
```

```ts
backend.add(import('@backstage/plugin-search-backend'));
backend.add(import('@backstage/plugin-search-backend-module-pg'));
```

Or Elasticsearch/OpenSearch:

```bash
yarn --cwd packages/backend add @backstage/plugin-search-backend-module-elasticsearch
```

```ts
backend.add(import('@backstage/plugin-search-backend'));
backend.add(import('@backstage/plugin-search-backend-module-elasticsearch'));
```

Engine choice depends on document volume, indexing frequency, operational infrastructure, backup capabilities, and query requirements. Current Backstage documentation lists Elasticsearch `8.19` and above and OpenSearch `1.x`/`2.x`; Elasticsearch 7.x is no longer supported. Check the compatibility matrix before upgrading engines.

## 8. Configuring Default Result Type and Result Count

Search allows setting a default document type and initial page limit in `app-config.yaml`:

```yaml
search:
  defaultType: 'software-catalog'
  query:
    pageLimit: 25
```

`pageLimit` values described in plugin documentation include `10`, `25`, `50`, and `100`. This configuration reflects initial state when Search React components initialize or reset; it does not impose a hard cap on every API request or replace backend pagination.

If you want to prioritize service discovery first, you can set `defaultType: software-catalog`. If the portal has extensive documentation, choose an appropriate default type and let users switch between Catalog, TechDocs, and other document types.

## 9. Distinguishing Filter, Result Type, and Query Term

A Search query typically has three condition groups:

| Component | Question It Answers | Example |
| --- | --- | --- |
| Term | What words is the user searching for? | `payments timeout` |
| Filters | Which metadata must documents match? | Owner is Payments Team, lifecycle production |
| Types | Which source/document group to search in? | `software-catalog`, `techdocs`, `runbooks` |

Example:

```text
term = "payments timeout"
filters = { owner: ["group:default/payments-team"] }
types = ["techdocs"]
```

This query searches keywords in the TechDocs group, restricting documents by owner. For this to work, the TechDocs collator or a custom transformer must include the `owner` field on documents, and the query translator/search engine must support that filter.

## 10. Customizing Filters in the New Frontend System

The New Frontend System allows installing custom filter extensions via `SearchFilterBlueprint` and result type filters via `SearchFilterResultTypeBlueprint` from `@backstage/plugin-search-react/alpha`.

The two blueprints serve different purposes:

- `SearchFilterBlueprint`: adds a metadata/field filter to narrow results, such as owner, team, lifecycle, or environment.
- `SearchFilterResultTypeBlueprint`: customizes the filter for selecting document/index types, such as Catalog, TechDocs, or runbooks.

These blueprints live under the `/alpha` entrypoint; APIs may change across versions. Read the type definitions and examples for your pinned version to verify component props, filter values, and how extensions are exported. Once created, export the extension from a frontend plugin/module so Search discovers it automatically.

Example registering a filter component already written in the app:

```tsx
import { SearchFilterBlueprint } from '@backstage/plugin-search-react/alpha';
import { OwnerFilter } from './components/OwnerFilter';

export const OwnerSearchFilter = SearchFilterBlueprint.make({
  name: 'owner-filter',
  params: {
    component: OwnerFilter,
  },
});
```

`OwnerFilter` is a React component receiving the `className` prop passed by Search. The component is responsible for rendering the UI and updating the search context according to the contract of your `@backstage/plugin-search-react` version. Do not assume declaring a blueprint automatically puts the `owner` field in the backend index.

A result type filter declares an icon, name, and type value matching the `type` emitted by the collator:

```tsx
import { SearchFilterResultTypeBlueprint } from '@backstage/plugin-search-react/alpha';

export const RunbooksResultType = SearchFilterResultTypeBlueprint.make({
  name: 'runbooks',
  params: {
    icon: <span aria-hidden="true">📖</span>,
    name: 'Runbooks',
    value: 'runbooks',
  },
});
```

Export both extensions in a frontend module attached to plugin ID `search`. The `value: 'runbooks'` must match the custom collator's `type`; if they differ, the type filter will not select the right index.

## 11. Customizing Filters in the Classic Frontend System

With the classic frontend, you can write custom filter controls based on `useSearch` from `@backstage/plugin-search-react`. The hook provides `filters` and `setFilters` to read and update filter state.

Example owner filter component:

```tsx
import { useSearch } from '@backstage/plugin-search-react';

type OwnerFilterProps = { className: string };

export function OwnerFilter({ className }: OwnerFilterProps) {
  const { filters, setFilters } = useSearch();
  const selectedOwners = (filters.owner as string[] | undefined) ?? [];

  const toggleOwner = (owner: string) => {
    setFilters(previous => {
      const current = (previous.owner as string[] | undefined) ?? [];
      const next = current.includes(owner)
        ? current.filter(value => value !== owner)
        : [...current, owner];

      return { ...previous, owner: next };
    });
  };

  return (
    <div className={className}>
      <label>
        <input
          type="checkbox"
          checked={selectedOwners.includes('group:default/payments-team')}
          onChange={() => toggleOwner('group:default/payments-team')}
        />
        Payments Team
      </label>
      <label>
        <input
          type="checkbox"
          checked={selectedOwners.includes('group:default/platform-team')}
          onChange={() => toggleOwner('group:default/platform-team')}
        />
        Platform Team
      </label>
    </div>
  );
}
```

Place the component inside `SearchContextProvider`/the Search page so it has access to the search context. When a filter changes, the query re-executes and results update. Preserve other active filters when calling `setFilters`; do not overwrite the entire state if only one field changed.

## 12. Customizing Result Types

A result type is the `type` attached by a collator to its index/documents. Built-in collators typically produce types corresponding to Catalog and TechDocs. When creating a custom collator, choose a stable type such as `runbooks` or `deployment-guides`.

Result type filters allow users to:

- View only Software Catalog entities.
- View only TechDocs pages.
- View only runbooks or deployment documents.
- Switch between API contracts, services, and guide documentation.

In the frontend, initial `types` state can be configured via `SearchContextProvider`:

```tsx
const initialState = {
  term: 'payments',
  types: ['techdocs'],
  filters: {},
};

<SearchContextProvider initialState={initialState}>
  <SearchBar />
  <SearchResult />
</SearchContextProvider>
```

In the New Frontend System, result type filter extensions can be added via `SearchFilterResultTypeBlueprint`. Only create a result type filter after the corresponding collator is registered and has documents in the index; otherwise, users will select a result type that is always empty.

## 13. Customizing Result Rendering with Result List Items

The Search page automatically discovers result list item extensions from installed plugins. For example, the Catalog plugin provides `CatalogSearchResultListItem`, and the TechDocs plugin provides `TechDocsSearchResultListItem`. When you have a custom collator, you can write a dedicated renderer to display icons, owners, statuses, or domain-specific info.

The New Frontend System uses `SearchResultListItemBlueprint`:

```tsx
import { SearchResultListItemBlueprint } from '@backstage/plugin-search-react/alpha';

export const RunbookSearchResultListItem = SearchResultListItemBlueprint.make({
  name: 'runbook-result',
  params: {
    predicate: result => result.type === 'runbooks',
    component: async () => {
      const { RunbookResultItem } = await import('./components/RunbookResultItem');
      return RunbookResultItem;
    },
  },
});
```

A renderer is only chosen when `predicate` matches the result type. If multiple renderers match, the first matching extension is used; a fallback renderer without a predicate should be ordered after specialized renderers.

Register the renderer in a frontend module:

```tsx
import { createFrontendModule } from '@backstage/frontend-plugin-api';
import { RunbookSearchResultListItem } from './RunbookSearchResultListItem';

export const searchCustomizations = createFrontendModule({
  pluginId: 'search',
  extensions: [RunbookSearchResultListItem],
});
```

And add the module to the app:

```tsx
import { createApp } from '@backstage/frontend-defaults';
import { searchCustomizations } from './search/searchModule';

const app = createApp({
  features: [searchCustomizations],
});

export default app.createRoot();
```

## 14. Designing Readable Result Components

A result list item should quickly answer four questions: what is the result, which source does it belong to, why did it match, and where will the user go when opening it?

Example custom component for runbooks:

```tsx
import { Link } from '@backstage/core-components';
import { SearchDocument } from '@backstage/plugin-search-common';
import { ReactNode } from 'react';

type RunbookResultItemProps = {
  icon?: ReactNode;
  result?: SearchDocument;
  rank?: number;
};

export function RunbookResultItem({ icon, result }: RunbookResultItemProps) {
  if (!result) return null;

  return (
    <div className="runbook-result">
      {icon}
      <div>
        <Link to={result.location}>{result.title}</Link>
        <p>{result.text}</p>
        <small>Runbook</small>
      </div>
    </div>
  );
}
```

`location` must be a URL/path that users are permitted to access and generated from a trusted source. Do not render arbitrary HTML from document text. For long results, truncate snippets at display time and keep titles/links keyboard-accessible.

## 15. Creating a Custom Collator to Index New Data Sources

If you want to search runbooks from an operations management system, you need a custom collator. Backstage recommends generating the module from a template:

```bash
yarn new --select search-collator-module
```

The scaffolder creates a `search-backend-module-<name>` package with a backend module, collator factory, and tests. The module registers the collator with `searchIndexRegistryExtensionPoint` along with a schedule.

A collator implements `DocumentCollatorFactory`, declares `type`, provides `getCollator()`, and emits `IndexableDocument` records via an async generator. Each document requires at minimum `title`, `text`, and `location`.

Condensed factory example:

```ts
import { LoggerService } from '@backstage/backend-plugin-api';
import { Config } from '@backstage/config';
import {
  DocumentCollatorFactory,
  IndexableDocument,
} from '@backstage/plugin-search-common';
import { Readable } from 'node:stream';

type Runbook = {
  id: string;
  title: string;
  body: string;
  owner: string;
};

export class RunbooksCollatorFactory implements DocumentCollatorFactory {
  public readonly type = 'runbooks';

  private constructor(
    private readonly baseUrl: string,
    private readonly logger: LoggerService,
  ) {}

  static fromConfig(config: Config, logger: LoggerService) {
    return new RunbooksCollatorFactory(
      config.getString('runbooks.baseUrl'),
      logger,
    );
  }

  async getCollator(): Promise<Readable> {
    return Readable.from(this.execute());
  }

  private async *execute(): AsyncGenerator<IndexableDocument> {
    const response = await fetch(`${this.baseUrl}/runbooks`);
    if (!response.ok) {
      throw new Error(`Runbook API failed with HTTP ${response.status}`);
    }

    const runbooks = (await response.json()) as Runbook[];
    for (const runbook of runbooks) {
      yield {
        title: runbook.title,
        text: runbook.body,
        location: `/docs/runbooks/${encodeURIComponent(runbook.id)}`,
        owner: runbook.owner,
      };
    }
  }
}
```

This example illustrates the collator contract; in production, add timeouts, pagination, schema validation, credential handling, safe logging, and cancellation handling per the source system's API client. For large datasets, use cursor-based pagination and `yield` each document instead of loading all records into memory.

## 16. Registering the Collator and Configuring the Index Schedule

The backend module connects the collator to the Search index registry. A default schedule can run every 10 minutes; it can be configured in `app-config.yaml`:

```yaml
runbooks:
  baseUrl: https://ops-api.internal.example

search:
  collators:
    runbooks:
      schedule:
        initialDelay: { seconds: 90 }
        frequency: { minutes: 15 }
        timeout: { minutes: 5 }
```

Backend module (condensed using the New Backend System):

```ts
import {
  coreServices,
  createBackendModule,
  readSchedulerServiceTaskScheduleDefinitionFromConfig,
} from '@backstage/backend-plugin-api';
import { searchIndexRegistryExtensionPoint } from '@backstage/plugin-search-backend-node/alpha';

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
        const scheduleConfig = config.getOptionalConfig('search.collators.runbooks.schedule');
        const schedule = scheduleConfig
          ? readSchedulerServiceTaskScheduleDefinitionFromConfig(scheduleConfig)
          : {
              initialDelay: { seconds: 3 },
              frequency: { minutes: 10 },
              timeout: { minutes: 15 },
            };

        indexRegistry.addCollator({
          schedule: scheduler.createScheduledTaskRunner(schedule),
          factory: RunbooksCollatorFactory.fromConfig(config, logger),
        });
      },
    });
  },
});
```

Register the module in the backend entrypoint:

```ts
backend.add(searchRunbooksModule);
```

Ensure `runbooks.baseUrl` is a trusted endpoint managed by the backend. Do not allow user-controlled search queries to turn into source URLs accessed by the collator.

## 17. Filtering Documents at the Collator and Customizing Metadata

You can restrict the Catalog collator to index only necessary entities using `search.collators.catalog.filter`:

```yaml
search:
  collators:
    catalog:
      filter:
        kind: ['component', 'api']
        spec.lifecycle: production
```

Conditions within the same filter object are combined with AND: the entity must be a Component or API and have lifecycle `production`.

A list of filter objects can express OR across condition groups:

```yaml
search:
  collators:
    catalog:
      filter:
        - kind: ['API']
          spec.type: openapi
        - kind: ['Component']
          spec.lifecycle: experimental
```

This example indexes OpenAPI APIs or experimental Components. Filter syntax is based on `EntityFilterQuery`.

To add data to documents, you can use `entityTransformer` in `DefaultCatalogCollatorFactory` or `DefaultTechDocsCollatorFactory`. Example attaching tags to entities:

```ts
const catalogEntityTransformer = (entity: Entity) => ({
  ...defaultCatalogCollatorEntityTransformer(entity),
  text: `${entity.metadata.description ?? ''} ${entity.metadata.tags?.join(' ') ?? ''}`,
});
```

Important note: `authorization` and `location` cannot be modified via `entityTransformer`; `location` may only be customized using `locationTemplate`. Do not strip document authorization metadata to make results "easier to see".

## 18. Decorators, Ranking, and Highlighting

A decorator sits between the collator stream and the indexer. It can add metadata not provided by the origin source, strip unnecessary fields, filter documents, or append documents during indexing.

Examples of metadata that can improve search:

- `owner`: responsible team.
- `tags`: domains such as payments, security, platform.
- `lifecycle`: experimental, production, or deprecated.
- `serviceTier`: operational tier supplied by a canonical system.
- `popularity`/`usage`: signals computed from verified operational data.

Only use data with clear provenance and semantics. If adding `boost`/ranking metadata, evaluate result quality with real queries rather than adjusting weights arbitrarily.

Search can highlight keyword-matching text segments. By default, matching segments use HTML `<mark>`; styling can be customized in the unified theme, such as bold or underlined text. With the PostgreSQL engine, `ts_headline` may affect performance; if issues occur, highlighting can be disabled via `search.pg.highlightOptions.useHighlight: false`.

## 19. Indexing Schedules and Result Freshness

Backstage Search rebuilds indexes on a schedule. Catalog and TechDocs collators typically run every 10 minutes by default; custom collators can have separate schedules.

Example running Catalog every 6 hours:

```yaml
search:
  collators:
    catalog:
      schedule:
        initialDelay: { seconds: 90 }
        frequency: { hours: 6 }
        timeout: { minutes: 3 }
```

Choose frequency according to source data change velocity:

- Infrequently changing Catalog metadata can run less often.
- TechDocs and operational runbooks may need more frequent updates.
- Fast-changing pipeline/deployment status data may need a different search source or dedicated UI rather than overly frequent full index rebuilds.

When the Search backend runs across multiple nodes, a distributed scheduler is required to coordinate index jobs and prevent multiple nodes from rebuilding simultaneously. With in-memory Lunr, multiple backend nodes can hold divergent indexes; do not use this setup for a production cluster.

## 20. Searching Within a Plugin or Dedicated Page

Not every search experience needs the full Search page. A plugin can provide a compact contextual search, such as searching runbooks for the currently open service.

`SearchContextProvider` initializes search state; `SearchBar`, `SearchFilter`, and `SearchResult` consume that context. Example searching TechDocs for a single service:

```tsx
import {
  SearchContextProvider,
  useSearch,
} from '@backstage/plugin-search-react';
import { SearchBar, SearchResult } from '@backstage/plugin-search-react';

export function ServiceDocsSearch() {
  return (
    <SearchContextProvider
      initialState={{
        term: '',
        types: ['techdocs'],
        filters: { entityRef: ['component:default/payments-api'] },
      }}
    >
      <SearchBar />
      <SearchResult />
    </SearchContextProvider>
  );
}
```

This is an illustrative example; filter fields such as `entityRef` must exist in TechDocs documents/indexes and the query engine must support that filter. If the field is not indexed, the component still renders, but results will be empty. For dedicated pages, `useSearch` can build custom controls updating `filters`, `types`, and `term` while sharing the Search API.

## 21. Security and Result Access Control

The search index can contain metadata from multiple sources. Ensure users only search and open content they are permitted to access.

- Do not index passwords, access tokens, private keys, secret values, or unnecessary personal data.
- Preserve `authorization` metadata generated by collators/backend; do not alter it via `entityTransformer`.
- Do not treat UI filters as a data protection mechanism. Users can call APIs directly; the backend must enforce authorization.
- Custom collators must enforce source read permissions when generating documents and locations.
- Do not generate `location` pointing to uncontrolled URLs or resources users lack permission to access.
- Verify access permissions both when documents are indexed and when users open destinations; permissions can change after an indexing run.
- Use least-privilege service credentials when collators read internal sources; do not log credentials or sensitive payloads.
- Consider sensitive data in `text` and highlight snippets because they can appear directly in results.

Search helps locate documentation; it does not replace authorization in Catalog, TechDocs, SCM, or destination systems. Hiding a link from results does not mean the underlying resource is protected.

## 22. Troubleshooting Search

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `/search` does not exist | Search frontend not installed or extension/page unregistered | Check packages, feature discovery, or classic routes |
| No Catalog results | Catalog collator not registered or index job failed | Check backend modules and collator logs |
| No TechDocs results | TechDocs collator unregistered, entity lacks `techdocs-ref`, or site unpublished | Check Catalog annotations, TechDocs source, and collator |
| Custom type does not appear | Collator unregistered or hasn't run | Check `indexRegistry.addCollator`, schedule, and document `type` |
| Filter does not change results | Field missing from index or wrong filter key/value | Check document metadata and query context |
| New filter does not appear | Frontend blueprint/module not discovered | Check exports, plugin ID, and alpha entrypoint |
| Custom renderer not used | Predicate does not match `result.type` | Align collator and renderer types |
| Default renderer shadows custom renderer | Incorrect extension predicate/fallback ordering | Order specialized renderers before fallback |
| Stale results | Collator schedule hasn't run or indexing failed | Check last successful index run and schedule |
| Lunr results differ across pods | In-memory index not shared | Choose a persistent engine and suitable scheduler |
| PostgreSQL query slow | `ts_headline` highlighting or unoptimized index/database | Profile query and consider disabling highlighting |
| Elasticsearch bulk returns 429 | Batch size exceeds cluster capacity | Reduce `search.elasticsearch.batchSize` and check thread pools |
| Results missing due to collator filter | Entities excluded by `search.collators.catalog.filter` | Check AND/OR logic and kind/lifecycle values |
| Result link returns 404 | Incorrect `location` or source deleted | Check collator `location` and source of truth |

The investigation sequence should be **frontend extension → Search API/backend → engine → collator schedule → source documents → filters/type → renderer/location**. For sensitive data exposure, check authorization before changing filters or transformers.

## 23. Hands-On Exercise

Customize Search in a Backstage development environment:

1. Install `@backstage/plugin-search` and `@backstage/plugin-search-react` in the frontend.
2. Install the Search backend along with Catalog and TechDocs collators.
3. Choose an engine for the test environment; start with local Lunr or configured PostgreSQL.
4. Open `/search`, search for Components and TechDocs to confirm both default sources are indexed.
5. Set `search.defaultType` and `search.query.pageLimit`, and check initial state.
6. Create an Owner filter in the frontend; verify the `owner` field exists in documents before expecting filtering to work.
7. Add the `runbooks` result type via a custom collator reading data from a test API.
8. Register the collator with a schedule and verify documents have `title`, `text`, and `location`.
9. Create a `SearchResultListItemBlueprint` with predicate `result.type === 'runbooks'`.
10. Create a frontend module and add the custom renderer to the app.
11. Create a result type filter allowing users to select Catalog, TechDocs, or Runbooks.
12. Use `entityTransformer` to add non-sensitive metadata while preserving authorization/location.
13. Experiment with changing the collator schedule and confirm data update timing.
14. Test with a user lacking read permissions for a document and verify Search does not leak forbidden content/paths.
15. Record sample queries and evaluate result ordering quality.

Recording table:

| Item | Result to Verify | Notes |
| --- | --- | --- |
| Search frontend | `/search` and modal open cleanly | ... |
| Backend/engine | Queries return consistent results | ... |
| Catalog collator | Entities are indexed | ... |
| TechDocs collator | Documentation pages are indexed | ... |
| Custom filter | Owner/lifecycle filters work | ... |
| Result type | Selecting `runbooks` shows only runbooks | ... |
| Custom renderer | Result type renders with dedicated component | ... |
| Schedule | Index updates at configured frequency | ... |
| Security | No unauthorized data leaked to users | ... |

## 24. Checklist and Completion Criteria

Before deploying Search customizations to the portal, confirm:

- [ ] Search frontend and `SearchApi` are installed appropriately for the frontend system.
- [ ] Search backend has a search engine configured appropriately for the environment.
- [ ] Catalog and TechDocs collators are registered if searching both sources is required.
- [ ] Each custom collator has a stable type and documents containing at least `title`, `text`, and `location`.
- [ ] Collators handle pagination, timeouts, source errors, and safe logging.
- [ ] Schedules match source change rates; indexing jobs do not overlap.
- [ ] Production engine is appropriate; in-memory Lunr is not used in production clusters.
- [ ] Frontend filters match fields actually indexed and supported by the query translator.
- [ ] Metadata filters are distinguished from result type filters.
- [ ] New Frontend System uses `SearchFilterBlueprint`, `SearchFilterResultTypeBlueprint`, and `SearchResultListItemBlueprint` matching the installed version.
- [ ] Classic frontend uses Search context/components and preserves existing filter state.
- [ ] Custom renderer predicates match `result.type`; fallback renderers are ordered last.
- [ ] Custom transformers do not alter `authorization` or `location`; location is only customized via `locationTemplate`.
- [ ] Highlighting, page limits, and result ranking are evaluated with real queries.
- [ ] No secrets or unnecessary sensitive data are indexed.
- [ ] Backend enforces authorization; UI filters are not treated as a security boundary.
- [ ] Each result's `location` link points to a valid resource with access controls.
- [ ] Index schedules, stale results, engine performance, and collator errors have been verified.

Learners complete the topic **Search — Customizing Filters, Result Types, and Result Rendering** when they can explain Search architecture, configure engines/collators, design metadata filters, distinguish result types, create custom result renderers, and extend data sources with collators. This skill enables **DEVOPS_BACKSTAGE** to turn Catalog, TechDocs, and DevOps data into a unified, extensible, and access-controlled search experience.

## References

- [Backstage — Search Overview](https://backstage.io/docs/features/search/)
- [Backstage — Getting Started with Search](https://backstage.io/docs/features/search/getting-started/)
- [Backstage — Search Concepts](https://backstage.io/docs/features/search/concepts/)
- [Backstage — Search Engines](https://backstage.io/docs/features/search/search-engines/)
- [Backstage — Collators](https://backstage.io/docs/features/search/collators/)
- [Backstage — Writing Custom Collators](https://backstage.io/docs/features/search/custom-collators/)
- [Backstage — Search How-To Guides](https://backstage.io/docs/features/search/how-to-guides/)
- [Backstage — Integrating Search into a Plugin](https://backstage.io/docs/plugins/integrating-search-into-plugins/)
