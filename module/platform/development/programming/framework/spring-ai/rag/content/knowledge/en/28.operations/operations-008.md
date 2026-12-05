# Rolling Back Pipeline Versions and Comparing Post-Deployment Quality

A change in a RAG pipeline can make the system faster while lowering recall, improve retrieval while breaking citation versions, or maintain offline quality while failing on production data. When an incident occurs, operations teams need to know exactly which version is serving, whether they can revert to a previously working configuration, and how to verify quality after a rollback.

Rolling back a RAG system is more complex than reverting an application build. Outcomes depend simultaneously on application code, prompts, models, embeddings, parsers, chunkers, vector indexes, metadata schemas, retrievers, rerankers, context budgets, and access policies. Reverting only code while the vector index was built with a new embedding model or dimension can leave the old version unable to read the data. Restoring the service without re-running verification suites also leaves operations unaware of whether quality has returned to a safe level.

This lesson belongs to the **Operations** chapter of the **SPRING_AI_RAG** module. The module teaches how to build Retrieval-Augmented Generation applications with Spring AI, combining document ingestion and splitting, embeddings, vector stores, retrieval, and context augmentation for language models. The content emphasizes answer quality evaluation, source citation, data protection, pipeline observability, and cost optimization.

After this lesson, learners will be able to:

- Version a RAG pipeline as a compatible set of artifacts.
- Persist manifests to reproduce deployed configurations.
- Distinguish application rollback, configuration rollback, and data/index rollback.
- Choose appropriate blue-green, canary, or version-routing strategies.
- Prepare compatibility prerequisites across embedding models, dimensions, schemas, and vector indexes.
- Define rollback triggers, decision authority, and procedures.
- Replay the same verification set before and after deployment to compare retrieval, citations, and answer quality.
- Verify post-rollback quality using benchmarks, smoke tests, and production metrics.
- Maintain audit trails, change controls, and data protection during operations.

## 1. Why Does a RAG Pipeline Need Controlled Rollback?

A RAG pipeline is not a single model. For example, a request may traverse:

```text
HTTP request
  -> query transformation
  -> query embedding
  -> vector retrieval + metadata filter
  -> deduplication / reranking
  -> context selection
  -> prompt assembly
  -> chat model generation
  -> citation validation
  -> response
```

Quality can shift whenever any component is updated:

- A new embedding model produces vectors with a different distribution, altering retrieval rankings.
- A new chunker alters chunk boundaries and evidence IDs, causing old citations to point to wrong passages.
- A new parser extracts tables or page numbers differently than before.
- The vector index is rebuilt with different dimensions or a different distance metric.
- A new reranker promotes plausible-looking passages while dropping exceptions.
- A new prompt causes the model to assert claims stronger than evidence supports.
- A new generation model alters phrasing, output schemas, or citation references.
- Metadata filter or ACL changes alter retrieval results.

When deploying a change, you must be able to answer three questions: which version ran, which components changed, and how safely the previous version can be restored. A release is rollback-capable only when its artifacts and dependent data have been prepared compatibly.

## 2. A Pipeline Version Is a Manifest, Not Just a Release Number

Assign a `pipelineVersion` to the set of configurations tested together. The manifest must record every component affecting outcomes:

| Component | Information to record |
|---|---|
| Application | Git commit, build ID, artifact digest |
| Prompt | Prompt ID, version, or checksum |
| Chat model | Provider, model ID, deployment/version, parameters |
| Embedding | Provider, model ID, dimensions, preprocessing version |
| Parser | Parser name and version |
| Chunker | Strategy, chunk size, overlap, and version |
| Vector store | Backend, schema/collection, dimensions, distance metric, index config |
| Retriever | topK, threshold, filter policy, and query transformation |
| Reranker | Model/version, candidate count, scoring policy |
| Context | Token budget, document selection, and ordering policy |
| Citation | Evidence ID format, source resolver, and validation rules |
| Security | ACL policy version, tenant filter, and data classification rules |
| Evaluation | Dataset version, corpus snapshot, and quality gate version |

Not every component needs to change simultaneously. A manifest records exactly which components were used in a pipeline release, distinguishing application changes from data or model-provider changes.

Example application-managed YAML manifest:

```yaml
pipelineVersion: rag-2026-11-28.3
createdAt: "2026-11-28T08:30:00Z"
application:
  buildId: "build-8421"
  gitCommit: "8f3a1c2"
prompt:
  id: "policy-answer"
  version: "v12"
  checksum: "sha256:..."
chatModel:
  provider: "provider-a"
  model: "chat-model-x"
  parameters:
    temperature: 0.1
    maxOutputTokens: 900
embedding:
  provider: "provider-a"
  model: "embedding-model-y"
  dimension: 1536
  preprocessingVersion: "text-normalizer-v3"
ingestion:
  parserVersion: "pdf-parser-v4"
  chunkerVersion: "semantic-chunker-v6"
vectorStore:
  backend: "pgvector"
  collection: "rag_chunks_v6"
  schemaVersion: "12"
  dimension: 1536
  distance: "COSINE_DISTANCE"
retrieval:
  topK: 20
  scoreThreshold: 0.35
  filterPolicyVersion: "tenant-acl-v5"
reranker:
  model: "reranker-v3"
  candidateCount: 20
context:
  maxTokens: 8000
  selectionPolicy: "source-aware-v2"
citation:
  resolverVersion: "citation-resolver-v4"
  validationPolicy: "claim-support-v3"
evaluation:
  datasetVersion: "rag-golden-v9"
  corpusSnapshot: "corpus-2026-11-27"
```

Values in the manifest are illustrative. Secrets, API keys, passwords, and signed URLs must never be stored in the manifest. Store only secret reference names or non-sensitive settings needed to reproduce the release.

## 3. Distinguishing Application Version, Pipeline Version, and Corpus Version

The three versions have distinct lifecycles:

| Version | Represents | Example changes |
|---|---|---|
| Application version | Application code, APIs, and orchestration | Controller fixes, retries, tool loops |
| Pipeline version | Coordinated configuration of RAG components | Changing prompts, topK, reranker, or models |
| Corpus/index version | Document snapshot, chunks, and vector index | Re-ingesting documents, changing chunker or embeddings |

A new application build can continue using older pipeline and corpus versions. Conversely, the corpus can be updated independently if schemas and embeddings remain compatible. Recording only the application version leaves operations unable to tell which model or index produced a result.

Every request should log the actual `pipelineVersion` and `corpusVersion` used. During concurrent multi-version rollouts, never infer versions from the latest release; read them from the request's routing or deployment context.

## 4. Creating Recoverable Snapshots

Before deploying, preserve the artifacts required to revert:

- Pipeline manifest and checksum.
- Immutable application image or package.
- Previous prompt version.
- Model/provider deployment identifier if the provider supports version pinning.
- Old vector collection/index or the ability to rebuild from a data snapshot.
- Schema/migration version and backward-compatibility strategy.
- Evaluation dataset and corpus snapshot used as the baseline.
- Feature flag, routing, and alert threshold configurations.
- Rollback runbook along with authorized operators.

Do not treat a configuration file on a Git branch as a complete snapshot if it references a mutable model alias, a deleted collection, or a prompt updated in a separate store.

Snapshots need appropriate retention periods and access controls. For documents containing personal or sensitive data, retaining corpus snapshots must comply with organizational retention policies, deletion rights, and legal requirements.

## 5. Rollback Is Not Always Reverting Data

Rollbacks can be grouped by type:

| Type | Action | Primary risk |
|---|---|---|
| Application rollback | Redeploy previous application build | API/configuration incompatibility |
| Prompt rollback | Point back to previous prompt version | Prompt schema may mismatch new outputs |
| Model/config rollback | Select previous model deployment and parameters | Provider may have retired the old model |
| Retrieval config rollback | Restore topK, thresholds, filters, or reranker config | May drift from current index/corpus |
| Index rollback | Route traffic back to old collection/index | Old snapshot may lack recent documents |
| Ingestion rollback | Restore chunk/source snapshot or rerun ingestion | May lose recent updates or alter citation IDs |
| Schema rollback | Downgrade database schema | Migrations may not reverse safely |

Safe rollbacks usually prefer shifting traffic back to a preserved pipeline/index version rather than trying to mutate live data backward. Do not run destructive migrations or delete old indexes right after release while reverting remains possible.

## 6. Compatibility Between Embedding Model and Vector Index

This is one of the most critical dependencies. Query vectors must be compatible with stored document vectors:

- Same dimensions.
- Same embedding model/version or a proven compatible model.
- Same preprocessing and normalization policy.
- Consistent language handling, tokenization, and truncation rules.
- Distance metric and index configuration matching the vector representation.

You cannot switch the query embedding model and immediately query old vectors simply because dimensions match. Two models producing 1,536-dimensional vectors still inhabit different embedding spaces. Similarity between new query vectors and old document vectors can become meaningless.

When changing the embedding model, you typically need to create a new collection/index and re-embed the corpus. Keep both indexes in parallel to support rollback or quality comparison before shifting traffic.

## 7. Strategy for Running Two Indexes in Parallel

For high-impact changes to embeddings, parsers, or chunkers, deploy blue-green indexes:

```mermaid
flowchart TD
    S[Source snapshot] --> I1[Ingestion pipeline v5]
    S --> I2[Ingestion pipeline v6]
    I1 --> V1[Vector index v5]
    I2 --> V2[Vector index v6]
    R[Request router] -->|stable traffic| V1
    R -->|canary traffic| V2
    V1 --> A[Answer pipeline v5]
    V2 --> B[Answer pipeline v6]
    A --> C[Quality and latency comparison]
    B --> C
    C --> D{Quality gate}
    D -->|Pass| E[Promote v6]
    D -->|Fail| F[Keep v5 / rollback]
```

Both indexes should use separate collections or namespaces. Never write vectors from two embedding models into the same vector column when dimensions or embedding spaces differ. The router picks the index matching the pipeline version.

The benefit is that rollback can simply switch routing back to the old index. The trade-off is higher storage and ingestion cost during parallel execution; a policy is needed to sync document updates across both indexes.

## 8. Syncing Documents During Blue-Green Execution

If the corpus continues changing while building the new index, the old and new indexes can diverge. Choose one of these strategies:

1. **Snapshot cutover:** freeze a corpus snapshot, build the new index from that snapshot, verify, and switch traffic. After cutover, resume ingesting new changes.
2. **Dual write:** write every source change to both old and new indexes during transition.
3. **Change log replay:** build the new index from a snapshot, then replay ingestion events emitted since the snapshot.
4. **Read shadow:** keep the old index serving users while running queries against the new index in shadow mode for comparison without returning new results to users.

Each approach carries trade-offs. Dual writes can leave one index succeeding and the other failing, requiring retries and reconciliation. Change logs require idempotent event IDs. Snapshot cutovers are simpler yet introduce a data freshness lag.

Do not delete the old index until:

- The new pipeline passes quality gates.
- Corpus freshness and document counts are verified.
- No active requests remain on the old version.
- The operational rollback window has elapsed.
- The old snapshot is archived or expires per retention policy.

## 9. Canary Deployments for RAG Pipelines

A canary routes a small share of traffic through the new pipeline before ramping up. Example:

| Stage | New traffic share | Promotion criteria |
|---|---:|---|
| Shadow | 0% user-facing; background comparison | Zero user impact, sufficient comparison data |
| Canary 1 | 1–5% | Errors, latency, citations, and quality within thresholds |
| Canary 2 | 10–25% | No regressions across question cohorts/tenants |
| Expansion | 50% | Metrics remain stable over observation window |
| Full rollout | 100% | Quality gates and operational SLOs all met |

Percentages and observation windows must fit traffic volume. At low traffic, 5% may not yield enough samples to draw conclusions. In that case, combine replay benchmarks and shadow evaluation rather than relying solely on traffic percentage.

Canary routing must preserve sticky assignment if comparing follow-up turns within the same conversation. If a conversation alternates between two pipelines, prompt/history differences make results hard to interpret. However, sticky routing must never cross authorization or tenant boundaries.

## 10. Shadow Traffic and Comparison Limits

Shadow mode sends copies of requests to the new pipeline while only the current pipeline responds to users. Shadow outputs are used to compare:

- Retrieval candidates and rankings.
- Citation IDs and sources/versions.
- Answer quality on ground-truth cases.
- Latency and token usage.
- Errors, timeouts, and stability.

Shadow requests still consume resources and can incur model costs. Cap sampling rates, strip unnecessary sensitive data, and avoid executing mutating tools. For Agentic RAG, tools during shadow runs should be read-only or run in an isolated sandbox.

Do not compare two answers via exact string matching when models can phrase responses differently. Compare claims, evidence, citations, statuses, and correctness against a rubric. Ensure both pipelines receive the identical question, corpus snapshot, and data permissions.

## 11. Quality Gates Before Promotion

Never promote a new pipeline solely because latency improved or error rates dropped. Quality gates must cover:

| Category | Metrics/conditions |
|---|---|
| Retrieval | Recall@k, MRR/nDCG, empty retrieval rate |
| Evidence | Evidence coverage, source/version correctness |
| Citation | Membership, source resolution, location validity, claim support, coverage |
| Answer | Correctness, faithfulness, relevance, completeness |
| Abstention | Unsupported answer rate and over-abstention rate |
| Conflict | Conflict detection and false resolution rate |
| Performance | p50/p95/p99, TTFT, throughput, timeouts |
| Cost | Cost/request, embedding/rerank/generation usage |
| Security | Tenant isolation, ACLs, data leakage, and prompt injection checks |

Specific thresholds must be defined by product and business owners based on risk. Never apply a single threshold uniformly across every question type. Policy or entitlement questions may demand higher citation support and source validity than exploratory content questions.

### 11.1. Example Quality Gate

An illustrative gate may require:

- Recall@5 drops by no more than 1 percentage point versus baseline.
- Citation membership and source/version validity reach 100% on mandatory benchmarks.
- Claim support rate drops no further than the approved tolerance.
- Unsupported answer rate does not increase.
- p95 latency stays within SLO.
- Cost/request stays within the release budget.
- Zero tenant isolation bugs or unauthorized citations.

This illustrates how to structure a gate, not universal default thresholds. For security issues, a single violation can justify halting rollout even if the aggregate rate is tiny.

## 12. Defining Rollback Triggers

Rollbacks need measurable triggers and clear ownership. They can be divided into:

**Technical triggers:**

- Error rate or timeouts exceed SLO.
- Vector store unreachable or queries fail on dimensions/schema.
- Continuous model/provider errors or severe rate limits.
- Application crashes, memory pressure, or exhausted connection pools.
- Migration breaks reads/writes or causes loss of availability.

**Quality triggers:**

- Recall@k or nDCG drops past quality gate thresholds.
- Invalid citation sources/versions/locations rise.
- Claim support drops or unsupported answer rate rises.
- Abnormal shifts in abstention or conflict resolution rates.
- Severe regression in a specific tenant, document group, or question category.

**Security triggers:**

- Retrieval or citations cross tenant/ACL boundaries.
- Prompt or document injection induces unauthorized behavior.
- Sensitive data appears out of scope in logs, traces, or outputs.

Security triggers may demand immediate stop without waiting for the canary window to close. For quality metrics, account for sample size and confidence before drawing conclusions.

## 13. Distinguishing Automated vs. Approved Rollback

Rollbacks can be automated for clear technical conditions with tested reversible actions, such as repeated health check failures or error rates exceeding thresholds over a sufficient sample window.

Changes affecting data, schemas, access permissions, or authoritative sources typically require an approval workflow and named owner. Never automatically delete data or downgrade schemas simply because a quality metric dipped.

The runbook should specify:

- Who is authorized to trigger rollback.
- Who verifies rollback completion.
- Rollout halt criteria.
- Pre-approved target version.
- Actions eligible for automation vs. requiring human confirmation.
- Incident notification and audit trail procedures.

## 14. Preparing for Rollback Before Deployment

Before starting rollout, verify:

1. The previous pipeline version remains deployable.
2. The previous manifest is complete with valid checksums.
3. The old index/collection still exists with required recent data.
4. The old application build is compatible with current schemas and APIs.
5. Old prompt/model versions remain accessible.
6. The router can shift traffic back to the prior version.
7. New migrations are backward-compatible or have a dedicated recovery plan.
8. Evaluation datasets and baselines can be replayed.
9. On-call operators and execution permissions are in place.
10. Runbooks, dashboards, and alerts are ready.

If any dependency cannot be reverted, document that explicitly before rollout with risk mitigations. For instance, if a model provider retired an older version, reverting to an old alias may not restore prior behavior.

## 15. Step-by-Step Rollback Procedure

A general runbook:

1. **Declare:** record incident ID, timestamp, pipeline version, and blast radius.
2. **Stop expansion:** halt ramping traffic to the new version; if a severe trigger fired, immediately shift back to the stable version.
3. **Select target:** choose the latest version that passed quality gates and remains data-compatible.
4. **Route back:** route new requests back to that application/pipeline/index version.
5. **Drain:** let in-flight requests finish or cancel per policy; never mix results from two versions in a single response.
6. **Verify health:** check endpoints, vector store, models, retrieval, and generation.
7. **Replay smoke set:** run representative queries and inspect citations.
8. **Compare quality:** check against baseline and SLO thresholds.
9. **Observe:** monitor production metrics post-rollback over a defined window.
10. **Record:** log before/after versions, trigger, actions, outcomes, and approver.

Do not immediately delete artifacts of the failed release. Retain logs and manifests for root cause investigation while complying with data policies.

## 16. Version Routing in a Spring Application

One clean pattern is maintaining a registry of versioned pipeline configs and selecting an implementation from the deployment/routing context. Example internal DTO:

```java
public record RagPipelineDescriptor(
    String pipelineVersion,
    String corpusVersion,
    String vectorCollection,
    String embeddingModelId,
    String promptVersion,
    String chatModelId
) {}
```

The orchestration service receives the descriptor selected by the router:

```java
public interface RagPipeline {
    String version();
    RagAnswer answer(RagRequest request);
}

public final class RagPipelineRouter {

    private final Map<String, RagPipeline> pipelines;

    public RagPipelineRouter(List<RagPipeline> availablePipelines) {
        this.pipelines = availablePipelines.stream()
            .collect(Collectors.toUnmodifiableMap(
                RagPipeline::version,
                Function.identity()));
    }

    public RagPipeline route(String pipelineVersion) {
        RagPipeline pipeline = pipelines.get(pipelineVersion);
        if (pipeline == null) {
            throw new IllegalArgumentException(
                "Pipeline version is not deployed: " + pipelineVersion);
        }
        return pipeline;
    }
}
```

This is an application abstraction, not a fixed Spring AI API. Each implementation can wire its own `ChatClient`, retriever, advisors, and vector store. The router must resolve versions from backend-trusted rollout config, never accepting an arbitrary user-supplied string to access internal pipelines.

In Spring Boot, properties or configuration beans can declare active versions. Avoid mutating global beans while requests are in flight; each request should retain its chosen descriptor until completion.

## 17. Managing Configuration with Properties

Example configuring two pipelines:

```yaml
rag:
  routing:
    default-version: v5
    canary-version: v6
    canary-percent: 5
  pipelines:
    v5:
      corpus-version: corpus-2026-11-20
      vector-collection: rag_chunks_v5
      embedding-model: embedding-model-old
      prompt-version: policy-answer-v11
      chat-model: chat-model-stable
    v6:
      corpus-version: corpus-2026-11-27
      vector-collection: rag_chunks_v6
      embedding-model: embedding-model-new
      prompt-version: policy-answer-v12
      chat-model: chat-model-new
```

Never store API keys in this YAML. Use a secret manager or environment binding. Validate at startup that the vector collection, embedding model, and dimensions are compatible; do not wait for the first request to uncover a mismatch.

Canary percentage should be controlled by a rollout controller or audited configuration. When rolling back, update the active version and confirm the router has genuinely stopped sending new requests to the broken version.

## 18. Migrations and Schema Compatibility

Database schemas are usually harder to roll back than application configs. A migration that drops columns or alters types can break old application code. Apply the expand-and-contract pattern:

1. **Expand:** add new columns/tables/indexes while old code continues functioning.
2. **Deploy compatible code:** new code reads both old and new schemas or writes compatibly.
3. **Backfill:** migrate data in controlled batches.
4. **Switch:** shift traffic and verify.
5. **Contract:** drop the old schema only after the rollback window closes and approval is granted.

For vector stores, changing dimensions or embedding spaces is usually safer via a new collection than altering vectors in place. Retain the old collection until the new version clears quality gates and the rollback window closes.

Never roll back a destructive migration by running an untested down-migration. You may need snapshot restoration or a forward-fix. Base the decision on data integrity, not merely whether the application boots.

## 19. Comparing Pre- and Post-Deployment Quality

After deployment or rollback, re-run the same verification suite against the same corpus snapshot when the goal is comparing pipelines. If the corpus changed, document that delta and avoid attributing all differences to the pipeline.

Comparison groups:

| Group | Metrics |
|---|---|
| Retrieval | Hit Rate@k, Recall@k, Precision@k, MRR, nDCG, empty-result rate |
| Score | Score distributions by backend, score type, and rank |
| Evidence | Evidence coverage, source/version correctness |
| Citation | Membership, source resolution, location validity, claim support, coverage |
| Answer | Correctness, faithfulness, relevance, completeness |
| Abstention/conflict | Unsupported answer rate, over-abstention, conflict detection/resolution |
| Performance | p50/p95/p99, TTFT, throughput, errors, and timeouts |
| Cost | Input/output tokens, embedding/rerank calls, cost/request |

Do not compare averages alone. Inspect distributions, difficult question slices, and high-risk cases. A regression in policy questions can easily be masked by high average scores on simple FAQs.

## 20. Keeping Comparisons Fair

For meaningful before/after comparisons, fix or explicitly record:

- Dataset version and sampling method.
- Corpus snapshot and source versions.
- Simulated user/tenant scopes in tests.
- Query text and conversation history for conversational RAG.
- Evaluation rubric and evaluator version.
- Model parameters, prompt, and output schema.
- TopK, threshold, reranker candidate count, and context budget.
- Timeouts, retries, and concurrency.

If both the embedding model and the corpus change, benchmarks measure the combined effect rather than isolating each change. To pinpoint causes, run single-variable experiments or design a comparison matrix.

### 20.1. Example Comparison Table

| Metric | Baseline v5 | Candidate v6 | Post-rollback v5 |
|---|---:|---:|---:|
| Recall@5 | 93.5% | 88.0% | 93.4% |
| nDCG@10 | 0.89 | 0.82 | 0.89 |
| Citation validity | 99.7% | 98.2% | 99.7% |
| Claim support | 95.0% | 90.5% | 94.9% |
| p95 latency | 2.8 s | 2.1 s | 2.9 s |
| Cost/request | 1.00x | 0.82x | 1.01x |

These figures are illustrative. Candidate v6 is faster and cheaper, yet retrieval and citations degraded; rolling back to v5 restored quality near baseline. Post-rollback p95 slightly exceeds baseline possibly due to production load or cache state, warranting continued observation rather than drawing conclusions from a single replay.

## 21. Statistical Evaluation and Sample Size

A handful of successful requests does not prove a rollout is safe. When comparing two versions:

- Use the same query set or equivalent stratification.
- Report the number of cases and answers evaluated.
- Check confidence intervals or bootstrap intervals for metrics where appropriate.
- For online canaries, observe long enough to cover peak hours and diverse request types.
- Stratify by question type, tenant scope, and data source.
- Do not draw conclusions from p95 when request counts are too small for stable estimates.

For small benchmarks, report per-case regressions rather than claiming statistical significance. For security metrics or unauthorized citations, do not wait for a large sample before acting on a confirmed violation.

## 22. Post-Rollback Verification

Rollback is complete once traffic shifts back to the target version and the following checks pass:

1. The router no longer sends new requests to the faulty version.
2. New requests carry the expected `pipelineVersion` and `corpusVersion`.
3. Target vector store/collection is readable and searchable.
4. Query embeddings match the selected vector index.
5. Required prompts/models and tools/advisors function properly.
6. Smoke queries retrieve expected evidence.
7. Citations resolve accurate sources, versions, and locations.
8. Tenant/ACL filters remain enforced.
9. Error rates, latency, and timeouts return within operational thresholds.
10. Post-rollback benchmark clears quality gates.

Do not check only the health endpoint. An application can report healthy while retrieval returns empty results or the citation resolver opens the wrong version.

## 23. Rolling Back When the New Pipeline Already Wrote Data

If the new pipeline already wrote vectors or metadata to the store, determine whether those writes affect the old version.

Cases:

- **Separate collection:** route back to the old collection; keep the new collection for investigation.
- **Shared collection, versioned metadata:** filter strictly by corpus/pipeline version; verify new chunks do not pollute old retrieval.
- **Shared collection, overwritten IDs:** risk of overwritten old data; requires snapshots/backups or re-ingestion from source.
- **Modified schema:** confirm old code compatibility; if incompatible, restore snapshots or forward-fix.
- **Deleted/revoked sources:** never resurrect documents against retention or deletion policies solely to roll back.

Prefer versioned index designs and write paths with idempotent IDs so rollback avoids mutating data in place. If exact recovery is impossible, state limitations clearly and choose a recovery plan approved by the data owner.

## 24. Audit Trails and Incident Management

Every promotion or rollback must record:

- Incident/change ID.
- Previous version and new version.
- Start, pause, and completion timestamps.
- Trigger or operational rationale.
- Person or automation that initiated the action.
- Artifact/manifest checksums.
- Routed index/corpus version.
- Smoke test and benchmark results.
- Before/after metrics and observation timestamps.
- Decision to hold rollback, retry rollout, or ship a hotfix.

Audit records need not contain full queries or document text. Use version IDs, trace IDs, case IDs, and aggregate metrics. If detailed investigative data must be stored, apply separate access controls and retention.

## 25. Example Runbook: Rollback After Citation Validity Drops

Suppose canary v6 lowers latency by 20% while citation validity drops from 99.7% to 97.8%, driven mainly by rising `VERSION_INVALID` and `LOCATION_INVALID`.

Procedure:

1. Stop expanding canary v6.
2. Isolate whether the bug comes from the chunker, metadata migration, or citation resolver.
3. Inspect source snapshots and chunk IDs of failing citations.
4. If v6 cannot be fixed quickly while guaranteeing source integrity, route traffic back to v5 and index v5.
5. Verify v5 query embeddings match index v5.
6. Run a smoke suite covering multi-page and multi-version citation cases.
7. Replay the benchmark to confirm citation validity, claim support, and Recall@k return within thresholds.
8. Monitor production metrics after rollback.
9. Keep v6 artifacts and failure samples in a controlled test environment to diagnose root cause.
10. Resume rollout only after fixing the bug and re-running quality gates.

Do not raise thresholds or patch citation URLs merely to make validity metrics look better. Find out why source/version/location mapping broke.

## 26. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| Rollback just means redeploying an old app build | Must restore compatible prompts, model configs, indexes, schemas, and routing |
| Identical dimensions mean compatible embeddings | Two models can produce different vector spaces even with matching dimensions |
| Reverting a model alias always restores old behavior | Provider aliases may point to changed deployments/models |
| Old indexes can be deleted right after cutover | Must retain through rollback window and verify freshness |
| A 5% canary always provides enough samples | Depends on traffic volume, request types, and observation duration |
| Lower latency means a better release | Must clear retrieval, citation, answer, and security quality gates |
| Green health checks prove RAG works properly | Requires smoke retrieval, citations, and benchmark verification |
| Benchmarks changing the corpus still compare fairly | Must pin or explicitly account for the corpus snapshot |
| Schema rollbacks always run down-migrations | Destructive migrations may require snapshots or forward-fixes |
| Keeping corpus snapshots is always allowed | Must comply with deletion rights, retention, and data classification |

## 27. Implementation Checklist

- [ ] Distinct `pipelineVersion`, `corpusVersion`, and application build ID exist.
- [ ] Manifests record models, prompts, embeddings, parsers, chunkers, indexes, retrievers, rerankers, and citation policies.
- [ ] Prior version artifacts, checksums, and configs are archived under control.
- [ ] Secrets are excluded from manifests and logs.
- [ ] Compatibility across embedding models, dimensions, and vector indexes is verified.
- [ ] Old indexes/corpora are retained long enough for rollback.
- [ ] A data synchronization strategy exists for blue-green operation.
- [ ] Canary/shadow routing avoids unintentionally mixing versions within a single conversation.
- [ ] Quality gates cover retrieval, citations, answers, performance, cost, and security.
- [ ] Rollback triggers and authorized decision makers are defined.
- [ ] Runbooks distinguish application, config, index, and schema rollbacks.
- [ ] Migrations include backward-compatibility or dedicated recovery plans.
- [ ] Post-rollback checks verify routing, indexes, embedding compatibility, ACLs, and citations.
- [ ] Same dataset/corpus snapshot is replayed to compare quality.
- [ ] Reports include sample sizes, distributions, and regressed question cohorts.
- [ ] Audit trails record promotions, rollbacks, and verification outcomes.
- [ ] Retention and deletion rights are honored when retaining snapshots.

Rolling back a RAG pipeline requires restoring a compatible combination of application, prompt, model, embedding, index, schema, retrieval, and citation policies. Version your manifests, retain snapshots and old indexes, use canary or shadow deployments to compare before promoting, and define rollback triggers covering both quality and operations. After shifting traffic back to a stable version, run smoke tests and replay the same verification suite to confirm retrieval, citations, answer quality, security, latency, and cost have returned within acceptable bounds.
