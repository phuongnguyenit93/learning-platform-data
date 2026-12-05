# Separating Answer Generation, Embedding, Tool, and Evaluation Costs

## 1. An AI Answer Has Multiple Cost Sources

A Spring AI request may look like a single API call from the user's perspective, but internally it can execute multiple operations with separate bills and resources:

- Calling `ChatModel` one or more times to plan, invoke tools, and generate the answer.
- Generating embeddings for the query, or for documents in an earlier ingestion pipeline.
- Querying the `VectorStore`, reading data, reranking, or retrieving documents from the storage backend.
- Executing tools that call business APIs, third-party services, databases, or compute.
- Running evaluators, LLM-as-a-judge, fact checkers, or relevance evaluation models.
- Sending telemetry, storing traces, metrics, logs, and evaluation results.
- Consuming CPU, RAM, GPU, network, storage, and shared infrastructure components.

If everything is lumped into a single "cost per answer" number, the team will struggle to tell whether costs increased because the model generated longer outputs, retrieval became more expensive, tools retried, the evaluator ran extra passes, or infrastructure was overloaded.

In the `SPRING_AI_EVALUATION_OBSERVABILITY` module, separating costs helps compare prompts, models, retrieval pipelines, and tool policies against the same dataset. Every change needs to be evaluated simultaneously on quality, latency, and cost.

**Principle:** measure by the activity that generates the cost, then allocate to the request, case, attempt, evaluation run, tenant, or pipeline version. A single request may involve multiple model calls; a single document ingestion run may serve thousands of requests; an evaluation pass may incur model costs independent of the candidate being evaluated.

### Learning Outcomes

After this lesson, learners can:

1. Break down costs across generation, embedding, retrieval/vector DB, tools, evaluators, and telemetry/compute.
2. Distinguish online per-request costs from offline ingestion and evaluation costs.
3. Calculate token costs from actual usage and versioned pricing tables.
4. Calculate tool/API costs based on call counts and provider unit prices.
5. Allocate shared costs to each case or tenant using transparent rules.
6. Track cost per request, cost per successful task, cost per 1,000 cases, and cost per tenant.
7. Combine latency, throughput, token usage, and quality to make optimization choices.
8. Configure budgets, quotas, retry limits, and cost alerts.

## 2. Cost Map in a Spring AI Pipeline

A RAG pipeline with tools and evaluators can be broken down as follows:

~~~mermaid
flowchart TD
    R["Evaluation runner / User request"] --> ORCH["Spring AI application"]
    ORCH --> GEN["Chat generation"]
    ORCH --> EMBQ["Query embedding"]
    EMBQ --> VS["Vector database / retrieval"]
    VS --> RR["Optional reranker"]
    RR --> GEN
    GEN -->|tool call request| TOOL["Tool execution / external API"]
    TOOL --> GEN
    GEN --> OUT["Final answer"]
    OUT --> EVAL["Evaluator / judge / fact checker"]
    EVAL --> RESULT["Evaluation result store"]
    INGEST["Offline document ingestion"] --> EMBDOC["Document embeddings"]
    EMBDOC --> VS
    ORCH --> TEL["Metrics / traces / logs"]
    TEL --> OBS["Observability backend"]
    GEN --> BILL["Usage and pricing ledger"]
    EMBQ --> BILL
    EMBDOC --> BILL
    TOOL --> BILL
    EVAL --> BILL
    VS --> BILL
    OBS --> BILL
~~~

| Cost group | Cost-generating activity | Common measurement units |
|---|---|---|
| Chat generation | Input/output tokens, cached tokens, image/audio tokens, model calls | Tokens by type, request/call |
| Embedding | Embed query, embed document/chunk | Input tokens, item count, batch |
| Retrieval/vector DB | Query, read/write, index, storage, replicas | Request, read/write unit, GB/month |
| Reranking | Calling reranker model or service | Pair/document, token, request |
| Tool/API | Calling external services, compute, or databases | Call, operation, compute time, data transfer |
| Evaluation | Judge model, fact-check model, evaluator compute | Judge tokens, case count, CPU/GPU time |
| Observability | Export, ingest, index, and store telemetry | Span/log volume, metric series, GB/day |
| Application infrastructure | App, worker, queue, cache, database | CPU/RAM/GPU, node-hour, storage, network |

Not every line item is billed per request. Vector DBs, clusters, logging backends, and app runtimes are often shared monthly or capacity-based costs. Keep **directly measured costs** separate from **allocated costs**.

## 3. Choose Accounting Units Before Calculating

Several units are commonly used:

| Unit | Definition | When to use |
|---|---|---|
| Request | One HTTP/API request to the application | Tracking online user experience |
| Task | One complete business objective | Comparing the cost of completing work |
| Attempt | One try at executing a task, including retries | Measuring retry/failure cost |
| Model call | One request sent to a model provider | Calculating model usage and price |
| Evaluation case | One scenario in a dataset | Comparing testing costs |
| Evaluation run | One execution over all or part of a dataset | Budgeting regression runs |
| Tenant/project | Customer or product unit | Chargeback/showback |
| Pipeline version | Set of prompt, model, retriever, tools, and evaluator versions | Comparing configurations |

Do not conflate a request with a model call. One request can have two model calls due to a tool loop; one attempt can be retried three times; one evaluation case can run multiple candidates and multiple judges.

### Identifiers to Retain

A result ledger should include at a minimum:

- `runId`, `caseId`, `attemptId`, `requestId`.
- `pipelineVersion`, `promptVersion`, `modelConfigVersion`.
- `datasetVersion`, `rubricVersion`, `evaluatorVersion`.
- `operationType`: `chat`, `embedding`, `retrieval`, `tool`, `judge`, `telemetry`.
- `provider`, `model`, `region` or deployment alias.
- `usage`, `unit`, `unitPrice`, `currency`, `priceVersion`.
- `startedAt`, `completedAt`, `status`, `traceId` if available.

Unique IDs should be stored in the result store/ledger or protected trace attributes. Do not put high-cardinality `caseId`, `requestId`, or `runId` values into Prometheus labels.

## 4. Total Cost Formula

One way to break it down:

\[
C_{\mathrm{total}} =
C_{\mathrm{generation}} +
C_{\mathrm{embedding}} +
C_{\mathrm{retrieval}} +
C_{\mathrm{reranking}} +
C_{\mathrm{tools}} +
C_{\mathrm{evaluation}} +
C_{\mathrm{observability}} +
C_{\mathrm{infrastructure}}
\]

Where:

- `C_generation`: all `ChatModel` calls in the request, including retries and post-tool follow-ups.
- `C_embedding`: query embeddings and the allocated portion of document embeddings.
- `C_retrieval`: vector DB, document store, search/read/index/storage.
- `C_reranking`: reranking model or service.
- `C_tools`: external APIs, databases, compute, and services called by tools.
- `C_evaluation`: judge/fact-check models and evaluator compute.
- `C_observability`: telemetry ingest/index/retention.
- `C_infrastructure`: compute/network/storage share of the application and shared services.

Do not double-count any item. For example, if the vector database invoice already includes storage and query units, do not add the same storage item again from an internal dashboard. If the model provider already bills cached input tokens at a separate rate, do not count them again as uncached input.

### Two Cost Perspectives

**Direct cost** comes from usage and invoices for specific activities. **Allocated cost** divides shared costs according to rules such as request count, tokens, tenant share, CPU time, or storage capacity.

Report them separately:

\[
C_{\mathrm{observed}} = \sum C_{\mathrm{direct}}
\]

\[
C_{\mathrm{allocated}} = C_{\mathrm{observed}} + \sum C_{\mathrm{shared\ allocation}}
\]

If no reliable invoice or pricing source is available yet, mark the cost as `estimated`, `partial`, or `unknown`; do not call an incomplete estimate an actual cost.

## 5. Separating ChatModel Generation Costs

This is usually the most visible item in an AI application, but it is not just output tokens.

A model call can be billed based on:

- Input tokens: system/developer instructions, user prompt, retrieved context, tool definitions, and conversation history.
- Output tokens: the answer, reasoning tokens if billed separately by the provider, or generated tool-call payloads.
- Cached input tokens: the portion of input cached by the provider and billed at a separate rate.
- Image/audio/video or other modalities: billing units may differ from text tokens.
- Model tier, region, batch/priority service, and context window.

### Token Formula

If the price list is quoted per one million tokens:

\[
C_{\mathrm{generation}} =
\sum_{i=1}^{N_{\mathrm{calls}}}
\frac{
T_{\mathrm{input},i}P_{\mathrm{input},i} +
T_{\mathrm{output},i}P_{\mathrm{output},i} +
T_{\mathrm{cached},i}P_{\mathrm{cached},i}
}{1{,}000{,}000}
\]

In the formula above, `T_input` is the number of input tokens not counted toward cached input; `T_cached` is cached tokens billed separately. If a provider reports total input already including cached tokens, subtract the cached portion before applying the formula to avoid double counting. Unit prices must match the exact token type and the exact model/version/region.

If a provider bills by another unit (for example, image, audio minute, request, or character), use a formula based on the provider's billing unit instead of arbitrarily converting to text tokens.

### Every Model Call Must Be a Usage Entry

For example, suppose a request has:

1. First model call to decide whether a tool is needed.
2. Tool returns data.
3. Second model call to generate the final answer.
4. One retry model call due to a timeout.

The total generation cost is the sum of usage across all four calls, including failed calls if the provider billed for them. Do not count only the final call that returned a successful answer.

## 6. Reading Usage from Spring AI and Providers

Spring AI can provide usage metadata in the `ChatModel` response. Depending on the specific API/version, response metadata may expose prompt/input tokens, generation/output tokens, and total tokens. Method/type names may vary by version and provider adapter.

Illustrative example of the approach:

~~~java
ChatResponse response = chatModel.call(prompt);

Usage usage = response.getMetadata().getUsage();

if (usage != null) {
    Integer inputTokens = usage.getPromptTokens();
    Integer outputTokens = usage.getGenerationTokens();
    Integer totalTokens = usage.getTotalTokens();
    // Persist usage with model, provider, requestId and price version.
}
~~~

This is a conceptual example; verify the imports, numeric types, and usage API of the Spring AI release you are using. Some providers do not return complete usage, especially with streaming or when an adapter does not yet forward usage metadata. When data is missing, record `null`/`unknown` and investigate provider options; do not infer exact token counts from character length.

### Three Data Sources to Reconcile

| Source | Value | Reliability |
|---|---|---|
| Response usage metadata | Usage per individual model call | Good for linking to requests if the provider returns complete data |
| Provider usage/billing API | Total usage recorded by the provider | Reconciling invoices and usage ledger |
| Invoice/billing export | Actual amount charged | Financial reconciliation source of truth |

Usage metadata is a request-level measurement; the invoice is the final billing figure. They can differ due to rounding, caching, retries, minimum charges, aggregation windows, or activities outside the application.

## 7. Separating Embedding Costs from Answer Generation Costs

Embedding is the operation of converting text into vectors. In RAG, there are at least two types of embedding:

1. **Document embedding:** creating vectors for documents/chunks during ingestion or re-indexing.
2. **Query embedding:** creating a vector for the user's question during search.

The two types differ in timing and cost allocation.

### Document Embedding: Offline Cost

Example pipeline:

~~~text
Document source
  -> parse / clean
  -> split into chunks
  -> batch embedding
  -> vector index write
~~~

Ingestion costs typically include:

- Tokens or items used to embed all chunks.
- Number of batches/requests sent to the embedding provider.
- Parsing/OCR costs if applicable.
- Worker and queue compute.
- Vector DB write/index/storage.
- Re-embedding when changing models, chunking, or source data.

If you ingest 100,000 chunks, you should not add that entire cost to every query request. Keep a separate ingestion ledger, then allocate it by period, tenant, document, or access count if the business needs unit economics.

### Query Embedding: Online Cost

Each RAG question can generate one query embedding. This cost is usually smaller than generation, but it grows with query volume, retries, multi-query retrieval, or sub-question decomposition.

\[
C_{\mathrm{embedding}} =
\frac{T_{\mathrm{query}}P_{\mathrm{embedding}}}{1{,}000{,}000}
+ C_{\mathrm{document\ ingest\ allocation}}
\]

If the embedding provider bills per item or per request, replace the token term with the corresponding billable unit.

### Do Not Double-Count Embeddings

Document embedding is already recorded in the ingestion pipeline. When a request only queries the vector store, count only the request's query embedding and retrieval cost. Document ingestion can be allocated as a shared cost, but there must be an explicit allocation rule and period.

## 8. Separating VectorStore and Retrieval Costs

`VectorStore` is not synonymous with the embedding provider. A query can incur database costs even when embeddings are billed by a different provider.

Possible cost items include:

- Query/search requests.
- Read units or compute units.
- Index/write/upsert/delete operations.
- Storage of vectors, metadata, and payloads.
- Replicas, backups, snapshots, and retention.
- Network/data transfer.
- Dedicated cluster/node or serverless capacity.

### Retrieval Cost per Request

For example, suppose a request has:

1. One query embedding.
2. One vector similarity search.
3. One metadata fetch for top-k chunks.
4. One rerank call.

Record each operation separately. If the system uses hybrid search, there may be both vector queries and keyword searches. If using multi-query retrieval, a single request may generate multiple queries.

### Storage Allocation

Vector storage is a shared cost. It can be allocated by:

- Bytes/vectors or number of vectors per tenant.
- Number of documents/chunks owned by the tenant.
- Number of queries or read units.
- Compute/capacity utilization share.

Do not allocate solely by request count if one tenant stores millions of vectors while another stores only a few thousand, unless that is a published product pricing rule.

## 9. Separating Reranking Costs

Reranking typically takes a question and a list of documents/chunks and reorders them by relevance. This can be:

- A reranker API billed per query-document pair.
- A `ChatModel` used to score relevance.
- A specialized model billed per token or per request.
- An internal algorithm running on CPU/GPU that has no API bill but consumes compute.

Record `rerankerProvider`, `rerankerModel`, number of input candidates, number of retained results, usage, and latency. Do not merge reranking into embedding or generation simply because all of them relate to retrieval.

Changing top-k from 5 to 20 can make reranking more expensive, lengthen the context, and increase generation input tokens. Evaluate all three cost items when tuning retrieval.

## 10. Separating Tool and External API Costs

Model tool calling and tool execution are two different activities:

- The model may consume tokens to choose a tool and generate the tool name and arguments.
- The application executes the tool, which may call billable APIs/databases/compute.
- After receiving the tool result, the model may be called again and consume more tokens.

Do not add tool execution fees to model token costs. Nor should you ignore model token costs just because a request is categorized as a tool call.

### Tool Cost Formula

\[
C_{\mathrm{tools}} =
\sum_{j=1}^{N_{\mathrm{tool\ calls}}}
\left(
C_{\mathrm{API},j} +
C_{\mathrm{compute},j} +
C_{\mathrm{data},j}
\right)
\]

Depending on the vendor, a tool call may be billed per request, record, transaction, compute second, GB transferred, or subscription tier.

### Tool Costs to Track

| Attribute | Example |
|---|---|
| Tool name/version | `get_order_status`, `inventory.lookup.v2` |
| Operation | `read`, `search`, `calculate` |
| Calls | execution count, including retries |
| Status | `success`, `timeout`, `denied`, `error` |
| Duration | tool execution time |
| Billable units | request count, records, compute time |
| Unit price | contract/API tier price |
| External request ID | ID for provider reconciliation if permitted |

Do not store raw arguments/results containing PII or secrets solely for cost accounting. Most reports need only the tool name, operation class, status, duration, and normalized billable units.

### Retries and Side Effects

Retrying a read-only tool can increase API cost and latency. Retrying a write tool can cause duplicate side effects if an idempotency key is missing. Failed attempts must still be counted if the provider charges for them; store idempotency and retry policies to explain discrepancies.
## 11. Separating Evaluation and LLM-as-a-Judge Costs

Evaluation is a separate pipeline that can consume model and compute resources even when the candidate application is called only once.

An evaluation run may include:

- Running the candidate application on each case.
- Calling a model to generate the answer.
- Calling a judge model to score relevance, groundedness, or style.
- Calling a fact-check model to verify each claim.
- Calling an embedding model to compute semantic similarity or find evidence.
- Running deterministic code-based evaluators.
- Running multiple judges or multiple adjudication passes when scores disagree.

You must distinguish **candidate cost** from **evaluation cost**:

| Type | Includes | Used to answer |
|---|---|---|
| Candidate cost | Generation, query embedding, retrieval, tools | How much does it cost the system to perform the task? |
| Evaluation cost | Judge model, fact-check model, evaluation embeddings, evaluator compute | How much does it cost to measure candidate quality? |
| End-to-end experiment cost | Candidate + evaluation + shared run overhead | How much does it cost to complete an experiment? |

Do not attribute judge tokens to candidate token usage. When comparing prompts A and B, judge cost must be reported separately; otherwise, one candidate could appear more expensive merely because the evaluator invoked an extra model.

### Evaluation Cost Formula

\[
C_{\mathrm{evaluation}} =
C_{\mathrm{judge\ generation}} +
C_{\mathrm{fact\ check}} +
C_{\mathrm{evaluation\ embedding}} +
C_{\mathrm{deterministic\ compute}}
\]

Deterministic evaluators may not generate a model API bill, but they still consume CPU, memory, and worker time. When using LLM-as-a-judge, record the model/version, rubric version, input/output usage, number of judge passes, and retries.

### A Case Can Be Evaluated Multiple Times

For example:

1. Relevance judge.
2. Factual correctness judge.
3. Claim-by-claim fact-checker.
4. Adjudicator handling cases where two judges disagree.

These are four activities that can generate four model calls. You can reduce costs by combining criteria into a single judge prompt if reliability remains acceptable, or by using deterministic checks for conditions verifiable in code.

Do not use a single judge score as evidence for every criterion. Optimizing evaluator costs must preserve rubrics, calibration, inter-rater agreement, and hard gates.

## 12. Evaluation Costs by Dataset and Run

When running regression tests on a dataset, case count is not the only factor determining budget.

Impacting variables include:

- Number of cases and number of candidates/prompts/models being compared.
- Number of attempts per case due to retries or flaky providers.
- Number of model calls per attempt.
- Number of judge and fact-check calls.
- Size of context/reference passed to the evaluator.
- Number of embedding operations.
- Percentage of cases selected for human review/adjudication.

Rough estimate:

\[
C_{\mathrm{run}} \approx
N_{\mathrm{cases}} \times
N_{\mathrm{candidates}} \times
\left(
C_{\mathrm{candidate/case}} +
C_{\mathrm{judge/case}}
\right)
+ C_{\mathrm{shared}}
\]

This is a budget model, not an invoice amount. Use the actual usage distribution for better forecasting; do not simply multiply the average if some cases have very large tool loops or contexts.

### Run a Pilot Sample Before a Full Run

Before running 10,000 cases:

1. Select a representative pilot set including normal cases, long cases, RAG, tools, errors, and boundaries.
2. Measure usage and cost per operation.
3. Calculate median, p90/p95, and max usage/cost per case.
4. Estimate the total run cost based on the distribution of case types.
5. Set appropriate budget caps and concurrency.
6. Run a small batch, compare actual usage against the forecast, and only then scale up.

Hard cases or large contexts can create a long cost tail. Budgeting solely on the average easily underestimates actual costs.

## 13. Telemetry and Observability Infrastructure Costs

Observability helps pinpoint causes of quality degradation, but it also has costs:

- Trace ingest, indexing, storage, and retention.
- Log ingest, parsing, indexing, and archiving.
- Metrics storage, cardinality, and query compute.
- Network transfer between the app, Collector, and backend.
- Collector CPU/memory, queues, and replicas.
- Dashboard/query workloads.

Trace sampling reduces the number of spans sent, but it does not replace redaction or retention policies. A retained trace can still contain large and sensitive payloads.

### Cardinality-Driven Costs

Metric labels with unique values such as `requestId`, `caseId`, `userId`, or raw prompts can create millions of time series. This increases memory, index size, ingest, and query costs.

Use low-cardinality dimensions such as:

- `application`/`service`.
- `environment`/`region`.
- Normalized `model`/`provider` alias.
- `operation` type.
- `task` type.
- `outcome`/`status` class.

Keep `requestId`, `caseId`, `runId`, and `traceId` in an access-controlled trace/result store, not as metric labels.

### Intentional Trace Volume Optimization

- Sample by environment and risk.
- Use tail sampling to prioritize errors/slow requests if the routing architecture supports it.
- Filter unnecessary attributes before export.
- Do not capture raw prompts/completions by default.
- Limit retention based on investigation needs and data policies.
- Monitor dropped spans and the exporter queue so an empty backend is not mistaken for a healthy system.

## 14. Request Cost Calculation Example

Suppose a RAG request has one query embedding, one vector search, two `ChatModel` calls due to a tool loop, and one judge pass. The following unit prices are **purely hypothetical to illustrate the calculation**, not actual provider pricing:

| Activity | Usage | Hypothetical unit price |
|---|---:|---:|
| Chat input | 2,500 tokens | 2.00 USD / 1 million tokens |
| Chat output | 500 tokens | 8.00 USD / 1 million tokens |
| Query embedding | 40 tokens | 0.10 USD / 1 million tokens |
| Judge input | 1,500 tokens | 1.00 USD / 1 million tokens |
| Judge output | 200 tokens | 4.00 USD / 1 million tokens |
| Vector search | 1 query | Unit price unavailable |
| Tool API | 1 call | Unit price unavailable |

Generation:

\[
C_{\mathrm{chat}} =
\frac{2500 \times 2 + 500 \times 8}{1{,}000{,}000}
= \$0.009
\]

Query embedding:

\[
C_{\mathrm{embedding}} =
\frac{40 \times 0.10}{1{,}000{,}000}
= \$0.000004
\]

Judge:

\[
C_{\mathrm{judge}} =
\frac{1500 \times 1 + 200 \times 4}{1{,}000{,}000}
= \$0.0023
\]

Total calculable model portion:

\[
C_{\mathrm{known}} = 0.009 + 0.000004 + 0.0023
= \$0.011304
\]

The figure above is **not yet the total request cost** because unit prices for the vector DB, tool API, document-ingest allocation, observability, and infrastructure are missing. Report it as known model cost/partial cost; do not relabel it as total.

If the initial model call and the follow-up have different usage, calculate each call separately and sum them; the table above combines total chat usage to simplify the example.

## 15. Allocating Document Ingestion Costs

Document embedding usually occurs before requests arrive. To calculate unit economics, an organization can allocate ingestion costs over a time period or document lifecycle.

For example:

- Total ingestion cost for a document set: 120 USD.
- Number of queries during the allocation period: 60,000.
- Average allocated ingestion cost: 120 / 60,000 = 0.002 USD/query.

This is only an illustrative allocation rule. It does not mean each query triggered a document embedding operation. If query volume is low or documents are used long-term, you can choose a monthly/quarterly allocation period or allocate per tenant.

Another approach is allocating by the number of chunks owned by each tenant:

\[
C_{\mathrm{tenant\ ingest}} =
C_{\mathrm{total\ ingest}}
\times
\frac{\mathrm{tenant\ chunks}}{\mathrm{all\ chunks}}
\]

The rule must be recorded in the cost ledger so it can be explained and reconciled. When re-indexing due to an embedding model or chunk size change, record a new ingestion event/version; do not overwrite historical costs.

## 16. Cost Ledger: Record One Row per Billable Activity

You should not store only a single `totalCost` field on the request. A granular ledger allows tracing from monetary amounts back to usage and price tables.

Example schema:

~~~yaml
costEvent:
  eventId: evt-000123
  requestId: req-000456
  runId: eval-run-2026-11-27-a
  caseId: rag-return-014
  attemptId: 1
  operationType: chat_generation
  provider: provider-a
  model: model-family-x
  usage:
    inputTokens: 2500
    outputTokens: 500
    cachedInputTokens: 0
  pricing:
    currency: USD
    unit: per_1m_tokens
    inputPrice: 2.00
    outputPrice: 8.00
    cachedInputPrice: null
    priceVersion: provider-price-2026-11
  amount:
    value: 0.009
    status: estimated
  traceId: 4bf92f3577b34da6a3ce929d0e0e4736
~~~

This is an illustrative schema, not a standard Spring AI billing format. `amount.status` should distinguish `actual`, `estimated`, `partial`, and `unknown`. Do not store credentials or raw prompts in the cost ledger.

### Fields Recommended for Every Operation

| Field | Meaning |
|---|---|
| `eventId` | Unique ID of the cost event |
| `operationType` | `generation`, `embedding`, `retrieval`, `tool`, `judge`, `telemetry` |
| `owner IDs` | `request`/`task`/`attempt`/`run`/`tenant` |
| `provider`/`resource` | provider, model, vector DB, tool, or service |
| `usage` + `unit` | Quantity and billing unit |
| `unitPrice` + `currency` | Unit price and currency |
| `priceVersion` | Price list/contract version |
| `amount` + `status` | Monetary amount and verification status |
| `timestamp` | Time of occurrence |
| `source` | response usage, provider API, invoice, or allocation rule |

If a provider invoice aggregates daily or by project rather than by request, a reconciliation job may be needed to match total usage/invoices with cost events. Do not create the illusion of per-request precision when the source only provides daily totals.

## 17. Attributing Costs to Requests, Cases, Runs, and Tenants

An activity can belong directly to a request, whereas shared costs must be allocated.

| Cost event | Attribution method |
|---|---|
| Chat generation | Request ID + model call ID |
| Query embedding | Request ID + embedding operation ID |
| Document embedding | Ingestion run + document/index version |
| Vector DB query | Request ID + operation count/units |
| Vector DB storage | Tenant/index share per period |
| Tool API | Request ID + tool execution ID |
| Judge call | Evaluation run + case + judge attempt |
| Evaluator compute | Evaluation run or case by worker time |
| Observability storage | Service/environment share, or trace/log volume |
| App infrastructure | Service/tenant share by CPU, memory, request, or capacity |

### Cost per Successful Task

Dividing total cost only by successful requests can hide retry and failure costs. Track:

\[
\mathrm{Cost\ per\ successful\ task} =
\frac{\mathrm{Total\ cost\ of\ all\ attempts}}
{\mathrm{Number\ of\ successful\ tasks}}
\]

For example, 100 attempts yield 80 successful tasks with a total cost of 12 USD:

\[
12 / 80 = \$0.15 \text{ per successful task}
\]

This measures outcome-based unit economics. Also report cost per attempt and failure rate to expose wasted spend.

### Cost per 1,000 Evaluation Cases

\[
\mathrm{Cost/1{,}000\ cases} =
\frac{\mathrm{Evaluation\ run\ cost}}
{\mathrm{Cases\ evaluated}} \times 1000
\]

When comparing runs, keep the candidate/evaluator/shared allocation calculation consistent and record the number of cases actually completed. Do not compare a run where all cases were judged against a run that only executed the candidate without noting the difference.

## 18. Combining Cost with Latency and Throughput

Low cost does not automatically mean an efficient system. A cheaper model that is three times slower or causes more retries can end up with a higher cost per successful task.

Measurements that belong together:

| Metric | Question |
|---|---|
| Cost per request | How much does an average request cost? |
| Cost per successful task | What is the cost to complete one task properly? |
| p50/p95/p99 latency | How long do users wait and what is the tail latency? |
| Time to first token (TTFT) | How fast does streaming begin returning content? |
| Inter-token latency | Is the spacing between tokens stable? |
| Throughput | How many requests/tokens per second can the system process? |
| Retry rate | How many operations had to be retried? |
| Error rate | How many request/model/tool operations failed? |
| Quality score/hard gates | Is the answer accurate and is tool behavior safe? |

### Do Not Sum Individual Span p95s to Get End-to-End p95

Span latencies can be nested or run in parallel. The p95 of retrieval plus the p95 of the model does not equal the p95 of the request. Measure end-to-end latency directly at the request level; use trace waterfalls to explain slow components.

### Throughput and Concurrency

Higher concurrency can increase throughput up to a threshold, after which queueing, rate limits, and provider throttling drive latency up. Experiments should record concurrency, request mix, warm/cold cache state, model/provider quotas, and error rates. Comparing two models under different loads does not yield a fair conclusion.

## 19. Measuring the Cost/Quality Frontier Instead of Picking Models by Price Alone

When comparing two configurations, evaluate on the same dataset and rubric:

| Candidate | Quality pass rate | Cost/success | p95 latency | Hard gates |
|---|---:|---:|---:|---|
| Model A + prompt A | 96% | 0.12 USD | 1.8 s | Pass |
| Model B + prompt B | 92% | 0.07 USD | 1.2 s | 1 violation |
| Model C + RAG tuned | 97% | 0.10 USD | 1.6 s | Pass |

The numbers in the table are hypothetical examples. Candidate B is cheaper and faster, yet it has a hard-gate violation and therefore cannot be considered an equivalent replacement. Candidate C may be the better choice if the rubric, sample size, and confidence are appropriate.

A configuration lies on the cost/quality frontier when no other configuration is both cheaper and achieves equal or higher quality under comparable load conditions. Include latency and hard gates in the decision, not just average quality.

## 20. Tracking Cost Metrics Without High Cardinality

Aggregate metrics can be exported such as:

- `ai_cost_usd_total` — total cost normalized to USD and operation type.
- `ai_tokens_total` — token usage by provider/model/token type.
- `ai_model_calls_total` — model call count by operation/status.
- `ai_tool_calls_total` — tool call count by tool/status.
- `ai_evaluation_cases_total` — case count by outcome/dataset family.
- `ai_request_duration_seconds` — latency by operation.

These are suggested application-designed metric names, not default Spring AI metrics. Define units, counter/gauge/histogram semantics, currency conversion, and reset behavior.

### Appropriate Labels

| Use | Avoid |
|---|---|
| `service`, `environment`, `region` | raw `requestId` |
| `provider`, normalized model alias | raw prompt/completion |
| `operationType` | unique `caseId` |
| `outcome`/`status` class | `userId`/`customerId` |
| bounded-set `taskType`/`category` | unbounded external request ID |
| finite-release `pipelineVersion` | arbitrary tool arguments |

Do not use `amount` as a label; the cost amount is the value of a metric or ledger event. With multiple currencies, record `currency` as a bounded dimension and convert in the cost ledger/reporting layer using an FX source/timestamp.
## 21. Optimizing Generation Costs Without Degrading Quality

Common approaches:

### Reduce Input Tokens

- Drop conversation history that is no longer relevant.
- Trim system/developer instructions while keeping hard constraints intact.
- Include only retrieved chunks with sufficiently high relevance in the context.
- Deduplicate overlapping chunks and metadata.
- Keep tool schemas minimal, clear, and supply only necessary tools.
- Use structured prompt templates to avoid resending redundant content.

Do not cut context solely to save tokens if essential evidence is removed. Measure factual correctness, groundedness, and retrieval recall on the dataset before and after.

### Reduce Output Tokens

- Set an output token budget tailored to the task.
- Request a bounded format, such as a concise answer or JSON schema.
- Do not ask the model to repeat the entire retrieved context.
- Stop generation once the goal is reached, if the provider/API supports it and semantics allow.

Output that is too short can omit conditions or supporting evidence. Monitor both completeness and unsupported claims.

### Choose Models by Task Type

- Use smaller models for simple classification, routing, or extraction if quality is sufficient.
- Use stronger models for complex reasoning or high-risk cases.
- Route to another model when confidence is low or the task requires high precision.
- Keep the same rubric and test set to compare model routing.

A cheaper model is not necessarily cheaper per successful task if it requires multiple retries or answer corrections.

## 22. Optimizing Embedding and Retrieval

Embedding cost and retrieval quality depend on chunk count, chunk size, query strategy, and re-indexing frequency.

Optimization directions:

- Batch document embeddings to reduce request overhead and take advantage of batch pricing if the provider supports it.
- Deduplicate documents/chunks before embedding.
- Re-embed only changed documents or when model/index versions require updating.
- Choose chunk size/overlap based on recall, relevance, and context budget.
- Cache query embeddings for repeated queries if freshness and privacy allow.
- Reduce multi-query expansion when it does not improve retrieval.
- Use metadata filters to narrow the search space.
- Measure top-k and reranking costs alongside groundedness.

### Do Not Optimize by Blindly Lowering Top-k

A lower top-k can reduce vector reads, rerank candidates, and input tokens. However, if critical evidence is dropped, evaluators will detect declines in factual correctness or answer completeness.

Test different `k` configurations on the same dataset and record:

| Configuration | Retrieval recall | Input tokens | Cost/task | Quality pass |
|---|---:|---:|---:|---:|
| k=5 | Actual measured | Actual measured | Actual measured | Actual measured |
| k=10 | Actual measured | Actual measured | Actual measured | Actual measured |
| k=20 | Actual measured | Actual measured | Actual measured | Actual measured |

Do not populate benchmark tables with guessed figures. Save the index version, chunking strategy, embedding model, and filters for reproducibility.

## 23. Optimizing Tool Calling

Tool loops can increase both model calls and API calls. Some approaches:

- Reduce the number of tool definitions exposed to the model using task-based routing.
- Use concise schemas with clear input/output descriptions.
- Combine read-only queries that can be safely executed together into a single tool operation.
- Run independent tools in parallel when semantics permit.
- Cache read-only results with an appropriate TTL.
- Block repeated tool calls that make no progress.
- Cap the number of tool rounds and total tool execution time.
- Use timeouts, circuit breakers, and idempotency for operations with side effects.

Combining tools must not weaken authorization boundaries, auditability, or validation. A broad-privilege mega-tool might save one model round-trip while increasing security risk and error cost.

### Tracking Tool Efficiency

Useful metrics:

- Tool calls per successful task.
- Tool retry rate.
- Tool timeout/error rate.
- Tool latency p50/p95.
- Billable units per operation.
- Percentage of tool results actually used in the final answer.

Tools being called without their results being used can point to poor prompt/tool selection. Do not optimize call count alone; evaluate the correctness of tool decisions.

## 24. Optimizing Evaluators While Preserving Measurement Quality

Evaluation also needs to be managed as a budgeted system.

Options:

- Use deterministic checks for schemas, required fields, policy gates, and tool authorization.
- Use judge models for criteria requiring semantic understanding.
- Fact-check only high-risk claims or those required by the rubric.
- Combine criteria into one judge call if reliability has been validated.
- Run adjudication for disagreements or borderline cases.
- Use stratified sampling for human review, keeping hard-gate cases intact.
- Cache evaluator results only when the input, rubric, judge model, and evaluator version match identically.

### Be Careful with Evaluator Caching

If the candidate prompt, output, retrieved evidence, or rubric changes, previous results are no longer valid. The cache key must include all relevant versions. Never reuse a judge score from one output for a different candidate.

A cheap evaluator biased toward a model family or using an unstable rubric can lead to wrong release decisions. Measure calibration and agreement on a human-labeled set before scaling up.

## 25. Caching: Conditional Cost and Latency Savings

Caching can be applied to:

| Cache | Can save | Conditions to control |
|---|---|---|
| Exact response cache | Model generation | Identical input/context/tenant/policy and fresh data |
| Query embedding cache | Embedding calls | Identical normalization, model, and embedding version |
| Retrieval cache | Vector DB queries | Index version, metadata filter, ACL, and freshness |
| Tool result cache | API/database calls | Read-only semantics, TTL, authorization |
| Prompt prefix cache | Input token cost depending on provider | Prefix must meet the provider's caching conditions |
| Evaluation cache | Judge calls | Identical output, rubric, judge/evaluator version |

Cache hits can reduce latency and billable units, but a cache key missing tenant/ACL info can leak the wrong data. Stale caches can produce wrong answers or rely on outdated business state. Include cache hit/miss and stale rates in benchmarks.

## 26. Batching, Concurrency, and Retries

### Batching

Batching fits document embeddings, evaluation cases, and offline workloads. Batching can reduce overhead and increase throughput, but it increases per-item wait time if batches must wait to fill up.

Measure:

- Batch size.
- Batch wait time.
- Throughput in items/tokens per second.
- Error/retry rate.
- Cost per item.

### Concurrency

Concurrency helps utilize quotas and compute, yet it can trigger queueing or rate limits. Find the concurrency level that achieves strong throughput while maintaining latency/error SLOs.

### Retries

Retries should only be used for recoverable errors and require backoff/jitter, maximum attempts, and an overall deadline. Retrying a request already billed by the provider still increases costs.

Do not retry validation errors, authorization failures, or non-idempotent tool side effects as though they were network errors. Store attempt counts and reasons to calculate cost per successful task.

## 27. Production Budgets and Guardrails

A cost-aware system needs limits at both the request level and the tenant/run level:

- Max input/output tokens per task type.
- Max model calls and max tool rounds per request.
- Max retry attempts and total deadline.
- Max retrieved chunks/context budget.
- Max evaluator calls per case/run.
- Quotas per tenant, API key, or project.
- Daily/monthly budgets and threshold alerts.
- Circuit breakers when providers error out or costs exceed thresholds.
- Fallback models or quality-verified graceful degradation.

### Example Limit Policy

~~~yaml
aiBudget:
  request:
    maxModelCalls: 4
    maxToolCalls: 3
    maxToolRounds: 2
    maxInputTokens: 12000
    maxOutputTokens: 1200
    maxDurationSeconds: 30
  evaluation:
    maxJudgeCallsPerCase: 2
    maxAttemptsPerCase: 2
  tenant:
    dailyBudgetUsd: 50
    alertThresholdPercent: 80
~~~

This is an example application configuration, not standard Spring AI properties. Values should reflect task risk, provider limits, product tiers, and SLOs.

### What to Do When a Budget Exceeds Its Threshold?

Define the behavior in advance:

1. Block new requests from the tenant upon hitting a hard limit if required by contract/product policy.
2. Allow high-priority tasks through a dedicated quota if granted.
3. Reduce concurrency or switch to an evaluated fallback model.
4. Return a degraded response or clear error rather than continuing an infinite tool/model loop.
5. Retain audit events and cost ledger entries to explain the decision.

Do not silently swap models or skip fact-checking on a high-risk task just to lower the bill.

## 28. Cost and Performance Dashboards

A useful operational dashboard should be organized into these views:

| Panel | Metric/measure | Purpose |
|---|---|---|
| Cost overview | Cost by operation/provider/model | Identify growing cost groups |
| Unit economics | Cost/request, cost/successful task | Track product efficiency |
| Token usage | Input/output/cached tokens | Detect prompt/context bloat |
| Embedding | Query/document tokens, batch count | Separate online queries from offline ingestion |
| Tool | Calls, billable units, retries, latency | Detect tool loops and expensive APIs |
| Evaluation | Judge tokens, cost/case, run cost | Budget regression runs |
| Latency | p50/p95/p99 per operation and end-to-end | Identify tail latency |
| Quality | Pass rate, factual correctness, hard gates | Avoid silently trading off quality |
| Reliability | Errors, timeouts, retries, queues | Explain cost spikes and latency |

### Recommended Drill-Down Order

1. Select environment and time range.
2. Select service/pipeline version.
3. Select operation type/provider/model alias.
4. Inspect aggregate cost/usage and latency.
5. Open the result ledger by request/run/case to see detailed operations.
6. Open the trace if traces have been sampled and stored.

Metrics dashboards do not need every request ID. Use the ledger/traces for detailed drill-downs while preserving RBAC and privacy.

## 29. Cost-Performance Benchmarking Process

When changing prompts, models, embedding models, top-k, rerankers, or tool policies, run a reproducible benchmark:

1. Lock the dataset, rubric, and evaluation version.
2. Record candidate config: prompt, model, retriever, index, tools, and cache policy.
3. Select a representative request mix: simple, long context, RAG, tools, boundary, failure.
4. Fix concurrency, region, quota, and warm/cold cache conditions.
5. Collect usage for each model call, embedding operation, vector query, tool call, and judge.
6. Collect end-to-end latency, per-operation latency, throughput, retries, and errors.
7. Score quality and hard gates using the same evaluator/human calibration.
8. Compute direct cost, allocated cost, cost per successful task, and cost per 1,000 cases.
9. Compare confidence/variance, not just averages.
10. Plot candidates on the cost/quality/latency frontier and decide according to SLOs.

### Comparison Report Fields to Retain

| Group | Fields |
|---|---|
| Reproducibility | `datasetVersion`, `rubricVersion`, `candidateVersion` |
| Model | `provider`, `model`, `region`, `pricingVersion` |
| Usage | input/output/cached tokens, embedding units, tool calls |
| Cost | generation, embedding, retrieval, tools, evaluator, infra |
| Performance | p50/p95/p99, TTFT, throughput, retry/error |
| Quality | relevance, factual correctness, groundedness, hard gates |
| Confidence | sample size, variance, CI, or human review notes |

If provider pricing changes, save the pricing version to compare historical runs at the prices active when they ran. You can also compute normalized cost using the current price list to compare technical efficiency, but retain the actual billed cost.

## 30. Practice Exercise: Breaking Down Costs for a RAG Evaluation Run

Suppose a run has 200 cases, two candidate prompts/models, RAG, and one read-only tool. Each candidate is evaluated by an LLM-as-a-judge; some cases experience retries.

Steps:

1. Create separate cost ledger events for every `ChatModel` call, query embedding, vector query, tool execution, and judge call.
2. Record document ingestion cost and vector index version separately.
3. Collect input/output/cached token usage from provider response metadata.
4. Reconcile total usage with provider billing exports whenever possible.
5. Record billable units for the vector DB and tool APIs.
6. Calculate evaluator cost separately from candidate cost.
7. Allocate ingestion, storage, and observability according to published rules.
8. Compute cost per attempt, cost per successful task, and cost per 1,000 cases.
9. Collect p95 end-to-end latency, tool latency, retrieval latency, and retry rate.
10. Score relevance, factual correctness, and hard gates.
11. Compare the two candidates on the same dataset/rubric/concurrency.
12. Determine which candidate meets the quality gate with acceptable cost and latency.

### Self-Check Questions

**Question 1:** A RAG request has two model calls due to a tool loop. Is generation cost counted once or twice?

Calculate each model call from its actual usage and sum them; tool execution cost is recorded in its own group.

**Question 2:** Document embeddings were created last week. Today's request only queries the vector store. Do we recount the entire document embedding cost?

No. Count only direct query embedding and retrieval costs; document ingestion is stored separately or allocated by rule.

**Question 3:** The judge model consumes 2,000 input tokens. Should that be added to candidate model token usage?

No. That is an evaluation cost; report it separately and optionally include it in total experiment cost.

**Question 4:** A candidate has lower cost/request, but lower factual correctness and fails a hard gate. Should it be chosen?

It cannot be treated as equivalent. A candidate must meet quality/hard-gate requirements before optimizing for cost.

**Question 5:** Why must retries be included in cost per successful task?

Retries generate additional model/tool usage and can be billed; omitting them underestimates the true cost of completing a task.

## 31. Pre-Publication Cost-Performance Checklist

- [ ] Generation, embedding, retrieval, reranking, tools, evaluation, telemetry, and infrastructure are broken down.
- [ ] Document ingestion costs are separated from online query costs.
- [ ] Usage is recorded per model call, including retries and post-tool follow-ups.
- [ ] Cached tokens are priced at the correct tier and not double-counted.
- [ ] Usage metadata is reconciled against provider usage/billing when possible.
- [ ] Price lists include currency, unit, region, model/version, and effective date.
- [ ] Unknown/partial/estimated values are clearly labeled.
- [ ] Tool API costs are separated from model tool-call token costs.
- [ ] Judge/fact-check costs are separated from candidate costs.
- [ ] Shared storage/infra/observability have defined allocation rules.
- [ ] Items already on an invoice are not double-counted.
- [ ] Cost per successful task includes failed/retried attempts in the numerator.
- [ ] Latency, throughput, errors, retries, and quality are reviewed alongside cost.
- [ ] Hard gates and factual correctness are never sacrificed to cut bills.
- [ ] Metric labels have low cardinality; request details live in the ledger/result store.
- [ ] Budgets, quotas, max model/tool rounds, and retry limits are defined.
- [ ] Cache keys enforce tenant/ACL/freshness and version correctness.
- [ ] Benchmarks keep dataset, rubric, concurrency, and candidate versions reproducible.

### Official Documentation for Reference

- Spring AI Observability: https://docs.spring.io/spring-ai/reference/observability/
- Spring AI Chat Models: https://docs.spring.io/spring-ai/reference/api/chatmodel.html
- Spring AI Embeddings: https://docs.spring.io/spring-ai/reference/api/embeddings.html
- Spring AI Vector Stores: https://docs.spring.io/spring-ai/reference/api/vectordbs.html
- Micrometer Observation: https://docs.micrometer.io/micrometer/reference/observation.html
- OpenTelemetry GenAI semantic conventions: https://opentelemetry.io/docs/specs/gen-ai/

**Conclusion:** to know what an AI task actually costs, account for each billable activity and keep candidate, evaluation, ingestion, and shared infrastructure costs separate. Use actual usage, versioned price tables, and a reconcilable ledger; pair cost with latency, throughput, retries, and quality gates. That enables the team to optimize prompts, models, retrieval, tools, and evaluators while still explaining both the quality and the cost of every version.
