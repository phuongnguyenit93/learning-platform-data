# Passing Conversation IDs over HTTP, Login Sessions, or WebSockets in Spring AI

## 1. The Problem: One Conversation Can Span Multiple Connections

Suppose a learner uses a Spring AI chatbot to learn about `ChatMemoryRepository`. On the first turn they ask via an HTTP API; a few minutes later the browser reloads; then the application switches to WebSockets for real-time responses. The learner still expects the assistant to understand the question: "So is that storage approach persistent across restarts?"

The model does not automatically know that two requests or two connections belong to the same conversation. The application must determine **a stable conversation ID**, verify that the caller is authorized to use it, and pass that ID into the Memory Advisor on every call to `ChatClient`.

This lesson belongs to the **Conversation Identities** chapter of the **SPRING_AI_MEMORY_ADVISORS** module. The module teaches context management with `ChatMemory`, `ChatMemoryRepository`, and Advisors attached to `ChatClient`, window limits, extending semantic memory with a Vector Store, and controlling privacy, cost, and consistency.

**Task:** pass conversation IDs over **HTTP, login sessions, or WebSockets**, while preserving accurate conversation continuity and authorization boundaries.

After this lesson, you will be able to:

1. Distinguish `conversationId` from `userId`, `HttpSession.getId()`, WebSocket session ID, and `requestId`.
2. Pass the ID via HTTP path/body/header and bind it to `ChatMemory.CONVERSATION_ID`.
3. Know when storing the ID in `HttpSession` is viable and what problems arise across multiple tabs, multiple devices, or logout.
4. Attach the conversation ID to **each STOMP message** over WebSockets rather than using the connection ID as the default key.
5. Check user/tenant access rights on the server before reading or writing `ChatMemory`.
6. Test reconnects, retries, multiple replicas, and concurrent requests in the same conversation.

## 2. Conversation Identity Is a Business Key, Not a Connection Key

Separate identifiers that look similar yet have different lifecycles:

| Identifier | Created For | When Does It Change? | Should It Be Used Directly as the `ChatMemory` Key? |
| --- | --- | --- | --- |
| `userId` | Authenticated user | Usually stable across sessions | No, if one user has multiple conversations |
| `tenantId` | Organization/customer | Per organization | No; mixes conversations of everyone in the same tenant |
| `conversationId`/`threadId` | One specific conversation flow | When creating/switching conversations | Yes, after verifying permissions and mapping properly |
| HTTP session ID | One server-side web session | May change on login, expiration, logout | Only if business logic intentionally limits one conversation per session; usually no |
| WebSocket session ID | One WebSocket connection | Reconnecting usually creates a new connection | No, if you want to continue conversations across reconnects |
| `requestId` | One request or attempt | Per request; retries may reuse the same idempotency key | No; changing the ID each turn breaks conversational continuity |
| Device/tab ID | Device or tab | When switching devices/tabs | Only if business logic explicitly wants per-tab/per-device isolation |

A user can have three independent threads:

```text
user-42
  ├── conversation-A: learning JDBC ChatMemoryRepository
  ├── conversation-B: learning Vector Store
  └── conversation-C: asking about streaming

HTTP request 1 -> conversation-A
HTTP request 2 -> conversation-A
New WebSocket  -> conversation-A
HTTP request 3 -> conversation-B
```

If all three threads use `userId` as the memory key, histories mix. If each request uses a new `requestId` as the key, history does not carry forward. If a WebSocket session ID is used, after a network drop and reconnect, the chatbot will "forget" prior turns.

**Principle:** `conversationId` is the ID of the **conversation resource**, whereas HTTP sessions, WebSocket connections, and requests are **channels for accessing** that resource.

## 3. Shared Layer: Passing `conversationId` to Spring AI `ChatClient`

Regardless of whether the ID arrives via HTTP, session, or WebSocket, the model-calling layer should expose one unified method:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
public class ChatConversationService {

    private final ChatClient chatClient;

    public ChatConversationService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    // Caller must authenticate and verify permissions before calling this method.
    public String reply(String memoryConversationId, String question) {
        if (memoryConversationId == null || memoryConversationId.isBlank()) {
            throw new IllegalArgumentException("Missing conversation ID");
        }
        if (question == null || question.isBlank()) {
            throw new IllegalArgumentException("Missing question");
        }

        return chatClient.prompt()
                .user(question)
                .advisors(spec -> spec.param(
                        ChatMemory.CONVERSATION_ID,
                        memoryConversationId
                ))
                .call()
                .content();
    }
}
```

`ChatMemory.CONVERSATION_ID` is the **Advisor parameter name**. `memoryConversationId` is the **key value** determined by the application. This parameter is not `UserMessage` text and does not perform authorization on its own.

`ChatClient` configuration using Memory Advisor:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.ChatMemoryRepository;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MemoryClientConfiguration {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(20)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory memory) {
        return builder
                .defaultSystem("You are a Spring AI learning assistant. Answer in English.")
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build()
                )
                .build();
    }
}
```

This example follows the `ChatMemory`/`MessageChatMemoryAdvisor` API group common in Spring AI 1.x; align with the exact APIs and dependencies of your project version. It assumes a suitable `ChatMemoryRepository` bean and chat model are configured.

**Important:** `maxMessages(20)` is a message limit, not twenty turns or twenty tokens. Even when keeping the same `conversationId`, older information outside the window may no longer remain in memory.

## 4. Generating Conversation IDs on the Backend Before Sending Over the Network

A sound design never lets the client invent an arbitrary string and treat it as an access credential. Typically, an application provides a conversation creation endpoint:

```http
POST /api/conversations
Authorization: Bearer <token>
Content-Type: application/json

{}
```

The server authenticates the user, generates an unguessable ID (such as a random UUID), stores ownership details, and returns:

```json
{
  "conversationId": "9f38cb03-7e09-4c7d-a2c0-82990d90970e"
}
```

Example business catalog class:

```java
import java.util.UUID;

// Application pseudocode: persistence and authorization must be implemented.
class ConversationCatalog {

    String createFor(String authenticatedUserId) {
        String id = UUID.randomUUID().toString();

        // Persist conversation resource with verified owner, tenant, timestamp...
        saveConversation(id, authenticatedUserId);
        return id;
    }

    void assertCanWrite(String authenticatedUserId, String conversationId) {
        // Look up permissions from the application's DB/ACL; reject if not owned.
        verifyMembership(authenticatedUserId, conversationId);
    }

    void saveConversation(String id, String userId) {
        // No persistence yet: fail closed instead of faking IDs.
        throw new UnsupportedOperationException("Implement conversation persistence");
    }

    void verifyMembership(String userId, String id) {
        // No authorization yet: do not allow default access.
        throw new UnsupportedOperationException("Implement conversation authorization");
    }
}
```

This code **illustrates responsibility boundaries**; it is neither a built-in Spring AI class nor a complete authorization implementation. The unimplemented methods intentionally throw exceptions to **fail closed**; in production, `saveConversation` must persist the real resource and `verifyMembership` must query actual records and safely reject unauthorized requests. Do not replace them with empty method bodies.

Random UUIDs reduce guessing risk, yet **do not replace authorization**. Enforce permission checks on every path that reads, writes, lists, or deletes conversations. Never use emails, access tokens, or secrets as conversation IDs.

## 5. Approach 1: Passing `conversationId` in an HTTP Request

With a REST API, the client typically learns the conversation ID after creating a thread or fetching an authorized conversation list. Each turn sends an HTTP request containing that ID.

### 5.1. Placing the ID in the URL Path

```http
POST /api/conversations/9f38cb03-7e09-4c7d-a2c0-82990d90970e/messages
Authorization: Bearer <token>
Content-Type: application/json

{
  "question": "Remind me of the difference between ChatMemory and Vector Store."
}
```

Spring MVC example:

```java
import java.security.Principal;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

record ChatQuestion(String question) {}
record ChatAnswer(String conversationId, String answer) {}

@RestController
@RequestMapping("/api/conversations")
class ConversationRestController {

    private final ChatConversationService chat;
    private final ConversationCatalog conversations;

    ConversationRestController(ChatConversationService chat,
                               ConversationCatalog conversations) {
        this.chat = chat;
        this.conversations = conversations;
    }

    @PostMapping("/{conversationId}/messages")
    ResponseEntity<ChatAnswer> reply(
            @PathVariable String conversationId,
            @RequestBody ChatQuestion body,
            Principal principal) {

        // Security filter must authenticate principal before this endpoint.
        if (principal == null) {
            return ResponseEntity.status(401).build();
        }

        conversations.assertCanWrite(principal.getName(), conversationId);
        String answer = chat.reply(conversationId, body.question());

        return ResponseEntity.ok(new ChatAnswer(conversationId, answer));
    }
}
```

Points to read carefully:

- `@PathVariable` only **extracts the ID string from the URL path**.
- `Principal`/Spring Security determines the server-trusted identity; never read `userId` from the request body as a substitute.
- `assertCanWrite(...)` must block unauthorized access before `ChatClient` retrieves history.
- `chat.reply(...)` binds that ID to `ChatMemory.CONVERSATION_ID` **on every invocation**.
- A `conversationId` in a URL can appear in access logs, monitoring, or network history. Therefore, the ID must be an opaque ID free of sensitive information, and logging should be restricted.

### 5.2. Placing the ID in the JSON Body

An API may choose:

```http
POST /api/chat/messages
Authorization: Bearer <token>
Content-Type: application/json

{
  "conversationId": "9f38cb03-7e09-4c7d-a2c0-82990d90970e",
  "question": "Explain MessageWindowChatMemory again."
}
```

This is convenient for applications with a single endpoint serving multiple threads. However, the body remains **untrusted input**; the server must still verify ownership. Placing the ID in the body does not automatically elevate security or solve sensitive-logging concerns.

### 5.3. Placing the ID in a Header

```http
POST /api/chat/messages
Authorization: Bearer <token>
X-Conversation-Id: 9f38cb03-7e09-4c7d-a2c0-82990d90970e
Content-Type: application/json

{"question":"What about retries?"}
```

Headers are convenient for separating control metadata from the body. In cross-origin browser apps, custom headers can trigger CORS preflight requests. Some gateways may strip unknown headers if misconfigured; verify the network path and do not mistake `X-Conversation-Id` for a standard header automatically read by Spring AI. Your controller/service must still extract it and pass `.advisors(spec -> spec.param(...))`.

### 5.4. Query Parameters and Cookies

You can pass the ID via a query parameter, though URLs/queries commonly appear in access logs, analytics, and occasionally referrer headers; avoid putting sensitive data there. A cookie can hold a "currently selected thread," yet cookies are sent automatically on many requests and introduce CSRF risks with cookie-based auth. Cookies are also unsuitable when users open multiple concurrent threads across tabs where each tab needs a different ID.

**In short:** path, body, or header are merely **transport encodings**. Authorization remains mandatory and must execute before touching memory.

## 6. HTTP Is Stateless: The Client Must Know the ID on Later Turns

A new HTTP request does not automatically carry application state from the previous request. To keep the same conversation going, options include:

1. Return `conversationId` when creating the conversation; the client holds it in UI state and resends it on each request.
2. On page refresh, the client loads the authorized thread list and selects the appropriate ID.
3. For multi-device sync, the server persists the user/tenant conversation catalog in a database.
4. If the product allows only one conversation per session, `HttpSession` can store the default ID; see the next section.

Do not generate a new UUID on every `/messages` call if the intent is to **continue** a conversation; doing so creates an empty thread every time. Conversely, never use a shared `"default"` ID for all requests.

### Distinguishing Conversation ID from Request ID

```http
POST /api/conversations/9f38cb03-7e09-4c7d-a2c0-82990d90970e/messages
X-Request-Id: req-2026-001
Content-Type: application/json

{"question":"Repeat the previous message."}
```

`conversationId` selects **history**; `requestId` or an idempotency key identifies **one submission** and supports retry handling. If a client times out and resends the same question, keeping `conversationId` alone does not prevent recording the question/response twice.

## 7. Approach 2: Using a Login Session or `HttpSession`

### 7.1. When Is `HttpSession` Useful?

A traditional web application can maintain an `HttpSession` on the server, typically via a session cookie such as `JSESSIONID`. `HttpSession` can store the ID of one active conversation:

```text
Browser --> Session cookie
Server HttpSession:
  ACTIVE_CONVERSATION_ID = "thread-123"
  AUTHENTICATED_USER     = ... (managed by Spring Security)

ChatClient uses "thread-123" as conversationId
```

This fits small chatbots with **one active thread per session**. It does not fit applications needing multiple concurrent threads, multiple tabs, multiple devices, or explicit shareable conversation links.

### 7.2. Example Storing the ID in `HttpSession`

```java
import java.security.Principal;

import jakarta.servlet.http.HttpSession;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

@RestController
class SessionChatController {

    private static final String KEY = "ACTIVE_CONVERSATION_ID";

    private final ChatConversationService chat;
    private final ConversationCatalog conversations;

    SessionChatController(ChatConversationService chat,
                          ConversationCatalog conversations) {
        this.chat = chat;
        this.conversations = conversations;
    }

    @PostMapping("/api/session-chat/messages")
    ResponseEntity<ChatAnswer> reply(
            @RequestBody ChatQuestion body,
            HttpSession session,
            Principal principal) {

        if (principal == null) {
            return ResponseEntity.status(401).build();
        }

        String userId = principal.getName();
        String conversationId = (String) session.getAttribute(KEY);

        if (conversationId == null) {
            conversationId = conversations.createFor(userId);
            session.setAttribute(KEY, conversationId);
        }

        // Never skip this step even when the ID lives in a server-side session.
        conversations.assertCanWrite(userId, conversationId);
        String answer = chat.reply(conversationId, body.question());

        return ResponseEntity.ok(new ChatAnswer(conversationId, answer));
    }
}
```

This illustrative code **simplifies** thread creation in a session, assuming `ConversationCatalog` genuinely persists ownership and blocks invalid access. If two initial requests arrive concurrently before the session has an ID, both might create two different threads; production code must coordinate thread creation and synchronization if a single unique ID is required.

### 7.3. Login, Session Expiration, and Logout

`HttpSession` is not synonymous with a conversation:

- **Session expiration:** the `ACTIVE_CONVERSATION_ID` attribute is lost, though transcripts saved in a persistent repository may still exist.
- **Re-login:** the session ID may rotate to prevent session fixation; the business conversation ID can remain usable if the user is authorized.
- **Logout:** clear/reset user-bound session attributes per the authentication lifecycle. Do not automatically wipe all history solely because the user logged out, unless retention policy dictates it.
- **Switching accounts in the same browser:** if an old thread ID remains in the session, the new account must never gain access to that thread. Always check authorization on every read/write.

Only treat `HttpSession.getId()` itself as a conversation ID if your problem **strictly requires one conversation bound to the lifetime of one web session** and you understand all consequences; doing so normally prevents users from continuing the same thread across logins.

### 7.4. Multiple Tabs Can Overwrite the "Current Thread"

Two tabs sharing one session cookie:

```text
Tab A: selects conversation-A -> session.ACTIVE_CONVERSATION_ID = A
Tab B: selects conversation-B -> session.ACTIVE_CONVERSATION_ID = B
Tab A: sends new question    -> server sees B
```

This is a dangerous conversation-mixing bug, not a `ChatMemory` bug. When the UI supports multiple tabs and multiple threads, pass `conversationId` explicitly **with each request**, leaving `HttpSession` primarily for authentication/session state.

### 7.5. Distributing `HttpSession` Across Multiple Replicas

If an application runs multiple instances using per-JVM in-memory sessions, requests routed to another replica lose session attributes. You may need Spring Session backed by shared storage or a stateless authentication design depending on your architecture. Even when `HttpSession` is shared, `ChatMemoryRepository` must also be appropriately shared/persistent for conversations to continue across instances.

**Two independent states:** where **login sessions** are stored and where **chat history** is stored are not the same thing.

## 8. Approach 3: Passing `conversationId` over WebSockets

WebSockets maintain a long-lived connection to send and receive multiple messages without opening a new HTTP request per turn. This is particularly useful for real-time chat interfaces.

However, **a WebSocket connection is not a conversation**. One WebSocket can carry multiple conversations, and one conversation can span multiple WebSocket connections.

```text
WebSocket connection WS-1
  -> SEND conversation-A, "Hello"
  -> SEND conversation-B, "Explain Vector Store"

Network drops -> WS-1 closes

WebSocket connection WS-2
  -> SEND conversation-A, "Back to the earlier question"
```

If memory uses connection ID `WS-1`, the final turn loses history. Use the **business conversation ID** attached to each message, or an explicit server-side connection-to-thread mapping when business rules allow only one thread per connection.

### WebSocket Handshake vs. STOMP Messages

- **HTTP/WebSocket handshake:** establishes the connection, authenticates session/token, and checks origin and connection policies.
- **STOMP SEND frame or WebSocket message:** carries the current question and the target `conversationId`.
- **WebSocket session ID:** identifies the active connection and typically changes upon reconnect.
- **Principal:** the server-authenticated identity used to check permissions for each `conversationId`.

Never rely on a client-supplied `userId` field in the message payload for authentication.

## 9. WebSocket Example with Spring STOMP and Memory Advisor

This example uses **Spring WebSocket + STOMP**. It is one WebSocket implementation option, not a mandatory WebSocket API for every Spring AI application.

### 9.1. Simple Broker Configuration for the Lab

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.messaging.simp.config.MessageBrokerRegistry;
import org.springframework.web.socket.config.annotation.EnableWebSocketMessageBroker;
import org.springframework.web.socket.config.annotation.StompEndpointRegistry;
import org.springframework.web.socket.config.annotation.WebSocketMessageBrokerConfigurer;

@Configuration
@EnableWebSocketMessageBroker
class ChatWebSocketConfiguration implements WebSocketMessageBrokerConfigurer {

    @Override
    public void configureMessageBroker(MessageBrokerRegistry registry) {
        registry.enableSimpleBroker("/queue");
        registry.setApplicationDestinationPrefixes("/app");
        registry.setUserDestinationPrefix("/user");
    }

    @Override
    public void registerStompEndpoints(StompEndpointRegistry registry) {
        registry.addEndpoint("/ws-chat")
                .setAllowedOriginPatterns("https://app.example.com");
    }
}
```

`https://app.example.com` is an **illustrative domain**. Replace it with your actual allowed origins. Never set `*` for all origins in production merely to "fix connection errors."

The simple broker in this example suits a lab or single-instance app. When running multiple replicas, evaluate a full broker relay, user destination routing, and cross-instance message delivery; an in-process simple broker does not automatically scale across nodes.

### 9.2. Payload with `conversationId` and `requestId`

```java
record ChatStompRequest(
        String conversationId,
        String requestId,
        String question
) {}

record ChatStompReply(
        String conversationId,
        String requestId,
        String answer
) {}
```

`conversationId` links memory; `requestId` lets the client correlate replies and handle resends on flaky connections. Both IDs serve distinct purposes.

### 9.3. Handler Checking Permissions Per Message

```java
import java.security.Principal;

import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.messaging.simp.annotation.SendToUser;
import org.springframework.stereotype.Controller;

@Controller
class ChatStompController {

    private final ChatConversationService chat;
    private final ConversationCatalog conversations;

    ChatStompController(ChatConversationService chat,
                        ConversationCatalog conversations) {
        this.chat = chat;
        this.conversations = conversations;
    }

    @MessageMapping("/chat.send")
    @SendToUser(value = "/queue/chat.replies", broadcast = false)
    ChatStompReply send(ChatStompRequest request, Principal principal) {
        if (principal == null) {
            throw new SecurityException("Unauthenticated connection");
        }
        if (request.conversationId() == null
                || request.conversationId().isBlank()) {
            throw new IllegalArgumentException("Missing conversation ID");
        }

        conversations.assertCanWrite(
                principal.getName(), request.conversationId());

        String answer = chat.reply(
                request.conversationId(), request.question());

        return new ChatStompReply(
                request.conversationId(), request.requestId(), answer);
    }
}
```

A STOMP client sends to `/app/chat.send` and receives replies on the user destination `/user/queue/chat.replies`.

`@SendToUser(broadcast = false)` restricts the handler's reply to **the sending session** rather than broadcasting to all active sessions of the same user per Spring messaging defaults. That is the right choice when separate tabs may be chatting in different threads. Additionally, the reply payload includes `conversationId` and `requestId` so the UI matches the answer to the right question.

The example handler invokes `chat.reply(...)` synchronously. Under high WebSocket traffic or slow models, avoid blocking inbound messaging threads indefinitely; design appropriate executors, timeouts, backpressure/cancellation, and asynchronous reply handling.

### 9.4. Assumptions to Verify Before Using This Example

- `Principal` must be established via **authentication during handshake or STOMP CONNECT** using a server-trusted mechanism.
- Spring Security configuration for WebSocket/STOMP must restrict who can `SEND` to `/app/chat.send` and who can `SUBSCRIBE` to relevant destinations.
- Enforce origin/CORS checks and cross-site WebSocket hijacking protections appropriate for cookie-based authentication; origin checks never replace authentication.
- If authenticating with a bearer token in STOMP `CONNECT`, you may need a `ChannelInterceptor` and message security rules; do not assume the HTTP handshake handled it automatically.
- Never accept a fake `Principal` from the payload; Spring must construct it via authentication.
- Design dedicated error handling over STOMP destinations without exposing stack traces or sensitive data to clients.

## 10. Reconnects, Device Switching, and Conversation Recovery

WebSockets frequently disconnect due to Wi-Fi drops, cellular transitions, sleeping tabs, deployments, or proxy timeouts. Upon reconnect:

1. The client establishes a **new connection** and re-authenticates per policy.
2. The client still knows the current `conversationId` from UI state or reloads the authorized thread list.
3. Before sending a new question, the server verifies permission for that `conversationId`.
4. When calling `ChatClient`, the server passes the same ID again via `ChatMemory.CONVERSATION_ID`.
5. A persistent repository shared across instances provides whatever history remains under the memory policy.

```mermaid
sequenceDiagram
    autonumber
    participant UI as Browser
    participant W as WebSocket Endpoint
    participant A as Chat Service
    participant M as ChatMemory
    UI->>W: Connect WS-1 (authenticated)
    UI->>W: SEND conversationId=A, requestId=1
    W->>A: verify ownership; reply(A, question)
    A->>M: get(A), add(A, ...)
    W-->>UI: response A, requestId=1
    Note over UI,W: WS-1 closes on network drop
    UI->>W: Connect WS-2 and re-authenticate
    UI->>W: SEND conversationId=A, requestId=2
    W->>A: verify ownership; reply(A, nextQuestion)
    A->>M: get(A) from persisted repository
    W-->>UI: response A, requestId=2
```

Do not assume reconnects automatically preserve state: if a single instance's in-memory repository restarted, history will be gone even if `conversationId` stays the same.

### Resending Messages After a Network Drop

If a client sends `requestId=1` and loses connectivity before receiving the reply, it is uncertain whether the server already called the model or saved memory. Resending `requestId=1` can produce **two duplicate turns** unless server-side idempotency exists. Therefore:

- Persist request status keyed by `(user, conversationId, requestId)` when required by business rules.
- Distinguish `RECEIVED`, `PROCESSING`, `COMPLETED`, and `FAILED` in your application model.
- If already completed, return the stored displayable response instead of calling the model a second time.
- Do not assume keeping the same `conversationId` prevents duplicates.

This is a protocol/application-layer concern and is not solved automatically by `ChatMemoryRepository`.

## 11. HTTP, `HttpSession`, and WebSockets: Comparison Table

| Mechanism | Where `conversationId` Travels | Advantages | Points of Attention |
| --- | --- | --- | --- |
| HTTP path | `/conversations/{id}/messages` | Clean REST resource design; easy to debug | ID may appear in URL logs; every request must check permissions |
| HTTP JSON body | `{"conversationId":"..."}` | Flexible with a single chat endpoint | Untrusted body; needs validation/authorization |
| HTTP header | `X-Conversation-Id` | Separates metadata from question text | CORS preflight, proxy/header forwarding |
| `HttpSession` | Server-side attribute | Convenient for one thread per session | Multi-tab conflicts, session expiry, distributed session store |
| Session cookie holding thread ID | Browser cookie | Sent automatically with requests | CSRF, shared across tabs, requires cookie policy |
| WebSocket/STOMP payload | `conversationId` in each `SEND` | Real-time, multiple threads over one connection | Handshake auth, reconnects, destination security |
| WebSocket connection attribute | Server-side session → thread mapping | Avoids repeating ID for single-thread connections | Does not survive reconnect unless restored; awkward for multiple threads |

**Common practical recommendation:** manage each conversation as an **independent resource**, return its ID on creation, and send that ID in every HTTP request or WebSocket message. Use the login session to authenticate identity rather than letting the session ID dictate all threads.

## 12. Unified Architecture Pattern for All Three Transports

```mermaid
flowchart TD
    H[HTTP request path/body/header] --> I[Identity Resolver]
    S[HttpSession: selected thread] --> I
    W[WebSocket/STOMP message] --> I
    I --> P[Authentication and Conversation Authorization]
    P --> K[Map to memoryConversationId]
    K --> C[ChatConversationService]
    C --> CC[ChatClient with CONVERSATION_ID]
    CC --> A[MessageChatMemoryAdvisor]
    A --> M[ChatMemory]
    M --> R[(ChatMemoryRepository)]
    A --> L[ChatModel]
```

The architectural core sits in **`Identity Resolver` and `Authorization`**:

- The resolver extracts the ID from the transport-appropriate source.
- Authorization verifies that the user/tenant has read or write permissions.
- The memory key mapper produces a unique internal key, isolating scopes if needed.
- `ChatConversationService` does not need to know whether the question came over HTTP or WebSocket.
- The same conversation resolves to **the same memory key**, regardless of connection type.

### Multi-Tenant Namespacing

In a multi-tenant system, two organizations might both use an external thread code like `"support-100"`. Never use that raw string as a shared repository key if collisions are possible. Construct the internal key from the tenant/thread pair using structurally safe encoding or a backend-issued global ID.

Pseudocode example:

```java
String authorizedMemoryId(
        String authenticatedTenantId,
        String publicConversationId) {

    conversationAccess.assertBelongsToTenant(
            authenticatedTenantId, publicConversationId);

    return memoryKeyMapper.toInternalKey(
            authenticatedTenantId, publicConversationId);
}
```

`conversationAccess` and `memoryKeyMapper` are **application-implemented components**, not built-in Spring AI APIs. Namespacing does not replace checking conversation ownership within the same tenant.

## 13. Security: `conversationId` Is Not a Password

Conversation IDs frequently travel through clients; attackers can tamper with requests and probe someone else's ID. This is an Insecure Direct Object Reference / Broken Object Level Authorization (IDOR/BOLA) risk.

Minimum controls:

1. **Server-side authentication:** establish identity through a valid mechanism before processing messages.
2. **Per-operation authorization:** verify the conversation ID belongs to the authorized user/tenant across read, write, delete, and export.
3. **Unguessable, PII-free IDs:** UUIDs/opaque IDs beat emails or phone numbers, yet never replace permission checks.
4. **Distrust payload `userId`:** never treat a client-supplied `userId` as proof of ownership.
5. **Do not treat cookies/sessions alone as conversation rights:** verify current principal and conversation permissions when reading session attributes.
6. **Secure WebSockets:** authenticate handshake/`CONNECT`, enforce `SEND`/`SUBSCRIBE` rules, origin checks, appropriate CSRF protections, and destination security.
7. **Log controls:** mask/hash IDs when needed; do not write full prompts/responses containing sensitive data to production logs.
8. **Size and rate limits:** guard against abuse, request floods, and runaway token costs.
9. **Retention policies:** HTTP, session, or WebSocket transport does not alter obligations to protect stored transcripts.

### Do Not Put `conversationId` Inside `UserMessage`

```java
// NOT how memory is configured:
chatClient.prompt()
        .user("conversationId=" + conversationId + "; " + question)
        .call();
```

That is merely **text sent to the model**. Memory Advisor does not read the ID from prompt text, and exposing internal metadata in prompts is usually unnecessary.

The right way:

```java
chatClient.prompt()
        .user(question)
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID,
                authorizedMemoryId
        ))
        .call();
```

## 14. Memory Across Multiple Replicas and Other Stores

Keeping the same ID is insufficient if instances do not share state:

```text
Request 1 -> Instance A -> A's InMemoryChatMemoryRepository
Request 2 -> Instance B -> B's InMemoryChatMemoryRepository
```

B lacks history saved by A. For horizontally scaled services, choose a shared repository with appropriate durability (e.g., a persistent `ChatMemoryRepository` implementation), test reads/writes across instances, and define concurrency ordering.

| Store | Used For | Automatically Synchronized by Sharing `conversationId`? |
| --- | --- | --- |
| `HttpSession` store | Web session state, occasionally active thread | Not necessarily |
| `ChatMemoryRepository` | Messages currently kept by memory per conversation ID | Only if using the same store, matching key, and successful writes |
| Transcript archive | Full conversation record under separate policy | No; requires its own write path |
| Vector Store | Semantically retrieved snippets | No; requires embedding/retrieval pipeline and permission filters |
| Request/idempotency store | Processing state per request | No; requires its own mechanism |

`MessageWindowChatMemory` can evict older messages even with a persistent repository; a valid `conversationId` cannot recover evicted content without a separate archive or long-term memory store.

## 15. Two Requests with the Same `conversationId`: Consistency and Ordering

Over HTTP or WebSockets, two questions can arrive concurrently:

```text
A: get(thread-42) -> history H
B: get(thread-42) -> history H
A: call model     -> answer A
B: call model     -> answer B
B: save H + B
A: save H + A
```

Both may answer against the same stale history; save order or final state can be corrupted. `ChatMemory.CONVERSATION_ID` identifies **the same conversation**, yet does not create locks, versions, or transactions spanning model calls.

When business rules require strict ordering:

- Serialize turns per `conversationId` using an appropriate queue, actor, or lock.
- Use versions or sequence numbers to detect history changes before committing writes.
- Use a dedicated request ID to recognize retries and deduplicate.
- Prevent a tab from sending a new turn until the prior turn finishes, if UX allows that simpler rule.
- For WebSocket streaming, clearly define when a turn finishes or cancels before accepting the next turn.
- Test the case where the client receives a response while repository persistence fails—never assume "displayed" equals "persisted."

## 16. HTTP Streaming, SSE, and WebSockets Are Not Identical

In token-streaming chat interfaces, three approaches are common:

| Approach | Sending Question | Receiving Answer | Where Should `conversationId` Go? |
| --- | --- | --- | --- |
| Synchronous HTTP | HTTP request | Single HTTP response | In each request |
| HTTP streaming/SSE | HTTP request | Stream in HTTP response | In the stream-opening request; keep the ID stable for the next turn |
| WebSocket/STOMP | STOMP `SEND` on connection | STOMP message/user destination | In each `SEND` message or a verified server-side mapping |

SSE streams response data over HTTP; it **does not turn the HTTP session ID into a conversation ID**. WebSockets keep a bidirectional connection open; they **do not automatically keep one conversation alive across reconnects**.

When a client cancels SSE or WebSocket mid-stream, check how your Spring AI version's Advisor persists partial or complete responses. Never assume every streamed token automatically produces a complete `AssistantMessage` in `ChatMemory`.

## 17. Testing All Three ID Transport Mechanisms

Build a test matrix using the same ID across different transports.

### 17.1. HTTP — Two Turns with the Same ID

1. Create `conversation-A` for user A.
2. Send the first question via `POST /api/conversations/A/messages`.
3. Send the second question to the same path.
4. Inspect `ChatMemory.get(A)` to confirm messages appear in order within the window.
5. Send `conversation-B` belonging to another user: the backend must reject it before accessing memory.

### 17.2. `HttpSession` — Logout and Multiple Tabs

1. Create a session and default thread; send two consecutive turns.
2. Verify the same conversation ID is reused within the session.
3. Log out, log in as another user, and ensure the old thread cannot be accessed.
4. Open two tabs sharing the session and attempt to select two different threads; verify how a single `ACTIVE_CONVERSATION_ID` causes a race.
5. Restart or scale the app and verify the session store is distinct from `ChatMemoryRepository`.

### 17.3. WebSockets — Reconnect and Multiple Threads

1. Connect WebSocket, authenticate user A, and send `conversation-A` with `requestId=1`.
2. Receive a reply carrying matching `conversationId`/`requestId`.
3. Close the connection, reconnect, and send `conversation-A` with `requestId=2`.
4. Verify history remains A even though the WebSocket session ID changed.
5. Send `conversation-B` over the same connection once authorized; confirm A and B do not mix.
6. Supply another user's ID; confirm the server rejects it.
7. Resend the same `requestId` after simulated disconnect; verify deduplication if implemented.

### 17.4. Testing Model and Memory Boundaries

Do not rely solely on natural-language answer quality. Use a test model or safe instrumentation to assert:

- `ChatMemory.CONVERSATION_ID` receives the exact memory key.
- The Prompt contains history from the right conversation.
- No Messages from other tenants appear.
- The current question is not inserted twice.
- Subsequent turns see prior turn results once writes succeed.
- When the window evicts messages, old facts are not assumed to remain forever.

## 18. Common Mistakes

| Symptom | Possible Cause | Remediation |
| --- | --- | --- |
| Every HTTP turn "has amnesia" | Backend creates a new UUID on every request | Create the ID once per thread and resend it each turn |
| One user's two tabs mix contexts | Using one shared `ACTIVE_CONVERSATION_ID` in session | Pass the ID explicitly per tab/request |
| WebSocket reconnect loses history | Using WebSocket session ID as memory key | Use a stable conversation ID and a shared store |
| Each replica remembers differently | Local in-memory repository | Shared/persistent memory repository |
| Users see others' history | Missing ownership check or shared key | Server-side authorization and tenant namespacing |
| WebSocket reply lands in the wrong tab | Broadcasting to all sessions of the user | Target the sending session, e.g., `broadcast=false` |
| HTTP body has ID, yet Advisor uses wrong memory | Failing to forward ID to `ChatMemory.CONVERSATION_ID` | Extract ID, authorize, then pass via `.advisors(...)` |
| Retries duplicate history | Missing idempotency key | Track `requestId` state and deduplicate |
| Old thread still accessible after logout | Session attribute not cleared or missing ownership check | Manage session lifecycle and authorize every request |
| WebSocket `CONNECT` succeeds but isn't secure | Missing `SEND`/`SUBSCRIBE` security or origin validation | Configure handshake, channel, and destination security |
| Very old turns vanish despite right ID | Window/TTL policy or write failure | Check repository, retention, and prompt |
| IDs or transcripts leak in logs | Unfiltered logging of full URLs/bodies/prompts | Mask/minimize logging and restrict log access |

## 19. Integrated Hands-On Exercises

**Exercise 1 — One Thread Across Two Transports:** create a conversation via HTTP, send two turns via REST, then send a third turn via WebSocket using the same ID. Inspect the repository to confirm all three turns share one memory key and maintain proper roles and order.

**Exercise 2 — Separating Two Threads for One User:** create two IDs for user A, send questions on both, and verify one `ChatClient` handles them independently because the ID is supplied per request.

**Exercise 3 — Session Fixation and User Switching:** create a thread for user A in a session, log out, log in as user B, and attempt to reuse ID A. The backend must reject it; verify that rotating session IDs is not confused with conversation ownership.

**Exercise 4 — Disconnect and Retry:** send a STOMP message, disconnect the WebSocket before receiving the reply, reconnect, and resend with the same `requestId`. Design a completion check preventing duplicate model calls and memory writes.

**Exercise 5 — Multi-Instance:** run two app instances backed by a shared repository; send HTTP to instance 1 and STOMP to instance 2. Test behavior when one instance restarts and when two turns arrive concurrently for the same conversation ID.

### Self-Assessment Questions

1. Why is `HttpSession.getId()` a poor choice for identifying all long-lived conversations?
2. When a user has three threads, can a single `userId` be used for `ChatMemory.CONVERSATION_ID`?
3. REST paths, headers, and JSON bodies transport IDs differently, yet share what security requirement?
4. Why does an unguessable UUID still require authorization?
5. When two tabs share a session, what bug can a single `ACTIVE_CONVERSATION_ID` attribute cause?
6. During a WebSocket reconnect, which ID should stay the same and which ID is expected to change?
7. What problem does `@SendToUser(broadcast = false)` solve when a user has multiple open sessions?
8. Why is WebSocket handshake authentication alone insufficient if `SEND`/`SUBSCRIBE` frames go unchecked?
9. When an HTTP request returns a response but the client times out, does `conversationId` prevent duplicate retries?
10. What is required for multiple replicas to see the same history even when sharing `conversationId`?
11. Can a completed UI stream response be treated as proof that every message was durably saved?
12. If a user requests deletion of stored data, is clearing an `HttpSession` attribute enough?

## 20. Key Principles to Remember

**A conversation ID is a stable business identifier across turns; HTTP sessions and WebSocket connections are merely transport channels.** One user can have many threads, and one thread can span many HTTP requests, logins, or WebSocket connections. Therefore, never default to using `userId`, `sessionId`, or `requestId` as `conversationId`.

In Spring AI, the pattern connecting turns is **determine the right ID → verify permissions on the server → pass the ID via `ChatMemory.CONVERSATION_ID` → let Memory Advisor read/write `ChatMemory`**. Keeping the same ID locates the right history store, yet does not automatically persist data across restarts without a durable repository, extend the memory window, or guard against unauthorized access.

For production applications, explicitly design **thread ownership, tenant boundaries, session lifecycles, reconnects, idempotency, concurrent request ordering, and history storage**. When those layers align, a chatbot can continue one conversation seamlessly across HTTP, login sessions, and WebSockets without losing or mixing context.
