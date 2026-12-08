# Filtered and Routed Aliases: Scope and Limitations

## 1. Lesson Objectives

In Elasticsearch, an **alias** is a logical name that can point to one or more physical indices. Applications call the alias to search or write data; operators can swap the underlying indices without modifying every application request. Beyond name mapping, **index aliases** support two key capabilities:

- **Filtered alias:** attaches a Query DSL filter to the alias to restrict which documents are visible when searching through the alias.
- **Routed alias:** attaches a routing value for write operations, search operations, or both to direct requests to the appropriate shards.

This lesson belongs to the **Indexes and Aliases** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module focuses on indexing, full-text search, mappings/analyzers, Query DSL and relevance scoring, aggregations, vector search, shard administration, query optimization, security, backups, and Java or Spring Data Elasticsearch integration. Here, learners connect **index**, **shard**, and **Query DSL** concepts to design clean, consistent, well-bounded data access paths.

After this lesson, you will be able to:

1. Create and inspect index aliases using the REST API.
2. Use `filter` to restrict the set of documents searched through an alias.
3. Distinguish `routing`, `search_routing`, and `index_routing`; explain the role of custom routing at the shard level.
4. Design read aliases and write aliases, using `is_write_index` when an alias references multiple indices.
5. Identify scenarios where alias filters **do not take effect** and explain why aliases are **not security boundaries**.
6. Practice switching aliases, observe data-skew situations, and establish safe operational principles.

> **Scope of examples:** Uses **index aliases** on regular indices with the Elasticsearch JSON REST API. Data stream aliases have different write and lifecycle rules; do not extrapolate every index write-alias capability to data stream aliases. Examples in this lesson use hypothetical index names and sample data for learning in a test cluster.

## 2. From Physical Index to Logical Name

### 2.1. What Is an Alias?

Suppose a product search system has an index:

~~~http
GET /catalog_products_v1/_search
{
  "query": {
    "match": {
      "name": "tai nghe"
    }
  }
}
~~~

If applications reference `catalog_products_v1` directly in dozens of places, switching to `catalog_products_v2` for a mapping/analyzer change requires modifying or reconfiguring many clients.

Create alias `catalog_products_read` pointing to the current index:

~~~http
POST /_aliases
{
  "actions": [
    {
      "add": {
        "index": "catalog_products_v1",
        "alias": "catalog_products_read"
      }
    }
  ]
}
~~~

The application calls:

~~~http
GET /catalog_products_read/_search
{
  "query": {
    "match": {
      "name": "tai nghe"
    }
  }
}
~~~

Once the new index is prepared, administrators can **swap the alias mapping** with a single `_aliases` request containing remove and add actions. Updating the alias list within the same request is applied atomically at the relevant metadata update level; however, that operation **does not make copying data or switching write workers happen inside a distributed transaction**.

### 2.2. How Aliases Differ from Indices, Data Streams, and Query Filters

| Concept | Role | Key Point to Remember |
|---|---|---|
| **Physical index** | Holds shards, mappings, and indexed documents | Owns actual data and storage resources |
| **Index alias** | Logical name pointing to one or more indices | Can carry `filter`, `routing`, `is_write_index` |
| **Data stream** | Manages a chain of backing indices for time-series/event data | Has separate write index and rollover rules |
| **Data stream alias** | Logical name pointing to a data stream | Differs from index aliases in several write rules |
| **Query DSL filter** | Filter condition inside a single search request | Defined per request by the client or backend |
| **Alias filter** | Query DSL condition attached to the alias definition | Automatically participates in supported queries through the alias |

An alias can be viewed as a name-routing and search-access configuration layer. It **does not create a copy of documents**; documents remain inside the actual index.

### 2.3. Overview Diagram

~~~mermaid
flowchart LR
    APP["Application"] --> RA["Read alias<br/>orders_tenant_a"]
    APP --> WA["Write alias<br/>orders_write_a"]
    RA -->|"tenant filter<br/>+ search routing"| IDX[("Index orders_v1")]
    WA -->|"index routing<br/>+ write target"| IDX
    IDX --> S0["Primary shard 0"]
    IDX --> S1["Primary shard 1"]
    IDX --> S2["Primary shard 2"]
~~~

This diagram illustrates the concept only; routing values are hashed and mapped according to the index's shard rules, so **a tenant does not automatically get its own dedicated shard** and multiple tenants can share one shard.

## 3. Filtered Aliases: Limiting the Searchable Document Set

### 3.1. Syntax for Attaching a Filter

Suppose index `orders_v1` has a `tenant_id` field of type `keyword` and a `status` field of type `keyword`.

~~~http
POST /_aliases
{
  "actions": [
    {
      "add": {
        "index": "orders_v1",
        "alias": "orders_active_a",
        "filter": {
          "bool": {
            "filter": [
              { "term": { "tenant_id": "tenant_a" } },
              { "term": { "status": "active" } }
            ]
          }
        }
      }
    }
  ]
}
~~~

`filter` holds a **Query DSL** clause, just like a condition inside `query.bool.filter`. The application can write:

~~~http
GET /orders_active_a/_search
{
  "query": {
    "match_all": {}
  }
}
~~~

Search results via the alias include only documents satisfying the attached filter condition, within APIs that support alias filtering. If the client sends an additional query:

~~~http
GET /orders_active_a/_search
{
  "query": {
    "term": {
      "customer_level": "gold"
    }
  }
}
~~~

Semantically, results must satisfy **both** the alias filter and the client's query condition. Calling `match_all` does not let a client bypass the alias filter.

### 3.2. Why Are `keyword` Fields Usually Suitable?

The sample filter uses `term` for exact comparison:

~~~json
{
  "term": {
    "tenant_id": "tenant_a"
  }
}
~~~

If `tenant_id` were mapped as `text` and processed by an analyzer, the original string might not be stored intact as the expected term. Fields used for tenant IDs, statuses, region codes, role codes, or exact labels should generally be mapped as `keyword` or an appropriate dedicated type.

**Do not use `match` on an analyzed text field when exact tenant-code boundaries are required.** Wrong mappings can cause filters to miss matches or yield unpredictable results when values contain punctuation, mixed casing, or string variants.

### 3.3. Alias Filter vs. Filter in Application Queries

Two designs look similar in typical scenarios:

**Approach A — Alias carries the tenant condition:**

~~~http
GET /orders_tenant_a/_search
{
  "query": {
    "term": {
      "status": "active"
    }
  }
}
~~~

**Approach B — Client appends the tenant condition against the base index:**

~~~http
GET /orders_v1/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant_a" } },
        { "term": { "status": "active" } }
      ]
    }
  }
}
~~~

Approach A centralizes common conditions in the alias configuration. Approach B keeps conditions explicit in every request, though having multiple clients build Query DSL manually makes it easy for one place to forget the condition.

However, **both approaches still require authorization and user-context validation at a trusted layer**. Letting clients arbitrarily call the base index directly, pick another tenant's alias, or spoof a tenant ID can break data isolation requirements.

### 3.4. Does the Filter Affect Aggregations and Scoring?

In a normal search query, the set of documents participating in hits and aggregations is constrained by the alias filter along with matching search conditions. For instance, counting `active` orders through `orders_active_a` focuses on documents matching the alias filter, provided the query/aggregation structure supports it and no specialized option widens the scope beyond the query.

Example:

~~~http
GET /orders_active_a/_search
{
  "size": 0,
  "aggs": {
    "by_payment_method": {
      "terms": {
        "field": "payment_method",
        "size": 10
      }
    }
  }
}
~~~

If a document is excluded by the alias filter, do not expect it to reappear in `hits` just because the client uses `match_all`. Still, do not treat a simple alias filter as an absolute contract across **every stats endpoint, metadata API, special query, or version-specific behavior**. Verify specific APIs and enforce permissions at an independent layer.

Regarding relevance scoring, conditions in **filter context** are not scored like full-text clauses; the relevant query portion is still scored normally according to similarity and Query DSL logic. Alias filtering does not automatically alter the ranking algorithm or boosts.

### 3.5. Critical Limitation: GET by ID Does Not Apply Alias Filters

Elasticsearch documentation states clearly: **alias filters apply when using Query DSL; they do not apply when retrieving a document by ID**. Therefore, if an alias filters `status:active`, the call:

~~~http
GET /orders_active_a/_doc/order-123
~~~

**must not be relied upon to verify** that `order-123` is active. As long as the document exists and routes to an appropriate shard, the GET-by-ID API can return it even if it fails the alias filter condition.

Key distinctions:

- `GET /alias/_search`: uses search/query, so the alias filter is evaluated.
- `GET /alias/_doc/{id}`: reads by ID, so the alias filter is not applied in the same way.
- `_mget` and other ID-based APIs must also be checked against their specific contracts; never treat an alias filter as a data protection rule for these endpoints.
- A filtered alias **does not validate field values in written documents**. It does not act like a database constraint or tenant verification mechanism.

Consequence: a user permitted to see only active orders **must not be given arbitrary direct Elasticsearch access expecting the alias filter to block them from reading other IDs**.

### 3.6. Alias Filters Are Not a Security Mechanism

Situations that an alias filter alone cannot prevent:

1. **A client knows the underlying index name** and has access: they can bypass the alias in the request.
2. **A client calls another tenant's alias** if permissions allow it.
3. **A client calls GET by ID**: the alias filter does not act as an authorization check.
4. **A client writes a document through the alias**: the alias does not force `tenant_id` in the JSON payload to match the filter.
5. **Sensitive data appears in metadata or other endpoints**: search aliases do not cover every leak path.

For multi-tenant problems, combine appropriate Elasticsearch authorization—such as document/field-level security where supported and properly configured—with API/backend permissions, deriving the tenant from authenticated identity, cluster access controls, and testing ID-based endpoints. Clearly understand the scope of privileges granted on **indices/aliases** under your deployment version's security model.

## 4. Routing: Choosing Which Shard to Write or Search

### 4.1. How Does Custom Routing Work?

Elasticsearch distributes documents across primary shards based on a routing value according to the index's rules. When no custom routing is supplied, the system typically uses the document ID to compute the target shard; when custom routing is used, that value must be supplied **consistently** across operations that need to locate the shard.

Example:

~~~http
PUT /orders_v1/_doc/A-1001?routing=tenant_a
{
  "tenant_id": "tenant_a",
  "status": "active"
}
~~~

On an index designed with custom routing, corresponding GET-by-ID or update/delete operations must use the matching routing:

~~~http
GET /orders_v1/_doc/A-1001?routing=tenant_a
~~~

If the wrong routing is used, the request can hit the wrong shard and return `not_found` even though the document exists on another shard. For update/delete, wrong routing can also cause errors or unintended side effects depending on the operation path and identifier design. Never assume `_id` alone suffices to locate a custom-routed document without knowing its routing.

The target shard number is computed from a hash and shard distribution settings; **routing is not a shard name**, does not guarantee tenant A is isolated, and does not mean tenant A always lands on shard 0. When topology or index structure changes, do not guess physical shard placement from a routing string.

### 4.2. Three Routing-Related Alias Properties

| Property | Primary Effect | When to Use |
|---|---|---|
| `routing` | Default routing value for both indexing and searching via the alias | When both paths share the same routing key |
| `index_routing` | Routing for write operations via the alias | When the write path needs a dedicated shard key |
| `search_routing` | Routing applied to search queries via the alias | When limiting which shards are searched |

Example of an alias with a single routing value for reads and writes:

~~~http
POST /_aliases
{
  "actions": [
    {
      "add": {
        "index": "orders_v1",
        "alias": "orders_tenant_a",
        "routing": "tenant_a"
      }
    }
  ]
}
~~~

Example of separate declarations:

~~~http
POST /_aliases
{
  "actions": [
    {
      "add": {
        "index": "orders_v1",
        "alias": "orders_read_a",
        "search_routing": "tenant_a"
      }
    },
    {
      "add": {
        "index": "orders_v1",
        "alias": "orders_write_a",
        "index_routing": "tenant_a",
        "is_write_index": true
      }
    }
  ]
}
~~~

When both general and specific properties are configured, the operation-specific index/search properties take precedence for their respective operations. To prevent confusion, use a consistent style, document the rules in API specs, and test requests where routing is supplied explicitly.

**Note:** alias routing and request-supplied routing follow specific combination or validation rules depending on the query/operation path. Do not assume a client arbitrarily passing a routing parameter can always expand shard scope beyond the alias, or that declaring an alias replaces authorization checks. Verify behavior on your actual version.

### 4.3. Why Can Search Routing Be Beneficial?

If every document belonging to tenant A is indexed with `routing=tenant_a`, searches for tenant A can be directed only to the required shard(s) instead of fanning out across every shard in the index.

Example:

~~~text
Tenant A -> routing "tenant_a"
Tenant B -> routing "tenant_b"

Index A-1001 with routing tenant_a
Index B-2001 with routing tenant_b

Search on alias with routing tenant_a:
  targets only the destination shard associated with this routing
~~~

Across many indices/shards, reducing fan-out can decrease participating shards, cluster overhead, and latency for certain queries. Actual gains depend on shard count, data distribution, load, query type, caching, CPU, and routing design.

**Routing by itself is not a field filter.** A single shard can hold documents from multiple tenants due to hash collisions; a shard-targeted search will still see another tenant's documents unless proper filter conditions and access controls are in place.

### 4.4. Routing Must Match Between Writes and Reads

Consider this scenario:

~~~text
Document A-1001 at write time:
  _id       = A-1001
  routing   = tenant_a
  tenant_id = tenant_a

At search time:
  alias search_routing = tenant_b
~~~

A query targeting the shard for routing B can **miss** A-1001 even when the query and alias filter are written properly. That is a shard-targeting bug, not an analyzer or Query DSL bug.

Important design conditions:

- Choose a stable routing key derivable from business context.
- Apply the same routing rule consistently across index, GET, update, delete, and routed search operations.
- Keep alias naming and alias creation consistent with routing identifiers.
- Do not attach search routing to data that was indexed without that routing unless you rebuild the index appropriately.
- Account for **large tenants (hot tenants)**: heavy document/query concentration on one routing key can create a hot shard even on a multi-shard cluster.

When a routing key has skewed distribution or one large customer drives most traffic, the benefit of reduced fan-out can be outweighed by load imbalance. Some architectures use partitioned routing or isolate large tenants into dedicated indices; that choice requires independent design and benchmarking.

### 4.5. Search Routing Is Not the Same as Index Routing

Setting only `search_routing` on a read alias can restrict shards for search requests, yet it **does not replace the routing needed when writing to the underlying index**.

Setting only `index_routing` on a write alias helps determine the shard at index time, yet you should not assume all searches via aliases automatically share the same shard restriction.

Therefore, when a system handles both reads and writes, verify both paths explicitly:

~~~mermaid
flowchart LR
    U["HTTP API"] --> W["Write via write alias"]
    U --> R["Read via read alias"]
    W --> IR["index_routing: tenant_a"]
    R --> SR["search_routing: tenant_a"]
    SR --> AF["filter: tenant_id=tenant_a"]
    IR --> IDX[("orders_v1")]
    AF --> IDX
~~~

## 5. Combining Filter and Routing

### 5.1. Two Complementary Mechanisms

Combined alias configuration:

~~~http
POST /_aliases
{
  "actions": [
    {
      "add": {
        "index": "orders_v1",
        "alias": "orders_tenant_a",
        "filter": {
          "term": {
            "tenant_id": "tenant_a"
          }
        },
        "search_routing": "tenant_a"
      }
    }
  ]
}
~~~

Role of the two properties:

- **`filter`**: when searching through the alias, only matching documents with `tenant_id=tenant_a` appear in results.
- **`search_routing`**: specifies which shard associated with routing value `tenant_a` participates in the search.

Together they support a per-tenant read model, yet they are **not synonymous**. If tenant A's data is accidentally indexed with routing B, this alias can miss that document even though `tenant_id` is right. If tenant B's data resides on the same shard targeted by A, routing alone does not exclude it; the filter condition distinguishes documents in the query.

### 5.2. A Multi-Tenant Design Principle

Suppose a backend receives a user token, derives `tenant_id`, and constructs requests. A sound workflow:

1. Authenticate the user and obtain the tenant from trusted server-side context.
2. Select the corresponding read/write alias from managed configuration.
3. On writes, validate that `tenant_id` in the payload matches the user's tenant; never trust client-supplied values blindly.
4. Write the document with the agreed custom routing; ensure updates and deletes also pass the exact routing.
5. On searches, use the read alias with filter and search routing while enforcing access boundaries at the API and/or Elasticsearch security layer.
6. Monitor misrouted data, indexing backlog, and drift between the authoritative source and the search index.

An **insufficiently secure** example: creating a filtered `tenant_a` alias, then granting all users an Elasticsearch account that allows calling all indices directly. A user can drop the alias from the URL or use GET by ID. Aliases are query conveniences, not tenant isolation mechanisms.

### 5.3. Per-Tenant Aliases Can Create Administrative Overhead

Creating one filtered alias **per tenant** is easy to picture, but with tens of thousands or millions of tenants, the number of aliases and cluster metadata size can become problematic.

Consider:

- Tenant count and growth rate.
- Frequency of filter or mapping changes.
- Cluster state size and pressure on metadata updates.
- Number of roles/permissions to manage per alias.
- Feasibility of a shared read alias with mandatory backend-injected tenant filters, or separate indices grouped by tenant tier.

There is no single design right for every multi-tenant Elasticsearch deployment. Per-tenant aliases should be evaluated as **one architectural option**, not assumed to be the only way.

## 6. Read Aliases, Write Aliases, and `is_write_index`

### 6.1. When an Alias Points to One Index

An index alias pointing to a single index can normally act as a write target even without setting `is_write_index`. However, if `is_write_index: false` is set explicitly, that alias must not be used for writes. Separating read/write aliases and declaring intent explicitly keeps maintainers from making mistakes.

~~~http
POST /_aliases
{
  "actions": [
    {
      "add": {
        "index": "orders_v1",
        "alias": "orders_read",
        "is_write_index": false
      }
    },
    {
      "add": {
        "index": "orders_v1",
        "alias": "orders_write",
        "is_write_index": true
      }
    }
  ]
}
~~~

Setting `is_write_index` selects which index receives writes through the alias; **it does not replace security privileges**. A client with direct write permissions on the base index can still write to it if other policies allow.

### 6.2. When an Alias Points to Multiple Indices

Suppose:

~~~text
orders_write --> orders_v1
             --> orders_v2
~~~

When an alias references multiple indices, a write request needs a specific target. Use `is_write_index: true` to designate which index receives writes, and ensure **at most one** index is marked as the write index for a given alias.

~~~http
POST /_aliases
{
  "actions": [
    {
      "add": {
        "index": "orders_v1",
        "alias": "orders_all"
      }
    },
    {
      "add": {
        "index": "orders_v2",
        "alias": "orders_all",
        "is_write_index": true
      }
    }
  ]
}
~~~

Here:

- Searches via `orders_all` can read both `orders_v1` and `orders_v2`.
- Writes via `orders_all` route to `orders_v2` per the configured write index.
- If an alias points to multiple indices with no write index set, write operations through the alias are normally rejected.
- Having a write index does not merge data between the two indices, deduplicate documents, or sync mappings automatically.

When indices use filtered/routed aliases, alias properties attach per alias–index association. If one alias references multiple indices, ensure filter and routing configurations match across **all** member indices. Do not assume settings on one index propagate automatically to another.

### 6.3. Filtered Aliases Do Not Validate Written Documents

For example, alias `orders_write_a` has `index_routing=tenant_a`. A buggy application sends:

~~~json
{
  "tenant_id": "tenant_b",
  "status": "active"
}
~~~

Alias routing will still send that document to the shard for `tenant_a`. Elasticsearch **does not verify that `tenant_id` in `_source` matches the alias routing value or filter**. Therefore, the write path must validate tenant context, data constraints, source payload, and version.

A system can use an ingest pipeline to enrich or validate certain attributes, yet that must also be designed with proper permissions and ingest flows rather than assumed as an automatic side effect of aliases.

## 7. Updating Aliases When Creating a New Index Version

### 7.1. Benefits of Alias Switching

Changing analyzers, modifying field mappings, or building a new index can require reindexing all data. With aliases, applications keep calling `catalog_products_read` even as the underlying index switches from `catalog_products_v1` to `catalog_products_v2`.

~~~mermaid
flowchart LR
    C["Search API"] --> A["catalog_products_read"]
    A -->|"before cutover"| V1[("catalog_products_v1")]
    A -.->|"after cutover"| V2[("catalog_products_v2")]
    S[("Authoritative data source")] --> B["Backfill + sync changes"]
    B --> V2
~~~

### 7.2. Single-Request Alias Update

~~~http
POST /_aliases
{
  "actions": [
    {
      "remove": {
        "index": "catalog_products_v1",
        "alias": "catalog_products_read"
      }
    },
    {
      "add": {
        "index": "catalog_products_v2",
        "alias": "catalog_products_read",
        "filter": {
          "term": {
            "is_public": true
          }
        }
      }
    }
  ]
}
~~~

**Special note:** in this example, the new alias adds filter `is_public=true`. If the previous version had no filter or used a different filter, you have changed **search result semantics**, not merely moved storage. At cutover, preserve the read contract or intentionally test and sign off on the change.

If filter and routing are needed on the new alias, declare them in the corresponding `add` action; do not assume attributes from the old index are copied automatically.

### 7.3. Limits of Alias Update Atomicity

Bundling remove/add in a single `POST /_aliases` request avoids an alias gap between two successfully applied actions. However, it **does not guarantee**:

- That data in v2 is complete and has zero lag.
- That all queued events in transit have reached v2.
- That external writers have switched to the corresponding write target.
- That in-flight queries all see the same data snapshot.
- That both indices have identical mappings, analyzers, data sources, and permissions.

Before cutover, perform backfill, incremental/CDC/outbox sync, count and ID-level reconciliation, filtered alias testing, routing verification, lag monitoring, and rollback preparation. If an application continues writing to v1 while the read alias already points to v2, users can see stale data even though the alias update succeeded.

### 7.4. Renaming Logic Does Not Delete the Old Index

After cutover, the old physical index may still exist. Decide when to halt writes, take policy-compliant snapshots/backups, retain a rollback window, and delete the old index once conditions are met. **Do not manually delete** an index to "clean up an alias" before verifying data.

When multiple indices must serve historical search together, a read alias can reference multiple indices; however, the write alias should have a dedicated strategy and an explicit `is_write_index` target. For time-series data, consider data streams/ILM and rollover mechanisms instead of hand-rolling the entire lifecycle with aliases.

## 8. REST API Lab: Creating a Filtered Alias Combined with Routing

### 8.1. Lab Context

Simulate two tenants storing orders in `shop_orders_v1`:

- Tenant A has orders `A-1001`, `A-1002`.
- Tenant B has order `B-2001`.
- Field `tenant_id` is `keyword`.
- Each document has custom routing equal to its tenant ID.
- Alias `shop_orders_a` uses filter and routing to search only A's orders.
- Alias `shop_orders_write_a` is used to write for A, with an explicit write target.

Run commands in **Kibana Dev Tools Console** or an HTTP client with index and alias management privileges. Do not run on a production cluster or use an index name containing data you need to preserve.

### 8.2. Step 1 — Create an Index with Explicit Mappings

~~~http
PUT /shop_orders_v1
{
  "settings": {
    "number_of_shards": 3
  },
  "mappings": {
    "_routing": {
      "required": true
    },
    "properties": {
      "tenant_id": { "type": "keyword" },
      "order_id": { "type": "keyword" },
      "status": { "type": "keyword" },
      "amount_cents": { "type": "long" },
      "created_at": { "type": "date" }
    }
  }
}
~~~

Setting `_routing.required=true` forces relevant operations to include appropriate routing where required, preventing accidental ID-based indexing when system conventions demand per-tenant routing. However, depending on the operation, an alias can supply routing instead of an explicit query parameter; this setting does not validate `tenant_id` content.

Shard count is 3 to make shard targeting easy to observe; do not treat this as a production sizing recommendation.

### 8.3. Step 2 — Index Data with Custom Routing

~~~http
PUT /shop_orders_v1/_doc/A-1001?routing=tenant_a&refresh=wait_for
{
  "tenant_id": "tenant_a",
  "order_id": "A-1001",
  "status": "active",
  "amount_cents": 150000,
  "created_at": "2026-01-05T08:00:00Z"
}
~~~

~~~http
PUT /shop_orders_v1/_doc/A-1002?routing=tenant_a&refresh=wait_for
{
  "tenant_id": "tenant_a",
  "order_id": "A-1002",
  "status": "cancelled",
  "amount_cents": 50000,
  "created_at": "2026-01-05T09:00:00Z"
}
~~~

~~~http
PUT /shop_orders_v1/_doc/B-2001?routing=tenant_b&refresh=wait_for
{
  "tenant_id": "tenant_b",
  "order_id": "B-2001",
  "status": "active",
  "amount_cents": 75000,
  "created_at": "2026-01-05T10:00:00Z"
}
~~~

`refresh=wait_for` makes the request wait until data becomes searchable under the appropriate refresh cycle. In high-volume systems, evaluate throughput and refresh policies rather than attaching this flag to every operation.

### 8.4. Step 3 — Create Read Alias and Write Alias

~~~http
POST /_aliases
{
  "actions": [
    {
      "add": {
        "index": "shop_orders_v1",
        "alias": "shop_orders_a",
        "filter": {
          "term": {
            "tenant_id": "tenant_a"
          }
        },
        "routing": "tenant_a",
        "is_write_index": false
      }
    },
    {
      "add": {
        "index": "shop_orders_v1",
        "alias": "shop_orders_write_a",
        "index_routing": "tenant_a",
        "is_write_index": true
      }
    }
  ]
}
~~~

Because `routing` on `shop_orders_a` applies to both reads and writes as a routing configuration, we also set `is_write_index=false` so the application cannot misuse the read alias as a write target. This is **not a replacement for authorization**. `shop_orders_write_a` uses `index_routing` specifically because its primary role is writing.

### 8.5. Step 4 — Inspect Created Aliases

~~~http
GET /_alias/shop_orders_a
~~~

~~~http
GET /_alias/shop_orders_write_a
~~~

In the metadata, look for these properties:

- `filter.term.tenant_id` has value `tenant_a`.
- `routing` of the read alias is `tenant_a`.
- `is_write_index` on the read alias is `false`.
- `index_routing` of the write alias is `tenant_a`.
- `is_write_index` on the write alias is `true`.

If a property is absent, do not guess its value; inspect the request and the default rules of your version.

### 8.6. Step 5 — Search via Alias

~~~http
GET /shop_orders_a/_search
{
  "query": {
    "match_all": {}
  },
  "sort": [
    { "order_id": "asc" }
  ],
  "_source": ["tenant_id", "order_id", "status", "amount_cents"]
}
~~~

Expect `A-1001` and `A-1002`, and not `B-2001`. In the response metrics, `_shards.total` or query timing depends on configuration and search path; compare it against querying the base index directly to see the effect of search routing.

To combine additional Query DSL conditions:

~~~http
GET /shop_orders_a/_search
{
  "query": {
    "term": {
      "status": "active"
    }
  },
  "_source": ["tenant_id", "order_id", "status"]
}
~~~

Expect only `A-1001`. The alias filter excludes tenant B; `status=active` excludes `A-1002`.

**Do not overlook the distinction:** excluding B is the combined effect of filter and routing in this example. It does not prove data is securely isolated.

### 8.7. Step 6 — Write via Write Alias

~~~http
PUT /shop_orders_write_a/_doc/A-1003?refresh=wait_for
{
  "tenant_id": "tenant_a",
  "order_id": "A-1003",
  "status": "active",
  "amount_cents": 250000,
  "created_at": "2026-01-05T11:00:00Z"
}
~~~

Because the write alias has `index_routing=tenant_a`, the document is written using the expected shard key. Then:

~~~http
GET /shop_orders_a/_search
{
  "query": {
    "term": {
      "order_id": "A-1003"
    }
  }
}
~~~

Expect `A-1003` to appear when searching via the read alias.

If someone attempts to write via `shop_orders_a`, `is_write_index=false` was declared to keep applications from targeting the read alias for writes. Still, application and Elasticsearch access controls must remain independent of alias configuration.

### 8.8. Step 7 — Observe Filter Limits in GET-by-ID

To see why alias filters do not suffice for security, in a **lab environment**, add a document routed as A but with a `tenant_id` not belonging to A:

~~~http
PUT /shop_orders_v1/_doc/MISMATCH-1?routing=tenant_a&refresh=wait_for
{
  "tenant_id": "tenant_b",
  "order_id": "MISMATCH-1",
  "status": "active",
  "amount_cents": 1,
  "created_at": "2026-01-05T12:00:00Z"
}
~~~

This is **intentionally non-conforming data** created to illustrate a backend bug writing the wrong tenant ID. In real systems, the application must reject such operations upfront.

Search:

~~~http
GET /shop_orders_a/_search
{
  "query": {
    "term": {
      "order_id": "MISMATCH-1"
    }
  }
}
~~~

Expect **no hits**, because the alias filter requires `tenant_id=tenant_a`.

Yet if the caller knows the document ID and matching routing:

~~~http
GET /shop_orders_a/_doc/MISMATCH-1?routing=tenant_a
~~~

The GET-by-ID API **does not enforce the alias filter like search does**, so it can return this `tenant_b` document. This is a clear counterexample to the false claim that "filtered aliases protect documents from every read path."

**After the lab:** delete the intentionally mismatched test data using the matching routing parameter, and confirm:

~~~http
DELETE /shop_orders_v1/_doc/MISMATCH-1?routing=tenant_a&refresh=wait_for
~~~

If the lab account lacks GET/DELETE permissions or a policy blocks ID-based access, follow your environment's policies; do not relax production privileges just to run a demo.

### 8.9. Step 8 — Observe Routing Effect with the Same Filter

Create an alias with a filter only, without routing:

~~~http
POST /_aliases
{
  "actions": [
    {
      "add": {
        "index": "shop_orders_v1",
        "alias": "shop_orders_a_no_routing",
        "filter": {
          "term": {
            "tenant_id": "tenant_a"
          }
        },
        "is_write_index": false
      }
    }
  ]
}
~~~

Compare:

~~~http
GET /shop_orders_a_no_routing/_search
{
  "query": {
    "match_all": {}
  }
}
~~~

~~~http
GET /shop_orders_a/_search
{
  "query": {
    "match_all": {}
  }
}
~~~

When data has been written with proper per-tenant routing, the valid hit set for both requests should match. The number of shards queried and latency may differ. To observe meaningfully, use an index with enough shards and data, run repeatedly under similar workloads, and avoid drawing conclusions from a single request.

### 8.10. Step 9 — Verify Mappings, Routing, and Alias Metadata

~~~http
GET /shop_orders_v1/_mapping
~~~

~~~http
GET /_alias/shop_orders_a
~~~

~~~http
GET /_alias/shop_orders_a_no_routing
~~~

Use these responses to build a verification checklist:

| Component | What to Verify |
|---|---|
| `tenant_id` mapping | Type `keyword` |
| Routing mapping | `_routing.required=true` |
| Read alias A | Has `filter.term.tenant_id=tenant_a` |
| Read alias routing | `tenant_a` |
| Write alias A | Has `index_routing=tenant_a` and `is_write_index=true` |
| Alias without routing | Has filter, no routing property |
| Indexed data | A/B used matching routing when indexed |

It is essential to verify *both* data and metadata rather than assuming configuration is right just because a query returns documents.

## 9. Common Errors and Troubleshooting

### 9.1. Alias Filter Used on an Unsuitable `text` Field

**Symptom:** documents exist with the right business value, yet the filter returns zero hits.  
**Likely cause:** the tenant/status field was analyzed into tokens, whereas `term` requires the exact term value.

**Verification:** inspect mappings via `GET /index/_mapping`, test the filter against actual indexed terms, and design a `keyword` field or multi-field appropriately. When changing mappings for existing data, consider creating a new index and reindexing.

### 9.2. Earlier Data Lacked Custom Routing, Yet Alias Restricts Search Routing

**Symptom:** documents have the right tenant field, yet disappear when searching through an alias with `search_routing`.

**Cause:** the shard chosen at write time does not match the shard the alias targets at search time.

**Fix:** standardize routing conventions at the write source and rebuild the index if needed. Do not edit routing on an alias expecting all old documents to move to the right shard automatically.

### 9.3. Routing Only, Without a Tenant Filter

**Symptom:** documents from another tenant appear on the same shard.

**Cause:** hash routing can place multiple tenants on the same shard. Routing is a shard-selection mechanism and does not check each document's tenant field.

**Fix:** add appropriate filter conditions to queries or aliases, while enforcing authorization at a trusted layer. Do not treat filters as security boundaries.

### 9.4. Wrong Routing on Update/Delete

**Symptom:** GET by ID fails to find the document; update/delete returns errors or operates on unexpected targets.

**Cause:** the request uses a different routing value than the write did. For custom-routed documents, business ID alone is insufficient to locate the shard.

**Fix:** store or deterministically derive a stable routing key, pass it consistently across ID-based write/read paths, and verify in a test environment.

### 9.5. Alias Points to Multiple Indices Without a Write Index

**Symptom:** writing via the alias fails because no write target can be resolved.

**Cause:** the alias has multiple target indices and lacks `is_write_index=true` on a single target.

**Fix:** declare one exact write index; also review why the alias spans multiple indices and whether duplicate IDs can occur.

### 9.6. Switching Aliases While Forgetting Filter/Routing on the New Index

**Symptom:** after cutover, results become broader, miss data, or query the wrong number of shards.

**Cause:** alias settings on the new target do not match the old target; v2 mappings, routing, or data source differ.

**Fix:** compare alias metadata before/after, recreate matching `filter`/`search_routing`/`index_routing`, run query regression tests, and reconcile data. Consider using a single `_aliases` request for cutover and monitor all related writers.

### 9.7. Using Tenant Alias Names as Access Control

**Symptom:** users can read another tenant's data via the base index or GET by ID even though search through the alias filters correctly.

**Cause:** alias filters constrain search, not document-level security.

**Fix:** authenticate tenant context server-side, authorize at the API and Elasticsearch security layers, block unauthorized direct access, and test ID-based endpoints.

### 9.8. Too Many Aliases and Overly Complex Filters

**Symptom:** metadata bloats, alias updates slow down or become hard to manage, and tenant rules become hard to audit.

**Cause:** creating one alias per tenant × status × index version generates too many associations and cluster state updates.

**Fix:** reduce aliases to stable access contracts, move request-varying filters to the backend when appropriate, or evaluate alternative index/tenant architectures.

### 9.9. Confusing Atomic Alias Update with a Complete Zero-Downtime Migration

**Symptom:** the alias switch succeeds, yet new data is missing, some documents are unindexed, or writers still hit the old index.

**Cause:** alias updates do not automatically perform backfill, event sync, mapping checks, or worker coordination.

**Fix:** run a workflow with reindex + catch-up + validation + cutover + rollback and metrics measuring data lag.

## 10. Design Checklist for Real Systems

When considering filtered/routed aliases in an Elasticsearch application, answer these questions:

| Question | Sign of Good Design |
|---|---|
| What is the alias used for? | Read, write, multi-index search, or cutover roles are defined separately |
| Which field does the filter target? | Field has exact mapping; Query DSL clause is tested |
| Who chooses the alias? | Trusted backend; users cannot widen data scope beyond permissions |
| When is custom routing applied? | From initial indexing; routing key is consistent across the document lifecycle |
| How many shards are searched? | Measured and tuned per workload, not guessed |
| Can a large tenant create a hot shard? | Distribution metrics are tracked, with a plan for high skew |
| Which APIs bypass the filter? | GET by ID, update/delete, and non-search paths are tested |
| How many indices does the alias reference? | Write index is designated with `is_write_index` when needed |
| What happens on index replacement? | A repeatable process rebuilds filters/routing, tests, and executes cutover |
| Who can call the base index? | Access is strictly scoped; never rely on alias names for protection |
| Are missing records monitored? | Lag and consistency against the source of truth are measured |
| Is there a rollback plan? | Snapshots/backups and clear retention window for the old index exist |

### How to Evaluate Performance

Filtered aliases help applications reuse filter clauses and can leverage search engine optimizations depending on the query. Routed aliases can reduce participating shards. Yet neither technique guarantees every query becomes faster.

A useful benchmark should measure:

1. End-to-end `p50/p95/p99` search latency via the search API.
2. Elasticsearch `took` time under identical query conditions.
3. Number of shards queried and execution speed with/without search routing.
4. Accuracy of hit counts and aggregations per tenant.
5. Document and QPS distribution across routing keys.
6. CPU, heap, I/O, shard/segment metrics, and impact of concurrent updates.

With overly small datasets, differences may be noise; use production-like workloads and retest continuously after mapping/shard/routing changes.

## 11. Thought Exercises and Reference Answers

### Exercise 1 — Alias with Filter but No Routing

An index stores 100 tenants. Alias `invoices_a` has:

~~~json
{
  "filter": {
    "term": {
      "tenant_id": "tenant_a"
    }
  }
}
~~~

Questions:

1. Does searching via the alias limit documents by tenant?
2. Does it automatically query only one shard?
3. Does this alias prevent someone with base-index permissions from viewing other tenants?

**Answer:** (1) In queries supporting alias filters, yes; (2) no, because there is no search routing and shard pruning depends on the query/index; (3) no, independent authorization is required.

### Exercise 2 — Alias with Routing but No Filter

Alias `invoices_b` has `search_routing=tenant_b` and no `filter`. The index has documents for tenants B and C that happen to share a shard.

**Question:** Are you guaranteed to receive only tenant B documents on `match_all`?

**Answer:** No. Routing determines which shards are queried; data on a shard can belong to multiple tenants. Filtering requires an exact tenant condition, and security boundaries must be enforced at a trusted layer.

### Exercise 3 — Spotting the Difference Between GET and SEARCH

A document has `_id=doc-7`, `tenant_id=tenant_b`, yet was written with routing `tenant_a`. Alias A has filter `tenant_id=tenant_a` and routing `tenant_a`.

- Will searching via the alias with `match_all` see the document?
- Can GET by ID via the alias with routing A see the document?

**Answer:** Search excludes the document from hits because the filter does not match. GET by ID can return the document because alias filters do not apply to ID-based reads. The lesson is that tenant checks must be independent of alias filters.

### Exercise 4 — Multi-Index Write Alias

Alias `orders_all` points to both `orders_v1` and `orders_v2` without `is_write_index=true`. The application wants to write new orders.

**Answer:** Designate one target as the write index and set `is_write_index=true`; avoid writing when the target is ambiguous. Also handle stale reads, duplicates, and cutover separately.

### Exercise 5 — Proposing a Cutover Plan

Context: `products_read` currently points to `products_v1`. You need to change the Vietnamese analyzer and reindex to `products_v2`. Order the steps:

- Create v2 with tested mappings/analyzers.
- Backfill from the authoritative source and catch up on ongoing changes.
- Compare ID sets, sample queries, relevance results, filters/routing, and permissions.
- Use a single `_aliases` request to switch the read alias.
- Retain v1 long enough for rollback before cleaning up.

**Hint:** the ordering above is a solid framework; however, if writers remain active, coordinate the write alias and pipeline so updates are not lost. An atomic alias update does not automatically complete the other steps.

## 12. Summary

**Filtered aliases** embed a stable Query DSL condition into a search access name; **routed aliases** select shards using routing values; **write aliases** decouple logical names from the active physical write index. These three ideas combine cleanly for tenant-scoped search, reducing repeated filter logic, and managing versioned indices.

Remember that each mechanism has a **strict scope**: alias filters are neither write constraints nor GET-by-ID protections; routing neither filters documents by field nor physically isolates tenants; `is_write_index` only designates the write target. Pair them with authentication/authorization, consistent routing rules, ID-endpoint testing, and disciplined index migration workflows whenever data correctness and security matter.

## Further Reading

- [Elastic — Aliases (index aliases, filtered aliases, routing, write index)](https://www.elastic.co/docs/manage-data/data-store/aliases)
- [Elastic — Index aliases API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-update-aliases)
- [Elastic — Mapping `_routing` field](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/mapping-routing-field)
- [Elastic — Document-level security](https://www.elastic.co/docs/deploy-manage/users-roles/cluster-or-deployment-auth/controlling-access-at-document-field-level)
