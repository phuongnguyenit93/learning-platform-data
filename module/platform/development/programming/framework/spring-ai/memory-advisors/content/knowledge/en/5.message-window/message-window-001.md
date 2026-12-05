# MessageWindowChatMemory and the Bounded Window Mechanism

In a conversational application, the model needs part of the history to understand utterances like “what does that mean?” or “explain the previous example further”. However, if you send **all chat turns from start to finish**, the prompt grows steadily over time, inference cost increases, and it can eventually exceed the model's context limit. **MessageWindowChatMemory** in Spring AI provides a simple way to maintain only a **bounded window of recent messages**.

This lesson belongs to the **Message Window** chapter of the **SPRING_AI_MEMORY_ADVISORS** module. It situates MessageWindowChatMemory within the context management system comprising **ChatMemory**, **ChatMemoryRepository**, and **ChatClient** **Advisors**; at the same time, it clarifies limitations regarding message count, context quality, privacy, cost, and consistency. When long-term information retention is required, an application can additionally integrate semantic retrieval from a **Vector Store**, though that is a complementary mechanism.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain what a bounded message window is and why chat applications need to limit history.
2. Distinguish between limits by **message**, by **turn**, and by **token**.
3. Create **MessageWindowChatMemory** with **maxMessages** and a **ChatMemoryRepository**.
4. Predict which messages are retained when history exceeds the window size.
5. Connect window memory with **ChatClient** via **MessageChatMemoryAdvisor** and a **conversation ID**.
6. Recognize the limitations of the window regarding system messages, tool calls, concurrent conversations, and long-term storage needs.
7. Choose a memory policy suited to cost, access control, and business requirements.

Prerequisites: Java, Spring Boot, how to invoke ChatClient, and the **SYSTEM**, **USER**, **ASSISTANT**, and **TOOL** message roles.

## 2. What Problem Does a Bounded Window Solve?

Suppose a user exchanges 100 turns, each consisting of one **UserMessage** and one **AssistantMessage**. That simple conversation alone already contains around **200 messages**. If every ChatModel call includes the entire history, the input data volume can grow substantially. Even a short question on turn 101 would have to carry along exchanges that are no longer relevant.

A **message window** limits the portion of history actively maintained to serve subsequent turns. For example, setting a maximum of **6 messages** for a conversation consisting only of USER–ASSISTANT pairs:

~~~mermaid
flowchart LR
    A["U1"] --> B["A1"]
    B --> C["U2"]
    C --> D["A2"]
    D --> E["U3"]
    E --> F["A3"]
    F --> G["U4"]
    G --> H["A4"]
    subgraph W["6-message window after turn 4"]
        C
        D
        E
        F
        G
        H
    end
~~~

After turn 4, the two oldest messages (**U1**, **A1**) have fallen out of the window; **U2 → A4** remain in active history. The model can still answer questions based on information present in the retained messages, but **cannot be guaranteed to remember details that only appeared in U1/A1**.

The window offers three common benefits:

- **Reduces history sent in the prompt:** cuts down on repeated old data in subsequent model calls.
- **Caps active history growth:** prevents the number of messages from growing without bound for a single conversation.
- **Provides an easy-to-reason-about policy:** the limit is expressed as an explicit integer that can be configured and inspected.

In return, evicting old messages can cause the loss of facts the user wants to use later. A bounded window is a **recency-based context selection** policy, not a form of perfect long-term memory.

## 3. Distinguishing Messages, Turns, and Tokens

This is the most important distinction when configuring **maxMessages**:

| Unit | Represents | Example | Directly limited by MessageWindowChatMemory? |
|---|---|---|---|
| **Message** | A single message from SYSTEM, USER, ASSISTANT, TOOL… | “I am learning Spring AI” from USER | **Yes**, via `maxMessages` with special handling for SystemMessage |
| **Turn** | One logical interaction between the user and the assistant | USER → ASSISTANT, or USER → ASSISTANT(tool call) → TOOL → ASSISTANT | **No**; a single turn can contain multiple messages |
| **Token** | The unit the model processes when calculating length and cost | Long sentences and code snippets can consume many tokens | **No**; a single message can be short or very long |

Consider two conversations that both have **4 messages**:

- Conversation A: four short sentences, small total content.
- Conversation B: one message containing thousands of log lines and three short replies.

Both have the same message count, yet their token consumption can differ drastically. Therefore, **`maxMessages(10)` does not mean 10 turns and does not mean 10 tokens**. To truly control budget, you need to combine message limits with measuring prompt length, capping inputs, tracking token usage, and policies for handling oversized data.

## 4. Where Does MessageWindowChatMemory Fit in the Architecture?

~~~mermaid
flowchart TD
    U["User sends request<br/>conversationId + content"] --> C["ChatClient"]
    C --> A["MessageChatMemoryAdvisor"]
    A -->|"get(conversationId)"| M["MessageWindowChatMemory"]
    M <-->|"read / save window"| R["ChatMemoryRepository"]
    A --> P["Prompt containing selected context"]
    P --> L["ChatModel"]
    L --> A
    A -->|"add(conversationId, new messages)"| M
    A --> C
    C --> U
~~~

Responsibilities of each component:

| Component | Responsibility |
|---|---|
| **ChatMemory** | Application interface used to add, retrieve, and clear messages by conversation ID |
| **MessageWindowChatMemory** | A ChatMemory implementation applying a bounded message window policy |
| **ChatMemoryRepository** | The storage layer used by ChatMemory, such as in-memory or JDBC |
| **MessageChatMemoryAdvisor** | Connects retrieving/saving history with ChatClient's prompt processing |
| **ChatClient / ChatModel** | Builds requests and invokes the model to generate responses |

**MessageWindowChatMemory decides which messages remain in active memory**; the repository decides where they are stored. If you use a persistent repository, you can retain the window across application restarts. However, **persisting a window does not turn it into a full-history archive**: messages evicted from the window may no longer exist in the repository managed by MessageWindowChatMemory.

### 4.1. The Role of `conversationId`

The following calls operate on **two independent histories**:

~~~java
memory.add("user-17:conversation-1", List.of(
        new UserMessage("I prefer Java examples.")
));

memory.add("user-17:conversation-2", List.of(
        new UserMessage("Please explain in Kotlin.")
));
~~~

In a demo, the conversation ID is passed as a string for easy tracking. In a production system, the ID must be tied to an authenticated identity and access permissions; users must not be able to read each other's histories simply by guessing an ID.

## 5. How MessageWindowChatMemory Maintains the Window

For a standard USER–ASSISTANT sequence, the message addition process can be understood in logical steps:

1. From the **conversation ID**, fetch existing messages from **ChatMemoryRepository**.
2. Append the new messages to the end of the corresponding history sequence.
3. Apply the **maxMessages** limit, prioritizing the eviction of older conversational messages to keep the most recent ones.
4. Save the processed set of messages back via the repository.
5. When the next request arrives, **get(conversationId)** returns the currently stored active history.

To observe the window trimming rule, assume **maxMessages = 4** with only USER/ASSISTANT messages and no SYSTEM/TOOL messages:

| Point in Time | Newly Added Messages | Currently Retained History | Messages Evicted at This Step |
|---|---|---|---|
| Start | None yet | *(empty)* | — |
| Turn 1 | U1, A1 | U1, A1 | — |
| Turn 2 | U2, A2 | U1, A1, U2, A2 | — |
| Turn 3 | U3, A3 | U2, A2, U3, A3 | U1, A1 |
| Turn 4 | U4, A4 | U3, A3, U4, A4 | U2, A2 |

If messages are added one by one and not in pairs, the window also shifts message by message. In that case it may start with an **ASSISTANT** message or end with a **USER** message; the message-count limiting algorithm **does not promise to preserve intact turns**.

### 5.1. SystemMessage Receives Special Handling

In the design of **MessageWindowChatMemory**, **SYSTEM** messages are prioritized for retention when history must be trimmed, rather than being evicted like regular conversational messages. SystemMessages may be handled differently from USER/ASSISTANT messages when a new system message appears. Specifically, how system messages are retained or replaced should be verified in the Spring AI version being used, especially if the application frequently changes system instructions.

You should not treat `maxMessages = 4` as a guarantee that **the total number of returned elements is always at most four regardless of role**. The special policy for SystemMessage is an exception that must be accounted for. Nor should you place all security policies into old system messages that might be replaced. Core rules should be configured consistently in the prompt configuration and the application layer.

### 5.2. When TOOL Messages or Media Are Present

A tool-using turn can consist of:

~~~text
[USER]       Ask about order status
[ASSISTANT]  Request tool call getOrderStatus
[TOOL]       Tool returns result
[ASSISTANT]  Final answer
~~~

This turn takes up **four messages** if the entire sequence is placed into history. Trimming by message count can leave the history with only part of the sequence, such as a TOOL message without its corresponding tool call request. Tool and Advisor configuration determine which intermediate messages are actually written to ChatMemory; therefore, this must be verified on the specific version and invocation flow.

For messages containing images, audio, or multimodal content, limiting the message count still does not directly control media size or processing cost.

## 6. Basic Hands-On: Creating a Window Without Calling a Model

The following example decouples verifying the window from connecting to an AI model. The imports/APIs follow the Spring AI 1.x line:

~~~java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

public class MessageWindowDemo {

    public static void main(String[] args) {
        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(new InMemoryChatMemoryRepository())
                .maxMessages(4)
                .build();

        String conversationId = "demo-001";

        memory.add(conversationId, List.of(
                new UserMessage("U1"),
                new AssistantMessage("A1")
        ));
        memory.add(conversationId, List.of(
                new UserMessage("U2"),
                new AssistantMessage("A2")
        ));
        memory.add(conversationId, List.of(
                new UserMessage("U3"),
                new AssistantMessage("A3")
        ));

        List<Message> window = memory.get(conversationId);
        window.forEach(message ->
                System.out.println(
                        message.getMessageType() + ": " + message.getText()
                ));
    }
}
~~~

**Expected result in terms of content and order** (how the role enum name is displayed depends on the `toString()` format):

~~~text
USER:      U2
ASSISTANT: A2
USER:      U3
ASSISTANT: A3
~~~

**A1 and U1 have been evicted**; the actual output contains only U2, A2, U3, A3. If a list of six messages is printed, check the memory bean, conversation ID, and API version.

With this example:

- Three **add(...)** calls supply a total of six input messages.
- The window keeps only the four newest messages.
- The in-RAM repository retains history by conversation ID for the lifetime of the process.
- Calling **get(...)** does not generate an AI response; it simply reads back the stored messages.

### 6.1. Experimenting with `maxMessages`

Replace 4 with 2, and predict the result before running. With the data above, the two remaining messages will be **U3** and **A3**. Replacing 4 with 5 will keep **A1, U2, A2, U3, A3**; this demonstrates that the window boundary can fall right in the middle of a question–answer pair.

You should not rely on an odd `maxMessages` value like 5 to automatically keep “two and a half turns”; the unit of the policy is still messages. If business logic requires always keeping a complete turn intact, the application must define its own turn grouping and selection logic.

### 6.2. Clearing the History of a Conversation

~~~java
memory.clear("demo-001");
System.out.println(memory.get("demo-001").size()); // 0
~~~

`clear(conversationId)` deletes the messages of the corresponding conversation from the configured ChatMemory. It does not automatically remove copies in logs, backups, audit tables, or Vector Store indexes that the application may have created separately.

## 7. Integrating the Window into a Spring Boot Application

In a real application, you should configure the message count via a dedicated property and manage the memory object as a Spring Bean, avoiding creating a new **InMemoryChatMemoryRepository** on every HTTP request.

### 7.1. Configuration

**application.yml**:

~~~yaml
app:
  chat:
    memory:
      max-messages: 8
~~~

The prefix `app.chat.memory` is **application-defined**, not a property that automatically controls Spring AI's MessageWindowChatMemory. We will read it using `@ConfigurationProperties`.

**WindowProperties.java**:

~~~java
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.chat.memory")
public record WindowProperties(int maxMessages) {
    public WindowProperties {
        if (maxMessages <= 0) {
            throw new IllegalArgumentException(
                    "app.chat.memory.max-messages must be > 0");
        }
    }
}
~~~

**WindowMemoryConfiguration.java**:

~~~java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableConfigurationProperties(WindowProperties.class)
public class WindowMemoryConfiguration {

    @Bean
    ChatMemoryRepository chatMemoryRepository() {
        return new InMemoryChatMemoryRepository();
    }

    @Bean
    ChatMemory chatMemory(
            ChatMemoryRepository repository,
            WindowProperties properties) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(properties.maxMessages())
                .build();
    }
}
~~~

In this example, Spring maintains one repository bean and one ChatMemory bean shared across requests. If the project already has a `ChatMemoryRepository` bean auto-configured by another starter, avoid duplicate declarations or explicitly select the desired bean.

### 7.2. Integrating MessageChatMemoryAdvisor with ChatClient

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
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }
}
~~~

**ChatModel** comes from the model starter chosen by the project. The configuration snippet above uses a single ChatModel bean; if multiple model beans exist, you must specify which model is used.

**ConversationService.java**:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
public class ConversationService {

    private final ChatClient chatClient;

    public ConversationService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String ask(String conversationId, String message) {
        return chatClient.prompt()
                .system("You help users learn Java and Spring AI in English.")
                .user(message)
                .advisors(advisor -> advisor.param(
                        ChatMemory.CONVERSATION_ID,
                        conversationId
                ))
                .call()
                .content();
    }
}
~~~

When `ask("conv-01", ...)` is called multiple times, the Advisor uses the same history for **conv-01**. If `conv-02` is used, active history is isolated. **Simply changing the conversation ID is not an authorization mechanism**: the API must authenticate and verify ownership before using the ID to access memory.

Once **MessageChatMemoryAdvisor** is configured, you should not write additional `memory.add(...)` logic for the exact same USER–ASSISTANT pair without duplicate-write safeguards. Context read/write responsibility should have a single clear owner.

### 7.3. Observing the Window Shift

You can test five simple turns under the same conversation ID:

| Turn | Request Content | Observation Goal |
|---|---|---|
| 1 | “I am learning Java.” | Establish initial context |
| 2 | “What is Spring AI used for?” | Assistant uses recent history |
| 3 | “Remember the ChatMemory example.” | Increase message count |
| 4 | “Explain further.” | Check reference to recent turn |
| 5 | “What language did I say I was learning in the first turn?” | Check when initial info may have exited the window |

With an 8-message window and turns consisting only of USER–ASSISTANT, after four turns memory holds about eight messages; after the fifth turn, the first pair may be evicted. Natural language output alone is not sufficient to confirm the window works properly, because the model might guess; you should additionally inspect `memory.get(conversationId)` at appropriate points or use tests with fixed data.

## 8. Choosing an Appropriate maxMessages Value

There is no single optimal value for all products. The following questions help determine an initial limit:

| Question | Impact on Configuration |
|---|---|
| How many follow-up turns do users typically ask? | Need to retain enough recent history to resolve pronouns and references |
| How many messages does a typical turn contain? | Tool calls can occupy multiple window slots |
| Are code snippets, logs, or long documents frequently sent? | Need to measure tokens and cap individual message length |
| Is long-term history retention or auditing required? | Need a dedicated datastore rather than relying solely on the window |
| Are there multiple users or tenants? | Must isolate history and enforce access control |
| Can multiple concurrent requests occur within one conversation? | Need ordering, retry, and write synchronization policies |

Starting values for experimentation:

- **4–6 messages:** clearly illustrates the window trimming policy; may lose context quickly.
- **10–20 messages:** test with short or medium conversations; must be measured in practice with the application's message patterns.
- **More:** may suit long conversations, though not inherently beneficial if content is bulky or no longer relevant.

The values above are only **starting suggestions for benchmarking**, not universal thresholds recommended by Spring AI or model providers. Choose the final number based on response accuracy, token usage, cost, latency, and real data.

## 9. Limitations and Common Misconceptions

### 9.1. Window Memory Is Not an Archive of All Exchanges

If MessageWindowChatMemory has evicted older messages and the repository persists the processed window state, even a JDBC repository **does not automatically store old messages permanently**. When you need to display full history to the user, export transcripts, or support auditing, you must organize a history datastore independent of the context memory used for the model.

### 9.2. The Window Does Not Automatically Summarize Knowledge

Evicted old messages are not automatically turned into a summary by MessageWindowChatMemory alone. If you need long-term memory such as “the user prefers Java examples”, you can build a **controlled summarization** step, store explicit structured data, or use a **Vector Store** to retrieve information semantically.

Using a Vector Store requires scoping data by user/tenant, tracking source and timestamp, designing deletion rights, and avoiding placing all sensitive data into embeddings.

### 9.3. Limiting by Message Does Not Guarantee Prompts Stay Within Token Limits

A single UserMessage thousands of words long can still consume many tokens, even if the window keeps only two messages. In addition to `maxMessages`, you must control input sizes, monitor actual token counts reported by the model, and decide when to truncate or summarize data approaching the threshold.

### 9.4. Streaming, Tool Calls, and Retries Require Explicit Storage Policies

With streaming, you should determine when an AssistantMessage is complete before placing it into history. With tool calls, you need to preserve the validity of the tool request–response relationship if those messages are stored. Retries can cause duplicate writes if the application saves the same turn multiple times.

Do not assume all intermediate tool-call messages are automatically recorded by **MessageChatMemoryAdvisor** across every version or configuration. Verify the actual execution flow if the application needs to replay each tool step accurately.

### 9.5. Multiple Concurrent Requests Can Skew Ordering

Two requests reading the same stale history and writing to the same conversation ID can cause lost updates or out-of-order messages. Using a JDBC repository does not automatically make the **read → append → trim → write** sequence an atomic operation for the entire turn. Consider serializing by conversation ID, locking, record versioning, or another consistency mechanism appropriate to the criticality of the data.

### 9.6. Privacy and Retention Periods

Limiting the window can reduce the amount of data in active memory, but **does not replace a data protection policy**. Content can still appear in logs, backups, observability systems, or at the AI provider. You should establish policies against logging secrets, filter sensitive data, enforce access control, and manage data retention and deletion.

## 10. Troubleshooting and Common Checks

| Symptom | Possible Cause | How to Check |
|---|---|---|
| ChatClient forgets previous turn | Advisor not registered or conversation ID changed | Check `defaultAdvisors`, `ChatMemory.CONVERSATION_ID` parameter, and `memory.get(id)` result |
| Window has more elements than expected | SystemMessage handled specially, or inspecting a list outside memory | Check message types and where the data is being retrieved from |
| Old info lost too soon | Small `maxMessages`; each turn has multiple messages or tool calls | Count actual messages after each turn, not turns |
| Prompt is still too long | Only message count is limited, not tokens | Measure tokens, content size, and consider summarization |
| Context lost on restart | In-RAM repository | Choose a persistent repository if the window must survive restarts |
| Messages appear twice | Both Advisor and app code saving, or non-idempotent retries | Unify to a single write point and design deduplication |
| History mixed across accounts | No permission check on conversation ID | Bind ID to user/tenant and verify in the service layer |
| Tool response mismatched with tool call | Window trimmed in the middle of linked messages | Check message-group integrity or choose a different storage policy |
| Multiple repository beans | Manual declaration and auto-configuration active simultaneously | Explicitly select the bean and remove redundant configuration |

### 10.1. Minimum Checks to Perform

Reliable testing should use **fixed messages** directly against ChatMemory to avoid model non-determinism. Test three scenarios:

1. Add messages to **conv-a**, then to **conv-b**: the two lists must remain independent.
2. Add more than `maxMessages` USER/ASSISTANT messages to **conv-a**: the remaining count and order must match the policy.
3. Call `clear("conv-a")`: conv-a's list is empty, while conv-b still retains its data.

For SystemMessage, tool calls, streaming, or concurrent requests, add dedicated tests matching the exact contract the application needs to guarantee. Do not treat a single correct model response as the sole proof that history trimming and storage work.

## 11. Practice Exercises

### Exercise 1 — Calculate the Window by Hand

A conversation has messages in the order **U1, A1, U2, A2, U3, A3, U4, A4**. With `maxMessages = 5` and no SystemMessage:

1. List the five messages that remain retained.
2. State whether any question–answer pair is split in the middle.
3. Explain why this configuration should not be interpreted as “five turns”.

**Suggested answer:** **A2, U3, A3, U4, A4** remain; the U2–A2 pair is split, leaving only A2 in the window.

### Exercise 2 — Write a Demo Without a Model

Create a MessageWindowChatMemory with an in-RAM repository and `maxMessages = 3`. Add UserMessage/AssistantMessage pairs across two conversation IDs. Print every message after each add call; predict when the first message is evicted.

**Pass criteria:** data between the two conversations stays separated, and message count and order match the configured value.

### Exercise 3 — Integrate ChatClient

Use the Spring Bean and MessageChatMemoryAdvisor configuration in Section 7 to set `maxMessages = 8`. Send five consecutive turns with the same conversation ID and observe the history; test again with a different ID.

**Pass criteria:** the same ID shares windowed history; a different ID does not inherit history. Every ID has access control verified if exposed through an API.

### Exercise 4 — Design Improvements for a Long-Term Assistant

A customer support assistant needs to remember **the most recent exchanges**, **current order details**, and **sufficient history for transcript export**. Assign where each of the three data groups should be managed:

- MessageWindowChatMemory holds recent conversational context for the model.
- Business systems or lookup tools provide the latest order status.
- A transcript or audit store preserves history according to retention policy, independent of the window.

If you want to remember notes semantically, add a Vector Store with access control and retrieval scoping. Clearly explain why you should not simply increase `maxMessages` to a very large value to replace all of these mechanisms.

## 12. Self-Check Questions

1. What problem in multi-turn conversations does MessageWindowChatMemory solve?
2. Why does `maxMessages = 10` not equal ten conversation turns or a ten-token limit?
3. How do the responsibilities of ChatMemoryRepository and MessageWindowChatMemory differ?
4. How does the conversation ID affect history retrieval?
5. What characteristic of SystemMessage causes the message count in the window to not necessarily be counted the same way as USER/ASSISTANT?
6. Why can a window retain half of a question–answer pair?
7. Why does a persistent repository not automatically mean saving the entire transcript?
8. When tool calls, streaming, and retries are present, what additional invariants must be checked?
9. When should summarization or a Vector Store be added?
10. What must you control to prevent history leakage across accounts?

## 13. Key Takeaways

**MessageWindowChatMemory** is a ChatMemory implementation that retains a bounded portion of conversation history by **message count**, uses ChatMemoryRepository as its storage layer, and can be wired into ChatClient with **MessageChatMemoryAdvisor**. When the limit is exceeded, the window prioritizes keeping recent messages; system messages receive special handling. This configuration is useful for controlling active history volume, but **does not automatically limit tokens, does not guarantee intact turns, and does not save the entire past**.

An appropriate configuration must be verified using real message data and balanced across context relevance, token budget, latency, tool-chain integrity, authorization, and archival requirements. When long-term memory or semantic information retrieval is needed, design complementary mechanisms rather than relying solely on the message window.
