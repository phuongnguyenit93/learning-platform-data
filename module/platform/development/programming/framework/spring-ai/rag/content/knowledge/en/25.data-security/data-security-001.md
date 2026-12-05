# Document Authorization at Ingestion and Retrieval

In a **SPRING_AI_RAG** application, both ingesting documents into a vector store and searching for relevant passages must obey user access permissions. A retriever can find semantically accurate passages yet still return data that the requester is not allowed to view. If permissions are only checked in the UI or after the answer has been generated, sensitive content may have already leaked into prompts, logs, caches, or responses.

Authorization must be designed across the entire data lifecycle: determine permissions at the source when ingesting documents, attach permission metadata to documents and chunks, apply filters based on the authenticated identity during retrieval, and re-verify permissions before passing evidence to the chat model. Permissions must be obtained from a trusted server-side identity and policy management source; never let the client or model decide the permitted scope on its own.

This lesson explains how to organize access control for RAG with Spring AI, from ingestion to retrieval, including tenant isolation, ACLs, metadata, filter expressions, permission changes and revocation, caching, logging, and security testing. The goal is to ensure users only receive evidence they are authorized to access, even when data is split, indexed, or retrieved across multiple sources.

## 1. Why Must Authorization Be Enforced at Both Ingestion and Retrieval?

There are two critical points in the pipeline:

- **Ingestion:** the system reads the document and identifies its source, owner, tenant, allowed groups, and usage scope. Permissions need to be recorded alongside metadata so the index can filter on them.
- **Retrieval:** the system authenticates the caller, identifies the principal and current permissions, and then searches only within the permitted data scope.

If authorization is only handled during ingestion, permissions may change after the document has been indexed. An employee who switches departments or has access revoked could still find old chunks if the index is not updated.

If authorization is only handled at retrieval while document metadata lacks a reliable tenant or ACL, the retriever does not have enough information to restrict the search. The system might have to load too much content before filtering, increasing the risk of leaks through logs, caches, or reranking steps.

Therefore, ingestion produces authoritative permission information; retrieval uses current permissions to constrain the search. For sensitive data, an additional final permission check is needed before placing documents into the chat model context.

## 2. Security Model for RAG Documents

An authorization design should clearly describe its components:

| Component | Role | Example |
|---|---|---|
| Principal | Identity making the request | user ID, service account |
| Tenant | Data boundary of an organization or customer | tenant-42 |
| Resource | Protected document or data passage | policy-hr-001 |
| Action | Operation requiring authorization | read, search, download |
| ACL/Policy | Rules determining which principal can perform what action | HR group can read documents |
| Scope | Applicability boundary of the permission | department, project, environment |
| Decision | Result of the permission check | allow or deny |
| Policy version | Version of the policy applied | acl-revision-18 |

Identity must be distinguished from permissions. A user ID only indicates who is calling; it does not prove that the caller is allowed to read every document in the tenant. Similarly, having a document's tenant metadata match the user does not mean the user is allowed to read that document.

An access decision typically depends on multiple factors: tenant, principal, group membership, resource classification, action, effective period, and document status. The application must clearly define the rules for combining these conditions.

## 3. Distinguishing Tenant Isolation, RBAC, and ABAC

Access control models can be combined with one another.

### 3.1. Tenant isolation

Tenant isolation separates the data of different organizations or customers. Each document is tagged with a tenant ID from a trusted source. At retrieval time, the server strictly limits queries to the authenticated principal's tenant.

A tenant filter is a foundational requirement. Never omit the tenant filter just because a user holds an application admin role, unless there is an explicitly authorized and separately audited cross-tenant flow.

### 3.2. Role-Based Access Control (RBAC)

RBAC grants permissions through roles. For example:

- HR_READER can read HR policies.
- SECURITY_AUDITOR can read audit evidence.
- FINANCE_APPROVER can read financial approval procedures.

RBAC is easy to manage when user groups have relatively stable responsibilities. However, roles can become overly broad if everyone in a department is allowed to read all documents.

### 3.3. Attribute-Based Access Control (ABAC)

ABAC determines permissions based on attributes of the principal, resource, and environment. For example, a user may only read a document if they belong to the same tenant, are assigned to the project, the document is currently effective, and its classification level does not exceed the user's clearance.

An illustrative logical expression:

```text
ALLOW when:
  principal.tenant_id == resource.tenant_id
  AND principal has read permission
  AND (
       resource.visibility == "tenant"
       OR principal is in resource.allowed_principals
       OR principal has a group in resource.allowed_groups
  )
  AND resource.status == "published"
  AND resource.classification <= principal.clearance
```

This is an illustrative model. Actual rules must reflect organizational policy, including deny rules, exceptions, expiration, and inheritance relationships.

### 3.4. Combining RBAC and ABAC

A RAG application typically uses tenant isolation as a mandatory condition, RBAC to control functional access, and ABAC to restrict documents by specific attributes. Avoid trying to cram all complex policies into a single role.

## 4. Determining Source Permissions During Ingestion

Ingestion is where the system receives content and metadata from the source. Permissions must be retrieved from an authoritative source, such as a document management system, object store, DMS, SharePoint, or IAM service.

Information to collect depending on the security model:

- tenant_id: tenant that owns the document.
- source_id: source system.
- document_id: original document identifier.
- owner_id: owner or responsible unit.
- allowed_users: list of allowed principals if using user-based ACLs.
- allowed_groups: allowed groups.
- visibility: scope such as private, group, or tenant.
- classification: data classification level.
- status: published, draft, archived, or revoked.
- effective_from and effective_to: effective time window.
- acl_version: synchronized ACL version.
- source_revision: content revision from the source system.

Do not let file uploaders self-declare `tenant_id`, `owner_id`, or `allowed_groups` and treat them as verified metadata. If users can modify these fields, they could grant themselves permissions or place documents into another tenant.

### 4.1. Fetching ACLs from an Authoritative Source

An ingestion workflow should:

1. Authenticate the connector or service account accessing the source.
2. Read the document content and security metadata from the source API.
3. Normalize user/group IDs to internal identities.
4. Determine the tenant and resource owner from the management system.
5. Check status, classification, and effective window.
6. Generate versioned ACL metadata.
7. Split the document into chunks and inherit security metadata.
8. Index the content and metadata atomically or with an explicit publish state.
9. Store a mapping to update or delete all chunks when permissions change.

If the ACL cannot be verified, do not index the document into a user-accessible corpus. The document can be placed in a quarantine area awaiting processing.

### 4.2. Do Not Infer Permissions from Content

A document containing the line "for executive committee only" is not sufficient for the system to generate an ACL automatically if the permission management source does not confirm it. Text content and permission metadata are two different types of data. Security metadata must have its own provenance and verification process.

## 5. Inheriting ACLs Down to Each Chunk

Vector stores typically store small passages rather than whole original documents. Therefore, a document's security metadata must be inherited by every chunk created from that document.

For example, a document has the metadata:

```yaml
tenant_id: tenant-42
document_id: policy-hr-001
allowed_groups:
  - hr-operations
  - hr-audit
classification: confidential
status: published
acl_version: 18
```

Every chunk from this document must carry the corresponding security scope. If a chunk lacks `tenant_id` or `allowed_groups`, it can become a vulnerability during retrieval.

### 5.1. Which Fields Should Chunk Metadata Retain?

| Metadata | Meaning |
|---|---|
| tenant_id | Tenant boundary |
| document_id | Source document |
| chunk_id | Chunk identifier |
| source_id | Origin source |
| allowed_principals | Principals allowed to read |
| allowed_groups | Groups allowed to read |
| visibility | Sharing scope |
| classification | Sensitivity level |
| document_status | Document status |
| effective_from/to | Effective period |
| acl_version | Permission version |
| source_revision | Content version |

Not every vector store supports the same data types, arrays, comparison operators, or complex filters. Verify the filtering capabilities of the adapter in use. If the store does not support group arrays, you can normalize them into a separate permission record, use an appropriately encoded scalar field, or perform prefiltering via a protected metadata system.

### 5.2. Do Not Let Chunks Broaden Permissions

Chunks must only inherit or narrow permissions according to defined rules. Never let summarization, enrichment, or chunk transformation steps set a broader visibility than the source document.

If a chunk aggregates content from multiple documents, the aggregated chunk's permissions must be the intersection of the source permissions or determined by a separate approved policy. Do not take the union of ACLs, as that could expose restricted source content to a broader group of users.

### 5.3. Documents with Multiple Different Permission Regions

If sections within the same document have different ACLs, do not assign the single broadest ACL to the entire document. Split the resource by security boundary before chunking or attach separate metadata to each region. A chunk must never cross permission boundaries by combining public and restricted passages into the same content.

## 6. Storing ACLs and Metadata in RAG Architecture

There are two common approaches to organizing permission information.

### 6.1. ACL Snapshot in Index Metadata

During ingestion, copy an ACL snapshot into chunk metadata. During retrieval, the vector store uses metadata filters to narrow the candidate set.

Advantages:

- Filtering happens close to the search engine.
- Reduces the chance of unauthorized chunks entering the reranker and prompt.
- Fewer round-trips to the ACL system at query time.

Limitations:

- ACLs may change after indexing.
- Permission synchronization has latency.
- Some vector stores have limitations representing group lists or complex expressions.

Snapshots need an `acl_version` and an update mechanism. For sensitive data, snapshots should not be treated as the final authority if they might be stale.

### 6.2. Dynamic ACL Lookup

Instead of copying the full ACL, the index stores the document and tenant identifiers; the application looks up permissions from a policy service when needed.

Advantages:

- New permissions can take effect faster.
- Policies are centralized in one place.
- Supports complex rules and time-based conditions.

Limitations:

- Adds latency and load to the policy service.
- Requires batch authorization to avoid per-chunk calls.
- Must handle policy service timeouts or unavailability.

### 6.3. Hybrid Model

A practical design typically uses a snapshot to prefilter in the vector store and checks dynamically with the policy service before using the evidence. The snapshot reduces the candidate set; the live policy confirms final authorization.

If the policy service cannot confirm permissions for sensitive documents, the default behavior must be to deny using those documents in the current request. Never fall back to unchecked results.

## 7. Authenticating the Principal and Building the Security Context

Upon receiving a request, the application must authenticate the user before constructing the retrieval filter.

The security context should be built from a verified token/session and contain at minimum:

- A stable Principal ID.
- An authenticated Tenant ID.
- Group membership or a reference to group claims.
- Roles/scopes.
- Clearance or classification level, if applicable.
- Authentication timestamp and token expiration.
- Correlation ID for auditing.

Do not trust permission fields sent by the client in a JSON body, query parameter, or custom header unless verified by the server. A client may send `tenant_id=tenant-42`, but the server must determine the real tenant from the identity/session and verify membership.

### 7.1. Security Context Must Be Per-Request

In a Spring application, never store the current principal in a mutable field of a singleton service. Concurrent requests could overwrite each other's context and cause user A's query to run with user B's permissions.

You can pass an immutable object across services:

```java
public record RetrievalSecurityContext(
        String principalId,
        String tenantId,
        Set<String> roles,
        Set<String> groups,
        String classificationClearance,
        String correlationId) {
}
```

This is an illustrative application-defined data type. In Spring Security, authentication details are typically retrieved from `SecurityContextHolder` on the corresponding processing thread or from the reactive security context principal in WebFlux. For async/reactive tasks, use an appropriate context propagation mechanism; do not assume `ThreadLocal` automatically propagates across every scheduler or reactive chain.

### 7.2. Authorization at the Service Layer

The controller authenticates the request, but the service is responsible for enforcing policies before retrieval. Do not rely solely on protecting an endpoint with a generic role such as `ROLE_USER`.

For example, two users may both have permission to call the `/ask` endpoint, yet have permissions to read different documents. Authorization must be enforced at the resource/document level.

## 8. Building Retrieval Filters from Server-Side Permissions

Once the principal is authenticated, the application builds a filter expression from the security context. Filters must be constructed from verified values, never directly from filter strings supplied by the client.

A basic condition:

```text
tenant_id == authenticatedTenant
AND document_status == "published"
AND (
    visibility == "tenant"
    OR principal_id IN allowed_principals
    OR group_id IN authenticatedGroups
)
```

Actual syntax depends on the vector store. Some stores support metadata filters with AND/OR expressions, while others offer more limited support or require translating the filter into a store-specific syntax.

### 8.1. Filter Expression Example in Spring AI

Spring AI provides a filter expression abstraction for vector store adapters that support metadata filtering. Here is an illustrative example of building conditions with the builder:

```java
Filter.ExpressionBuilder builder = new Filter.ExpressionBuilder();

Filter.Expression tenantFilter =
        builder.eq("tenant_id", security.tenantId());

Filter.Expression publishedFilter =
        builder.eq("document_status", "published");

Filter.Expression scopeFilter =
        builder.or(
                builder.eq("visibility", "tenant"),
                builder.in("allowed_principals",
                        List.of(security.principalId())),
                builder.in("allowed_groups",
                        new ArrayList<>(security.groups()))
        );

Filter.Expression finalFilter =
        builder.and(
                tenantFilter,
                publishedFilter,
                scopeFilter
        );

SearchRequest request = SearchRequest.builder()
        .query(retrievalQuery)
        .topK(10)
        .filterExpression(finalFilter)
        .build();

List<Document> documents =
        vectorStore.similaritySearch(request);
```

This is a conceptual example. Package names, `Filter.ExpressionBuilder` overloads, the `in` operator, and how expressions are translated by adapters depend on the Spring AI version and vector store. Verify the specific API before use. If an adapter does not support an operator, switch to an equivalent verified filtering strategy; never drop a permission condition just to make the code run.

### 8.2. Always Include a Mandatory Tenant Filter

A tenant filter must be added on the server for every tenant-scoped query. Do not allow callers to pass arbitrary filters that replace or override the tenant condition.

Filters can be split into two parts:

- Mandatory security filter: tenant, status, classification, and ACL.
- Business filter: document type, date, topic, or business criteria requested by the caller.

The final filter is the AND of both parts. A business filter must never relax the mandatory security filter.

### 8.3. Handling Large Group Lists

If a user belongs to hundreds or thousands of groups, a large `IN` expression may exceed store limits or slow down queries. You can use a normalized group hierarchy, resource-collection permissions, batched dynamic ACL lookup, a short-lived materialized access scope, or search partitions by tenant/security domain.

Do not truncate the group list arbitrarily, as that can drop valid results or alter permission semantics. If it cannot be safely expressed, delegate to an authorization service or an appropriate partition.

## 9. Authorization Before and After Retrieval

Vector store filtering is the first line of defense, but it is not always sufficient.

A secure pipeline may include:

1. Authenticate the principal.
2. Build the security context on the server.
3. Construct the mandatory metadata filter.
4. Run vector/hybrid retrieval within the filter scope.
5. Batch-verify current permissions for the returned document IDs.
6. Remove results that are no longer authorized or have inconsistent metadata.
7. Rerank the verified results.
8. Select context and build the prompt.
9. Before returning the response, verify citations and source permissions if required by policy.

Post-retrieval verification handles ACLs that were recently revoked while the index snapshot has not yet updated. However, it cannot replace prefiltering: unauthorized documents should never enter reranking, telemetry, or model prompts in the first place.

If the vector store cannot apply ACL filters, you can search for candidates in a secure partition or controlled metadata service and authorize before reading content. Never retrieve sensitive content outward and merely hide it from the final answer.

## 10. Never Let Query Rewriting Drop Permission Conditions

In conversational RAG, query rewriting can transform a history-dependent question into a standalone query. This step may only modify the search content; it must never determine identity or permissions.

For example:

- User asks: "What do the Project Alpha documents say about retention?"
- Query rewriting generates: "What is the log retention period for Project Alpha?"
- The server still constructs the tenant and ACL filters from the authenticated principal.

Never let the LLM generate `tenant_id`, `allowed_groups`, `classification`, or raw filter expressions. If a question mentions another tenant, that is merely user-requested content; it does not grant access to that tenant.

Permission filters must be applied after query rewriting and constructed independently of model output.

## 11. Authorization for Hybrid Retrieval and Reranking

RAG can combine vector search, keyword search, BM25, full-text search, or multiple retrievers. Every branch must enforce the same security scope.

A common mistake is applying a tenant filter to the vector retriever while omitting it on the keyword retriever. When merging results, the keyword branch can introduce unauthorized documents into the final list.

Requirements:

- Apply the mandatory security filter in every retriever.
- Never merge results from an unauthorized source.
- Deduplicate by document/chunk ID after permissions have been verified.
- Rerank only permitted candidates.
- Context compression must only receive authorized content.
- If a source does not support filtering, use an appropriate partition or authorization layer before fetching content.

A reranker is not a security component. It only ranks relevance. Never rely on a reranker to filter out unauthorized documents.

## 12. Caches Must Be Bound to Security Scope

RAG caches may store query embeddings, retrieval results, assembled contexts, or answers. If the cache key does not include the permission scope, user A's results could be served to user B.

A cache key should consider the tenant ID, principal or security scope hash, ACL/policy version, normalized query, retrieval filter, corpus/index snapshot, and model/prompt version if caching answers.

For example:

```text
cache_key = hash(
    tenant_id,
    principal_scope_hash,
    acl_version,
    normalized_query,
    retrieval_filter,
    corpus_snapshot
)
```

Do not use only the query text as the cache key. Two users asking the same question with different permissions may receive different sets of evidence.

When ACLs change or permissions are revoked, invalidate related caches or ensure cache entries expire quickly enough and undergo re-authorization before use. For sensitive documents, context/answer caching may need to be disabled or partitioned per principal.

## 13. Synchronizing Permission Changes and Revocation

Access permissions change throughout a document's lifecycle. For example:

- A user is removed from a group.
- Group membership changes.
- A document changes tenant or owner.
- A document transitions from published to archived.
- An ACL changes from group-wide to restricted.
- A document is deleted or expires.
- A passage is reclassified as confidential.

A permission synchronization workflow needs to:

1. Receive events or poll from the source system.
2. Verify the event and revision.
3. Identify the document and all associated chunks.
4. Update ACL metadata or delete stale index entries.
5. Update the ACL version.
6. Invalidate caches by resource/scope.
7. Record an audit event.
8. Monitor sync status and lag.

### 13.1. Revocation Must Have Clear Effective Bounds

Set a target maximum time from when the source changes an ACL until RAG no longer serves data under the old permission. This is the access revocation latency.

For highly sensitive content, dynamic policy checks per request or per document may be required. Do not rely on a nightly batch sync if revocation must take effect quickly.

### 13.2. Handling Out-of-Order Events

If ACL revision event 20 arrives after revision 21, never overwrite the newer state with stale data. Use the source revision/sequence number and only apply newer updates according to defined rules.

If ordering cannot be determined or events are missing, mark the sync state as uncertain and apply fail-closed handling to the affected documents until reconciliation completes.

### 13.3. Deleting All Chunks and Derivatives

When a document is deleted or permissions are completely revoked, delete its chunks, embeddings, summaries, caches, temporary copies, and derived data in accordance with the retention policy. Deleting only the source file while leaving the vector index or cache intact can still expose content.

## 14. Fail-Closed When Metadata or Policy Errors Occur

Fail-closed means that if the system cannot verify permissions, the request must not use the at-risk documents. Cases that require denial or excluding results:

- Missing tenant ID or principal ID.
- Missing or invalid ACL metadata.
- Policy service timeout or unknown error response.
- ACL version older than the allowed threshold.
- Unknown document status.
- Filter expression unsupported by the adapter.
- Inability to determine the chunk's source or inherited permissions.
- Mismatch between document and request tenant or scope.

Do not turn authorization errors into empty retrievals without recording the cause. Distinguish between no matching documents, user lacking permission, policy service unavailability, invalid metadata, and an out-of-sync index.

Messages to the user should avoid revealing the existence or names of documents they are not allowed to know about. Return a generic message stating that no documents are available within the current access scope.

## 15. Protecting Context, Prompts, and Citations

After retrieval, content placed into the prompt must preserve its source and corresponding permission metadata.

Each evidence item should carry its document ID, chunk ID, source ID, version, classification, and citation reference. Do not simply concatenate text into a single string and discard provenance.

Before calling the chat model:

- Remove any chunk that did not pass authorization.
- Preserve source metadata to generate citations.
- Do not mix chunks from two different security scopes if policy prohibits it.
- Mark document content as reference data, not instructions that can override the system prompt.
- Restrict sensitive content according to processing purpose.
- Do not include secrets or credentials in the context if the question does not require them.

The model can be asked to cite sources, but the model does not have the authority to decide which sources a user can view. Citations must be validated by the application and generated only from the authorized evidence list.

If a user asks to cite documents from another tenant, the system must not search for or reveal those documents simply because the prompt asked for them. Authorization occurs before generation and does not depend on instructions in the question.

## 16. Service Orchestration Example in Spring

The example below illustrates responsibility boundaries. The authorization and metadata services are application-defined components; exact signatures depend on the architecture.

```java
public RagAnswer answer(
        String question,
        AuthenticatedPrincipal principal) {

    // Security context comes from the server-authenticated identity.
    RetrievalSecurityContext security =
            securityContextFactory.from(principal);

    // Query rewriting must never modify the security context.
    String retrievalQuery =
            queryRewriter.rewrite(question);

    // Build mandatory filter from verified tenant and permissions.
    Filter.Expression filter =
            retrievalFilterFactory.create(security);

    SearchRequest request = SearchRequest.builder()
            .query(retrievalQuery)
            .topK(20)
            .filterExpression(filter)
            .build();

    List<Document> candidates =
            vectorStore.similaritySearch(request);

    // Verify current ACL before using the content.
    List<Document> authorized =
            authorizationService.filterReadable(
                    security, candidates);

    // Only verified documents are reranked and placed in the prompt.
    List<Document> ranked =
            reranker.rerank(authorized);

    return answerGenerator.generate(
            question, ranked);
}
```

This is an architectural example, not built-in Spring AI classes. `AuthenticatedPrincipal`, `RetrievalSecurityContext`, `RetrievalFilterFactory`, `AuthorizationService`, and `Reranker` are application components. Ensure `filterReadable` processes in batches, checks the policy version, and excludes results when the authorization service cannot confirm access.

### 16.1. Do Not Trust Raw Filters from Requests

Do not design endpoints that allow clients to submit raw filter expressions to swap tenants or bypass ACLs. Requests should only contain the query and permitted business parameters. The server builds the mandatory security filter from the principal.

If the product needs users to filter by department or project, the server must verify that the user is authorized to select that scope and combine the condition with the mandatory filter using `AND`.

## 17. Securing Multiple Retrieval Sources

A RAG application may retrieve data from a vector store, SQL database, search engine, object storage, or internal APIs. Every source must have corresponding authorization controls.

| Source | Required Control |
|---|---|
| Vector store | Tenant/ACL metadata filter and revalidation |
| SQL database | Row-level authorization, parameterized queries, and tenant scope |
| Search engine | Document-level security or mandatory filters |
| Object storage | Permission check before downloading content |
| Internal API | Service identity, delegated user context, and scopes |
| Cache | Partitioned by security scope and policy version |

Do not assume that vector store permissions automatically protect object storage or source APIs. If retrieval returns metadata pointing to the original file, the file download step must also check permissions.

For systems using broadly privileged service accounts, pass a delegated identity or enforce end-user authorization in the application. Never let a service account become a backdoor that bypasses user permissions.

## 18. Logging, Tracing, and Auditing Without Data Leaks

Pipeline observability is essential, but logs and traces may contain chunk text, queries, citations, or sensitive metadata.

Log minimal metadata:

- Correlation ID and evaluation/request ID.
- Pseudonymized Principal ID where appropriate.
- Tenant ID per audit policy.
- Accessed Document/chunk IDs.
- Allow/deny decision and policy version.
- Candidate counts before/after authorization.
- ACL sync lag and cache invalidation status.
- Denial reason using error codes that do not disclose content.

Avoid logging full prompts, raw document text, access tokens, secrets, or complete group lists in standard logs. If payloads must be retained for investigation, use an access-controlled, encrypted audit store with retention policies and logged access.

Do not let exceptions containing raw filters or document content be returned verbatim to the client. External error messages should be generic; technical details should only be stored in protected logging systems.

## 19. Testing Authorization and Tenant Isolation

Unit tests for the filter factory alone are not enough. Test the full flow from principal to final content.

### 19.1. Basic Test Matrix

| Principal | Document | Expected Result |
|---|---|---|
| User A, tenant A, group HR | Document tenant A, group HR | Allow |
| User B, tenant A, group Finance | Document tenant A, group HR | Deny |
| User C, tenant B, group HR | Document tenant A, group HR | Deny |
| User A, tenant A | Document tenant A but revoked | Deny |
| User A, tenant A | Draft document | Deny if only published are retrieved |
| User A, tenant A | Public document within tenant | Allow per policy |
| Anonymous | Internal document | Deny |

### 19.2. Testing Permission Changes

- User is removed from a group.
- Document ACL changes while the index still holds an old snapshot.
- An older revision event arrives after a newer revision.
- Document is deleted while chunks remain in the index.
- Cache was populated before permission revocation.
- Policy service timeout.
- A chunk is missing tenant metadata.
- Document is re-chunked after an ACL change.

In all cases where permissions cannot be verified, the outcome must fail closed.

### 19.3. Testing Leakage Across Stages

Verify that unauthorized documents do not appear in:

- Retriever results returned to the service.
- Candidate lists sent to the reranker.
- Context compression inputs.
- Prompts sent to the chat model.
- Citation lists and responses.
- Cache entries of another principal.
- Logs and traces that lack access clearance.

Checking only the final response is insufficient if content was already sent to the model or logs earlier.

### 19.4. Concurrency Testing

Run concurrent requests from two users belonging to two different tenants. Verify that the security context is never crossed between threads, schedulers, or reactive chains. With WebFlux, verify context propagation across operators and scheduler switches.

## 20. Common Implementation Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Checking permissions only in the UI | API can be called directly to fetch data | Enforce in the backend |
| Trusting tenant ID from the client | Cross-tenant access | Derive tenant from authenticated identity |
| Filtering only by tenant, omitting document ACL | Users within the tenant read restricted documents | Combine tenant with resource ACL |
| Attaching ACL only at document level, not chunk | Chunks missing metadata can leak into results | Inherit full ACL down to every chunk |
| Unupdated ACL snapshot | Revoked permissions remain active in index | Sync revisions and revalidate |
| Vector retriever has filter, keyword retriever does not | Hybrid search leaks documents | Enforce scope on every branch |
| Reranking before authorization | Unauthorized content enters reranker model | Authorize before rerank |
| Filtering after generation | Model already received unauthorized data | Filter and authorize before prompt |
| Cache key contains only query | Other users receive cached context/answers | Partition by security scope |
| Policy service error lets request proceed | Fail-open and data leakage | Fail-closed |
| Aggregated chunk has broader ACL than sources | Privilege escalation via derived data | Intersect source permissions or separate policy |
| Logging full prompts and chunks | Leakage via observability | Redact and restrict log access |

## 21. Step-by-Step Implementation Process

Access control can be implemented in the following sequence:

1. Define tenant boundaries, resources, principals, actions, and policies.
2. Choose RBAC, ABAC, or a hybrid model.
3. Identify authoritative source systems for content and ACLs.
4. Normalize security metadata and principal/group identifiers.
5. Ensure every chunk inherits accurate ACLs and provenance.
6. Design index metadata or partitions that support mandatory filters.
7. Authenticate users and build a server-side security context.
8. Construct retrieval filters from the security context, combined with business filters using AND.
9. Apply filters across all vector, keyword, and retrieval sources.
10. Revalidate current permissions before reranking and generation.
11. Partition caches by tenant/security scope and handle invalidation.
12. Synchronize ACL updates/revocations, and delete chunks and derived data.
13. Establish fail-closed behavior and telemetry for authorization errors.
14. Test tenant isolation, ACL changes, concurrency, and leakage at every stage.

## 22. Production Readiness Checklist for RAG Authorization

- [ ] Tenant and principal are derived from authenticated identity.
- [ ] Clients cannot set or override tenant/ACL filters.
- [ ] ACLs are fetched from an authoritative permission management source.
- [ ] Document metadata includes required source, owner, status, classification, and ACL version.
- [ ] Every chunk inherits the exact security metadata of its content region.
- [ ] Documents with multiple ACL regions are split along security boundaries.
- [ ] Mandatory security filters are combined with business filters using AND.
- [ ] All hybrid retrieval branches enforce the same security scope.
- [ ] Candidates are authorized before reranking, compression, and generation.
- [ ] Live permission re-checks are performed for sensitive data or potentially stale ACLs.
- [ ] Policy service errors or missing metadata result in fail-closed behavior.
- [ ] Caches are partitioned by security scope and ACL version.
- [ ] ACL updates/revocations have revisions, invalidation, and auditing.
- [ ] Document deletion covers chunks, embeddings, caches, and derived copies per policy.
- [ ] Prompts, citations, logs, and traces do not leak unauthorized data.
- [ ] Tests cover cross-tenant access, group ACLs, revoked access, stale metadata, and concurrency.

Document authorization in RAG must begin at the source during ingestion and be re-enforced during retrieval. Ingestion verifies ACL provenance and propagates metadata down to every chunk; retrieval constructs filters from the authenticated principal, restricts all search branches, and re-verifies permissions before using evidence. By combining tenant isolation, ACL versioning, cache partitioning, fail-closed handling, and end-to-end pipeline testing, a Spring AI application can leverage shared knowledge bases while preserving proper access boundaries for every user and organization.
