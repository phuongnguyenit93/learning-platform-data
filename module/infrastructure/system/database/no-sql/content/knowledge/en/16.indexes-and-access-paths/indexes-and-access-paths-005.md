# Inverted Indexes, Text Search, and Update Mechanisms

An application with millions of articles, products, or services needs to answer: "Find **air conditioner repair** services, prioritize the most relevant results, and show only active services belonging to the right user or tenant." If every query had to read every document and scan strings linearly, CPU cost, I/O, and latency would grow proportionally with data volume.

An **inverted index** is an access structure that searches text in the reverse direction of reading documents: instead of starting from a document to ask which words it contains, the index starts from a **term** to locate the documents containing that term.

In NoSQL systems, an inverted index is more than a keyword-matching problem. The system also needs to:

- Analyze text into terms and choose an analyzer for each language.
- Match multiple terms, phrases, prefix terms, and fuzzy results.
- Score relevance and rank the top-k results.
- Combine structured predicates such as `tenantId`, `status`, and price ranges.
- Update the index when documents are inserted, updated, deleted, or change permissions.
- Distinguish between **source write acknowledged** and **search index seeing the new version**.
- Recover when synchronization, index refreshes, or rebuilds fail.

This lesson sits within the **Indexes and Access Paths** topic of **NoSQL Databases**. Examples use MongoDB classic text search, general Apache Lucene–based engine concepts, and search projection architectures. Specific APIs, analyzers, transactions, and refresh behaviors depend on product, version, and deployment.

## 1. Why Is a Separate Access Path Needed for Text?

Suppose there are three documents:

| Document | Content |
|---|---|
| D1 | "energy-saving air conditioner" |
| D2 | "home air conditioner repair" |
| D3 | "electric fan repair" |

A conventional document-reading path:

~~~text
find D1 -> read text -> match
find D2 -> read text -> match
find D3 -> read text -> match
~~~

Every new query may have to inspect the entire dataset again. Once an inverted index is built, we have a logical mapping:

~~~text
"air"         -> [D1, D2]
"conditioner" -> [D1, D2]
"repair"      -> [D2, D3]
"electric"    -> [D3]
"fan"         -> [D3]
"energy"      -> [D1]
"saving"      -> [D1]
"home"        -> [D2]
~~~

Find documents containing both `air` and `conditioner`:

\[
P(\text{air}) \cap P(\text{conditioner}) = \{D1, D2\}
\]

Find documents containing `repair` but not `conditioner`:

\[
P(\text{repair}) \setminus P(\text{conditioner}) = \{D3\}
\]

Posting lists let the engine start from candidate documents rather than reading every source document. However, an overly common term still has a very long posting list; performance also depends on term combination, ranking, and filters.

## 2. What Components Make Up an Inverted Index?

An inverted index can contain:

| Component | Role |
|---|---|
| **Term dictionary** | Look up the list of indexed terms |
| **Posting list** | For each term, identify the documents containing it |
| **Internal document ID** | Record identifier inside the index; may differ from business ID |
| **Term frequency** | How many times a term appears in a document/field |
| **Position** | Token position for phrase/proximity queries |
| **Offset** | Character/byte offsets for certain highlighting mechanisms |
| **Field metadata** | Whether the term came from title, description, or another field |
| **Document statistics** | Document length, corpus statistics used for ranking |
| **Stored fields / source reference** | Retrieve display data or link back to the source document |

Not every index stores all of this metadata. An index containing only terms and document IDs can check "does this term appear," but lacks the information needed for phrase queries requiring exact word order and adjacency.

### Positional Postings

For D2 `"home air conditioner repair"`:

~~~text
position: 0     1    2            3
token:    home  air  conditioner  repair
~~~

A positional posting can be visualized as:

~~~text
"repair"      -> (D2, position 3), (D3, position 2)
"air"         -> (D1, position 1), (D2, position 1)
"conditioner" -> (D1, position 2), (D2, position 2)
~~~

The phrase `"air conditioner"` must verify that the two terms appear at adjacent positions in the exact order, rather than merely co-occurring anywhere in the document.

This example simplifies tokenization to whitespace splitting. Real languages such as Vietnamese contain many multi-syllable words; specialized analyzers can produce different token sets.

## 3. Comparing Inverted Indexes and B-Tree Indexes

| Criterion | Ordered/B-tree index | Inverted index |
|---|---|---|
| Lookup key | Field values, composite keys | Terms/tokens |
| Typical queries | Equality, range, sort | Full-text, phrase, relevance |
| Example | Price from 200,000 to 500,000 | Description mentioning air conditioner repair |
| Stored mapping | Ordered keys → records | Term → posting list |
| Prefix queries | Possible under string/collation conditions | Possible via term dictionary prefix |
| Linguistic analysis | Not a core capability | Analyzer/tokenization is foundational |
| Relevance ranking | Not the primary goal | Can use TF-IDF/BM25 |
| Document mutation | Updates index entries | Updates/reindexes terms and postings |

A query like:

~~~javascript
db.services.find({
  title: /^Air/
});
~~~

can match a prefix of the **entire field** under certain index conditions, but does not understand semantics inside a description. Nor does full-text search replace a unique index for SKU codes or a date-range index.

The two index types should be chosen based on **access patterns**, not because one seems more modern than the other.

## 4. Analyzer: Turning Raw Text Into Terms

Text typically flows through a pipeline:

~~~mermaid
flowchart LR
    A["Raw text"] --> B["Character normalization"]
    B --> C["Tokenizer"]
    C --> D["Token filters"]
    D --> E["Terms + positions"]
    E --> F["Inverted index"]
~~~

Stages can include:

1. **Character normalization:** standardizing Unicode forms, letter casing, diacritics, and characters per rules.
2. **Tokenization:** splitting text into searchable tokens.
3. **Stop words:** optionally dropping very frequent words that carry little signal.
4. **Stemming/lemmatization:** reducing word variants toward a root form when supported by language and analyzer.
5. **Synonyms:** expanding synonyms at index time or query time.
6. **N-grams/edge n-grams:** generating terms for specific autocomplete patterns.
7. **Positions/offsets:** storing metadata when phrase, proximity, or highlighting is needed.

A pipeline might transform text as:

~~~text
Input:  "Energy-Saving Air Conditioner"
Output: ["energy", "saving", "air", "conditioner"]
~~~

That is only a hypothetical analyzer. **The analyzer configuration decides the exact terms indexed**, not a developer's intuition from reading the source string.

## 5. Vietnamese Analyzers: Diacritics and Word Segmentation

Vietnamese features multi-syllable compound words:

~~~text
"máy lạnh"
"điều hòa không khí"
"bảo trì định kỳ"
"cơ sở dữ liệu"
~~~

Whitespace splitting treats each syllable as a separate token even when the domain wants to recognize a single compound word/phrase. Therefore, evaluate:

- Word segmentation and domain dictionaries.
- Diacritic vs. diacritic-stripped search: `"may lanh"` vs `"máy lạnh"`.
- Case folding and Unicode normalization.
- Equipment codes: `"R32"`, `"AC-101"`, `"12000BTU"`.
- Brand names and model numbers.
- Synonyms: `"máy lạnh"` and `"điều hòa"` in the HVAC/cooling domain.
- Typos, transposed characters, and extra whitespace.

**Stripping diacritics is not always harmless.** It helps users typing without accents, but can also collapse distinct words into identical tokens. Consider multi-field analyzers: one field preserving diacritics for precision, one normalized field for recall; always measure on real data.

Do not assume a default MongoDB text index ships with a Vietnamese tokenizer matching dedicated NLP tools.

## 6. Index-Time and Query-Time Analyzers Must Be Compatible

If text is indexed into:

~~~text
["máy_lạnh", "bảo_trì"]
~~~

while queries are analyzed into:

~~~text
["máy", "lạnh", "bảo", "trì"]
~~~

the terms may fail to match unless the engine maps them compatibly. A search contract should specify:

- Index-time analyzer per field.
- Query-time analyzer per field.
- Stop words, stemming, and synonym policies.
- Version of the analyzer or index definition.
- Rebuild process when changing tokenizers.
- A test query suite to measure relevance shifts.

Changing an analyzer can alter search results even when **source documents remain unchanged**.

## 7. Term Queries, Boolean Queries, and Phrase Queries

Using the postings from Section 1:

~~~text
P("repair")      = {D2, D3}
P("conditioner") = {D1, D2}
~~~

We get:

~~~text
repair AND conditioner -> {D2}
repair OR conditioner  -> {D1, D2, D3}
repair NOT conditioner -> {D3}
~~~

This is Boolean logic, not an exact specification of how every engine parses a natural-language query string.

Specialized query types:

| Type | Question | Required index data |
|---|---|---|
| Term | Does token `t` appear? | Term dictionary + postings |
| AND | Are all terms present? | Posting intersection |
| OR | Is at least one term present? | Posting union |
| NOT | Exclude term or condition | Boolean filtering |
| Phrase | Tokens appear adjacently in exact order? | Positions |
| Proximity | Terms within at most `n` positions? | Positions |
| Prefix term | Token starts with prefix? | Term dictionary / term expansion |
| Fuzzy | Token within edit distance? | Supporting index/search algorithm |
| Fielded | Term in title vs body? | Field-specific index |
| Ranked top-k | Which documents are most relevant? | Term/document statistics |

**Phrase search differs from AND.** A document `"the air machine needs repair because the conditioner broke"` contains both `air` and `conditioner`, yet does not contain the contiguous phrase `"air conditioner"`.

## 8. Token Prefix Search vs Whole-Field Prefix Search

Three distinct needs:

1. Find `productCode` starting with `KB-`.
2. Find words in `title` starting with `"ai"`.
3. Find `description` containing `"air"` at any position.

They have different semantics and index requirements.

A suitable B-tree index handles item 1. Item 2 may need a term dictionary prefix lookup or edge n-grams depending on search engine configuration. Item 3 is substring/lexical search, not a field prefix.

An unanchored regex can scan many candidates; never treat it as a drop-in substitute for a tokenizer-backed inverted index.

## 9. Common Terms vs Rare Terms

Suppose across 1 million documents:

~~~text
"service" appears in 900,000 documents
"R32"     appears in 2,000 documents
"Q9XZ"    does not appear
~~~

The posting list for `"service"` is vastly longer. A query `"service AND R32"` can leverage the selective term `R32` to shrink candidates. Actual execution mechanics depend on the search engine's query planner and algorithms.

Important concepts:

- **Document frequency (df):** number of documents containing the term.
- **Term frequency (tf):** how often the term appears in a document/field.
- **Posting length:** number of entries to examine.
- **Selectivity:** fraction of data remaining after predicates.
- **Top-k pruning:** skipping candidates that cannot beat the current top-k threshold under supporting algorithms.

Inverted indexes enable structured lookup, yet overly common terms and complex queries can still consume substantial CPU and memory.

## 10. Relevance Ranking

A query for `"air conditioner repair"` usually wants the closest matching service first. Ranking signals can include:

- Whether terms match in `title` versus `description`.
- How often a term appears.
- Whether the term is rare across the corpus.
- Length of the document/field.
- Whether terms appear close together in order.
- Exact phrase matches versus isolated term matches.
- Boosts by category or business rules.
- Additional signals: freshness, rating, distance.

**BM25** is a widely used family of lexical ranking models. An illustrative formula:

\[
\operatorname{score}(D,Q)=
\sum_{t\in Q}\operatorname{IDF}(t)\,
\frac{f(t,D)(k_1+1)}
{f(t,D)+k_1\left(1-b+b\frac{|D|}{\operatorname{avgdl}}\right)}
\]

Where:

- `f(t, D)` is the term frequency in document `D`.
- `IDF(t)` captures term rarity across the corpus.
- `|D|` and `avgdl` handle document length normalization.
- `k1` and `b` are tuning parameters of the model.

Intuition: rare terms contribute stronger signal, repeated terms boost score with diminishing returns rather than scaling linearly forever, and longer documents are not rewarded automatically.

**A BM25 score is not a probability that the user will like the result**, nor a standardized percentage. Test relevance using meaningful domain queries and judged labels.

## 11. Field Boosting and Business Ranking

Suppose one service has `"air conditioner"` in its title, while another mentions the words only once inside a sprawling description. Search can prioritize titles using field weights.

A ranking contract might look like:

~~~text
title match       : high weight
category match    : supplementary signal
description match : lower weight than title
quality/rating    : business signal
distance          : geographic signal
availability      : mandatory filter
tenant/ACL        : mandatory filter
~~~

Distinguish **filters** from **boosts**:

- Filters decide whether a document is permitted to appear at all.
- Boosts decide the ordering among permitted documents.

Never use a "low score" as a substitute for excluding documents belonging to another tenant or banned services.

## 12. MongoDB Classic Text Index: Creation and Querying

Example `services` collection:

~~~javascript
db.services.insertMany([
  {
    _id: "svc-101",
    tenantId: "tenant-a",
    title: "Home air conditioner repair",
    description: "Inspect and maintain air conditioners",
    status: "ACTIVE"
  },
  {
    _id: "svc-102",
    tenantId: "tenant-a",
    title: "Electric fan cleaning",
    description: "Fan maintenance service",
    status: "ACTIVE"
  },
  {
    _id: "svc-103",
    tenantId: "tenant-b",
    title: "Air conditioner repair",
    description: "Cooling equipment repair service",
    status: "ACTIVE"
  }
]);
~~~

Create a compound text index:

~~~javascript
db.services.createIndex(
  {
    tenantId: 1,
    title: "text",
    description: "text"
  },
  {
    name: "idx_services_tenant_text",
    default_language: "none",
    weights: {
      title: 8,
      description: 2
    }
  }
);
~~~

Meaning:

- `tenantId` is an equality prefix field preceding the text keys.
- `title` and `description` are indexed for `$text`.
- `weights` adjusts relative priority across fields.
- `default_language: "none"` illustrates disabling language-specific stemming/stop-word rules; it is **not** a specialized Vietnamese word-segmentation setup.
- In a compound text index with non-text prefix fields, queries using `$text` must supply equality predicates on those prefix fields per MongoDB requirements.

MongoDB's classic text index has limitations around language support, index definitions, querying, and index-count limits; do not treat this example as covering every autocomplete, fuzzy, or custom search ranking requirement.

## 13. MongoDB `$text` and `textScore`

~~~javascript
db.services.find(
  {
    tenantId: "tenant-a",
    status: "ACTIVE",
    $text: {
      $search: "air conditioner"
    }
  },
  {
    title: 1,
    description: 1,
    score: { $meta: "textScore" }
  }
).sort({
  score: { $meta: "textScore" }
});
~~~

The query:

1. Scopes to the permitted tenant.
2. Filters by status.
3. Uses the text index to match query terms.
4. Projects `textScore`.
5. Sorts by score.

Do not assume a multi-word string `"air conditioner"` automatically requires an exact phrase match in every text query. Engines differ in multi-term, phrase, and synonym semantics.

### Phrases in MongoDB Classic Text Queries

~~~javascript
db.services.find({
  tenantId: "tenant-a",
  $text: {
    $search: "\"air conditioner\""
  }
});
~~~

Escaped quotes inside `$search` specify a phrase search under MongoDB text query and active analyzer semantics.

### A Text Index Is Not a Unique Index

A text index does not enforce uniqueness of product names, SKUs, or service codes. If `(tenantId, skuKey)` must be unique, enforce it with an appropriate separate constraint.

## 14. Classic `$text` vs Search / Atlas `$search`

Within the MongoDB ecosystem, distinguish:

| Aspect | MongoDB classic `$text` | Dedicated search index / `$search` |
|---|---|---|
| Mechanism | Built-in DB text index | Dedicated search engine/index |
| Analyzers | Classic text index capabilities | Supports richer mappings and analyzers |
| Querying | `$text` | Search DSL or `$search` pipeline stage |
| Ranking | MongoDB text score | Can use BM25, boosts, and custom signals |
| Search visibility | Follows DB index/read semantics | Can be near-real-time or eventual |
| Updates | Managed within DB index maintenance | May use a separate pipeline/refresh cycle |
| Advanced features | Constrained by classic text API | May offer autocomplete, fuzzy, highlights per product |

Two features in the same ecosystem do not share **the same API or all consistency guarantees**. Check the documentation and version of the specific search feature chosen.

An external system like Elasticsearch or OpenSearch has its own data store, synchronization pipeline, and operational lifecycle. Never extrapolate guarantees blindly from one system to another.

## 15. Execution Flow of a Full-Text Query

~~~mermaid
flowchart TD
    A["User enters query"] --> B["Validate input and permissions"]
    B --> C["Query analyzer"]
    C --> D["Term dictionary"]
    D --> E["Posting list retrieval"]
    E --> F["Boolean/phrase/filter"]
    F --> G["Scoring and top-k"]
    G --> H["Fetch/hydrate documents"]
    H --> I["Re-check live status/permissions when needed"]
    I --> J["Return results"]
~~~

This is a logical flow. An engine may push filters early, merge postings across shards, and compute scores during retrieval rather than executing each box strictly sequentially.

### Tenant Filters Must Be Applied at Retrieval Time

Suppose a search index holds 1 million services across many tenants, and `tenant-a` owns only 2,000. If search retrieves the **global top 10** and the app filters by tenant afterward, only 0–1 results might survive even when `tenant-a` has dozens of great matches.

Apply tenant and authorization filters inside the query engine using supported semantics rather than patching global top-k results via post-filtering. Beyond correctness, this is mandatory to prevent data leaks.

When executing a transactional action like booking a service, re-check the authoritative source because the search index can lag.

## 16. Index Update Mechanism on Document Insertion

When a new document is written:

~~~javascript
{
  _id: "svc-104",
  tenantId: "tenant-a",
  title: "Air conditioner maintenance",
  description: "Inspect cooling system",
  status: "ACTIVE"
}
~~~

Logically, the indexing subsystem must:

1. Identify indexed fields.
2. Run the analyzer.
3. Generate terms, positions, and metadata.
4. Write or append corresponding postings.
5. When appropriate, make the new index version **visible to searchers**.

~~~mermaid
flowchart LR
    A["Write document"] --> B["Analyze fields"]
    B --> C["Terms + positions"]
    C --> D["Index postings"]
    D --> E["Refresh / make searchable"]
    E --> F["Queries see document"]
~~~

That final step **does not occur at the same moment** across all architectures:

- A DB's built-in classic text index is generally maintained within the engine's write/index path.
- An external search projection may wait on CDC/events and indexing workers.
- A near-real-time search engine may require a refresh before searchers see new data.

Never equate `source write acknowledged` with `search-visible` when using asynchronous indexing.

## 17. On Document Updates, Old Postings Must Be Handled

Example:

~~~text
Before:
  svc-101: "air conditioner repair"

After:
  svc-101: "washing machine repair"
~~~

Logically, the updated search index must stop matching this document for `conditioner` once the field changes and no longer contains that term.

~~~text
Before:
  "conditioner" -> [svc-101]
  "washing"     -> []

After:
  "conditioner" -> []
  "washing"     -> [svc-101]
~~~

Physical mechanisms vary:

- Embedded DB indexes update internal index structures on document writes.
- Search engines built on **immutable segments** like Lucene typically implement logical updates by marking the old version deleted and indexing the new version.
- Event-driven projections may upsert the entire search document guarded by `sourceVersion`.

Do not assume every engine mutates posting lists in place or that updating one field touches only one posting list. Indexing cost depends on storage structures and implementation.

## 18. Deleting or Hiding Documents

Different lifecycle states:

- Hard delete of the source record.
- Soft delete via `deletedAt`.
- Transition `ACTIVE → INACTIVE`.
- Ownership/tenant transfer.
- Permission revocation.
- Hidden due to moderation.

For search, decide:

1. Must results disappear immediately per business rules?
2. How does the index receive delete/hide signals?
3. Is a brief staleness window acceptable?
4. If an older update event arrives after a delete, could it resurrect the document?
5. Until physical segment compaction/deletion completes, could deleted data remain in backups or caches?

**Hiding from queries is not equivalent to physical erasure from every copy.** For sensitive data, maintain explicit policies across indexes, caches, logs, retention, and backups.

### The Write Path Still Checks the Authoritative Source

Even if search returns an `ACTIVE` service from a lagging index, the Booking service must verify current status before confirming a booking. Search serves **discovery**; transactional invariants must be enforced at the authoritative source via suitable transactions or conditional writes.

## 19. Immutable Segments in Lucene-Based Engines

Many Lucene-based search engines organize data into **segments**. Once written, a segment's postings are typically not mutated arbitrarily in place like an in-memory object.

~~~text
Indexing buffer
   |
   v
Segment A: term dictionary, postings
Segment B: term dictionary, postings
Segment C: term dictionary, postings
   |
   v
Background merge/compaction
   |
   v
Larger segment with merged data
~~~

When a document is updated, the engine can mark the old document deleted in its segment metadata and index a fresh copy. Segment merging purges deleted data, consolidates postings, and reduces segment counts per engine policies.

Consequences:

- Updates can incur **write amplification**.
- Logical deletes do not necessarily reclaim disk space immediately.
- Merging consumes CPU, RAM, and I/O.
- Heavy update bursts can produce many segments and raise search cost.
- Monitor indexing rate, merge backlog, and segment counts.

This describes the general mechanism, not a commitment to how every managed service implements internals.

## 20. Refresh, Commit, Durability, and Replication Are Distinct

Easily confused concepts:

| Concept | Question |
|---|---|
| Write acknowledged | Under which configuration did the system acknowledge the write? |
| Index accepted | Has the indexing request been accepted? |
| Refresh | Can searchers see the new index version? |
| Durable commit/flush | What durability guarantees exist on disk/log? |
| Replica acknowledgment | How many replicas acknowledged? |
| Merge | Have segments been merged/optimized? |
| Source DB commit | Has the source document change committed? |

In near-real-time engines, **refresh governs search visibility** and differs from flushing data durably to disk/logs. A document may be accepted for indexing yet remain invisible in search results until a searcher refresh occurs.

Never claim "refreshed" means all replicas are durable, or "committed" means all external search indexes have finished indexing.

## 21. Timeline of an Asynchronous Update

~~~text
t0  API receives request to create Service
t1  Source DB commits Service version 12
t2  CDC/outbox detects the change
t3  Consumer receives event
t4  Indexer analyzes and writes to index
t5  Searcher refreshes new version
t6  Queries begin seeing Service version 12
~~~

The span from `t1` to `t6` is the latency from source commit to search visibility. In practice:

- Pipelines may pass through multiple queues or replicas.
- Individual workers may retry.
- Refreshes run on their own schedule.
- Events can stall or move to dead-letter queues.
- A new index may currently be backfilling.

Define an SLO for search visibility lag if users need to search immediately after creating data. Never promise "instant searchability after saving" unless the architecture provides that guarantee.

## 22. Classic MongoDB Text Index vs External Search Projection

**MongoDB's classic text index** is maintained inside MongoDB's indexing subsystem when documents mutate. It does not require an external search service waiting on messages.

With a **separate search projection**:

~~~text
MongoDB source
    -> CDC/event
    -> Search indexing worker
    -> Search index
    -> Search API
~~~

the index usually has an independent update lifecycle. It can lag, requires checkpoints, may need rebuilds, and must handle failed events.

Also distinguish search/index behavior from **reading from a MongoDB replica**: a read hitting a secondary replica can observe different freshness depending on read preference and consistency settings. Source write atomicity and freshness on another read path are distinct concerns.

## 23. Source of Truth and Search Projection

Suppose the Product/Catalog service stores:

~~~javascript
{
  _id: "svc-101",
  tenantId: "tenant-a",
  providerId: "pro-17",
  title: "Home air conditioner repair",
  description: "Air conditioner maintenance",
  status: "ACTIVE",
  version: NumberLong("12")
}
~~~

A search projection:

~~~json
{
  "serviceId": "svc-101",
  "tenantId": "tenant-a",
  "title": "Home air conditioner repair",
  "description": "Air conditioner maintenance",
  "status": "ACTIVE",
  "sourceVersion": 12
}
~~~

Design decisions:

- The source `Service` is authoritative for current status, title, and description.
- The search index is a rebuildable **read model**.
- `serviceId` preserves stable identity.
- `tenantId` must be enforced in authorization predicates on every applicable query.
- `sourceVersion` prevents stale overwrites and measures drift.
- If a service is suspended, transactional paths must re-verify the source even while the index lags.

This model fits well when specialized search features are needed, at the cost of synchronization and operational overhead.

## 24. Dual-Write Has Failure Gaps

Code structured like:

~~~text
1. Update source document
2. Call Search API to update index
~~~

suffers from:

- Process crashes after step 1 → new source, stale index.
- Search API timeout → unclear whether index update succeeded.
- Retries resend → may replay updates out of order.
- Concurrent updates to the same document → index may apply the older version after the newer one.

Swapping the two steps does not make them atomic: Search could ingest data that never committed in the source.

**Two API calls inside the same function do not form a distributed transaction.** Use proper synchronization and error-handling mechanisms.

## 25. CDC and Transactional Outbox

Two common approaches:

**CDC:** read committed changes from the source's log or change stream and forward them to the indexer, with checkpoints and replay support.

**Transactional outbox:** write the business change and an outbox event within the same DB-supported transaction/atomic unit, then have a publisher deliver the event to search consumers.

Logical example:

~~~text
BEGIN TRANSACTION
  update Service(svc-101, version=13)
  insert OutboxEvent(
    eventId=evt-201,
    serviceId=svc-101,
    sourceVersion=13,
    type=ServiceUpdated
  )
COMMIT

Publisher -> Message broker -> Search indexer
~~~

An outbox avoids losing publish signals if a process dies between DB commit and broker send **when written within the proper transaction scope**. However, publishers can still deliver duplicate events. Consumers must be idempotent and indexers resilient to out-of-order delivery.

**An outbox does not automatically provide end-to-end exactly-once semantics**, make search visibility instantaneous, or replace monitoring and reconciliation.

## 26. Idempotent Indexers and Versioning

Suppose the index holds version 13. An event for version 12 arrives later due to a retry.

If the indexer overwrites blindly in arrival order, search reverts to stale data. Conceptual guard rule:

~~~text
if incomingVersion < indexedVersion:
    ignore stale update

if incomingVersion == indexedVersion:
    treat as duplicate or verify compatible payload

if incomingVersion > indexedVersion:
    apply using conditional write/version guard
~~~

**Reading the version and then writing in two separate steps is vulnerable to races** when multiple consumers run concurrently. Use conditional/versioned writes or serialize processing per key.

### Why Not Rely Only on Timestamps?

Events can suffer clock skew across hosts, identical timestamps, backdated edits, or hours-late retries. A monotonically increasing `sourceVersion` per entity expresses state ordering much more reliably when the source assigns versions properly.

## 27. Versioned Deletes and Tombstones

Suppose:

~~~text
v18: ServiceUpdated(status=ACTIVE)
v19: ServiceDeleted
~~~

The indexer applies v19 to delete the service. Later, delayed event v18 arrives; if the indexer upserts unconditionally, the service **resurrects**.

One solution is retaining a tombstone/version guard:

~~~text
serviceId = svc-101
sourceVersion = 19
deleted = true
~~~

When v18 arrives, the indexer ignores it.

If the index hard-deletes the record completely, another mechanism (engine external versioning, a registry, or state checkpointing) must block old events from recreating it. Tombstone retention must exceed the window during which stale events can be replayed.

**Logical deletion and physical segment removal do not occur at the same time**, just as hiding a search hit does not erase backups, caches, or logs.

## 28. Rebuilding Indexes: Backfill + Catch-Up

Changing analyzers, adding fields, or recovering a corrupted index may require a rebuild.

A plan:

1. Create the **new index** configuration with the chosen analyzer, mapping, and version.
2. Establish a deterministic source snapshot/checkpoint.
3. Backfill source documents into the new index.
4. Ingest changes occurring during backfill via CDC/events.
5. Apply remaining events while enforcing `sourceVersion` and delete guards.
6. Reconcile counts, IDs, and versions against the source.
7. Test search relevance and latency.
8. Once the new index catches up to criteria, cut over traffic.
9. Retain rollback capability for an appropriate window.
10. Decommission the old index once stability is confirmed.

~~~mermaid
flowchart LR
    A["Source DB"] --> B["Backfill snapshot"]
    A --> C["CDC changes"]
    B --> D["New index"]
    C --> D
    D --> E["Catch-up and reconciliation"]
    E --> F["Cutover"]
~~~

**Copying the source once and switching queries is not enough** while data keeps changing. Prevent gaps between snapshot and event stream, and ensure post-snapshot events are not dropped.

## 29. Changing Synonyms and Analyzers

Suppose `"cooling unit"` should match services tagged with `"air conditioner"`.

Two strategies:

- **Index-time synonym expansion:** emits extra terms during indexing; updating the dictionary may require reindexing existing documents.
- **Query-time synonym expansion:** expands queries at search time; policy updates are often easier in some systems, though ranking and phrase semantics can grow trickier.

Dynamic synonym reloading, versioning, and support depend on the engine. Never assume editing a synonym file immediately updates every existing document.

Synonyms require contextual testing: a synonym valid in HVAC repair may cause false positives in another domain.

## 30. Index Size and Write Amplification

An inverted index consumes resources for:

- Term dictionary.
- Posting lists.
- Positions, offsets, and term vectors if enabled.
- Field-specific metadata.
- Stored fields.
- Multiple analyzers and n-grams.
- Replicas.
- Segments awaiting merge/compaction.
- Document versions not yet physically reclaimed.

Conceptual model:

\[
\text{Index bytes}
\approx
\text{dictionary}
+
\text{postings}
+
\text{positions/offsets}
+
\text{metadata}
\]

This is not a precise prediction formula; compression and internal structures vary by engine.

Every description update triggers fresh indexing work. Indexing every field, generating dense n-grams, and storing multiple representations drives up write amplification, disk consumption, and merge load.

**Index only the fields genuinely required by queries.** Avoid indexing sensitive private details that must never be searchable.

## 31. Filtering, Ranking, and Top-k

A search request:

~~~text
query: "air conditioner repair"
tenantId: tenant-a
status: ACTIVE
categoryId: home-maintenance
sort: relevance DESC
limit: 20
~~~

Verify:

1. Where are mandatory filters like tenant and permissions applied?
2. Does the search index carry the latest `status`?
3. What terms does the query analyzer produce?
4. How does ranking weigh title, body, and boosts?
5. If multiple documents tie in score, what breaks ties?
6. Must live documents be hydrated before returning?
7. If the user clicks book, which authoritative source does the write path check?

Never take the corpus-wide top 20 and filter by tenant afterward, as valid matches can be lost. For security, an index copy that may lag must be paired with live permission checks as required by the domain.

## 32. Pagination When Sorting by Score

Two documents can share the same relevance score. Scores can also shift as documents are added or segments refresh. Sorting solely by `score DESC` with offset pagination can cause drifting results.

Consider:

- Adding a stable ID tie-breaker to the sort.
- Using cursor/`search_after` mechanisms per engine API.
- Point-in-time snapshots if supported and needed by the business.
- Binding cursors to the query, filters, and index version.
- Never letting clients tamper with cursors to bypass tenant/filter restrictions.

There is no single MongoDB `skip`-style formula that works identically across all search engines. Deep offset pagination usually evaluates many candidates and becomes costly.

## 33. Search Results Are Not Authoritative Transaction Verification

Suppose:

~~~text
Search projection:
  serviceId=svc-101
  status=ACTIVE
  price=350000
  indexedAt=09:00

Source DB:
  status=INACTIVE
  price=400000
  updatedAt=09:01
~~~

Search may still return the service as `ACTIVE` because the index has not caught up. If a user submits a booking, the write service must verify current status, price, and invariants against the authoritative source using an appropriate transaction or conditional write.

A clean separation:

- Search serves discovery.
- Source documents govern live state.
- The booking service enforces transaction rules.
- The UI can note that final pricing/availability is confirmed at checkout.

This permits eventual search visibility without compromising transactional correctness.

## 34. Monitoring Search Quality and Indexing Health

| Area | Suggested metrics |
|---|---|
| Query | QPS, p50/p95/p99 latency, timeouts |
| Candidate retrieval | Posting/candidate counts, cache hits, scanned terms |
| Relevance | Precision@k, Recall@k, MRR, nDCG |
| UX | Zero-result rate, query reformulation, click-through |
| Indexing | Documents/s, failed updates, retry counts |
| Synchronization | CDC lag, queue depth, last applied `sourceVersion` |
| Storage | Index bytes, segment counts, deletion ratio |
| Resources | CPU, memory, disk I/O, merge time |
| Drift | Missing IDs, extra IDs, mismatched versions |
| Security | Cross-tenant/unauthorized query leaks — must be 0 |

Not every engine exposes all metrics natively. Application telemetry and reconciliation jobs may be needed.

### Search Visibility Lag

If measurable:

~~~text
source commit time -> moment indexed version becomes searchable
~~~

this is the delay users experience between creating/updating data and finding it in search. Be cautious with unsynchronized clocks across servers; version/checkpoint tracking or end-to-end synthetic probes are often more reliable than subtracting timestamps from different hosts.

## 35. Measuring Relevance With a Vietnamese Query Set

Example evaluation query set:

| Query | Expectation | Edge case |
|---|---|---|
| "sửa máy lạnh" | Air conditioner repair services | Retailers merely selling AC units rank lower |
| "dieu hoa" | Air conditioning results if accent-insensitive is supported | False positives caused by stripping diacritics |
| "R32" | Descriptions referencing R32 refrigerant/models | Tokenizer must not drop alphanumeric codes |
| "bảo trì tại nhà" | On-site home maintenance services | Phrase/synonym effects |
| "sửa máy giặt" | Washing machines, not air conditioners | Distinguishing terms and context |
| "AC-101" | Specific unit model code | Hyphens and tokenization |

Evaluation metrics:

- **Precision@k:** share of top-k results judged relevant.
- **Recall@k:** share of relevant ground-truth items retrieved.
- **MRR:** reciprocal rank of the first relevant result.
- **nDCG@k:** ranking quality weighted by graded relevance.
- **Latency:** results must return fast enough.
- **Freshness:** updated content must become searchable within acceptable limits.

Optimizing latency while ignoring relevance produces a search engine that is very fast yet unhelpful.

## 36. Design Mistakes to Avoid

**"An inverted index is just a renamed B-tree."** Inverted indexes map terms to posting lists for full-text matching and relevance ranking.

**"Having a text index means it automatically understands Vietnamese and synonyms."** Analyzers and quality evaluation are required.

**"Documents with the same matching words get the same score."** Scores depend on term frequency, rarity, field length, and boosts.

**"A phrase is just AND between words."** Phrases require positional/order metadata per engine semantics.

**"MongoDB `$text` and `$search` are the exact same feature."** They have distinct index/query APIs and mechanisms.

**"Once the source commits, an external search index sees it immediately."** Pipelines and refreshes introduce visibility lag.

**"Refresh equals durable commit."** Search visibility and durability are two separate guarantees.

**"Every update edits postings in place."** Engines built on immutable segments use delete + reindex and background merges.

**"Once deleted, a document can never reappear."** Delayed stale events can resurrect documents without version guards.

**"Writing source and calling search in the same function is atomic."** Processes can crash between the two steps.

**"Events always arrive exactly once and in order."** Idempotency, versioning, and retry/replay handling are mandatory.

**"Taking global top-k and filtering by tenant in the app is enough."** Valid results can be dropped and authorization is put at risk.

**"If search returns ACTIVE, booking/selling can proceed blindly."** Always re-verify the authoritative source.

**"Adding more indexes is always better."** Indexes carry storage, write, merge, and rebuild costs.

## 37. Practice Exercises

### Exercise A — Building a Posting List

Given:

~~~text
D1: "cà phê sữa"
D2: "cà phê đen"
D3: "trà sữa"
D4: "cà phê rang"
~~~

Assume whitespace tokenization with no extra normalization. Construct the posting lists.

**Hint:**

~~~text
cà   -> [D1, D2, D4]
phê  -> [D1, D2, D4]
sữa  -> [D1, D3]
trà  -> [D3]
đen  -> [D2]
rang -> [D4]
~~~

`cà AND sữa` returns D1. This is a structural illustration, not a claim that a production Vietnamese tokenizer should split syllables this way.

### Exercise B — Phrase vs AND

~~~text
D1: "air conditioner being repaired"
D2: "air system needs repair because conditioner failed"
~~~

Both documents contain `air` and `conditioner`, yet only D1 contains the contiguous phrase `"air conditioner"`. What metadata is needed to distinguish them?

**Solution approach:** term positions or an equivalent structure supporting phrase matching.

### Exercise C — Ranking

D1 contains the query term in its title; D2 contains it in a long description. Why do their rankings differ?

**Solution approach:** field weights, term frequency (`tf`), inverse document frequency (`IDF`), field length normalization, and scoring configuration.

### Exercise D — Updating Terms

D7 changes from `"air conditioner repair"` to `"washing machine repair"`. How must the logical index change?

**Solution approach:** the updated index must stop returning D7 for `conditioner` based on old text. Old postings must be invalidated/removed and new terms indexed per engine mechanics.

### Exercise E — Out-of-Order Events

An indexer receives Service v20 followed by v19. If applied unconditionally, what state does the system end up in?

**Solution approach:** it regresses to v19. Conditional writes guarded by `sourceVersion` or safe per-key ordering are needed.

### Exercise F — Delete Arriving Before an Older Update

A service is deleted at version 30; an update event for version 29 arrives late. Is deleting the search record alone sufficient?

**Solution approach:** a tombstone/version guard may be needed to prevent v29 from recreating the record.

### Exercise G — Multi-Tenant Search

You fetch global top 10, filter to `tenant-a` in the application, and get 1 result. Can you conclude `tenant-a` has only 1 relevant match?

**Solution approach:** no, other relevant matches may simply fall outside the global top 10. Push tenant filters into retrieval with proper semantics and enforce authorization.

### Exercise H — Source Committed, Search Missing

A document was created successfully but cannot be found in search for a few seconds. Does that always mean the DB transaction failed?

**Solution approach:** no. Search projections or NRT indexes can lag; measure visibility lag and inspect pipeline health.

### Exercise I — Choosing Index Types

Requirements:

1. SKU starting with `KB-`.
2. Description matching `"air conditioner repair"`.
3. Price within a range.
4. Sorted by `createdAt`.

**Solution approach:** ordered indexes fit field prefixes and range/sort queries; inverted indexes fit lexical full-text search; multiple indexes or a coordinated query strategy may be required.

### Exercise J — Changing Analyzers

A team adds new synonyms and a new tokenizer. Can they assume all existing documents immediately acquire the new terms?

**Solution approach:** depends on index-time vs query-time analysis and the engine. Rebuilding/reindexing, relevance testing, and controlled cutover may be required.

## 38. Process for Introducing an Inverted Index Into a NoSQL System

1. List access patterns: term, phrase, prefix, autocomplete, filters, sorts.
2. Select indexable fields; exclude unnecessary sensitive fields.
3. Choose tokenizers/analyzers and test domain language behavior.
4. Design scoring and boosting, clearly separated from mandatory filters.
5. Choose classic text index, integrated search, or external search engine per SLOs.
6. Define the source of truth and stable document identifiers.
7. Design add/update/delete paths with clear consistency semantics.
8. For asynchronous sync, implement CDC/outbox and idempotent consumers.
9. Track `sourceVersion`, handling out-of-order events and tombstones.
10. Define acceptable source-commit-to-search-visible lag.
11. Plan index builds, rebuilds, catch-up, and rollbacks.
12. Measure query plans, postings, latency, index size, and merge load.
13. Evaluate relevance against an approved test set and labels.
14. Enforce tenant/ACL boundaries and re-verify live state before transactions.
15. Monitor drift, indexing lag, queues, retries, and recovery failures.

An illustrative contract:

~~~yaml
index: ServiceTextSearch
owner: CatalogService
source:
  entity: Service
  idField: serviceId
  versionField: version
indexedFields:
  - title
  - description
filterFields:
  - tenantId
  - status
analyzer:
  language: Vietnamese
  policy: "Tokenization and normalization per domain test suite"
ranking:
  primary: lexicalRelevance
  titleWeight: higherThanDescription
updates:
  mechanism: "CDC/outbox -> search projection"
  deduplication: "serviceId + sourceVersion"
  deletion: versionedTombstone
consistency:
  model: eventual
  objective: "Search visibility lag within SLO"
security:
  tenantFilter: required
  sourceCheckForBooking: true
recovery:
  rebuild: "snapshot + event catch-up + cutover"
observability:
  - searchLatencyP95
  - indexingLag
  - failedIndexUpdates
  - staleDocumentRate
  - ndcgAt10
~~~

This is a design document, not an executable configuration for MongoDB, Lucene, or any search engine. Implement it using your specific platform's index mappings, APIs, and pipelines.

## 39. Conclusion

An **inverted index** enables term-based lookups via posting lists rather than scanning every document. Analyzers determine how text becomes terms; positional postings enable phrase search; term/document statistics and ranking models such as BM25 surface more relevant matches first.

Yet a correct search system must also solve **index updates**. Documents are added, edited, deleted, and change ownership or status. Built-in database indexes and asynchronous search projections carry different guarantees. Source DB commits, index acceptance, refreshes, durable commits, and search visibility are distinct concepts that must never be conflated.

Three questions should always be answered:

> **Which terms are searched?** → Analyzers and inverted indexes.  
> **Which results appear first?** → Query semantics, relevance, and authorization filters.  
> **When data changes, when do search results change?** → Update pipelines, versioning, visibility lag, and rebuild capability.

When those three questions have clear contracts, a NoSQL system can deliver fast, high-quality text search while preserving data correctness and access control in production.
