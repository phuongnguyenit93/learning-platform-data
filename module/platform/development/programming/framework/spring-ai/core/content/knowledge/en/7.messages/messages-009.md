# Distinguishing Resending History from Automatic Chat Memory

A large language model (LLM) typically processes each request based only on the content sent in that specific call. If a user asks a follow-up like “what about the second option?”, the model can only understand what the question refers to when the application supplies the necessary context. Spring AI supports two common approaches: the application manually loads and resends conversation history in each `Prompt`, or it uses chat memory combined with an advisor to automatically retrieve and update history for each conversation.

Both approaches rely on conversation data stored outside the model. The memory mechanism reduces history-management boilerplate at the model-call layer, but it does not make the model inherently remember every conversation, automatically know the user's identity, or replace the application's data retention policy.

## 1. Why Maintain Conversation History?

A chat call usually consists of messages with different roles, such as `SystemMessage`, `UserMessage`, and `AssistantMessage`. Each time the model is called, the application sends a prompt containing the relevant messages. After returning an answer, the model does not retain state from that request for the next request by default.

For example:

```text
Turn 1
User: I want to plan learning Spring AI over 4 weeks.
Assistant: We can divide it into fundamentals, prompts, memory, and provider integration.

Turn 2
User: Tell me more about the second week.
```

If only Turn 2's message is sent, the model has no idea which plan “the second week” belongs to. The application must resend some or all relevant history, or use a memory management component to do so.

In Spring AI, APIs such as `ChatModel`, `Prompt`, `ChatResponse`, and `ChatClient` handle building requests and reading responses. Retaining history is the responsibility of the application or the `ChatMemory` mechanism configured in the model call pipeline.

## 2. First Approach: Application Manually Resends History

In this approach, the application stores messages for each conversation in a database or another data store. When a new question arrives, the application loads the history, selects the needed messages, appends the current question, and sends a new `Prompt` to the model.

Processing flow:

```text
User sends a new question
          |
          v
Application determines conversationId and access permissions
          |
          v
Load history from ConversationHistoryStore
          |
          v
Select system message + relevant history + new question
          |
          v
ChatModel.call(Prompt)
          |
          v
Receive ChatResponse and extract answer
          |
          v
Save UserMessage + AssistantMessage to history store
          |
          v
Return answer to the user
```

### 2.1. Example with `ChatModel` and `Prompt`

The following example clearly illustrates the application managing history itself. `ConversationHistoryStore` is an application-defined interface; its implementation can use JDBC, MongoDB, Redis, or another appropriate store.

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;

public class ManualConversationService {

    private final ChatModel chatModel;
    private final ConversationHistoryStore historyStore;

    public ManualConversationService(
            ChatModel chatModel,
            ConversationHistoryStore historyStore) {
        this.chatModel = chatModel;
        this.historyStore = historyStore;
    }

    public String ask(String conversationId, String question) {
        List<Message> messages = new ArrayList<>();
        messages.add(new SystemMessage(
                "You are a Spring AI technical assistant. Answer clearly in English."));
        messages.addAll(historyStore.load(conversationId));
        messages.add(new UserMessage(question));

        ChatResponse response = chatModel.call(new Prompt(messages));
        String answer = response.getResult().getOutput().getText();

        historyStore.append(conversationId, List.of(
                new UserMessage(question),
                new AssistantMessage(answer)));

        return answer;
    }
}

interface ConversationHistoryStore {
    List<Message> load(String conversationId);

    void append(String conversationId, List<Message> messages);
}
```

This is a structural service example; you need to implement `ConversationHistoryStore`, verify conversation access permissions, and handle persistence errors according to application requirements. If the model call fails, the example does not save an incomplete message pair. High-durability systems can save the user turn in a `PENDING` state and then update it to `COMPLETED` or `FAILED` for recovery and duplicate prevention on retries.

### 2.2. What Is the Application Responsible For?

When manually resending history, the application controls the entire message lifecycle:

- Creating and validating `conversationId`.
- Persisting user messages and assistant answers.
- Preserving proper message ordering and roles.
- Choosing how many historical turns to send in the prompt.
- Truncating or summarizing history when approaching token limits.
- Preventing duplicate saves when requests are retried.
- Synchronizing concurrent requests within the same conversation.
- Enforcing retention periods, deletion policies, and access controls.

The advantage is explicit control over data and context construction. The application can blend history with business data, fetch only required turns, or vary policies by conversation type. In exchange, history-management logic and edge-case error handling must be designed, tested, and operated.

## 3. Second Approach: Using ChatMemory and an Advisor

Spring AI provides the `ChatMemory` abstraction to store and retrieve conversation messages. When pairing `MessageChatMemoryAdvisor` with `ChatClient`, the advisor can load prior messages into the request context and update memory around the model call.

In this approach, the application still must supply the conversation identifier. The advisor needs to know which conversation the history belongs to; if the right conversation ID is not passed, turns may not be grouped into the intended conversation.

Conceptual flow:

```text
User sends question + conversationId
          |
          v
ChatClient receives prompt and advisor parameters
          |
          v
MessageChatMemoryAdvisor reads ChatMemory
          |
          v
ChatMemoryRepository loads messages by conversationId
          |
          v
Advisor injects history into the request
          |
          v
ChatModel processes the prompt
          |
          v
Advisor updates messages in ChatMemoryRepository
          |
          v
ChatClient returns content to the application
```

### 3.1. Creating `MessageWindowChatMemory`

`MessageWindowChatMemory` is a `ChatMemory` implementation that retains a sliding window of the most recent messages up to a configured limit. For example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;

@Configuration
public class ChatMemoryConfiguration {

    @Bean
    ChatMemory chatMemory() {
        return MessageWindowChatMemory.builder()
                .maxMessages(20)
                .build();
    }
}
```

This configuration uses the implementation's default repository for the corresponding Spring AI version. For production environments, choose a repository with appropriate durability and shared access rather than defaulting to in-process memory. Verify the exact API and dependencies for the Spring AI release used in your project.

### 3.2. Attaching the Memory Advisor to `ChatClient`

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;

@Configuration
public class AssistantClientConfiguration {

    @Bean
    ChatClient assistantChatClient(
            ChatClient.Builder builder,
            ChatMemory chatMemory) {
        return builder
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(chatMemory).build())
                .build();
    }
}
```

The advisor is attached to `ChatClient` by default. Every call passes through this advisor; the application does not need to write boilerplate to load history and append messages into a `Prompt` for standard flows.

### 3.3. Passing the Conversation ID per Request

When calling the client, pass `ChatMemory.CONVERSATION_ID` so the advisor reads and updates the right conversation:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
public class MemoryConversationService {

    private final ChatClient chatClient;

    public MemoryConversationService(ChatClient assistantChatClient) {
        this.chatClient = assistantChatClient;
    }

    public String ask(String conversationId, String question) {
        return chatClient.prompt()
                .system("You are a Spring AI technical assistant. Answer in English.")
                .user(question)
                .advisors(advisor -> advisor.param(
                        ChatMemory.CONVERSATION_ID, conversationId))
                .call()
                .content();
    }
}
```

`conversationId` must be resolved and ownership-checked by the application before calling. Never take an arbitrary ID from a request and assume the sender is authorized to read that history. Map the ID to the user/tenant on the backend and deny access if unauthorized.

Package names and APIs may vary across Spring AI releases. If your project uses a different version, check its Javadoc and reference documentation before applying these examples.

## 4. Comparing the Two Approaches

| Criterion | Manual History Resending | `ChatMemory` + Advisor |
|---|---|---|
| Where history is selected | Application service or business layer | Memory implementation and advisor |
| Prompt construction | Application manually assembles messages into `Prompt` | Advisor injects messages into the `ChatClient` request |
| Message persistence | Application calls storage repository | Advisor updates through `ChatMemory` |
| Control over order, filtering, and summarization | Flexible, implemented by the application | Depends on memory implementation; extensible via advisors or custom logic |
| Business code | More history-management logic | More concise for standard chat flows |
| Policy customization | Highly proactive | Requires understanding extension points and advisor lifecycle |
| Best suited for | Specialized flows, conversation data tightly coupled with business logic | Multi-turn chat with relatively standard storage and retrieval rules |

There is no single choice for every system. You can use `ChatMemory` for most conversations while still maintaining a business layer to summarize, filter, or inject domain-specific context before calling the model.

## 5. ChatMemory Is Not the Model's Long-Term Memory

The word “memory” easily gives the impression that the model learns and remembers information on its own after each call. In Spring AI, `ChatMemory` is a message storage mechanism external to the model. The advisor fetches stored messages and feeds them back into the prompt on subsequent turns.

Distinguish three concepts:

| Concept | Content | Example |
|---|---|---|
| Conversation history | Sequential messages within a conversation | User asks, assistant answers, user asks a follow-up |
| ChatMemory | Abstraction and mechanism for storing/retrieving history to re-inject into prompts | `MessageWindowChatMemory` paired with a repository |
| Long-term memory / knowledge | Curated information or documents retrieved by relevance, not necessarily in conversation order | Confirmed preferences, business profiles, or documents in a vector store |

`ChatMemory` does not turn model outputs into verified facts on its own. If you need to remember facts like preferred language, shipping address, or business rules, the application should extract, confirm, store them in a typed schema, and apply dedicated access controls. For semantic search, use a vector store or appropriate retrieval system; that is a complementary architecture, not the same as enabling chat memory.

## 6. Choosing a Repository and Retention Period

`ChatMemory` defines how to interact with memory; `ChatMemoryRepository` is responsible for persisting messages. The choice of repository directly affects durability, scalability, and conversation isolation.

### 6.1. In-Memory Repository

An in-memory repository suits examples, tests, or simple development environments. Data is typically lost when the process stops and is not shared across multiple instances. If the application runs multiple replicas, a follow-up request may hit a different instance lacking the history held in the first instance's RAM.

### 6.2. Persistent Repository

For production, choose a database-backed or shared-storage repository so history survives restarts and can be accessed by multiple instances. Spring AI provides repository abstractions to decouple storage from `ChatClient`; concrete adapters and dependencies may vary across versions.

When selecting storage, evaluate:

- Support for storing structured messages while preserving exact ordering.
- Partitioning by conversation, user, and tenant.
- Transactions or deduplication mechanisms against duplicate writes on retries.
- Backup, retention, deletion, and recovery policies.
- Encryption in transit and at rest.
- Access permissions for service accounts and operations staff.
- Ability to handle concurrent requests for the same conversation.

Do not assume a persistent repository alone guarantees privacy. You must control who can read history, how long it is kept, and how data deletion works.

## 7. Managing the Context Window

Sending the entire history on every request makes prompts grow steadily longer. This increases input tokens, cost, and latency, and can cause prompts to exceed the model's context limit.

`MessageWindowChatMemory` allows capping the number of messages kept in the window. When the limit is exceeded, older messages can be evicted according to the implementation's policy. However, message count does not equal token count: a single message containing a long document can be larger than many short messages combined.

Common strategies:

1. **Window limit:** keep only enough recent turns to understand the current context.
2. **Summarize older segments:** condense distant turns into a short summary, then retain the summary alongside recent turns.
3. **Relevance filtering:** inject only messages relevant to the current question into the prompt.
4. **Separate business data:** persist structured state in a database rather than relying on conversation text as the sole source of truth.
5. **Reserve budget for output:** leave enough headroom for the expected answer and other prompt components.

Model-generated summaries can also be inaccurate or drop details. For important decisions, figures, or constraints, retain structured sources and verify them before using a summary as context.

## 8. Isolating Conversations and Protecting Data

Memory contains user-submitted content, which may include personal information, business secrets, or sensitive data. A common mistake is using a client-supplied conversation ID without verifying access rights. An attacker could guess or obtain another conversation's ID and trick the system into loading the wrong history.

Apply these principles:

- Generate hard-to-guess IDs or use internal IDs; never treat an ID as proof of authentication.
- On every request, verify the current user/tenant is authorized for the conversation ID.
- Partition data by tenant and enforce permissions at the repository/service layer.
- Never share a single conversation ID across independent users.
- Implement retention and history deletion operations according to data policy.
- Encrypt data in transit/at rest and restrict database access permissions.
- Do not log full messages or prompts without an explicit purpose and safeguards.
- Treat content inside memory as untrusted data; history may contain prompt injection or malicious instructions supplied by a user.

Memory provides context only. It does not grant permission to perform actions. Before calling a tool to read records, send emails, modify data, or execute transactions, the backend must still verify user permissions and validate arguments against business rules.

## 9. Errors and Edge Cases to Handle

| Scenario | Possible Cause | Resolution |
|---|---|---|
| Model does not understand follow-up questions | History was not loaded or conversation ID changed | Verify the ID on every turn and confirm the advisor is attached |
| Two users' histories are mixed | Shared conversation ID or missing permission checks | Isolate IDs per user/tenant and enforce authorization on the backend |
| History lost after restart | Using an in-memory RAM repository | Choose a persistent repository and test backup/restore |
| History lost when running multiple instances | Each instance keeps separate local memory | Use shared storage or deliberate routing; prefer a shared repository |
| Prompt grows too long | Retaining too many messages or messages with large documents | Bound window by tokens, filter, or summarize history |
| Duplicate messages | Retries or concurrent requests write the same turn multiple times | Use request ID / idempotency key and appropriate transactions |
| Wrong conversation order | Two requests on the same conversation processed concurrently | Serialize per conversation or use versioning/optimistic locking |
| Old content continues to be used after user deletion | Caches, summaries, or vector stores still retain data | Delete or invalidate all related copies per retention policy |

For the same conversation, two concurrent requests can read the same history snapshot and write results back in an unintended order. If conversation ordering matters, serialize processing per conversation ID or implement versioning and conflict handling.

## 10. Testing Both History Management Approaches

### 10.1. Testing Manual History

When manually resending history, test that:

- The first turn constructs the right system and user messages.
- Subsequent turns load messages in the exact order.
- New questions are appended only once.
- Assistant responses are persisted only after the call completes.
- History is trimmed when exceeding configured limits.
- Different conversations never receive each other's messages.

### 10.2. Testing the Memory Advisor

With `ChatMemory`, you can use an in-memory repository and a fake model to test loading and updating messages without calling a real provider. Test two turns with the same conversation ID and one turn with a different ID; verify context isolation. Also verify that the advisor is attached to the right `ChatClient` and the conversation ID parameter is passed on every request.

Conceptual test flow example:

```text
conversation-A: "The project name is Atlas" -> assistant answers
conversation-A: "What is the project name?" -> context includes the prior turn
conversation-B: "What is the project name?" -> must not receive A's history
```

In real tests, do not depend on exact fixed LLM output wording. Use a stub model to verify whether the received prompt contains or excludes the expected messages. Integration tests against a real provider should be isolated, enabled deliberately, and never use sensitive data.

## 11. Which Approach Should Your Application Choose?

Choose manual history resending when the application needs fine-grained control over how messages are queried, filtered, assembled, or transformed; when history is tightly coupled to business workflows; or when a specialized persistence pipeline is required.

Choose `ChatMemory` with an advisor when the application has multi-turn chat following standard rules and you want to reduce boilerplate across services. You still must configure the repository, conversation ID, message window, access controls, and retention.

You can combine both approaches: a repository stores canonical business history; a selection layer prepares request context; and an advisor manages memory for standard conversational turns. Avoid having both the service and the advisor append the same message, which causes duplicate history or repeated persistence of answers.

## 12. Checklist Before Taking Chat Memory to Production

- [ ] Verified that conversation IDs are generated and validated on the backend.
- [ ] Chosen between manual history resending and `ChatMemory` based on control needs.
- [ ] If using an advisor, passed `ChatMemory.CONVERSATION_ID` on every relevant request.
- [ ] Selected a repository suited for restarts, multi-instance deployments, and durability requirements.
- [ ] Configured window limits and token budgets for history.
- [ ] Put a summarization/filtering strategy in place for long conversations.
- [ ] Tested duplicate-write prevention, retries, and concurrent requests.
- [ ] Isolated messages by user/tenant and enforced read/delete permissions.
- [ ] Defined retention, deletion, backup, and access control policies.
- [ ] Protected logs and treated memory contents as untrusted data.
- [ ] Tested multi-turn flows, multi-conversation isolation, and repository errors without relying on a live provider.

## Conclusion

Manual history resending is where the application itself loads, selects, and assembles messages into each `Prompt`; `ChatMemory` paired with an advisor automates retrieving and updating history around `ChatClient` calls. Both store context outside the model and require conversation IDs, window limits, repositories, and data protection policies. Choose the approach that matches your required level of control, then test message ordering, conversation isolation, retries, and multi-instance behavior.
