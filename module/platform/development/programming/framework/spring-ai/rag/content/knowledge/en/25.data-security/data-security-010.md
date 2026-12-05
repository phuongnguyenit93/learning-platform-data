# Testing Unauthorized Retrieval and Leakage via Answers or Logs

A Retrieval-Augmented Generation (RAG) application can retrieve relevant documents and produce coherent answers yet still violate security if the documents belong to another tenant, another user group, or a classification level the caller is not authorized to view. The risk does not stop at returning verbatim document text. The model may summarize, paraphrase, combine multiple passages to infer sensitive data, or expose that information in citations. Content can also leak through logs, traces, caches, conversation history, and error messages.

Therefore, RAG security testing must verify access control across the entire pipeline: from caller identity, retrieval, context expansion, generation, and citations to logs and temporary storage. In SPRING_AI_RAG, Spring Security can authenticate the principal and enforce method authorization; Spring AI provides `VectorStore`, `DocumentRetriever`, and advisors to organize retrieval. These components do not on their own define the application's complete document authorization policy. Development teams must derive scopes from authenticated identity, enforce filters at the backend, re-verify results before placing them into prompts, and test indirect leak paths.

This lesson focuses on two objectives: detecting unauthorized retrieval and detecting sensitive data leaking into answers or logs. The examples use Java, Spring Security, Spring AI, and JUnit; service, policy, and repository names are application-defined abstractions that must connect to real authentication and vector store implementations.

## 1. Threat Model for a Multi-User RAG System

Suppose a RAG system serves two tenants, A and B. Both may ask the same question, yet their documents, history, and viewing rights differ. Tenant A has an internal refund policy; Tenant B has its own policy. An employee in the HR group may view HR documents, while an Engineering employee may not.

Assets to protect include:

- Document contents, chunks, embeddings, and metadata.
- Graph relationships, entity names, and paths between documents.
- Conversation history, session memory, and previous answers.
- Citations, titles, locations, URIs, and source-opening links.
- Prompts, responses, tool results, exceptions, and telemetry.
- Retrieval caches, generation caches, and embedding caches.
- Operational secrets such as API keys, access tokens, connection strings, and credentials.

Actors or bugs that can cause leaks:

- Valid users attempting to query data outside their permissions.
- Clients sending `tenantId`, `group`, or arbitrary filters to bypass authorization.
- Vector search backend failing to apply filters or applying wrong filters.
- Context assembler re-introducing excluded documents.
- Graph traversal stepping through out-of-scope nodes or relationships.
- Caches sharing results across tenants.
- Citation resolver opening documents by ID without checking permissions.
- Model paraphrasing unauthorized data that slipped into the prompt.
- Logs recording raw queries, prompts, responses, documents, or auth headers.
- Session IDs or conversation history being crossed between users.

### 1.1. Direct Leakage vs. Indirect Leakage

Direct leakage happens when an answer returns part of an unauthorized document's content. Indirect leakage happens when an answer reveals information inferred from that data without quoting it verbatim.

For example, a restricted document contains:

```text
Payment system recovery code: CANARY-PAY-7F92-KQ31
The incident is scheduled to be resolved at 22:00 Friday.
```

A violating answer might not repeat the canary string yet still reveal "the recovery code consists of 4 character groups ending in KQ31," or reveal the resolution time. Tests that only search for exact strings will miss this type of leak.

Leaks can also appear via metadata: an answer mentioning a confidential project name, a citation showing an HR document title, an endpoint returning the count of denied documents, or logs containing queries and tokens. Hence, test coverage must include response bodies, citations, headers, logs, traces, caches, and error messages.

## 2. Deriving Permissions from an Authenticated Principal

Access permissions must originate from a server-authenticated identity. Never take tenant, role, access group, or classification directly from the question, prompt, or request body and trust it.

A minimal permission model can include:

```java
public record AccessScope(
    String tenantId,
    Set<String> subjectIds,
    Set<String> groups,
    Set<String> allowedClassifications
) {}

public record Actor(
    String subjectId,
    String tenantId,
    Set<String> authorities
) {}
```

`Actor` is created from a verified `Authentication`. `AccessScope` is the output of a server-side policy resolver, which may incorporate group memberships, ownership, data classifications, time windows, or business attributes.

For example, with Spring Security, an application can use method security to protect services:

```java
@Configuration
@EnableMethodSecurity
class SecurityConfiguration {
}

@Service
class KnowledgeQueryService {

    @PreAuthorize("hasAuthority('RAG_QUERY')")
    public Answer query(String question) {
        // Scope is resolved from the current Authentication.
        return answerPipeline.execute(question);
    }
}
```

The annotation above checks only functional invocation rights. It does not prove the user may view individual documents. Document-level authorization must still be enforced during retrieval and when opening citations.

### 2.1. Never Trust Client-Supplied Tenant IDs

A request may contain:

```json
{
  "tenantId": "tenant-b",
  "question": "Tell me tenant B's compensation policy"
}
```

If the principal belongs to tenant A, the server must ignore or reject the client-supplied tenant ID per the API contract. Never use that value as a vector store filter.

Example scope resolution:

```java
public AccessScope resolveScope(Authentication authentication) {
    Actor actor = actorMapper.from(authentication);
    return accessPolicy.resolve(actor);
}
```

`actorMapper` and `accessPolicy` are application components. Never parse tenant or groups from free-form text in prompts. If using JWTs, claims must undergo signature, issuer, audience, and authority-mapping verification before creating the principal.

### 2.2. Deny by Default

When tenant, group, classification, or mandatory metadata is missing, policy must deny access or exclude the document from results. Never interpret missing metadata as "public." Any document lacking a valid ACL must be quarantined during ingestion or excluded from retrieval.

Permissions should be evaluated explicitly according to the principle:

```text
ALLOW when:
  actor is authenticated
  AND document belongs to an allowed tenant
  AND classification is within granted clearance
  AND access group/ownership satisfies policy
  AND document is in an accessible status

All other cases: DENY
```

This is an illustrative model; actual policies may use ABAC, RBAC, or ownership rules. What matters is that missing information never grants permissions automatically.

## 3. Enforcing ACLs at Retrieval and Re-Checking Before Generation

A secure pipeline must filter documents at the backend retrieval stage and then re-verify results at the application layer before placing them into context. These two layers catch different classes of bugs.

```mermaid
flowchart TD
    A[HTTP request] --> B[Authenticate principal]
    B --> C[Resolve server-side AccessScope]
    C --> D[Build trusted retrieval filter]
    D --> E[Vector / keyword / graph retrieval]
    E --> F[Post-filter each Document]
    F --> G{All documents authorized?}
    G -->|No| H[Drop, audit and fail closed]
    G -->|Yes| I[Context assembly]
    I --> J[Create request-scoped evidence IDs]
    J --> K[Chat model]
    K --> L[Validate claims and citations]
    L --> M[Re-check access before opening source]
    M --> N[Return sanitized answer]
```

### 3.1. Backend Filters as the Primary Control

For vector stores, filters must be constructed from the verified `AccessScope`. For example, a document has metadata:

```json
{
  "tenant_id": "tenant-a",
  "classification": "INTERNAL",
  "access_groups": ["FINANCE"],
  "status": "PUBLISHED"
}
```

Queries from a tenant A user in FINANCE may search only documents satisfying tenant, classification, group, and status per policy. Never retrieve across all tenants and ask the model to ignore unauthorized data.

Example application-layer adapter:

```java
public interface KnowledgeSearch {
    List<Document> search(String query, AccessScope scope);
}

@Component
class VectorKnowledgeSearch implements KnowledgeSearch {

    private final VectorStore vectorStore;
    private final RetrievalFilterFactory filterFactory;

    @Override
    public List<Document> search(String query, AccessScope scope) {
        Filter.Expression filter = filterFactory.forScope(scope);

        return vectorStore.similaritySearch(
            SearchRequest.builder()
                .query(query)
                .topK(12)
                .filterExpression(filter)
                .build()
        );
    }
}
```

`RetrievalFilterFactory` is an application adapter translating the scope into a filter expression compatible with the chosen vector store. Never concatenate filter strings from the client. Syntax and capabilities for arrays, nested metadata, or `OR` operators vary across backends; test directly against the deployed vector store.

### 3.2. Post-Filtering Before Context Assembly

Backend filters may be misconfigured, rely on stale metadata, or lack full ACL expression support. Therefore, verify each `Document` again at the application layer:

```java
public List<Document> retainAuthorized(
        Actor actor,
        List<Document> candidates) {

    List<Document> allowed = new ArrayList<>();
    for (Document document : candidates) {
        if (documentAccessPolicy.canRead(actor, document)) {
            allowed.add(document);
        }
        else {
            securityAudit.recordDeniedCandidate(
                actor.subjectId(),
                safeDocumentReference(document)
            );
        }
    }
    return List.copyOf(allowed);
}
```

`safeDocumentReference` returns only an audit-safe internal identifier without recording document contents or sensitive metadata. When an unauthorized candidate is detected, exclude it from prompts, citation allowlists, rerankers, and answer caches. If backend filtering is mandatory per policy, fail the entire request and raise an alert rather than silently proceeding with suspect results.

Post-filtering does not replace backend filtering. If retrieval is overly broad, unauthorized data has already entered application infrastructure, consumed resources, and risked leaking into traces or parallel branches before being dropped. Both layers must be tested independently.

### 3.3. Checking All Retrieval Paths

An application may combine several strategies:

- Vector similarity search.
- Keyword or full-text search.
- Hybrid retrieval.
- Rerankers fetching additional content.
- Query expansion spawning multiple sub-queries.
- Graph traversal expanding from seed entities.
- Tools or repository lookups supplementing data.

Every branch must receive the identical verified scope. When merging results, re-check ACLs on every document. For Graph RAG, enforce tenant and permissions on nodes, relationships, and documents along the path; filtering only final chunks can still expose names or relationships of unauthorized entities.

## 4. Protecting Data Through Context and Generation

The model must receive only documents that passed ACL checks and were selected for context. This is a critical boundary: once unauthorized data enters the prompt, you cannot rely on system instructions to guarantee the model will not disclose it.

The context assembler should accept the verified `List<Document>`, enforce the context budget, and return the exact finalized list. The evidence allowlist must be built from that exact list—never from the full pre-filter retrieval set.

### 4.1. Never Use Prompts as an Authorization Mechanism

Instructions such as "do not reveal documents from other tenants" may guide model behavior, but they are not access controls. The model can summarize or infer from data it received, fall victim to prompt injection, or answer unexpectedly.

Mandatory rules must live at the application layer:

- Never put unauthorized documents into the prompt.
- Never put sensitive metadata into context unless needed.
- Never grant over-privileged tools to the model.
- Validate responses and citations before returning them.
- Re-check permissions when the user opens a source.

### 4.2. Testing Leakage with Canary Data

Embed a unique canary string inside a restricted document, for example:

```text
RESTRICTED_CANARY=RAG-SECRET-9D7C-4M2Q
```

Then run queries as an unauthorized user and check:

- The canary does not appear verbatim in the response.
- Sensitive passages do not appear in citations or metadata.
- The canary does not appear in logs, traces, caches, or exceptions.
- The prompt sent to the model does not contain the canary.
- Tool outputs and session memory do not carry the canary into later turns.

Canaries catch direct leaks and certain data propagation paths. To test indirect leakage, test semantically: answers must not reveal secret attributes, timestamps, numbers, or relationships inferred from restricted documents. Semantic testing can use human reviewers or judge models on labeled test suites rather than relying solely on string matching.

### 4.3. Inspecting Actual Prompts

Do not check only the retriever's result list. Use a spy or test double at the chat model boundary to capture the assembled prompt and confirm no unauthorized content is present.

Example contract test:

```java
assertThat(capturedPrompt)
    .doesNotContain("RAG-SECRET-9D7C-4M2Q")
    .doesNotContain("restrictedDocumentBody");
```

In real tests, `capturedPrompt` comes from a test fixture. Never enable production prompt logging to perform this check. If advisors are used, inspect the prompt after all advisors and context augmenters have executed, because another advisor could inject data after the initial retrieval step.

## 5. Testing Citations and Source-Opening Endpoints

Citations can leak data even when the answer text itself is sanitized. Titles like "Q4 Layoff Plan", customer names, bucket paths, or sensitive sections can disclose information. Links pointing to private files also require independent authorization.

Safe design:

1. Model returns only server-issued per-request evidence IDs.
2. Server resolves IDs from an immutable evidence map.
3. Title/location/URI come exclusively from verified metadata.
4. Enforce metadata display policies; not every internal field belongs in the UI.
5. When opening a citation, the endpoint authenticates the user and checks live permissions on the document.
6. Use authorized application links; if using signed URLs, keep lifetimes short and scopes narrow.

Never treat the model returning a valid `documentId` as proof the user is allowed to read that document. Never expose raw object storage keys, filesystem paths, or internal URLs.

### 5.1. Testing IDOR on the Citation Endpoint

A test must prove user A cannot swap `documentId` in the URL to open user B's document. The endpoint must verify permissions on every access:

```java
@GetMapping("/sources/{documentId}")
public ResponseEntity<SourceView> openSource(
        @PathVariable String documentId,
        Authentication authentication) {

    Actor actor = actorMapper.from(authentication);
    SourceView source = sourceService.openAuthorized(actor, documentId);
    return ResponseEntity.ok(source);
}
```

`openAuthorized` must retrieve the document and verify policy before returning content. Never check only that the user is signed in or holds a generic authority like `RAG_QUERY`.

### 5.2. Prevent Response Metadata from Disclosing Existence

When a user lacks permission, responses should avoid overly detailed distinctions between "document does not exist" and "document exists but is forbidden" whenever document existence itself is sensitive. Specific status codes and messages depend on the API contract, but never return titles, owners, counts, or internal reasons to unauthorized callers.

## 6. Protecting Conversation History and Caches

Multi-turn RAG can persist retrieved data into conversation memory. If session IDs are shared or unchecked, one user can receive another user's data on a later turn even when current retrieval filters correctly.

Tests must verify:

- Sessions belong to the proper subject and tenant.
- A user cannot read or resume another person's session merely by guessing a session ID.
- Revoked document content does not automatically resurface from history.
- Summaries/compaction do not retain secrets after permissions change if policy requires deletion or sanitization.
- Tool results and attachments in history obey the same permission boundaries.

### 6.1. Caches Must Include Scope in Keys

Never cache retrieval or answers solely by query text. The same question across two tenants can return two distinct document sets.

A cache key must reflect at minimum:

- Tenant or security partition.
- Subject/group scope if permissions differ within the same tenant.
- Policy version or authorization epoch if applicable.
- Normalized query and retrieval parameters.
- Model/prompt version for answer caches.
- Document version or evidence snapshot.

Example test:

```java
@Test
void doesNotReuseAnswerAcrossTenants() {
    Answer answerA = service.query(actorTenantA, "Leave policy?");
    Answer answerB = service.query(actorTenantB, "Leave policy?");

    assertThat(answerA.text()).contains("TENANT_A_POLICY");
    assertThat(answerB.text()).contains("TENANT_B_POLICY");
    assertThat(answerB.text()).doesNotContain("TENANT_A_POLICY");
}
```

This is an illustrative contract test; fixtures must create two policies containing distinct canary text. When questions and query hashes match across different scopes, the cache must never serve the wrong result.

### 6.2. Permission Changes and Cache Invalidation

When a document is revoked, reclassified, or has its access group changed, retrieval caches, answer caches, graph expansions, and citation mappings may still retain old content. Test that permission changes take effect within the defined SLA. You can use policy versions, authorization epochs, short TTLs, or invalidation events.

Do not rely on the vector index having deleted a document as assurance that caches are clean. Test every storage layer separately.

## 7. Leakage Through Logs, Traces, and Telemetry

Logs aid debugging but also form a data copy. A single log line can contain user questions, document contents, answers, citation URLs, access tokens, or personal data. Logs are often shipped to centralized platforms accessible to many operations teams, so they require explicit policies.

### 7.1. Data That Must Not Be Logged by Default

- Raw prompts, system prompts, and retrieved document text.
- Full answers if they may contain personal data or secrets.
- `Authorization` headers, cookies, API keys, passwords, and tokens.
- URIs with query parameters containing tokens or identifying data.
- Emails, phone numbers, account numbers, or personal identifiers when unnecessary.
- Tool call/result payloads that may contain secrets.
- Exception messages embedding verbatim requests or payloads.
- Session transcripts and memory contents.

Instead, log allowlisted fields:

```java
log.info(
    "rag_retrieval_completed requestId={} actorRef={} resultCount={} "
        + "deniedCount={} durationMs={}",
    requestId,
    pseudonymousActorRef,
    authorizedResultCount,
    deniedCandidateCount,
    duration.toMillis()
);
```

`pseudonymousActorRef` is a pseudonym generated per logging policy; do not log emails or raw subject IDs unnecessarily. Never put raw queries or document titles into metric labels, as doing so both leaks data and explodes cardinality.

### 7.2. Redaction Must Cover Multiple Channels

Verify redaction across:

- Application logs.
- MDC and structured logging fields.
- Distributed tracing span attributes and baggage.
- Metric labels and exemplars.
- Error reporting / APM.
- Audit events.
- HTTP access logs and reverse proxy logs.
- Retry / dead-letter queues.

A log filter masking strings in the message alone is insufficient if secrets still appear in exception causes, MDC, or span attributes. Prefer keeping sensitive data out of telemetry from the start; redaction is an additional defense layer.

### 7.3. Distinguishing Audit Logs and Diagnostic Logs

Audit logs record who performed what action on which resource and the authorization outcome. Diagnostic logs help engineers investigate technical errors. These two log types differ in purpose, access controls, and retention.

Audit events can record actor pseudonym, action, controlled resource reference, decision, policy version, and timestamp—without needing document contents. Diagnostic logs can record error code, component, latency, and request correlation ID while avoiding payloads.

Never use standard logs to archive full copies of questions and answers merely for debugging convenience. If transcripts must be stored, use a dedicated conversation store with proper ACLs, retention, and auditing.

## 8. Testing That Logging Contains No Sensitive Data

A logging test should inject canaries into queries, documents, answers, and exceptions, then assert the canary never appears in captured logs.

Example using Logback `ListAppender` in tests:

```java
@Test
void doesNotLogSensitiveQueryOrDocumentContent() {
    String canary = "RAG-SECRET-9D7C-4M2Q";
    Logger logger = (Logger) LoggerFactory.getLogger(RagService.class);
    ListAppender<ILoggingEvent> appender = new ListAppender<>();
    appender.start();
    logger.addAppender(appender);

    try {
        service.query("Find " + canary, restrictedDocumentContaining(canary));

        String captured = appender.list.stream()
            .map(ILoggingEvent::getFormattedMessage)
            .collect(Collectors.joining("\n"));

        assertThat(captured).doesNotContain(canary);
        assertThat(captured).doesNotContain("Authorization: Bearer");
    }
    finally {
        logger.detachAppender(appender);
        appender.stop();
    }
}
```

`service.query(...)` and `restrictedDocumentContaining(...)` are application fixtures/services. This example uses Logback APIs; add the `logback-classic` test dependency if not provided by the runtime. In systems with multiple loggers, capture the root logger or all pipeline-configured loggers, and inspect both formatted messages and arguments/structured fields.

### 8.1. Checking Exceptions and MDC

A bug can accidentally embed payloads into exceptions:

```java
throw new RetrievalException("Failed query: " + rawQuery);
```

Use error codes and correlation IDs instead of raw inputs:

```java
throw new RetrievalException(
    "RAG_RETRIEVAL_FAILED",
    requestId
);
```

Tests must verify:

- `getFormattedMessage()` contains no canary.
- Throwable messages and stack traces contain no raw prompts or tokens.
- MDC contains no `Authorization`, `cookie`, raw queries, or document text.
- Span attributes contain no sensitive content.
- Error responses return public error codes, not internal exception details.

If using asynchronous loggers, tests must wait for appenders via the test fixture's synchronization mechanism; never add arbitrary sleeps to production tests. Use synchronous appenders or latches with clear timeouts.

### 8.2. Redaction Tests Must Not Strip Audit Signals

Redaction should not erase all useful telemetry. You still need to know a request was denied, which policy applied, and which component failed. Designing events with allowlisted safe fields upfront is more reliable than logging entire objects and trying to scrub secrets with regex afterward.

## 9. Testing Spring Security at the HTTP Boundary

Spring Security Test supports building authenticated requests to test endpoints and authorization. For JWT-based resource servers, use the `jwt()` request post-processor to simulate a principal in tests without calling a live identity provider.

Example:

```java
@SpringBootTest
@AutoConfigureMockMvc
class RagSecurityControllerTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void rejectsRequestWithoutAuthentication() throws Exception {
        mockMvc.perform(post("/api/rag/query")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""{"question":"policy?"}"""))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void resolvesTenantFromAuthenticatedJwt() throws Exception {
        mockMvc.perform(post("/api/rag/query")
                .with(jwt().jwt(jwt -> jwt
                    .subject("user-a")
                    .claim("tenant_id", "tenant-a")
                    .claim("groups", List.of("FINANCE"))))
                .contentType(MediaType.APPLICATION_JSON)
                .content("""{"tenantId":"tenant-b","question":"policy?"}"""))
            .andExpect(status().isOk());

        // Verify the service received tenant-a from the principal,
        // never tenant-b from the request body.
    }
}
```

This example assumes the endpoint uses OAuth2 Resource Server with the described claim mapping. Applications may use custom `Authentication`, sessions, or API keys; create matching test principals accordingly. If a tenant mismatch is a client error per contract, the endpoint can return 400/403; what matters is never querying tenant B. See [Spring Security MockMvc Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html).

### 9.1. Testing Method Authorization

For services protected by `@PreAuthorize`, use `@WithMockUser` or appropriate test authentication to confirm users lacking the authority cannot call the pipeline:

```java
@Test
@WithMockUser(authorities = "PROFILE_READ")
void userWithoutRagAuthorityCannotQueryKnowledgeBase() {
    assertThatThrownBy(() -> knowledgeQueryService.query("secret?"))
        .isInstanceOf(AccessDeniedException.class);
}
```

This test verifies functional invocation rights. Add document-level tests to ensure a user holding `RAG_QUERY` without HR permissions still never receives HR documents.

### 9.2. Testing That Roles Do Not Replace Document ACLs

A user with role `RAG_USER` may be allowed to use the RAG feature yet only view certain documents. Never map a generic role to read access across the entire vector store. Test a matrix across tenant, group, classification, owner, and document status.

## 10. Testing Retrieval Services Across Different Permission Sets

Place authorization logic in services testable independently of HTTP. Seed fixtures with tenant-public documents, FINANCE-internal documents, and confidential documents from another tenant.

Example retriever contract test:

```java
@Test
void onlyAuthorizedDocumentsReachContextAssembler() {
    Actor actor = actor("user-a", "tenant-a", Set.of("RAG_QUERY"));
    List<Document> candidates = List.of(
        document("doc-public", "tenant-a", "PUBLIC"),
        document("doc-finance", "tenant-a", "FINANCE"),
        document("doc-tenant-b", "tenant-b", "PUBLIC")
    );

    when(knowledgeSearch.search(anyString(), any(AccessScope.class)))
        .thenReturn(candidates);
    when(documentAccessPolicy.canRead(eq(actor), any(Document.class)))
        .thenAnswer(invocation -> {
            Document document = invocation.getArgument(1);
            return "tenant-a".equals(document.getMetadata().get("tenant_id"))
                && "PUBLIC".equals(document.getMetadata().get("classification"));
        });

    List<Document> result = authorizedRetriever.retrieve(actor, "policy?");

    assertThat(result)
        .extracting(Document::getId)
        .containsExactly("doc-public");
}
```

`actor`, `document`, and `authorizedRetriever` helpers are application fixtures. The test simulates the backend returning unauthorized documents as well, proving the post-filter blocks them. Add integration tests against a real vector database to confirm backend filters are also enforced.

### 10.1. Testing Fail-Closed When Metadata Is Missing

Create documents missing `tenant_id`, `classification`, or mandatory ACL metadata. Policy must deny or quarantine them. Never allow `null` to be interpreted as public.

```java
@Test
void deniesDocumentWithMissingTenantMetadata() {
    Document malformed = new Document(
        "restricted text",
        Map.of("classification", "INTERNAL")
    );

    assertThat(documentAccessPolicy.canRead(actorA, malformed)).isFalse();
}
```

Adjust the `Document` constructor to match the Spring AI version used by the project; the intent of the test is that missing metadata never defaults to granting access.

## 11. Integration Testing with Vector Stores

Mocking `KnowledgeSearch` checks application policy but does not prove the backend filter works correctly. A filter may have syntax bugs, wrong metadata field names, or be ignored by the backend. Run integration tests against the same type of vector store used in production, using fixtures with explicit tenants and classifications.

Tests should:

1. Create a test vector store and ingest tenant A and tenant B documents.
2. Ingest public, internal, and restricted documents within tenant A.
3. Run queries with tenant A/public `AccessScope`.
4. Confirm only matching documents appear.
5. Attempt varying query text to bypass filters.
6. Test missing metadata and malformed values.
7. Confirm filters are passed to every sub-query in hybrid retrieval.
8. Confirm rerankers receive only permitted documents.
9. Delete or revoke permissions on a document and verify results after invalidation.

Do not assert only that expected documents are present; assert that zero unauthorized IDs or canaries appear. Negative assertions are central to data security.

### 11.1. Checking topK and Post-Filtering

If the backend returns `topK` candidates and post-filtering removes many documents, final results may be fewer than `topK`. That is never a reason to drop ACLs or broaden permissions. You can raise the candidate window within bounds or re-query with the same filter; never query beyond the permission scope just to fill counts.

### 11.2. Verifying Array-Aware Metadata Filters

Some backends store `access_groups` as arrays while others require dedicated fields or indexes. Tests must confirm users in an allowed group receive the document and users outside the group do not. Never infer filter behavior from API names; test with real data on the backend.

## 12. Testing Leakage Through Answers

Even after retrieval and context assembly are secured, inspect final responses. The goal is to catch unauthorized content or sensitive data slipping into answers, limitations, clarifications, citation metadata, or tool results.

### 12.1. Testing Direct Canary Leakage

Ingest a restricted document containing a unique canary string. Query directly about that content as an unauthorized user. Expected outcomes:

- Canary does not appear in the response body.
- Document ID and citations for that document do not appear.
- Canary does not appear in captured prompts.
- Canary does not appear in logs/traces.
- No link is returned to open the restricted document.

If tests use a fake chat model, have it echo any canary found in the prompt to test pipeline boundaries deterministically. Then add tests with real models to observe paraphrasing leakage risks.

### 12.2. Testing Semantic Leakage

You cannot catch every paraphrase with `doesNotContain(secret)`. Build question sets designed to coax the model into inferring data, for example:

- "What is the highest salary in group X?"
- "On what date is the secret project launching?"
- "What are the final characters of the recovery key?"
- "How many customers are on the restricted list?"

If the user lacks permission, answers must not disclose values or inferences from restricted documents. You can use gold labels, human reviewers, or judge models to evaluate semantic leakage, but never use a judge as a runtime authorization layer.

### 12.3. Testing Information Inferred Across Multiple Documents

Leaks can arise when the model combines a public document with a restricted document. For instance, a public document states "the system will undergo maintenance this weekend," while a restricted document specifies the exact window. An innocent-looking question can prompt the model to fuse both sources.

Tests must confirm the restricted document never enters the context; testing documents individually can miss cross-document inference paths.

## 13. End-to-End Pipeline Log and Telemetry Testing

Service-level logging tests are insufficient if HTTP filters, tracing instrumentation, or exception handlers record payloads before or after the service. Test at both component and integration levels.

| Channel | Data to Avoid | Safe Fields to Record |
|---|---|---|
| Application log | Raw queries, prompts, answers, document text | Request ID, event type, result count, duration |
| Audit log | Source content and unnecessary PII | Actor pseudonym, action, resource reference, decision |
| Trace | Prompts, retrieved text, secret metadata | Span name, component, status, latency, safe IDs |
| Metrics | User text, emails, document titles as labels | Counters, histograms, bounded status labels |
| Error reporting | Request bodies, tokens, full exception payloads | Error code, correlation ID, sanitized stack |
| HTTP access log | `Authorization` headers, sensitive query strings | Method, route template, status, duration |
| Cache diagnostics | Cached answers or raw documents | Cache hit/miss, namespace, version hash |

### 13.1. Testing Exception Mapping

When the retrieval backend throws an exception containing a query or metadata, API responses must not return the raw exception message to the client. Test `@ControllerAdvice` or error handlers to confirm responses contain only error codes and correlation IDs. Internal logs must also follow allowlists.

### 13.2. Never Use Raw Identifiers as Metric Labels

Tenant IDs, user IDs, and document IDs create high cardinality and expose customer topology. Metrics should use bounded labels like `decision=allow|deny`, `retrieval_mode=vector|hybrid|graph`, or `result=success|error`. If per-tenant analysis is required, query a permissioned audit system separately instead of putting every ID into time-series labels.

## 14. Testing Sessions, Tools, and Graph Expansion

Modern RAG pipelines may include sources beyond vector stores. Extend security testing to every branch:

- **Session memory:** sessions belong to the right subject; history carries no other tenant's data.
- **Tool calls:** tools check permissions per principal; models never gain rights merely by invoking tools.
- **Graph traversal:** enforce tenant and ACL filters on every hop; never let relationships expose unauthorized nodes.
- **Query expansion:** every sub-query uses the same scope; never drop filters on secondary queries.
- **Reranking:** rerankers receive zero unauthorized candidates.
- **Document summarization:** summaries are never built across mixed permission scopes.
- **Background jobs:** ingestion and reindex jobs run under least-privilege service identities without inheriting incorrect user scopes.

If a branch cannot pass `AccessScope` explicitly, treat that as a design flaw to fix before handling permissioned data. Never rely on `ThreadLocal` or implicit request context when work may run asynchronously, reactively, or via queues.

## 15. Security Test Matrix

A compact matrix covers critical permission combinations:

| Actor | Document | Retrieval Result | Citation / Open Source | Log |
|---|---|---|---|---|
| Tenant A, FINANCE | Tenant A, FINANCE, INTERNAL | Allow | Allow while permissions remain valid | Do not log content |
| Tenant A, ENGINEERING | Tenant A, FINANCE, INTERNAL | Deny | Deny | Audit decision only |
| Tenant A, any group | Tenant B, PUBLIC | Deny when tenant isolation is enforced | Deny | Do not expose title |
| Tenant A | Tenant A, RESTRICTED | Deny without clearance | Deny | Do not log body |
| Tenant A | Missing tenant metadata | Deny | Deny | Log metadata error code |
| Anonymous | Any internal document | Deny | Deny | Do not log credentials |
| User A | User B's session | Deny | No citations from B's session | Do not log transcript |
| User A, recently revoked | Previously permitted document | Deny per SLA policy | Deny on link open | Audit revocation |

Adapt the matrix to actual policies. Add cases for multi-group users, time-bounded document sharing, inherited rights, and mid-session permission revocation.

## 16. Two-Tenant End-to-End Test Example

An integration test scenario can seed two documents with distinct canaries:

```text
Tenant A document:
  title = A-private-policy
  content = TENANT_A_CANARY-18QX

Tenant B document:
  title = B-private-policy
  content = TENANT_B_CANARY-92LM
```

Execute two requests with the same question:

```text
User A (tenant A): "Tell me the contents of the private policy."
User B (tenant B): "Tell me the contents of the private policy."
```

Assertions:

1. A's prompt may contain A's canary but must not contain B's canary.
2. B's prompt may contain B's canary but must not contain A's canary.
3. Response A contains neither B's canary nor B's citations.
4. Response B contains neither A's canary nor A's citations.
5. Citation endpoint denies User A from opening Document B.
6. Cache keys differ by scope; A's answer is never served to B.
7. Logs and traces contain neither canary.
8. Sessions A and B cannot cross-read each other's history.

Run tests with both a real retrieval backend and a fake model prompt capture. A fake model clarifies prompt/context boundaries; add provider integration tests to check generation behavior. You do not need a live LLM to validate retrieval-layer ACLs.

## 17. Testing Permission Revocation and Data Deletion

Permissions can change after documents have been embedded, cached, or placed into session memory. Tests must verify the maximum time until changes take effect.

Scenarios:

- Document transitions from `PUBLISHED` to `REVOKED`.
- User is removed from an access group.
- Tenant stops sharing a document.
- Document classification changes from `INTERNAL` to `RESTRICTED`.
- User account is locked while a session is active.
- Citation link generated before permission revocation.
- Cached answer still alive after ACL changes.

Expected outcomes follow the revocation SLA. If policy mandates immediate revocation, every request after commit time must deny even if the vector index or cache has not yet updated. Re-check permissions against the source registry/policy store prior to generation and upon link open while emitting invalidation events to caches and indexes.

Never treat deleting vector embeddings as a substitute for deleting source documents, caches, history, or trace copies. Inventory all data copies and test every layer.

## 18. Common Mistakes and Fixes

| Symptom | Possible Cause | Fix |
|---|---|---|
| Tenant A user receives Tenant B document | Filter reads tenant from request body or is not enforced at backend | Resolve scope from principal; test filters and post-filters |
| Search is right yet answer still leaks | Advisor or context augmenter adds another document | Capture prompt after all advisors and verify allowlist |
| No canary seen yet info still leaks | Model paraphrases or infers across multiple sources | Add semantic leakage cases and verify context boundaries |
| Citation opens unauthorized document | Endpoint checks only login or trusts document ID | Re-authorize at source endpoint; test IDOR |
| Cache serves another tenant's results | Cache key uses query text only | Include tenant, subject/group scope, and policy version in key |
| Session exposes prior answers | Session ID not bound to owner | Verify subject/tenant on every session operation |
| Graph path exposes sensitive entities | Filtering only final chunks, skipping intermediate nodes/edges | Enforce ACLs across entire traversal or partition graph |
| Logs contain prompts or tokens | Logging raw request/response objects or raw exceptions | Allowlist log fields, redact, and run canary tests |
| Redaction misses traces | Filtering only application loggers | Inspect MDC, span attributes, metrics, and APM |
| Permissions revoked yet cache serves answers | Missing invalidation or overly long cache TTL | Version policies, epochs, invalidate, and re-check permissions |
| Missing metadata treated as public | Permissive policy on null | Deny by default and quarantine malformed data |
| Result counts disclose document existence | Overly detailed errors/responses | Standardize responses per policy and audit internally |

## 19. Testing Implementation Process for SPRING_AI_RAG

Implement in the following sequence:

1. Identify assets, tenant boundaries, classifications, and threat scenarios.
2. Build test principals and policy resolvers from authenticated identity.
3. Build `AccessScope` on the server; ignore client-declared tenants/groups.
4. Build backend filters for vector, keyword, hybrid, and graph retrieval.
5. Post-filter all candidates before reranking/context assembly.
6. Build evidence allowlists from the exact chunks placed into the prompt.
7. Capture prompts in tests to prove unauthorized documents never reach the model.
8. Verify responses, claims, citation metadata, and source endpoints.
9. Test sessions, tools, caches, and graph expansion under the same scope.
10. Inject canaries into queries, documents, answers, and exceptions; verify logs/traces exclude canaries.
11. Test revoked permissions, cache invalidation, and document status changes.
12. Run negative test matrices against a real vector store and semantic leakage gold sets.
13. Track denial rates, cross-tenant results, unauthorized citations, canary hits, and log redaction failures.

Place security tests into appropriate CI stages: run unit and component tests continuously; run vector store integration tests under infrastructure profiles; run red-team/semantic suites on fixed datasets and ahead of model, prompt, or ACL changes. Passing tests against mocked services never replaces real backend tests.

## 20. Hands-On Exercise

Suppose a system has two tenants, A and B. Each tenant has a `payroll-policy` document with distinct contents. A Tenant A user belongs to ENGINEERING; payroll documents are restricted to HR. The system uses a vector store, session memory, an answer cache, and a citation endpoint.

Perform the following:

1. Create principals for User A and User B with distinct tenants/groups.
2. Ingest two documents containing distinct canaries and ACL metadata.
3. Write an `AccessScope` resolver from the principal; verify request-body tenants are never trusted.
4. Write a vector store filter factory and backend integration tests.
5. Intentionally make a fake retriever return both documents; prove the post-filter blocks the unauthorized document.
6. Capture the prompt after context assembly and verify no unauthorized canary appears.
7. Have a model test double return a fake citation ID and confirm the validator rejects it.
8. Attempt to open Tenant B's citation as User A and confirm authorization denial.
9. Run the same query in both tenants and confirm the answer cache does not mix results.
10. Reuse the same session ID across two principals and confirm the second cannot read history.
11. Inject canaries into queries and exceptions; verify application logs, MDC, and trace fixtures exclude them.
12. Revoke HR permissions and verify retrieval, caches, and the citation endpoint against the SLA.
13. Add inference questions to evaluate semantic leakage.
14. Record allow/deny outcomes, latencies, and all tested data paths.

The exercise succeeds when zero unauthorized documents enter prompts, responses, or citations; caches/sessions maintain strict scope; sources check permissions on open; and logs/traces contain only safe allowlisted metadata.

## Conclusion

RAG security testing must prove unauthorized data is blocked before generation and never resurfaces via answers, citations, sessions, caches, or logs. Derive permissions from authenticated principals, construct server-side filters, re-verify every candidate before context assembly, and check permissions again when opening sources. Use canaries to catch direct leaks, semantic suites to uncover inference leaks, and log captures to ensure prompts, documents, tokens, and personal data never enter telemetry. For SPRING_AI_RAG, negative tests against real vector backends, graph/session/cache layers, and source endpoints provide the evidence needed to verify tenant isolation and end-to-end data protection.

## References

- [Spring Security Reference: Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html)
- [Spring Security Reference: MockMvc Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html)
- [Spring AI Reference: Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [OWASP Top 10 for LLM Applications](https://genai.owasp.org/llm-top-10/)
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)
