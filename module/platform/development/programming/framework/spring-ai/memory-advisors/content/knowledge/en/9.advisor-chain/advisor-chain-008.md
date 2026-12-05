# Distinguishing Advisor Context Parameters from Prompt Template Variables

## 1. Lesson Objectives

In Spring AI, both of the following snippets call a method named `param`:

~~~java
.user(u -> u.text("Explain {topic}").param("topic", "ChatMemory"))
~~~

~~~java
.advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
~~~

They **do not do the same thing**. The first supplies a value for a **prompt template variable** to generate text sent to the model. The second passes an **advisor context parameter** so a component in the Advisor chain knows how to handle the request, such as which conversation's memory to retrieve.

Confusing these two mechanisms can prevent the model from receiving intended text, prevent an Advisor from finding the conversation ID, omit Vector Store filters, or leak data across conversations.

This lesson belongs to the **Advisor Chain** chapter of the **SPRING_AI_MEMORY_ADVISORS** module, where applications use `ChatMemory`, `ChatMemoryRepository`, and Advisors attached to `ChatClient` to maintain context. After this lesson, you will be able to:

- Distinguish data **rendered into user/system prompts** from data **passed to Advisors for processing**.
- Correctly use `.user(... .param(...))`, `.system(... .param(...))`, and `.advisors(a -> a.param(...))`.
- Configure `ChatMemory.CONVERSATION_ID` in requests using `MessageChatMemoryAdvisor`.
- Understand how multiple Advisors share context, execution order, and interactions with RAG/Vector Store.
- Catch common errors involving keys, scope, privacy, and cost when injecting data into prompts.

> **Version note:** Primary examples use `ChatClient`, `MessageChatMemoryAdvisor`, and `ChatMemory` in **Spring AI 1.1.x / the traditional chat memory API branch**. In Spring AI **2.1.0**, `ChatMemory` and `MessageChatMemoryAdvisor` are marked deprecated in favor of **Session Memory**. The Advisor parameter-passing mechanism remains relevant; with Session Memory, use `MemoryAdvisor.CONVERSATION_ID` or the `SessionAdvisors.session(id)` helper per the corresponding docs.

## 2. Two "Data Spaces" in ChatClient

When constructing a `ChatClient` call, picture two separate paths:

~~~mermaid
flowchart TD
    APP["Spring Boot Application"] --> TM["Prompt template variables<br/>user/system .param(...)"]
    APP --> AC["Advisor parameters<br/>.advisors(a -> a.param(...))"]
    TM --> REN["TemplateRenderer<br/>replaces {topic}, {language}..."]
    REN --> PROMPT["Rendered UserMessage / SystemMessage"]
    AC --> CTX["Advisor context<br/>Map&lt;String, Object&gt;"]
    PROMPT --> CHAIN["Advisor Chain"]
    CTX --> CHAIN
    CHAIN --> MEMORY["Memory Advisor<br/>uses conversationId"]
    CHAIN --> RAG["RAG Advisor<br/>uses filter, per config"]
    MEMORY --> FINAL["Final Prompt"]
    RAG --> FINAL
    FINAL --> MODEL["Chat Model"]
~~~

In the diagram, **TemplateRenderer** turns strings containing placeholders into finished text. **Advisor context** is the parameter map Advisors read and share state through while processing a single call. An Advisor may decide to modify the prompt, inject history, or add retrieved documents, yet **merely placing a key into advisor context does not automatically insert that key/value into messages sent to the model**.

| Question | Prompt template variable | Advisor parameter |
|---|---|---|
| Configuration path | `.user(u -> u.text(...).param(...))` or `.system(s -> s.text(...).param(...))` | `.advisors(a -> a.param(key, value))` or `.advisors(a -> a.params(map))` |
| Where data is first consumed | `TemplateRenderer` for user/system content | `AdvisorSpec` and request context |
| Purpose | Replace placeholders with prompt text | Control Advisor behavior or share state across Advisors |
| Common data type | Values rendered as strings in templates | `Object` values such as IDs, filters, or configuration |
| Does the model see it directly? | Yes, **if** that prompt section is sent to the model | Not automatically; only if an Advisor explicitly injects information into the prompt |
| Automatically persisted across calls? | No | No; must be re-sent or stored via a separate state mechanism |
| Example | `topic = "Spring AI"` | `ChatMemory.CONVERSATION_ID = "chat-001"` |

The key takeaway is that **the two `param` calls belong to two distinct APIs**, even though the method name is identical.

## 3. Prompt Template Variables: Building Content the Model Reads

### 3.1. Variables in the User Prompt

~~~java
ChatClient chatClient = ChatClient.create(chatModel);

String answer = chatClient.prompt()
    .user(u -> u
        .text("Explain {topic} in {language}, with one Java example.")
        .param("topic", "ChatMemory")
        .param("language", "English"))
    .call()
    .content();
~~~

With the default renderer, the rendered user text becomes equivalent to:

~~~text
Explain ChatMemory in English, with one Java example.
~~~

Here, `topic` and `language` are template variable names, and their values go into the **question text**. The model uses the rendered text directly to generate an answer.

Spring AI uses `PromptTemplate` and defaults to `StTemplateRenderer` based on StringTemplate, which typically recognizes `{...}` placeholders. When an application needs to embed JSON or syntax with many curly braces, choose an appropriate renderer or delimiter intentionally to avoid conflicts.

### 3.2. Variables in the System Prompt

~~~java
String answer = chatClient.prompt()
    .system(s -> s
        .text("You are a {subject} tutor. Always answer in {language}.")
        .param("subject", "Spring AI")
        .param("language", "English"))
    .user("What is ChatMemoryRepository used for?")
    .call()
    .content();
~~~

In this example, `subject` and `language` are substituted into the **SystemMessage**, while the user content is the question. There is no need to put those two values into Advisor context if no Advisor consumes them.

You can also declare a default system template on `ChatClient.Builder`:

~~~java
ChatClient client = ChatClient.builder(chatModel)
    .defaultSystem("You are a {subject} instructor.")
    .build();

String answer = client.prompt()
    .system(s -> s.param("subject", "Spring AI"))
    .user("Explain the lifecycle of a conversation.")
    .call()
    .content();
~~~

Template rendering belongs to prompt preparation. If a placeholder is used without supplying the corresponding variable, you may hit a rendering error or unexpected text depending on the renderer and configuration. Verify rendered output rather than expecting an Advisor to locate missing variables automatically.

### 3.3. Template Parameters Are Not Memory

~~~java
chatClient.prompt()
    .user(u -> u.text("My name is {name}.").param("name", "Lan"))
    .call()
    .content();
~~~

If the next call is simply:

~~~java
chatClient.prompt()
    .user("What is my name?")
    .call()
    .content();
~~~

then having used `.param("name", "Lan")` **does not make the model remember Lan on a new request**. To preserve context across turns, the application must resend history or configure memory with a consistent conversation identifier.

## 4. Advisor Parameters: Supplying Control Data to the Chain

### 4.1. Passing One or Multiple Parameters

`AdvisorSpec` supports two ways to set context parameters:

~~~java
// Single parameter:
.advisors(a -> a.param("app.mode", "study"))

// Multiple parameters:
.advisors(a -> a.params(Map.of(
    "app.mode", "study",
    "app.requestTag", "lesson-001"
)))
~~~

The `Map` uses `String` keys and `Object` values. This is **input data for Advisors**; by itself it does not become `{app.mode}` or text in the user prompt.

Use clear, descriptive keys; for built-in Advisors, use **library-provided key constants** instead of guessing raw strings. For instance, `ChatMemory.CONVERSATION_ID` is the key read by Memory Advisors to locate history.

### 4.2. Why Do Advisors Need Context?

An Advisor can use context to:

1. Select history from `ChatMemory` by conversation ID.
2. Filter documents from `VectorStore` by group/context, if the retrieval Advisor supports that key.
3. Choose a processing policy or per-call metadata.
4. Pass derived data between Advisors within the same chain.
5. Attach application-managed tracing metadata, provided security policies are respected.

An Advisor may inject retrieved text into the prompt, yet **that is programmed Advisor behavior**, not an automatic template-rendering feature of `AdvisorSpec.param`.

## 5. Classic Case: Conversation ID for MessageChatMemoryAdvisor

### 5.1. Configuring ChatMemory and the Advisor

The following code uses traditional Spring AI chat memory:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;

ChatMemory chatMemory = MessageWindowChatMemory.builder()
    .maxMessages(20)
    .build();

ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(
        MessageChatMemoryAdvisor.builder(chatMemory).build()
    )
    .build();
~~~

`MessageWindowChatMemory` manages history with a `maxMessages` limit, while `MessageChatMemoryAdvisor` reads/writes memory around `ChatClient` calls. `ChatMemoryRepository` is the storage layer beneath `ChatMemory`; to survive restarts, configure a persistent repository rather than the default in-memory one.

### 5.2. Passing Conversation ID into the Advisor Space

~~~java
String conversationId = "user-42:java-study-001";

// Turn 1:
String first = chatClient.prompt()
    .user(u -> u
        .text("I want to study {topic} for 40 minutes every evening.")
        .param("topic", "Spring AI"))
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();

// Turn 2, same conversation ID:
String second = chatClient.prompt()
    .user("How many minutes did I say I would study each evening?")
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();
~~~

In Turn 1:

- Variable `topic` renders as **Spring AI** inside `UserMessage`.
- `ChatMemory.CONVERSATION_ID` is placed into **advisor context** with value `user-42:java-study-001`.
- The Memory Advisor uses this key to retrieve and update history for the right conversation.

In Turn 2, no template variable is needed, yet **you still must pass the conversation ID** so the Advisor loads the right history. The model can answer **40 minutes** if Turn 1's fact remains saved and enters context.

In current Spring AI versions using memory advisors, **omitting the conversation ID throws `IllegalArgumentException` at runtime**; there is no shared default conversation ID across requests. This prevents accidentally mixing history across users.

### 5.3. Wrong: Putting Conversation ID Only in a Prompt Variable

~~~java
// Missing conversation ID in advisor context:
chatClient.prompt()
    .user(u -> u
        .text("I am using conversation {conversationId}.")
        .param("conversationId", conversationId))
    .call()
    .content();
~~~

The text sent to the model may contain the ID, yet `MessageChatMemoryAdvisor` **does not extract conversation IDs from prompt prose**. If the Memory Advisor requires the parameter and the key is absent from context, the request can be rejected at runtime.

### 5.4. Wrong: Putting `topic` Only in Advisor Context

~~~java
// This snippet only puts topic into advisor context.
chatClient.prompt()
    .user(u -> u.text("Explain {topic}."))
    .advisors(a -> a.param("topic", "Spring AI"))
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();
~~~

`"topic"` in advisor context **does not fill the `{topic}` placeholder** in the user prompt. To render user text, you must also call `.user(u -> u.text(...).param("topic", "Spring AI"))`. Even if both spaces contain a key with the same name, they remain **two separate data sources**.

## 6. Combining Templates and Multiple Advisor Parameters in One Call

In real applications, you often need both template variables and parameters for Memory/RAG Advisors.

Example:

~~~java
String conversationId = "user-42:java-study-001";
String topic = "ChatMemory";
String language = "English";

String answer = chatClient.prompt()
    .system(s -> s
        .text("You teach {subject}. Answer in {language}.")
        .param("subject", "Spring AI")
        .param("language", language))
    .user(u -> u
        .text("Explain {topic} with an example of a chat session.")
        .param("topic", topic))
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();
~~~

Tracking table:

| Name | Value | Where placed? | Used by whom? |
|---|---|---|---|
| `subject` | `Spring AI` | System template | `TemplateRenderer` to build `SystemMessage` |
| `language` | `English` | System template | `TemplateRenderer` |
| `topic` | `ChatMemory` | User template | `TemplateRenderer` to build `UserMessage` |
| `ChatMemory.CONVERSATION_ID` | `user-42:java-study-001` | Advisor context | Memory Advisor |

**Conversation ID does not need to appear in prompt text.** Putting internal IDs into system/user messages usually does not help the model perform its task and wastes tokens or exposes unnecessary metadata.

If users need to see a conversation title in the answer, the application can pass a sanitized display title through a separate template variable; **display titles never replace the ID used for data partitioning**.

## 7. How Does Context Flow Across Multiple Advisors?

`ChatClient` allows registering multiple Advisors such as Memory Advisors, RAG Advisors, and custom Advisors. Conceptually:

~~~mermaid
sequenceDiagram
    participant App as Application
    participant CC as ChatClient
    participant A1 as Memory Advisor
    participant A2 as RAG Advisor
    participant M as Chat Model
    App->>CC: User/System prompt + advisor params
    CC->>CC: Render prompt template variables
    CC->>A1: Request + advisor context
    A1->>A1: Fetch history by conversationId
    A1->>A2: History-augmented prompt + context
    A2->>A2: Retrieve relevant documents
    A2->>M: Data-augmented prompt
    M-->>A2: Response
    A2-->>A1: Response + context
    A1-->>CC: Response and memory update
    CC-->>App: Result
~~~

The diagram shows the conceptual flow; exact behavior depends on Advisor types and execution order. Important principles:

- **Requests and responses carry context** to share data between Advisors during **the same invocation**.
- `CallAdvisor` executes synchronously; `StreamAdvisor` handles streaming response flows.
- Smaller `getOrder()` values **run earlier on the request path**; on the response path, order reverses like a stack.
- Advisor order can affect search input: if the Memory Advisor injects history before the RAG Advisor, retrieval may receive a question accompanied by extra context, depending on the Advisor's logic.
- Context is not automatically saved into `ChatMemoryRepository`. To remember information across calls, use durable read/write mechanisms designed by the application.

Spring AI generally recommends registering Advisors when building `ChatClient` with `defaultAdvisors(...)`, then supplying **per-request changing values** like conversation ID via `.advisors(a -> a.param(...))`.

## 8. Example: Reading a Parameter in a Custom Advisor

A custom Advisor can inspect context supplied on the request. For example, a `CallAdvisor` that validates `app.requestCategory` and forwards the request without altering the prompt:

~~~java
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;

public final class RequestCategoryAdvisor implements CallAdvisor {

    @Override
    public String getName() {
        return "RequestCategoryAdvisor";
    }

    @Override
    public int getOrder() {
        return 100;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request, CallAdvisorChain chain) {

        Object category = request.context().get("app.requestCategory");

        if (category != null && !(category instanceof String)) {
            throw new IllegalArgumentException(
                "app.requestCategory must be a String"
            );
        }

        // Use category if needed to steer Advisor behavior.
        // Do not inject category into the prompt when only reading context.
        return chain.nextCall(request);
    }
}
~~~

Attaching the Advisor and passing the parameter at call time:

~~~java
ChatClient client = ChatClient.builder(chatModel)
    .defaultAdvisors(new RequestCategoryAdvisor())
    .build();

String output = client.prompt()
    .user(u -> u
        .text("Explain {topic}.")
        .param("topic", "Advisor"))
    .advisors(a -> a.param("app.requestCategory", "education"))
    .call()
    .content();
~~~

Here:

- `category` is read from `request.context()`; the code **does not** insert `education` into the prompt.
- `topic` is rendered as `Advisor` inside the user message.
- If the application wants to include category information in the prompt, you must explicitly build an updated prompt in the Advisor or put a corresponding template variable into the user/system template.

Class names and `ChatClientRequest.context()` in this example are based on Spring AI **1.1.x**. For other versions, verify the exact Javadoc before implementing custom Advisors.

## 9. RAG Example: Filtering Vector Store via Context, Setting Topic via Template

In RAG, an application can use the rendered question to search documents while needing another parameter to restrict results. Spring AI provides `VectorStoreDocumentRetriever.FILTER_EXPRESSION` for per-request metadata filtering when using `RetrievalAugmentationAdvisor`.

Suppose `retrievalAugmentationAdvisor` is configured with a `VectorStore` that supports metadata filters:

~~~java
String answer = chatClient.prompt()
    .user(u -> u
        .text("Explain {topic} based on authorized retrieved documents.")
        .param("topic", "ChatMemoryRepository"))
    .advisors(retrievalAugmentationAdvisor)
    .advisors(a -> a.param(
        VectorStoreDocumentRetriever.FILTER_EXPRESSION,
        "category == 'spring-ai'"
    ))
    .call()
    .content();
~~~

Here:

| Data element | Role |
|---|---|
| `topic = ChatMemoryRepository` | Rendered into the question; model and retrieval step can use the rendered question |
| `FILTER_EXPRESSION = "category == 'spring-ai'"` | Parameter instructing the retriever how to select documents by metadata |
| `retrievalAugmentationAdvisor` | Orchestrates retrieval/augmentation and injects relevant documents into the prompt |

This illustrates a **content filter**. In multi-user applications, tenant or authorization filters must be **derived from server-authenticated identity**, never accepted arbitrarily from users. Never rely on a prompt sentence like `"only show my data"` as an access control boundary for a Vector Store.

In complex setups, filter key names and value types can differ across Advisors/retrievers and library versions. Always use the official constants and contracts of the installed components.

### An Advisor's Internal Template Is Also a Separate Scope

Some RAG Advisors have an **internal** `PromptTemplate` governing how retrieved documents are merged into the prompt. This template does not necessarily share the `TemplateRenderer` configured for `ChatClient.user()` or `ChatClient.system()`.

Thus, distinguish three concepts:

1. **User/system template variables** rendered by `ChatClient`.
2. **Advisor context parameters** consumed by an Advisor to steer execution.
3. **Internal Advisor template variables** used when the Advisor itself formats augmented prompt sections.

For example, customizing the internal template of `VectorStoreChatMemoryAdvisor` requires that Advisor's own builder/template settings; passing `.user(... .param(...))` does not substitute placeholders inside an Advisor's internal template.

## 10. Common Errors and Diagnostics

| Symptom | Possible cause | How to check |
|---|---|---|
| Memory Advisor reports missing conversation ID | ID was put in `.user().param()` or omitted from current request | Pass `.advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))` on every memory-enabled call |
| User prompt still shows `{topic}` or fails to render | `topic` passed in advisor context instead of user template param | Put `topic` in `.user(u -> u.text(...).param(...))` |
| RAG retrieves out-of-scope documents | Wrong filter key, Advisor ignores filter, or filter too permissive | Verify official context constant, metadata, permissions, and retrieval output |
| History mixes across users | Fixed shared ID; trusting client-supplied ID | Generate/verify ID server-side per user/tenant and access rights |
| Custom Advisor cannot find value | Misspelled key, passed to wrong space, or wrong value type | Check exact key/type in `request.context()` |
| Advisor runs on prompt missing context from another Advisor | Wrong chain order | Check `getOrder()` and request-path mutations |
| Logs contain sensitive content | Logging entire prompt, memory, or context map | Log only safe metadata and counts; mask IDs/secrets where needed |
| Advisor param passed on previous turn missing on new turn | Context lives per invocation, does not persist across requests | Pass key on every call or use a repository/state mechanism |

### Special Pitfall: Same Key Name in Both Spaces

~~~java
chatClient.prompt()
    .user(u -> u.text("I am learning {topic}.")
        .param("topic", "Java"))
    .advisors(a -> a.param("topic", "Spring AI"))
    .call()
    .content();
~~~

In this example:

- `UserMessage` will contain **"I am learning Java."** via template variable `topic`.
- A custom Advisor reading `request.context().get("topic")` will get **Spring AI**.
- Sharing the name `topic` does not mean the two values overwrite one another. Still, reusing the same name invites confusion; prefer namespaced keys like `app.requestTopic` in Advisor context when the two values serve different roles.

If a Memory Advisor were enabled in this snippet, you would still need to supply `ChatMemory.CONVERSATION_ID`; the code above focuses solely on key-name collision and assumes no Memory Advisor is active.

## 11. Privacy, Cost, and Consistency

**Privacy.** Advisor context may carry internal IDs, tenant filters, trace markers, and metadata. Never dump all of it into prompts or indiscriminately log the whole context map. Enforce permissions before querying history from `ChatMemoryRepository` or documents from `VectorStore`. A conversation ID is not an authorization credential for reading that conversation's data.

**Cost.** Putting data into template variables contributes to prompt text, which can raise token counts. Putting metadata in advisor context alone does not automatically add tokens, yet if an Advisor uses that value to pull dozens of messages or many RAG documents into the prompt, cost and latency still rise. Track message counts, actual tokens, retrieval volume, and processing latency.

**Consistency.** `conversationId` should stay stable across turns of the same conversation and change when a user starts a new chat. `ChatMemory` applies message retention policy; `ChatMemoryRepository` reads/writes data. If you need to remember a long-term preference and retrieve it months later, design durable storage or semantic memory; **per-request Advisor context is not long-term storage**.

**Input safety.** A prompt template variable can contain untrusted user text. Substituting placeholders does not turn that text into trusted system instructions. Likewise, content retrieved from `VectorStore` must be treated as data so uncontrolled prose never steers authorization checks or tool invocations.

## 12. Practice Lab: Fixing Parameter Passing Bugs

### Exercise A — Render Prompt and Keep Consistent Conversation ID

Create a `MessageWindowChatMemory` with `maxMessages(8)` and attach `MessageChatMemoryAdvisor` to `ChatClient`. Run two turns:

- Turn 1: user template `"I study {subject} for 25 minutes every evening."`, pass `subject = "Spring AI"`, and attach an application-generated conversation ID.
- Turn 2: `"How many minutes do I study each evening?"`, passing the **same** conversation ID.

Verify that user text renders accurately, history contains Turn 1's messages, and Turn 2's answer has the **25 minutes** fact available in context. Distinguish model output from actual memory state so you never mistake a lucky guess for proof.

### Exercise B — Introduce Bugs Intentionally

Move `conversationId` from `.advisors(a -> a.param(...))` to `.user(u -> u.text(...).param(...))` and observe how the Memory Advisor reacts. Next, move `subject` from the user template to Advisor context while keeping `{subject}` in the text; observe the rendering failure or unrendered placeholder.

**Passing criteria:** clearly explain **which component** needs each piece of data, **which API path** must deliver it, and **why the two spaces are not interchangeable**.

### Exercise C — Context and Advisor Order

Add `RequestCategoryAdvisor` from Section 8 and pass `app.requestCategory = "education"`; verify the Advisor reads the value without injecting it into the prompt. Combine with a filter-enabled RAG Advisor to observe context's role in document retrieval. Adjust Advisor orders for realistic goals and inspect request/response safely.

### Self-Check Questions

1. In `.user(u -> u.text("Study {topic}").param("topic", "Java"))`, what substitutes `{topic}`?
2. Does `.advisors(a -> a.param("topic", "Java"))` automatically substitute `{topic}` in the user prompt?
3. Why must `ChatMemory.CONVERSATION_ID` be placed in each request's advisor context?
4. Can a single call use both template variables and Advisor parameters? Give an example.
5. When multiple Advisors join the chain, how does `getOrder()` affect request and response contents?
6. Why should tenant filters never be taken from user prose and trusted directly?
7. Does data passed into Advisor context automatically become persistent memory?
8. Why does customizing `ChatClient.templateRenderer()` not automatically alter every Advisor's internal template?

## 13. Summary

**Prompt template variables** supply data for `TemplateRenderer` to substitute placeholders and generate `UserMessage` or `SystemMessage` content. **Advisor context parameters** supply configuration/orchestration data along the Advisor chain—helping Memory Advisors locate the right conversation ID, helping RAG Advisors apply filters, or letting custom Advisors exchange state. Both may share key names and use a method called `param`, yet **they operate in completely different scopes**.

In Spring AI, `ChatMemory` and `ChatMemoryRepository` manage history storage and retrieval, while `MessageChatMemoryAdvisor` injects appropriate history into `ChatClient`. Always place conversation IDs in the proper space and enforce access checks before reading data. For new projects on Spring AI 2.1+, follow the transition toward **Session Memory** while preserving the strict separation between **template variables** and **advisor context parameters**.

### References

- [Spring AI Reference — Chat Client: Prompt Templates and Advisor Configuration](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `.user/.system` with template params, `AdvisorSpec.param/params`, and Advisor configuration.
- [Spring AI Reference — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): `ChatClientRequest`, context, execution ordering, and custom Advisor examples.
- [Spring AI Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `MessageChatMemoryAdvisor`, conversation ID, and migration to Session Memory.
- [Spring AI Reference — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): `VectorStoreDocumentRetriever.FILTER_EXPRESSION` in advisor context.
- [Spring AI Java API 1.1.8 — ChatClientRequest](https://docs.spring.io/spring-ai/docs/1.1.8/api/org/springframework/ai/chat/client/ChatClientRequest.html): `context()` method for reading the map inside Advisors.
