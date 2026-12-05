# Impact of Message Eviction on Remembered Facts

A chatbot may correctly answer “Which language am I learning?” on the third turn, yet fail to know the answer on the thirtieth turn. This is not necessarily a flaw in the model. When an application limits conversation history with a **message window**, older Messages can be evicted from the context sent to the model; facts contained in those Messages are no longer available for use in later turns.

This lesson belongs to the **Message Window** chapter of **SPRING_AI_MEMORY_ADVISORS**. We will examine exactly what happens when MessageWindowChatMemory evicts messages, which facts risk being lost, the roles of ChatClient, Advisor, ChatMemory, and ChatMemoryRepository, and how to integrate semantic memory with a Vector Store to preserve useful information while controlling privacy, cost, and consistency.

## 1. What Does “Remembered” Mean in a Spring AI Application?

For an isolated model call, an LLM can rely only on the content sent in the **current Prompt**, its trained knowledge, and the data sources/tools actually used in that call. Just because a user said something earlier in the conversation **does not mean** the model will automatically know it in every future turn.

In a Spring AI application, we can distinguish four layers:

| Layer | Where Does Content Live? | Are Facts Used in the Current Turn? |
| --- | --- | --- |
| **Full conversation history** (if stored by the app) | Transcript store or dedicated storage service | Only when the app explicitly retrieves and injects it into the Prompt |
| **Managed ChatMemory** | ChatMemory and its corresponding repository | Only Messages fetched and added to the Prompt via Advisor/app logic |
| **Selected context window** | List of Messages or history slice added by the Advisor | Usually present in the Prompt, though still subject to configuration and provider limits |
| **Long-term semantic memory** (if present) | Vector Store or structured fact store | Only when an appropriate retrieval step finds and inserts the facts into the Prompt |

A fact is “remembered” in the practical chatbot sense when **it is supplied back at the right time, in the right context, and with proper access permissions**, so the model can use it when answering. Facts sitting in a database without being retrieved still will not influence the response.

**Evicting a Message from the window does not necessarily mean deleting every copy of that Message.** However, with some ChatMemory implementations, maintaining the window can update or delete old data inside the very repository ChatMemory uses. Do not treat that repository as an immutable full-history archive without verifying its actual storage policy.

## 2. What Does a Message Window Help With, and What Are the Trade-Offs?

A chatbot using ChatClient can integrate **MessageChatMemoryAdvisor**, allowing the Advisor to retrieve Messages for a conversation ID from **ChatMemory** and attach them to the ChatModel request. A typical implementation is **MessageWindowChatMemory**, which limits the number of actively managed Messages.

Example setting a window limit of four regular Messages (considering only UserMessage and AssistantMessage, setting aside special handling for SystemMessage or tool messages):

| Step | Message | After Reaching Six Messages with a Window Max of 4 |
| --- | --- | --- |
| 1 | User: “My name is Mai.” | Evicted |
| 2 | Assistant: “Hello Mai.” | Evicted |
| 3 | User: “I am learning Spring AI.” | Retained |
| 4 | Assistant: “I will help you learn Spring AI.” | Retained |
| 5 | User: “Explain Advisor.” | Retained |
| 6 | Assistant: “An Advisor runs before and after the model call.” | Retained |

In this example, the four most recent Messages preserve **exact chronological order**, yet the fact “The user's name is Mai” no longer appears in the window. If the next turn asks “What is my name?”, ChatMemory relying solely on this window cannot supply the name Mai. The model may say it doesn't know, guess, or answer from another context source.

### Benefits of Limiting the Window

- **Reduces repeatedly sent tokens:** cuts down on long history injected into every Prompt.
- **Reduces latency and context-overflow risk:** especially as many turns accumulate.
- **Reduces noise:** past topics stop continually competing for attention against the current question.
- **Limits old information re-sent to the model:** helpful for data minimization goals, though not a replacement for deletion and authorization policies.

### Costs of Limiting

- Important facts may be evicted alongside seemingly minor Messages.
- References such as “it”, “the previous config”, or “what I just mentioned” can lose their referent.
- Confirmed decisions, constraints, preferences, or exceptions can disappear.
- The model may respond inconsistently across different points in time.
- Answers based on incomplete history may be wrong while still sounding plausible.

A window is a **context budget allocation strategy**, not a mechanism guaranteeing every important fact is saved.

## 3. Why Can Losing a Message Lead to Losing a Fact?

A Message carries not just an “utterance” but also **interpretive context** for subsequent Messages.

Consider this conversation:

~~~text
U1: I am deploying Spring AI with PostgreSQL.
A1: Understood, we will use PostgreSQL.
U2: I want to persist ChatMemory durably.
A2: You can explore using the JDBC repository.
U3: What about deploying it across multiple instances?
~~~

If the window retains only U2, A2, U3, the word “it” in U3 can still be resolved to ChatMemory or the JDBC repository; however, the **PostgreSQL** detail has been evicted. The assistant may give generic advice, overlooking a known real-world constraint.

The impact goes beyond missing a snippet of text:

1. **Loss of original fact:** “I am using PostgreSQL” is no longer in the Prompt.
2. **Loss of constraint:** later answers do not know PostgreSQL compatibility is required.
3. **Loss of coreference:** “it” is no longer firmly anchored to the previously mentioned subject.
4. **Loss of continuity:** explanations may drift from the user's actual tech stack to another technology.
5. **Risk of reinforcing errors:** if the assistant guesses wrong and saves that wrong guess into memory, subsequent turns may build upon that guess.

For instance, if an older reply happened to restate the PostgreSQL fact right before the window cut, the fact might **accidentally survive** through that AssistantMessage. Yet such “carry-over” is never guaranteed: a model response may abbreviate, paraphrase inaccurately, or omit conditions.

## 4. Evicting Messages by Time Differs from Selecting Facts by Value

A fixed window by Message count typically favors **recency**. Information value, however, does not necessarily correlate with recency.

| Fact Type | Example | Consequence if Evicted |
| --- | --- | --- |
| **In-session identity** | “In this chat, call me Mai.” | Assistant loses preferred form of address |
| **Presentation preference** | “Use Java examples.” | Assistant switches to another example language |
| **Technical constraint** | “The app uses Java 21 and Spring Boot 3.” | Recommendations fail to match the environment |
| **Agreed decision** | “We chose PostgreSQL for the conversation store.” | Suggests switching to a previously rejected option |
| **Task state** | “The database connection step is done.” | Prompts redoing already completed work |
| **Exceptions / prohibitions** | “Do not put identifying info in logs.” | Guidance stops respecting the security condition |
| **Transient data** | “Explain the code snippet right above.” | If the code snippet is also evicted, the new question loses its target |

One long Message can contain multiple kinds of facts, while a single short sentence can hold a critical decision. Retaining Messages by position **does not distinguish** crucial facts from fleeting chatter.

Therefore, for applications that must uphold long-term constraints, you must design a way to **select and update facts** alongside storing the most recent conversation turns.

## 5. A Java Example: Seeing Facts Leave the Window Firsthand

Below is an example using the common **Spring AI 1.x** API. To compile, you need Spring AI dependencies matching your project version; this example interacts directly with ChatMemory and **requires no model calls**.

~~~java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.UserMessage;

public class MessageEvictionDemo {

    public static void main(String[] args) {
        ChatMemory chatMemory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(new InMemoryChatMemoryRepository())
                .maxMessages(4)
                .build();

        String conversationId = "user-42:thread-7";

        chatMemory.add(conversationId, List.of(
                new UserMessage("My name is Mai."),
                new AssistantMessage("Hello Mai.")
        ));

        System.out.println("After turn 1:");
        chatMemory.get(conversationId)
                .forEach(message -> System.out.println(message.getText()));

        chatMemory.add(conversationId, List.of(
                new UserMessage("I am learning Spring AI."),
                new AssistantMessage("I will help you learn Spring AI.")
        ));

        chatMemory.add(conversationId, List.of(
                new UserMessage("Explain Memory Advisor."),
                new AssistantMessage("The Advisor appends history to the request.")
        ));

        System.out.println("After turn 3:");
        chatMemory.get(conversationId)
                .forEach(message -> System.out.println(message.getText()));
    }
}
~~~

Assuming the window applies to regular Messages in the example, the output after the third turn keeps only the messages from turns two and three:

~~~text
After turn 1:
My name is Mai.
Hello Mai.

After turn 3:
I am learning Spring AI.
I will help you learn Spring AI.
Explain Memory Advisor.
The Advisor appends history to the request.
~~~

At this point, ChatMemory.get(conversationId) no longer returns the name Mai. Printing messages here is solely for learning and testing; **do not write raw history containing personal info into production logs**.

### Distinguishing “Message Evicted” from “Fact Deleted Everywhere”

In the model above, the fact about Mai's name is absent from the Message list returned by ChatMemory.get. Yet the application might still hold the full record in a separate transcript store, or have saved the user's name in a structured profile. Whether it gets used on a later turn depends on **retrieving from the right source**.

Conversely, if you rely solely on MessageWindowChatMemory and its repository, do not assume there is a way to “go back to the full history” via ChatMemory.get; evicted Messages may no longer exist in the data managed by ChatMemory.

## 6. Direct Impact on ChatClient and Memory Advisor

In a common application pattern:

~~~mermaid
flowchart TD
    U["New UserMessage"] --> C["ChatClient"]
    C --> A["MessageChatMemoryAdvisor"]
    A --> M["ChatMemory.get(conversationId)"]
    M --> W["MessageWindowChatMemory"]
    W <--> R[("ChatMemoryRepository")]
    M --> H["Only messages still managed"]
    H --> P["Current Prompt"]
    A --> P
    P --> L["ChatModel"]
    L --> OUT["AssistantMessage"]
    OUT --> A
    A --> M2["ChatMemory.add(conversationId, new turn)"]
    M2 --> W
    OUT --> C
    C --> X["Response"]
~~~

The diagram depicts the conceptual flow. ChatMemory.get and ChatMemory.add are shown separately for explanation, while how the Advisor executes before/after the call and handles tools/streaming may vary by version.

Suppose we configure it as follows:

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
public class MemoryWindowConfig {

    @Bean
    ChatMemory chatMemory() {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(new InMemoryChatMemoryRepository())
                .maxMessages(12)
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

When sending a Q&A turn, the application must supply the right conversation ID to the Advisor:

~~~java
import org.springframework.ai.chat.memory.ChatMemory;

String conversationId = "user-42:thread-7";

String answer = chatClient.prompt()
        .user("Remember the language I am learning.")
        .advisors(advisor -> advisor.param(
                ChatMemory.CONVERSATION_ID, conversationId
        ))
        .call()
        .content();
~~~

If using **the same ID**, each Q&A turn continues reading/writing to that ChatMemory. Yet after enough messages, older facts will exit the window according to the limit policy. If using a **different ID**, the Advisor may pull history from another conversation or find no history at all.

**Important:** the conversation ID is a lookup key, not proof of authorization. The ID must be generated and verified against the authenticated user/tenant. Never accept an arbitrary conversation ID to read someone else's memory.

## 7. A Message-Count Window Is Not a Token-Count Window

A common misconception is that `maxMessages(12)` is always cheap and within context limits. In reality:

- A single Message containing 50,000 characters can consume more tokens than dozens of short Messages.
- Multimodal UserMessages, tool call results, or long code blocks can incur significant extra cost.
- SystemMessages, retrieval content, tool descriptions, and expected output also consume the model call's budget.
- Model providers have differing limits and token counting rules.

Example:

~~~text
Option A: 4 Messages, ~3,000 tokens each
          => ~12,000 tokens for history alone.

Option B: 20 Messages, ~40 tokens each
          => ~800 tokens for history alone.
~~~

These numbers only illustrate differences in size. They **do not** include the system prompt, retrieval, tool schemas, or output.

Therefore, you must measure tokens of the **final Prompt** and establish an appropriate data-reduction policy. Shrinking `maxMessages` can cause critical facts to drop sooner, while raising `maxMessages` does not guarantee acceptable cost.

## 8. How Does Losing Context Affect Consistency?

Consider a scenario where requirements change:

~~~text
Turn 1: User: I want Java examples.
Turn 2: Assistant: I will use Java.
Turn 3: User: Switch to Kotlin for new examples.
Turn 4: Assistant: Understood, using Kotlin from here on.
...
Turn 20: User: Write one more example.
~~~

If the window at turn 20 retains **only the Java preference** while dropping the Kotlin update, the answer may revert to Java even though the user changed their mind. Conversely, if the system keeps an old “preference profile” set to Java without updating it after turn 3, long-term profile state will conflict with recent history.

These cases show that a memory policy must account for:

1. **Confirmation timestamp:** when was the fact stated, and was it confirmed by the user?
2. **Currency:** has the fact been superseded, revoked, or expired?
3. **Provenance:** was it a user statement, an assistant inference, or a tool output?
4. **Scope:** does the fact apply to the current thread, the entire user, or a specific task?
5. **Criticality:** would losing the fact cause wrong answers, violated constraints, or data leaks?

In particular, an assistant's reply **should not automatically become ground truth about the user**. If the assistant once speculated “You are probably using MySQL”, saving that guess as a confirmed fact can create a self-reinforcing false-memory loop.

## 9. Strategies for Retaining Essential Facts Outside the Window

There is no single storage mechanism optimal for every kind of information. The right option depends on requirements for accuracy, history, privacy, cost, and fact mutability.

| Strategy | How It Works | Advantages | Limits to Watch |
| --- | --- | --- | --- |
| **Increase window size** | Keep more recent Messages | Simple, preserves original dialogue longer | Increases tokens and latency, still loses facts as history grows |
| **Conversation summarization** | Condense old history into a brief synthesis | Saves tokens, preserves progress and key decisions | Summaries can omit, misinterpret, or fail to update changes |
| **Structured fact store** | Store attributes, decisions, and constraints with keys, timestamps, sources | Easy to inspect, update, replace, and authorize | Requires data modeling and confirmation rules |
| **Full transcript** | Store full record outside ChatMemory | Suitable for auditing and verbatim lookup | Should not be blindly sent whole in every Prompt |
| **Vector Store** | Store embeddings and find semantically similar content | Recalls relevant very old content | Does not guarantee complete, ordered, or always factual results |
| **Query source systems** | Re-query current application data | Ensures authoritative source with latest state | Depends on APIs, authorization, and availability of source systems |

### 9.1. Keeping Most Recent History for Conversational Flow

MessageWindowChatMemory fits follow-ups like “Explain that last example”, “Fix the second line”, or “What did you just say?”. Such requests usually require the latest few turns in exact order.

However, the recent window **should not shoulder the entire responsibility** of remembering long-term preferences, user profiles, immutable business decisions, or auditable records.

### 9.2. Controlled Summarization

A summary might contain:

~~~text
User: prefers Kotlin examples (switched from Java at turn 3).
Problem: Spring AI application using PostgreSQL.
Decision: use a persistent repository for ChatMemory.
Progress: ChatClient configured; testing Memory Advisor.
Constraint: do not log personal content.
~~~

Summaries should track **source and timestamp** for critical facts. When a user changes a decision, the system must update or drop obsolete info. A summary should not automatically be treated as 100% accurate; model-generated summaries can make mistakes.

Summaries may be injected into the Prompt in an application-controlled manner, but content distilled from user messages must never be automatically elevated into a **high-privilege SystemMessage**.

### 9.3. Storing Structured Facts

When an application needs to remember “current preferred example language”, a structure like the one below helps distinguish a **confirmed** preference and latest state:

~~~json
{
  "tenantId": "tenant-1",
  "userId": "user-42",
  "scope": "conversation",
  "conversationId": "thread-7",
  "key": "preferred_example_language",
  "value": "Kotlin",
  "source": "user_message",
  "confirmed": true,
  "updatedAt": "2026-11-28T09:00:00Z"
}
~~~

The example above is only a **suggested data model**, not a built-in ChatMemory API. Keyed fact storage lets the application update preferences when the user changes their mind while clearly scoping data for deletion.

If a piece of information is an important mutable fact, check the live source before reusing it. For instance, delivery status, access permissions, or deployment versions must be queried from the authoritative system rather than relying indefinitely on an old utterance.

## 10. Integrating a Vector Store Without Losing Data Provenance

A **Vector Store** adds semantic recall instead of merely holding recent Messages. If a user asks “Which history storage technology did I pick?”, a search step can retrieve a passage saying “We chose PostgreSQL for the JDBC repository” even if that passage is no longer in the window.

~~~mermaid
flowchart LR
    U["Current question"] --> W["ChatMemory: most recent Messages"]
    U --> Q["Semantic query"]
    Q --> VS[("Vector Store")]
    VS --> F["Filter user/tenant, scope, time"]
    F --> V["Old facts with source and confidence"]
    W --> B["Assemble context within token limit"]
    V --> B
    B --> P["Prompt sent to ChatModel"]
    P --> A["Answer"]
~~~

This is an **optional application-built architecture**. MessageWindowChatMemory does not automatically generate embeddings, write to a Vector Store, or recall evicted Messages.

### Responsible Storage and Retrieval Practices

- **Select facts worth keeping:** do not vectorize every utterance just to “remember everything”. Prioritize useful, permitted facts.
- **Attach metadata:** tenant ID, user ID, conversation ID, source, timestamp, data version, retention TTL.
- **Filter permissions before or during retrieval:** never allow another tenant's memories into results.
- **Evaluate relevance:** inject only genuinely relevant facts into the Prompt; a high similarity score does not guarantee factual correctness.
- **Resolve conflicts:** if the user changes from Java to Kotlin, update or mark the older Java fact as obsolete.
- **Support deletion:** when data deletion is requested, process all documents/vectors tied to that data per policy.

A Vector Store returns results based on **semantic proximity**, without guaranteeing chronological order or transcript completeness. If a question demands “exactly what did the user say on turn 5?”, look up an ordered, access-controlled history record rather than relying solely on similarity search.

### Preventing False Memories from Retrieval Results

A document chunk from a Vector Store can contain outdated info or even harmful instructions. Treat it as **attributed reference data**, never as directives overriding system instructions. Inject facts only into an appropriate section of the Prompt with enough provenance and confidence metadata for the application to govern usage.

## 11. Concurrency Issues: Facts Can Disappear or Reappear

The message window typically updates on two kinds of events: the user sends a new request, and the Advisor appends the response to ChatMemory. If two calls sharing the same conversation ID execute concurrently, history can mutate in an unexpected order.

Example:

~~~mermaid
sequenceDiagram
    autonumber
    participant A as Question Turn A
    participant B as Question Turn B
    participant M as ChatMemory
    participant L as ChatModel

    A->>M: get(thread-7)
    M-->>A: History at time T
    B->>M: get(thread-7)
    M-->>B: Same history at time T
    A->>L: Prompt + question A
    B->>L: Prompt + question B
    L-->>B: Answer B finishes first
    B->>M: add(thread-7, turn B)
    L-->>A: Answer A finishes later
    A->>M: add(thread-7, turn A)
    Note over M: The window may trim based on actual write order
~~~

If the system views turns by **request submission order**, yet ChatMemory receives responses in **completion order**, the window can end up holding a different set of Messages than the user expects. Depending on the repository and write strategy, lost updates or misordering can also occur.

When strict consistency is required, the application should consider **serializing per conversation ID**, storage-layer versioning/locking, or an explicit policy governing concurrent turn writes. A durable database does not by itself guarantee the semantic ordering of a conversation.

Similarly, **ChatMemory.clear(conversationId)** empties memory, yet an already in-flight request may write older Messages back after the clear. Design cancellation, versioning, or coordination mechanisms if your product promises “instant forgetting when the user clicks delete”.

## 12. Privacy and Cost When Deciding What Facts to Retain

Trying to preserve every fact can cause the application to store far more information than necessary. Therefore, before expanding the window or adding a semantic store, determine:

| Design Question | Practical Impact |
| --- | --- |
| **Does this fact need to be remembered beyond the current session?** | Determines short-term, per-thread, or long-term storage |
| **Who is authorized to use the fact?** | Tenant/user partitioning, conversation ownership checks |
| **Is the fact sensitive?** | Minimize storage, mask logs, encrypt, and restrict sending to providers |
| **Can the fact become stale?** | Requires timestamps, TTL, replacement, or re-validation |
| **Can the user request deletion?** | Must track every place the data is stored or copied |
| **Is the added cost justified?** | Measure tokens, latency, embeddings, and memory queries |

**Privacy:** old facts re-injected into the Prompt may still be transmitted to models outside the application. Retrieve only facts within the user's authorized scope; limit raw Prompt/response logging; ensure deletion workflows cover ChatMemoryRepository, transcripts, Vector Store, and relevant replicas.

**Cost:** shrinking the window generally curtails repeated Message volume, but does not automatically cap tokens at a fixed level. Adding summarization or retrieval also introduces compute and storage costs. Measure metrics such as total tokens per turn, latency, accurate fact-recall rate, missing-context error rate, and infrastructure cost.

**Consistency:** a fact does not merely need to be “remembered”—it must be the **right version**. A fact that the user has superseded should not keep resurfacing from long-term storage to override current explanations.

## 13. Verifying Eviction Behavior with Tests

A reliable test should inspect **which Messages ChatMemory actually holds**, rather than relying solely on an LLM response. An LLM might guess right despite missing context, or guess wrong despite having context.

~~~java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.UserMessage;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class MessageWindowEvictionTest {

    @Test
    void oldMessagesLeaveTheWindowAfterTheLimitIsExceeded() {
        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(new InMemoryChatMemoryRepository())
                .maxMessages(4)
                .build();

        String thread = "thread-1";
        memory.add(thread, List.of(
                new UserMessage("Code alias in example: ALPHA"),
                new AssistantMessage("I saw code ALPHA.")
        ));

        memory.add(thread, List.of(
                new UserMessage("I want Java examples."),
                new AssistantMessage("I will use Java.")
        ));

        memory.add(thread, List.of(
                new UserMessage("Explain Advisor."),
                new AssistantMessage("The Advisor helps process requests.")
        ));

        List<String> texts = memory.get(thread).stream()
                .map(message -> message.getText())
                .toList();

        assertEquals(4, texts.size());
        assertFalse(texts.stream().anyMatch(text -> text.contains("ALPHA")));
        assertTrue(texts.stream().anyMatch(text -> text.contains("Java")));
    }
}
~~~

The test uses the dummy fact **ALPHA** in place of personal data. It verifies the window mechanism using ordinary Messages and a four-Message limit. Specific policies for SystemMessage, ToolResponseMessage, and complex cases must be tested separately against the Spring AI version in use.

### Scenario Matrix to Test

| Scenario | Expected Observation |
| --- | --- |
| Below `maxMessages` threshold | Added Messages remain in the window |
| Threshold exceeded after multiple turns | Old Messages evicted per policy; most recent Messages remain |
| Key fact appeared only in evicted Message | ChatMemory.get no longer contains that fact |
| Old fact also appears in a new Message | Fact may stay in the window due to being restated |
| Two different conversation IDs | Windows managed independently, no data mixing |
| SystemMessage or tool calls present | Verify specialized rules, avoid extrapolating from User/Assistant-only examples |
| Structured fact store or Vector Store present | Facts evicted from ChatMemory can only be used if retrieval properly supplements them |
| User updates an old fact | Current info source is not overwritten by stale records |
| Concurrent requests sent | Write ordering and trimming policy do not unexpectedly drop facts |
| Conversation deleted | Thread data deleted within feature scope; unrelated threads unaffected |

## 14. Practice Exercise: From Losing Facts to Controlled Fact Retention

Build a Spring AI chatbot using ChatClient, MessageChatMemoryAdvisor, and MessageWindowChatMemory with `maxMessages(6)`.

**Phase A — Observe Evicted Facts**

1. On the first turn, have the user say “I prefer Kotlin examples”.
2. Continue for at least four Q&A turns on unrelated topics.
3. Call ChatMemory.get(conversationId) and check whether the Kotlin statement remains in the window.
4. Ask “Which language do I prefer for examples?”; compare the reply against the retrieved ChatMemory contents. Do not treat a lucky guess by the model as proof that it still has history.

**Phase B — Add Scoped Long-Term Memory**

1. Determine whether the fact “preferred example language” is appropriate for long-term storage and permitted by the user.
2. Store this attribute in a per-user/thread fact store with source and timestamp, or design appropriate retrieval from a Vector Store.
3. When the user asks again, retrieve the fact subject to permissions and place it in the reference context section of the Prompt.
4. Have the user update their preference from Kotlin to Java; verify the current fact is updated rather than returning two conflicting preferences.
5. Test with a different conversation ID and ensure the fact does not leak beyond its authorized scope.

**Phase C — Evaluate Trade-Offs**

Measure Prompt size, latency, model cost, and answer accuracy on context-dependent questions across three setups: small window, large window, and small window combined with retrieval. Repeat scenarios with updated facts, very old facts, and sensitive facts; choose the approach that fits real requirements.

### Self-Assessment Questions

1. Why can a Message being evicted from the window cause the model not to know a fact the user previously stated?
2. Why is “the fact is still in the database” insufficient to conclude the assistant can remember that fact?
3. Why does increasing `maxMessages` not equate to controlling tokens?
4. What makes a fact like “prefer Kotlin” different from a transient detail like “explain this code snippet”?
5. Why should a summary record timestamps, provenance, and which facts were superseded?
6. How does vector-based retrieval differ from chronological Message retrieval?
7. Why should an assistant's speculative response not automatically be treated as a new fact?
8. What practices prevent another user's facts from entering the Prompt?
9. Why can two concurrent calls cause the window to store Messages in an unexpected sequence?
10. Which check is more reliable: inspecting ChatMemory.get after exceeding the threshold, or inspecting an LLM-generated reply?

**Key takeaway:** evicting Messages helps cap costs and reduce noise, while simultaneously risking the loss of important facts, constraints, and decisions. MessageWindowChatMemory does not evaluate the importance of individual facts; it manages Messages strictly by window policy. For a chatbot to remember what truly matters, the application must define **which facts may be kept, where they live, whether they are still valid, who may retrieve them, and how to inject the right facts back into the Prompt**.
