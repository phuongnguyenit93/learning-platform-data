# Designing Multi-Tenant Models with Shared or Dedicated Indices

## 1. The Multi-Tenancy Problem in Elasticsearch

A SaaS platform can serve hundreds or thousands of businesses. Each business (tenant, or organizational customer) owns its own products, orders, and users. All of them need full-text search, Query DSL filtering, aggregations, and sometimes vector search. The system must guarantee:

- Tenant A can view and modify only A's data.
- Queries for small tenants remain fast even while a large tenant is bulk-ingesting data or running heavy reports.
- Growing tenant counts do not force the cluster to spawn excessive tiny shards and exhaust resources.
- Mappings and analyzers can evolve, or large tenants can be moved to dedicated infrastructure with minimal application disruption.
- Storage, CPU, and operational costs align with each tenant's scale.

Elasticsearch stores documents in **indices**, where each index consists of **primary shards** and optional **replica shards**. Thus, the central modeling decision is: **all tenants share an index**, **each tenant gets its own index**, or **a hybrid of both**.

This lesson belongs to the **Document Modeling** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module. Its material links index selection with mappings, analyzers, Query DSL, relevance scoring, aggregations, vector search, shard management, security, and Java/Spring Data Elasticsearch integration. The focus is data modeling and tenant boundaries, not merely index naming conventions.

### Learning Objectives

After this lesson, you will be able to:

1. Compare shared indices, dedicated indices, and hybrid models across cost, flexibility, scalability, and isolation.
2. Design tenant keys, `_id`, mappings, and custom routing to prevent document collisions or cross-tenant query leaks.
3. Explain why a `tenant_id` filter, routing, and filtered aliases **do not by themselves constitute a secure access-control mechanism**.
4. Practice creating indices, indexing documents, and running tenant-scoped searches and aggregations.
5. Recognize the impact of shard count, mega-tenants, field counts, and diverse workloads.
6. Plan splitting out large tenants, reindexing, swapping aliases, and integrating within Java/Spring Boot applications.

## 2. Understanding the Layers of Data Isolation

A multi-tenant application involves several layers of isolation that must not be conflated:

| Layer | Example | Isolation Level |
|---|---|---|
| Document | `tenant_id` as a `keyword` field on every document | Shares index and shards; application must scope every query, update, and delete. |
| Shard | Using custom routing by tenant in a shared index | Groups a tenant's data into specific shards; **not** a security boundary or independent hardware allocation. |
| Index | `tenant-a-products-v1`, `tenant-b-products-v1` | Mappings, settings, lifecycle policies, and index privileges can be managed per tenant. |
| Cluster | Large tenants get a dedicated cluster | Stronger isolation of resources, failures, and operations, at higher cost. |
| Application | Identity, authorization, audit, rate limits, quotas | Determines who is allowed to access which tenant; enforced before calling Elasticsearch. |

Merely adding `tenant_id` does not make Elasticsearch reject an unfiltered query. Merely setting `routing` does not secure data: routing selects shards, not allow/deny policies.

A secure system derives the authorized tenant from a **verified identity/session/token**, enforces permissions on every API, and restricts credentials used to talk to Elasticsearch. Elasticsearch-level security features such as index privileges, document-level security (DLS), or field-level security (FLS) can add another layer depending on version, license, and deployment tier.

## 3. Option A: One Shared Index for Many Tenants

### 3.1. Data Structure

Each resource type has one or a group of shared indices. For example, `saas-products-v1` holds products from all organizations:

```json
{
  "tenant_id": "tenant-a",
  "product_id": "p-1001",
  "name": "Wireless Mechanical Keyboard",
  "category": "keyboard",
  "price_vnd": 1290000,
  "active": true
}
```

Another document has `tenant_id: "tenant-b"` inside the same index. Map `tenant_id` as `keyword` for exact filtering and aggregations.

```text
                SaaS search service
                         |
                         v
              index: saas-products-v1
             +------------------------+
             | shard 0       shard 1  |
             | Tenant A      Tenant B |
             | Tenant C      Tenant D |
             | ...          ...       |
             +------------------------+
                same mapping / settings
```

The diagram illustrates logical distribution. Without custom routing, one tenant's documents spread across shards. With tenant routing, multiple small tenants still share the same shard.

### 3.2. Advantages

- **Fewer indices and shards** than creating a separate index per small tenant.
- Easy to share mappings, analyzers, index templates, and operational pipelines.
- Handles vast numbers of tenants with small document counts per tenant without linear index growth.
- Uniform schema updates roll out once across the shared dataset.
- Simplifies system-wide trend analytics where access policies allow, since data sits in one structure.

### 3.3. Disadvantages and Risks

- **Missing tenant filter bugs** can expose another customer's data if access control relies solely on app logic.
- Tenants share shards, CPU, heap, I/O, refreshes/merges, and search resources; heavy tenants can cause *noisy neighbor* interference.
- Mappings and analyzers must align. One tenant wanting a different field type risks schema conflicts or bloated field counts.
- Per-tenant snapshot/restore, retention policies, deletion, and governance are harder than with separate indices.
- If routing strictly by tenant ID, a massive tenant risks creating a **hot shard**, concentrating most of its writes and queries on one shard.

This model fits **very many small-to-medium tenants** with similar schemas, moderate resource-isolation needs, and disciplined authorization enforcement.

## 4. Option B: A Dedicated Index per Tenant

Each tenant gets its own physical index and optional aliases:

```text
                 SaaS search service
                          |
               tenant-aware resolver
                 /        |         \
                v         v          v
       tenant-a-products  tenant-b-products  tenant-c-products
              |                 |                 |
        index v1            index v1           index v1
         shard(s)            shard(s)           shard(s)
```

For example:

- `tenant-a-products-v1` holds tenant A's products.
- `tenant-b-products-v1` holds tenant B's products.
- `tenant-a-products-read` and `tenant-a-products-write` are A's aliases.

### Advantages

1. **Clear index boundaries:** index privileges, aliases, and lifecycle policies can be managed per tenant.
2. **Mapping/settings flexibility:** special tenants can have custom analyzers, shard counts, retention, or vector configs.
3. **Easier lifecycle management:** snapshot, restore, reindex, or delete one tenant's index under authorized workflows.
4. **Clearer per-tenant sizing:** index size and resource usage stats are directly visible.
5. **Easier promotion of large tenants:** indices/aliases or even clusters can be migrated on plan.

### Disadvantages

1. Every index requires at least one primary shard; large tenant counts create **small shards** and heavy cluster-state metadata.
2. Replicas multiply shard copies. For instance, 2,000 tenants × (1 primary + 1 replica) already produces **4,000 shard copies** for just one entity type.
3. Managing thousands of indices, templates, aliases, and roles complicates provisioning, schema upgrades, and monitoring.
4. Even with separate indices, sharing one cluster and nodes means CPU/I/O/heap remain shared. **Separate indices do not guarantee isolated hardware resources.**
5. Cross-tenant searches must fan out across many indices and shards.

This model fits **fewer tenants with large datasets**, distinct lifecycles, differing schemas, or index-level access rules. Never spawn a dedicated index per tiny tenant simply because you can.

## 5. Option C: Hybrid Shared and Dedicated Indices

In practice, a **hybrid** model is often effective:

- Small tenants share `saas-products-shared-v1`.
- Large or custom-requirement tenants use `tenant-enterprise-x-products-v1`.
- The application maintains a **tenant catalog** tracking placement: shared vs. dedicated, read/write alias names, routing policy, and schema version.

```text
           Authenticated Tenant
                     |
                     v
            Tenant placement catalog
             /                    \
        small tenants          large tenants
             |                    |
             v                    v
       shared index        dedicated index/cluster
       + tenant filter        + tenant authorization
       + custom routing       + dedicated policy
             \                    /
              \                  /
               v                v
                Search service API
```

**Tenant placement must be controlled configuration data**, never constructed by concatenating an untrusted client-supplied tenant string directly into an index name. Tenants can move between tiers as volume or SLA needs evolve, provided migration state and consistency are managed.

### Quick Comparison Table

| Criterion | Shared Index | Dedicated Index | Hybrid |
|---|---|---|---|
| Thousands of small tenants | Efficient on shard overhead | High metadata and shard overhead | Small tenants share; large ones separate |
| Identical schemas | Convenient | Repeats config without templates | Convenient with a standard schema |
| Divergent schemas | Prone to conflicts | Easy to customize | Customizable for special tiers |
| Operational isolation | Harder | Stronger at index level | Flexible |
| Strict hardware isolation | No | No if on same cluster | Can isolate cluster for top tiers |
| Uneven growth | Risk of hot shards | Easy to scale one tenant | Easy to graduate large tenants |
| Operational overhead | Fewer indices; strict filter/security discipline | Many indices, templates, shards, roles | Adds placement catalog and migration flows |

**There is no magic threshold** like "100 tenants = shared, 101 = dedicated." Base the decision on document counts, segment sizes, query throughput, p95/p99 latency, write rates, heap headroom, recovery times, and actual isolation requirements.

## 6. Designing Tenant Keys, Document IDs, and Routing

### 6.1. `tenant_id` Is Mandatory in Shared Indices

A shared index needs a `keyword` field:

```json
{
  "mappings": {
    "properties": {
      "tenant_id": { "type": "keyword" },
      "product_id": { "type": "keyword" },
      "name": { "type": "text" }
    }
  }
}
```

Search, aggregation, update-by-query, and delete-by-query requests must enforce the caller's tenant boundary. Validating at index time alone is insufficient: if a consumer drops `tenant_id` or writes the wrong value, queries will later read wrong records.

### 6.2. `_id` in a Shared Index Must Avoid Collisions

Both Tenant A and Tenant B might have business product `p-1001`. In a shared index with `_id=p-1001`, the two documents will overwrite each other if they land on the same shard. With different custom routing, the same `_id` could even exist on **two different shards**, making unrouted GET/UPDATE/DELETE calls unpredictable.

Generate a stable `_id` unique across tenant and entity, for example:

```text
tenant-a--p-1001
tenant-b--p-1001
```

If tenant IDs or business keys can contain your delimiter, use structured encoding, escaping, or a globally unique ID from the source system—never naive collision-prone string concatenation. Never embed tokens, passwords, or PII in `_id`. Stable IDs enable idempotent retries at the identifier level, though they do not prevent stale events from overwriting newer versions.

In dedicated per-tenant indices, `_id=p-1001` works because each index provides its own ID namespace. Still, if tenants ever migrate between shared and dedicated tiers, plan ID mapping rules upfront.

### 6.3. What Does Custom Routing Do?

By default, Elasticsearch distributes documents across shards using routing metadata. You can pass `routing=tenant-a` when indexing:

```http
PUT /saas-products-shared-v1/_doc/tenant-a--p-1001?routing=tenant-a
{
  "tenant_id": "tenant-a",
  "product_id": "p-1001",
  "name": "Mechanical Keyboard"
}
```

Without partitioned routing, documents sharing the same routing value land on **the same primary shard**. When searching with `routing=tenant-a`, the coordinator targets only the shard group for `tenant-a`, reducing fan-out. Other tenants may still share that shard if their routing keys hash to the same shard ID.

Keep in mind:

- **Routing is not a security filter.** Multiple tenants can share one shard, so queries must still filter on `tenant_id`.
- **Routing must be consistent.** GET/UPDATE/DELETE for documents written with custom routing must supply the exact same routing value to locate the shard.
- **Routing does not isolate performance.** Multiple tenants share shards, and a mega-tenant can overload its assigned shard.
- **Routing does not validate tenant ownership.** Elasticsearch does not verify `_routing` matches `_source.tenant_id`. The application/pipeline must enforce consistency.
- **Never arbitrarily change the routing formula.** Changing routing on live data breaks GETs, creates duplicate documents, or scatters data inconsistently.

An advanced option for huge tenants is partitioned routing, which carries specific constraints and must be configured at index creation. Moving very large tenants into dedicated indices is usually easier to manage.

## 7. REST Lab: Creating a Shared Index and Enforcing Tenant Scope

Run these examples in Kibana Dev Tools on a test cluster. Index names are chosen specifically to avoid production data. Setting `number_of_replicas: 0` suits a single-node lab only; design proper replication for fault-tolerant deployments.

### Step 1 — Create an Index Requiring Routing

```http
PUT /saas-products-shared-v1
{
  "settings": {
    "number_of_shards": 3,
    "number_of_replicas": 0
  },
  "mappings": {
    "_routing": {
      "required": true
    },
    "dynamic": "strict",
    "properties": {
      "tenant_id": { "type": "keyword" },
      "product_id": { "type": "keyword" },
      "name": {
        "type": "text",
        "fields": {
          "raw": { "type": "keyword", "ignore_above": 256 }
        }
      },
      "category": { "type": "keyword" },
      "price_vnd": { "type": "long" },
      "active": { "type": "boolean" },
      "created_at": { "type": "date" }
    }
  }
}
```

Explanation:

1. `tenant_id` and `category` are `keyword` for filtering/aggregations.
2. `name` handles full-text search; `name.raw` handles exact match/sort/aggregations.
3. `price_vnd` uses `long` for integer VND currency units.
4. `dynamic: strict` blocks undeclared fields in source docs, though it **does not check whether a tenant is authorized to write**.
5. `_routing.required: true` forces writes to provide a routing parameter. It does not check that routing equals `tenant_id`; the application must enforce that.

### Step 2 — Index Two Tenants with Globally Unique IDs

```http
PUT /saas-products-shared-v1/_doc/tenant-a--p-1001?routing=tenant-a&refresh=wait_for
{
  "tenant_id": "tenant-a",
  "product_id": "p-1001",
  "name": "Wireless Mechanical Keyboard",
  "category": "keyboard",
  "price_vnd": 1290000,
  "active": true,
  "created_at": "2026-11-29T03:00:00Z"
}

PUT /saas-products-shared-v1/_doc/tenant-b--p-1001?routing=tenant-b&refresh=wait_for
{
  "tenant_id": "tenant-b",
  "product_id": "p-1001",
  "name": "Office Keyboard",
  "category": "keyboard",
  "price_vnd": 550000,
  "active": true,
  "created_at": "2026-11-29T03:10:00Z"
}

PUT /saas-products-shared-v1/_doc/tenant-a--p-1002?routing=tenant-a&refresh=wait_for
{
  "tenant_id": "tenant-a",
  "product_id": "p-1002",
  "name": "Wireless Mouse",
  "category": "mouse",
  "price_vnd": 490000,
  "active": true,
  "created_at": "2026-11-29T03:20:00Z"
}
```

The lab uses `refresh=wait_for` so searches immediately reflect writes. Production pipelines typically rely on periodic refresh intervals to conserve resources under high write throughput.

### Step 3 — Searches Must Include Both Routing and Tenant Filter

```http
GET /saas-products-shared-v1/_search?routing=tenant-a
{
  "size": 10,
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "wireless" } }
      ],
      "filter": [
        { "term": { "tenant_id": "tenant-a" } },
        { "term": { "active": true } }
      ]
    }
  }
}
```

The two mechanisms have distinct roles:

- `routing=tenant-a` **narrows the target shard** matching how data was written.
- `term tenant_id=tenant-a` **filters matching documents** in the query.

In a SaaS app, the server must **bind the tenant from an authenticated identity**, never trusting a client-supplied `tenant_id`. Even with a correct filter, filtering alone is not a complete security boundary if the Elasticsearch credentials grant access to the entire index.

### Step 4 — GET/UPDATE/DELETE Must Supply Matching Routing

```http
GET /saas-products-shared-v1/_doc/tenant-a--p-1001?routing=tenant-a

POST /saas-products-shared-v1/_update/tenant-a--p-1001?routing=tenant-a&refresh=wait_for
{
  "doc": {
    "price_vnd": 1190000
  }
}

GET /saas-products-shared-v1/_doc/tenant-a--p-1001?routing=tenant-a
```

ID-based updates do not filter by `tenant_id` like Query DSL. Perform authorization before executing ID-based calls. Passing wrong routing or omitting routing (when required) fails or returns not found depending on the operation.

### Step 5 — Aggregations Must Never Mix Another Tenant's Data

```http
GET /saas-products-shared-v1/_search?routing=tenant-a
{
  "size": 0,
  "query": {
    "term": {
      "tenant_id": "tenant-a"
    }
  },
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10
      }
    },
    "average_price": {
      "avg": {
        "field": "price_vnd"
      }
    }
  }
}
```

Never filter `hits.hits` in Java after receiving a response while keeping aggregations from an unfiltered index query. Aggregations execute server-side; omitting the tenant filter **leaks aggregate metrics across tenants** even if you hide unauthorized hits.

### Step 6 — Inspect Shards

```http
GET /_cat/shards/saas-products-shared-v1?v

GET /saas-products-shared-v1/_search_shards?routing=tenant-a

GET /saas-products-shared-v1/_search_shards?routing=tenant-b
```

`_search_shards` shows target shards for a given routing key. Two tenants can land on the same shard due to hashing and finite shard counts; never assume routing guarantees each tenant a private shard.

## 8. Security: Do Not Treat Filtered Aliases as Authorization Boundaries

Elasticsearch supports filtered aliases:

```http
POST /_aliases
{
  "actions": [
    {
      "add": {
        "index": "saas-products-shared-v1",
        "alias": "tenant-a-products-search",
        "filter": {
          "term": { "tenant_id": "tenant-a" }
        },
        "search_routing": "tenant-a"
      }
    }
  ]
}
```

This alias standardizes **search queries** for tenant A and narrows shard targeting. However, **filtered aliases are not a security boundary**, because:

1. Alias filters apply to search queries, **not as an access filter on ID-based Get Document API calls**.
2. If the client credential also has privileges on the concrete index or another alias, it can bypass the intended filter.
3. Relying solely on an alias name does not prevent crafted requests to other paths when credentials are overly permissive.
4. Tenant isolation must extend to updates, deletes, Bulk, multi-get, update-by-query, delete-by-query, PIT, aggregations, and admin tools.

### Defense-in-Depth Layers to Combine

| Layer | Responsibility |
|---|---|
| Identity & authorization | Authenticate callers, resolve permitted tenants, enforce permissions per API. |
| Tenant-aware data access | Construct queries server-side from tenant context; never build queries from arbitrary client-supplied tenant IDs. |
| Elasticsearch credentials | Apply least-privilege roles; separate provisioning/migration rights from runtime read/write rights. |
| Document-level security | Where supported by license/deployment, configure DLS to enforce document security inside Elasticsearch as well as the app layer. |
| Network & secrets | Never expose Elasticsearch directly to end users with cross-tenant credentials; protect connections and API keys. |
| Audit & testing | Log access, write negative tests for cross-tenant queries/GETs/aggregations/CRUD, and verify denials. |

Even with dedicated indices, roles can scope privileges to a specific tenant's index, yet the application must still authenticate the tenant and verify the **resolved target path** matches the authorized identity. Separate indices on the same cluster also still share node resources.

## 9. Multi-Tenant Mapping Design: Shared Schema or Custom?

### 9.1. A Shared Schema Requires a Data Contract

In a shared index, identical field names must share identical semantics across every tenant. Never let tenant A send numeric `price` while tenant B sends text `price`, because a mapping field cannot switch types per document.

A typical shared schema includes:

- Required fields: `tenant_id`, entity ID, timestamp, status.
- Shared business fields: `name: text`, `category: keyword`, `price_vnd: long`.
- Deliberately designed extension fields: `attributes` as `nested` or `flattened` depending on query patterns.
- Vector embeddings with fixed model, dimensions, and similarity if semantic search is used.

`dynamic: strict` catches unexpected fields; `dynamic: false` retains unknown payloads in `_source` without indexing. Allowing dynamic mapping across arbitrary keys from thousands of tenants quickly causes **mapping explosion** and bloats cluster state.

### 9.2. Customizing Schemas per Tenant

If an enterprise tenant needs custom language analyzers, different vector models, or specialized nested structures, a dedicated index is usually preferable. Adding hundreds of `tenant_a_custom_field_1` fields into a shared index makes mappings unwieldy.

When using `flattened` for dynamic attribute objects, remember it lacks numeric/range semantics and object-array correlation. When queries require conditions on **the same element** of an object array, `nested` is required and carries its own storage and query costs.

### 9.3. Analyzers, Relevance Scoring, and Vector Search Across Tenants

In BM25 full-text search, per-shard term statistics reflect the combined content of all tenants sharing that shard. A small tenant's rankings can be subtly influenced by another tenant's corpus; a tenant filter does not create an isolated statistical corpus.

If tenants require bespoke relevance tuning, dedicated indices simplify per-tenant configs, evaluation, and mappings. Even then, scores are not automatically identical to a single-shard global corpus if a dedicated index spans multiple shards.

For vector search, embedding dimensions, models, and ANN configurations also come into play. Tenants with incompatible vector dimensions or models cannot easily share one `dense_vector` field. Group by compatible models or split into dedicated indices rather than forcing all tenants onto one `dense_vector` mapping.

## 10. Shard Management and Mega-Tenant Risks

### 10.1. Why Index-per-Tenant Has Baseline Overhead

Each shard is a Lucene index carrying segments, metadata, caches, and management overhead; even tiny shards consume resources. Large numbers of tiny indices inflate cluster state, shard allocation work, recovery, file handles, heap usage, and coordination overhead.

For example, 3,000 tenants each with 1 index (1 primary + 1 replica) already equals 6,000 shard copies for **a single document type**. Multiply by orders, tickets, logs, and vectors, and shard counts explode. This illustrates scale dynamics rather than a hard universal threshold.

### 10.2. Why Tenant Routing Can Create Hot Shards

If tenant A holds 200 million documents with fixed `routing=tenant-a`, its entire workload lands on one shard group. That shard grows far larger than siblings, skewing writes, merges, queries, and recovery.

Mitigation paths to evaluate:

- Move mega-tenants into dedicated indices with appropriately sized primary shard counts.
- Evaluate partitioned routing if design requirements and server version support it; never toggle it casually on live indices.
- Separate workloads with vastly different characteristics (e.g., product catalog search vs. logs) into dedicated indices.
- Curb expensive queries, cap response sizes, and use PIT/`search_after` for deep pagination.
- Monitor per-tenant consumption and enforce application-level rate limits and quotas.

Never size shards solely by tenant count. Base sizing on shard GB, shards per node, ingest/refresh rates, p95/p99 search latency, per-tenant QPS, tenant skew, and single-shard recovery time after node failures.

### 10.3. Aliases and Lifecycle

For dedicated indices, use `tenant-a-products-read` and `tenant-a-products-write` as logical names pointing to physical `tenant-a-products-v1`. This enables versioned reindexing/migrations without changing runtime app code.

In shared indices, aliases still help version schemas, though **one index serves many tenants**: swapping a shared alias affects every tenant on it. Do not assume a single tenant with special retention rules can delete dedicated shards merely via `tenant_id`.

Snapshots operate at physical index granularity; restoring **one tenant** inside a shared index requires extracting/filtering documents and checking consistency. Snapshots are backup/recovery mechanisms, not substitutes for tenant authorization.

## 11. Practicing with Dedicated Indices and Tenant Aliases

Suppose tenant B needs a dedicated index for custom mappings or SLAs. Create the index:

```http
PUT /tenant-b-products-v1
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "tenant_id": { "type": "keyword" },
      "product_id": { "type": "keyword" },
      "name": {
        "type": "text",
        "fields": {
          "raw": { "type": "keyword", "ignore_above": 256 }
        }
      },
      "category": { "type": "keyword" },
      "price_vnd": { "type": "long" },
      "active": { "type": "boolean" },
      "created_at": { "type": "date" }
    }
  },
  "aliases": {
    "tenant-b-products-read": {},
    "tenant-b-products-write": {
      "is_write_index": true
    }
  }
}
```

Keep `tenant_id` inside dedicated-index documents for auditing, reconciliation, and potential reverse migration. You can use the business ID directly as `_id`, since the index holds only one tenant:

```http
PUT /tenant-b-products-write/_doc/p-1002?refresh=wait_for
{
  "tenant_id": "tenant-b",
  "product_id": "p-1002",
  "name": "27-Inch Monitor",
  "category": "monitor",
  "price_vnd": 3690000,
  "active": true,
  "created_at": "2026-11-29T04:00:00Z"
}

GET /tenant-b-products-read/_search
{
  "query": {
    "match": {
      "name": "monitor"
    }
  }
}
```

In production, the tenant-aware resolver selects these aliases only when the identity is authorized for tenant B. On a dedicated index, skip tenant-based custom routing unless needed for performance; arbitrary routing adds complexity to GET/update/delete calls.

## 12. Migrating a Tenant from a Shared Index to a Dedicated Index

This operation requires care because live writes may continue during reindex. Suppose tenant A outgrows `saas-products-shared-v1` and moves to `tenant-a-products-v1`.

### Logical Workflow

1. **Define tenant and scope:** only tenant A, affected entities, authorization rules, and ID/routing changes.
2. **Create destination index** with target mappings, analyzers, shard counts, replicas, and aliases.
3. **Load initial data snapshot:** reindex A's documents from the shared index or rebuild directly from the source database.
4. **Capture concurrent changes:** use event logs/outbox, sequence/version numbers, or catch-up streams so writes/deletes during copy are not lost.
5. **Reconcile:** verify document counts, IDs, fields, search results, and tenant aggregations via real application flows.
6. **Switch tenant placement:** update the resolver/aliases via a stateful cutover supporting rollback and concurrent-write control.
7. **Clean up shared index data carefully:** delete old records only after verification, as premature deletion causes data loss or broken searches. Retain audit logs per policy.

### Example: Reindexing Only Tenant A's Documents

After creating `tenant-a-products-v1` with the target mapping:

```http
POST /_reindex
{
  "source": {
    "index": "saas-products-shared-v1",
    "query": {
      "term": {
        "tenant_id": "tenant-a"
      }
    }
  },
  "dest": {
    "index": "tenant-a-products-v1",
    "routing": "discard"
  }
}
```

`dest.routing: "discard"` drops the source's custom routing so the dedicated index can use standard `_id`-based GET/UPDATE paths without tenant routing, assuming the destination doesn't require routing. If you also want to change `_id` from `tenant-a--p-1001` to `p-1001`, add an explicit ID-transform step checked for collisions; the command above keeps source IDs intact.

**Reindex does not copy mappings/settings or resolve concurrent writes/deletes.** Responses may include version conflicts, item failures, and long task durations; always inspect responses, reconcile, and run catch-up. Handle records deleted at the source during copying to avoid resurrecting deleted documents.

### Swapping Aliases or Tenant Placement

When each tenant has dedicated indices/aliases, prepare destination aliases and update the routing catalog. If the app previously pointed one shared alias at all tenants, **never point that shared alias at A's dedicated index**, or every other tenant will break.

In a hybrid architecture, updating A's placement catalog entry under version control is the natural pattern. At cutover, coordinate in-flight requests, legacy ingest workers, retry consumers, and delete events. Depending on business constraints, use brief write pauses, verified dual-writes, or log catch-up to a known checkpoint before switching.

## 13. Java / Spring Boot Integration: Tenant-Aware Access

Applications must separate **resolving the authorized tenant** from **constructing Elasticsearch requests**. This Java API Client snippet demonstrates a shared-index flow given an already-authorized tenant context:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.Refresh;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import java.io.IOException;
import java.util.Map;

public class TenantProductSearch {
    private final ElasticsearchClient client;
    private final String sharedIndex = "saas-products-shared-v1";

    public TenantProductSearch(ElasticsearchClient client) {
        this.client = client;
    }

    // authorizedTenantId must come from an authenticated identity,
    // never directly from an untrusted client query parameter.
    public void save(String authorizedTenantId, String productId,
                     Map<String, Object> source) throws IOException {
        // Validate source.tenant_id == authorizedTenantId
        // before indexing; never trust caller-supplied tenant_id values.
        String id = authorizedTenantId + "--" + productId;
        client.index(i -> i
            .index(sharedIndex)
            .id(id)
            .routing(authorizedTenantId)
            .document(source)
            .refresh(Refresh.WaitFor));
    }

    public SearchResponse<Map> search(String authorizedTenantId)
            throws IOException {
        return client.search(s -> s
            .index(sharedIndex)
            .routing(authorizedTenantId)
            .size(10)
            .query(q -> q.bool(b -> b
                .filter(f -> f.term(t -> t
                    .field("tenant_id")
                    .value(authorizedTenantId))))),
            Map.class);
    }
}
```

This illustrates API design; the `validate source.tenant_id` comment must be **implemented in real code** before production use. The ID concatenation shown is safe only if tenant/product components are normalized and cannot produce ambiguous collisions; use unambiguous encoding in real systems.

A production service also needs:

- User/tenant/role authorization before reaching Elasticsearch.
- A resolver consulting the placement catalog to select shared vs. dedicated indices; never interpolate raw tenant input into URLs.
- Mandatory tenant filters on all searches, counts, and aggregations; routing matching write policies.
- Authorization checks on ID-based operations, Bulk, reindex, and delete-by-query—not just search.
- Version control, retries, timeouts, circuit breakers, and per-tenant rate limiting.
- Audit logging of normalized tenant IDs without leaking credentials or sensitive payloads.

In Spring Data Elasticsearch, wrap repositories or `ElasticsearchOperations` inside a tenant-aware service. Never let controllers call `findAll()` or unfiltered queries on a shared-index repository. For dynamic per-placement index names, verify how your Spring Data version supports index coordinates, routing, and custom queries.

### Recommended Service Architecture

```text
HTTP request
  |
  v
Authentication / Authorization
  | -> authorized tenant_id
  v
Tenant-aware SearchService
  | -> resolve index placement
  | -> attach tenant filter if shared
  | -> attach routing if shared policy requires
  | -> enforce checks on CRUD / aggregations / exports
  v
Elasticsearch Java Client / Spring Data Operations
  |
  v
Shared index or dedicated index
```

If the service authenticates to Elasticsearch with a cluster-wide API key, a single code path omitting the filter risks data exposure. Narrow Elasticsearch-layer privileges where feasible and add dedicated negative integration tests for cross-tenant access.

## 14. Monitoring and Key Metrics

Evaluate multi-tenancy strategies using real workload metrics rather than tenant counts alone.

| Metric | Design Relevance |
|---|---|
| Tenant count by size tier | Reveals whether small tenants dominate or a few large ones skew load. |
| Document count / bytes per tenant | Estimates when large tenants should move to dedicated indices. |
| Shards per node, shard size | Spots small-shard overhead or oversized shards. |
| Indexing throughput and refresh/merge times | Shows whether heavy-write tenants impact neighbors. |
| Search QPS, p95/p99 latency per tenant | Detects noisy neighbors and tier SLAs. |
| Queries carrying proper tenant context | Flags missing filters/routing via logs or instrumentation. |
| Bulk item failures, rejected requests, circuit breakers | Reveals cluster saturation or mapping/pipeline issues. |
| Reindex/catch-up duration and reconciliation drift | Verifies operational readiness to migrate growing tenants. |

Useful diagnostic REST APIs:

```http
GET /_cat/indices/saas-products-shared-v1?v

GET /_cat/shards/saas-products-shared-v1?v

GET /saas-products-shared-v1/_stats/indexing,search,refresh,merge,store

GET /_cluster/health
```

These report index-, shard-, or cluster-level stats; they do not automatically break down metrics **per tenant** inside a shared index. To measure per-tenant load, emit cardinality-controlled tenant metric labels, categorize requests, or use structured logs/tracing. Avoid unbounded tenant labels that cause monitoring cardinality explosions.

## 15. Common Issues and Fixes

| Error / Symptom | Cause | Fix |
|---|---|---|
| Search returns another tenant's products | Query missing/misconfigured `tenant_id` filter or wrong index resolver | Enforce authenticated tenant context, mandatory filters, cross-tenant tests, consider DLS. |
| GET by `_id` returns wrong tenant's data | Missing ID-level authorization; filtered aliases do not guard GET | Check authorization before GET, namespace IDs, apply Elasticsearch-layer security. |
| GET returns not found even though search finds it | Document indexed with custom routing, GET omitted/used wrong routing | Store and pass consistent routing across GET/UPDATE/DELETE. |
| Same `_id` has two records on different shards | Same ID written with different routing keys | Use globally unique stable IDs, validate routing, never alter routing policies casually. |
| Small tenants see slow searches during a large tenant's bulk load | Noisy neighbor sharing shard I/O, CPU, and merges | Measure per tenant, rate-limit, tune queries, isolate large tenants. |
| Cluster state/heap grows as tenants sign up | Too many small dedicated indices/shards | Consolidate small tenants into shared indices, reduce small shards, review replicas/templates. |
| Unexpected fields appear in mapping | Inconsistent dynamic fields across tenants | Enforce schema contract, `dynamic: strict/false`, `flattened`/dedicated index for custom schemas. |
| Migration misses recently updated documents | Reindex missed concurrent writes/deletes | Use outbox/event log, catch-up, checkpoints, reconciliation, and controlled cutover. |
| Aggregation displays total revenue across all customers | Aggregations ran before client-side hit filtering | Apply tenant filter **inside the Elasticsearch query** prior to aggregations. |
| Filtered alias looks fine yet another API leaks cross-tenant data | Alias is not a security boundary; credentials are too broad | Enforce end-to-end authorization, least-privilege roles, and DLS where available. |

## 16. Scenarios and Self-Check Questions

### Scenario A: 5,000 Small Tenants

A SaaS platform has 5,000 tenants averaging a few thousand products each, identical schemas, and many tenants rarely searched. Analyze:

1. Why could creating 5,000 indices × 2 shard copies cause heavy operational overhead?
2. With a shared index, which field must exist and where must filtering/authorization be enforced?
3. How does custom routing reduce fan-out, and when can it create hot shards?
4. Should filtered aliases serve as a security barrier? Why or why not?

### Scenario B: One Rapidly Growing Enterprise Tenant

Tenant X generates 70% of data and most search traffic in the shared index. They also want custom analyzers, a different vector embedding model, and separate snapshot/restore schedules. Propose:

1. When should X move to a dedicated index or cluster?
2. How should destination mappings, settings, and shard counts be chosen?
3. How should data copying, change catch-up, placement switching, and reconciliation work?
4. Why does simply running `_reindex` and swapping an alias immediately risk losing updates?

### Check Questions

1. In a shared index, is `_id` guaranteed unique across the entire cluster? Why namespace IDs by tenant?
2. Does routing by tenant automatically stop a user from querying another tenant's data?
3. What is the difference between index isolation and cluster isolation for CPU/heap/I/O?
4. Why can one huge tenant with `routing=tenant-id` skew load?
5. Is filtering `hits.hits` in Java enough to keep aggregations from leaking another tenant's numbers?
6. Why should systems with many small tenants avoid scaling shard count linearly with tenant count?
7. When is per-tenant mapping worth the cost of maintaining separate indices?
8. Does adding `tenant_id` to `_source` replace authorization and DLS?
9. After moving a tenant from shared to dedicated, why must you watch IDs, routing, and late events?
10. Which metrics should trigger migrating a tenant before SLAs degrade?

## 17. References

- [Index routing](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/mapping-routing-field) — `_routing` metadata and custom routing.
- [Search API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-search) — querying indices, aliases, routing, and search responses.
- [Document-level and field-level security](https://www.elastic.co/docs/deploy-manage/users-roles/cluster-or-deployment-auth/controlling-access-at-document-field-level) — restricting document/field access by deployment capabilities.
- [Aliases](https://www.elastic.co/docs/manage-data/data-store/aliases) — filtered aliases, search routing, and write indices.
- [Mapping](https://www.elastic.co/docs/manage-data/data-store/mapping) — document schema design.
- [Reindex API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-reindex) — reindexing and changing destination routing.
- [Index modules](https://www.elastic.co/docs/reference/elasticsearch/index-settings/index-modules) — index settings and configurations.

**Takeaway:** Multi-tenancy in Elasticsearch is a decision spanning **document placement, shards, mappings, access control, and operations**. Shared indices reduce baseline cost for numerous small tenants, but demand strict filtering, authorization, and noisy-neighbor management. Dedicated indices simplify per-tenant governance, at the cost of shard and operational overhead. Hybrid designs adapt per tier and migrate tenants as they grow. Regardless of model, **routing, aliases, and `tenant_id` fields never replace security policies**; data access must bind to authenticated tenants, writes and reads must stay consistent, and migrations must be rigorously verified.
