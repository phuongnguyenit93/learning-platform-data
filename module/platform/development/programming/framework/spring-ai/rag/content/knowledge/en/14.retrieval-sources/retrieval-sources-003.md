# Retriever Filters vs. Per-Request Filters

In a **SPRING_AI_RAG** application, the retriever finds document chunks matching a question from a vector store or another search source. Beyond the query text, the system often needs to restrict the document set by publication status, document type, tenant, product, version, or user permissions. These conditions are expressed using metadata filters.

Spring AI lets you configure a filter on the retriever component or pass a filter per advisor invocation, depending on the API used. The two approaches have different lifecycles and purposes. A filter configured on the retriever fits stable conditions for a pipeline. A per-request filter fits scopes that vary by user or the current request.

The key is knowing which filter is a mandatory condition, which is a business option, how they are combined, and when they are applied. Mixing them up can cause the application to retrieve missing data, mix data across tenants, or accidentally drop security conditions when a request supplies a new filter.

## 1. What Problem Do Retrieval Filters Solve?

Vector search ranks chunks by similarity between the question's embedding and the document's embedding. However, similarity cannot determine whether a document falls within the permitted scope of use.

For example, two organizations may have a document with the same title, "Payment Integration Guide." The content is nearly identical, yet users from organization A may only read A's documents. Similarly, an outdated policy might be closer to the question than the current policy, or an internal document might be relevant yet unauthorized for the current role.

Metadata filters add structured conditions to the query:

- Retrieve only documents with `published` or `active` status.
- Retrieve only data belonging to the authenticated identity's tenant.
- Restrict by document type, product, environment, or language.
- Retrieve only matching versions and effective date ranges.
- Restrict by permission groups or data classification.

Filters are typically exact conditions on metadata, while the natural-language question is used for semantic search. For example, the question "How do we handle webhooks with an invalid signature?" is embedded to search for semantically similar content; a filter can restrict documents to the current tenant and type `technical`.

Do not use filters as a substitute for semantic queries, and do not use similarity scores as a substitute for access permission checks.

## 2. Distinguishing Retriever-Configured Filters from Per-Request Filters

The two approaches differ primarily in where they are defined, when they are decided, and their scope of application.

| Criterion | Retriever-Configured Filter | Per-Request Filter |
|---|---|---|
| Where declared | When creating the retriever or configuring the advisor | When invoking the advisor or performing retrieval |
| Lifecycle | Tied to the bean/pipeline lifecycle | Tied to a specific request |
| Values | Usually stable across requests | Can change by user or UI screen |
| Decision maker | Application developer/configuration | Request-handling layer after authentication and validation |
| Suitable cases | Published documents only, fixed source types, default language | Tenant, permissions, selected product, request search scope |
| Main risks | Configured too narrowly or not updated when policy changes | Trusting client-sent values, overwriting mandatory conditions, or leaking state across requests |

You can think of it this way:

- **Retriever filter** answers: "Which dataset is this pipeline always permitted to search?"
- **Request filter** answers: "Within the dataset the pipeline is allowed to use, which scope is the current request allowed to search?"

In practice, applications often need both. For instance, all queries may only search published documents, while each request is further restricted by a specific tenant and category.

Do not assume a request filter automatically appends to a configured filter. An API may use the request filter to replace the default filter. Check the behavior of your Spring AI version and vector store adapter, then explicitly construct the final expression containing all mandatory conditions.

## 3. Filters Configured at the Retriever

A retriever-level filter fits stable pipeline conditions, such as using only published documents or retrieving only a single source type in a dedicated feature.

In Spring AI, `VectorStoreDocumentRetriever` is a retrieval component in the Retrieval Augmentation model. You can configure the vector store, top-k, similarity threshold, and filter expression when creating the retriever.

Illustrative example:

```java
Filter.Expression publishedOnly =
        new FilterExpressionBuilder()
                .eq("status", "published")
                .build();

DocumentRetriever retriever =
        VectorStoreDocumentRetriever.builder()
                .vectorStore(vectorStore)
                .topK(8)
                .similarityThreshold(0.72)
                .filterExpression(publishedOnly)
                .build();
```

This retriever searches only documents whose `status` metadata equals `published`, provided the vector store adapter supports that expression. The condition is attached to the created retriever, making it suitable for a fixed-scope pipeline.

Additional stable conditions can be combined, for example:

```text
status == 'published' && source_type == 'knowledge-base'
```

Use the exact field names, data types, and syntax supported by the vector store. Some adapters may support fewer operators or metadata types than others.

### 3.1. When Should You Use a Configured Filter?

Use a filter on the retriever when the condition has the same meaning for every request in the pipeline:

- A pipeline that reads only a published knowledge base.
- A feature that searches only technical guide documents.
- An environment that retrieves only an experimental dataset.
- A retriever dedicated to Vietnamese documents.
- A workflow that uses only approved documents.

If the condition depends on the current user's tenant or permissions, do not hardcode one user's values into a shared retriever. Spring beans are typically reused concurrently across multiple requests; a filter pinned to the first user could cause other requests to receive the wrong scope.

### 3.2. Benefits and Limitations

Configuring the filter at the retriever is easy to read, easy to test, and keeps shared rules in one place. Developers can inspect the pipeline configuration to see which document set is searched.

Its limitation is lack of flexibility for conditions that vary per request. Creating a new retriever per tenant or per user can increase the number of configurations and beans while complicating lifecycle management. Nor should you mutate a singleton retriever's filter via shared state while requests are running.

## 4. Filters Passed Per Request

A request filter fits when the same advisor serves multiple users or UI screens, yet each request requires its own search scope.

Examples include:

- Tenant A and tenant B share the same `ChatClient`, but may only retrieve documents belonging to their own tenant.
- The user selects a category such as "policy" or "technical" in the UI.
- A request needs to search documents for the currently selected product.
- A query asks for the current version or documents effective on a specific date.
- Document read permissions vary by the authenticated user's groups and roles.

With `QuestionAnswerAdvisor`, Spring AI provides a mechanism to pass a filter expression via advisor parameters during a `ChatClient` call in supported versions. The constant `QuestionAnswerAdvisor.FILTER_EXPRESSION` defines the parameter name the advisor uses.

Example of configuring the advisor with common search parameters:

```java
QuestionAnswerAdvisor questionAnswerAdvisor =
        QuestionAnswerAdvisor.builder(vectorStore)
                .searchRequest(SearchRequest.builder()
                        .topK(8)
                        .similarityThreshold(0.72)
                        .build())
                .build();

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(questionAnswerAdvisor)
        .build();
```

On each request, the application builds the filter from the verified context and passes it to the advisor:

```java
String tenantId = authenticatedUser.requireTenantId();
String category = categoryPolicy.validate(requestedCategory);

String filterExpression =
        "tenant_id == '" + tenantId + "'"
        + " && status == 'published'"
        + " && category == '" + category + "'";

String answer = chatClient.prompt()
        .advisors(advisorSpec -> advisorSpec.param(
                QuestionAnswerAdvisor.FILTER_EXPRESSION,
                filterExpression))
        .user(question)
        .call()
        .content();
```

This example illustrates passing request-scoped parameters to `QuestionAnswerAdvisor`. Filter syntax, parameter value types, and override behavior against the default `SearchRequest` must be verified for the Spring AI version and vector store in use.

In this example, `tenantId` must come from the server-side principal or security context, not directly from the request body. `category` must be validated against an enum or allowlist. The `status` condition is a shared policy and remains included in the final expression.

### 4.1. Do Not Let Request Filters Drop Mandatory Conditions

Suppose the default configuration has the filter:

```text
status == 'published'
```

A request sends the filter:

```text
tenant_id == 'tenant-a'
```

If the API replaces the default filter with the request filter, the `status == 'published'` condition will be lost. Draft or unapproved documents could then appear in the results.

The safe approach is to construct the final expression containing all required conditions:

```text
status == 'published' && tenant_id == 'tenant-a'
```

Do not rely on an assumption that the framework automatically merges two filters. Check precedence in the API documentation or source code for your exact version, and write tests verifying the expression actually sent to the vector store.

## 5. Combining Mandatory and Optional Conditions

Categorize filters into groups before constructing expressions.

| Group | Example | Rule |
|---|---|---|
| Mandatory security | tenant, read permissions, data region | Always apply; never allow requests to remove |
| Data policy | published status, effective period | Always apply according to policy |
| Business scope | category, product, document type | May vary per request after validation |
| Search condition | document date, version to compare | Apply when required by the question or use case |

A final filter might look like:

```text
tenant_id == 'tenant-a'
&& status == 'published'
&& category == 'policy'
&& product_id == 'payments'
```

However, not every request specifies a category or product. When an optional condition is unselected, the application can omit that specific clause while retaining all security and policy conditions.

Build filters through a centralized component rather than concatenating strings across multiple controllers:

```java
public String buildRequestFilter(
        AuthenticatedUser user,
        Optional<DocumentCategory> requestedCategory) {

    String tenantId = user.requireTenantId();

    List<String> clauses = new ArrayList<>();
    clauses.add("tenant_id == '" + validateTenantId(tenantId) + "'");
    clauses.add("status == 'published'");

    requestedCategory.ifPresent(category ->
            clauses.add("category == '" + category.metadataValue() + "'"));

    return String.join(" && ", clauses);
}
```

This is an example illustrating application responsibility structure. `validateTenantId` must validate and normalize the value according to the permitted identifier format. For free-form string values, use literal escaping compliant with the vector store's DSL or a typed builder API. Do not invent ad-hoc escaping functions by guesswork.

If a list of categories or document IDs is empty, define its meaning clearly. When the permitted permissions list is empty, the query must return no data or be rejected. Never omit a filter because a list is empty, as doing so could unintentionally widen access.

## 6. Using Dynamic Filters with RetrievalAugmentationAdvisor

Distinguish `QuestionAnswerAdvisor` from a pipeline using `RetrievalAugmentationAdvisor`.

`QuestionAnswerAdvisor` has a filter parameter defined specifically for that advisor. Meanwhile, `VectorStoreDocumentRetriever` typically receives its filter through retriever configuration at creation time. Do not pass `QuestionAnswerAdvisor.FILTER_EXPRESSION` and assume every `DocumentRetriever` in Retrieval Augmentation automatically understands that parameter.

If a pipeline uses a statically configured retriever yet needs dynamic filters, choose one of these approaches:

1. Use an advisor API that supports request parameters and filters matching your needs.
2. Build a custom `DocumentRetriever` that accepts verified request context and constructs a `SearchRequest` for the vector store.
3. Split pipelines by truly fixed data scopes, if the number of scopes is small and there is a clear operational reason.

A custom retriever can implement the following idea:

```java
public List<Document> retrieve(
        Query query,
        RetrievalScope scope) {

    Filter.Expression filter =
            filterFactory.buildFor(scope);

    SearchRequest request = SearchRequest.builder()
            .query(query.text())
            .topK(8)
            .filterExpression(filter)
            .build();

    return vectorStore.similaritySearch(request);
}
```

This is design-level pseudocode. The `Query` type, `DocumentRetriever` signature, and how `RetrievalScope` is passed depend on the Spring AI abstraction and version. The core idea is taking a server-verified scope as input to the retriever and building the filter for that exact request. Never store user scope in a mutable field on a singleton retriever.

## 7. Metadata and Filters Must Be Consistent

Filters only work if metadata written during indexing has the exact fields, data types, and values expected by queries.

For example, a chunk might carry metadata:

```java
Map<String, Object> metadata = Map.of(
        "tenant_id", tenantId,
        "status", "published",
        "category", "policy",
        "product_id", "payments",
        "document_version", 4
);

Document document = new Document(chunkId, chunkText, metadata);
vectorStore.add(List.of(document));
```

Rules to keep consistent:

- Metadata field names must match between ingestion and retrieval.
- Data types must be stable; do not store an integer sometimes and a string other times.
- Enum values must use a single canonical representation.
- Tenant and permissions must be attached from a trusted source in the ingestion pipeline.
- Status and version must be updated when documents change.
- Never rely on user-submitted metadata to determine their own permissions.

For example, if `document_version` is stored as an integer, the filter must compare with a numeric value using the corresponding DSL. If stored as the string `"v4"`, string comparison must be used. Also verify whether the vector store supports filtering on that field and the operator type being used.

Metadata used for filtering does not necessarily need to be embedded into the text content. Tenant ID, role, checksum, or identifiers are usually filtering/identifying conditions; they do not always add useful semantics to the vector. Putting metadata into embeddings and using metadata for filtering are two separate decisions.

## 8. Where Are Filters Applied During Retrieval?

Ideally, the vector store or search backend applies the filter as part of the search query so out-of-scope records never enter the candidate list. Whether filtering runs before or during search depends on the backend and adapter.

Verify the following:

- Is the filter pushed down to the vector store?
- Is the filter applied before selecting top-k or after fetching top-k?
- Are AND, OR, IN, numeric comparisons, and date comparisons supported?
- Can nested metadata or lists be filtered?
- When a filter is invalid, does the adapter throw an error or ignore the condition?
- Is the filter applied identically across all search request types?

If the backend only filters after fetching top-k, out-of-scope results may occupy the top slots and then get dropped, leaving fewer chunks than desired. You may need to over-fetch candidates or change the query strategy. For sensitive data, ensure out-of-scope documents never enter the context at any step.

Do not treat post-retrieval checks as the sole security measure if the backend can return unauthorized content to the application. Filtering and permission verification must happen before content is sent to the chat model.

## 9. Handling Filter Errors with Fail-Closed Principles

A malformed filter or missing metadata can cause a query to fail. For security conditions, the safe behavior is to stop or return an empty result according to policy. Never automatically drop the filter and query the entire vector store.

| Scenario | Action |
|---|---|
| No tenant in security context | Reject the query |
| User has read access to no documents | Return empty results or reject according to policy |
| Category not in allowlist | Return a validation error |
| Invalid filter expression | Stop the query and log the error |
| Required metadata missing | Exclude the document from published set or remediate data |
| Vector store does not support required operator | Use a supported filtering method or redesign; do not drop the condition |
| Request attempts to remove tenant/status condition | Reject the policy-altering request |

Fail-closed behavior is especially critical in multi-tenant systems. A filter error must never turn into broader access permissions.

## 10. Testing Configured Filters and Per-Request Filters

Test both filter levels separately as well as how they interact.

### 10.1. Testing Retriever-Configured Filters

- Published documents are found.
- Draft or retired documents do not appear.
- Changing the filter configuration changes the candidate set accurately.
- The pipeline does not retrieve sources outside its designed scope.
- Configured filters remain intact under concurrent requests.

### 10.2. Testing Request-Scoped Filters

- Tenant A receives only A's chunks.
- Tenant B receives only B's chunks.
- Changing category in a request shifts the result set to the proper scope.
- Unauthorized requests receive no documents.
- Malformed filters do not lead to unfiltered queries.
- Requests cannot pass another tenant to bypass permissions.
- Two concurrent requests do not mix up each other's filters.

### 10.3. Testing Combination and Precedence

Create test cases to verify whether a request filter replaces or combines with the default filter:

| Configured Filter | Request Filter | Expected Result to Verify |
|---|---|---|
| published | tenant A | Only A's published documents |
| published | tenant B | Only B's published documents |
| published | category policy | Is the published restriction still enforced? |
| tenant A | tenant B | Must reject or keep mandatory tenant; must not expand to B |
| none | none | Is a safe default policy applied? |

Tests should inspect actual document IDs and metadata returned by the retriever, not just the final answer. A plausible-looking answer does not prove that no unauthorized documents entered the context.

## 11. Observability and Operations

Dynamic filters can alter candidate counts, latency, and empty-result rates. Track:

| Metric | Meaning |
|---|---|
| Filter validation failure rate | Proportion of requests with invalid filters |
| Empty retrieval rate | Proportion of queries yielding no results after filtering |
| Retrieved chunk count | Number of chunks returned per request |
| Tenant isolation violation | Count of cases detecting chunks outside the permitted tenant |
| Retrieval latency by filter | Latency by filter complexity or group |
| Filter override rate | Proportion of requests supplying filters differing from default configuration |
| Scope rejection rate | Proportion of requests rejected for exceeding scope |
| Recall@k by category | Ability to find evidence per document group |

When logging, record request ID, filter type, condition count, policy version, and result count. Avoid logging sensitive details or full filters containing user identifiers unless necessary. Logs must have appropriate access controls and retention periods.

If the empty-result rate increases, check metadata, permissions, document status, and filter construction before lowering the similarity threshold. Lowering the threshold will not fix faulty filters or missing metadata.

## 12. Selection Rules

Use a retriever-configured filter when conditions are stable and uniform across the entire pipeline. Use a request filter when scope varies per user, tenant, or business request. Combine both when the system has both global policies and request-specific scopes.

Before deploying, clearly establish:

1. Which conditions are mandatory for security and policy?
2. Which conditions are allowed to vary per request?
3. Are request values derived from a verified identity or validated input?
4. Does the API merge or override the default filter?
5. Does the vector store actually enforce the filter during querying?
6. If a filter fails or is empty, will the system halt or follow a defined policy?
7. Are there concurrency tests proving filters do not leak across requests?

In Spring AI, `VectorStoreDocumentRetriever` fits configuring retrieval and fixed pipeline filters. `QuestionAnswerAdvisor` can accept a filter expression per request via parameters in supported versions. When using `RetrievalAugmentationAdvisor` or other retrievers, check the corresponding API or build a retriever that accepts request scope explicitly.

Proper design lets an application reuse retrievers and advisors safely, preserves mandatory conditions in every query, and allows each request to find the exact document set needed. Filters are only truly reliable when metadata is consistent, permissions are resolved on the server, combination behavior is tested, and errors are handled fail-closed.
