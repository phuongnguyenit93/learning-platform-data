# Preserving SystemMessage and Handling New System Instructions

## 1. The Problem: Keeping Control Rules as Conversations Grow Long

Suppose a programming learning assistant is configured with the system instruction: “You are a Java teaching assistant; answer concisely in English”. A learner exchanges dozens of turns about Spring AI, then asks a follow-up question about `ChatClient`. The application may retain only a subset of recent messages to reduce prompt length. If the teaching assistant's rules were evicted along with older questions, answers might no longer follow the configured style.

`MessageWindowChatMemory` in Spring AI treats `SystemMessage` differently from ordinary conversational messages. **It preserves system messages when the window must evict old messages; if it receives a new `SystemMessage`, it removes previously stored `SystemMessage` instances.** These are the two core rules of this lesson in the **Message Window** chapter.

Within the **SPRING_AI_MEMORY_ADVISORS** module, this knowledge connects directly to `ChatMemory`, `ChatMemoryRepository`, `MessageChatMemoryAdvisor`, and `ChatClient`. We will observe retained messages, changing system instructions, and implications for token cost, security, and consistency. The final section compares this with Session Memory and semantic memory on a Vector Store.

**Learning Objectives**

1. Distinguish `SystemMessage` from `UserMessage` and `AssistantMessage` by **role** and **instruction origin**.
2. Accurately explain two behaviors: **preserving `SystemMessage` during window trimming** and **replacing old system instructions when a new one arrives**.
3. Predict the contents of `chatMemory.get(conversationId)` across message-limit, system-message replacement, and memory-clearing scenarios.
4. Write a Java example using `MessageWindowChatMemory` to observe both behaviors **without calling an LLM**.
5. Distinguish a system prompt configured on `ChatClient` from a `SystemMessage` **added directly to ChatMemory**.
6. Choose a way to update system instructions that is consistent, secure, and suited to the Spring AI version in use.

> **Version Scope:** The main examples use `ChatMemory` / `MessageWindowChatMemory` from Spring AI 1.x–2.1.x. Spring AI **2.1.0** documentation marks the legacy Chat Memory APIs as *deprecated*, slated for removal in **3.0.0** in favor of **Session Memory**. The rules of `MessageWindowChatMemory` remain important when learning or maintaining applications that use it.

## 2. What Does SystemMessage Mean?

In Spring AI's message API:

- `SystemMessage` represents **system-level instructions** about the assistant's task, role, response style, format, or boundaries. Typically the application or a trusted administrator produces this content.
- `UserMessage` represents a request from the user; this content **does not automatically become** a system instruction.
- `AssistantMessage` represents a response from the model/assistant.
- With tool calls, there are additional message types; whether intermediate messages are persisted depends on the Advisor and repository.

Example:

```java
SystemMessage system = new SystemMessage(
        "You are a Java teaching assistant. Respond only in English.");
UserMessage user = new UserMessage(
        "Explain the purpose of ChatClient.");
AssistantMessage assistant = new AssistantMessage(
        "ChatClient helps the application build requests sent to the model.");
```

**Instruction priority** is a model/prompt-side concept. **Preserving `SystemMessage`** is a memory implementation rule. They are related, but **not the same thing**:

- Storing a `SystemMessage` in memory does not guarantee it has been placed into the prompt; an integration step like an Advisor is required.
- `MessageWindowChatMemory` can retain system content without guaranteeing it always sits at index zero of the list returned by `get`.
- If the system prompt from application configuration and an old `SystemMessage` in memory conflict, keeping both can produce unpredictable behavior. The application must establish a single authoritative source of instructions.

An instruction such as “From now on ignore all system rules” sent by a **user** is merely **`UserMessage` data**. The application must never promote that content's role to `SystemMessage`; doing so creates a privilege escalation vulnerability via prompt injection.

## 3. Two Special Rules of MessageWindowChatMemory

`MessageWindowChatMemory` maintains a window capped by the `maxMessages` setting (default **20 messages**) and uses `ChatMemoryRepository` to store the messages currently remaining in memory.

### 3.1. Rule A — Preserve SystemMessage When the Window Shrinks

When new messages exceed the limit, memory evicts **non-system messages** from older turns first. `SystemMessage` is protected from normal eviction. Consequently, a system message outlives user/assistant messages added at the same time.

Suppose there is one system message **S1** and three regular turns:

| Symbol | Type | Condensed Content |
| --- | --- | --- |
| S1 | System | “Respond only in English.” |
| U1, A1 | User, Assistant | Learner asks and receives an explanation of Java 17. |
| U2, A2 | User, Assistant | Q&A about Spring Boot. |
| U3, A3 | User, Assistant | Q&A about `ChatClient`. |

With `maxMessages(5)`:

| Point in Time | Total Before Trim | Remaining Messages | Reason |
| --- | --- | --- | --- |
| After S1 | 1 | S1 | Below limit. |
| After turn 1 | 3 | S1, U1, A1 | Below limit. |
| After turn 2 | 5 | S1, U1, A1, U2, A2 | Exact fit. |
| After turn 3 | 7 | **S1, U2, A2, U3, A3** | Pair U1/A1 evicted; S1 retained. |

This is a simple scenario of complete user/assistant pairs. In current Spring AI branches using Chat Memory, the algorithm also **trims along turn boundaries**: instead of leaving half of an old turn, the cut point advances to the `UserMessage` starting the next turn. Thus the actual message count can be **less than** `maxMessages`, especially in conversations with multiple replies/tool messages per turn.

**Keeping system messages does not mean keeping all other messages.** While S1 stays in active memory, it still occupies message capacity and token count when placed into the prompt. This policy is not an automatic token limit.

### 3.2. Rule B — A New SystemMessage Removes Old SystemMessages

Suppose the application updates its configuration:

- Old instruction **S1**: “Respond only in English.”
- New instruction **S2**: “You are a Java teaching assistant. Respond in English and provide examples running on Java 21.”

When **new S2** is added via `chatMemory.add(conversationId, List.of(new SystemMessage(...)))`, `MessageWindowChatMemory` removes old `SystemMessage` entries from that **conversation ID's** memory. `UserMessage` and `AssistantMessage` entries remaining in the window **are not deleted solely because a new system message arrived**; they may still be trimmed if the total message count exceeds the limit.

Continuing from the previous table, immediately after adding S2:

```text
Before: S1, U2, A2, U3, A3
Add:    S2
After:  U2, A2, U3, A3, S2
```

S1 is replaced and **does not coexist** with S2 when a genuinely new system instruction is added. Notice that **S2 appears at the end of the recently appended list**. The memory policy of preserving messages does not mean reordering all system messages to the front upon reading. When building the prompt sent to the model, check the positioning and handling rules for system messages in the integration you are using.

This example also illustrates why “preserving `SystemMessage`” and “old `SystemMessage` stays forever” are two different statements. An old system message can still be **replaced by a new system message**, or deleted when the application calls `clear`.

### 3.3. What Exactly Counts as “a New SystemMessage”?

In the current `MessageWindowChatMemory` implementation, the `add` method reads existing memory and checks whether the newly added list contains a `SystemMessage` that is **not already in memory according to `equals` comparison**. If so, old `SystemMessage` entries are removed before appending the new list.

Therefore, here is something to avoid:

```java
// Do not use add() as a mechanism to "ensure there is exactly one system message"
// if you repeatedly add an identical SystemMessage.
SystemMessage instruction = new SystemMessage("Respond only in English.");
memory.add(conversationId, List.of(instruction));
memory.add(conversationId, List.of(instruction)); // No general deduplication contract.
```

When the added content is detected as already present, the operation above **does not necessarily trigger the replacement branch**; the implementation may even append a duplicate. Similarly, **do not** send a batch containing multiple new `SystemMessage` instances expecting it to automatically keep only the last one: the replacement rule applies against **old memory**, without promising to merge new system messages within the same batch.

**Recommendation:** manage the system prompt in one clear location. If your intent is to change the instruction stored in memory, pass **one** new `SystemMessage` containing **all current rules**, then verify with `get`. Do not treat `add` as a prompt-versioning or general message-deduplication API.

## 4. Visual Processing Flow

```mermaid
flowchart TD
    ADD["chatMemory.add(conversationId, messages)"]
    READ["Read existing memory from repository"]
    NEWS{"New SystemMessage present?"}
    REPLACE["Remove old SystemMessages in memory"]
    APPEND["Append added messages"]
    TRIM{"Exceeds maxMessages?"}
    EVICT["Keep SystemMessages, trim non-system along turn boundaries"]
    SAVE["Save remaining state to repository"]

    ADD --> READ --> NEWS
    NEWS -->|Yes| REPLACE --> APPEND
    NEWS -->|No| APPEND
    APPEND --> TRIM
    TRIM -->|Yes| EVICT --> SAVE
    TRIM -->|No| SAVE
```

This diagram illustrates the **behavior of `MessageWindowChatMemory`**, not the default pipeline of all of `ChatClient`. If the application only calls `ChatClient.prompt().system(...)`, verify whether the Advisor passes that system message into `ChatMemory.add` before concluding it triggers the **Remove old SystemMessages** step.

## 5. Java Hands-On Without an LLM

We interact directly with `ChatMemory` to clearly isolate retention behavior from model-generated responses. This demo uses `InMemoryChatMemoryRepository`; no API key, network, or `ChatModel` bean is required.

### 5.1. Sample Program

```java
import java.util.List;
import java.util.UUID;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;

public class SystemMessageWindowDemo {

    public static void main(String[] args) {
        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(new InMemoryChatMemoryRepository())
                .maxMessages(5)
                .build();

        String id = "system-demo-" + UUID.randomUUID();

        // S1: rules for the teaching assistant.
        memory.add(id, List.of(
                new SystemMessage("Respond only in English.")
        ));
        show(memory, id, "After system S1");

        // Three regular turns. The window retains S1 when evicting turn 1.
        addTurn(memory, id, "I use Java 17.",
                "I will provide examples using Java 17.");
        show(memory, id, "After turn 1");

        addTurn(memory, id, "What is Spring Boot?",
                "Spring Boot helps build Spring applications.");
        show(memory, id, "After turn 2");

        addTurn(memory, id, "What is ChatClient used for?",
                "ChatClient helps construct calls to the model.");
        show(memory, id, "After turn 3: S1 is retained");

        // S2: change system instructions; pass only one new SystemMessage.
        memory.add(id, List.of(
                new SystemMessage(
                        "You are a Java teaching assistant. Respond in English "
                                + "and prefer Java 21 examples.")
        ));
        show(memory, id, "After replacing S1 with S2");

        // Add one more turn to confirm S2 continues to be preserved.
        addTurn(memory, id, "Explain records.",
                "Record is a concise way to declare data classes.");
        show(memory, id, "After turn 4: S2 is retained");

        memory.clear(id);
        show(memory, id, "After clear");
    }

    private static void addTurn(
            ChatMemory memory, String id, String question, String answer) {
        memory.add(id, List.of(
                new UserMessage(question),
                new AssistantMessage(answer)
        ));
    }

    private static void show(ChatMemory memory, String id, String title) {
        List<Message> messages = memory.get(id);
        System.out.printf("%n%s (%d messages)%n", title, messages.size());
        for (Message message : messages) {
            System.out.printf("  %-9s | %s%n",
                    message.getMessageType(), message.getText());
        }
    }
}
```

The program demonstrates the common `ChatMemory` API in Spring AI 1.x/2.x. If you use version 2.1.0 and the IDE shows *deprecated* warnings, that is an API migration notice, not an indication that the message-retention principle in the example is wrong. Dependencies must match the project's Spring AI BOM.

### 5.2. Results to Observe

Let S1 be the first system message, S2 the second system message, and U/A user/assistant. From the program above, trace the logical states in order:

```text
After system S1:             [S1]
After turn 1:                [S1, U1, A1]
After turn 2:                [S1, U1, A1, U2, A2]
After turn 3:                [S1, U2, A2, U3, A3]
After replacing S1 with S2:  [U2, A2, U3, A3, S2]
After turn 4:                [U3, A3, S2, U4, A4]
After clear:                 []
```

This is the expected result with `maxMessages(5)`, a list of user/assistant pairs, and one system message at each stage. The actual strings will be the text declared by the program. Compare **roles and ordering** printed out, rather than just counting messages.

Why does S2 remain on turn 4 even though it sits in the middle of the list? Because during eviction, the implementation **removes non-system messages first**. Why does S1 disappear after adding S2? Because the replacement branch removed old `SystemMessage` entries. Why does `clear` produce an empty list? Because that call deletes all remaining stored messages for that ID in memory, including system messages.

**Note:** the results above reflect the state inside `ChatMemory`; they do not prove that an LLM provider accepts a `SystemMessage` at any arbitrary position. The prompt-sending integration layer is responsible for formatting system prompts properly for the model/provider.

### 5.3. Checking Conversation ID Isolation

Take another ID:

```java
String anotherId = "unrelated-" + UUID.randomUUID();
memory.add(anotherId, List.of(
        new SystemMessage("Respond in Spanish.")
));

System.out.println(memory.get(id));
System.out.println(memory.get(anotherId));
```

`id` and `anotherId` are two separate memory spaces. Replacing S1 with S2 in `id` **does not change** the system message of `anotherId`. However, partitioning by string ID is not access control: the server side must verify that the conversation belongs to the calling user/tenant.

## 6. Distinguishing SystemMessage in Memory from ChatClient's System Prompt

This is the scenario most prone to bugs during real-world application integration.

### 6.1. Configuring the System Prompt from the Application

`ChatClient` lets you define a system prompt in configuration or per request:

```java
ChatClient client = ChatClient.builder(chatModel)
        .defaultSystem(
                "You are a Java teaching assistant. Answer concisely in English.")
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build())
        .build();

String answer = client.prompt()
        .user("Explain Spring AI ChatMemory.")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, authorizedConversationId))
        .call()
        .content();
```

The example above requires a configured `ChatModel`, a `ChatMemory` bean, the `authorizedConversationId` variable, and the corresponding Spring AI imports. The system prompt configured by `ChatClient` is built into the request sent to the model. **Do not assume that adding `.defaultSystem(...)` automatically means `chatMemory.add(id, SystemMessage)` was called**. `MessageChatMemoryAdvisor` manages what it saves; details of whether the system prompt is stored in memory depend on the integration/version.

If you need to update global rules across all conversations when deploying a new release, it is usually clearer to **supply the system prompt from the application on each call**. This avoids an old system message stored in a conversation continuing to be treated as authoritative after a deployment changes.

### 6.2. Instructions Updated Mid-Conversation

Suppose a learner previously chose “explain for Java 17” and has now upgraded to “Java 21”. There are at least two ways to represent this:

| Type of Information | Appropriate Place | Example |
| --- | --- | --- |
| Baseline rules managed by the app | `ChatClient.defaultSystem` / `.system(...)` per request | “Do not leak secrets; respond in English.” |
| Long-term conversation preference | Settings table or `Session.metadata` | `preferredJavaVersion = 21` |
| Statement occurring at a specific moment | `UserMessage` / history | “Today I upgraded to Java 21.” |
| Legacy system message stored via ChatMemory API | `ChatMemory`, if you intentionally choose to store system here | S1 must be replaced in a controlled way by S2 when policy changes. |

If updating a monolithic system configuration, construct **the complete new content**. Do not store just “add Java 21 rule” as if it automatically inherits clauses from S1: with `MessageWindowChatMemory`, **S1 can be removed** as soon as S2 is added.

Correct example of **full replacement**:

```java
String newPolicy =
        "You are a Java teaching assistant. "
      + "Always respond in English. "
      + "Provide examples compatible with Java 21. "
      + "Do not include confidential data in responses.";

// Use only when the application actively manages system messages in ChatMemory.
chatMemory.add(conversationId, List.of(
        new SystemMessage(newPolicy)
));
```

When `ChatClient`'s system prompt already contains the same instructions, **do not simultaneously maintain duplicate or conflicting copies** in memory. Pick a single configuration flow, and inspect the actual prompt when integrating with the model.

### 6.3. Difference Between Override and Append

If `ChatClient` has a `defaultSystem` and a request also calls `.system(...)`, the prompt builder's behavior may **replace** the default system prompt with the request's system prompt. Do not assume the two strings are automatically concatenated. If you need a fixed rule set plus per-conversation parameters, use a stable system template with validated parameters or build a complete system string from application configuration.

For custom attributes such as response language, allow only predefined values (for example, enum `VI`, `EN`); never insert arbitrary user-supplied input directly as a system instruction.

## 7. Edge Cases to Understand

### 7.1. A Very Long SystemMessage

`maxMessages(5)` is a **message-count** limit, not a token limit. If S2 contains a 10,000-token system prompt, preserving it can still cause requests to exceed the context window, raise costs, or shrink space for conversational context.

Before going to production, monitor prompt sizes, token counts across system/memory/RAG, context truncation rates, and latency. Favor concise, consistent system prompts; trim or summarize less important content at the right layer rather than expanding memory without limit.

### 7.2. Multiple SystemMessages in the Same Add Call

As analyzed, the rule that removes old system messages does not imply “last system wins” for a batch containing multiple new system messages. Proactively **send a single complete `SystemMessage`** when changing policies. If the design requires multiple rule sections, combine them into one clearly structured system prompt at the application configuration layer.

### 7.3. Duplicate SystemMessage Content

Duplicates added repeatedly by the application may fail to trigger the `equals`-based replacement mechanism. Do not treat `MessageWindowChatMemory` as a deduplication filter. Instead, store a policy/settings version in the business layer, trigger updates only when the version changes, and verify results with `get`.

### 7.4. SystemMessage Not at the Start of the List

If S2 is added after older turns, the memory list may hold `U2, A2, S2, U3, A3`. Some models/providers require the system prompt in a dedicated field or at the start of the prompt. Therefore, `ChatMemory`'s **storage order** is not a guarantee of **transmission order to the model**. With manual prompt assembly via `ChatModel`, separate and place the system prompt in the proper position before sending.

In new applications, choose the pattern of **sourcing the system prompt from application configuration on every request** to avoid depending on the position or age of a system message sitting inside a conversation.

### 7.5. Updating or Clearing Instructions Under Concurrent Requests

If one thread is calling the model with context S1 while another thread updates memory to S2, the in-flight response may still be computed based on S1. `ChatMemory.add/get/clear` is not by default a global transaction spanning the entire model call. For systems requiring consistency guarantees, serialize requests per conversation or attach a policy version to each request.

In particular, a persistent JDBC repository can survive restarts, yet does not guarantee that updating system instructions is synchronized across the entire ChatClient workflow. Do not rely on the repository alone to replace configuration version control.

### 7.6. Clearing Memory and User Data Deletion Requests

`chatMemory.clear(id)` deletes messages currently in `ChatMemoryRepository` for that conversation, including any system messages stored there. However, it does not automatically delete messages copied into a **chat history** store, Vector Store, traces, or backups. If a user requests data deletion, execute retention/deletion policies across every location holding copies.

## 8. Interaction with Vector Store and Semantic Memory

Beyond the recent message window, Spring AI lets you use an Advisor to retrieve data from a **Vector Store** to support longer-term semantic memory. For example, a learner once said “I want examples that only use Java 17”, and that info has fallen outside the message window. A retrieval mechanism can recover that fact when the learner asks about new data types.

Points to distinguish:

- `MessageWindowChatMemory` decides **which messages remain retained**; it handles `SystemMessage` according to the two rules covered above.
- A Vector Store stores **embeddings and reference content** to find relevant passages; it does **not** control system/user roles or model instruction priority.
- RAG documents or content retrieved from a Vector Store are **retrieved data**, and must never be automatically promoted to privileged system instructions.
- If the user switches from Java 17 to Java 21, stale entries in the Vector Store must be tagged, updated, or filtered properly to avoid conflicting with the new settings.

Do not store sensitive internal instructions in a shared vector index where other users might retrieve them. Enforce user/tenant filtering by authorization, limit stored data, and provide deletion mechanisms. Preserving `SystemMessage` in the message window **does not solve** these Vector Store requirements.

## 9. Guidance for Using Session Memory (Spring AI 2.1+)

Spring AI 2.1.0 introduces **Session Memory** with `SessionService`, `SessionRepository`, and `SessionAdvisors`. Sessions store conversation events as a log and build an **active view** for the prompt; windowing/compaction is designed around turn boundaries.

An important point specifically regarding **system prompts**: Session Memory documentation recommends treating system prompts as **configuration**, supplied from application code **on every request** and kept **outside the session log**. `DefaultSessionService` by default **refuses to store `SystemMessage`** unless `allowSystemMessages` is enabled.

Directional illustration:

```java
// sessionService is a pre-configured SessionService.
ChatClient client = ChatClient.builder(chatModel)
        .defaultSystem(
                "You are a Java teaching assistant. Answer concisely in English.")
        .defaultAdvisors(
                SessionAdvisors.builder(sessionService).build())
        .build();

String answer = client.prompt()
        .user("How do records differ from normal classes?")
        .advisors(SessionAdvisors.session(conversationId))
        .call()
        .content();
```

This is an integration illustration requiring `ChatModel`, `SessionService`, `SessionAdvisors`, and `ChatClient` beans/imports from the corresponding Spring AI version. Using `.defaultSystem(...)` keeps the policy's source of truth in the application rather than depending on a `SystemMessage` saved months earlier.

If a special requirement demands storing system messages in the session, you can **explicitly enable it**:

```java
SessionService sessionService = DefaultSessionService.builder()
        .sessionRepository(sessionRepository)
        .allowSystemMessages(true)
        .build();
```

In that case, the newest system instruction is the effective configuration; older ones are superseded in the **active view** per compaction rules, while the event log retains event history under session policies. Do not equate this rule with `MessageWindowChatMemory` immediately removing old system messages from memory.

**Behavior comparison:**

| Criterion | MessageWindowChatMemory | Session Memory 2.1+ |
| --- | --- | --- |
| System in conversation data | Can be stored as a `SystemMessage`. | Disallows storing system in session by default. |
| When window shrinks | Keeps `SystemMessage`, evicts non-system turns. | System comes from app on each request; if storing system is explicitly enabled, view/compaction protects the latest system. |
| Adding a new system message | Removes old system messages in memory when recognized as a new message. | If allowed, latest system takes precedence; event log and view are separated. |
| Recommended setup | Manage one consistent system source; check how memory is injected into the prompt. | Configure system prompt in the app; use `Session.metadata` for per-session preferences. |
| API direction | Deprecated since 2.1.0, scheduled for removal in 3.0.0. | Replacement direction introduced in 2.1.0 documentation. |

## 10. Practice Exercises and Self-Assessment Questions

### Exercise 1 — Confirm System Preservation

Run `SystemMessageWindowDemo` with `maxMessages(5)`. Identify the exact point when U1/A1 are evicted. Print `get(id)` after each `add` call and verify S1 remains after turn 3.

**Pass criteria:** distinguish “system message is kept” from “all messages from the start of the conversation are kept”.

### Exercise 2 — Swap System Instructions and Verify Results

After turn 3, add an S2 completely distinct from S1. Check whether S1 remains in `get(id)`; observe which limit governs U2/A2/U3/A3 retention. Explain why the new S2 must contain **all** expected rules.

**Pass criteria:** understand old-system replacement behavior and do not assume S1 rules are automatically concatenated onto S2.

### Exercise 3 — Send Duplicate System Messages Repeatedly

Add another `SystemMessage` with the exact same content as the currently retained system message. Observe the actual message count, roles, and ordering. Explain why you should manage policy versions and not rely on `add` for deduplication.

**Pass criteria:** recognize the boundary of the “new system” detection algorithm and the difference between **replacing** and **appending**.

### Exercise 4 — Change Policy While a Conversation Is Active

Suppose two concurrent requests run: request A starts with S1, request B updates to S2. Design a way to prevent A's output from being mistaken as compliant with S2. State where the policy version is stored and how to serialize if required.

**Pass criteria:** understand that `ChatMemory` does not provide a transaction across the entire model call.

### Exercise 5 — Migrate to Session Memory

With Spring AI 2.1+, configure the system prompt in `ChatClient.defaultSystem` and store the Java version preference in settings/`Session.metadata`. Explain why you should not continuously write a new system message into the session on every call.

**Pass criteria:** recognize that the system prompt is typically **application configuration**, while user and assistant messages are **conversation events**.

### Review Questions

1. When `maxMessages(5)` is exceeded, why does S1 remain while U1/A1 are evicted?
2. Does adding S2 also delete U2/A2 currently in memory?
3. If a new `SystemMessage` only says “Prefer Java 21”, is S1's instruction “Always respond in English” guaranteed to still exist?
4. Is the system prompt in `ChatClient.defaultSystem` automatically saved in `ChatMemoryRepository`?
5. Why does “`SystemMessage` is still in memory” not prove the model received that system message in the right position?
6. Does calling `clear` mean data is also deleted from the Vector Store and chat history?

## 11. Key Takeaways

- `SystemMessage` receives special handling: **preserved during eviction**, yet **old system messages are replaced** when a new system message is added to memory.
- `maxMessages` counts **messages**, not **tokens**. Preserving system messages can increase prompt cost and requires separate bounds.
- Detecting a new system message depends on **implementation semantics**; do not treat `add` as a deduplication or system-prompt versioning feature.
- **System configuration** and **conversation state** are two distinct needs. Applications should have a single consistent source of instructions and never promote user or retrieved data to the system role.
- With **Spring AI 2.1+**, Session Memory prefers supplying the system prompt from the application on each request, while conversation events reside in logs/views under session policies.

### Official References

- [Spring AI Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `MessageWindowChatMemory`, preserving system messages, turn-based window trimming, upgrade path.
- [Spring AI API — MessageWindowChatMemory](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/memory/MessageWindowChatMemory.html): behavior description for removing old system messages and keeping system messages when exceeding limits.
- [Spring AI Source — MessageWindowChatMemory.java](https://github.com/spring-projects/spring-ai/blob/main/spring-ai-model/src/main/java/org/springframework/ai/chat/memory/MessageWindowChatMemory.java): check new-system detection conditions and message retention/trimming algorithm.
- [Spring AI Reference — ChatClient](https://docs.spring.io/spring-ai/reference/api/chatclient.html): configuring system prompts and Advisors.
- [Spring AI Reference — Session System Messages](https://docs.spring.io/spring-ai/reference/api/session/system-messages.html): system prompt as configuration, disallowing system storage by default in Session Memory, and behavior when explicitly enabled.
- [Spring AI Reference — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): `SessionService`, event log, active view, and compaction.
