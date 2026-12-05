# Rules for Evicting Old Messages When Exceeding Window Size

> **Chapter:** Message Window  
> **Module:** SPRING_AI_MEMORY_ADVISORS  
> **Focus:** `MessageWindowChatMemory`, `ChatMemory`, `ChatMemoryRepository`, `MessageChatMemoryAdvisor`, and context limits when using `ChatClient`.  
> **Version for practice:** Spring AI **2.0.x**; changes from **2.1.x** are noted separately. Examples use Java 17+ and do not require calling a paid AI model.

## 1. The Problem: History Longer Than the Context Window

Language models do not automatically remember past conversations. The application must resend the necessary messages in each request. If every turn sends the **entire** history, the prompt becomes long, consumes tokens, raises costs, and can eventually exceed the model's limits.

In Spring AI, `ChatMemory` manages the portion of history that will be used as context; `ChatMemoryRepository` handles storing and retrieving the message list. `MessageWindowChatMemory` is a `ChatMemory` strategy with a message-count limit. When the window is full, it selects old messages to evict from **active memory** to preserve recent context.

For example, a learner asks the assistant:

1. `USER`: “I am learning Spring AI.”
2. `ASSISTANT`: “We can start with ChatClient.”
3. `USER`: “What does a Memory Advisor do?”
4. `ASSISTANT`: “It adds history into the prompt.”
5. `USER`: “So what happens when history gets too long?”

You cannot simply slice off the first three messages or pick the last four messages blindly without considering roles: you might keep a reply while losing its corresponding question. The window mechanism needs to preserve a **meaningful conversational thread** and system instructions.

### Objectives

After this lesson, you will be able to:

- Explain accurately what `maxMessages` counts, what its default is, and when eviction (removal from the window) occurs.
- Simulate the rules for keeping `SystemMessage` and evicting **whole turns** when exceeding the threshold.
- Predict the result of `chatMemory.get(conversationId)` after multiple message additions.
- Connect `MessageWindowChatMemory` with `ChatMemoryRepository` and `MessageChatMemoryAdvisor`.
- Evaluate implications for data, privacy, token cost, and concurrent requests.

## 2. Three Concepts to Distinguish

| Concept | Meaning | Saves Full Conversation? |
| --- | --- | --- |
| **Chat memory** | Messages selected to be sent back to the model on the next call | **Not guaranteed** |
| **Chat history** | Full record of turns, sufficient for display, lookup, or auditing | Yes, if the application builds a dedicated store |
| **Model context window** | Token limit the model can process in a single request | Not a storage layer |

`maxMessages(10)` means **at most around 10 `Message` objects actively managed** under the window rule, not 10 Q&A pairs, 10,000 characters, 10 tokens, or 10 minutes. A turn with only USER and ASSISTANT typically has 2 messages; a turn calling multiple tools can have more.

Diagram:

```mermaid
flowchart LR
    CLIENT["User"] --> ADVISOR["MessageChatMemoryAdvisor"]
    ADVISOR --> MEMORY["MessageWindowChatMemory<br/>maxMessages = N"]
    MEMORY <--> REPO["ChatMemoryRepository"]
    ADVISOR --> MODEL["ChatClient / Model"]
    HISTORY["Full chat history store<br/>(separately designed)"] -.-> CLIENT
```

`ChatMemoryRepository` holds the memory data that `ChatMemory` decides to store; the repository **does not decide the trimming strategy itself**. With `MessageWindowChatMemory`, evicting old messages changes the contents returned by subsequent `get` calls. If you need to recover evicted segments, do not rely solely on the memory store: persist the full transcript in an appropriate separate mechanism.

## 3. Eviction Rules of `MessageWindowChatMemory`

According to the Spring AI 2.0 documentation and API specification:

1. **The default limit is 20 messages.** Use `.maxMessages(n)` to change it; `n` must be **greater than 0**, otherwise the builder cannot construct a valid memory.
2. **No eviction below the limit:** new messages are appended after currently retained messages; the expected order is **oldest → newest**.
3. **`SystemMessage` is prioritized for retention:** when trimming is required, existing system messages are not evicted simply for being old. When a **new** system message is added, older system messages are replaced according to the implementation's rules. Thus the system can update background instructions without continuing to carry stale guidance.
4. **Prioritize trimming at turn boundaries:** a *turn* begins at a `UserMessage` and includes subsequent assistant replies and tool calls/responses, up to right before the next `UserMessage`. When the cut point calculated from the limit lands in the middle of a turn, the mechanism advances the cut point to the next `UserMessage` to avoid keeping half a turn.
5. **Remaining messages may be fewer than `maxMessages`:** because **the rest of the older turn** must be evicted too, not just the exact excess count.
6. **If a single turn is too long:** when `maxMessages` is too small for a turn with many tool calls, all non-system messages may be evicted. Choose a limit large enough to hold at least one representative turn.

Important exception: due to prioritizing `SystemMessage`, `maxMessages` **is not a hard guarantee on token count or prompt size**. Cases where the application adds unusually many system messages must be controlled at the design layer rather than relying on the window mechanism.

### 3.1. Step-by-Step Breakdown of the Algorithm

Given a stored list of messages and a new batch of messages, the flow can be understood as follows:

```text
1. Read stored memory by conversationId.
2. If the new batch contains a new SystemMessage, handle replacing old system messages.
3. Append the new message batch to the end of the list.
4. If total count <= maxMessages: keep the list as is.
5. If exceeding the threshold:
   a. Calculate how many elements to drop to meet the limit.
   b. Consider only NON-SYSTEM messages for eviction.
   c. Find a cut point so that the kept non-system portion
      begins at a new USER message (the start of a turn).
   d. Remove non-system messages before the cut point;
      always retain SystemMessages.
6. Save the new window state to the repository.
```

This is a **conceptual description** based on published behavior, not a custom API or snippet to reimplement. Cases with multiple `SystemMessage` instances or concurrent calls must be verified against the actual version and storage implementation.

## 4. Example 1: Evicting the Exact Number of Messages Along a Turn Boundary

Suppose `maxMessages = 5` and messages arrive in order:

| Position | Role | Summary Content |
| --- | --- | --- |
| 0 | `SYSTEM` | Respond in English |
| 1 | `USER` | U1: I am learning Java |
| 2 | `ASSISTANT` | A1: Great, let's start with Java |
| 3 | `USER` | U2: I am learning Spring AI |
| 4 | `ASSISTANT` | A2: Spring AI connects to models |
| 5 | `USER` | U3: What is ChatMemory? |
| 6 | `ASSISTANT` | A3: It holds conversation context |

After adding U3 and A3, the list has **7 messages**, exceeding the limit by **2**. The first two non-system messages are U1 and A1, forming one complete turn. The window retains:

```text
Before: SYSTEM | U1 A1 | U2 A2 | U3 A3
                   ↓ evict oldest turn
After:  SYSTEM | U2 A2 | U3 A3   (5 messages)
```

In this example, cutting the first two elements both satisfies `maxMessages` and keeps turn boundaries intact. `SYSTEM` is still retained even though it appeared before U1.

## 5. Example 2: Turn Boundaries Cause Retaining **Fewer** Than the Limit

Keep the same message list from Example 1, but set `maxMessages = 4`.

If the first three non-system messages were cut mechanically, the result would be:

```text
SYSTEM | A2 | U3 | A3
```

Here A2 would be kept **without U2**, leaving an assistant reply at the start of the remaining conversation. `MessageWindowChatMemory` avoids this by advancing to the **next `UserMessage`**: evicting both U1/A1 and U2/A2 completely.

```text
Before: SYSTEM | U1 A1 | U2 A2 | U3 A3  (7 messages)
                      ↓ adjust cut point
After:  SYSTEM | U3 A3                 (3 messages)
```

The result has only **3** messages, even though the limit is 4. This is an intentional consequence: **preserving intact turns is more important than filling the window**.

| Limit | After Adding U3/A3 | Retained Window | Remaining Count |
| --- | --- | --- | --- |
| 7 | No trimming needed | SYSTEM, U1, A1, U2, A2, U3, A3 | 7 |
| 5 | Evict U1/A1 | SYSTEM, U2, A2, U3, A3 | 5 |
| 4 | Evict U1/A1 and U2/A2 | SYSTEM, U3, A3 | 3 |
| 2 | Not enough room for turn U3/A3 alongside SYSTEM | Possibly only SYSTEM remains | 1 |

> These examples assume each turn has exactly one USER and one ASSISTANT, with no multiple tool calls. With longer turns, more elements may be evicted along turn boundaries.

## 6. Example 3: Updating `SystemMessage` and Very Small Limits

`SystemMessage` carries application-defined instructions, such as “Respond in English”. It is not evicted simply for being the oldest message. If the application needs to change the policy to “Answer only from verified data”, you should send a **new system message** through the appropriate mechanism to replace the old instruction, rather than appending another copy on every request.

| Event | What to Expect |
| --- | --- |
| Memory holds SYSTEM, U1, A1 and has room | Retains all three in order |
| Adding U2, A2 exceeds limit | Evicts older turn per rules, retains SYSTEM |
| Adding a new system message | Previous system messages are replaced per memory rules |
| Setting `maxMessages(1)` then adding SYSTEM and a 2-message turn | Possibly only SYSTEM remains, since a full turn cannot fit while respecting the limit |

Do not treat a `SystemMessage` in the memory store as an immutable copy of the currently running policy. When policies change, consider policy versioning, clearing/migrating invalid context, and ensuring users cannot inject messages with the SYSTEM role into system memory.

## 7. Java Hands-On: Observing the Window Directly in RAM

This experiment uses only `ChatMemory` and `InMemoryChatMemoryRepository`, **with no LLM calls and no API key needed**. The code below uses the Spring AI 2.0.x API:

```java
import java.util.List;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;

public class WindowEvictionDemo {

    public static void main(String[] args) {
        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(new InMemoryChatMemoryRepository())
                .maxMessages(5)
                .build();

        String conversationId = "student-7:window-demo";
        memory.add(conversationId, List.of(
                new SystemMessage("Respond in English."),
                new UserMessage("U1: I am learning Java."),
                new AssistantMessage("A1: Let's start with Java.")));

        memory.add(conversationId, List.of(
                new UserMessage("U2: I am learning Spring AI."),
                new AssistantMessage("A2: Spring AI connects to models.")));

        memory.add(conversationId, List.of(
                new UserMessage("U3: What is ChatMemory?"),
                new AssistantMessage("A3: Conversational context memory.")));

        List<Message> kept = memory.get(conversationId);
        kept.forEach(message -> System.out.println(
                message.getMessageType() + ": " + message.getText()));
    }
}
```

**Expected result:**

```text
SYSTEM: Respond in English.
USER: U2: I am learning Spring AI.
ASSISTANT: A2: Spring AI connects to models.
USER: U3: What is ChatMemory?
ASSISTANT: A3: Conversational context memory.
```

Change `.maxMessages(5)` to `.maxMessages(4)` and rerun from scratch: the expected result is `SYSTEM, U3, A3` as in Section 5. Change it to `.maxMessages(20)`: all 7 messages will be retained.

### Retrieving Data, Clearing Data, and Isolating Conversations

```java
List<Message> previous = memory.get(conversationId);

// A new conversation does not automatically share memory with an old ID.
String otherId = "student-8:window-demo";
List<Message> other = memory.get(otherId);

// Clear memory attached to the specified ID.
memory.clear(conversationId);
List<Message> cleared = memory.get(conversationId);
```

`get` returns the memory **remaining after trimming**, not the full history record. `clear` is used when a conversation's memory state needs to be wiped. With persistent repositories or systems maintaining separate copies/logs, clearing memory must be paired with data deletion policies wherever records are still stored; do not assume a single `clear` call erases every historical copy.

## 8. Attaching to `ChatClient` with `MessageChatMemoryAdvisor`

In a Spring Boot application, you can create a `ChatMemory` using a configured repository:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MemoryConfiguration {
    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(10)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory memory) {
        return builder
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }
}
```

At the call site:

```java
String conversationId = "tenant42:student7:learning-thread";

String answer = chatClient.prompt()
        .user("Explain why older turns are evicted from memory.")
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

`MessageChatMemoryAdvisor` will read the memory for the specified conversation ID, supply context to the model, and manage message updates. **Do not manually call `memory.add` to save the same turn again** if the advisor already handles that turn, as that will create duplicate messages, trigger eviction earlier, and waste tokens. With this branch's memory advisor, `ChatMemory.CONVERSATION_ID` is **required** for each request; omitting it may throw `IllegalArgumentException`.

To observe the trimming mechanism accurately without depending on LLM response lengths or phrasing, prioritize the RAM experiment in Section 7. Then verify integration with the model provider, live requests, and incurred costs.

## 9. Turn Boundaries and Easily Misunderstood Cases

### 9.1. A Single Turn Can Have Multiple Messages

A turn is not necessarily just `USER → ASSISTANT`. A turn can be:

```text
USER:       Tell me the weather.
ASSISTANT:  tool_call getWeather(id=call-8)
TOOL:       tool_result id=call-8
ASSISTANT:  The current temperature is ...
```

When trimming is required, keeping only the `TOOL` or final `ASSISTANT` message while losing the opening `USER` message can leave the conversation structurally malformed. The turn-boundary rule prevents the window from **starting** in the middle of a turn.

However, **the ability to store tool messages is a separate issue from the eviction algorithm**. Spring AI notes that some traditional `ChatMemoryRepository` implementations, such as JDBC, do not store assistant tool calls or tool responses completely. Traditional `MessageChatMemoryAdvisor` also does not necessarily record all intermediate tool interactions. When exact replay of tool steps is required, evaluate **Session Memory** and repositories that fully support tool messages, rather than assuming `MessageWindowChatMemory` saves everything.

### 9.2. Trimmed Data Is Not Like a Summarized Conversation

Eviction **discards** old context. It does not automatically:

- Create a summary storing key events.
- Place trimmed data into a `VectorStore`.
- Check which facts still need to be remembered.
- Guarantee remembering a user's name or old decisions after many turns.

For example, the sentence “My name is Mai” may be evicted from the window after several exchanges. A later question “What is my name?” may lack sufficient information to answer, even though memory is working properly. To retain long-term facts, design **summaries, permission-controlled user profiles, or semantic memory** under an explicit policy.

### 9.3. Retrieval via Vector Store Does Not Restore Chronological Order

`VectorStoreChatMemoryAdvisor` can search for history passages similar in content to the query. Selected passages are chosen by **semantic relevance**, not necessarily in oldest → newest order. Therefore, adding vector memory does not turn `MessageWindowChatMemory` into a complete chat history store. When you need to prove how a decision evolved over time, refer to the original transcript with an explicit conversation ID and sequence/order.

## 10. How to Choose the Window Size?

There is no single `maxMessages` suited to every system. The value depends on how many messages make up a turn, content length, the model's token capacity, and the user experience to preserve.

| Scenario | Starting Suggestion for Experimentation | What Must Be Checked |
| --- | --- | --- |
| Short Q&A chat, few tools | 10–20 messages | Is it enough to hold the last few turns? |
| Q&A with files/images or long sentences | Message limit **plus token measurement** | A single message can be very long |
| Agent with many tool calls | Window large enough for **at least one typical turn** | Are all non-system messages dropped mid-tool-cycle? |
| Multi-step support needing old goals | Window combined with event storage/summarization | When old turns are lost, can key goals still be validly retrieved? |
| Full history & auditing required | Dedicated chat history store or Session Memory | Are turns, IDs, timestamps, and deletion policies complete? |

Values of 10–20 are merely **starting benchmarks**, not guaranteed safe thresholds for every model. Only increase `maxMessages` when justified by context accuracy; setting it too high lengthens prompts and raises costs.

### Token Budgeting Is a Separate Problem

Let:

- $W$: number of messages remaining in the window;
- $t_i$: tokens after the provider's tokenizer processes the $i$-th message;
- $T_{\text{extra}}$: tokens from the system prompt, tool definitions, retrieved documents, and other templates;
- $T_{\text{output}}$: tokens reserved for the response.

Then you must perform an **estimated** check:

\[
T_{\text{request}} \approx \sum_{i=1}^{W} t_i + T_{\text{extra}} + T_{\text{output}}
\]

The constraint $W \leq \text{maxMessages}$ **does not imply** $T_{\text{request}}$ is smaller than the model's context limit. One `UserMessage` containing a long document can consume thousands of tokens, whereas many short messages may consume far fewer. Token statistics should come from a tokenizer or provider usage when available, plus output headroom.

## 11. Consistency and Privacy When Deleting Messages

### 11.1. Two Concurrent Requests Using the Same Conversation ID

A common race scenario:

```text
Request A reads: SYSTEM, U1, A1
Request B reads: SYSTEM, U1, A1
A adds: U2, A2  -> writes list A
B adds: U3, A3  -> writes list B
```

If both process the same snapshot and overwrite without concurrency protection, a turn can suffer a **lost update**, even if the per-turn trimming algorithm is completely correct. Do not assume an in-memory repository's `ConcurrentHashMap` makes the **entire read → trim → write sequence** an atomic transaction.

In production applications, establish per-conversation turn ordering and use an appropriate mechanism, such as serialization by conversation ID, transactions/locking, optimistic concurrency, or an event queue; also manage retries to avoid duplicating the same turn. Test under real concurrent requests, not just sequential tests.

### 11.2. Conversation ID Is a Security Boundary

- Conversation IDs should be bound to **tenant, authenticated user, and thread**, determined or access-verified by the backend.
- Do not accept a client-supplied ID without checking ownership; if two users share an ID, memory can mix or leak data.
- Do not log raw prompts or messages containing personal information to operational logs unnecessarily. When debugging eviction, prefer logging before/after message counts, role types, and anonymized trace IDs.
- Separate **eviction policy** (context limiting) from **retention policy** (storage duration, deletion on request, backups, TTL). Eviction is not a system-wide personal data deletion mechanism.
- With `VectorStore`, embeddings and indexed records also need separate authorization rules, retrieval scoping, and retention periods.

### 11.3. In-RAM Memory vs. Persistent Memory

`InMemoryChatMemoryRepository` is suitable for learning trimming rules but loses state when the process restarts. `JdbcChatMemoryRepository` can retain memory across restarts when configured with an appropriate DataSource, schema, and migrations. In Spring AI 2.0, JDBC uses `sequence_id` to return messages in **oldest → newest** order; timestamps are for display time and should not replace conversational ordering.

In a multi-instance system, keeping memory only in each instance's RAM causes inconsistent context. Moving to a shared repository solves storage, yet you still must evaluate **concurrent writes, authorization, ordered retrieval, and error handling**.

## 12. Testing Eviction Behavior

Write tests with `InMemoryChatMemoryRepository` to verify window predictions **without depending on an LLM**. Useful test cases include:

| Test Case | Setup | What to Assert |
| --- | --- | --- |
| Below threshold | `maxMessages=5`, add 5 messages | No automatic eviction |
| Exact pair overflow | `maxMessages=5`, SYSTEM + three U/A pairs | Retains SYSTEM, U2/A2, U3/A3 |
| Cut mid-turn | `maxMessages=4`, SYSTEM + three U/A pairs | Retains SYSTEM, U3/A3; no lone A2 |
| Window too small | `maxMessages=1`, SYSTEM + one U/A pair | Possibly only SYSTEM remains; no half turn |
| No system message | `maxMessages=4`, three U/A pairs | Retains two pairs U2/A2, U3/A3 |
| System update | Add new system message after old system message | New system replaces old system per rules |
| Conversation isolation | Add messages to ID A, read ID B | ID B does not receive ID A's messages |
| Clear context | `clear(id)` after adding messages | `get(id)` is empty |
| Tool in turn | USER + ASSISTANT(tool call) + TOOL + ASSISTANT | No half turn kept if repository supports these messages |
| Concurrent requests | Same conversation ID, overlapping turns | No lost turns or scrambled order once app synchronization is applied |

### JUnit Assertion Example

After running the example in Section 7 with `maxMessages(5)`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.util.List;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;

List<Message> kept = memory.get(conversationId);

assertEquals(List.of(
        MessageType.SYSTEM,
        MessageType.USER,
        MessageType.ASSISTANT,
        MessageType.USER,
        MessageType.ASSISTANT
), kept.stream().map(Message::getMessageType).toList());

assertEquals(List.of(
        "Respond in English.",
        "U2: I am learning Spring AI.",
        "A2: Spring AI connects to models.",
        "U3: What is ChatMemory?",
        "A3: Conversational context memory."
), kept.stream().map(Message::getText).toList());
```

When writing real automated tests, place assertions **inside a `@Test` method** and instantiate a fresh repository/memory for each test so earlier tests do not affect later ones. Authorization and concurrency checks should have separate tests at the service/repository layer.

## 13. Applied Exercise

**Scenario:** A study assistant uses `MessageWindowChatMemory` with `maxMessages(6)`. Over time, memory holds messages in the following order:

```text
S    = SYSTEM "You are a teaching assistant."
U1   = USER   "I am learning Java."
A1   = ASSISTANT "Learn data types first."
U2   = USER   "I want to learn Spring."
A2   = ASSISTANT "Let's start with Spring Boot."
U3   = USER   "What is Spring AI used for?"
A3   = ASSISTANT "Spring AI integrates AI into applications."
U4   = USER   "What is ChatMemory for?"
A4   = ASSISTANT "It injects previous context into the prompt."
```

Answer the following:

1. How many total messages exist before eviction? At least how many elements must be removed to reach the threshold of 6?
2. Under the rule **keep SYSTEM and only start non-system messages at a USER message**, which messages are retained? Is the count always equal to 6?
3. If `maxMessages` is lowered from 6 to 4 and **a new turn** U5/A5 is added, what is the expected result? Note that changing configuration does not necessarily trim existing data until the next memory update.
4. Why might the sentence “I am learning Java” not be recalled when the assistant needs to review older topics? State two solutions for long-term fact retention.
5. Explain why multiple workers concurrently handling the same conversation ID can drop turns, and how you would verify and fix it.

**Self-check hint for questions 1–2:** There are 9 messages, exceeding the limit by 3. Dropping U1/A1 only removes 2, so the next cut point lands on A2, forcing U2/A2 to be dropped as well. What remains is **S, U3, A3, U4, A4** (5 messages). This clearly illustrates why trimming must align with turn boundaries.

## 14. API Version Notes and References

The examples in this lesson target **Spring AI 2.0.x**, which supports `ChatMemory`/`MessageChatMemoryAdvisor` in the traditional style. Starting in **Spring AI 2.1.0**, the `ChatMemory` API and its related advisors/repositories are marked **deprecated**, scheduled for removal in 3.0.0. When building new projects on 2.1.x, explore **Session Memory**: sessions store an append-only event log while windows/compaction determine what enters the prompt; this approach fits when full history retention and tool event management are required.

Official sources:

- [Spring AI 2.0 — Chat Memory and Turn-Boundary Eviction](https://docs.spring.io/spring-ai/reference/2.0/api/chat-memory.html)
- [Spring AI — Chat Memory (Current Documentation)](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)
- [Spring AI — ChatClient and MessageChatMemoryAdvisor](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI — MessageWindowChatMemory (Javadoc)](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/memory/MessageWindowChatMemory.html)
- [Spring AI — MessageWindowChatMemory Source Code (check by version tag)](https://github.com/spring-projects/spring-ai/blob/main/spring-ai-model/src/main/java/org/springframework/ai/chat/memory/MessageWindowChatMemory.java)
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)

**Key takeaway:** limiting `maxMessages` reduces the number of messages entering context, but does **not** automatically guarantee token budgets, complete history, consistency under concurrent writes, or privacy. When the limit is exceeded, check **ordering, turn boundaries, and system messages** before concluding the window is misbehaving.
