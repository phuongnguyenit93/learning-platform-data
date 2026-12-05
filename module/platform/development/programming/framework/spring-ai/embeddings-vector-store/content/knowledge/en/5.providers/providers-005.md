# Comparing Input Limits, Dimensions, and Options Across Models

Embedding models do not share the same input limits, vector dimensions, or option sets. Two models that both accept text and return vectors can still differ in per-input token limits, inputs per request, dimension selection, query/document instruction requirements, and how oversized inputs are handled. These differences directly impact chunking, VectorStore schemas, cost, and search quality.

In a Spring AI application, EmbeddingModel provides a unified contract for generating vectors, while each provider integration maps requests and options to a specific Model API. Therefore, model selection must be grounded in the exact model name, revision, or deployment alongside the published limits for the version in use. Do not infer limits from the provider name alone or from another model in the same family.

After this lesson, you will be able to:

- Distinguish per-input token limits, batch limits, and operational quotas.
- Compare fixed dimensions with configurable dimensions.
- Identify model-family-specific options and query/document roles.
- Build a model/provider comparison matrix before choosing an EmbeddingModel.
- Map model choices into Spring AI configuration and VectorStore schemas.
- Verify real-world limits, handle oversized inputs, and assess the impact of model changes.

## 1. Three Groups of Parameters to Compare

When choosing an embedding model, separate parameters into three groups. They are frequently confused with one another, yet each addresses a different concern.

### 1.1. Input Limits

Input limits describe how much content a model accepts in a single encoding pass. Verify at least:

- **Maximum tokens per input:** the longest sequence allowed after the model's tokenizer converts text into tokens.
- **Maximum inputs per request:** how many strings can be sent together in one batch.
- **Total tokens or request payload size:** a batch may hit a total token limit or JSON payload size cap even when each individual input is valid.
- **Quotas and rate limits:** requests per minute, tokens per minute, concurrency, or limits scoped by account, deployment, and region.
- **Oversized input handling:** rejected, truncated, automatically split, or throwing an error depending on the model/API.

Tokens are not synonymous with words, characters, or UTF-8 bytes. The same Vietnamese sentence can produce a different token count than an English sentence or another tokenizer's output. Never use character counts as an exact proxy for token limits.

### 1.2. Embedding Dimensions

Dimensionality is the number of components in the output vector. Some models have fixed dimensions dictated by their architecture; others let you choose output dimensions from a supported set or range.

Dimensions affect:

- The storage footprint of vector data.
- Index size and memory overhead.
- Distance computation time and query cost.
- VectorStore column types and index configuration.
- Compatibility between document vectors and query vectors.

For float32 vectors, raw vector storage requires roughly 4 bytes per dimension, excluding metadata, storage overhead, and index structures. Reducing dimensions can lower storage and compute costs, though it can also reduce representation quality. Evaluate the trade-off using real query sets.

### 1.3. Model-Specific Options

Options can alter how a model processes input or formats vectors:

- Selecting the model or deployment.
- Selecting output dimensions.
- Specifying task type or query/document role.
- Choosing embedding type or encoding format.
- Controlling how content is truncated when exceeding limits.
- Enabling/disabling normalization or adjusting inference parameters if supported.

Option names and semantics depend on the API. For example, one provider might call the document role `passage` while another uses `search_document`; one provider exposes `dimensions` while another uses `output_dimensionality`. Never assume similarly named options share identical semantics.

## 2. Distinguishing Model Limits from Service Quotas

A model may support long inputs while your account or deployment still enforces a low quota. Conversely, a high request quota does not mean a single input can be arbitrarily long.

| Limit type | Scope | Example symptom | Mitigation |
|---|---|---|---|
| Tokens/input | Single input string | Input exceeds context/token limit | Chunk or reject cleanly |
| Inputs/request | Single batch | Batch contains too many strings | Split into smaller batches |
| Tokens/request | Total batch | Combined tokens exceed payload limit | Size batches by token count, not item count alone |
| Rate limit | Account/deployment/region | HTTP 429 or throttling responses | Apply backoff, jitter, and concurrency caps |
| Quota | Plan or billing cycle | Exhausted quota or budget | Monitor usage, configure alerts, and forecast spend |
| Output dimension | Model or request | Unsupported dimension count | Pick a valid value and sync schema |

A common mistake is sizing batches solely by string count. Ten short snippets and ten long documents can differ by an order of magnitude in total tokens. Ingestion pipelines should track both item counts and estimated batch token counts.

## 3. Comparing Provider and Model Families

The table below highlights points to check across common model families. Model names serve as lookup examples; specific limits and capabilities must be verified in documentation for the exact model, revision, region, and API version before deployment. Never hardcode limit numbers in source code, as providers may revise them.

| Provider / model family | Input limits to verify | Dimensions to verify | Common options to inspect |
|---|---|---|---|
| OpenAI embeddings, e.g., text-embedding-3-small and text-embedding-3-large | Max tokens per input, inputs per request, total tokens, and project-level limits | Models have default dimensions; newer models support requesting fewer dimensions | model, dimensions, encoding format, and endpoint-supported parameters |
| Azure OpenAI embeddings | Underlying model limits, API version, deployment, region, and resource quotas | Depends on deployed model; verify dimension selection for exact model/API version | deployment name, API version, dimensions if supported, endpoint, and Azure auth |
| Google Vertex AI text embeddings | Max tokens per instance, instances per request, model limits, and project/region quotas | Default dimensions and output dimensionality if supported by model | task type, title for certain document tasks, output dimensionality, and long-input handling |
| Cohere Embed, e.g., Embed v3 or newer | Max tokens, inputs per request, and truncation rules | Model-defined dimensions; some families offer representation/format options | input_type for query/document, truncate, and embedding_types if supported |
| Amazon Titan Text Embeddings | Token limit per input, batch/invocation limits, and account/region quotas | Specific model dictates dimensions; some versions support multiple dimension levels | dimensions, normalize, or model-specific parameters where supported |
| Local models via Ollama or similar runtimes | Context/token limit per model, runtime config, memory, and concurrent requests | Usually tied to model architecture; check model tag and runtime metadata | truncate, keep-alive, runtime parameters, and model-specific options |
| Hugging Face or ONNX models | Tokenizer/model max sequence length, batch limits, and host machine resources | Usually determined by architecture and pooling; check model config | tokenizer, pooling, normalization, truncation, batch size, and execution device |

### How to Read the Comparison Table

**OpenAI and Azure OpenAI:** do not treat the two deployments as operationally identical. Azure uses deployments tied to specific API versions, regions, and resource quotas. When using an underlying model on Azure, check the actual deployment and deployed endpoint limits.

**Vertex AI:** beyond dimensions and token limits, verify whether the model expects a task type or title for specific input types. Task type can alter how embeddings are optimized for queries versus documents. Do not add a task type arbitrarily if the model does not expect one.

**Cohere:** pay close attention to input type because several models distinguish indexed content from search queries. Truncation dictates how oversized text is handled; choosing the wrong mode can silently drop critical content.

**Amazon Titan:** check the exact model version, since dimension selection and output parameters vary across versions. Quotas and request limits belong to the deployment service, not solely the model architecture.

**Ollama, Hugging Face, and ONNX:** limits can depend on runtime settings, tokenizer configuration, and host resources. For local models, throughput is also constrained by RAM/VRAM, batch size, and request concurrency.

The key takeaway is to compare models using their actual deployment configurations, not merely provider names.

## 4. Building a Project Comparison Matrix

Before choosing a model, build a matrix complete enough for development, operations, and data teams to review together. Example structure:

| Attribute | Model A | Model B | Model C |
|---|---|---|---|
| Provider and model ID | Record exact ID | Record exact ID | Record exact ID |
| Revision/API version | Record revision | Record revision | Record revision |
| Region/deployment | If applicable | If applicable | If applicable |
| Max tokens per input | Check docs | Check docs | Check docs |
| Max inputs/request | Check docs | Check docs | Check docs |
| Total tokens/request | Check docs | Check docs | Check docs |
| Rate limit/quota | Per account | Per account | Per account |
| Default dimensions | Record dimensions | Record dimensions | Record dimensions |
| Custom dimensions | Yes/no and valid values | Yes/no and valid values | Yes/no and valid values |
| Query/document task | Same or separate | Same or separate | Same or separate |
| Truncation | Reject/truncate/auto-handle | Reject/truncate/auto-handle | Reject/truncate/auto-handle |
| Key options | List | List | List |
| Pricing and usage unit | Per current pricing | Per current pricing | Per current pricing |
| Evaluation results | Recall@k, nDCG, latency | Recall@k, nDCG, latency | Recall@k, nDCG, latency |

Never populate unverified values into the matrix. If a provider does not publicly document a limit, mark it as “undisclosed” and verify via controlled testing or provider support. Record the verification date and documentation URL in the project's technical records so you know whether details are stale.

### Choosing a Model Based on Application Requirements

- **Long documents:** favor models with suitable input limits, while still chunking into semantic units so retrieval returns focused passages.
- **Many short documents:** larger batches can increase throughput, provided total tokens/request and quotas stay within bounds.
- **Large vector stores:** consider lower dimensions if supported by the model and evaluation quality remains acceptable.
- **Multilingual search:** validate quality specifically on Vietnamese and your actual target languages rather than trusting a “multilingual” label.
- **Asymmetric retrieval:** verify whether the model uses distinct tasks or input types for queries versus documents.
- **On-premises infrastructure:** account for memory, GPU/CPU, concurrency, and operational costs of local models.

## 5. Mapping Options into Spring AI

Spring AI provides `EmbeddingModel` and common option types, while individual provider integrations can expose provider-specific options. Conceptually:

~~~java
float[] vector = embeddingModel.embed(text);

List<float[]> vectors = embeddingModel.embed(
    List.of("First document", "Second document")
);
~~~

Convenience methods fit cases where you only need vectors. When you need to pass provider-specific parameters or inspect response metadata, use the request and options classes matching your configured model implementation.

The example below illustrates selecting a model and dimensions in an integration supporting those options. Exact class names, builders, and capabilities must be checked against your project's Spring AI version and provider starter:

~~~java
// Illustrative example for a provider integration supporting model and dimensions.
EmbeddingOptions options = providerEmbeddingOptions()
    .model("example-embedding-model")
    .dimensions(1024)
    .build();

EmbeddingRequest request = new EmbeddingRequest(
    List.of("Content to embed"),
    options
);

EmbeddingResponse response = embeddingModel.call(request);
~~~

This is pseudocode illustrating configuration structure, not a guarantee that every Spring AI implementation exposes identically named builders or methods. In real projects, use the exact options class of your chosen integration. If an option is unsupported by an implementation, do not pass it as if it were a universal option.

### Configuration Principles

1. Centralize provider, model ID, and revision in application configuration rather than scattering them across business code.
2. Define dimensions inside an embedding profile and reuse the exact same value across ingestion, querying, and schema definitions.
3. Enable task type, input type, truncation, or normalization only when supported by the model and recommended by documentation.
4. Document critical defaults; do not rely on implicit defaults if a default change could break your schema.
5. Validate configuration at startup or prior to ingestion to catch mismatched dimensions early.
6. Separate shared Spring AI options from provider-specific options in configuration files and runbooks.

## 6. Chunking Within Input Limits

Chunking splits documents into smaller passages before embedding. The goal is to produce self-contained, searchable units of content that fit well within model limits.

Do not set chunk size equal to the model's hard maximum limit. Overly long chunks can:

- Cover multiple topics, diluting vector focus.
- Make it harder for retrieval to pinpoint concrete evidence.
- Leave no room for titles, metadata, or instructions prepended to the input.
- Exceed limits once the model's tokenizer computes exact token counts.

Choose a target size below the hard limit, leaving headroom for supplementary text and tokenizer variance. Optimal chunk size should be evaluated against real documents and queries.

### Token Budget Example

Suppose a model's per-input limit is L tokens. The pipeline combines a title, chunk body, and instruction. The budget can be expressed as:

    tokens(title) + tokens(chunk) + tokens(instruction) <= L

Because tokenizers differ from character counts, use the model's actual tokenizer or a provider-supplied token counter whenever possible. If you only have an estimator, apply a conservative safety margin and handle provider input-rejection errors gracefully.

### Handling Oversized Text

Three common policies exist:

| Policy | How it works | Risk |
|---|---|---|
| Reject | Rejects inputs exceeding the limit | Pipeline must record and handle failed documents |
| Truncate | Drops content beyond the limit | Can lose conclusions or critical details near the end |
| Chunk | Splits into multiple valid inputs | Must preserve order, overlap, and per-chunk metadata |

For RAG systems, chunking generally enables passage-level search and preserves concrete evidence. Truncation should only be used when you understand where information may be dropped and the model/provider recommends it.

## 7. Dimensions and VectorStore Impact

Dimensions must be uniform across document vectors, query vectors, and storage schemas. When a model supports configurable dimensions, treat that selection as part of the embedding profile.

For example, a profile might record:

~~~yaml
embeddingProfile:
  id: support-search-v1
  provider: example-provider
  model: example-embedding-model
  revision: pinned-revision
  dimensions: 1024
  metric: cosine
  normalization: provider-default
  documentTask: document
  queryTask: query
  chunkingVersion: chunks-v3
~~~

The values above illustrate structure only. Replace model ID, revision, dimensions, and task settings with verified values. The normalization field should accurately describe actual behavior, even when no extra normalization step is applied.

### Choosing Dimensions

When a model supports multiple dimension sizes, compare:

- Recall@k and nDCG@k on the same evaluation dataset.
- Vector and index storage size.
- Ingestion and query latency.
- Memory required for the index in production.
- Network transfer and storage costs.

Higher dimensions do not automatically yield better retrieval. Nor do lower dimensions guarantee lower total cost if degraded quality forces higher top-k, extra reranking, or repeated queries.

### Changing Dimensions

Never change query dimensions while the store still holds document vectors at the old dimension count. If a model supports requesting a different dimension count, create a new profile/index, re-embed the corpus, and evaluate before shifting traffic.

In PostgreSQL/pgvector, vector columns typically declare an explicit dimension count. Indexes are also built with operator classes tied to the chosen metric. When changing dimensions, update schemas and indexes accordingly; do not assume changing one application parameter is enough.

## 8. Verifying Limits with Controlled Testing

Provider documentation is the primary authority for supported limits. Testing confirms how a specific configuration behaves inside your application environment.

A verification workflow:

1. Select the exact model ID, revision, deployment, and region.
2. Send a short input to verify authentication, endpoint, and response structure.
3. Verify the returned vector has the expected dimension count.
4. Gradually increase tokens per input toward the published limit.
5. Separately scale up batch item count and total batch tokens.
6. Record error codes, messages, and response times when limits are exceeded.
7. Test critical options such as dimensions, task type, or truncation.
8. Test concurrency and observe rate-limiting behavior within your provisioned quota.

Do not probe limit boundaries in production or generate excessive load beyond authorized quotas. Use a dedicated test account, deployment, or staging environment.

### Validating Responses in the Application

After each embedding call, verify:

- The number of output vectors matches the number of successful inputs per contract.
- Vectors are non-empty and match the expected dimensions.
- No NaN or infinite values appear.
- Results map accurately back to document IDs and chunk IDs.
- Model profile, dimensions, and task type are logged/recorded.
- When usage metrics are returned, aggregate them for cost tracking.

If a response is missing vectors or cannot be mapped back to inputs, do not commit partial data to the index as if the batch succeeded. Record the failure state so retries or reprocessing can run accurately.

## 9. Cost and Performance

Embedding costs are typically driven by input token volume, chosen model, call count, and provider pricing terms. For locally hosted models, costs shift to compute hardware, power, operational overhead, and maintenance effort.

Optimization tactics worth evaluating:

- Batch sensibly to reduce request overhead without exceeding token/request limits.
- Deduplicate content before embedding.
- Cache embeddings keyed by normalized content and embedding profile.
- Re-embed only documents that actually changed.
- Use lower dimensions if supported by the model without hurting target quality.
- Throttle concurrency to avoid rate limits and overload.
- Track token usage, per-model spend, and cost per indexed document.

Cache keys must include the embedding profile or all parameters that determine the vector. Never reuse a cached vector solely because text matches if the model, revision, task type, preprocessing, or dimensions changed.

## 10. Workflow for Selecting and Switching Models

When adopting a new model, teams can follow this sequence:

1. Define languages, document types, input lengths, and retrieval needs.
2. Build a comparison matrix of input limits, batch limits, dimensions, and options for candidate models.
3. Verify limits for the exact model/revision/deployment and account quotas.
4. Define a reproducible embedding profile.
5. Run pilot ingestion and verify dimensions, error behavior, throughput, and usage.
6. Evaluate retrieval using the same query set and relevance judgments.
7. Compare quality, latency, memory, index size, and total cost.
8. Build a new index and re-embed if the profile changed.
9. Shift traffic in a controlled rollout while preserving rollback capability.

Never mix vectors produced by incompatible profiles within the same search operation. If multiple models must run concurrently, partition collections/indexes and route queries by matching profile.

## Key Takeaways

- Model comparison must cover tokens per input, inputs per request, total tokens/request, quotas, and concurrency.
- Dimensions may be fixed or configurable; dimension choice affects schema, index size, memory, and retrieval quality.
- Options such as task type, input type, truncation, and encoding format depend on the specific provider and model.
- OpenAI, Azure OpenAI, Vertex AI, Cohere, Amazon Titan, and local models differ in option naming and limits.
- Spring AI provides a common contract, but does not make every provider support identical options.
- Chunking and batching must respect the model's tokenizer, per-input limit, and total request token limit.
- Caches and indexes must be tied to an embedding profile to prevent reusing vectors created under a different setup.
- When changing models or dimensions, re-evaluate retrieval and migrate data in a controlled manner.
