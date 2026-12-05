# Releasing a New Index and Switching Traffic with Verification

In a Retrieval-Augmented Generation (RAG) system, changing the embedding model, chunking strategy, metadata schema, or corpus can alter retrieval results. Updating an actively serving index directly risks leaving the application with mixed old and new data, incompatible vectors, or degraded retrieval quality without a safe path back.

A verified release workflow creates a new index alongside the existing one, ingests and evaluates data in an isolated environment, tests with observed traffic, and then gradually shifts requests to the new index. This deployment pattern is commonly called blue-green index deployment. The currently serving index is blue; the candidate index is green. Once green meets the criteria, the application shifts traffic to green via a controlled routing change.

In the SPRING_AI_RAG module, the index is part of the data and model contract: embedding model, dimensions, preprocessing, chunking, metadata, tenant/ACL policies, and retrieval configuration must all be compatible with one another. Releasing an index therefore requires coordinating ingestion, evaluation, application routing, observability, and a rollback plan.

## Release Goals and Scope

An index release may change one or more components:

- Document corpus or source versions.
- Parser, text normalization, chunk size, and overlap.
- Embedding model, model revision, tokenizer, or vector dimensions.
- Metadata schema, source identity, tenant ID, and ACL fields.
- Vector database collection/index, distance metric, or index parameters.
- Retrieval configuration such as filters, topK, hybrid search, and reranking.

Clearly document which changes belong to a release. Changing the corpus, embedding, chunking, and reranker all at once makes it hard to attribute improvements or regressions. For major changes, split them into smaller releases or build an evaluation baseline for each configuration.

A release is considered ready only when:

1. The index is fully built from a traceable corpus snapshot.
2. Required metadata and tenant/ACL filters are verified.
3. Retrieval evaluation meets defined thresholds.
4. End-to-end RAG evaluation does not regress beyond allowed bounds.
5. Latency, throughput, and errors stay within operational limits.
6. Traffic switching and rollback mechanisms have been tested.

## Blue-Green Architecture for RAG Indexes

~~~mermaid
flowchart TD
    S["Document sources and change log"] --> B["Build green index"]
    B --> V["Structural validation"]
    V --> E["Retrieval and RAG evaluation"]
    E --> G{"Release gates passed?"}
    G -->|"No"| H["Keep blue, fix or discard green"]
    G -->|"Yes"| W["Shadow traffic / canary"]
    W --> C{"Runtime metrics passed?"}
    C -->|"No"| R["Rollback to blue"]
    C -->|"Yes"| A["Atomic traffic cutover"]
    A --> M["Monitor green"]
    M --> D{"Regressions?"}
    D -->|"Yes"| R
    D -->|"No"| K["Keep blue during rollback window"]
    K --> X["Retire blue after expiration"]
~~~

Blue and green should be two independent collections/indexes or two separate namespaces. Both may share a VectorStore service, but they must have distinct index identifiers and must not overwrite each other's data during build.

A registry or routing configuration determines which index is currently serving. The application must read this decision consistently. If multiple instances cache configuration, use a refresh/version mechanism or a central routing service to avoid unintentionally serving part of traffic from blue and part from green.

Not all vector databases provide the same alias or atomic rename support. If the backend supports atomic alias switches, use an alias as the cutover point. Otherwise, use an index registry/configuration pointer with atomic update semantics. Alias APIs, collection management, and snapshots are provider-specific adapters; Spring AI provides vector retrieval abstractions rather than standardizing the full index lifecycle across every backend.

## Defining the Release Manifest

Before building, create a manifest describing the exact index to be released. This is metadata managed by the application/operations team, not a mandatory Spring AI schema.

~~~yaml
releaseId: rag-index-2026-11-28-01
indexName: knowledge-green-2026-11
corpusSnapshot: docs-snapshot-2026-11-28T02-00Z
embedding:
  provider: approved-embedding-provider
  model: embedding-model-v2
  revision: model-revision-17
  dimensions: 1024
preprocessing:
  parserVersion: parser-4
  normalizationVersion: normalize-3
  chunkerVersion: chunker-5
  chunkSize: 800
  chunkOverlap: 120
metadataSchemaVersion: 3
aclPolicyVersion: 5
retrievalConfigVersion: 8
expectedDocuments: 125000
expectedChunks: 642000
~~~

The values above are illustrative. In a real release, record the exact provider/model revision, dimensions, snapshot ID, timestamp, parser, chunker, and policy versions used.

The manifest makes indexes reproducible, detects two indexes sharing a name yet built from different configurations, compares evaluations across releases, and verifies that the application uses an embedding model compatible with the index. Never store credentials or sensitive data in the manifest. Each index needs an immutable manifest accessible for audits.

## Step 1: Capture a Corpus Snapshot and Consistency Point

The new index must represent a well-defined data state. If the build takes a long time while documents continue being added, modified, and deleted, the index may miss new changes or contain data from inconsistent points in time.

### Immutable Snapshot

Create a corpus snapshot at a defined watermark or timestamp and build green from that snapshot. This is easy to reproduce and works well when the data source has clear snapshots/versions. After building, apply changes occurring since the watermark via change logs or delta ingestion before cutover.

### Snapshot Plus Change Log

Record an initial watermark W0, build green from the snapshot at W0, and then replay create/update/delete events after the watermark in order. Before cutover, wait for green to catch up to a new watermark W1.

~~~mermaid
sequenceDiagram
    participant Source as Document source
    participant Log as Change log
    participant Build as Green index builder
    participant Blue as Blue index
    participant Green as Green index
    Source->>Log: Capture watermark W0
    Log->>Build: Snapshot at W0
    Build->>Green: Bulk ingest snapshot
    Source->>Log: Changes after W0
    Log->>Green: Replay create/update/delete events
    Log->>Blue: Continue normal updates
    Log->>Build: Replay until watermark W1
    Build->>Green: Apply delta through W1
~~~

Change events should contain an event ID, source ID, version, operation, and sequence/watermark. Consumers must be idempotent so replays do not create duplicates. For deletes, use tombstones or identity-based delete operations; replaying only upserts can resurrect deleted documents in green.

### Pausing Writes During the Cutover Window

For smaller systems or those allowing maintenance windows, pause ingestion briefly, finish the delta, verify the watermark, and switch traffic. This approach is simple, though it requires communication and controlling the maintenance window duration.

| Strategy | Advantages | Risks/conditions |
|---|---|---|
| Immutable snapshot | Easy to reproduce and verify | Data can become stale if build takes long |
| Snapshot + change log | Reduces staleness and supports continuous cutover | Requires event ordering, idempotency, tombstones |
| Pause writes | Simple, easy to verify consistency | Causes downtime or ingestion backlog |

Do not cut over based solely on document count. Confirm green has applied all source changes up to the published watermark.

## Step 2: Create a Separate Green Index

Create a new collection/index using the vector database's admin API. Configuration must match the manifest, especially:

- Vector dimensions.
- Distance metric.
- Metadata fields and filter data types.
- Index parameters and replication.
- Tenant/ACL fields.
- Database access permissions and encryption.

Example application-defined admin interface:

~~~java
public record IndexDefinition(
        String indexName,
        int dimensions,
        String distanceMetric,
        int metadataSchemaVersion
) {}

public interface VectorIndexAdmin {

    void create(IndexDefinition definition);

    boolean exists(String indexName);

    void delete(String indexName);

    void validateSchema(IndexDefinition definition);
}
~~~

VectorIndexAdmin is an application adapter; implement it using your vector database's API. Do not assume VectorStore provides standard methods to create, rename, or delete collections.

Before ingesting, verify green is not the currently active index and contains no data from another release. Use the release ID to name or tag the index, and persist the manifest alongside that index.

## Step 3: Build Data and Embeddings

The green build process must run the exact preprocessing and embedding configuration specified in the manifest:

1. Read the corpus snapshot.
2. Parse and normalize content.
3. Split documents into chunks per the chunker version.
4. Attach source, version, tenant, and ACL metadata.
5. Generate embeddings using the declared model/revision.
6. Batch upsert into the green index.
7. Replay changes after the snapshot watermark.
8. Record counts, errors, and completion watermark.

### Checking Embedding Compatibility

Vectors in the index must be produced by a compatible embedding model and preprocessing pipeline. Never query an index with vectors from a different model merely because the dimensions match. Two models can share dimensions yet inhabit different vector spaces.

When changing the embedding model:

- Create a new index and re-embed the entire corpus.
- Do not mix old and new vectors in the same index unless the backend and design explicitly support model partitioning.
- Update query embeddings at the same time as index routing.
- Record model revision and dimensions in the manifest.
- Evaluate Recall@K, MRR, nDCG, and latency before cutover.

### Checking Security Metadata

Every chunk must include required metadata before writing:

- tenantId assigned from a trusted source.
- Stable sourceId and source version.
- Traceable chunk locator or ID.
- Valid ACL/visibility fields.
- Effective date/freshness fields if used by queries.

Never allow a document to self-declare its tenant or read permissions. If metadata lacks tenant/ACL fields, quarantine the record or fail the build per policy; never default that document to public.

### Batching, Retries, and Idempotency

Batch ingestion should be bounded by embedding provider and vector database limits. On retry, use deterministic document IDs derived from tenant, source, version, and chunk locator to upsert the same chunk instead of creating a duplicate.

Track documents read, chunks created, embedding successes/failures, records upserted, records quarantined, delta events applied, and the final watermark. Do not mark green as ready while unresolved ingestion errors remain or counts differ without explanation.

## Step 4: Structural Validation

Before running quality evaluation, confirm the index is structurally valid.

| Check | How to verify | Pass criteria |
|---|---|---|
| Index exists | Admin API/health check | Queryable and matches release ID |
| Dimensions | Backend schema or metadata | Matches dimensions in manifest |
| Record count | Count by tenant/source | Matches expected count or discrepancy is explained |
| Required metadata | Scan or aggregate | No missing tenant/source/version/ACL fields |
| Tenant isolation | Test queries per tenant | Zero cross-tenant results |
| ACL | Test owner/non-owner principals | Returns only permitted documents |
| Source version | Compare against snapshot | No out-of-scope versions |
| Delete/tombstone | Compare against change log | Deleted records are no longer retrievable |
| Embedding errors | Job report | Unresolved errors do not exceed threshold |
| Query compatibility | Query embedding smoke test | No dimension/model mismatch |

Counts alone are not sufficient proof. An index with the expected chunk count could still be missing a critical source while containing duplicates. Reconcile counts by tenant, source, version, and sample IDs.

## Step 5: Retrieval Evaluation and End-to-End Evaluation

### Retrieval Evaluation

Use a labeled query set with defined relevant documents. Run the same test set against both blue and green.

Metrics may include:

- Recall@K: fraction of relevant evidence found in the top K.
- Precision@K: fraction of top K candidates that are genuinely relevant.
- MRR: rank position of the first relevant result.
- nDCG@K: ranking quality when relevance is graded.
- Filter correctness: number of out-of-tenant/ACL documents returned.
- Freshness: ability to retrieve the expected source version.

Do not compare only an overall average score. Slice results by tenant, question type, document source, language, and difficulty to uncover regressions in specific cohorts.

### End-to-End RAG Evaluation

Good retrieval does not guarantee good answers. Run the full pipeline with the same chat model, prompt, and generation settings if the goal is to isolate the index's impact.

Measure correctness and completeness, groundedness/faithfulness, citation accuracy and source coverage, refusal when evidence is insufficient, rate of answers containing stale info, input/output tokens, and cost per successful answer.

If a release simultaneously changes both embeddings and the chat model, maintain a baseline to isolate each change's impact or explicitly document it as a combined release.

### Release Gates

Set thresholds before viewing results, for example:

| Gate | Example condition |
|---|---|
| Structural | No missing security metadata; valid dimensions; delta caught up to watermark |
| Security | Zero cross-tenant/ACL violations |
| Retrieval | Recall@10 does not drop beyond approved threshold |
| Answer quality | Groundedness and correctness meet threshold |
| Citation | No increase in false citations or nonexistent sources |
| Performance | p95 latency within SLA |
| Reliability | Errors/timeouts below threshold |

Threshold values must be set by product/operations teams according to SLAs and risk. Do not treat illustrative examples as universal standards for every system.

## Step 6: Running Shadow Traffic

Shadow traffic sends copies of requests to green to measure behavior while returning only blue's responses to users. Ensure shadow requests cause no side effects such as writing conversations, invoking mutating tools, sending emails, or updating data.

In shadow mode:

- Run the same query and tenant/ACL principal.
- Use the same corpus policies and security filters.
- Compare only metadata, ranking, latency, and quality per a sampling plan.
- Do not log raw prompts/contexts if they contain sensitive data.
- Never allow a shadow response to be returned to the client.
- Cap concurrency and quotas to avoid overloading providers.

Shadow traffic surfaces runtime bugs and ranking differences on live traffic. However, it does not replace labeled evaluation because not every production request has ground truth.

## Step 7: Canary and Traffic Shifting

Once shadow checks pass, route a small percentage of requests to green. You can route by traffic percentage, tenant allowlist, or user cohort. Rules must be well-defined and stable throughout the measurement window.

| Stage | Green traffic | Goal |
|---|---:|---|
| Shadow | 0% response traffic | Compare runtime behavior without affecting responses |
| Canary 1 | 1% | Check critical errors and policy enforcement |
| Canary 2 | 5% | Measure latency and quality under real load |
| Canary 3 | 25% | Verify capacity and cohort differences |
| Broad rollout | 50% | Confirm stability as load increases |
| Full cutover | 100% | Green becomes the serving index |

Percentages and stage durations are illustrative. Increase traffic only after accumulating sufficient requests and observation time to catch rare, seasonal, or tenant-specific issues.

### Never Split Traffic in Ways That Break Authorization

The router only selects the index version. Tenant and ACL filters must still be built from the authenticated principal, independently of index routing. Never route tenant A to an index holding tenant B's data due to a misconfigured canary.

If running a tenant-based canary, choose tenant cohorts from a server-managed allowlist. If canarying by user/request, use a stable hash so a cohort does not bounce back and forth between blue and green during the same stage. Regardless, every request must still pass the same authorization policy.

### Routing Abstraction in Spring AI

Spring AI can use multiple VectorStore beans configured per index. Bean selection belongs in an application resolver:

~~~java
public enum IndexVersion {
    BLUE,
    GREEN
}

public record IndexRoute(
        IndexVersion version,
        String indexName,
        String releaseId
) {}

public interface ActiveIndexRegistry {
    IndexRoute currentRoute();
}

public interface VersionedVectorStoreResolver {
    org.springframework.ai.vectorstore.VectorStore resolve(
            IndexRoute route);
}
~~~

The resolver maps a route to the VectorStore configured for the corresponding collection. How collection names are configured depends on the provider starter and backend. Do not attempt to create collections by changing properties if the provider does not support runtime reconfiguration.

A retriever selecting the index per request:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

public class RoutedRetriever {

    private final ActiveIndexRegistry indexRegistry;
    private final VersionedVectorStoreResolver stores;
    private final CurrentPrincipal currentPrincipal;

    public RoutedRetriever(
            ActiveIndexRegistry indexRegistry,
            VersionedVectorStoreResolver stores,
            CurrentPrincipal currentPrincipal) {
        this.indexRegistry = indexRegistry;
        this.stores = stores;
        this.currentPrincipal = currentPrincipal;
    }

    public List<Document> retrieve(String query, int topK) {
        TenantPrincipal principal = currentPrincipal.require();
        IndexRoute route = indexRegistry.currentRoute();
        VectorStore vectorStore = stores.resolve(route);

        String filter = TenantFilter.forPrincipal(principal);
        SearchRequest request = SearchRequest.builder()
                .query(query)
                .topK(topK)
                .filterExpression(filter)
                .build();

        List<Document> documents = vectorStore.similaritySearch(request);
        TenantFilter.verify(principal, documents);
        return documents;
    }
}
~~~

TenantFilter.forPrincipal and TenantFilter.verify represent application security logic; the example separates them to emphasize that switching indexes must never bypass tenant/ACL scoping. Each request should capture an immutable IndexRoute and use it consistently throughout retrieval, reranking, and citations to avoid switching indexes mid-flight.

### Atomic Cutover

Do not update the active index through separate disjoint actions such as swapping the VectorStore, changing the embedding model, and changing cache keys in an arbitrary order. Create a release route encapsulating all compatible settings:

~~~java
public record ActiveRagRelease(
        String releaseId,
        String indexName,
        String embeddingModelId,
        int embeddingDimensions,
        String metadataSchemaVersion,
        String retrievalConfigVersion
) {}

public interface RagReleaseRegistry {
    ActiveRagRelease getActive();

    // Perform compare-and-set or atomic update in the registry.
    boolean activate(
            String expectedReleaseId,
            ActiveRagRelease nextRelease);
}
~~~

Cutover uses compare-and-set to prevent concurrent release processes from overwriting each other's decisions. If the registry does not support compare-and-set, use a transaction or a controlled lock mechanism. The new route must point to a validated index and a compatible embedding model.

With multiple application instances, ensure they all pick up the same release ID. Use a centralized registry, a versioned config store, or event invalidation. Track how many instances have adopted the new route before considering rollout complete.

## Step 8: Post-Cutover Monitoring

After shifting traffic, monitor by release ID and index version:

| Category | Metrics |
|---|---|
| Traffic | Request count by blue/green, tenant, and cohort |
| Retrieval | Candidate count, empty result rate, Recall proxy, top source distribution |
| Security | Cross-tenant/ACL violations, missing filters, authorization rejections |
| Quality | Feedback, groundedness samples, citation accuracy, refusal rate |
| Latency | Retrieval p50/p95/p99, end-to-end latency, embedding latency |
| Reliability | Errors, timeouts, retries, provider/vector DB availability |
| Cost | Embedding cost, rerank cost, model tokens, storage, and compute |
| Freshness | Applied watermark, ingestion lag, stale document count |

Dashboards must distinguish release ID, embedding model, corpus snapshot, and retrieval config. Tagging metrics solely with service name makes it hard to pinpoint which index introduced a regression.

Do not put raw document content or sensitive prompts into metric labels. Use low-cardinality labels such as release ID, provider, route stage, and error category; log tenant IDs only per observability policy and avoid excessive cardinality.

## Step 9: Controlled Rollback

If green causes severe errors, switch the active route back to blue. Rollback should be a pre-prepared pointer/alias switch, not rebuilding the old index.

Steps:

1. Halt green traffic ramp-up and confirm rollback criteria.
2. Preserve incident evidence: release ID, trace IDs, metrics, and config versions.
3. Switch the active release pointer back to blue atomically.
4. Confirm application instances have adopted the blue route.
5. Verify retrieval, ACLs, citations, and latency on blue.
6. Pause or adjust delta ingestion so the two indexes do not diverge uncontrollably.
7. Mark green as quarantined/failed; do not delete immediately.
8. Perform root cause analysis, fix, and re-release under a new release ID.

### Keeping Blue During the Rollback Window

Do not delete blue immediately after green reaches 100% traffic. Retain the old index long enough to roll back if rare bugs emerge after peak traffic, compare answers and retrieval results, recover from late-discovered data or ACL bugs, and verify downstream jobs have migrated to the new release.

While keeping blue, decide whether to keep syncing deltas or freeze blue. If you need to roll back to the latest data, blue must receive corresponding deltas; otherwise, rolling back reverts to an older corpus. If blue is frozen, the runbook must state the maximum staleness and how to catch up after reverting.

### Situations Requiring Immediate Rollback

- Any cross-tenant or ACL violation document is detected.
- Embedding dimension/model mismatch causes query failures.
- Empty results or retrieval errors spike above threshold.
- p95/p99 latency persistently exceeds SLA.
- Citations point to nonexistent sources/versions.
- Ingestion deltas are lost or event ordering cannot be recovered.
- Answer quality drops sharply on critical question categories.

For security incidents, stop green traffic immediately, record the minimum necessary security event, and investigate the scope of returned data. Do not wait for the canary observation window to finish.

## Step 10: Retiring the Old Index

Retire blue only when the rollback window has ended, green has remained stable through peak load and required operational cycles, no applications/jobs still reference blue, blue's snapshot and manifest are archived per retention policy, and data deletion approval has been granted per policy.

Before deleting, verify the index name/ID from the registry to avoid accidentally deleting the active index. Delete APIs are backend-specific operations; invoke them only after confirming the index is no longer routed. You may switch blue to read-only or archive it for a period before physical deletion.

## Sample Release Runbook

| Stage | Responsible person/team | Evidence to retain |
|---|---|---|
| Release proposal | RAG owner | Release ID, rationale, and scope of changes |
| Corpus snapshot | Data/ingestion | Snapshot ID and watermark |
| Build green | Platform/AI engineering | Job report, manifest, error count |
| Structural validation | Data/platform | Schema, counts, ACL, and tenant tests |
| Offline evaluation | AI quality | Retrieval and answer evaluation reports |
| Shadow/canary | SRE + product | Traffic split, metrics, sampled comparisons |
| Cutover | Release owner | Active release ID before/after |
| Post-release monitoring | SRE + RAG owner | Dashboards and incident records |
| Rollback/retire | Release owner | Decision log and retention evidence |

### Pre-Traffic-Shift Checklist

- [ ] Green is created independently and does not overwrite blue.
- [ ] Manifest records corpus snapshot, model revision, dimensions, and preprocessing.
- [ ] Ingestion deltas have caught up to the target watermark.
- [ ] Zero unresolved embedding/upsert errors remain.
- [ ] Tenant, source, version, and ACL metadata fields are complete.
- [ ] Vector dimensions and distance metric are correct.
- [ ] Integration tests confirm tenant isolation and document ACLs.
- [ ] Retrieval evaluation passes release gates.
- [ ] End-to-end RAG evaluation meets thresholds.
- [ ] Shadow traffic causes no side effects or overload.
- [ ] Canary routing is observable and quickly stoppable.
- [ ] Cache keys include appropriate release/index versions.
- [ ] Rollback route has been tested.
- [ ] Blue is retained for the rollback window.

### Post-Cutover Checklist

- [ ] All instances have adopted the new active release ID.
- [ ] Actual traffic split matches configuration.
- [ ] Zero security/ACL violations.
- [ ] Error rate, p95/p99, and empty result rate are within thresholds.
- [ ] Freshness watermark continues advancing.
- [ ] Citations and feedback are verified.
- [ ] Embedding, retrieval, and generation costs stay within budget.
- [ ] Decision to retire blue is recorded after the rollback window.

## Common Operational Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Rebuilding the active index directly | Users see incomplete or mixed old/new index | Independent blue-green build |
| Comparing chunk counts only | Misses bad metadata, duplicates, and retrieval regressions | Structural validation by source/tenant/version plus evaluation |
| Changing embedding model while keeping old query embeddings | Incompatible vector spaces | Route index together with model revision |
| Snapshot without a watermark | Unknown which changes were missed | Snapshot plus change log or maintenance window |
| Not replaying delete events | Deleted documents reappear | Tombstones and idempotent delta processing |
| Testing filters with mocks only | Fails to prove backend enforces ACLs | Integration tests against a real vector database |
| Unstable canary cohorts | Noisy comparisons, same user flips indexes | Stable hash or tenant allowlist |
| Cache lacks release ID | Blue results can leak into green requests | Version cache keys or controlled invalidation |
| Cutting over components separately | Index, embedding, and config drift out of sync | Activate one atomic release descriptor |
| Deleting blue right after cutover | No fast rollback path | Keep old index for the rollback window |
| Rolling back to an overly stale blue | Recent changes lost | Sync deltas or document freshness trade-off |

## Practice Summary

Safe RAG index releases require an independent candidate index, reproducible manifests, consistent snapshots, idempotent ingestion with tombstones, structural validation, retrieval/end-to-end evaluation, shadow/canary traffic, atomic cutover, and a prepared rollback. Tenant/ACL filters must remain intact across every index version; traffic shifting must never alter access permissions.

When indexes, embedding models, metadata schemas, and retrieval configs are managed as a unified release, operations teams can upgrade corpora or models while measuring impact, bounding blast radius, and reverting to a known-good version when needed. This is the foundation for maintaining quality, freshness, and reliability of a Spring AI RAG application in production.
