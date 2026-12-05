# Registering MessageChatMemoryAdvisor for a Minimal Application

## Lesson Objectives

When building a study assistant with Spring AI, a common requirement is for the user to provide information in the first turn and then ask follow-up questions without repeating themselves. Language models do not inherently retain history across independent calls; the application needs to store messages, retrieve them per conversation, and include the relevant history in the next prompt.

This hands-on lesson builds **a Spring Boot application with a REST API** using `ChatClient`, `ChatMemory`, `ChatMemoryRepository`, and **`MessageChatMemoryAdvisor`**. Upon completion, you will be able to:

- Register a `ChatMemory` using an in-RAM repository and a window of up to 20 messages.
- Create a `ChatClient` bean with a default `MessageChatMemoryAdvisor`.
- Send multiple questions under the same `conversationId` and observe the model using history.
- Verify isolation between two conversations using two different IDs.
- Distinguish a demo from a production system's requirements for durable persistence, authorization, and cost control.

**Version scope:** The examples use **Spring Boot 3.5.15, Spring AI 1.1.8, and Java 21**, with the `MessageChatMemoryAdvisor` API from the Spring AI 1.x branch. Starting in **Spring AI 2.1.0**, `ChatMemory`, its corresponding repositories, and `MessageChatMemoryAdvisor` are marked *deprecated* and scheduled for removal in 3.0.0 in favor of **Session Memory**. This lesson still demonstrates the exact API named in the topic; projects on newer Spring AI branches should refer to the migration guidance in the final section.

## 1. Understanding the Chat Memory Advisor Flow

~~~mermaid
flowchart LR
    U["User: message + conversationId"] --> R["REST Controller"]
    R --> C["ChatClient"]
    C --> A["MessageChatMemoryAdvisor"]
    A <-->|"read / write history by ID"| M["ChatMemory"]
    M <--> D["ChatMemoryRepository"]
    A <-->|"prompt with history / reply"| L["ChatModel"]
    C --> R
    R --> U
~~~

- **ChatClient** sends requests to the model through the Spring AI API.
- **MessageChatMemoryAdvisor** retrieves conversation history from memory, attaches that history to the model request, and updates memory after the call.
- **ChatMemory** governs how messages are managed; this example uses a bounded **message window**.
- **ChatMemoryRepository** is the storage layer, using RAM in this lesson.
- **Conversation ID** determines which group of messages is retrieved; different IDs point to different conversations.

**Important:** Registering the Advisor is not enough by itself to separate conversations. In Spring AI 1.x, **every call must pass `ChatMemory.CONVERSATION_ID`**; there is no default value. Omitting this parameter can throw an `IllegalArgumentException` at runtime.

## 2. Preparing a Minimal Spring Boot Application

Project structure:

~~~text
memory-demo/
├── pom.xml
└── src/main/
    ├── java/com/example/memorydemo/
    │   ├── MemoryDemoApplication.java
    │   ├── MemoryChatConfig.java
    │   └── MemoryChatController.java
    └── resources/application.yml
~~~

Create a Maven project using Java 21, then use this `pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.5.15</version>
        <relativePath/>
    </parent>

    <groupId>com.example</groupId>
    <artifactId>memory-demo</artifactId>
    <version>0.0.1-SNAPSHOT</version>

    <properties>
        <java.version>21</java.version>
        <spring-ai.version>1.1.8</spring-ai.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.springframework.ai</groupId>
                <artifactId>spring-ai-bom</artifactId>
                <version>${spring-ai.version}</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-web</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-starter-model-openai</artifactId>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
~~~

| Component | Purpose |
|---|---|
| `spring-boot-starter-web` | Accepts HTTP/JSON requests via a REST Controller. |
| `spring-ai-starter-model-openai` | Auto-configures `ChatModel` and `ChatClient.Builder`, providing the model and advisor APIs used in the example. |
| `spring-ai-bom` | Manages consistent versions across Spring AI libraries. |

This example uses an in-RAM repository, so JDBC, Redis, or Vector Store starters are **not needed yet**. If you change the model provider, replace the starter and connection properties accordingly.

## 3. Configuring Model Connectivity

Create `src/main/resources/application.yml`:

~~~yaml
server:
  port: 8080

spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: gpt-4o-mini
~~~

In Spring AI 1.1.x, `spring.ai.openai.chat.options.model` selects the model. You can choose another chat model available to your account. Supply the API key via an environment variable, and **never commit real keys to Git**:

~~~powershell
$env:OPENAI_API_KEY = "your-api-key"
mvn spring-boot:run
~~~

Or in Bash:

~~~bash
export OPENAI_API_KEY="your-api-key"
mvn spring-boot:run
~~~

The `"your-api-key"` string is only a placeholder. If you already have an application with `ChatModel` and `ChatClient.Builder`, you can keep your existing configuration and start directly from the bean registration step below.

## 4. Registering MessageChatMemoryAdvisor

### 4.1. Startup Class

`src/main/java/com/example/memorydemo/MemoryDemoApplication.java`:

~~~java
package com.example.memorydemo;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class MemoryDemoApplication {

    public static void main(String[] args) {
        SpringApplication.run(MemoryDemoApplication.class, args);
    }
}
~~~

### 4.2. Memory Configuration Beans

`src/main/java/com/example/memorydemo/MemoryChatConfig.java`:

~~~java
package com.example.memorydemo;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MemoryChatConfig {

    @Bean
    ChatMemoryRepository chatMemoryRepository() {
        return new InMemoryChatMemoryRepository();
    }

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
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build()
                )
                .build();
    }
}
~~~

Explanation of each decision:

1. `chatMemoryRepository()` creates temporary storage in the Java process's memory. Spring AI has auto-configuration for memory/repositories in suitable environments; this lesson declares them explicitly to make the dependency relationships clear.
2. `chatMemory(...)` creates a `MessageWindowChatMemory` backed by the repository. `maxMessages(20)` counts **messages**, not 20 Q&A turns or 20 tokens. When evicting older messages, the window mechanism has a policy for preserving system messages.
3. `chatClient(...)` receives the `ChatClient.Builder` provided by Spring AI auto-configuration and attaches the Advisor via `defaultAdvisors(...)`. Every call using this ChatClient bean passes through the same Advisor.
4. `MessageChatMemoryAdvisor.builder(memory).build()` binds the Advisor to the created `ChatMemory`. The Advisor reads/writes history automatically around each request, so the Controller does not need to call `memory.add(...)` or `memory.get(...)` manually.
5. In standard Spring configurations, beans are shared across the application. This allows different calls to use the same repository; messages are separated by **conversation ID**, not by creating a new repository per request.

### Default Registration or Per-Call Attachment?

This lesson uses `defaultAdvisors(...)` to avoid repeating configuration across controllers. You can also attach the Advisor directly on a single call if only one processing flow needs memory:

~~~java
chatClient.prompt()
    .user("I am learning Spring Boot.")
    .advisors(a -> a
        .advisors(MessageChatMemoryAdvisor.builder(memory).build())
        .param(ChatMemory.CONVERSATION_ID, "study-a"))
    .call()
    .content();
~~~

This is an **alternative** when the ChatClient does not already have a default memory advisor. If you already declared `defaultAdvisors(...)` as in the main example, pass only the ID parameter on each call; attaching the Advisor twice can cause duplicate processing and memory writes.

## 5. Creating the POST /api/chat Endpoint

Create `src/main/java/com/example/memorydemo/MemoryChatController.java`:

~~~java
package com.example.memorydemo;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/chat")
public class MemoryChatController {

    private final ChatClient chatClient;

    public MemoryChatController(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    @PostMapping
    public ChatReply chat(@RequestBody ChatRequest request) {
        if (request == null
                || request.conversationId() == null
                || request.conversationId().isBlank()
                || request.message() == null
                || request.message().isBlank()) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST,
                    "conversationId and message must not be blank"
            );
        }

        String answer = chatClient.prompt()
                .user(request.message())
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID,
                        request.conversationId()
                ))
                .call()
                .content();

        return new ChatReply(request.conversationId(), answer);
    }

    public record ChatRequest(String conversationId, String message) {}

    public record ChatReply(String conversationId, String answer) {}
}
~~~

The Controller simply accepts JSON, calls ChatClient with the ID, and returns the answer. **The key lines**:

~~~java
.advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID,
        request.conversationId()
))
~~~

`ChatMemory.CONVERSATION_ID` is the parameter passed to the Spring AI 1.x Advisor to identify which conversation's message store applies. It is different from sending a system prompt or setting a model option.

> **Access control note:** Accepting `conversationId` directly from JSON is only to keep the exercise simple. In a real multi-user application, the backend must authenticate and verify that the caller is authorized to access that conversation; merely knowing an ID must not grant permission to read history.

## 6. Running Three Turns to Verify Memory

After setting the API key and running `mvn spring-boot:run`, call the endpoint from PowerShell.

**Turn 1 — provide a fact in conversation A:**

~~~powershell
Invoke-RestMethod -Method Post `
  -Uri "http://localhost:8080/api/chat" `
  -ContentType "application/json; charset=utf-8" `
  -Body '{"conversationId":"study-a","message":"My study code is Q7M-42. Please remember this code."}'
~~~

**Turn 2 — reuse ID A:**

~~~powershell
Invoke-RestMethod -Method Post `
  -Uri "http://localhost:8080/api/chat" `
  -ContentType "application/json; charset=utf-8" `
  -Body '{"conversationId":"study-a","message":"What study code did I say?"}'
~~~

**Turn 3 — use ID B with no prior history:**

~~~powershell
Invoke-RestMethod -Method Post `
  -Uri "http://localhost:8080/api/chat" `
  -ContentType "application/json; charset=utf-8" `
  -Body '{"conversationId":"study-b","message":"What study code did I say?"}'
~~~

The application returns JSON containing `conversationId` and `answer`. Model output is not strictly deterministic, but you can verify:

| Turn | ID | What to Observe |
|---|---|---|
| 1 | `study-a` | Advisor saves the message containing code `Q7M-42` into A's memory. |
| 2 | `study-a` | The model has the fact from Turn 1 to answer `Q7M-42`. |
| 3 | `study-b` | B has no data from A; there is no basis to state B's code. |

You can swap the code for another random value like `R8X-73` to rule out lucky model guesses. Next, stop and restart the application: `InMemoryChatMemoryRepository` **does not preserve data across restarts**.

### Inspecting Memory Directly in Java

In a test snippet that has access to the `ChatMemory` bean, you can check A's message count with:

~~~java
var messages = chatMemory.get("study-a");
System.out.println("Number of messages in A: " + messages.size());
~~~

Do not log full user content in production environments. Whether the repository holds the data and whether the model answers accurately should be verified independently.

## 7. Troubleshooting Common Errors

| Symptom | Common Causes | How to Check |
|---|---|---|
| `IllegalArgumentException` about conversation ID | Forgot to pass `ChatMemory.CONVERSATION_ID` | Pass `.advisors(a -> a.param(...))` on every call using the Advisor. |
| Turn 2 fails to use facts from Turn 1 | ID changed, different ChatClient called, or facts evicted from window | Check ID, ChatClient bean, `maxMessages`, and stored messages. |
| Memory lost on restart | Using `InMemoryChatMemoryRepository` | Choose a persistent repository like JDBC when long-term storage is required. |
| Missing `ChatClient.Builder` / `ChatModel` bean | Incorrect starter or auto-configuration | Check dependencies and model provider configuration. |
| HTTP 401/403 from provider | Invalid key or missing model permissions | Check environment variable, model name, and account; never log keys. |
| Two users see shared history | Same ID used or missing authorization check | Backend manages IDs and verifies ownership before retrieval. |
| Slow responses, rising costs | Window contains many long messages | Track tokens/latency and tune the memory policy. |

If adding debug logging, avoid logging API keys, sensitive prompts, and private conversations.

## 8. Demo Limitations and Next Steps

**This is prompt memory, not a complete conversation audit log.** `MessageWindowChatMemory` evicts older messages as needed to maintain the window. If you need full history for search, UI display, or auditing, the application needs a separate storage layer with its own policies.

**RAM is only suitable for learning or single-process runs.** If running multiple instances behind a load balancer, requests routed across instances will lose context. Persistent memory or a shared repository resolves this limitation; the choice and configuration depend on the deployment environment.

**Message count limits are not token limits.** Even with `maxMessages(20)`, a few long messages can consume many tokens and increase cost. Semantic memory with a Vector Store can help retrieve facts from older conversations, but requires its own write/selection/retrieval pipeline; it does not replace configuring ChatMemory.

**Memory can contain outdated or conflicting facts.** If a user changes their study duration from 45 minutes to 90 minutes, the application needs a way to determine which fact is current. You also need deletion rights and privacy protection policies across repositories, caches, logs, and semantic stores.

**APIs have version lifecycles.** In newer Spring AI docs, `MessageChatMemoryAdvisor` and `ChatMemory` are marked deprecated starting in 2.1.0. For new applications based on Session Memory, the corresponding approach is `SessionAdvisors.builder(sessionService).build()` and `SessionAdvisors.session(conversationId)`, along with an appropriate repository/session service. That is a different implementation branch; consult the migration guide rather than merely renaming classes.

## 9. Self-Check Questions

1. Why does `MemoryChatConfig` need both a `ChatMemoryRepository` bean and a `ChatMemory` bean?
2. After configuring `defaultAdvisors(...)`, which parameter is still **mandatory** on each call?
3. What happens if two requests use `study-a` and `study-b` respectively?
4. Why is `maxMessages(20)` not equivalent to 20 Q&A turns or 20 tokens?
5. Before taking this demo into a multi-user application, what controls must be enforced on `conversationId`?

## References

- [Spring AI 1.1 — ChatClient API](https://docs.spring.io/spring-ai/reference/1.1/api/chatclient.html) — how to create ChatClient and declare Advisors.
- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html) — repository concepts, conversation IDs, and Session Memory migration path.
- [Spring AI — OpenAI Chat](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html) — model connection dependencies and configuration.
- [Spring AI 1.1.8 Announcement](https://spring.io/blog/2026/06/12/spring-ai-1-1-8-1-0-9-avaialble-now/) — version used in the example.

**Expected outcome:** an application with a `POST /api/chat` endpoint, a `ChatClient` bean wired with `MessageChatMemoryAdvisor`, and every request supplying `conversationId` to maintain history for the right conversation.
