# Distinguishing Embedding Models, Chat Models, and Model Training

In a Spring AI application with semantic search, three concepts—*embedding model*, *chat model*, and *model training*—frequently appear together. They are related, yet perform distinct jobs:

- **Embedding model** converts text into numerical vectors so computers can compare semantic closeness.
- **Chat model** takes instructions and context, then generates a natural-language response.
- **Model training** adjusts a model's internal parameters to change its capabilities or behavior.

Understanding this boundary clearly helps design document processing, vector storage, and data retrieval workflows in Spring AI. A retrieval-augmented generation (RAG) system typically combines an embedding model, a vector store, and a chat model; such a system can still use pre-trained models without training its own models.

## 1. Embedding Model: Representing Meaning as Vectors

An embedding model takes a piece of text and maps it to a fixed-dimension sequence of floating-point numbers. This sequence is called an **embedding vector**. Passages with close content or intent tend to be represented as nearby vectors under a similarity metric, such as cosine similarity or Euclidean distance.

For example, the phrases "how to reset password", "account password recovery", and "forgot password, what should I do?" have different wording yet refer to the same need. An embedding model can place them in relatively close positions in vector space. As a result, the system finds relevant documents even when the question does not contain the exact keywords in the document.

An embedding model **does not generate answers**, and its vectors are not human-readable summaries. A vector is a numerical representation meant for computation. To know what a passage says, the application still needs to read the original text or use a generative model to interpret it.

In Spring AI, `EmbeddingModel` provides the interface for working with embedding models. For example, when obtaining a vector directly:

```java
float[] vector = embeddingModel.embed(
    "Employee access provisioning procedure"
);
```

Applications usually do not have to manage individual vectors manually when using `VectorStore`. When adding documents or searching, a vector store implementation can use the configured `EmbeddingModel` to generate embeddings for document content and query strings. Calling `embed` directly is useful when inspecting vectors, integrating a custom storage mechanism, or performing custom calculations.

### Properties to Pay Attention To

- **Dimensionality (dimensions):** each model produces vectors with a fixed number of dimensions. The vector store must be configured to be compatible with this size.
- **Vector space:** document vectors and query vectors must be produced by the same model or a pair of models designed to share a representation space. You cannot arbitrarily mix vectors from different models.
- **Language and data domain:** support for Vietnamese, domain-specific terminology, identifiers, and multilingual text directly impacts search quality.
- **Chunking strategy:** an embedding only reflects the text fed into it. Chunks that are too long can contain multiple topics; chunks that are too short can lose necessary context.
- **Model version:** changing the model or how embeddings are generated can alter the entire vector space. When that happens, you must regenerate embeddings for indexed data before comparing against new vectors.

The embedding model is typically invoked during data ingestion and during search. For a stable document set, ingestion embedding cost is usually incurred once per content version; each new query still requires an embedding for the question. Costs can be reduced by batch processing, avoiding duplicate indexing, and caching appropriately.

## 2. Chat Model: Understanding Requests and Generating Answers

A chat model receives one or more messages, optionally accompanied by a system instruction, conversation history, and retrieved context. The model predicts subsequent content to generate answers, explanations, summaries, classifications, or perform another language task.

In Spring AI, `ChatModel` is the abstraction for conversational models. Applications can also use `ChatClient` to build calls in a fluent style:

```java
String answer = ChatClient.create(chatModel)
    .prompt()
    .user("Explain the steps to provision access.")
    .call()
    .content();
```

A chat model fits when an application needs to turn information into an easy-to-understand response. However, simply passing a question to a chat model does not mean the model will accurately look up a record in the application's private data store. The model might answer from its pre-trained knowledge, infer from provided content, or fabricate information not present in the source data.

Therefore, when answers must be grounded in internal documents or frequently changing data, the application usually retrieves relevant passages first and feeds them into the chat model's context. The chat model handles synthesis and phrasing; the vector store handles persisting and finding candidate passages; the embedding model helps represent questions and documents in vector space.

The chat model is usually invoked at the answer-generation step. Cost and latency depend on the model, prompt length, amount of included context, and number of output tokens. Increasing the number of retrieved passages is not always better: excessive context lengthens the prompt and can make answers less focused.

## 3. Model Training: Modifying a Model's Parameters

Training is the process of using data and optimization algorithms to adjust the internal parameters (weights) inside a model. The result is a model with different capabilities or behavior than the previous version. This process is distinct from generating embeddings, storing documents, or sending prompts.

Some common forms include:

- **Pre-training:** training a foundation model on a massive dataset to learn general patterns.
- **Fine-tuning:** continuing to train an existing model on a curated dataset to improve a specific task or application domain.
- **Instruction tuning:** tuning a model to better follow instructions and requested formats.
- **Fine-tuning an embedding model:** adapting an embedding model so proximity relationships in vector space align better with a specific domain's data and retrieval criteria.

Putting new documents into `VectorStore` is **not** training a chat model or an embedding model. In RAG, documents are converted into embeddings and stored outside the model. When a question arrives, the application retrieves relevant content and inserts that content into the prompt. This approach allows updating or deleting documents without retraining the model.

Fine-tuning can be useful when suitable training data already exists and evaluation shows the model fails to meet a stable requirement, such as specialized classification or query representation in a narrow domain. For knowledge that changes frequently, documents requiring citations, or data that must be updated independently, retrieving from a data store is usually easier to control than trying to bake all knowledge into model parameters.

If you fine-tune an embedding model, the vector space can change. You must re-evaluate retrieval quality and usually regenerate embeddings for the stored dataset with the new version. If you fine-tune a chat model, re-evaluate answer generation quality, instruction-following capability, and behavior when context is missing.

## 4. Comparing the Three Concepts

| Criterion | Embedding model | Chat model | Model training |
|---|---|---|---|
| Goal | Represent text as vectors | Generate content from prompts and context | Adjust model parameters |
| Typical input | Text or list of texts | Messages, instructions, context | Training data and optimization configuration |
| Output | Numerical vector | Generated text or structured output | An updated model version |
| Role in semantic search | Generate vectors for documents and queries | Interpret retrieval results into answers | May improve representation or behavior if needed |
| When performed | At indexing time and query time | When content generation or transformation is needed | During model development/tuning stages |
| Auto-updates knowledge on adding docs? | No; the application generates and saves new vectors | No; prompts only supply context for that call | Only when data goes through a training pipeline |

`VectorStore` is a separate component: it manages storing vectors, document content, metadata, and retrieving by similarity. It is not a type of model, nor does it cause a model to learn new knowledge.

For example, when using PGvector, PostgreSQL stores vectors alongside document data and metadata, while supporting similarity queries via the `pgvector` extension. Spring AI provides the `VectorStore` abstraction so applications can work with this store; `EmbeddingModel` still determines how text is converted into vectors. Ensure vector column dimensionality and index settings are compatible with the embedding model in use.

## 5. How the Three Components Work Together in Spring AI

A basic RAG pipeline has two stages: indexing documents and answering queries.

```mermaid
flowchart TD
    A["Source documents"] --> B["Clean and chunk"]
    B --> C["EmbeddingModel generates vectors"]
    C --> D[("VectorStore: vector + content + metadata")]
    Q["User question"] --> E["EmbeddingModel generates query vector"]
    E --> F["Similarity search and metadata filtering"]
    D --> F
    F --> G["Relevant document passages"]
    G --> H["ChatModel synthesizes answer"]
    Q --> H
    H --> I["Answer"]
```

**Indexing stage:** the application reads content from sources, cleans it, splits it into reasonably sized chunks, and attaches metadata such as document ID, source, content type, or access permissions. When calling `vectorStore.add(documents)`, the configured vector store implementation can generate embeddings for each document and persist the vectors along with content and metadata.

**Query stage:** the application receives a question, asks the vector store to find semantically close passages, optionally limiting result count and applying metadata conditions. The vector store implementation typically uses the configured embedding model to generate a vector for the question. Retrieval results are fed into the prompt for the chat model to generate an answer.

Condensed example using Spring AI abstractions:

```java
// Create and store documents. VectorStore uses the configured EmbeddingModel.
List<Document> documents = List.of(
    new Document(
        "Employees must be granted permissions according to an approved role.",
        Map.of("source", "access-policy", "department", "operations")
    )
);
vectorStore.add(documents);

// Retrieve passages close to the question and restrict by metadata.
String question = "How are employees granted access?";
List<Document> matches = vectorStore.similaritySearch(
    SearchRequest.builder()
        .query(question)
        .topK(5)
        .similarityThreshold(0.70)
        .filterExpression("department == 'operations'")
        .build()
);

String context = matches.stream()
    .map(Document::getText)
    .collect(Collectors.joining("\n\n"));

// ChatModel uses the question and retrieved context to generate an answer.
String answer = ChatClient.create(chatModel)
    .prompt()
    .system("Answer based on the following context. If the context is insufficient, state so clearly.\n\n" + context)
    .user(question)
    .call()
    .content();
```

This snippet illustrates the main flow; a real application needs configured `EmbeddingModel`, `VectorStore`, and `ChatModel` beans, provider dependencies, and corresponding imports. Method names or options may vary across Spring AI versions and vector store implementations. Check the documentation for your version, especially regarding metadata filter syntax and vector size configuration.

Not every query needs a chat model. If the requirement is merely to find and return the closest documents, `VectorStore` can return results directly. A chat model is only needed when the application wants to synthesize, explain, or present results in natural language.

## 6. Choosing the Right Tool and Evaluating Quality

When designing a feature, start from the required output:

1. If you need to find passages semantically close to a question, choose an embedding model and a vector store. Test quality on real questions, including varied phrasings and Vietnamese terminology.
2. If you need to explain, summarize, or combine multiple document passages into an answer, add a chat model. Supply retrieved sources in the prompt and instruct the model to state clearly when data is insufficient.
3. If results still fall short after verifying data quality, chunking, metadata filters, embedding model, querying, and prompts, consider fine-tuning. Establish an evaluation dataset and measurement criteria upfront to verify whether fine-tuning actually improves the system.

For search, you can evaluate the rate of retrieving relevant documents in top-k, the rank of the right document, and how well results match the question. For generated answers, evaluate accuracy against sources, adherence to context, and behavior when no evidence is found. A high similarity score only indicates that two vectors are close under the chosen metric; it is not the probability that an answer is correct.

Some useful operational principles:

- Consistently use the same embedding model and embedding configuration for both indexing and querying. When changing the model or dimensionality, plan vector regeneration and re-indexing.
- Choose chunk sizes based on document structure and evaluation results. Retain source metadata so documents can be traced, filtered, and updated.
- Tune `topK`, similarity thresholds, and metadata filters using test data. Too high a threshold can miss results; too low a threshold can pull weakly relevant passages into the context.
- Track embedding costs and chat completion costs separately. Batching embeddings, sensible caching, and capping context length help control costs.
- Record model version, chunking configuration, and indexing timestamp so data can be reproduced or refreshed when needed.

## 7. Common Misconceptions

**"An embedding model can answer questions."** An embedding model returns vectors. To obtain a natural-language answer, the application must inspect the results or call a chat model.

**"A chat model automatically searches for new documents in the database."** A chat model only sees data that the application places into the prompt or supplies via integrated tools. To search a document repository, the application needs a retrieval step such as `VectorStore.similaritySearch`.

**"Adding documents to a vector store is fine-tuning."** Adding documents updates indexed data. Model parameters do not change.

**"Results with a high similarity score are definitely correct."** Similarity scores depend on the embedding model, data, chunking, and metric. Verify retrieved content and evaluate on a representative question set.

**"You can swap the embedding model while keeping all old vectors."** Vectors from different models can belong to different spaces. To search consistently, regenerate embeddings with the new model and perform a controlled index migration.

When these three roles are clearly separated, a Spring AI architecture becomes straightforward to organize: `EmbeddingModel` represents content, `VectorStore` stores and retrieves content by similarity, `ChatModel` generates answers, and training is performed only when there is a clear reason and sufficient evaluation evidence.
