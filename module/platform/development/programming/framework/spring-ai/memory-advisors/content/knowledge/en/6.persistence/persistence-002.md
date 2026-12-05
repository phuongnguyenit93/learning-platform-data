# Listing Conversation IDs with findConversationIds

An AI assistant application often has to handle many independent conversations. When you need to inspect which conversations are currently managed by a memory store, Spring AI provides the **`ChatMemoryRepository.findConversationIds()`** method. This method retrieves the **list of conversation IDs** currently present in a repository, enabling the application to inspect stored data, support administrative tasks, or reconcile against a business-layer conversation catalog.

This lesson belongs to the **Persistence** chapter of the **SPRING_AI_MEMORY_ADVISORS** module. Across the module, **ChatMemory** manages conversation messages, **ChatMemoryRepository** handles storage and retrieval, **Advisors** inject history into **ChatClient**, and a **Vector Store** can supplement semantic search. This lesson specifically focuses on *listing conversation identifiers* from a repository: calling the API, understanding the result, verifying the data lifecycle, and enforcing access control when using that list.

> **Key principle:** `findConversationIds()` tells you which conversation IDs exist in a repository. It is not an API that returns full chat contents, does not identify ownership, and does not automatically authorize callers.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Identify the exact component that owns `findConversationIds()`: **ChatMemoryRepository**, rather than confusing it with **ChatMemory** or **ChatClient**.
2. Create an in-memory repository, write messages across multiple conversations, and list IDs in Java.
3. Distinguish listing IDs from retrieving messages by ID, deleting conversations, and performing semantic search.
4. Observe how the ID list changes when creating, updating, or deleting data in a repository.
5. Understand the API's limitations regarding result ordering, pagination, large datasets, and concurrent consistency.
6. Design safe administrative operations while understanding why regular users need a separate **authorization-aware conversation catalog**.

Prerequisites: Java, Spring Boot, `Message` types, and the `conversationId` concept.

## 2. Why List Conversation IDs?

Suppose a programming-tutor application manages three discussion sessions:

| Conversation ID | Sample Content |
|---|---|
| `java-basic-01` | Learning Java syntax |
| `spring-ai-02` | Exploring Spring AI |
| `memory-lab-03` | Experimenting with ChatMemory |

When the assistant processes a specific request, it only needs the ID of the conversation it is authorized to access. However, an administrative tool or an integration test suite may need a broader view: **which IDs currently exist in the repository?** `findConversationIds()` answers that question.

Appropriate use cases include:

- **Setup verification:** confirming that newly created conversations were written to the intended repository.
- **Testing:** comparing the set of IDs before and after adding or deleting messages.
- **Data reconciliation:** detecting discrepancies between the application-managed conversation catalog and currently retained memory data.
- **Controlled operational diagnostics:** observing the ID count and checking connectivity to the storage backend.

Although useful for operations, an ID list can still be sensitive data. IDs may reveal identities, system structure, or the existence of a conversation; therefore, **never expose the global list to regular users**.

## 3. Methods Belonging to ChatMemoryRepository

In Spring AI versions whose repository interface has the following group of methods, the conceptual contract is described as follows:

~~~java
public interface ChatMemoryRepository {

    List<String> findConversationIds();

    List<Message> findByConversationId(String conversationId);

    void saveAll(String conversationId, List<Message> messages);

    void deleteByConversationId(String conversationId);
}
~~~

This snippet illustrates the **API shape for learning**, not an instruction to redefine the interface yourself in a project. In an application, use `org.springframework.ai.chat.memory.ChatMemoryRepository` provided by Spring AI and the dependency matching your version.

| Method | Input | Result / Action | Use Case |
|---|---|---|---|
| `findConversationIds()` | None | `List<String>` containing existing conversation IDs | List IDs |
| `findByConversationId(id)` | A conversation ID | List of `Message` objects for that ID | Inspect history stored in the repository |
| `saveAll(id, messages)` | An ID and a list of messages | Saves the list per repository contract | Used by the storage layer when updating memory |
| `deleteByConversationId(id)` | A conversation ID | Deletes data associated with that ID in the repository | Clean up a conversation's data |

**Do not confuse `findConversationIds()` with `ChatMemory.get(conversationId)`.** The `get` method takes one ID and returns the messages of that specific conversation. By contrast, `findConversationIds()` takes no ID and returns **identifiers** from the store scope the repository points to.

### 3.1. What Is and Is Not Included in the Result?

Example:

~~~text
findConversationIds()
    -> ["java-basic-01", "memory-lab-03", "spring-ai-02"]
~~~

The result consists of **identifier strings**, not `Message` objects, prompt contents, or user details. From the ID list alone, you cannot determine who owns a conversation, how many turns it has, when it was created, whether it is still active, or whether its history was truncated.

Regarding **ordering**, do not write logic that relies on a default order returned by the repository. In-memory and JDBC implementations may traverse data differently; if you need deterministic output in tests, **sort on the application side**. If the repository currently contains no conversations, the expected list is empty.

Do not assume the returned IDs represent every conversation that has ever existed in the application: they are only **the IDs that have data in the queried repository at read time**.

## 4. Data Flow from ChatClient to Repository

~~~mermaid
flowchart TD
    U["User sends question + conversationId"] --> C["ChatClient"]
    C --> A["MessageChatMemoryAdvisor"]
    A <-->|"get/add"| M["ChatMemory<br/>e.g. MessageWindowChatMemory"]
    M <-->|"saveAll / findByConversationId"| R["ChatMemoryRepository"]
    O["Authorized admin operation"] -->|"findConversationIds()"| R
    R -->|"List of IDs"| O
    A --> L["ChatModel"]
    L --> A
    A --> C
~~~

During a conversation flow, the Advisor uses ChatMemory to fetch messages needed for the prompt and save updates accordingly. **Calling `findConversationIds()` is a repository-layer read operation**, not a model call. Therefore, merely listing IDs consumes no tokens and makes no calls to an AI provider API.

The repository can store data in RAM or a database. With JDBC, multiple application instances can share one store; with RAM, each process keeps its own data. The exact same `findConversationIds()` call can return different results across those two configurations because their data scopes and lifecycles differ.

## 5. Hands-On with InMemoryChatMemoryRepository

The small example below **does not require a ChatModel or an API key**. Its goal is to clearly observe IDs being created by writing messages, and then retrieving the ID list from the repository.

### 5.1. Create Memory and Add Two Conversations

Code snippet illustrating the Spring AI 1.x API style:

~~~java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.UserMessage;

public class ConversationIdsDemo {

    public static void main(String[] args) {
        ChatMemoryRepository repository =
                new InMemoryChatMemoryRepository();

        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(10)
                .build();

        memory.add("java-basic-01", List.of(
                new UserMessage("What is an interface in Java?"),
                new AssistantMessage(
                        "An interface describes a contract for implementing classes.")
        ));

        memory.add("spring-ai-02", List.of(
                new UserMessage("What does ChatMemory store?"),
                new AssistantMessage(
                        "ChatMemory manages messages by conversation ID.")
        ));

        List<String> ids = repository.findConversationIds();
        ids.stream().sorted().forEach(System.out::println);
    }
}
~~~

Expected output after **sorting**:

~~~text
java-basic-01
spring-ai-02
~~~

To understand the example accurately:

1. `InMemoryChatMemoryRepository` actually holds the data for those IDs in the Java process's memory.
2. `MessageWindowChatMemory` receives the same repository and enforces the window policy.
3. `memory.add(...)` supplies messages for each conversation ID. The repository is updated via ChatMemory's mechanism.
4. `repository.findConversationIds()` reads the IDs present in that exact repository.
5. `sorted()` is only for stable display; it **does not change** the repository's storage order.

If you accidentally create two separate `InMemoryChatMemoryRepository` instances, write to the first one, and call `findConversationIds()` on the second, the result will not reflect the written data. This is a common cause of "I chatted, yet the ID list is empty" when an application instantiates repositories in multiple places.

### 5.2. Add a New Turn to an Existing Conversation

~~~java
memory.add("java-basic-01", List.of(
        new UserMessage("Give an example of an interface."),
        new AssistantMessage("Example: interface Runnable { void run(); }")
));

List<String> ids = repository.findConversationIds();
ids.stream().sorted().forEach(System.out::println);
~~~

The number of **messages** in `java-basic-01` increases, yet the application is still operating on **the same conversation ID**. `findConversationIds()` serves to retrieve the ID catalog; it does not create a new ID for each Q&A turn.

To inspect the actual contents of that conversation, use a different method:

~~~java
int messageCount =
        repository.findByConversationId("java-basic-01").size();

System.out.println("Message count: " + messageCount);
~~~

Do not call `findConversationIds()` and then load the full contents of every ID just to build a "My Conversations" page. That approach can trigger excessive queries and easily introduce authorization bugs if per-ID ownership is not enforced.

### 5.3. Clear a Conversation and Read the List Again

~~~java
memory.clear("spring-ai-02");

repository.findConversationIds()
        .stream()
        .sorted()
        .forEach(System.out::println);
~~~

With the example's in-memory repository, the expected result after deletion is:

~~~text
java-basic-01
~~~

`ChatMemory.clear(conversationId)` deletes the history managed by ChatMemory for that ID; the corresponding repository operation removes that conversation's messages. This **does not mean** all other data about the conversation in the system disappears: metadata records, backups, logs, audit data, or Vector Store indexes (if any) require separate deletion workflows.

**Observation order:** if data is updated concurrently, a list read immediately after an operation may reflect changes because another request wrote additional messages. In a single-threaded demo, results are more predictable.

## 6. Distinguishing ID Listing from Related Operations

| Need | Appropriate API / Mechanism | Key Point to Remember |
|---|---|---|
| List IDs currently in a memory store | `ChatMemoryRepository.findConversationIds()` | Global list for the repository, not auto-filtered by user |
| Retrieve messages for one ID | `ChatMemory.get(id)` or `repository.findByConversationId(id)` | Must check permission for the ID before reading |
| Append messages in conversation logic | `ChatMemory.add(id, messages)` | Follows the selected implementation's memory policy |
| Clear active history for one ID | `ChatMemory.clear(id)` | Deletes data only in the corresponding memory store |
| Display a user's conversations | Business-layer conversation catalog with tenant/user filtering | Requires metadata, sorting, pagination, and ownership checks |
| Semantically search related documents or notes | Vector Store + data filters | Retrieves by similarity, does not replace an ID catalog |
| Store full transcripts and long-term action history | Dedicated transcript/audit store | Independent of the current context window |

In particular, when using **MessageWindowChatMemory**, the repository may only retain messages remaining within the finite window. Once older messages are evicted, calling `findConversationIds()` will not bring them back. To preserve full history for user downloads, the application needs a transcript store with its own retention policy.

## 7. Integrating findConversationIds into a Spring Boot Application

A clean way to organize this is to declare memory components as Spring Beans and inject the exact repository into an internal service. For example:

### 7.1. Configuring Repository and Memory

~~~java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ChatMemoryConfiguration {

    @Bean
    ChatMemoryRepository chatMemoryRepository() {
        return new InMemoryChatMemoryRepository();
    }

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(20)
                .build();
    }
}
~~~

Both the chat flow and the ID-listing flow must use **the same repository bean** if the goal is to observe the same dataset. Do not create a new repository on every request.

In production deployments with multiple instances or restart durability requirements, you can replace the in-memory repository with a persistent implementation such as JDBC suited to your Spring AI version and database. In that case, configure the datasource, schema, DB access permissions, and migration lifecycle. Do not declare an in-memory bean that duplicates a JDBC bean created by auto-configuration.

### 7.2. Listing Service for Administrative Purposes

~~~java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.stereotype.Service;

@Service
public class MemoryInventoryService {

    private final ChatMemoryRepository repository;

    public MemoryInventoryService(ChatMemoryRepository repository) {
        this.repository = repository;
    }

    // Call only from authorized internal administrative flows.
    public List<String> findAllConversationIds() {
        return repository.findConversationIds()
                .stream()
                .sorted()
                .toList();
    }
}
~~~

Here, `findAllConversationIds()` is only a **wrapper for internal administrative operations**. It does not perform authentication or authorization itself. To expose an administrative endpoint, add server-side authorization checks, controlled access logging, and load limits. Never treat naming a class "Inventory" or "Admin" as a security control.

### 7.3. Combining with ChatClient Without Mixing Responsibilities

In the chat flow, you can connect `ChatMemory` to ChatClient via `MessageChatMemoryAdvisor`:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ChatClientConfiguration {

    @Bean
    ChatClient chatClient(ChatModel model, ChatMemory memory) {
        return ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build()
                )
                .build();
    }
}
~~~

At this point, the **Advisor** uses ChatMemory when handling conversation requests. **MemoryInventoryService** uses ChatMemoryRepository to list IDs. Both flows can share the same data store, yet one serves conversations and the other serves inventory inspection; inventory does not require calling the model.

If the application has multiple ChatModel or ChatMemoryRepository beans, configure precisely which bean is injected into each component. Having multiple model providers does not automatically mean you need multiple memory stores; that is an architectural decision driven by data scope and access control.

## 8. Why Not Use the Raw ID List for a "My Conversations" Screen?

Suppose a service holds conversations for thousands of users. If an application API simply returns `repository.findConversationIds()`, any caller allowed to hit the endpoint could see other users' IDs. **An ID is not an authorization token**, and sometimes the ID itself contains guessable information.

Instead, the application usually needs a business entity such as:

~~~text
Conversation
------------
conversation_id
tenant_id
owner_user_id
title
created_at
updated_at
state
~~~

This is a **suggested application schema**, not a table automatically guaranteed to exist by `ChatMemoryRepository`.

### 8.1. Filtering by Tenant and Owner at the Data Layer

Example query for a user's conversation list screen:

~~~sql
SELECT conversation_id, title, updated_at
FROM conversation
WHERE tenant_id = :tenantId
  AND owner_user_id = :userId
ORDER BY updated_at DESC, conversation_id DESC
LIMIT :pageSize;
~~~

`tenantId` and `userId` must come from **a trusted server-side authentication context**. Never let a client freely pass another `userId` and query all of that person's history.

The example query only illustrates the first page; products with large datasets need resumable pagination—such as a cursor based on `(updated_at, conversation_id)`—and corresponding indexes. This catalog can also store titles, timestamps, and statuses that `findConversationIds()` does not return.

**Before reading contents via `memory.get(id)` or `repository.findByConversationId(id)`, you must verify that the ID belongs to the current user/tenant.** Filtering the list alone is not enough to protect an endpoint that reads content by ID.

### 8.2. What If Data Reconciliation Is Needed?

A properly authorized administrative task can:

1. Fetch IDs currently present in `ChatMemoryRepository`.
2. Compare them against valid IDs in the business catalog.
3. Record mismatched IDs for investigation rather than deleting automatically before understanding the root cause.
4. Check concurrent requests, cleanup schedules, or connection errors before concluding data is orphaned.

Keep in mind differences in **data lifecycle**: the business catalog may retain metadata for closed conversations, whereas the repository only holds currently retained context history. Not every difference between the two ID sets is an error.

## 9. Performance, List Size, and Consistency

`findConversationIds()` is an interface that **returns a list of IDs**, without directly providing `page`, `limit`, `userId`, or date-filter parameters. On a large store, fetching the entire list can increase read latency, database traffic, JVM memory usage, and load more data than needed.

| Scenario | Impact | Recommendation |
|---|---|---|
| Only a few IDs in RAM | Easy to inspect, negligible cost | Use in demos and tests |
| Many IDs on a shared DB | May read many records, consuming resources | Do not call frequently on the main HTTP request path |
| User conversation list screen | Needs chronological sorting, pagination, ownership checks | Query the filtered business catalog |
| Multiple application instances | Each instance's RAM holds a different set of IDs | Use a shared backend if shared history is required |
| Concurrent writes/deletes while listing | List may change between reads | Treat output as a query-time snapshot, per backend consistency semantics |
| Periodic inventory job | Can overload the store if scanned continuously | Throttle frequency, record aggregate metrics, and monitor performance |

If an operation requires **strict consistency between listing IDs and reading messages**, two consecutive calls do not automatically share a snapshot. An ID could be deleted after listing and before you read it. Handle this as mutable state, or design transactions/versioning according to storage capabilities.

### 9.1. How Does the Message Window Affect This?

**MessageWindowChatMemory** only retains a configured number of recent messages, such as 20. Over many turns, older content may be evicted from the repository managed by ChatMemory. Even so, as long as the conversation still has messages, its ID usually continues to appear in the repository list.

After `clear(id)` or `deleteByConversationId(id)`, the repository implementation must delete the corresponding history. For stores with caching, transactions, or replication, verify the actual consistency contract rather than assuming the list updates instantaneously across all instances.

### 9.2. Does the ID Count Equal the Product's Conversation Count?

Not necessarily. `findConversationIds().size()` reflects the number of IDs the repository currently lists, which does not necessarily equal:

- the number of conversations ever created;
- the number of conversations still visible to a given user;
- the number of conversations active today;
- the number of conversations that still have full transcripts;
- the number of conversations authorized for the current identity.

To measure product activity, use a business table or a dedicated analytics system.

## 10. Testing Listing Behavior

Because listing does not depend on text generation by the model, you can write a small unit/integration test **without calling ChatModel**.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.UserMessage;

class ConversationIdListingTest {

    @Test
    void listsConversationsAfterWritingAndDeletingMessages() {
        ChatMemoryRepository repository =
                new InMemoryChatMemoryRepository();
        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(5)
                .build();

        assertThat(repository.findConversationIds()).isEmpty();

        memory.add("conv-a", List.of(new UserMessage("Hello A")));
        memory.add("conv-b", List.of(new UserMessage("Hello B")));
        memory.add("conv-a", List.of(new UserMessage("Next question from A")));

        assertThat(repository.findConversationIds())
                .containsExactlyInAnyOrder("conv-a", "conv-b");

        memory.clear("conv-b");

        assertThat(repository.findConversationIds())
                .containsExactly("conv-a");
    }
}
~~~

The pedagogical value of this test lies in these points:

- Initially, the repository is empty.
- Adding messages to two IDs creates two distinct conversations.
- Adding messages to an existing ID does not create another ID.
- Clearing one conversation does not delete the remaining conversation.
- The first assertion **does not depend on order**, because order should not be assumed from the API.

When running tests against a JDBC repository, initialize the database and schema, isolate test data, and define a post-test cleanup policy. Never allow tests to modify or delete real conversations.

## 11. Common Pitfalls

| Symptom | Possible Cause | How to Investigate |
|---|---|---|
| `findConversationIds()` returns an empty list | No messages written yet; reading the wrong repository; in-memory store restarted | Verify the shared bean and target store |
| List displays in different orders | No default ordering contract | Sort at the application layer or query metadata with `ORDER BY` |
| ID exists, but expected history cannot be read | Window evicted old messages; data changed; missing permission | Check `findByConversationId`, window policy, and ownership |
| An ID disappears from the list after deletion | `clear` / `deleteByConversationId` cleaned up the data | Distinguish memory deletion from metadata/transcript deletion |
| Two instances list different sets | Each instance uses an in-memory repository | Use a shared backend if the business case requires it |
| Endpoint leaks other users' IDs | Returning the global list directly | Restrict to admin authorization, use a tenant/user catalog |
| API slows down when conversation count grows | Gathering all IDs into one list | Use paginated queries at the business layer |
| Listed data changes between two reads | Concurrent writes/deletes occurring | Design snapshot handling and race-condition safeguards |
| Using IDs to infer turn count or AI cost | IDs do not contain message counts or token usage | Collect dedicated metrics |

## 12. Practice Exercises

### Exercise 1 — Observe CRUD Operations

Initialize `InMemoryChatMemoryRepository` with `MessageWindowChatMemory`. Create three conversations **conv-java**, **conv-spring**, and **conv-ai** using `memory.add(...)`. Print the sorted list of IDs; add a second turn to **conv-java**; then clear **conv-spring** and print again.

**Pass criteria:** the ID counts are 3, 3, and 2 respectively; the remaining conversations can still retrieve their messages.

### Exercise 2 — Distinguish the Two APIs

For an ID with three messages, call `repository.findConversationIds()` and `repository.findByConversationId(id)`. Record the return type, number of elements, and the meaning of each element.

**Pass criteria:** explain why a `List<String>` of IDs cannot replace a `List<Message>` of content.

### Exercise 3 — Design an Authorization-Aware List Screen

Suppose the system has two tenants A and B. Create a metadata schema containing `conversation_id`, `tenant_id`, `owner_user_id`, and `updated_at`. Write the query design to fetch only the logged-in user's conversations, limited to one page.

**Pass criteria:** tenant/user come from the server-side authentication session, the list is sorted and paginated, and the content-reading API re-verifies ownership of the ID.

### Exercise 4 — Reconcile After Switching Repositories

In a test environment, compare `findConversationIds()` behavior between RAM and a JDBC repository. Record behavior before/after restart and when two instances write to a shared store.

**Pass criteria:** distinguish process-scoped lifecycle data from persistent data, and do not confuse the memory store with a full transcript.

## 13. Self-Check Questions

1. Does `findConversationIds()` belong to `ChatMemory` or `ChatMemoryRepository`?
2. What information does the `List<String>` return value show, and what information is missing?
3. Why can't `findConversationIds()` be used in place of `findByConversationId(id)`?
4. If an in-memory repository just restarted, what happens to the ID list?
5. If you add a new turn for the same ID, does the ID list gain another element?
6. Why should tests sort explicitly rather than assuming a default order?
7. Why shouldn't a `GET /conversations` endpoint directly return all IDs from the repository?
8. What additional fields should a business conversation catalog store to support "My Conversations"?
9. Why does the number of IDs in the repository not necessarily equal the total number of conversations ever created?
10. What risks arise when scanning the ID list on a very large store or under heavy concurrency?

## 14. Summary

**`ChatMemoryRepository.findConversationIds()`** is a read operation that returns the list of conversation IDs currently present in **a Spring AI memory store**. It is useful for inspecting, testing, and reconciling repository state; the output contains only IDs, not messages, user metadata, or ownership permissions. To retrieve content, use the single-ID method; to update or delete history, use the appropriate ChatMemory or repository operations.

In real systems, separate the ID list used for **internal administration** from the conversation list served to **authenticated users**. The business layer must provide ownership, tenant scoping, titles, timestamps, pagination, and authorization checks before reading history. With large datasets or multiple instances, also consider query performance, repository lifecycle, consistency, and retention/deletion policies. These principles keep context retrieval with ChatMemory, Advisors, and semantic sources like Vector Stores under control.
