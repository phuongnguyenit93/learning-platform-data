# Metadata for Tenants, Permission Groups, and Retrievable Scope

In a Retrieval-Augmented Generation (RAG) application, Document metadata helps the system understand who a passage belongs to, where it came from, in what scope it is currently effective, and which users are allowed to retrieve it. For Spring AI applications serving multiple customers or business groups, metadata also serves as input for restricting the dataset before placing content into the language model's context.

In the **SPRING_AI_RAG** module, metadata design must be tied to the entire data lifecycle: document ingestion, chunking, storage in a vector store, retrieval, answer generation, permission updates, and data deletion. A search filter has security meaning only when its attributes come from trusted sources, are preserved consistently across stages, and are enforced on every retrieval path.

## 1. What Role Does Metadata Play in Document?

In Spring AI, **Document** represents text content along with a key-value metadata set. Content is typically used to generate embeddings and provide evidence for the model. Metadata describes the content and supports operations such as result filtering, source provenance, version management, and access-scope enforcement.

For example, two paragraphs may describe the same procedure yet belong to two different customers. If search relies purely on semantic similarity, the vector store may return the other customer's paragraph because the text is similar. Metadata **tenant_id** restricts results to the current customer's data space.

Metadata does not enforce access control by itself. Storing **access_groups: ["finance"]** on a Document does not make the vector store automatically know that only Finance group members may view the content. The application must determine the requester's identity and permissions, construct appropriate filter conditions, and ensure those conditions are applied during retrieval.

Three roles can be distinguished:

- **Description and provenance:** indicates which source, version, page, or section the document came from.
- **Classification and search scoping:** narrows data by tenant, group, document type, effective period, or business domain.
- **Access control support:** provides attributes so application policy can decide which documents are permitted to appear in retrieval results.

## 2. Commonly Needed Metadata Attributes

Do not put every business detail into metadata. Choose attributes that have a clear purpose, remain stable, and can be processed by the vector store's filter engine.

| Attribute | Meaning | Example |
|---|---|---|
| **tenant_id** | Customer or organization data space | **tenant-42** |
| **access_groups** | Groups authorized to access the document | **["finance", "audit"]** |
| **owner_id** | Owner or responsible person | **user-108** |
| **visibility** | Display scope per policy | **TENANT**, **GROUP**, **PRIVATE** |
| **classification** | Data sensitivity classification | **INTERNAL**, **CONFIDENTIAL** |
| **document_id** | Source document identifier | **policy-2026-04** |
| **document_version** | Content version | **4** |
| **source_type** | Data source category | **POLICY**, **WIKI**, **CONTRACT** |
| **valid_from**, **valid_until** | Time window during which content is effective | Start and end dates |
| **department** | Business domain or owning unit | **accounting** |

An illustrative metadata structure:

~~~yaml
tenant_id: tenant-42
access_groups:
  - finance
  - audit
owner_id: user-108
visibility: GROUP
classification: CONFIDENTIAL
document_id: policy-2026-04
document_version: 4
source_type: POLICY
valid_from: "2026-01-01"
valid_until: null
source_uri: "knowledge/policies/finance-approval.pdf"
page: 7
~~~

The values in this example are illustrative. When implementing, align data types and field naming conventions with the vector store in use. Some stores support string and numeric comparisons well, while support for arrays, null values, dates, or nested expressions can vary.

Prefer stable identifiers such as **tenant-42** or **finance** over mutable display names such as “Sun Company” or “Finance Department”. Display names can be fetched from a directory service when presenting results to users. Never store login tokens, passwords, secret keys, or credentials in metadata.

### Tenant, Permission Groups, and Retrieval Scope Are Three Distinct Dimensions

- **Tenant** identifies which organization or customer owns the data. This is usually a mandatory isolation boundary.
- **Permission group** identifies which business groups a user belongs to and which groups are authorized to view a document.
- **Retrieval scope** is the full set of conditions for a specific query. It can combine tenant, groups, owner, classification level, effective status, and business filters.

For example, an employee belonging to tenant **tenant-42** and group **finance** can view documents shared with the whole tenant or the Finance group. That person must not view another employee's private document merely because it resides in the same tenant.

## 3. Attaching Metadata Properly to Documents and Chunks

Metadata must stay with the content throughout ingestion. When a splitter divides a Document into multiple chunks, each chunk must retain the security and provenance attributes of the source document. If content is split while **tenant_id** or **access_groups** are dropped, the chunks may no longer carry enough information to enforce retrieval policy.

Example of a source document normalized into a Document:

~~~java
// Illustrative code: Document instantiation may vary by Spring AI version.
Map<String, Object> metadata = new HashMap<>();
metadata.put("tenant_id", tenantId);
metadata.put("access_groups", List.of("finance", "audit"));
metadata.put("visibility", "GROUP");
metadata.put("document_id", "policy-2026-04");
metadata.put("document_version", 4);
metadata.put("source_type", "POLICY");

Document document = new Document(extractedText, metadata);
~~~

After splitting, every chunk generated from this document must inherit the permission and provenance attributes. Chunk-specific fields such as **chunk_index**, **page**, **section**, or **content_hash** can be added.

~~~yaml
tenant_id: tenant-42
access_groups:
  - finance
  - audit
visibility: GROUP
document_id: policy-2026-04
document_version: 4
chunk_index: 3
page: 7
section: Expense Approval
~~~

Do not let a single chunk hold content governed by two different policies. If a page contains a public section and a restricted-group section, split along appropriate boundaries and attach separate metadata to each segment. If a clean split is impossible, apply the more restrictive scope to the entire chunk.

When merging content from multiple sources, never arbitrarily pick the metadata of the first or last source. Define a policy per field. For instance, a chunk merged from two documents belonging to different permission groups may have to be rejected, or allowed only when the intersection of permissions defines a clear audience. Preserving source security boundaries is much easier to govern.

## 4. Determining Retrieval Scope from Authenticated Identity

Every query requires a security context constructed from an authenticated identity. This context may include:

- Current tenant ID.
- User ID or service principal.
- Groups and roles verified by the identity system.
- Additional permissions or attributes per business policy.
- Policy version or permission check timestamp, if the system tracks changes.

The application must obtain these values from a verified login session, signature-validated token, or trusted identity service. Never use **tenant_id**, **user_id**, or **groups** submitted by the user inside the question text as authorization grounds. A user might ask “search documents from another tenant”; that question must never alter the authorized tenant.

A simple policy can be expressed as follows:

~~~text
RETRIEVABLE WHEN:
  document's tenant_id = user's tenant_id
  AND
  (
    visibility = TENANT
    OR user's groups intersect document's access_groups
    OR document's owner_id = user's user_id
  )
  AND
  document is currently in effect
  AND
  classification level matches user's permissions
~~~

This is an illustrative logical representation. Actual conditions must reflect product policy. For example, **PRIVATE** may permit access only to the owner and certain admin roles; **TENANT** may allow all members within the tenant; and **GROUP** requires at least one shared group.

Mandatory security conditions must be combined with business filters requested by the user. If a user asks to search accounting documents, the application can add **department = accounting** inside the authorized scope. User-selected filters may only narrow the scope; they must never replace or remove mandatory tenant and ACL conditions.

## 5. Applying Filters During Spring AI Retrieval

Spring AI provides **VectorStore** to add Documents and perform similarity searches. Search requests can carry metadata conditions via the filter expression mechanism. Supported expression syntax and operators depend on the Spring AI version and integrated vector store.

The processing flow should follow this order:

1. Authenticate the user and determine the tenant.
2. Fetch current groups, roles, and permissions from a trusted source.
3. Build the mandatory retrieval policy.
4. Combine the policy with the query's business filters.
5. Send the query and filter expression to VectorStore.
6. Pass only authorized Documents to ranking, context building, and answer generation.

The following example illustrates responsibility boundaries; **resolveScope** and **compileFilter** are application logic, not default Spring AI APIs:

~~~java
// Pseudocode: illustrates how to structure the retrieval flow.
RetrievalScope scope = authorizationService.resolveScope(authenticatedUser);

FilterExpression mandatoryFilter =
    policyCompiler.compileMandatoryFilter(scope);

FilterExpression requestFilter =
    policyCompiler.combineWithRequestFilter(
        mandatoryFilter,
        userSelectedFilters
    );

SearchRequest searchRequest = SearchRequest.builder()
    .query(question)
    .topK(8)
    .filterExpression(requestFilter)
    .build();

List<Document> authorizedDocuments =
    vectorStore.similaritySearch(searchRequest);

// Only Documents within the permitted scope proceed.
String context = contextBuilder.build(authorizedDocuments);
~~~

The critical point is that **mandatoryFilter** is constructed server-side from the authenticated identity. **userSelectedFilters** only adds search conditions. Never accept an arbitrary filter expression from the client and pass it through directly, as a caller could modify the expression to strip tenant constraints or broaden the scope.

### Filter Before Entering the Model

Every stage capable of exposing content must receive permission-filtered input:

- Vector search and keyword search.
- Merging results from multiple retrievers.
- Reranking or rescoring.
- Context assembly and prompt construction.
- Answer generation, source citations, and preview rendering.

If the system combines vector search with keyword search, both branches must enforce the same policy. When merging results, verify that neither branch introduces out-of-scope documents into the final list. A reranker is not a security boundary either; it merely reorders the candidates provided to it.

Searching first and filtering later at the application layer can create risk if data is not controlled before passing through intermediate components. Prefer filters executed directly by the vector store during the query. If the store lacks support for required conditions, use data isolation or a controlled retrieval layer to guarantee unauthorized content never enters rerankers, logs, caches, or prompts.

## 6. Choosing a Tenant Isolation Strategy

There are multiple ways to organize data for a multi-tenant system. The choice depends on security requirements, customer count, data scale, and vector store capabilities.

| Strategy | How it works | Best suited when | Considerations |
|---|---|---|---|
| Single collection, metadata filtering | All tenants share one collection; each Document carries **tenant_id** | Large tenant count, centralized operations needed | Every query requires a mandatory tenant filter; inspect configuration and indexes carefully |
| Dedicated collection or namespace per tenant | Each tenant has a separate data area within the same service | Stronger isolation and simpler search scoping desired | Managing lifecycle of many namespaces and accurate tenant routing |
| Dedicated vector store or cluster | Separate data infrastructure per tenant or tenant group | Strict isolation, scale, or custom policy requirements | Higher cost and more complex operations, backups, and upgrades |

No strategy is automatically safe if routing or configuration is wrong. With metadata filtering, a single query missing the **tenant_id** condition can leak cross-tenant data. With dedicated namespaces, the application must still select and verify the namespace using the authenticated identity. With dedicated infrastructure, connection strings and access credentials to each store must also be protected.

A hybrid model is also viable: standard tenants share a collection while tenants with strict isolation requirements live in dedicated namespaces or stores. Regardless of the model chosen, the application should have a single component responsible for mapping the authenticated tenant to its corresponding data scope.

## 7. Managing Permission Changes and Metadata Lifecycle

Access rights can change after documents have been embedded and stored in the vector store. For example, an employee moves from Finance to Operations; a document is reclassified as restricted; or a contract expires. If metadata is not updated, the retriever may keep returning data under stale permissions.

Clearly define how to handle the following events:

- **Group membership changes:** retrieve current groups from the identity system at query time. Do not rely on stale cached group lists.
- **Document ACL changes:** update metadata on all related chunks or delete and re-index the document.
- **Emergency permission revocation:** provide a mechanism to deactivate the document or block retrieval immediately even while embedding updates are still running.
- **Document expiration:** update status or effective intervals so expired documents no longer appear in results.
- **Data deletion:** delete vectors and related records by **document_id**, tenant, and version; check replicas, caches, and secondary indexes as well.

A chunk's permission metadata is typically a snapshot of policy at indexing time. If permissions change frequently or require instant revocation, you may need an additional post-retrieval ACL check against current permissions before placing content into context. In that case, the extra check must completely strip any results that are no longer valid.

Retrieval caches must be designed around identity and permission scope. Never share retrieved results across two users or two tenants unless the cache key captures every factor affecting authorization. When policies or memberships change, expire or invalidate affected caches.

## 8. Common Design Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Filtering only by tenant and ignoring permission groups | Users in the same tenant can view private documents of other groups | Combine tenant with visibility, groups, and owner per policy |
| Trusting **tenant_id** sent by the client | Users can request retrieval of another tenant's data | Obtain tenant from server-side authenticated identity |
| Chunks fail to inherit ACL metadata | Parts of content lose protective conditions | Validate mandatory metadata after splitting and before writing vectors |
| Merging multiple sources with different ACLs into one chunk | Sensitive content inherits broader access | Preserve document boundaries or apply the stricter policy |
| Filtering only at prompt assembly after logging or reranking | Unauthorized data appears in intermediate components | Enforce scope at retrieval time and verify before sensitive steps |
| Failing to update metadata when permissions change | Stale permissions remain active in the index | Sync ACLs, support revocation, and check current permissions when needed |
| Cache not scoped to permissions | One user's results can be served to another user | Partition caches by tenant, principal, and policy version |
| Allowing arbitrary filter expressions from the client | Users can drop mandatory conditions | Server compiles expressions from verified attributes |

A helpful principle is deny by default. If **tenant_id** is missing, ACL metadata is invalid, scope cannot be determined, or the vector store cannot enforce mandatory conditions, the application must never broaden search to force an answer. Return empty results or report that data cannot be retrieved in the current scope.

## 9. Testing Retrieval Scope

Metadata testing must verify both permitted and denied scenarios. Checking only that a query returns the expected document is insufficient; you must prove out-of-scope documents cannot appear in results, context, citations, or caches.

Suppose there are two tenants and two groups inside the first tenant:

| User | Tenant | Group | Permitted documents |
|---|---|---|---|
| An | **tenant-42** | **finance** | Tenant-wide documents and documents shared with Finance |
| Bình | **tenant-42** | **operations** | Tenant-wide documents and documents shared with Operations |
| Chi | **tenant-77** | **finance** | Only documents in **tenant-77** granted to Chi |

A test suite can include:

1. An queries finance rules: documents shared with Finance may appear.
2. Bình sends a semantically similar question: Finance-only documents must not appear in Bình's results.
3. Chi queries the same keywords: must not receive documents from **tenant-42**, even though Chi is also in a Finance group.
4. An tampers with the tenant parameter in the request: scope must still come from the authenticated identity.
5. An is removed from the Finance group: Finance-only documents must disappear per revocation policy.
6. A chunk is missing mandatory **tenant_id** or **access_groups**: the chunk must be rejected or handled per defined safety rules.
7. An expired or deleted document: must not appear in retrieval, context, or citations.
8. Results are cached for An: Bình must not receive those results via a shared cache key.

Inspect the list of retrieved Document IDs and metadata, not just the final answer. A model might omit unauthorized content in its prose even though that content entered the prompt; testing only the final answer is therefore insufficient to prove data protection.

## 10. Observing the Pipeline Without Leaking Data

To investigate retrieval failures, the system must record enough information to reproduce filtering decisions: resolved tenant, policy version, candidate counts before and after filtering, number of results placed into context, query ID, and filter execution status. This helps detect missing-filter queries, inconsistent metadata, or unsynced permission changes.

Do not write full chunk content, prompts, login tokens, or sensitive details into standard logs. You can log document IDs, chunk IDs, tenant codes protected per log policy, exclusion reasons, and result counts. Log access must also be controlled because metadata can reveal organizational structure or document existence.

For denied queries, log reasons at an appropriate granularity such as **TENANT_SCOPE_MISMATCH**, **GROUP_NOT_ALLOWED**, **DOCUMENT_EXPIRED**, or **MISSING_REQUIRED_METADATA**. Avoid returning details about forbidden documents to end users, since error messages can inadvertently confirm the existence of data.

## 11. Metadata Design Checklist for Multi-Tenant RAG

Before deploying the pipeline to production, verify that:

- Every Document and chunk has a valid tenant identifier.
- Permission metadata is generated from trusted governance sources, not user-controlled content.
- Conventions for visibility, groups, owner, and classification are clearly defined.
- Every retriever and every search branch enforces mandatory tenant and ACL conditions.
- User business filters only narrow the already authorized scope.
- Reranking, context builders, citations, and caches receive only controlled data.
- Permission update, revocation, and deletion workflows cover all chunks of a document.
- Cross-tenant access, cross-group access, and missing metadata scenarios are tested.
- Logs are sufficient for investigation without leaking sensitive content.

Metadata bridges the RAG data model and the application's access policy. When tenant, permission groups, and retrieval scope are represented consistently on Documents and individual chunks, Spring AI can coordinate with the vector store to retrieve the exact knowledge within the permitted scope. This lets the system supply appropriate evidence into context, preserve source provenance, and reduce the risk of data leakage across customers or user groups.
