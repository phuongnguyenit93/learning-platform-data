# Passing Per-Request Configuration Without Sharing User State

## Why Must RAG Configuration Be Per Request?

A Retrieval-Augmented Generation (RAG) application may serve multiple users, tenants, and conversations concurrently. Each request may require a different document scope, metadata filter, conversation ID, or processing options. For instance, an employee of tenant A must only search within tenant A's documents; another request from tenant B must be restricted to tenant B's data.

If these values are stored in a shared object and mutated before each model call, two concurrent requests can overwrite each other's settings. One user's query could end up using another user's filter, conversation ID, or context. This is both a concurrency bug and a potential data leak vulnerability.

Spring AI provides a way to pass parameters per `ChatClient` call and through the advisor chain. The application can keep a shared configured `ChatClient`, while user-dependent values are passed into the specific prompt. This organization fits the **SPRING_AI_RAG** module, where the pipeline must handle document ingestion, embeddings, vector stores, retrieval, context augmentation, answer evaluation, citations, data protection, observability, and cost optimization.

## Distinguishing Shared Configuration from Per-Request Configuration

Shared configuration consists of values stable throughout the lifecycle of the client or application, for example:

- The chat model and embedding model used.
- Default vector store and index.
- Timeouts, resource limits, and retry policies.
- Default advisor chain and shared system templates.
- Operational limits such as maximum chunks per application policy.

Per-request configuration consists of values tied to a specific user or single call:

- Accessible tenant or data scope.
- Filter expression derived from authenticated identity.
- Conversation ID to read and write history for the right conversation.
- Response language or requested output format.
- Certain retrieval parameters supported dynamically by the advisor or application layer.

| Setting | Appropriate scope | How to manage |
|---|---|---|
| Chat model, VectorStore | Shared across app or business group | Beans configured at startup |
| Default RAG template | Shared, rarely changes | Immutable advisor configuration |
| Tenant filter | Per request | Derived from authenticated principal and passed into advisor |
| Conversation ID | Per conversation | Verify ownership then pass to memory advisor |
| Response language | Per request | Prompt parameter |
| Top K or threshold | Shared default; per-request if supported by API | Pass supported parameter or use a custom retriever |

Not every advisor property can automatically vary per request. Only parameters supported by the advisor or adapter should be passed dynamically. If you need to change retrieval settings that the API does not support dynamically, design a dedicated retriever or advisor that accepts an immutable request context instead of mutating a shared advisor.

## Using AdvisorSpec to Pass Parameters per Call

A `ChatClient` can be built once with default advisors. On each call, the application passes additional parameters via the `advisors(...)` callback. Parameters are bound to the current request, and advisors can read them during execution.

With `QuestionAnswerAdvisor`, a common case is passing a specific filter expression for the query. The following example assumes the application already has a `TenantFilterFactory` that builds valid expressions in the vector store's syntax:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.vectorstore.QuestionAnswerAdvisor;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

QuestionAnswerAdvisor ragAdvisor =
        QuestionAnswerAdvisor.builder(vectorStore)
                .searchRequest(SearchRequest.builder()
                        .topK(5)
                        .similarityThreshold(0.72)
                        .build())
                .build();

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(ragAdvisor)
        .build();
~~~

Here, the model, vector store, default result count, and similarity threshold are configured when creating the client. Each request can add its own filter:

~~~java
public String answer(
        String question,
        AuthenticatedUser user) {

    String tenantFilter =
            tenantFilterFactory.forTenant(user.tenantId());

    return chatClient.prompt()
            .user(question)
            .advisors(advisorSpec -> advisorSpec.param(
                    QuestionAnswerAdvisor.FILTER_EXPRESSION,
                    tenantFilter))
            .call()
            .content();
}
~~~

`AuthenticatedUser` and `TenantFilterFactory` are application-defined types. `tenantId` must come from an authenticated principal or security context. The factory must generate filter expressions conforming to backend syntax and safely escape values; never concatenate raw tenant strings supplied by the user in query parameters or the request body.

`QuestionAnswerAdvisor.FILTER_EXPRESSION` is the parameter used in Spring AI versions that support dynamic filtering for the advisor. Verify the constant and parameter-passing mechanism in your project's dependency version. Filter syntax also depends on the vector store's capabilities. If the adapter does not support the corresponding filter, never drop authorization conditions just to let the request proceed.

The parameter is bound to the current invocation. There is no need to modify the filter on the `ragAdvisor` or `chatClient` object before each request. This is critical when many requests run concurrently.

## Building Filters from Authenticated Identity

A tenant filter is a security boundary. If the application uses `tenant_id` metadata to partition data, the filter must be derived from trusted identity information.

The proper flow:

1. Spring Security authenticates the caller.
2. The application extracts tenant and permissions from the principal or authorization service.
3. The factory builds a filter expression using syntax supported by the vector store.
4. The request passes the expression into the advisor.
5. The vector store applies the filter directly during the query.
6. Only authorized Documents are placed into the prompt.

~~~mermaid
flowchart TD
    A[HTTP request] --> B[Spring Security authentication]
    B --> C[Verified principal and tenant]
    C --> D[TenantFilterFactory]
    D --> E[Tenant filter]
    A --> F[ChatClient prompt]
    E --> G[Request advisor params]
    F --> G
    G --> H[QuestionAnswerAdvisor]
    H --> I[(VectorStore applies filter)]
    I --> J[Authorized Documents]
    J --> K[Prompt sent to ChatModel]
~~~

Never take the tenant ID from question text, arbitrary client-sent metadata, or model-generated values. Those inputs can be spoofed. If a user has access to multiple tenants, the application must verify that the selected tenant is within the principal's permitted set before building the filter.

A factory should be responsible for converting the identifier into a safe expression. For example, an interface can be designed as:

~~~java
public interface TenantFilterFactory {
    String forTenant(String verifiedTenantId);
}
~~~

The implementation must conform to the vector store's grammar, escape special characters, and validate the tenant ID. If the backend provides a typed filter expression builder API rather than taking raw strings, prefer that API. Never assume one vector store's filter syntax works verbatim on another backend.

Do not retrieve all data and then filter by tenant in Java after receiving the results. By then, out-of-scope data may already have passed through the application, logs, caches, or prompts. Filters must be enforced at the vector store or a data layer guaranteeing the same permission boundary before content is returned.

## Isolating Conversation History by Conversation ID

Conversation memory is also state that must be partitioned. If all requests share a single default conversation ID, other users' history can leak into the prompt.

When integrating `MessageChatMemoryAdvisor`, the application can pass a dedicated conversation ID per call. The following example illustrates combining memory parameters with a tenant filter:

~~~java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.client.advisor.vectorstore.QuestionAnswerAdvisor;

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build(),
                ragAdvisor)
        .build();

public String answer(
        String question,
        AuthenticatedUser user,
        String requestedConversationId) {

    String conversationId =
            conversationAccess.requireOwnedConversation(
                    user.subjectId(),
                    user.tenantId(),
                    requestedConversationId);

    String tenantFilter =
            tenantFilterFactory.forTenant(user.tenantId());

    return chatClient.prompt()
            .user(question)
            .advisors(advisorSpec -> advisorSpec
                    .param(ChatMemory.CONVERSATION_ID, conversationId)
                    .param(QuestionAnswerAdvisor.FILTER_EXPRESSION, tenantFilter))
            .call()
            .content();
}
~~~

`AuthenticatedUser`, `conversationAccess`, and `tenantFilterFactory` are application components. `requireOwnedConversation` must verify that the conversation ID belongs to the right user and tenant before reading or writing memory. A client-sent conversation ID is merely an identifier to validate, not proof of ownership.

Constant names and memory advisor APIs may change across Spring AI versions. Check your version to confirm `ChatMemory.CONVERSATION_ID` and the advisor parameter mechanism. If a memory implementation uses a different key, use the exact key expected by that advisor.

The tenant filter and conversation ID govern two separate scopes. The tenant filter restricts which documents can be retrieved; the conversation ID restricts which chat history is loaded. Both must be checked. Someone may belong to the same tenant without having permission to read a colleague's private conversation.

## Avoiding Mutable Shared State in Singleton Beans

Spring beans typically have singleton scope. This fits shared clients and configuration, but is unsuitable for storing temporary per-user data in mutable fields.

Dangerous design example:

~~~java
public class RagService {

    private String currentTenantId;
    private String currentConversationId;

    public String answer(String question, User user) {
        currentTenantId = user.tenantId();
        currentConversationId = user.conversationId();

        // Another request can overwrite both fields before
        // the current request completes retrieval.
        return invokeRag(question);
    }
}
~~~

Two concurrent requests can interleave as follows:

~~~text
Request A: currentTenantId = tenant-A
Request B: currentTenantId = tenant-B
Request A: retrieves with tenant-B
~~~

The result can be querying the wrong tenant or using the wrong memory. Never use singleton fields, static variables, or a shared `Map` without explicit synchronization and partitioning to hold request configuration.

A safer design keeps request data in local variables and passes it per call:

~~~java
public String answer(String question, AuthenticatedUser user) {
    String filter = tenantFilterFactory.forTenant(user.tenantId());
    String conversationId = conversationAccess.currentIdFor(user);

    return chatClient.prompt()
            .user(question)
            .advisors(spec -> spec
                    .param(ChatMemory.CONVERSATION_ID, conversationId)
                    .param(QuestionAnswerAdvisor.FILTER_EXPRESSION, filter))
            .call()
            .content();
}
~~~

Each call creates its own parameter set. `ChatClient` and default-configured advisors can be reused while user-specific values flow through the request context. Never mutate the internal configuration of a singleton advisor to reflect a running request.

## Which Configurations Should Be Passed Dynamically?

Not every parameter needs to vary by user. Only pass values that genuinely depend on the request and have clear validation rules.

| Parameter | Can be passed per request? | Notes |
|---|---|---|
| Tenant filter | Yes | Must be derived from authenticated principal |
| Conversation ID | Yes | Verify ownership before use |
| Response language | Yes | Validate against supported languages list |
| Top K | Yes, if retriever/advisor supports it | Enforce server-side min/max bounds to control cost |
| Similarity threshold | Yes, if retriever/advisor supports it | Never let clients arbitrarily lower threshold to broaden data |
| Vector store endpoint | Usually no | Managed via trusted application config |
| Model API key | No | Managed via secret store, never accepted from requests |
| Document access permissions | Never trust from client | Computed from server-side authorization |

If top K or threshold needs to vary per request while the current advisor lacks support for that parameter, build a dedicated retrieval service accepting an immutable request object, or a custom advisor reading validated parameters. The configuration object should be instantiated fresh for each request and contain only validated values.

Example of an internal request context:

~~~java
public record RagRequestContext(
        String tenantId,
        String conversationId,
        String responseLanguage,
        int topK,
        double similarityThreshold) {
}
~~~

Create the context after authentication and enforce bounds:

~~~java
RagRequestContext context = new RagRequestContext(
        authenticatedUser.tenantId(),
        authorizedConversationId,
        requestedLanguage,
        Math.clamp(requestedTopK, 1, 10),
        Math.clamp(requestedThreshold, 0.60, 0.90)
);
~~~

`Math.clamp` is available in newer Java versions; on older Java versions, use an equivalent clamping helper. The thresholds in this example are illustrative only. Actual policies must be determined from retrieval evaluations, access permissions, and cost budgets. Never allow requests to alter endpoints, credentials, or permission scopes.

## Passing Context to a Custom Advisor

When a RAG process needs multiple parameters not supported by built-in advisors, you can build a custom advisor or retriever. Values are passed via the request's advisor context rather than stored in singleton fields.

Conceptual pattern:

~~~java
chatClient.prompt()
        .user(question)
        .advisors(spec -> spec
                .param("rag.request.context", requestContext))
        .call()
        .content();
~~~

The custom advisor reads parameters from the context Spring AI provides for the request. The exact API for reading context and implementing the interface depends on the Spring AI version; check the corresponding contract before writing an adapter. The advisor should only read the context and build queries for the current request, never writing that context into shared state.

This approach can be used for selecting a retriever by document type, capping chunk counts, applying additional filter policies, or attaching trace metadata. However, the context must consist of application-verified data. Never allow prompts or retrieved documents to change permissions, endpoints, or security settings.

## Observing Requests Without Exposing Data

Passing configuration per request lets traces record why a query executed within a given scope. You can record operational attributes such as:

- Request ID or trace ID.
- Properly protected or categorized internal tenant identifier.
- Logical index/collection queried.
- Returned chunk count and post-filter chunk count.
- Retrieval duration, embedding duration, and model call duration.
- Outcome status: documents found, no results, or dependency unavailable.
- Model and configuration version used.

Do not log API keys, tokens, full conversation history, prompts containing personal data, or sensitive document contents by default. Avoid using tenant IDs, conversation IDs, or questions as high-cardinality metric labels. If logs must be correlated with users for investigation, use controlled internal identifiers with an appropriate retention policy.

## Testing Isolation Between Requests

An essential test is verifying that two concurrent requests do not mix up filters or conversation IDs. You can use a mock retriever or vector store that records the filter received for each request.

Example scenario:

| Request | Principal | Conversation | Expected filter |
|---|---|---|---|
| A | user-A, tenant-A | conversation-A | tenant-A |
| B | user-B, tenant-B | conversation-B | tenant-B |
| C | user-C, tenant-A | conversation-C | tenant-A |

Run the requests concurrently and verify:

- Request A only retrieves tenant-A documents.
- Request B only retrieves tenant-B documents.
- Request C may share the same tenant as A, yet memory still uses conversation-C.
- No request can read another request's conversation history.
- When a conversation ID does not belong to the principal, the application rejects it before invoking the advisor.
- When a tenant lacks permission, the query never runs with a broader filter.

Also test failure modes: filter factory failure, invalid conversation, vector store timeout, or out-of-bounds parameters. Never fall back to unfiltered retrieval when filter construction fails. For requests requiring internal evidence, fail closed if permission scope cannot be determined.

## Common Design Mistakes

**Storing the current tenant ID in a singleton field.** Concurrent requests can overwrite the value. Keep data in local variables and pass via advisor params.

**Mutating a shared advisor's SearchRequest before each call.** One request may observe another request's configuration. Use advisor-supported parameters or create a dedicated request context/retriever.

**Trusting a tenant ID from the request body.** Users could tamper with the tenant to retrieve out-of-scope data. Obtain the tenant from the authenticated principal and check permissions.

**Sharing one conversation ID across everyone.** Conversation history can bleed across users. Generate IDs per conversation and verify ownership.

**Allowing clients to change the API key or endpoint.** Requests could send data to unapproved services. Credentials and endpoints must come from trusted server-side configuration.

**Filtering by tenant after retrieval.** Unauthorized data may already have entered the application or prompt. Enforce filters at the vector store or a data layer providing equivalent access guarantees.

**Using ThreadLocal to hold request state without managing its lifecycle.** Thread pools reuse threads; stale data can persist if not properly cleared, and it does not automatically propagate across async/reactive mechanisms. Prefer explicit parameter passing or framework-supported contexts.

## Takeaways

Stable configurations such as ChatModel, VectorStore, and default advisors can be shared across the application. User-dependent values like tenant filters and conversation IDs must be derived from authenticated identity, permission-checked, and passed per call via advisor params or request context. Keep request state in local variables or immutable objects rather than mutating singleton bean fields. Filters must be enforced before documents enter the prompt, memory must be partitioned per conversation, and concurrency tests should prove that one request cannot read another user's data or history.
