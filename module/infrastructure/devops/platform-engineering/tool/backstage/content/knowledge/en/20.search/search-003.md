# Indexing Software Catalog and TechDocs

## Learning Objectives

After this lesson, you will be able to:

- Explain the role of Backstage Search and distinguish Search from a search engine.
- Describe the data flow from Catalog/TechDocs through collators and the indexer to the search engine.
- Install and register the Catalog collator and TechDocs collator in the backend.
- Understand how to choose Lunr, PostgreSQL, or Elasticsearch/OpenSearch for each environment.
- Configure indexing schedules and data filters.
- Explain the conditions for a TechDocs site to be included in the index.
- Customize metadata, write custom collators, and extend search results.
- Verify freshness, authorization, and common indexing errors.

## 1. Why Does a Developer Portal Need Indexing?

A developer portal is only truly useful when developers can find the right Component, API, or guide page at the moment they need it. If they have to open the Catalog and filter by each owner, or open individual TechDocs sites to look up an operational command, users still have to manually navigate the organization's structure.

Backstage Search creates a central search entry point for content across the portal. In the **DEVOPS_BACKSTAGE** module, the two most important data sources are:

- **Software Catalog:** entities such as Component, API, System, Resource, Domain, and Group.
- **TechDocs:** documentation pages generated from Markdown and linked to Catalog entities.

For example, when a user searches for `orders`, Search can return the `orders-api` Component, the service's API contract, and TechDocs pages explaining development or troubleshooting. Results can contain the title, matching content snippet, owner, document type, and a link opening the exact page.

Backstage Search is an integration layer between the Backstage application and a search engine. It provides mechanisms for collecting documents, indexing, querying, and rendering results; organizations can select the search engine and extend which data sources are searchable. [Search Overview](https://backstage.io/docs/features/search/)

## 2. Indexing Architecture

The indexing flow can be visualized as follows:

~~~mermaid
flowchart TD
    CAT[Software Catalog] --> CC[Catalog Collator]
    TD[TechDocs sites] --> TC[TechDocs Collator]
    EXT[External data sources] --> XC[Custom Collator]
    CC --> DOC[Search documents]
    TC --> DOC
    XC --> DOC
    DOC --> DEC[Decorators / transformers]
    DEC --> IDX[Search Indexer]
    IDX --> ENG[(Search Engine)]
    USER[Developer] --> UI[Search Page]
    UI --> API[Search Backend]
    API --> QT[Query Translator]
    QT --> ENG
    ENG --> API
    API --> UI
~~~

Each component has a distinct responsibility:

| Component | Role |
| --- | --- |
| **Collator** | Reads a data source and converts content into search documents |
| **Search document** | Represents a searchable item, containing at least title, text, and location |
| **Decorator/transformer** | Adds, modifies, or removes metadata during indexing |
| **Indexer** | Receives processed documents and writes them to the index |
| **Search engine** | Stores the index and executes queries |
| **Query translator** | Converts Backstage abstract queries into queries understood by the engine |
| **Scheduler** | Schedules collators to collect and rebuild indexes |
| **Search Page** | Accepts keywords, filters, result types, and displays results to users |

### 2.1. Documents and Indexes

A search document represents a discoverable item. For Catalog, a document can represent a Component or API. For TechDocs, a document typically represents a documentation page.

A basic document contains:

- `title`: display name of the item.
- `text`: content used for keyword matching and generating snippets.
- `location`: target URL or path when the user opens the result.

Collators can add metadata such as `kind`, `owner`, `lifecycle`, `namespace`, `type`, `path`, or `tags`. Each document type is stored in its corresponding index so queries can filter by type.

### 2.2. Collators and Decorators

Collators determine which sources are brought into Search. The Catalog collator fetches entities from the Catalog; the TechDocs collator fetches pages from eligible TechDocs sites. A custom collator can read data from other systems such as ADRs, wikis, or internal APIs.

Decorators sit between the document stream and the indexer. For instance, the Catalog collator knows a Component's owner but not the service's usage level. A decorator can add usage metrics or quality scores so results are ranked more helpfully.

Decorators can also remove metadata or filter documents. Therefore, clearly define which fields are searchable content, which are display metadata, and which serve authorization.

## 3. Installing the Search Backend

For a backend using PostgreSQL that needs to index both Catalog and TechDocs, install the following packages if the app does not already have them:

~~~bash
yarn --cwd packages/backend add \
  @backstage/plugin-search-backend \
  @backstage/plugin-search-backend-module-pg \
  @backstage/plugin-search-backend-module-catalog \
  @backstage/plugin-search-backend-module-techdocs
~~~

Register the plugin and modules in `packages/backend/src/index.ts`:

~~~ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-search-backend'));
backend.add(import('@backstage/plugin-search-backend-module-pg'));
backend.add(import('@backstage/plugin-search-backend-module-catalog'));
backend.add(import('@backstage/plugin-search-backend-module-techdocs'));

backend.start();
~~~

The Search backend provides the query API. The Search engine module provides how documents are stored and searched. The Catalog and TechDocs modules register their respective collators. In some template-generated apps, one or more modules may already be registered; check the current backend before adding them again.

## 4. Choosing a Search Engine

Backstage supports the following common options:

| Engine | Characteristics | When Suitable |
| --- | --- | --- |
| **Lunr** | In-memory, simple configuration, bundled with Search backend | Local development, demos, or quick verification |
| **PostgreSQL** | Uses Backstage's PostgreSQL database, no extra search cluster to operate | Small and medium portals wanting to reduce infrastructure services |
| **Elasticsearch / OpenSearch** | Dedicated search engine with scalability and query customization | Large portals needing to offload search traffic from the application database |

Lunr is useful during development, but Backstage does not recommend it for production. The PostgreSQL Search module requires PostgreSQL 12 or higher; current documentation marks PostgreSQL support as Community-supported. Current Search Engines documentation lists Elasticsearch 8.19+ and OpenSearch 1.x/2.x; check the compatibility matrix for your Backstage version and deployed engine before upgrading. [Search Engines](https://backstage.io/docs/features/search/search-engines/)

Example PostgreSQL connection configuration if Backstage does not yet have database configuration:

~~~yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: 5432
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
      database: backstage
~~~

PostgreSQL Search uses Backstage's database manager. Do not commit real connection details to the repository; use environment variables or a secret manager per deployment environment.

If using Elasticsearch/OpenSearch, configure the node and credentials according to the provider. Illustrative example:

~~~yaml
search:
  elasticsearch:
    provider: opensearch
    node: ${SEARCH_ENGINE_URL}
    auth:
      username: ${SEARCH_ENGINE_USERNAME}
      password: ${SEARCH_ENGINE_PASSWORD}
~~~

Provider names and configuration fields must match the installed engine module. With AWS OpenSearch or Elastic Cloud, separate provider/credential settings may be required per the respective module's documentation.

## 5. Indexing Software Catalog

The Catalog collator collects entities in the Software Catalog and converts them into search documents. Fields commonly useful for searching and filtering include:

- Entity name and description.
- Kind and namespace.
- Owner.
- Lifecycle.
- Component or API type.
- URL leading to the entity page in Backstage.

The Catalog collator can be registered via `@backstage/plugin-search-backend-module-catalog`. If adding manually:

~~~ts
backend.add(import('@backstage/plugin-search-backend'));
backend.add(import('@backstage/plugin-search-backend-module-catalog'));
~~~

### 5.1. Catalog Collator Schedule

The default schedule for the Catalog collator is once every 10 minutes. It can be changed in `app-config.yaml`:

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
~~~

`frequency` is the interval between runs; `timeout` limits how long an indexing run is allowed to take. `initialDelay` delays the first run when the backend has just started.

If the Catalog changes infrequently, you can increase the interval to reduce load. If metadata changes often and users need fast updates, you can shorten the interval, but you must measure indexing duration and load on the database/search engine.

### 5.2. Filtering Entities to Be Indexed

Not every portal wants to index every entity. For example, indexing only Components and APIs in production lifecycle:

~~~yaml
search:
  collators:
    catalog:
      filter:
        kind: ['component', 'api']
        spec.lifecycle: production
~~~

In this example, entities must satisfy `kind` being Component or API and `spec.lifecycle` being `production`.

A list of condition objects can be used to represent OR branches:

~~~yaml
search:
  collators:
    catalog:
      filter:
        - kind: ['api']
          spec.type: openapi
        - kind: ['component']
          spec.lifecycle: experimental
~~~

The example above indexes APIs with `spec.type: openapi` or Components with `spec.lifecycle: experimental`. Filter syntax is based on `EntityFilterQuery`; fields and values must match actual entity metadata.

Note: collator filters determine which entities are indexed. They are a search scope management tool and do not replace authorization. If a user is not permitted to read an entity, the backend must still enforce permission policies when returning results.

## 6. Indexing TechDocs

The TechDocs collator collects pages from TechDocs sites linked to Catalog entities. Unlike the Catalog collator, which indexes entities, the TechDocs collator helps users search content inside documentation, such as a deploy command, configuration variable name, or recovery procedure.

Important condition: by default, the TechDocs collator only considers Catalog entities with the `backstage.io/techdocs-ref` annotation. If a Component lacks this annotation, its site will not be indexed by the TechDocs collator by default.

Example `catalog-info.yaml`:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
  description: Orders management API
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-platform
~~~

The TechDocs site must be generated and accessible via the TechDocs configuration. The collator reads the generated content, creates documents for the pages, and stores metadata such as title, path, owner, lifecycle, and location.

### 6.1. Registering the TechDocs Collator

Add the module if the backend does not have it yet:

~~~ts
backend.add(import('@backstage/plugin-search-backend-module-techdocs'));
~~~

The default schedule for the TechDocs collator is also 10 minutes. It can be tuned independently from the Catalog:

~~~yaml
search:
  collators:
    techdocs:
      schedule:
        initialDelay:
          seconds: 90
        frequency:
          minutes: 10
        timeout:
          minutes: 15
~~~

Catalog and TechDocs have separate schedules because entity metadata update frequency can differ from documentation content frequency. For example, a Component owner rarely changes, whereas TechDocs may be updated after every documentation merge.

### 6.2. Additional Filtering for TechDocs Entities

By default, the collator already filters by the TechDocs annotation. If you need to restrict by kind, lifecycle, or a custom annotation, you can use the `techDocsCollatorEntityFilterExtensionPoint` to add filters from the Catalog API or an entity filter function.

Illustrative filtering example:

~~~ts
customCollatorFilter.setEntityFilterFunction((entities: Entity[]) =>
  entities.filter(entity =>
    entity.metadata.annotations?.['acme.io/docs-search'] === 'enabled',
  ),
);
~~~

The snippet above only illustrates the filter condition; you must register the Search backend module and extension point matching your installed package version. If using a custom annotation, standardize the schema and values across repositories.

## 7. Customizing Documents Before Indexing

Sometimes default metadata is not sufficient for the search experience. For example, users may want to filter Components by tier or TechDocs by topic group.

Default collator factories support transformers to add fields. For Catalog, you can use `entityTransformer`; for TechDocs, you can use `entityTransformer` and `documentTransformer`.

Example adding tags from a Catalog entity:

~~~ts
const catalogEntityTransformer = (entity: Entity) => ({
  ...defaultCatalogCollatorEntityTransformer(entity),
  tags: entity.metadata.tags ?? [],
});
~~~

Example adding tags from an entity to a TechDocs document:

~~~ts
const techDocsEntityTransformer = (entity: Entity) => ({
  tags: entity.metadata.tags ?? [],
});
~~~

When customizing, preserve the required default fields. A search document must still have valid title, text, and location. Do not use `entityTransformer` to modify `authorization`; `location` can only be customized via `locationTemplate`. This is an important restriction to avoid accidentally breaking links or result visibility policies. [Search How-To Guides](https://backstage.io/docs/features/search/how-to-guides/)

### 7.1. Decorators to Enrich Results

If additional data does not belong to Catalog or TechDocs, a decorator can fetch information from another source and attach it to documents before writing to the index. For example:

- Adding usage scores from an analytics system.
- Adding security certification status.
- Adding last updated date information.
- Normalizing internal tags or keywords.

Avoid adding frequently changing data to documents if synchronization is too costly. Weigh latency, fetch overhead, and how to handle unresponsive supplemental sources.

## 8. Writing a Custom Collator for Other Data Sources

Backstage Search can index data outside Catalog and TechDocs. For example, an organization may want to search Architecture Decision Records (ADRs) or runbooks stored in an internal API.

You can scaffold a module with the command:

~~~bash
yarn new --select search-collator-module
~~~

The template generates a backend module to register the collator and a collator factory to fetch data. Each yielded document must at minimum contain `title`, `text`, and `location`.

Condensed example:

~~~ts
import {
  DocumentCollatorFactory,
  IndexableDocument,
} from '@backstage/plugin-search-common';
import { Readable } from 'node:stream';

export class RunbookCollatorFactory implements DocumentCollatorFactory {
  public readonly type = 'runbooks';

  async getCollator(): Promise<Readable> {
    return Readable.from(this.execute());
  }

  async *execute(): AsyncGenerator<IndexableDocument> {
    const response = await fetch('https://internal-api.example/runbooks');
    if (!response.ok) {
      throw new Error('Runbook API failed: ' + response.status);
    }

    const runbooks = (await response.json()) as Array<{
      id: string;
      title: string;
      body: string;
    }>;

    for (const runbook of runbooks) {
      yield {
        title: runbook.title,
        text: runbook.body,
        location: '/runbooks/' + runbook.id,
      };
    }
  }
}
~~~

This core snippet illustrates yielding documents; a real module also needs factory registration, logger, endpoint configuration, run schedule, and credential handling. For large sources, use cursor-based pagination instead of loading all data into memory. [Writing Custom Collators](https://backstage.io/docs/features/search/custom-collators/)

## 9. Configuring the Search Frontend

In the new frontend system, install:

~~~bash
yarn --cwd packages/app add @backstage/plugin-search @backstage/plugin-search-react
~~~

The Search plugin provides the `/search` page, sidebar navigation item, and search modal. When the corresponding Catalog and TechDocs plugins are installed, the frontend automatically discovers result list items such as `CatalogSearchResultListItem` and `TechDocsSearchResultListItem`.

The Search page can combine:

- A search bar for entering keywords.
- Filters by document type or metadata.
- A result list displaying title, text snippet, and link.
- Pagination to navigate across multiple pages of results.

Search Context maintains the state of keywords, filters, document types, results, and page cursor. Components like `SearchBar`, `SearchFilter`, and `SearchResult` share this context to update the UI.

### 9.1. Filters and Result Types

Users can narrow results by type, such as viewing only Catalog entities or only TechDocs. The new frontend system supports extension points to register custom filters using `SearchFilterBlueprint` or `SearchFilterResultTypeBlueprint`.

If a dedicated UI is needed for a document type, you can create a `SearchResultListItemBlueprint` and use a predicate checking `result.type`. For example, the `runbooks` result type can display a warning icon, owner, and runbook path.

For apps still using the old frontend system, configuring the Search page and components differs from the new frontend system instructions. Follow the documentation suited to your app's frontend system. [Getting Started with Search](https://backstage.io/docs/features/search/getting-started/)

## 10. Indexing Schedule, Freshness, and Operations

Backstage Search rebuilds indexes on a schedule. It is not an instant update mechanism per repository change. If the Catalog collator runs every 10 minutes, an owner change may not appear in Search immediately after merge or ingestion.

Operational metrics to monitor:

| Metric/Phenomenon | Meaning |
| --- | --- |
| Collator runtime | Whether the data source is growing rapidly |
| Yielded document count | Whether entities or documentation pages are being missed |
| Indexing duration | Whether the search engine is under heavy load |
| Last successful run | Whether the index is stale |
| Timeouts/failures | Whether the collator fetches all data before timing out |
| Index size | Whether document counts and metadata are growing abnormally |

When running multiple Search backend nodes, use a scheduler with distributed coordination to prevent overlapping indexing runs. With in-memory Lunr, multiple nodes can hold independent indexes; use a non-distributed scheduler or an appropriate non-distributed database to maintain consistency, or switch to an engine with shared storage.

With Elasticsearch, each indexing run creates a new index and moves the alias to the new index upon success. The engine retains both the current index and the previous index for a period so in-flight queries can finish. Therefore, allocate storage capacity for multiple indexes during refresh windows.

## 11. Authorization and Sensitive Data in Search

Search results can display document titles, snippets, and locations. If a document is access-restricted, ensure search results adhere to the same policy. Hiding a link in the frontend is not enough to protect data if the API still returns the content.

Search documents have an optional `authorization` field with `resourceRef`. This field provides a resource identifier for Search to determine which users can see the result. Both Catalog and TechDocs document types can carry this authorization metadata.

When writing custom collators or transformers:

- Determine whether documents require resource authorization attached.
- Do not remove or overwrite `authorization.resourceRef` on protected documents.
- Do not put secrets, tokens, passwords, or sensitive operational details into `text`.
- Test with both authorized and unauthorized users.
- Test the Search API directly, not just the UI.

Catalog and TechDocs transformers are restricted from modifying `authorization`. If you need to change how results are controlled, design the permission policy and resource reference properly at the document creation layer instead of modifying authorization metadata in a transformer. [CatalogEntityDocument API](https://backstage.io/api/next/interfaces/_backstage_plugin-catalog-common.index.CatalogEntityDocument.html) · [TechDocsDocument API](https://backstage.io/api/next/interfaces/_backstage_plugin-techdocs-node.TechDocsDocument.html)

## 12. Common Errors and Troubleshooting

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| No Catalog results | Catalog collator not registered or filter excludes entities | Check backend module and `search.collators.catalog.filter` |
| No TechDocs results | Entity missing `backstage.io/techdocs-ref` or site not generated/published | Check annotation, TechDocs site, and collator logs |
| New content not appearing | Collator hasn't reached scheduled run or last run failed | Check schedule, timeout, and indexing logs |
| Duplicate results | Multiple collators indexing the same source or unstable document IDs | Review registered modules and document identification rules |
| Search backend cannot connect to engine | Wrong URL, credentials, network, or engine version | Check config, secrets, and compatibility |
| Search works locally but slow in production | Using in-memory Lunr or index too large | Choose a production engine and measure indexing time |
| Some TechDocs pages not indexed | TechDocs entity filter or incomplete source site | Check annotation, filter extension, and site build |
| Filter returns wrong entities | Wrong path or data type in EntityFilterQuery | Cross-check Catalog entity and filter syntax |
| Result link opens wrong page | Incorrect `location` generated in transformer/collator | Check `location` and `locationTemplate` |
| Unauthorized user sees snippets | Missing authorization metadata or policy not applied to Search | Check `authorization.resourceRef`, Permission Framework, and API response |
| Multiple backend nodes have different indexes | Using in-memory Lunr with unsuitable scheduler | Use non-distributed scheduler/database or a shared engine |

## 13. End-to-End Practice Workflow

Perform with a Component named `orders-api`:

1. Register the Component in the Catalog with a valid owner and lifecycle.
2. Add the `backstage.io/techdocs-ref` annotation.
3. Confirm the TechDocs site is generated and openable in the Reader.
4. Install the Search backend, engine, and the two Catalog/TechDocs collators.
5. Install the Search frontend and open `/search`.
6. Trigger or wait for the first indexing schedule.
7. Search for `orders-api` and confirm the Catalog entity appears.
8. Search for a term present only in a TechDocs page and confirm the corresponding page appears.
9. Modify the description or documentation content.
10. Wait for the collator to run again and confirm the new results.
11. Try filtering by document type, owner, or lifecycle.
12. Test with an authorized user and an unauthorized user if the Permission Framework is enabled.

The expected outcome is that users can find both the entity and documentation content from a single Search page, results have valid links, and updates appear according to the indexing schedule.

## 14. Hands-On Exercises

### Exercise A — Register the Two Default Collators

A Backstage backend already has PostgreSQL but does not yet index Catalog and TechDocs.

Requirements:

1. Install Search backend, PostgreSQL module, Catalog collator, and TechDocs collator.
2. Register the modules in `createBackend()`.
3. Explain the role of each module.
4. Confirm the Search frontend can query both document types.

### Exercise B — Choosing Catalog Filters

The portal has many experimental entities, but the Search page should only show production Components and OpenAPI APIs.

Requirements:

1. Write `search.collators.catalog.filter`.
2. Explain the difference between AND conditions within one object and OR across objects in the filter array.
3. Confirm excluded entities are omitted from the index while remaining in the Catalog.
4. Explain why filters do not replace authorization.

### Exercise C — Diagnosing Missing TechDocs

A Component is in the Catalog, but searching does not return its documentation pages.

Requirements:

1. Check the `backstage.io/techdocs-ref` annotation.
2. Check whether the site has been generated/published.
3. Check the TechDocs collator and its run schedule.
4. Check custom entity filters if present.
5. Propose how to verify documents have been indexed.

### Exercise D — Customizing Result Metadata

The Platform team wants to search Components by tag and prioritize services with high usage.

Requirements:

1. Use `entityTransformer` to add tags.
2. Propose a decorator fetching usage scores from an analytics system.
3. Preserve required fields and authorization metadata.
4. Design how to handle an unresponsive analytics API.

### Exercise E — Writing a Custom Collator

Runbooks reside in an internal API and need to be searchable alongside TechDocs.

Requirements:

1. Create a module using `yarn new --select search-collator-module`.
2. Write a collator yielding documents with title, text, and location.
3. Add pagination, timeout, and logging.
4. Create a result list item for the custom `type`.
5. Test access permissions and result links.

## 15. Key Takeaways

Backstage Search connects data sources with a search engine through collators and the indexer. The Catalog collator indexes entities; the TechDocs collator indexes pages belonging to entities with the `backstage.io/techdocs-ref` annotation. Decorators and transformers enrich metadata, the scheduler keeps indexes updated on a schedule, and the frontend provides queries, filters, and result lists.

Choose a search engine suited to scale, configure separate schedules per collator, verify TechDocs annotations, and preserve authorization metadata when customizing documents. When indexing and permissions are designed together, developers can find the right services and guides in the developer portal while maintaining organizational access boundaries.

## Official Reference Documentation

- [Backstage Search Overview](https://backstage.io/docs/features/search/)
- [Getting Started with Search](https://backstage.io/docs/features/search/getting-started/)
- [Search Concepts](https://backstage.io/docs/features/search/concepts/)
- [Search Engines](https://backstage.io/docs/features/search/search-engines/)
- [Collators](https://backstage.io/docs/features/search/collators/)
- [Writing Custom Collators](https://backstage.io/docs/features/search/custom-collators/)
- [Search How-To Guides](https://backstage.io/docs/features/search/how-to-guides/)
- [CatalogEntityDocument API](https://backstage.io/api/next/interfaces/_backstage_plugin-catalog-common.index.CatalogEntityDocument.html)
- [TechDocsDocument API](https://backstage.io/api/next/interfaces/_backstage_plugin-techdocs-node.TechDocsDocument.html)
