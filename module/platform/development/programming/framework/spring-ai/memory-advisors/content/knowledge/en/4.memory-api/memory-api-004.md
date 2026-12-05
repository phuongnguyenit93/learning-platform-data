# Clearing a Conversation's Memory with ChatMemory.clear

In an AI assistant supporting multi-turn conversations, users may want to **start over from scratch**, clear old context, or end an exchange session. In Spring AI, the core operation for that need is **ChatMemory.clear(conversationId)**: asking `ChatMemory` to delete the messages currently managed for **a specific conversation ID**.

This lesson is part of the **Memory API** chapter of the **SPRING_AI_MEMORY_ADVISORS** module. After this lesson, you will know how to identify the right conversation ID, clear memory when using `ChatClient` and a Memory Advisor, verify the result with `ChatMemory.get`, avoid affecting other conversations, and understand the limits of clearing with respect to `ChatMemoryRepository`, Vector Stores, privacy, cost, and consistency.

## 1. What Problem Does ChatMemory.clear Solve?

A language model call does not inherently know a user's past questions. A Spring AI application typically attaches a **Memory Advisor** to `ChatClient` to retrieve history from `ChatMemory` and include that history in the new request. `ChatMemory` may use a **ChatMemoryRepository** to store messages in process memory or a database.

When you need to forget a conversation's messages, call:

~~~java
chatMemory.clear(conversationId);
~~~

Here, **conversationId** is the identifier key of the conversation to clear. The expected behavior is that `Message` instances managed under this key are no longer returned by `ChatMemory` in subsequent retrievals.

Illustrative example:

~~~text
Before clear("thread-A"):

thread-A:
  User:      "I am learning Spring AI"
  Assistant: "I will explain in Java"
thread-B:
  User:      "I am learning Kotlin"
  Assistant: "I will use Kotlin examples"

After clear("thread-A"):

thread-A: []
thread-B:
  User:      "I am learning Kotlin"
  Assistant: "I will use Kotlin examples"
~~~

**Core point:** `clear` is called with **a single conversation ID**. It does not mean “delete all conversations of all users”, and it is not a prompt command telling the model to forget on its own.

### Distinguishing Operations in ChatMemory

| API | Purpose | Typical Effect |
| --- | --- | --- |
| **add(conversationId, messages)** | Adds messages to a conversation's memory. | New `Message` objects may appear when retrieving history, depending on the window policy. |
| **get(conversationId)** | Retrieves the messages `ChatMemory` currently manages for that conversation. | Used to inject context into the Prompt; does not mean querying the entire permanently stored transcript. |
| **clear(conversationId)** | Deletes the messages currently managed for that conversation. | Subsequent turns no longer receive the deleted messages from this `ChatMemory`. |

**ChatMemory** is the memory-layer interface; **ChatMemoryRepository** is the storage layer that a `ChatMemory` implementation may use. Applications should invoke operations through `ChatMemory` to stay consistent with the abstraction and policy in use, rather than manually deleting database rows and assuming all copies/memory state are synchronized.

## 2. Where clear Fits in the Conversation Lifecycle

Imagine an application using `ChatClient` with `MessageChatMemoryAdvisor`. During the first two turns, the Advisor loads prior `Message` instances and records each Q&A turn. When the user selects “Clear context”, the application calls `ChatMemory.clear` with the **exact same ID the Advisor uses**.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant API as Application
    participant M as ChatMemory
    participant R as ChatMemoryRepository
    participant A as Memory Advisor
    participant L as ChatModel

    U->>API: Request to clear context of thread-A
    API->>API: Authenticate and authorize thread-A
    API->>M: clear("thread-A")
    M->>R: Delete messages for thread-A
    R-->>M: Deletion complete
    M-->>API: Complete
    API-->>U: Conversation memory refreshed
    U->>API: New question in thread-A
    API->>A: New Prompt + conversationId thread-A
    A->>M: get("thread-A")
    M->>R: Read remaining history
    R-->>M: No prior messages
    M-->>A: []
    A->>L: New request without deleted history
    L-->>A: Answer
    A-->>API: Result and update new memory
    API-->>U: Answer
~~~

The diagram depicts the **conceptual** flow when there are no concurrent in-flight requests. Details of message write ordering or retrieval behavior vary by Advisor and Spring AI version. In particular, the application must handle older in-flight requests separately if it needs to guarantee that after clearing, no old messages will be written back.

There are three boundaries to distinguish:

1. **Clearing memory managed by ChatMemory:** the history returned by `ChatMemory.get(conversationId)` changes.
2. **Changing future Prompts sent to the model:** the Memory Advisor will no longer re-add the deleted `Message` instances from that `ChatMemory` source.
3. **Deleting all copies of the data:** this is a broader problem, because transcripts, logs, backups, data already sent to model providers, or Vector Stores may be managed separately.

Behavior in item 1 does not automatically guarantee item 3.

## 3. Minimal Example: Add, Read, Clear, and Read Again

To practice without calling a model API, you can use **MessageWindowChatMemory** and **InMemoryChatMemoryRepository**. The snippet below illustrates the common API in Spring AI 1.x; align dependencies with your application's Spring AI version.

~~~java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.UserMessage;

public class ClearMemoryDemo {

    public static void main(String[] args) {
        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(new InMemoryChatMemoryRepository())
                .maxMessages(10)
                .build();

        String threadA = "thread-A";
        String threadB = "thread-B";

        memory.add(threadA, List.of(
                new UserMessage("I am learning Spring AI in Java.")
        ));
        memory.add(threadB, List.of(
                new UserMessage("I am learning Kotlin.")
        ));

        System.out.println(memory.get(threadA).size()); // 1
        System.out.println(memory.get(threadB).size()); // 1

        memory.clear(threadA);

        System.out.println(memory.get(threadA).isEmpty()); // true
        System.out.println(memory.get(threadB).size());    // 1
    }
}
~~~

In this example:

- The two keys `threadA` and `threadB` represent two separate conversations.
- After calling `clear(threadA)`, the list of `Message` instances for A managed by `ChatMemory` becomes empty.
- The `Message` instances for `threadB` remain, because the clear operation targeted A's ID.

This is a check at the `ChatMemory` layer. It does not confirm that data has vanished from every auxiliary system. `InMemoryChatMemoryRepository` is suitable for demos, but does not persist across process restarts.

### What Happens If clear Is Called Repeatedly?

With a standard `ChatMemory` implementation, clearing an already empty conversation leaves retrieval results empty. This property is useful when an application retries a clear request. Even so, when using a custom repository, verify how the implementation handles missing records and reports errors.

### When Should You Use clear Instead of Waiting for the Window to Evict Messages?

`MessageWindowChatMemory` limits the **count of recent Messages**. Gradual eviction of older `Message` objects is a policy for maintaining short-term context; `clear` is an **intentional action to erase all currently managed memory for a conversation ID**, even when the window still holds many messages.

The two mechanisms serve different goals. For instance, a user who wants to start fresh right after discussing sensitive information should not have to send enough filler questions just to push old data out of the window.

## 4. Calling clear in an Application with ChatClient and Memory Advisor

A simple configuration connecting **ChatClient → MessageChatMemoryAdvisor → ChatMemory → Repository** looks like this:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MemoryConfig {

    @Bean
    ChatMemory chatMemory() {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(new InMemoryChatMemoryRepository())
                .maxMessages(20)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatModel model, ChatMemory chatMemory) {
        return ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(chatMemory).build()
                )
                .build();
    }
}
~~~

The `ChatMemory` object in the bean above **must be the same logical memory** that the Advisor uses when processing requests. If the application creates a separate `ChatMemory` instance to call `clear`, clearing may not affect the source the Advisor reads from, especially when repositories do not share data.

A service can use both `ChatMemory` and `ChatClient`:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
public class ConversationService {

    private final ChatClient chatClient;
    private final ChatMemory chatMemory;

    public ConversationService(
            ChatClient chatClient,
            ChatMemory chatMemory
    ) {
        this.chatClient = chatClient;
        this.chatMemory = chatMemory;
    }

    public String ask(String conversationId, String question) {
        return chatClient.prompt()
                .user(question)
                .advisors(spec -> spec.param(
                        ChatMemory.CONVERSATION_ID,
                        conversationId
                ))
                .call()
                .content();
    }

    public void clearConversation(String conversationId) {
        chatMemory.clear(conversationId);
    }
}
~~~

The most important point in this snippet is that `ask` and `clearConversation` use **the exact same `conversationId` string**. If Q&A calls use `"user42:thread9"` while the clear operation uses `"thread9"`, the two keys differ and the actual history may remain intact.

### Manual Verification Flow

Assuming the application has configured `ChatModel` and the beans above:

~~~java
String conversationId = "user42:thread9";

service.ask(conversationId,
        "I want all examples to use Java.");

service.ask(conversationId,
        "Which programming language do I want to use?");

service.clearConversation(conversationId);

String afterClear = service.ask(conversationId,
        "Which programming language did I just request?");
~~~

The final call occurs after `clear`. **The Memory Advisor no longer has prior history to fetch from `ChatMemory` for this `conversationId`**. However, do not verify success merely by expecting the model to output a specific phrase: the model might guess the language, or get information from a system prompt, a Vector Store, or other context sources. A reliable check must inspect the memory layer using `ChatMemory.get(conversationId)` right after `clear`, before sending a new turn.

## 5. Conversation ID and Deletion Permissions: Avoiding Accidental Clears

**`conversationId` is a data key, not proof of access permission.** If a client is allowed to pass another user's arbitrary ID, an attacker could erase history outside their scope even though `ChatMemory.clear` works strictly as specified by the API.

An application design needs to:

1. Obtain user and tenant identity from an **authenticated** source.
2. Verify that the user has permission for the target thread.
3. Build a `conversationId` **consistent** with the ID used when calling `ChatClient`.
4. Only then call `ChatMemory.clear(conversationId)`.

Example using a REST endpoint. **ThreadAccessService** here is a business authorization service that the application must implement itself:

~~~java
import java.util.UUID;

import org.springframework.http.HttpStatus;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/threads")
public class ThreadMemoryController {

    private final ConversationService conversationService;
    private final ThreadAccessService threadAccessService;

    public ThreadMemoryController(
            ConversationService conversationService,
            ThreadAccessService threadAccessService
    ) {
        this.conversationService = conversationService;
        this.threadAccessService = threadAccessService;
    }

    @DeleteMapping("/{threadId}/memory")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void clearMemory(
            @PathVariable UUID threadId,
            Authentication authentication
    ) {
        String userId = authentication.getName();

        // Must throw an error if the user is not permitted to clear the thread's memory.
        threadAccessService.assertCanClearMemory(userId, threadId);

        // The same ID-construction rule must be used when calling ChatClient.
        String conversationId = userId + ":" + threadId;
        conversationService.clearConversation(conversationId);
    }
}
~~~

This endpoint illustrates authentication and authorization; to compile the project you need Spring Web, Spring Security dependencies, and a `ThreadAccessService` implementation. In multi-tenant systems or shared conversations, the ID-construction rule must match the application's ownership model (typically including a server-managed tenant ID and thread ID), avoiding arbitrary concatenation of unvalidated inputs.

**Returning HTTP 204** should only happen after the clear method completes without errors. However, this response only represents the scope of the memory-clearing operation; it does not certify that every copy in logs, transcript stores, vectors, or backups has been destroyed.

### Are “Refresh Context” and “Delete Conversation” the Same?

Not necessarily. In a product, the two buttons can carry different meanings:

| Product Action | What Must Be Handled |
| --- | --- |
| **Refresh conversation memory** | `ChatMemory.clear` on the right conversation ID; keep the thread and allow continuing the chat without the cleared history. |
| **Start a new conversation** | Generate a new conversation ID; depending on business rules, optionally retain the old thread's memory so the user can return to it. |
| **Delete visible chat history** | Delete the transcript used by the UI; if the chatbot also has `ChatMemory`, synchronize with product policy. |
| **Personal data deletion request** | Identify and process related data across every authorized store, including transcripts, `ChatMemory`, Vector Stores, and other copies per policy. |

Do not map all of these actions to a single `clear` call and claim everything everywhere has been deleted.

## 6. How Does Clearing Affect ChatMemoryRepository?

When using `MessageWindowChatMemory`, `ChatMemory` typically delegates storing and retrieving `Message` objects to `ChatMemoryRepository`. Calling `clear` is an operation at the `ChatMemory` layer; the underlying layer must perform deletion according to its backend.

| Storage Type | Expected Effect of clear | What to Verify |
| --- | --- | --- |
| **InMemoryChatMemoryRepository** | Removes messages associated with the conversation ID in the process using that repository. | How many instances exist, and do instances share data? |
| **JDBC-backed repository** | Updates/deletes the ID's messages in the relational store per its implementation. | Transactions, connection failures, caches, durability, and access permissions. |
| **Custom repository** | Behavior depends on how the storage contract is implemented. | Does it delete the right ID scope and handle retries, concurrency, replicas, and TTL? |

In a multi-instance environment, calling `clear` on an **in-memory** repository in one instance cannot make other instances forget the history they hold locally. A shared database provides better consistency, though it does not automatically clear all caches or cancel in-flight requests.

When you need to know when data is physically deleted, examine the backend mechanism: whether the transaction has committed, whether replicas or caches exist, how long data stays in transaction logs or backups, and what retention policies apply. **ChatMemory.clear does not guarantee simultaneous physical erasure across every storage layer.**

## 7. Tricky Scenario: Clearing While Another Request Is Still Running

This is an important issue when a chatbot handles requests asynchronously or via streaming.

Suppose within the same `thread-A` there are two operations:

- **Request A:** begins calling the model; the Advisor has already read the old history, but the model has not finished responding.
- **Request B:** the user clicks “Clear memory”, and the application calls `clear("thread-A")`.

If request A completes **after** B has cleared, the Advisor may write turn A back into `ChatMemory`. As a result, history reappears even though B succeeded at the time `clear` was called.

~~~mermaid
sequenceDiagram
    autonumber
    participant A as In-flight Request A
    participant M as ChatMemory
    participant B as Clear Request B
    participant L as ChatModel

    A->>M: get("thread-A")
    M-->>A: Prior history
    A->>L: Call model with old history
    B->>M: clear("thread-A")
    M-->>B: Done, memory is now empty
    L-->>A: Response for request A
    A->>M: add("thread-A", turn A)
    Note over M: Conversation has Messages again
~~~

This is an application-lifecycle **race condition**; a successful `clear` call does not mean in-flight model calls or the `Message` objects they hold in local memory have been canceled.

Strategies to consider:

- **Per-conversation-ID serialization:** Q&A and clear requests on the same thread are coordinated within a logical task queue. When `clear` takes its turn, no older operation writes after it.
- **Conversation epoch/version:** each clear increments a version; an older turn's response is only written if its starting version still matches the current version.
- **Canceling/discarding in-flight results:** if business rules require “instant clear”, the application can cancel streaming or reject writes from tasks belonging to older generations.

In distributed environments, an in-JVM lock may not suffice. Design an appropriate cross-instance consistency mechanism. In particular, if using versioning, **checking the version and writing** must be properly guarded to avoid a race window between checking and writing.

### Clear and Already-Dispatched Model Calls

If a Prompt containing old history **has already been sent to the model** before `clear` is invoked, deleting at the repository cannot retract data from the in-flight call. Model provider data policies and request cancellation mechanisms are a separate scope, managed at the provider integration layer.

## 8. ChatMemory.clear Does Not Automatically Clear the Vector Store

In this module, `ChatMemory` can be combined with a **Vector Store** to retrieve long-term context by semantic meaning. These are two data sources with different purposes:

- **ChatMemory:** manages the `Message` instances of a conversation ID, typically prioritizing the most recent turns.
- **Vector Store:** stores embeddings and content/metadata for semantic retrieval. Relevant information may originate from long ago, outside the current window.

For example, a user once said “I like Java examples” and the system saved that preference into a Vector Store as a long-term memory. When the user calls `clear("thread-A")`, `thread-A`'s `Message` list in `ChatMemory` may become empty, yet semantic queries can still find the old preference.

~~~mermaid
flowchart TD
    U["User requests clearing thread-A"] --> API["Application authenticates and authorizes"]
    API --> C["ChatMemory.clear(thread-A)"]
    C --> R[("ChatMemoryRepository")]
    API -. "If policy requires additional deletion" .-> D["Data management service"]
    D --> T[("Transcript store")]
    D --> V[("Vector Store")]
    D --> O[("Copies/logs per policy")]
~~~

**Do not equate clearing ChatMemory with erasing semantic memory.** If the product supports “delete all conversation data”, you must know which documents/vectors belong to which thread or user, apply authorization filters, and delete within a controlled ID/scope. Never wipe the entire Vector Store or other threads' data for a request targeting a single conversation.

Metadata such as tenant, user, thread, creation timestamp, and extraction source helps scope records when updating or deleting. Still, access permissions must be checked at the business layer before querying or deleting.

## 9. Privacy, Cost, and Data Retention

Clearing memory directly affects what data can be injected into Prompts on subsequent turns. Thus, this feature impacts both user experience and privacy.

**Proper scoping:** never let clients specify an arbitrary `conversationId` and invoke `clear`. Check the authenticated user/tenant and thread ownership; log operational outcomes at the required level without logging sensitive data verbatim.

**Retention and deletion:** if the system has a durable `ChatMemoryRepository`, transcripts, backups, logs, and a Vector Store, distinguish emptying context from broader data-deletion requests. Retention periods and deletion mechanisms should be documented per store.

**Cost:** after `clear`, new turns usually have fewer historical `Message` items, which can save Prompt tokens. However, `clear` does not remove retrieved documents or fixed `SystemMessage` instructions; costs may not drop significantly if those sources dominate the Prompt.

**Consistency:** a user seeing an empty history UI while the Advisor still reads old `Message` data is a UX bug and a potential privacy risk. Define the source of truth and synchronize across the UI, transcripts, model memory, and deletion workflows.

## 10. Testing the Clear Operation

The most important test is **clearing one conversation while leaving another intact**. You can write a unit test using an in-memory repository without calling `ChatModel`.

~~~java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.UserMessage;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ChatMemoryClearTest {

    @Test
    void clearRemovesOnlyMessagesOfTargetConversation() {
        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(new InMemoryChatMemoryRepository())
                .maxMessages(20)
                .build();

        String target = "tenant-1:user-7:thread-A";
        String another = "tenant-1:user-7:thread-B";

        memory.add(target, List.of(new UserMessage("Information for A")));
        memory.add(another, List.of(new UserMessage("Information for B")));

        memory.clear(target);

        assertTrue(memory.get(target).isEmpty());
        assertEquals(1, memory.get(another).size());
    }

    @Test
    void clearLeavesConversationEmptyOnRepeatedCalls() {
        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(new InMemoryChatMemoryRepository())
                .build();

        String conversationId = "thread-empty";
        memory.clear(conversationId);
        memory.clear(conversationId);

        assertTrue(memory.get(conversationId).isEmpty());
    }
}
~~~

The tests above verify the contract with an in-memory implementation under sequential execution. They do not verify durable persistence, cross-instance clearing, or race conditions. Those aspects should be tested further with integration tests against the actual repository and deployment environment.

### Cases to Test Separately

| Scenario | What to Verify |
| --- | --- |
| Clear thread A while thread B coexists | A is empty; B retains its data intact. |
| Send a new question after clear | Advisor loads only remaining memory and the new `Message`, not the cleared `Message` instances. |
| Call clear multiple times | Produces no extra `Message` instances and raises no unnecessary errors per the implementation contract. |
| User lacks permission for thread | Rejected before calling `clear`; thread data remains unchanged. |
| Two concurrent requests, one is clear | No older operation writes history back after the committed clear point promised by the product. |
| Backend repository failure | Does not report a successful deletion when storage fails. |
| Vector Store / transcripts also exist | Each store is handled according to its defined scope and deletion policy. |

## 11. Diagnosing Common Errors

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Called `clear`, yet bot still remembers old content | ID passed to `clear` differs from ID used by Advisor; content exists in another source. | Compare normalized conversation IDs, inspect `ChatMemory.get` after `clear`, and trace all Advisors. |
| Memory only lost on one instance | Separate in-memory repositories per instance. | Use a shared backend or architecture-appropriate synchronization. |
| Clearing one thread wipes another thread's history | Reusing a shared conversation ID or malformed key construction. | Design IDs isolated by user/tenant/thread; test partitioning. |
| History reappears right after clearing | In-flight old request finishes and writes `Message` after `clear`. | Sequential coordination, epoch versioning, or canceling/discarding stale writes. |
| UI is empty, yet Advisor still has history | Cleared only the UI-side transcript. | Synchronize deletion with the thread's `ChatMemory`. |
| `ChatMemory` is empty, yet semantic retrieval remembers | Vector Store retains previously saved memories. | Define a long-term memory deletion policy and delete by ID with authorization checks. |
| `clear` fails when using JDBC | Connection, transaction, schema, or write permission errors. | Check repository errors and report success only after completion. |
| Cleared, yet old system instructions still appear | Instructions are a `SystemMessage`/fixed setup recreated on every request. | Distinguish system configuration from conversation memory; `clear` does not alter the system prompt. |

### A Misconception to Avoid

If the user asks “Do you still remember I like Java?” immediately after clearing, the model might still answer “Java” by guessing or from information inside the current question itself. That is not proof that `clear` failed. Inspect the **actual history retrieved from `ChatMemory`** and the **Prompt sent to the model**, using observability mechanisms that protect sensitive data.

## 12. Comprehensive Practice Exercise

Build a “Refresh context” feature for a Spring AI chatbot using `ChatClient` and `MessageChatMemoryAdvisor`:

1. Create two distinct conversation IDs using the same `ChatMemoryRepository`.
2. Send at least two Q&A turns to each conversation, ensuring `Message` instances are saved via the Advisor.
3. Call `clear` for the first conversation's ID and read back `ChatMemory.get` for both IDs.
4. Ask another question in the first conversation and observe that old `Message` instances from that thread are no longer retrieved from `ChatMemory`.
5. Attempt the clear operation when the user lacks permission for the thread and verify the application rejects the request.
6. If a Vector Store is used for semantic memory, document a separate deletion strategy: which memories belong to the thread, which belong to the user, and which remain after “Refresh context”.
7. Simulate two concurrent requests on the same thread—one calling the model and one clearing—and evaluate whether protection against late `Message` writes is needed.

### Self-Assessment Questions

1. What parameter does `ChatMemory.clear` require and why is it critical in multi-user systems?
2. After `clear`, what result is `ChatMemory.get(conversationId)` expected to return when there are no concurrent writes?
3. Does switching `ChatMemoryRepository` from in-memory to JDBC change how `ChatMemory.clear` is called? What operational concerns still need attention?
4. Why does deleting `Message` instances in `ChatMemory` not mean embeddings in a Vector Store are deleted?
5. If `ChatClient` and the `clear` operation use two different `ChatMemory` beans, what can happen?
6. Why can an incomplete model request cause memory to be written back after `clear`?
7. Does a “Start new chat” button necessarily have to call `clear` on the old thread?
8. What permissions must be verified before allowing a conversation's memory to be cleared?
9. Why does reducing the `Message` count after `clear` only partially reduce token costs?
10. How can you reliably verify that clearing succeeded without relying on a coincidental model response?

**Conclusion:** `ChatMemory.clear(conversationId)` is the direct API for emptying the memory of **a single conversation** within the scope managed by `ChatMemory`. For the chatbot to behave as expected, use the exact same conversation ID as `ChatClient`'s Memory Advisor, check permissions before clearing, verify with `ChatMemory.get`, handle concurrent requests, and separate memory clearing from deleting transcripts, Vector Stores, or any other data copies.
