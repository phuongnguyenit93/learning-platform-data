# Choosing a Model Starter and Separating Provider Configuration from Memory Configuration

When building a conversational application with Spring AI, we need to solve two distinct problems: **calling the AI model** and **maintaining conversation context**. A provider starter lets Spring Boot connect to the model; meanwhile, **ChatMemory**, **ChatMemoryRepository**, and **Advisors** allow the application to retrieve, inject into the prompt, and store messages relevant to the conversation. These two parts should be designed and configured independently so you can swap providers without rewriting your memory policy.

This lesson belongs to the **Setup** chapter of the **SPRING_AI_MEMORY_ADVISORS** module. The focus is on selecting the right dependencies, organizing Spring Boot configuration, wiring memory into **ChatClient**, and verifying the boundary between model configuration and storage configuration.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Choose a Spring AI model starter suited to your development or deployment environment.
2. Distinguish **ChatModel**, **ChatClient**, **ChatMemory**, **ChatMemoryRepository**, and **MessageChatMemoryAdvisor**.
3. Place the API key, server URL, and model name in provider-specific configuration; place message limits and storage choices in memory configuration.
4. Build a small conversational application with memory keyed by **conversation ID**.
5. Switch from in-RAM memory to a persistent repository without changing model invocation logic.
6. Spot common configuration mistakes and understand their impact on privacy, cost, and consistency.

To follow this lesson, you should be familiar with Maven, Spring Boot, YAML configuration, Dependency Injection, and building REST endpoints.

## 2. Two Layers of Responsibility: Model and Memory

A conversational request can pass through the following processing chain:

~~~mermaid
flowchart LR
    U["User sends message + conversationId"] --> C["ChatClient"]
    C --> A["MessageChatMemoryAdvisor"]
    A <-->|"Read / write messages"| M["ChatMemory"]
    M <-->|"Save / query"| R["ChatMemoryRepository"]
    A --> P["Prompt with context"]
    P --> L["ChatModel"]
    L --> V["Model API or server"]
    V --> L
    L --> A
    A --> C
    C --> U
~~~

| Component | Responsibility | Should It Depend Directly on an AI Provider? |
|---|---|---|
| **Model starter** | Brings the libraries, auto-configuration, and integration needed to call a model provider into the application | Yes, because each provider has its own API and parameters |
| **ChatModel** | Interface that executes calls to a chat model | Application code typically depends only on the interface |
| **ChatClient** | High-level API for building prompts, calling the model, and attaching Advisors | Does not need to know provider HTTP API details |
| **ChatMemory** | Coordinates adding, retrieving, and limiting conversation messages | No |
| **ChatMemoryRepository** | Reads/writes messages by conversation identifier in RAM or a data store | No |
| **MessageChatMemoryAdvisor** | Connects ChatMemory to the ChatClient processing flow | No |

**Important distinction:** a model starter does not automatically turn every API request into a stateful conversation with memory. You must wire an Advisor or manage history yourself. Conversely, a repository only stores data; by itself, it does not inject past messages into requests sent to the model.

ChatMemory is also not synonymous with semantic memory. **MessageWindowChatMemory** operates on message history by conversation ID and a windowing policy. A **Vector Store** is typically used to retrieve semantically relevant documents or information. The two techniques can work together, but they address different needs.

## 3. Choosing a Model Starter

The choice starts with where the model executes, authentication, network requirements, and operations:

| Option | Maven artifact | When Appropriate | Parameters to Manage |
|---|---|---|---|
| **OpenAI** | **spring-ai-starter-model-openai** | Applications calling models via a managed API | API key, model name, rate limits, and cost |
| **Ollama** | **spring-ai-starter-model-ollama** | Development with models running locally or on a team-managed server | Base URL, pulled model name, resources, and serving capacity |
| **Anthropic** | **spring-ai-starter-model-anthropic** | Systems selecting Anthropic models via API | API key, model name, and provider policies |

Artifact names and supported properties can change across Spring AI versions. Use a **Spring AI BOM** compatible with your project's Spring Boot version and check the documentation for that exact version before upgrading. The examples that follow illustrate the Spring AI 1.x API style.

For a learning application, **keeping a single model starter on the runtime classpath** makes ChatModel auto-configuration and dependency injection straightforward. If you need multiple models simultaneously, decide how to name beans, select them with **@Qualifier**, or build a dedicated **ChatClient** per ChatModel; do not assume Spring will automatically know which bean to pick.

### 3.1. Maven for OpenAI

Example for a project already using Spring Boot and declaring a **spring-ai.version** property with a compatible Spring AI version:

~~~xml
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
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
</dependencies>
~~~

The **Spring AI BOM** manages dependency versions belonging to Spring AI; you do not need to declare separate versions on each starter. The BOM version must be chosen from the same compatibility line as your Spring Boot version.

### 3.2. Swapping the Starter to Run Ollama

If you want to run a model locally, replace the model dependency in the example above with:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-ollama</artifactId>
</dependency>
~~~

You still need to install/run the Ollama service and pull the corresponding model. For instance, if you choose **llama3.2**, make sure the Ollama server already has this model before sending requests. Switching Spring profiles only changes configuration values; **it does not automatically add or remove Maven dependencies**.

## 4. Organizing Configuration for Clear Boundaries

A simple organization looks like this:

~~~text
src/main/resources/
├── application.yml
├── application-openai.yml
└── application-ollama.yml
~~~

In a real project, the two provider profile files are activated only when the corresponding starter is present and that model is selected. You are not required to package both starters in the same deployment.

### 4.1. Shared Configuration Describing Only the Memory Policy

**application.yml**:

~~~yaml
app:
  ai:
    memory:
      max-messages: ${CHAT_MEMORY_MAX_MESSAGES:20}
~~~

The **app.ai.memory** prefix is defined by the application itself and will be mapped to a **@ConfigurationProperties** class later. This is **not** a default memory property understood natively by Spring AI. The **max-messages** value controls the number of messages in the memory window, and does not guarantee the prompt stays below a fixed token count.

### 4.2. Configuration Specific to OpenAI

**application-openai.yml**:

~~~yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
~~~

When using the OpenAI starter, properties under the **spring.ai.openai** prefix belong to provider integration configuration. Provide **OPENAI_API_KEY** and **OPENAI_CHAT_MODEL** via the deployment environment. Never commit real API keys to the repository.

### 4.3. Configuration Specific to Ollama

**application-ollama.yml**:

~~~yaml
spring:
  ai:
    ollama:
      base-url: ${OLLAMA_BASE_URL:http://localhost:11434}
      chat:
        options:
          model: ${OLLAMA_CHAT_MODEL:llama3.2}
~~~

The Ollama model name must match a model available on the server. Base URL belongs to provider configuration, not to ChatMemoryRepository.

### 4.4. Why Separate Them This Way?

Suppose your team is using OpenAI and wants to switch to Ollama. When concerns are separated, you change the starter, profile, and model runtime settings. **MemoryConfiguration**, how the conversation ID is passed, and history storage logic keep their working interface. Conversely, when switching from RAM storage to PostgreSQL, you change the repository and database settings without changing the API key or how ChatModel is called.

This principle also helps manage access control: the AI provider's API key and the conversation store's credentials can belong to separate secrets with independent permissions and rotation schedules.

## 5. Setting Up In-RAM Windowed Memory for Testing

First, use **InMemoryChatMemoryRepository** to verify the request-sending and history-retrieval flow. This repository keeps data inside the application process; restarting the application erases the history.

### 5.1. Mapping Memory Configuration

Create **MemoryProperties.java**:

~~~java
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.ai.memory")
public record MemoryProperties(int maxMessages) {

    public MemoryProperties {
        if (maxMessages <= 0) {
            throw new IllegalArgumentException(
                "app.ai.memory.max-messages must be positive"
            );
        }
    }
}
~~~

A dedicated data type for memory prevents other classes from having to read OpenAI or Ollama properties directly when they only need to know the message retention policy.

### 5.2. Declaring the Repository and ChatMemory

Create **MemoryConfiguration.java**:

~~~java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableConfigurationProperties(MemoryProperties.class)
public class MemoryConfiguration {

    @Bean
    ChatMemoryRepository chatMemoryRepository() {
        return new InMemoryChatMemoryRepository();
    }

    @Bean
    ChatMemory chatMemory(
            ChatMemoryRepository repository,
            MemoryProperties properties) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(properties.maxMessages())
                .build();
    }
}
~~~

Here:

- **ChatMemoryRepository** provides message save/read operations by conversation ID.
- **MessageWindowChatMemory** enforces the message window policy.
- **MemoryProperties** supplies the application's own limit.

Putting the repository behind an interface lets you swap the storage mechanism without modifying places that use ChatMemory. If a repository is already auto-configured by a starter, avoid inadvertently declaring a duplicate bean of the same type.

### 5.3. Connecting ChatMemory to ChatClient via an Advisor

Create **ChatClientConfiguration.java**:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ChatClientConfiguration {

    @Bean
    ChatClient chatClient(ChatModel chatModel, ChatMemory chatMemory) {
        return ChatClient.builder(chatModel)
                .defaultAdvisors(
                    MessageChatMemoryAdvisor.builder(chatMemory).build()
                )
                .build();
    }
}
~~~

**ChatModel** is supplied by the selected provider starter. **MessageChatMemoryAdvisor** uses the same ChatMemory object defined by the application. Consequently, this code does not need to reference API keys, URLs, or model IDs.

If the application defines multiple **ChatModel** beans, the **ChatModel chatModel** parameter can become ambiguous during dependency injection. In that case, you must select a specific bean or configure separate ChatClients; that is a model-selection decision, not a memory-policy decision.

### 5.4. REST Endpoint Passing the Conversation ID Explicitly

Create **ConversationController.java**:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/ai")
public class ConversationController {

    private final ChatClient chatClient;

    public ConversationController(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    @PostMapping("/chat")
    public ChatReply chat(@RequestBody ChatRequest request) {
        String answer = chatClient.prompt()
                .user(request.message())
                .advisors(advisor -> advisor.param(
                        ChatMemory.CONVERSATION_ID,
                        request.conversationId()
                ))
                .call()
                .content();

        return new ChatReply(answer);
    }

    public record ChatRequest(String conversationId, String message) {}

    public record ChatReply(String answer) {}
}
~~~

In this learning example, the client sends **conversationId** to make behavior easy to observe. **In a real system, never trust an arbitrary conversation ID sent by the user**: authenticate the user, verify they have permission for the conversation, and bind the ID to the user/tenant before allowing memory reads or writes. Never allow two accounts to share an ID and see each other's context.

## 6. Testing Stateful Conversations

Start the application with the matching model starter and profile; for example, with OpenAI:

~~~bash
export OPENAI_API_KEY="value-from-secret-manager"
export OPENAI_CHAT_MODEL="authorized-model-name"
./mvnw spring-boot:run -Dspring-boot.run.profiles=openai
~~~

The snippet above illustrates a Unix-style shell. On PowerShell, set environment variables using PowerShell syntax or configure them in your IDE's run configuration. The quoted values are placeholders to replace with a real secret/model, not literal values to use as-is.

Send the first message:

~~~bash
curl -X POST http://localhost:8080/api/ai/chat \
  -H "Content-Type: application/json" \
  -d '{"conversationId":"demo-java-01","message":"I am learning Java and Spring AI."}'
~~~

Send a follow-up with the **same conversation ID**:

~~~bash
curl -X POST http://localhost:8080/api/ai/chat \
  -H "Content-Type: application/json" \
  -d '{"conversationId":"demo-java-01","message":"What did I just say I am learning?"}'
~~~

If the Advisor is wired properly and history has not been evicted by the limit, the second response can make use of information from the first message. Try a similar question with ID **demo-java-02**: the new conversation's history must remain isolated. Because models are probabilistic, do not rely solely on response wording to prove persistence; you can inspect the repository or write integration tests that observe messages by ID.

Try lowering **CHAT_MEMORY_MAX_MESSAGES** and exchanging enough turns. Once the window exceeds the limit, older messages can be evicted from active context. That is the effect of the windowing policy, not a bug in the model starter.

## 7. Replacing RAM Memory with a Persistent Repository

In multi-instance systems or when conversations must survive restarts, RAM storage is usually insufficient. You can use **JDBC ChatMemoryRepository** if your Spring AI version and database system support it.

### 7.1. Additional Dependencies

Example with PostgreSQL and dependencies managed by the Spring AI BOM:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-chat-memory-repository-jdbc</artifactId>
</dependency>
<dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <scope>runtime</scope>
</dependency>
~~~

The JDBC repository starter provides database memory integration. You need a working datasource, the corresponding driver, and the storage table matching your Spring AI version's schema.

### 7.2. Storage Infrastructure Configuration

Example configuration for a development environment where the schema has already been created:

~~~yaml
spring:
  datasource:
    url: ${CHAT_MEMORY_JDBC_URL}
    username: ${CHAT_MEMORY_JDBC_USERNAME}
    password: ${CHAT_MEMORY_JDBC_PASSWORD}
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: never

app:
  ai:
    memory:
      max-messages: ${CHAT_MEMORY_MAX_MESSAGES:20}
~~~

The **initialize-schema** property belongs to **JDBC memory repository** configuration, not the model provider. In testing environments you can use schema initialization options according to your Spring AI version's documentation; in production you should manage schemas and migrations in a controlled manner. The **never** value assumes the table already exists.

### 7.3. Updating Only the Wiring Point

Once you use the repository bean configured by the JDBC starter, **remove the `@Bean chatMemoryRepository()` method returning `InMemoryChatMemoryRepository`** from Section 5.2. Keep the **ChatMemory** bean that accepts **ChatMemoryRepository** as a parameter:

~~~java
@Bean
ChatMemory chatMemory(
        ChatMemoryRepository repository,
        MemoryProperties properties) {
    return MessageWindowChatMemory.builder()
            .chatMemoryRepository(repository)
            .maxMessages(properties.maxMessages())
            .build();
}
~~~

**ChatClientConfiguration** and **ConversationController** do not need to change because they still work only with ChatMemory and the conversation ID. Before deploying, verify that the Spring Context selects the expected repository bean and that the actual schema matches. If multiple repository beans exist, clearly disambiguate which bean is used.

### 7.4. Operational Differences

| Criterion | In-RAM Repository | JDBC Repository |
|---|---|---|
| Message lifecycle | Tied to the process | Can survive application restarts |
| Multiple instances | Each process has its own history | Can share access to a single store |
| Infrastructure dependencies | Minimal, convenient for learning | Requires DB, connectivity, and schema |
| Operations | Hard to guarantee durable retention | Requires backups, access control, retention, and migrations |
| Use cases | Demos, local experiments | Services needing stable context persistence |

Sharing a database does not automatically solve all concurrency issues: if multiple concurrent requests arrive for the same conversation, you must consider processing order, synchronization, and consistency according to business requirements.

## 8. Separating Configuration While Controlling Cost and Privacy

Putting each property group in the right place improves maintainability, but memory design requires decisions beyond just making connections work:

**Cost and context length.** Message count is only an approximate metric. A single very long message can still push a prompt past the token limit. Window limits, input size validation, and tracking provider token/cost usage are three complementary practices.

**Data boundaries.** Conversation IDs must be generated and enforced per user or tenant. Applications handling sensitive data need storage, deletion, encryption, authorization, logging, and retention policies. Having memory does not mean permission to retain all content indefinitely.

**Consistency.** A repository shared across multiple instances improves history durability, yet concurrent requests, retries, and network errors can still affect message ordering. Design handling based on the criticality of the application.

**Limitations of conversation memory.** ChatMemory is useful for recent history; retrieving an event from thousands of turns ago typically requires summarization or semantic retrieval strategies. If adding a Vector Store, manage data scope, user identity, and retrieval policies separately; do not treat a Vector Store as an automatic drop-in replacement for ChatMemoryRepository.

**Provider portability.** Changing ChatModel can alter token limits, tool-calling behavior, and response formatting. Even when memory persists, re-evaluate prompt quality, model compatibility, and budget after every provider change.

## 9. Common Setup Errors

| Symptom | Common Causes | How to Check |
|---|---|---|
| No **ChatModel** bean | Missing starter or auto-configuration inactive | Check Maven dependencies and Spring Boot configuration |
| Multiple **ChatModel** beans, application fails to start | Multiple providers present without an explicit selection | Use one starter or name/select beans per ChatClient |
| Model call fails authentication | Wrong, missing, or unauthorized API key | Verify secret and provider account; never print secrets to logs |
| Ollama returns no response | Wrong base URL, service not running, or model not pulled | Check server status, address, and model name |
| Conversation forgets previous turn | Missing Advisor, wrong/changed conversation ID, or history evicted from window | Inspect ChatClient bean, ID, and repository contents |
| Restart loses history | Using InMemoryChatMemoryRepository | Switch to a persistent repository when durability is needed |
| JDBC reports missing table | Schema not initialized or wrong migration | Match schema to Spring AI version and check `initialize-schema` |
| Context leaks across accounts | Reused conversation ID or missing authorization | Bind ID to user/tenant and enforce authorization at the API layer |
| Prompt too large despite message limit | One or more messages are excessively long | Monitor tokens and add appropriate input limits |

## 10. Self-Check Hands-on Exercises

**Exercise 1 — Separating configuration.** Create the three YAML files as in Section 4; place **max-messages** under **app.ai.memory**, and place API key, model ID, and base URL in provider profiles. Explain why the repository does not need to know **OPENAI_API_KEY**.

**Exercise 2 — Verifying conversation isolation.** Send two groups of requests with different conversation IDs. Verify that group A does not retrieve group B's history. Then change **CHAT_MEMORY_MAX_MESSAGES** and evaluate when older information stops being used.

**Exercise 3 — Swapping storage.** Run the application with RAM, then switch to the JDBC repository. Compare behavior before and after a restart. Show why **ConversationController** needs no changes thanks to depending on the memory interface.

**Exercise 4 — Protecting users.** Identify where authentication, conversation ID ownership checks, storage limits, and on-demand history deletion are needed. Explain why testing with arbitrary IDs is only appropriate for a demo.

### Review Questions

1. Why does adding only a model starter not guarantee the application remembers previous chat turns?
2. What role does an Advisor play between ChatClient and ChatMemory?
3. How does **app.ai.memory.max-messages** differ from **spring.ai.openai.chat.options.model**?
4. Why does switching the repository from RAM to JDBC not necessarily require modifying endpoint code?
5. Is increasing **max-messages** always safe for token limits and costs? Why or why not?
6. If two users know the same conversation ID, what control must the application enforce to prevent leaking history?

## 11. Takeaways

The model starter answers **where the application calls AI and with which configuration**. ChatMemory, ChatMemoryRepository, and the Advisor answer **how the application stores, retrieves, and feeds conversation context into the next call**. Keeping these two groups of configuration and responsibilities in separate layers makes swapping providers, changing storage backends, bounding the context window, and enforcing privacy policies much clearer.

Points to verify after setup: **exactly one model is selected for ChatClient**, the Advisor actually uses ChatMemory, every request carries an appropriately scoped conversation ID, the repository meets durability requirements, and no secrets or user data cross boundaries improperly.
