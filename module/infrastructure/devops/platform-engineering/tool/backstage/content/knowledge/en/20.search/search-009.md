# Troubleshooting Failed Indexing, Missing Results, or Broken Result Links

> **Module:** DEVOPS_BACKSTAGE  
> **Chapter:** Search  
> **Objective:** Diagnose and resolve Backstage Search issues: collators not running, documents not being indexed, missing or stale search results, queries returning wrong data, and links opening nonexistent pages. This lesson applies to Software Catalog, TechDocs, and custom search collators in a developer portal.

## 1. Understand the Data Flow Before Fixing Errors

Backstage Search provides an integration layer between the search UI, indexers, and search engine. It does not inherently know all content in the portal. Every data source must have a collator providing documents to index; decorators can add or filter metadata; indexers write documents to the search engine; and the query backend translates user queries into engine-appropriate queries.

An indexed document typically contains at least:

- `title`: result title.
- `text`: searchable content and displayed snippet.
- `location`: target URL when a user opens the result.
- `type` and additional metadata: document classification, owner, namespace, tags, or collator-specific data.

Overall flow:

~~~mermaid
flowchart LR
  Catalog["Software Catalog"]
  TechDocs["TechDocs storage<br/>search index"]
  Source["External sources<br/>API / Wiki"]
  Collators["Collators"]
  Decorators["Decorators / transformers"]
  Indexer["Indexer"]
  Engine[("Search engine<br/>Lunr / Postgres / Elasticsearch")]
  Query["Search backend<br/>query + filters"]
  UI["Search page<br/>result items"]

  Catalog --> Collators
  TechDocs --> Collators
  Source --> Collators
  Collators --> Decorators --> Indexer --> Engine
  Engine --> Query --> UI
~~~

Therefore, when a document does not appear, pinpoint which stage dropped it: the source lacks data, the collator fails to collect it, the indexer fails to write it, the query filters it out, or the UI fails to render it properly.

Backstage currently uses scheduled indexing and bulk index rebuilds. The Search architecture does not target event-driven sync or per-document immediate updates on source change. Refer to Search Architecture and Search Concepts in Backstage documentation.

## 2. Classify Symptoms Before Investigating

| Symptom | Area to Check First |
| --- | --- |
| Search page does not open or all queries fail | Frontend routes, Search backend, search engine, and authentication |
| No results from one source | Backend module/collator, run schedule, and filters |
| Catalog entity exists in Catalog but not in Search | Catalog collator, filters, index task, and query filters |
| TechDocs opens but content is unsearchable | `techdocs-ref` annotation, TechDocs search index, TechDocs collator, and indexing schedule |
| Only some pages of a source are missing | Pagination, per-page API errors, filters, or content missing from document text |
| Results appear slowly | Scheduler cadence and source build/publish time |
| Results have right title but stale content | Source not republished or collator hasn't finished rebuild |
| Results have 404 links | `location`, `locationTemplate`, entity identity, or frontend routes |
| Results vanish only when filter is enabled | Query type/filter, access permissions, or custom frontend |
| Duplicate results | Custom collator, document identity, or non-unique `batchKeyField` |

Do not start by deleting indexes or swapping search engines. First verify the data source and identify the exact missing document type.

## 3. Check the Search Backend and Collator Modules

The Search backend and each source integration are separate packages. Installing the Search backend without the Catalog or TechDocs module prevents those respective sources from being indexed.

For backends using the new backend system, modules are typically registered like this:

~~~typescript
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-search-backend'));
backend.add(import('@backstage/plugin-search-backend-module-pg'));
backend.add(import('@backstage/plugin-search-backend-module-catalog'));
backend.add(import('@backstage/plugin-search-backend-module-techdocs'));

backend.start();
~~~

Required packages in backend dependencies:

~~~bash
yarn --cwd packages/backend add @backstage/plugin-search-backend
yarn --cwd packages/backend add @backstage/plugin-search-backend-module-pg
yarn --cwd packages/backend add @backstage/plugin-search-backend-module-catalog
yarn --cwd packages/backend add @backstage/plugin-search-backend-module-techdocs
~~~

If using Elasticsearch/OpenSearch, register the corresponding engine module instead of the Postgres module. If using the Postgres engine, Backstage's database must meet the version supported by Search.

In the frontend, the Search page and result item extensions must also be installed properly. In the new frontend system, Catalog and TechDocs result extensions are automatically discovered when their corresponding plugins are installed. With the old frontend system, verify wiring per that architecture's documentation.

~~~text
packages/backend/src/index.ts
  ├── @backstage/plugin-search-backend
  ├── Search engine module
  ├── @backstage/plugin-search-backend-module-catalog
  ├── @backstage/plugin-search-backend-module-techdocs
  └── Custom collator modules

packages/app
  ├── @backstage/plugin-search
  ├── @backstage/plugin-search-react
  ├── Catalog result item extension
  └── TechDocs result item extension
~~~

After checking packages, inspect backend startup logs to confirm modules are loaded. If a package is missing, imported incorrectly, or not added to the backend, the collator will not register with the Search index.

## 4. Verify Source Data Before Checking the Index

### 4.1. For Software Catalog

Look up the entity in the Catalog first. Confirm:

- The entity has been ingested and appears in the Catalog.
- `kind`, `metadata.namespace`, and `metadata.name` are accurate.
- Metadata `title`, `description`, `tags`, and `spec` are populated.
- The entity is not in a processing error state.
- Source Location and the repository containing the descriptor remain readable.

The Catalog collator only indexes entities returned by the Catalog API. If an entity does not yet exist in the Catalog, Search cannot synthesize results for it.

### 4.2. For TechDocs

Check that the entity has the documentation source annotation:

~~~yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:.
~~~

The TechDocs collator defaults to selecting only entities with `backstage.io/techdocs-ref`. If the annotation is missing, has a bad path, or the entity has not been ingested by the Catalog, documentation will not be collected by the collator.

Next, open TechDocs from the entity and verify pages have been built/published. If the site is unpublished, or the site's search index has not been generated, the Search collator has no new data to index.

### 4.3. For External Sources

For Wikis, ADRs, GitHub Discussions, or custom sources:

- Call the source API using the exact credentials used by the backend.
- Confirm records exist and the integration account has read permissions.
- Check pagination, filters, and archived/deleted statuses.
- Confirm the endpoint returns complete searchable content.
- Check source rate limits and timeouts.

Isolate source system failures from Search failures. If the source API already returns incomplete data, swapping the search engine will not fix it.

## 5. Check Indexing Schedules and Collator Timeouts

Catalog and TechDocs collators run every 10 minutes by default. Each source can use its own schedule in `app-config.yaml`.

Configuration example:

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
          minutes: 15
~~~

Meaning:

- `initialDelay`: wait time before the first run.
- `frequency`: interval between indexing runs.
- `timeout`: time limit for a single run.

If a source has many entities or large documents, an overly short timeout can prevent indexing from completing. Check actual duration in logs, then adjust `timeout` and `frequency` to match load.

Search rebuilds indexes on a schedule and does not guarantee content appears immediately when a Catalog entity or TechDocs site changes. After updating a source, wait for one successful collator run. If results remain stale across multiple cycles, investigate task errors instead of continually lowering `frequency`.

### 5.1. When Running Multiple Backend Replicas

A distributed scheduler can coordinate indexing runs across multiple backend nodes. If using in-memory Lunr across multiple replicas, each process can hold its own in-memory index and result states will diverge.

Lunr is suitable for development or testing, though Backstage documentation does not recommend it for production. For multi-replica deployments, prefer Postgres or Elasticsearch/OpenSearch with a properly configured scheduler/storage.

## 6. Check Catalog Collator Filters

The Catalog collator indexes entities in the Catalog by default. If `search.collators.catalog.filter` is configured, entities not matching the filter are excluded from the index.

Example indexing only Components and APIs in `production` lifecycle:

~~~yaml
search:
  collators:
    catalog:
      filter:
        kind:
          - Component
          - API
        spec.lifecycle: production
~~~

Within a single filter object, conditions combine with AND. When configuring a list of filter objects, each object is an OR branch.

Example indexing OpenAPI APIs or experimental Components:

~~~yaml
search:
  collators:
    catalog:
      filter:
        - kind:
            - API
          spec.type: openapi
        - kind:
            - Component
          spec.lifecycle: experimental
~~~

When an entity is missing, compare it directly against the filter:

1. Check whether `kind` matches.
2. Check `spec.lifecycle`, `spec.type`, and metadata used in the filter.
3. Check case sensitivity of `kind` values.
4. Verify the filter is under the right `search.collators.catalog` key.
5. Check effective runtime configuration, including environment-specific config override files.

Do not remove filters merely to make results appear if the filter expresses a product policy. Fix wrong conditions or include the entity in the permitted indexing scope.

## 7. Check the TechDocs Collator and Documentation Search Index

The TechDocs collator collects documentation from entities having `backstage.io/techdocs-ref`. The module can be registered as follows:

~~~typescript
const backend = createBackend();

backend.add(import('@backstage/plugin-search-backend'));
backend.add(import('@backstage/plugin-search-backend-module-techdocs'));

backend.start();
~~~

Common causes:

- Entity lacks `backstage.io/techdocs-ref`.
- Annotation points to an invalid directory or repository.
- TechDocs build failed or site was not published.
- Markdown content changed, but CI hasn't regenerated/republished.
- The site's search index was generated from an older build.
- TechDocs collator is further filtered by an internal extension.
- Backend cannot read storage or the Catalog API.

The TechDocs collator can be further restricted via `techDocsCollatorEntityFilterExtensionPoint`. If the organization has registered this extension, inspect both Catalog API filters and the custom entity filter function.

Custom filter example:

~~~typescript
customCollatorFilter.setEntityFilterFunction(entities =>
  entities.filter(
    entity => entity.metadata.annotations?.['platform.example.com/search-enabled'] === 'true',
  ),
);
~~~

This is an illustrative example of an internal filter. If the filter is active in the backend, an entity must carry the matching annotation to be included in the TechDocs indexing set.

For a specific page, verify the file exists in the published site, the site's search index contains that page, and the page path did not change. Rebuild TechDocs first, then allow the TechDocs collator to complete a successful run.

## 8. Check Custom Collators and Data Source Pagination

A custom collator must produce documents with complete `title`, `text`, and `location`. Missing any of these fields can render results invalid or unopenable.

Example checking responses and iterating through all API pages:

~~~typescript
private async *execute(): AsyncGenerator<IndexableDocument> {
  let cursor: string | undefined;

  do {
    const url = cursor
      ? this.baseUrl + '/documents?cursor=' + encodeURIComponent(cursor)
      : this.baseUrl + '/documents';

    const response = await fetch(url);

    if (!response.ok) {
      throw new Error('Source API failed with status ' + response.status);
    }

    const page = await response.json();

    for (const item of page.items) {
      yield {
        title: item.title,
        text: item.body,
        location: '/internal-docs/' + encodeURIComponent(item.id),
      };
    }

    cursor = page.nextCursor;
  } while (cursor);
}
~~~

Errors to look for:

- Reading only the first page and stopping.
- Failing to follow `nextCursor` or continuation tokens.
- Using a small page size without looping across pages.
- Encountering an HTTP error and returning an empty list.
- Skipping records due to wrong field mapping.
- `title`, `text`, or `location` being undefined/empty.
- `location` built from an old slug or unstable ID.
- Using a `type` different from what the frontend result extension expects.

Do not catch errors and return `[]` when the source actually failed. Log the necessary context and let the indexing task fail clearly; turning errors into a successful indexing run with empty data makes detecting and investigating missing indexes harder.

For large datasets, use cursor-based pagination instead of loading all records into memory. Test edge cases including a final page without `nextCursor`, empty pages, and mid-run source errors.

## 9. Check Decorators, Transformers, and Document Metadata

A decorator is a transform stream sitting between the collator and the indexer. It can enrich metadata, filter documents, or append extra documents. A buggy decorator can drop documents even when the collator collected them properly.

For Catalog and TechDocs, `entityTransformer` or `documentTransformer` can customize indexed data. Example adding tags from a Catalog entity:

~~~typescript
const techDocsEntityTransformer = (entity: Entity) => ({
  tags: entity.metadata.tags ?? [],
});
~~~

When customizing, retain required default fields. If a transformer returns a new object omitting `title`, `text`, or `location`, the document will no longer have a valid structure.

There are two key restrictions:

- `authorization` cannot be modified via `entityTransformer`.
- `location` cannot be modified via `entityTransformer`; use `locationTemplate` to alter result URLs.

If a transformer only handles one `kind`, ensure the fallback branch still returns the default document. Also inspect custom decorators because they may filter out documents after the collator produced them.

## 10. Check the Search Engine and Indexer Errors

Backstage's supported engines include Lunr, Postgres, and Elasticsearch/OpenSearch. Verify the active engine in `packages/backend/src/index.ts`, installed packages, and runtime configuration.

| Engine | Things to Check |
| --- | --- |
| Lunr | Process memory, backend replicas, and scheduler |
| Postgres | DB connectivity, migrations, permissions, and query load |
| Elasticsearch | Cluster health, bulk indexing, thread pools, and authentication |
| OpenSearch | Endpoint, authentication, index permissions, and bulk requests |

Current Search documentation requires Postgres 12 or higher; Elasticsearch/OpenSearch documentation lists Elasticsearch from 8.19 and OpenSearch 1.x/2.x. Cross-check your Backstage version against the current compatibility matrix.

### 10.1. Elasticsearch/OpenSearch Returns 429 During Bulk Indexing

A small cluster may not handle the default batch of 1000 documents and return:

~~~text
429 Too Many Requests
/_bulk
~~~

Backstage lets you lower `search.elasticsearch.batchSize`:

~~~yaml
search:
  elasticsearch:
    batchSize: 100
~~~

Lowering batch size eases pressure on thread pools and memory, at the trade-off of more bulk requests. Tune based on logs and cluster capacity; do not pick one fixed value for every environment.

### 10.2. Check batchKeyField

Elasticsearch generates `_id` automatically for each document by default. If `batchKeyField` is configured, that field's value must be unique across the document set. If multiple documents share the same key, later documents can overwrite earlier ones.

Only set `batchKeyField` when stable identification is truly needed and uniqueness is verified. Do not use `title` as the key if multiple pages or entities can share titles.

### 10.3. Postgres Slow When Generating Highlights

Postgres Search can use `ts_headline` to generate highlighted snippets. If queries are slow and logs show the cost lies in highlighting, this feature can be disabled:

~~~yaml
search:
  pg:
    highlightOptions:
      useHighlight: false
~~~

Disabling highlights changes how snippets render; it does not fix collator errors or increase indexed document counts.

## 11. Distinguish Indexing Errors from Query and UI Filter Issues

A document may already be in the index yet fail to appear on the Search page due to query or filter settings.

Check in order:

1. Does the keyword appear in the document's `title` or `text`?
2. Does the Search page have filters for `type`, `kind`, `owner`, or `lifecycle`?
3. Does the query restrict document types?
4. Is an internal filter extension excluding the document?
5. Does the current user have permission to view the document?
6. Is the result on a later page due to pagination?
7. Does the query translator interpret special characters, Vietnamese diacritics, or phrases as expected?

Search context manages `term`, `filters`, `types`, `results`, and page cursor. The Search UI also supports filter extensions and result type filters. Therefore, try the same query with minimal filters before concluding the index is missing data.

If the backend query returns documents but the UI fails to render them, inspect the result item extension:

~~~typescript
const docsResultItem = SearchResultListItemBlueprint.make({
  name: 'internal-docs-result',
  params: {
    predicate: result => result.type === 'internal-docs',
    component: async () => {
      const { InternalDocsResultItem } = await import('./components');
      return InternalDocsResultItem;
    },
  },
});
~~~

`result.type` must match the `type` provided by the collator. When multiple result item extensions exist, the first matching predicate is used; a fallback extension without a predicate should be placed after specialized extensions.

## 12. Fixing Broken Catalog and TechDocs Result Links

Every search document has a `location`, the URL opened when a user selects a result. If `location` no longer matches current routes, the result can still be found, yet clicking it leads to a 404 or the wrong entity.

Defaults:

| Source | Default locationTemplate |
| --- | --- |
| Catalog | /catalog/:namespace/:kind/:name |
| TechDocs | /docs/:namespace/:kind/:name/:path |

Example reconfiguring Catalog location:

~~~yaml
search:
  collators:
    catalog:
      locationTemplate: '/catalog/:namespace/:kind/:name'
~~~

Example configuring TechDocs location:

~~~yaml
search:
  collators:
    techdocs:
      locationTemplate: '/docs/:namespace/:kind/:name/:path'
~~~

Only change the template when actual frontend routes have changed. Placeholders must match the document's `namespace`, `kind`, `name`, and `path`. Do not point all results to a generic page as that breaks opening the specific entity or documentation page.

### 12.1. Why Not Modify location in entityTransformer?

`entityTransformer` is for customizing metadata and searchable content. Backstage disallows changing `location` in transformers; `locationTemplate` is the configuration point controlling URLs for Catalog/TechDocs collators.

If frontend routes changed:

1. Confirm the new route exists and works when opened directly.
2. Check `locationTemplate` matching the result source.
3. Verify `namespace`/`kind`/`name` or `path` accuracy.
4. Let the collator run again so documents are regenerated with the new `location`.
5. Open both an older result and a new result to verify.

### 12.2. Entity Renamed or Namespace Changed

Catalog entity identity consists of `kind`, `namespace`, and `name`. When an entity changes name or namespace, its result URL changes as well. Check the source descriptor and current Catalog entity, then let the Catalog collator rebuild the index.

If the link points to the right entity yet the page still returns 404, check Catalog routes, entity refs, and access permissions. If only TechDocs links are broken, check the page path in the published site and the TechDocs collator's `locationTemplate`.

### 12.3. TechDocs Path Changed

When Markdown files are renamed or moved to another directory, TechDocs must be rebuilt/republished. The TechDocs site's search index must also be updated. Only then can the TechDocs collator create documents with the new path.

If Markdown content is edited without republishing the site, Search still reads from the old site version. If the new site is published yet Search still points to the old path after multiple cycles, inspect the TechDocs collator task, location template, and indexer status.

## 13. Checking Authorization and Sensitive Data

Search can contain documents from Catalog, TechDocs, and external sources. Do not treat a queryable document as proof that every user is allowed to read the source content.

When using the permission framework:

- Verify document `authorization` metadata and resource references.
- Do not strip `authorization` metadata in custom transformers.
- Do not use frontend filters as a security boundary.
- Do not feed confidential documents into a public collator without a corresponding authorization mechanism.
- Test results with both authorized and unauthorized users.
- Verify permission changes after source entities or documents are updated.

`authorization` is dedicated Search document metadata and cannot be modified via `entityTransformer`. If you need to change access policies, update the appropriate permission/collator configuration rather than trying to overwrite this field in a transformer.

## 14. Layered Troubleshooting Workflow

Use the following runbook to avoid modifying multiple components simultaneously:

~~~mermaid
flowchart TD
  Start["Missing results or broken links"]
  Source{"Source has valid data?"}
  Module{"Module + collator registered?"}
  Task{"Most recent indexing run succeeded?"}
  Index{"Document in index/query?"}
  UI{"Query/filter/UI excluding results?"}
  Link{"location matches route?"}
  FixSource["Fix Catalog / TechDocs / external source"]
  FixCollator["Fix package, filter, schedule, or transformer"]
  FixEngine["Fix connection, permissions, batch size, or engine"]
  FixQuery["Fix query filter / type / renderer"]
  FixLocation["Fix locationTemplate or route"]
  Verify["Wait for successful rebuild and re-verify"]
  Start --> Source
  Source -->|No| FixSource
  Source -->|Yes| Module
  Module -->|No| FixCollator
  Module -->|Yes| Task
  Task -->|No| FixCollator
  Task -->|Yes| Index
  Index -->|No| FixEngine
  Index -->|Yes| UI
  UI -->|Has issue| FixQuery
  UI -->|OK| Link
  Link -->|Wrong| FixLocation
  Link -->|Right| Verify
  FixSource --> Verify
  FixCollator --> Verify
  FixEngine --> Verify
  FixQuery --> Verify
  FixLocation --> Verify
~~~

Detailed check sequence:

1. Record the failing query, user, filters, type, and URL.
2. Verify the source in Catalog/TechDocs/external system.
3. Verify the module and collator are registered.
4. Check scheduler cadence, timeout, and most recent run.
5. Read logs for source, credential, pagination, or indexer errors.
6. Confirm documents have `title`/`text`/`location` fields.
7. Check engine and query/filters.
8. Check result item extensions.
9. Check `location` URLs and frontend routes.
10. After fixing, wait for a completed indexing run and re-test.

## 15. Hands-On Exercise: Restoring TechDocs Search for Payments API

### Scenario

Payments API's TechDocs page opens normally, yet Search cannot find the `operations/runbook.md` page. Some older results still open nonexistent URLs after the team restructured documentation.

### Step 1 — Check the Catalog Entity

Verify the entity has the annotation:

~~~yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:.
~~~

Confirm the entity exists in the Catalog and the annotation points to the right repository/path.

### Step 2 — Check the Published Site

- Confirm CI built/published after the restructuring.
- Verify the site output contains the new runbook page.
- Verify the TechDocs search index contains an entry for the new page.
- Open the page directly from TechDocs to verify.

### Step 3 — Check the TechDocs Collator

- Backend includes `@backstage/plugin-search-backend-module-techdocs`.
- Collator has a schedule and is not timing out.
- No custom filter excludes Payments API.
- No errors reading TechDocs storage or the Catalog API.

### Step 4 — Check Result URLs

Ensure the location template matches frontend routes:

~~~yaml
search:
  collators:
    techdocs:
      locationTemplate: '/docs/:namespace/:kind/:name/:path'
~~~

If the app uses custom routes, update the template accordingly. Do not change `location` in `entityTransformer`.

### Step 5 — Verify After Indexing

- Run a query with minimal type filters.
- Search for the Runbook title and a distinctive phrase in its body.
- Open the new result and confirm the path no longer returns 404.
- Verify stale results disappear after a successful rebuild.
- Test with authorized and unauthorized accounts if the documentation is protected.

### Test Matrix

| Case | Expected Outcome |
| --- | --- |
| Entity without `techdocs-ref` | Not collected by TechDocs collator |
| Entity with valid annotation | Included in entity set to index |
| Site not yet republished | Search lacks new content |
| Site has new runbook page and search index | Page collected by collator |
| Collator runs successfully | Documents written to search engine |
| Unrestricted type filter | Result appears if keywords match |
| New route and valid `locationTemplate` | Click opens right page |
| Wrong `locationTemplate` | Result searchable but click hits wrong route |
| Collator timeout | Indexing task reports error and needs investigation |
| Search backend user lacks permissions | Results restricted per permission policy |

## 16. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| No Catalog results | Missing Catalog collator or entity absent from Catalog | Register module and check Catalog first |
| Only production Components visible | Catalog filter restricts lifecycle | Inspect `search.collators.catalog.filter` |
| No TechDocs results | Missing module or missing `techdocs-ref` | Check annotation and TechDocs collator |
| Stale TechDocs content | Site not built/published or collator hasn't re-run | Publish new site then check indexing run |
| Missing subset of records from external API | Incomplete pagination handling | Loop until cursor/continuation token ends |
| Index task times out | Timeout too low or source/engine processing slow | Check logs, optimize batch/pagination, and adjust timeout |
| Elasticsearch returns 429 | Bulk batch exceeds thread pool capacity | Reduce `search.elasticsearch.batchSize` |
| Duplicate or dropped documents | `batchKeyField` not unique | Use a stable unique key or remove setting |
| Results missing only when filter enabled | Query type/filter or permissions exclude results | Test minimal query and check policy |
| Results do not render | Result item predicate does not match `type` | Align `type` between collator and frontend extension |
| Clicking Catalog returns 404 | `locationTemplate` mismatches route or stale entity ref | Check Catalog route and namespace/kind/name |
| Clicking TechDocs returns 404 | Page path changed or wrong location template | Publish site, check page path, and check template |
| Old results persist after route change | No new successful rebuild yet | Check scheduler and collator errors |
| Lunr returns inconsistent results across replicas | Each backend node maintains separate in-memory index | Use a production-grade engine and consistent scheduler config |
| Postgres queries slow when highlighting | `ts_headline` consumes heavy resources | Evaluate `highlightOptions.useHighlight` |
| Search page errors while engine healthy | Frontend plugin/API/filter issue | Check `SearchApi`, routes, extensions, and network |

## 17. Search Operations Checklist

- [ ] Search backend is installed and registered in the backend app.
- [ ] Engine module matches active configuration and database.
- [ ] Catalog collator is registered.
- [ ] TechDocs collator is registered if the portal needs documentation search.
- [ ] Custom collators are registered and scheduled.
- [ ] Catalog filters do not inadvertently exclude searchable entities.
- [ ] TechDocs entities carry `backstage.io/techdocs-ref`.
- [ ] TechDocs sources have built/published the latest versions.
- [ ] Scheduler frequency and timeout fit indexing duration.
- [ ] Logs show the most recent indexing run completed.
- [ ] Custom collators handle full pagination and check HTTP errors.
- [ ] Every document has valid `title`, `text`, and `location`.
- [ ] Transformers preserve required fields and do not drop documents unintentionally.
- [ ] `authorization` is handled according to permission policies.
- [ ] Elasticsearch/OpenSearch shows no bulk 429 or cluster errors.
- [ ] Postgres version and connection are valid.
- [ ] In-memory Lunr is not used as a production search engine.
- [ ] `locationTemplate` matches Catalog/TechDocs routes.
- [ ] Result item predicates match document types.
- [ ] Query types, filters, and pagination are tested.
- [ ] Query tests exist for Catalog, TechDocs, and external sources.
- [ ] Result URLs are verified after changing entity identities or doc paths.

## References

- [Backstage — Search Overview](https://backstage.io/docs/features/search/): Search overview, supported integrations, and search engines.
- [Backstage — Getting Started with Search](https://backstage.io/docs/features/search/getting-started/): installing frontend/backend, registering modules, and configuring the scheduler.
- [Backstage — Search Concepts](https://backstage.io/docs/features/search/concepts/): documents, indices, collators, decorators, and scheduled rebuilds.
- [Backstage — Search Architecture](https://backstage.io/docs/features/search/architecture/): bulk indexing model and event-driven/incremental indexing limits.
- [Backstage — Collators](https://backstage.io/docs/features/search/collators/): Catalog/TechDocs collators, schedules, filters, and TechDocs entity filters.
- [Backstage — Search Engines](https://backstage.io/docs/features/search/search-engines/): Lunr, Postgres, Elasticsearch/OpenSearch, and handling bulk batches.
- [Backstage — Writing Custom Collators](https://backstage.io/docs/features/search/custom-collators/): document fields, pagination, schedules, and collator testing.
- [Backstage — Search How-To Guides](https://backstage.io/docs/features/search/how-to-guides/): entity/document transformers, locations, and custom result rendering.
- [Backstage — TechDocs Search Collator Config](https://github.com/backstage/backstage/blob/master/plugins/search-backend-module-techdocs/config.d.ts): `locationTemplate`, `parallelismLimit`, `legacyPathCasing`, and `schedule`.

> **Version Note:** Search APIs, packages, and options may vary across Backstage releases. Examples use the new backend system and current Search modules. Before modifying index engines, location templates, or custom transformers, cross-check package versions in your lockfile, runtime configuration, and portal frontend routes.
