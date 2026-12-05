# Representing a Multi-Message Conversation Turn

In a chat application, users typically see each Q&A turn as two bubbles: one question and one answer. However, when connecting to an AI model, **a single conversation turn can be represented as multiple messages**: a user message, system instructions, an assistant message requesting a tool call, the result returned from the tool, and the final assistant answer message. Each message has a **role, content, and position in the conversation order**; these components determine how the model understands the context.

This is foundational knowledge in the **Messages** chapter of the **SPRING_AI_MEMORY_ADVISORS** module. The module focuses on managing conversational context using **ChatMemory**, **ChatMemoryRepository**, and **ChatClient** **Advisors**; from there, bounding message windows, coordinating semantic retrieval with a **Vector Store**, and controlling privacy, cost, and consistency.

## 1. Objectives

After this lesson, you will be able to:

1. Distinguish **message**, **turn**, **conversation**, and **prompt** in a Spring AI application.
2. Represent a simple turn, a tool-using turn, and a multi-turn sequence as ordered messages.
3. Recognize the common Spring AI message types: **SystemMessage**, **UserMessage**, **AssistantMessage**, and **ToolResponseMessage**.
4. Construct a **Prompt** from a list of **Message**s and process the **AssistantMessage** from the model's response.
5. Connect **ChatMemory** and **MessageChatMemoryAdvisor** to reuse messages across turns.
6. Design how history is recorded, read back, and bounded while preserving conversation boundaries and related message groupings.

Prerequisites: Java, Spring Boot, and basic familiarity with calling a chat model.

## 2. Message, Turn, Conversation, and Prompt

| Concept | Meaning | Example |
|---|---|---|
| **Message** | A unit of information with a role and content; may carry metadata, media, or tool-call info | User: "Where is order A102?" |
| **Turn** | One logical interaction, typically starting with a user request and ending when the assistant finishes responding | Asking order status, calling a lookup tool, and replying |
| **Conversation** | A sequence of turns sharing context, usually tagged with a **conversation ID** | The entire exchange between the user and assistant about orders |
| **Prompt** | The set of messages and options sent to the model at a single point in time | System instructions + selected history + current question |

**One turn does not necessarily equal two messages.** If the assistant answers directly, the turn usually has one **USER** message and one **ASSISTANT** message. If the assistant invokes tools or the application performs multi-step orchestration, a turn may involve multiple **ASSISTANT** and **TOOL** messages.

The **SYSTEM** message typically sets policies and operating scope for the model. It can be injected into the prompt on every call, without necessarily belonging to a specific conversation turn. Thus, distinguish **messages appearing in the prompt** from **messages stored as turn history**.

### 2.1. A Simple Q&A Turn

~~~text
Conversation: conv-101
Turn:         turn-001

[USER]       "What does Spring AI use to store conversations?"
[ASSISTANT]  "You can use ChatMemory and a ChatMemoryRepository."
~~~

Both messages belong to the same turn. When the user asks a follow-up question, the application can pass these messages back into the prompt so the model knows what was already discussed.

### 2.2. A Turn Containing Multiple Messages Due to Tool Calling

Suppose the user asks to check an order's status:

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as AI Assistant
    participant T as Order Lookup Tool
    U->>A: USER: "Where is order A102?"
    A->>T: ASSISTANT: tool call getOrderStatus(A102)
    T-->>A: TOOL: result {status: "in_transit"}
    A-->>U: ASSISTANT: "Order A102 is in transit."
~~~

From a message-level perspective, the same logical turn can consist of:

| Order | Role | Main Content | Purpose |
|---|---|---|---|
| 1 | **USER** | "Where is order A102?" | User's request |
| 2 | **ASSISTANT** | Request to invoke **getOrderStatus** with argument **A102** | Assistant requests tool execution |
| 3 | **TOOL** | Status **in_transit** tied to the corresponding call | Tool returns data to the model |
| 4 | **ASSISTANT** | "Order A102 is in transit." | Complete answer for the user |

**Key point:** a tool-call request is part of an **ASSISTANT** message, not a new **USER** message. Tool output is recorded under the **TOOL** role. The invocation ID links the tool response back to the request that produced it.

At the implementation layer, the framework may orchestrate tool calls within a single response cycle. How Spring AI persists these intermediate messages to stored history depends on the version, tools, and Advisor usage. Do not assume every intermediate message is automatically persisted merely because the model called a tool.

## 3. Message Structure in Spring AI

Spring AI provides common representations in the **org.springframework.ai.chat.messages** package. Common types include:

| Java Type | Logical Role | Typical Content |
|---|---|---|
| **SystemMessage** | **SYSTEM** | System instructions, behavioral rules |
| **UserMessage** | **USER** | User-submitted content; may combine media |
| **AssistantMessage** | **ASSISTANT** | Assistant reply text or tool-call requests generated by the model |
| **ToolResponseMessage** | **TOOL** | Results of one or more tool calls |
| **Message** | Abstract interface | Allows working with all message types in a unified list |

From a data-modeling perspective, pay attention to:

- **role / message type**: who originated the message;
- **content**: text or structured content; for messages with media, never assume all information resides in a text string;
- **metadata**: additional attributes managed by the API or application;
- **tool calls and tool results**: data specific to tool-using turns;
- **order of appearance**: determines conversation flow and causal relationships.

Each message type has its own expressive capabilities. For example, **AssistantMessage** can carry tool-call metadata, whereas **ToolResponseMessage** is specialized for tool outputs. Do not cram all this information into a single text field and expect accurate reconstruction.

### 3.1. Creating a Message List in Java

The Java snippet below uses foundational Spring AI 1.x APIs to illustrate a prompt containing a system message, prior exchange messages, and the current question:

~~~java
import java.util.List;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;

public class MultiMessagePromptExample {

    private final ChatModel chatModel;

    public MultiMessagePromptExample(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public String askFollowUp() {
        List<Message> messages = List.of(
                new SystemMessage("Answer concisely in English."),
                new UserMessage("What is ChatMemory used for?"),
                new AssistantMessage(
                        "ChatMemory helps store and retrieve conversation context."),
                new UserMessage("Then what role does ChatMemoryRepository play?")
        );

        Prompt prompt = new Prompt(messages);
        ChatResponse response = chatModel.call(prompt);
        AssistantMessage answer = response.getResult().getOutput();

        return answer.getText();
    }
}
~~~

Elements in **List<Message>** are ordered in the sequence the model should read them. This is **one ChatModel call** with multiple messages; the code does not initiate four separate calls. The model call incurs cost for the entire context sent, including the history portion.

**ChatModel.call(prompt)** in the example takes a prompt and returns a **ChatResponse**. The result extracted from the response is an **AssistantMessage**. In production, handle missing results, network errors, token limits, and responses that do not contain plain text alone.

### 3.2. One Call with Multiple Messages Does Not Mean Multiple New Turns

In the code above, the first message is the system instruction; the next two messages are a prior Q&A turn; the last message is the current question. To enable the model to answer the new question, the application puts history into the prompt. That does not mean the application **re-creates** those old turns in storage every time it calls the model.

When the user asks a third question, you normally just retrieve existing history and append the new **UserMessage**. After receiving the answer, record only the newly completed interaction into history, avoiding duplicating existing messages.

## 4. Representing a Multi-Message Turn at the Business Layer

For observability or event persistence, an application may use an AI-library-independent data representation. The example below is solely an **illustrative application-defined schema**, not an official Spring AI API JSON request/response:

~~~json
{
  "conversationId": "conv-101",
  "turnId": "turn-002",
  "events": [
    {
      "sequence": 1,
      "role": "USER",
      "text": "Where is order A102?"
    },
    {
      "sequence": 2,
      "role": "ASSISTANT",
      "toolCalls": [
        {
          "id": "call-7",
          "name": "getOrderStatus",
          "arguments": { "orderId": "A102" }
        }
      ]
    },
    {
      "sequence": 3,
      "role": "TOOL",
      "toolCallId": "call-7",
      "name": "getOrderStatus",
      "result": { "status": "in_transit" }
    },
    {
      "sequence": 4,
      "role": "ASSISTANT",
      "text": "Order A102 is in transit."
    }
  ]
}
~~~

For the data to be read back accurately:

1. **conversationId** identifies the conversation; every turn in the conversation must be bound to the right user or tenant.
2. **turnId** identifies one logical turn; this is business metadata if you define it yourself, **not a mandatory attribute on every Spring AI Message**.
3. **sequence** defines message ordering. Do not rely solely on wall-clock timestamps because closely spaced events can share timestamps or execute concurrently.
4. **role** and role-specific fields must be preserved—especially **toolCallId**, tool name, arguments, and results when replaying a tool cycle is required.
5. **text / toolCalls / result** are distinct content shapes. For multimodal messages, the schema must also hold media references or representations and corresponding access policies.

### 4.1. Designing an Event DTO

A simple DTO for display, controlled logging, or event storage could be defined as:

~~~java
import java.time.Instant;
import java.util.Map;

public record ConversationEvent(
        String conversationId,
        String turnId,
        long sequence,
        Instant createdAt,
        String role,
        String text,
        Map<String, Object> details
) {}
~~~

This is an **application data model**, not a direct replacement for Spring AI's **Message** types. When converting to/from Spring AI Messages, handle each message type and preserve media, tool calls, and critical metadata. The **details** field needs an explicit schema, input validation, and security rules; do not treat an arbitrary **Map** as a long-term standard storage format.

If you need to store both display messages and prompt messages, clarify the two needs: the UI may only need the final answer, whereas faithfully replaying a tool cycle requires intermediate messages too. Do not indiscriminately persist tool arguments and outputs containing sensitive data.

## 5. From a Message List to ChatMemory

Constructing **List<Message>** manually is suitable when testing a single prompt. For multi-turn chat applications, fetching history, trimming windows, and persisting messages should be organized intentionally. Spring AI provides **ChatMemory** as the interface for reading/storing messages by conversation ID, and **ChatMemoryRepository** as the underlying storage layer.

~~~mermaid
flowchart TD
    U["Current request<br/>conversationId + UserMessage"] --> H["Read ChatMemory by conversationId"]
    H --> P["Assemble prompt in order:<br/>SYSTEM + history + current USER"]
    P --> M["ChatModel"]
    M --> A["AssistantMessage"]
    A --> W["Save new messages to ChatMemory"]
    W --> R["ChatMemoryRepository"]
    A --> C["Return answer to user"]
~~~

The diagram shows the logical flow for an application without intermediate tool calls. When using an Advisor, read/write steps attach to `ChatClient`'s processing chain and may not need manual wiring.

### 5.1. Creating Windowed Memory with InMemoryChatMemoryRepository

~~~java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;

ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(new InMemoryChatMemoryRepository())
        .maxMessages(20)
        .build();
~~~

**maxMessages(20)** limits by **message count**, not turn count or token count. A turn with four messages consumes more slots in the window than a turn with only two messages.

### 5.2. Manually Fetching History and Writing a USER–ASSISTANT Pair

The example below uses **ChatModel** directly, suitable for understanding a simple lifecycle **without tool calls**:

~~~java
import java.util.ArrayList;
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.prompt.Prompt;

public class ManualConversationService {

    private final ChatModel chatModel;
    private final ChatMemory memory;

    public ManualConversationService(ChatModel chatModel, ChatMemory memory) {
        this.chatModel = chatModel;
        this.memory = memory;
    }

    public String reply(String conversationId, String userText) {
        UserMessage currentUserMessage = new UserMessage(userText);

        List<Message> promptMessages = new ArrayList<>();
        promptMessages.add(new SystemMessage(
                "You are a Spring AI learning assistant. Answer in English."));
        promptMessages.addAll(memory.get(conversationId));
        promptMessages.add(currentUserMessage);

        AssistantMessage assistantMessage = chatModel
                .call(new Prompt(promptMessages))
                .getResult()
                .getOutput();

        memory.add(conversationId,
                List.of(currentUserMessage, assistantMessage));

        return assistantMessage.getText();
    }
}
~~~

Saved messages are retrieved once, then the **new message** is appended to the prompt. After receiving the answer, the application saves only **the two messages from the current turn**. If the entire prompt were saved back on every call, history would bloat and duplicate. This example omits retries, streaming, tool calls, and cases where the model returns an incomplete response; real applications must define persistence behavior for those scenarios.

**Note on order:** messages must be placed into the prompt in the right sequence. If an older `AssistantMessage` is placed after the current `UserMessage`, the model may misunderstand which question is newest. Do not merge roles into a single paragraph because doing so loses who said what.

## 6. The Same Turn Through ChatClient and MessageChatMemoryAdvisor

Spring AI allows using **MessageChatMemoryAdvisor** so `ChatClient` fetches and persists history through **ChatMemory**. In this setup, the application does not need to manually append `UserMessage`/`AssistantMessage` on every HTTP request.

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.model.ChatModel;

public class AdvisorConversationService {

    private final ChatClient client;

    public AdvisorConversationService(ChatModel model, ChatMemory memory) {
        this.client = ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }

    public String reply(String conversationId, String message) {
        return client.prompt()
                .system("You help users learn Spring AI in English.")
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

On the first call, pass **conversationId=conv-101** with content "I want to learn about ChatMemory". On the second call, keep **conv-101** with content "What mechanism does it use to retrieve history?". The Advisor brings relevant prior context into the new call according to memory configuration.

Conversely, if **conv-102** is used, `ChatMemory` treats it as a separate history space. **Conversation IDs must be bound to user/tenant identity at the application layer.** Never assume knowing an ID grants permission to read its history.

**Do not simultaneously use manual persistence from Section 5.2 and automatic Advisor persistence for the same turn** without a clear strategy; if both persist, a message pair can be saved twice. Designate a single place responsible for updating history, or build an idempotent deduplication mechanism.

### 6.1. Does the Advisor Persist the Entire Tool Cycle?

That is a question that must be verified per Spring AI version and per tool configuration. Although a tool-using turn logically comprises four messages, an Advisor only guarantees what its contract/implementation actually reads and writes.

When **audit** requirements demand full reconstruction of tool calls, arguments, results, timestamps, and order, define a separate event-logging policy or tool-cycle persistence mechanism. **Do not treat "the Advisor saves everything" as audit proof.** For history injected into prompts, also verify whether tool messages are preserved, stripped, or edited before sending to the model.

## 7. Window Limits: Message Count and Turn Integrity

A window policy may fetch the latest N messages instead of the full history. This usually reduces prompt size and cost, but introduces trade-offs:

| Scenario | Risk | Mitigation |
|---|---|---|
| Trimming at **20 messages** | Number of retained turns fluctuates when turns have varying message counts | Track message count, token length, and turn count together |
| Multi-step tool-call turns | Window may drop the message requesting the tool call or its paired result | Validate message chain integrity; keep required groups intact or summarize |
| Very long user messages | Keeping few messages can still exceed the token budget | Measure tokens and bound content or summarize |
| Concurrent requests on the same conversation ID | Can scramble order or create duplicate writes | Use sequence numbers, concurrency coordination, or appropriate locking |
| Stale data | History is no longer accurate | Clarify data freshness and re-query authoritative sources |

For example, a turn with **USER → ASSISTANT(tool call) → TOOL → ASSISTANT** occupies four messages. If you keep only the last three messages, the prompt may lack the original request even though the tool response remains. Depending on the model provider, a sequence containing a `ToolResponseMessage` without its corresponding `AssistantMessage` may be rejected or misinterpreted. When handling tool-using history, **verifying message chain integrity** is just as important as bounding message counts.

**MessageWindowChatMemory** bounds message count per configuration. It is not a turn-based summarizer or an automatic token-budget checker. If your requirements demand preserving complete turns, design an appropriate history persistence/selection policy and verify it at the application layer.

## 8. Consistency When Persisting and Replaying History

Ordered messages do not guarantee proper persistence and replay if the system processes asynchronously or runs across multiple instances.

### 8.1. Three Invariants to Preserve

1. **Right conversation.** Messages from conversation A must never leak into conversation B. Enforce access checks at the API and during data retrieval.
2. **Right order.** Tool responses must appear after their corresponding tool-call requests; final answers must follow the data they rely on.
3. **No duplicate writes.** Retries or two components both saving can create duplicate messages. Use event IDs / idempotency keys on write operations when needed.

### 8.2. When to Persist?

In simple applications, you typically persist the **USER–ASSISTANT pair after receiving a complete response**. However, that approach misses failed requests. If the business needs to track failed attempts, record **TURN_STARTED**, **TURN_COMPLETED**, and **TURN_FAILED** events in a separate event store or store explicit per-turn statuses.

For streaming, define **when an AssistantMessage is considered complete** and whether partial content chunks are ever persisted. Saving half a turn can cause the next call to feed incomplete model outputs into the prompt.

When two concurrent requests arrive for the same conversation ID, define a policy: sequential per-thread processing, optimistic conflict checks with version/sequence numbers, or explicit acceptance ordering. A durable repository supports multi-instance storage, but does not solve write-ordering conflicts on its own.

## 9. Messages, Semantic Memory, and Private Data

**ChatMemory** usually stores and retrieves message history by conversation ID. A **Vector Store** is suited for finding semantically relevant snippets, such as knowledge notes the user permitted for reuse. In applications combining both:

~~~mermaid
flowchart TD
    Q["Current question"] --> H["ChatMemory: recent conversation history"]
    Q --> S["Vector Store: retrieve relevant info"]
    H --> P["Assemble prompt per context policy"]
    S --> P
    P --> L["ChatModel generates response"]
~~~

Do not conflate **ordered message history** with **similarity-retrieved documents**: a Vector Store does not automatically preserve USER–ASSISTANT–TOOL ordering and is usually insufficient for replaying a tool cycle. If both are needed, manage IDs, data versions, and retrieval policies separately for each source.

Things to control when representing and persisting multi-message turns:

- **Privacy:** avoid storing identifiers, secrets, or full tool payloads unnecessarily; define retention periods, read/delete rights, and log controls.
- **Authorization:** filter both `ChatMemoryRepository` and Vector Store by user/tenant; never rely solely on client-supplied IDs.
- **Cost:** message count, content length, images/media, and tool call rounds all affect processing cost.
- **Consistency:** manage ordering, retries, failed turns, and synchronization when multiple clients update the same conversation.
- **Context quality:** information retrieved from a Vector Store must be verified for source and freshness; an old message does not guarantee current state.

## 10. Hands-On Exercises

### Exercise 1 — Diagramming a Multi-Message Turn

Given the request "What is the weather in Hanoi today?" and a **getWeather** tool, build a four-message table: USER, ASSISTANT(tool call), TOOL, ASSISTANT(final answer). Specify the order and the ID linking the tool call with its result. Use mock data; no real weather service call is needed.

**Pass criteria:** readers can clearly distinguish the user question, tool request, tool output, and final answer.

### Exercise 2 — Building a Prompt from History

Use **List<Message>** to create a system message and one prior Q&A turn, then append a new user message. Print the roles and order of messages before calling the model. Explain why the new question must be at the end of the conversation list.

**Pass criteria:** a single model call receives multiple messages in the proper order; the application does not re-save old history as new turns.

### Exercise 3 — Testing Memory by Conversation ID

Configure **MessageWindowChatMemory** with a limit of 6 messages. Create two conversations **conv-a** and **conv-b**, each with distinct messages. Retrieve and verify histories do not mix. Continue adding messages to **conv-a** to observe the window behavior.

**Pass criteria:** you can explain why "6 messages" does not equal "6 turns" and why a tool-calling turn can occupy more slots.

### Exercise 4 — Concurrency and Security Analysis

Suppose two requests arrive for **conv-a** almost simultaneously; one invokes a tool and the other responds with text only. Design sequence numbers and processing rules to persist the correct order. Then describe how to enforce authorization if another user tries sending the same conversation ID.

**Pass criteria:** identifies risks of scrambled order, duplicate writes, and history leakage; proposes at least one mitigation per risk.

## 11. Self-Assessment Questions

1. Why can a chat turn contain more than two messages?
2. How do an **AssistantMessage** containing tool-call requests and a **ToolResponseMessage** differ?
3. Why is preserving the right message order necessary when building a Prompt?
4. How do **Conversation ID** and **turn ID** serve two different purposes?
5. When using **MessageChatMemoryAdvisor**, why should you not manually save the same USER–ASSISTANT pair into `ChatMemory` again?
6. Why can message-count windowing cut off part of a tool cycle?
7. Can a Vector Store replace storing ordered messages? Explain.
8. If an application stores tool outputs containing private information, what controls are required?

## 12. Summary

To properly represent a multi-message conversation turn, preserve **role, content, order, and relationships** among messages. A turn can start with a **UserMessage**, include intermediate **AssistantMessage** and **ToolResponseMessage** steps, and conclude with the assistant's final answer. A **Prompt** is how messages are selected and combined for sending to the model; a **conversation** is a sequence of turns managed under a conversation identifier.

In Spring AI, **Message** and **Prompt** represent data passed to the model; **ChatMemory**, **ChatMemoryRepository**, and **MessageChatMemoryAdvisor** support maintaining history across turns. When designing memory, account for message windows, tool-chain integrity, per-user authorization, cost, and concurrent request recording. These principles ensure history can be retrieved accurately and used safely in subsequent turns.
