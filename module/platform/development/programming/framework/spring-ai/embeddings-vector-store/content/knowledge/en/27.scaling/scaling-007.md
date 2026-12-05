# Reviewing API, Starter, Configuration, and Data Changes When Upgrading Spring AI

Upgrading Spring AI can simultaneously affect source code, dependencies, Spring Boot auto-configuration mechanisms, and stored vector data. A project may compile cleanly after changing versions yet still retrieve incorrect results because the embedding model changed, metadata filters behave differently, dimensions no longer match, or the vector store initialized with a new schema. Therefore, treat an upgrade as a change across the entire embedding and retrieval pipeline.

Spring AI provides abstractions such as `EmbeddingModel`, `Document`, and `VectorStore` so applications can work across multiple model providers and vector databases. These abstractions reduce coupling to specific backends, but do not eliminate differences across library versions, starters, and vector store implementations. During an upgrade, development teams must identify exact source and target versions, review release notes step by step, verify effective runtime configuration, and evaluate data compatibility before shifting traffic.

## 1. Scoping the upgrade

Before modifying dependencies, take an inventory of the running system. Minimum scope includes:

| Area | Information to record | Why it must be checked |
|---|---|---|
| Platform | Current Java, Spring Boot, Spring Framework, Spring AI | Determine compatibility matrices and valid upgrade targets |
| Dependencies | BOM, starters, Spring AI modules declared directly or transitively | Spot legacy dependencies, version conflicts, or renamed artifacts |
| APIs | Classes, methods, builders, enums, and packages in use | Find removed, re-signed, or deprecated APIs |
| Auto-configuration | Beans created by starters, auto-configuration conditions, property namespaces | Avoid missing beans or unbound configuration |
| Models | Provider, model ID, dimensions, token limits, endpoints | Ensure embeddings and queries share a compatible vector space |
| Vector stores | Backend, schema, dimensions, metric, indexes, and metadata | Assess readability of legacy data and re-indexing needs |
| Operations | Timeouts, retries, pools, metrics, tracing, health indicators | Catch runtime behavioral shifts in production |

Record both the dependency tree and effective runtime-bound configuration. Configuration files in the repository may not reflect final values because environment variables, profiles, secret managers, or deployment flags can override defaults.

A version comparison table helps govern decisions:

| Component | Current version | Target version | Verification source |
|---|---|---|---|
| Java | Current value | Required value | Spring Boot and Spring AI compatibility matrix |
| Spring Boot | Current value | Required value | Release notes and dependency management |
| Spring AI BOM | Current value | Target value | Spring AI release notes |
| Model starter | Current artifact | Target artifact | Target version's starter catalog |
| Vector store starter | Current artifact | Target artifact | Backend docs and target version |
| Database extension/schema | Current schema | Target schema | Backend migration guide |

Do not jump across multiple major versions without reading intermediate changes. If the project runs a milestone or snapshot version, review changes from those pre-releases through the stable GA release. For each step, document changes impacting the application and how they will be verified.

## 2. Checking the BOM and starters

### 2.1. Centralizing Spring AI versions with the BOM

Spring AI modules must be managed under a single aligned release line. The BOM prevents `spring-ai-core`, model integrations, and vector store integrations from resolving to mismatched versions.

Maven example illustrating importing the BOM and declaring target-version starters:

```xml
<!-- spring-ai.version is declared in the parent POM or deployment profile -->
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>${spring-ai.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-vector-store-pgvector</artifactId>
    </dependency>
</dependencies>
```

Artifact names in the example reflect modern Spring AI GA starter conventions; cross-check the exact catalog of your target version before applying. Do not pin arbitrary versions on individual modules when the BOM already manages them. In Gradle projects, use the corresponding platform declaration to enforce the same centralized management.

### 2.2. Reviewing artifact renames

Across development phases, starter packaging can evolve. Older projects may reference module-named integration artifacts or legacy starter suffixes, while newer versions adopt unified starter naming conventions. When replacing dependencies:

1. Identify directly declared artifacts and transitively pulled artifacts.
2. Look up replacement artifacts in the exact target version's documentation.
3. Inspect what dependencies the new starter already brings in to avoid duplicate declarations.
4. Remove legacy modules after confirming no code or configuration still depends on them directly.
5. Inspect the dependency tree to catch two versions of the same module.

Do not stop after renaming dependencies just because the build succeeds. A new starter may change auto-configuration sets, bean creation conditions, and property names. Verify application startup across every profile and confirm the intended models/vector stores are created.

### 2.3. Avoid mixing BOMs and standalone versions

Auxiliary libraries such as database drivers, model vendor SDKs, or observability libraries may have independent release cycles. Identify which modules are managed by the Spring AI BOM and which must be managed independently. Do not force transitive versions via exclusions or overrides without understanding how they affect APIs used by Spring AI.

After updating the BOM/starters, capture the dependency tree before and after the upgrade. Focus on `org.springframework.ai` modules, Spring Boot autoconfigure, HTTP clients, model vendor SDKs, JDBC/drivers, and metrics libraries. If multiple BOMs manage the same dependency, verify precedence order and the final resolved version.

## 3. Reviewing Java APIs and integration points

### 3.1. Finding removed, relocated, or changed-signature APIs

API changes can appear at multiple levels:

- Packages and class names: old imports no longer exist or classes moved modules.
- Methods: parameters, return types, overloads, or generics changed.
- Builders: method names, configuration types, or default values changed.
- Enums and constants: old values renamed or removed.
- Exceptions: exception types, throw timing, or error wrapping changed.
- Lifecycle: beans auto-created, lazily initialized, or closed differently.
- Async/streaming: return types and subscription management changed.

Search for all `org.springframework.ai` imports and directly invoked Spring AI APIs. Enable compiler deprecation warnings if supported by your build. For every deprecated API, record its replacement, target migration timeline, and tests proving equivalent behavior.

### 3.2. Checking core pipeline abstractions

Within the embeddings/vector store module, critical integration points include:

| API/abstraction | Upgrade questions |
|---|---|
| `EmbeddingModel` | Has model selection, text/document embedding, batching, or dimension reporting changed? |
| `Document` | Has document construction, text access, or metadata access changed? |
| `VectorStore` | Do add, delete, similarity search, and filter methods retain identical semantics? |
| `SearchRequest` | Have builders, topK, similarity thresholds, or filter expressions changed? |
| `Filter.Expression` | Have operators, literal types, syntax, or backend mappings changed? |
| Advisor/RAG integration | Has passing retrieved documents and metadata changed? |

Example service using a common retrieval abstraction:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeSearchService {

    private final VectorStore vectorStore;

    public KnowledgeSearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> search(String query) {
        SearchRequest request = SearchRequest.builder()
                .query(query)
                .topK(5)
                .build();
        return vectorStore.similaritySearch(request);
    }
}
```

This illustrates an application-layer call flow; exact signatures must be verified against the target version. When upgrading, do not just patch imports or methods until the code compiles. Verify returned results, document ordering, similarity thresholds, filters, and empty-result handling.

### 3.3. Checking semantics, not just signatures

Two versions can keep identical method names while changing default behavior. Items to compare include:

- Default values for `topK`, similarity threshold, or filters.
- Units and direction of similarity/distance scores.
- Handling of null metadata, numeric types, strings, dates, and collections.
- Pagination, batch limits, and retries.
- Query embedding generation versus document embedding generation.
- When configuration errors surface: at startup versus on API call.

In particular, never assume scores from two backends or two versions share the same comparison direction. One backend may report higher-is-better similarity while another returns lower-is-better distance. If your application sorts or filters by score directly, re-verify that logic with tests asserting expected results.

## 4. Reviewing auto-configuration and runtime configuration

### 4.1. Checking starter-created beans

Starters may auto-configure `EmbeddingModel`, `VectorStore`, HTTP clients, and supporting beans. During an upgrade, auto-configuration conditions can shift based on classpath entries, properties, or application-defined beans.

Confirm that:

- The application has exactly one default bean per required role, or explicit qualifiers when using multiple models/stores.
- Custom beans properly cause default auto-configuration to back off under the target version's rules.
- No duplicate clients or connection pools are created unintentionally.
- `dev`/`test`/`prod` profiles each instantiate the right provider and vector store.
- Health indicators accurately reflect connectivity to dependent services.

When multiple embedding models exist, never rely on bean declaration order to pick a model. Use qualifiers or an explicit registry binding each model to its pipeline/generation. This is especially vital when running two index generations in parallel during re-embedding.

### 4.2. Comparing property namespaces and defaults

Properties can change prefixes, field names, data types, or default values. Build a mapping table between old and new configuration:

| Configuration group | What to reconcile |
|---|---|
| Model provider | API key, base URL, model ID, organization/project if applicable |
| Embedding | Model, dimensions, batch size, timeout, retry, and input limits |
| Vector store | JDBC/endpoint, schema, table/collection, initialize-schema, dimensions |
| Search | Metric, index type, topK, threshold, and filter expressions |
| HTTP client | Connect/read timeouts, proxy, TLS, connection pool |
| Observability | Metrics, tracing, log levels, health checks, and tags |

Illustrative configuration for an application using OpenAI and PGvector:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      embedding:
        options:
          model: ${EMBEDDING_MODEL}
    vectorstore:
      pgvector:
        initialize-schema: false
```

Property names and paths can vary by exact version and starter. Cross-reference configuration metadata from the exact target version rather than blindly copying old YAML. Secrets must be injected via secret managers or environment variables; never commit API keys to the repository.

Pay special attention to schema-initialization properties. If production already runs dedicated SQL migrations, enabling automatic schema initialization can cause unintended changes. Establish clear ownership over creating extensions, tables, indexes, and vector columns.

### 4.3. Verifying property binding and effective configuration

After booting the application, verify that properties bind properly to the target beans. Use configuration diagnostics or protected config endpoints in development environments. Never print secret values to logs or reports. Compare effective configuration before and after the upgrade, focusing on settings affecting data and retrieval.

## 5. Evaluating embedding and vector data compatibility

This is the highest-risk area because dependencies can upgrade cleanly while existing data becomes incompatible with the new pipeline.

### 5.1. Dimensions are not the sole compatibility criterion

Every embedding model generates vectors in its own representation space. Two models can both emit 1,024-dimensional vectors whose coordinates carry completely different meanings. Never mix vectors from two models inside the same index based solely on matching dimensions.

When changing providers, model IDs, model revisions, or preprocessing, determine whether existing vectors remain compatible with new query vectors. Without an explicit compatibility guarantee, treat it as a change requiring re-embedding of all affected data.

Record at least the following details per data generation:

- Exact provider and model ID.
- Actual dimensionality from embedding outputs.
- Version of the text normalization and chunking pipeline.
- Distance metric and vector normalization rules.
- Metadata schema version and filtering rules.
- Timestamp or version of the source data embedded.

### 5.2. Inspecting schemas on PGvector and other backends

For PGvector, inspect extensions, tables, vector column types, dimensions, indexes, and operator classes. If dimensions change, the existing vector column may reject new vectors. If the metric changes, existing indexes or operator classes may no longer apply. Metadata filters can also depend on JSON/JSONB column types, supporting indexes, and how the backend translates filter expressions to SQL.

For other backends, inspect fixed collection dimensions, distance metrics, namespace names, payload schemas, filter operators, and batch limits. Do not assume a unified `VectorStore` API means backend schemas automatically upgrade compatibly.

Pre-cutover data verification checklist:

| Item | How to verify | Expected outcome |
|---|---|---|
| Dimensions | Read config and inspect sample vectors | Matches model and schema dimensions |
| Model provenance | Cross-check manifest/index metadata | All vectors belong to the right model/generation |
| Metric | Inspect index and query configuration | Queries use the right metric and score semantics |
| Metadata | Run sample queries per filter | No missing fields or unexpected type coercions |
| Tenant scope | Execute queries across multiple tenants | Zero out-of-scope records returned |
| Counts | Reconcile documents, chunks, and vectors | Discrepancies fall within explainable bounds |
| Content | Compare checksums or sample documents | Content and versions match sources |

### 5.3. Deciding whether re-embedding is required

| Change | Likely needs re-embedding? | Recommended approach |
|---|---|---|
| Library upgrade only, same model and pipeline | Likely no | Verify APIs, schema, and retrieval on existing data |
| Switching models or providers | Usually yes | Create a new index and re-embed from canonical sources |
| Changing dimensions | Yes | Create new schema/index matching target dimensions |
| Changing chunk size or overlap | Yes | Regenerate chunks and vectors; retire old chunks by generation |
| Changing metadata schema | Depends on scope | Backfill metadata or create a new generation if filters/ACLs are affected |
| Changing metric or index type | Not necessarily | Evaluate rebuilding the index without recomputing embeddings |
| Changing parser/text normalization | Usually yes | Reprocess source documents and generate fresh vectors |

The final decision depends on the backend and scope of change. If only index structures change while vectors remain intact, rebuilding the index may suffice. If chunk contents or embedding models change, vectors must be regenerated. Separate these two workstreams in your plan to estimate time and cost accurately.

## 6. Planning a safe data upgrade

### 6.1. Using a new generation or namespace

When re-embedding or incompatible schema changes are required, build a new index alongside the existing one. The new generation's manifest should record the Spring AI version, model, dimensions, chunking, metadata schema, and source snapshot watermark. The application keeps querying the old generation while populating and validating the new generation.

Never write new vectors into an old index merely because the `add` call succeeds. The same table may accept data at the type level while retrieval breaks due to mismatched embedding spaces or metadata semantics.

### 6.2. Synchronizing data changes during backfill

Freeze a source snapshot at watermark `W0`, then capture or replay all subsequent changes via outbox/CDC. Backfill the snapshot in batches, writing vectors with deterministic IDs and recording checkpoints once the backend acknowledges writes. Apply upserts/deletes ordered by source version so stale events cannot overwrite newer data.

If a document is deleted during backfill, apply tombstones to remove vectors loaded from the snapshot. If chunking changes, remove old chunks in the new generation whenever a document updates. Do not rely on string-concatenated IDs to infer related chunks unless that relationship is formally persisted.

### 6.3. Comparing before switching queries

Run the same evaluation query suite across both generations using query embeddings appropriate to each generation. Compare Recall@K, relevance, empty-result rate, p95/p99 latency, cost, and filter behavior. For multi-tenant datasets, test large tenants, small tenants, and varied access permissions.

Flip the active pointer only when the snapshot is complete, event lag is within bounds, schemas match, authorization checks pass, and retrieval metrics meet targets. Use shadow queries or canaries to observe behavior before shifting all traffic.

## 7. Testing after upgrading

Testing must cover compile time, startup time, integration time, and data behavior.

### 7.1. Dependency and startup checks

- Build with the target BOM and starters.
- Inspect the dependency tree to confirm zero mismatched Spring AI modules remain.
- Boot the application under all primary profiles.
- Confirm `EmbeddingModel`, `VectorStore`, and required client beans are instantiated properly.
- Confirm properties bind cleanly and secrets load from secure config sources.
- Verify startup does not perform unintended schema changes.

### 7.2. API and behavioral tests

- Generate embeddings for short texts, long texts, and batches; check dimensions and input-limit errors.
- Add `Document`s, read them back, and verify IDs, text, and metadata.
- Run similarity queries with configured `topK` and thresholds.
- Test filters with string, numeric, boolean, and date metadata types where supported.
- Test delete-by-ID and delete-by-filter in an isolated test environment.
- Test timeouts, retries, rate limits, authentication failures, and provider errors.
- Confirm scores are interpreted in the right direction without breaking ranking logic.

### 7.3. Integration tests with real backends or containers

Mocking `VectorStore` helps test service flows, but cannot prove backend schema or filter compatibility. Maintain integration tests using real databases/containers or production-like test environments to verify:

- Schemas, extensions, dimensions, and indexes.
- Vector writes, updates, deletes, and queries.
- Metadata filtering and tenant isolation.
- Clean initialization from the updated configuration.
- Behavior across restarts or partially applied SQL migrations.

Keep a golden fixture containing document IDs, chunk IDs, metadata, and expected queries. Use the same fixture to compare before and after the upgrade. If retrieval results change, analyze whether the shift is intentional or a regression.

### 7.4. Regression tests for RAG

For RAG applications, test the end-to-end path from ingestion to final response:

1. Source documents parse and chunk according to expected rules.
2. Embeddings are generated using the generation's assigned model.
3. Vectors are persisted with required metadata.
4. Query embeddings are generated using the compatible model.
5. Filters, reranking, and context assembly preserve ordering and access permissions.
6. Citations/source mappings continue referencing accurate documents and chunks.
7. Zero cross-tenant data leaks into the context.

Do not compare final LLM answers alone, as LLM variance can mask retrieval bugs. Persist and compare retrieved document IDs, scores, filters, and assembled context in your test harness.

## 8. Version rollout and rollback

### 8.1. Phased rollout

A rollout plan can be broken into stages:

| Stage | Activities | Exit criteria |
|---|---|---|
| Preparation | Inventory APIs, starters, properties, schemas, and data | Change map and recovery plan ready |
| Dev/test environment | Bump BOM, update APIs and configuration | Build, startup, and basic tests pass |
| Staging | Run schema migrations, backfill, and integration tests | Data and retrieval meet thresholds |
| Shadow/canary | Compare queries across new version/generation | Zero auth errors; latency and quality meet targets |
| Production rollout | Ramp traffic incrementally | Metrics stay stable at each step |
| Completion | Hold rollback window, then retire legacy components | Data reconciliation and operations complete |

If you change Spring AI, models, and vector schemas all at once, isolating failures becomes difficult. Whenever possible, break work into independent steps: upgrade libraries with the pipeline unchanged; then update models or chunking; finally optimize indexes. When changes must ship together due to incompatibilities, document dependencies explicitly and test them as a single unit.

### 8.2. Preparing application and data rollback

Rolling back dependencies does not automatically restore altered schemas or vectors. Prepare separately:

- Previous application artifact remains deployable.
- Previous BOM/starters and configuration remain archived.
- Database migrations follow backward-compatible strategies or rehearsed restore procedures.
- Legacy vector index remains intact and queryable.
- Legacy embedding model and credentials remain available throughout the rollback window.
- Outbox/CDC pipelines can sync changes back to the old generation or replay missed events.
- Cache keys distinguish generations and refresh cleanly on route switches.

Avoid destructive schema migrations during the same rollout window if the previous application version still needs access to that schema. Apply the expand-and-contract pattern: add compatible new structures, deploy applications aware of the new structures, backfill and verify, shift traffic, and remove old structures only after the rollback window closes.

### 8.3. Rollback triggers

Define concrete thresholds prior to rollout—such as query error rate, p99 latency, anomalous empty-result rate, Recall@K regression, or tenant isolation violations. When thresholds breach, halt traffic ramps and route traffic back to the last known-good generation. If authorization errors or data leaks occur, stop the new flow immediately and handle it as a security incident.

After rolling back, retain logs and manifests for investigation. Do not delete the new generation until root cause, impact assessment, and data decisions are settled. If source data changed while the new generation was active, replay missing events into the old generation before considering rollback complete.

## 9. Spring AI upgrade review checklist

**Dependencies and APIs**

- [ ] Identified source and target versions for Java, Spring Boot, Spring Framework, and Spring AI.
- [ ] Read release notes and migration guides across every intermediate step.
- [ ] BOM manages all Spring AI modules consistently.
- [ ] Starters and artifacts cross-checked against the target version's catalog.
- [ ] No stale, duplicate, or unintentionally overridden dependencies remain.
- [ ] Deprecated APIs, packages, methods, builders, and enums reviewed.
- [ ] Semantics of search, scores, filters, batching, and exceptions verified.

**Configuration and runtime**

- [ ] Auto-configuration creates the right beans and providers.
- [ ] Property namespaces, data types, and defaults reconciled.
- [ ] `dev`/`test`/`prod` profiles all verified.
- [ ] Secrets, endpoints, timeouts, retries, and connection pools validated.
- [ ] Schema initialization and database migrations have explicit owners.
- [ ] Metrics, tracing, health indicators, and logs remain operational.

**Embeddings and data**

- [ ] Model ID, provider, dimensions, and preprocessing documented.
- [ ] Explicitly decided whether to keep old vectors, rebuild indexes, or re-embed.
- [ ] Backend schemas, metrics, indexes, and metadata filters verified.
- [ ] Tenant/owner metadata and ACLs tested.
- [ ] Snapshots, watermarks, checkpoints, tombstones, and event replay designed if backfill is needed.
- [ ] New data reconciled via counts, checksums, and sample queries.

**Testing and release**

- [ ] Build and startup tests pass on the target version.
- [ ] Integration tests run against production-equivalent backends.
- [ ] Retrieval/RAG regression tests meet thresholds.
- [ ] Shadow/canary deployments have clear metrics and halt criteria.
- [ ] Rollback plans exist for application, schema, index, and model.
- [ ] Retention window for old generations and retirement conditions defined.

## 10. Reference upgrade workflow

1. Record the exact versions and effective configuration of the running application.
2. Select the target Spring AI version based on the Java and Spring Boot compatibility matrix.
3. Read release notes/migration guides across every intermediate version and list affected APIs, starters, and properties.
4. Update the BOM and starters; inspect the dependency tree.
5. Update APIs and configuration; verify auto-configured beans across every profile.
6. Run builds, unit tests, and integration tests with real vector stores or containers.
7. Evaluate embedding models, dimensions, schemas, metrics, and metadata to decide whether re-embedding is required.
8. If data changes are required, create a new generation, backfill from snapshot, and sync incremental changes.
9. Compare retrieval quality, verify permissions, and run shadow/canary traffic.
10. Roll out incrementally, retaining the old generation and previous application version throughout the rollback window.
11. Reconcile data and metrics before retiring legacy schemas, indexes, and dependencies.

A Spring AI upgrade succeeds when both application code and stored data operate accurately on the new version. Reviewing BOM/starters controls dependencies; reviewing APIs and auto-configuration preserves runtime behavior; and checking models, dimensions, metadata, and vector schemas ensures retrieval remains meaningful. When embedding spaces or data structures must change, use a new generation with disciplined backfill, verification, cutover, and rollback workflows so the system continues serving throughout the upgrade.
