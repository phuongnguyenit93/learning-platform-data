# Alibaba Cloud Elasticsearch and Search Index Design

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate applications on Alibaba Cloud: IAM/RAM administration, VPC, ECS and OSS, databases, containers, serverless, event integration, observability, security, and cost control. This lesson in the **Caching and NoSQL Databases** chapter introduces **Alibaba Cloud Elasticsearch (ES)** as a **managed search and analytics engine**, emphasizing **search index design** rather than merely typing queries.

Running scenario: an online learning platform stores **courses, instructors, prices, publication states, and enrollments** in **ApsaraDB RDS**. Learners want to search for "Java programming," filter categories, sort by date/rating, use autocomplete, and see course counts per skill level. Running `LIKE '%java%'` across joined SQL tables with millions of rows burns I/O and cannot rank relevance well. Elasticsearch uses an **inverted index** for full-text search alongside **keyword/numeric/date/geo fields**, filters, and aggregations to serve these queries efficiently.

**Core rule:** RDS remains the **transactional source of truth**, while Elasticsearch is typically a **rebuildable search projection**. Data syncs via DTS/CDC or a reliable pipeline; search indexes can lag behind freshly committed transactions. Proper mapping/analyzer/shard/alias design and data lifecycles directly govern **result accuracy, p95 latency, scalability, and cost**.

> **Scope:** REST DSL examples below use APIs common across Elasticsearch **7.x/8.x** on Alibaba Cloud. **2026** product docs distinguish Standard Edition, Enhanced Editions, and AI Engine Edition; **never assume** every plugin, analyzer, ILM API, or vector feature exists in all versions, editions, or Regions. Always check the **exact version offered in Console** and REST client/SDK compatibility before adopting.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **Elasticsearch, RDS, Redis/Tair, OpenSearch, and OSS**, explaining why ES is not a primary transactional database.
2. Describe the hierarchy **cluster → node → index → primary shard/replica → document → field/mapping/analyzer**.
3. Choose **Alibaba Cloud Elasticsearch edition/version**, Region/VPC, data nodes, Kibana access, and security per workload.
4. Design **mappings** with `text`, `keyword`, numerics, `date`, `geo_point`, `object`, and `nested`; prevent **dynamic mapping explosions**.
5. Configure **analysis chains** (character filters, tokenizers, token filters); distinguish index-time vs. search-time analyzers, especially for Vietnamese.
6. Write Search DSL: `match`/`multi_match`/`term`, `bool.filter/must/should`, `range`, `sort`, `aggregations`, and `search_after` pagination.
7. Size **primary shards, replica counts, storage/indexing overhead**, knowing when 1 shard suffices vs. needing multiple shards.
8. Use **index templates, aliases, reindexing, and rollover/ILM** (where supported by edition) to evolve mappings and manage retention.
9. Design ingestion from **RDS MySQL → DTS/CDC → ES** with stable document IDs, upserts/deletes, ordering, backfills, and reconciliation.
10. Manage **RAM + X-Pack RBAC**, whitelists, private endpoints, TLS, snapshots, and `green/yellow/red` alerts.
11. Practice creating indexes, bulk-loading sample documents, searching, aggregating, comparing analyzers, inspecting shard health, and cleaning up lab resources safely.
12. Explain trade-offs across relevance, strict tenant filtering, index/search speed, fault tolerance, and total cluster cost.

## 2. What Problems Does Elasticsearch Solve in Alibaba Cloud?

### 2.1. Search Differs from Transactions and Caching

| Service | Data Model & Goal | Learning Platform Example | What You **Should Not** Expect |
| --- | --- | --- | --- |
| **ApsaraDB RDS** | SQL, ACID transactions, relations, source data | Enrollments, payments, course/price edits | Complex multi-field full-text relevance ranking |
| **Alibaba Cloud Elasticsearch** | Full-text/structured filters, aggregations, relevance | Course search, topic suggestions, rating/category facets | Replacing RDS for all transactions and instant consistency |
| **Tair/Redis-compatible cache** | Key-value, low latency, TTL, ephemeral cache | API/result caching, rate-limit counters | Full-text inverted-index search like ES |
| **OSS** | Object storage for images, videos, large files | Course thumbnails, lecture videos, PDFs | Full-text queries over object contents without an indexing pipeline |
| **OpenSearch** | Alibaba Cloud's separate search/recommendation platform | Specialized search/ranking use cases | Identical API, pricing, or behavior to Elasticsearch |
| **Simple Log Service (SLS)** | Log collection, storage, and observability queries | API access logs and audit trails | Migrating every app search experience onto SLS |

**Elasticsearch is not a drop-in cache replacing Redis/Tair**: ES persists indexes more durably than ephemeral caches, yet search visibility obeys **near-real-time refresh**, replication, and shard consistency rules. Conversely, Redis/Tair cannot natively tokenize text and score BM25 relevance.

### 2.2. Reference Architecture: RDS Holds Truth, ES Serves Search

~~~mermaid
flowchart LR
  U["Web / Mobile"] --> API["Spring Boot API on ECS/ACK"]
  API -->|"Transactions"| RDS["ApsaraDB RDS: source of truth"]
  API -->|"HTTP/REST Search"| ES["Alibaba Cloud Elasticsearch"]
  RDS -->|"DTS CDC / outbox / pipeline"| SYNC["Indexer + transform + dedupe"]
  SYNC --> ES
  ES --> RESULT["IDs + score + facets"]
  RESULT --> API
  API -->|"Authorize tenant, enrich if needed"| U
  API --> OSS["OSS: media and thumbnails"]
  MON["CloudMonitor / ES monitoring"] -.-> ES
  MON -.-> SYNC
~~~

**Never let browsers query ES directly with the `elastic` account.** The API must authenticate users, derive authorized `tenant_id`s, enforce filters, and bound queries. Search documents should hold **public/authorized projections**, never blindly mirroring sensitive RDS PII.

### 2.3. Data Change Flow and Visibility Lag

When an instructor renames a course:

1. Backend updates the RDS row and commits the transaction.
2. DTS/CDC or outbox emits the change; the indexer maps the row into a search document.
3. The indexer calls `PUT /index/_doc/{id}` or `_update`.
4. Elasticsearch writes to its engine, and after a **refresh**, the document becomes searchable.
5. The Search API reflects the new name once sync + refresh finish.

**Search visibility lag** is roughly:

\[
T_{\text{visibility}} =
T_{\text{CDC/pipeline}}+
T_{\text{indexing}}+
T_{\text{refresh}}+
T_{\text{query propagation}}.
\]

This is a conceptual model, not a fixed arithmetic SLA. Querying immediately after RDS commit can still return the **old title** in ES; if an edit screen needs strict read-after-write, read back from **RDS** or use explicit wait/ack flows. Note `refresh=wait_for` only waits for an ES refresh on **that single ES write**—it **never** guarantees CDC has drained upstream RDS commits.

## 3. Alibaba Cloud Elasticsearch: Editions, Versions, and Cluster Infrastructure

### 3.1. Choosing Edition and Version by Goal

Per Alibaba Cloud Elasticsearch **Features by Version** (updated August 2026), the catalog spans **Standard Edition** and self-developed **Enhanced Editions** (**Vector Enhanced** and **Kernel-enhanced**), with differing versions and features. There is also **AI Engine Edition** with its own index/lifecycle model.

| Choice | Best For | What to Verify |
| --- | --- | --- |
| **Standard Edition** | Standard Elasticsearch API behavior, X-Pack, and compatible plugin ecosystem | ES major/minor version, control architecture, feature/plugin compatibility |
| **Kernel-enhanced Edition** | Search/log workloads benefiting from specialized kernel optimizations | Versions sold in Region, supported APIs/features |
| **Vector Enhanced Edition** | Full-text + vector/hybrid/AI search when truly required | Vector dimensions, kNN APIs, quantization/feature limits, billing |
| **AI Engine Edition** | Specialized proprietary AI/search engine architecture | Does not support traditional `_ilm/*` or hot/warm/cold tiers by default |

2026 product guides mention **Vector Enhanced 8.17/8.15** and **Kernel-enhanced 7.16/7.10/6.7** as available examples at publication time; this is **not** a promise every version exists in every account or Region. Check the Console at purchase time. Labs here prefer a **Standard/compatible Elasticsearch 8.x** supporting standard REST DSLs.

**Important:** **AI Engine Edition** docs explicitly state traditional **`_ilm/*`, `index.lifecycle.*`, and hot/warm/cold/frozen data tiers are unsupported**. On AI Engine Edition, use **Data Stream Lifecycle or external schedulers** per product capabilities—do not copy ILM policies from this lesson expecting them to run there.

### 3.2. Cluster Components

| Component | Role | What to Monitor |
| --- | --- | --- |
| **Cluster manager/master-eligible node** | Manages metadata, mappings, shard allocation, cluster state | Elections, cluster-state heap/latency, quorum |
| **Data node** | Stores Lucene indexes, runs indexing and search | CPU, JVM heap, disk, I/O, shard count |
| **Coordinating node** | Receives requests, fans out search, merges results | Search fan-out, heap, latency |
| **Kibana** | Dev Tools, dashboards, admin UI | Access whitelists, auth, UI version |
| **Primary shard** | Primary partition of an index | Write routing and primary count |
| **Replica shard** | Copy of a primary on another node | Read scaling and node fault tolerance; extra storage |
| **Snapshot repository** | Backups and restore targets | Retention, backup success, cross-cluster restore |

Not all instance types split node roles separately. For **production**, plan HA/multi-data-node clusters, dedicated masters where workload demands, and Multi-Zone topologies per the product matrix. On a 1-data-node cluster, setting `number_of_replicas: 1` **cannot place the replica on the same node as its primary**.

### 3.3. Region, VPC, vSwitch, and Kibana Access

Alibaba Cloud Elasticsearch deploys inside a **VPC**. Per 2026 cluster-creation docs, **VPC** is the supported network type; place ECS/ACK/indexers in the same Region/VPC for private connectivity.

- **Region**: governs data residency, pricing, latency, edition/version availability, and compliance.
- **Zone/vSwitch**: subnet with enough IPs/capacity; verify Multi-Zone support per product.
- **Data-node spec/storage**: CPU/RAM/JVM, SSD/ESSD/cloud disk performance tiers.
- **Kibana**: clusters use **v2** or **v3** control architectures with different login methods and endpoints/ports; never hardcode URLs/ports from old guides.
- **Private endpoint**: in-VPC apps connect to the internal ES endpoint; never expose clusters publicly just for test convenience.
- **Whitelist + X-Pack auth/RBAC**: separate network and ES authorization controls.
- **Billing**: subscription for steady long-term workloads, pay-as-you-go for labs/temporary tests; idle clusters still accrue charges.

### 3.4. Production Architecture vs. Single-Node Lab

| Environment | Design | Limitations |
| --- | --- | --- |
| **Lab** | Small cluster, 1 primary / 0 replicas to observe behavior | No data-node fault tolerance; synthetic data only |
| **Staging** | Enough data nodes for replicas, prod-like network/auth | Benchmarks still depend on real data distribution |
| **Production** | Multiple data nodes, replicas, AZ/fault tolerance, snapshots | Higher cost; requires failover/throttle testing |
| **Large logs/time-series** | Time-based indexes + rollover + retention/tiers per support | Must control shard counts and lifecycles |
| **Hybrid/vector search** | Verified edition supporting vector/kNN + filters | High CPU/RAM/storage; measure recall and latency |

## 4. Indexes, Documents, Shards, Replicas, and Storage

### 4.1. Non-Interchangeable Concepts

- **Index**: collection of documents sharing mappings/settings; roughly analogous to a "search table," yet **lacking** RDS transactions and JOINs.
- **Document**: JSON object with `_id`, `_source`, and mapped fields.
- **Field**: typed data such as `keyword`, `text`, `long`, `date`.
- **Mapping**: search/index schema defining field types, analyzers, and nested structures.
- **Primary shard**: a Lucene partition of an index determining write partitioning.
- **Replica shard**: copy of a primary on a different node enabling node recovery and parallel reads, yet never replacing backups.
- **Segment**: internal Lucene files created/merged during indexing; deletes leave tombstones until segment merges.
- **Refresh**: makes newly indexed changes searchable; **not** equivalent to `fsync` or backups.
- **Alias**: logical pointer to one or more indexes enabling zero-downtime index swaps without changing app search URLs.

~~~mermaid
flowchart TB
  ALIAS["Alias courses-read"] --> IDX["Index courses-v1"]
  IDX --> P0["Primary shard 0"]
  IDX --> P1["Primary shard 1"]
  P0 --> R0["Replica shard 0 — different data node"]
  P1 --> R1["Replica shard 1 — different data node"]
  P0 --> L0["Lucene segments/documents"]
  P1 --> L1["Lucene segments/documents"]
~~~

### 4.2. Estimating Primary Shard Count

Alibaba Cloud ES sizing docs (2026) recommend keeping each shard **at roughly 30 GiB or less** (up to **50 GiB** in special cases, or **100 GiB** for very large log indexes). This is a **design starting point**, not a hard quota or universally optimal target. Also consider data node counts, JVM heap, search fan-out, ingest TPS, and retention.

Initial estimation formulas:

\[
P_{\text{base}} =
\left\lceil \frac{D_{\text{primary}}}{S_{\text{target/shard}}} \right\rceil,
\qquad
D_{\text{total}} \approx D_{\text{primary}}(1+R),
\]

where:

- `P`: primary shard count.
- `D_primary`: total **indexed primary bytes**, **not necessarily equal to raw JSON size**.
- `S_target/shard`: target shard size, e.g., 25–30 GiB as a baseline.
- `R`: replicas per primary.
- `D_total`: storage for shard copies, **excluding** merge/temp files, logs, filesystem overhead, and headroom.

**Hypothetical example:** **120 GiB** indexed primary data targeting **30 GiB/shard** yields `ceil(120/30) = 4` primary shards. With **1 replica**, total shard copies = **4 × (1+1) = 8**, totaling ~**240 GiB** before overhead. ES does not guarantee an exact even layout across 4 nodes, nor should you pick 4 shards blindly just because you have 4 nodes—verify shard allocation across nodes and AZs.

If an entire index is only **8 GiB**, **1 primary shard** is usually far better than 8 tiny shards. Excessive shards bloat metadata, file descriptors, JVM heap, and search coordination, destabilizing clusters with many small indexes.

### 4.3. Changing Primary Count vs. Replica Count

| Setting | When Configured | How It Can Change |
| --- | --- | --- |
| `index.number_of_shards` | Primarily at **index creation** | Cannot alter directly on an open index; use `_reindex`, `_split`, or `_shrink` under constraints |
| `index.number_of_replicas` | At creation, adjustable | Updatable online; adding replicas requires spare data nodes for allocation |
| `index.refresh_interval` | Balancing write speed vs. visibility | Updatable; overly frequent refreshes add indexing overhead |
| `index.mapping` | Primarily defined pre-ingest | Can add new fields or tweak some settings; **changing existing field types generally needs reindexing** |
| Field `analysis.analyzer` | Designed pre-indexing | Changing an existing field's analyzer typically requires a new index and reindex |

**Never try raising primary shards from 1 to 10 via `PUT _settings` expecting ES to split data automatically.** Use `_reindex` into a new index (or `_split` with preconditions) followed by an alias cutover.

### 4.4. Replicas, HA, and Backups Are Three Different Things

- Replicas preserve availability when **a data node** fails, provided replicas sit on peer nodes and quorum holds.
- Replicas **do not protect against accidental deletes** of indexes or documents—deletes replicate too.
- Replicas do not protect against **logic bugs, compromised credentials, or whole-Region loss**.
- **Snapshots** require schedules, retention, and restore drills; Alibaba Cloud auto-snapshots carry specific restrictions and **do not equal cross-Region DR**.
- In a 1-node lab, `number_of_replicas: 0` turns the cluster green, which is **an intentional learning trade-off**—never ship that to production HA.

### 4.5. How Shard Count Affects Search Latency

A search fans out to shards and merges top-k hits/aggregations:

\[
T_{\text{search}} \approx T_{\text{coordinator}}
+ T_{\text{slowest shard}}
+ T_{\text{merge/network}}.
\]

This is a conceptual model, not a benchmark formula. Moderate sharding adds parallelism and spreads load; **too many shards** bloat coordinator/thread-pool overhead and worsen tail latency. Too few shards create oversized shards or write hotspots. **Load-test with your real corpus and query mix.**

## 5. Mapping Design: Search Schema by Use Case

### 5.1. Separating Search Documents from Relational Models

RDS normalizes `courses`, `instructors`, `categories`, and `sessions`; ES typically stores a **denormalized search document** to minimize query hops and improve ranking:

~~~json
{
  "course_id": "course-1001",
  "tenant_id": "tenant-42",
  "title": "Java Programming from Basics",
  "description": "Learn Java, Spring Boot, and practical APIs",
  "category": "programming",
  "tags": ["java", "spring-boot"],
  "price": 1299000.0,
  "rating": 4.7,
  "enrollment_count": 825,
  "status": "published",
  "published_at": "2026-11-20T08:30:00Z",
  "instructor": {"id": "teacher-7", "name": "Instructor A"},
  "sessions": [
    {"language": "vi", "level": "beginner"},
    {"language": "en", "level": "intermediate"}
  ]
}
~~~

Never copy customer PII, payment cards, or secrets from RDS to Elasticsearch. Denormalization eliminates JOINs at search time, though changing an instructor's name requires updating every denormalized course document referencing them.

### 5.2. Picking Field Types from Query Patterns

| Data | Mapping Type | Query Pattern | Notes |
| --- | --- | --- | --- |
| `title`, `description` | `text` | Full-text `match`, phrase, BM25 | Analyzer dictates generated tokens |
| `tenant_id`, `course_id` | `keyword` | Exact `term`, sorting/facets | Never tokenize IDs |
| `status`, `category`, `tags` | `keyword` | Filters, aggregations | String arrays map directly to `keyword`—no separate array type needed |
| `published_at` | `date` | Ranges, sorting, time histograms | Store ISO 8601 UTC |
| `price` | `scaled_float` or integer minor units | Ranges/sorting, display | ES never replaces RDS ledger |
| `rating` | `float` | Sorting/ranges/scoring | Verify update source |
| `enrollment_count` | `integer/long` | Popularity and sorting | Sync state versions |
| `instructor` | `object` | Single sub-object attributes | Not a SQL JOIN |
| `sessions` | `nested` | Match multiple conditions on the **same item** | Costs hidden Lucene docs/queries vs. `object` |
| `location` | `geo_point` | Geo distance | Normalize lat/lon |
| `embedding` | `dense_vector` (if supported) | kNN/hybrid search | Dimensions and index settings depend on edition |

### 5.3. Explicit Lab Mapping Without Uncontrolled Dynamic Types

For **Kibana Dev Tools** (method + path + JSON). Uses **1 primary, 0 replicas for a 1-node lab only**. Production must size shards and replicas for fault domains, throughput, and storage.

~~~http
PUT /learning-courses-lab-v1
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "refresh_interval": "1s",
    "analysis": {
      "analyzer": {
        "vi_folded": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase", "asciifolding"]
        }
      }
    }
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "course_id": {"type": "keyword"},
      "tenant_id": {"type": "keyword"},
      "title": {
        "type": "text",
        "analyzer": "standard",
        "fields": {
          "folded": {"type": "text", "analyzer": "vi_folded"},
          "raw": {"type": "keyword", "ignore_above": 256}
        }
      },
      "description": {"type": "text", "analyzer": "standard"},
      "category": {"type": "keyword"},
      "tags": {"type": "keyword"},
      "price": {"type": "scaled_float", "scaling_factor": 100},
      "rating": {"type": "float"},
      "enrollment_count": {"type": "integer"},
      "status": {"type": "keyword"},
      "published_at": {"type": "date"},
      "instructor": {
        "properties": {
          "id": {"type": "keyword"},
          "name": {"type": "text", "fields": {"raw": {"type": "keyword"}}}
        }
      },
      "sessions": {
        "type": "nested",
        "properties": {
          "language": {"type": "keyword"},
          "level": {"type": "keyword"}
        }
      }
    }
  }
}
~~~

`dynamic: strict` rejects documents containing unmapped fields, catching schema drift before the index explodes. Indexers must emit exact permitted fields. To store extra metadata without indexing it, consider `dynamic: false` or a disabled `enabled: false` object field. Never raise `index.mapping.total_fields.limit` blindly without fixing the root cause of field explosion.

### 5.4. `text`, `keyword`, and Multi-Fields

For the same `title` field:

- `title`: `text` for `match`, `match_phrase`, and relevance.
- `title.folded`: `text` analyzed with diacritic folding so unaccented queries match.
- `title.raw`: unanalyzed `keyword` for exact matching and sorting/aggregations where needed.

A `term` query on a `text` `title` searches **exact analyzed tokens**, without tokenizing the query input; use `match` for natural text. Never enable `fielddata=true` broadly on `text` fields to sort/aggregate—that spikes JVM heap; use a `keyword` subfield instead. With `ignore_above: 256`, strings over 256 bytes won't be indexed in `title.raw`, even though `_source` still retains them.

### 5.5. `object` vs. `nested`: Avoiding False Positives in Object Arrays

Given:

~~~json
{"sessions":[
  {"language":"vi","level":"beginner"},
  {"language":"en","level":"intermediate"}
]}
~~~

If `sessions` is mapped as a plain `object`, querying `language=vi` AND `level=intermediate` matches **across two separate array elements** due to Lucene flattening. With `nested`, both predicates must hold on the **same session item**:

~~~http
GET /learning-courses-lab-v1/_search
{
  "query": {
    "nested": {
      "path": "sessions",
      "query": {
        "bool": {
          "filter": [
            {"term": {"sessions.language": "vi"}},
            {"term": {"sessions.level": "beginner"}}
          ]
        }
      }
    }
  }
}
~~~

Avoid marking every object `nested`: each nested item creates a hidden Lucene document, raising indexing and search costs. Single sub-objects like `instructor` work fine as plain `object`.

### 5.6. Schema Evolution and Reindexing

Switching a field from `keyword` to `text`, altering an index-time analyzer, or splitting fields usually **cannot be applied in-place to existing indexed documents**. Instead:

1. Version schemas in Git/release manifests.
2. Create `learning-courses-v2` with the updated mapping.
3. Backfill from RDS or run `_reindex` per engine support.
4. Catch up via CDC; validate document counts, data accuracy, and latency.
5. Swap read/write aliases atomically while keeping a rollback path.
6. Delete v1 only after the rollback window closes.

`PUT /index/_mapping` can add new fields, yet **cannot alter existing field types or analyzers without reindexing**.

## 6. Analyzers and Vietnamese Search Quality

### 6.1. Analyzer Pipeline

~~~mermaid
flowchart LR
  RAW["'Lập trình Java từ cơ bản'"] --> CHAR["Character filters if needed"]
  CHAR --> TOKEN["Tokenizer: standard / plugin"]
  TOKEN --> FILTER["Token filters: lowercase / asciifolding / synonym"]
  FILTER --> INV["Inverted index: token -> document IDs"]
  Q["Learner query text"] --> QA["Search analyzer"]
  QA --> MATCH["Token matching + BM25 scoring"]
  INV --> MATCH
~~~

- **Character filters** preprocess raw input (e.g., character normalization, HTML stripping).
- **Tokenizer** splits text into tokens.
- **Token filters** apply lowercasing, `asciifolding`, stemming, stop words, synonyms, n-grams, etc.
- **Index-time analyzer** dictates stored tokens; **search-time analyzer** tokenizes the query. Mismatches between them cause missed matches.

### 6.2. "Stripping Diacritics" Does Not Equal "Vietnamese Word Segmentation"

The `standard` tokenizer follows generic Unicode rules and does not understand Vietnamese compound words like `công nghệ thông tin` or `học máy`. `asciifolding` bridges accented/unaccented variants, yet **cannot resolve compound terms or sentence semantics**. Essential test cases:

| Query | Intent | What to Verify |
| --- | --- | --- |
| `lap trinh java` | Unaccented input | Does `title.folded` match accented text? |
| `Lập trình Java` | Exact phrase | `match_phrase` vs. `match` |
| `học máy` | Compound word | Does analyzer keep high relevance or return noise? |
| `C++`, `C#` | Language names | Does tokenizer strip `+`/`#` and distort meaning? |
| `JS` and `JavaScript` | Abbreviations | Do synonyms introduce false positives? |
| `SQL cơ bản` | Mixed case/diacritics | Lowercasing, exact tags, and field boosts |
| `cơ sở dữ liệu` | Multi-syllable search | Precision/recall and phrase boosting |

In production, evaluate a **Vietnamese segmentation plugin** only if your **edition/version/Region** offers and permits it, or pre-segment text in the indexer into a dedicated field. Never invent guaranteed plugin names without checking cluster inventory.

### 6.3. Inspecting Real Tokens with `_analyze`

~~~http
POST /learning-courses-lab-v1/_analyze
{
  "analyzer": "vi_folded",
  "text": [
    "Lập trình Java từ cơ bản",
    "Cơ sở dữ liệu và hệ thống phân tán"
  ]
}
~~~

Compare against:

~~~http
POST /learning-courses-lab-v1/_analyze
{
  "analyzer": "standard",
  "text": "Lập trình Java từ cơ bản"
}
~~~

Inspect actual **`tokens[].token`** outputs and compare search results; never assume Unicode tokenization behaves identically across ES versions. For `title.folded`, both indexing and search inherit `vi_folded` unless `search_analyzer` is overridden, allowing unaccented queries to match accented titles.

### 6.4. Synonyms, N-Grams, and Fuzziness

- **Index-time synonyms** alter stored tokens; rule updates require reindexing.
- **Search-time synonyms** are easier to update when your engine supports reloadable synonym sets/versions.
- **`edge_ngram`** supports prefix autocomplete at the cost of larger indexes; evaluate completion suggesters or `search_as_you_type` where appropriate.
- **Fuzziness** catches typos yet costs CPU and matches unintended product names; avoid slapping `fuzziness: AUTO` blindly onto every query.
- **Vietnamese stop words** need careful testing—dropping negation words like `không` flips meaning. Preserve technical tokens like `C++`/`C#` in `keyword`/tag fields when needed.

### 6.5. Evaluating Relevance with Labeled Queries

| Metric | Definition |
| --- | --- |
| Precision@10 | How many of the top 10 results are relevant |
| Recall@k | What share of all relevant items appear in top k |
| MRR/NDCG@k | Quality of result ranking order |
| Zero-result rate | Share of queries returning nothing |
| p95 latency | Tail search response time |
| Freshness lag | Delay from RDS commit to ES search visibility |
| Click/enroll conversion | Whether users actually find and pick relevant courses |

Default BM25 is only a starting point. Boost `title` above `description` and fold in signals like ratings/enrollments cautiously so popular items don't permanently bury relevant newcomers. **Authorization and tenant filters are mandatory—never replace them with BM25 scores.**

## 7. Search DSL: Full-Text, Filters, Facets, Sorting, and Pagination

### 7.1. Matching Query Types to Field Types

| Query | Use For | Notes |
| --- | --- | --- |
| `match` | `text` title/description | Analyzes query string with field's analyzer |
| `multi_match` | Searching across multiple `text` fields | Supports per-field boosts |
| `match_phrase` | Ordered phrases | Sensitive to token order and slop/distance |
| `term` / `terms` | Exact `keyword`: tenant/status/category | Never analyzes input like `match` |
| `range` | `date`, numeric price/rating | Matches actual mapped field type |
| `bool.filter` | Tenant, status, price | Filters without affecting relevance scores (cache-friendly) |
| `bool.must` | Mandatory text queries | Contributes to relevance scoring |
| `bool.should` | Optional ranking signals | Watch `minimum_should_match` |
| `nested` | Multiple conditions on one nested element | Prevents false matches across object arrays |

**Access control must never depend on relevance scores.** Derive `tenant_id` **server-side** from verified identity, filter via exact `term`, and evaluate X-Pack DLS/RBAC where needed. Never trust client-supplied tenant IDs without verification.

### 7.2. Example: Searching Published Courses Within a Tenant

~~~http
GET /learning-courses-lab-v1/_search
{
  "track_total_hits": true,
  "size": 10,
  "_source": ["course_id", "title", "category", "rating", "price", "published_at"],
  "query": {
    "bool": {
      "filter": [
        {"term": {"tenant_id": "tenant-42"}},
        {"term": {"status": "published"}},
        {"range": {"price": {"lte": 1500000}}}
      ],
      "must": [
        {
          "multi_match": {
            "query": "lap trinh java",
            "fields": ["title^4", "title.folded^3", "description"],
            "type": "best_fields"
          }
        }
      ]
    }
  },
  "sort": [
    {"_score": "desc"},
    {"published_at": "desc"},
    {"course_id": "asc"}
  ]
}
~~~

`title^4` and `title.folded^3` are **lab boosts**, not universal presets. `track_total_hits: true` forces exact total counting, adding overhead on large corpora. `course_id` acts as a `keyword` tie-breaker; avoid sorting on `_id` as if it had `doc_values` for scalable deep pagination.

### 7.3. Facets / Aggregations by Category and Price

~~~http
GET /learning-courses-lab-v1/_search
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        {"term": {"tenant_id": "tenant-42"}},
        {"term": {"status": "published"}}
      ]
    }
  },
  "aggs": {
    "by_category": {"terms": {"field": "category", "size": 10}},
    "avg_rating": {"avg": {"field": "rating"}},
    "price_ranges": {
      "range": {
        "field": "price",
        "ranges": [
          {"to": 500000},
          {"from": 500000, "to": 1500000},
          {"from": 1500000}
        ]
      }
    }
  }
}
~~~

Aggregating over `keyword` and numeric fields powers UI filter facets cleanly. Distributed `terms` aggregations can produce approximate doc counts/error bounds across shards depending on `size`; for **strict financial counts**, compute and reconcile in RDS/analytics rather than trusting facet counts as a ledger.

### 7.4. Filter-Only Search and Sorting

~~~http
GET /learning-courses-lab-v1/_search
{
  "query": {
    "bool": {"filter": [
      {"term": {"tenant_id": "tenant-42"}},
      {"term": {"category": "programming"}},
      {"range": {"rating": {"gte": 4.0}}}
    ]}
  },
  "sort": [{"published_at": "desc"}, {"course_id": "asc"}],
  "size": 20
}
~~~

When full-text relevance isn't needed, sort by business fields. Filter context enables filter caching, though **cache hits aren't guaranteed** across index refreshes, diverse queries, and memory pressure.

### 7.5. Deep Pagination with `search_after` and PIT

`from: 100000, size: 20` forces ES to rank and discard ~100,020 hits across shards and trips `index.max_result_window` (typically 10,000 by default). For deep scrolling across pages, use `search_after` paired with **Point In Time (PIT)** where supported:

~~~http
POST /learning-courses-lab-v1/_pit?keep_alive=1m
~~~

Pass the returned PIT `id` to `/_search` without an index name in the path:

~~~http
POST /_search
{
  "size": 20,
  "pit": {"id": "REPLACE_WITH_PIT_ID", "keep_alive": "1m"},
  "query": {
    "bool": {"filter": [
      {"term": {"tenant_id": "tenant-42"}},
      {"term": {"status": "published"}}
    ]}
  },
  "sort": [
    {"published_at": "desc"},
    {"course_id": "asc"}
  ]
}
~~~

Subsequent pages pass `search_after` containing **every sort value from `hits.hits[-1].sort`**—never drop the tie-breaker (PIT may append `_shard_doc`). Update the PIT ID if the response returns a newer one and explicitly close PITs when finished, as open PITs pin segment contexts and consume resources. **PIT never surfaces newly committed RDS changes on its own.**

### 7.6. Ranking and Query Cost

- Keep text scoring in `must` and tenant/status predicates in `filter`.
- `function_score` and recency/popularity boosts improve relevance while consuming extra CPU.
- Never apply `fuzziness: AUTO` or leading wildcards (`*term`) globally; they explode matches and CPU.
- Track **Precision@k, NDCG@k, zero-result rate, and p95 latency** over a real test corpus instead of judging one attractive demo query.

## 8. Ingesting from RDS to ES: Versioning, Retries, and Reconciliation

### 8.1. Ingestion Options

| Method | Fit | Risks to Address |
| --- | --- | --- |
| **DTS (Data Transmission Service)** RDS MySQL → ES | Managed full + incremental sync per Alibaba Cloud docs | Version/edition matrix, table mapping, deletes, lag, monitoring |
| **Transactional outbox + SMQ/EventBridge worker** | Custom transforms, strict idempotency control | At-least-once delivery, retries, DLQ, backfills |
| **Batch/DataWorks ETL** | Scheduled indexing or full rebuilds | Higher freshness lag |
| **Bulk API from indexer** | High-volume / periodic loads | Per-item partial errors, throttling |
| **Direct app dual-write** | Only with explicit repair protocols | RDS + ES aren't atomic; one write easily drops |

Alibaba Cloud documents **DTS RDS MySQL → Elasticsearch**, yet never assume every field, transform, update, and delete automatically matches your search schema: verify **mappings, primary keys, replica lag, engine/Region matrices**, and test deletes and status flips.

### 8.2. Safe Synchronization Architecture

~~~mermaid
sequenceDiagram
  participant App as Spring Boot
  participant RDS as RDS source of truth
  participant CDC as DTS/CDC or outbox
  participant W as Search indexer
  participant ES as Elasticsearch
  participant Rec as Reconciliation
  App->>RDS: UPDATE course revision=43; COMMIT
  RDS->>CDC: Change event
  CDC->>W: Upsert course-1001 rev 43
  W->>ES: Index stable _id, guard revision
  ES-->>W: Success or version conflict
  W->>CDC: Ack after durable processing
  Rec->>RDS: Scan changed/stale records
  Rec->>ES: Repair missing or stale documents
~~~

Core principles:

1. **Stable `_id`**, e.g., `tenant-42:course-1001`; never auto-generate random IDs on replay.
2. **Monotonic per-record `revision`** or reliable sequence checkpoints; millisecond `updated_at` collisions aren't enough.
3. Retries and duplicates must be idempotent; older revisions arriving late must never overwrite newer ones.
4. `draft`/`deleted` states must drop from public search; if a delete event is lost, reconciliation catches and removes orphans.
5. Indexers should **read authoritative data from RDS** when enriching rather than trusting partial unverified event payloads.
6. When an instructor changes their name, reindex all denormalized courses referencing that instructor.
7. Maintain **backfill/reconciliation** jobs plus lag/failure alerts for extended pipeline outages.

### 8.3. Understanding External Versioning Correctly

An indexer tracking revisions rising from 42 to 43 can pass **external versions** if supported by API/version:

~~~http
PUT /learning-courses-lab-v1/_doc/tenant-42:course-1001?version=43&version_type=external
{
  "course_id": "course-1001",
  "tenant_id": "tenant-42",
  "title": "Advanced Java",
  "description": "Updated lecture notes",
  "category": "programming",
  "tags": ["java"],
  "price": 1499000.0,
  "rating": 4.8,
  "enrollment_count": 830,
  "status": "published",
  "published_at": "2026-11-20T08:30:00Z",
  "instructor": {"id": "teacher-7", "name": "Instructor A"},
  "sessions": [{"language": "vi", "level": "advanced"}]
}
~~~

`version_type=external` rejects writes with an equal or lower version (**409 conflict**). On duplicate deliveries of the same revision, verify idempotency/integrity rather than blindly treating all 409s as harmless. `external_gte` allows equal versions, requiring **same version → identical payload** to prevent corruption. **Delete tombstones do not keep external versions forever**; long-window replays need durable revision records in RDS plus periodic reconciliation.

### 8.4. Bulk API and Per-Item Partial Errors

Kibana Dev Tools accepts **NDJSON** for `_bulk`, pairing one action line and one document line per entry; payloads must end with a **trailing newline**:

~~~http
POST /_bulk?refresh=wait_for
{"index":{"_index":"learning-courses-lab-v1","_id":"tenant-42:course-1001"}}
{"course_id":"course-1001","tenant_id":"tenant-42","title":"Lập trình Java từ cơ bản","description":"Học Java và Spring Boot","category":"programming","tags":["java","spring-boot"],"price":1299000.0,"rating":4.7,"enrollment_count":825,"status":"published","published_at":"2026-11-20T08:30:00Z","instructor":{"id":"teacher-7","name":"Giảng viên A"},"sessions":[{"language":"vi","level":"beginner"}]}
{"index":{"_index":"learning-courses-lab-v1","_id":"tenant-42:course-1002"}}
{"course_id":"course-1002","tenant_id":"tenant-42","title":"Cơ sở dữ liệu PostgreSQL","description":"SQL và tối ưu chỉ mục","category":"database","tags":["postgresql","sql"],"price":890000.0,"rating":4.5,"enrollment_count":431,"status":"published","published_at":"2026-11-22T04:00:00Z","instructor":{"id":"teacher-9","name":"Giảng viên B"},"sessions":[{"language":"vi","level":"intermediate"}]}
{"index":{"_index":"learning-courses-lab-v1","_id":"tenant-99:course-3001"}}
{"course_id":"course-3001","tenant_id":"tenant-99","title":"JavaScript cơ bản","description":"Web frontend","category":"programming","tags":["javascript"],"price":490000.0,"rating":4.0,"enrollment_count":150,"status":"published","published_at":"2026-11-18T10:00:00Z","instructor":{"id":"teacher-6","name":"Giảng viên C"},"sessions":[{"language":"en","level":"beginner"}]}
~~~

**HTTP 200 from `_bulk` does not mean every item succeeded.** Inspect `errors` and `items[].index.status/error`. In production, size batches carefully, handle 429/503 with backoff/jitter, and route persistent failures to a DLQ. `refresh=wait_for` is convenient in labs, yet **never enable it per event** in production due to severe indexing throughput penalties. When calling via `curl`, preserve NDJSON formatting with `--data-binary` and `Content-Type: application/x-ndjson`.

### 8.5. Post-Incident Reconciliation

~~~text
For changed rows in RDS after durable checkpoint:
  derive document _id from tenant + course ID
  get authoritative revision/status from RDS
  compare ES document version and searchable state
  upsert/delete if stale or missing using guarded writes
  checkpoint only after successful and verified processing

Periodically:
  compare per-tenant counts / hashes / sampled document fields
  repair missing rows and orphaned ES documents
  alert on CDC lag, DLQ growth, persistent version conflicts
~~~

This pseudocode does not create an atomic transaction across RDS and ES; design strict checkpoints and ordering. **Full search index rebuilds must remain feasible** without touching transactional RDS records.

## 9. Aliases, Index Templates, Reindexing, and Data Lifecycle

### 9.1. Why Should Applications Access Through Aliases?

Use `learning-courses-read` as the logical read alias for the API and `learning-courses-write` for the indexer. First point both to v1:

~~~http
POST /_aliases
{
  "actions": [
    {"add": {"index": "learning-courses-lab-v1", "alias": "learning-courses-read"}},
    {"add": {"index": "learning-courses-lab-v1", "alias": "learning-courses-write", "is_write_index": true}}
  ]
}
~~~

When mappings or analyzers change, build v2, backfill/CDC catch-up, and **flip aliases atomically in one API call**:

~~~http
POST /_aliases
{
  "actions": [
    {"remove": {"index": "learning-courses-lab-v1", "alias": "learning-courses-read"}},
    {"remove": {"index": "learning-courses-lab-v1", "alias": "learning-courses-write"}},
    {"add": {"index": "learning-courses-lab-v2", "alias": "learning-courses-read"}},
    {"add": {"index": "learning-courses-lab-v2", "alias": "learning-courses-write", "is_write_index": true}}
  ]
}
~~~

**An atomic alias swap does not make CDC atomic.** If RDS receives writes between starting the reindex and flipping the alias, use a **high-watermark checkpoint and CDC catch-up** (or controlled dual-write/pause) so v2 doesn't miss updates. Keep v1 temporarily for rollback, noting rolling read aliases back won't reflect writes applied solely to v2.

### 9.2. Index Templates for Recurring Indexes

Templates enforce consistent mappings and settings on newly created indexes matching a pattern:

~~~http
PUT /_index_template/course-events-template
{
  "index_patterns": ["course-events-*"],
  "priority": 100,
  "template": {
    "settings": {
      "number_of_shards": 1,
      "number_of_replicas": 1
    },
    "mappings": {
      "properties": {
        "@timestamp": {"type": "date"},
        "tenant_id": {"type": "keyword"},
        "event_type": {"type": "keyword"},
        "course_id": {"type": "keyword"}
      }
    }
  }
}
~~~

This template assumes a **multi-node environment**, unlike the 0-replica lab index. Templates apply only to **new indexes**, never rewriting existing mappings. Test pattern priorities/overlaps before applying broadly, and never use `*` matching system indexes.

### 9.3. ILM for Logs/Time-Series, Not Active Catalogs

Never auto-delete active course catalogs after 30 days. Conversely, event logs and search telemetry need retention caps. On **Standard/compatible Elasticsearch supporting ILM**:

~~~http
PUT /_ilm/policy/course-events-30d
{
  "policy": {
    "phases": {
      "hot": {
        "actions": {
          "rollover": {
            "max_primary_shard_size": "25gb",
            "max_age": "7d"
          }
        }
      },
      "delete": {
        "min_age": "30d",
        "actions": {"delete": {}}
      }
    }
  }
}
~~~

**Creating a policy alone does not enable rollover.** You must bind `index.lifecycle.name` and `index.lifecycle.rollover_alias` in the template and bootstrap the initial write alias/index `course-events-000001` with `is_write_index: true` (or use data streams). Verify phase transitions confirm new indexes roll over properly.

**AI Engine Edition limitation:** version docs explicitly note traditional `_ilm/*`/`index.lifecycle.*` APIs are unsupported. Use Data Stream Lifecycle or external schedulers per product capabilities instead of copying standard ILM policies.

### 9.4. Lifecycle APIs and Preconditions

| API | Goal | Risk |
| --- | --- | --- |
| `_reindex` | Copy docs to a new index/mapping | CPU/I/O load; ignores concurrent CDC updates unless coordinated |
| `_split` | Increase primary shards under preconditions | Read-only/routing/multiplier constraints |
| `_shrink` | Reduce primary shards | Allocation/disk/read-only constraints |
| `_rollover` | Create new write index by age/size/docs | Requires alias or data stream |
| `_forcemerge` | Merge segments on read-only indexes | Heavy I/O; never run routinely on write-hot indexes |
| `_close`/`_open` | Close/open indexes during maintenance | Closed indexes cannot serve searches |
| `DELETE /index` | Purge expired index upon approval | Deletes replicas too; needs snapshot/restore |

You cannot resize `number_of_shards` arbitrarily on an open index. Reindex + alias swaps provide clean schema evolution for live apps.

## 10. Securing Alibaba Cloud Elasticsearch

### 10.1. Three Protection Layers: Network, Auth, and Authorization

Per **Access control methods for Elasticsearch clusters** (updated 2026), an Alibaba Cloud ES cluster spans multiple layers:

| Layer | Tools | Action Required |
| --- | --- | --- |
| **Network** | VPC, private endpoints, IP whitelists, security rules | Restrict access to ECS/ACK/indexers and approved admins |
| **Authentication** | `elastic` account / custom ES users | Strong passwords/secrets; never hardcode credentials |
| **Authorization** | X-Pack RBAC: roles, index/field/document privileges where supported | Separate read-only search, indexer write, and admin roles |
| **Cloud control plane** | RAM policies, resource groups, ActionTrail | Separate cluster CRUD rights from index query rights |
| **Data security** | TLS, encryption/keys, snapshot policies, data minimization | Omit unnecessary PII; secure backups and logs |

**RAM control-plane roles ≠ Elasticsearch data-plane roles.** A RAM user viewing an instance in Console doesn't automatically hold `indices:data/read/search`; conversely, an ES search user needs zero RAM rights to delete clusters.

### 10.2. Endpoints and Whitelists

- **ES cluster public network access** is normally disabled by default; if needed briefly for lab, restrict the **IP whitelist tightly** and disable afterward.
- **Private VPC access** is preferred for Spring Boot/ECS/ACK and CDC workers, paired with tight private whitelists.
- **Kibana** has separate access controls. On some v2/v3 setups, public access may appear enabled while a loopback whitelist (`127.0.0.1,::1`) **blocks all external machines**—not open to the Internet.
- **Kibana v2 vs. v3** differs in endpoints, ports, and auth; 2026 docs note v3 supports PrivateLink for private Kibana access. Inspect **Basic Information / Control Architecture Type** rather than assuming `:5601`.
- Never whitelist `0.0.0.0/0`. Never give runtime production apps the `elastic` superuser.
- Never ship ES credentials to web/mobile frontends to query ES directly. Backends must enforce user/tenant auth before building DSL, backed by scoped X-Pack roles.

### 10.3. Multi-Tenancy: One Index or Many Indexes?

| Strategy | Pros | Risks |
| --- | --- | --- |
| **Shared index + `tenant_id` keyword** | Fewer shards, simple cross-tenant search and schema ops | Missing filter leaks data; mega-tenant creates skew |
| **Index per tenant** | Logical isolation and custom mappings/retention | Many small tenants cause **shard explosion**, bloating heap/cluster state |
| **Tiered indexes (small shared vs. enterprise dedicated)** | Balances shard count and isolation | Routing complexity and multi-index schema migrations |
| **Cluster per tenant** | Strongest resource and fault isolation | High spend and ops overhead |

**Recommended starting point for many small tenants:** shared index with backend-enforced exact `tenant_id` filters and optional X-Pack index/DLS rules. If one mega-tenant holds most documents, split it into a dedicated index to avoid hotspots—avoid abusing custom shard routing that overheats single shards.

**Security invariant:** never let frontends submit raw ES DSL for the backend to proxy verbatim. Expose structured search parameters with allowlisted filters/sorts/sizes, inject server-side tenant/auth filters, and cap clause counts, deep pagination, and query complexity.

### 10.4. Secrets, Personal Data, and Auditing

- Deliver ES credentials via **Secrets Manager/KMS** or approved secret injection—never commit to Git/YAML/Docker images.
- Minimize fields stored in `_source` and mappings; exclude payment data, sensitive emails, and tokens.
- `_source` filtering on queries is **presentation filtering only**, not security; users with index read privileges can still query hidden fields unless RBAC/FLS restricts them.
- Slow logs and query logs can record search terms and user IDs; apply retention and access controls.
- Enforce HTTPS/TLS with valid certificates and hostnames in production—never disable verification.
- Rotate credentials and audit permissions to create roles, alter aliases, delete indexes, or restore snapshots.

## 11. Cluster Operations: Health, Shards, JVM, and Snapshots

### 11.1. Cluster Health States

Elasticsearch reports three states:

| `status` | Common Meaning | Action |
| --- | --- | --- |
| **green** | All primary and replica shards allocated | Continue monitoring CPU/heap/disk and p95 |
| **yellow** | Primaries allocated, one or more replicas unassigned | Searches still run; **fault tolerance degraded** on affected shards |
| **red** | One or more primary shards unassigned | Data/indexes unavailable or incomplete; urgent triage |

A **single-node lab** with `number_of_replicas: 1` stays `yellow` because ES refuses to place a replica on the same node as its primary. Setting **0 replicas** turns the lab green yet provides **zero HA**. In production, never fix `yellow` by dropping replicas to 0—inspect node health, disk watermarks, shard allocation, and AZs.

### 11.2. Essential Observation APIs

In Kibana Dev Tools using a read-authorized account:

~~~http
GET /_cluster/health
GET /_cat/indices?v&bytes=gb
GET /_cat/shards?v
GET /_cat/nodes?v
GET /_nodes/stats/jvm,fs,indices,thread_pool
GET /learning-courses-lab-v1/_stats
~~~

**`_cat/*` is formatted for human operators, not app parsing**; use JSON APIs or `format=json` for automation. `_nodes/stats` returns large payloads—avoid tight polling on big clusters.

Monitor:

| Signal | Purpose |
| --- | --- |
| Cluster health, unassigned shards | Detect lost replicas/primaries |
| Data-node disk %, high/flood watermarks | Low disk blocks allocation or turns indexes read-only |
| JVM heap %, GC pauses, circuit breakers | Memory pressure, oversized aggregations |
| CPU, search/query p95/p99 | Query bottlenecks |
| Search/index thread-pool queues & rejections | Query/ingest overload, 429s |
| Indexing rate, refresh/merge times | Write throughput and segment churn |
| Shard size/count per node | Shard skew, tiny-shard bloat |
| Snapshot success / last backup timestamp | Verify actual recoverability |
| DTS/CDC lag, bulk errors/DLQs | Stale or missing search data |
| Search zero-results, NDCG/CTR | Business search quality |
| Auth failures / role/whitelist changes | Unauthorized attempts or config drift |

Alibaba Cloud provides **ES Monitoring and Alerts**, logs, and **Query Logs** for slow indexing/searches. Default slow-log thresholds can be high in some tiers; **empty slow logs do not prove p95 is fast**. Tune thresholds carefully weighing log storage spend.

### 11.3. Snapshots and Recovery

Per Alibaba Cloud ES **Automatic backup and restoration** docs (updated 09/2026):

- Automatic snapshots **must be enabled/configured**; do not assume every cluster backs up to meet your RPO out of the box.
- Docs state automatic snapshots retain **the last 7 days** by default; longer retention requires manual backups/exports per product policies.
- Automatic snapshots **restore into the original cluster**; restoring to a separate cluster requires **manual snapshot/restore**.
- Snapshots **exclude certain items** like logs, plugins, and some runtime/audit configs; back up **templates/roles/configs** in IaC separately.
- Snapshots (especially initial full snapshots) consume CPU/I/O; schedule off-peak and monitor success/partial/failed states.
- Replicas **never replace snapshots**: accidental index deletion wipes both primaries and replicas.

**Rebuilding from RDS** recovers derived catalog indexes, whereas ES-exclusive data (such as unpersisted search analytics) makes snapshots and retention critical. Run periodic isolated restore drills to verify RTO.

### 11.4. `yellow/red` Alert Runbook

1. Record exact Region, Instance ID, and transition timestamp.
2. Run `GET /_cluster/health` and `_cat/shards` to find unassigned shards/indexes.
3. Inspect node health, disk watermarks, JVM heap, thread pools, and scaling/upgrade events.
4. Run `_cluster/allocation/explain` (if supported) to see whether nodes are missing or blocked by allocation rules/tiers.
5. If disk is full, delete **retention-expired indexes**, expand storage/nodes, trim logs, or tune ILM—never drop active serving indexes recklessly.
6. If heap is high, hunt excessive shards/fields, heavy aggregations, deep pagination, or fuzzy/wildcard queries.
7. For hot indexes, check tenant/routing skew, shard placement, and query shapes.
8. On `red` due to lost primaries, verify snapshots and recovery paths before running any lossy commands.
9. Post-recovery, verify CDC lag, doc counts, relevance, and API p95—don't stop once health hits green.
10. Record postmortem: root cause, RTO, data correctness, cost, and prevention.

**Never run `allocate_stale_primary` or force allocations routinely**, as they accept silent data loss. Use them solely under DBA/SRE runbooks after assessing data loss.

## 12. Sizing and Cost: Search Performance Is Not Free

### 12.1. From Source JSON to Real Cluster Footprint

Indexed storage exceeds raw RDS JSON bytes:

\[
D_{\text{cluster plan}} \approx
D_{\text{primary indexed}} (1+R)
+ D_{\text{merge/temp}}
+ D_{\text{cluster logs/metadata}}
+ D_{\text{free headroom}}.
\]

Alibaba Cloud sizing docs (2026) cite a **~3.4× source-data heuristic** for **1 replica**, factoring indexing overhead and reserved disk space. Treat this as a **vendor sizing heuristic**, not a fixed constant across every schema, analyzer, or vector setup. With rich text, analyzers, nested docs, or embeddings, **only benchmarking actual sample indexing** tells you real disk usage.

Example: **90 GiB** indexed primary data with 1 replica → ~**180 GiB** shard copies before overhead. At 30 GiB/shard, `P = ceil(90/30) = 3` primaries, yielding **6 total shard copies**. Verify whether 3 primaries spread search/indexing evenly across your node topology rather than treating 3 as a fixed rule.

### 12.2. Cost Components to Budget

| Item | Impact |
| --- | --- |
| Data/master/Kibana/coordinating nodes per topology | Compute and runtime hours |
| Storage size/tier, replica count | Disk and I/O performance |
| Multi-Zone and baseline HA | Extra nodes/replicas and cross-zone traffic |
| Ingestion and DTS/DataWorks/SMQ | Sync tooling, network, and processing |
| Snapshots/OSS/manual backups | Retention and restore transfer per product |
| Monitoring, log exports, and alerts | CloudMonitor/SLS charges |
| Public network/PrivateLink/NAT | Networking fees if enabled |
| Enhanced/vector features | Feature or extra resource fees |
| Engineering effort | Mapping migrations, reindexing, relevance tuning, incident response |

**Subscriptions** suit steady long-term workloads; **pay-as-you-go** fits labs/dev with strict cleanup. Provisioned clusters accrue charges even when idle. Never copy prices or quotas across Regions—check Alibaba Cloud ES Pricing/Cost Center for your exact SKU, edition, and Region.

### 12.3. Effective Optimization Tactics

1. **Index only searchable/filterable/sortable fields**; strip unused blobs and nested copies.
2. Keep shard sizes sensible—avoid thousands of tiny shards or arbitrary index-per-tenant layouts.
3. Separate **ephemeral event logs** from active catalogs with edition-matched retention/rollover.
4. Set replicas to meet SLO/HA rather than over-replicating just because nodes exist.
5. Tune analyzers and token counts—avoid `edge_ngram` on every field.
6. Bound search sizes, deep pagination, wildcards, and high-cardinality aggregations.
7. Batch bulk writes with backoff and avoid aggressive refresh intervals.
8. Track daily index growth, JVM heap, disk watermarks, p95 latency, and cost per 1,000 searches.
9. Keep **capacity headroom** for shard relocations and rolling upgrades.
10. Watch feature fees and cross-AZ bandwidth across your topology.

## 13. Hands-On Lab: Building a Course Search Engine on an ES Lab

### 13.1. Objectives and Safety Boundaries

Execute on an **authorized Alibaba Cloud Elasticsearch lab cluster**, **never touching production**. Demonstrate creating explicit mappings, bulk-loading docs, tenant-filtered search, facets, token analysis, cluster/shard inspection, alias switching, and clean teardown.

| Item | Sample Value |
| --- | --- |
| Region | e.g., `ap-southeast-1` if edition/SKU supports it |
| Cluster | `learning-es-lab`, pay-as-you-go when policy allows |
| Version | **Standard/compatible ES 8.x** supporting lab APIs |
| Network | Approved private VPC/vSwitch, private ES endpoint |
| Kibana | Dev Tools, IP/VPC whitelist and auth per control architecture |
| Index | `learning-courses-lab-v1`, 1 primary, 0 replicas **lab only** |
| Data | Three **synthetic** courses, zero PII |
| Accounts | Scoped RBAC users for ingest/search; never use `elastic` in app code |
| Metrics | Doc count/size, shard health, search p95, bulk errors |
| Cleanup | Delete only **lab-owned** aliases/indexes/cluster upon approval |

**ES clusters bill continuously by node/storage/duration**, even at zero QPS. Set billing alerts and a teardown schedule before provisioning.

### 13.2. Step 1 — Provision Cluster and Access

In **Alibaba Cloud Elasticsearch Console → Elasticsearch Clusters → Create**:

1. Choose Region/Zone co-located with ECS/ACK and check available engine versions.
2. Pick **Standard Edition** (or compatible edition supporting lesson APIs), pay-as-you-go if permitted.
3. Select VPC, vSwitch, and minimum Console-supported data-node count/spec/storage; review estimated hourly spend.
4. Store the ES admin password in a secret manager—never paste into public Markdown/notebooks.
5. Wait until cluster health reaches Running/Healthy.
6. Check **control architecture v2/v3** and set Kibana network access, whitelisting only approved admin IPs.
7. In Dev Tools, set up scoped roles rather than passing `elastic` to runtime apps.

On a **1-data-node** lab, use `number_of_replicas: 0` on the test index; `1` replica leaves unassigned replicas and `yellow` health. Use this to understand **HA**, not as an excuse to drop replicas in production.

### 13.3. Step 2 — Inspect Cluster Before Indexing

In Kibana Dev Tools:

~~~http
GET /
GET /_cluster/health
GET /_cat/nodes?v
GET /_cat/indices?v
~~~

Record actual version, Region/cluster ID, health, data nodes, and existing indexes. Never run `DELETE /*` or wildcard deletes to "wipe the slate clean."

### 13.4. Step 3 — Create Mapping and Verify

Run **`PUT /learning-courses-lab-v1`** from Section 5.3, then:

~~~http
GET /learning-courses-lab-v1/_mapping
GET /learning-courses-lab-v1/_settings
GET /_cat/shards/learning-courses-lab-v1?v
~~~

**PASS:** `tenant_id/status/category` are `keyword`, `title` is `text` with multi-fields, `sessions` is `nested`, `price` is `scaled_float`, `dynamic` is `strict`, and 1 primary / 0 replicas on a 1-node lab.

### 13.5. Step 4 — Ingest Three Sample Docs via Bulk API

Run the NDJSON payload from Section 8.4. Expected records:

| Document `_id` | Tenant | Course | Status |
| --- | --- | --- | --- |
| `tenant-42:course-1001` | `tenant-42` | Lập trình Java từ cơ bản | `published` |
| `tenant-42:course-1002` | `tenant-42` | Cơ sở dữ liệu PostgreSQL | `published` |
| `tenant-99:course-3001` | `tenant-99` | JavaScript cơ bản | `published` |

Verify:

~~~http
GET /learning-courses-lab-v1/_count
GET /learning-courses-lab-v1/_doc/tenant-42:course-1001
GET /learning-courses-lab-v1/_stats
~~~

**PASS:** count = 3 (if index started empty), Bulk returned `errors=false`, all three docs have exact mappings and `_source`. Re-running the same `_id` with `index` keeps count at 3 while incrementing `_version` without duplicating IDs. Never rely on implicit overwrites alone in production—use revision versioning as in Section 8.

### 13.6. Step 5 — Search, Filter, and Facets

Run the DSL from Section 7.2. Searching `lap trinh java` within `tenant-42` should match the Java course (via `title.folded`) while **excluding** `tenant-99`'s course.

Negative tenant isolation test:

~~~http
GET /learning-courses-lab-v1/_search
{
  "query": {"bool": {"filter": [
    {"term": {"tenant_id": "tenant-99"}},
    {"term": {"status": "published"}}
  ]}},
  "_source": ["tenant_id", "course_id", "title"],
  "size": 10
}
~~~

Results for `tenant-99` must return only `tenant-99:course-3001`. Note **this only verifies the filter query works**, not overall auth safety if clients can spoof tenant parameters. Backends must enforce tenant identity from verified tokens and RBAC.

Run the `size: 0` `terms` aggregation query to observe `tenant-42`'s two categories (`programming`, `database`) and record actual counts rather than guessing.

### 13.7. Step 6 — Test Analyzers and Strict Mapping

Run `POST /_analyze` from Section 6.3 and record tokens. Test inserting an unmapped field **in lab only**:

~~~http
PUT /learning-courses-lab-v1/_doc/lab-invalid-field
{
  "course_id": "lab-invalid",
  "tenant_id": "tenant-42",
  "title": "Mapping test",
  "description": "Test payload",
  "category": "testing",
  "tags": [],
  "price": 0,
  "rating": 0,
  "enrollment_count": 0,
  "status": "draft",
  "published_at": "2026-11-29T00:00:00Z",
  "instructor": {"id": "test", "name": "Lab"},
  "sessions": [],
  "unknown_flag_from_user": true
}
~~~

**Expect a strict mapping exception** rejecting the document. Never "fix" this by flipping `dynamic: true` reflexively; fix the schema or indexer instead. This is an intentional negative test, not a lab failure.

### 13.8. Step 7 — Nested Query and Partial Update

Run the Section 5.5 `nested` query for `vi + beginner`; the Java course matches while PostgreSQL (`vi + intermediate`) does not. Update rating partially:

~~~http
POST /learning-courses-lab-v1/_update/tenant-42:course-1001?refresh=wait_for
{
  "doc": {"rating": 4.9}
}
~~~

Fetch the doc via `GET` to confirm the updated rating. In production, ratings must flow from **RDS/authoritative events**, never allowing unauthorized direct index updates.

### 13.9. Step 8 — Observe Sizes and Replica Behavior

~~~http
GET /_cat/indices/learning-courses-lab-v1?v&bytes=kb
GET /_cat/shards/learning-courses-lab-v1?v
GET /_cluster/health
~~~

Record table:

| Metric | Actual Measured Value |
| --- | --- |
| Index doc count | ... |
| Primary store size | ... |
| Primary shards | ... |
| Replica shards | ... |
| Assigned/unassigned shards | ... |
| Search latency (3-doc corpus) | ... |
| Analyzer tokens | ... |
| Strict mapping negative test | ... |
| Error rate / HTTP status | ... |

A 3-doc corpus verifies **API correctness only**, never p95/cost at millions of documents. Production sizing requires representative corpora and approved query replays, never unbounded synthetic floods.

### 13.10. Step 9 — Test Aliases and v2 Plan

Create the **read alias** per Section 9 and query:

~~~http
GET /learning-courses-read/_search
{
  "query": {"term": {"tenant_id": "tenant-42"}},
  "_source": ["course_id", "title"]
}
~~~

Draft a `learning-courses-lab-v2` upgrade plan for changing an analyzer. **You don't need a full live v2 cutover** if no backfill exists; document the preconditions or test with a tiny copy. Specify who owns the CDC checkpoint and when v1 may be dropped.

### 13.11. Step 10 — Cleanup

1. Export **non-sensitive** lab results and metrics; confirm no other services depend on lab indexes/aliases.
2. Check `GET /_alias/learning-courses-read` and index listings.
3. Delete **lab-only aliases** and lab indexes once confirmed unshared.
4. Only with explicit permission and confirming the index is purely lab-owned:

~~~http
DELETE /learning-courses-lab-v1
~~~

5. Confirm lab indexes are gone without touching other indexes via wildcards.
6. In Console, release **lab-dedicated pay-as-you-go clusters** if approved; check lingering snapshots/OSS, DTS tasks, logs, PrivateLink/NAT, and billable items.
7. Never delete shared VPCs, vSwitches, RAM roles, or shared Kibana endpoints when cleaning up one lab.

**Never execute `DELETE /_all` or delete production clusters.** On shared clusters, delete only your own scoped aliases and indexes.

## 14. Symptom-Based Troubleshooting

| Symptom | Possible Cause | Check and Remediate |
| --- | --- | --- |
| Cannot access Kibana | Wrong public/private whitelist, v2/v3 endpoint, login | Check control architecture, exact port, source IP, auth |
| ECS/ACK cannot reach ES | VPC/Region/whitelist/SG/route mismatch | Private endpoint, DNS, port, real source IP |
| `401` | Wrong credentials / expired secret | Verify user auth, rotate per policy |
| `403` | X-Pack role lacks index/search privileges | Check roles and index privileges |
| Index `yellow` | Unassigned replica (missing node/zone/disk) | `_cat/shards`, allocation explain; never drop prod replicas |
| Cluster `red` | Lost/unassigned primary shard | Node/disk/snapshots, SRE runbook; avoid blind stale-primary force |
| Disk exceeds flood-stage | Low disk; index switched read-only | Scale disk, purge expired indexes, check watermarks |
| Slow search across many indexes | Too many tiny shards, wide fan-out | `_cat/indices`, shard sizing, consolidate |
| High JVM heap/GC | Mapping explosion, heavy aggs, excessive shards | Field counts, cardinality, heap, query profile |
| `all shards failed` | Mapping/query error or unhealthy shards | Error JSON, index name, shard health |
| `search_phase_execution_exception` | Query/mapping/shard failure | Inspect `shard_failures`, wrong sort/field type |
| `fielddata is disabled on text fields` | Sorting/aggregating directly on `text` | Use `keyword` multi-field; avoid enabling fielddata |
| `strict_dynamic_mapping_exception` | Indexer sent unmapped field to `dynamic: strict` | Validate schema, run mapping migration |
| `match` misses unaccented query | Analyzer mismatch / Unicode handling | `_analyze`, `title.folded`, check index-time tokens |
| `term` on `title` misses | `text` field was tokenized | Use `match` or `title.raw` for exact terms |
| `nested` filter gives false matches | Mapped as `object` instead of `nested` | Inspect `_mapping` and reindex properly |
| Inaccurate facet counts | Aggregating non-keyword or shard `size` bounds | Use `keyword` field, check `sum_other_doc_count`/bounds |
| Deep pagination errors | Exceeds `index.max_result_window` | Use `search_after` + PIT, bound sizes |
| Unstable pages while scrolling | Non-unique sort or live index writes | Add unique `keyword` tie-breaker + PIT |
| Bulk HTTP 200 yet missing docs | `errors=true` inside `items` | Retry failed items only, fix mapping/version |
| Bulk returns `429` | Write/search queues overloaded | Batch/backoff/jitter; scale bottlenecked resource |
| Search misses newly indexed writes | CDC lag / refresh interval / reading old index | Check refresh, pipeline checkpoints, aliases |
| Alias still points to v1 | Incomplete cutover or missing v2 index | `GET /_alias/...`, verify atomic alias swap |
| Old event overwrites new event | Missing revision versioning / ordering | External versioning or guarded writes + reconciliation |
| Unpublished item stays searchable | Lost delete event, missing status filter, stale index | Backend status filter, reconcile tombstones |
| ILM policy throws `unknown API` | AI Engine Edition lacks traditional ILM | Check edition guide; use Data Stream Lifecycle / external scheduler |
| Auto-snapshot won't restore to other cluster | Auto-snapshots scoped to original cluster | Use manual snapshot/restore workflow |
| Storage grows endlessly despite deletes | Merges/tombstones, missing lifecycle | ILM/retention; force-merge read-only indexes only with approval |
| Enabling replicas raises disk/bills | Replicas duplicate all index data | Capacity plan, right-size per SLO |
| Slow `nested` queries | Too many nested docs/complex queries | Reduce nested fields/items, projections, precomputation |
| RDS accurate yet ES differs | DTS lag, mapper bugs, dropped events | Source-of-truth reconciliation and alerts |

**Minimum runbook:** confirm **Region/Instance ID/edition/version** → network/auth → `_cluster/health` and shard allocation → mapping/analyzers → query DSL/profile/slow logs → ingest/CDC lag → aliases/versions → snapshots/restore/billing. Never add nodes or grant admin rights to fix a broken field mapping.

### 14.1. Pre-Production Alerts to Configure

- Cluster `red` or prolonged `yellow` exceeding SLO.
- JVM heap, GC pauses, rejected search/bulk tasks, high disk watermarks.
- Search p95/p99 breaches, sudden zero-result spikes.
- CDC lag, indexer error budgets, or rising DLQs.
- Shard count/size skew, unassigned shards, replica lag/relocations.
- Failed snapshots or stale last-backup timestamps.
- Cost anomalies from unexpected node/storage/replica growth.
- Auth failures or unauthorized whitelist/role/alias/template edits.

## 15. Capstone Scenario: Large-Scale Multi-Tenant Course Search

### 15.1. Context

A training platform on ACK/ECS stores **2 million courses and enrollments** in RDS MySQL, media in OSS, and uses Elasticsearch for search. **Post-indexing primary data** totals ~**90 GiB**, growing 5 GiB/month; search peaks during enrollment seasons with heavy **unaccented Vietnamese** queries. There are **500 tenants**, with the largest tenant holding 35% of documents. DTS/CDC syncs RDS → ES with typical sub-few-second lag that widens under load. Requirements include surviving single data-node failures, backups, and strict tenant isolation.

### 15.2. Design Tasks

1. **Choose edition & version:** compare Standard vs. Kernel/Vector Enhanced, enabling vector only with measured semantic search requirements. Check Regional catalog.
2. **Zone/node topology:** propose multi-data-node, multi-AZ cluster per support matrix; explain why 1-node + 0 replicas fails HA.
3. **Shard plan:** at 90 GiB primary and 30 GiB/shard target, `ceil(90/30) = 3` primaries. With 1 replica, **6 shard copies** take **180 GiB before headroom/overhead**; ensure sufficient nodes and relocation headroom.
4. **Mapping design:** `title` text + folded/raw, `tenant/category/status` keyword, numeric `price`, `date`, `sessions` nested only if needed.
5. **Vietnamese analyzer strategy:** compare `standard` vs. `vi_folded`; keep `C++`/`C#` in keyword/tag fields; measure relevance quantitatively instead of guessing.
6. **Search DSL:** server-enforced tenant filter, `status=published`, full-text ranking, price range, category facets; bound size/complexity.
7. **Pagination:** compare `from/size` vs. `search_after + PIT` for scrolling hundreds of pages.
8. **Data sync:** choose DTS or transactional outbox; define stable `_id`, revisions, retries/DLQ, delete/unpublish propagation, and reconciliation.
9. **Out-of-order test:** revision 101 arrives before 100—ensure revision 101 wins.
10. **Analyzer upgrade:** design v2 index, backfill, CDC high-watermark catch-up, atomic alias swap, and rollback if ranking regresses.
11. **Tenant security:** combine app authorization, exact `tenant_id` filters, X-Pack roles/DLS where supported, and auditing.
12. **SLOs:** p95 search latency (e.g., 150 ms under load), zero-result rate, NDCG@10, p95 freshness lag, bulk error budget.
13. **Operations:** disk watermarks, JVM heap/GC, shard balance, snapshot success, and restore drills.
14. **Costing:** data nodes/replicas, disk, master/Kibana topology, DTS, OSS snapshots, network, logs; compare pay-as-you-go vs. subscription.
15. **ILM:** explain why catalogs must never expire at 30 days while search logs/events use rollover/retention per edition.
16. **DR plan:** snapshot/manual restore or full RDS rebuild if cluster is lost; state search RTO and API behavior during search outages.

### 15.3. Evaluation Criteria Matrix

| Criterion | Passing Evidence |
| --- | --- |
| Architecture | RDS source of truth, rebuildable ES projection |
| Engine edition | Verified version/features/Region; no assumed ILM/vector |
| Mapping | Exact field types, strict/dynamic rules, nested only where warranted |
| Analyzers | Token checks for accented/unaccented text and real query sets |
| Query DSL | Exact tenant filter, relevance, and facets accurate |
| Shard sizing | Primary/replica math, headroom, and load tests |
| HA | Multi-node replica placement on distinct nodes plus backups |
| Ingestion | Stable IDs, revisions, retries/DLQs, reconciliation |
| Schema migration | v2 index + catch-up + checkpointed atomic alias switch |
| Security | Private VPC, whitelists/RBAC, never exposes `elastic` |
| Performance | p95, rejected tasks, heap, shard stats measured |
| Cost | Nodes/storage/replicas/DTS/logs/snapshots accounted for |
| Lab | Mapping, bulk, search, facets, nested, strict error test, and cleanup |

### 15.4. Self-Check Questions

1. How does Elasticsearch differ from RDS and Redis/Tair in data model and purpose?
2. Why shouldn't ES be the sole source of truth for payments?
3. How do index, document, primary shard, and replica shard differ?
4. Can a primary and its replica sit on the same data node for node-failure HA?
5. How many primary shards does a 90 GiB primary index need at a 30 GiB/shard target?
6. When increasing replicas from 0 to 1, how does shard copy storage change?
7. Which query types fit `text` vs. `keyword`?
8. Why does `term` on an analyzed `title` rarely match like `match`?
9. What does `title.folded` solve, and does it perform full Vietnamese word segmentation?
10. When is `nested` required instead of `object`?
11. Why can uncontrolled dynamic mapping bloat cluster state?
12. Why avoid enabling `fielddata` on `text` fields just to sort titles?
13. Does `bool.filter` contribute to relevance scoring?
14. What problems of `from/size` do PIT and `search_after` solve?
15. Why must callers still check `items[].error` when `_bulk` returns HTTP 200?
16. Once RDS commits, does ES search immediately reflect the new document?
17. If an older event arrives after a newer one, how do you prevent overwrites?
18. When a delete event is lost, what catches orphaned search documents?
19. Does an atomic alias switch prevent losing CDC updates between backfill and cutover?
20. Does creating an ILM policy turn on rollover without a write alias or data stream?
21. Why can't AI Engine Edition be assumed to support `_ilm/*`?
22. How do `yellow` and `red` cluster health differ?
23. Can replicas replace snapshots/restores?
24. If public Kibana shows "Enabled" while whitelisted only to loopback, can anyone log in?
25. Does raising shard counts always lower search p95?
26. For many small tenants, what risk does index-per-tenant carry?
27. Why must training docs omit real `elastic` credentials and PII?
28. Which Alibaba Cloud ES charges continue accruing even with minimal search traffic?

**Answer guide:** (1) full-text projection vs. SQL ACID vs. KV cache; (2) NRT/eventual, not ACID; (3) index = doc collection, primary = partition, replica = copy; (4) no; (5) 3; (6) roughly doubles shard bytes before overhead; (7) full-text vs. exact match; (8) `term` skips query analysis; (9) strips diacritics, doesn't segment compound words; (10) matching multiple conditions on the same array item; (11) field explosion; (12) use `keyword` multi-field; (13) no; (14) deep pagination and stable snapshot scrolling; (15) item-level partial failures; (16) no; (17) revisions + guarded writes; (18) RDS reconciliation; (19) no; (20) no; (21) edition-specific APIs; (22) missing replica vs. missing primary; (23) no; (24) no, IP whitelist and auth block access; (25) no, shard overhead; (26) tiny shards/heap bloat; (27) security; (28) compute/data nodes, storage, snapshots/logs/DTS, and network per setup.

## 16. Summary and Reference Documentation

### 16.1. Key Takeaways

**Great search systems start with schema design and data-sync pipelines, not by blindly adding data nodes.** On Alibaba Cloud:

- Keep transactions/relations in RDS; use Elasticsearch for full-text search, structured filters, facets, and relevance.
- Proper mappings (`text`/`keyword`/`nested`/numerics/dates) and Vietnamese-aware analyzers dictate both **correctness and search quality**.
- Shards/replicas drive scale and HA; too many shards add overhead, and replicas never replace snapshots.
- Enforce `bool.filter` on tenant/status; BM25 scores never replace authorization.
- Sync from RDS using **stable IDs, revisions, retries, and delete reconciliation**, accounting for near-real-time lag.
- Use aliases, index templates, and reindexing for schema evolution; apply **ILM only where supported**, and never apply log retention drops to active catalogs.
- Operate securely with private VPCs, X-Pack RBAC, snapshots, JVM/disk/shard monitoring, relevance/p95 tracking, and billing reviews.

**Update note:** The **Create an Alibaba Cloud Elasticsearch cluster** doc page (updated **27/10/2026**) now lists **9.x** versions alongside 8.x/7.x on qualifying editions. Do not treat the 8.17/7.10 examples in Section 3 as the **entire available catalog**. At provisioning time, **Region/Zone, Cluster Type, and Version options in the Console are authoritative**; labs here target ES 8.x for consistency.

### 16.2. Official Alibaba Cloud Documentation

- [Alibaba Cloud Elasticsearch — Create cluster, version, Zone, VPC, billing](https://www.alibabacloud.com/help/en/es/user-guide/create-an-alibaba-cloud-elasticsearch-cluster)
- [Elasticsearch — Features by version and editions](https://www.alibabacloud.com/help/en/es/product-overview/overview-6)
- [Elasticsearch — Evaluate specifications, shard count and storage](https://www.alibabacloud.com/help/en/es/user-guide/evaluate-specifications-and-storage-capacity)
- [Elasticsearch — Access control, IP whitelists, X-Pack RBAC](https://www.alibabacloud.com/help/en/es/security-and-compliance/access-control-methods-for-elasticsearch-clusters)
- [Elasticsearch — Configure Kibana public/private access for v2/v3](https://www.alibabacloud.com/help/en/es/user-guide/configure-kibana-public-network-or-private-network)
- [Elasticsearch — Connect through Java, Python and Go clients](https://www.alibabacloud.com/help/en/es/user-guide/connecting-to-a-cluster-through-a-client)
- [Elasticsearch — DTS sync from RDS MySQL](https://www.alibabacloud.com/help/en/es/use-cases/use-dts-to-dynamically-synchronize-mysql-data-to-an-alibaba-cloud-elasticsearch-cluster)
- [Elasticsearch — Separate hot and cold data with ILM](https://www.alibabacloud.com/help/en/es/user-guide/use-ilm-to-separate-hot-data-and-cold-data)
- [Elasticsearch — Heartbeat ILM/rollover example](https://www.alibabacloud.com/help/en/es/user-guide/use-ilm-to-manage-heartbeat-indexes)
- [Elasticsearch — Automatic snapshots and restoration limitations](https://www.alibabacloud.com/help/en/es/user-guide/create-automatic-snapshots-and-restore-data-from-automatic-snapshots)
- [Elasticsearch — Cluster logs and slow logs](https://www.alibabacloud.com/help/en/es/user-guide/query-logs)
- [Elasticsearch — AI Engine Edition API/support differences](https://www.alibabacloud.com/help/en/es/ai-engine-edition-user-guide)

### 16.3. Elasticsearch Engine References

- [Elastic — Text field and multi-fields](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/text)
- [Elastic — Keyword field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/keyword)
- [Elastic — Nested field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/nested)
- [Elastic — Bool query DSL](https://www.elastic.co/guide/en/elasticsearch/reference/current/query-dsl-bool-query.html)
- [Elastic — Paginate search results using search_after and PIT](https://www.elastic.co/guide/en/elasticsearch/reference/current/paginate-search-results.html)
- [Elastic — Reindex API](https://www.elastic.co/guide/en/elasticsearch/reference/current/docs-reindex.html)
- [Elastic — Index Lifecycle Management overview](https://www.elastic.co/guide/en/elasticsearch/reference/current/index-lifecycle-management.html)
