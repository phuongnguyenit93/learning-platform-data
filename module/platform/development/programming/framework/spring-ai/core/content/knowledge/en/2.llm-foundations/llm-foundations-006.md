# LLM Foundations

## Model Knowledge, Cutoff Dates, and External Information

A large language model (LLM) generates answers based on patterns and relationships learned during training, combined with content provided at inference time. Therefore, you must distinguish **knowledge learned inside the model**, **when the training data cuts off**, and **external information supplied by the application**. These three concepts determine whether a question can be answered from the model's background knowledge or requires retrieving fresh data.

In a Spring Boot application using Spring AI, `ChatModel` or `ChatClient` sends a prompt to the configured model. The chat call by itself does not inform the model of recent events, private enterprise data, or the live state of a system. To answer those questions, the application must supply an appropriate data source—such as retrieved documents, business APIs, or authorized tools.

```mermaid
flowchart TD
    Q[User asks a question] --> D{What type of information is needed?}
    D -->|Foundational, rarely changing knowledge| K[Knowledge learned in the model]
    D -->|Internal documents or stored knowledge| R[Retrieve data sources]
    D -->|Current state or events| T[Call appropriate API or tool]
    K --> P[Build prompt with suitable context]
    R --> V[Check permissions, source, and timestamp]
    T --> V
    V --> P
    P --> M[ChatModel / ChatClient]
    M --> O[Verify and present result]
    O --> A[Answer to user]
```

The diagram depicts how to choose the knowledge source before calling the model. Not every question needs retrieval or tool calls; however, when an answer depends on fresh data, the application must identify and provide an authoritative source.

### 1. How Is Learned Knowledge Stored in the Model?

During pretraining, an LLM is trained on massive datasets to predict the continuation of sequences. Through optimization, statistical information and relationships in the data are encoded indirectly into the neural network's parameters. This is commonly referred to as *parametric knowledge*.

Parametric knowledge does not behave like a database where individual records can be queried accurately. The model generates text by predicting the next token based on its learned distribution and the current context. As a result:

- The model can explain concepts, synthesize common knowledge, and recognize many linguistic or reasoning patterns.
- The model can misremember proper nouns, numbers, dates, or details that appeared infrequently in training data.
- The model can produce a plausible-sounding answer that is not backed by reliable sources.
- The mere fact that information appeared in training data does not guarantee the model will reproduce it accurately for every prompt.

Fine-tuning can adjust behavior or add certain capabilities and information to a model. However, fine-tuning does not turn a model into a live database updated with every business system change. When data needs to be exact, traceable to a source, or updated frequently, keep that data in a queryable system and supply it at runtime.

### 2. Knowledge Cutoff and Knowledge Limits

*Knowledge cutoff* typically refers to the point in time after which a model's training data is assumed not to include new information. How this cutoff is published varies by provider and model; in some cases it is approximate or not explicitly disclosed.

Do not confuse the following timestamps:

| Concept | Meaning | What cannot be inferred |
| --- | --- | --- |
| Training data cutoff | The point in time up to which training data was collected to build the model | That the model accurately knows every event before that date |
| Model release date | The date the provider announced or made the model available | That the model was trained up to the release date |
| API call date | The time when the application sends a request | That the model automatically knows ongoing changes at that moment |
| External data update time | The most recent time the external data source was updated | That all application replicas or caches are equally up to date |

For example, a model released in October does not necessarily have training data up to October. Conversely, even if a model has knowledge of an event that occurred before its cutoff, it can still answer inaccurately or miss details. The cutoff is a temporal boundary on training data, not a guarantee of accuracy for every past fact.

Cutoff details should be obtained from official documentation for the exact provider and exact model version when published. Do not guess a cutoff from the model name, release date, the model's own answers, or the current date. If no reliable information is available, treat it as unspecified.

### 3. Classifying Questions by Data Freshness

Before choosing how to call the model, identify what kind of information the answer depends on:

| Information type | Example | Appropriate source |
| --- | --- | --- |
| Foundational, rarely changing knowledge | Explaining dependency injection, HTTP principles, how Transformers work | Model knowledge; technical documentation if high precision is needed |
| Version-sensitive knowledge | Spring AI version configuration, API signatures, library policies | Official documentation for the exact version, changelogs, or source repositories |
| Internal data | Company procedures, order status, contracts, or project documents | Internal data systems with access control |
| Current news or live information | Current prices, exchange rates, weather, event schedules, service status | APIs or live sources with timestamps |
| Actionable state | Creating orders, booking appointments, checking inventory, updating records | Business tools or APIs with authentication and authorization |

A single question can combine multiple types. For instance, "Explain how interest rates work and give Bank X's current rate" contains both foundational knowledge and live data. You can use the model to explain the concept while fetching the figure from an up-to-date source and passing the sourced result into the prompt.

### 4. Supplementing External Information with RAG

Retrieval-Augmented Generation (RAG) is the approach of retrieving relevant documents and adding that content into the context before asking the LLM to answer. Rather than expecting the model to have memorized every document, the application searches for matching passages from a data store and supplies them alongside the question.

A typical RAG pipeline includes:

1. **Data ingestion:** collect documents, normalize formats, split into chunks, and retain metadata such as document ID, version, access permissions, and update timestamp.
2. **Representation:** convert chunks into embeddings and store them in a vector store; keyword search or metadata filtering may also be combined.
3. **Retrieval:** turn the question into a query, find relevant chunks, and apply access-control filters.
4. **Prompt construction:** place selected chunks into the context section, clearly separating reference data from system instructions.
5. **Answer generation:** call the model via Spring AI and instruct it to stay grounded in the provided content.
6. **Verification and attribution:** keep links from extracted chunks back to source documents so the application can display sources and update timestamps.

Spring AI provides abstractions for embeddings, `VectorStore`, and components supporting retrieval-augmented generation. Exact configuration depends on the Spring AI version and vector store in use. Architecturally, an application service should orchestrate retrieval and prompt assembly; the model should never decide document access permissions on its own.

Example prompt with retrieved context:

```java
String context = retrievedDocuments.stream()
    .map(doc -> "Source: " + doc.source()
        + " | Updated: " + doc.updatedAt()
        + "\nContent: " + doc.text())
    .collect(Collectors.joining("\n\n"));

String answer = chatClient.prompt()
    .system("Answer based on the provided context. "
        + "If the context is insufficient, state clearly what is unknown. "
        + "Do not fabricate sources or facts.")
    .user("Reference context:\n" + context
        + "\n\nQuestion: " + question)
    .call()
    .content();
```

This snippet illustrates the connection point between retrieval results and `ChatClient`; `retrievedDocuments` is data provided by the retrieval layer, not a fixed Spring AI API. In a production application, escape or delimit document content, cap context size, and keep source metadata in a separate structure so it can be verified before display.

RAG brings fresh or private information into context without retraining the model. However, answer quality still depends on the completeness of the document store, chunking strategy, retrieval quality, access controls, and the model's ability to use context accurately. If no suitable documents are found, the application should make that limitation explicit rather than asking the model to fill in missing facts.

### 5. Supplying Live Data Directly via APIs or Tool Calling

RAG fits well when searching and synthesizing content from a document collection. When a question requires the latest state or needs to perform an action, the application can call a business API or expose a tool for the model to use.

For example, the question "What is the current status of order 123?" requires querying the order management system. The model cannot deduce live status from parametric knowledge. The application can:

- Call the order service itself after authenticating the user, then inject the result into the prompt for the model to explain.
- Register a tool that only allows looking up orders visible to the current user; the model requests a tool call and the application executes it under configured controls.

In Spring AI, tool calling allows the model to ask the application to invoke a registered function. The application executes that function and returns the result into the conversation so the model can produce a response. A tool call does not mean the model directly accesses backend systems or holds unrestricted permissions to perform actions.

Illustrative lookup function at the application layer:

```java
public OrderStatusResult getOrderStatus(String orderId, User user) {
    Order order = orderService.findVisibleOrder(orderId, user);
    return new OrderStatusResult(
        order.getId(),
        order.getStatus(),
        order.getUpdatedAt()
    );
}
```

This function shows where the application enforces permissions and retrieves timestamped state. If registered as a tool for the model, you still need argument validation, authorization scopes, call-count limits, and result verification. For write operations or external side effects, establish an appropriate confirmation workflow before execution.

### 6. Update Timestamps, Provenance, and Trustworthiness

An answer grounded in external data is only useful when you know where the data came from and when it was updated. The application should preserve essential metadata alongside retrieved content:

- **Source:** system name, URL, document ID, or record identifier.
- **Data timestamp:** when the event occurred or when the data took effect.
- **Update timestamp:** when the source or record was last updated.
- **Retrieval timestamp:** when the application fetched the data.
- **Version:** document or schema version when meaningful.
- **Scope:** filter conditions, region, currency, or target entity to which the data applies.

Distinguish *event time* (when the event occurred) from *retrieval time* (when it was fetched). For instance, an API returns a report at 10:05, but the report reflects data only up to 09:00. Recording 10:05 as the "data timestamp" would mislead users into thinking figures are current through 10:05.

Trustworthiness does not depend solely on update date. Consider whether the source is authoritative for that class of information, whether the scope matches the question, whether the data is complete, and whether sources conflict. A recently updated page may still not be an official source.

When multiple sources exist:

1. Prioritize official sources or the system of record owning the primary data.
2. Compare scope, units, effective dates, and versions before reconciling values.
3. Never silently pick one figure when sources conflict significantly.
4. Present the discrepancy and each source's timestamp, or request verification when no conclusion can be reached.

For cached data, define an appropriate TTL policy and invalidation rules. Shorter TTLs generally reduce stale-data risk at the cost of higher query volume and system load. Choose TTLs based on rate of change and the consequences of showing stale information; account balances and stock prices have very different requirements from rarely changing user guides.

### 7. Designing Prompts So the Model Distinguishes Knowledge from Provided Data

A prompt should clearly state the role of each piece of information. You can provide a reference date, data source, effective date, and usage constraints. Avoid telling the model to "use the latest information" when the application has not actually retrieved a fresh source.

Example instructions:

```text
You are an assistant helping users read order data.
Reference date: 2026-11-28.

System data:
- Order ID: ORD-123
- Status: In transit
- Status updated at: 2026-11-28T09:40:00+07:00
- Source: Order Management System

Explain the status to the user. Distinguish the status update
timestamp from the current time. If the data is insufficient
to conclude, clearly state the limitation.
```

The reference date in this example must be determined and passed in by the application; do not rely on an assumption that the model inherently knows the real current date and time. For time-sensitive questions, use the application clock and timestamps from data sources. Time zones must be stated explicitly, especially when users and source systems reside in different regions.

User content, retrieval results, and API payloads can all contain malicious or irrelevant instructions. Place them in a dedicated data block, instruct the model to treat them as reference content, and enforce security rules on the server side. Prompts help guide the model, but they do not replace authorization checks and data validation in application code.

### 8. Handling Missing Fresh Data or Conflicting Data

The application must define its behavior when retrieval or APIs do not provide enough information:

- **No results found:** report that no matching data is available yet; do not ask the model to guess.
- **Source is too stale:** surface the data timestamp and warn about staleness if freshness requirements are not met.
- **Source unreachable:** distinguish a system error from the absence of matching records.
- **Conflicting sources:** highlight the discrepancy, prioritize sources per defined policy, or ask for verification.
- **Model answers beyond the data:** verify key claims and strip conclusions not supported by sources.

You can use structured output to constrain the response to a schema with `answer`, `asOf`, `sources`, and `limitations`. The application must populate or verify `sources` from retrieval/API metadata; never treat a list of URLs generated by the model as proof that those sources were actually consulted. After deserialization, continue validating the schema, timestamps, source identifiers, and business rules.

### 9. Example: Selecting Sources for a Request in a Spring AI Application

Suppose the application receives the question: "How does the current refund policy apply to my order?" At least two kinds of data are needed:

1. Current policy text, which can be fetched from an official document store via RAG.
2. The user's order details, which must be fetched from the order system after authorization checks.

An application service can coordinate this as follows:

```java
public RefundExplanation explainRefund(String question, User user) {
    List<PolicyDocument> policies = policySearch.findCurrentPolicies(question);
    OrderSummary order = orderService.findRelevantOrder(question, user);

    String context = contextFormatter.format(policies, order);

    String answer = chatClient.prompt()
        .system("Explain based on the provided data. "
            + "If the policy or order information is missing, "
            + "clearly state what is missing. Do not guess refund eligibility.")
        .user("Reference data:\n" + context
            + "\nQuestion: " + question)
        .call()
        .content();

    return new RefundExplanation(answer, policies, order.updatedAt());
}
```

This is illustrative orchestration code; types such as `PolicyDocument`, `OrderSummary`, `policySearch`, `contextFormatter`, and `RefundExplanation` belong to the application. The service must verify permissions before building `context`, confirm the policy is currently active, and preserve sources for the UI to display. If either required source is unavailable, return a missing-data status or direct the user to support rather than generating a confident-sounding answer.

### 10. Testing and Operating with Time-Varying Data

Testing time-dependent features requires fixing inputs and reference timestamps. Avoid writing assertions that require the model to return a single exact sentence, since phrasing can change across calls.

Scenarios that should be tested include:

- Foundational knowledge questions can be answered without calling external sources.
- Questions about current information trigger the designated API or retrieval path.
- Stale results are detected via timestamps or TTLs.
- Users cannot retrieve documents or records outside their authorized scope.
- When sources are empty, failing, or conflicting, the application states limitations clearly.
- Answers do not introduce key facts absent from source data for grounded tasks.
- Source metadata and timestamps are preserved accurately across transformations.

At the application service layer, you can mock `ChatModel`, `ChatClient`, or retrieval/API interfaces to test source selection, prompt construction, and error handling. Integration tests should use datasets with fixed timestamps and test against real providers within controlled cost budgets. Logs and metrics can record the model/provider, retrieval duration, data age, selected chunk count, source status, and processing outcome; avoid logging prompts or sensitive documents beyond policy allowances.

### Summary of Knowledge Selection

| What does the question need? | Primary source | Role of the LLM | Required controls |
| --- | --- | --- | --- |
| Explain a stable concept | Parametric knowledge | Explain and synthesize | Verify when high accuracy is required |
| Look up internal documents | RAG over document store | Synthesize retrieved content | Access control, provenance, version, and timestamp |
| Query latest state | API or tool | Interpret structured results | Authentication, authorization, data timestamp |
| Execute an operation | Business tool/API | Propose or explain the action | Validate arguments, permissions, and confirm when needed |
| Insufficient or conflicting sources | Retrieval status and source policy | State limitations, present differences | Do not speculate; retain source audit trail |

Model knowledge provides the foundation for understanding and expressing language; the cutoff describes the time boundary of training data; and external information lets the application supply fresh, private, or verifiable data. When building Spring AI flows, select the source first, preserve data provenance and timestamps, and only then ask the model to generate the answer. This approach helps users understand what an answer rests on and recognize when data is insufficient to draw a conclusion.
