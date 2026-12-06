# Managing Embedding Model Versions and Data Requiring Reindexing

## 1. Why Is Upgrading an Embedding Model More Than Changing a Model Name?

A Java service performs semantic document search using the embedding model `embed-v1`. Each text chunk is converted into a 768-dimensional vector and stored in a specialized store. When the ML team upgrades to `embed-v2`, they want to update the Java configuration to the new model name and keep querying already-stored data.

That change can cause severe failures:

- The new model outputs **1024 dimensions**, so the store rejects queries against the 768-dimensional index.
- The new model still outputs **768 dimensions**, but coordinate representations have shifted: search results become nonsensical or degrade in quality.
- The new model uses a different tokenizer, instruction prefix, or normalization, so queries no longer land in the same space as chunks stored in the old index.
- Source documents were modified or deleted without updating vectors, causing the system to return stale or unauthorized content.
- Backfilling millions of documents takes hours while source data continues changing; without a catch-up mechanism, the new index misses edits made during the build.
- Switching the alias to the new index before all documents and deletion events are processed can drop documents, duplicate content, or expose deleted records.

Therefore, "changing the embedding model" is a **data schema change, query contract change, and migration workflow**, not just editing one configuration line.

The lesson **"Managing Embedding Model Versions and Data Requiring Reindexing"** belongs to the **Specialized Stores** chapter of the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module. The module examines Java access to document, key–value, wide-column, and graph NoSQL models using MongoDB, Redis, Cassandra, and Neo4j, while evaluating indexing, consistency, transactions, scalability, and error handling. In that context, a vector store can act as a **read model/search projection** synchronized from authoritative data sources.

Learning objectives:

1. Accurately identify the **embedding pipeline version**, not merely a model name.
2. Classify changes requiring **recomputing vectors**, **rebuilding ANN indexes**, **updating metadata**, or **no migration**.
3. Design provenance metadata linking source version, chunker, model, dimensions, metric, and index generation.
4. Build a **backfill + CDC/outbox + watermark** pipeline that prevents missed updates and duplicate processing.
5. Implement dual-index/blue-green deployments with atomic cutover at the alias/router layer and rollback support.
6. Write Java adapters enforcing dimensions, versions, tenants, revisions, idempotency, and query/read consistency.
7. Validate retrieval quality, completeness, access-control safety, costs, and resource bounds.
8. Identify differences across stores such as Qdrant, Milvus, Weaviate, Elasticsearch/OpenSearch, and `pgvector`.

## 2. Embeddings Are Derived Data, Not Source Content

An internal Q&A application might run this pipeline:

```mermaid
flowchart LR
    S["MongoDB / Cassandra / Neo4j / Object store"] --> O["CDC or outbox"]
    O --> P["Normalize + chunk"]
    P --> M["Embedding model + tokenizer"]
    M --> E["Vector documents + provenance"]
    E --> I[("Vector index / ANN store")]
    Q["User query"] --> QM["Query embedding with same contract"]
    QM --> I
    I --> R["Auth filter + rerank + return results"]
```

**Source data** consists of documents, product descriptions, events, or business knowledge. An embedding is **derived data** generated from a specific source version and pipeline. A vector does not retain enough information to reconstruct the original text or prove provenance.

When rebuilding:

- Locate the retrievable source record.
- Read the content version/revision.
- Run the exact required normalization, chunking policy, and model.
- Write vectors to the new index generation.
- Apply current access permissions and recorded deletion events.
- Verify completeness and quality before shifting traffic.

### 2.1. A Vector Store Should Rarely Be the Sole Source of Truth

A vector DB can store payloads, tags, or partial text, but relying on it as the **sole source** for rebuilding when switching models risks:

- Chunks already split without sufficient original context.
- Normalized text stripped of formatting, language tags, or metadata.
- Truncated payloads or missing versions/attachments.
- Mutated data without historical revision records.
- No proof of content usage rights or deletion requests.
- No event log to catch up edits occurring during backfill.

A sound design retains **authoritative sources + an event/revision stream** and treats the vector index as a rebuildable projection.

### 2.2. Vector Search Differs from ID Lookup

A `GET document by ID` requires returning the exact record. A `nearestNeighbors(queryVector)` query searches neighbors by metric/ANN index and may return **approximate** results. Changing embeddings or indexes can change top-K even when text is unchanged.

Evaluate two distinct dimensions of correctness:

- **Data correctness:** every chunk reflects the right source revision, tenant, deletion state, and model version.
- **Retrieval quality:** recall@K, MRR, nDCG, precision, and ranking/hybrid relevance on an evaluation query set.

A migration can achieve 100% data completeness while still hurting search quality.

## 3. "Model Version" Is Actually an Embedding Contract

The name `text-embedding-model` is not enough to compare two vectors. An **embedding contract** should specify:

| Component | What to Pin/Record? | Impact If Changed |
| --- | --- | --- |
| Provider/runner | Service/model runtime name | Implementation or tokenizer may change |
| Model identity | Model ID, checkpoint/revision/digest when available | Embedding space may change |
| Dimensions | Actual output dimension count | Can break schema/ANN index |
| Input role | Query vs document/passage encoder | Modes may use different prefixes/encoders |
| Tokenizer | Version/tokenization rules | Alters actual model inputs |
| Preprocessing | Normalization, Unicode, language, markup stripping | Changes embedding for identical source content |
| Chunking | Splitting rules, window, overlap, separators | Changes chunk set and IDs |
| Prompt/instructions | Prefix/instruction when required by model | Changes resulting embedding |
| Vector postprocessing | L2 normalization, clipping, quantization | Alters metric and ranking |
| Distance/similarity | Cosine, dot product, Euclidean | Alters neighbor computation |
| Index schema | Field/collection, ANN algorithm/config | May require index rebuild |
| Content provenance | Source revision, tenant, ACL, and deletion state | Changes data validity |

Key takeaway:

> **Two 768-dimensional vectors may not occupy the same semantic space.** Dimension checks catch shape errors, not semantic incompatibility.

### 3.1. A Model Alias Is Not Necessarily an Immutable Revision

A provider may offer a static model name or `"latest"` alias whose underlying implementation updates according to deployment policy. For reproducible migrations:

- Pin an immutable model revision/digest if supported by the provider.
- Record provider/model ID alongside pipeline version.
- Record a **contract fingerprint** derived from critical settings.
- Archive before/after deployment benchmarks.
- Detect when a provider updates a model behind the same public name.
- If backend revisions cannot be pinned, explicitly document reproducibility limits.

Never treat a public model name as an eternal guarantee of identical output vectors.

### 3.2. Queries and Documents Do Not Always Use Identical Inputs

Some bi-encoder models use distinct prefixes or instructions:

```text
Document input:
  "passage: How to configure CqlSession in Java"

Query input:
  "query: how to connect Cassandra in Java?"
```

Differing prefixes can be **required by the model's contract**. However, the query pipeline must use a model version compatible with the index's document pipeline. Never mix "document encoder v1" with "query encoder v2" unless the model explicitly supports cross-version matching.

### 3.3. Embedding Contract Fingerprint

Manifest example:

```json
{
  "contractId": "kb-docs-embed-2026-11-v2",
  "model": {
    "provider": "self-hosted",
    "name": "encoder-v2",
    "revision": "sha256:MODEL_CHECKPOINT_DIGEST"
  },
  "dimensions": 1024,
  "documentPrefix": "passage: ",
  "queryPrefix": "query: ",
  "normalization": "l2",
  "metric": "cosine",
  "preprocessingVersion": "text-clean-v3",
  "chunkerVersion": "semantic-512-overlap64-v2",
  "payloadSchemaVersion": 4,
  "indexGeneration": "knowledge-v12"
}
```

Values are illustrative. A production manifest needs canonical serialization and a checksum/digest so Java services can verify contract alignment before writing or querying.

## 4. Distinguishing Model Version, Pipeline Version, and Index Generation

Three versions evolve on separate lifecycles:

| Type | Scope | Example |
| --- | --- | --- |
| **Model version** | Learned weights/artifact and input mode | `encoder-v2@checkpoint-A` |
| **Pipeline/embedding contract version** | Preprocessing, chunking, model, normalization, metric | `kb-embedding-v2` |
| **Index generation** | Physical build/collection/alias deployed | `kb_vectors_g012` |

Two index generations can store **identical embeddings** with different HNSW parameters or shard layouts. Conversely, two pipeline versions can produce different embeddings under the same model name.

### 4.1. Index Generation Is the Deployment/Cutover Unit

Example:

```text
knowledge_vectors_v11  -> embedding-contract-v1, dim 768
knowledge_vectors_v12  -> embedding-contract-v2, dim 1024

READ_ALIAS=knowledge_vectors_current
  before: v11
  after:  v12
```

Do not force 1024-dimensional documents into an existing 768-dimensional collection/index; most vector field schemas fix dimensions at the index/collection level, and some engines also fix the metric.

### 4.2. Embedding Pipeline Version Differs from Java App Release Version

A Java service may deploy release `2.9.1` while still serving embedding contract `v1`; another deployment running v2 code might route only 10% of queries to index v2.

Use **feature flags and manifests** to govern data versions independently of application releases. Never equate "app code v2" with "all embeddings were computed by model v2".

### 4.3. Identify Both the Chunk and the Source

A vector point should know:

```text
tenantId
sourceType
sourceId
sourceRevision
chunkerVersion
chunkId
embeddingContractId
indexGeneration
contentHash
aclRevision
deleted/active state (per design)
```

Without `sourceRevision`, a slow older batch can overwrite newer embeddings of a document edited mid-migration.

## 5. Data Model for an Auditable Vector Point

Example record stored alongside a vector:

```json
{
  "pointId": "tenant-A:article-701:rev-42:chunk-03:contract-v2",
  "vector": [0.012, -0.087, 0.031],
  "payload": {
    "tenantId": "tenant-A",
    "sourceType": "ARTICLE",
    "sourceId": "article-701",
    "sourceRevision": 42,
    "contentHash": "sha256:...",
    "chunkIndex": 3,
    "chunkCount": 8,
    "chunkerVersion": "chunk-v2",
    "embeddingContractId": "contract-v2",
    "modelRevision": "checkpoint-2026-11",
    "indexGeneration": "knowledge-v12",
    "aclRevision": 9,
    "sourceUpdatedAt": "2026-11-29T08:00:00Z"
  }
}
```

The 3-dimensional vector in JSON merely illustrates structure, **not** a valid vector for the 1024-dimensional contract above. Real systems validate exact dimensions before upserting.

### 5.1. Stable Point IDs Without Letting Old Updates Beat New Ones

Two identity strategies exist:

1. **Per-revision ID:** ID includes `sourceRevision` and `contractVersion`, giving each revision a separate point. Requires cleanup/filtering on active revisions so stale docs aren't returned.
2. **Stable logical chunk ID:** ID uses `tenant/source/chunkIndex/contract`, updating the vector in place. Requires revision guards so a delayed worker **cannot overwrite** a newer version.

If the vector store lacks conditional updates/CAS by revision, manage versions in an authoritative projection coordinator, serialize updates per source, or use immutable per-revision IDs with an active marker/safe cutover. Never rely on vector DB last-write-wins to know which revision is newer.

### 5.2. Chunk Counts Can Change

If a document shrinks from 8 chunks to 5, upserting chunks 0–4 **does not remove** old chunks 5–7. When updating a document, you must:

- Know the previous list of point IDs.
- Delete chunks no longer part of the new revision.
- Upsert the new chunks.
- Maintain atomic visibility or use generation markers if the engine lacks atomic multi-point replacement.
- Prevent stale chunks from still matching queries unexpectedly.

### 5.3. Content Hashes Avoid Redundant Embedding Calls

A `contentHash` over **normalized** text plus embedding-affecting inputs determines when embeddings can be safely reused.

Example:

```text
hashInput =
  embeddingContractFingerprint
  + normalizedChunkText
  + documentPrefix
  + language/mode relevant to encoder
```

Two documents with identical text can reuse a computed vector if they share **the exact same model contract**, though permissions, tenant, source, attribution, and filter metadata still need separate point records. Never let a shared dedupe cache leak content across tenants.

### 5.4. ACL Metadata Can Change Without Re-Embedding

A document's text stays identical while user group permissions change. You may only need to **update ACL/filter metadata** in the vector DB if the index supports it. Even so, every query must enforce current permissions; never treat a stale ACL snapshot as authorization to read revoked data.

## 6. Classifying Changes to Decide What Work Is Needed

Not every change requires calling the model again.

| Change | Recompute Embeddings? | Rebuild ANN Index? | Notes |
| --- | --- | --- | --- |
| Change model/checkpoint | **Usually yes** | Usually yes, new index generation | Same dimension still means different space |
| Change output dimension | **Yes** | **Yes** | Index schema dimension incompatible |
| Change query prefix only, documents unchanged | Possibly no for docs, must verify | Depends | Still compatible model contract? |
| Change document preprocessing | **Yes** for affected data | May require rebuild | Normalized text hash changed |
| Change chunk size/overlap | **Yes** | **Yes** because point set changes | Chunk IDs/counts/boundaries change |
| Change vector normalization | **Can recompute from existing vectors** if sufficient info exists | Usually needs vector/index update | May avoid calling encoder |
| Switch cosine ↔ dot product | Depends on normalization/engine | Usually requires changing index metric | Rankings may differ |
| Tune HNSW `M`/`efConstruction` | No | **May require ANN rebuild** per engine | Embeddings stay unchanged |
| Tune `efSearch`/query params | No | Usually no | Benchmark recall/latency |
| Add metadata/ACL filters | No | Depends on engine metadata index | Must update all affected points |
| Change display name excluded from embedding | No | No | Payload update only |
| Edit source document text | **Yes for affected chunks** | Index updates affected points | Full corpus rebuild not required |
| Delete source / revoke access | No | Requires delete/filter state update | Prioritize correctness/privacy |
| Change typed metadata filter/index schema | No if text unchanged | May require metadata reindex | Engine-dependent |
| Change hybrid BM25 analyzer | No for vectors | **May require inverted index rebuild** | Hybrid scores change |
| Change embedding cache key policy | Affects cache validity | Not directly | Never reuse vectors from wrong contract |

**Rule:** "Re-embedding" = recomputing vectors from inputs; "reindexing" = building/updating index structures holding vectors/metadata. They often accompany each other, yet **are not synonymous**.

### 6.1. Same Dimension, Different Model

```text
encoder-A: [ 0.10, -0.30, 0.82, ...] dim=768
encoder-B: [-0.71,  0.14, 0.01, ...] dim=768

Query from B searching nearest document vectors from A:
  no guarantee of meaningful relevance
```

The cosine formula still returns a number, yet that number implies no semantic similarity. Enforce version filters so models never mix, or query exclusively with the model valid for that index.

### 6.2. Projections Get Replaced; Sources Must Not Be Deleted Rashly

Once index v2 is ready, rollback may still need index v1 for a transition period. Do not delete source records or drop v1 embeddings the moment a fraction of traffic shifts, unless lifecycle/privacy rules require otherwise.

## 7. Normalization, Metrics, and Quantization

In vector search, metric choice is part of the contract.

| Metric | General Meaning | Key Watchouts |
| --- | --- | --- |
| Cosine similarity/distance | Angle between vectors | Requires zero-vector policy; engine may normalize |
| Dot product / inner product | Inner product | Vector norm affects score if unnormalized |
| Euclidean / L2 distance | Geometric distance | Sensitive to scale/norm |
| Hamming / quantized metrics | Over encoded/quantized vectors | Depends on representation and ANN engine |

When vectors are **unit-normalized**, some metrics yield equivalent neighbor orderings under specific mathematical conditions, yet **score scales** and engine implementations still differ. Never treat a metric switch as a safe migration without benchmarking real data.

### 7.1. Zero, `NaN`, and `Infinity` Must Not Enter the Store Blindly

Validators must check:

- Exact dimension count.
- Every component is a finite number.
- If the contract requires normalization, norm is valid and non-zero.
- No empty/malformed vectors.
- Model responses match input batch indexes without scrambled ordering.

### 7.2. Quantization May Not Require Re-Calling the Model

If an index moves from `float32` to scalar quantization/PQ, you can reuse **original raw vectors** to build the quantized index if they were saved and the engine supports it. If only lossy quantized codes remain, changing schemes may require fetching raw embeddings or re-embedding.

Thus keeping raw vectors outside the vector index is a **trade-off**: saves re-embedding cost, yet adds storage, privacy footprint, and deletion complexity. Choose based on cost, authorization, and recovery needs.

## 8. Which Data Actually Requires Reindexing?

Build an inventory before starting a migration:

1. **Authoritative sources**: which collections/tables/paths supply data?
2. **Corpus eligibility**: document types, tenants, locales, published states, retention.
3. **Deletion policy**: hard deletes, logical deletes, privacy erasures.
4. **Embedding scope**: which of title, body, tags, OCR, metadata feed the input?
5. **Source versioning**: are revision/sequence/`updatedAt` strictly monotonic?
6. **Index scope**: collections/vector fields/index aliases, shards/partitions.
7. **Textless documents**: skip, keyword-only, or multimodal handling.
8. **Malformed data**: encoding errors, nulls, oversized docs, unauthorized items.
9. **Backfill exclusions**: records past TTL or revoked by the watermark.
10. **Provenance gaps**: do legacy records missing model/chunker versions require full rebuilds?

Example corpus manifest:

```json
{
  "datasetId": "knowledge-base",
  "tenantScope": "all-authorized-tenants",
  "sources": [
    "mongo:articles",
    "cassandra:events_by_account"
  ],
  "eligibilityPolicyVersion": "public-documents-v4",
  "sourceSnapshotWatermark": "opaque-source-token",
  "targetContractId": "kb-embedding-v2",
  "targetIndexGeneration": "knowledge-v12",
  "expectedDocumentCount": 1200000,
  "estimatedChunkCount": 5400000
}
```

Counts are capacity-planning estimates, **not completion proof**. Measure completion from actual documents/chunks processed, skipped, and failed.

### 8.1. Do Not Treat `updatedAt > T0` as a Safe Default CDC Mechanism

If timestamps are set by multiple writers, clocks can drift; a record updated at T1 carrying an older `updatedAt` slips past incremental queries. When exact sync is needed, prefer **change streams, log sequences, or transactional outboxes** with source-verified checkpoints/ordering.

If only `updatedAt` exists, accept its limits, use overlap windows plus reconciliation scans, and prevent old updates from overwriting newer ones using revisions/versions.

### 8.2. Reindex Scope Excludes Previously Deleted Records

A source document erased for privacy must not resurrect in the target index simply because it appeared in an older backup. Backfills require a **deletion ledger / tombstone policy** that handles delete events arriving both before and after source reads.

## 9. Data Pipeline: Source → Preprocess → Chunk → Embed → Upsert

A reindex worker:

```mermaid
flowchart TD
    SRC["Read source revision + ACL"] --> VALID{"Eligible & not deleted?"}
    VALID -->|No| DEL["Delete/skip target points"]
    VALID -->|Yes| CLEAN["Normalize text v3"]
    CLEAN --> SPLIT["Chunker v2"]
    SPLIT --> HASH["Compute content/contract hashes"]
    HASH --> CACHE{"Embedding cache valid?"}
    CACHE -->|Yes| REUSE["Reuse compatible vector"]
    CACHE -->|No| EMB["Call pinned embedding model"]
    EMB --> CHECK["Validate dim/finite/norm"]
    REUSE --> CHECK
    CHECK --> UPSERT["Upsert target generation"]
    UPSERT --> REC["Persist per-source result/progress"]
```

At every step, preserve:

```text
tenantId + sourceId + sourceRevision
+ chunkerVersion + embeddingContractId
+ operationId + targetGeneration
```

If these keys are dropped between the queue, embedding service, and vector upsert, it becomes hard to stop stale outputs from landing in the new index generation.

### 9.1. Chunk IDs Should Not Be Bare Sequence Numbers Alone

A new document revision can shift chunk boundaries: `chunk-03` of revision 42 no longer matches the content of revision 43. Bind IDs to source revision and chunker contract, or implement an explicit delete-old-points strategy.

### 9.2. Batch Embeddings Must Map Outputs Accurately

A model API accepting 32 text chunks may return embeddings indexed by input order and metadata. Java must verify counts, input IDs, and response mappings per provider contract. A missing or mismatched response must never silently assign chunk A's vector to chunk B.

### 9.3. Preprocessing Must Never Drift Silently Across Workers

If worker pod A deploys `text-clean-v3` while pod B still runs `text-clean-v2` and both write to target index v12, the corpus mixes two preprocessing spaces. Pin contracts in the job manifest and verify fingerprints at startup and before every batch.

## 10. Choosing an Upgrade Strategy: In-Place, Parallel Fields, or Blue-Green

Three primary strategies exist:

| Approach | How It Works | Advantages | Risks |
| --- | --- | --- | --- |
| **In-place overwrite** | Writes new embeddings into the same vector field/collection | Minimal target resources | Mixes models mid-migration; hard rollback; dimensions may be immutable |
| **Parallel named vectors** | Keeps v1/v2 vectors as two fields/named vectors | Route/compare by field, reuse payloads | More storage; complex configuration and filtering |
| **Blue-green index/collection** | Builds new generation, then switches alias/router | Clean isolation, validation, clear rollback | Needs double storage and change synchronization |

**Blue-green** is generally easiest to audit on major model, dimension, or chunker changes because v1 and v2 never share one logical vector field during backfill.

### 10.1. Use In-Place Only When Clearly Justified

In-place may fit a small test corpus or an offline rebuild inside a maintenance window. Never overwrite millions of v1 vectors with v2 in a live index while v1 query encoders continue running; search quality silently collapses during the transition.

### 10.2. Named Vectors Have Engine-Specific Constraints

Some stores support multiple named vectors per object/point or multi-vector collections. Conceptual example:

```json
{
  "id": "doc-701-chunk-03",
  "vectors": {
    "embedding_v1": [0.1, 0.2],
    "embedding_v2": [0.4, 0.5, 0.6]
  }
}
```

These vectors are abbreviated for illustration, not real dimensions. Queries must specify the matching **vector name**; never send a v2 query to the v1 vector field.

Named vectors avoid duplicating payload records, though document/ACL/point lifecycle updates and rollback can be more complex than two separate collections. Depending on product/version, adding a vector name or changing dimensions may require recreating/migrating the schema; check the API.

### 10.3. Dual-Index Provides a Clear Deployment Boundary

```text
knowledge-g011 (v1)    READY, live queries
knowledge-g012 (v2)    BUILDING, backfill + CDC

READ_ALIAS -> knowledge-g011

After validation + catch-up:
READ_ALIAS -> knowledge-g012

Keep knowledge-g011 through rollback window,
then retire per retention policy.
```

Never swap the alias before proving data and permissions have caught up to the cutover point.

## 11. Changing Dimensions Is a Schema Change, Not Array Resizing

Suppose v1 outputs 768 and v2 outputs 1024:

```text
Index v1: dense_vector dims=768, metric=cosine
Index v2: dense_vector dims=1024, metric=cosine
```

**Semantically invalid approaches:**

- Truncating 1024 dimensions to 768 to query the old index.
- Zero-padding 256 zeros onto v1 embeddings to "fit" the new index.
- Splitting a vector in half and concatenating arbitrarily.
- Changing similarity metrics without verifying ranking impact.
- Using v1 embeddings as a "fallback" inside index v2 when the new model call fails.

Techniques like dimensionality reduction, projection alignment, and learned adapters exist, but use them only when specifically designed, trained, and evaluated; never treat ad hoc padding or truncation as a migration.

### 11.1. Identical Dimensions Still Require a Version Gate

```text
if queryContractId != activeIndex.embeddingContractId:
    FAIL_CLOSED or route to compatible query encoder
```

This is a **mandatory data guard**, not merely a vector-length check. If Service A already deployed v2 while the alias still points to v1, the API should route queries to the pinned v1 encoder or fail consistently—never send an incompatible-space vector and silently return arbitrary top-K results.

## 12. Reindexing Must Synchronize Concurrent Source Changes

A full-corpus backfill takes 8 hours. During those 8 hours:

- Users edit 10,000 documents.
- Admins delete 500 documents.
- ACLs change on 2,000 documents.
- 3,000 new documents are created.
- Some events arrive late, duplicated, or out of order.
- A pod retries an embedding for a stale source revision.

Scanning the source from start to finish and flipping the alias leaves the target **already stale at cutover**.

A common approach:

1. Establish a **logical snapshot/watermark** of the source or a safe change-capture mechanism.
2. Start persisting/capturing **CDC/outbox** before or alongside the backfill with zero gap.
3. Backfill all source records belonging to the defined boundary.
4. Replay create/update/delete/ACL changes into the target.
5. Catch up to the watermark and verify projection lag within thresholds.
6. Lock/switch writer routes (or continue dual-write per protocol) during alias cutover.
7. Keep the CDC consumer running against the target post-cutover.

**Never** treat "scan finished at 16:00" as proof all writes before 16:00 were seen if the source and scan lack snapshot/sequence semantics.

### 12.1. With MongoDB Change Streams

MongoDB offers change streams and resume tokens under suitable deployment topologies. Combining an initial snapshot with a change stream requires a gap-free protocol, tracking resume tokens, and handling deletes. Never simply run `find()` and **only afterward** open a stream: writes between the two steps can be missed.

### 12.2. With Cassandra, Redis, and Neo4j

Stores offer different mechanisms:

- **Cassandra:** has no single standard change stream like MongoDB by default; typically needs application outboxes, event logs, CDC pipelines, or specially designed connectors.
- **Redis:** keyspace notifications are not a durable full event log by default; use Redis Streams or an authoritative outbox when replay guarantees are required.
- **Neo4j:** CDC/transaction event API options depend on version/edition/deployment; require explicit ordering/bookmark rules and permissions.
- **MongoDB:** streams have retention/resume-token bounds and failover limits.

Do not build a "universal CDC" worker assuming every store offers identical guarantees and restart protocols.

### 12.3. With DynamoDB Streams

DynamoDB Streams can publish item changes to projection systems, but stream records have bounded retention and require handling checkpoints, shard ordering, stream activation, delete events, retries, and initial backfill boundaries. When a reindex job outlasts stream retention, a more durable event pipeline or verifiable snapshot/reconciliation mechanism is needed; do not assume scanning a table and then reading the Stream from "now" is gap-free.

## 13. Designing Watermark-Driven Backfill + Change Replay

A deployment state machine might be:

```mermaid
flowchart TD
    PLAN["PLANNED: pin manifest"] --> CAP["CAPTURING_CHANGES"]
    CAP --> BUILD["BACKFILLING snapshot/corpus"]
    BUILD --> REPLAY["REPLAYING CDC + deletes"]
    REPLAY --> VERIFY["VERIFYING coverage & quality"]
    VERIFY --> READY["READY: watermark caught up"]
    READY --> CUT["CUTOVER: switch read route"]
    CUT --> WATCH["OBSERVING"]
    WATCH --> DONE["COMPLETED / retired old index"]
    VERIFY -->|Fail| BLOCK["BLOCKED: investigate"]
    CUT -->|Rollback| OLD["Return to old route"]
```

Every state needs concrete evidence, e.g.:

| State | Transition Condition | Artifact / Evidence |
| --- | --- | --- |
| PLANNED | Contract/index/source inventory approved | Immutable manifest, owner, budget |
| CAPTURING_CHANGES | CDC/outbox durable from exact boundary | Source cursor/sequence and retention |
| BACKFILLING | Source snapshot/range scan complete | Per-shard progress, counts, failures |
| REPLAYING | Zero pending events before watermark | CDC offsets and applied projections |
| VERIFYING | Coverage/quality/ACL/deletes pass gates | Verification report |
| READY | v2 query path meets SLO, target caught up | Readiness report + cutover plan |
| CUTOVER | Router/alias points to new generation | Active-generation record |
| OBSERVING | Latency, relevance, errors stable | Dashboards, sampled query results |
| COMPLETED | Rollback window ended, safe cleanup | Retention/decommission record |

### 13.1. A Watermark Is Not Necessarily a Single Number

For a multi-partition event stream, a watermark may be a map of offsets:

```json
{
  "topic": "knowledge-events",
  "positions": {
    "partition-0": 10501,
    "partition-1": 8067,
    "partition-2": 9488
  }
}
```

If the system lacks **global total order**, never use partition 0's offset 10,501 to conclude other partitions have caught up. Track complete offsets/per-source progress matching pipeline guarantees.

### 13.2. Backfill and CDC Can Deliver Overlapping Events

Document `revision=42` gets backfilled, and an update event `revision=42` also arrives. With proper point IDs and idempotency, repeated processing produces no duplicates or content changes.

Rules:

```text
If event.revision < appliedRevision:
    ignore stale event
If event.revision == appliedRevision:
    verify same operation/content hash, else flag conflict
If event.revision > appliedRevision:
    apply update and delete obsolete chunks
```

If source revisions are non-monotonic or the vector store lacks CAS, maintain a projection coordinator/ledger holding the authoritative revision. Never check revision in the search store and update in two separate calls expecting atomicity across concurrent workers.

### 13.3. Deletes Must Beat Stale Backfills

```text
T0: Backfill reads doc-701 revision=42
T1: User DELETES doc-701, tombstone event rev=43
T2: CDC worker deletes doc-701 points
T3: Slow embedding worker finishes and UPSERTS rev=42
```

Without a guard, the deleted document **resurrects in the search index**. Countermeasures:

- Durable source deletion ledger with revisions/generations.
- Verify revision has not been superseded before publishing/upserting; use genuine guards/serialization, not racy check-then-write.
- Per-source ordered queues or single-writer ownership.
- Staging index and visibility controlled by active source revision.
- Immutable per-revision points with active-revision/denylist filtering at query time, cleaned up later.

For sensitive data, deletion timeliness takes priority over reindex throughput. Never adopt "delete at the end of the job" as the sole policy if users can query during migration.

### 13.4. Source Snapshots and CDC Need a Proven Join Point

Some stores support snapshot tokens and `startAtOperationTime` change streams; others offer only outbox sequences. Never claim "snapshot at T0" without an API guaranteeing true snapshot isolation.

When strong snapshot-and-log boundaries are unavailable, a practical approach is:

1. Start capturing changes before starting the scan.
2. Run the scan with revision guards.
3. Replay captured events + run reconciliation scans/manifests.
4. Verify no missed sources or deletes.
5. Document the bounds of your guarantees honestly.

Never claim exactly-once merely because a worker was triggered once.

## 14. Batched Backfill: Checkpoints, Retries, and Determinism

With 5 million chunks, never load all texts/vectors into a Java `List` and push them to the model API at once.

A job should enforce:

- Batch sizes bounded by **tokens** and bytes, not just document count.
- Rate limits aligned with model provider and vector store throughput.
- Checkpointed partition/range scans.
- Backpressure when the API or cluster slows down.
- Bounded retries with timeouts, exponential backoff, and jitter classified by error type.
- Dead-letter/quarantine queues for bad content.
- Durable progress updated only after sink acknowledgment and valid handling of all related chunks.
- Cancellation support to pause and resume via the job manifest.

### 14.1. Estimating Task Volume

Suppose:

```text
1,200,000 source documents
4.5 chunks / document (average)
= 5,400,000 embeddings

Embedding request batch = 64 chunks
=> at least 84,375 batches (excluding retries)
```

This is simple capacity planning; model token/input limits may force smaller batches. Cost depends on provider, token counts, vector size, and storage. Never estimate completion time solely from batch counts before measuring real throughput.

### 14.2. Retry Strategy by Error Class

| Error | Appropriate Action |
| --- | --- |
| 429 / model API rate limit | Backoff/jitter and lower concurrency |
| Transient 5xx | Bounded retry within deadline/budget |
| Text exceeds token limit | Re-chunk or quarantine per policy |
| Model revision mismatch | **Halt job**, never fall back to wrong model |
| Vector dimension mismatch | **Halt or isolate batch**, never pad |
| Invalid `NaN`/Inf/zero vector | Quarantine, never upsert |
| Source deleted / ACL revoked | Apply deletion/tombstone, do not retry old embedding |
| Vector DB unavailable | Retry idempotent upsert, preserve progress |
| Invalid validation/serialization | Fix mapping, never retry blindly |
| CDC retention expired | Block/restart from a new reconciled boundary |

### 14.3. Checkpoint After Durable Sink ACK

```text
read source range
  -> preprocess
  -> embed
  -> upsert target
  -> receive acknowledgment
  -> persist applied revision / checkpoint
```

Persisting the checkpoint before upserting risks losing chunks on crash. Crashing after upsert before checkpointing replays the range; hence upserts must be idempotent by point ID + revision/contract.

Even then, a byte-wise "idempotent upsert" is insufficient if an **older revision overwrites a newer one**. Ordering/generation guards are still required.

## 15. Java: Defining `EmbeddingContract` and Verifying Compatibility

Java 17+ example:

```java
import java.util.Objects;

public record EmbeddingContract(
    String contractId,
    String modelName,
    String modelRevision,
    int dimensions,
    SimilarityMetric metric,
    boolean unitNormalized,
    String preprocessingVersion,
    String chunkerVersion
) {
    public EmbeddingContract {
        Objects.requireNonNull(contractId);
        Objects.requireNonNull(modelName);
        Objects.requireNonNull(modelRevision);
        Objects.requireNonNull(metric);
        Objects.requireNonNull(preprocessingVersion);
        Objects.requireNonNull(chunkerVersion);
        if (dimensions <= 0) {
            throw new IllegalArgumentException(
                "Embedding dimension must be positive"
            );
        }
    }
}

public enum SimilarityMetric {
    COSINE, DOT_PRODUCT, EUCLIDEAN
}
```

In production, `contractId` should tie to an **immutable manifest/hash**. Do not rely on a bare `String "v2"` that different teams might reuse for different settings.

### 15.1. Validate Embeddings Immediately After Model Response

```java
public final class VectorValidation {
    public static void validate(
        float[] vector,
        EmbeddingContract contract
    ) {
        if (vector == null
                || vector.length != contract.dimensions()) {
            throw new IllegalArgumentException(
                "Embedding dimension mismatch"
            );
        }

        double normSquared = 0d;
        for (float value : vector) {
            if (!Float.isFinite(value)) {
                throw new IllegalArgumentException(
                    "Non-finite vector component"
                );
            }
            normSquared += (double) value * value;
        }

        if (!(normSquared > 0d)
                || !Double.isFinite(normSquared)) {
            throw new IllegalArgumentException(
                "Invalid or zero embedding norm"
            );
        }

        if (contract.unitNormalized()) {
            double norm = Math.sqrt(normSquared);
            if (Math.abs(norm - 1.0d) > 0.01d) {
                throw new IllegalArgumentException(
                    "Vector not unit-normalized"
                );
            }
        }
    }
}
```

The `0.01` tolerance is an **example policy**; calibrate based on numeric precision and vector postprocessing. Never normalize documents and queries under different rules while checking only dimensions.

### 15.2. Validation Does Not Prove Relevance

A 1024-dimensional finite unit-norm vector can still come from the **wrong model** or wrong text. Pair schema validation with provenance, contract fingerprints, and embedding quality tests.

### 15.3. Enforce Validation on Both Writes and Queries

- On reindex: verify contract and outputs before upserting.
- On query: verify active index contract and query vector before searching.
- On reading results: verify payload `embeddingContractId` and source status if an index temporarily holds mixed versions.
- In metrics: log model contract IDs, never raw embeddings or PII text.

## 16. Java: Provider-Independent Ports

Interfaces decouple sources, embedding services, and vector stores:

```java
import java.util.List;
import java.util.Optional;

public record SourceDocument(
    String tenantId,
    String sourceId,
    long revision,
    String text,
    boolean deleted
) {}

public record TextChunk(
    String chunkId,
    String text,
    String contentHash
) {}

public record VectorPoint(
    String pointId,
    String tenantId,
    String sourceId,
    long sourceRevision,
    String contractId,
    String chunkerVersion,
    String contentHash,
    float[] vector
) {}

public interface SourceReader {
    Optional<SourceDocument> findAtRevision(
        String tenantId, String sourceId, long revision
    );
}

public interface Chunker {
    List<TextChunk> split(
        SourceDocument document,
        EmbeddingContract contract
    );
}

public interface EmbeddingEncoder {
    List<float[]> embedDocuments(
        List<String> texts,
        EmbeddingContract contract
    );

    float[] embedQuery(
        String text,
        EmbeddingContract contract
    );
}

public interface VectorIndexWriter {
    void upsert(
        String generation,
        List<VectorPoint> points
    );
    void deleteSource(
        String generation, String tenantId, String sourceId
    );
}
```

These ports do not pretend to offer universal cross-DB transactions or CAS. `VectorIndexWriter.upsert` requires dedicated adapters for Qdrant/Milvus/Weaviate/Elasticsearch/`pgvector` honoring each store's update acknowledgment semantics.

### 16.1. Where Should Text Live?

Two patterns exist:

- Store chunk text in vector-store payloads for fast RAG retrieval.
- Store only source pointers/versions in the vector store; read text from the authoritative source before returning or feeding LLMs.

The first is faster but increases replication, storage, and privacy footprints. The second enforces up-to-date permissions, yet adds latency and source-availability dependency. A hybrid stores filtered short snippets while re-authorizing/fetching from source for sensitive content.

### 16.2. Adapters Must Verify the Target Generation

```java
void validateTarget(
    EmbeddingContract contract,
    IndexManifest manifest
) {
    if (!contract.contractId()
            .equals(manifest.embeddingContractId())) {
        throw new IllegalStateException(
            "Embedding contract does not match target"
        );
    }
    if (contract.dimensions() != manifest.dimensions()) {
        throw new IllegalStateException(
            "Target dimension mismatch"
        );
    }
    if (contract.metric() != manifest.metric()) {
        throw new IllegalStateException(
            "Metric mismatch"
        );
    }
}
```

`IndexManifest` is a project metadata record defined in the next section; this illustrates validation logic. Never allow a worker's generation target to drift onto the wrong collection via mutable environment variables mid-job.

## 17. Java: Processing Each Source Revision Without Mixing Versions

Controlled Java pseudocode:

```java
public void reindexOne(
    SourceDocument source,
    EmbeddingContract contract,
    String targetGeneration
) {
    if (source.deleted()) {
        vectorWriter.deleteSource(
            targetGeneration,
            source.tenantId(),
            source.sourceId()
        );
        return;
    }

    List<TextChunk> chunks = chunker.split(
        source, contract
    );

    List<float[]> vectors = encoder.embedDocuments(
        chunks.stream().map(TextChunk::text).toList(),
        contract
    );

    if (vectors.size() != chunks.size()) {
        throw new IllegalStateException(
            "Model response count mismatch"
        );
    }

    List<VectorPoint> points = new ArrayList<>();
    for (int i = 0; i < chunks.size(); i++) {
        VectorValidation.validate(vectors.get(i), contract);
        TextChunk chunk = chunks.get(i);
        points.add(new VectorPoint(
            source.tenantId() + ":" +
                source.sourceId() + ":rev" +
                source.revision() + ":" +
                chunk.chunkId() + ":" +
                contract.contractId(),
            source.tenantId(),
            source.sourceId(),
            source.revision(),
            contract.contractId(),
            contract.chunkerVersion(),
            chunk.contentHash(),
            vectors.get(i)
        ));
    }

    vectorWriter.upsert(targetGeneration, points);
}
```

**This covers content transformation, not a production-safe projector.** It does not yet solve:

- Source revision being superseded between embedding and upserting.
- Stale chunks remaining in the target when chunk count changes.
- Atomic commits across all chunks of a document.
- Deletes arriving before an older upsert completes.
- Multi-worker concurrent ordering.
- Durable post-write progress and checkpointing.
- ACL/read-model versioning.
- Backpressure, retries, and error classification.

Those must be solved via revision guards, per-source serialization, or immutable generations in the architecture—never by slapping `synchronized` on the method.

### 17.1. Never Use Single-JVM `synchronized` as a Distributed Lock

If three pods run reindexing simultaneously, `synchronized` does not serialize across pods. If leases are used, enforce **fencing tokens** or sink/coordinator revision checks so a worker holding an expired lease cannot write after a newer worker.

### 17.2. Batch Workers Must Reject Version Mismatches Early

At startup:

```text
model contract fingerprint == job manifest fingerprint
target index dimension == contract dimensions
target metric == contract metric
source schema version supported
CDC offsets available
```

If anything mismatches, halt before writing a single point to the target. Never silently fall back to the nearest embedding model if the provider returns 404 for the pinned revision.

## 18. Idempotency: Multiple Runs Must Not Create Multiple Copies

Retries occur for many reasons:

- Model API times out even though the request was processed and billed.
- Vector upsert succeeded on the server but the response was lost.
- Event consumer receives redelivery after a lost ACK.
- Worker restarts mid-batch.
- Backfill and CDC process the same source revision.
- Operations rerun the entire job manually.

### 18.1. IDs and Fingerprints Must Be Deterministic

```text
businessKey = (tenantId, sourceId)
sourceRevision = 42
chunkKey = (chunkerVersion, chunkIndex or stable chunk hash)
contractId = kb-embed-v2
targetGeneration = knowledge-g012

idempotency key =
  hash(all of the above + meaningful mutation intent)
```

Minting a random UUID **on every attempt** creates duplicate points for the same chunk in the sink. Deterministic point IDs let upsert replays of the same revision overwrite idempotently without spawning duplicate logical points.

### 18.2. Idempotent Upserts Can Still Produce Stale Data

```text
rev43 upserts and becomes visible
rev42 retry arrives later and overwrites the stable-ID point
```

If upserting solely by `sourceId+chunkNumber`, the stale revision wins. Use one of:

- Store-native conditional revision fences where semantics support it.
- Single serialized projector per source paired with a durable high-water revision.
- Immutable per-revision point IDs + active-revision filter/manifest.
- Atomic generation swap or point-set swap where supported by the engine.

### 18.3. Never Use Text Hash as Full Point Identity

Two distinct documents can share identical text while having different ACLs, tenants, and provenance. Deduplicating embedding **computation** can be valid under the same contract; deduplicating **point security identity** is usually invalid.

### 18.4. Model Provider Calls Can Still Be Billed Multiple Times

Even when the sink is idempotent, retried model API calls still incur charges. Cache embeddings by **contract fingerprint + normalized chunk hash** with appropriate TTLs and isolation; never let a v1 cache entry satisfy a v2 job.

## 19. Index Manifest, Generations, and Read Router

Metadata definition:

```java
public record IndexManifest(
    String generation,
    String embeddingContractId,
    int dimensions,
    SimilarityMetric metric,
    String status,
    String sourceWatermark,
    String buildId,
    String configDigest
) {}
```

Registry example:

```json
{
  "dataset": "knowledge-base",
  "activeGeneration": "knowledge-g011",
  "candidateGeneration": "knowledge-g012",
  "generations": {
    "knowledge-g011": {
      "contractId": "kb-embed-v1",
      "state": "ACTIVE",
      "dimensions": 768
    },
    "knowledge-g012": {
      "contractId": "kb-embed-v2",
      "state": "READY",
      "dimensions": 1024,
      "replayWatermark": "opaque-offsets"
    }
  }
}
```

A search request should lock:

1. Select **one active generation** from the router/alias.
2. Load the **matching embedding contract** for that generation.
3. Compute the query embedding using the compatible model/preprocessing.
4. Search the pinned target index.
5. Enforce tenant/ACL controls and return results.

### 19.1. Race When Active Generation Flips Mid-Request

```text
T0: API reads activeGeneration=v1
T1: API computes queryEmbedding using encoder-v1
T2: Ops flips alias to v2
T3: API sends vector-v1 to alias now pointing at v2
```

Prevent this by **pinning the generation per request**: the router atomically returns `(physical collection name, contractId)` together, and search targets that pinned **physical generation**—or the routing layer supports versioned requests and atomic switches of the entire contract.

Never swap only an alias name while leaving query encoder configuration separate.

### 19.2. Cutover Requires One Authoritative Configuration Source

Switching a vector DB alias and toggling a Java model feature flag **do not belong to one transaction**. Changing them via two separate operations opens a version-mismatch window.

Approaches:

- Maintain a **route manifest** binding physical index + embedding contract + query encoder config, updated atomically in the control plane.
- Pin the manifest version/generation per request.
- Deploy both v1 and v2 encoders in the application during the transition window.
- Cutover swaps the manifest pointer while keeping the old generation readable for in-flight requests.
- Retire the old index only after in-flight and rollback windows expire.

### 19.3. Engine Alias Swaps May Be Atomic Without Spanning Java Pods

Some engines (such as Elasticsearch alias updates) perform atomic multi-action alias swaps inside the management API. That does not switch the model service, caches, or Java pods simultaneously. Test cutover races and enforce per-request generation pinning.

## 20. Query Path Must Use the Right Encoder and Version

Illustrative query service:

```java
public record SearchRoute(
    String physicalIndex,
    EmbeddingContract contract,
    long configEpoch
) {}

public interface SearchRouteRegistry {
    SearchRoute currentRoute(String dataset);
}

public interface VectorSearch {
    List<SearchHit> nearest(
        String physicalIndex,
        float[] vector,
        String tenantId,
        int k
    );
}

public record SearchHit(
    String sourceId,
    long revision,
    String chunkId,
    double score
) {}
```

Read and search:

```java
public List<SearchHit> semanticSearch(
    String dataset,
    String tenantId,
    String query,
    int topK
) {
    if (topK < 1 || topK > 100) {
        throw new IllegalArgumentException("Invalid topK");
    }

    SearchRoute route = routeRegistry.currentRoute(dataset);
    float[] vector = encoder.embedQuery(
        query, route.contract()
    );

    VectorValidation.validate(vector, route.contract());

    return vectorSearch.nearest(
        route.physicalIndex(),
        vector,
        tenantId,
        topK
    );
}
```

This is an architectural skeleton assuming injected `routeRegistry`/`encoder`/`vectorSearch`. Production also requires:

- Authoritative access control, not just a bare tenant filter.
- Query text validation, max tokens, deadlines, and timeouts.
- Versioned route/config caching with invalidation.
- Document-level candidate deduplication when multiple chunks match the same source.
- Score combination with lexical/reranking if hybrid.
- Filtering out-of-date or deleted source revisions.
- Observability and rate limiting.

### 20.1. Never Blindly Fall Back to a v1 Query Vector

If `model-v2` is unavailable, never send a v1 query vector into index v2 simply because dimensions match. You may **route the entire request** back to the v1 route + v1 encoder when an approved rollback/fallback exists under an explicit consistency/quality contract.

### 20.2. Writes and Reads Can Evolve Independently

During migration, the write pipeline can generate v2 embeddings into target `g012` while reads remain on `v1/g011`. That separation is healthy; query routes and write targets need not share the same generation pre-cutover, provided guards prevent workers from writing v2 payloads into v1.

## 21. Dual-Write: Benefits and Risks

Some teams update both the old and new indexes for every source event during migration:

```text
source event (rev=43)
   -> old projector v1 -> index g011
   -> new projector v2 -> index g012
```

This is **dual-projection**, never an atomic transaction across two vector indexes.

Advantages:

- Target stays near real time during backfill.
- Shrinks catch-up lag before cutover.
- Simplifies online v1/v2 comparison on identical source revisions.

Risks:

- Multiplies model call, storage, and indexing costs.
- One failing projector causes indexes to diverge.
- Provider retires v1 early, leaving no way to keep the old index fresh for rollback.
- Events arrive out of order between projectors.
- Older source revisions overwrite newer ones.
- Delayed deletions on one index create privacy leaks.

### 21.1. Never Make Business Writes Depend on ACKs from Both Indexes

If the source-of-truth commit succeeds while writing to index v2 fails, the API should not pretend the source transaction rolled back when no real distributed transaction exists. Coordinate projections via durable events/outboxes with retries, reconciliation, and lag metrics.

### 21.2. Equal Point Counts Do Not Mean Completeness

The v1 chunker might produce 3 chunks/document while v2 produces 5. Differing point counts are expected. Compare **source document/revision coverage**, deletion completeness, semantic benchmarks, and chunk distributions. Equal point counts do not prove relevance or ACL correctness.

### 21.3. Dual-Read / Shadow Queries Differ from Dual-Write

A shadow experiment:

```text
User query
  -> embed v1 -> search g011 -> return to user
  -> embed v2 -> search g012 -> log metrics only
```

Shadow paths need cost caps, sampling rates, and privacy compliance; never forward user data to a new provider lacking legal/security approval. Shadow results must never affect the user's UI before rollout.

## 22. Migration Quality Gates: When Is Cutover Allowed?

A target index returning "zero HTTP 500s" is not `READY`. Require multiple gate categories:

| Category | Example Evidence | Fail If |
| --- | --- | --- |
| **Coverage** | Eligible source IDs present in target | Missing exceeds threshold |
| **Revision freshness** | Target revision ≥ corresponding source watermark | Any source stale |
| **Deletion correctness** | Deleted/revoked docs absent from search | Any resurrection or leak |
| **Embedding integrity** | 100% dims/finiteness/norm match contract | Any wrong-model/malformed vector |
| **Chunk integrity** | Zero orphan/duplicate chunks, complete metadata | Wrong chunk revision or ownership |
| **Retrieval quality** | Recall@K/nDCG/MRR on golden set | Regression exceeds budget |
| **Latency** | P95/P99 query + embedding + search | Violates SLO |
| **Resource/cost** | CPU, RAM, ANN size, model API spend | Over budget |
| **Security** | Tenant filters/ACLs/PIT behavior verified | Any cross-tenant/PII leak |
| **Operations** | Rollback plan, monitoring, alerts ready | Unrecoverable |

Thresholds are **product decisions**—no universal "nDCG > 0.9" applies to every RAG or search system.

### 22.1. Golden Queries Must Mirror Real Distributions

An evaluation set should contain:

- Short, ambiguous, accented and unaccented Vietnamese queries.
- Queries with code names, technical IDs, and typos.
- Domain-specific queries, synonyms, and emerging terms.
- Multi-language queries if the corpus mixes English/Vietnamese.
- Long-tail queries and edge cases.
- Queries exercising ACL/tenant filters.
- Cases involving deleted or multi-revision documents.
- Queries whose expected answer is "no matching data".

Never evaluate solely on the 10 hand-picked questions the team happened to test while selecting the model.

### 22.2. Quality Metrics

- **Recall@K:** fraction of relevant documents appearing within top K candidates.
- **Precision@K:** fraction of top K candidates that are genuinely relevant.
- **MRR:** reciprocal rank of the first relevant result.
- **nDCG@K:** ranking quality accounting for graded relevance positions.
- **Top-K overlap:** v1/v2 intersection; informational only, not a good/bad score when v2 intentionally improves rankings.
- **Answer groundedness/citation quality:** in RAG, evaluate post-retrieval generation separately.

### 22.3. ANN Recall Differs from Embedding Quality

Evaluation has two axes:

1. **Embedding model quality**: do v2's exact nearest neighbors return relevant documents?
2. **ANN index recall**: does the HNSW/IVF index find enough of v2's exact nearest neighbors?

If ANN recall is low, raising `efSearch` or tuning index settings helps **without** changing models. If exact search also has poor relevance, the issue lies in the embedding model, chunker, metric, or data.

## 23. Recall@K and nDCG: Interpreting Verification Results

A query set with relevance labels:

```text
Query q1: "connect MongoDB Java"
Relevant documents:
  [guide-1, api-2]

Query q2: "retry Cassandra timeout"
Relevant documents:
  [troubleshoot-7, operation-3]
```

Suppose v1's top-3 for q1 is:

```text
[guide-1, unrelated-9, api-2]
Recall@3 = 2/2 = 1.0
Precision@3 = 2/3 = 0.667
```

And v2's top-3 is:

```text
[guide-1, unrelated-9, unrelated-4]
Recall@3 = 1/2 = 0.5
Precision@3 = 1/3 = 0.333
```

V2 might outperform on other queries while regressing on q1. Upgrade decisions require **means, quantiles, critical-query cohorts**, and significance/label-quality checks.

### 23.1. Gold Labels Are Not Eternal Truth

When documents are deleted or outdated, update gold labels accordingly. Never evaluate on a dataset containing privacy-erased docs and reward the system for still returning them.

### 23.2. Compare on the Same Corpus and Policy

To isolate **model quality** from data-drift effects:

- Freeze or control the same source snapshot for v1 and v2.
- Apply identical permissions/tenancy.
- Keep the same queries and relevance labels.
- When chunkers differ, aggregate evaluations to **source document level** for fair comparison.
- Record index parameters and ANN recall to separate model gains from ANN tuning.
- Measure cost and latency at matched loads.

### 23.3. RAG Requires End-to-End Evaluation

RAG answer quality also depends on prompts, LLMs, reranking, context windows, and citation rules. An embedding model v2 that boosts recall while bringing unfocused chunks can still alter answer generation. Never decide based solely on mean cosine scores.

## 24. Index Versions and ANN Structures Across Stores

Specialized stores do not share a uniform reindex/alias/indexing API.

| Store | Vector / Versioning Organization | What to Verify on Upgrade |
| --- | --- | --- |
| **Qdrant** | Collections, vector configs/named vectors, payloads, aliases | Dimensions/metric, named-vector support, alias swap, payload filters, point upserts/deletes |
| **Milvus** | Collections/partitions, vector fields, index build/load, versioned aliases | Fixed schema dimensions, index algorithm/metric, build/load readiness, alias routing |
| **Weaviate** | Collections, vectorizers/BYOV, named vectors, tenant options | Vectorizer/model version, named vector settings, revectorization lifecycle |
| **Elasticsearch** | Indexes with `dense_vector` mappings, ANN kNN, aliases, reindex API | Dims, similarity, index mapping, bulk reindex does not recompute embeddings by itself |
| **OpenSearch** | k-NN vector fields, engine/index parameters, aliases | Mapping/metric/dim support, plugin version, reindex pipeline |
| **PostgreSQL + pgvector** | Tables/`vector(n)` columns, HNSW/IVFFlat indexes | `vector(n)` dimension, operator class, concurrent index builds, transactions/MVCC |
| **Redis vector search** | Hash/JSON fields, search index schemas/aliases per product/version | Vector bytes/dims/metric, update/delete lifecycle, index schema |
| **MongoDB Atlas Vector Search** | Vector Search index definitions, filters, document vector fields | Dimension count, index definition lifecycle, consistency/propagation |

This is an **orientation matrix**, not exhaustive product docs. Rename/alias/named-vector support, atomicity, and APIs vary by product, version, and edition. Always read deployment-specific docs and test alias cutover/rollback on staging clusters before choosing a migration strategy.

### 24.1. Elasticsearch `_reindex` Does Not Generate New Embeddings Automatically

The Elasticsearch Reindex API copies documents between indexes and runs configured ingest pipelines, but **it does not automatically invoke a new embedding model** for text merely because the target `dense_vector` has a new dimension.

If the source only holds 768-dim v1 vectors and the target needs 1024-dim v2 vectors, copying old vectors is not re-embedding. You need a configured/supported inference pipeline or an application re-embedding job with clear provenance, retries, and capacity limits.

### 24.2. Changing ANN Indexes Does Not Require Recomputing Models

In `pgvector` or stores retaining raw vectors, tuning HNSW index settings may only require rebuilding the database index without calling the embedding API. Conversely, changing models/checkpoints nearly always requires regenerating compatible vectors (or applying a proven alignment model).

### 24.3. Aliases Differ in Atomicity

Some engines support atomic multi-action alias swaps; others behave differently in routing/aliases. Never write a "universal `switchAlias()`" assuming identical isolation and consistency. Adapters must define clear outcomes with readiness checks, idempotent cutovers, rollback, and audit trails.

## 25. Data Partitioning, Tenancy, and Access Control During Model Changes

In a multi-tenant store, a document may change:

- Owner or tenant (must be domain-controlled).
- ACL group/user permissions.
- Classification (`public`, `internal`, `confidential`).
- Retention deadline or deletion status.
- Source location or namespace.
- Content revision.

Not all of these require recomputing embeddings. However, **any vector point still queryable under stale ACLs** is a security vulnerability.

### 25.1. Tenant Must Be Part of Identity and Queries

Example request:

```json
{
  "tenantId": "tenant-A",
  "query": "employment contract template",
  "topK": 10
}
```

Never trust a self-declared `tenantId` in the body. The Java service extracts the tenant from a trusted principal and injects it into the vector store's payload filter or namespace.

If one index holds multiple tenants, every vector query, hybrid lexical branch, and reranker must apply the same **tenant filter**. Fetching global top-50 and filtering tenant client-side can:

- Leak metadata/scores in logs.
- Return fewer hits despite plenty of valid tenant documents.
- Inflate cost and widen data-exfiltration exposure.

Push filters down into the query engine where supported, and still verify permissions before returning content externally.

### 25.2. Model Providers Are Data Processors

Switching to another vendor's embedding API sends document text across potentially different security/privacy boundaries. Before backfilling:

1. Check usage rights and data classification.
2. Select approved data-processing regions.
3. Verify the provider's retention/logging policies.
4. Never send secrets, passwords, or out-of-scope PII.
5. Verify DPAs and compliance requirements.
6. Evaluate self-hosted inference if data cannot leave your infrastructure.

Never treat embedding as "not reading content" merely because outputs are numeric vectors.

### 25.3. Vectors Can Carry Sensitive Signal

Embeddings are not an anonymization technique. Information about source content can be inferred from vectors or exploited via membership/inversion attacks under certain threat models. Protect vectors, payloads, caches, and access logs as potentially sensitive derived data.

### 25.4. Permission Revocation Mid-Migration

```text
T0: Backfill doc-701 with ACL=group-A
T1: Admin revokes group-A, source ACL revision=9
T2: Target index v2 still holds payload ACL revision=8
T3: User in group-A queries v2 after cutover
```

A mandatory readiness gate is **ACL/deletion changes caught up**. When immediate revocation is required, query an authoritative auth source or fast denylist in the read path instead of waiting purely on eventual vector-index updates.

## 26. Data Deletion, TTL, and Privacy Erasure Across Index Generations

A document erasure request may require removing data from:

- Source of truth.
- Active vector index v1.
- Building vector index v2.
- Embedding caches.
- Text/snippet payloads in the vector store.
- Backfill staging files, DLQs, and logs.
- Index snapshots and backups.
- Reranking caches, query result caches, and downstream projections.

### 26.1. Do Not Delete Only from the Active Index

If a user requests deleting `doc-701` at T1 while v1 is active, deleting only from v1 without deleting from v2 will **resurrect the document upon cutover to v2**.

Delete events must propagate to **all target generations** that could still serve traffic or rollback. When an old generation's retention ends, decommission it per policy without reviving deleted records.

### 26.2. Verifiable Deletion Workflow

```mermaid
flowchart TD
    DEL["DELETE requested: sourceId + revision"] --> SRC["Record authoritative tombstone"]
    SRC --> EV["Durable delete event"]
    EV --> G1["Delete from index g011"]
    EV --> G2["Delete from index g012"]
    EV --> CACHE["Invalidate embedding/text caches"]
    G1 --> AUDIT["Record per-generation delete ack"]
    G2 --> AUDIT
    CACHE --> AUDIT
    AUDIT --> V["Verify no query exposure"]
```

Never treat an engine returning `"delete accepted"` as proof bytes are gone from snapshots and backups. Enforce retention/destruction policies matching data requirements.

### 26.3. Backfills Must Check Deletion State at Publish Time

A document can be deleted after embedding starts and before upsert finishes. Maintain strong revision/delete fences at the sink or query visibility layer so stale writes cannot publish after a deletion event.

Checking `source.deleted==false` **before calling the model** is insufficient under concurrency.

### 26.4. Vector Store TTL Does Not Guarantee Exact Legal Deadlines

Some engines offer TTL/retention/expiration policies for objects or snapshots, but purging typically runs asynchronously. When access rights expire at an exact deadline, enforce business validity and ACLs in the API rather than relying on the platform to erase bytes at that exact second.

## 27. Step-by-Step Blue-Green Cutover with Rollback

A deployment runbook:

### 27.1. Before Starting

- Pin embedding manifest v2, source eligibility, chunker, and schema.
- Register generation `g012` while keeping live routes on `g011`.
- Verify `g012` index has matching dimensions and metric.
- Budget model API spend, vector DB storage, and write throughput.
- Confirm CDC log retention covers backfill duration plus recovery margin.
- Assign owners, alerts, and rollback window.

### 27.2. During Build

- Capture changes with durable offsets.
- Backfill source ranges with revision guards.
- Replay create/update/delete/ACL events.
- Triage DLQs; never skip critical documents just to report 100% completion.
- Monitor point/document coverage, embedding quality, model cost, latency, and index readiness.

### 27.3. During Verification

- Run exact/ANN recall benchmarks.
- Compare golden queries, hybrid relevance, and cost.
- Verify v2 query encoder, payload filters, and ACLs.
- Confirm target caught up to the reference snapshot/watermark.
- Test version gates and alias cutover races.
- Approve SLOs and rollback plan.

### 27.4. At Cutover

```text
ROUTE_EPOCH=41
  activeGeneration=g011
  contractId=embedding-v1

Atomic publish new route:

ROUTE_EPOCH=42
  activeGeneration=g012
  contractId=embedding-v2
```

Requests started under epoch 41 should finish using the **g011/v1 pair** during the in-flight interval; epoch 42 requests use **g012/v2**. If physical aliases also switch, ensure routing never pairs **encoder v1 with index v2**.

### 27.5. After Cutover

- Canary 1%/5%/25%/100% or roll out by tenant if supported, avoiding randomly splitting a single user session across models.
- Monitor latency, error rate, recall proxies, clicks/relevance, and token cost.
- Ensure CDC continues updating the active generation.
- Keep the old generation queryable through the rollback window, **either continuously updated or with a catch-up plan**.
- Never delete v1 immediately after 5 minutes at 100% traffic.

### 27.6. Rollback Is More Than Flipping the Alias Back to `g011`

If `g011` stopped receiving updates during 2 hours on v2, rolling back to `g011` exposes stale data and missing deletions.

A valid rollback requires:

- `g011` still exists and has not missed deletes/ACL revocations.
- Ability to replay changes since cutover.
- Encoder v1 remains available and compliant with security policies.
- Route manifest reverts **both g011 and v1 together**.
- In-flight epoch 42 requests drain or are handled cleanly.
- Audit log records source watermark, root cause, and remediation.

**Prepare rollback at the start of migration**, not after production breaks.

## 28. Partial Rollout: A/B Experiments and Version Affinity

When running v1 and v2 side by side for online evaluation:

```text
User segment A -> model v1 + index g011
User segment B -> model v2 + index g012
```

Maintain stable **affinity** within a search session. If page 1 uses v1 and page 2 uses v2 while cursors/sorts/scores are valid only in v1, result ordering breaks. Bind API cursors to:

- Route epoch/generation.
- Query embedding contract.
- Query/filter/ranking version.
- Snapshot/PIT ID where available.
- Identity/tenant/permission binding.
- Expiry and cursor format version.

Never switch models mid-cursor chain.

### 28.1. Comparing Scores Across Models Is Not Trivial

Cosine `0.81` in v1 and cosine `0.81` in v2 **do not necessarily represent identical relevance**. When blending results from two indexes, use:

- Calibration on an evaluation set, or
- Rank fusion like Reciprocal Rank Fusion (RRF) with explicit assumptions, or
- A shared reranking model over unified candidates.

Never sort merged results directly by unverified raw scores from two embedding models.

### 28.2. Canary Sampling Must Respect Tenancy and Permissions

Sampling must never leak PII or violate data residency rules. Sensitive queries may be restricted to approved models/providers; never shadow-mirror all user traffic without appropriate consent/legal basis.

### 28.3. Each Segment Needs Its Own Quality Metrics

A new model might improve English queries while hurting Vietnamese queries, or excel on FAQs while regressing on product codes. Report by locale, domain, tenant tier, and critical workflows—not only a corpus-wide mean.

## 29. Cost of Recomputing Embeddings and Reindexing

Migration budgets typically include:

1. **Inference cost:** model tokens, provider fees, or self-hosted GPU/CPU.
2. **Network:** reading source texts, calling encoders, uploading vectors to the store.
3. **Storage:** `float32`/`float16` vectors, graph/index metadata, payloads, replicas.
4. **ANN building:** CPU/GPU, disk/heap, rebuild duration.
5. **Duplication:** running `g011` and `g012` concurrently, backups/snapshots.
6. **CDC lag/catch-up:** dual projectors, retries, DLQs.
7. **Quality testing:** golden sets, rerankers, shadow traffic.
8. **Operations:** monitoring, rollback, audits, privacy erasure.

### 29.1. Calculating Minimum Raw Vector Storage

Suppose 5.4 million chunks, each v2 embedding having 1,024 `float32` components:

\[
5{,}400{,}000 \times 1024 \times 4
= 22{,}118{,}400{,}000\ \text{bytes}
\]

That is about **22.1 GB decimal**, or roughly **20.6 GiB** for raw vector values alone—excluding ANN graphs, payloads, IDs, replicas, WAL, backups, quantization metadata, and headroom.

While retaining both v1 and v2, total footprint significantly exceeds one generation's raw vectors. Base real disk estimates on capacity tests on your target engine.

### 29.2. Throughput Math

```text
Total chunks       = 5,400,000
Average embed rate = 250 chunks/second (assumed)
Minimum embed time = 21,600 s = 6 h

Excluding:
  source scan
  rate limits/retries
  ANN index build
  target upserts
  CDC catch-up
  quality validation
  snapshots/rollback
```

Never quote migration duration from theoretical arithmetic without measuring model API quotas, token distributions, largest chunks, hot index partitions, and retry budgets.

### 29.3. Optimizing with Selective Re-Embedding

If only 10% of documents changed content and the **embedding contract is unchanged**, re-embed only affected chunks. If the **entire model contract changed**, all vectors must be regenerated for the target index unless an engineered, validated alignment transform exists.

Embedding caches save model calls on identical chunks, provided cache keys bind **model revision + preprocessing + document input mode**.

### 29.4. Decouple Source and Index Throughput

If the model API outputs 1,000 vectors/s while the vector store upserts only 100/s, apply backpressure. Never build unbounded queues that exhaust RAM/disk or degrade live reads. Tune rate limits across **source, model, and sink**.

## 30. Monitoring and SLOs Across the Embedding Lifecycle

| Group | Metric | What You Need to Know |
| --- | --- | --- |
| Contract | Version mismatch, dimension mismatch | Is any worker/query using the wrong model? |
| Source | Eligible doc count, latest revisions | Is input corpus complete? |
| Backfill | Documents/chunks processed per minute | Progress and backlog |
| CDC | Source offsets vs applied offsets | Keeping up with live mutations? |
| Data | Stale points, orphan chunks, pending deletes | Are old/deleted docs still visible? |
| Encoder | Latency, token count, 429/errors, cost | Is provider healthy and within budget? |
| Vector sink | Upsert latency, failures, index capacity | Any store bottlenecks? |
| ANN | Recall@K vs exact, query P95/P99 | Does tuning meet quality targets? |
| Product | nDCG, MRR, clicks/conversion, unanswered queries | Did quality genuinely improve? |
| Security | Cross-tenant hits, stale ACLs, privacy delete lag | Any leaks? |
| Cutover | Route epoch, active gen, in-flight old reads | Any model/index mismatch window? |
| Rollback | Old generation freshness, rollback readiness | Can we revert safely? |

Never emit raw query text, document content, embedding arrays, or provider credentials into metric labels. Model/contract IDs and error classes are appropriate metadata, while logs containing sensitive identifiers require strict access controls.

### 30.1. Lag SLOs Need Clear Thresholds

Example:

```text
SLO: 99% of source changes visible in active vector index
     within 60 seconds, excluding approved maintenance windows.

Cutover gate:
  target applied all events at or before watermark W,
  zero unresolved delete/ACL events,
  source lag <= 30 seconds for a 15-minute stable window.
```

Numbers are **illustrative**. Systems holding critical security documents may require far tighter revocation SLAs than general content updates.

### 30.2. Alerts Should Target Correctness and Cost

- Model contract mismatch: fail fast, critical alert.
- Deletion lag: critical for sensitive data.
- Source revision mismatch: block publishing.
- Recall/quality regression: gate rollout or trigger rollback.
- Embedding 429 rate limits: throttle concurrency rather than multiplying retries.
- Disk pressure from dual generations: tune TTL/rollout windows per policy without dropping an index still needed for rollback without a plan.

## 31. Data Testing: Coverage, Revisions, Deletion, and Embeddings

An integration test matrix:

| Scenario | Expectation |
| --- | --- |
| Query-v1 against index-v1 | Contract matches |
| Query-v2 against index-v1 | Routed to v1 or rejected cleanly |
| Same dims, different model revision | Contract mismatch blocked |
| Vector missing 1 dimension | Rejected before upsert/query |
| Vector with `NaN`/`Infinity` | Rejected/quarantined |
| Zero-norm query vector with cosine | Rejected by validation |
| Model response drops an embedding | Batch fails/quarantines, never misaligns chunks |
| Chunker v1→v2 changes chunk count | No orphan chunks retained |
| Source text updates revision 42→43 | Target reflects exact revision |
| CDC rev43 arrives before backfill rev42 | Rev42 does not overwrite rev43 |
| Delete rev44 arrives before embed rev43 | No resurrection |
| Same event delivered twice | No duplicate points or side effects |
| Identical text across two tenants | ACL/identity remain separate |
| ACL revoked at source | Queries stop returning revoked doc |
| Dual indexes with different dims | Each generation uses matching encoder |
| Alias flips between embed and query | Per-request route pinning prevents mismatch |
| Target index full / disk pressure | Backoff/capacity guard, checkpoints intact |
| Model provider 429/5xx | Bounded retry, never falls back to wrong model |
| CDC retention expires mid-migration | Blocks/restarts with gap recovery plan |
| Partial backfill / non-empty DLQ | Blocks cutover while critical docs missing |
| Benchmark v1/v2 on same corpus | Quality/cost/relevance report produced |
| Poor ANN recall | Separates index issue from encoder issue |
| Old index stale during rollback window | Rollback never restores deleted items |
| Cache hit for model v1 during v2 job | Rejected/missed per contract |
| Global alias vs per-tenant routing | Never queries wrong tenant/generation |
| Source snapshot/backup older than live | Never resurrects privacy-deleted docs |
| v1 query cursor used after v2 cutover | Pinned to v1 or reset cleanly, never mixed |
| Index rebuild from raw vectors same contract | Avoids redundant encoder calls |
| Metric/index config changes, encoder same | Evaluates reindex-only path |

### 31.1. Race Test: Delete Arriving Before Old Upsert

```text
given:
  source doc-701 revision 42 active
  source deleted at revision 43

when:
  worker A reads rev42 then blocks before upsert
  worker B applies DELETE rev43
  worker A resumes with rev42 embedding

then:
  active search must NOT expose doc-701
  applied revision remains >=43
  deletion ledger remains durable
```

Run this test through a **real projection coordinator/vector adapter** with fault injection. Unit tests mocking sequential calls do not prove distributed fencing.

### 31.2. Cutover Test Between Query Embedding and Vector Search

```text
1. Request R reads route epoch41 -> encoder-v1/index-g011
2. Pause R after encoder-v1 returns vector
3. Publish route epoch42 -> encoder-v2/index-g012
4. Resume R
5. Assert R still searches index-g011
6. New request R2 searches index-g012 with encoder-v2
```

Never allow R to query a `"current"` alias already flipped to v2 with a v1 query vector.

### 31.3. Chunk Count Change Test

```text
rev42: 8 chunks -> 8 points
rev43: 5 chunks -> 5 points

expected:
  active rev43 has exactly 5 eligible chunks
  chunks 5..7 of rev42 do not appear
  doc-level coverage remains accurate
```

When using per-revision immutable points, verify `activeRevision` filtering or old-revision deletion prevents stale hits.

## 32. Java Unit Tests for Contract and Vector Validation

JUnit 5 example:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class VectorValidationTest {

    private final EmbeddingContract contract =
        new EmbeddingContract(
            "kb-v2",
            "encoder-v2",
            "checkpoint-42",
            3,
            SimilarityMetric.COSINE,
            true,
            "clean-v3",
            "chunk-v2"
        );

    @Test
    void acceptsUnitVectorWithCorrectDimension() {
        float[] vector = {1.0f, 0.0f, 0.0f};
        assertDoesNotThrow(() ->
            VectorValidation.validate(vector, contract)
        );
    }

    @Test
    void rejectsWrongDimension() {
        assertThrows(
            IllegalArgumentException.class,
            () -> VectorValidation.validate(
                new float[] {1.0f, 0.0f},
                contract
            )
        );
    }

    @Test
    void rejectsNan() {
        assertThrows(
            IllegalArgumentException.class,
            () -> VectorValidation.validate(
                new float[] {Float.NaN, 0.0f, 1.0f},
                contract
            )
        );
    }

    @Test
    void rejectsZeroVector() {
        assertThrows(
            IllegalArgumentException.class,
            () -> VectorValidation.validate(
                new float[] {0.0f, 0.0f, 0.0f},
                contract
            )
        );
    }

    @Test
    void rejectsWrongNormalization() {
        assertThrows(
            IllegalArgumentException.class,
            () -> VectorValidation.validate(
                new float[] {3.0f, 4.0f, 0.0f},
                contract
            )
        );
    }
}
```

These examples use dimension 3 **purely for unit testing**, not production model dimensions. Numeric/shape checks do not substitute for integration tests of actual embedding outputs and semantic compatibility.

### 32.1. Contract ID / Fingerprint Test

```java
@Test
void doesNotPermitQueryOnDifferentGenerationContract() {
    var sourceContract = new EmbeddingContract(
        "v2", "encoder", "revision-2", 1024,
        SimilarityMetric.COSINE, true, "clean-3", "chunk-2"
    );

    var manifest = new IndexManifest(
        "g011", "v1", 768,
        SimilarityMetric.COSINE,
        "ACTIVE", "watermark-10", "build-1", "digest-1"
    );

    assertThrows(
        IllegalStateException.class,
        () -> validateTarget(sourceContract, manifest)
    );
}
```

This unit test illustrates the `validateTarget` logic defined earlier; place the method in the appropriate class/visibility in your codebase. Also add a case with **identical dimensions but different `contractId`** to catch semantic mismatches that dimension checks miss.

## 33. Recovering from Failures: Lost Checkpoints, Model API Changes, Corrupted Indexes

A reindex runbook should answer:

- Which generation is the job targeting?
- Can the embedding contract still be loaded/replayed?
- Are source watermarks and change logs still valid?
- Up to which source revisions have been upserted?
- How many critical records sit unprocessed in the DLQ?
- Are any delete/ACL events pending?
- Is the candidate index serving live traffic yet?
- Does the old index still hold complete enough data for rollback?
- What are the cost and duration of a full retry?

### 33.1. If the Pinned Model Revision Vanishes

Never substitute `"latest"` with the same dimension. Depending on severity:

1. Pause the job and preserve the manifest.
2. Restore the model artifact/revision from registry if permitted.
3. If impossible, define a **new v3 contract** and rebuild a fresh target rather than silently reusing the v2 ID.
4. Re-evaluate quality and compatibility.
5. Audit the change and impact.

### 33.2. If CDC Offsets Expire Past Retention

Suppose backfill takes 5 days while the event log retains only 3 days. Workers cannot replay all changes since the start. Never mark the target `READY`.

Options: restart from a new captured snapshot/boundary, run full source reconciliation plus a verified deletion ledger, or increase log retention before the next migration.

### 33.3. If the Vector Store Restores an Old Snapshot

Restoring a snapshot drops deletes and ACL changes made after that snapshot. Replay source events covering the gap; meanwhile block or filter records no longer authorized. Never open traffic on a restored index assuming "vector count looks right" equals safety.

### 33.4. If Target Index v2 Fails Quality Gates

Keep v1 active and isolate root cause across model, chunker, metric, ANN tuning, query routing, or corpus lag. ANN tuning can be adjusted **without re-embedding**; if preprocessing or model must change, create a new contract and generation instead of mutating approved v2 metadata.

## 34. End-to-End Lab: Upgrading a Corpus from v1 to v2

Assume a learning content system with:

```text
Source:
  MongoDB articles
  each article has id, revision, status, ACL, and body
  change stream/outbox records creates/updates/deletes

Active projection:
  knowledge-g011
  model-v1, 768 dims, cosine
  chunker-v1, 256 tokens, overlap 32

Candidate:
  knowledge-g012
  model-v2, 1024 dims, cosine
  chunker-v2, 512 tokens, overlap 64

Java:
  Spring Boot service with EmbeddingEncoder and VectorSearch ports
```

### 34.1. Step 1: Version Manifest

Create **an immutable contract**:

```json
{
  "contractId": "knowledge-embedding-v2",
  "model": "encoder-v2",
  "modelRevision": "revision-immutable-42",
  "dims": 1024,
  "metric": "cosine",
  "normalize": true,
  "preprocessing": "unicode-clean-v3",
  "chunker": "chunk-512-overlap64-v2",
  "documentInputMode": "passage",
  "queryInputMode": "query",
  "targetGeneration": "knowledge-g012"
}
```

**Deliverable:** explain why locking `modelRevision`, `chunker`, and `documentInputMode` all alter embeddings, and why `dims` alone cannot prove two models are compatible.

### 34.2. Step 2: Create Candidate Index

Configure physical collection/index v2 with `dimension=1024`, `metric=cosine`, and metadata filter fields for tenant/ACL/source revision. Keep the live alias/router pointed at `g011`.

**Deliverable:** v1/v2 index schema comparison table and a validation gate blocking v1 workers from upserting into `g012`.

### 34.3. Step 3: Snapshot / Capture Boundary

Register durable change-stream/outbox offsets before backfilling, or use a source-guaranteed snapshot+CDC protocol. Persist per source shard/partition when no global sequence exists.

**Deliverable:** progress manifest proving zero gap between source snapshot and event stream.

### 34.4. Step 4: Backfill

Read source in bounded pages, preprocess/chunk with v2, embed with model v2, validate dimensions, upsert target with stable IDs/versions, and checkpoint after ACK.

**Deliverable:** report eligible doc counts, chunk counts, skipped/quarantined items, failed batches, rate limits, and token spend.

### 34.5. Step 5: Replay and Deletion

Simulate:

```text
article-701 rev42: backfill currently embedding
article-701 rev43: content updated
article-701 rev44: DELETE/ACL revoke
article-701 rev42: slow worker finishes late
```

**Deliverable:** revision-fencing rules or immutable points preventing rev42 from resurfacing after rev44. State status and evidence from the ledger/coordinator.

### 34.6. Step 6: Evaluation

Run labeled queries; measure recall@10, nDCG@10, P95/P99 latency, cost/query, and ACL filtering. Compare exact search vs ANN index to separate model issues from index issues.

**Deliverable:** evaluation report across at least 3 query cohorts (natural Vietnamese, technical identifier codes, ACL-restricted data).

### 34.7. Step 7: Cutover and Rollback

Build a `SearchRoute` pairing physical generation `g012` + embedding contract v2; update the route epoch atomically in the control plane. Keep handling in-flight `v1/g011` requests.

**Deliverable:** trace a request started under route v1 right before cutover—can it switch mid-flight to `encoder-v2` or `index-g012`? Why or why not?

### 34.8. Step 8: Post-Deployment

Monitor delete/ACL lag, quality regressions, model/API errors, and rollback readiness. Retain the old index long enough and keep propagating delete events until full retirement.

**Deliverable:** rollback runbook with checklists for source watermark, model v1 availability, old index freshness, and current permissions.

## 35. Case Studies and Solution Hints

### Case A: Identical Dimensions, Degraded Quality

Models v1 and v2 both output 768 dimensions. Java switched queries to v2 while the index still holds v1 vectors. Searches throw no errors, yet top-K results look bizarre.

**Hint:** Equal dimensions do not prove a shared embedding space. Lock one contract ID per index, route with matching encoders, or re-embed with v2 into a separate target generation and verify quality.

### Case B: Only Changing HNSW `M`

The team adjusts HNSW `M` and `efConstruction` while keeping model, vectors, and payloads identical. A manager wants to re-call the model API for all 10 million chunks.

**Hint:** This is mainly an **index rebuild/tuning** change; if raw embeddings are still available, re-embedding is unnecessary. Check engine-specific index rebuild options and recall/latency—never recompute model calls merely for ANN graph config changes.

### Case C: Source Changes During Backfill

Backfill scans documents from Day 1 to Day 5, and CDC starts only after the scan finishes. A document edited on Day 3 had already been scanned earlier.

**Hint:** There is a gap; CDC must capture before/concurrently with the snapshot under a proven protocol, or use reconciliation scans/ledgers with clear guarantees. Never declare a target complete merely because the scan hit 100%.

### Case D: User Deletes Document, Index v2 Resurrects It

Source and index v1 received `DELETE doc-701`. A reindex worker had read an earlier `rev42` snapshot and upserted `doc-701` into v2 after the DELETE occurred.

**Hint:** Deletion ledger/revision fencing, per-source serialized projectors, active-revision filtering, and propagating deletes across all generations—not just the active one.

### Case E: 1024-Dim Output vs 768-Dim Target

A developer suggests slicing off the last 256 dimensions so queries "still run".

**Hint:** Untrained/unverified truncation destroys semantic alignment. Create a 1024-dim target and reindex per contract, or apply a specifically trained, validated projection/alignment method.

### Case F: Chunker Change Causes Duplicate/Ghost Passages

Rev41 produced 8 chunks while rev42 produced 5. Java upserts only the 5 new chunks, leaving old chunks 5–7 searchable.

**Hint:** Delete obsolete chunks of old revisions or use active-generation/revision filters and cleanup. Include chunk count in coverage checks.

### Case G: Rollback After 6 Hours Exposes Revoked Documents

After cutting over to v2, ops stopped updating `g011`. Six hours later, rolling back to `g011` resurfaces documents whose permissions were revoked in the meantime.

**Hint:** Rollback readiness requires keeping the old index caught up, especially deletes and ACLs. Otherwise replay/reconcile first or keep an authoritative denylist in the query path before shifting traffic back.

### Case H: Identical Chunk Appears in Two Tenants

Two tenants share an identical paragraph, and the system uses `contentHash` as a single `pointId` with a shared ACL payload.

**Hint:** Embedding computation may share a cache **if policy allows**, but vector point identity and tenant ACLs must stay isolated. A dedupe cache does not merge ownership.

### Case I: Provider Swaps Model Revision Behind an Alias

The provider keeps the name `"encoder-latest"` while swapping weights. Re-running reindex gives different results while metadata still reads `v2`.

**Hint:** Pin immutable revisions/digests where available, record fingerprints/configs, and document provider limitations. If an old contract is no longer reproducible, treat the change as a new contract revision and run quality gates.

### Case J: Inference Spend Doubles Due to Retries

Workers retry chunks after timeouts even though the model API processed and billed them. Vector DB upserts remain idempotent, yet total API bills spike.

**Hint:** Enforce batch rate limits, retry budgets, caching by `model-contract fingerprint + contentHash`, job task deduplication, and token/cost telemetry. Never let v1 vectors pollute v2 caches.

### Case K: Index Recall Is High, New Queries Perform Poorly

ANN `recall@10` against exact nearest neighbors of the same model hits 99%, yet user-facing nDCG drops.

**Hint:** Root cause likely lies in **model, chunker, preprocessing, metric, or ground truth** rather than HNSW. Separate embedding retrieval quality from ANN approximation quality.

### Case L: Alias Flips Between Embedding and Search

Java reads `model-v1`, computes `vector-v1`, and the alias flips to `index-v2` before `nearest` runs.

**Hint:** Pin a `SearchRoute` combining `physicalIndex + contract` for the entire request; never mutate global aliases independently of encoder configs. In-flight v1 requests continue hitting `g011`.

### Case M: Multi-Source RAG Needs to Know Indexing Completeness

MongoDB source has new revisions, Cassandra events arrive late, and Neo4j permissions changed. Index v2 shows 100% of expected points.

**Hint:** Point count is insufficient. Verify completeness per source/watermark, ACL/deletion events, versions, and quality/tenant checks. Never mark `READY` on point counts alone.

### Case N: Index v2 Returns Model v1 Results

A collection supports named vectors `v1` and `v2`, but the query omits vector name so the driver defaults to `v1`.

**Hint:** The routing manifest must include **vector field/name** alongside physical collection and model contract, and adapters must validate query targets. Sharing a collection does not mean sharing an index space.

## 36. Anti-Patterns and Fixes

| Anti-Pattern | Consequence | Fix |
| --- | --- | --- |
| Storing only `modelName` | Unknown model revision/chunker | Embedding contract fingerprint |
| Assuming matching dimensions imply compatibility | Silent relevance collapse | Contract ID + semantic evaluation |
| Flipping alias without updating Java encoder | Query vectors enter wrong space | Atomic route manifest / pinned physical generation |
| Writing v2 mixed into v1 vector field | Search mixes incompatible spaces | Blue-green / cleanly separated named vector fields |
| Copying v1 vectors via reindex API for a v2 upgrade | No new embeddings generated | Model inference / re-embedding pipeline |
| Truncating/padding vectors to match dimensions | Broken metric semantics | Rebuild target schema |
| Backfilling first and enabling CDC afterward | Updates missed between steps | Boundary protocol + replay |
| Trusting client `updatedAt` to increase monotonically | Clock skew / late updates | Source revision / outbox sequence |
| Upserting only by `sourceId+chunkIndex` | Old revision overwrites latest | Revision fence / generation |
| Forgetting to purge obsolete chunks | Search returns stale passages | Delete-old-points / active-revision filter |
| Deleting only from the active index | Reindex/rollback resurrects data | Delete ledger across all generations |
| Snapshots retaining deleted documents | Privacy leak | Tombstone / eligibility gate |
| Caching embeddings purely by text | Reuses wrong model or crosses tenants | Fingerprint + tenant isolation |
| Treating `upsert` as an exactly-once workflow | Downstream duplicates / stale wins | Durable offsets, idempotency, revision guards |
| Checking only point counts | Misses stale or missing revisions | Source-level coverage + watermarks |
| Sorting combined v1 and v2 cosine scores directly | Uncalibrated score scales | Separate routes / rank fusion / reranker |
| Cutting 100% traffic to v2 immediately | Hides relevance regressions | Canary, shadow validation, and rollback |
| Leaving rollback index unmaintained | Exposes stale/deleted content | Dual-projection / replay before rollback |
| Tracking latency while ignoring recall | Fast yet bad search | Exact vs ANN recall, nDCG, golden queries |
| Logging raw text/vectors in metrics | Privacy leaks / high cardinality | Safe structured metadata |
| Keeping old caches/indexes indefinitely | Storage/security footprint | Conditional retention and audits |
| Not pinning model artifacts | Unreproducible builds | Immutable model revisions/digests where supported |
| Overloading model provider during backfill | 429s, high cost, live traffic degradation | Bounded batches/concurrency/rate limits |

## 37. Pre-Reindex System Review Checklist

### 37.1. Model and Data Contracts

- [ ] Pinned model ID and immutable revision/digest where supported by provider?
- [ ] Recorded tokenizer, input mode, document prefix, and query prefix?
- [ ] Recorded preprocessing, chunker, overlap, and version?
- [ ] Recorded dimensions, metric, normalization, and quantization?
- [ ] Computed an immutable embedding contract fingerprint?
- [ ] Separated model version, pipeline version, and index generation?
- [ ] Records carry tenant, source ID, revision, chunk ID, and `contentHash`?
- [ ] Queries and target index validate the **exact same contract**?

### 37.2. Sources, Backfill, and Synchronization

- [ ] Identified authoritative sources and eligibility rules?
- [ ] Snapshot/change-capture boundary leaves zero data gaps?
- [ ] CDC/outbox log retention covers full job duration plus retry/recovery?
- [ ] Per-partition watermarks tracked when global ordering is absent?
- [ ] Reindex pipeline enforces revision guards against stale overwrites?
- [ ] Delete/ACL ledger propagates across all target generations?
- [ ] Orphan chunks cleaned up after source/chunker edits?
- [ ] Checkpoints advance only after durable sink acknowledgment?
- [ ] DLQ/quarantine in place with gates blocking `READY` on critical failures?
- [ ] Bounded batches, concurrency, token quotas, and backpressure?

### 37.3. Read Routes, Cutover, and Rollback

- [ ] Candidate index dimensions and metric verified?
- [ ] Evaluated coverage, quality, ANN recall, latency, and cost?
- [ ] Route manifest pairs `physicalIndex + contractId + epoch`?
- [ ] Requests pin routes before embedding and searching?
- [ ] Encoder and alias never change independently leaving mismatch windows?
- [ ] Canary/segment affinity applied to both queries and cursors?
- [ ] Rollback window defined with old index fresh and deletes applied?
- [ ] Cleanup/retirement plan scheduled once rollback window closes?
- [ ] Pause/resume mechanisms ready if model API or vector DB degrades?
- [ ] Guarantees clearly documented per vector store and version?

### 37.4. Security, Sensitive Data, and Quality

- [ ] Tenant/ACL filters enforced in query engine and re-verified at API?
- [ ] Deletions/privacy erasures apply to both active and inactive generations?
- [ ] Embedding caches, query logs, and raw vectors have retention and access rules?
- [ ] New model provider authorized to process sensitive data?
- [ ] Vector embeddings never treated as anonymized data?
- [ ] Tested Vietnamese queries, identifier codes, edge cases, and empty-answer cases?
- [ ] Reported recall@K/MRR/nDCG and ANN recall against exact baseline?
- [ ] Monitored source-to-index lag and delete/ACL lag?
- [ ] Tested model/index mismatches, stale workers, and failover?
- [ ] Rollback runbook verifies current permissions and source watermarks?

## 38. Key Takeaways

- **An embedding is more than its dimension count.** Model revision, tokenizer, input mode, preprocessing, chunking, normalization, and metric together define an **embedding contract**.
- **Two embeddings sharing dimensions under different contracts must not be mixed** without a proven alignment mechanism. Searches may execute without errors while producing semantically wrong results.
- **Re-embedding and reindexing are distinct tasks:** changing models or chunkers usually requires recomputing vectors; tuning HNSW parameters may only require rebuilding the ANN index if raw embeddings remain.
- **Vector stores are typically projections**, requiring source revisions and rebuildability from authoritative data.
- **Backfills must join CDC/outbox/watermarks per source rules** so concurrent updates during index builds are not lost.
- **Revision fences and delete ledgers** block stale workers from overwriting newer revisions or resurrecting deleted documents.
- **Blue-green generations** isolate v1 and v2, creating clearer validation and rollback boundaries than in-place overwrites.
- **Query encoders and target indexes must be pinned together per request in a route manifest**; swapping an alias alone is unsafe while encoders differ.
- **Rollbacks must keep the old index fresh**, especially for deletes and ACLs; never simply flip an alias back blindly.
- **Measure both retrieval quality and ANN index recall**; a great model with a poorly tuned ANN index, or vice versa, still degrades results.
- **Never treat vector outputs as harmless data**: provenance, text, metadata, caches, and replicas all carry privacy risks.
- **Control costs** with batching/backpressure, contract-scoped caching, and capacity planning; never let reindexing breach live SLAs.
- **No single universal reindex API spans all vector stores**; verify dimensions, schemas, aliases, atomicity, and visibility per engine and version.

## 39. References and Further Reading

When implementing in production, verify documentation for your exact engine, SDK, and version—especially named vectors, schema migrations, alias swaps, and ANN index builds:

- [Qdrant — Collections, vectors, and vector configuration](https://qdrant.tech/documentation/concepts/collections/)
- [Qdrant — Collection aliases](https://qdrant.tech/documentation/guides/optimize/#use-collection-aliases)
- [Milvus — Vector Index](https://milvus.io/docs/index.md)
- [Milvus — Manage Collections and Aliases](https://milvus.io/docs/manage-collections.md)
- [Weaviate — Vector Index and Vectorizers](https://docs.weaviate.io/weaviate/concepts/vector-index)
- [Weaviate — Named Vectors](https://docs.weaviate.io/weaviate/config-refs/schema/multi-vector)
- [Elasticsearch — `dense_vector` mapping](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/dense-vector)
- [Elasticsearch — Reindex API](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/reindex-indices)
- [Elasticsearch — Aliases](https://www.elastic.co/docs/manage-data/data-store/aliases)
- [OpenSearch — k-NN index](https://docs.opensearch.org/latest/search-plugins/knn/)
- [pgvector — Indexing, Distance Operators, and HNSW](https://github.com/pgvector/pgvector)
- [MongoDB — Change Streams](https://www.mongodb.com/docs/manual/changeStreams/)
- [Apache Cassandra — CDC overview](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/cdc.html)
- [Neo4j — Change Data Capture](https://neo4j.com/docs/cdc/current/)
- [Redis — Streams](https://redis.io/docs/latest/develop/data-types/streams/)

These links serve as product references; not every capability listed appears in every version or service tier. Production designs must rely on your exact version, benchmarks, and data-processing agreements with embedding providers.

**Lesson scope:** Workflows for managing embedding versions, scoping data requiring reindexing, and preventing vector-space mixing in Java/NoSQL systems. Running real integration tests, confirming exact APIs per deployed version, and deep technical reviews are conducted in subsequent project validation phases.
