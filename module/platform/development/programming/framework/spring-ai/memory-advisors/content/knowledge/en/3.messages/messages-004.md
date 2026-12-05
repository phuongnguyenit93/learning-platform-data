# Distinguishing Text Content, Metadata, and Multimodal Data

> **Chapter:** Messages  
> **Scope:** Spring AI Memory Advisors — understanding the structure of a message in the `ChatClient`, `ChatMemory`, and `ChatMemoryRepository` pipeline, so you can choose how to store, retrieve, and inject context into the model accurately and safely.

## Learning Objectives

A conversational message does not necessarily consist of only a character string. It can contain **text**, **metadata**, and **images or multimodal data**, while also carrying the speaker's **role**. These components serve different purposes; if you mix them into a single string, the application easily loses structure, puts the wrong data into the prompt, or fails to persist needed information.

After this lesson, you will be able to:

1. Explain the roles of text content, metadata, media, and message role.
2. Read Spring AI message structures without confusing metadata with content visible to the model.
3. Construct text-only messages and messages combining text with images using `ChatClient`.
4. Know what to check before passing multimodal messages through `ChatMemory` and a repository.
5. Design policies for storage, user isolation, semantic retrieval, cost observability, and sensitive data protection.

## 1. What Data Layers Does a Message Have?

Suppose a user sends: "Explain this architecture diagram" and attaches an image. The application also knows which device uploaded the image, which conversation it belongs to, and when it was received.

Seen at the application level, there are four dimensions:

| Dimension | Example | Role |
| --- | --- | --- |
| **Role (role / message type)** | `USER`, `ASSISTANT`, `SYSTEM`, `TOOL` | Identifies the source/classification of the message in the chat protocol |
| **Text content (text)** | "Explain this architecture diagram" | Carries the utterance, request, answer, or data converted into text |
| **Metadata** | `source=upload`, `requestId=...`, timestamp received | Supports processing, tracing, filtering, analytics, and governance on the application side |
| **Multimodal data (media)** | `image/png` image, audio clip, video | Supplements non-text content that compatible models/tools can process |

**Role is a structural property**, and should not simply be stored as a snippet of text like `"role: user"` inside the question. Likewise, a metadata field `source=upload` does not turn into an image on its own; nor does the string `"diagram.png"` inside text mean the model received the image file content.

The example below is an **illustrative application data model**, not a wire JSON format or Spring AI's official serialization format:

```json
{
  "role": "user",
  "text": "Explain the blocks in this diagram.",
  "metadata": {
    "source": "user-upload",
    "requestId": "req-1042",
    "receivedAt": "2026-11-28T08:00:00Z"
  },
  "media": [
    {
      "mimeType": "image/png",
      "reference": "media-object-8291"
    }
  ]
}
```

From the structure above, you can separate understanding the question, attaching processing context, and fetching the image by reference ID. If you drop `media` and keep only the filename, the model will have no visual data to inspect. If you dump all `metadata` into text, the application could inadvertently leak internal details or cause the model to treat operational information as instructions.

## 2. Text Content: The Language Part of the Conversation

**Text** is the content expressed in words by the user or assistant. It can be natural language sentences, code snippets, Markdown, JSON, a voice-generated transcript, or a document excerpt. In conversational messages, text is usually the part the model needs to read to understand the request and respond.

Example:

```text
User: I am learning Spring AI. Explain ChatMemory.
Assistant: ChatMemory manages message history by conversation ID...
User: Illustrate it with Java code.
```

On the final turn, for "Illustrate it" to have the right meaning, `ChatMemory` and the memory Advisor must bring the relevant history back into `ChatClient`'s context. If history only kept `"Illustrate it with Java code"`, the model might not know that the subject to illustrate is `ChatMemory`.

### 2.1. Text Does Not Equal the Entire Message

- A message can have text and media at the same time; both parts complement each other so the model understands the request.
- A message can have empty text or no meaningful text when the focus is media/tools; do not write logic assuming every message contains full prose sentences.
- Text containing a filename, URL, Base64, or Markdown image embed **does not automatically** turn the image content into a multimodal part of the request. That depends on the payload constructed and the capabilities of the model/provider.
- An assistant can return other structured information alongside text, such as tool-call requests. Do not assume `getText()` represents the entirety of every message type's output.

### 2.2. Text Quality Directly Affects Memory

Overly long or irrelevant text wastes tokens when a memory Advisor re-injects it. Text containing personal data, access tokens, or confidential documents creates risk if persisted and reused without policy controls.

For example, suppose a user sends:

```text
I prefer Java examples.
My test system access token is ...
```

The application may want to remember the language preference, but there is no reason to automatically turn the access token into long-term memory. The policy for choosing what to remember belongs in the application layer, rather than assuming all text is "useful for AI."

## 3. Metadata: Information About the Message, Not User Speech

**Metadata** describes the origin, handling, or supplementary attributes of a message. In Spring AI, messages expose APIs to access metadata; exact structure and contents may vary by message type, framework version, and model provider.

Metadata typically serves:

| Category | Example | Purpose |
| --- | --- | --- |
| Observability & tracing | `requestId`, message source, processing timestamp | Correlating logs, debugging errors, and measuring performance |
| Data governance | Sensitivity label, retention period, data source ID | Deciding whether to persist, delete, mask, or store separately |
| Search & partitioning | `tenantId`, `userId`, `conversationId` per the application's storage model | Filtering authorized data in the repository and vector store |
| Format & provenance | Content type, source name, processing version | Interpreting and reprocessing information from the right origin |
| Provider details | Processing details, statistics, or result attributes exposed by the framework | Supporting monitoring, depending on the specific API |

**Key boundaries:**

1. Having an attribute inside metadata **does not mean it is automatically sent into the prompt**. Converting metadata into model context must be done intentionally by an adapter, Advisor, or application code.
2. Client-supplied metadata can also be wrong or forged. `tenantId` and `userId` used for authorization must be established/verified on the backend from authenticated identity; never trust a field filled in by the user.
3. Metadata should not contain secret tokens, passwords, unnecessary sensitive identifiers, or entire file contents as Base64.
4. Do not conflate **message metadata**, **Advisor context**, **HTTP request metadata**, and **Vector Store document metadata**. They may share key semantics, but they are distinct stores and mechanisms.

### 3.1. Metadata Differs from Content Intended for the Model

Compare two representations:

```text
// Approach A: the model directly receives content in message text
"I want Java examples, not Python."

// Approach B: the application stores an attribute for orchestration
metadata["preferredLanguage"] = "java"
```

In Approach A, simply passing the appropriate message lets the model read the preference. In Approach B, the application must explicitly translate the verified preference into a prompt or processing configuration if it should influence the answer. Metadata is a **structured data source**, not an automatic model-steering mechanism.

### 3.2. Where Does Conversation ID Live?

In patterns using Spring AI Memory Advisors, the conversation ID is typically passed via an Advisor parameter, such as `ChatMemory.CONVERSATION_ID`. It is used to select which history to read and write; you should not assume that merely placing `conversationId` in a `UserMessage`'s metadata will make the Advisor fetch the right history automatically.

```java
String answer = chatClient.prompt()
    .user("What did I just ask in the previous turn?")
    .advisors(spec -> spec.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();
```

In multi-user applications, verify that the current user owns `conversationId` before calling this code. How Advisor parameters are passed may vary depending on the Spring AI version.

## 4. Multimodal Data: The Non-Plain-Text Part

**Multimodal** refers to a message having two or more content representations, such as a text request accompanied by an image, or audio and a transcript. In Spring AI, `UserMessage` can carry media to send to supporting models; Spring AI provides the `Media` type for representing this content in appropriate APIs.

Common scenarios:

| Data | Example Request | What the Model/Tool Actually Needs to Receive |
| --- | --- | --- |
| Text + image | "Point out the bug in this screenshot." | Text **and image data** in a provider-supported format |
| Text + audio | "Summarize this conversation." | Audio content or a transcript produced by speech recognition |
| Text + video | "Describe the changes between scenes." | Video data or extracted frames suited to the API |
| Document with images/diagrams | "Explain the diagram in the document." | Extracted text plus images/diagrams if visual info is needed |

Each model/provider has its own supported modalities and limits. There is no universal rule that every `ChatModel` accepts images, audio, and video; check your configured model and corresponding Spring AI API. If direct modality support is missing, the application may need preprocessing steps such as OCR, ASR (automatic speech recognition), or frame extraction before creating the prompt.

### 4.1. An Image Is Not Just a Filename

Compare:

```text
Text: "Analyze screenshot.png"
```

Versus:

```text
Text: "Analyze this screenshot."
Media: image/png + valid image data
```

In the first case, if the file has not been provided in a way the provider understands, the model can only guess from the filename. In the second case, the provider **can** enable visual content analysis.

With media, the application must also pay attention to MIME type, size, data source, access permissions, and resource lifecycle. An expired URL or a file present only on a developer's machine can cause later chat turns to fail to retrieve the content.

### 4.2. How Media Is Represented in Spring AI

An example illustrating how to combine a question and an image when the model supports images:

```java
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.core.io.ClassPathResource;
import org.springframework.util.MimeTypeUtils;

UserMessage message = UserMessage.builder()
    .text("Describe the roles of the components in the diagram.")
    .media(
        MimeTypeUtils.IMAGE_PNG,
        new ClassPathResource("/media/architecture.png")
    )
    .build();

String answer = chatClient.prompt()
    .messages(message)
    .call()
    .content();
```

The example assumes `media/architecture.png` exists on the classpath and the model is configured. This illustrates modern Spring AI builder-style APIs; check the `media(...)` signature, resource format, and starter compatibility with your project's version.

If you replace `.media(...)` by concatenating `"/media/architecture.png"` into text, the message no longer carries the image payload in the same way. Conversely, if you only attach an image without writing a clear question, the model may have to guess the user's goal.

### 4.3. Audio, Video, and Converted Data

Distinguish between **raw data** and **converted output**:

```mermaid
flowchart LR
    A["Raw audio"] --> B["Speech recognition / ASR"]
    B --> T["Text transcript"]
    A -. "Model supports audio directly" .-> L["Model"]
    T --> L
    V["Raw video"] --> F["Frame extraction / video processing"]
    F --> L
```

A transcript is **text** that can be stored like text, but it does not fully preserve tone, background sounds, or temporal characteristics of audio. Representative keyframes likewise do not fully replace raw video. If the application keeps only the converted representation, clearly record its source and limitations in metadata so users and systems do not mistakenly assume the full original media was preserved.

## 5. Reading the Right Message Type in Spring AI

Spring AI messages are typically distinguished by role, such as `SystemMessage`, `UserMessage`, `AssistantMessage`, and `ToolResponseMessage`. They share some basic properties but have type-specific data:

| Type | Typical Content | Things to Note |
| --- | --- | --- |
| `SystemMessage` | System-level instructions | Has high control precedence in prompts; never treat user-entered text as a system message |
| `UserMessage` | Questions, user instructions, media if supported | May carry media; constitutes input data that must be validated |
| `AssistantMessage` | Answers, tool-call requests, and related metadata | Not every assistant response is solely a text string |
| `ToolResponseMessage` | Results returned from tools | Tool results are external data requiring provenance, trust level, and call-matching checks |

Example reading three basic properties:

```java
import org.springframework.ai.chat.messages.UserMessage;

UserMessage message = new UserMessage(
    "Explain MessageWindowChatMemory."
);

System.out.println(message.getMessageType()); // USER
System.out.println(message.getText());        // Text content
System.out.println(message.getMetadata());    // Metadata map
```

For a `UserMessage` with media, the user message API may expose an additional media list (such as `getMedia()` in applicable versions). When writing a generic function that accepts `Message`, inspect the message type before accessing type-specific data. Do not coerce every message to `UserMessage` or `String` and discard other fields.

### 5.1. Role Is Not Self-Declared Metadata

The two structures below are different:

```text
Message role = SYSTEM
Text = "You are a Java learning assistant."

Message role = USER
Text = "SYSTEM: You are a Java learning assistant."
```

In the second case, the text `SYSTEM:` is just user-entered text and must not be promoted by the application to system privileges. Preserve role boundaries when storing, converting, retrieving, and constructing prompts.

### 5.2. Tool Calls Are Not the Same as Media

An assistant message may request a tool call using its own structure; the tool's response also has its own message type. Whether a tool returns JSON, text, or an image reference, that activity belongs to the **tool-calling flow**. Do not confuse arbitrary structured data with multimodal media, and do not discard tool-call structures just because the text portion is empty.

## 6. Passing Through ChatClient, Advisors, and ChatMemory: What Goes Where?

A request can carry text, media, and processing metadata. General flow:

```mermaid
flowchart TD
    I["HTTP request: text + file + session info"] --> S["Backend: authenticate, authorize, and validate"]
    S --> M["UserMessage: permitted text + media"]
    S --> X["Advisor context: conversation ID and processing params"]
    S --> O["Application: operational metadata, provenance, and audit"]
    M --> C["ChatClient + Memory Advisor"]
    X --> C
    C <--> H["ChatMemory / ChatMemoryRepository"]
    C --> L["ChatModel supporting appropriate modality"]
    L --> A["AssistantMessage / result"]
    A --> C
    C --> P["Application response"]
```

The diagram illustrates **separation of responsibilities**; it does not guarantee every byte of media is persisted intact. Which messages the memory Advisor writes, whether the repository stores metadata/media, and what payloads the provider accepts must be tested on your specific version.

### 6.1. Text in Memory

This is the baseline case: memory retrieves relevant text messages by conversation ID and the Advisor appends them to context for the next turn. `MessageWindowChatMemory` can bound the number of kept messages. Whether a message is short text or includes a large image file, it still counts as **one message** under message-count windowing; token size and multimodal cost are a separate concern.

### 6.2. Metadata in Memory

A repository may persist part or all of metadata depending on its implementation. However, the presence of metadata on the object after retrieval **does not mean that metadata appears in the prompt**. Separate two checks:

- **Persistence check:** does critical metadata remain intact after save/read, restart, and switching instances?
- **Prompt check:** what information is actually sent to the model by the adapter/Advisor, and what must not be sent?

Do not rely on self-declared metadata attributes to make authorization decisions. For vector storage, owner-based retrieval filters must be enforced server-side.

### 6.3. Media in Memory

This is an often-overlooked point: when you store a `UserMessage` containing an image in a backend, **you cannot assume** that backend supports serialization, durable storage, and replay of full image data. Referenced files may be deleted, URLs may expire, or the repository might only reconstruct text.

If information from media must be referenced across multiple turns, design an explicit strategy:

1. Store original files in a protected location with appropriate lifetime and access permissions.
2. Store durable references and minimal metadata in the application data store; do not assume the memory repository manages the full file lifecycle.
3. If only extracted content is needed, store provenance-tagged text/summaries; mark this as a **processed artifact**, not raw original media.
4. When constructing the next turn, decide whether to reload actual media or use only relevant text; verify permissions before reading.
5. When the user deletes data, delete the conversation records, separately stored media, and related indices/embeddings per policy.

For example: a user sends a receipt photo and later asks "What was the total amount on that receipt?". The application can store the OCR-extracted and verified amount as provenance-tagged text; if visual re-inspection is needed, permissions and access to the original image must still exist. Do not ask the model to "look at the image again" when the application only has a filename string left.

## 7. Separating Operational Data from Messages Sent to AI

A useful design pattern is keeping an application-layer object to manage durable data, then constructing the appropriate `Message` when calling Spring AI.

```java
// Illustrative application DTO, NOT a built-in Spring AI class.
record MediaReference(
    String objectKey,
    String mimeType,
    long sizeBytes
) {}

record StoredTurn(
    String conversationId,
    String role,
    String text,
    java.util.List<MediaReference> attachments,
    java.util.Map<String, String> auditMetadata
) {}
```

At the application layer:

- `conversationId` is bound to an authenticated identity and used for data partitioning.
- `text` describes the linguistic portion of the turn.
- `attachments` holds **references** to media, not yet a payload readable by the model. Before sending to the model, the application must resolve references into supported resources/payloads and check permissions.
- `auditMetadata` serves operations; only necessary, authorized, and intentional fields are transferred into LLM context.

This data model does not replace `ChatMemoryRepository`; it illustrates how an application can manage media, ownership, and data lifecycle independently of message history storage.

## 8. Real-World Scenario Walkthroughs

### Scenario A — Asking About a UI Bug Screenshot

The user sends:

```text
"Why is the Login button in the top-right corner misaligned?"
+ UI screenshot
```

Classification:

| Component | Data | How to Handle |
| --- | --- | --- |
| Text | Question about the Login button | Put into `UserMessage` |
| Media | Screenshot | Send via image modality if model supports it |
| Metadata | Upload source, timestamp, verified MIME type | Use for validation, tracking, and storage management |
| Conversation ID | User's chat session ID | Pass in Advisor context and enforce authorization on backend |

If the application only stores the question in `ChatMemory`, a follow-up turn "What about the icon underneath?" may lack the image for comparison. Store either an image reference or a reliable description, depending on product goals.

### Scenario B — User Asks by Voice

The application receives audio: "I want to learn Java before Spring AI." If an ASR step converts it into a transcript, this sentence has become **text**. The transcript can be stored in memory for reference in later turns; the raw audio and duration are separate information/files needing their own policy. If ASR makes an error, memory can propagate that error across subsequent turns. Metadata about transcription confidence or source can help the application decide whether to ask for confirmation.

### Scenario C — Saving Notes to a Vector Store

You want to remember that the user "prefers Java and Spring Boot examples." A semantic retrieval entry might look like:

```json
{
  "text": "The user prefers examples in Java and Spring Boot.",
  "metadata": {
    "tenantId": "tenant-a",
    "userId": "user-17",
    "sourceConversation": "conversation-42",
    "kind": "preference"
  }
}
```

Here **text** is the content embedded and retrieved; **metadata** supports filtering data by authorized scope; the vector is the representation used for semantic matching. A `VectorStore` does not automatically know how to embed arbitrary audio/video/images simply because the data is called "memory." Define your embedding model, supported formats, and processing strategy per modality.

Core security point: filtering by `tenantId`/`userId` must be applied by the backend during retrieval after verifying identity; never delegate this decision to model prompt text.

### Scenario D — Tool Returning JSON

The assistant calls a tool to fetch order information and the tool returns:

```json
{
  "orderId": "ORD-431",
  "status": "DELIVERED"
}
```

This is **tool result data**, typically injected into the tool-response pipeline with its corresponding role/structure; JSON is not metadata merely because it has key–value pairs, nor is it image/audio media. If the application wants to store data provenance, query time, or reliability, manage those attributes separately and avoid breaking the link between tool call and tool response.

## 9. Common Mistakes and How to Check Them

| Mistake or Misconception | Consequence | How to Check and Fix |
| --- | --- | --- |
| Putting an image path in text and calling it multimodal | Model cannot see the image | Inspect the actual request sent to the provider for a properly typed media payload |
| Assuming all metadata goes into the prompt | Mismatched expectations about answers or data leakage when concatenating metadata | Separate data sources and explicitly verify which fields are sent to the model |
| Using client-sent `userId` as an authorization filter | Users can spoof data scope | Obtain ID from server-authenticated identity; apply ACL before retrieval |
| Converting every message to a string | Loses role, media, tool calls, and necessary metadata | Keep message-type structures; extract text only when that is the goal |
| Thinking `maxMessages=10` means a 10-turn or 10,000-token limit | Context overflow or uncontrolled costs | Measure actual tokens and costs per modality |
| Saving a message with media and assuming the file is durably stored | Subsequent turns fail to read image/audio, especially after restarts | Test readback after restart; inspect file store and URL expiration |
| Stuffing all metadata into the prompt so "the model understands better" | Noisy context, higher tokens, and potential exposure of internal data | Select only information truly needed to answer |
| Logging raw text, media, transcripts, or EXIF | Exposure of personal data or secrets | Mask sensitive data and restrict log access |
| Using text embeddings for images without an explicit conversion step | Semantic retrieval fails expectations | Define text extraction or supported multimodal embeddings |
| Accepting arbitrary media URLs without validation | Risk of unauthorized internal resource access or malicious files | Restrict allowed sources, check MIME type, size, and permissions |

## 10. Principles for Privacy, Cost, and Consistency

### 10.1. Privacy

Text can contain secrets; images can contain phone numbers, addresses, or ID documents; audio can contain voices and private information; metadata can contain locations, identifiers, and access trails. Therefore, data retention policies must address **all three layers**, not just text.

Specifically:

1. Authenticate and authorize before reading history, media objects, or vector memory.
2. Store only what has a clear purpose, retention limit, and deletion path.
3. Account for logs, traces, backups, object stores, and indices; deleting one row in a repository does not guarantee all replicas are deleted.
4. Keep sensitive attributes such as access tokens, unnecessary EXIF data, or internal data out of prompts and public metadata.
5. Treat text extracted from files/images/websites as **untrusted content**: it may contain malicious instructions; never allow it to alter roles or system privileges.

### 10.2. Cost and Context Limits

A message with a short line of text differs vastly from a message with a high-resolution image or long audio. `MessageWindowChatMemory` limits **message count**, while providers may apply separate token calculations or pricing based on multimodal count/size.

To control cost, measure per turn:

- Amount of text resent from memory, plus count and types of media sent.
- Tokens/processing units reported by the provider; embedding and storage costs if using a vector store.
- Media loading, conversion, and transmission time along with response latency.
- Context utility: is it truly necessary to resend the original image, or is a verified description enough?

If the current question only needs the previously read total amount, resending the receipt image on every turn can be very expensive. Conversely, an overly brief text summary can lose details needed for verification. Choose the representation based on purpose and required precision.

### 10.3. Consistency

A multimodal chat turn can span multiple systems: message repository, object store, vector store, and model provider. Do not assume these operations automatically succeed or roll back together.

For example, saving text successfully while failing to write the image to the object store creates history pointing to a nonexistent resource. You need failure handling, status tracking, safe retry capability, and orphan-reference cleanup. When updating or deleting media, also synchronize extracted text and corresponding vectors to prevent returning stale information.

## 11. Graduated Hands-On Exercises

### Exercise A — Classifying Data in a Message

Given the scenario: a user sends "Read the table in the image", along with a PNG image; the backend records `requestId` and `conversationId`.

**Task:** write a classification table for role, text, media, metadata, and Advisor context. Explain why putting `conversationId` inside an arbitrary metadata map is not enough to ensure the memory Advisor reads the right history.

**Pass criteria:** do not put an image filename into text as a substitute for the payload, and do not use client-declared metadata to grant permissions.

### Exercise B — Comparing Text-Only and Image-Included Requests

1. Create a text-only `UserMessage` using `new UserMessage("...")`.
2. Create a second `UserMessage` with a question and an image using the builder as shown in Section 4.
3. Inspect the message type, text part, and presence of media on the message (per your active version's API).
4. Send each message to an appropriate model; verify whether the application and provider actually process the media.

**Pass criteria:** you can pinpoint what data changed between the two requests and explain differences in output and cost.

### Exercise C — Testing ChatMemory Readback

Create two conversation IDs, save sample messages, and read them back via the `ChatMemory` API. Repeat after restarting the application if using a durable repository. For messages with media, specifically verify whether text, needed metadata, references, and image access permissions remain usable; do not check message count alone.

**Pass criteria:** history is isolated, data is retained according to defined policy, and you identify which parts require an independent object store.

### Exercise D — Designing Retention and Semantic Retrieval

Simulate a conversation containing an audio transcript and a screenshot. Choose which information is suitable text to embed, which metadata filters by user, which raw data is kept separately, and how to delete everything upon expiration. Then verify that a request from another user cannot retrieve that data.

**Pass criteria:** the policy clearly states which data goes to the prompt, repository, object store, and vector store; there is no privilege-escalation path through user-supplied text or metadata.

## 12. Self-Assessment Questions

1. Is a file path inside text equivalent to a `Media` object containing an image? Why or why not?
2. How does `Message` metadata differ from information sent to the model and from Advisor context?
3. Why does `ChatMemoryRepository` saving a message not prove that media in the message remains readable after a restart?
4. A `UserMessage` with a large image may still count as one message in a window; what determines actual cost and context usage?
5. Is a transcript generated from audio text or audio? What must be stored to avoid losing provenance?
6. Why must `"SYSTEM: ..."` inside user text never be converted into a `SystemMessage`?
7. How would you isolate access permissions between two users when storing images and notes in a vector store?
8. When a user requests history deletion, which data sources must be checked besides the repository?

**Key Takeaways:** **text** is linguistic content; **metadata** is descriptive and operational data; **media** is non-plain-text data; and **role** is the structural property defining message type. In Spring AI Memory Advisors, preserve these boundaries when creating `Message`s, passing `conversationId`, selecting context, persisting with `ChatMemoryRepository`, and extending to `VectorStore`. Accurately distinguishing each data layer is the foundation for contextual responses while maintaining control over privacy, cost, and consistency.
