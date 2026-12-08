# Component Templates, Composable Index Templates, and Precedence

**Chapter:** Indexes and Aliases  
**Module:** DATABASE_ENGINE_SEARCH_ELASTICSEARCH  
**Scope:** Designing index creation configurations in Elasticsearch using component templates and composable index templates; understanding composition rules, template selection by `priority`, simulating before creating indices, and coordinating with aliases in document search systems.

## 1. The Problem: Creating Many Indices While Controlling Mappings

An e-commerce platform uses Elasticsearch to search products by name, filter categories, sort prices, and compute product counts via aggregations. Data is synced from a business database. Initially, the application has only index `catalog-demo-000001`. A few months later, the team needs to create `catalog-demo-000002` to change an analyzer and reindex, then switch aliases so Java or Spring Data Elasticsearch applications query the new index.

If every index creation copies an entire block of mappings, analyzers, settings, and aliases manually, drift easily happens:

- A new index gets wrong dynamic mapping type inference; `price_cents` might no longer be optimal for ranges/aggregations.
- The `title` field gets a different analyzer, changing `match`, `multi_match`, and relevance scoring unexpectedly.
- A new index misses replica, refresh, or lifecycle settings.
- An index matches multiple name patterns and receives a different configuration than operators expected.
- The application switches aliases to a new index without verifying that mappings and data are ready.

Elasticsearch addresses **standardizing index creation configurations** at two levels:

1. **Component template:** a reusable configuration block holding partial or full settings, mappings, and aliases.
2. **Composable index template:** a rule bound to `index_patterns`, referencing components via `composed_of`, optionally adding its own config, and using `priority` to pick the winning template when multiple patterns match.

These templates **do not create documents**, do not write Query DSL, and do not copy data from old indices to new ones. They define the configuration applied when a matching index or data stream backing index is created.

### Learning Outcomes

After this lesson, you should be able to answer:

1. When should you create a component template vs. a composable index template?
2. Why do component templates have neither `index_patterns` nor `priority`?
3. If an index name matches three index templates, which template is chosen?
4. Which layers contribute settings/mappings/aliases, and which layer takes precedence?
5. How can you inspect the resulting configuration **before** creating a real index?
6. Why does editing a template not automatically alter mappings of existing indices?
7. Which aliases can read from multiple indices, and when is an explicit write index required?

## 2. Distinguishing Three Objects: Components, Index Templates, and Concrete Indices

| Object | Management API | Purpose | What It Does Not Do |
|---|---|---|---|
| **Component template** | `/_component_template/{name}` | Packages reusable `settings`, `mappings`, and `aliases` blocks | Does not match indices by name directly; does not apply on its own |
| **Composable index template** | `/_index_template/{name}` | Uses `index_patterns` to match indices, `priority` to resolve overlaps, and `composed_of` to assemble components | Does not immediately create or modify existing indices |
| **Concrete index** | `/{index}`, `/{index}/_mapping`, `/{index}/_settings` | Stores and searches actual documents across Lucene shards/segments | Does not automatically inherit subsequent edits to source templates |

A **component template** is a reusable config building block; a **composable index template** is the policy deciding when those blocks apply; a **concrete index** is the resource created after Elasticsearch resolves the rules.

~~~mermaid
flowchart LR
    C1["Component: analysis"] --> T["Composable index template"]
    C2["Component: field mapping"] --> T
    C3["Component: shared settings"] --> T
    T --> P["index_patterns + priority"]
    P --> S{"Does index name match?"}
    S -- "Yes, wins priority" --> I["New concrete index"]
    S -- "No / loses priority" --> X["Template not applied"]
    I --> L["Shards + Lucene segments"]
    A["Index alias"] --> I
~~~

This diagram illustrates configuration relationships; aliases can be declared inside the template or added/switched via separate APIs. Components themselves never become shards or segments.

### Do Not Confuse with Legacy Index Templates

Elasticsearch also had an older `/_template/{name}` API (legacy). Composable index templates are the modern recommended mechanism for new deployments. Whenever a composable template matches an index name, it takes precedence over legacy templates. Never assume legacy and composable templates will automatically merge together.

If a project still has legacy configurations, plan a tested migration to component and composable templates rather than copying old rules mechanically.

## 3. Component Templates: Packaging Shared Configuration

A component template can contain:

- **`template.settings`:** index configuration such as analyzers, refresh interval, or other creation-time settings.
- **`template.mappings`:** field definitions, data types, analyzers, multi-fields, dynamic mapping, etc.
- **`template.aliases`:** aliases created alongside the index, optionally with filter or routing configurations where supported.
- **`version` and `_meta`:** team-managed metadata for tracking versions and ownership.

Example component managing only analyzers:

~~~http
PUT /_component_template/ct_catalog_analysis_v1
{
  "version": 1,
  "_meta": {
    "owner": "search-platform",
    "purpose": "Analyzer chung cho tên sản phẩm"
  },
  "template": {
    "settings": {
      "analysis": {
        "analyzer": {
          "catalog_text_v1": {
            "type": "custom",
            "tokenizer": "standard",
            "filter": ["lowercase"]
          }
        }
      }
    }
  }
}
~~~

Example component managing mappings and a shared setting:

~~~http
PUT /_component_template/ct_catalog_fields_v1
{
  "version": 1,
  "_meta": {
    "owner": "search-platform",
    "purpose": "Field phục vụ tìm kiếm và lọc sản phẩm"
  },
  "template": {
    "settings": {
      "index.refresh_interval": "10s"
    },
    "mappings": {
      "properties": {
        "sku": {
          "type": "keyword"
        },
        "title": {
          "type": "text",
          "analyzer": "catalog_text_v1",
          "fields": {
            "raw": {
              "type": "keyword",
              "ignore_above": 256
            }
          }
        },
        "category": {
          "type": "keyword"
        },
        "price_cents": {
          "type": "long"
        },
        "status": {
          "type": "keyword"
        },
        "updated_at": {
          "type": "date"
        }
      }
    }
  }
}
~~~

Each mapping above has a clear purpose:

| Field | Type | Requirement |
|---|---|---|
| `sku` | `keyword` | Exact code matching, linking to source data |
| `title` | `text` | Full-text search with `match`/`multi_match`, relevance scoring |
| `title.raw` | `keyword` | Exact string matching/sorting when truly needed |
| `category` | `keyword` | Filters, terms aggregations, facets |
| `price_cents` | `long` | Ranges, sorting, and metrics in the smallest currency unit |
| `status` | `keyword` | Return only active products |
| `updated_at` | `date` | Time-based filtering, sync checks |

Component `ct_catalog_fields_v1` **references analyzer** `catalog_text_v1`, yet the analyzer definition lives in a different component. This is valid as long as a composable index template includes **both** components when creating an index. If the analyzer component is forgotten, index creation can fail because the analyzer name does not exist.

> Note on Vietnamese: `standard` + `lowercase` here is only to demonstrate syntax; it does not guarantee Vietnamese compound word tokenization, accent folding, synonyms, or optimal relevance. Always test with `_analyze` on real data before deploying.

### What Happens When Only a Component Is Created?

Calling `PUT /_component_template/...` alone **does not** automatically apply those mappings to `catalog-demo-*` indices. A component must be referenced by a composable index template via `composed_of`. Nor does editing a component update already-created concrete indices.

When a component changes, **newly created indices** built later through an index template referencing it will receive the updated configuration (unless overridden by a higher layer). Therefore, for major changes, consider versioning component names to control rollouts.

## 4. Composable Index Templates: Composing Components and Matching Indices

To apply both components above to indices matching `catalog-demo-*`, create a composable index template:

~~~http
PUT /_index_template/it_catalog_demo_main_v1
{
  "index_patterns": ["catalog-demo-*"],
  "priority": 501,
  "version": 1,
  "_meta": {
    "owner": "search-platform",
    "purpose": "Index tìm kiếm sản phẩm cho bài lab"
  },
  "composed_of": [
    "ct_catalog_analysis_v1",
    "ct_catalog_fields_v1"
  ],
  "template": {
    "settings": {
      "index.number_of_shards": 1,
      "index.number_of_replicas": 0,
      "index.refresh_interval": "2s"
    },
    "aliases": {
      "catalog-demo-all": {}
    }
  }
}
~~~

Field explanations:

| Field | Meaning | Common Mistake |
|---|---|---|
| `index_patterns` | List of index name patterns matched; supports Elasticsearch wildcards | Overly broad patterns overriding another app's indices |
| `priority` | Determines which composable index template wins when multiple templates match | Thinking higher priority merges lower-priority templates underneath |
| `composed_of` | **Component template names** merged in listed order | Referencing non-existent components or omitting analyzers |
| `template.settings` | Settings specific to the created index | Unintentionally overriding component values |
| `template.mappings` | Index-template-specific mappings if needed | Overriding a field with the same name and an incompatible type |
| `template.aliases` | Aliases automatically added to indices created from the template | Writing through a multi-index alias without designating a write index |
| `version` | Optional management version number | Confusing it with Elasticsearch version or automatic upgrade logic |
| `_meta` | Optional descriptive metadata | Thinking metadata changes how Elasticsearch runs queries |

In this lab, `index.number_of_replicas: 0` and one primary shard allow running on a single-node environment. **This is not a production recommendation**; replicas and shards must be sized for storage, availability, ingest rate, and search needs.

### How Are Aliases in a Template Applied?

`catalog-demo-all` is added whenever a matching index is created from the template. If both `catalog-demo-000001` and `catalog-demo-000002` are created, this alias can point to **both indices**. That works for some aggregate read needs, yet it can return duplicate hits if both indices hold copies of the same products.

For reindex and version-switching workflows, you typically need a separate **current read alias**, such as `catalog-demo-current`, switched cleanly via `/_aliases` once the new index is ready. If an alias points to multiple indices and the app writes through it, design `is_write_index` properly; never assume a multi-index alias permits safe writes.

## 5. Two Levels of Precedence: Selecting the Index Template and Merging Components

This is the core of the lesson. There are **two independent steps**:

1. Pick **one winning composable index template** among those whose `index_patterns` match the index name. The primary rule is `priority`.
2. Within the winning template, **merge the referenced components** and then apply the index template's own `template` block and explicit create-index request settings.

### 5.1. When Multiple Composable Index Templates Match

Suppose the cluster has:

| Index Template | `index_patterns` | `priority` |
|---|---|---:|
| `it_catalog_general` | `catalog-*` | 100 |
| `it_catalog_demo` | `catalog-demo-*` | 300 |
| `it_catalog_demo_2026` | `catalog-demo-2026-*` | 501 |

When creating `catalog-demo-2026-000001`, **all three patterns match**, yet `it_catalog_demo_2026` wins because it has the highest priority.

Key points to remember:

- **Lower-priority templates do not merge into the winning template.** To share configuration, extract shared parts into component templates and reference them from each relevant index template.
- **Pattern length or specificity does not decide the winner.** A broader pattern still wins if its priority is higher.
- **Component templates do not have `priority` for pattern competition.** Component ordering is governed by `composed_of` after the index template has been chosen.
- If `priority` is omitted, an index template uses Elasticsearch's default (typically `0`).
- Composable index templates with overlapping patterns and equal priority may be rejected by Elasticsearch to prevent ambiguous selection. Assign distinct priority tiers and test with the simulation API.

~~~mermaid
flowchart TD
    N["Create index catalog-demo-2026-000001"] --> F["Find composable templates with matching patterns"]
    F --> C{"Multiple templates?"}
    C -- No --> W["Use matching template"]
    C -- Yes --> P["Select highest-priority template"]
    P --> W
    W --> M["Merge component templates in composed_of"]
    M --> O["Apply settings/mappings/aliases from index template"]
    O --> E["Apply explicit config from create-index request"]
    E --> I["Create concrete index"]
~~~

This sequence describes the configuration layers. Only when no composable template matches does Elasticsearch fall back to other applicable mechanisms (such as legacy templates if used and defaults)—there is no step that "merges all matching composable templates."

### 5.2. Override Order Once a Template Is Selected

Consider the same `index.refresh_interval` key declared across multiple layers:

| Source | Value in Example | Evaluation Order |
|---|---|---|
| First component | `5s` | Component level |
| Second component, later in `composed_of` | `10s` | Can override colliding keys from earlier components |
| `template.settings` on composable index template | `2s` | Overrides colliding keys from components |
| Settings explicitly passed in `PUT /{index}` | `7s` | Overrides template setting for the newly created index |

In summary, for corresponding settings: **later component > earlier component; index template > component; create-index request > index template**.

However, do not think Elasticsearch simply "replaces an entire JSON tree identically" across every branch: merging settings, mappings, and aliases follows specific rules; **incompatible field type conflicts** or invalid analyzers can cause simulation/index creation to fail. Always inspect the merged output.

For example, if a shared mapping defines `price_cents` as `long`, do not casually redeclare it as `keyword` at a higher layer. Index creation may be rejected or yield a structure incompatible with your application's range queries and aggregations.

### 5.3. Composable Templates and Built-In Elasticsearch Templates

A cluster may include built-in templates for namespaces such as `logs-*-*`, `metrics-*-*`, and other features; Fleet/Integrations can also install templates. Some versions commonly use priority **100** for built-in templates and **up to 200** for Fleet-managed templates. Exact values and patterns should be verified on your running cluster/version.

When creating your own templates:

- Use clear application-owned namespaces, such as `catalog-demo-*`, to reduce pattern overlap.
- **If intentionally overriding built-in templates**, higher priority (e.g., above 500 in relevant Elastic guides) may be needed, while understanding the impact on integrations and data streams.
- **If built-in systems should win**, keep your custom priority lower than theirs and verify via simulation rather than guessing from names.
- Never disable all built-in templates just to "fix" a single conflict.

`priority: 501` in this lab works well because `catalog-demo-*` is a dedicated namespace. On real clusters, list existing templates before picking priorities.

## 6. Hands-on Lab: Component → Index Template → Concrete Index

**Prerequisites:** Elasticsearch with privileges to manage templates and create indices; Kibana Dev Tools or a REST client with appropriate HTTPS/auth. `catalog-demo-*` is reserved for this lab. Run in a development environment to avoid overwriting production templates or aliases.

### Step 1 — Create Two Component Templates

Run both `PUT /_component_template/ct_catalog_analysis_v1` and `PUT /_component_template/ct_catalog_fields_v1` from Section 3.

Inspect their contents:

~~~http
GET /_component_template/ct_catalog_analysis_v1
GET /_component_template/ct_catalog_fields_v1
~~~

Confirm the analyzer name in `title`'s mapping matches the name defined in the analysis component.

### Step 2 — Add a Lower-Priority Template to Observe Overlap

~~~http
PUT /_index_template/it_catalog_demo_fallback_v1
{
  "index_patterns": ["catalog-demo-*"],
  "priority": 50,
  "version": 1,
  "_meta": {
    "purpose": "Fallback để minh họa priority trong lab"
  },
  "template": {
    "settings": {
      "index.refresh_interval": "30s"
    }
  }
}
~~~

This template shares `index_patterns` with the main template but has lower priority. Next, create `it_catalog_demo_main_v1` from Section 4 (priority **501**) so the main configuration wins.

Because Elasticsearch blocks ambiguous overlaps, do not try creating two overlapping templates with the exact same priority just to test; if the request is rejected, that is the configuration safeguard working.

### Step 3 — Simulate the Effective Template Before Creating an Index

~~~http
POST /_index_template/_simulate_index/catalog-demo-000001
~~~

Simulation previews the resolved configuration for the target index name. Observe:

- Did `it_catalog_demo_main_v1` win based on priority?
- Does the resulting mapping have `title` as `text` with analyzer `catalog_text_v1`, `sku`/`category` as `keyword`, and `price_cents` as `long`?
- Do the resulting settings show `index.refresh_interval` as **2s**, since the main template overrides the component's `10s`?
- Does `catalog-demo-all` appear in the simulated aliases?
- If the response lists overlapping templates, do any built-in or other project patterns also match?

You can also simulate a specific template by name to verify component merging:

~~~http
POST /_index_template/_simulate/it_catalog_demo_main_v1
~~~

**Simulation checks only configuration resolution.** It does not create an index, migrate data, or prove application queries will achieve desired relevance/latency. After creating the real index, still inspect `_settings` and `_mapping`.

### Step 4 — Create a Real Index and Inspect Effective Configuration

~~~http
PUT /catalog-demo-000001

GET /catalog-demo-000001/_mapping
GET /catalog-demo-000001/_settings?flat_settings=true
GET /_alias/catalog-demo-all
~~~

This index is created from the main template if no external changes exist. You should see the merged mapping, a `2s` refresh interval, and the shared alias pointing to `catalog-demo-000001`.

Index sample data:

~~~http
PUT /catalog-demo-000001/_doc/SKU-001?refresh=wait_for
{
  "sku": "SKU-001",
  "title": "Laptop học lập trình",
  "category": "laptop",
  "price_cents": 18990000,
  "status": "active",
  "updated_at": "2026-11-15T10:00:00Z"
}

GET /catalog-demo-000001/_search
{
  "query": {
    "bool": {
      "must": [
        { "match": { "title": "laptop" } }
      ],
      "filter": [
        { "term": { "status": "active" } }
      ]
    }
  },
  "aggs": {
    "by_category": {
      "terms": { "field": "category" }
    }
  }
}
~~~

With `refresh=wait_for`, the write request waits for an appropriate refresh so changes become visible to search. In real workloads, weigh throughput and refresh policies; avoid forcing refresh on every document by default.

To see how the analyzer tokenizes a string:

~~~http
POST /catalog-demo-000001/_analyze
{
  "field": "title",
  "text": "Laptop học lập trình Elasticsearch"
}
~~~

Thus, component templates directly affect token generation, which in turn affects `match`, relevance scoring, and search results.

### Step 5 — Prove Create-Index Requests Can Override

~~~http
PUT /catalog-demo-000002
{
  "settings": {
    "index.refresh_interval": "7s"
  }
}

GET /catalog-demo-000002/_settings?flat_settings=true
GET /catalog-demo-000002/_mapping
GET /_alias/catalog-demo-all
~~~

Expect `catalog-demo-000002` to still receive the shared mappings and alias from the template, while `index.refresh_interval` becomes **7s** because it was specified directly on index creation. This proves a create-index request can override a template setting.

At this point `catalog-demo-all` points to two indices. Only use it for reading when the application genuinely wants both combined. If the new index holds the same products as the old index after reindexing, querying the shared alias can return duplicate hits because Elasticsearch does not deduplicate by `sku` across indices.

### Step 6 — Use a Separate Alias to Switch from Old to New Index

First, create the read alias for the active index:

~~~http
POST /_aliases
{
  "actions": [
    {
      "add": {
        "index": "catalog-demo-000001",
        "alias": "catalog-demo-current"
      }
    }
  ]
}
~~~

After reindexing/syncing into `catalog-demo-000002` and verifying mappings, record counts, result quality, and permissions, switch the alias in **one request**:

~~~http
POST /_aliases
{
  "actions": [
    {
      "remove": {
        "index": "catalog-demo-000001",
        "alias": "catalog-demo-current"
      }
    },
    {
      "add": {
        "index": "catalog-demo-000002",
        "alias": "catalog-demo-current"
      }
    }
  ]
}

GET /_alias/catalog-demo-current
~~~

Updating aliases in one operation avoids a routing gap between removing and adding. However, **an alias switch does not copy documents**, does not sync updates occurring during reindexing, and does not prove search quality. Teams must have a data synchronization and rollback plan.

If the application writes through an alias, ensure there is **exactly one write index**. When an alias spans multiple indices, use `is_write_index` as designed; never let multiple writers rely on a shared read alias without explicit write rules.

### Step 7 — Clean Up Lab Resources

Delete only the `catalog-demo-*` resources created for this lab after confirming no real data is present:

~~~http
DELETE /catalog-demo-000001
DELETE /catalog-demo-000002

DELETE /_index_template/it_catalog_demo_main_v1
DELETE /_index_template/it_catalog_demo_fallback_v1

DELETE /_component_template/ct_catalog_fields_v1
DELETE /_component_template/ct_catalog_analysis_v1
~~~

Aliases attached to an index disappear when that index is deleted. If you share template/component names with another environment, skip this cleanup or verify ownership first.

## 7. Updating Templates and Rolling Out a New Index Version

One crucial fact to grasp: **templates apply at index creation time; they are not a continuous policy forcing old indices to rewrite mappings**.

Suppose `catalog-demo-000001` currently uses analyzer v1. You want to swap the tokenizer or add a new multi-field:

1. Create `ct_catalog_analysis_v2` and `ct_catalog_fields_v2` for changes so v1 remains intact for auditing and rollback.
2. Update the composable index template or create a new template version so subsequent indices reference v2 components. Control patterns and priorities to avoid conflicts.
3. Run `_simulate_index` against the **new index name** before creating it.
4. Create `catalog-demo-000003` with the new configuration; verify settings, mappings, and analyzers.
5. Populate data via reindex or source synchronization. Track per-item Bulk API errors, sync lag, and resource limits.
6. Evaluate sample queries for exact match, full-text, BM25, aggregations, vector search (if used), pagination, and permissions.
7. Switch read and write aliases as planned, with rollback ready if quality falls short; remove the old index only after a monitoring window and confirmed recovery capability.

~~~mermaid
sequenceDiagram
    participant DEV as Deployer
    participant TM as Templates
    participant ES as Elasticsearch
    participant APP as Java / Spring Search API
    DEV->>TM: Create v2 components and index template
    DEV->>ES: _simulate_index(catalog-demo-000003)
    ES-->>DEV: Expected mapping/settings/aliases
    DEV->>ES: Create v3 index, reindex, and reconcile data
    DEV->>ES: _aliases: remove old + add new
    APP->>ES: Query alias catalog-demo-current
    ES-->>APP: Return results from new index
~~~

### Which Changes Require Reindexing?

Some index settings can be updated on an existing index, some can only be set at creation, and major mapping changes (such as **changing a field type** or altering an index-time analyzer for an existing field) typically require a **new index and reindex**. Check the updatability rules for each specific setting in your Elasticsearch version.

Do not edit a component template and expect `_search` on an old index to suddenly return results using the new analyzer. Verify with `GET /{index}/_mapping`, `GET /{index}/_settings`, and `_analyze` on the concrete index.

### `version` and `_meta` Are Only Management Metadata

`version: 2` does not automatically trigger migrations, reindexing, alias switches, or Elasticsearch upgrades. `_meta` does not turn a template into an access-control rule either. Teams must establish their own conventions for:

- Who owns each template and component.
- Naming/versioning rules so active configurations are not overwritten accidentally.
- Review workflows for mapping, analyzer, shard count, and ILM changes.
- Comparing simulation outputs across dev, staging, and production.
- Alias rollback and data recovery procedures if a rollout fails.

## 8. Interaction with Data Streams and Data Lifecycle

Composable index templates are not limited to regular concrete indices. For logs, metrics, and time-series workloads, a template can declare:

~~~json
{
  "index_patterns": ["logs-appdemo-*"],
  "data_stream": {},
  "composed_of": ["ct_logs_fields_v1"],
  "priority": 300
}
~~~

This is an **illustrative structure**; it requires `ct_logs_fields_v1` to exist, required data stream fields (especially timestamp) to be valid, and operational settings to be checked against your version before use. When a template includes `data_stream`, backing index creation and writes behave differently from regular concrete indices.

When designing time-based indices, distinguish:

- **Index template:** defines configuration applied when a new index or backing index is created.
- **Index lifecycle management (ILM)** or equivalent lifecycle mechanism: manages rollover, tiers, retention, and index deletion per configured policy.
- **Alias:** logical reference name to indices; can support rollover patterns for regular indices.
- **Data stream:** abstraction managing backing index sequences for append-only data; has its own write and rollover mechanics.

Do not conflate template `priority` with index lifecycle priority or shard allocation order. These are separate administrative mechanisms.

## 9. Common Errors and Diagnostics

| Symptom | Causes to Check | Resolution |
|---|---|---|
| New index lacks expected mappings | Index name missed pattern, another template won, missing component | `_simulate_index`, inspect `index_patterns` and `priority` |
| Analyzer does not exist | Mapping component references an analyzer not included in composition | Check `composed_of` and analysis settings in simulation |
| API rejects adding template | Pattern overlap with another template at equal priority, or invalid body | Read error response, adjust pattern/priority, and simulate |
| Component setting "disappeared" | Index template or create-index request overrode the key | Compare config at each layer; read actual index settings |
| Edited template, but old index unchanged | Template applies only when creating new indices | Plan valid in-place setting updates or new index + reindex |
| Alias returns duplicate products | Alias points to both old and new indices holding the same documents | Use a current-version alias rather than an all-indices read alias |
| Writing via alias fails | Alias points to multiple indices with missing or invalid write index config | Design `is_write_index` and verify the write target |
| New index has unexpected shard count | Settings overridden or different creation rule applied | Check create-index request and `_settings` |
| Data stream new index gets wrong config | Competing data stream template/priority/pattern | Simulate exact name; check data stream templates and integrations |
| Alias switched, yet search is empty | Not reindexed or not refreshed yet, wrong filter/routing, sync failure | Check counts, mappings, queries, indexing lag, and shard health |

### Step-by-Step Verification Checklist

For any index about to be created, follow this sequence:

1. **Index name:** does the name match the intended namespace without unintended pattern collisions?
2. **Winning template:** does `_simulate_index` return the expected merged configuration?
3. **Components:** are `composed_of` names and order right; are analyzers, mappings, and aliases all composed?
4. **Overrides:** did settings/mappings on the index template or create-index request accidentally override something?
5. **Concrete index:** do `_mapping`, `_settings`, and `_alias` after creation match the simulation?
6. **Functionality:** test full-text, filter, sort, aggregation, and real Vietnamese queries.
7. **Operations:** are shard health, replica recovery, storage, refresh/merge behavior, and backup policies suitable?

If a query is slow or BM25 scoring looks wrong, **the template is not sufficient proof**. Inspect the concrete index's mapping/analyzers, actual documents, Query DSL, shards/segments, and profiling metrics.

## 10. Design Rules for Production Projects

### Separating Configuration Responsibilities

Group long-lived reusable parts into components by responsibility:

| Sample Component | Contents | When Changed |
|---|---|---|
| `ct_analysis_v1` | Analyzers, normalizers, token filters | Test with `_analyze`; evaluate impact on relevance |
| `ct_fields_v1` | Mappings for ID, text, keyword, numeric, date, vector | Verify API compatibility and reindexing needs |
| `ct_common_settings_v1` | Deliberate shared settings, not tightly coupled to one environment | Evaluate search/indexing impact |
| `ct_common_aliases_v1` | Truly shared aliases, if needed | Check multi-index aliases and write targets |
| `it_products_v1` | Patterns, priority, `composed_of`, and use-case overrides | Verify simulation, rollout, and rollback |

Do not fragment into dozens of tiny components just to multiply files, nor dump everything into one global template with `index_patterns: ["*"]`. Balance reusability with auditability, ownership, and blast radius.

### Access Control and Change Governance

Templates can alter mappings, analyzers, aliases, and how data is stored; anyone with permission to write templates can affect future indices. Grant template and index-creation privileges according to roles; protect management APIs with TLS/auth, record change history, and review impact before rollout. Never treat `_meta.owner` as a security mechanism.

Sensitive fields must be protected end-to-end across the data model, ingest, mappings, Query DSL, and API permissions. Disabling indexing on a field or hiding it from `_source` does not replace comprehensive data access control.

### Versioning and Reproducibility

Store template definitions under version control in the team's configuration repository and review before deploying:

- Which components were added, removed, or renamed?
- Which mappings/analyzers affect full-text or semantic/vector search results?
- Could the new `priority` override a namespace used by another team?
- Do shard/replica/refresh settings fit the scale and environment?
- Will the updated template affect upcoming rollovers or newly created indices?
- Have simulation, test index creation, sample queries, monitoring, and alias rollback been prepared?

Never tweak production templates "just to see what happens" when a data stream or automated pipeline might spawn a backing index at any moment.

## 11. Self-Assessment Questions and Exercises

### Questions

1. How do component templates and composable index templates differ in matching index names?
2. Why doesn't `composed_of` give every component its own independent `priority`?
3. Two templates match `products-2026-001` with priorities 150 and 300. Which wins? Is the other merged automatically?
4. A component defines `index.refresh_interval=10s`, the index template sets `2s`, and the create-index request sets `7s`. What is the expected effective value?
5. Why is checking `_simulate_index` before `PUT /{index}` critical when a cluster has Fleet-managed templates?
6. If `products-000001` has already been created, does editing `ct_products_fields_v1` automatically update mappings in that index?
7. When changing the analyzer of the `title` field, why must you consider creating a new index and reindexing?
8. Alias `products-all` points to two indices that both hold SKU 100. What can happen on `_search`?
9. Does switching an alias in one request mean all data has been synchronized?
10. Why are template `version` and Elasticsearch version two separate concepts?
11. Does `priority` directly govern shard selection or rollover timing?
12. Which APIs would you inspect to prove mappings were created properly on a concrete index?

### Extended Practice Exercise

Design templates for a **Technical Library** application with indices `kb-articles-000001`, `kb-articles-000002`, and read alias `kb-current`. Fields include `article_id`, `title`, `body`, `tags`, `status`, and `published_at`.

Requirements:

1. Create at least two component templates: one for analyzers and one for mappings; justify each field's type.
2. Create a composable index template with clear `index_patterns`, `composed_of`, `priority`, `version`, and `_meta`.
3. Create another index template with an overlapping pattern and lower priority; use `_simulate_index` to prove which template wins.
4. Create a concrete index, verify mappings/settings, and run a `match` query together with a `terms` aggregation.
5. Simulate upgrading the analyzer to v2; create index v2, load sample data, and switch the alias via `/_aliases`.
6. Write a concise rollback plan in case index v2 fails relevance expectations or misses synced data.

**Completion criteria:** You can explain and demonstrate all three configuration layers—components, composable index templates, and create-index requests—know that `priority` selects **one** winning template, know how simulation validates expected configurations, and understand that aliases switch data access paths without copying or syncing data. Exact parameters and behaviors must be verified on your target Elasticsearch version before going to production.
