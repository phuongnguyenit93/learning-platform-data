# Configuring maxMessages and Distinguishing Message Count from Turn Count

## 1. Objectives and Context

In a long conversation with AI, each new question may need information from previous questions and answers. However, putting the entire history into every model call causes the prompt to grow longer, increasing cost, latency, and the risk of hitting the context window limit.

Spring AI provides **MessageWindowChatMemory** to manage history as a **message window**. The most important setting is **maxMessages**: the maximum number of messages that the window-based memory tries to maintain for each conversation.

After this lesson, you will be able to:

- Configure **maxMessages** using **MessageWindowChatMemory** and use that memory through a **ChatClient Advisor**.
- Accurately distinguish between **message**, **turn**, **request (model call)**, and **token**.
- Predict which messages remain in the window when history exceeds the limit, including cases where a turn is split in half.
- Practice inspecting history using **ChatMemory.get(conversationId)**.
- Choose an appropriate window size for context, performance, privacy, and consistency requirements.

This lesson belongs to the **SPRING_AI_MEMORY_ADVISORS** topic: managing conversational context in Spring AI using ChatMemory, ChatMemoryRepository, and Advisors attached to ChatClient.

## 2. What Does maxMessages Actually Limit?

**maxMessages is a limit on the number of Message elements in the window memory, not the number of times the user asks a question.**

A simple conversation typically looks like this:

~~~text
UserMessage("Hello")                ← 1 message
AssistantMessage("Hi there!")       ← 1 message
UserMessage("Do you remember me?")  ← 1 message
AssistantMessage("...")             ← 1 message
~~~

This conversation snippet has **4 messages**, corresponding to **2 complete Q&A turns** if a turn is defined as a question-and-answer pair.

| Concept | Counting Unit | Example |
|---|---|---|
| **Message** | A single message object, usually with a user, assistant, or system role | One user question or one assistant reply |
| **Turn** | One exchange cycle between user and assistant as defined by the application | User asks one question, assistant gives one answer |
| **Request (model call)** | One call to the model/API | A single turn can lead to multiple calls when the application uses tools or runs multiple steps |
| **Token** | Text/multimodal unit processed by the model | Two messages can range in length from a few tokens to thousands of tokens |

**There is no fixed conversion from maxMessages to the number of turns.** The “2 messages = 1 turn” rule is only an approximation for the ideal scenario: each turn stores exactly one UserMessage and one AssistantMessage.

In advanced flows, history may also contain system messages, tool messages, or other message types depending on how the application and Advisor record memory. A turn can also begin with a user question before any response exists. Therefore, you cannot rely on the turn count in the UI to assert the exact number of stored Messages.

### Basic Counting Example

Suppose you configure **maxMessages = 6** and each complete turn has exactly two messages:

- Turn 1: User 1 + Assistant 1 → 2 messages total.
- Turn 2: User 2 + Assistant 2 → 4 messages total.
- Turn 3: User 3 + Assistant 3 → 6 messages total.
- Turn 4: User 4 + Assistant 4 → 8 messages total before applying the limit; the window will evict older messages so that at most 6 messages remain.

When there are only User/Assistant pairs and trimming happens after each pair, the final result usually retains the three most recent turns. However, **maxMessages = 6 does not mean Spring AI guarantees storing exactly three turns** in every scenario.

## 3. Configuring MessageWindowChatMemory

In Spring AI 1.x, a window-based memory can be created as follows:

~~~java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;

ChatMemory memory = MessageWindowChatMemory.builder()
    .chatMemoryRepository(new InMemoryChatMemoryRepository())
    .maxMessages(6)
    .build();
~~~

The components have distinct responsibilities:

- **MessageWindowChatMemory** determines how to limit the message count of a conversation.
- **maxMessages(6)** sets the window length. This is a **message-based** limit.
- **InMemoryChatMemoryRepository** is an in-process memory repository for practice; when the application restarts, you cannot rely on this repository to recover prior history.
- **ChatMemory** is the interface for adding, reading, and clearing messages by conversation ID.

When the application needs persistent storage, you can choose a ChatMemoryRepository implementation suited to the database management system in use. **Switching repositories does not turn maxMessages into a turn-based or token-based limit.**

You should declare maxMessages explicitly in examples, exercises, and production configurations to avoid relying on library defaults or differences across versions.

## 4. Simulating a Window with an Odd Size

Let's use **maxMessages = 5** to clearly see why messages and turns are two different units.

Notation:

- **U1**: user message of turn 1.
- **A1**: assistant message of turn 1.
- Subsequent numbers correspond to turns 2, 3, and 4.

Assume each turn writes two messages, there are no system/tool messages, and history is read after that turn's message pair has been added.

| Check Time | Newly Produced History | 5-Message Max Window | Notes |
|---|---|---|---|
| After turn 1 | U1, A1 | **U1, A1** | 2 messages |
| After turn 2 | U2, A2 | **U1, A1, U2, A2** | 4 messages |
| After turn 3 | U3, A3 | **A1, U2, A2, U3, A3** | Evicts U1; only reply A1 from turn 1 remains |
| After turn 4 | U4, A4 | **A2, U3, A3, U4, A4** | Turn 2 also only has A2 remaining |

This model illustrates the rule of evicting old messages in chronological order. When system messages or special storage mechanisms are involved, actual results may differ and should be checked against the implementation in use.

~~~text
After turn 3, 5-message limit:

Evicted                    Remaining in window
┌─────┐                   ┌─────┬─────┬─────┬─────┬─────┐
│ U1  │                   │ A1  │ U2  │ A2  │ U3  │ A3  │
└─────┘                   └─────┴─────┴─────┴─────┴─────┘
                            ↑
                            Question U1 is lost, but answer A1 remains
~~~

**Consequence:** trimming the window by message can retain half of a conversation turn. This is often harmless if the answer contains enough context, but it can also cause the model to misunderstand the origin of a reply.

Using an even maxMessages can help User/Assistant pairs align **in simple examples**, but it does not guarantee every history will consist of whole turns. An incomplete turn, a system message, tool calls, or manual message additions can all change the count.

## 5. Practice: Adding Messages and Reading the Window

To observe memory behavior without depending on the randomness of model responses, let's create a ChatMemory directly and add three pairs of messages:

~~~java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

// Place this snippet inside a Java method in your application.
ChatMemory memory = MessageWindowChatMemory.builder()
    .chatMemoryRepository(new InMemoryChatMemoryRepository())
    .maxMessages(5)
    .build();

String conversationId = "java-learning-chat-001";

memory.add(conversationId, List.of(
    new UserMessage("U1: I am learning Spring Boot."),
    new AssistantMessage("A1: I will help you learn Spring Boot.")
));

memory.add(conversationId, List.of(
    new UserMessage("U2: I have 30 minutes each day."),
    new AssistantMessage("A2: I have noted 30 minutes each day.")
));

memory.add(conversationId, List.of(
    new UserMessage("U3: Let's start with dependency injection."),
    new AssistantMessage("A3: We will explore dependency injection.")
));

List<Message> recentMessages = memory.get(conversationId);

System.out.println("Message count: " + recentMessages.size());
recentMessages.forEach(
    message -> System.out.println(message.getMessageType())
);
~~~

In the case with only UserMessage and AssistantMessage, the expected output after the final addition is:

~~~text
Message count: 5
ASSISTANT
USER
ASSISTANT
USER
ASSISTANT
~~~

The remaining sequence corresponds to **A1, U2, A2, U3, A3**. The sequence is managed as a list of messages, not as a separate list of “turns”.

**Try more:** change maxMessages to 4, and rerun the operations starting from an empty memory state. With the same three message pairs, the expected result is **U2, A2, U3, A3**.

Note that the result observed directly via get(conversationId) shows **the history ChatMemory currently returns**. It does not replace inspecting the full prompt actually sent to the model, because ChatClient may also add a system prompt, retrieved documents, tool calls, or other data.

## 6. Connecting the Message Window to ChatClient via Advisor

When memory is needed in actual chat turns, we attach ChatMemory to **MessageChatMemoryAdvisor**. The Advisor coordinates between the ChatClient request and the history in ChatMemory.

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;

// Assume chatModel has been configured and provided by Spring for this class.
ChatMemory memory = MessageWindowChatMemory.builder()
    .chatMemoryRepository(new InMemoryChatMemoryRepository())
    .maxMessages(6)
    .build();

ChatClient client = ChatClient.builder(chatModel)
    .defaultAdvisors(MessageChatMemoryAdvisor.builder(memory).build())
    .build();

String conversationId = "session-minh-01";

// Turn 1
String response1 = client.prompt()
    .user("I study Java every Monday and Wednesday evening.")
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();

// Turn 2, using the same conversationId
String response2 = client.prompt()
    .user("Which days do I study?")
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();
~~~

In this example:

1. **ChatClient** executes the model calls.
2. **Advisor** reads history associated with conversationId, adds it to the context, and coordinates updating history after processing.
3. **ChatMemory** applies the window policy when managing stored messages.
4. Both turns use **the same conversationId**, so turn 2 can use the "Monday and Wednesday" information from turn 1 as long as that message is still retained.

If you change the ID in turn 2 to another conversation, the history from turn 1 is not used as memory for the new conversation.

**A common point of confusion:** maxMessages limits the history managed by ChatMemory; it **does not limit the total number of all messages in the final prompt**. For example, a system prompt configured separately on ChatClient and RAG documents appended via another Advisor can still increase the model's input length.

## 7. Cases Requiring Care When Counting Messages

### 7.1. System Messages

SystemMessage carries instructions with a distinct role in processing. Some window memory implementations give priority or replacement rules to system messages instead of applying the exact same eviction behavior as UserMessage/AssistantMessage. Therefore, **do not infer system message trimming behavior solely from User/Assistant example tables**.

Additionally, a system prompt configured by the application on ChatClient is not necessarily stored as a message in ChatMemoryRepository. Distinguish between “currently in the prompt sent to the model” and “currently in the repository”.

### 7.2. Tool Calls and Multi-Step Processing

A single question can cause the application to call the model, invoke a tool, and then call the model again. Depending on how the Advisor and application logic save those events, history may include multiple Message objects or only the final user and assistant messages.

Therefore, do not compute maxMessages by counting HTTP requests, model calls, or tool calls. **Observe the ChatMemory.get(conversationId) list on the exact version and processing flow being used.**

### 7.3. Incomplete Conversations

When only the user question exists without an assistant reply recorded yet, the total message count may be odd. When the reply is subsequently recorded, an old message may be evicted. If the application manually adds individual messages in separate steps, the timing of window trimming also affects what content is read.

### 7.4. Two Conversations and Multiple Users

The window limit applies to the history of a single conversation ID, not “all messages across all users combined capped at maxMessages”.

~~~text
Conversation A — maxMessages = 4:  [U5, A5, U6, A6]
Conversation B — maxMessages = 4:  [U1, A1]
~~~

Ensure conversation IDs are never cross-assigned between sessions. In a multi-user application, you must verify that the user has permission to access the conversation ID before reading/writing history; simply knowing an ID does not imply permission to view its contents.

## 8. maxMessages Is Not a Token Limit

Two histories that both have 6 messages can differ dramatically in size:

~~~text
History A: 6 short messages, around 20 tokens each
History B: 6 long messages, around 2,000 tokens each
~~~

Total data volume differs by dozens of times even though both satisfy maxMessages = 6. If there is a system prompt, Vector Store retrieval results, attached documents, or tool messages, the actual tokens in the request can be even larger.

When optimizing cost and model limits, evaluate simultaneously:

| Factor | Does maxMessages solve it on its own? | Direction for Handling |
|---|---|---|
| Number of history messages | **Yes**, according to the window policy | Choose an appropriate message count |
| Total history tokens | **No** | Track tokens, cap overly long messages, summarize when needed |
| Facts already pushed out of the window | **No** | Summarize or use appropriate semantic memory retrieval |
| Cost and latency | **Indirectly only** | Measure tokens, latency, and actual answer quality |
| Consistency of older information | **No** | Update facts, manage versions/timestamps and reliability |
| Privacy in storage | **No** | Enforce authorization, retention/deletion policies, and data protection |

For needs involving recalling very old information, you can pair the message window with a **Vector Store** to find relevant facts. However, semantic search results must be checked for relevance, recency, and access permissions; retrieving a passage does not by itself prove it is still valid.

## 9. How to Choose maxMessages?

There is no single number that works well for every assistant. The right value depends on question length, number of processing steps, answer length, how long conversational continuity must be maintained, and the model's token limit.

A practical approach:

1. **Identify the immediate context that must be remembered.** For example, a quick Q&A assistant usually only needs a few exchanges; a planning assistant may need to remember more decisions.
2. **Start with an explicit message limit.** Choose an experimental value based on the application's message structure; do not treat it as a turn count.
3. **Run long conversation scenarios.** Specifically test information appearing early in the session, answers depending on earlier questions, and turns using tools.
4. **Measure the impact.** Record Message counts, input token counts, latency, cost, and the rate of answers accurately using facts.
5. **Adjust or supplement with other strategies.** If facts beyond the window must be retained, combine summarization, structured storage, or retrieval from an appropriate Vector Store rather than simply increasing maxMessages indefinitely.

Do not set maxMessages too small if questions often depend heavily on many prior turns; likewise, do not set it arbitrarily large when older messages have lost their value.

## 10. Verifiable Practice Exercise

Set up three different configurations for the same scenario consisting of four User/Assistant pairs: **maxMessages = 3**, **maxMessages = 4**, and **maxMessages = 8**. Create a separate ChatMemory for each configuration or clear history between runs to avoid leftover data skewing the comparison.

| Value | Newly Created Messages | Max Remaining Messages | What to Verify |
|---|---:|---:|---|
| 3 | 8 | 3 | Likely retains only half of an older turn |
| 4 | 8 | 4 | In a pure Q&A-pair example, usually retains two complete turns |
| 8 | 8 | 8 | Retains all four turns if there are no extra messages |

Next, test a very long message to observe that the message count stays unchanged regardless of text length. If using ChatClient, repeat a question requiring a fact from turn 1 and compare results when the fact is inside versus outside the window. Inspect memory directly to avoid mistaking a lucky guess for genuinely remembering the information.

**Self-Check Questions**

1. Why does maxMessages = 10 not always equal 5 turns?
2. If maxMessages = 5 and three complete turns contain only UserMessage and AssistantMessage, which messages remain after the third turn?
3. Why does increasing maxMessages from 5 to 10 not guarantee the prompt stays within the model's token limit?
4. If you want to retain user preferences from several months ago, when would you use semantic memory instead of continuing to expand the message window?
5. In a multi-user system, what must be checked before reading history by conversation ID?

## 11. Key Takeaways

**maxMessages limits the number of messages managed by MessageWindowChatMemory in each conversation's history window.** It does not represent the number of Q&A turns, model calls, or tokens. In simple examples, one turn typically has two messages, yet a turn can be split in half when the window trims by message, and many real flows do not follow a single User/Assistant pair pattern.

Combining **ChatMemory**, **ChatMemoryRepository**, and **MessageChatMemoryAdvisor** enables ChatClient to reuse context by conversation ID. To maintain quality in long conversations, measure tokens, inspect the messages actually stored, consider summarization/semantic retrieval via a Vector Store, and protect conversation data with proper authorization and retention policies.
