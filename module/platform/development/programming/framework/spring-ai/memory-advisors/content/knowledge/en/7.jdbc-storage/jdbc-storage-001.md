# Setting Up the JDBC Starter and DataSource for Conversation Memory

A prototype chat application running on a personal machine can store history in RAM. However, when the Spring Boot process restarts, that memory is lost. When an application serves multiple users or needs to preserve context across deployments, a persistent data store is typically required. Spring AI's **JdbcChatMemoryRepository** provides a way to store conversation messages in a relational database via JDBC.

This lesson belongs to the **JDBC Storage** chapter of the **SPRING_AI_MEMORY_ADVISORS** module. It focuses on **choosing the JDBC starter**, **configuring the DataSource**, and **initializing the schema** so that ChatMemory can read and write messages persistently. On that foundation, **ChatClient** and **MessageChatMemoryAdvisor** can continue using history by conversation ID. Topics such as window limits, semantic retrieval with a Vector Store, privacy, cost, and consistency all tie directly into this storage decision.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why JDBC memory requires both **ChatMemoryRepository** and **DataSource**.
2. Add the right **Spring AI JDBC Chat Memory Repository starter** and JDBC driver to a Maven project.
3. Configure a PostgreSQL connection using **spring.datasource.*** properties while keeping credentials out of source code.
4. Choose the table creation policy with **spring.ai.chat.memory.repository.jdbc.initialize-schema** for development and production environments.
5. Create a **MessageWindowChatMemory** using the Spring Boot auto-configured JDBC repository and attach it to ChatClient via an Advisor.
6. Verify reading and writing conversations before and after an application restart.
7. Identify driver, connection, schema, and duplicate bean errors as well as data risks when multiple requests access the same conversation.

You should be familiar with Spring Boot, Maven, YAML configuration, JDBC, relational databases, and the concept of a conversation ID.

## 2. Role of JDBC in the Spring AI Memory Architecture

~~~mermaid
flowchart TD
    U["User: conversationId + question"] --> C["ChatClient"]
    C --> A["MessageChatMemoryAdvisor"]
    A <-->|"Read / append messages"| M["ChatMemory<br/>MessageWindowChatMemory"]
    M <-->|"saveAll / findByConversationId / delete"| R["ChatMemoryRepository<br/>JdbcChatMemoryRepository"]
    R --> J["Spring JDBC / DataSource"]
    J --> DB[("PostgreSQL<br/>SPRING_AI_CHAT_MEMORY")]
    A <--> L["ChatModel + model provider"]
    A --> C
    C --> U
~~~

| Component | Responsibility | Typical configuration |
|---|---|---|
| **ChatModel** | Calls the AI model and receives responses | Model starter, API key, model name |
| **ChatClient** | Builds chat calls and wires Advisors | ChatClient bean |
| **MessageChatMemoryAdvisor** | Retrieves and saves conversation context by conversation ID | ChatMemory bean |
| **MessageWindowChatMemory** | Manages the window of recent messages | maxMessages |
| **JdbcChatMemoryRepository** | Saves/retrieves messages in the database | JDBC repository starter |
| **DataSource** | Manages JDBC connections to the database | URL, username, password, connection pool |
| **Database schema** | Defines tables and columns storing messages | Initialization SQL or Flyway/Liquibase |

**The two starters serve different purposes:** the model starter enables the application to call the AI, whereas the JDBC memory repository starter persists history. Changing the model provider does not force you to change how messages are stored. Conversely, switching from RAM to JDBC does not require rewriting ChatClient call logic when components depend on the common interfaces.

### 2.1. A JDBC repository is not a Vector Store database

A JDBC memory repository focuses on **the messages within a conversation**: saving, retrieving, and deleting messages by ID. A Vector Store serves **semantic retrieval of relevant data** (such as long-term knowledge or reference documents). Even if both systems share the same PostgreSQL server, the message table and vector indexes are distinct data structures, APIs, and access policies.

## 3. Choosing Maven Dependencies

The example uses a Spring Boot project with a compatible Spring AI version already selected. We use the **Spring AI BOM** to manage versions of Spring AI artifacts. The snippet below focuses on the required dependencies rather than the entire pom.xml file.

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
    <!-- Auto-configures JDBC ChatMemoryRepository -->
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-chat-memory-repository-jdbc</artifactId>
    </dependency>

    <!-- JDBC driver for PostgreSQL -->
    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <scope>runtime</scope>
    </dependency>

    <!-- Example application using OpenAI as ChatModel -->
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>

    <!-- Optional: expose a REST endpoint for hands-on testing -->
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
</dependencies>
~~~

The **spring-ai.version** property must be declared in the properties section or the project's version management mechanism. Choose a Spring AI release documented as compatible with your Spring Boot version; do not mix multiple Spring AI release lines in the same project.

Key points to remember:

- **spring-ai-starter-model-chat-memory-repository-jdbc** is the starter for the JDBC chat memory repository.
- **postgresql** provides the JDBC driver so DataSource can connect to PostgreSQL.
- **spring-ai-starter-model-openai** is only an example for calling a model. If you use Ollama or another provider, swap the model starter and its specific configuration; the JDBC part can remain unchanged.
- The JDBC memory repository starter already brings in the necessary JDBC components; avoid adding duplicate configurations or dependencies when the application already has them.

**Version note:** artifacts, Java packages, and schemas have changed across Spring AI generations. The examples here follow the **ChatMemoryRepository** integration of Spring AI 1.x and later versions that continue supporting this API. Check the documentation for your exact version and the migration notes before upgrading; in particular, 2.x releases include schema structure changes, including message ordering metadata.

## 4. Preparing PostgreSQL for the Learning Environment

You need a running PostgreSQL instance, a database, and an account granted appropriate privileges. On a development machine, you can use a PostgreSQL container. Example Docker Compose file **for local development only**:

~~~yaml
services:
  postgres:
    image: postgres:16
    environment:
      POSTGRES_DB: spring_ai_memory
      POSTGRES_USER: memory_dev
      POSTGRES_PASSWORD: memory_dev_only
    ports:
      - "127.0.0.1:5432:5432"
    volumes:
      - memory_pg_data:/var/lib/postgresql/data

volumes:
  memory_pg_data:
~~~

After saving the Compose configuration in a test directory outside this example, you can start the service with:

~~~bash
docker compose up -d postgres
~~~

The values **memory_dev** and **memory_dev_only** are demo credentials only; do not use them for real data. Binding to **127.0.0.1** restricts the exposed port to the local machine. In real production systems, use a secret manager, private networking, TLS where appropriate, and least-privilege DB accounts.

When Docker Compose runs the application and database as **two services on the same network**, the JDBC hostname will be the service name (such as **postgres**) instead of **localhost**. When the Spring Boot application runs on the host machine, the typical URL is **jdbc:postgresql://localhost:5432/spring_ai_memory**.

## 5. Configuring DataSource and the JDBC Memory Repository

### 5.1. Spring Boot DataSource

Example **application.yml**:

~~~yaml
spring:
  datasource:
    url: ${CHAT_MEMORY_DB_URL:jdbc:postgresql://localhost:5432/spring_ai_memory}
    username: ${CHAT_MEMORY_DB_USER:memory_dev}
    password: ${CHAT_MEMORY_DB_PASSWORD}
    driver-class-name: org.postgresql.Driver

  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: embedded
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
~~~

Explanation of the property groups:

| Property | Role |
|---|---|
| **spring.datasource.url** | JDBC URL, including host, port, and database name |
| **spring.datasource.username** | Database connection username |
| **spring.datasource.password** | Database password, read from environment/secret manager |
| **spring.datasource.driver-class-name** | JDBC driver; can be inferred from the URL when the matching dependency is present |
| **spring.ai.chat.memory.repository.jdbc.initialize-schema** | Table auto-initialization policy for the JDBC memory repository |
| **spring.ai.openai.*** | **AI model** configuration, independent of DB configuration |

**CHAT_MEMORY_DB_PASSWORD** has no default value in the example. You must supply this variable in the runtime environment. Similarly, **OPENAI_API_KEY** and **OPENAI_CHAT_MODEL** belong to the model configuration; if you only verify the repository in code, you do not need to initialize or invoke a real ChatModel.

To avoid committing secrets to version control, **do not store real passwords in application.yml**. Spring Boot can read passwords from environment variables, a secret manager, or an organization-controlled centralized configuration mechanism.

### 5.2. Schema initialization: embedded, always, or never?

The Spring AI JDBC memory repository provides the **spring.ai.chat.memory.repository.jdbc.initialize-schema** property. Three values are commonly supported:

| Value | Meaning | When to use |
|---|---|---|
| **embedded** | Runs schema initialization by default only for supported embedded databases | Suitable for demos with an embedded database |
| **always** | Actively executes schema SQL on application startup | Can be used in controlled dev/test environments |
| **never** | Does not automatically run table creation SQL on startup | Recommended when schema is managed by Flyway/Liquibase or a DBA |

**Common pitfall:** because PostgreSQL is an external database, **embedded** does not mean Spring AI will always create the table automatically. Therefore, the configuration in section 5.1 only illustrates the default value; to practice on a brand-new PostgreSQL database, you must explicitly pick one of the two approaches below.

**Option A — Use automatic initialization in a development environment:**

~~~yaml
spring:
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: always
~~~

With this configuration, the application uses the SQL schema for the detected platform to create the memory table. The DB user needs appropriate DDL privileges. Only use this approach in controlled environments after confirming that re-running schema initialization is safe for the existing database.

**Option B — Manage the schema with migrations in production:**

~~~yaml
spring:
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: never
~~~

When set to **never**, a tool such as Flyway/Liquibase or a DB operations process must create the table before the repository begins writing messages. **Do not hand-write a schema based solely on guessed column names.** Obtain the official SQL for your exact Spring AI version and database dialect, place it in a reviewed migration, and apply it as part of your deployment order.

The official documentation describes the default **SPRING_AI_CHAT_MEMORY** table along with scripts for each database engine. Column definitions, ordering, and metadata depend on the version; upgrading Spring AI may require a migration. For example, the 2.0 upgrade notes mention **sequence_id** for determining message order.

### 5.3. When are schema and platform properties needed?

In addition to **initialize-schema**, Spring AI may support:

~~~properties
spring.ai.chat.memory.repository.jdbc.schema=classpath:org/springframework/ai/chat/memory/repository/jdbc/schema-@@platform@@.sql
# platform is usually inferred automatically; override only if truly needed
# spring.ai.chat.memory.repository.jdbc.platform=postgresql
~~~

**schema** specifies the location of the initialization SQL file; **platform** replaces the **@@platform@@** placeholder when selecting the database-specific script. In standard cases, letting the framework detect the platform is usually simpler than hardcoding it. If you override the schema path, make sure the file actually exists on the classpath of the running version.

Do not confuse these JDBC repository properties with Spring Boot's **spring.sql.init.*** properties; the two groups configure different things and can run initialization independently if both are enabled.

## 6. Separating Configuration by Environment

A real-world setup might use three layers:

~~~text
application.yml             # Shared configuration, avoid secrets
application-local.yml       # Local DB, schema mode for learning
application-prod.yml        # Production DB, schema via migration
~~~

**application.yml** can hold application-specific settings:

~~~yaml
app:
  chat:
    memory:
      max-messages: 20
~~~

This is an **application-defined property**, not a built-in Spring AI key. You can then use **@ConfigurationProperties** to bind the value for MessageWindowChatMemory.

**application-local.yml** (illustration):

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/spring_ai_memory
    username: memory_dev
    password: ${CHAT_MEMORY_DB_PASSWORD}
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: always
~~~

**application-prod.yml** (illustration):

~~~yaml
spring:
  datasource:
    url: ${CHAT_MEMORY_DB_URL}
    username: ${CHAT_MEMORY_DB_USER}
    password: ${CHAT_MEMORY_DB_PASSWORD}
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: never
~~~

In production, add a migration workflow and secret management. Do not allow real passwords or internal connection details to be written to logs.

## 7. Creating ChatMemory Backed by the JDBC Repository

When the JDBC starter and DataSource are configured properly, Spring Boot can auto-configure a bean implementing **ChatMemoryRepository** for JDBC. You can inject this bean into **MessageWindowChatMemory** through its interface.

~~~java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MemoryConfiguration {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(20)
                .build();
    }
}
~~~

Notes:

- **ChatMemoryRepository** is injected from the Spring Context. If the JDBC starter already creates a bean, **do not inadvertently declare an additional InMemoryChatMemoryRepository**.
- **MessageWindowChatMemory** limits the number of most recent messages. JDBC storage enables messages *still within the window* to survive restarts, but it does not turn it into a full transcript archive.
- If multiple ChatMemoryRepository beans exist, you must explicitly specify which bean to use (for example with **@Qualifier** or conditional configuration). Do not assume Spring will automatically pick JDBC.
- The code above hardcodes **20 messages** for simplicity. Applications can read this number from a custom property such as **app.chat.memory.max-messages**.

### 7.1. Attaching to ChatClient via an Advisor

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

**ChatModel** is provided by the model starter. The ChatClient layer does not need to know the JDBC URL, DB password, or memory table name; it only interacts with **ChatMemory**.

### 7.2. Chat service using a conversation ID

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
public class MemoryChatService {

    private final ChatClient chatClient;

    public MemoryChatService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String ask(String conversationId, String message) {
        return chatClient.prompt()
                .user(message)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID,
                        conversationId
                ))
                .call()
                .content();
    }
}
~~~

This example assumes **conversationId** has already been authenticated and authorized before calling the service. In a real system, users must never be allowed to read or append to a conversation ID merely by knowing that ID string.

Attaching **MessageChatMemoryAdvisor** already handles memory integration during the ChatClient call according to that version's contract. If you also manually call **memory.add(...)** for the same turn in the controller/service layer, history may be duplicated. Choose a single place responsible for writing.

## 8. Verifying the Repository Without Calling a Model

To separate testing **connectivity and persistence** from model APIs, you can use an internal component that interacts with **ChatMemory** directly. The example below illustrates a logical check; the Spring Context setup in section 7 must run against a test database.

~~~java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.stereotype.Component;

@Component
public class MemoryStorageProbe {

    private final ChatMemory memory;
    private final ChatMemoryRepository repository;

    public MemoryStorageProbe(
            ChatMemory memory,
            ChatMemoryRepository repository) {
        this.memory = memory;
        this.repository = repository;
    }

    public void writeSample() {
        memory.add("storage-demo-01", List.of(
                new UserMessage("I am learning Spring AI."),
                new AssistantMessage("I can help you.")
        ));
    }

    public void verifySample() {
        var messages = memory.get("storage-demo-01");
        if (messages.size() != 2) {
            throw new IllegalStateException(
                    "Unexpected history size: " + messages.size()
            );
        }

        if (!repository.findConversationIds()
                .contains("storage-demo-01")) {
            throw new IllegalStateException(
                    "Conversation ID not found"
            );
        }
    }
}
~~~

**Do not call writeSample() on every startup when verifying persistence across restarts**. If startup re-writes the sample automatically, you will not be able to distinguish persisted data from newly created data. Run the write operation **once**, fully stop the application, restart it with the **same database and credentials**, and then run only the read/verification step. In a real app, place these two operations in two test-only admin endpoints or two distinct commands/test phases.

### 8.1. Persistence verification scenario

1. Create an empty test database and configure the appropriate schema.
2. Start the application with the JDBC starter; confirm the application creates or finds the memory table.
3. Write two messages with **conversation ID = storage-demo-01**.
4. Read back the ID and messages in the **same process** to confirm writes/reads.
5. **Stop the process**; keep PostgreSQL and its data volume intact.
6. Restart the application using the **same DataSource**, and only read **storage-demo-01**.
7. Verify the messages are still present, in the right order, and not duplicated.

The expected outcome is that data survives the application restart. With **InMemoryChatMemoryRepository**, the same scenario will lose the history once the process terminates, unless you have another persistence mechanism in place.

### 8.2. Inspecting the table in PostgreSQL

If you connect with psql and have read privileges, you can verify the table:

~~~sql
SELECT COUNT(*) FROM SPRING_AI_CHAT_MEMORY;
~~~

The table name and row count should be checked against the **actual schema of the Spring AI version in use**. Row count does not necessarily equal the number of conversation turns: one turn can produce multiple messages, the window policy can evict older messages, and configurations handle tool messages differently.

To inspect exact content for an ID, prefer the **ChatMemory.get(id)** or **ChatMemoryRepository.findByConversationId(id)** API. Do not build application logic that directly depends on internal columns without a clear reason and a stable schema contract.

## 9. Avoiding Common Setup Errors

| Symptom | Possible cause | How to resolve |
|---|---|---|
| **No suitable driver** or driver not found | PostgreSQL JDBC driver not added or missing at runtime | Check Maven dependencies, scope, and classpath |
| **Connection refused** | PostgreSQL not running, wrong hostname/port, container not ready | Verify DB connectivity from the application's actual runtime environment |
| **Authentication failed** | Wrong username/password or insufficient privileges | Check secret and DB user; never log passwords |
| **relation/table does not exist** | Table missing in PostgreSQL; **initialize-schema=embedded/never** did not create it | Run migrations or use **always** in controlled dev |
| **permission denied** | DB user lacks required privileges | Grant table/schema privileges following least privilege |
| **schema mismatch** after upgrade | Old SQL schema does not match new Spring AI version | Review upgrade notes, migrations, and new columns |
| Spring reports multiple **ChatMemoryRepository** beans | Manually declared in-memory bean alongside the JDBC bean | Remove duplicate config or specify the intended bean |
| Runs fine, but data is lost on restart | Still using RAM or switching database/volume on startup | Verify repository bean type, JDBC URL, and volume |
| Two chats share the same history | Conversation ID reused across users | Bind IDs to user/tenant at the API layer |
| Very long prompts despite using JDBC | JDBC is only storage and does not limit tokens | Use MessageWindowChatMemory, measure tokens, and bound inputs |
| Messages stored out of order under concurrent requests | Race condition when reading and writing the same ID | Enforce sequential/synchronized handling per conversation ID |

### 9.1. Ordered diagnostic steps

When the application fails to persist messages, check sequentially: **dependency → DataSource → schema → repository bean → ChatMemory bean → Advisor → conversation ID**. Each layer has distinct failure modes; do not tweak AI model configuration when the root cause is an uncreated JDBC table.

If the DataSource works but ChatMemory still stores only in RAM, inspect the actual bean configuration and dependencies—especially whether a **@Bean InMemoryChatMemoryRepository** remains from earlier experimental code.

## 10. Privacy and Database Access Permissions

Storing conversations long-term increases utility while also increasing the amount of data you must govern. Messages can contain personal information, internal project details, source code, or sensitive data retrieved by tools.

A responsible system should define:

- **User authorization:** before reading or writing a conversation ID, verify that the ID belongs to the authenticated user/tenant. Never treat a client-supplied ID string as proof of ownership.
- **Database user privileges:** grant only the needed **SELECT/INSERT/UPDATE/DELETE** privileges on the required tables; separate the migration user from the runtime application user where appropriate.
- **Transport and backup protection:** consider TLS, encryption at rest, backups, and backup access controls per system policy.
- **Retention and deletion:** distinguish clearing the ChatMemory window from deleting transcripts, audit logs, caches, backups, and Vector Store data if present.
- **Data minimization:** avoid storing secrets/API keys in messages; control SQL logging, request body logging, and tracing so conversation contents are not leaked.
- **Administrative access:** repository methods that list IDs do not filter by user automatically; administrative endpoints must enforce dedicated authorization.

JDBC is purely a storage mechanism. It does not implement authentication, user-level authorization, retention policies, or application-layer encryption on its own.

## 11. Consistency, Performance, and Cost

### 11.1. Concurrency per conversation ID

Two requests processing the same conversation ID concurrently may both read the stale history and then write different sets of messages. Depending on the repository and orchestration, the later write can overwrite updates from the earlier write or reorder messages. **Using JDBC does not automatically make an entire chat turn an atomic transaction from reading history to calling ChatModel and persisting the response**.

For applications requiring strict correctness, consider serializing execution per conversation ID, appropriate versioning/locking mechanisms, idempotency for retries, and testing with concurrent requests. With streaming or tool calls, define when a message or turn is considered complete before persisting.

### 11.2. Managing size and cost

JDBC costs relate to message count, payload size, queries, indexes, connection pools, backups, and storage volume. AI model costs relate to input/output tokens and model calls. These two cost categories must be tracked **separately**.

**MessageWindowChatMemory.maxMessages(20)** caps the number of messages under the window policy; it is not a 20-turn limit and does not guarantee prompts stay under 20 tokens. If a single message contains thousands of lines of code, you still need token measurement, input limits, or summarization.

### 11.3. Operational considerations

| Decision | Impact | Recommendation |
|---|---|---|
| RAM vs. JDBC repository | Whether history survives restarts | Use JDBC when persistence or multiple instances are needed |
| Auto schema init vs. migration | DDL privileges, upgrade control | Dev can use always; production should use migrations and never |
| Message window size | Prompt cost and context length | Measure against real conversation data |
| Connection pool | Latency and DB connection count | Monitor pool usage and size to match load and DB capacity |
| Conversation lifecycle | Storage footprint, deletion, compliance | Design controlled retention and data deletion |
| Concurrent requests | Ordering and lost updates | Test concurrency and apply appropriate synchronization |
| Multiple instances | Data sharing across processes | Point DataSource to the same DB when needed |

## 12. Hands-on Exercises

### Exercise 1 — Set up PostgreSQL for memory

Create the **spring_ai_memory** test database, add the JDBC starter and PostgreSQL driver, and configure **spring.datasource.***. Choose **initialize-schema=always** for local development. Start the application and verify the connection and creation of the memory table.

**Passing criteria:** no driver, connection, or missing-table errors; able to save a message via ChatMemory.

### Exercise 2 — Verify data across a restart

Write two USER–ASSISTANT pairs to **storage-demo-01**. Record the message count and order. Stop the application, restart it while keeping the database/volume intact, and read the conversation back without re-writing the sample.

**Passing criteria:** the same conversation ID returns the persisted history, excluding any messages evicted by the window policy.

### Exercise 3 — Switch from JDBC to RAM and compare

In a separate test environment, replace the JDBC repository with **InMemoryChatMemoryRepository** while keeping how ChatClient uses ChatMemory unchanged. Compare the behavior after a restart.

**Passing criteria:** able to explain why changing the repository does not necessarily change Advisor code, yet fundamentally changes the data lifecycle.

### Exercise 4 — Design a production deployment

Choose **initialize-schema=never**, write a plan to apply the migration matching your Spring AI version before deployment, and specify where DB passwords are stored, DB user privileges, backup schedules, logging rules, and conversation ID authorization checks.

**Passing criteria:** clear answers covering schema creation, schema upgrades, data retention/deletion, and tenant isolation.

### Exercise 5 — Observe contention and cost

Design two concurrent requests targeting the same conversation ID and describe the lost-update risk. Then examine a 30-message conversation with a 10-message window limit, and explain which data remains in active context.

**Passing criteria:** clearly distinguishes JDBC write consistency issues, storage costs, and token costs sent to the model.

## 13. Self-Check Questions

1. How does the JDBC memory repository starter differ in responsibility from a model starter?
2. Why are both the PostgreSQL driver dependency and a DataSource required?
3. What two separate concerns do **spring.datasource.url** and **spring.ai.chat.memory.repository.jdbc.initialize-schema** control?
4. Why might **embedded** not create tables in PostgreSQL?
5. When is **always** acceptable, and when should **never** be used?
6. Why should you avoid guessing Spring AI's SQL schema during an upgrade?
7. Does ChatClient need to know the JDBC URL or memory table name to invoke a model?
8. Why should you avoid declaring both RAM and JDBC repositories simultaneously without explicitly selecting a bean?
9. If the application restarts while PostgreSQL and its volume remain unchanged, what should happen to messages still within the window?
10. Why does JDBC not automatically guarantee conversation ID authorization or eliminate all race conditions?

## 14. Key Takeaways

Setting up JDBC storage for conversation memory requires **the right JDBC memory repository starter**, **the database driver**, **a valid DataSource**, and **a schema matching your Spring AI version**. Once these pieces are working, **MessageWindowChatMemory** can rely on a persistent ChatMemoryRepository; **MessageChatMemoryAdvisor** continues attaching history to ChatClient by conversation ID, while ChatModel retains its separate provider configuration.

Verify reads and writes **before and after restarts**, and distinguish **initialize-schema=always** for experimentation from **never** when using migrations. In real environments, add user/tenant authorization, secret and DB security, retention/deletion policies, concurrent update control, connection pool monitoring, and token budgeting. JDBC makes conversation context persistent, but it does not by itself turn a message window into a full transcript store or a semantic memory system.

### References

- [Spring AI Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): JDBC repository, dialects, schema properties, and ChatMemory examples.
- [Spring AI Reference — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): changes when upgrading Spring AI versions.
- [Spring Boot Reference — SQL Databases](https://docs.spring.io/spring-boot/reference/data/sql.html): JDBC DataSource configuration and database connectivity.
