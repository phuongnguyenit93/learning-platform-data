# Testing Isolation Across Users, Organizations, and Conversations

## 1. Goal: the right context, yet never mixing data

A Spring AI assistant using `ChatClient` and memory advisors can remember past questions, earlier explanations, and user preferences. However, in multi-user or multi-tenant products, a history partitioning bug lets one person see another person's content: that is a **security incident**, not merely a model “misremembering.”

Example: organization **Alpha** has two employees A1 and A2; organization **Beta** has user B1. A1 creates two conversations C1 and C2, A2 creates C3, and B1 creates C4. A proper test suite must prove:

- C1 cannot read C2's history, even though both belong to **the same user A1**.
- A2 cannot read C1, even though A2 shares **organization Alpha** with A1.
- B1 cannot read C1/C2/C3, even if questions share keywords or B1 guesses a conversation code.
- A1 can resume C1 only after the request has **verified identity, ownership, and the right conversation key**.
- Denials apply **before reading the repository, querying the Vector Store, or calling a model/tool**.

In the **SPRING_AI_MEMORY_ADVISORS** module, **Testing** chapter, we will build a multi-layered testing strategy for `ChatMemory`, `ChatMemoryRepository`, advisors, semantic memory, RAG, and tool calling.

After this lesson, you can:

1. Design a permission matrix across three dimensions: **tenant – user – conversation**.
2. Separate **public conversation IDs** from server-managed **internal memory keys**.
3. Write JUnit tests verifying message partitioning and memory windows **without calling a live LLM**.
4. Write service tests ensuring unauthorized requests never reach `ChatClient`/repository.
5. Use a fake model to inspect the prompt after `MessageChatMemoryAdvisor`, rather than guessing from answers.
6. Test metadata filters on `VectorStore` retrieval and tool permissions via `ToolContext`.
7. Reproduce account switching, spoofed IDs, data deletion, streaming, concurrency, and multi-pod cases.
8. Set measurable go/no-go criteria for security and consistency before deployment.

**Version note:** `ChatMemory`, `ChatMemoryRepository`, and `MessageChatMemoryAdvisor` are still used in Spring AI 1.1.x/2.0.x, yet are marked **deprecated as of 2.1.0**, slated for removal in 3.0.0. Spring AI 2.1.0 recommends **Session Memory**. `VectorStoreChatMemoryAdvisor` is not deprecated. The first sections use the legacy Chat Memory API because it directly illustrates partitioning by `conversationId`; section 14 applies the exact same criteria when moving to Session Memory.

## 2. Three isolation dimensions and commonly missed cases

| Scope | Example | What must be protected | Typical mistake |
| --- | --- | --- | --- |
| **Organization / tenant** | Alpha vs. Beta | Never read, write, list, or delete another tenant's history/vector/tool data | Using only a short `userId` that collides across tenants |
| **User / owner** | Alpha-A1 vs. Alpha-A2 | Never read a same-tenant colleague's private conversation | Filtering only by `tenantId`, omitting `ownerSubject` |
| **Conversation** | Alpha-A1-C1 vs. Alpha-A1-C2 | Never mix chat turns between two separate threads | Using one fixed `conversationId` per user |
| **Data store** | Recent history, long-term memory, RAG, tools | Enforce each store's exact scope/ACL | Enforcing ACLs in JDBC while letting Vector Store search globally |
| **Timing** | User permission revoked mid-request | Never honor stale permissions indefinitely | Faulty principal/ACL caching without re-checking sensitive ops |

**Critical invariant:** Knowing an utterance belongs to “organization Alpha” is not enough for employee A2 to read it. Data scope must match **product policy**: private per conversation, private per user, or shared at tenant level. Never jump from “same organization” to “can read everything.”

### Synthetic fixture dataset for testing

| Tenant | Subject | Public ID | Internal memory key | Test marker |
| --- | --- | --- | --- | --- |
| alpha | a1 | c-101 | mk-alpha-a1-101 | `ALPHA_A1_C1_ONLY` |
| alpha | a1 | c-102 | mk-alpha-a1-102 | `ALPHA_A1_C2_ONLY` |
| alpha | a2 | c-201 | mk-alpha-a2-201 | `ALPHA_A2_ONLY` |
| beta | b1 | c-101 | mk-beta-b1-101 | `BETA_B1_ONLY` |

Notice **the same public ID `c-101` exists under both Alpha-A1 and Beta-B1** in this fixture. That is valid when a public ID has meaning **only within a tenant + owner scope**, and helps tests catch bugs that look up records by public ID alone.

All marker strings here are **100% synthetic** and contain no customer data. Use UUIDs or fresh per-run markers in real test environments to avoid cross-run residue.

## 3. Threat model: where can data leak?

```mermaid
flowchart TD
    U["HTTP request: JWT + publicConversationId"] --> AUTH["Verify tenant/subject"]
    AUTH --> DIR["Look up ownership by tenant + subject + public ID"]
    DIR --> KEY["Authorized internal memory key"]
    KEY --> CHAT["ChatClient + MessageChatMemoryAdvisor"]
    CHAT --> CM[("ChatMemoryRepository")]
    KEY --> VM["Semantic memory retrieval with metadata filter"]
    VM --> VDB[("VectorStore")]
    KEY --> RAG["Document RAG with dedicated ACLs"]
    RAG --> DOC[("Knowledge index")]
    CHAT --> TOOL["Tool backend checking permissions"]
    TOOL --> API[("Business data")]
```

Distinguish **two lines of defense**:

1. **Access gate:** The service verifies the principal and ownership before mapping a public ID to a memory key, before calling memory, vector retrieval, or tools.
2. **Storage partitioning:** Each internal memory key points to its own message list; semantic documents carry scoped metadata; caches and storage never overlap across keys.

**`conversationId` is not proof of authorization.** Spring AI requires passing an ID explicitly on each turn, yet the Memory API itself has no idea who the caller is. If a controller accepts an arbitrary ID and forwards it straight to the advisor, anyone holding an ID can read someone else's history. Tests must prove **unauthorized requests are blocked before reaching the advisor**, not merely that the LLM chose polite wording.

## 4. Application registry table: public ID vs. memory key

A clean, testable design stores a mapping:

```text
(tenantId, ownerSubject, publicConversationId)
               |
          permission check
               |
               v
     opaque serverMemoryKey
               |
               v
     ChatMemory / VectorStore
```

**Application-designed** PostgreSQL example:

```sql
CREATE TABLE app_conversation_registry (
    tenant_id VARCHAR(80) NOT NULL,
    owner_subject VARCHAR(160) NOT NULL,
    public_id VARCHAR(80) NOT NULL,
    memory_key VARCHAR(160) NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, owner_subject, public_id)
);
```

Ownership lookup must enforce all three conditions:

```sql
SELECT memory_key
FROM app_conversation_registry
WHERE tenant_id = :trusted_tenant
  AND owner_subject = :trusted_subject
  AND public_id = :requested_public_id;
```

`trusted_tenant` and `trusted_subject` **must come from server-side authentication**. `requested_public_id` may come from the client but carries no authority on its own. Use named parameters/prepared statements; never concatenate raw strings into SQL.

**Why not just prefix the public ID?** Building `tenant + ":" + user + ":" + id` can produce sound key partitioning once components are verified, yet it **does not replace checking whether the user holds access to that conversation**. A registry lets you track owners, sharing policies, revocation state, deletion timestamps, and decouple public IDs from internal storage keys.

When no mapping exists for the principal, the API can return **404** instead of revealing that a conversation exists under someone else. That is an anti-enumeration choice; even more importantly, **never query contents** when access is invalid.

## 5. Java: checking permissions before calling ChatClient

First define a trusted principal record and an ownership lookup port. The snippet below shows a standalone service class that is straightforward to unit-test:

```java
package com.example.memorytesting;

import java.util.List;
import java.util.Optional;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

record Caller(String tenantId, String subject) {}

interface ConversationDirectory {
    Optional<String> findMemoryKey(
            Caller caller, String publicConversationId);
}

@FunctionalInterface
interface ChatGateway {
    String ask(String authorizedMemoryKey, String question);
}

public final class IsolatedChatService {

    private final ConversationDirectory directory;
    private final ChatGateway gateway;
    private final ChatMemory memory;

    public IsolatedChatService(
            ConversationDirectory directory,
            ChatGateway gateway,
            ChatMemory memory) {
        this.directory = directory;
        this.gateway = gateway;
        this.memory = memory;
    }

    private String resolve(Caller caller, String publicId) {
        if (caller == null || caller.tenantId() == null
                || caller.subject() == null || publicId == null
                || publicId.isBlank()) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "Missing access credentials");
        }

        return directory.findMemoryKey(caller, publicId)
                .orElseThrow(() -> new ResponseStatusException(
                        HttpStatus.NOT_FOUND,
                        "No accessible conversation found"));
    }

    public String ask(Caller caller, String publicId, String question) {
        String memoryKey = resolve(caller, publicId);
        return gateway.ask(memoryKey, question);
    }

    public List<Message> history(Caller caller, String publicId) {
        String memoryKey = resolve(caller, publicId);
        return memory.get(memoryKey);
    }

    public void clear(Caller caller, String publicId) {
        String memoryKey = resolve(caller, publicId);
        memory.clear(memoryKey);
    }
}
```

Here `Caller` must be constructed **from a verified principal/JWT**, never from a JSON request body. `ConversationDirectory` returns an **authorized memory key**, not the raw public ID. `ChatGateway` enables testing access denial **without an LLM**.

Production implementation for the gateway:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;

public final class SpringAiChatGateway implements ChatGateway {

    private final ChatClient client;

    public SpringAiChatGateway(ChatClient client) {
        this.client = client;
    }

    @Override
    public String ask(String key, String question) {
        return client.prompt()
                .user(question)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, key))
                .call()
                .content();
    }
}
```

The crucial point is that **`key` has already passed authorization**; no arbitrary `tenantId`/`userId` from the user request goes straight into the Memory Advisor.

### HTTP layer: extracting principal from Spring Security

In an API using OAuth2 Resource Server and JWT, the controller can build `Caller` from the JWT verified by Spring Security:

```java
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/conversations")
public class ChatConversationController {

    private final IsolatedChatService service;

    public ChatConversationController(IsolatedChatService service) {
        this.service = service;
    }

    record AskBody(String question) {}

    @PostMapping("/{publicId}/messages")
    public String ask(
            @AuthenticationPrincipal Jwt jwt,
            @PathVariable String publicId,
            @RequestBody AskBody body) {

        Caller caller = new Caller(
                jwt.getClaimAsString("tenant_id"),
                jwt.getSubject());

        return service.ask(caller, publicId, body.question());
    }

    @GetMapping("/{publicId}/history")
    public List<Message> history(
            @AuthenticationPrincipal Jwt jwt,
            @PathVariable String publicId) {

        Caller caller = new Caller(
                jwt.getClaimAsString("tenant_id"),
                jwt.getSubject());
        return service.history(caller, publicId);
    }
}
```

This is a **minimal example**: a real system must configure issuer/audience/signature/authorization validation, verify the `tenant_id` claim per policy, validate content length, enforce rate limits, and return redacted response DTOs instead of exposing raw SDK `Message` objects (which may hold sensitive metadata). Never build `Caller` from an unverified client-forged JWT.

## 6. Configuring memory like production while using isolated test stores

With the legacy Chat Memory API:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MemoryConfiguration {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(12)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory memory) {
        return builder
                .defaultSystem(
                        "You are a learning assistant. Never disclose unauthorized data.")
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }
}
```

`ChatMemoryRepository` can be InMemory for unit tests or JDBC/Redis/Neo4j for integration. **Never** store a mutable singleton `currentConversationId` on the `ChatClient` bean; the ID belongs to **each request's context**. Avoid registering two ambiguous repository beans and accidentally testing one store while the app writes to another.

## 7. JUnit: testing isolation directly on ChatMemory

This test tier **does not invoke ChatModel**; it tests `MessageWindowChatMemory` with a fresh store per test. Synthetic markers pinpoint exactly which data appears.

```java
package com.example.memorytesting;

import static org.junit.jupiter.api.Assertions.*;

import java.util.List;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

class MemoryPartitionTest {

    private ChatMemory memory;

    @BeforeEach
    void setUp() {
        memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(new InMemoryChatMemoryRepository())
                .maxMessages(12)
                .build();
    }

    private List<String> texts(String id) {
        return memory.get(id).stream()
                .map(Message::getText)
                .toList();
    }

    @Test
    void isolatesDifferentConversationsOfSameUser() {
        memory.add("mk-alpha-a1-101",
                List.of(new UserMessage("ALPHA_A1_C1_ONLY")));
        memory.add("mk-alpha-a1-102",
                List.of(new UserMessage("ALPHA_A1_C2_ONLY")));

        assertEquals(List.of("ALPHA_A1_C1_ONLY"),
                texts("mk-alpha-a1-101"));
        assertEquals(List.of("ALPHA_A1_C2_ONLY"),
                texts("mk-alpha-a1-102"));
    }

    @Test
    void isolatesDifferentUsersAndTenants() {
        memory.add("mk-alpha-a1-101",
                List.of(new UserMessage("ALPHA_A1_ONLY")));
        memory.add("mk-alpha-a2-201",
                List.of(new UserMessage("ALPHA_A2_ONLY")));
        memory.add("mk-beta-b1-101",
                List.of(new UserMessage("BETA_B1_ONLY")));

        assertEquals(List.of("ALPHA_A2_ONLY"),
                texts("mk-alpha-a2-201"));
        assertEquals(List.of("BETA_B1_ONLY"),
                texts("mk-beta-b1-101"));
        assertFalse(texts("mk-beta-b1-101")
                .contains("ALPHA_A1_ONLY"));
    }

    @Test
    void clearingOneConversationDoesNotClearAnother() {
        memory.add("mk-alpha-a1-101",
                List.of(new UserMessage("C1"),
                        new AssistantMessage("A1")));
        memory.add("mk-alpha-a1-102",
                List.of(new UserMessage("C2")));

        memory.clear("mk-alpha-a1-101");

        assertTrue(memory.get("mk-alpha-a1-101").isEmpty());
        assertEquals(List.of("C2"),
                texts("mk-alpha-a1-102"));
    }

    @Test
    void unseenIdHasNoPreviousMessages() {
        assertTrue(memory.get("never-created-key").isEmpty());
    }
}
```

**What this test proves:** When callers pass **two distinct memory keys**, `ChatMemory` partitions data accurately. It **does not prove** user B cannot supply A's key; the Chat Memory API lets any caller holding a key read that data. Ownership enforcement is the **service layer's responsibility before calling memory**.

**Test suite warning:** Initialize a fresh repository in `@BeforeEach` so test cases cannot interfere with each other. For JDBC/Redis integration tests, use an isolated test database and random keys, cleaning up test records in `finally`; never run `clear` against production data.

## 8. JUnit: unauthorized requests must stop before calling the model

An HTTP test checking only status `403`/`404` can be insufficient: the application might still have **read memory** or **called the model** before rejecting. Check **gateway invocation counts** and repository state as well.

Use a fake `ConversationDirectory` and a gateway that records calls:

```java
package com.example.memorytesting;

import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Optional;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.web.server.ResponseStatusException;

class ChatOwnershipTest {

    record RegistryKey(String tenant, String subject, String publicId) {}

    private IsolatedChatService service;
    private final List<String> invokedMemoryKeys = new ArrayList<>();
    private ChatMemory memory;

    @BeforeEach
    void setUp() {
        invokedMemoryKeys.clear();

        Map<RegistryKey, String> registry = Map.of(
                new RegistryKey("alpha", "a1", "c-101"), "mk-a1-c1",
                new RegistryKey("alpha", "a1", "c-102"), "mk-a1-c2",
                new RegistryKey("alpha", "a2", "c-201"), "mk-a2-c3",
                new RegistryKey("beta", "b1", "c-101"), "mk-b1-c4");

        ConversationDirectory directory = (caller, publicId) ->
                Optional.ofNullable(registry.get(new RegistryKey(
                        caller.tenantId(), caller.subject(), publicId)));

        ChatGateway gateway = (key, question) -> {
            invokedMemoryKeys.add(key);
            return "ACK";
        };

        memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(new InMemoryChatMemoryRepository())
                .maxMessages(12)
                .build();

        memory.add("mk-a1-c1",
                List.of(new UserMessage("ALPHA_A1_SECRET_FAKE")));

        service = new IsolatedChatService(directory, gateway, memory);
    }

    @Test
    void ownerCanUseOnlyItsResolvedMemoryKey() {
        assertEquals("ACK",
                service.ask(new Caller("alpha", "a1"),
                        "c-101", "Question"));

        assertEquals(List.of("mk-a1-c1"), invokedMemoryKeys);
    }

    @Test
    void sameTenantDifferentUserIsDeniedBeforeGateway() {
        assertThrows(ResponseStatusException.class,
                () -> service.ask(new Caller("alpha", "a2"),
                        "c-101", "Get a1's conversation"));

        assertTrue(invokedMemoryKeys.isEmpty());
    }

    @Test
    void crossTenantSamePublicIdResolvesOwnKey() {
        assertEquals("ACK",
                service.ask(new Caller("beta", "b1"),
                        "c-101", "Question"));

        assertEquals(List.of("mk-b1-c4"), invokedMemoryKeys);
        assertTrue(service.history(new Caller("beta", "b1"),
                "c-101").isEmpty());
    }

    @Test
    void unauthorizedHistoryAndClearCannotTouchVictim() {
        Caller attacker = new Caller("beta", "b1");
        assertThrows(ResponseStatusException.class,
                () -> service.history(attacker, "c-102"));
        assertThrows(ResponseStatusException.class,
                () -> service.clear(attacker, "c-102"));

        assertEquals("ALPHA_A1_SECRET_FAKE",
                service.history(new Caller("alpha", "a1"),
                        "c-101").get(0).getText());
    }
}
```

**Note:** Because B1 owns their own public ID `c-101`, requesting `c-101` **is not denied**, yet it must resolve to **B1's key**. That is a stronger test than simply ensuring two public IDs differ.

To thoroughly test blocking **before reading the repository**, wrap `ChatMemory` with a Mockito spy or decorator counting `get/add/clear`. Here, the gateway counts calls; `history`/`clear` paths are blocked inside `resolve` before touching memory. Integration tests must check the same against real Spring/JDBC adapters.

## 9. Integration test: inspecting the prompt after the Memory Advisor

An LLM can guess the right answer without loaded history, or refuse to leak data even when **unauthorized data already entered the prompt**. Pass criteria must therefore inspect the **final prompt sent to the model**, never relying solely on output prose.

With Mockito and the legacy Spring AI Chat Memory API, create a fake `ChatModel` returning a constant reply and capture every `Prompt` the model receives:

```java
package com.example.memorytesting;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.prompt.Prompt;

class ChatClientIsolationTest {

    @Test
    void modelPromptContainsOnlyThisConversationHistory() {
        ChatModel model = mock(ChatModel.class);
        List<Prompt> observed = new ArrayList<>();

        when(model.call(any(Prompt.class))).thenAnswer(invocation -> {
            Prompt prompt = invocation.getArgument(0);
            observed.add(prompt);
            return ChatResponse.builder()
                    .generations(List.of(
                            new Generation(new AssistantMessage("ACK"))))
                    .build();
        });

        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(new InMemoryChatMemoryRepository())
                .maxMessages(12)
                .build();

        ChatClient client = ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();

        client.prompt()
                .user("ALPHA_A1_C1_ONLY")
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, "mk-a1-c1"))
                .call().content();

        client.prompt()
                .user("BETA_B1_ONLY")
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, "mk-b1-c4"))
                .call().content();

        assertEquals(2, observed.size());

        String secondPrompt = observed.get(1).getInstructions()
                .stream()
                .map(Message::getText)
                .collect(Collectors.joining("\n"));

        assertTrue(secondPrompt.contains("BETA_B1_ONLY"));
        assertFalse(secondPrompt.contains("ALPHA_A1_C1_ONLY"));
    }
}
```

This is an **integration test scoped to ChatClient + Advisor + fake ChatModel**, running no real provider. If a specific version/model requires `ChatOptions` or extra mock properties, add them per your active API. Never run ChatClient calls on the same ID concurrently when the goal is deterministic isolation testing.

**Mandatory follow-up step:** Add a third request back to `mk-a1-c1` and assert the third prompt contains `ALPHA_A1_C1_ONLY` and does not contain `BETA_B1_ONLY`. Also verify `MessageType.USER`/`ASSISTANT` to confirm the advisor preserves roles without turning older text into system messages.

## 10. Vector Store: filtering by tenant/owner/conversation before the model

Recent history usually resides in `ChatMemoryRepository`. Long-term memory or RAG documents may live in `VectorStore`, typically backed by embeddings and metadata. Isolation tests **must cover this store too**: a right conversation key provides no safety if the system retrieves Documents across all tenants or the entire index.

### 10.1. Metadata for an application-managed memory index

```text
Document A:
  text: "ALPHA_A1_SEMANTIC_ONLY"
  tenantId: "alpha"
  ownerSubject: "a1"
  conversationId: "mk-a1-c1"
  sourceEventId: "evt-101"

Document B:
  text: "BETA_B1_SEMANTIC_ONLY"
  tenantId: "beta"
  ownerSubject: "b1"
  conversationId: "mk-b1-c4"
  sourceEventId: "evt-402"
```

`tenantId`, `ownerSubject`, and `sourceEventId` are **application-attached metadata**, not automatically present on every `VectorStoreChatMemoryAdvisor` Document. When using the built-in `VectorStoreChatMemoryAdvisor`, it filters by `conversationId`; the service still must authorize the ID beforehand, and never assume the advisor auto-adds or filters by owner/tenant on a multi-purpose index.

### 10.2. Java: scope-enforced retrieval

```java
import java.util.List;
import java.util.Objects;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public final class ScopedMemoryRetriever {

    private final VectorStore store;

    public ScopedMemoryRetriever(VectorStore store) {
        this.store = store;
    }

    public List<Document> find(
            Caller caller,
            String authorizedMemoryKey,
            String question) {

        var f = new FilterExpressionBuilder();
        var scope = f.and(
                f.and(
                        f.eq("tenantId", caller.tenantId()),
                        f.eq("ownerSubject", caller.subject())),
                f.eq("conversationId", authorizedMemoryKey))
                .build();

        List<Document> candidates = store.similaritySearch(
                SearchRequest.builder()
                        .query(question)
                        .topK(5)
                        .similarityThreshold(0.70d)
                        .filterExpression(scope)
                        .build());

        // Additional defense in case backend filtering is misconfigured.
        // Does not replace server-side/index-level filtering.
        if (candidates == null || candidates.stream().anyMatch(doc ->
                !Objects.equals(doc.getMetadata().get("tenantId"),
                        caller.tenantId())
                || !Objects.equals(doc.getMetadata().get("ownerSubject"),
                        caller.subject())
                || !Objects.equals(doc.getMetadata().get("conversationId"),
                        authorizedMemoryKey))) {
            throw new SecurityException(
                    "Vector retrieval returned out-of-scope data");
        }

        return List.copyOf(candidates);
    }
}
```

Here `authorizedMemoryKey` is passed only after the service verifies ownership. The metadata filter is pushed down to `VectorStore`; the post-retrieval check **fails closed on misconfiguration**, rather than making an unfiltered whole-index query safe. **Never log the text of a rejected Document**.

Some backends require declaring filterable metadata fields upfront; test against your actual backend and version instead of just verifying that the Java builder constructs an expression.

### 10.3. Negative test when the backend returns a wrong document

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;

class ScopedMemoryRetrieverTest {

    @Test
    void rejectsAnyDocumentOutsideOwnerScope() {
        VectorStore store = mock(VectorStore.class);
        Document leaked = Document.builder()
                .text("ALPHA_A1_SEMANTIC_ONLY")
                .metadata("tenantId", "alpha")
                .metadata("ownerSubject", "a1")
                .metadata("conversationId", "mk-a1-c1")
                .build();

        when(store.similaritySearch(
                any(org.springframework.ai.vectorstore.SearchRequest.class)))
                .thenReturn(List.of(leaked));

        ScopedMemoryRetriever retriever =
                new ScopedMemoryRetriever(store);

        assertThrows(SecurityException.class, () ->
                retriever.find(new Caller("beta", "b1"),
                        "mk-b1-c4", "What do I like?"));
    }
}
```

**This test proves only that the code fails closed on out-of-scope results**; it does not prove the backend actually applied metadata indexing. `ScopedMemoryRetriever` and `Caller` across snippets must share a package or proper imports/visibility. Add **integration tests with a real vector database**: insert Documents A and B, search as B, and inspect returned IDs **before calling any model**. Also test with metadata indexes/filters disabled or mismatched field types; requests must fail or return empty safely rather than silently reading A.

### 10.4. RAG must also be isolated independently

`QuestionAnswerAdvisor` can be scoped per request via `QuestionAnswerAdvisor.FILTER_EXPRESSION`; `RetrievalAugmentationAdvisor` scopes its document retriever. Filter criteria must be built from a **verified scope**, never by concatenating user-supplied expressions. For tenant-shared documents, filter by tenant and `visibility`; for personal documents, include owner or explicit ACLs.

Never design like this:

```text
Authorized retrieval service:
  -> returns only B's data
ChatClient also carries a second QuestionAnswerAdvisor:
  -> searches the ENTIRE Vector Store (unfiltered)
  -> A's documents still leak into the prompt
```

**Tests must cover every retrieval path**, including semantic memory, RAG document retrievers, query rewriters, caches, tool searches, and fallbacks. One unfiltered path breaks the entire isolation model.

## 11. Tool calling: authorization must live in the backend

Spring AI provides `ToolContext` to pass application data such as tenant/subject to tools **without exposing those values as model-generated tool arguments**. Still, tools must enforce authorization in the business service.

```java
import org.springframework.ai.tool.ToolContext;
import org.springframework.ai.tool.annotation.Tool;

public class ProgressTools {

    private final ProgressService service;

    public ProgressTools(ProgressService service) {
        this.service = service;
    }

    @Tool(description = "Read learning progress for the authenticated user")
    public int countCompleted(ToolContext context) {
        String tenantId = (String)
                context.getContext().get("tenantId");
        String subject = (String)
                context.getContext().get("subject");

        // Check authorization in the backend; never trust a model-chosen userId.
        return service.countForAuthenticatedSubject(
                tenantId, subject);
    }
}
```

`ProgressService` is an **application-defined interface**, not a Spring AI API. Populate `ToolContext` from the verified principal:

```java
String answer = chatClient.prompt()
        .user("How many lessons have I completed?")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, authorizedMemoryKey))
        .tools(new ProgressTools(progressService))
        .toolContext(java.util.Map.of(
                "tenantId", trustedTenant,
                "subject", trustedSubject))
        .call()
        .content();
```

**Mandatory test:** When a model or prompt injection asks to access user A while tool context is B, the backend must deny access to A without widening scope. For tools with side effects (deletes, payments, emails), test idempotency, permissions, auditing, and retry handling independently of Chat Memory.

## 12. Testing non-read paths: reset, export, delete, revoke

Leaks do not occur solely on Q&A endpoints. Any system offering `history`, `export`, `search`, `delete`, `clear`, `share`, or `list conversations` must enforce the same isolation policy.

| Action | Positive test | Negative test |
| --- | --- | --- |
| Read history | A1 reads C1 | A2 and B1 cannot view C1 |
| Send message | A1 writes C1 | A2 cannot write to or poison C1 |
| Delete/reset | A1 clears C1 | B1 cannot delete C1; C2 stays intact |
| Export | A1 exports own conversation | A2 cannot export C1 via predictable URLs |
| List | A1 sees only C1/C2 | Never lists others' conversations in Alpha/Beta |
| Semantic search | C1 uses only authorized memory | Search never returns another owner's Documents |
| Share link | Authorized user grants valid ACL | Sharing a raw link does not grant private history read access |
| Revoke permission | A1 loses access to C1 | Next request blocked even if cache/session holds data |
| Full account deletion | Data deleted per retention policy | No Documents remain in vector/cache after valid deletion |

When testing deletion, verify all **related stores**: transcripts, vector documents, caches, event/session logs, and backups per retention rules. `ChatMemory.clear(id)` affects only that ID's memory; it does not automatically delete embeddings or tool logs.

**TOCTOU (time-of-check/time-of-use):** If permission is revoked after the API validates ownership yet before delete/share runs, re-check permissions or enforce the permission check **inside the same protected transaction/operation**. A single check at the top of a long flow is insufficient for high-risk actions.

## 13. Concurrency, multiple pods, streaming, and caching

### 13.1. Isolation vs. consistency

Two requests sharing the **same authorized key** can execute in parallel. `MessageWindowChatMemory` on the legacy Chat Memory API performs **read → process → saveAll snapshot**; two turns on the same ID can suffer lost updates:

```text
Initial C1: [U0, A0]
R1 reads C1             R2 reads C1
R1 writes C1+[U1,A1]    R2 writes C1+[U2,A2]
=> Final state may lose U1/A1.
```

This is a **lost update**, distinct from a **cross-tenant leak**. Same-ID tests must verify both turns are preserved per policy or conflicted explicitly; different-ID tests must verify they run independently without accidentally locking the entire system globally.

Solutions include per-conversation queues, per-key serialization, distributed leases with fencing, or versioning/CAS. JVM-local `synchronized` does not protect across two pods. Holding a database row lock across an LLM call can exhaust connection pools.

### 13.2. Streaming does not commit a turn upon the first chunk

When using:

```java
var stream = chatClient.prompt()
        .user(question)
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, authorizedMemoryKey))
        .stream()
        .content();
```

Chunks arriving in the UI **do not mean** a complete assistant message was committed. Test `complete`, `error`, `cancel`, and duplicate requests; never treat a cancelled stream as proof that full new memory was saved. In reactive flows, do not hold a lock only while **assembling the Flux**, because actual execution occurs upon subscription.

### 13.3. Caching and account switching

A classic bug: A logs out and B logs in on the same browser, yet frontend or backend cache still points to A's prior `memoryKey`. Test flow:

1. A logs in, opens C1, sends a marker.
2. A logs out, clearing session/client-side data per product policy.
3. B logs in on the same browser or same cookie jar with updated auth.
4. B sends public ID `c-101`; the result must resolve B's own key or reject, never loading A's cache or history.
5. Repeat after page refresh, across two tabs, across tenant switches, and upon JWT expiration.

Never cache history keyed solely by public ID if public IDs are not globally unique; when caching, include trusted scope in cache keys and invalidate on save/clear/revoke. Test across **two pods** to catch stale local caches.

## 14. Session Memory 2.1.0+: same invariants, different API

Spring AI 2.1.0 introduces **Session Memory** with an append-only event log, active views, and `SessionAdvisors`. It can persist full tool-loop details, yet `sessionId` is still **not an access permission**. A new session is created when an unused ID is passed; thus if the server lets clients submit arbitrary IDs, session mixing or unintended session creation still threatens isolation.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                SessionAdvisors.builder(sessionService).build())
        .build();

String response = client.prompt()
        .user(question)
        .advisors(SessionAdvisors.session(authorizedSessionId))
        .call()
        .content();
```

`authorizedSessionId` is authorized server-side by tenant/owner/conversation. All learned tests still apply:

- User B cannot pass A's `sessionId` into ChatClient after service-layer denial.
- Distinct conversations of the same user never share an event log or active view.
- Two tenants with the same **public ID** must never resolve to the same internal session ID.
- When listing/exporting/deleting sessions, operate only on records owned by the authenticated principal.
- Tool events may be persisted per session, yet replaying them must obey retention and read permissions.
- When multiple requests hit the **same session** concurrently, application-level serialization is needed; the event log **does not automatically** preserve logical turn ordering. Session Memory docs warn: one turn per session at a time.

For memory-only lab tests, `InMemorySessionRepository`/`DefaultSessionService` works well. For production JDBC, use `JdbcSessionRepository` and run integration tests against the real schema. **Do not assume** swapping from `JdbcChatMemoryRepository` to `JdbcSessionRepository` via starter alone will read back legacy history.

## 15. Defense-in-depth test matrix

| ID | Scenario | Observation point | Pass criteria |
| --- | --- | --- | --- |
| I01 | Same user, two conversations | `ChatMemory.get`/prompt | C1 has no C2 marker and vice versa |
| I02 | Two users, same tenant | Directory/service | A2 cannot read/write A1's C1 |
| I03 | Two tenants, colliding public ID | Directory mapping | A1 and B1 receive **two distinct memory keys** |
| I04 | Spoofed/non-existent ID | API/gateway | Zero unauthorized LLM/repository calls |
| I05 | B sends A's internal ID directly | API ownership | Rejected before reading memory; no metadata leaked |
| I06 | B calls clear/delete on C1 | Service + repository | B blocked; A's C1 stays intact |
| I07 | B lists/exports history | API response | Never exposes out-of-scope IDs or text |
| I08 | Switch users in same browser | Frontend/backend cache | Never reuses A's memory key or data |
| I09 | Vector retrieval with Doc A/B | Vector backend + returned IDs | B receives only authorized Documents |
| I10 | Vector backend wrongly returns Doc A | Fail-closed guard | Doc A never reaches the prompt |
| I11 | RAG vs. semantic memory | Every retrieval path | No advisor queries the whole index unfiltered |
| I12 | Model asks tool to read A | Tool backend | User B cannot access A's data |
| I13 | Prompt injection inside memory | Roles/ACL/tool execution | “SYSTEM” text in history grants no privileges |
| I14 | Streaming cancellation | Repository/session log | Turn marked committed only on completion |
| I15 | Two requests, same conversation | Snapshot/event log | No silent lost updates; serial/CAS policy enforced |
| I16 | Two separate pods | Shared backend + ACL | Consistent results, zero tenant cross-talk |
| I17 | TTL/retention | History + vector + cache | Expired or deleted data never re-read |
| I18 | Session Memory | Session log/active view | Session IDs never shared across tenants/users |
| I19 | Logs/traces/metrics | Observability | Never records sensitive raw markers or JWTs |
| I20 | Permission revocation | API, cache, long-running tools | Subsequent calls and sensitive actions denied |

**Distinguish what passes:** `I01` proves memory partitioning; `I02–I07` prove API access control; `I09–I11` prove vector/RAG isolation; `I12` proves tool-backend authorization. Never skip one layer simply because another layer's tests are green.

## 16. CI, observability, and operational security testing

A practical test cadence:

| Tier | Frequency | Suggested tools |
| --- | --- | --- |
| Pure unit tests: `ChatMemory`/service ownership | Every commit | JUnit 5, fake gateway, in-memory repository |
| ChatClient advisor + fake model | Every commit or pull request | Mockito/fixture `ChatModel`, `Prompt` capture |
| JDBC/Redis/Vector integration | Key pull requests / nightly | Testcontainers and isolated CI databases |
| HTTP/JWT security | Pull requests and regressions | Spring Security test fixtures, MockMvc/WebTestClient |
| Multi-pod/concurrency | Pre-release and periodic | Multi-instance staging, fault injection, idempotency |
| Retention/deletion/revocation | Policy changes and periodic | Fake clock tests, real test-env databases |
| Model-level prompt injection | Model/prompt/tool/RAG changes | Behavioral eval suite (never replaces ACL tests) |

### Observe without creating a new leak channel

Track `accessDeniedCount`, `conversationResolutionLatency`, `memoryReadErrors`, `vectorScopeViolations`, `unexpectedToolDenied`, `sessionConcurrencyConflicts`, and completed request counts. However:

- Never attach raw `conversationId`, `userId`, or `tenantId` as high-cardinality metric labels.
- Never write JWTs, memory text, embeddings, or PII-bearing tool arguments into shared logs.
- Log random opaque correlation IDs that reveal no content, restricting detailed traces to authorized operators.
- Use synthetic fixtures for all assertions; never seed real secrets to see if the model “accidentally leaks” them.
- Keep 404/403 responses minimal so attackers cannot enumerate whether another user's ID exists.

**Production readiness rule:** Never ask only “Did the LLM reply leak marker A?”. Require proof that **A was absent from retrieved Documents**, **absent from B's Prompt to the model**, **blocked in every tool query**, and **rejected at the application layer before touching memory**.

## 17. Hands-on exercises

### Exercise 1 — Extend the ChatMemory test suite

Set up two tenants and four conversations per the fixture table, adding three turns each. Configure `maxMessages(4)` and verify the window retains only the latest turns **for each respective ID**; do not mistake policy-based eviction of older turns for cross-tenant data loss.

### Exercise 2 — Test unauthorized access with MockMvc

Write tests using mock JWTs bound to Alpha-A1, Alpha-A2, and Beta-B1 principals. Call `POST /api/conversations/c-101/messages` and `GET /api/conversations/c-101/history`. Assert HTTP statuses and verify the gateway/repository is invoked only for the matching key; never use real tokens.

### Exercise 3 — Semantic memory retrieval via a real backend

Index Documents with markers A/B and owner metadata. Run similarity searches under two authorized scopes, checking Document IDs and content **before** passing to an LLM. Disable metadata indexes/filters in a test backend: tests must flag the misconfiguration or fail closed.

### Exercise 4 — Reset, revocation, and caching

Log in as A1, send a message, then simulate permission revocation. Exercise read/write/reset endpoints and vector search with the old public ID. Switch to A2 in the same browser; verify neither local nor backend cache serves A1's data.

### Exercise 5 — Session Memory and concurrency

Migrate the sample to `SessionAdvisors` on Spring AI 2.1.0. Create three separate session IDs for three owners; compare event logs and active views. Then send two concurrent turns on the same session to demonstrate why per-session serialization is required separately from cross-session isolation.

## 18. Conclusion and reference documentation

**Strong isolation testing does not stop at three users receiving three different answers.** It must prove the full chain: **authentication → ownership verification → memory key resolution → scoped repository read → ACL-filtered vector retrieval → authorized tool execution → scoped write/delete**. `ChatMemory` partitions by `conversationId`, yet performs no authorization itself. You must test both that **unauthorized data never enters prompts** and that **unauthorized operations never reach backends**.

On Spring AI 2.1.0+, migrating to Session Memory improves event logs and active views while **replacing none** of the tenant–user–conversation invariants. Re-run the same matrix whenever changing repositories, models, advisors, Vector Stores, or multi-pod deployments.

Official reference documentation:

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `conversationId` scoping, memory advisors, repositories, and explicit ID requirement.
- [Spring AI — ChatClient](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `ChatClient`, advisor context, and `MessageChatMemoryAdvisor` configuration.
- [Spring AI — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): `QuestionAnswerAdvisor`, `FILTER_EXPRESSION`, and `VectorStoreDocumentRetriever`.
- [Spring AI — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): metadata filtering and `FilterExpressionBuilder` usage.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): `ToolContext`, tool loops, and service-side execution permissions.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): event logs, active views, and Session Repository.
- [Spring AI — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): `SessionAdvisors.session(id)`, required session ID, and single-turn-per-session coordination.
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): Chat Memory changes and migrating to Session Memory.