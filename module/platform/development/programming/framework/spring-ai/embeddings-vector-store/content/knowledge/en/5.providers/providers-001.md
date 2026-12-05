# Model Selection Criteria: Language, Data Domain, Quality, Cost, and Latency

In a Spring AI application that generates embeddings and searches with VectorStore, choosing the right embedding model directly affects which documents are retrieved, response speed, and operational cost. A model with high benchmark scores can still produce poor results if it does not handle Vietnamese well, fails to understand your system's technical terminology, or struggles with the types of queries users actually ask.

Therefore, model selection must be grounded in your application's data and goals. Evaluate language capabilities, domain fit, retrieval quality, cost, latency, and operational requirements together. Spring AI provides the **EmbeddingModel** abstraction for integrating models into your application, while **VectorStore** stores vectors alongside documents and metadata to support search. These two components must be configured and evaluated as a single unified flow.

## 1. Define the Problem Clearly Before Choosing a Model

An embedding model converts text into numeric vectors. A query vector is compared against document chunk vectors to find potentially relevant content. The quality of this step affects the entire retrieval-augmented generation (RAG) pipeline: if the necessary documents do not appear in the retrieved results, the generative model can hardly ground its answer in the right evidence.

Before comparing providers or models, clearly describe the problem:

- **Data types:** user guides, source code, support tickets, logs, internal procedures, contracts, or product data.
- **Languages:** Vietnamese, English, multiple languages, or mixed-language content within the same document.
- **Query patterns:** natural-language questions, keywords, class names, error codes, abbreviations, or versioned queries.
- **Search goals:** finding explanatory passages, code examples, intent-based documents, exact matches, or combining semantic search with keyword search.
- **Scale:** number of documents, number of chunks, queries per day, update frequency, and projected growth.
- **Operational requirements:** response time, availability, privacy, data residency, and budget.

For example, a Spring AI documentation lookup system might receive questions such as:

- “How do I configure EmbeddingModel?”
- “Why does the PGvector vector dimension not match?”
- “Which spring.ai configuration is used to connect to the model?”
- “How do I configure a PGvector index?”
- “How do I resolve a class not found error when upgrading Spring AI BOM?”

These queries require the model to handle both Vietnamese and English, Java/Spring terminology, class names, and error codes. A model that performs strongly on general-purpose text may not necessarily handle such technical queries well.

Do not start by asking “which provider is the most famous?”. The first question should be “which model retrieves the right documents most accurately on our application's real dataset and queries?”.

## 2. Distinguish Between Provider, Model, and Deployment

These three concepts are related but not identical:

| Concept | Meaning | Decision example |
|---|---|---|
| Provider | The organization supplying the API, platform, or model service | Using a cloud embedding service vs. self-hosting |
| Model | The component trained to generate vectors from text | Choosing a multilingual model vs. a single-language specialized model |
| Deployment | Where and how the model is served | Shared API, dedicated endpoint, internal server, or on-premises hardware |

A single provider may offer multiple models with different sizes, language support, input limits, and pricing tiers. The same model may also be offered through different deployment options depending on the ecosystem.

Therefore, do not choose solely based on the provider name. You need to specify the exact model ID, version or snapshot, embedding configuration, and deployment mode. These details must be stored alongside the indexing configuration so results can be reproduced later.

### 2.1. Managed Embedding Services

Managed services typically expose an API over the network. The application sends text and receives vectors.

Common advantages:

- No need to manage model-serving servers yourself.
- Quick to get started using existing infrastructure.
- The provider handles most deployment, scaling, and service updates.
- Pay-as-you-go pricing based on data volume or tokens processed.

Factors to verify:

- Which region data is sent to and how long it is retained.
- Data usage policies, encryption, access control, and data processing agreements.
- Request, token, concurrency, and batch quotas.
- Network latency from the application to the endpoint.
- Pricing structure, input limits, and model deprecation/change policies.
- Support for dedicated endpoints, private networking, or required deployment regions.

### 2.2. Self-Hosted Models

Models can be served on servers or infrastructure managed by your organization.

Potential advantages:

- Stronger control over processing location and data flow.
- Full control over compute resources, batching, caching, and upgrade schedules.
- Can be optimized for steady traffic or high-volume workloads.
- Reduced dependency on external APIs when the infrastructure is properly designed.

In return, the team must manage compute resources, model server deployment, monitoring, updates, security, scaling, and redundancy. Costs include not only GPUs or CPUs, but also operations, power, storage, engineering effort, and idle capacity.

### 2.3. Combining Multiple Models or Providers

A system might use one model for general documentation, another for domain-specific data, or a fallback service. However, each model produces its own embedding space. You cannot arbitrarily mix vectors from different models into the same index simply because they share the same dimension.

If multiple models are needed, design separate indexes or collections, store model/version metadata, and route queries to the corresponding vector space. Only compare vectors directly when a verified space alignment method is in place.

## 3. Language Capabilities

Language capability is the first criterion to verify when your data and queries include Vietnamese or multiple languages.

### 3.1. Accented and Unaccented Vietnamese

Your test set should cover:

- Vietnamese sentences with full diacritics.
- Unaccented queries typed quickly by users.
- Proper nouns, product names, and abbreviations.
- Sentences containing punctuation, numbers, version codes, and technical symbols.
- Content mixing Vietnamese and English.

For example, the phrases “cấu hình kết nối cơ sở dữ liệu”, “cau hinh ket noi co so du lieu”, and “configure database connection” can express the same intent. A suitable multilingual model must place related expressions close enough to each other in the embedding space for the task.

Do not assume all multilingual models handle Vietnamese equally well. Some models list support for many languages in marketing materials, yet actual quality varies significantly by language, sentence length, and data domain.

### 3.2. Multilingual Queries and Mixed-Language Content

In technical documentation, a passage may be written in Vietnamese while containing English class names, method names, exceptions, and configuration keys. For example:

~~~text
When calling EmbeddingModel, the application receives a vector whose dimension
does not match the PGvector dimension configuration.
~~~

The model must preserve the relationship between natural-language phrasing and original technical terms. When evaluating, build query-document pairs with varying language usage:

- Vietnamese question, English document.
- English question, Vietnamese document.
- Vietnamese question containing English class or API names.
- Queries using synonyms or phrasing that does not match the document verbatim.

This tests cross-lingual retrieval capability.

### 3.3. Abbreviations, Terminology, and Technical Identifiers

Embeddings designed for semantics may perform well on paraphrased questions, yet technical queries frequently include strings that require exact matching:

- EmbeddingModel
- VectorStore
- PGvector
- dimension
- spring-ai-bom
- NoSuchMethodError
- SQLState

Verify whether the model preserves the relationship between identifier names and their explanations. For queries requiring exact matches on error codes, API names, versions, or configuration keys, semantic search alone may not suffice. Consider hybrid search combining vector similarity with full-text or keyword search.

### 3.4. Document Language vs. Query Language

Two languages can appear on opposite sides of the search. An English document still needs to be found when a user asks in Vietnamese. If your system primarily contains Vietnamese documents, allocate a corresponding share of test cases to Vietnamese rather than relying solely on English benchmarks.

Group evaluation results by language to identify where the model is weak. A strong overall average score can hide poor Vietnamese retrieval or failing mixed-language queries.

## 4. Data Domain Fit

The data domain is the field and context described by your documents. Different domains have distinct vocabularies, structures, and conceptual relationships.

For example:

- Infrastructure docs contain service names, ports, protocols, configurations, and diagrams.
- Programming docs contain APIs, classes, code, exceptions, and library versions.
- Financial docs contain accounting terms, transaction codes, and currencies.
- Medical docs contain drug names, clinical metrics, specialized terminology, and clinical context.

A model that performs well on general text may not understand how terminology is used within a specific domain.

### 4.1. Testing Domain Terminology

Create queries containing:

- Exact terminology.
- Synonyms and abbreviations.
- Natural-language descriptions of a technical concept.
- Relationships between components and functions.
- Questions about errors or operational scenarios.

Examples in the Spring AI domain:

| Query phrasing | Target content to retrieve |
|---|---|
| “What is the BOM used for?” | Role in dependency version management |
| “vector size mismatch” | Database vector dimension constraints |
| “model that turns a question into a vector” | EmbeddingModel and query embedding |
| “search by both keywords and meaning” | Hybrid search |
| “filter by access permissions” | Metadata filters and access control |

A suitable model must retrieve relevant content even when the query does not repeat the exact wording in the document.

### 4.2. Code, Configuration, and Document Structure

If your repository contains code or configuration files, separately evaluate queries about:

- Class, method, package, and artifact names.
- YAML, XML, JSON, or properties snippets.
- Stack traces and error codes.
- Table names, column names, and SQL queries.
- Versions, release dates, and configuration parameters.

Do not strip all dots, hyphens, underscores, or special characters during preprocessing if they are part of identifiers. Nor should you assume the model's tokenizer processes every code structure the same way as prose.

In many applications, combining embeddings with a keyword index is more effective than forcing a single embedding model to handle all exact-match queries.

### 4.3. Domain Adaptation Capability

Some models are trained for general use; others are fine-tuned for specific tasks or domains. You may consider a specialized model when your data involves narrow terminology, specialized structure, or strict retrieval requirements.

Before selecting a specialized model, verify:

- The model supports the languages of your data.
- Usage terms and licensing are appropriate.
- Deployment options and integration compatibility with Spring AI.
- Update cadence and stability of model availability.
- Whether quality on your internal dataset actually outperforms a general-purpose model.

Do not assume a model labeled “domain-specific” will always perform better. Measure on real queries and compare against a baseline.

## 5. Embedding Quality and Retrieval Quality

Public benchmark scores are a useful reference, but the final decision must be based on your application's retrieval quality.

### 5.1. Building an Evaluation Dataset

A minimal evaluation dataset should contain three components:

1. **Corpus:** documents or chunks representative of real-world data.
2. **Queries:** questions that users are likely to ask.
3. **Relevance judgments:** lists of relevant chunks for each query, pre-evaluated or labeled.

For example:

| Query | Relevant document | Query type |
|---|---|---|
| “Configure embedding model in Spring AI” | EmbeddingModel configuration guide | Concept/API |
| “vector dimension mismatch” | Section on schema and dimensions | Technical error |
| “what does spring-ai-bom do?” | Section on BOM and dependency management | Exact keyword |
| “How to find documents by meaning?” | Section on vector similarity search | Cross-lingual |
| “Which doc covers filtering by access permissions?” | Metadata filter and access control section | Metadata/context |

A query can have multiple relevant chunks. Relevance labels should capture graded relevance levels if the application needs to distinguish highly useful documents from partially relevant ones.

### 5.2. Comparing Under Identical Conditions

When comparing two models, keep all other variables consistent:

- Same document set and same data version.
- Same cleaning and preprocessing strategy.
- Same chunking rules and overlap.
- Same query set and relevance judgments.
- Same top-k, metadata filters, and search configuration.
- Same metric or clearly documented appropriate metrics.
- Same load conditions and latency measurement environment.

If one model is tested with small chunks while another is tested with large chunks, the results no longer reflect embedding quality alone. You can test multiple chunking configurations after establishing a baseline, but vary one factor at a time in a controlled manner.

If a provider recommends or requires different prefixes or task instructions for queries versus documents, follow the usage guidance documented for that model. This is part of the model configuration that must be recorded in the benchmark.

### 5.3. Retrieval Evaluation Metrics

Commonly used metrics:

| Metric | Meaning | When useful |
|---|---|---|
| Recall@k | Proportion of relevant documents found in the top k results | Measuring ability not to miss evidence |
| Precision@k | Proportion of top k results that are actually relevant | Measuring noise in results |
| MRR | Evaluates the rank position of the first relevant result | When users need a good answer near the top |
| nDCG@k | Evaluates ranking while accounting for graded relevance | When relevance has multiple levels |
| Hit Rate@k | Proportion of queries with at least one relevant result in top-k | Easy-to-track baseline metric |

For example, high Recall@5 shows that many relevant documents appear in the top five results. However, if Precision@5 is low, the list may contain excessive irrelevant passages. Balance these metrics based on how your application consumes results.

Retrieval metrics do not replace end-to-end answer evaluation. In RAG, you can additionally check whether answers are grounded in retrieved documents, factual accuracy, citation quality, and abstention rate when evidence is missing.

### 5.4. Qualitative Evaluation

Beyond automated metrics, manually inspect a sample of results:

- Do the results match the intent of the question?
- Are passages containing crucial details being missed?
- Are outdated or wrong-version documents ranked too high?
- Are two closely related terms being confused?
- Is irrelevant content retrieved solely due to word overlap?
- When a question is negated or specifies strict conditions, do results preserve the proper context?

Log failures by category—for example: language errors, code identifier errors, version errors, chunking errors, metadata filter errors, or metric-related errors. Categorization helps determine whether the issue lies with the model or elsewhere in the pipeline.

### 5.5. Choosing a Baseline Before Optimizing

Start with a model that is easy to deploy, well-documented, and meets your usage requirements. Measure retrieval quality, latency, and cost for the baseline. Then test other candidates against the same evaluation suite.

A model should only be adopted if it clearly improves an important criterion—such as higher Recall@k, lower p95 latency, or lower total cost while maintaining acceptable quality.

## 6. Model Usage Costs

Embedding cost is not just the per-API-call price. Total cost depends on the volume of indexed text, query count, batching strategy, data update frequency, and operational infrastructure.

### 6.1. Document Embedding Cost

During data ingestion, applications typically split documents into chunks and generate embeddings for each chunk. If the provider charges per input token, the cost can be estimated as:

\[
C_{\text{index}} =
\frac{T_{\text{documents}}}{10^6}
\times P_{\text{input}}
\]

Where:

- \(T_{\text{documents}}\) is the total number of tokens sent for embedding.
- \(P_{\text{input}}\) is the price per million input tokens according to the applicable pricing table.
- \(C_{\text{index}}\) is the embedding cost for that indexing run.

This formula is an estimation model. Check how the provider counts tokens, currency units, regional pricing, batch pricing, free tiers, and any additional charges.

### 6.2. Query Embedding Cost

Each search may require generating an embedding for the user's question. With \(Q\) queries in a period and an average of \(t_q\) tokens per query:

\[
T_{\text{query}} = Q \times t_q
\]

The corresponding cost is:

\[
C_{\text{query}} =
\frac{Q \times t_q}{10^6}
\times P_{\text{input}}
\]

If query volume is high, query-time costs can become substantial. You can reduce costs by caching repeated queries, provided the cache key reflects both the content and embedding configuration to avoid serving stale vectors after changing models or preprocessing.

### 6.3. Total Cost to Account For

A general estimate:

\[
C_{\text{total}} =
C_{\text{index}} +
C_{\text{query}} +
C_{\text{reindex}} +
C_{\text{infrastructure}} +
C_{\text{operations}}
\]

Where:

- \(C_{\text{index}}\): cost of embedding new documents.
- \(C_{\text{query}}\): cost of embedding queries.
- \(C_{\text{reindex}}\): cost of regenerating embeddings when changing models or configuration.
- \(C_{\text{infrastructure}}\): model server, database, storage, and index infrastructure.
- \(C_{\text{operations}}\): monitoring, redundancy, maintenance, and operational staffing.

Do not compare API pricing against GPU cost based solely on a single unit rate. Calculate based on actual load, average utilization, peak load, and idle capacity.

### 6.4. Batching and Caching

If the provider supports batch embedding, the application can send multiple passages in a single request or job. Batching can reduce request overhead and increase throughput, but you need to check:

- Maximum number of inputs and total tokens per batch.
- Maximum payload size.
- Processing time and timeouts.
- Retry behavior when a batch fails.
- How to identify and handle failed items.
- Separate pricing and limits for batch APIs.

Caching can help for static content or repeated queries. The cache key should include at least the normalized text, model ID/version, and any options affecting the embedding. When switching models, ensure you do not return vectors generated by the old model.

### 6.5. Vector Storage and Search Costs

Embedding dimensions affect vector storage size and index structures. A model with larger vectors can increase memory usage, storage, and search cost. However, choosing lower-dimensional vectors solely to save database resources can degrade retrieval quality.

Evaluate total cost per successful query or per accurately retrieved document, rather than merely comparing the price of generating a single vector.

## 7. Latency and Processing Capacity

Latency is the time from when the application sends an embedding request until it receives the vector. In a retrieval flow, this latency adds to vector search time and other processing steps.

### 7.1. Latency Breakdown

Retrieval response time can be broken down as:

\[
L_{\text{total}} =
L_{\text{embedding}} +
L_{\text{vector-search}} +
L_{\text{filter}} +
L_{\text{application}}
\]

This is a conceptual model; some steps may run in parallel or be combined inside the backend. \(L_{\text{embedding}}\) typically includes:

- Input preparation and tokenization time.
- Network and TLS handshake/transfer time.
- Provider queue wait time.
- Embedding computation time.
- Serialization and vector transfer back to the application.

If retrieval is slow, measure each component separately to pinpoint whether the bottleneck lies in the model endpoint, network, vector database, or application code.

### 7.2. Measuring p50, p95, and p99

Do not measure only the average latency. Record:

- **p50:** half of requests have latency less than or equal to this value.
- **p95:** 95% of requests complete at or below this value.
- **p99:** reflects the slowest requests and tail-latency scenarios.

For example, a good p50 paired with a very high p99 may indicate provider queuing under load, concurrency limits, or unstable networking.

Measure under varied conditions:

- Single requests and concurrent load.
- Short and long texts.
- Small batches and large batches.
- Normal load and peak load.
- Cold calls after idle periods vs. subsequent calls.
- From the same actual deployment region as the application.

### 7.3. Throughput and Concurrency

Throughput is the number of texts or tokens processed per unit of time. Concurrency is the number of requests processed simultaneously.

Providers may enforce limits on requests per minute, tokens per minute, or concurrent jobs. Exceeding quotas can trigger rate-limit errors or require waiting for retries.

When designing ingestion:

- Size batches appropriately for provider limits.
- Limit the number of concurrent requests.
- Apply retries with exponential backoff and jitter for transient errors.
- Do not retry indefinitely on authentication errors or invalid requests.
- Monitor queue length and wait times.
- Support resuming from a checkpoint when large ingestion jobs are interrupted.

When designing query-time flows, prioritize latency bounds appropriate for user experience. Do not make a single request wait too long simply because a batch is overly large.

## 8. Technical Constraints to Compare

Beyond language, quality, cost, and latency, examine the technical characteristics of each model.

| Attribute | Question to answer | Impact |
|---|---|---|
| Dimension | How many dimensions does the vector have? Is it configurable? | VectorStore schema and storage |
| Input limit | How many tokens can a single input accept at most? | Chunking and batching |
| Batch limit | How many texts can a single request accept at most? | Ingestion throughput |
| Output type | What numeric type is returned for the vector? | Memory and data conversion |
| Normalization | Are vectors normalized? | Metric and ranking |
| Query/document mode | Are separate prefixes or task types used for query vs. document? | Consistent vector generation |
| Rate limit | What request/token/concurrency limits apply? | Load throttling and retries |
| Version policy | Is the model ID pinned, or can aliases change? | Reproducibility and reindexing |
| Availability | Are there SLAs, failover regions, or backup endpoints? | Service availability |
| License/terms | Do the terms allow the intended use case? | Organizational usability |

### 8.1. Dimensions and VectorStore Compatibility

A VectorStore typically needs to know the vector dimensionality. If a model returns 1,024-dimensional vectors while the collection was created for 1,536 dimensions, write or query operations can fail.

Even if two models both produce 1,024-dimensional vectors, their vectors are not automatically compatible. Equal dimensionality is only a shape condition; it does not guarantee a shared semantic coordinate system.

When changing a model or dimension:

1. Record the old model ID and configuration.
2. Create a new schema or collection if needed.
3. Re-generate embeddings for documents using the new model.
4. Evaluate retrieval on the labeled query set.
5. Shift traffic after confirming quality.
6. Keep a rollback plan pointing to the old index during transition.

### 8.2. Input Length Limits

Long documents must be split into chunks before embedding if they exceed input limits. However, chunks that are too small can lose context, while chunks that are too large can span multiple topics and dilute vector focus.

Check the actual token limit of the model and test various chunk size and overlap settings. Token count does not necessarily equal word count or character count, as tokenizers differ across models.

### 8.3. Prefixes and Task Types

Some models recommend or require different representations for queries and documents—such as task-specific prefixes or explicit task types. Ignoring these guidelines can degrade retrieval quality.

Document exactly how embeddings are generated on each side. When switching providers, do not reuse prefixes from the old model unless the new model's documentation recommends them.

### 8.4. Metrics and Normalization

Cosine similarity, dot product, and Euclidean distance can yield different rankings depending on vector properties. Determine whether the model normalizes its output vectors, then configure the VectorStore metric accordingly.

Similarity scores or distance values from two different models are not necessarily on the same scale. Do not carry over a threshold verbatim from an old model to a new one without recalibrating against evaluation data.

## 9. Security, Privacy, and Provider Reliability

Text sent to an embedding endpoint may contain internal information, customer data, or proprietary technical details. Before choosing a provider, verify how data is handled.

Questions to answer:

- In which country or region is data processed?
- Does the provider retain requests and outputs? For how long?
- Is data used to train or improve services?
- Are zero-data-retention options or private endpoints available?
- Is data encrypted in transit and at rest?
- Are authentication, authorization, audit logging, and secret management supported?
- Does it satisfy internal policies and organizational contractual obligations?

For sensitive data, you may need to strip or mask personally identifiable information before embedding. However, masking must be evaluated carefully as it can remove context needed for retrieval.

Also note that embeddings are not inherently harmless. Vectors can leak information about original content under certain analytical or inversion/inference attacks. Therefore, vector stores must enforce access controls and protections comparable to the underlying data they represent.

For service reliability, examine SLAs, maintenance windows, quota limits, error reporting mechanisms, failover regions, and model lifecycle policies. An endpoint with strong quality that frequently hits rate limits or fails data residency rules may be unsuitable for production.

## 10. Integrating and Managing Models via Spring AI

Spring AI provides the EmbeddingModel abstraction so applications can interact with embedding models through a unified interface. Provider integrations can supply corresponding beans via starters and auto-configuration.

General flow:

~~~text
              Document content
                     |
                     v
              Document / Chunk
                     |
                     v
                EmbeddingModel
                     |
                     v
              Numeric vector
                     |
                     v
                 VectorStore
                     |
                     v
            Index with metadata


                Query text
                     |
                     v
                EmbeddingModel
                     |
                     v
               Query vector
                     |
                     v
                 VectorStore
                     |
                     v
          Top-k relevant documents
~~~

An application can inject EmbeddingModel to generate vectors and use VectorStore to add or search documents. Example checking output dimensions:

~~~java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.stereotype.Component;

@Component
public class EmbeddingModelProbe {

    private final EmbeddingModel embeddingModel;

    public EmbeddingModelProbe(EmbeddingModel embeddingModel) {
        this.embeddingModel = embeddingModel;
    }

    public int inspectDimension(String sampleText) {
        float[] vector = embeddingModel.embed(sampleText);

        if (vector == null || vector.length == 0) {
            throw new IllegalStateException(
                "Embedding model returned an empty vector"
            );
        }

        return vector.length;
    }
}
~~~

This example verifies that a vector is produced and inspects its actual dimension. It does not evaluate semantic quality. To evaluate a model, send a set of queries and labeled documents, then compare retrieval results in VectorStore.

### 10.1. Keeping Model Configuration Reproducible

Store the following details alongside your data or index version:

- Provider and model ID.
- Model version or snapshot if provided by the provider.
- Output dimension.
- Query/document prefix or task type settings.
- Normalization rules.
- Preprocessing and chunking version.
- Search metric and index configuration.
- Embedding generation timestamp and pipeline version ID.

This information helps investigate shifts in retrieval quality and determine whether re-embedding is required.

### 10.2. Separating Configuration from Source Code

API keys, endpoints, and environment-specific settings should be placed in environment variables or a secret manager per the provider integration's guidelines. Never commit keys to source control or log requests containing sensitive data.

Specific configurations vary by provider. Use the exact properties and options documented for the running version of Spring AI. Do not copy property names from another integration merely because both implement EmbeddingModel.

### 10.3. Switching Providers or Models

The EmbeddingModel abstraction reduces coupling to provider-specific APIs in application code, but it does not make vectors from different models compatible.

When switching providers:

- Verify the new model supports your languages and data domain.
- Re-run your benchmark on the same evaluation dataset.
- Check dimension, input limits, normalization, and task mode.
- Estimate the cost of re-generating all vectors.
- Create a new index if the embedding space changes.
- Switch query traffic to the new model only when query vectors and document vectors are generated in the same compatible space.

## 11. Model Benchmarking and Selection Workflow

You can follow this controlled process:

### Step 1: Define Minimum Requirements

Document languages, data domain, document count, query volume, cost limits, target latency, dimensions, and security requirements. These serve as hard filters to eliminate unsuitable candidates.

### Step 2: Shortlist Several Candidates

Select a few models representing different options: multilingual models, domain-specialized models, managed models, and self-hosted models where appropriate. Record exact model IDs, versions, providers, and usage terms.

### Step 3: Prepare a Labeled Corpus and Queries

Sample real documents, ensuring coverage across content types and languages. Create representative user queries, including difficult cases, abbreviations, API names, error codes, and paraphrased questions. Label relevant documents before running the benchmark.

### Step 4: Index Data for Each Candidate

Each candidate needs an index matching its embedding space. Keep the corpus, chunking, metadata, and filtering rules identical for a fair comparison.

### Step 5: Measure Retrieval Quality

Run the same query set and record Recall@k, Precision@k, MRR, or nDCG. Manually inspect failure cases to diagnose root causes. Where needed, break down evaluation by language, domain, code queries, and error queries.

### Step 6: Measure Cost and Performance

Record tokens processed, ingestion cost, query cost, throughput, p50, p95, p99, error rates, and infrastructure utilization. Measure under load close to production.

### Step 7: Assess Operational Readiness

Verify data residency, security, SLAs, quotas, retry behavior, scalability, and model upgrade procedures. A model with high retrieval scores that violates data or operational requirements must be disqualified.

### Step 8: Decide and Document the Selection

Choose the model that meets minimum quality thresholds with acceptable total cost, latency, and risk. Document the rationale, benchmark results, known limitations, and conditions that trigger re-evaluation.

## 12. Candidate Comparison Matrix

Use the following table to summarize benchmark results. Do not fill in scores by intuition; every entry should come from concrete measurements or evaluations.

| Criterion | Candidate A | Candidate B | Candidate C |
|---|---|---|---|
| Language | Test results | Test results | Test results |
| Data domain | Test results | Test results | Test results |
| Recall@k | Measured | Measured | Measured |
| Precision@k | Measured | Measured | Measured |
| MRR / nDCG | Measured | Measured | Measured |
| Dimension | Per model spec | Per model spec | Per model spec |
| Input limit | Per model spec | Per model spec | Per model spec |
| Ingestion cost | Calculated for load | Calculated for load | Calculated for load |
| Query cost | Calculated for load | Calculated for load | Calculated for load |
| Latency p95 | Measured | Measured | Measured |
| Throughput | Measured | Measured | Measured |
| Data residency | Per contract | Per contract | Per contract |
| Operations | Assessed | Assessed | Assessed |

If you need a composite score, weight criteria according to application priorities. For instance, an internal lookup system handling sensitive technical data may prioritize Vietnamese quality, exact identifier queries, and data residency. A high-traffic public lookup app may care more about p95 latency, throughput, and total cost.

Do not let a single composite score mask mandatory requirements. If a provider fails security rules, a high retrieval score does not make it a valid candidate.

## 13. Decision Example for a Spring AI Documentation System

Suppose an application manages documentation on Java, Spring Boot, Spring AI, PostgreSQL, and infrastructure operations. Users ask primarily in Vietnamese, while documents contain many English API names and configuration snippets.

The team can build a test suite containing:

- Accented and unaccented Vietnamese questions.
- English questions on the same topics.
- Queries containing EmbeddingModel, VectorStore, PGvector, and artifact names.
- Error code and exception message queries.
- Paraphrased questions that do not share keywords with the documents.
- Queries requesting specific versions or configurations.

Then compare candidates on the same corpus and chunking setup. If one model achieves good Recall@10 but frequently ranks wrong-version documents at the top, inspect relevance ranking and combine metadata/version filters. If a model handles natural questions well but struggles with class names and error codes, pair keyword search with vector search.

When quality results are comparable, compare cost at expected query volume, p95 at peak load, quota limits, and security compliance. Select the configuration meeting mandatory thresholds, then record the model ID, dimension, metric, and pipeline version.

This example shows that choosing an embedding model does not end once the API call works. The model must fit your language, data, and query patterns while performing reliably across the entire Spring AI and VectorStore pipeline.

## 14. Common Mistakes When Selecting a Model

### 14.1. Choosing Based on Leaderboards Without Internal Data

Public benchmarks help screen candidates, but they do not fully represent Vietnamese text, internal documentation, or your system's technical queries. Always validate with your application's own evaluation set.

### 14.2. Evaluating Only with a Few Easy Questions

A handful of common queries fail to capture hard cases such as abbreviations, code identifiers, multilingual content, or conditional questions. Evaluation sets must be diverse and include hard negatives.

### 14.3. Looking Only at Recall or Only at Cost

High recall can come with excessive noisy results. Low API pricing can come with high latency or poor quality, forcing you to raise top-k and pay more in downstream steps. Evaluate quality, cost, and latency together.

### 14.4. Comparing Models Under Different Chunking Settings

Chunk size, overlap, and preprocessing strongly affect retrieval. Changing both the model and chunking at once makes it hard to tell what caused the difference. Establish a baseline and vary one factor at a time.

### 14.5. Assuming Same Dimension Means Shared Vector Space

Two models can output vectors with the same dimension yet operate in different coordinate systems. Mixing vectors or querying across two models skews search results. Keep both documents and queries on compatible models and settings.

### 14.6. Not Re-evaluating After Provider Model Updates

An alias can point to a newer model version according to provider policy. If vectors are generated at different times with different versions, quality and consistency can drift. Pin model versions whenever possible and periodically re-run benchmarks.

### 14.7. Ignoring Re-embedding Costs

Switching models may require regenerating vectors for the entire corpus. With millions of chunks, re-indexing cost and time can exceed monthly query costs. Factor re-embedding into total cost of ownership.

### 14.8. Applying One Similarity Threshold Across All Models

Similarity scores and distance distributions depend on the model, normalization, and metric. When changing models, recalibrate thresholds and top-k using a new evaluation set.

## 15. Monitoring Quality in Production

Pre-deployment benchmarks reflect only a single point in time. Data and user behavior evolve over time.

Track the following:

- Rate of queries returning no useful results.
- Rate at which users open or select retrieved results.
- Result quality feedback if collected by the product.
- Embedding and vector search latency p50/p95/p99.
- Provider error rates, timeouts, rate limits, and retries.
- Cost broken down by token count, query volume, and ingested documents.
- Number of new documents, re-generated vectors, and index age.
- Quality disparities across languages or content categories.

Protect sensitive data when logging. Avoid storing verbatim queries or sensitive documents without a proper basis and policy. You can log model ID, dimension, latency, token count, and anonymized query IDs for operations.

When quality degrades, distinguish among root causes: provider model updates, corpus changes, chunking changes, misconfigured metadata filters, stale indexes, embedding generation errors, or shifting query distributions. Only upgrade a model when there is evidence that the new model resolves the issue.

## 16. Key Takeaways

- Choose an embedding model based on your application's real data and queries, not merely provider reputation or leaderboards.
- Specifically verify performance on Vietnamese, multilingual content, domain terminology, code identifiers, and error codes.
- Evaluate retrieval using a corpus, queries, and relevance judgments; combine Recall@k, Precision@k, MRR, or nDCG with manual inspection.
- Compare candidates under identical chunking, preprocessing, metadata filtering, top-k, and load conditions.
- Account for total costs including ingestion, querying, re-embedding, infrastructure, and operations.
- Measure p50/p95/p99 latency, throughput, concurrency, and error rates under realistic load.
- Check dimensions, input limits, batch limits, normalization, prefixes/task types, rate limits, and data policies.
- In Spring AI, EmbeddingModel generates vectors and VectorStore stores/retrieves them; document embeddings and query embeddings must reside in the same compatible space.
- When changing models or versions that alter the embedding space, rebuild the index and re-evaluate thresholds, metrics, and retrieval quality.
- Record model IDs/versions and pipeline configurations to ensure reproducibility, monitoring, and controlled upgrades.
