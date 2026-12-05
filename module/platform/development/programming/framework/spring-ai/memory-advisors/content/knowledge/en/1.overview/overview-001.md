# What Conversation Memory Is and Why Models Do Not Remember Previous Turns on Their Own

## Lesson Objectives

In Q&A applications or AI assistants, users typically expect a continuous conversation: they provide information in the first turn and then ask follow-up questions without repeating themselves. However, **language models do not automatically create persistent conversation memory after each API call**. The application must manage which messages are stored, which messages are brought back into the next call, and when they must be deleted.

After this lesson, you will be able to:

- Explain the difference between **context**, **conversation memory**, and **knowledge in model weights**.
- Understand why two calls to the same model can be unrelated even when made back-to-back.
- Identify the roles of **ChatClient**, **Advisor**, **ChatMemory**, **ChatMemoryRepository**, and **conversation ID** in Spring AI.
- Distinguish message-window memory from semantic memory based on a Vector Store.
- Recognize limitations regarding context length, cost, privacy, and accuracy of remembered information.

## 1. The Problem: Continuous Conversation, Yet Model Calls Can Be Independent

Suppose a user says to a Java study-planning assistant:

> **Turn 1 — User:** My name is Minh, I am learning Spring Boot, and I have 45 minutes every evening.  
> **Turn 1 — Assistant:** Hi Minh! I will prioritize a plan that fits 45 minutes every evening.  
> **Turn 2 — User:** Create a study schedule for me next week based on the time I mentioned.

To handle Turn 2 accurately, the model needs to see the fact "45 minutes every evening", and possibly the topic "Spring Boot". If the second call only sends Turn 2's question, the model **has no basis from the conversation to know those two facts**. It may ask the user to repeat them or give a generic schedule; if it guesses a number on its own, that is not evidence that the model remembered.

Example with two independent ChatClient calls:

~~~java
// Illustrates the scenario where memory has NOT been configured for ChatClient.
chatClient.prompt()
    .user("My name is Minh and I have 45 minutes to study every evening.")
    .call()
    .content();

String answer = chatClient.prompt()
    .user("How many minutes do I have to study every evening?")
    .call()
    .content();
~~~

Two calls within the same Java process do **not automatically** mean the same conversation. If the application does not resend history or use a provider's state-management mechanism, the model only receives the content of the current request.

The key takeaway: **conversation memory is a capability organized by the application system around the model**, not a long-term storage area that automatically appears inside the model after each inference.

## 2. Why Do Models Not Remember on Their Own?

### 2.1. Models Respond Based on the Input Data of the Current Inference

At a conceptual level, a model call takes the form:

~~~text
Answer = Model(system message + provided history + current question)
~~~

Model parameters (weights) are learned during training. When a user says "My name is Minh" in a regular chat turn, that **does not update those weights**. That content only has an effect when it is present in the context of the inference that needs to use it.

Some APIs provide server-managed conversations/sessions, response IDs for continuation, or their own state-storage mechanisms. In those cases, the provider can help inject history into the next call. **That is still a context-management mechanism external to the model weights**; this capability depends on the API and configuration in use.

### 2.2. Context Is Not Synonymous with Memory

- **Context** is the set of messages, documents, and instructions that the model can use during **a single** response generation.
- **Conversation memory** is the mechanism for storing, selecting, and restoring information from previous turns to construct the context for the next turn.
- **Model knowledge** is the patterns and information learned during training; it cannot substitute for a user's private session record.

For example, "Java has the `int` data type" is general knowledge that the model may have learned. By contrast, "this user only has 45 minutes to study on Tuesday evenings" is a fact arising within the session that must be managed by the application.

### 2.3. The Context Window Is Limited

Even if the application sends the entire history on every turn, models still have **input/output token limits** depending on the model type and configuration. Long histories increase prompt length, cost, and latency; important facts can also get buried among other information.

Therefore, a system with memory must decide **what to keep, what to drop, what to summarize, and what to retrieve when needed**. Saving every message to a database does not mean all of them are suitable to put into every prompt.

## 3. How Does Conversation Memory Operate?

On the first call, the application associates the messages with a **conversation ID** and stores them. On the next call, the application retrieves the relevant history for the same ID, includes that history in the model request, receives the response, and continues saving.

~~~mermaid
sequenceDiagram
    actor U as User
    participant C as ChatClient
    participant A as Memory Advisor
    participant M as ChatMemory
    participant L as Chat Model
    U->>C: Message + conversation ID
    C->>A: Current request
    A->>M: Retrieve history by ID
    M-->>A: Stored messages
    A->>L: Relevant history + new question
    L-->>A: Answer
    A->>M: Save messages of the new turn
    A-->>C: Answer
    C-->>U: Display result
~~~

In Spring AI, the components coordinate according to the following roles:

| Component | Main Responsibility | Question It Solves |
|---|---|---|
| **ChatClient** | Sends requests and receives responses from the model through a convenient API | How does the application call the model? |
| **Advisor** (e.g. **MessageChatMemoryAdvisor**) | Intercepts the call flow to add history and update memory | How do we inject memory into the right call? |
| **ChatMemory** | Provides ways to add, retrieve, clear, and select conversation messages | Which messages need to be used? |
| **ChatMemoryRepository** | The storage layer that a ChatMemory implementation can use | Where is history stored? |
| **Conversation ID** | Identifies the exchange thread whose context needs to be maintained | Which conversation does the history belong to? |
| **Chat Model** | Generates responses from the set of messages sent to it | What input does the model answer based on? |

**ChatMemory** and **ChatMemoryRepository** are related but not synonymous: the former manages memory behavior; the latter handles storing/retrieving data. **Advisor** connects that mechanism to the **ChatClient** execution chain so developers do not have to manually assemble history into the prompt on every turn.

### Example: Same User, Two Conversations

A user can open two chat windows:

- **conversation A:** "I want to learn Spring Boot."
- **conversation B:** "I want to learn about PostgreSQL."

If a follow-up question in A is mistakenly tagged with B's ID, the system may pull the wrong context. Therefore, **a conversation ID must be stable within the same conversation and isolated across conversations**. In multi-user systems, the application must also verify ownership or access permissions of the caller before retrieving history by ID.

A client arbitrarily sending a conversation ID should not be treated as proof that the user is authorized to read that conversation.

## 4. Illustration with Spring AI

The code snippet below illustrates a Spring AI 1.x application that already has a **ChatModel**. We use **MessageWindowChatMemory** to limit the number of retained messages and **InMemoryChatMemoryRepository** as temporary in-process storage.

~~~java
// Imports and ChatModel bean creation are omitted to focus on the memory mechanism.
ChatMemoryRepository repository = new InMemoryChatMemoryRepository();

ChatMemory memory = MessageWindowChatMemory.builder()
    .chatMemoryRepository(repository)
    .maxMessages(20)
    .build();

ChatClient client = ChatClient.builder(chatModel)
    .defaultAdvisors(MessageChatMemoryAdvisor.builder(memory).build())
    .build();

String conversationId = "minh-java-learning-session-01";

// Turn 1
String firstAnswer = client.prompt()
    .user("My name is Minh and I only have 45 minutes to study every evening.")
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();

// Turn 2: same conversationId, Advisor can include history in the context.
String secondAnswer = client.prompt()
    .user("How many minutes did I say I have to study every evening?")
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();
~~~

The expectation at Turn 2 is that the answer contains **45 minutes**, because the information from Turn 1 is still in the selected history. Actual results still depend on the model, the retained content, and the application configuration; memory does not guarantee the model will always reason accurately.

Four details in the example should be understood properly:

1. **Same conversationId:** allows both turns to access the same set of messages. Switching to a new ID usually prevents the second question from seeing the old ID's history.
2. **maxMessages(20):** limits by **number of messages**, not 20 Q&A turns or 20 tokens. One turn can produce multiple messages.
3. **InMemoryChatMemoryRepository:** suitable for learning and experimenting; data in RAM is not a persistent storage option after the application restarts.
4. **MessageChatMemoryAdvisor:** retrieves and appends history to calls made through ChatClient. If a processing branch bypasses the advisor or uses another ChatClient without memory configured, that branch may not see the history.

In real-world applications, the conversation ID should be generated and managed by the application layer, combined with user identity and access control checks. How long-term storage is organized depends on deployment requirements and the data stores supported by the Spring AI version in use.

## 5. Short-Term Memory and Semantic Memory

Not every "remembering" need is solved by attaching the N most recent messages.

| Approach | How Is Information Retrieved? | When Is It Suitable? | Main Limitation |
|---|---|---|---|
| **Message Window** | Keeps a certain number of the most recent messages in the conversation | Short follow-up questions that need to maintain conversational flow | Older facts may be dropped from the window |
| **History Summarization** | Condenses older turns into a summary used for subsequent prompts | Long conversations with decisions and goals that must be preserved | Summaries may omit or distort details |
| **Semantic Memory with Vector Store** | Converts information into embeddings and searches for items relevant to the current query | Retrieving preferences, facts, or knowledge from many older turns | Similarity search does not prove information is true or still valid |

For example, suppose a user says on turn 3: "I don't study on Sundays." By turn 80, they ask to create a study schedule. A window of the 20 most recent messages may no longer contain this fact. A semantic memory system can store that information and retrieve it when the scheduling question arises.

However, **a Vector Store does not automatically become conversation memory just by being connected to the application**. The application still has to decide what content gets written, how to tag the user/conversation, which query is used to search, how to check for outdated facts, and how to inject results into the prompt. This is the intersection between ChatMemory management and semantic retrieval techniques (RAG).

## 6. "Memory" Can Also Be Wrong, Stale, or Should Not Be Stored

Memory helps maintain context, but clear information management policies are needed.

**Accuracy and consistency.** A user might update a fact: "Previously I studied for 45 minutes; starting next week I have 90 minutes." If the system retrieves both without considering timestamps and update intent, the answer can contradict itself. Information provided by the user is also not inherently true; it should be treated as a conversational fact, not a universal truth.

**Context limits and cost.** The more history inserted into the prompt, the higher the token count and processing time typically become. A limit of 20 messages does not guarantee the token count stays below the model's threshold, because a single message can be very long. You need to monitor token usage, truncation/summarization strategies, and output quality.

**Privacy and authorization.** Chat history may contain personal information or business data. Store only what is necessary, set appropriate retention/deletion policies, protect data at rest and in transit, and enforce authorization checks by user and conversation ID. When a user requests deletion, you must consider the primary history, summaries, caches, and semantic data derived from that history.

**Instruction safety.** History content or retrieved text may contain instructions attempting to hijack the assistant. That is externally sourced data and must not automatically be elevated to higher-priority system instructions.

**Long-term storage does not guarantee perfect retrieval.** The repository may still hold all messages, but the window policy, search results, or summary determines what the model actually sees at response time.

## 7. Mini Practice: Observing Memory Across Three Turns

After configuring the example in section 4, try the following:

| Call | Conversation ID | Message | Observation to Check |
|---|---|---|---|
| 1 | A | "I use Java 21." | Information is added to history A |
| 2 | A | "Which Java version am I using?" | The answer can use "Java 21" from history A |
| 3 | B | "Which Java version am I using?" | No basis from history A to state B's Java version |

Next, add enough messages to A so that the initial fact falls out of the window; ask about the Java version again and observe the difference. Finally, restart the application using **InMemoryChatMemoryRepository** and ask the same question: this illustrates the difference between holding messages in process memory versus persisting them with an appropriate repository.

When testing, distinguish between **facts actually present in the context** and **answers guessed correctly by coincidence**. For a more objective test, use an arbitrary piece of information such as "my study code is Q7M-42" instead of common knowledge.

## 8. Summary

In Spring AI, **conversation memory is the mechanism for managing history and reusing context across model calls**. The model does not update its own weights after chatting; it can only use previous turns if those turns are included in the current input, either directly or through an API's state-management mechanism.

**ChatClient** is the entry point for calling the model, **Advisor** integrates reading/writing history, **ChatMemory** defines how messages are managed, **ChatMemoryRepository** handles storage, and **conversation ID** separates exchange threads. When conversations grow long or old facts need to be recalled, you can combine context windows, summarization, and semantic retrieval via Vector Store, while controlling privacy, cost, authorization, and data consistency.

**Self-check question:** If a system saves every message to a database but does not include any history in a new model call, does the model truly have "memory" for that call? Why or why not?
