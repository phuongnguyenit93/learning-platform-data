# Preventing Leaks of Documents, Queries, and Metadata via Logs or Caches

In the **SPRING_AI_EMBEDDINGS_VECTOR_STORE** module, a Spring AI application generates embeddings, stores vectors, and performs semantic similarity search through **EmbeddingModel** and **VectorStore**. This process spans document processing, chunking, attaching metadata and filters, PGvector integration, retrieval quality evaluation, and search cost optimization. Those same components also create multiple copies of data during operation: queries written to logs, documents appearing in traces, metadata entering SQL statements, or search results stored in caches.

A RAG system can enforce permissions properly in `VectorStore` and still leak data through a side channel. For example, an operator with log-read access might view internal document content; a shared cache might return Tenant A's results to Tenant B; or an error trace might capture a raw question containing personal information. Therefore, data protection must cover both the primary data path and the copies created during logging, tracing, error handling, and query acceleration.

## 1. Identifying Data That Needs Protection

In an embedding and vector search system, sensitive data is not limited to raw source text. At a minimum, consider the following categories:

| Data category | Examples | Risk if exposed |
| --- | --- | --- |
| Document content | Contracts, customer records, internal technical docs, individual chunk text | Unauthorized users can read confidential information or personal data |
| Queries | User questions, search keywords, questions containing case IDs or identifiers | Can reveal needs, identities, incidents, or records a user is looking up |
| Metadata | Tenant ID, user ID, source path, filename, classification label, ACLs, record ID | Exposes organizational structure, access relationships, data sources, or identifiers |
| Embedding vectors | Document or query vectors | Not harmless data; can still carry semantic information and must be protected commensurately with source data |
| Credentials | API keys, access tokens, database connection credentials | Can enable direct access to the model provider, cache, or VectorStore |
| Operational data | Filter expressions, SQL statements, exceptions, request/response bodies | Can inadvertently re-embed sensitive content or metadata |

Classify data before deciding which fields may be logged or cached. A field containing no document body can still be sensitive: a filename can disclose an incident, a path can expose a customer name, and ACL metadata can reveal who is permitted to view a document.

The practical principle is **log no content by default and allow only an approved list of fields**. If a field lacks a clear operational purpose, do not put it in logs or caches.

## 2. Tracing Potential Data-Exposure Points

A retrieval flow typically starts from a question, generates an embedding, queries `VectorStore`, fetches matching `Document` instances, checks permissions, and passes required content to answer generation. Each step can produce another copy:

1. **Application and HTTP middleware:** access logs, request logging, body-logging filters, or parameter logs can record raw questions verbatim.
2. **EmbeddingModel and model providers:** instrumentation or HTTP client debug logs can capture outbound payloads and inbound responses.
3. **VectorStore and databases:** filter expressions, query parameters, SQL logs, or JDBC tracers can contain tenant IDs, document IDs, and query text.
4. **Document objects:** content, metadata, and identifier fields can be emitted when logging objects directly or calling `toString()`.
5. **Tracing and APM:** span attributes, baggage, exception details, and event records can be shipped to an observability platform with a different user base from the primary data system.
6. **Caches:** query caches, result caches, embedding caches, or HTTP caches can retain questions, vectors, metadata, and document content.
7. **Error handling and support:** stack traces, bug reports, memory dumps, or screenshots can preserve data that was in memory.

Do not inspect only log statements written by your development team. Review logging configurations across Spring Boot, HTTP clients, JDBC, observability libraries, APM agents, proxies, and centralized log services. A debug setting left enabled in production can expose payloads even when business code never logs them intentionally.

## 3. Designing Logs Around an Allowlist

Operational logs should answer questions such as: which request ran, which tenant executed it, how many results returned, how long processing took, and whether the operation succeeded or failed. That information is usually sufficient for diagnosing performance without storing questions or document content.

A safe retrieval log event may include:

- a random request ID or trace ID to correlate steps within a single request;
- a pseudonymized tenant tag if per-tenant analysis is needed;
- standardized operation name, status, and error code;
- result count, processing duration, and pipeline version;
- an opaque document reference ID only if genuinely required to investigate a specific document.

The following example logs only selected operational metadata:

~~~java
long startedAt = System.nanoTime();
String outcome = "SUCCESS";
int resultCount = 0;

try {
    List<Document> documents = vectorStore.similaritySearch(searchRequest);
    resultCount = documents.size();
    // Continue checking permissions and processing results in the business workflow.
} catch (RuntimeException ex) {
    outcome = "FAILED";
    throw ex;
} finally {
    long elapsedMs = (System.nanoTime() - startedAt) / 1_000_000;
    log.info(
        "vector_search requestId={} tenantTag={} resultCount={} elapsedMs={} outcome={}",
        requestId,
        tenantTag,
        resultCount,
        elapsedMs,
        outcome
    );
}
~~~

In this example, **tenantTag** must be generated using a separately managed keyed pseudonymization mechanism. Never include the question, `Document` content, metadata map, filter expression, or full `SearchRequest` in log statements. Also avoid logging `Document` objects directly, because their string conversion may include content and metadata.

### Pseudonymizing Identifiers

If metrics must be grouped by tenant or user, generate a surrogate tag using HMAC rather than logging the raw identifier. HMAC with a secret key helps resist reverse-lookup attacks against common values like email addresses or tenant codes. Keys must be stored in a secret manager, kept separate from logs, and scheduled for rotation.

~~~java
static String hmacTag(String value, SecretKey key)
        throws GeneralSecurityException {
    Mac mac = Mac.getInstance("HmacSHA256");
    mac.init(key);
    byte[] digest = mac.doFinal(value.getBytes(StandardCharsets.UTF_8));
    return HexFormat.of().formatHex(digest, 0, 12);
}
~~~

An HMAC tag remains linkable across events, so restrict who can read logs and limit log retention. Never use unkeyed hashes for small-domain values: anyone reading logs can build a lookup table to infer original values. Never place HMAC keys in logging configs or source code.

### Sanitizing Data Before Logging

Prefer allowlist-based log design at event creation time. Redaction serves as an extra defense layer for cases you do not fully control, such as exceptions from third-party libraries.

- Do not enable request/response body logging on document-query endpoints in production.
- Never log `Authorization` headers, cookies, API keys, tokens, or credentials.
- Never log raw exception messages when libraries may embed queries, URLs, parameters, or payloads into error text.
- Map exceptions to internal error codes and request IDs; store full stack traces in access-restricted systems only when genuinely necessary.
- If partial data must be retained for investigation, keep the minimum needed, mask data with tested rules, and enforce short retention periods.
- Inspect debug logs, trace attributes, baggage, and attachments in error reports.

Regex masking for emails or phone numbers cannot replace an allowlist. Confidential data can take the form of internal codes, project names, tokenized URLs, or free-form text that regex patterns fail to recognize.

## 4. Managing Metadata During Retrieval

Metadata serves two distinct purposes. Security and retrieval metadata is stored alongside documents to filter by tenant, classification, source, or access permissions. Observability metadata contains only approved fields for statistics and diagnostics. Never copy a `Document`'s entire metadata map into logs.

For example, `VectorStore` may need to retain tenant ID, document ID, classification, and ACL details to enforce filters. Those fields still require protection inside the database. When emitting logs, the application exports only a subset such as general document type, pipeline version, and chunk count; tenant ID can be replaced by an HMAC tag. Hiding metadata in logs does not mean removing access-control metadata from storage.

One approach is creating a separate projection for telemetry:

~~~java
private static final Set<String> LOGGABLE_METADATA =
        Set.of("document_type", "language", "pipeline_version");

static Map<String, Object> metadataForTelemetry(
        Map<String, Object> metadata) {
    Map<String, Object> safe = new LinkedHashMap<>();
    for (String key : LOGGABLE_METADATA) {
        Object value = metadata.get(key);
        if (value instanceof String || value instanceof Number
                || value instanceof Boolean) {
            safe.put(key, value);
        }
    }
    return Map.copyOf(safe);
}
~~~

The list above is illustrative only; each system must approve fields based on actual data classification. Even `document_type` or `language` can be sensitive in certain business domains. Never allow clients to supply field names for the application to log arbitrarily.

For `VectorStore` filters, tenant and access permissions must be derived from the authenticated principal on the server side. Never trust a tenant ID or ACL filter submitted by a client. Never log raw filter expressions if they contain identifiers, and avoid enabling SQL parameter logging in production when parameters can carry sensitive queries or identifiers.

## 5. Protecting Caches Against Cross-Tenant Access

Caching speeds up repeated queries, but can break security boundaries if cache keys omit partitioning context. For example, if a cache keys solely on the question text, two tenants asking “what is the refund policy?” could receive the same result even though each tenant owns different documents.

Cache keys for retrieval results must reflect every factor that alters the result set or viewing permissions:

- tenant or data namespace;
- user or permission scope if results are filtered per user;
- query and filters normalized under a deterministic rule;
- searched collection or index;
- `topK`, similarity threshold, and parameters affecting results;
- embedding/model or pipeline version when changes alter results;
- policy version or ACL revision so stale caches do not outlive permission changes.

Do not place raw queries into key names if keys are observable in Redis, dashboards, or cache logs. You can derive keys with HMAC over a canonical representation of the components:

~~~java
String material = canonicalize(
    tenantId,
    principalScope,
    collection,
    query,
    filterFingerprint,
    topK,
    similarityThreshold,
    modelVersion,
    aclRevision
);

String cacheKey = hmacTag(material, cacheKeySecret);
~~~

The **canonicalize** function must use an unambiguous format: identical inputs yield identical representations, fields are unambiguously delimited or encoded, and filter ordering is handled consistently. The snippet above illustrates which components belong in the key; in a real application, data types and serialization rules must be strictly defined. Use a dedicated HMAC key for caching rather than reusing the log pseudonymization key.

### Verifying Permissions on Cache Hits Too

Tenant- or user-scoped cache keys are an important isolation layer, yet should not be the sole authorization mechanism. Permissions can be revoked while a cache entry remains valid. Therefore:

1. Authenticate the principal and resolve the tenant on the server before looking up the cache.
2. Construct the key from the current permission scope, filters, ACL revision, and search parameters.
3. On a cache hit, re-check document permissions before returning content to the caller.
4. When permissions change, increment the ACL revision or evict affected entries.
5. If caching document content, enforce short TTLs and appropriate encryption; consider caching only result IDs and reloading content through a permission-checked retrieval path.

Never wrap a method with a caching annotation when authentication or ACL checks happen inside that method's body, because a cache hit returns results without running the method body. Place authentication and scope checks in an outer layer before cache access, and still verify document permissions before returning data.

### TTL, Invalidation, and Cache Contents

TTL must reflect data sensitivity, document change frequency, and permission revocation requirements. Long TTLs extend the window during which stale results persist after a document is edited or permissions are revoked. Trigger invalidation whenever:

- a document or chunk is updated, deleted, or re-ingested;
- classification, tenant, or ACL metadata changes;
- a user is removed from a group or role;
- the collection, embedding model, filter policy, or pipeline version changes.

For Redis or distributed caches, enable TLS, authentication, per-application ACLs, network restrictions, key partitioning, and encryption at rest per system requirements. Avoid sharing one broad-privilege credential across multiple services when separate credentials can be provisioned. Never write cached values into error logs.

For HTTP responses containing privately retrieved content, set appropriate caching headers—typically **Cache-Control: no-store**—so browsers or intermediate proxies do not store unintended copies. If an endpoint is permitted to cache responses, prove that caching isolates users and tenants properly.

## 6. Protecting Data End-to-End Across the Spring AI Pipeline

Logging and caching controls must be placed at the right points across the Spring AI flow:

**During ingestion:** store in metadata only fields required for search, partitioning, and access control. Verify document source, tenant, and classification labels before writing to `VectorStore`. Never log full `Document` objects or chunk contents during ingestion.

**During embedding generation:** treat text sent to `EmbeddingModel` as sensitive data. Inspect HTTP client, instrumentation, and model provider logs; explicitly define what data leaves the system, its processing purpose, and its retention policy.

**During search:** construct `SearchRequest` from validated queries and server-built filters. Use tenant context from the authenticated principal. Never treat client-supplied filters as proof of authorization.

**Upon receiving results:** verify permissions on every document before placing content into responses or prompts. Pass only necessary metadata downstream. Log counts and processing duration—never the `Document` list.

**During answer generation:** retrieved content may be sent to a chat model and appear in model client traces. Apply the same protection policy to prompts, responses, and telemetry; restrict access to conversation history and observability data.

For PGvector, protect vector tables, metadata, backups, recovery replicas, and database accounts alike. Application-layer tenant filters must be verified alongside appropriate database access controls. Do not enable query parameter logging or proxy JDBC logging by default if parameters can contain queries or sensitive identifiers.

## 7. Testing to Detect Leaks

Security testing must verify observable behavior in logs and caches, not just that the application returns correct functional results.

| Test | How to execute | Expected result |
| --- | --- | --- |
| Content leakage via logs | Ingest a test document containing a recognizable secret string, run a query, then search for that string in app logs, traces, and JDBC logs | None of the secret content appears in any inspected log channel |
| Query leakage | Submit a question containing a synthetic email or case ID, then inspect logs, exceptions, and telemetry | No raw query or sensitive identifier appears |
| Metadata exposure | Create a document with sensitive metadata such as source paths and ACLs, then inspect log events | Only approved allowlisted fields appear |
| Cross-tenant cache | Two tenants send the same query with different documents and permissions; run sequentially to trigger a cache hit | Each tenant receives only results it is permitted to view |
| Permission revocation | Populate a cache entry, revoke read access to the document, then re-send the same query | Result is blocked or cache is invalidated before returning content |
| Stale cache after update | Modify or delete a chunk, then re-run the query | No stale content returned beyond the defined consistency policy |
| Leakage on failure | Trigger an error in `VectorStore` or the model client using test data | Logs contain request ID and error code; no payload or credentials |

You can use a synthetic canary string—such as **CANARY-PRIVATE-DOC-7F31**—inside test document content and test queries. After running tests, search for the canary across all configured sinks: log files, centralized logs, traces, APM, caches, and error records. Canaries must be synthetic data, never real information.

For caches, test both cache misses and cache hits. A test running each tenant in isolation can miss bugs by failing to trigger a collision where two tenants share a key. Also change ACLs between calls to verify the cache does not preserve stale permissions.

## 8. Responding When Data Exposure Is Detected

When sensitive queries, documents, or metadata are found in logs or caches:

1. Identify the data category, time window, systems receiving copies, and accounts with access.
2. Disable or lower the log level causing exposure; turn off payload-capturing instrumentation if active.
3. Revoke or rotate credentials if logs contain tokens, API keys, or authentication material.
4. Purge or isolate affected caches, revoke access to log records, and handle copies under organizational retention procedures.
5. Check backups, exports, traces, alerts, and centralized logging systems because data may have been replicated.
6. Assess the scope of affected users or tenants, preserve required evidence, and execute your organization's incident response procedure.
7. Fix the root cause, add regression tests, and re-verify all sinks before restoring normal operational configuration.

Do not delete logs arbitrarily if they are subject to retention mandates or evidence preservation. Isolation, access restriction, and copy remediation must follow incident governance procedures and applicable legal requirements.

## 9. Implementation Checklist

- [ ] Classified document content, queries, metadata, embeddings, identifiers, and credentials.
- [ ] Logs use an allowlist; never log `Document`, `SearchRequest`, filter expressions, or request/response bodies directly.
- [ ] Exceptions, traces, APM, and JDBC logs do not leak payloads or sensitive parameters.
- [ ] Identifiers needed for analytics are pseudonymized using HMAC with separately managed keys.
- [ ] Authorization metadata is protected in `VectorStore`; telemetry receives only an approved projection.
- [ ] Tenant and ACL filters are constructed from the authenticated principal on the server side.
- [ ] Cache keys include tenant, permission scope, filters, and result-affecting parameters.
- [ ] Cache hits still undergo permission checks; ACL revisions, TTLs, and invalidation are explicitly designed.
- [ ] Distributed caches are protected with TLS, authentication, ACLs, network limits, and retention policies.
- [ ] Canary tests run across logs, traces, APM, JDBC logs, and caches; cross-tenant access and permission revocation are tested.

## Conclusion

Protecting logs and caches is part of data security in embedding and vector search systems. Logs should provide sufficient operational visibility without storing query text or document content. Metadata must be separated by purpose, and caches must reflect the active tenant and access permissions. When these rules are enforced consistently across ingestion, embedding, retrieval, and answer generation, a Spring AI system can deliver semantic search while keeping operational data copies under control.
