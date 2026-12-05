# Reading Messages with findByConversationId

## 1. Lesson Objectives

In a memory-enabled AI assistant, a user may ask sequentially: "I am learning Spring Boot" and then "Suggest the next step". The application needs to know which conversation the previous messages belong to and retrieve them from storage.

In Spring AI, **ChatMemoryRepository** is responsible for storing and retrieving messages by **conversation ID**. The focal method of this lesson is:

~~~java
List<Message> findByConversationId(String conversationId);
~~~

After completing this lesson, you will be able to:

- Distinguish **ChatMemoryRepository** (the storage layer) from **ChatMemory** (the memory management policy) and the **Advisor** (which injects history into `ChatClient` requests).
- Correctly use **findByConversationId** to read the list of **Message** objects for a conversation.
- Create data, read it back, verify ordering, and compare against a conversation with a different ID.
- Understand the relationship between **saveAll**, **findByConversationId**, **deleteByConversationId**, and **findConversationIds**.
- Recognize why data read from the repository may differ from the full history the user has ever seen.
- Design safe read operations in a multi-user application, paying attention to privacy, cost, and consistency.

This lesson belongs to the **Persistence** chapter of the **SPRING_AI_MEMORY_ADVISORS** module. Its main scope is reading persisted data; connecting memory to `ChatClient` and `Vector Store` is shown so you can see where the data will be used.

> **Version note:** The examples use Spring AI 1.x's **ChatMemory/ChatMemoryRepository** API, where `findByConversationId` is explicitly defined. According to current Spring AI documentation, this API is marked deprecated starting in **2.1.0** and is being replaced by **Session Memory**. When starting a new project on a newer version, consult the migration guide rather than assuming both APIs share the exact same contract.

## 2. Where Does ChatMemoryRepository Sit in the Conversation Flow?

A typical flow consists of three layers of responsibility:

~~~mermaid
flowchart TD
    U["User<br/>Sends question + conversation ID"] --> C["ChatClient"]
    C --> A["MessageChatMemoryAdvisor"]
    A --> M["ChatMemory<br/>Manages window/memory strategy"]
    M --> R["ChatMemoryRepository<br/>Saves and reads Message list"]
    R <--> DB[("In-memory / JDBC / other storage")]
    M --> A
    A --> L["Chat Model<br/>Receives context and generates response"]
    L --> A
    A --> C
    C --> U
~~~

**ChatMemoryRepository** provides read and write operations to the data store. It does not decide which history should appear in the prompt and does not call the model itself.

**ChatMemory**, such as `MessageWindowChatMemory`, implements the memory strategy. It can limit the number of retained messages while using the repository to store the result.

**MessageChatMemoryAdvisor** integrates `ChatMemory` into the **ChatClient** call flow. When chatting under the same conversation ID, the Advisor can read history and add it to the model context. Calling `repository.findByConversationId(id)` on its own only **returns data to Java code**; that read operation itself does not make the model remember anything.

### Basic Methods of ChatMemoryRepository

In the Spring AI 1.x API, the interface provides the following operations:

| Method | Return | Meaning |
|---|---|---|
| `findByConversationId(id)` | `List<Message>` | Reads messages belonging to the specified conversation ID |
| `saveAll(id, messages)` | `void` | **Replaces** the entire existing message list for the ID with the supplied list |
| `deleteByConversationId(id)` | `void` | Deletes the messages of the conversation ID |
| `findConversationIds()` | `List<String>` | Lists the conversation IDs managed by the repository |

**Important point:** `saveAll` does not mean "append one new message." In the API contract, it **replaces** the existing messages of the conversation. If you call it yourself with a list containing only the new message, you can lose older history in the repository.

## 3. The Contract of findByConversationId

Signature:

~~~java
List<Message> messages = repository.findByConversationId(conversationId);
~~~

Where:

- **repository**: an object implementing `ChatMemoryRepository`.
- **conversationId**: a `String` identifying the exact conversation to read.
- **messages**: a list of objects implementing `org.springframework.ai.chat.messages.Message`. Common examples are `UserMessage`, `AssistantMessage`, and `SystemMessage`.

This is a **read** operation: it does not generate a model reply, does not append messages, and does not summarize history.

### Conversation ID as the Retrieval Boundary

~~~text
Repository
├─ conversation-id = "java-001"
│  ├─ UserMessage("I am learning Spring Boot")
│  └─ AssistantMessage("Let's start with dependency injection")
└─ conversation-id = "java-002"
   ├─ UserMessage("I am learning PostgreSQL")
   └─ AssistantMessage("Let's start with basic SQL")
~~~

If you call:

~~~java
repository.findByConversationId("java-001");
~~~

then the goal is to read the messages stored under key `java-001`, not the messages of `java-002`.

In a real application, IDs must be bound to an owner on the server side; the repository API **does not authenticate the caller**. If someone knows another conversation's ID, allowing them to pass that ID directly into the repository can leak data.

### What If There Are No Messages Yet?

With `InMemoryChatMemoryRepository`, an unsaved ID returns an empty list. At the business layer, check `isEmpty()` before rendering.

~~~java
List<Message> messages = repository.findByConversationId("no-data-yet");
if (messages.isEmpty()) {
    System.out.println("No messages saved for this conversation yet.");
}
~~~

**An empty list does not prove the ID is valid or that the caller is authorized**; it only indicates that the read returned no messages.

## 4. Hands-On 1: Writing Sample Data and Reading with findByConversationId

To isolate data retrieval from AI model behavior, the first example uses only an in-process repository. No API key, model, or network is needed.

~~~java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

public class RepositoryReadDemo {

    public static void main(String[] args) {
        ChatMemoryRepository repository = new InMemoryChatMemoryRepository();

        String javaConversation = "java-learning-001";
        String sqlConversation = "sql-learning-002";

        // saveAll replaces the entire message list for each ID.
        repository.saveAll(javaConversation, List.of(
            new UserMessage("I am learning Spring Boot."),
            new AssistantMessage("Start by understanding dependency injection."),
            new UserMessage("I study 30 minutes every day.")
        ));

        repository.saveAll(sqlConversation, List.of(
            new UserMessage("I am learning PostgreSQL."),
            new AssistantMessage("We can begin with SELECT.")
        ));

        // Read only the Java conversation's messages.
        List<Message> javaMessages =
            repository.findByConversationId(javaConversation);

        System.out.println("Java message count: " + javaMessages.size());
        for (Message message : javaMessages) {
            System.out.println(message.getMessageType()
                + ": " + message.getText());
        }

        List<Message> sqlMessages =
            repository.findByConversationId(sqlConversation);

        System.out.println("SQL message count: " + sqlMessages.size());
    }
}
~~~

**Expected output** when using `InMemoryChatMemoryRepository` with the data above:

~~~text
Java message count: 3
USER: I am learning Spring Boot.
ASSISTANT: Start by understanding dependency injection.
USER: I study 30 minutes every day.
SQL message count: 2
~~~

What to observe:

1. `findByConversationId(javaConversation)` returns **three** messages saved for the Java ID.
2. The list preserves each **message type** via `getMessageType()` and text content via `getText()`.
3. Reading the SQL ID returns two different messages; sharing one repository does not mix the two conversations.
4. In this example, the Java list does not yet form two complete Q&A turns because the last message is a `UserMessage`. The repository stores **messages**, without requiring every turn to have a full User/Assistant pair.

**Logging caution:** printing full `getText()` values is only appropriate for mock data or learning environments; in real services, content may contain sensitive information.

## 5. Hands-On 2: Distinguishing Read, Replace-Write, and Delete

A common mistake is calling `saveAll` with just one new message and assuming the repository will append it to the old history.

Suppose the repository currently holds three messages for `java-learning-001`; continue with:

~~~java
// Continuing Hands-On 1, using the same repository and javaConversation.
repository.saveAll(javaConversation, List.of(
    new UserMessage("I will switch to learning Java Streams.")
));

List<Message> afterReplace =
    repository.findByConversationId(javaConversation);

System.out.println(afterReplace.size()); // 1
System.out.println(afterReplace.get(0).getText());
// I will switch to learning Java Streams.
~~~

**Why is only one message left?** Because `saveAll` **replaces** the old list with the new list. If you need to append messages under a memory policy, work through **ChatMemory.add(...)** rather than assuming `saveAll` appends.

Delete operation:

~~~java
repository.deleteByConversationId(javaConversation);

List<Message> afterDelete =
    repository.findByConversationId(javaConversation);

System.out.println(afterDelete.isEmpty()); // true with InMemoryChatMemoryRepository
~~~

Some notes:

- `findConversationIds()` is used to retrieve the list of IDs, which does not mean it is a list **safe to show to any user**.
- Reading the message list does not guarantee a **permanent full copy of history**. If `ChatMemory` trimmed messages on save, the repository only holds the data the memory strategy decided to keep.
- Calling `saveAll` from multiple concurrent threads can cause overwrite conflicts due to replacement semantics. The application needs synchronization or version control if concurrent updates to the same ID are allowed.

## 6. Hands-On 3: Reading Data Managed by ChatMemory

In a Spring AI application, messages are typically written through `ChatMemory` rather than manipulating the repository directly. The following example shares one repository between **MessageWindowChatMemory** and inspecting persisted data.

~~~java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

ChatMemoryRepository repository = new InMemoryChatMemoryRepository();

ChatMemory memory = MessageWindowChatMemory.builder()
    .chatMemoryRepository(repository)
    .maxMessages(10)
    .build();

String conversationId = "learning-plan-001";

memory.add(conversationId, List.of(
    new UserMessage("I have 45 minutes to study Java every evening."),
    new AssistantMessage("I will suggest an appropriate plan.")
));

// Read through the memory management interface.
List<Message> viaMemory = memory.get(conversationId);

// Read messages stored in the repository directly.
List<Message> viaRepository =
    repository.findByConversationId(conversationId);

System.out.println("Via ChatMemory: " + viaMemory.size());
System.out.println("Via repository: " + viaRepository.size());
~~~

In this simple example, both reads return two messages. Still, the two APIs have **different meanings**:

| API | Responsibility | When to Use? |
|---|---|---|
| `memory.get(conversationId)` | Reads messages from the perspective of the **memory strategy** | When building model context or memory-driven logic |
| `repository.findByConversationId(conversationId)` | Directly reads the list **stored in the repository** | When inspecting the store or building controlled data-read features |

When using `MessageWindowChatMemory`, older messages may already have been evicted during memory updates. Reading the repository directly **does not bypass the window eviction policy to recover history already deleted from the store**.

For example, an assistant stores messages with `maxMessages(10)` and then chats for hundreds of turns. The returned list may only be the currently retained portion of history, not all hundreds of turns.

## 7. Reading the Repository After Using ChatClient and Advisor

When `ChatClient` is configured with `MessageChatMemoryAdvisor`, the Advisor retrieves and updates messages via the corresponding `ChatMemory`. The repository can still be read after the call to verify what was written.

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;

// Assume chatModel is configured and memory shares the repository from Section 6.
ChatClient client = ChatClient.builder(chatModel)
    .defaultAdvisors(MessageChatMemoryAdvisor.builder(memory).build())
    .build();

String answer = client.prompt()
    .user("How many minutes do I study Java each evening?")
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();

List<Message> saved =
    repository.findByConversationId(conversationId);

System.out.println("Saved message count: " + saved.size());
~~~

Here:

- `ChatClient` sends the new question to the model.
- `MessageChatMemoryAdvisor` uses the **conversation ID** to interact with `ChatMemory`.
- `ChatMemory` uses the configured repository to manage the data.
- `findByConversationId` only **inspects data after the operation**; it does not call the model again.

**Use the same repository and the right conversation ID.** If you instantiate a separate `new InMemoryChatMemoryRepository()` to read after the call, the new instance will not share data with the old repository.

Conversational memory for the model is not the same as a history log used for UI display, auditing, or analytics. If a full record is needed, design a **separate history store** rather than relying on a repository subject to message eviction policies.

## 8. Reading from Process Memory vs. a Persistent Store

The `findByConversationId` method is part of a shared interface. The repository implementation determines where the data comes from.

| Storage Type | Read Characteristics | Suitable Use Case |
|---|---|---|
| `InMemoryChatMemoryRepository` | Reads from RAM of the current process | Demos, exercises, simple experiments |
| `JdbcChatMemoryRepository` | Reads data from a relational database via JDBC | Apps needing durable storage and sharing across restarts |
| Repository using MongoDB, Cassandra, or Neo4j | Reads from the respective store, depending on Spring AI module and version | When the application has already chosen that data technology |

In a RAM repository, creating a new object or restarting the application generally does not restore old conversations. With a persistent database, recovery also depends on connectivity, schema, transactions, data retention policies, and the `ChatMemory` strategy.

**Message ordering matters.** LLMs need to read history in oldest-to-newest order. With `JdbcChatMemoryRepository` in current documentation, messages are retrieved in ascending storage order; however, when switching implementations or writing a custom repository, explicitly verify and maintain the sorting rule.

Additionally, support for storing **tool calls** and specialized message types can vary across repositories and versions. Never conclude "it was saved" solely because the Advisor ran without error. Verify the actual list returned by `findByConversationId` in your application scenario.

## 9. Privacy, Authorization, and Consistency When Reading History

Reading conversation history may look like a simple query operation, yet the data can include emails, phone numbers, internal document excerpts, or user-specific instructions. Therefore, history-reading APIs must enforce strict security boundaries.

### 9.1. Authenticate and Check Ownership Before Reading

Suppose a client sends a request:

~~~http
GET /api/conversations/learning-plan-001/messages
Authorization: Bearer <access-token>
~~~

A sound server-side flow is:

1. Authenticate the caller.
2. Verify that the conversation ID belongs to the user or that the user has access permission.
3. Only when permitted, call `repository.findByConversationId(conversationId)`.
4. Map the data into a display DTO; do not blindly return internal metadata or sensitive content.
5. Enforce result size limits, restrict content logging, and apply retention/deletion policies.

~~~text
Request + authenticated user
    │
    ▼
Check permission on conversation ID
    ├── Unauthorized → Deny access
    └── Authorized
          │
          ▼
repository.findByConversationId(id)
          │
          ▼
Filter fields + return permitted display data
~~~

**Do not treat a conversation ID as a secret access token.** Generating hard-to-guess IDs reduces enumeration risk, but never replaces authorization checks.

### 9.2. Prevent Cross-User Data Mixing

A dangerous bug is sharing a hardcoded ID such as `"default"` across all customers. Different conversations could then read from or write to the same stream. Generate a dedicated ID per conversation, bind it to the server-side identity/session, and verify authorization on every operation.

### 9.3. Observe Data Without Exposing Content

When debugging, prefer logging fields such as message count, message types, properly masked or hashed trace IDs, query duration, and error status. Avoid printing users' full verbatim `Message.getText()` to centralized logs.

If the application stores conversation content in both `ChatMemoryRepository` and a `Vector Store`, clearing history may require also handling embeddings, summaries, caches, or auxiliary records. Deleting from one store does not automatically delete data in other systems.

### 9.4. Reading Data Under Concurrent Requests

Two requests calling `saveAll` on the same ID can cause the later write to overwrite the earlier one's result. Concurrent reads and writes need an appropriate synchronization strategy, especially with streaming tasks or multiple workers updating the same conversation.

Do not assume two consecutive reads always return identical contents while writes or data expiration mechanisms are active.

## 10. Common Errors and How to Verify

| Symptom | Possible Cause | How to Check |
|---|---|---|
| `findByConversationId` returns an empty list | Wrong ID, no data written yet, history deleted, reading a different repository | Match IDs and repository instances; inspect the write path |
| Fewer messages read than expected | `MessageWindowChatMemory` evicted older messages; `saveAll` overwrote history | Inspect `maxMessages`, write calls, and remaining stored data |
| User A's history appears in User B's view | Shared ID or missing authorization check | Generate per-conversation IDs, bind owners, and enforce authorization |
| No data left after restart | Using an in-memory repository | Switch to a persistent repository if required by the business case |
| Incorrect display order | Custom repository does not preserve order, or UI sorts incorrectly | Check oldest-to-newest ordering and timestamp/sequence rules |
| Model forgets despite repository having data | `ChatClient` lacks the right Advisor/ChatMemory/conversation ID | Inspect Advisor configuration and actual prompt payload |

Note: An API returning `List<Message>` does not inherently provide pagination, date filtering, or content search. At large data volumes, you may need an extended repository or a specialized history store to meet business requirements.

## 11. Practice Exercise

Build a small service that writes and reads study history for two different users. No model call is required in the initial steps.

**Requirements:**

1. Create an in-memory `ChatMemoryRepository` and two distinct conversation IDs.
2. Use `saveAll` to store three messages for conversation A and two messages for B.
3. Call `findByConversationId(A)` and `findByConversationId(B)` to verify counts, roles, and that contents are not mixed.
4. Create a new list with one message, call `saveAll(A, newMessages)`, and observe list A change from three down to one message.
5. Call `deleteByConversationId(B)` and check the result of reading B.
6. Connect `MessageWindowChatMemory` to the repository, set a small `maxMessages`, and add multiple messages to compare what `memory.get` and `repository.findByConversationId` read.
7. Simulate User A requesting to read B's ID: add an authorization check before calling the repository.

**Self-check questions**

- What object does `findByConversationId` return? Does that method call `ChatClient` on its own?
- Why can `saveAll(id, List.of(newMessage))` lose older messages?
- Why should `ChatMemoryRepository` not be treated as a guaranteed store of the **entire** transcript when the application uses a message window?
- How can you test that a history-reading API does not leak data between two users?
- In an application that remembers long-term facts with a Vector Store, does reading messages from `ChatMemoryRepository` automatically run a vector query?

## 12. Summary

**`ChatMemoryRepository.findByConversationId(conversationId)` is a read operation returning the `List<Message>` stored for a specific conversation ID.** It helps inspect and retrieve conversation data, but does not manage prompts or supply memory to the model by itself.

In Spring AI, **ChatMemory** handles the message retention strategy, **ChatMemoryRepository** handles storage/retrieval, and **MessageChatMemoryAdvisor** helps `ChatClient` use memory at the right time. `saveAll` replaces the existing list; a window policy can drop older history from the repository. When bringing history-reading features to production, control conversation IDs, access permissions, persistent storage choices, data consistency, cost, and deletion policies.

### References

- [Spring AI 1.1.4 API — ChatMemoryRepository](https://docs.spring.io/spring-ai/docs/1.1.4/api/org/springframework/ai/chat/memory/ChatMemoryRepository.html): signatures and contracts of the four repository methods.
- [Spring AI Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): ChatMemory mechanics, repository, Advisor, storage configuration, and migration guidance to Session Memory in newer versions.
