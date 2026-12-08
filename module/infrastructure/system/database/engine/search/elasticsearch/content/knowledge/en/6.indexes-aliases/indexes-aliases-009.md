# Index Naming Conventions by Data Domain, Environment, and Version in Elasticsearch

## 1. Why Is Index Naming Convention an Architectural Decision?

In the **Indexes and Aliases** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, we design index names so developers and operators can tell at a glance **which domain owns the data, which environment it runs in, and which schema version it uses**. This underpins how mappings, analyzers, Query DSL, relevance scoring, aggregations, vector search, shard management, query optimization, security, backups, and Java or Spring Data Elasticsearch integration are organized.

Consider an e-commerce platform storing products, orders, reviews, and access logs. Generic names like `products`, `index1`, `new-products`, or `products-final-v2-new` make it hard to know which index is production, which is purely experimental, and which is actively read or written by applications. Mistakes when creating templates, running `_reindex`, or deleting indices can hit the wrong data.

Conversely, a consistent naming convention helps you:

- Identify an index's **context** quickly in CAT APIs, logs, and dashboards.
- Reduce accidental index creation across `dev`, `stg`, and `prod`.
- Attach templates, permissions, and lifecycle policies with predictable patterns.
- Keep **alias** names stable for applications when replacing physical indices or mappings.
- Track data generations during rollover or reindexing without mixing up **schema version** and **generation**.

Key point: Elasticsearch enforces system-level **name syntax constraints**, yet **does not dictate a mandatory ordering of domain, environment, and version** for business indices. The convention in this lesson is an **internal design proposal** that can be adapted to organizational needs.

## 2. Three Naming Layers: Physical Index, Logical Alias, and Time-Series Name

Applications can interact with indices via concrete index names or aliases. In large systems, separate **physical names** from **the stable names applications use**.

| Component | Role | Example |
|---|---|---|
| **Physical index** | Where data and shards actually live; has concrete mappings and settings. | `catalog-products-prod-v001-000001` |
| **Read alias** | Stable query name that can switch to a new index. | `catalog-products-prod-read` |
| **Write alias** | Stable write name pointing unambiguously to a valid write target. | `catalog-products-prod-write` |
| **Index template** | Applies mappings/settings by `index_patterns` on index creation. | `catalog-products-prod-v001-template` |
| **Data stream** | Logical name for time-based datasets with managed backing indices. | `logs-nginx.access-prod` |

Example application flow:

```mermaid
flowchart TD
    A["Java / Spring Data Application"] --> R["Alias: catalog-products-prod-read"]
    A --> W["Alias: catalog-products-prod-write"]
    R --> P["Physical index: catalog-products-prod-v001-000001"]
    W --> P
    P --> S["Primary / replica shards"]
```

When migrating mappings to a new version, you can create `catalog-products-prod-v002-000001`, reindex data, and switch aliases. Applications continue calling the `-read` and `-write` names.

**Aliases do not duplicate documents, do not alter mappings automatically, and do not grant access rights.** They are logical pointers to indices or data streams under Elasticsearch rules.

## 3. Elasticsearch Index Naming Constraints

Before establishing conventions, distinguish **mandatory technical rules** from **internal team recommendations**.

Per the Elasticsearch Create Index API:

| Technical Rule | Examples and Consequences |
|---|---|
| Index names must be **lowercase**. | `Catalog-Products` is invalid; use `catalog-products`. |
| Cannot contain backslash, `/`, `*`, `?`, `"`, `<`, `>`, vertical bar (`\|`), space, `,`, `#`, or `:`. | Do not use `products/prod`, `products prod`, `products:prod`. |
| Cannot start with `-`, `_`, or `+`. | `_catalog-products` is invalid. |
| Cannot be `.` or `..`. | Do not name an index single or double dot. |
| Maximum **255 bytes** in UTF-8. | Multi-byte characters reduce the character limit below 255. |
| Names starting with `.` are reserved for special/hidden/system purposes and should not be used for normal business indices. | Avoid naming an index `.catalog-products-prod`. |

Elasticsearch may enforce additional rules or limits depending on version or resource type; validate against the Create Index API on your target cluster when deploying. **Lowercase and valid length alone do not guarantee an operationally clean convention.**

Stricter internal character set recommendation:

```text
For business index names:
  - use only a-z, 0-9, and hyphen "-"
  - non-empty tokens, no spaces or Vietnamese diacritics
  - no consecutive "--"; do not start or end with "-"
  - use short meaningful names; avoid "new", "final", "tmp2" in production
```

This is a **self-imposed organizational standard**, not an Elasticsearch-enforced regex. For instance, Elasticsearch permits certain other punctuation marks, yet restricting the alphabet keeps names clean in APIs, config files, and scripts.

## 4. Proposed Physical Convention: Domain, Dataset, Environment, Schema Version, Generation

For **regular indices** holding business data, this lesson adopts the convention:

```text
<domain>-<dataset>-<env>-v<schema_version>-<generation>
```

Examples:

```text
catalog-products-dev-v001-000001
catalog-products-stg-v001-000001
catalog-products-prod-v001-000001
catalog-products-prod-v002-000001
orders-events-prod-v001-000001
billing-invoices-prod-v003-000001
```

Component breakdown:

| Part | Meaning | Sample Values | Recommended Team Rule |
|---|---|---|---|
| `domain` | Business domain owning the data. | `catalog`, `orders`, `billing` | One consistent name per bounded context; avoid synonyms like `sale`/`sales`. |
| `dataset` | Document type or dataset sharing a purpose. | `products`, `events`, `invoices` | Do not treat Java class names or API endpoint names as the source of truth. |
| `env` | Operating environment. | `dev`, `stg`, `prod` | Use a fixed code set; never mix `production`/`prd`/`prod`. |
| `v<schema_version>` | Managed **data contract/mapping version**. | `v001`, `v002` | Increment deliberately when schema changes or parallel schemas are needed. |
| `generation` | Sequential **physical index** number within the same family; useful for rollover. | `000001`, `000002` | Digits with zero-padding for readability and rollover compatibility. |

These tokens should come from a **shared team vocabulary**: never let two teams both create `catalog-products-prod` with conflicting meanings.

In a fixed five-part convention, keep `domain` and `dataset` tokens free of `-` so parsers do not misread segments. If a domain or dataset is multi-word, define an agreed single-token mapping (e.g., `payment`, `orderitems`) **or** document a different delimiter/structure clearly. Never rely on ad-hoc regex guessing token boundaries across arbitrary hyphens.

### 4.1. Why Does Domain Come Before Dataset?

Domain denotes ownership and business boundaries: `catalog-products` and `billing-invoices` belong to teams with distinct data, mappings, and permissions. Prefixing by domain makes pattern-based discovery and ownership assignment straightforward.

Example:

```http
GET /_cat/indices/catalog-*-prod-*?v
GET /_cat/indices/billing-*-prod-*?v
```

These are **read-only inspection queries**; never use broad wildcards in delete or settings-update requests. Name-pattern matching does not create a security boundary between domains.

### 4.2. Why Must Environment Appear Explicitly?

The same product schema might hold synthetic data in dev and live data in prod. On shared clusters, an environment token lowers the risk of writing to the wrong target and helps templates and dashboards select the right indices.

```text
catalog-products-dev-v001-000001
catalog-products-stg-v001-000001
catalog-products-prod-v001-000001
```

However, **having `prod` in the name does not isolate data**. For strict security requirements, separate physical clusters/projects appropriately and enforce Elasticsearch security roles, index privileges, API keys, and network policies. Never treat index names as access barriers.

If each environment runs on a **completely isolated physical cluster**, you may consider omitting `env` from physical names. Decide consistently across the organization; never have half of your indices include `env` and half omit it without documented justification.

### 4.3. Schema Version vs. Elasticsearch Version

`v001` is the **logical version of the mapping/data contract**, not Elasticsearch 8.x/9.x, Maven artifact versions, application versions, or deploy counters.

Example:

- `v001`: documents have `name` as `text` and `price_vnd` as `long`.
- `v002`: moves to multilingual indexing or changes analyzers/multi-fields for new search requirements.
- Both `v001` and `v002` can coexist on the **same Elasticsearch cluster** for testing and controlled cutover.

Do not bump the schema version every time a document is added or an app is redeployed. Bump it only for **breaking changes or changes requiring reindex**, such as changing an existing field's type or changing analysis requiring rebuilding the inverted index. Some mapping/settings additions can happen in place without bumping the version; decide based on data contracts, compatibility, and deployment strategy.

### 4.4. Generation vs. Schema Version

`000001` is the sequential index number within a name family. With **alias-based rollover**, Elasticsearch can create `...-000002`, `...-000003` by incrementing the numeric suffix. Generation increments when a new index is needed due to size/time/rollover thresholds; **it does not imply a new mapping**.

Example:

```text
catalog-products-prod-v001-000001   <- schema v001, generation 1
catalog-products-prod-v001-000002   <- schema v001, generation 2
catalog-products-prod-v002-000001   <- schema v002, generation 1
```

These three transitions do not mean the same thing:

- `v001-000001 → v001-000002` is normally a **rollover or physical index rotation within the same schema**.
- `v001-000001 → v002-000001` is a **schema version change**, usually requiring new target mappings and data migration.
- `v002-000001 → v002-000002` is a rollover under **schema v002**, not `v003`.

## 5. Alias Names: Stable and Version-Neutral

If applications reference physical index names directly, every schema change or rollover forces config updates and coordinated deployments. Aliases keep the access contract stable:

```text
Physical index: catalog-products-prod-v001-000001
Read alias:     catalog-products-prod-read
Write alias:    catalog-products-prod-write
```

**Do not put schema versions in stable aliases** if the goal is migrating mappings without changing application API names. For example, `catalog-products-prod-read-v001` forces clients to switch names on schema upgrades; it may serve as a temporary compatibility alias, not a permanent default endpoint.

An alias can point to **one or more indices**. When an alias points to multiple indices, writes require a valid `is_write_index: true`; if no write index is designated, Elasticsearch rejects writes. When an index alias points to a single index, it may act as an implicit write index, though declaring it explicitly is better operational practice.

| Scenario | Read Alias | Write Alias |
|---|---|---|
| Single active index | Points to one index. | Points to one index with `is_write_index: true`. |
| Schema migration in progress | Can stay on old index while validating new index. | Points to old index until controlled cutover. |
| Alias-based rollover | Can span multiple generations if searching all historical data. | Points to latest generation; must designate write index. |
| Cutover completed | Points to new index; verify results and permissions. | Points to new index; new writes continue here. |

**Note:** aliases are not a security isolation layer. Alias filters can constrain Query DSL results, yet **they do not apply when fetching a document directly by ID** and do not replace security roles or document-level security.

## 6. Hands-on: Creating a Standard-Named Index with Aliases

The example below uses **Kibana Dev Tools Console**; run only on a cluster where you have index creation and alias management privileges. `catalog-products-dev-v001-000001` is for lab use and does not touch production data. If that name already exists, inspect existing resources or pick an unused lab name; never overwrite or delete blindly.

### Step 1: Create the Physical Index

```http
PUT /catalog-products-dev-v001-000001
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "name": {
        "type": "text",
        "fields": {
          "raw": { "type": "keyword" }
        }
      },
      "sku": { "type": "keyword" },
      "category": { "type": "keyword" },
      "price_vnd": { "type": "long" },
      "active": { "type": "boolean" }
    }
  },
  "aliases": {
    "catalog-products-dev-read": {},
    "catalog-products-dev-write": {
      "is_write_index": true
    }
  }
}
```

One primary and zero replicas are used **solely to keep a single-data-node lab simple**. In production, size shards and replicas for load and fault tolerance. `name` is `text` for full-text search; `name.raw`, `sku`, and `category` are `keyword` for exact filtering and aggregation.

### Step 2: Write via the Write Alias, Read via the Read Alias

```http
PUT /catalog-products-dev-write/_doc/p001?refresh=wait_for
{
  "name": "Tai nghe Bluetooth không dây",
  "sku": "AUDIO-001",
  "category": "audio",
  "price_vnd": 1299000,
  "active": true
}

GET /catalog-products-dev-read/_search
{
  "query": {
    "match": {
      "name": "Bluetooth"
    }
  }
}
```

The write request targets `catalog-products-dev-write`; the response shows `_index` as the **physical index** `catalog-products-dev-v001-000001`. Searching via the read alias returns hits from the underlying index it points to.

### Step 3: Verify Aliases and Target Names

```http
GET /_alias/catalog-products-dev-read
GET /_alias/catalog-products-dev-write
GET /_cat/aliases/catalog-products-dev-*?v
GET /_cat/indices/catalog-products-dev-*?v
```

If `GET /_alias/...` returns `404`, the alias does not exist or the name is wrong. If a write alias points to multiple indices without one unambiguous write index, writes will not route as intended.

## 7. Reindexing and Switching Aliases on Schema Changes

Suppose schema `v002` adds `tags` and revises field structure. Below is a workflow for **creating a new index, reindexing, and switching aliases** while keeping application names unchanged. Commands target the **lab dev environment** and assume the old physical index is `catalog-products-dev-v001-000001`.

### Step 1: Create Physical Index `v002` with the New Mapping

```http
PUT /catalog-products-dev-v002-000001
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "name": {
        "type": "text",
        "fields": {
          "raw": { "type": "keyword" }
        }
      },
      "sku": { "type": "keyword" },
      "category": { "type": "keyword" },
      "price_vnd": { "type": "long" },
      "active": { "type": "boolean" },
      "tags": { "type": "keyword" }
    }
  }
}
```

In this example, simply adding `tags` does **not normally require** reindexing or bumping the version. We intentionally create `v002` to demonstrate cutover. In practice, reserve new schema versions for changes that genuinely require migration to avoid unnecessary index churn.

### Step 2: Copy Data via the Reindex API

```http
POST /_reindex?refresh=true
{
  "source": {
    "index": "catalog-products-dev-v001-000001"
  },
  "dest": {
    "index": "catalog-products-dev-v002-000001"
  }
}
```

**Reindex does not automatically copy the source index's mappings/settings**, so the destination index must be created beforehand with the intended mappings and settings. Reindex reads documents from the source and writes them to the destination per configuration; for large datasets, run asynchronously with `wait_for_completion=false` and monitor the task.

```http
GET /catalog-products-dev-v001-000001/_count
GET /catalog-products-dev-v002-000001/_count
GET /catalog-products-dev-v002-000001/_search
{
  "query": { "term": { "sku": "AUDIO-001" } }
}
```

Matching document counts are **necessary but not sufficient**. Inspect sample documents, mappings, search/aggregation outputs, ID consistency, and business fields before cutover.

**Write synchronization warning:** if the application continues inserting/updating/deleting in v001 while reindex runs, v002 can miss changes arriving after reindex reads those records. Reindex **does not continuously sync** two indices. In production, establish a write-control plan: pause writes during a cutover window, or run verified dual-write/catch-up, then finalize synchronization before switching aliases. Also account for in-flight write requests targeting the old index.

### Step 3: Switch Read/Write Aliases in One Request

**Proceed only after** the new data is reconciled and writes to the old index are handled per plan. To switch both aliases to v002:

```http
POST /_aliases
{
  "actions": [
    {
      "remove": {
        "index": "catalog-products-dev-v001-000001",
        "alias": "catalog-products-dev-read"
      }
    },
    {
      "remove": {
        "index": "catalog-products-dev-v001-000001",
        "alias": "catalog-products-dev-write"
      }
    },
    {
      "add": {
        "index": "catalog-products-dev-v002-000001",
        "alias": "catalog-products-dev-read"
      }
    },
    {
      "add": {
        "index": "catalog-products-dev-v002-000001",
        "alias": "catalog-products-dev-write",
        "is_write_index": true
      }
    }
  ]
}
```

The Aliases API processes alias updates as an **atomic metadata update**, avoiding half-switched states when actions are valid. Yet a multi-action request **can still fail on one action and succeed on another** in certain situations; check `acknowledged`, `errors`, and `action_results` in the response and re-read alias mappings rather than trusting HTTP status alone.

```http
GET /_alias/catalog-products-dev-read
GET /_alias/catalog-products-dev-write
GET /catalog-products-dev-read/_search
{
  "query": { "term": { "sku": "AUDIO-001" } }
}
```

After cutover, `_index` in search hits is `catalog-products-dev-v002-000001`. Alias names called by applications stay the same. Retain v001 long enough for observation and an approved recovery plan; do not delete the old index immediately after switching.

### 7.1. What If Rollback Is Needed?

Aliases can be switched **back** using `POST /_aliases`, yet **writes accepted by v002 after cutover do not automatically flow back to v001**. A rollback must handle new writes, ordering, schema compatibility, and ID synchronization. Simply flipping the alias back without handling those changes can leave applications reading/writing stale data.

Thus, aliases provide flexible target switching—**not backups or bidirectional data sync**.

## 8. Rollover: Using Generations `000001`, `000002`

For a growing index, many systems use **rollover** to switch writes to a new generation once size, document count, or age conditions are met. Elasticsearch supports rollover targets that are **aliases** or **data streams**.

In alias-based rollover, common requirements include:

1. The initial physical index ends with a numeric suffix, e.g., `orders-events-prod-v001-000001`.
2. The rollover alias points to the current index with `is_write_index: true`.
3. When integrating with an **ILM rollover action**, configure `index.lifecycle.name` and `index.lifecycle.rollover_alias` matching the policy; manual rollover commands do not strictly require an ILM policy.

Dedicated **dev** example (keeping event indices separate from product indices):

```http
PUT /orders-events-dev-v001-000001
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "@timestamp": { "type": "date" },
      "order_id": { "type": "keyword" },
      "event_type": { "type": "keyword" }
    }
  },
  "aliases": {
    "orders-events-dev-write": {
      "is_write_index": true
    }
  }
}

POST /orders-events-dev-write/_rollover?dry_run=true
{
  "conditions": {
    "max_docs": 10000
  }
}
```

`dry_run=true` previews the projected index name and conditions without performing rollover. When executing an actual rollover via `POST /orders-events-dev-write/_rollover` with conditions, Elasticsearch creates `orders-events-dev-v001-000002` when conditions are satisfied, and the new index becomes the write index. Do not assume dry-run changes data or creates an index.

If a read alias must query **multiple generations**, configure a dedicated read alias or use a data stream. This example does not create `orders-events-dev-read`; do not assume the write alias always covers every generation for historical queries.

**Rollover is not a schema migration.** Incrementing the generation does not mean analyzers or mappings changed. Moving from `v001` to `v002` requires designing the new mapping and an appropriate data migration.

## 9. When to Use a Data Stream Instead of Indices and Aliases

**Time-based append-only** data such as logs, metrics, traces, or events usually fits **data streams**. Elasticsearch manages backing indices and rollover automatically. For such datasets, applications should target the data stream name rather than naming backing indices manually or inferring structure from backing index names.

Elastic Agent uses a common naming convention:

```text
<type>-<dataset>-<namespace>

logs-nginx.access-prod
metrics-system.cpu-prod
```

Here `type` categorizes logs/metrics, `dataset` describes the source, and `namespace` can encode `dev`, `stg`, `prod`, or business group. Under Elastic Agent conventions, `dataset` and `namespace` have specific restrictions (such as disallowing `-`); consult the corresponding documentation before standardizing.

A data stream requires a matching index template and a `@timestamp` date field on every document; internal backing indices typically follow `.ds-<data-stream>-<yyyy.MM.dd>-<generation>`. **Backing index name formats are implementation details; never manually create, rename, or infer business logic from them.**

| Data Type | Typical Choice | Preferred Naming Approach |
|---|---|---|
| Product catalog, customers, inventory with frequent updates/deletes | Regular index + read/write aliases. | Physical name includes domain/env/schema/generation; stable aliases. |
| Append-only event logs, metrics | Data stream and lifecycle. | Stream named `<type>-<dataset>-<namespace>` when aligned with Elastic Agent ecosystem. |
| Periodic data needing rollover but heavy ID-based updates | Consider index alias + write index instead of data stream. | Numeric suffix on indices if automatic rollover is desired. |
| Result of reindexing to a new mapping | New versioned physical index, same alias post-migration. | `v002` indicates schema version; application aliases stay unchanged. |

Do not force `v001-000001` onto a **data stream name** merely because you use that convention for regular indices. Organizations can store schema version metadata outside the stream name—in templates or schema registries—so the stream name stays stable.

## 10. Index Templates, Patterns, and Lifecycle Policies

Index names are not just for human readability. Systems commonly use **index templates** to apply mappings, settings, and aliases by pattern. Example template for schema v001 of the products dataset in dev:

```http
PUT /_index_template/catalog-products-dev-v001-template
{
  "index_patterns": [
    "catalog-products-dev-v001-*"
  ],
  "priority": 250,
  "template": {
    "settings": {
      "number_of_shards": 1,
      "number_of_replicas": 0
    },
    "mappings": {
      "properties": {
        "name": { "type": "text" },
        "sku": { "type": "keyword" },
        "category": { "type": "keyword" },
        "price_vnd": { "type": "long" }
      }
    }
  }
}
```

This is a **standalone template illustration**: if run on a cluster that already executed Section 6, this template does not alter the previously created index. Templates normally apply **at new index creation time** and only match configured patterns. Check ordering/priorities when multiple templates exist and avoid collisions with built-in templates.

If `v002` changes mappings, create a template matching `catalog-products-dev-v002-*` or specify mappings explicitly when creating the index. Never use an overly broad pattern like `catalog-*` that applies an incompatible mapping across every dataset in the domain.

Useful verification commands:

```http
GET /_index_template/catalog-products-dev-v001-template
POST /_index_template/_simulate_index/catalog-products-dev-v001-000002
GET /catalog-products-dev-v001-000001/_mapping
```

Once naming conventions are stable, **ILM**, retention, or snapshot policies can attach by pattern. However, lifecycle policies, snapshot repositories, and access privileges must be configured separately; **an index name alone does not enforce retention, encryption, or backups**.

## 11. Designing Names Across Multiple Teams, Regions, or Tenants

No single token sequence fits every organization. The five-part convention is a starting point; add tokens only when they genuinely change how data is governed.

| Need | Example Variant | Considerations |
|---|---|---|
| One domain with multiple datasets | `catalog-products-prod-v001-000001`, `catalog-reviews-prod-v001-000001` | Keep domain/dataset conventions uniform. |
| Legal region or data residency | `catalog-products-eu-prod-v001-000001` | Add region only if architecture truly segregates data; names alone do not guarantee residency. |
| Independent tenants and small tenant count | `catalog-products-tenant42-prod-v001-000001` | Evaluate index-per-tenant, shard overhead, and privilege limits before adopting. |
| Large number of small tenants | Shared index with tenant ID field and proper routing. | Index name need not embed tenant; access control must independently protect data. |
| Daily/monthly partitioned data | `orders-audit-prod-2026.11.29-000001` | Add dates only when time-based administration is needed; never confuse dates with schema versions. |

If adding `region` or `tenant`, publish a **new naming convention spec version** and update templates/roles/dashboards and migration scripts. Avoid arbitrarily dropping tokens in the middle so automated parsers never misidentify `env`.

### 11.1. Why Should You Not Default to One Index per Tenant?

Every index adds metadata, mappings, shards, and cluster state overhead. Thousands of small tenants creating thousands of indices waste resources and can destabilize the cluster. Choosing between dedicated indices and shared indices must weigh scale, tenancy, authorization, query patterns, load, and data policies.

**An index name is merely an administrative label.** If tenant security is needed inside a shared index, use proper Elasticsearch security and application authorization; never treat `tenant42` in an index name as an access control.

## 12. New Name Approval Workflow and Automated Checks

A project can maintain a minimal **naming contract**:

```yaml
# Team convention documentation example, not elasticsearch.yml.
index_name_pattern: "<domain>-<dataset>-<env>-v<version>-<generation>"
domains: [catalog, orders, billing]
environments: [dev, stg, prod]
version_format: "v + 3 digits"
generation_format: "6 digits"
read_alias_pattern: "<domain>-<dataset>-<env>-read"
write_alias_pattern: "<domain>-<dataset>-<env>-write"
```

Example validation regex for **a fixed internal convention** (not the full grammar accepted by Elasticsearch):

```regex
^(catalog|orders|billing)-[a-z][a-z0-9]*-(dev|stg|prod)-v[0-9]{3}-[0-9]{6}$
```

This regex accepts only the three registered domains and a single-token dataset. Adding a new domain/dataset requires updating the approved registry. Applications should also check **UTF-8 byte length**, collisions with existing indices/aliases/data streams, and template pattern overlaps.

Checklist when creating a name:

1. **Domain:** which team owns it and which bounded context does the data belong to?
2. **Dataset:** does it represent documents sharing the same mapping and purpose?
3. **Environment:** does it match the cluster/project and `dev/stg/prod`?
4. **Schema version:** what change warrants a new version? Is there a migration/reindex plan?
5. **Generation:** is rollover used, or is `000001` simply the first physical version?
6. **Aliases:** do applications use stable read/write aliases instead of hard-coded physical indices?
7. **Templates and privileges:** do `index_patterns`, ILM, mappings, and roles scope accurately?
8. **Observability:** can dashboards, logs, alerts, snapshots, and admin commands filter by domain/env?

In CI or deployment scripts, a validator can block non-conforming names **before sending PUT index**. The validator should verify tokens, syntax, UTF-8 byte limit, existing resource conflicts, and approved schema versions—rather than running a regex alone and assuming safety.

## 13. Common Index Naming Mistakes

| Anti-Pattern | Problem | Better Approach |
|---|---|---|
| `products` | Hides domain, env, version, and lifecycle. | `catalog-products-prod-v001-000001` and alias `catalog-products-prod-read`. |
| `Products-PROD-V1` | Uppercase letters are invalid in index names. | Use lowercase and normalized tokens. |
| `prod-products-v2-new-final` | Unclear domain; ad-hoc suffixes cannot be automated cleanly. | Use structured schema version and generation rules. |
| `catalog-products-prod-v001-000002` just for an app redeploy | Generation becomes a fake deploy counter, breaking rollover semantics. | Increment generation only when intentionally creating a new physical index. |
| `catalog-products-prod-read-v001` as the sole alias | Forces app changes during migrations. | Use stable alias `catalog-products-prod-read`. |
| Using `catalog-*` for index deletion | Can match multiple environments or datasets unexpectedly. | Verify an explicit list of indices; destructive commands need concrete targets. |
| Using `v009` to mean Elasticsearch 9 | Confuses engine version with schema version. | Track engine versions in inventory/deployment specs; index names reflect schema only. |
| Keeping a `v001` mapping template matching `v002` too | New indices receive the wrong mapping. | Scope templates by version/dataset and check with `simulate_index`. |
| Treating `logs-nginx.access-prod` as a manual index and editing `.ds-*` directly | Confuses data streams with Elasticsearch-managed backing indices. | Access data streams via the stream name and proper templates/lifecycle. |
| Relying on alias filters for authorization | Some APIs, notably document retrieval by ID, bypass alias filters. | Use Elasticsearch security privileges and protect data at the proper layer. |

## 14. Practice Exercises

**Exercise 1: Design names by domain and environment.** Pick three datasets `products`, `invoices`, `events` under domains `catalog`, `billing`, `orders`. Generate names for `dev`, `stg`, `prod` with schema `v001` and generation `000001`.

*Sample answer:* `catalog-products-prod-v001-000001`, `billing-invoices-stg-v001-000001`, `orders-events-dev-v001-000001`. Remaining combinations follow the exact same pattern.

**Exercise 2: Diagnose invalid names.** Explain what is wrong with `Catalog-Products`, `/catalog-products`, `catalog products`, `_catalog-products`, and `products:prod`.

*Answer:* uppercase letters; contains/starts with `/`; contains space; starts with `_`; contains `:`. All violate Create Index API naming rules.

**Exercise 3: Distinguish schema version and generation.** Why might `catalog-products-prod-v001-000010` not have a newer mapping than `catalog-products-prod-v001-000002`?

*Answer:* both belong to **v001**; `000010` is merely a higher physical generation, e.g., from rollover.

**Exercise 4: Write aliases for migration.** An app currently uses `catalog-products-dev-read` and `catalog-products-dev-write` pointing to `v001-000001`. Outline how to create `v002`, reindex, verify, and switch aliases without changing application names.

*Answer:* create destination `catalog-products-dev-v002-000001` with the target mapping; reindex; handle changes arriving during reindexing; use one `POST /_aliases` request to remove/add both aliases; inspect the response and read back alias targets.

**Exercise 5: Choose index vs. data stream.** One dataset stores immutable logs without ID-based updates, has `@timestamp`, and requires retention; another stores products with stock updated every minute. Pick the model and naming for each.

*Answer:* logs fit a **data stream** (e.g., `logs-shop.access-prod`); products fit a **regular index with aliases** (e.g., `catalog-products-prod-v001-000001` with `-read`/`-write` aliases).

**Exercise 6: Explain security boundaries.** If `orders-events-prod-v001-000001` contains `prod`, are dev accounts automatically blocked from it?

*Answer:* no. Proper privileges, cluster/project isolation, and credential controls are required.

## 15. References

- [Elastic — Create an index API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-create): validity constraints for index names.
- [Elastic — Index fundamentals](https://www.elastic.co/docs/manage-data/data-store/index-basics): designing names, aliases, templates, lifecycle, and shards.
- [Elastic — Aliases](https://www.elastic.co/docs/manage-data/data-store/aliases): aliases, `is_write_index`, alias switching, and filter limitations.
- [Elastic — Update aliases API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-update-aliases): updating multiple aliases in one request.
- [Elastic — Reindex API examples](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/reindex-indices): copying data into a new physical index.
- [Elastic — Index rollover](https://www.elastic.co/docs/manage-data/lifecycle/index-lifecycle-management/rollover): creating new generations and alias rollover conditions.
- [Elastic — Data streams](https://www.elastic.co/docs/manage-data/data-store/data-streams): logical data stream names and backing indices.
- [Elastic — Elastic Agent data stream naming](https://www.elastic.co/docs/reference/fleet/data-streams): `type-dataset-namespace`.
- [Elastic — Index templates](https://www.elastic.co/docs/manage-data/data-store/templates): template matching, priority, and consistent mapping deployment.

A naming convention should achieve two goals in parallel: **physical index names clearly describe the data's domain, environment, and version**, while **aliases give applications stable addresses**. Combined with templates, lifecycle policies, and proper privileges, teams can scale indices, evolve mappings, and migrate data safely while keeping systems observable and easy to operate.
