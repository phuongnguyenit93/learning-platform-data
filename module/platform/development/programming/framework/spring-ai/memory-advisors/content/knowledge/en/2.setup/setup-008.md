# Distinguishing Auto-Configuration from Manual Bean Configuration

> **Chapter:** Setup  
> **Module:** SPRING_AI_MEMORY_ADVISORS  
> **Focus:** Distinguishing components Spring Boot/Spring AI can create from starters and properties from components the application explicitly declares with **@Bean**. Applied directly to **ChatClient**, **ChatMemory**, **ChatMemoryRepository**, and Memory Advisors, while weighing privacy, cost, conversation window limits, and operability.

## 1. Lesson Objectives

After this lesson, you will be able to:

1. Explain when Spring Boot **auto-configuration** runs and how it differs from **@Bean** declarations.
2. Identify which Spring AI application components are created automatically from the classpath/configuration, and which ones must be explicitly wired into **ChatClient**.
3. Configure a simple ChatClient using the **ChatClient.Builder** provided by Spring AI.
4. Create **ChatMemoryRepository**, **ChatMemory**, **MessageChatMemoryAdvisor**, and **ChatClient** with Java Configuration to control the history retention policy.
5. Combine automatic and manual configuration without creating duplicate beans, injecting the wrong bean, or accidentally sharing memory across multiple conversations.
6. Diagnose common setup errors using bean inspection, auto-configuration condition reports, and a minimal conversation test.

## 2. What Are the Two Configuration Mechanisms?

### 2.1. Auto-Configuration

**Spring Boot auto-configuration** is the mechanism by which Spring Boot inspects libraries on the classpath, environment configuration, and existing declared beans, and then **conditionally** creates beans or applies sensible defaults.

In Spring AI, when a model provider starter and valid connection settings are present, the system **can** automatically create the corresponding **ChatModel** and provide a **ChatClient.Builder** for the application to construct clients. Which beans actually exist depends on the **Spring AI version**, the starter in use, enabled/disabled properties, and beans already declared by the application.

**Key takeaway:** auto-configuration does not mean every feature is enabled. In particular, having `ChatClient.Builder` or `ChatModel` **does not mean** a Memory Advisor is attached to every call, nor does it guarantee conversation history is persisted durably.

### 2.2. Manual Bean Configuration

**Manual configuration** is where the developer explicitly declares objects and their dependency relationships, typically via **@Bean** methods in a **@Configuration** class, or via stereotypes such as **@Component** and **@Service** where appropriate.

For example, the application can decide for itself:

- Which repository stores messages, and whether it stores them in RAM or persistently.
- Which `ChatMemory` applies a windowing policy and how many messages it retains.
- Which Memory Advisors are attached to `ChatClient` and in what order.
- How many `ChatClient` instances serve different business flows, and which advisors each client has.

When the application creates **ChatMemory** explicitly, Spring does not have to guess a “how long to remember” policy from a default choice. The policy is stated clearly in code.

### 2.3. It Is Not an “Either/Or” Choice

A typical system combines both:

- **Automatic:** the starter handles provider connectivity and creates **ChatClient.Builder**.
- **Manual:** the application creates **ChatMemory**, selects the Memory Advisor, builds **ChatClient**, and protects conversation IDs.

Therefore, the better question to ask is: **“Which bean is created by which mechanism, who is responsible for configuring it, and where can it be verified?”**

## 3. Bean Creation Model and ChatClient Call Flow

~~~mermaid
flowchart TD
    D["Dependencies + Spring Boot configuration"]
    AC["Conditional auto-configuration"]
    B["ChatModel / ChatClient.Builder beans<br/>(when conditions match)"]
    JC["Application-authored Java @Configuration"]
    RM["ChatMemoryRepository + ChatMemory"]
    AD["Memory Advisor"]
    CC["ChatClient with selected Advisors"]
    APP["Application calls ChatClient"]
    MODEL["ChatModel calls provider"]
    D --> AC --> B
    JC --> RM --> AD
    B --> CC
    AD --> CC
    CC --> APP
    APP --> MODEL
~~~

The diagram illustrates a **hybrid** configuration style. Even when `ChatClient.Builder` is auto-configured, the application can still configure and build its own `ChatClient` bean. Once the application starts, dependency injection supplies the finished beans to services.

Do not confuse **bean creation time** with **per-request lifecycle**:

| Phase | What Happens? |
| --- | --- |
| Application startup | Spring reads configuration, evaluates conditions, creates beans, and wires dependencies. |
| Calling ChatClient | The application builds a request, Advisors execute in a chain, and then `ChatModel` is called. |
| Reading/writing memory | The Memory Advisor uses `ChatMemory` according to the conversation ID and application policy. |
| Restart | Beans are recreated; whether data survives depends on whether the repository uses ephemeral or persistent storage. |

**@Bean** creates a bean managed in the Spring context; the **Memory Advisor** is an object used by `ChatClient` while handling requests. These two concepts sit at different layers of responsibility.

## 4. Spring AI Components to Distinguish

| Component | Role | Common Setup | What to Verify |
| --- | --- | --- | --- |
| **ChatModel** | Sends prompts to the provider and receives results. | Starter/provider auto-configuration or custom-defined bean. | Selected model/provider, API key, endpoint, and actual bean presence. |
| **ChatClient.Builder** | Builder that constructs `ChatClient`. | Spring AI can supply this automatically when conditions match. | Builder cannot be injected if auto-configuration is missing or disabled. |
| **ChatClient** | Application API for calling models and applying Advisors. | Application typically calls **builder.build()** or declares a **@Bean**. | Does each service receive the right bean with the expected advisors? |
| **ChatMemoryRepository** | Saves messages by conversation ID. | Declared manually or via auto-configuration for supported repository backends. | Is it RAM, JDBC, or another backend? Is storage durable? |
| **ChatMemory** | Selects, retains, or manages messages per a memory policy. | Typically declared by the application to choose strategy and parameters. | Is the window measured in messages or tokens? Which messages are retained? |
| **Memory Advisor** | Brings memory into the `ChatClient` request/response flow. | Application creates and attaches via **defaultAdvisors(...)** or **advisors(...)**. | Is it actually attached, and is the conversation ID passed properly? |
| **Vector Store** | Retrieves similar information using embeddings. | Can be auto-configured by a backend starter or configured manually. | Embedding config, data permissions, tenant filters, and retrieval policy. |

Do not infer from an interface name that Spring AI necessarily provides a default bean for that interface. For instance, a setup might have an auto-configured **ChatMemoryRepository** yet still have no **MessageChatMemoryAdvisor** attached to `ChatClient`.

## 5. Preparing a Project for Both Configuration Approaches

The examples use **Spring Boot** and **Spring AI** along the API branch featuring **ChatClient**, **MessageChatMemoryAdvisor**, **MessageWindowChatMemory**, and **ChatMemoryRepository**.

### 5.1. Choosing Dependencies

At minimum, the project needs:

- The Spring AI starter matching the `ChatModel` you plan to use, such as **spring-ai-starter-model-openai**, or another provider's starter.
- A Spring AI version set compatible with Spring Boot via the project's BOM/dependency management.
- Spring AI dependencies providing `ChatClient` and `ChatMemory` types; many model starters already pull in the core libraries.
- If you want a persistent repository or Vector Store: add the corresponding backend starter and connection settings.

Example **Gradle** snippet in a project already configured with the Spring Boot plugin and Spring AI BOM:

~~~groovy
dependencies {
    implementation "org.springframework.ai:spring-ai-starter-model-openai"

    // Add only when a specific repository or Vector Store is needed.
    // Backend starters and versions must align with the project BOM.
}
~~~

This is an example of choosing a **model starter**, not a complete `build.gradle` file. Artifact names, bean creation conditions, and configuration properties can change between Spring AI versions; check the documentation for your **exact version** before copying into another project.

For the OpenAI provider, you can supply the API key via the **SPRING_AI_OPENAI_API_KEY** environment variable so Spring Boot maps it to **spring.ai.openai.api-key**. Never commit real keys to Git and never put keys in documentation or logs.

### 5.2. Separating “Connection Configuration” from “Memory Policy”

- **Model connectivity:** provider, endpoint, credentials, model, retries, and timeouts.
- **Memory policy:** where data is stored, window limit, which ID identifies a conversation, and when history is deleted.
- **Request wiring:** which Advisor injects messages into prompts and records responses.

These three decision groups should not be treated as one monolithic configuration by default.

## 6. Approach A — Using Auto-Configuration for a Basic ChatClient

Suppose the project has added a `ChatModel` starter, configured valid connection properties, and auto-configuration creates **ChatClient.Builder**. The application can leverage the builder without writing a **@Configuration** class for the provider.

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class BasicAssistant {

    private final ChatClient chatClient;

    public BasicAssistant(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String answer(String question) {
        return chatClient.prompt()
                .user(question)
                .call()
                .content();
    }
}
~~~

When Spring constructs **BasicAssistant**, it locates the **ChatClient.Builder** bean, injects it into the constructor, and the application uses the builder to create the client.

**Advantages:** minimal configuration code, the starter handles most provider-specific setup, convenient for prototypes or simple stateless chat features.

**Limitations:** the client in this example **does not have a Memory Advisor attached**, so nothing automatically reads or writes `ChatMemory` history across independent calls. Adding a model connection property does not solve per-conversation memory requirements.

A common mistake is testing:

~~~java
assistant.answer("I am learning Spring AI");
assistant.answer("What did I just say I am learning?");
~~~

and concluding that auto-configuration is “broken” because the second question lacks context. In this situation, `ChatModel` and `ChatClient` **may be working completely normally**; the application simply has not configured a memory mechanism yet.

### 6.1. Did Auto-Configuration Create ChatClient or Not?

Distinguish two steps:

1. **Spring creates the `ChatClient.Builder` bean** so you can construct clients.
2. **The application creates and uses `ChatClient`**, either exposing it as a bean or keeping it inside a service.

Do not assume Spring always auto-creates a **ChatClient** bean pre-wired with advisors. If you try to inject `ChatClient` directly when no such bean exists in the context, dependency injection will still fail even though `ChatClient.Builder` is present.

## 7. Approach B — Manual Bean Declarations to Manage Memory

Now requirements change: the assistant must remember turns, use a **20-message window**, isolate conversation IDs, and explicitly control how data is stored.

The example declares three beans in **@Configuration**, while **continuing to leverage `ChatClient.Builder`** auto-configured by Spring AI. This is a complete example of **manual configuration at the memory layer** and **hybrid configuration at the model layer**.

### 7.1. Configuring ChatMemoryRepository and ChatMemory

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class LearningMemoryConfiguration {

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

    @Bean("learningChatClient")
    ChatClient learningChatClient(
            ChatClient.Builder builder,
            ChatMemory chatMemory) {

        return builder
                .defaultSystem(
                        "You are a Spring AI tutor; explain clearly in English.")
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(chatMemory).build())
                .build();
    }
}
~~~

Dependency path breakdown:

~~~text
ChatMemoryRepository (in-memory)
      ↓
MessageWindowChatMemory (maxMessages = 20)
      ↓
MessageChatMemoryAdvisor
      ↓
ChatClient.Builder (provided by Spring AI when conditions are met)
      ↓
ChatClient (bean: learningChatClient)
      ↓
Business service
~~~

**Points to get right:**

- **InMemoryChatMemoryRepository** stores data in the application process; suited for learning, not for guaranteeing history survives restarts.
- **maxMessages(20)** limits by the **message count** managed by the policy, not 20 Q&A turns or 20 tokens.
- **MessageChatMemoryAdvisor** uses the supplied `ChatMemory`. Spring does not automatically attach this Advisor merely because a `ChatMemory` bean exists.
- The bean name **learningChatClient** clearly identifies the client dedicated to the learning feature.
- This configuration does not handle conversation ID authorization by itself; the application must still verify permissions before calling the client.

### 7.2. Passing Conversation ID Per Request

Do not hardcode a fixed conversation ID into a singleton `ChatClient` bean: multiple users can share that bean. Pass the ID on every call:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class LearningAssistant {

    private final ChatClient chatClient;

    public LearningAssistant(
            @Qualifier("learningChatClient") ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String ask(String conversationId, String question) {
        if (conversationId == null || conversationId.isBlank()) {
            throw new IllegalArgumentException(
                    "conversationId must not be blank");
        }
        if (question == null || question.isBlank()) {
            throw new IllegalArgumentException(
                    "question must not be blank");
        }

        // Production applications must verify the current user is
        // authorized to access conversationId before reaching this step.
        return chatClient.prompt()
                .user(question)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, conversationId))
                .call()
                .content();
    }
}
~~~

A manual verification test:

~~~java
assistant.ask("course-student-a", "I am learning ChatMemory.");
assistant.ask("course-student-a", "Which topic am I learning?");

assistant.ask("course-student-b", "I am learning Vector Store.");
assistant.ask("course-student-b", "Which topic am I learning?");
~~~

With a working repository and two separate conversation IDs, **student-a** only retrieves **student-a**'s history; **student-b** only retrieves **student-b**'s history. Model phrasing may vary; to verify reliably, inspect `ChatMemory` data in a test environment using synthetic data.

### 7.3. Is This “Configuring Everything Manually”?

No. This example **declares beans explicitly for memory and `ChatClient`**, while **reusing the auto-configured `ChatClient.Builder` bean**. This is a very common hybrid pattern.

If you also write the provider's **ChatModel** bean manually, you must handle details such as HTTP client configuration, authentication, endpoints, model names, and API version options. That is only necessary when the default starter cannot satisfy specific requirements. Because provider constructor signatures and APIs change across versions, do not copy manual `ChatModel` instantiation snippets from a different version.

## 8. Approach C — Using an Auto-Configured Repository with a Manually Declared Memory Policy

When moving from a prototype to a real service, you typically want to store history in a durable backend such as a database. Several `ChatMemoryRepository` backends in Spring AI provide **auto-configuration** when the right starter is installed and the required properties are supplied.

In that case, the architecture can look like:

~~~mermaid
flowchart LR
    S["Repository starter + properties"]
    AR["ChatMemoryRepository<br/>(auto-configured if supported)"]
    CM["ChatMemory<br/>(application @Bean)"]
    MA["Memory Advisor<br/>(created inside @Bean)"]
    CLIENT["ChatClient<br/>(application @Bean)"]
    S --> AR --> CM --> MA --> CLIENT
~~~

Example assuming the Spring context **already contains exactly one `ChatMemoryRepository` bean** from the chosen backend:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class PersistentMemoryConfiguration {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(30)
                .build();
    }

    @Bean("persistentChatClient")
    ChatClient persistentChatClient(
            ChatClient.Builder builder,
            ChatMemory chatMemory) {

        return builder
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(chatMemory).build())
                .build();
    }
}
~~~

**Precondition note:** in Approach C, the application **does not declare a `@Bean ChatMemoryRepository`**, because the template assumes the backend starter already supplies that bean. Without a suitable starter/configuration, Spring will report a missing bean when creating `ChatMemory`. If multiple repositories of the same type exist, you may need **@Qualifier** or to designate one repository as primary.

When migrating from Approach B to C, do not leave the **@Bean InMemoryChatMemoryRepository** in place expecting Spring to pick the database automatically. Explicitly verify which repository is actually injected into `ChatMemory`.

### 8.1. Persistent Memory Does Not Solve Everything Automatically

Even when the repository uses a database:

- You must define retention periods and data deletion workflows.
- You must verify history is partitioned accurately by user/tenant and conversation ID.
- You must consider concurrent requests writing to the same conversation simultaneously.
- You must decide which message types to persist and how to handle failed messages or canceled streams.
- You must bound token costs when injecting long histories into prompts.

Auto-configuration handles creating and wiring beans; **business policies** remain the application's responsibility.

## 9. Comparing Approaches Across Practical Criteria

| Criterion | Auto-Configuration | Manual Bean Declaration |
| --- | --- | --- |
| **Who creates the bean?** | Library auto-configuration classes when conditions are met. | Application configuration code, typically via **@Bean**. |
| **Setup speed** | Fast when requirements match standard defaults. | More code, but expresses design explicitly. |
| **Behavior control** | Limited to properties and extension points supported by the library. | Direct choice of implementation, constructor, and dependencies. |
| **Version upgrades** | Often less boilerplate to maintain, though conditions/defaults can change. | More explicit, though API/constructor signatures may require updates. |
| **Multiple repositories/models** | May require selecting beans or splitting configs; easy to miswire if unchecked. | Easily named with **@Bean**, **@Qualifier**, and dedicated configs. |
| **Test environments** | Easy to reuse app config, though unintended starters/beans must be controlled. | Convenient to swap in fakes/stubs or dedicated test repositories. |
| **Memory Advisor** | Must never be assumed to attach automatically to every `ChatClient`. | Explicitly attached per business flow. |
| **Best fit** | Demos, standard provider setup, backends with starter support. | Custom memory policies, multiple `ChatClient`s, fine-grained data and behavior control. |

**Choosing a strategy:** use starters for infrastructure well-supported by the library; write `@Bean` definitions when you need to specify clearly how **ChatMemory**, **ChatMemoryRepository**, and **Advisors** work together for your application's requirements.

## 10. Auto-Configuration Conditions and Bean Precedence

Spring Boot evaluates many conditions; the most common are:

| Condition | Meaning |
| --- | --- |
| **@ConditionalOnClass** | Activates configuration only if specified classes are on the classpath. |
| **@ConditionalOnMissingBean** | Creates a default bean only when no matching bean already exists per the condition. |
| **@ConditionalOnBean** | Activates only when required dependent beans are already present. |
| **@ConditionalOnProperty** | Enables/disables or alters configuration based on a property value. |

Not every Spring AI bean uses the exact same set of conditions. The annotations above are **common Spring Boot mechanisms**, not a guarantee that every starter behaves identically.

### 10.1. When the Application Declares a Bean of the Same Type

Suppose a starter has an auto-configuration that creates **ChatMemoryRepository** when missing. If the application declares its own repository before that condition is evaluated, the auto-configuration can **back off**. However, you can rely on this behavior only when the actual configuration **has the appropriate `@ConditionalOnMissingBean`**.

Without backing-off conditions, the following can happen:

- Multiple beans of the same type cause ambiguous injection (**NoUniqueBeanDefinitionException**).
- Duplicate bean names cause startup failure when bean definition overriding is disallowed.
- An unexpected bean gets injected due to **@Primary**, **@Qualifier**, or differing parameter types.

**@Primary** only establishes priority when injecting by type; it does not remove extra beans and does not keep two repositories in sync. **@Qualifier** selects an exact bean by name or qualifier, which fits when intentionally using multiple implementations.

### 10.2. Example of Explicitly Selecting Multiple ChatClients

~~~java
@Bean("publicChatClient")
ChatClient publicChatClient(ChatClient.Builder builder) {
    return builder.build();
}

@Bean("learningChatClient")
ChatClient learningChatClient(
        ChatClient.Builder builder,
        ChatMemory memory) {
    return builder
            .defaultAdvisors(
                    MessageChatMemoryAdvisor.builder(memory).build())
            .build();
}
~~~

In a service that needs memory:

~~~java
public LearningAssistant(
        @Qualifier("learningChatClient") ChatClient chatClient) {
    this.chatClient = chatClient;
}
~~~

When configuring multiple clients, keep in mind that **`ChatClient.Builder` holds mutable builder state during construction**. Use the builder injected with the proper scope provided by your Spring AI version; avoid reusing a builder that already had default advisors added, or you might unintentionally carry memory settings onto another client. The snippet above shows two independent **@Bean methods** to illustrate bean naming; when implementing, verify how your Spring AI version provides builders and passes instances to bean methods.

### 10.3. Which Configuration Is Actually Effective?

You cannot answer that solely by looking at a **@Configuration** class. A configuration might be disabled by a property, fail a condition, sit outside component scanning, or fail due to a missing dependency.

To know for sure, inspect the **Spring ApplicationContext after bean creation**, the condition evaluation report, and the actual call path.

## 11. Diagnostics: Which Beans Did Spring Actually Create?

### 11.1. Printing Bean Names in Development

The snippet below lists beans matching key interfaces without calling any model API:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import java.util.Arrays;

@Configuration
public class BeanInspectionConfiguration {

    @Bean
    ApplicationRunner inspectAiBeans(ApplicationContext context) {
        return args -> {
            System.out.println(
                    "ChatClient.Builder: " + Arrays.toString(
                            context.getBeanNamesForType(
                                    ChatClient.Builder.class)));

            System.out.println(
                    "ChatClient: " + Arrays.toString(
                            context.getBeanNamesForType(
                                    ChatClient.class)));

            System.out.println(
                    "ChatMemory: " + Arrays.toString(
                            context.getBeanNamesForType(
                                    ChatMemory.class)));

            System.out.println(
                    "ChatMemoryRepository: " + Arrays.toString(
                            context.getBeanNamesForType(
                                    ChatMemoryRepository.class)));
        };
    }
}
~~~

Run this **only in development** to inspect bean sources; avoid shipping unnecessary debug tools to production. Bean names tell you **which beans exist**; to see **what created them**, check bean definitions or the auto-configuration conditions report.

### 11.2. Inspecting Auto-Configuration Conditions

Spring Boot exposes the **Condition Evaluation Report**, typically via debug mode at startup or the **/actuator/conditions** endpoint if the application includes Actuator, has the endpoint enabled, and restricts access appropriately.

Look for:

- Which configurations **matched** and created beans.
- Which configurations **did not match** due to missing classes, properties, dependencies, or existing user-defined beans.
- Whether multiple beans of the same type caused wrong injection or startup failure.

Never expose the conditions endpoint to the public internet; it can reveal infrastructure and application configuration details.

### 11.3. Testing Behavior Instead of Only Checking Bean Names

An application that has `ChatMemory` and `MessageChatMemoryAdvisor` beans can still **fail to remember conversations** if the `ChatClient` actually invoked does not have that Advisor attached.

Minimal verification should confirm:

1. The **intended `ChatClient`** is used by the service.
2. That client has the Memory Advisor active on calls requiring memory.
3. Two turns sharing the same conversation ID share history.
4. Two different conversation IDs do not leak data to each other.
5. The windowing policy and storage backend match configuration.
6. Upon restart, history preservation/loss matches the repository type.

Testing steps should use synthetic data and never log real prompts or personal information.

## 12. Common Setup Errors

| Symptom | Possible Causes | How to Fix |
| --- | --- | --- |
| **No qualifying bean of type ChatClient.Builder** | Missing provider starter, `ChatModel` not created, or auto-configuration conditions unmet. | Check dependencies, provider settings, and the Condition Evaluation Report. |
| **No qualifying bean of type ChatMemoryRepository** | Setup template C assumes a repository bean exists, but no backend starter was added or manually declared. | Add a matching backend starter or declare a repository bean explicitly. |
| **NoUniqueBeanDefinitionException** | Multiple beans implement the same interface; service injects without specifying one. | Use **@Qualifier**, review redundant beans, and check back-off behavior. |
| **BeanDefinitionOverrideException** | Two configurations declare beans with the same name while overriding is disabled. | Rename or remove unnecessary duplicate config; establish a single bean source. |
| **ChatClient replies but forgets the previous turn** | `ChatClient` lacks a Memory Advisor, inconsistent conversation ID passed, or storage was reset. | Check the Advisor list, IDs, and active repository. |
| **Data disappears on restart** | `InMemoryChatMemoryRepository` stores data in RAM. | Switch to a persistent repository and verify real storage behavior. |
| **History leaks across users** | Shared ID or missing conversation access checks. | Generate/control IDs server-side, verify ownership, and partition by tenant. |
| **Slow responses and rising tokens** | Large history window, duplicate history injection, or unbounded semantic retrieval. | Bound messages and tokens, avoid duplicate Advisors, and measure per-stage latency. |
| **Only `call()` works as expected** | An Advisor or custom setup does not implement the streaming path identically. | Review the **CallAdvisor/StreamAdvisor** contracts and test streaming separately. |

A subtle design bug is hardcoding a fixed conversation ID inside a shared `ChatClient` bean's configuration. Because that bean lives across many requests, all users can end up reading and writing the same history store. Conversation IDs must be tied to **authenticated conversation sessions**, never to a singleton bean's lifecycle.

## 13. When Should You Choose Which Approach?

### Scenario 1: “Hello ChatClient” Example

The goal is simply sending a prompt to a model and receiving output. Choose **starter + auto-configuration for `ChatModel`/`ChatClient.Builder`**, and construct a simple `ChatClient` inside your service. No Memory Advisor is needed yet.

### Scenario 2: Conversational Tutor Remembering the Last 20 Messages

Keep model auto-configuration, and **manually declare an in-memory repository**, **MessageWindowChatMemory**, and **MessageChatMemoryAdvisor**. Pass the conversation ID on each turn. This is easy to observe when learning memory mechanics.

### Scenario 3: Multi-User Application Across Multiple Instances

Choose a supported persistent repository and **verify the actual repository bean**, while explicitly defining your `ChatMemory` policy and Advisors. Add authentication, authorization, deletion policies, concurrent access handling, and token/latency metrics. A shared repository solves persistence; it does not automatically guarantee conversation ordering when two calls with the same conversation ID run concurrently.

### Scenario 4: System with Multiple ChatClients

For example, an FAQ client needs no history, a tutor client needs a Memory Advisor, and a document search client needs a Vector Store. Create **multiple clearly named `ChatClient` beans** and inject them with **@Qualifier**. Configure each Advisor chain per function rather than adding memory to every client just because a `ChatMemory` bean exists.

### Scenario 5: Combining Windowed Memory and a Vector Store

A conversation window keeps the most recent context; a Vector Store retrieves semantically relevant information. Depending on the Spring AI version, the application can use appropriate Memory Advisors or retrieval mechanisms. Keep in mind:

- Do not inject duplicate history and retrieval results repeatedly into the prompt.
- Do not use similarity search results to decide data authorization.
- Define a strategy to prioritize newer facts when older memories conflict.
- Do not use a Vector Store as a system of record for balances, permissions, or transactional business state.

Choosing auto-configuration or `@Bean` is only **how components are wired**; memory reliability still depends on retrieval policies and data controls.

## 14. Practice: Switching Between the Two Approaches Yourself

**Assignment:** build a Spring AI learning assistant application runnable under three configurations.

**Phase A — Stateless ChatClient (No History)**

- Add a `ChatModel` starter and configure credentials via environment variables.
- Inject **ChatClient.Builder**, build `ChatClient`, and run two consecutive turns.
- Record the actual bean list and explain why the second request does not inherently know about the first turn.

**Phase B — In-RAM ChatMemory**

- Add **@Bean InMemoryChatMemoryRepository**.
- Add **@Bean MessageWindowChatMemory** with **maxMessages(6)**.
- Add **@Bean ChatClient** with **MessageChatMemoryAdvisor**.
- Run two distinct conversations of at least two turns each and verify that memory is isolated.
- Send enough messages to exceed the window and inspect which messages are still retained.

**Phase C — Persistent Repository**

- Choose a `ChatMemoryRepository` backend with clear configuration support for your Spring AI version.
- Remove the in-memory repository bean and use the repository provided by the configured backend.
- Keep **ChatMemory** and the **Memory Advisor**, confirming the injected bean is actually the persistent repository.
- Restart the application and verify history; test your data deletion policy.

### Completion Criteria

| Criterion | How to Verify |
| --- | --- |
| Distinguish bean sources | Describe which beans are auto-configured and which are created by `@Bean` in each phase. |
| Understand auto-configuration boundaries | Do not claim every default `ChatClient` remembers history automatically. |
| No duplicate repositories | Verify the `ApplicationContext` holds only the intended repository. |
| Conversation ID isolation | Two conversations never receive each other's history. |
| Understand windowing policy | Explain **maxMessages** in terms of messages, not tokens. |
| Understand persistence | Phase B loses data across restarts; Phase C retains data when the backend is properly configured. |
| Data safety | No API keys in source code; authorization verified before using a conversation ID. |

## 15. Self-Check Questions

**1. Does having a Spring AI starter mean a Memory Advisor is already running automatically?**

No. A starter may auto-configure `ChatModel` or other beans, but you must **explicitly verify** that a Memory Advisor is attached to the `ChatClient` you are invoking.

**2. When manually creating a `@Bean ChatMemory`, do you also have to create `ChatModel` manually?**

Not necessarily. The application can rely on the auto-configured `ChatModel` and `ChatClient.Builder`, and manually define only the memory components and the Advisor-equipped `ChatClient`.

**3. What should you do if two `ChatMemoryRepository` beans exist?**

Determine why two beans exist; remove the unnecessary configuration or select the intended backend explicitly with **@Qualifier**. Do not use **@Primary** merely to hide a leftover redundant repository.

**4. Does `@ConditionalOnMissingBean` guarantee that every manual bean overrides an auto-configured bean?**

No. Behavior depends on the exact conditions of each auto-configuration and when Spring evaluates them. Inspect the condition evaluation report and bean definitions in the context.

**5. Why does an in-memory repository work while running yet lose history on restart?**

Because data is stored in the process's RAM. Durable persistence requires a repository backed by a persistent store with proper connection configuration.

**6. Why might users still be forgotten even after creating a `ChatMemory` bean?**

The `ChatClient` may lack the Memory Advisor, the conversation ID may be inconsistent, the window may be too small, or history may not be written/read as expected. Check both **bean configuration** and the **actual invocation path**.

**7. Does configuring a persistent repository automatically protect privacy?**

No. The application still requires authentication, authorization per conversation ID, tenant isolation, retention limits, and data access policies.

## 16. Core Takeaways

**Auto-configuration** lets Spring Boot/Spring AI create beans when conditions are met. **Manual configuration with `@Bean`** lets the application explicitly define implementations, parameters, and dependency relationships. The two approaches **complement each other**.

For **SPRING_AI_MEMORY_ADVISORS**, a clean, controllable setup is to rely on auto-configuration for `ChatModel` and `ChatClient.Builder`, while explicitly declaring **ChatMemoryRepository**, **ChatMemory**, and the **Memory Advisor** according to your conversation goals. Once using a persistent backend or multiple clients, verify the exact beans created, where they are injected, and which data policies apply.

Always be able to answer four questions when reviewing a setup: **Who created this bean? Where is it injected? Which Advisors are actually applied when calling `ChatClient`? Where is conversation history being read and saved?**
