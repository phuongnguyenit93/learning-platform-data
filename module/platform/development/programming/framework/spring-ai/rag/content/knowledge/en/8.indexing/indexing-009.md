# Separating Index Write Permissions from Query-Serving Retrieval Permissions

In a Retrieval-Augmented Generation (RAG) application, knowledge ingestion and question answering have very different permission needs. The ingestion path must read data sources, generate document embeddings, and write or update vectors in the index. The answering path only needs to embed the question, search for relevant chunks, and read authorized content to include in context. If both paths share one service identity with write, modify, and delete permissions on the index, a bug in the Q&A API or a compromised component can alter the knowledge base.

With **SPRING_AI_RAG**, separate the identities, credentials, and permissions of the two paths. The ingestion service receives least-privilege write access to its assigned data scope; the retrieval service receives only the search and read permissions required to answer queries. Alongside service permissions, the application must still enforce user permissions on every query. A service's read permission on an index does not mean every user is allowed to view every document in that index.

## 1. Two Paths with Two Purposes and Two Permission Sets

A RAG pipeline typically has two primary paths:

- **Ingestion / indexing:** fetch documents from authorized sources, normalize, split, embed documents, and write Documents along with vectors and metadata into the vector store.
- **Retrieval / answering:** authenticate the requester, determine permitted data scope, embed the query, search matching chunks, build context, and invoke the language model.

The ingestion path typically runs on a schedule, on events, or by administrator request. The retrieval path runs when users ask questions and is usually high-sensitivity because it processes data under the logged-in user's identity.

If an application shares one credential granting **upsert**, **query**, and **delete**, every component holding that credential can execute all three operations. An injection bug in a Q&A endpoint, a misconfiguration, or a leaked secret can turn retrieval access into permission to alter or wipe knowledge.

Separating permissions limits blast radius:

- A bug in the retrieval path cannot modify or delete the index.
- A bug in the ingestion path cannot automatically read every data source outside its job scope.
- Administering collections, indexes, namespaces, and credentials requires a separate operational identity with controlled procedures.

## 2. Distinguishing Service Permissions from User Permissions

Two distinct authorization layers must be enforced simultaneously.

**Service identity permissions** are the operations an application process is permitted by the backend. For example, the ingestion identity can upsert into a collection, whereas the retrieval identity can only query and read needed records.

**End-user permissions** define the scope of documents an individual may view based on tenant, group, role, owner, data classification, and business policy. A retrieval service might be allowed to query an entire collection at the infrastructure layer, yet every request must still restrict results to the asking user's permissions.

For example: the retrieval service can search a shared enterprise collection. An employee in Finance may retrieve public tenant documents and documents shared with Finance. An employee in Operations may hit the exact same endpoint and service identity, yet a server-constructed filter must restrict results to Operations.

Thus, two separate questions must be answered:

1. **Which vector store operations is this process allowed to perform?**
2. **Which Documents is the current user allowed to retrieve?**

ACL metadata cannot replace backend-level service permissions; conversely, a read-only credential cannot replace per-user access policies.

## 3. Recommended Identity Model

A clear design typically separates at least three roles:

| Identity | Responsibility | Required Permissions | Permissions to Avoid |
|---|---|---|---|
| Ingestion writer | Read authorized sources, embed documents, and write chunks | Write or upsert into assigned collection/namespace; call document embedding model if needed | Full vector database administration, cross-scope tenant access, unnecessary query operations |
| Retrieval reader | Embed questions, search, and read chunks | Query/search and read needed content; call query embedding model | Upsert, insert, update, delete, create or delete collections |
| Index administrator | Create indexes, change schemas, configure, back up, or delete data regions | Administrative permissions required for operational tasks | Using this credential in Q&A requests or routine ingestion workers |

You can further split identities per data source or tenant when strong isolation is needed. For instance, an HR document worker writes only to the HR namespace; a product knowledge worker writes only to the Product namespace. This bounds impact when a pipeline is misconfigured.

Not every system supports strict write-only permissions. Some vector databases offer granular query and upsert roles; others only support collection-level roles or broad API keys. Verify your provider's actual capabilities. If the backend cannot scope permissions narrowly enough, reinforce boundaries with separate collections/namespaces, dedicated service accounts, network policies, and deployment isolation.

## 4. Architecture Separating Write and Read Paths

A general model:

~~~text
AUTHORIZED KNOWLEDGE SOURCES
        |
        v
Ingestion worker
        |
Writer service identity
        |
Embed documents
        |
Upsert Documents
        |
        v
Vector Store
        ^
        |
Query/Search + Read
        |
Reader service identity
        |
User --> Q&A API --> Authenticate user
        |
Resolve tenant/ACL
        |
Server-enforced mandatory filter
        |
Embed question
        |
Retrieval
        |
Build context
        |
Generative model
        |
Answer
~~~

The ingestion worker and Q&A API can be separate deployable applications or separate processes with distinct security configurations. Even within a single Spring Boot application, split beans/clients and credentials by path and enforce limits at the backend. Splitting packages or service names while sharing one all-powerful credential creates no real security boundary.

Another key rule: never let a Q&A request invoke index-writing capabilities directly. If a user needs to request a knowledge update, the API should enqueue an authenticated, authorized ingestion request. The ingestion worker processes it in a separate flow under the writer identity.

## 5. Granting Least Privilege to the Ingestion Writer

The ingestion writer should hold write access only to the data regions its pipeline owns. Scope can be bounded by collection, namespace, project, database, or tenant depending on the backend.

Writer permissions may include:

- Sending chunk text to the embedding model for document embeddings.
- Upserting or inserting vectors along with content and metadata.
- Reading ingestion job status from the application ledger.
- Reading records back by ID if reconciliation requires it and the backend permits.
- Deleting or replacing old chunks only when document update tasks require it and permission is explicitly granted.

Separate delete permissions from write permissions when the provider allows it. A worker tasked solely with adding new documents does not need permission to delete an entire collection. For version replacement, scope delete rights to a specific namespace or delegate cleanup to a separately authorized maintenance worker.

The writer must also be constrained at the data source. An index-writing credential must not simultaneously grant read access to every raw document repository. Workers should receive only documents authorized by the source or document management service. If a worker can read all internal files, a bug in source fetching can push unauthorized data into the index even when vector store permissions are restricted.

### Separating document embedding permissions

If the embedding provider supports scoped API keys or service accounts, restrict the ingestion identity to document-embedding endpoints. If the provider does not distinguish input types, grant access only to needed models and restrict network access, quotas, model IDs, and per-application secrets.

Never use an AI provider's administrative API key inside a worker. Secrets should permit only the required models and projects. Quotas and token-usage monitoring help catch runaway workers or ingestion loops.

## 6. Granting Read-Only Permissions to the Retrieval Service

The retrieval service needs to search and fetch relevant Document contents. Its identity should hold query/search and read permissions scoped to the served collections or namespaces.

Typically required permissions:

- Sending query vectors or similarity search requests.
- Reading content and metadata of returned results.
- Using filter expressions if supported by the backend.
- Reading index metadata needed for querying, within provider limits.

Permissions unnecessary for a standard Q&A API:

- Adding Documents or vectors.
- Upserting, updating metadata, or altering content.
- Deleting a Document or an entire collection.
- Creating, deleting, or altering index configuration.
- Managing vector database credentials, users, roles, or policies.

If the retrieval service uses Spring AI `VectorStore` and an implementation exposes `add`, `delete`, and `similaritySearch` methods, seeing those methods in the Java API does not mean the backend identity should hold all those permissions. The backend must reject write operations invoked with the reader credential. This acts as a critical safeguard even if code accidentally calls the wrong method.

Never place writer secrets in environment variables or configuration readable by the retrieval service. If a process can read writer credentials from the filesystem, secret manager, or shared config, backend permission separation loses much of its value.

## 7. Applying Permission Separation in a Spring AI Application

Spring AI provides the `VectorStore` abstraction to add, delete, and search Documents. While the abstraction works across backends, actual permissions are enforced by credentials and policies in the vector database or integrated service.

One pattern configures two clients/beans with separate connection settings, each using its own service identity's secret. Exact bean names and properties depend on the vector store starter, Spring AI version, and provider authentication mechanism.

Conceptual configuration example:

~~~yaml
app:
  rag:
    indexing:
      vector-store:
        endpoint: secret://RAG_INDEX_WRITER_ENDPOINT
        credential: secret://RAG_INDEX_WRITER_CREDENTIAL
        collection: knowledge
    retrieval:
      vector-store:
        endpoint: secret://RAG_INDEX_READER_ENDPOINT
        credential: secret://RAG_INDEX_READER_CREDENTIAL
        collection: knowledge
~~~

This is an illustrative application config structure, not standard Spring AI properties. Secret references must resolve from a secret manager or suitable secret management mechanism. Never commit real values to repositories, log secrets, or inject them into prompts.

If the provider supports two credentials on the same collection, the writer credential receives ingestion-scoped write access while the reader credential gets search and read access only. If the provider separates endpoints or projects, configuration must reflect exact permitted data regions.

### Example bean and service organization

The code below illustrates dependency boundaries. Client factory methods and credential configuration are application wiring, not a universal API across all Spring AI vector stores.

~~~java
@Configuration
class RagVectorStoreConfiguration {

    @Bean("writerVectorStore")
    VectorStore writerVectorStore(
            WriterVectorStoreClientFactory factory,
            WriterCredentials credentials) {
        return factory.create(credentials);
    }

    @Bean("readerVectorStore")
    VectorStore readerVectorStore(
            ReaderVectorStoreClientFactory factory,
            ReaderCredentials credentials) {
        return factory.create(credentials);
    }
}
~~~

The ingestion flow injects only the writer bean:

~~~java
@Service
class KnowledgeIndexer {

    private final VectorStore writerVectorStore;

    KnowledgeIndexer(
            @Qualifier("writerVectorStore") VectorStore writerVectorStore) {
        this.writerVectorStore = writerVectorStore;
    }

    public void index(List<Document> chunks) {
        writerVectorStore.add(chunks);
    }
}
~~~

The Q&A flow injects only the reader bean:

~~~java
@Service
class KnowledgeRetriever {

    private final VectorStore readerVectorStore;

    KnowledgeRetriever(
            @Qualifier("readerVectorStore") VectorStore readerVectorStore) {
        this.readerVectorStore = readerVectorStore;
    }

    public List<Document> retrieve(SearchRequest request) {
        return readerVectorStore.similaritySearch(request);
    }
}
~~~

This example focuses on injecting the right dependency. In production, verify that your specific factory and adapter support isolated credential configurations. If an implementation shares an underlying connection or client across both beans, creating two bean names alone will not establish two backend identities.

You can define narrower interfaces to restrict which operations each service sees. For instance, **IndexWriter** exposes only write methods; **KnowledgeSearch** exposes only search methods. This application-level control prevents accidental calls, though backend permissions remain essential when code or endpoints fail.

## 8. User Permissions Must Be Enforced in the Retrieval Path

A reader identity often holds search access across a large collection. Therefore, the retrieval service must construct filters from the authenticated user's identity rather than taking access scope directly from arbitrary client parameters.

Security context may include:

- Current tenant extracted from a verified session or token.
- User ID or service principal.
- Groups, roles, and permissions verified by the identity system.
- Permitted data classification levels.
- Document status and effective dates.
- Active access policy version if needed for auditing.

Processing flow:

1. Authenticate the user at the API gateway or Spring Security.
2. Build security context from the verified principal.
3. Compute mandatory tenant and ACL constraints server-side.
4. Merge with user-requested business filters while permitting scope narrowing only.
5. Enforce filters in vector search and every other retrieval branch.
6. Pass only authorized results to the reranker, context builder, and generative model.

Illustrative logic example:

~~~java
// Pseudocode: policyService and filterCompiler are application-defined.
RetrievalScope scope = policyService.resolveScope(authenticatedPrincipal);

FilterExpression mandatoryFilter =
    filterCompiler.compileMandatory(scope);

FilterExpression finalFilter =
    filterCompiler.combine(mandatoryFilter, requestedBusinessFilter);

SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(8)
    .filterExpression(finalFilter)
    .build();

List<Document> permittedDocuments =
    readerVectorStore.similaritySearch(request);

String context = contextBuilder.build(permittedDocuments);
~~~

API names and filter expression capabilities depend on your Spring AI version and vector store. If the backend lacks support for a required condition, the application must implement isolation or equivalent authorization checks before content reaches any component that could leak data.

Never fetch all results and post-filter if unauthorized chunks could already enter logs, rerankers, caches, traces, or prompts. In hybrid search, both vector search and keyword search must apply the exact same mandatory conditions. When merging results, verify that neither branch bypasses ACLs.

## 9. Protecting APIs and Boundaries Between Both Paths

Ingestion APIs and Q&A APIs should have distinct contracts, caller authorities, and authentication mechanisms. For example:

| API or Task | Allowed Caller Principal | Mandatory Checks |
|---|---|---|
| Submit document ingestion request | User or source system with knowledge-management rights | Content admin role, tenant, and permitted source |
| Worker executing ingestion | Ingestion service identity | Source read rights and target index/namespace write rights |
| Ask RAG question | Authenticated user | Principal, tenant, groups, and retrieval scope |
| Delete document from index | Maintenance worker or delegated administrator | Approval, document scope, audit, and confirmation |
| Create or delete collection | Index administrator | Special ops privileges, change control, and audit |

With Spring Security, restrict endpoints by authority:

~~~java
@RestController
@RequestMapping("/internal/knowledge")
class IngestionController {

    @PostMapping("/reindex")
    @PreAuthorize("hasAuthority('KNOWLEDGE_INGEST')")
    public ResponseEntity<Void> reindex(@RequestBody ReindexRequest request) {
        ingestionJobService.enqueue(request);
        return ResponseEntity.accepted().build();
    }
}
~~~

The Q&A endpoint requires only permission to use RAG functionality:

~~~java
@RestController
@RequestMapping("/api/knowledge")
class QuestionController {

    @PostMapping("/ask")
    @PreAuthorize("hasAuthority('KNOWLEDGE_QUERY')")
    public Answer ask(@RequestBody QuestionRequest request) {
        return answerService.answer(request.question());
    }
}
~~~

**@PreAuthorize** is an application-layer check; it does not substitute for vector database credentials and permissions. Enable method security and configure authentication properly. For internal APIs, authenticate service-to-service calls via workload identity, mTLS, or equivalent mechanisms rather than trusting a client-supplied header.

Never let a Q&A endpoint accept commands like **operation=delete** or **write=true** and forward them straight to the vector store. Index management operations require dedicated APIs and permissions, never passing through prompts or question text.

## 10. Index Updates, Deletions, and Administration

Separating write from read permissions does not mean the writer gets all administrative privileges. Separate the index lifecycle clearly:

- **Ingestion writer:** add or upsert chunks within its assigned scope.
- **Maintenance worker:** replace versions, delete old chunks, or purge expired data under verified jobs.
- **Index administrator:** create collections, alter dimensions, configure indexes, back up, restore, and change permissions.

When documents change, write new versions into staging or a new namespace, reconcile counts and verify retrieval, then switch active version state. Cleanup runs under the maintenance identity. This avoids granting broad delete permissions to every routine ingestion pass.

If the backend lacks staging or atomic index swaps, sequence updates to avoid exposing both versions simultaneously. Metadata **document_version** and **is_current** can assist filtering, provided state updates consistently and mandatory filters apply at retrieval time.

Revoking a document or access rights must cover indexes, caches, replicas, keyword indexes, and reference stores. Never treat vector deletion as complete if content copies still reside elsewhere.

## 11. Managing Secrets and Credentials

Role separation works only when credentials are also isolated and properly protected.

- Store writer and reader credentials in a secret manager or deployment secret system.
- Grant secrets strictly per workload; the Q&A API must never read writer secrets.
- Never place credentials in committed config files, Docker images, prompts, logs, or error responses.
- Scope identities by environment and application; avoid sharing one key across development, staging, and production.
- Rotate credentials periodically or whenever exposure is suspected.
- Revoke old credentials after confirming workloads have transitioned to new ones.
- Monitor credential usage by principal, collection, and operation type if supported by the provider.

During rotation, run new credentials alongside old ones briefly: grant permissions, update workload secrets, verify operations succeed, then revoke the old credential. Never log both credentials for debugging.

If the embedding provider and vector database are separate services, manage credentials separately for each. Writers may need document-embedding and upsert permissions; readers may need query-embedding and query permissions. Never use one administrative API key across all models and projects just for convenience.

## 12. Identity-Based Observability and Auditing

To investigate a write or retrieval event, logs should identify what operation ran, under which workload, on which data region, and with what outcome.

Useful audit details:

- Authenticated service identity or principal.
- Operation type: **EMBED_DOCUMENT**, **UPSERT**, **QUERY**, **READ**, **DELETE**, or **INDEX_ADMIN**.
- Collection, namespace, or tenant within permitted logging rules.
- Ingestion run ID, batch ID, document ID, or chunk ID.
- Record counts submitted, confirmed, failed, or returned.
- Error code, duration, and correlation ID.
- Policy version or retrieval filter applied when needed for auditing.

Never log secrets, auth tokens, full prompts, or sensitive document contents by default. Audit logs themselves require restricted read access and retention policies. For retrieval, log applied filters in sanitized structured form, result counts before/after filtering, and appropriate denial reasons.

Alert on anomalies such as a reader identity attempting writes, a writer touching an out-of-scope namespace, sudden query spikes, ingestion writing excessive records, or a credential used from an unexpected workload. If the backend provides database-level audit logs, correlate them with application correlation IDs.

## 13. Testing Permission Separation

Tests must prove both allowed operations succeed and disallowed operations are rejected. Verifying that the Q&A API answers questions does not prove the reader truly lacks write access.

Illustrative test matrix:

| Identity | Operation | Expected Result |
|---|---|---|
| Ingestion writer | Upsert into assigned collection | Allowed |
| Ingestion writer | Upsert into out-of-scope collection/tenant | Denied |
| Ingestion writer | Delete entire collection | Denied unless under maintenance privileges |
| Retrieval reader | Query permitted collection | Allowed |
| Retrieval reader | Read result content within scope | Allowed |
| Retrieval reader | Upsert or insert Document | Denied |
| Retrieval reader | Delete chunk or collection | Denied |
| Retrieval reader | Modify schema or index config | Denied |
| Finance user | Query documents shared with Finance in tenant | Allowed |
| Operations user | Query documents shared only with Finance | Must not return that content |
| Cross-tenant user | Attempt to alter tenant ID in request | Scope remains derived from verified principal |

Test at both application and backend layers:

1. Unit tests verifying the policy compiler always injects mandatory tenant and ACL constraints.
2. Integration tests invoking upsert/delete with the reader credential and confirming backend rejection.
3. Integration tests writing within scope with the writer credential and confirming out-of-scope writes fail.
4. API tests confirming users without authority cannot invoke ingestion or admin endpoints.
5. Retrieval tests confirming client-tampered tenant parameters do not widen scope.
6. Hybrid search tests confirming all branches enforce the same filters.
7. Cache tests confirming one user's results are never served to another user with different permissions.
8. Rotation tests confirming revoked credentials fail while workloads run smoothly on new credentials.

If test environments lack production-grade granular permissions, document the limitation explicitly and validate policies in an environment matching the production backend before release.

## 14. Common Design Mistakes

| Mistake | Risk | Fix |
|---|---|---|
| Sharing one full-privilege credential for ingestion and retrieval | Q&A API can alter or delete the index if exploited | Create separate writer and reader identities with least privilege |
| Splitting bean names while keeping the same secret | Zero backend permission boundary | Use separate credentials and test actual permissions |
| Reader has query permission without user-level filtering | Users see documents outside their ACL | Build mandatory filters from the verified principal |
| Trusting client-supplied tenant or group | Cross-tenant or cross-group exposure | Derive permissions from trusted tokens/identity service |
| Writer has full-database admin rights | Ingestion bugs can impact every collection | Scope to collection/namespace and separate admin identity |
| Worker shares secrets with end users | Secrets can leak via APIs or logs | Use workload identities and secret managers |
| Filtering after reranking or logging | Unauthorized content passes through intermediate stages | Enforce filters directly in the retrieval path |
| Failing to revoke old credentials | Exposed secrets remain valid | Maintain rotation and revocation procedures |
| Missing operation auditing | Hard to tell who wrote, read, or deleted data | Audit by principal, operation, and resource |

## 15. Pre-Deployment Checklist

Before shipping RAG to production, verify:

- Ingestion and retrieval use separate service identities.
- Writer can write only to its assigned collection or namespace.
- Reader holds only required query and read rights; zero upsert, update, delete, or admin permissions.
- Document embedding and query embedding permissions are separated per provider capabilities.
- Index administrators and maintenance workers use distinct identities for privileged tasks.
- Ingestion APIs and Q&A APIs enforce appropriate authentication, authorities, and network boundaries.
- Retrieval filters derive from verified principals and apply across every search branch.
- Writer secrets are inaccessible to retrieval workloads.
- Secrets are managed, rotated, and revoked under standard procedures.
- Logs and audits never leak credentials or sensitive content.
- Tests prove the reader cannot write/delete and the writer cannot exceed its assigned scope.
- Procedures for updates, revocations, data deletion, and index version cutovers are tested.

Separating index write permissions from retrieval permissions bounds each workload's capabilities and reduces impact when a component fails or is compromised. In Spring AI RAG, enforce this boundary across vector store credentials and policies, application endpoints and dependencies, and per-user ACLs during retrieval. When all three layers align, ingestion updates knowledge within its remit while retrieval gathers required evidence without holding rights to modify the data store.
