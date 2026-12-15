# Delete search index: Verifiable Removal of Search Data Without Resurrection

> **Chapter:** Data deletion  
> **Topic:** Delete search index  
> **Context:** In the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, learners design data classification and minimization from inventory, sensitivity labels, purposes, and sharing scope through masking, retention, deletion, and protection of logs, copies, and test data. This lesson dives into **deleting documents or entire search indexes, handling derived copies, and preventing removed data from being re-indexed**.

## Learning Objectives

After this lesson, learners can:

1. Distinguish **delete document from index, remove field, delete by query, drop whole index, expire search data, revoke search access**, and **secure disposal**.
2. Explain the difference between **disappearing from query results**, **marking deleted / no longer visible**, **reclaiming space during segment merges**, **deleting snapshots**, and **evidenced physical erasure**.
3. Inventory search data residing in **inverted indexes, stored fields, doc values, term vectors, highlight caches, suggest indexes, search-as-you-type, vector indexes, OCR text, embeddings, replicas, snapshots, and external search providers**.
4. Design **deletion requests/decisions, retention, and preservation holds**, accurately mapping tenant–asset–document–index, action scope, and data that must be retained separately.
5. Use **deletion ledgers/tombstones, event versioning, CDC, outboxes, reindex filters, read fences, and consumer reconciliation** to prevent indexes from re-ingesting deleted data.
6. Read REST search API, SQL, Java/Spring Boot, and pseudo-policy examples while understanding these do not replace version-specific contracts of individual products.
7. Distinguish **request acknowledgment**, **verified search visibility**, **reconciled copies**, and **physical erasure commitments**.
8. Write negative tests for cross-tenant access, retries, races, alias swaps, snapshot restores, vector search, OCR, and access rights to verify deletion.
9. Produce a practical search-index deletion plan for a shipping records system with owners, per-target evidence, limited residual risk, and follow-up.

## 1. What Exactly Does "Delete Search Index" Delete?

The term **Delete search index** can carry several meanings in engineering discussions:

- **Deleting a document from a specific index:** a record no longer appears when querying that index once visibility conditions take effect.
- **Deleting all indexed copies of a record/subject:** multiple documents, index versions, aliases, tenants, partitions, and derived text/vector copies must be handled.
- **Removing a field from searchable documents:** updating mappings/projections and rebuilding affected documents, rather than merely hiding the field in the UI.
- **Dropping an entire index:** removing the full index structure, documents, and metadata of a specific physical index per engine mechanics.
- **Expiring a search dataset:** stopping serving and governing retention and disposition across indexes, replicas, snapshots, caches, and external copies.
- **Revoking search permissions:** blocking actors or services from querying existing entries, which **does not equal** deleting the index.

In operations, if a request says "delete customer A from search" and engineers only run a delete against one current index alias, the outcome may fail: A's data remains in **legacy index versions, vector stores, autocomplete, audit search, snapshots, or an index currently backfilling**.

**Before running commands, lock down scope by business asset, data subject/cohort, tenant, fields, copies, retention, and verification criteria.**

### 1.1. Desired Outcomes Can Differ

| Business Request | Technical Target | What Must Be Proven |
| --- | --- | --- |
| "Stop showing contact phone in search" | Field projection, source pipeline, search indexes | Raw field no longer searchable/returnable per policy |
| "Delete profile X from lookup" | All searchable documents/aliases/caches of X | X no longer retrievable via approved search paths |
| "Retire legacy search feature" | Specific physical index + consumers | Index no longer served; no job recreates it out of policy |
| "Delete expired retention data" | Source + related indexes + copies | Per-target disposition aligned with retention/holds |
| "Temporarily restrict during dispute" | Read access + writes to search projection | Stop raw usage without destroying validly held evidence |
| "Ensure sensitive data cannot be recovered" | Keys, segments, replicas, snapshots, external copies | Must assess methods/provability, not infer from a single DELETE |

## 2. Why Is a Search Index a Governed Data Copy?

A search engine **transforms source content into query-optimized structures**: tokens, postings, stored fields, doc values, term vectors, vector points, and search structures. These are **derived data**, not a harmless cache merely because full plaintext isn't visible in the UI.

For example, an Order Service source holds addresses, notes, and delivery documents. The search pipeline may generate:

~~~text
DB orders
  -> CDC / ETL / indexing worker
  -> order_search_v4
      -> full-text terms
      -> indexed keywords
      -> stored fields / source payload
      -> highlights, facets, suggestions
  -> document_search_v3
      -> OCR text
      -> attachment preview metadata
  -> semantic_search_v2
      -> text chunks + embeddings
  -> search snapshots / replicas
~~~

Deleting only the source DB row can leave search copies untouched if a connector stopped, events dropped, permissions failed, or reindex jobs read old snapshots.

### 2.1. Data Can Remain Sensitive After Transformation

- **Tokenized terms:** a rare word in a name/address can contribute to identification.
- **Keywords/facets:** phone numbers, emails, case IDs, or statuses may appear in term dictionaries.
- **Autocomplete/suggest:** indexed prefix strings can reveal names, IDs, or addresses.
- **Stored fields / `_source` equivalents:** may hold full raw JSON for hits or highlights.
- **Doc values/aggregations:** may expose prior values even when source is omitted.
- **OCR text and snippets:** extracted text of PDFs/images can be as sensitive as original documents.
- **Embeddings:** do not store verbatim text yet can still carry linkable or inferable signals.
- **Metadata:** `tenantRef`, `subjectRef`, linked records, timestamps, and storage locations can be sensitive.

Never auto-label search data **Public** simply because it has been tokenized or vectorized.

## 3. Threat Model for Index Deletion Operations

| Risk | Example | Control Objective |
| --- | --- | --- |
| Search API returns expired-purpose data | Courier who finished trip still looks up phone | Read deny and index cleanup |
| Cross-tenant wrong delete | Bulk query missing tenant filter | Mandatory scope and authorization |
| Incomplete copy deletion | New index cleared, old index still directly queried | Inventory physical indexes and aliases |
| Reindex resurrects data | Backfill from old snapshot | Tombstones/ledger and revalidation |
| Out-of-order CDC events | Delete followed by stale upsert | Version fences/ordering |
| Snapshots retain old data | Old index restored to serve raw | Restore reconciliation |
| Independent caches/suggest | Main search clean, autocomplete retains PII | Per-target verification |
| Vector/RAG keeps chunks | Keyword search empty while semantic search returns old excerpt | Delete vectors + chunks + provider copies |
| Soft delete mistaken for secure erase | Hits vanish while bytes stay in segments | Never claim immediate physical wipe |
| Direct query access | UI hides while BI/DB client still queries | PEP/IAM/ACLs |
| Overprivileged deletion job | Forged request deletes entire tenant | Approvals, scoping, separation of duties |
| Evidence contains raw data | Deletion ticket attaches JSON/images | `EvidenceRef`, metadata-only |
| Deletion destroys retained data | Preservation hold on documents | Retention/hold evaluation |
| External search provider keeps copy | Internal index cleared, SaaS unconfirmed | Per-provider status and follow-up |

**Protection objective:** Prevent data slated for removal from **being queried or re-ingested against decisions**, while never destroying data required to be kept under verified obligations/grounds.

## 4. Inventorying Search Targets Before Deletion

A deletion request should map from business identifiers to **every searchable representation**:

| Attribute | Illustrative Example | Role |
| --- | --- | --- |
| `sourceAssetRef` | `ORDER-DEMO-041` | Business source |
| `tenantRef` | `TENANT-DEMO-1` | Immutable server-resolved scope |
| `subjectScopeRef` | `CUSTOMER-DEMO-013` | Subject/record group to process |
| `searchDocumentRefs` | `TENANT-1:ORDER-041`, `CHUNK-...` | Index IDs derived from source |
| `physicalIndexRefs` | `order-search-v3`, `order-search-v4` | Version distinction |
| `readAliasRefs` | `order-search-read` | Public query path |
| `writeAliasRefs` | `order-search-write` | Ingestion path |
| `auxiliaryRefs` | `order-suggest`, `document-ocr` | Suggester/OCR |
| `vectorCollectionRefs` | `delivery-semantic-v2` | Chunks/embeddings |
| `snapshotRefs` | `search-snapshot-...` | Backup copies |
| `externalRecipients` | `partner-search-provider` | Externally managed copies |
| `retentionPolicyRef` | `approved-contact-lifecycle` | Disposition conditions |
| `holdRefs` | `EVIDENCE-HOLD-DEMO` | Preserve held portions |
| `deletionDecisionRef` | `DEC-DELETE-DEMO-029` | Authoritative decision |
| `lineageVersion` | `GRAPH-2026-DEMO` | Inventory version |

### 4.1. One Source Record Can Become Many Search Documents

A PDF split into 20 chunks for semantic search: deleting the PDF's `documentRef` in a metadata index does not delete **the 20 `chunkRef`s**. An order may also have history, versions, suggestions, and search copies in a data warehouse. Scope must capture **one-to-many mappings**.

### 4.2. Do Not Scan or Export All Raw Data to Build Inventory

Use **metadata/lineage/`documentRef`**. Never generate a CSV of all plaintext inside a ticket to prepare for deletion; doing so creates extra copies against minimization goals.

## 5. Deletion Semantics: Visibility, Logical Deletion, and Physical Disposal

Distinguish outcome tiers:

| Tier | What Has Occurred | What Cannot Yet Be Concluded |
| --- | --- | --- |
| **REQUEST_ACCEPTED** | Engine/API accepted request | Document disappeared from search |
| **OPERATION_APPLIED** | Delete/update processed by engine per API | All shards/consumers/copies reconciled |
| **NOT_SEARCHABLE_VERIFIED** | Scoped probe queries find nothing on serving paths | Raw bytes physically erased |
| **COPY_TARGET_RECONCILED** | Specific target/alias/replica/index verified | Backups/partners/other vectors deleted |
| **STORAGE_RECLAIMED_OR_DISPOSED** | Engine/storage mechanism reports space reclaimed or handled per target | All physical traces unrecoverable across every layer |
| **CRYPTO_ERASURE_ASSESSED** | Key scope and copies inspected | Downloaded plaintext or keys elsewhere deleted |
| **END_TO_END_VERIFIED_WITH_SCOPE** | Each target in designated scope has evidence | Systems outside inventory or control |

**Disappearing from search hits is useful evidence for output visibility, not proof of secure disk wiping.**

### 5.1. Eventual Consistency

Search engines may process deletes while **searchers still hold an older view** until refresh/commit per engine mechanics. An API reporting success and an immediate query returning a hit can happen concurrently without necessarily being a bug. Design **immediate read-side containment**, appropriate refresh timing, and repeated checks across all serving paths.

### 5.2. Do Not Use "Filter Hides It" as Proof of Deletion

If a request returns zero hits because of a new query filter, the record may still sit in the index and be directly queried via another path. Verification should use **canary/authorized admin probes** and index inventory inspection within a safe boundary, without exposing data to users.

## 6. Indexing Architecture and Paths That Cause Data Reappearance

A common pattern:

~~~mermaid
flowchart TD
    A[(Source database)] --> B[Outbox / CDC]
    B --> C[Indexing worker]
    C --> D[(Search index V4)]
    C --> E[(Suggest index)]
    C --> F[(Vector store)]
    G[(OCR + document source)] --> C
    D --> H[Search API / UI]
    E --> H
    F --> I[RAG/retrieval API]
    J[Snapshot / backup] --> K[Restore / reindex]
    K --> D
    K --> E
    L[Deletion decision ledger] --> C
    L --> M[Search read fence]
    M --> H
    M --> I
    L --> K
    N[Audit + per-target verification] --> D
    N --> E
    N --> F
~~~

**Deletion decisions must govern writers, readers, backfills, and restores.** A direct `DELETE` command is inadequate when other systems retain authority/logic to re-index old documents.

### 6.1. Source of Truth for Deletion

Every business asset needs an authoritative **deletion/tombstone ledger** or state indicating whether records may be served or re-indexed. The search index is a **projection**, not the source of retention or authorization decisions.

### 6.2. "Not Visible" Must Also Apply During Pending Cleanup

Once a deletion decision takes effect, the search API can enforce a **read fence** by subject/record/tenant to block returning results before index cleanup finishes. This fence must sit at a trusted boundary and cover **pagination, counts, facets, highlights, suggestions, and vector retrieval**, not merely post-filtering a hit list.

## 7. Deletion Triggers: When Must a Decision Be Issued?

Illustrative triggers:

- **Retention eligibility** reached per policy with no holds blocking disposition.
- **End of purpose:** prior indexing purpose ended or consumers no longer need raw fields.
- **Verified data subject request** applicable under relevant frameworks/processes.
- **Correction/unlinking:** fields or documents bound to the wrong subject require projection update/removal.
- **Classification review:** index holds sensitive fields that should not be searchable.
- **Access revocation:** sometimes querying only needs blocking; **not automatically equivalent to deleting originals**.
- **Migration/index retirement:** old index no longer served and copies reconciled.
- **Contract/vendor exit:** search data at providers must be handled per agreement/scope.
- **DLP/incident finding:** index contains raw secrets, log payloads, or unauthorized documents.
- **Source record deleted:** must propagate deletion to all derived indexes.
- **Test environment cleanup:** remove synthetic data or out-of-scope production copies.

### 7.1. Do Not Infer Decisions from an Isolated "Expired" Flag

A record past baseline retention under a **valid preservation hold** must not have its held scope deleted. Raw copies no longer served in search because a task ended may still need retention in an access-restricted archive for another purpose. Decisions require **purpose, retention, holds, source scope, approver, and policy version**.

## 8. Authorization Before Deleting Search Data

A deletion operation can cause major damage if an actor targets the wrong tenant or index:

| Permission | What It Permits | Should Not Grant by Default |
| --- | --- | --- |
| Request disposal | Propose deletion for authorized case/asset | Directly deleting entire cluster |
| Approve scoped deletion | Approve per owner/purpose/holds | Self-approving when separation is required |
| Delete source record | Delete at source per policy | Search cluster admin rights |
| Delete search document | Delete document IDs in exact tenant/index | Delete by wildcard |
| Drop physical index | Delete concrete index during decommissioning | Business users deciding unilaterally |
| Delete snapshots | Handle backups per specialized policy | Deleting held evidence |
| Verify target | Verify outcomes via authorized tests/queries | Full raw export of entire index |

### 8.1. Tenant/Record Mapping Must Be Server-Side

Never accept a client-supplied ID list and fire bulk `DELETE` without verifying scope. Resolve document IDs and physical index mappings from **trusted inventory**, check tenant/purpose/holds, and sign/version the decision.

### 8.2. Deletion Is Not a Substitute for Masking

If Support simply shouldn't see phone numbers, start with **read authorization / field projection**; deleting the entire index breaks legitimate functionality. Delete fields/documents only when disposal or minimization policies genuinely require it.

## 9. Deleting a Document by ID

Indexes typically support deleting by **document ID**. This is suitable when the exact mapping from source record to index document is known.

Points to manage:

1. IDs must be **stable and isolated by tenant/source**.
2. If one source creates multiple docs, find and delete **all child/chunk/suggest docs**.
3. Engines may return **not found** if absent at the target; distinguish absence from endpoint/index errors.
4. Do not infer from 200/404 that other aliases/index versions are clean.
5. Account for refresh/search visibility and query rechecks.
6. Prevent concurrent upserts after deletion from stale workers.

### 9.1. Illustrative Search REST Example

The request below illustrates REST API patterns common in search engines like Elasticsearch/OpenSearch. **Verify exact syntax, responses, refresh behavior, and privileges against your deployed product/version before use. Never run in production based solely on examples.**

~~~http
# Document ID resolved server-side from trusted asset mapping.
# Approved concrete index name; never use wildcards.
DELETE /orders-search-v4/_doc/TENANT-DEMO-1%3AORDER-DEMO-041?refresh=wait_for
~~~

`refresh=wait_for` (where supported) waits for search visibility conditions of the operation. It **does not erase bytes in all snapshots** and does not guarantee other consumers synced. If refresh delays or is unsupported, implement timeouts/verification/fallbacks rather than failing open to ALLOW.

### 9.2. "Document Not Found" Is Contextual

A 404 may mean **not yet indexed**, already deleted, wrong routing, different index/alias, or request sent to the wrong target. Reconcile against inventory, document mappings, and related targets; never mark everything VERIFIED based on one 404.

## 10. Removing a Field from an Index: More Than Changing Mapping/UI

A requirement "stop storing `recipientPhone` in search" usually requires:

- Removing the field from **ingestion projections/source events** so new values aren't ingested.
- Updating mappings/templates, transforms, stored source, or index config so the field is neither indexed nor returned out of scope.
- Handling **existing documents**, potentially needing updates/reindexing depending on engine mechanics and how the field was stored.
- Checking analyzer tokens, term vectors, doc values, highlights, synonyms/suggestions, and secondary search stores.
- Checking **OCR/free text** that might still hold the same number even after removing the phone field.
- Blocking raw queries/outputs while reindexing completes.
- Handling old index generations, snapshots, and consumer copies per policy.

### 10.1. Hiding Display Output Does Not Remove from Inverted Indexes

An API response might filter `_source` or return only status, yet an indexed field can still affect queries, filters, scores, facets, or autocomplete. **A response omitting a field does not prove it is no longer searchable.**

### 10.2. Prove Schema and Data After Migration

A new pipeline may stop emitting phones while old documents still hold them. At minimum, decide on **updating/reindexing existing documents, deleting old index generations, switching aliases, and verifying**. Never update a mapping and declare completion while old bytes/indexes remain unaddressed.

## 11. Deleting a Set of Documents by Query (Delete by Query)

When an explicit ID list is unavailable or a large cohort needs cleanup, search engines may support **delete by query**. This is a high-risk operation if queries omit tenants, states, or mismatch data types.

### 11.1. Safety Principles

- **Preflight:** query counts and inspect authorized **metadata** samples without exporting raw payloads.
- Require `tenantRef`, asset/copy refs, policy version, and approved cohort.
- Enforce guardrails: **max expected matches**, index allowlists, and routing/sharding per engine needs.
- Separate **preview/dry-run logic** from live execution; counts do not guarantee exact matches if data mutates concurrently.
- Account for concurrent writes and **snapshot/version conflicts**.
- Handle async tasks, batching, throttling, partial failures, canceled tasks, and retries.
- Record per-index/per-target outcomes; **never collapse `deleted=N` into "source and copies all finished."**
- Maintain **read fences and tombstones** to block re-ingestion.

### 11.2. Pseudo REST

~~~http
# Illustrative API style; DO NOT run before reviewing query and index.
POST /orders-search-v4/_delete_by_query?refresh=true
Content-Type: application/json

{
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenantRef.keyword": "TENANT-DEMO-1" } },
        { "term": { "shipmentLifecycle.keyword": "APPROVED_FOR_DISPOSAL" } }
      ]
    }
  }
}
~~~

The `.keyword` suffix is only a mapping example and is not guaranteed on real indexes. **Never treat a `shipmentLifecycle` field carried inside the old document itself as deletion authority**; require an independent approved cohort/ledger and preconditions. Some engines disallow delete-by-query or define different semantics; read your exact version's documentation before use.

### 11.3. Partial Failures and Version Conflicts

A task may delete part of the set and hit conflicts, timeouts, or node failures. After task completion, inspect **failures, version conflicts, total, deleted, retries, and throttling** where supported, then reconcile against current inventory. Never infer all IDs succeeded from HTTP 200.

## 12. Dropping an Entire Physical Index

**Delete an index** differs from **Delete documents in an index**. Dropping an entire index can be appropriate when:

- The index is a **dedicated dataset/generation at end of lifecycle** with no valid consumers left.
- Migration to a new index has reconciled and the old generation is unneeded for rollback.
- A temporary test environment finished its task.
- An index was built solely for an export/cohort with separate retention.
- Disposing of the entire search dataset is approved and no preservation holds cover its scope.

### 12.1. Mandatory Preflight

1. Identify the **concrete index name**, UUID/generation, tenant/scope, and owner.
2. Check **read/write aliases, API consumers, jobs, dashboards, and direct query clients**.
3. Check retained data, retention exceptions, holds, and dependencies.
4. Check snapshot/restore/rollback requirements.
5. Stop writers, pause/backfill, or switch write aliases per plan.
6. Verify search/read side no longer needs the index and has safe fallbacks.
7. Obtain approval/execution permissions for the exact principal.
8. Record baseline evidence, expected outcomes, and appropriate rollback runbooks.
9. Specify handling for **replicas, snapshots, and external copies**.
10. Post-execution, verify the index is no longer served and no job rebuilds it against policy.

### 12.2. Illustrative Destructive Command

~~~http
# Example FOR READING AND DISCUSSION ONLY, do not execute directly.
# Index name must be an approved concrete index.
DELETE /orders-search-v3-retired
~~~

This operation can **break search across an entire index** and destroy required data if scoped wrongly. Never run `DELETE` with wildcards, aliases, or unevaluated patterns; lock down destructive endpoints per engine config.

### 12.3. Dropping an Index Does Not Delete Snapshots

Many platforms maintain separate snapshots/backups; deleting an index from an active cluster **does not delete snapshots**. Maintain separate retention, ownership, and verification for backup stores, considering holds and recoverability.

## 13. Aliases, Generations, Index Patterns, and Hidden Indexes

Search platforms often use **read aliases, write aliases, rollovers, and multiple index generations**. When queries route through aliases, deleting one physical index may miss older versions or break live queries.

Example:

~~~text
orders-read
  -> orders-v3   (readable)
  -> orders-v4   (readable)

orders-write
  -> orders-v4   (write target)

archive-read
  -> orders-v1   (legacy special access)
~~~

A record might appear in **both v3 and v4** during gradual reindexing. Deleting in v4 is insufficient if v3 remains queryable; deleting v3 is unsafe if a consumer still relies on valid records there.

### 13.1. Reviewing Aliases Means Reviewing Access and Data

- Which queries can call concrete indexes directly, bypassing aliases?
- Are there **hidden/system indexes, rollover backups, or temporary reindex targets**?
- How do alias swaps achieve atomicity per engine and client caching?
- Are consumers searching via legacy aliases or concrete index names?
- Are there cross-cluster search/replication links or partner mirrors?

Do not assume "writes stopped" just because a write alias switched; stale workers or direct clients may keep writing to the old index.

### 13.2. Decommissioning an Index Generation

A typical flow:

~~~text
Discover index generations + consumers
 -> Validate retention/holds and policy
 -> Stop or redirect writers
 -> Ensure target new index is correct
 -> Switch read paths with controlled rollout
 -> Verify no legitimate reads rely on old index
 -> Delete retired concrete index (approved)
 -> Reconcile snapshots and external replicas separately
 -> Prevent accidental restore/rebuild of retired generation
~~~

## 14. Lucene-Style Segments and Limits of "Immediate Physical Wipe"

In search engines built on **immutable segment structures** such as Lucene, deleting a document may **mark it as no longer live to searchers**; associated data can remain inside segments or storage files until merge/cleanup processes reclaim old versions.

Key distinctions:

- **Refresh:** changes become visible to appropriate queries per engine mechanics.
- **Flush/commit:** relates to durability/state persistence, not secure wiping.
- **Segment merge/compaction:** can omit deleted documents' data from new segments; timing and completeness depend on engine.
- **Replica recovery/translogs:** separate write/recovery paths requiring assessment.
- **Snapshot/storage layers:** may retain old bytes even after new segments drop the document.
- **Filesystem/SSD/object lifecycles:** logical file reclamation does not guarantee physical overwriting or unrecoverability.

### 14.1. Force Merge Is Not a "Secure Erase" Button

Some engines offer force-merge or expunge-deletes APIs. Running them on actively written indexes can **consume heavy I/O, spike disk usage, degrade availability, and still leave snapshots/backups intact**. Never treat force merge as a mandatory step for every deletion, and never claim "cryptographic secure erase" from a compaction API.

### 14.2. State Assurance Scope Accurately

A better statement is:

**"The document no longer appears in verified search endpoints/indexes; non-index copies are tracked per retention; physical storage state is assessed separately per engine and infrastructure."**

## 15. Deleting Data in Vector Search and RAG

Semantic search systems often store **embedding vectors and raw text chunks** separately from keyword indexes. Deleting from the keyword index **does not automatically delete from the vector store**.

One document can produce:

~~~text
documentRef = DOC-DEMO-031
  chunkRef = DOC-DEMO-031/0001 -> text + vector
  chunkRef = DOC-DEMO-031/0002 -> text + vector
  chunkRef = DOC-DEMO-031/0003 -> text + vector
  ...
  citation/metadata -> source URI, subject/tenant refs
  reranker cache -> excerpts
  conversation context -> retrieved snippets
~~~

### 15.1. Separate Targets

- Vector documents/points inside collections.
- Chunk text/payloads/metadata stored alongside vectors or in a document store.
- Hybrid search combining keyword and vector indexes.
- Search caches / retrieval caches / semantic caches.
- Reranker snapshots, query logs, and traces holding excerpts.
- Pending embedding ingestion jobs.
- Provider-side caches/data retention per contract.
- Index backups and restore artifacts.

### 15.2. Deleting Vectors Does Not Make Embeddings Non-Sensitive

Vectors may not be trivially reversible yet remain linked to documents or carry sensitive signals. Where policy requires deleting derived copies, treat vectors as **derived data assets** rather than ignoring them as non-plaintext.

### 15.3. RAG Can Re-Expose Data from Other Sources

Even after vectors are deleted, a model might still pull identical excerpts from **document indexes, conversation history, or tool outputs**. Review retrieval authorization, source documents, prompts, logs, and downstream copies by lineage; never promise that deleting a search index removes data from every model or already-generated answer.

## 16. OCR, Attachments, Autocomplete, and Search Suggestions

A single PDF/image can generate multiple layers:

| Representation | Data | Deletion Needs Assessment |
| --- | --- | --- |
| Original object | PDF/image with text/metadata/EXIF | Separate object lifecycle |
| Extracted OCR | Text extracted from images | OCR index/document store |
| Thumbnail/preview | Reduced image copy | Preview caches and CDN |
| Inverted index | Tokens/postings | Keyword index documents |
| Autocomplete index | Prefixes, suggest payloads | Suggest index and response caches |
| Highlight/snippet | Excerpted document text | Search responses/caches and viewers |
| Named entity index | People, addresses, contact numbers | Extracted entities and facets |
| Vector index | Embeddings + chunk refs | Vector collections/metadata |
| Logs/traces | Query terms, snippets, or failures | Observability retention |

**Deleting the original file does not automatically delete OCR text.** Conversely, deleting the OCR index does not remove the PDF or issued URLs; decide per asset/copy.

### 16.1. Do Not Verify Using Only Predictable Keywords

A deleted record may disappear from one specific full-text query yet remain discoverable via `recordRef`, filters, vector similarity, autocomplete, or cached highlights. Verification requires **authorized probes across every representation**.

## 17. Read-Side Containment: Blocking Serving Before Deletion Completes

Once a deletion decision takes effect, propagation lag can exist between workers and search engines. Systems must prevent data leakage during this gap.

Architectural controls depending on design:

1. **Record/subject suppression ledger** at the application tier, checked before returning hits or document details.
2. **Tenant/field authorization** at the Search API, including highlights, facets, and suggestions.
3. **Cache invalidation** for affected keys; avoid raw shared caches.
4. Temporarily **disabling serving of an index generation** in severe incidents.
5. **Write fences** in indexing pipelines rejecting upserts with stale `sourceVersion` or active tombstones.
6. **Download/document viewer PEPs** blocking raw file links even when search hits are hidden.

### 17.1. Do Not Merely Filter Hits Post-Query

If an app queries the search engine for raw hits and drops several documents before rendering, data can still leak via **facets, hit counts, sorting, autocomplete, highlights, debug logs, or query traces**. Design **authorized queries/filters and output projections** appropriately; containment must cover inference side channels.

### 17.2. Fences Must Have an Authoritative Source

Never rely on an in-memory blocklist on one instance and consider the whole cluster protected. Build around **trusted deletion state, versions, cache TTL/invalidation, availability, and measured stale-read windows**. For high-risk data, if the fence is unavailable, fail safe without serving raw fields.

## 18. Tombstones and Deletion Ledgers to Block Document "Resurrection"

A **tombstone** is an authoritative status declaring that an asset/document **must not be re-indexed or served** within the active decision's scope. Tombstones should be governed in a **trusted source/ledger**, not solely as a document inside the search index about to be deleted.

A deletion ledger may record:

~~~json
{
  "deletionRef": "DEL-SEARCH-DEMO-052",
  "sourceAssetRef": "ORDER-DEMO-041",
  "tenantRef": "TENANT-DEMO-1",
  "scope": {
    "assetVersion": 17,
    "fieldRefs": ["recipientPhone", "deliveryNote"],
    "targetFamilies": ["keyword", "suggest", "vector", "ocr"]
  },
  "decision": "REMOVE_SENSITIVE_SEARCH_PROJECTION",
  "policyRef": "search-data-lifecycle-v4",
  "authorizedByRef": "DATA-OWNER-DEMO-8",
  "effectiveAt": "2026-11-30T08:20:00Z",
  "state": "ENFORCE_SUPPRESSION_AND_DELETE",
  "decisionVersion": 5,
  "holdEvaluationRef": "HOLD-CHECK-DEMO-014"
}
~~~

This sample holds no plaintext, real tokens, or keys; timestamps and IDs are illustrative. For **field-only deletion decisions**, tombstones should let other valid fields keep serving rather than imposing a document-wide block that breaks needed functionality.

### 18.1. Do Not Treat a Delete Event Like a Normal Data Update

A routine event like `OrderUpdated(status=COMPLETED)` might cause a worker to rebuild the entire document from source and re-ingest phone numbers into the index. Pipelines must check **effective deletion state and field allowlists** before every upsert.

### 18.2. Tombstones Must Survive Long Enough to Block Replays

If tombstones expire early while old source snapshots/backfills can still replay, data can resurrect. Tombstone/manifest lifecycles must account for **replay windows, snapshot retention, producer/consumer contracts, and source lifetime**, rather than deleting after an arbitrary number of days. Ledgers also carry their own retention, permissions, and privacy scope.

### 18.3. Do Not Let Arbitrary Actors Create Tombstones

A bogus tombstone can break valid search or conceal evidence. Authority to create/approve/delete tombstones belongs to an authoritative decision service, supporting controlled rollback when decisions are corrected.

## 19. CDC and Event Ordering: Delete First, Stale Update Arrives Later

Suppose source events have logical ordering:

~~~text
sourceVersion=21  OrderUpdated(phone=...)
sourceVersion=22  OrderDeletedOrSearchRestricted
sourceVersion=23  RetentionDecisionConfirmed

Consumer receives over network/queue:
  v22 -> v21 -> v23
~~~

If the worker processes v22 (delete), then v21 (upsert) without version checks, the search document is recreated out of policy.

### 19.1. Minimal Rules

- Every asset carries a trusted `sourceVersion`/sequence or monotonic decision version.
- Delete decisions have explicit precedence; **stale upserts** must never resurrect fields.
- Consumers store **last applied version** or consult the ledger prior to writing.
- Repeated deletes are **idempotent**.
- Do not remove tombstones immediately when an index returns 404.
- When event delivery arrives out of order, recheck source/ledger at apply time.
- If delete and correction occur concurrently, enforce **valid business rules** for conflict resolution, not wall-clock last-writer-wins.

### 19.2. Consumer Pseudocode

~~~text
onIndexEvent(event):
    verifyProducerIdentityAndSchema(event)
    asset = resolveTrustedAsset(event.tenantRef, event.assetRef)
    decision = deletionLedger.getCurrentDecision(asset)

    if event.version < decision.minimumAllowedSourceVersion:
        skipAndAuditStaleEvent()
        return

    if decision.prohibitsIndexingThisFieldOrAsset:
        searchGateway.applyScopedDeleteOrProjection(asset, decision)
        markSuppressionEnforced(asset, decision.version)
        return

    if event.version <= state.lastAppliedVersion:
        ignoreIdempotently()
        return

    projection = buildMinimalApprovedSearchDocument(asset, decision)
    searchGateway.upsertWithPrecondition(projection, event.version)
    state.recordAppliedVersion(event.version)
~~~

This is a **business-logic description**, not production-ready code. The relationship between `sourceVersion` and `decisionVersion` must be explicitly designed; never compare two independent counters as a single timeline. When event versions and decision versions come from separate sources, use **ledger consultation + watermarks/fences** rather than naive numeric comparison.

### 19.3. Do Not Rely on Client Timestamps

Clients can send stale/future `occurredAt` values or suffer clock skew. Decisions on re-indexing eligibility must use **trusted source commit sequences/versions**, not client-provided `createdAt` alone.

## 20. Races, Retries, Throttling, and Idempotency

Typical races:

| Race | Harm | Control |
| --- | --- | --- |
| Delete runs while upsert is pending | Document resurrects | Tombstone + version/read fence |
| Worker retries delete task | Duplicate operations and audit noise | Idempotency keys, per-target state |
| Delete-by-query runs while writes continue | Dataset remains dirty | Pause writes or reconciliation loop |
| Alias swap during deletion | Wrong generation deleted or missed | Pin concrete physical indexes/versions and preconditions |
| Query runs before refresh | Stale hits returned | Read fence + visibility verification |
| Snapshot restored post-delete | Old data returns | Restore reconciliation |
| Bulk task times out yet keeps running | Retries overwrite state | `TaskRef`, poll/reconcile, never retry blindly |
| Consumer cache updates late | Stale responses/counts/suggestions | Invalidate by policy version |
| Hold placed after deletion scheduled | Destroys preserved evidence | Recheck holds right before destructive action |
| Hold released after denial | Data needs new retention handling | Recompute disposition; never blindly restore |

### 20.1. Handling Retries Safely

A request may apply deletion while the response drops. On retry, the engine may return **not found**. That can be normal, yet the worker must verify **exact index/tenant/document IDs**. **Not found is not automatically proof across all targets.**

### 20.2. Throttling and Cluster Protection

Bulk deletes or force merges can impact I/O, CPU, indexing, and search SLAs. Batch operations, bound concurrency, use backoff, monitor disk watermarks, keep read fences active, and track progress. For urgent privacy requests, **containment workflows** must protect serving before storage cleanup finishes.

## 21. Reindexing, Backfills, Alias Swaps, and Migrations

This is an especially common source of **resurrecting deleted data**.

~~~text
T0: Old source snapshot holds raw phone field
T1: Decision removes phone from search projection
T2: Index V4 cleaned and API no longer returns phone
T3: Reindex V5 starts from snapshot T0
T4: V5 regains phone because pipeline lacks deletion ledger
T5: Read alias switches to V5 -> deleted data reappears
~~~

### 21.1. Safe Reindex Workflow

1. Lock down **target index generation**, owner, data category, and mapping.
2. Update **projection schema**: strip fields no longer permitted for indexing.
3. Load **current deletion ledger and policies** before building each document.
4. Source snapshots may be stale; never treat snapshot records as automatically authorized.
5. Do not open V5 to search before running **reconciliation across the entire approved deletion set**.
6. Scan/test **doc IDs, raw field presence, autocomplete, vector chunks, and OCR**.
7. Swap aliases only after quality/auth/delete gates pass.
8. Block direct queries from reading V4 out of policy.
9. Set conditions for retiring V4 and snapshots; never delete if holds remain.
10. Record the tombstone ledger version/watermark applied to V5.

### 21.2. Do Not Use Zero Hits on an Alias as Proof All Generations Are Clean

An alias may already point to V5 so V4 disappears from routine queries; yet V4 may persist for rollback or direct queries. It needs separate permissions/retention. Deletion decisions must distinguish **serving indexes** from **retired physical copies**.

## 22. Replicas, Cross-Cluster Search, and External Index Providers

A search deployment may include:

- Primary and replica shards/instances.
- Cross-cluster search across environments.
- Remote replication/mirrors for analytics.
- Regional/legal-entity indexes per policy.
- SaaS search providers holding separate indexes.
- CDN/API caching and search suggestion services.
- Offline client caches, mobile search, and browser storage.

### 22.1. Do Not Infer All Replicas Synced from One Response

Engines often provide replication/ack settings, yet **actual provability depends on topology, consistency models, and endpoints**. For sensitive requests, enforce read fences at the serving API and verify health/replication/recovery. Never query one node and claim the entire system is clean.

### 22.2. Partners and SaaS Require Separate Statuses

~~~text
REQUESTED -> ACKNOWLEDGED -> APPLIED -> VERIFIED
                       \-> FAILED / UNKNOWN
~~~

A provider ACK may only confirm request receipt, not cleanup of backups or forwarded copies. Document **verification method, commitment scope, deadlines, and visibility limits**. Do not ask providers to send raw documents back to prove deletion when metadata/attestations suffice.

## 23. Retention, Preservation Holds, and Index Deletion Decisions

Not all data removed from search must be deleted from every store immediately, and not all evidence requiring retention must remain **searchable**.

| State | Applicability | Pitfall to Avoid |
| --- | --- | --- |
| Search purpose ended | Remove from search + revoke queries | Source/evidence may retain separate retention |
| Retention expired, no hold | Dispose indexes/derived copies per policy | Do not miss sources and backups |
| Active preservation hold | Preserve exact artifact/version/scope | Do not auto-keep all derived indexes/actor queries |
| Data accuracy dispute | Restrict/rectify projection | Do not delete original evidence if review needed |
| Subject record unlinked | Delete/rebuild affected search docs | Do not confuse identity mappings |
| Dataset decommissioned | Drop index generation after approval | Review dependencies and snapshots |
| Key compromise | Restrict search/decryption + incident handling | Rewrapping KEK insufficient if DEK exposed |

### 23.1. Holds Can Affect Sources and Search Projections Differently

Suppose a document must remain in a vault due to a dispute. That does not mean **OCR text must stay searchable by all employees**. Keep the original under proper access controls while removing unneeded search copies. Conversely, if the hold explicitly covers the index as technical evidence, confirm scope before deleting.

### 23.2. Recheck Before Hard-to-Reverse Actions

Between deletion approval and worker execution, a new hold can appear. Verify **effective holds and policy versions** immediately before dropping indexes/destroying keys/disposing backups rather than relying on stale approvals.

## 24. Deletion Job Contracts and Per-Target Statuses

A deletion job must separate **decision conditions** from **execution outcomes**.

~~~json
{
  "requestRef": "SEARCH-DELETE-DEMO-052",
  "scopeRef": "ORDER-DEMO-041",
  "tenantRef": "TENANT-DEMO-1",
  "decisionRef": "DEC-DELETE-DEMO-029",
  "decisionVersion": 5,
  "approvedAction": "DELETE_SEARCH_DERIVATIVES",
  "sourceVersionWatermark": 17,
  "targets": [
    {
      "targetRef": "orders-search-v4",
      "kind": "KEYWORD_INDEX",
      "action": "DELETE_DOCUMENT",
      "status": "NOT_SEARCHABLE_VERIFIED",
      "evidenceRef": "EVIDENCE-DEMO-101"
    },
    {
      "targetRef": "order-suggest-v2",
      "kind": "SUGGEST_INDEX",
      "action": "DELETE_SUGGESTION",
      "status": "EXECUTING",
      "evidenceRef": null
    },
    {
      "targetRef": "delivery-semantic-v2",
      "kind": "VECTOR_COLLECTION",
      "action": "DELETE_CHUNKS",
      "status": "PENDING",
      "evidenceRef": null
    }
  ],
  "overallStatus": "PARTIAL_EXECUTION"
}
~~~

Partial verification of some targets is insufficient to set `overallStatus=COMPLETED`. This JSON is illustrative; production needs auth, schema/version validation, content-free logging, and retention for the ledger itself.

### 24.1. State Machine

~~~text
REQUESTED
 -> IDENTITY_AND_SCOPE_VALIDATED
 -> RETENTION_AND_HOLD_CHECKED
 -> APPROVED
 -> SUPPRESSION_ENFORCED
 -> TARGETS_RESOLVED
 -> DELETE_DISPATCHED
 -> DELETE_APPLIED
 -> VISIBILITY_VERIFYING
 -> COPIES_RECONCILING
 -> VERIFIED_CLOSED

Branches:
  DENIED
  NEEDS_OWNER
  BLOCKED_BY_HOLD
  CONFLICTED
  TIMEOUT_OR_UNKNOWN
  PARTIAL_EXECUTION
  RETRY_SCHEDULED
  EXTERNAL_CONFIRMATION_PENDING
  REOPENED_AFTER_REINDEX_OR_RESTORE
~~~

### 24.2. Distinct Timestamps

- `requestedAt`: requester/system proposed.
- `decisionEffectiveAt`: valid decision took effect.
- `suppressionAt`: read fence active.
- `deleteAcceptedAt`: engine accepted operation.
- `searchVerifiedAt`: search serving check passed.
- `copyReconciledAt`: targets/copies reconciled.
- `closedAt`: scope closed with evidence.

Never merge all of these into one `deletedAt` and misstate assurance levels.

## 25. Policy-as-Code: Deleting Search Data by Label and Purpose

This pseudo-YAML is for study only, **not an executable vendor policy**:

~~~yaml
policy_id: search_index_disposition
version: 4
taxonomy_ref: approved_data_classification_v2

defaults:
  unknown_actor_or_tenant: deny
  missing_data_owner: escalate_and_restrict_new_search_sharing
  unknown_retention_or_hold: require_review
  unauthorized_index_wildcard: deny
  client_supplied_delete_scope: untrusted
  stale_upsert_after_delete: reject
  raw_data_in_delete_audit: forbidden

deletion_scope:
  require:
    - verified_source_asset_ref
    - trusted_tenant_ref
    - approved_purpose_or_retention_decision
    - source_and_derived_copy_inventory
    - approved_target_family
    - policy_and_lineage_version

rules:
  - id: REMOVE_EXPIRED_CONTACT_SEARCH
    category_any: [personal.contact, personal.delivery_note]
    when:
      search_purpose_active: false
      current_retention_and_hold_review: approved
    actions:
      - enforce_search_read_fence
      - delete_keyword_documents
      - delete_autocomplete_entries
      - delete_vector_chunks_if_present
      - delete_ocr_search_payload_if_present
      - block_reindex_from_stale_source_versions
      - verify_every_target

  - id: RETAIN_RESTRICTED_EVIDENCE
    when:
      approved_preservation_hold: true
    actions:
      - preserve_scoped_source_evidence
      - restrict_general_search_and_export
      - require_separate_approval_for_disposition

  - id: RETIRE_INDEX_GENERATION
    when:
      owner_approved_generation_retirement: true
      index_has_no_required_consumers_or_holds: true
      new_generation_verified: true
    actions:
      - stop_writes
      - confirm_alias_and_direct_query_paths
      - drop_approved_concrete_index
      - reconcile_snapshots_under_separate_policy

verification:
  require_current_deletion_ledger_for_all_index_writers: true
  require_per_target_visibility_checks: true
  require_restore_reconciliation: true
  record_unknown_external_copies_as_pending: true
  do_not_equate_refresh_with_physical_erasure: true

governance:
  destructive_actions_require_scoped_approval: true
  no_global_delete_from_business_user_request: true
  audit_metadata_only: true
  evidence_retention_ref: approved_search_deletion_audit
~~~

### 25.1. Policies Must Bind to Real Enforcement

Every rule must be enforced across **source services, indexing workers, search PEPs, cluster credentials, snapshot management, and external connectors**. A YAML file neither deletes nor blocks search on its own; reviews must prove which targets enforce the policy.

## 26. Java/Spring Boot: Search Deletion Orchestrator

This is **architectural illustrative code** using hypothetical domain interfaces; it is not a complete Spring Boot project. The service **never accepts raw SQL/queries/physical index wildcards from clients**.

~~~java
import java.util.List;

public enum SearchDeletionTargetState {
    PENDING,
    DELETE_DISPATCHED,
    DELETE_APPLIED,
    NOT_SEARCHABLE_VERIFIED,
    PARTIAL,
    FAILED,
    UNKNOWN
}

public record SearchDeletionRequest(
    String sourceAssetRef,
    String businessReasonRef
) {}

public record ApprovedSearchScope(
    String tenantRef,
    String assetRef,
    String decisionRef,
    long decisionVersion,
    List<String> approvedTargetRefs
) {}

public record SearchDeletionResult(
    String deletionRef,
    SearchDeletionTargetState overallState
) {}

public interface SearchDeletionPolicy {
    ApprovedSearchScope requireApprovedScope(
        AuthenticatedActor actor,
        SearchDeletionRequest request);
}

public interface SearchSuppressionLedger {
    void enforceReadAndWriteFence(ApprovedSearchScope scope);
}

public interface SearchTargetDispatcher {
    void dispatchIdempotently(ApprovedSearchScope scope);
}

public final class SearchDeletionService {
    private final SearchDeletionPolicy policy;
    private final SearchSuppressionLedger ledger;
    private final SearchTargetDispatcher targets;

    public SearchDeletionService(
            SearchDeletionPolicy policy,
            SearchSuppressionLedger ledger,
            SearchTargetDispatcher targets) {
        this.policy = policy;
        this.ledger = ledger;
        this.targets = targets;
    }

    public SearchDeletionResult requestDeletion(
            AuthenticatedActor actor,
            SearchDeletionRequest input) {

        // Policy verifies tenant, asset, actor, holds, and retention.
        ApprovedSearchScope scope =
                policy.requireApprovedScope(actor, input);

        // Read/write fence backed by effective decision ledger.
        ledger.enforceReadAndWriteFence(scope);

        // Each target needs an owner, preconditions,
        // outcome, retries, and an independent verifier.
        targets.dispatchIdempotently(scope);

        // Never report everything deleted upon dispatch.
        return new SearchDeletionResult(
            scope.decisionRef(),
            SearchDeletionTargetState.DELETE_DISPATCHED);
    }
}
~~~

`AuthenticatedActor`, `SearchDeletionPolicy`, `SearchSuppressionLedger`, and `SearchTargetDispatcher` are hypothetical types needing implementation. Production requires transactional outboxes, policy/hold rechecks, target state machines, idempotency, backoff, ACLs, timeouts, and auditing. Operations like **DROP INDEX or DESTROY KEY** require separate privileges/approvals and must not be granted cluster-wide to this service.

### 26.1. Delete APIs Should Not Return Raw Documents as Confirmation

An API can return `requestRef`/`targetRefs`/`state`. Never include plaintext, attachments, or OCR text in responses or logs. An HTTP `202 Accepted` proves only job intake, not total data deletion.

## 27. SQL Ledger and Optimistic Locking

Illustrative schema:

~~~text
search_deletion_requests(
  deletion_ref, tenant_ref, asset_ref, decision_ref,
  policy_version, current_state, version, created_at
)

search_deletion_targets(
  target_ref, deletion_ref, physical_index_ref,
  document_mapping_ref, action_type, state,
  attempt_count, executed_at, verified_at, evidence_ref
)

search_deletion_tombstones(
  tombstone_ref, tenant_ref, asset_ref,
  prohibited_field_refs, decision_version,
  effective_at, release_condition_ref
)

search_deletion_audit(
  audit_ref, deletion_ref, actor_ref,
  transition, reason_code, recorded_at
)
~~~

### 27.1. Safe State Transitions

~~~sql
-- Pseudo SQL. Actor, scope, and target ownership must be
-- verified in the service and datastore per architecture.
UPDATE search_deletion_targets
SET state = :next_state,
    attempt_count = attempt_count + 1
WHERE target_ref = :approved_target_ref
  AND deletion_ref = :approved_deletion_ref
  AND state = :expected_state
  AND :valid_state_transition = TRUE;
~~~

Never let clients supply `:valid_state_transition=true`. Values must come from an authorized engine checking versions/authority; the snippet omits a version column on the target table, so real systems must add **appropriate optimistic concurrency/locking**.

### 27.2. Do Not Confuse Database Tombstones with Engine Tombstones

A **search deletion tombstone** in the ledger is a business decision blocking re-indexing. An internal search-engine **tombstone/deleted bit** is a storage detail. The two have different purposes and lifecycles; purging internal tombstones during merges must never erase the business deletion decision.

## 28. Verification: Proving Outcomes at Each Level

A verification method should cover at least:

1. **Decision check:** exact asset/tenant/fields, policy version, holds, and approver.
2. **Writer check:** sources/CDC/backfills no longer emit prohibited documents or fields.
3. **Search visibility check:** queries by document ID and search endpoints return no prohibited content.
4. **Representation check:** terms/suggest/fields/aggregates/highlights/OCR/vectors no longer return out-of-scope raw values.
5. **Alias/index version check:** all generations and authorized concrete-index paths examined.
6. **Replica/cross-cluster check:** alternate serving paths reconciled per topology.
7. **Cache check:** no stale raw responses in app/CDN/semantic caches.
8. **External target check:** partner/provider statuses record `ACK`/`APPLIED`/`VERIFIED` clearly.
9. **Backup/restore check:** snapshots follow retention and deletion manifests reapply before serving.
10. **Physical disposal assessment:** documents engine/storage/crypto limits; never inferred from zero hits.
11. **Evidence:** records verifier, method, scope, timestamp, index generation, and status.
12. **Recheck:** re-test after refreshes/reindexes/restores or incident triggers.

### 28.1. Search Verification Must Not Create Leakage

Do not put real phone numbers into test dashboard query logs to check "is it gone?" Verify with `assetRef`/`documentRef`/metadata and synthetic fixtures within authorized boundaries; if raw evidence inspection is needed, use a dedicated reviewer role.

### 28.2. Verifiers Need Relative Independence

A deletion job that calls `DELETE` and immediately sets `verified=true` without querying/inspecting the target lacks evidence. A verifier should probe through **actual serving paths** and check per-target states, separating privileges/evidence by risk.

### 28.3. "Zero Hits" Also Has Limits

Zero hits can happen because the user lacked permissions, queried the wrong alias or field, refresh hadn't run, or data was filtered pre-search. Use **trusted known mappings** plus **negative verification** where needed. Never treat zero hits as sole proof promising secure erase.

## 29. Search Snapshots, Backups, and Disaster Recovery

An old snapshot can hold enough state to **restore an index and serve deleted documents again**.

Questions to ask:

- Which snapshots contain index generations/documents predating deletion?
- Do they carry approved retention, holds, or separate preservation?
- What are the engine's snapshot deletion capabilities per scope/index/file?
- Could deleting snapshots impact other valid recovery needs?
- Where is key material for restoring/decrypting indexes kept?
- Is there an inventory of cross-region snapshot copies?
- Upon restore, how are tombstone ledgers/retention decisions re-loaded?
- Is serving search blocked until **deletion manifests are reapplied**?

### 29.1. Restore Runbook

~~~text
Restore search snapshot to isolated environment
 -> Load current authoritative deletion/hold ledger
 -> Block external search and downloads by default
 -> Reconcile data against source and approved projection
 -> Apply deletion decisions / suppress old documents
 -> Rebuild or scrub index versions where required
 -> Verify keyword, suggest, vector and OCR targets
 -> Revalidate IAM/tenant/purpose grants and caches
 -> Allow serving only after gates pass
~~~

Never restore an old snapshot straight onto a public search endpoint and check for leaks afterward. **Restore reconciliation** is part of the deletion requirement, not optional post-verification.

### 29.2. Immutable Copies

When per-record deletion inside backups is impossible, enforce **access controls, expiration plans, restore-serving safeguards, and lifecycle evidence**. Never claim immediate physical deletion or blindly destroy keys while valid backup obligations remain.

## 30. Monitoring, SLAs, and Resurrection Alerts

| Metric | Observation Goal | Caution |
| --- | --- | --- |
| Approved deletions pending | How many decisions remain unprocessed? | Count per-target, not just requests |
| Time to read suppression | How long to block serving raw values? | Not physical wipe time |
| Time to search visibility verification | How long until queries return no hits? | Per endpoint/index; account for refresh delays |
| Target deletion failure rate | Which targets frequently retry/partial? | Distinct from unauthorized requests |
| Stale upserts rejected | How many old events did tombstone fence block? | High counts may be normal replay |
| Reindex resurrection findings | Were docs recreated after approved delete? | High-priority investigation |
| Retired generations outstanding | Which legacy indexes still exist? | May validly remain under retention |
| Unknown copy locations | Blind spots in lineage/copy inventory? | Never treat zero alerts as safe |
| Vector/OCR cleanup coverage | Were all derived copies removed? | Do not let keyword index represent everything |
| Cache invalidation failures | Does Search UI/API hold stale raw data? | Test via serving paths |
| Snapshot restore regressions | Did restore serve expired data? | Separate drill required |
| Deletion approval conflicts | Unresolved holds/purposes? | Never force delete without authority |
| External deletion pending | Providers unverified per target? | ACK differs from VERIFIED |
| Raw values in deletion logs | Did jobs create new leaks? | Scanners can have false negatives |
| Cluster I/O/latency during delete | Impact on legitimate search? | Never lower safety to optimize blindly |
| Evidence quality | How many targets log method/version? | Do not optimize for ticking "done" |

### 30.1. Use Different Targets for Different Outcome Levels

You can set a tighter target for **time to block serving** than for **snapshot/physical storage reconciliation** based on risk. Never use a "zero hits" SLA to claim all bytes were erased. Concrete thresholds must reflect policy and system capabilities rather than inventing universal legal deadlines.

## 31. End-to-End Test Suite

| Test | Expected Outcome |
| --- | --- |
| Delete document with valid tenant/index | Unqueryable within scope after visibility gate |
| Client spoofs tenant or foreign `documentRef` | Authorization DENY; out-of-scope data untouched |
| Delete field from search | Field no longer indexed/returned across approved paths |
| Field removed from API without reindex | Test detects legacy indexed values |
| Delete-by-query missing tenant filter | Blocked by preflight/guardrails |
| Bulk delete hits partial failure | Request PARTIAL; per-target retries and reconciliation |
| One doc has multiple chunks/vectors | All child mappings deleted |
| OCR text remains in secondary index | Task not marked complete |
| Autocomplete keeps old prefix | Test detects leakage |
| Facets/counts/sorts use old values | No leak via query side channels |
| Read fence before refresh | Serving paths return no raw values |
| One replica/search node slow | Whole cluster not marked verified |
| Index V3 and V4 both active | Docs deleted across all relevant targets |
| Direct query to V3 after alias swap | No out-of-policy data returned |
| Reindex from old snapshot | Tombstones prevent resurrection |
| CDC receives delete before old update | Stale update does not recreate doc |
| Worker crashes then retries | Idempotent; no wrong markings |
| Delete task times out yet keeps running | Polls/reconciles instead of blind retries causing state errors |
| New hold arrives before drop index | Precondition blocks destructive action |
| Hold on one doc in index | Index holding retained docs not dropped |
| Source retention remains valid | Can remove search projection without harming source |
| Client self-approves deletion request | Rejected lacking authority |
| Old snapshot restored | Deletion ledger reapplied prior to serving |
| Crypto key retired too early | Blocked from breaking retained data and valid restores |
| External provider only ACKs | Verification PENDING, not overall VERIFIED |
| Zero hits due to wrong query | Verifier does not record false pass |
| Deletion request log holds raw phone | Test detects and remediates |
| Search alias swapped concurrently | Concrete generation/version pinned and revalidated |
| Fix record linked to wrong identity | Old projection deleted and accurate projection built |
| Test staging from production snapshot | Unapproved key/PII copies blocked |
| Cache/CDN keeps raw snippet | Invalidated and response verified |
| User has direct DB/BI read path | Deleting search not confused with revoking everywhere |
| Retired whole index dropped | No serving dependencies/holds; physical index absent per engine |
| Search engine restarts/restores post-delete | Deleted data does not resurrect |
| Query cancellation mid-job | Partial state tracked and target retried |
| Unscannable or unknown metadata | Reviewed/restricted, never auto-marked clean |

### 31.1. Given–When–Then

~~~text
Given:
  - Tenant A has ORDER-041 with decision to remove contact from search
  - Tenant B has ORDER-041 with matching business ID
When:
  - Deletion worker processes target mappings for Tenant A
Then:
  - All search representations linked to Tenant A are processed
  - Tenant B records are neither deleted nor disclosed
  - Audit logs tenant/asset refs and method, without phone numbers

Given:
  - Deletion applied on index V4
  - Indexer receives stale update event from V3 via CDC
When:
  - Worker attempts upsert from old source snapshot
Then:
  - Tombstone/decision ledger rejects prohibited content
  - Raw fields are not re-emitted to search or vector indexes
  - stale_upsert_rejected metric increments

Given:
  - Main keyword index returns zero hits
  - Suggest index and OCR chunks still hold old copies
When:
  - Verifier evaluates the overall request
Then:
  - overallStatus = PARTIAL_EXECUTION
  - Target jobs created for suggest and OCR
  - Full deletion is not reported VERIFIED

Given:
  - Pre-deletion snapshot restored for DR
When:
  - Preparing to open search to users
Then:
  - Load effective ledger/retention/holds
  - Reconcile/de-index suppressed records
  - Test API, suggestions, and vector paths
  - Open serving only after policy gates pass
~~~

### 31.2. Test Data and Negative Probes

Prefer **synthetic docs** with fake tokens and non-existent tenant/subject refs. Use test fixtures covering old/new index generations, out-of-order CDC, OCR chunks, vector points, alias swaps, and snapshot restores; never put real customer data into CI/search logs just to test deletion.

## 32. Case Study: Removing Shipping Data from Search Indexes

A commerce system stores:

~~~text
orders(
  order_ref, tenant_ref, customer_ref,
  status, recipient_phone, delivery_address,
  delivery_note, completed_at
)

delivery_documents(
  document_ref, order_ref, tenant_ref,
  pdf_object_ref, ocr_text_ref, classification
)

search_document_mapping(
  source_asset_ref, tenant_ref,
  index_generation_ref, search_doc_ref,
  derivative_kind, source_version
)

search_deletion_decisions(
  deletion_ref, tenant_ref, source_asset_ref,
  policy_ref, decision_version, state
)

search_deletion_targets(
  deletion_ref, target_ref, action_state,
  verified_at, evidence_ref
)
~~~

### 32.1. Context

- Order Service uses application-level encryption for phone/address in the DB.
- Search indexes **orders-v3** and **orders-v4** contain old source projections with phone/address for Support.
- Notification only needs status, yet legacy events contain the full `OrderEntity`.
- PDF documents have OCR text/indexes and embeddings for internal support RAG.
- Support loses raw access to certain fields once a case closes.
- Couriers can look up completed orders if APIs skip effective assignment checks.
- Search alias reads V4; V3 still allows direct queries from a legacy dashboard.
- A V5 backfill job reads an old snapshot without deletion ledger integration.
- Autocomplete index stores prefixes from addresses/`recipientNote`.
- A V3 snapshot contains stale data; restore rehearsals omit deletion manifests.
- Certain documents carry verified preservation holds.
- The data owner decides to **stop indexing raw contacts and delete search projections past purpose**, while retaining required documents in the vault per policy.

### 32.2. Minimal Asset Graph

~~~mermaid
flowchart TD
    A[(Orders source)] --> B[Order search V3]
    A --> C[Order search V4]
    A --> D[Backfill V5 pending]
    A --> E[Suggest/Autocomplete]
    F[(Delivery PDF)] --> G[OCR text index]
    G --> H[Vector chunks / RAG]
    B --> I[Snapshot V3]
    C --> J[Search API]
    E --> J
    H --> K[Internal retrieval API]
    L[Approved deletion ledger] --> B
    L --> C
    L --> D
    L --> E
    L --> G
    L --> H
    L --> M[Restore reconciliation]
    I --> M
~~~

### 32.3. Scoped Decisions

| Asset/Representation | Decision | Notes |
| --- | --- | --- |
| DB order source | Retain/restrict per business purpose/retention | Do not delete blindly when search purpose ends |
| V3/V4 raw contact fields | Remove from searchable projection | Do not merely hide in UI |
| V5 backfill | Apply tombstones + new minimal projection | Prevent resurrection |
| Suggest index | Delete contact/address suggestions | Verify autocomplete |
| OCR text index | Delete/restrict per document scope and holds | Do not destroy retained records |
| Vector chunks | Delete stale/expired derived chunks | Requires one-source → many-chunks mapping |
| Support Search API | Read fence + field/record authorization | Block stale queries |
| Export/BI | Review separately outside search | Clearing indexes is insufficient |
| V3 snapshot | Retention/restore reconciliation | Do not falsely report backup deleted |
| External provider | Notify/request/reconcile | ACK differs from VERIFIED |

### 32.4. Implementation Runbook

1. Verify **approved decision, data owner, source/purpose, tenant, and holds**.
2. Snapshot the **asset graph** and target generations, document/chunk IDs.
3. Enable **read suppression** across relevant Search APIs, suggestions, and RAG paths.
4. Record decisions in the deletion ledger; enforce **write fences** on CDC/backfills/replays.
5. Fix producers/projections so raw contacts stop flowing to new search indexes.
6. For legacy docs, execute **delete/update/reindex** with valid methods and authority.
7. Assess whether V3 can be dropped wholesale or needs per-doc handling due to active consumers/holds.
8. Reconcile V4, V5, autocomplete, OCR, and vector collections via per-asset mappings.
9. Monitor per-target job states; handle version conflicts, retries, and partial failures.
10. Verify search queries using trusted `documentRef`s, never logging raw phone queries.
11. Test highlights, facets/counts, suggestions, semantic retrieval, and direct-index queries.
12. Review snapshot backup policies; implement a **restore gate** backed by the deletion ledger.
13. For held PDFs, preserve exact source evidence without **leaving OCR broadly searchable by default**.
14. Reconcile logs, exports, BI, and partner copies in separate disposition workflows.
15. Record per-target `VERIFIED`/`PENDING` evidence with metadata-only auditing.
16. Run a synthetic-snapshot reindex to verify zero resurrection.
17. Close requests only when scope is verified, or explicitly record `PARTIAL` and follow-up.

### 32.5. Post-Operation Evidence

~~~json
{
  "deletionRef": "DEL-SEARCH-DEMO-052",
  "scopeRef": "COMPLETED-ORDERS-DEMO",
  "decisionVersion": 5,
  "targets": [
    {
      "target": "orders-v4",
      "state": "NOT_SEARCHABLE_VERIFIED",
      "verificationMethod": "trusted_id_query_plus_field_checks"
    },
    {
      "target": "orders-v3",
      "state": "PENDING_OWNER_DECOMMISSION_REVIEW",
      "verificationMethod": null
    },
    {
      "target": "suggest-v2",
      "state": "NOT_SEARCHABLE_VERIFIED",
      "verificationMethod": "authorized_suggestion_probe"
    },
    {
      "target": "semantic-v2",
      "state": "PARTIAL",
      "verificationMethod": "chunk_mapping_reconciliation"
    },
    {
      "target": "snapshot-v3",
      "state": "RETAIN_UNDER_BACKUP_POLICY",
      "verificationMethod": "restore_gate_test_pending"
    }
  ],
  "overallState": "PARTIAL_EXECUTION"
}
~~~

Snapshots kept under valid retention are **not automatic violations**, yet require access restrictions, expiry, and restore controls. Never set overall `VERIFIED` while V3 and semantic chunks remain pending.

### 32.6. Acceptance Criteria

- All search outputs stop returning raw fields beyond purpose/permissions.
- Tombstones/ledgers prevent legacy CDC events from re-indexing prohibited data.
- V3/V4/V5 generations and aliases are governed and reconciled.
- Autocomplete, OCR, and vector search are checked individually.
- No index holding data/consumers/holds requiring retention is dropped unreviewed.
- Retained raw source data is protected rather than left broadly searchable.
- Backup snapshots/restores never re-expose removed profiles.
- Deletion workers enforce scope, idempotency, auditing, and privilege separation.
- Per-target evidence cleanly separates `NOT_SEARCHABLE` from physical disposal.
- No new raw data enters tickets, logs, or test fixtures.
- Unobservable targets are truthfully marked `PENDING`/`UNKNOWN`.

### 32.7. Learner Exercises

1. What is the difference between **delete document**, **delete index**, and **remove field**?
2. Why does removing a document from search results not prove removal from segments/snapshots?
3. If one PDF produces 30 chunks, how do you map deletion across all of them?
4. When should a deletion tombstone outlive the index document?
5. Why is stripping a field from API responses insufficient for inverted indexes?
6. If V4 is clean while V3 remains directly queryable, what is the overall status?
7. What risks arise from delete-by-query missing a tenant filter?
8. How do you block stale upserts after delete when CDC events arrive out of order?
9. Why must an old index with a hold not be dropped blindly?
10. How do you ensure a V5 reindex does not re-ingest phone numbers?
11. Does `refresh=wait_for` prove physical wipe?
12. Does deleting a keyword index automatically clear vector indexes?
13. Must snapshot restores apply deletion manifests before serving?
14. How do you verify zero hits without logging raw PII in query logs?
15. Why does a provider ACK not mean all copies were deleted?

## 33. Common Mistakes

**Mistake 1 — "DELETE returned 200 means data disappeared everywhere."**  
API responses are scoped evidence; query visibility, copy reconciliation, and restore controls are needed.

**Mistake 2 — "One zero-hit query equals secure wipe."**  
Zero hits do not prove bytes in segments, replicas, filesystems, or snapshots were physically disposed.

**Mistake 3 — "Deleting source DB cleans indexes automatically."**  
CDC/jobs can drop events or lag; verify search targets directly.

**Mistake 4 — "Just delete the current index version."**  
Legacy indexes, aliases, suggest, vectors, OCR, and direct queries may keep copies.

**Mistake 5 — "Omit field from DTO to delete from index."**  
Term dictionaries, facets, stored fields, highlights, and direct queries may still use the values.

**Mistake 6 — "Just run force merge for secure erase."**  
Compaction neither deletes snapshots nor proves storage overwrites, and can overload clusters.

**Mistake 7 — "One 404 proves system-wide deletion."**  
Could be wrong index/routing/`documentId` or simply absent on one target.

**Mistake 8 — "Drop tombstones once delete event finishes."**  
Backfills/restores can recreate data; keep active ledger fences.

**Mistake 9 — "Client-timestamp last-write-wins is enough."**  
Clocks/races/reordering allow stale updates to overwrite deletions.

**Mistake 10 — "Vectors store no plaintext so they need no deletion."**  
Vectors/chunks/metadata represent derived data requiring dedicated governance.

**Mistake 11 — "Deleting search data requires deleting source documents."**  
Documents may carry retention obligations; search access and preservation differ.

**Mistake 12 — "Encrypted backups are irrelevant."**  
Restores can bring back old docs, aliases, and grants; reconciliation is needed.

**Mistake 13 — "Dropping the whole index is easier than checking scope."**  
Dropping indexes can destroy others' data/consumers, breaking availability and preservation.

**Mistake 14 — "Job completed = all deletion verified."**  
Partial targets, stale caches, and external copies must be reported clearly.

**Mistake 15 — "Logging raw documents helps prove deletion."**  
That creates new copies; use authorized metadata/`evidenceRef`.

## 34. Delete Search Index Implementation Checklist

- **Scope:** Clearly decide document/field/cohort/whole index, tenant/subject/asset/version.
- **Authority:** Defined owner, policy, retention/hold review, approver, and separate privileges for destructive actions.
- **Inventory:** Sources, mappings, aliases, physical generations, and search representations.
- **Lineage:** Suggest/autocomplete/OCR/vectors/chunks/previews and external providers.
- **Purpose:** Is searchable data still needed? Can statuses/aggregates replace raw fields?
- **Classification:** Labels/categories/unknown conflicts handled per policy.
- **Read access:** PEP and tenant/field authorization, read fences before eventual cleanup.
- **Write access:** Tombstones/ledgers enforced across CDC, ETL, reindexes, backfills, retries.
- **IDs:** Trusted document mappings; never use raw PII as IDs or in query logs.
- **Delete by ID:** Includes all child IDs and exact targets/routing.
- **Delete by query:** Preflight tenant filters, expected scope, partial failures, throttling.
- **Delete whole index:** Approved concrete generations only; no arbitrary wildcards.
- **Aliases:** Read/write aliases, direct queries, rollovers, and migrations reconciled.
- **Visibility:** Refresh semantics understood; zero hits bound to method/scope.
- **Physical storage:** Segment merges/replicas/snapshots never mistaken for instant secure wipe.
- **Vectors/OCR:** Per-derived-asset deletion and query verification.
- **Caches:** CDNs, query caches, suggest/highlight/semantic caches handled.
- **Snapshots:** Backup retention, key access, and restore gates evaluated.
- **External:** Partner `ACK`/`APPLIED`/`VERIFIED` separated.
- **Concurrency:** Versioning, idempotency, last-write/races, and source updates.
- **Holds:** Rechecked before destructive actions; evidence preserved in exact scope.
- **Governance:** Separation of duties and blast-radius guardrails.
- **Metrics:** Time to suppress, deletion backlogs, `PENDING`, resurrected docs.
- **Audit:** Metadata-only; never log raw phones/addresses/documents.
- **Tests:** Cross-tenant, CDC ordering, alias swaps, legacy indexes, vectors, restores.
- **Evidence:** Per-target outcomes; never merge pending into verified.
- **Closure:** Scoped conclusions explicitly noting residual risks.

## 35. Summary

**Delete search index** is never as simple as calling `DELETE` on one endpoint. In distributed data systems, search can hold **stored fields, tokens, suggestions, OCR text, vector embeddings, replicas, aliases, snapshots, and third-party copies**. A document vanishing from search results does not mean data left all storage or became unrecoverable.

The practical sequence is: **verify authority and retention/hold conditions → lock asset/tenant/field/index scope and lineage → block serving via read fences → record deletion ledger/tombstones → delete or rebuild index projections per target → prevent stale CDC/backfill/reindexing → verify query visibility alongside suggest/OCR/vectors → reconcile aliases, replicas, snapshots, external copies, and restores → record evidence by assurance tier → continue handling `PENDING` or close `VERIFIED` within proven scope**.

A solid outcome must **protect search outputs immediately, prevent removed data from reappearing, and avoid destroying validly retained records**. Reporting should truthfully distinguish **delete command accepted, no longer searchable, copies reconciled, and evidenced physical disposal**, rather than collapsing everything into one checkmark.
