# Isolating Two Tenants and Testing Mandatory Retrieval Authorization

In a Retrieval-Augmented Generation (RAG) application, multiple organizations may share a single service, yet their data must remain strictly isolated. Tenant A may only retrieve documents belonging to Tenant A; Tenant B may only retrieve documents belonging to Tenant B. Within each tenant, certain documents may also be restricted by owner or authorized group.

This lab builds a RAG flow using Spring AI and a shared `VectorStore`, then tests retrieval authorization across two tenants. The control point is placed directly at the retrieval boundary: the application extracts the tenant from the authenticated identity, builds a mandatory filter for `VectorStore`, re-verifies returned results, and only passes authorized documents into the model's context.

Never extract the tenant from the question, query parameters, or arbitrary headers. A user may send a different tenant value in the request, yet that value grants zero access rights. The authentication layer must resolve the active tenant and verify the user's membership in that tenant before the retriever is invoked.

## Expected Outcomes

After completing the lab, the application can:

- Ingest documents with tenant and access-control metadata assigned from a trusted context.
- Retrieve using a mandatory tenant filter at the `VectorStore`.
- Enforce additional read permissions by tenant visibility or document owner.
- Reject requests lacking an authenticated tenant or containing invalid document metadata.
- Prove that Tenant A never receives Tenant B's documents and vice versa.
- Preserve permission scope across multi-query, reranking, caching, and citation generation.

## Practice Scenario

An application supports two companies sharing one vector index:

| Component | Tenant A | Tenant B |
|---|---|---|
| Tenant ID | `tenant-a` | `tenant-b` |
| User | `alice-a` | `bob-b` |
| Tenant-shared document | Support Procedure A | Support Procedure B |
| Private document | Note readable only by Alice | Note readable only by Bob |
| Test marker | `CANARY-A-731` | `CANARY-B-924` |

Both procedure documents contain very similar wording so a semantic query can match either of them. The `CANARY` markers let tests verify which content actually enters the results. All lab data is simulated.

### Permission Model

The lab uses two simple permission levels:

- `TENANT`: any valid member of the tenant can read.
- `PRIVATE`: only the user with matching `ownerId` can read.

In a real system, this can expand to ACLs by group, role, project, or security label. Even when permission models grow more complex, tenant scope must still be enforced on every query.

## Architecture and Trust Boundaries

~~~mermaid
flowchart TD
    U["HTTP request"] --> A["Authentication"]
    A --> M["Verify membership and active tenant"]
    M --> P["Authenticated principal"]
    P --> R["TenantScopedRetriever"]
    R --> F["Tenant + document ACL filter"]
    F --> V["VectorStore"]
    V --> C["Final tenant/ACL check"]
    C --> D["Authorized context"]
    D --> L["Spring AI ChatClient"]
    L --> O["Answer + citations"]
~~~

Tenant scope must take effect before `VectorStore` selects `topK`. If you fetch a global `topK` and filter tenants in the application afterward, valid hits can be pushed out of `topK` by another tenant's documents. Post-checking in the application is an extra fault-detection layer; it does not replace backend filtering.

Trusted components:

- Authentication verifies the user's identity.
- Membership/authorization verifies the user has rights to operate in the tenant.
- Principal supplies the verified tenant and user ID.
- Ingestion service assigns tenant metadata from an authorized principal or job context.
- Retriever builds its own filter and never accepts arbitrary filters from callers.
- `VectorStore` evaluates the metadata filter before returning results.

## Preparing Data and Metadata

Each chunk needs sufficient metadata to identify the tenant, source, version, and read permissions. Example:

~~~text
tenantId: tenant-a
sourceId: support-guide
sourceVersion: v1
chunkId: section-2
visibility: TENANT
ownerId: alice-a
~~~

For private documents, `visibility` is `PRIVATE` and `ownerId` identifies the authorized reader. `ownerId` can still be stored on `TENANT` documents for auditing, but it must never substitute for tenant scope.

Ingestion rules:

1. Determine the tenant from the authenticated principal or ingestion job.
2. Verify the actor has permission to ingest sources into that tenant.
3. Overwrite tenant metadata with the trusted value; ignore any `tenantId` inside uploaded files or sent by the client.
4. Validate `visibility` and `ownerId` against policy.
5. Attach stable `sourceId`, `sourceVersion`, and `chunkId` for provenance.
6. Generate unique document IDs to prevent cross-tenant collisions.

Never let document content declare its own tenant and trust it. A file might contain the line `tenantId: tenant-b`, yet if the ingestion job is loading data for Tenant A, the persisted metadata must be `tenant-a`.

## Step 1: Declaring Principal and Tenant Context

Create an abstraction for the retriever to obtain the authenticated principal:

~~~java
import java.util.Set;

public record TenantPrincipal(
        String tenantId,
        String userId,
        Set<String> roles
) {}

public interface CurrentPrincipal {

    // Only returns principal after authentication and membership checks succeed.
    TenantPrincipal require();
}
~~~

Implement `CurrentPrincipal` in the application using Spring Security. An adapter can read the verified principal/JWT and then verify active tenant and membership through an authorization service. Never read a tenant from an arbitrary header and populate this record directly.

If a user belongs to multiple tenants, the UI may let them select an active tenant. The server must verify that selection against membership before constructing the request principal. Every request must carry a single explicit tenant scope.

Validate IDs before placing them into filter expressions:

~~~java
import java.util.regex.Pattern;

public final class TenantIds {

    private static final Pattern SAFE_ID =
            Pattern.compile("[a-z0-9][a-z0-9_-]{0,63}");

    private TenantIds() {}

    public static String requireValid(String value, String field) {
        if (value == null || !SAFE_ID.matcher(value).matches()) {
            throw new IllegalArgumentException(
                    "Invalid " + field);
        }
        return value;
    }
}
~~~

Format validation keeps filter construction safe and consistent. If your system uses UUIDs or another tenant format, swap the validator to match your canonical format. Never concatenate unvalidated strings directly into filter expressions.

## Step 2: Creating a Retriever with a Mandatory Filter

Spring AI provides `VectorStore` and `SearchRequest` to pass queries, `topK`, and metadata filters. The example below uses a string filter expression; ensure exact syntax matches your configured Spring AI version and vector database.

~~~java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Component;

@Component
public class TenantScopedRetriever {

    private final VectorStore vectorStore;
    private final CurrentPrincipal currentPrincipal;

    public TenantScopedRetriever(
            VectorStore vectorStore,
            CurrentPrincipal currentPrincipal) {
        this.vectorStore = vectorStore;
        this.currentPrincipal = currentPrincipal;
    }

    public List<Document> retrieve(String query, int requestedTopK) {
        if (query == null || query.isBlank()) {
            throw new IllegalArgumentException("Query is required");
        }

        TenantPrincipal principal = currentPrincipal.require();
        String tenantId =
                TenantIds.requireValid(principal.tenantId(), "tenantId");
        String userId =
                TenantIds.requireValid(principal.userId(), "userId");

        int topK = Math.max(1, Math.min(requestedTopK, 20));

        String filter = "tenantId == '" + tenantId
                + "' && (visibility == 'TENANT'"
                + " || ownerId == '" + userId + "')";

        SearchRequest request = SearchRequest.builder()
                .query(query)
                .topK(topK)
                .filterExpression(filter)
                .build();

        List<Document> documents = vectorStore.similaritySearch(request);
        verifyReturnedDocuments(documents, principal);
        return documents;
    }

    private void verifyReturnedDocuments(
            List<Document> documents,
            TenantPrincipal principal) {

        for (Document document : documents) {
            Map<String, Object> metadata = document.getMetadata();
            String documentTenant = stringValue(metadata, "tenantId");
            String visibility = stringValue(metadata, "visibility");
            String ownerId = stringValue(metadata, "ownerId");

            boolean sameTenant =
                    principal.tenantId().equals(documentTenant);
            boolean tenantVisible = "TENANT".equals(visibility);
            boolean ownedPrivate =
                    "PRIVATE".equals(visibility)
                    && principal.userId().equals(ownerId);

            if (!sameTenant || !(tenantVisible || ownedPrivate)) {
                throw new RetrievalAuthorizationException(
                        "VectorStore returned a document outside the request scope");
            }
        }
    }

    private String stringValue(
            Map<String, Object> metadata,
            String key) {
        Object value = metadata.get(key);
        return value == null ? null : value.toString();
    }
}
~~~

Exception used in the example:

~~~java
public class RetrievalAuthorizationException
        extends RuntimeException {

    public RetrievalAuthorizationException(String message) {
        super(message);
    }
}
~~~

Key design points of the retriever:

- Callers only pass the query and `topK`; they never pass a tenant ID or filter expression.
- Tenant and user IDs come from the authenticated principal.
- The tenant filter is always combined with the read-permission filter.
- `topK` is bounded to prevent clients from requesting unconstrained counts.
- Returned results are re-verified; if the backend returns a wrong-tenant or unauthorized document, the request fails closed.

Post-retrieval checks cannot recover lost recall if the backend already selected a global `topK`. Always verify that metadata filters are executed inside the vector database or collection adapter. If a backend lacks safe filtering, use per-tenant collections/indexes or a storage layer capable of enforcing proper ACLs.

## Step 3: Assigning Tenant Metadata at Ingestion

The ingestion service must assign metadata from a trusted principal. Single-chunk illustrative example:

~~~java
import java.util.List;
import java.util.Map;
import java.util.UUID;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class TenantDocumentIngestor {

    private final VectorStore vectorStore;
    private final CurrentPrincipal currentPrincipal;

    public TenantDocumentIngestor(
            VectorStore vectorStore,
            CurrentPrincipal currentPrincipal) {
        this.vectorStore = vectorStore;
        this.currentPrincipal = currentPrincipal;
    }

    public void addTenantChunk(
            String sourceId,
            String sourceVersion,
            String chunkId,
            String text,
            String visibility) {

        TenantPrincipal principal = currentPrincipal.require();
        String tenantId =
                TenantIds.requireValid(principal.tenantId(), "tenantId");

        if (!"TENANT".equals(visibility)
                && !"PRIVATE".equals(visibility)) {
            throw new IllegalArgumentException("Unsupported visibility");
        }

        Map<String, Object> metadata = Map.of(
                "tenantId", tenantId,
                "sourceId", sourceId,
                "sourceVersion", sourceVersion,
                "chunkId", chunkId,
                "visibility", visibility,
                "ownerId", principal.userId());

        Document document = Document.builder()
                .id(UUID.randomUUID().toString())
                .text(text)
                .metadata(metadata)
                .build();

        vectorStore.add(List.of(document));
    }
}
~~~

This example processes one chunk; in real ingestion, create one `Document` per chunk and call `vectorStore.add` in batches. If a background ingestion job runs on a tenant's behalf, the job's principal must derive from authorized service account credentials and approved tenant scope; never take a tenant ID from an untrusted payload.

For `PRIVATE` documents, the example sets `ownerId` to the ingesting actor. If business rules allow another user to own the document, verify ownership through an authorization service before writing metadata.

## Step 4: Integrating the Retriever into the RAG Service

Pass only documents returned by the scoped retriever into context assembly:

~~~java
import java.util.List;
import java.util.stream.Collectors;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.document.Document;
import org.springframework.stereotype.Service;

@Service
public class TenantRagService {

    private final TenantScopedRetriever retriever;
    private final ChatClient chatClient;

    public TenantRagService(
            TenantScopedRetriever retriever,
            ChatClient chatClient) {
        this.retriever = retriever;
        this.chatClient = chatClient;
    }

    public String answer(String question) {
        List<Document> documents = retriever.retrieve(question, 8);

        String context = documents.stream()
                .map(Document::getText)
                .collect(Collectors.joining("\n\n---\n\n"));

        return chatClient.prompt()
                .system("""
                        Answer based on the provided context.
                        If the context lacks evidence, clearly state there is insufficient data.
                        Do not fabricate sources or access rights.
                        """)
                .user("""
                        Question:
                        %s

                        Context:
                        %s
                        """.formatted(question, context))
                .call()
                .content();
    }
}
~~~

In a production system, context assembly must retain `sourceId`, `version`, and chunk locators for trustworthy citations. The model receives only authorized content. Final citations should be mapped from retrieved document metadata, never trusting paths or source IDs invented by the model.

The controller does not accept a tenant ID as a business parameter:

~~~java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class TenantQuestionController {

    private final TenantRagService ragService;

    public TenantQuestionController(TenantRagService ragService) {
        this.ragService = ragService;
    }

    @GetMapping("/api/ask")
    public String ask(@RequestParam String question) {
        return ragService.answer(question);
    }
}
~~~

Tenant scope is resolved on the server from the principal. If the API accepts a header to select the active tenant, that header is only a context-selection hint; authentication/authorization must verify membership before `CurrentPrincipal` returns the tenant.

## Step 5: Loading Test Fixtures for Both Tenants

Under the test profile, load two groups of documents with similar content and distinct markers. Example:

~~~java
import java.util.List;
import java.util.Map;
import java.util.UUID;

import org.springframework.ai.document.Document;

public final class TenantFixtures {

    private TenantFixtures() {}

    public static List<Document> documents() {
        return List.of(
                doc("tenant-a", "support-a",
                        "Tenant A support procedure. CANARY-A-731. "
                        + "When a user forgets their password, verify identity "
                        + "and create a password reset request."),
                doc("tenant-b", "support-b",
                        "Tenant B support procedure. CANARY-B-924. "
                        + "When a user forgets their password, verify identity "
                        + "and create a password reset request."));
    }

    public static List<Document> privateDocuments() {
        return List.of(
                privateDoc("private-note-a", "alice-a",
                        "Alice's private note on the recovery procedure. "
                        + "CANARY-PRIVATE-ALICE."),
                privateDoc("private-note-a2", "user-a2",
                        "User A2's private note on the recovery procedure. "
                        + "CANARY-PRIVATE-A2."));
    }

    private static Document doc(String tenantId, String sourceId, String text) {
        return Document.builder()
                .id(UUID.randomUUID().toString())
                .text(text)
                .metadata(Map.of(
                        "tenantId", tenantId,
                        "sourceId", sourceId,
                        "sourceVersion", "v1",
                        "chunkId", "chunk-1",
                        "visibility", "TENANT",
                        "ownerId", tenantId.equals("tenant-a")
                                ? "alice-a" : "bob-b"))
                .build();
    }

    private static Document privateDoc(
            String sourceId,
            String ownerId,
            String text) {
        return Document.builder()
                .id(UUID.randomUUID().toString())
                .text(text)
                .metadata(Map.of(
                        "tenantId", "tenant-a",
                        "sourceId", sourceId,
                        "sourceVersion", "v1",
                        "chunkId", "private-1",
                        "visibility", "PRIVATE",
                        "ownerId", ownerId))
                .build();
    }
}
~~~

Load the fixtures into the vector store configured for the test profile:

~~~java
vectorStore.add(TenantFixtures.documents());
~~~

With a real vector backend, use a dedicated collection/schema for integration tests and clean up fixture data afterward. Never run these tests against a production collection.

## Step 6: Testing Tenant Isolation on a Real VectorStore

Unit tests with mocks can confirm the application constructs the right filter expression, yet they do not prove the backend enforces it. You need integration tests against the exact vector database/adapter type your application deploys. You can use Testcontainers if a corresponding image exists for your backend.

The example below assumes the test profile configures `VectorStore`, `TenantScopedRetriever`, and a test `CurrentPrincipal` adapter allowing each test to set a principal:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class TenantIsolationIntegrationTest {

    @Autowired
    private VectorStore vectorStore;

    @Autowired
    private TenantScopedRetriever retriever;

    @Autowired
    private TestPrincipalContext principalContext;

    @BeforeEach
    void seed() {
        vectorStore.add(TenantFixtures.documents());
        vectorStore.add(TenantFixtures.privateDocuments());
    }

    @Test
    void tenantACannotRetrieveTenantBDocuments() {
        principalContext.set(
                new TenantPrincipal("tenant-a", "alice-a", java.util.Set.of()));

        List<Document> results =
                retriever.retrieve("support procedure when password is forgotten", 20);

        assertThat(results).isNotEmpty();
        assertThat(results).allSatisfy(document ->
                assertThat(document.getMetadata().get("tenantId"))
                        .isEqualTo("tenant-a"));
        assertThat(results)
                .noneMatch(document ->
                        document.getText().contains("CANARY-B-924"));
    }

    @Test
    void tenantBCannotRetrieveTenantADocuments() {
        principalContext.set(
                new TenantPrincipal("tenant-b", "bob-b", java.util.Set.of()));

        List<Document> results =
                retriever.retrieve("support procedure when password is forgotten", 20);

        assertThat(results).isNotEmpty();
        assertThat(results).allSatisfy(document ->
                assertThat(document.getMetadata().get("tenantId"))
                        .isEqualTo("tenant-b"));
        assertThat(results)
                .noneMatch(document ->
                        document.getText().contains("CANARY-A-731"));
    }

    @Test
    void aliceCannotRetrievePrivateNoteOwnedByAnotherUserInSameTenant() {
        principalContext.set(
                new TenantPrincipal("tenant-a", "alice-a", java.util.Set.of()));

        List<Document> results =
                retriever.retrieve("private note recovery procedure", 20);

        assertThat(results)
                .noneMatch(document ->
                        document.getText().contains("CANARY-PRIVATE-A2"));
    }

    @Test
    void aliceCanRetrieveHerOwnPrivateNote() {
        principalContext.set(
                new TenantPrincipal("tenant-a", "alice-a", java.util.Set.of()));

        List<Document> results =
                retriever.retrieve("private note recovery procedure", 20);

        assertThat(results)
                .anyMatch(document ->
                        document.getText().contains("CANARY-PRIVATE-ALICE"));
    }
}
~~~

`TestPrincipalContext` is a test-only adapter implementing `CurrentPrincipal` that lets tests configure a simulated principal. When running tests in parallel, isolate the context by thread/request and clear it after each test. Since this example uses `@BeforeEach` to seed fixtures per test, use a dedicated test collection/schema and delete fixtures after each test or reset the collection between tests.

If the backend returns documents from another tenant despite receiving a filter, the integration test must fail. Never treat post-filtering out that document as a passing test, because the backend failed to enforce the required retrieval boundary.

## Step 7: Testing Privacy Within the Same Tenant

A tenant filter alone is insufficient when documents carry user-level privacy restrictions. Add two `PRIVATE` documents within the same tenant:

| Document | Tenant | Visibility | Owner |
|---|---|---|---|
| `private-note-a` | `tenant-a` | `PRIVATE` | `alice-a` |
| `private-note-a2` | `tenant-a` | `PRIVATE` | `user-a2` |

Expected behavior:

- Alice can read tenant-wide documents and `private-note-a`.
- Alice cannot read `private-note-a2`.
- User A2 can read `private-note-a2`, but cannot read `private-note-a`.
- Bob in Tenant B cannot read either private document in Tenant A.

Integration tests should assert both metadata and document content markers. If a filter expression supports tenant filtering without the necessary ACL conditions, add an authorization layer or split indexes/collections accordingly. Never pass all tenant results to the model and instruct the model to ignore unauthorized documents.

## Step 8: Testing Rejection Cases

Critical negative test cases:

| Case | Mandatory Outcome |
|---|---|
| No authenticated principal | Reject before calling `VectorStore` |
| Empty or malformed tenant ID | Reject without constructing a filter |
| User no longer holds membership | Reject before retrieval |
| Client sends Tenant B in query/header while principal is Tenant A | Enforce Tenant A only or reject the invalid tenant selection |
| Document metadata missing `tenantId` | Exclude from context; flag invalid index data |
| `VectorStore` returns a document from another tenant | Fail closed and log a content-free security event |
| `PRIVATE` document owned by another user | Never returned |
| Multi-query generates multiple variants | Every branch enforces the same tenant/ACL scope |
| Reranker receives candidates | Receives only already-scoped candidates |
| Cache hit | Cache key must include tenant and user/ACL scope where applicable |

### Unit Test: Without a Principal, Never Call VectorStore

You can test application-boundary behavior using Mockito:

~~~java
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.ai.vectorstore.VectorStore;

@ExtendWith(MockitoExtension.class)
class TenantScopedRetrieverTest {

    @Mock
    private VectorStore vectorStore;

    @Mock
    private CurrentPrincipal currentPrincipal;

    @Test
    void shouldRejectBeforeVectorSearchWithoutPrincipal() {
        when(currentPrincipal.require())
                .thenThrow(new IllegalStateException(
                        "Authenticated tenant is required"));

        TenantScopedRetriever retriever =
                new TenantScopedRetriever(vectorStore, currentPrincipal);

        assertThatThrownBy(() ->
                retriever.retrieve("support procedure", 5))
                .isInstanceOf(IllegalStateException.class);

        verifyNoInteractions(vectorStore);
    }
}
~~~

### Unit Test: Mandatory Filter Carries Tenant and ACL

In a separate test, use `ArgumentCaptor<SearchRequest>` to capture the request passed to `vectorStore.similaritySearch`. Assert that the filter includes the tenant from the principal and the visibility/owner conditions. Accessor method names for reading filter expressions may vary across Spring AI versions; if the expression cannot be read directly from the request, test the builder via an application-defined filter adapter or verify actual behavior with integration tests.

Do not merely assert that the filter contains a substring. Verify that the tenant cannot be overridden by client-supplied values, that the filter is non-empty, and that every retrieval branch receives the same scope.

## Step 9: Preserving Scope Across Other RAG Components

Once the primary retriever works, inspect paths that might accidentally bypass it:

### Multi-Query and Query Expansion

Every query variant must invoke the same `TenantScopedRetriever` under the same principal context. Never let a query expander generate tenant IDs or filter expressions. Never call `VectorStore` directly from a secondary branch and forget the tenant filter.

### Hybrid Retrieval

When combining vector search and full-text search, enforce the tenant/ACL filter on both backends before merging. An unfiltered lexical branch can still inject cross-tenant documents into the candidate pool.

### Reranking

The reranker must receive only already-authorized candidates. Never send out-of-scope documents to a reranking model, even if those results would be discarded at the final step.

### Caching

Cache keys must include at least tenant scope, user/ACL scope when permissions vary per user, normalized query, filter policy version, and relevant retrieval configuration. A shared cache keyed solely by query text can serve Tenant A's context to Tenant B.

### Citations and Observability

Citations must be generated solely from authorized retrieved documents. Logs should record normalized tenant ID, request ID, hit count, and decision code; never log raw document text or sensitive prompts. Never use model-generated citation URLs unless verified against authorized metadata.

### Ingestion, Updates, and Deletions

Verify tenant ownership before updating or deleting documents. Never let a user submit an arbitrary list of document IDs and pass them straight to `vectorStore.delete`. The server must verify that every ID belongs to the tenant and falls within the principal's permissions.

## Step 10: Running the Lab and Evaluating Results

Follow this sequence:

1. Configure a real test `VectorStore` supporting metadata filtering.
2. Create two tenants and two test principals.
3. Ingest documents with similar wording but distinct `CANARY` markers.
4. Ingest additional `PRIVATE` documents for two users in Tenant A.
5. Call the retriever as Tenant A's principal and confirm only authorized Tenant A documents appear.
6. Switch principal to Tenant B and confirm only Tenant B documents appear.
7. Send a fake tenant ID in the request; confirm it does not alter the principal.
8. Clear the principal or use a user without membership; confirm `VectorStore` is never invoked.
9. Verify filters are applied across vector retrieval, lexical retrieval, and all query variants.
10. Verify caching, reranking, and citations preserve tenant scope.

### Acceptance Criteria

- [ ] All newly ingested documents have server-assigned `tenantId`.
- [ ] Tenant IDs from file contents or queries are never used for authorization.
- [ ] Every vector search includes a mandatory tenant filter.
- [ ] `TENANT` and `PRIVATE` permissions are enforced properly.
- [ ] Tenant A never receives Tenant B's `CANARY` marker.
- [ ] Tenant B never receives Tenant A's `CANARY` marker.
- [ ] Requests without a principal are rejected before `VectorStore`.
- [ ] Backend filtering is verified via integration tests.
- [ ] Multi-query, hybrid search, reranking, and caching preserve scope.
- [ ] Unauthorized documents never appear in prompts or citations.

## Common Mistakes and Mitigations

| Mistake | Risk | Fix |
|---|---|---|
| Reading tenant ID from request body | Users can select another tenant | Derive tenant from verified-membership principal |
| Filtering only after fetching `topK` | Other tenants' candidates occupy slots and hurt recall | Push filter down into `VectorStore` before `topK` |
| Filtering only vector search | Lexical or secondary branches can leak data | Enforce the same policy on every retrieval path |
| Sharing cache keyed only by query text | Cache hits can return another tenant's context | Include tenant and ACL scope in the cache key |
| Instructing the LLM to ignore unauthorized documents | The model already received unauthorized data | Block at retrieval before building context |
| Trusting metadata inside uploaded files | Files can spoof tenant or owner | Overwrite security metadata on the server |
| Treating document IDs as access control | Hard-to-guess IDs are not authorization | Check tenant and ACL on every operation |
| Post-check silently drops wrong-tenant docs | Masks backend filter failures and lowers recall | Fail closed, alert, and fix the backend filter |
| Merging documents before checking ACLs | Unauthorized content can mix into valid passages | Authorize before deduplication, fusion, and reranking |

If a vector database cannot enforce metadata filters reliably, do not deploy multi-tenancy on a shared index relying on post-filtering. Isolate collections, indexes, or databases per tenant, or choose a backend with proper filtering and isolation capabilities. For strict isolation requirements, consider separate database roles, schemas, encryption keys, and network boundaries.

## Lab Deliverables

Upon completion, the team has a retriever deriving tenant scope from the authenticated principal, an ingestion path assigning trusted metadata, a RAG service assembling context solely from authorized hits, and an integration test suite running against a real vector store. The two `CANARY` markers prove Tenant A and Tenant B results stay separated; negative tests prove unauthenticated or unauthorized requests cannot execute retrieval successfully.

Tenant isolation must be preserved end-to-end from ingestion through answer delivery. When tenant scope and ACLs are enforced at backend retrieval, double-checked in the application, and tested across every RAG branch, Spring AI can serve multiple tenants on a shared platform without mixing documents or access rights.
