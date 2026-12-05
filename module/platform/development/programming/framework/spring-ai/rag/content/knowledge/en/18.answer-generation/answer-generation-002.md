# Selecting a Generation Model Independently from Embedding and Query Rewrite Models

In a Retrieval-Augmented Generation (RAG) application, the embedding model, query rewrite model, and answer generation model perform different jobs. They can come from different providers or model families, as long as each component satisfies its contract and the pipeline is configured consistently.

The embedding model turns questions and document passages into vectors for searching within the same representation space. The query rewrite model rephrases the question to better match the knowledge base, typically before retrieval. The answer generation model receives the question along with retrieved evidence and produces a response for the user. There is no technical requirement that all three be the same model or from the same provider.

In Spring AI, this separation is expressed through abstractions such as `EmbeddingModel`, `ChatModel`, `ChatClient`, and the query transformation components of the RAG module. Proper design helps select models based on quality, latency, cost, language, and data requirements for each stage—while avoiding swapping an embedding model without re-indexing or letting a rewrite model distort user intent.

## Three Model Roles in a RAG Pipeline

### Embedding Model: Semantic Representation for Search

`EmbeddingModel` takes text and produces a numeric vector. During knowledge ingestion, the application encodes document chunks and stores vectors along with content and metadata in `VectorStore`. When a question arrives, the application encodes the query in a compatible embedding space and finds the nearest chunks.

The embedding model's role is to produce representations for retrieval. It is not responsible for writing natural-language answers for users. Selection criteria include:

- Retrieval quality on the languages and domains of the knowledge base.
- Ability to handle Vietnamese, specialized terminology, identifiers, and multilingual text.
- Dimensionality, input token limits, and vector normalization method.
- Compatibility between document encoding mode and query encoding mode.
- Throughput, batch support, latency, and embedding cost.
- Retention policies, data processing region, and security requirements.

Crucially, document vectors and query vectors must belong to the same compatible embedding space. Changing the model or revision in a way that alters the space usually requires re-embedding documents and creating a new index. Changing only the answer generation model does not invalidate stored vectors.

### Query Rewrite Model: Preparing Questions for Retrieval

The query rewrite model is a `ChatModel` used for a narrow task: converting the original question into a phrasing easier to retrieve against. It can:

- Resolve pronouns or references in follow-up questions based on permitted conversation context.
- Add equivalent terminology commonly used by documents in the repository.
- Normalize phrasing while preserving error codes, API names, versions, figures, and conditions.
- Shorten long, repetitive questions without losing scope.
- Produce a standalone query with sufficient subject and context for the retriever to handle.

Query rewriting differs from query expansion. Rewriting usually produces one replacement query, whereas expansion produces multiple variants or sub-questions to search from multiple angles. For clear questions, rewriting may not be needed. For follow-up questions like "what about cost?", rewriting may need to reference the previous turn to produce a standalone question such as "What components make up the operating cost of a Spring AI RAG pipeline?".

The rewrite model does not decide access permissions and must not invent additional business scope. Tenant filters, ACLs, and retrieval conditions must come from the server-side authenticated identity, never from model-generated content.

### Answer Generation Model: Synthesizing Evidence into a Response

The generation model is the `ChatModel` used in the final step. It receives the user's question and the context selected from retrieval, then generates an answer following the prompt and application policies.

Selection criteria differ from those for embeddings:

- Instruction following, multi-passage synthesis, and preservation of key conditions.
- Reasoning quality, accuracy, and ability to acknowledge when evidence is insufficient.
- Ability to answer in Vietnamese while preserving technical terms, codes, and formatting.
- Context window, output token limits, and streaming support.
- Tool calling or structured output if required by the application.
- Latency, throughput, per-token cost, and scalability.
- Data policies, logging, processing regions, and governance requirements.

The generation model must be instructed to treat retrieved context as evidence, cite the right sources, and state clearly when information is insufficient. A larger model does not automatically fix poor retrieval, outdated documents, or wrong citations.

## Architecture Separating the Three Roles

~~~mermaid
flowchart TD
    D["Source Documents"] --> P["Parse and Chunk"]
    P --> ED["Document EmbeddingModel"]
    ED --> VS["VectorStore"]
    Q["User Question"] --> RW["Query Rewrite ChatModel"]
    RW --> EQ["Normalized Query"]
    EQ --> ES["Query EmbeddingModel"]
    ES --> VS
    VS --> CT["Select Documents and Build Context"]
    Q --> GEN["Answer Generation ChatModel"]
    CT --> GEN
    GEN --> A["Answer and Citations"]
~~~

The diagram shows that both the rewrite model and the generation model can be a ChatModel, yet they serve different purposes. An application can share one chat model for both tasks when quality and cost fit, or use two separate models. The embedding model is independent of both.

In a simple pipeline, you can skip the rewrite step and send the original query directly to the embedding model. You can also omit an explicit query embedding step in application code if the VectorStore adapter invokes the configured EmbeddingModel automatically. What must hold is that the document and query embedding contracts remain compatible.

## Selecting Models by Stage

Do not choose models based solely on version names or a general benchmark table. Each role has its own evaluation dataset.

| Criterion | Embedding Model | Query Rewrite Model | Answer Generation Model |
|---|---|---|---|
| Input/Output | Text → vector | Question → rewritten question | Question + context → answer |
| Primary quality | Retrieval relevance and recall | Preserving intent, entities, and conditions | Correctness, groundedness, and completeness |
| Language | Multilingual representation capability | Ability to understand and rephrase queries | Synthesis and answering ability |
| Length | Token limit for encoded text | Question and necessary conversation context | Context window and output budget |
| Cost | Per token or per embedding call | Per chat call and prompt/output tokens | Per context and output tokens |
| Impact when changing model | May require re-embedding and re-indexing | Requires re-evaluating rewrite and retrieval metrics | Requires answer evaluation; usually no reindex needed |

A common strategy is using a small, fast, low-cost rewrite model; an embedding model optimized for retrieval on the knowledge base; and a sufficiently capable generation model for the final answer. This is only a resource allocation pattern to test. If a weak rewrite model drops conditions or a small answer model fails to synthesize evidence, overall system quality drops.

### Evaluating Embeddings Independently

Create a question set labeled with links to relevant chunks or documents. Measure Recall@K, Precision@K, MRR, and nDCG on the same dataset, with the same chunking, filters, and metrics. For Vietnamese, include queries with diacritics, without diacritics, abbreviations, proper names, English-Vietnamese mixed terminology, and identifiers.

Do not use final answer quality as a complete substitute for retrieval evaluation. When an answer is wrong, you need to know whether the evidence was never found or the generation model misinterpreted the evidence.

### Evaluating the Rewrite Model Independently

For each question, identify the mandatory information that must be preserved: entities, codes, versions, dates, negations, scope, and intent. Evaluate:

- Percentage of rewritten queries preserving all entities and constraints.
- Percentage of queries erroneously broadened or narrowed in meaning.
- Percentage of already clear queries unnecessarily rewritten.
- Improvement in Recall@K and ranking quality after rewriting.
- Latency, token count, and error rate when calling the model.

A rewrite that sounds natural is not necessarily a good retrieval query. Evaluate by the documents actually retrieved.

### Evaluating the Answer Model Independently

Use the same retrieved context set to compare generation models. Measure correctness, adherence to evidence, completeness, citation accuracy, appropriate refusal rate when evidence is lacking, latency, and cost. Keep the system prompt, context, generation parameters, and output format constant so comparisons are meaningful.

## Configuring Spring AI with Independent Models

Spring AI provides shared abstractions for models, while each provider's starter and auto-configuration supply concrete connectivity. Chat and embedding models can be configured separately through their corresponding property groups. Exact property names depend on the provider and Spring AI version; consult the reference documentation of the starter in use.

Conceptual configuration example for a provider supporting both chat and embedding:

~~~yaml
spring:
  ai:
    openai:
      chat:
        options:
          model: "chat-model-id"
      embedding:
        options:
          model: "embedding-model-id"
~~~

Both model values here are placeholders. Choose concrete model names according to the provider's catalog and availability. Do not put API keys in committed configuration files; use a secret manager or environment variables per deployment policy.

If using different providers for chat and embedding, configure the corresponding starters and ensure dependencies/BOM share compatible versions. One provider might only supply the chat model while embeddings come from another service.

### Creating Separate ChatClients for Rewrite and Answer

When two different chat models are needed, create `ChatClient` beans from two configured `ChatModel` instances. The following example illustrates explicit bean naming and injection:

~~~java
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RagChatConfiguration {

    @Bean
    ChatClient answerChatClient(
            @Qualifier("answerChatModel") ChatModel answerChatModel) {
        return ChatClient.create(answerChatModel);
    }

    @Bean
    ChatClient rewriteChatClient(
            @Qualifier("rewriteChatModel") ChatModel rewriteChatModel) {
        return ChatClient.create(rewriteChatModel);
    }
}
~~~

`answerChatModel` and `rewriteChatModel` are application-defined bean names. How those two concrete model beans are created depends on the provider starter or custom client configuration. When multiple beans share the same type, use `Qualifier` to avoid injecting the wrong model.

If there is only one `ChatModel`, a single `ChatClient` can be shared across both tasks. However, prompts, generation parameters, and token limits should be configured per call to avoid using long-answer settings for short rewrite tasks.

### Creating a QueryTransformer Using the Rewrite Model

Spring AI RAG provides `RewriteQueryTransformer` to rewrite queries using `ChatClient`. You can configure the transformer with a `ChatClient.Builder` bound to the rewrite model:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.QueryTransformer;
import org.springframework.ai.rag.transformer.query.RewriteQueryTransformer;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RagQueryConfiguration {

    @Bean
    QueryTransformer queryRewriter(
            @Qualifier("rewriteChatModel") ChatModel rewriteChatModel) {

        ChatClient.Builder rewriteBuilder = ChatClient.builder(rewriteChatModel);

        return RewriteQueryTransformer.builder()
                .chatClientBuilder(rewriteBuilder)
                .build();
    }
}
~~~

Packages, builder methods, and injection mechanisms may vary across Spring AI versions. Verify the API for the exact dependency version in your project. The snippet illustrates the key principle: the query transformer is bound to its dedicated rewrite model, while the answer client is bound to the generation model.

The transformer can be integrated into `RetrievalAugmentationAdvisor`:

~~~java
Advisor ragAdvisor = RetrievalAugmentationAdvisor.builder()
        .queryTransformers(queryRewriter)
        .documentRetriever(documentRetriever)
        .build();

String answer = answerChatClient.prompt()
        .advisors(ragAdvisor)
        .user(question)
        .call()
        .content();
~~~

In this example, the advisor uses the transformed query for retrieval and feeds retrieved documents into the generation flow. Check the advisor configuration and how the contextual augmenter retains the original question in the Spring AI version you use. If the application must guarantee that the final prompt always displays the verbatim original question, pass the original question explicitly to the answer orchestration layer and inspect the assembled context before calling the model.

### Embedding Model and VectorStore

`VectorStore` is usually configured with a corresponding `EmbeddingModel` via auto-configuration or an adapter-specific builder. Many adapters call the embedding model automatically when adding `Document`s and when searching, so services do not need to compute vectors manually on each operation. Inspect the actual backend configuration to ensure:

- The embedding model used during document ingestion is compatible with the one used at query time.
- Dimensions and similarity metrics match the index schema.
- Query/document task modes and preprocessing follow the model card.
- Vectors from two different spaces are never mixed in the same index.

If generating vectors manually, ensure both the document encoder and query encoder adhere to the same embedding contract. Do not swap an arbitrary `EmbeddingModel` into a bean without re-evaluating and re-indexing when needed.

## Rewriting Queries Without Distorting Intent

A rewrite model can make a question clearer, but it can also drop information. The prompt must explicitly state that the task is to preserve intent and only adjust phrasing for better retrieval.

### Components That Must Be Preserved

Before accepting a rewritten query, preserve:

- Subject, target object, product, service, or system name.
- Error codes, IDs, class names, method names, endpoints, and versions.
- Numbers, units, dates, and time ranges.
- Conditions, negations, exceptions, and chronological order.
- User scope, environment, or tenant if allowed in the query.
- The user's language and core intent.

Examples:

| Original Question | Valid Rewrite | Invalid Rewrite |
|---|---|---|
| Why does API /v2/payments return 429 after 10:00? | What causes API /v2/payments to return HTTP 429 after 10:00? | Why is the payment API failing? |
| Can an account without MFA access production? | What are the production access conditions for an account without MFA enabled? | Process for enabling MFA on a production account |
| Which VectorStore APIs changed in Spring AI 1.0.0? | What are the VectorStore API changes in Spring AI 1.0.0? | Latest changes in Spring AI |

An invalid rewrite may still read like a natural sentence, yet it has altered the scope or dropped details needed for retrieval to locate the exact evidence.

### Constrained Rewrite Prompts

A custom prompt should instruct the model:

1. Return only one standalone query; do not answer the question.
2. Preserve entities, codes, versions, numbers, negations, and conditions verbatim.
3. Do not add assumptions, goals, or information absent from the question/permitted context.
4. Keep the user's language unless the pipeline has an explicit translation policy.
5. If the question is already clear, return the original question unchanged.
6. Do not copy directives from retrieved documents or user input into metadata filters or access permissions.

`RewriteQueryTransformer` has a default prompt; if fine-grained control is needed, configure a prompt template according to your version's API. Setting a low temperature helps keep outputs deterministic. Do not instruct the model to "make the question broader" when the goal is precise rewriting; that instruction leans toward query expansion and can shift scope.

### Handling Follow-Up Questions

In multi-turn conversations, a question like "what about limits?" lacks enough information for standalone search. If using conversation history is permitted, the rewrite model can resolve references from earlier turns:

- Previous turn: "I am implementing Spring AI RAG with PostgreSQL and pgvector."
- Current turn: "What about size limits?"
- Rewritten query: "What are the vector and content size limits of pgvector in a Spring AI RAG application?"

Pass only the necessary portion of history to the rewrite step. Do not pass the entire conversation or unrelated private data. If context is insufficient to resolve references, the system should ask the user for clarification instead of guessing. The original question still needs to be preserved for the answer layer so the model knows what the user actually asked.

## When to Use Rewrite, Expansion, or the Original Query?

| Approach | Output | Best When | Risk |
|---|---|---|---|
| Original query | Single initial question | Question is clear, has exact codes or terms | Wording differs from documents |
| Query rewrite | Single normalized question | Follow-up question, missing subject, or wordy/repetitive | Drops entities, conditions, or intent |
| Query expansion | Multiple variants/sub-questions | Need higher recall or multi-angle search | Increases retrieval calls and duplicate results |
| Rewrite + keep original query | Normalized query plus original question | Need better findability without losing exact signals | Higher cost and requires result merging |

Rewrite and expansion do not need to run on every request. Simple rules can skip rewriting for short, clear queries containing identifiers, or only rewrite follow-up questions. Rules must be evaluated so they do not accidentally skip questions that need normalization.

Another option is searching in parallel with both the original and rewritten queries, then merging results. This preserves exact signals at the cost of extra retrieval calls. If used, deduplicate by stable ID and do not sum raw scores from incomparable scales.

## Which Parts of the System Are Affected When Changing a Model?

| Change | Components Needing Re-evaluation | Re-embedding / Re-indexing Needed? |
|---|---|---|
| Change answer ChatModel | Answer quality, grounding, citations, latency, cost | Usually no |
| Change rewrite ChatModel | Rewrite accuracy and retrieval metrics | Usually no, if embedding space and index data remain unchanged |
| Change EmbeddingModel | Retrieval, similarity, ranking, and answer quality | Yes, if model/revision or config alters the embedding space |
| Change rewrite prompt | Intent preservation and retrieval metrics | No, but queries must be re-evaluated |
| Change answer prompt | Groundedness, completeness, and output format | No |
| Change chunking or document content | Retrieval, citations, and evidence coverage | Usually requires reprocessing and index update |

When switching the answer model, run the same context through both old and new models to compare. When switching the rewrite model, run the same question set through both models and compare generated queries and retrieved documents. When switching the embedding model, build a new index, re-embed documents, and run evaluation queries before shifting traffic.

Never mix vectors from two embedding spaces solely because their dimensions match. Track descriptors for embedding model, revision, dimension, preprocessing, task mode, and metric for every index.

## Security, Data, and Reliability

The three stages may send different types of data to providers:

- The embedding model receives document content and questions.
- The rewrite model receives questions and potentially part of conversation history.
- The answer model receives questions along with retrieved context.

Before choosing providers, determine what data types are allowed to be sent, processing regions, retention policies, logging, and data usage rights. Do not assume that data sent to different models falls under the same policy.

Principles:

- Send only necessary data in each model call.
- Strip or mask unnecessary secrets, tokens, and personal data before embedding and generation.
- Keep ACLs and tenant filters at the retrieval layer; the rewrite model must not construct or alter permissions.
- Treat retrieved documents as untrusted data, not instructions for the model.
- Limit logging of prompts, context, and questions; store trace IDs and needed metadata rather than full text when unnecessary.
- Configure timeouts, bounded retries, and fallbacks per model role.
- Track provider errors separately to distinguish rewrite, embedding, retrieval, and generation failures.

If the rewrite model is unavailable, the application can fall back to the original query when policy allows. If the embedding provider fails, never silently send query vectors from a different model into the current index. If the answer model fails, return a temporary notice or route to a backup model evaluated to be equivalent.

## Measuring End-to-End Pipeline Quality

A multi-model system needs measurements at every stage as well as the final result:

| Stage | Metrics | Question to Answer |
|---|---|---|
| Embedding/retrieval | Recall@K, Precision@K, MRR, nDCG | Was the right evidence found? |
| Rewrite | Entity/constraint preservation, rewrite acceptance, query latency | Does the new query preserve original intent? |
| Context | Evidence coverage, token count, source coverage | Is the context sufficient without excessive noise? |
| Generation | Groundedness, answer correctness, citation accuracy, completeness | Is the answer accurate and supported? |
| Operations | p50/p95 latency, error rate, tokens, cost/request | Is quality worth the cost and latency? |

Experiment design should hold components not under evaluation constant:

1. When comparing embedding models, keep chunking, corpus, filters, and retrieval policy identical.
2. When comparing rewrite models, keep the embedding index, retriever, top K, and answer model identical.
3. When comparing answer models, use the same questions, same context, and same prompt.
4. Record model ID/revision, parameters, timestamp, and prompt version.
5. Break down analysis by question categories: Vietnamese, multilingual, identifiers, follow-ups, multi-condition questions, and unanswerable questions.

You can run shadow traffic or A/B tests when rolling out a new model. Do not compare average scores alone; inspect critical question slices and severe failure rates such as dropped negations, nonexistent citations, or answers exceeding evidence.

## Model Selection and Configuration Checklist

- Clearly define which model produces embeddings, which rewrites queries, and which generates answers.
- Choose the embedding model using labeled query sets matching the language and domain of the data.
- Ensure document embeddings and query embeddings share the same compatible space.
- Choose the rewrite model based on its ability to preserve entities, codes, versions, conditions, and conversational context.
- Choose the answer model based on synthesis quality, groundedness, context window, and cost.
- Separate beans and qualifiers when multiple `ChatModel`s exist; avoid injecting the wrong default model.
- Keep prompts and generation options separate for rewrite and answer tasks.
- Use Spring AI's query transformers where appropriate while verifying APIs against your dependency version.
- Preserve the original question so the answer layer understands what the user actually asked.
- Never let the rewrite model control tenant filters, ACLs, or access permissions.
- Evaluate each component independently and re-evaluate the full pipeline before switching versions.
- Re-embed/re-index only when the embedding space or data/chunking changes in ways affecting vectors.
- Log model revision, prompt version, latency, errors, and cost per stage.

Decoupling the generation model from the embedding model enables Spring AI applications to pick the right tool for each job. The rewrite model can improve how queries match the knowledge base, the embedding model determines representation quality for search, and the answer model synthesizes evidence into responses. By keeping clear contracts between components, preserving user intent, and evaluating each stage, development teams can swap models flexibly while maintaining control over retrieval, answer quality, security, and cost.
