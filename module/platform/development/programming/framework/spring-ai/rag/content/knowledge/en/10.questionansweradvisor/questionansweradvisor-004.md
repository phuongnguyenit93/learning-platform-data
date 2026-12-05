# Dynamic Per-Request Filters via Advisor Parameters

In **SPRING_AI_RAG** applications, `QuestionAnswerAdvisor` connects a user's question with document retrieval from `VectorStore`, then appends found passages to the context sent to the chat model. Many applications need to scope retrieval per request: users should only search documents belonging to their organization, a screen should search only a specific document group, or the current question applies only to a particular product or version.

A static filter in the advisor configuration cannot cover all of those cases. Spring AI supports passing filter expressions per call via advisor parameters in versions that support this mechanism. As a result, the same `QuestionAnswerAdvisor` can serve multiple requests with different retrieval scopes without mutating shared configuration across requests.

Crucially, the filter must be constructed from trusted application context. Tenant and permission details must come from server-authenticated identity. User-selected values can add business conditions after validation. Never let the user or the chat model decide the security scope of a query.

## 1. Why Are Dynamic Filters Needed?

Vector search finds chunks close to the question by embedding. Without additional conditions, the system may find a highly relevant passage belonging to an organization, product, document type, or version that the current request is not permitted to use.

For example, a knowledge system contains the following documents:

| Document | tenant_id | category | version | status |
|---|---|---|---|---|
| Payment Guide | tenant-a | technical | v3 | active |
| Refund Policy | tenant-a | policy | v2 | active |
| Payment Guide | tenant-b | technical | v4 | active |
| Refund Policy | tenant-a | policy | v1 | retired |

The same question "What is the refund process?" may require different retrieval scopes:

- Employees in `tenant-a` may only search documents belonging to `tenant-a`.
- A request from the policy screen may restrict `category = policy`.
- The system should only use active versions.
- A user group may only read documents assigned to their role.

Using a single static filter for all requests causes the application either to miss contextual conditions or to create many separate advisors. Dynamic filtering supplies conditions tailored to each request while keeping shared settings like top-k and similarity threshold intact.

## 2. Advisor Parameters Passed per Request

Advisors participate in `ChatClient`'s processing flow. For `QuestionAnswerAdvisor`, the basic flow consists of:

1. Receiving the question and request parameters.
2. Reading the filter expression passed to the advisor.
3. Applying that condition when querying `VectorStore`.
4. Fetching matching documents and adding them to the context.
5. Sending the question along with context to the chat model.
6. Returning the answer to the application.

Dynamic parameters are attached to the prompt call, for example via `ChatClient`'s `advisors(...)`. This scopes retrieval to the current request. The advisor can be shared concurrently across many requests without modifying a shared filter variable per user.

In Spring AI versions supporting dynamic filter expressions on `QuestionAnswerAdvisor`, parameters can be passed via the constant `QuestionAnswerAdvisor.FILTER_EXPRESSION`. The constant name, filter syntax, and advisor behavior should be verified against the Spring AI version in use.

## 3. Configuring QuestionAnswerAdvisor with Default Parameters

First, configure the advisor with general search options such as result count and similarity threshold. These values are usually application-wide baseline settings that do not vary by tenant:

```java
QuestionAnswerAdvisor questionAnswerAdvisor =
        QuestionAnswerAdvisor.builder(vectorStore)
                .searchRequest(SearchRequest.builder()
                        .topK(6)
                        .similarityThreshold(0.72)
                        .build())
                .build();

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(questionAnswerAdvisor)
        .build();
```

The example illustrates configuring the advisor and `SearchRequest`; specific method names or behavior may vary by version. `topK` limits candidate count, while `similarityThreshold` applies a cutoff according to how the vector store adapter interprets scores. Both should be calibrated on evaluation data.

Each request can then supply its own filter. The next example uses `tenantId` from the server's authenticated context and `category` converted into a valid enum:

```java
String tenantId = currentUserContext.requireTenantId();
DocumentCategory category =
        DocumentCategory.fromRequest(requestedCategory);

String filterExpression =
        "tenant_id == '" + tenantId + "'"
        + " && category == '" + category.metadataValue() + "'"
        + " && status == 'active'";

String answer = chatClient.prompt()
        .advisors(advisor -> advisor.param(
                QuestionAnswerAdvisor.FILTER_EXPRESSION,
                filterExpression))
        .user(question)
        .call()
        .content();
```

This example illustrates versions that support `QuestionAnswerAdvisor.FILTER_EXPRESSION`. Metadata field names, comparison operators, and string syntax must match the vector store's filter DSL. `currentUserContext` and `DocumentCategory` are application-defined components.

In this example:

- `tenant_id` comes from the server-authenticated identity.
- `category` is validated and mapped via an enum or allowlist.
- `status` is a condition enforced by application policy.
- All three conditions are combined into one per-request filter.

Never read `tenant_id` directly from a query string or request body and use it as-is. If a user alters the value to another tenant, they could retrieve out-of-scope data. Likewise, never pass a raw filter string sent by the browser directly into the advisor.

## 4. Building Filters from Trusted Context

Dynamic filters typically combine three groups of conditions:

| Condition Group | Value Source | Examples |
|---|---|---|
| Mandatory security | Server-authenticated identity, tenant, and permissions | tenant, allowed roles, data partition |
| Business scope | Validated and allowlist-checked request parameters | category, product, document type |
| Data status | Application policy and catalog | active version, effective date, published status |

Security conditions must always be applied. Business conditions may vary per request, but they must never weaken mandatory security conditions.

A filter builder function can accept the authenticated context instead of raw user-submitted strings:

```java
public String buildFilter(
        AuthenticatedUser user,
        DocumentCategory category) {

    String tenantId = user.requireTenantId();

    return "tenant_id == '" + tenantId + "'"
            + " && category == '" + category.metadataValue() + "'"
            + " && status == 'active'";
}
```

To make string concatenation safe, values must be validated by data type and allowlist rules before being inserted into the expression. For instance, a tenant ID can be parsed as a UUID and formatted canonically; category should be an enum with fixed values. For free-form strings, use literal escaping compliant with the filter DSL or a typed expression builder API if provided by the integration. Do not write ad-hoc escaping functions by guesswork.

If a filter includes multiple values, such as a list of document types the user is allowed to read, build the expression from the authenticated set and handle the empty-list case. An empty list should typically yield zero results or reject the request rather than dropping the filter condition and retrieving all data.

## 5. Static Filters vs. Dynamic Filters

Static filters suit global conditions for an advisor or pipeline. Dynamic filters suit request-dependent conditions. When combining them, clearly define which conditions are mandatory and how they merge.

For example:

- Static condition: only published documents may be used.
- Dynamic condition: current tenant, selected document category, and active product.
- Time-based condition: document must be effective at query time.

Logically, the retrieval condition can be expressed as:

```text
mandatory_policy
AND authenticated_tenant
AND request_scope
AND effective_at_request_time
```

Do not assume a dynamic filter is automatically appended to the default filter in every version. A dynamic parameter may overwrite the filter expression configured in `SearchRequest`. Check the actual behavior of the advisor and adapter. If needed, build the entire combined expression from a centralized function where mandatory conditions are always included before issuing the query.

An important rule is that a request can never opt out of tenant or access permissions. If a screen lets users choose "all document types," the application may omit the category condition, but it must still retain the authenticated tenant and permissions.

## 6. Metadata Must Align with Filter Expressions

Filters only work when metadata fields have been written to the vector store and their data types are compatible with the comparisons.

Example metadata at indexing time:

```java
Map<String, Object> metadata = Map.of(
        "tenant_id", tenantId,
        "category", "policy",
        "status", "active",
        "document_version", 3,
        "product_id", "payments"
);

Document document = new Document(chunkId, chunkText, metadata);
vectorStore.add(List.of(document));
```

Metadata fields require clear conventions:

- Stable field names shared consistently between ingestion and retrieval.
- Consistent data types: numbers must not be stored sometimes as strings and sometimes as numbers.
- Enum values written in a single canonical format.
- Tenant fields populated from a trusted data source.
- Status and version updated whenever documents change.
- Do not confuse filtering metadata with text fed into embeddings.

For instance, if metadata stores `document_version` as an integer, the filter must compare against an integer using syntax supported by the vector store. If stored as the string `"v3"`, the expression must use a string literal. Never change metadata types without planning updates to existing indexed data.

## 7. Handling Missing or Invalid Filter Conditions

The application must define clear behavior when a request lacks or passes invalid parameters. Some scenarios:

| Situation | Handling |
|---|---|
| Cannot determine tenant from session/token | Reject the query or require authentication |
| User did not select a category | Use permitted default scope or query across all scopes they are authorized for |
| Category not in allowlist | Return a validation error |
| Empty permission list | Retrieve no data |
| Invalid filter expression | Log configuration/request error and do not run an unfiltered query |
| Missing metadata on some chunks | Exclude chunks failing policy or fix data before publishing |
| Filter returns no results | Reply that no matching evidence was found or suggest adjusting scope |

In particular, never handle filter parse errors by silently dropping the filter and running a store-wide search. That is a fail-open bug that leaks data. For security conditions, fail closed: if a valid filter cannot be built or applied, return no data.

## 8. Testing Dynamic Filters

Filters must be tested for both correctness and data isolation. Do not only verify that the advisor returns an answer; inspect which chunks were retrieved and why.

A minimal test suite may include:

1. A user in tenant A receives only tenant A's chunks.
2. A user in tenant B cannot retrieve tenant A's chunks even with identical questions and content.
3. Changing category in the request changes the result set to match the scope.
4. Chunks with `retired` or `draft` status do not appear when policy allows only `active`.
5. A request with malformed filter syntax does not fall back to an unfiltered query.
6. A request with a category outside the allowlist is rejected.
7. Two concurrent requests with different tenants never mix up each other's filters.
8. A request without read permission returns empty results or is denied per policy.

To test concurrency, run concurrent requests with different tenants and categories, then inspect the returned document IDs and metadata. This catches bugs where an application accidentally stores the request filter in a shared field or mutates a singleton advisor's configuration.

Normalized filters may be logged alongside a request ID and result count for diagnostics. Do not log tokens, personal information, or unnecessary sensitive content. Filter logs must also be protected since they can reveal tenant structure or internal classifications.

## 9. Observing and Optimizing Filter-Based Retrieval

Dynamic filters narrow the candidate pool before vector search ranks results. An overly broad filter can return noisy documents; an overly narrow filter can cause the system to miss evidence. Track quality per scope segment.

Useful metrics:

| Metric | Meaning |
|---|---|
| Filter validation failure rate | Proportion of requests with invalid filters |
| Empty retrieval rate | Proportion of queries returning zero documents after filtering |
| Retrieved chunk count | Number of chunks returned per request |
| Tenant isolation violations | Count of detected chunks belonging to an unauthorized tenant |
| Retrieval latency by filter | Latency broken down by filter type or complexity |
| Recall@k by category | Ability to find evidence per document group |
| Answer groundedness by scope | Degree to which answers are supported per query scope |

If a category has a high empty-result rate, check metadata quality and how users select scope before lowering thresholds. If a tenant gets too many results, inspect metadata distribution, indexes, and additional conditions. Never drop security conditions to boost recall.

## 10. When Is a Custom Advisor Needed?

`QuestionAnswerAdvisor`'s filter parameter works well when the application simply supplies a dynamic per-request expression and the vector store supports that filter. A custom advisor or retriever may be needed when:

- Filters must be constructed from multiple data sources or prior catalog queries.
- Access permissions require complex checks across users, groups, and documents.
- Multiple vector stores or retrieval strategies need to be combined.
- Mandatory logic must be enforced without relying on how the default advisor processes filters.
- Each result's inclusion or exclusion reason must be observed, inspected, and recorded before assembling context.

Whether using the built-in advisor or building a custom one, the principle remains: build filters from authenticated context, validate expressions before querying, and never allow filter errors to widen access.

## 11. Practical Implementation Workflow

When adding dynamic filters to `QuestionAnswerAdvisor`, follow this sequence:

1. Identify metadata fields to filter on and each field's data type.
2. Ensure the indexing pipeline writes consistent metadata for every chunk.
3. Determine mandatory security conditions from server-authenticated identity.
4. Determine business parameters allowed to vary per request and validate via allowlist.
5. Build the filter expression centrally, combining mandatory and dynamic conditions.
6. Pass the filter into the advisor call using the API of your Spring AI version.
7. Verify retrieval results, access permissions, and document status before assembling context.
8. Test syntax errors, empty filters, concurrent requests, and no-result scenarios.
9. Monitor retrieval and answer quality per scope after deployment.

Dynamic filters allow `QuestionAnswerAdvisor` to apply the right data scope for each question. When metadata is designed consistently, filters come from trusted sources, and error paths are controlled, a Spring AI application can reuse the advisor while isolating tenants, scoping results to business rules, and providing better-targeted context to the chat model.
