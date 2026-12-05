# Reading Documentation and Javadoc for the Exact Version in Use

## 1. Why Does the Same Spring AI Example Work on One Machine and Fail on Another?

Suppose a development team is building a chatbot with conversation memory using `ChatClient`, `MessageChatMemoryAdvisor`, and `ChatMemoryRepository`. One team member copies a Java snippet from the internet, and the IDE reports `Cannot resolve method 'conversationId'`. Another fixes it, the application starts, and when memory is invoked it throws `IllegalArgumentException` because no conversation ID was passed. On staging, a third failure appears: `NoSuchMethodError` in a Spring AI class even though the code compiled.

All three errors can stem from the same root cause: **reading an example written for one version, while building or running a different version**.

In the **SPRING_AI_MEMORY_ADVISORS** module, chapter **Version Compatibility**, the lesson **"Reading Documentation and Javadoc for the Exact Version in Use"** walks through a repeatable process to verify accurately:

1. Which Spring AI / Spring Boot version the project **declares**, **resolves**, and **runs**.
2. Which version the Reference Documentation page displays, and whether it is stable, milestone, or snapshot.
3. Whether the Javadoc matches the exact **class, package, method, parameters, and default values** of the binary in use.
4. Whether the source code at the **release tag** corresponds to the published JAR.
5. Whether memory, advisor, tool loop, Vector Store, and repository examples changed APIs or **behavior** across branches.
6. How to write tests and a checklist before bringing any code snippet from the internet into a real project.

**Context at the time of writing:** As of November 2026, the commonly encountered branches are Spring AI **1.1.x, 2.0.x, and 2.1.x**. This lesson uses examples cross-checked against official Spring AI documentation up to **2.1.0**. Do not assume that a future release will have the same API; learners must re-verify the artifact and Javadoc during practice.

> **Core principle:** *The library version resolved by your build tool* is the source of truth to compare against; the latest website page is only a reference, not proof that your project's code has that API.

## 2. Distinguishing Five "Version" Concepts

| Concept | Example | Answers the Question |
| --- | --- | --- |
| **Declared version** | `spring-ai-bom:2.1.0` in `pom.xml` or Gradle | Which branch does the team intend to use? |
| **Resolved version** | `spring-ai-model:2.1.0` in the dependency tree | Which artifact does the build actually use after BOM import and dependency conflict resolution? |
| **Runtime version** | JAR loaded by the classloader in the deployed artifact | Which bytecode does the container actually execute? |
| **Reference Documentation version** | Header `Spring AI 2.1.0` on docs | Which release are the guide, architecture, and examples describing? |
| **Javadoc / source version** | Javadoc `Spring AI Parent 2.1.0 API`, tag `v2.1.0` | Which release do the method/package signatures and implementation belong to? |

The first three rows **can differ**. For example:

- The project declares BOM 2.1.0, but another dependency declares an explicit version 2.0.x, resulting in a graph with mismatched Spring AI module versions.
- The IDE still caches old dependencies, while CI resolves fresh ones.
- An older Spring Boot fat JAR is deployed after the source code was updated.
- Docs URLs like `/reference/` redirect to the latest version, while the project is still on 1.1.
- Javadoc paths like `/docs/2.1.x/` may point to **the currently published patch**, not every patch ever released.

It is **not enough** to read only `<spring-ai.version>` in the build file. Verify the **dependency graph** and the **deployed artifact**.

## 3. Workflow Diagram for Choosing the Right Source

```mermaid
flowchart TD
    A["Start: example fails / need memory API"] --> B["Identify Maven or Gradle build"]
    B --> C["Read Spring AI BOM + Spring Boot versions"]
    C --> D["Dependency tree / dependencyInsight"]
    D --> E{"All Spring AI modules on same branch?"}
    E -->|"No"| F["Fix BOM/overrides/exclusions and rebuild"]
    E -->|"Yes"| G["Read Reference, verify version banner"]
    G --> H["Open Javadoc for class + Builder + interface"]
    H --> I{"Method/package actually exists?"}
    I -->|"No"| J["Use version-matching API or plan upgrade"]
    I -->|"Yes"| K["Cross-check upgrade notes + release-tag source"]
    K --> L["Compile + deterministic tests + runtime smoke"]
    F --> D
    J --> L
    L --> M["Record evidence: version, link, test result"]
```

This process applies to every question such as:

- "Why does `MessageChatMemoryAdvisor.Builder` not have the method shown in a blog post?"
- "Why is `ChatMemory.CONVERSATION_ID` reported missing?"
- "How do I persist tool calls across multiple turns?"
- "Why did JDBC memory ordering change after upgrading?"
- "Which dependency provides `SessionAdvisors`?"
- "Does the documentation say `order(...)` or `advisorOrder(...)`?"

## 4. Choosing a Compatible Spring AI – Spring Boot Pair

According to the current compatibility table of the Spring AI project:

| Spring AI Branch | Paired Spring Boot Branch | Documentation Guidance |
| --- | --- | --- |
| **1.1.x** | **3.5.x** | Reference 1.1 and Javadoc 1.1.x |
| **2.0.x** | **4.1.x** in the project matrix; Getting Started docs also state support for 4.0.x | Release/upgrade notes 2.0, cross-check specific Javadoc/build |
| **2.1.x** | **4.2.x** | Reference 2.1, Javadoc 2.1.x, Session Memory |

This is a **branch mapping table at the time of writing**, not a guarantee that every patch version is compatible with every other patch version. When upgrading Spring AI, check the corresponding Spring Boot, Java, Spring Framework, starter, and database driver versions.

The Spring AI BOM and Spring Boot BOM serve **different roles**:

- `spring-ai-bom` manages the versions of artifacts belonging to Spring AI.
- The Spring Boot parent POM or `spring-boot-dependencies` BOM manages the Spring Boot ecosystem and many transitive libraries.
- Updating **only** the Spring AI BOM to 2.1.0 while keeping Boot 3.5.x is **not a recommended upgrade plan**.
- Using milestone/snapshot versions may require separate repositories and have changing APIs; do not mix preview releases with GA releases.

Sources: [Spring AI GitHub — README / compatibility](https://github.com/spring-projects/spring-ai), [Spring AI — Getting Started](https://docs.spring.io/spring-ai/reference/getting-started.html), [Upgrading to 2.1.0](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/spring-ai-2-1.html).

## 5. Step One: Reading the BOM and Dependency Tree in Maven

### 5.1. Maven Example for Spring AI 2.1.0

```xml
<properties>
    <java.version>17</java.version>
    <spring-ai.version>2.1.0</spring-ai.version>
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
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>
</dependencies>
```

**This is an illustrative `pom.xml` snippet, not a complete standalone POM**; the project still needs an appropriate Spring Boot parent/BOM (for example Boot 4.2.x with Spring AI 2.1.x) and provider configuration. The Java 17 value here illustrates a baseline; check the requirements of the exact Spring Boot/JDK version you are deploying.

Key rule: once a BOM manages a dependency, you normally **do not specify `<version>` on individual Spring AI starters**. If an intentional override is needed, document the reason, scope, and re-test the entire graph.

### 5.2. Finding the Version Maven Actually Uses

```bash
# Run in YOUR project directory, not this example.
./mvnw dependency:tree -Dincludes=org.springframework.ai

# Inspect the POM after parent inheritance and dependencyManagement import.
./mvnw help:effective-pom

# Check the resolved version for a specific module.
./mvnw dependency:tree -Dincludes=org.springframework.ai:spring-ai-model
```

On Windows with the Maven Wrapper, use `mvnw.cmd` instead of `./mvnw`; if the project has no wrapper, use the appropriate `mvn` command. In multi-module projects, run inside the right application module or select it with `-pl`; do not inspect the dependency tree of a different module and infer the server's runtime classpath.

Example **illustrative** output:

```text
org.springframework.ai:spring-ai-starter-model-openai:jar:2.1.0
  \- org.springframework.ai:spring-ai-openai:jar:2.1.0
  \- org.springframework.ai:spring-ai-model:jar:2.1.0
```

The goal is not for every artifact name to match those exact three lines (real trees are more complex), but that **the resolved versions of all Spring AI modules belong to the branch you intend to use**.

### 5.3. What If the POM Declares 2.1.0, Yet Runtime Still Uses 2.0.x?

Check in order:

1. Does any Spring AI dependency declare an **explicit** version in another submodule?
2. Does another parent/BOM manage or override the same artifact?
3. Does a transitive dependency pull in an older Spring AI module?
4. Do CI and the IDE resolve from the same settings/mirror, repositories, profiles, and locked/cached artifacts?
5. Does the deployed artifact match the version just built?

**Do not use `-U` / wipe the entire cache as a knee-jerk first reaction.** Inspect the graph and provenance first, then decide on a controlled cache refresh.

## 6. Step One with Gradle: platform and dependencyInsight

Groovy DSL `build.gradle` example:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '4.2.0'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation platform(
        'org.springframework.ai:spring-ai-bom:2.1.0')
    implementation 'org.springframework.ai:spring-ai-starter-model-openai'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
```

This is an **example for the Spring AI 2.1.x branch**, not an instruction to change versions in every project; check your repository's Java/Boot plugins, dependency management, and Gradle wrapper rules.

Inspect the graph:

```bash
./gradlew dependencies --configuration runtimeClasspath

./gradlew dependencyInsight \
    --dependency spring-ai-model \
    --configuration runtimeClasspath

./gradlew dependencyInsight \
    --dependency spring-ai-session-advisor \
    --configuration runtimeClasspath
```

On Windows, use `gradlew.bat` and put the `dependencyInsight` command on **a single line** or use valid PowerShell/cmd line continuation; the `\` character above is for Unix shell line continuation. Check both `compileClasspath` and `runtimeClasspath` if you suspect a compile/runtime version mismatch.

### Reading `dependencyInsight`

- `Selected by rule` / `By constraint` / `By conflict resolution` shows where Gradle picked the version from.
- If the graph shows one Spring AI module at 2.0.x while others are at 2.1.x, do not start by arbitrarily changing imports.
- `implementation platform(...)` applies version constraints from the BOM, but explicit dependencies, `force`, or other constraints can still affect the graph.
- In multi-project builds, run `:my-app:dependencyInsight ...` or target the runtime application module, not just the root project.

### Pinning Versions in Reproducible Builds

Beyond the BOM, you can use Gradle dependency locking, version catalogs, and CI validation. Specifically, **do not** put a `2.1.1-SNAPSHOT` dependency into production just because the reference docs currently show newer code. Snapshots can change without changing the version string.

## 7. Step Two: Selecting the Right Reference Documentation Page

### 7.1. Reference Is Not Javadoc

**Reference Documentation** explains architecture, use cases, configuration, behavior, and feature limitations. For example, the Chat Memory page covers:

- The difference between a memory window and full chat history.
- `MessageChatMemoryAdvisor` adding history as typed messages.
- `VectorStoreChatMemoryAdvisor` injecting semantic memories into system text.
- How `conversationId` is passed per request.
- Which message types a repository can persist.

**Javadoc** answers Java-signature questions: which package a class belongs to, what builders/methods/constants exist, parameter and return types, and `@Deprecated` since which version.

**Upgrade Notes** explain why an API changed, its impact, and how to migrate.

**Release notes / GitHub tags** add release status, bug fixes, implementations, and corresponding commits.

To fix a concrete bug, you often need **all four**. Reading only a blog post or the "latest" docs is not enough.

### 7.2. Key Links and How to Verify Headers

| Source | Starting Point | Must Verify Yourself |
| --- | --- | --- |
| Latest Reference | https://docs.spring.io/spring-ai/reference/ | Actual header; it may switch to a new release |
| 1.1 Branch Reference | https://docs.spring.io/spring-ai/reference/1.1/index.html | Selected 1.1.x release header |
| 2.0 Branch Reference | https://docs.spring.io/spring-ai/reference/2.0/index.html | **Do not trust the URL alone:** inspect the actual header/milestone |
| 2.1 Reference | Select stable 2.1.0 from the version selector on Reference | Is the header 2.1.0 or a SNAPSHOT? |
| Javadoc 1.1.x | https://docs.spring.io/spring-ai/docs/1.1.x/api/ | "Spring AI Parent" header and published patch |
| Javadoc 2.1.x | https://docs.spring.io/spring-ai/docs/2.1.x/api/ | Specific class header, signatures, and `Since` |
| Upgrade Notes | https://docs.spring.io/spring-ai/reference/upgrade-notes.html | Year/branch of change and entry context |
| Release tags | https://github.com/spring-projects/spring-ai/tags | Which tag corresponds to the artifact in use? |

**Verified trap example:** At the time of writing, `/reference/2.0/index.html` can display the header `Spring AI 2.0.0-RC2` even though the navigation selector lists 2.0.2 as stable. Likewise, `/reference/2.1-SNAPSHOT/` has the header `2.1.1-SNAPSHOT`, **not** 2.1.0 GA. Therefore, after opening a link you must read the **header and any "still in development" banner**, not just the URL slug.

**Rule when docs mismatch:** Use the Javadoc of the matching artifact/patch and **release-tag source** to decide API signatures; use the closest Reference within the same branch to understand semantics, while noting any differences. Do not modify your build to chase an RC/SNAPSHOT page when the project runs GA.

### 7.3. Reading Stable, Preview, and Snapshot Labels

| Label | Meaning | Proper Usage |
| --- | --- | --- |
| **GA/stable** (`2.1.0`) | Stable released artifact | Default for production systems, per support policy |
| **RC/Milestone** (`2.1.0-RC1`) | Pre-GA preview; APIs may still change | Use only when intentionally evaluating; do not assume GA API is identical |
| **SNAPSHOT** (`2.1.1-SNAPSHOT`) | Unfrozen development build under the same version string | Only for roadmap reference or pinned artifact/commit experiments |
| **x branch** (`1.1.x`, `2.1.x`) | Alias to the currently published patch in the branch | Must verify the exact patch and resolved JAR |
| **latest/current** | Time-shifting alias | Good for exploration, insufficient as sole source when fixing legacy bugs |

## 8. Step Three: Reading Javadoc from Package to Method

A Javadoc URL typically has this structure:

```text
https://docs.spring.io/spring-ai/docs/<version>/api/
    org/springframework/ai/chat/client/advisor/
    MessageChatMemoryAdvisor.html

.../MessageChatMemoryAdvisor.Builder.html
```

Read in order:

1. **Header/version**: `Spring AI Parent 1.1.8 API` or `2.1.0 API`?
2. **Package**: copy the exact `package org.springframework.ai....`; identical class names in different packages can cause wrong imports.
3. **Declaration**: `class`, `interface`, `final`, extends/implements?
4. **Since/Deprecated**: introduced in which version, is there `forRemoval` or a replacement?
5. **Nested Class Summary**: is the builder a nested class or a separate class?
6. **Method Summary and Details**: what overloads exist, `String` or `PromptTemplate` parameter, returns builder or value?
7. **Inherited methods**: a method may come from an interface/superclass; check the supertype's Javadoc page too.
8. **Behavioral model**: Javadoc states the contract, not necessarily all side effects — check Reference/source/tests when it matters.

### A Concrete Javadoc Example

In [Javadoc `MessageChatMemoryAdvisor` 1.1.x](https://docs.spring.io/spring-ai/docs/1.1.x/api/org/springframework/ai/chat/client/advisor/MessageChatMemoryAdvisor.html), the header displays `Spring AI Parent 1.1.8 API`. In [Builder 2.1.x](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/advisor/MessageChatMemoryAdvisor.Builder.html), the method list includes `build()`, `order(int)`, `scheduler(Scheduler)`; **there is no `conversationId(String)`**.

Correct conclusion:

- With **artifact 2.1.0**, do not call `.conversationId("abc")` on the builder.
- You must pass the ID in the **request advisor context** when using this API.
- If you find an old example with `.conversationId(...)`, verify **the exact signature and release of that example**. Upgrade notes state this method was removed in 2.0; some older examples or docs using aliases may not reflect the resolved patch.
- Do not assume **every** 1.1.x patch has the same builder based solely on a blog post: even the current 1.1.x Javadoc requires checking the patch header.

Notably: **`@Deprecated` does not mean a method immediately ceases to exist**. It may still compile and run in the current version while scheduled for removal. Conversely, a **removed** method usually fails compilation immediately.

## 9. Real API Change Example: Conversation ID Between 1.1 and 2.0

Spring AI 2.0 Upgrade Notes record:

- `ChatMemory.DEFAULT_CONVERSATION_ID` was removed.
- `MessageChatMemoryAdvisor` and `VectorStoreChatMemoryAdvisor` **require** `ChatMemory.CONVERSATION_ID` on every request; missing ID throws `IllegalArgumentException`.
- Builder method `.conversationId(String)` for setting a default ID was removed.
- `BaseChatMemoryAdvisor.getConversationId(context, default)` changed to a method taking only context.

Code following the **Spring AI 2.0.x approach**:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build())
        .build();

String answer = client.prompt()
        .user("Explain conversation memory")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID,
                authorizedConversationId))
        .call()
        .content();
```

`chatModel`, `chatMemory`, and `authorizedConversationId` are application dependencies/parameters; **the ID must have its ownership verified by the server**, not a shared default. This snippet illustrates **how to call the API**, not a complete Java class with full bean/security configuration.

Code you should NOT copy to Spring AI 2.0+:

```java
// WRONG on versions where the method/constant was removed.
var memoryAdvisor = MessageChatMemoryAdvisor.builder(chatMemory)
        .conversationId("default")
        .build();

String id = ChatMemory.DEFAULT_CONVERSATION_ID;
```

**How to read the error:** If the compiler reports `cannot find symbol: method conversationId(java.lang.String)`, cross-check `MessageChatMemoryAdvisor.Builder` in the resolved JAR; do not add extra libraries just to "recreate" a removed method. If it compiles but calling `.call()` without `ChatMemory.CONVERSATION_ID` fails at runtime, that is a **request contract precondition** — unrelated to whether you use JDBC or InMemory.

## 10. Real Architectural Change Example: Chat Memory → Session Memory 2.1

In Spring AI 2.1.0, `ChatMemory`, `MessageWindowChatMemory`, `ChatMemoryRepository`, `MessageChatMemoryAdvisor`, and the built-in Chat Memory repositories were **deprecated**, scheduled for removal in **3.0.0**. `VectorStoreChatMemoryAdvisor` is **not** in that deprecated group.

### Old Way: Chat Memory 1.1.x/2.0.x

```java
ChatMemory memory = MessageWindowChatMemory.builder()
        .maxMessages(10)
        .build();

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build())
        .build();

String answer = client.prompt()
        .user(question)
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, authorizedId))
        .call()
        .content();
```

### New Direction: Session Memory 2.1.0+

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                SessionAdvisors.builder(sessionService).build())
        .build();

String answer = client.prompt()
        .user(question)
        .advisors(SessionAdvisors.session(authorizedSessionId))
        .call()
        .content();
```

`sessionService` must be configured from an appropriate `SessionRepository` (for example, the JDBC Session starter in Spring AI 2.1). Session Memory stores an **append-only event log** and materializes an **active view**, rather than simply renaming `ChatMemoryRepository`.

| Old Component | Equivalent in Purpose on 2.1 | Notes |
| --- | --- | --- |
| `MessageChatMemoryAdvisor.builder(memory)` | `SessionAdvisors.builder(sessionService).build()` | Two session advisors jointly manage turns and memory |
| `ChatMemory.CONVERSATION_ID` | `MemoryAdvisor.CONVERSATION_ID` or `SessionAdvisors.session(id)` | Compatible key value, but does not authorize access automatically |
| `MessageWindowChatMemory.maxMessages(n)` | Event filter/window/compaction | **Not** simply replacing `maxMessages` with one new field |
| `ChatMemory.get/add/clear` | `SessionService` active messages / append / delete | Log semantics differ from snapshot semantics |
| `JdbcChatMemoryRepository` | `JdbcSessionRepository` | Different tables and migrations |

**Do not conclude "deprecated = runtime error".** The legacy Chat Memory API still works in Spring AI 2.1.0, though you should plan migration based on product lifespan. If an application runs 2.0.x, a `SessionAdvisors` example is a **different version's API**, not an import you should try to patch around.

And **do not** swap starters and expect old history to appear automatically: `JdbcSessionRepository` does not automatically read the `SPRING_AI_CHAT_MEMORY` table. You must design data migration, test replay, verify authorization, and prepare backups and rollback.

## 11. Behavioral Changes That Javadoc Signatures Do Not Reveal

Learners often focus on "does the code compile?" while overlooking **behavioral compatibility**. Real examples include:

| Aspect | Change Across Branches | Mandatory Test |
| --- | --- | --- |
| `conversationId` | Required per call from 2.0 onward for memory advisors | Call without ID must fail; valid IDs must stay isolated |
| Advisor order | Spring AI 2.0 adjusted default memory order to `HIGHEST_PRECEDENCE + 200` | Observe prompt/chain order; verify before/after |
| `ToolCallingAdvisor` | 2.0 moved tool loop into an advisor; default order `+300` | Inspect history inside and outside the tool loop |
| Tool transcript | With memory outside the tool loop, usually only user and final assistant are saved | Query repository after tools; do not infer from round-two prompt |
| `MessageWindowChatMemory` | Trims by message while preserving **turn boundaries** | Test window/roles, especially with multiple tool messages |
| JDBC ordering | 2.0 added `sequence_id` alongside timestamp | Schema migration and test consecutive rapid messages |
| Mongo ordering | 2.0 fixed results from reverse order to chronological | Remove old `Collections.reverse` workarounds if present |
| `ChatOptions` in ChatClient | 2.0 changed conventions to accept builders for `.options(...)` | Check overloads and builders in Javadoc |
| `PromptChatMemoryAdvisor` | Removed in 2.0; use `MessageChatMemoryAdvisor` | Compile and compare roles/text in prompt |
| `MessagePart` | 2.1 added ordered content/parts for messages | Test tool/media/reasoning parts and equality |
| Session Memory | 2.1 introduced event log, active view, and session advisors | Test lifecycle, tool replay, repository contract |

**JDBC example:** A database-backed app may compile/start fine after upgrading Spring AI, yet an old schema lacking `sequence_id` will cause queries or inserts to fail. This is **schema compatibility**, not a Javadoc issue. Check upgrade notes, schema scripts, Flyway/Liquibase migrations, and row ordering before deploying.

**MongoDB example:** If an app previously called `Collections.reverse(...)` because an older version returned newest-to-oldest, once the repository is fixed to return oldest-to-newest, that workaround will **reverse the history again**. You cannot detect this bug simply by calling a method of the same name.

## 12. Advisor Order and Tool Loop: Checking Version-Specific Docs

Spring AI 2.0+ puts `ToolCallingAdvisor` into the advisor chain. In common 2.0/2.1 setups:

```text
MessageChatMemoryAdvisor: HIGHEST_PRECEDENCE + 200
ToolCallingAdvisor:       HIGHEST_PRECEDENCE + 300
```

An advisor with a **smaller order runs on the outer ring**; with the default order, the Memory Advisor sits outside the tool loop:

```mermaid
sequenceDiagram
    participant U as User
    participant M as MemoryAdvisor +200
    participant T as ToolCallingAdvisor +300
    participant L as ChatModel
    participant X as Tool
    U->>M: New turn + conversationId
    M->>M: Load history once
    M->>T: Forward prompt
    T->>L: Model round 1
    L-->>T: Tool call
    T->>X: Execute
    X-->>T: Tool result
    T->>L: Model round 2 (internal history)
    L-->>T: Assistant final
    T-->>M: Final response
    M->>M: Save user + final assistant
    M-->>U: Answer
```

If you move the memory advisor **inside** the tool loop, it can store tool messages, but it requires configuration to avoid duplicating prompts between internal history and memory. The API, builder method names, auto-registration, and repository support level **must be cross-checked against the exact patch's Javadoc**.

A specific example of **not trusting old blogs**:

- Some documentation describes a builder method `.advisorOrder(...)`.
- The `MessageChatMemoryAdvisor.Builder` Javadoc in Spring AI **2.1.0** shows `.order(int)`.
- **Only use method names actually provided by the Javadoc of the artifact in use.** Read the surrounding upgrade notes for context instead of ignoring this discrepancy.

For project code using 2.1.0:

```java
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.core.Ordered;

var innerAdvisor = MessageChatMemoryAdvisor.builder(chatMemory)
        .order(Ordered.HIGHEST_PRECEDENCE + 400)
        .build();
```

This is only **part of the configuration**; ensuring accurate history inside the tool loop also requires controlling `ToolCallingAdvisor`, auto-registration, and repository tool-message support. **Do not** treat `.order(+400)` as a "silver bullet" without integration tests.

## 13. VectorStoreChatMemoryAdvisor: Builder Templates Differ Across Versions

`VectorStoreChatMemoryAdvisor` stores/retrieves memories via vectors and injects memory into system prompt text. It differs from `MessageChatMemoryAdvisor` in prompt construction, role/order preservation, and embedding cost.

In Spring AI **2.1.0** Javadoc, the builder resides in package:

```text
org.springframework.ai.chat.client.advisor.vectorstore
    .VectorStoreChatMemoryAdvisor
```

The Javadoc lists:

```java
VectorStoreChatMemoryAdvisor.builder(vectorStore)
        .defaultTopK(4)
        .systemPromptTemplate(memoryTemplate)
        .build();
```

Here `memoryTemplate` is a `PromptTemplate` with required placeholders `{instructions}` and `{long_term_memory}` in 2.1.0. If you encounter a blog suggesting `promptTemplate(...)` or `withTopK(...)`, **do not trust it blindly** without checking the Builder's method summary for your exact version.

Verification path:

1. Open [Javadoc VectorStoreChatMemoryAdvisor.Builder 2.1.x](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/advisor/vectorstore/VectorStoreChatMemoryAdvisor.Builder.html).
2. Confirm package, `systemPromptTemplate(PromptTemplate)`, and `defaultTopK(int)`.
3. Open Reference 2.1 for memory entry format, XML escaping, and placeholders.
4. Check the resolved version of `spring-ai-vector-store-advisor`, not just `spring-ai-model`.
5. Write tests for the template + `conversationId` metadata filter and tenant ownership; compiling code does **not** prove data-leak prevention.

## 14. Distinguishing Compile, Linkage, and Behavioral Errors

| Symptom | Primary Suspected Cause | How to Verify |
| --- | --- | --- |
| `Cannot resolve symbol SessionAdvisors` | Project is not on 2.1 yet or lacks `spring-ai-session-advisor` | Dependency tree, Javadoc `Since=2.1.0`, right starter |
| `Cannot find symbol conversationId(...)` | Current version's Builder lacks that method | Builder Javadoc of exact JAR, upgrade notes |
| `ClassNotFoundException` or `NoClassDefFoundError` | Class missing from runtime classpath or moved module | Runtime dependency graph, packaged JAR, import/package |
| `NoSuchMethodError` | Compiled against API with method, but runtime loaded class without matching signature | Compare compile/runtime dependency versions, duplicate JARs, deployment |
| `NoSuchFieldError` | Field/constant mismatches runtime binary | Field Javadoc, binary signatures, dependency conflicts |
| `IllegalArgumentException: conversationId missing` | Request omitted required key, even though class/method exist | Trace advisor context on each call |
| `UnsatisfiedDependencyException` | Starter/bean condition or Boot–AI mismatch | Auto-config report, dependency graph, and starter docs |
| `SQL column sequence_id not found` | JDBC schema not migrated for Spring AI 2.0+ | Schema catalog, Flyway/Liquibase, upgrade notes |
| Tool transcript missing | Memory outside tool loop or repository does not store tool types | Order, prompt round capture, repository readback |
| Model reads history out of order | Legacy workaround, backend/order changed | Test exact roles/order on the new repository |
| Duplicate prompts in one turn | Manual history + duplicate advisor loading or multiple tool rounds | Capture prompts, count advisor executions and request IDs |

**`NoSuchMethodError` should not be "fixed" by immediately editing Java statements** if the source already compiled. It is usually a **runtime binary incompatibility**: identify the actual JAR loaded from the classpath/container.

### Finding the Actual Binary Class (Before Editing Code)

In a Java project where debugging is permitted, you can inspect where the class is loaded from:

```java
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;

public final class SpringAiBinaryProbe {

    public static void main(String[] args) {
        Class<?> type = MessageChatMemoryAdvisor.class;
        var source = type.getProtectionDomain().getCodeSource();

        System.out.println("Class: " + type.getName());
        System.out.println("Loaded from: " +
                (source == null ? "unknown" : source.getLocation()));

        Package pkg = type.getPackage();
        String version = pkg == null
                ? null : pkg.getImplementationVersion();
        System.out.println("Manifest version: " + version);
    }
}
```

**Note:** `getImplementationVersion()` may return `null` if the JAR/manifest does not provide that attribute. Do not treat `null` as an error. `getCodeSource()` and paths may not fully reflect nested JARs/classloaders across all deployment styles; combine this with build artifact listings and the dependency graph.

If you need to inspect signatures in a resolved JAR, the JDK `javap` tool can help:

```bash
# Replace path-to-exact-jar.jar with the exact resolved JAR.
javap -classpath path-to-exact-jar.jar \
  'org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor$Builder'
```

**Do not use "current" Javadoc output to override `javap` of the actual JAR running.** If `javap` shows a method is absent, the code must use the version-appropriate API or you must perform a planned artifact upgrade.

## 15. Checklist When Reading an Online Example

Suppose you find a snippet:

```java
ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build())
        .build();
```

This snippet may be compatible across multiple versions, yet it is **still not ready for production**. Fill out a provenance table:

| Question | How to Verify | Evidence to Keep |
| --- | --- | --- |
| Which version was the example written for? | URL header, commit/tag in the article | Exact link and verification date |
| Which version does the project run? | BOM, Maven/Gradle resolved graph | Actual module versions |
| Which package holds the class? | Javadoc class declaration | Fully qualified class name |
| Does the Builder have this method? | Nested Builder Javadoc and `javap` | Method signature |
| Is a conversation ID required? | Reference + upgrade notes | Request precondition |
| Did the default order change? | Javadoc/Reference/tool loop docs | Expected advisor chain |
| Which message types does the repository store? | Repository docs + round-trip tests | Backend support matrix |
| Is a data migration needed? | Upgrade Notes, schema scripts | Migration plan |
| Is the error at compile time or runtime? | Build log, loaded JAR | Error class and root cause |
| Are security/isolation correct? | Cross-tenant and tool auth tests | Test results, using no real user data |

Do not infer "the API is present, so the feature is automatically enabled." Having `MessageChatMemoryAdvisor` on the classpath does not mean the app attached the advisor to `ChatClient`; having `JdbcChatMemoryRepository` does not mean schema/indexes were migrated; having `SessionAdvisors` does not mean legacy data automatically moved to Session.

## 16. Verifying via Compilation and LLM-Independent Tests

After choosing the right API, verify across three layers:

### 16.1. Compile-Time Signature Verification

Example for **Spring AI 2.0.x**:

```java
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;

public final class MemoryAdvisorApiCheck {

    public static MessageChatMemoryAdvisor build(ChatMemory memory) {
        return MessageChatMemoryAdvisor.builder(memory).build();
    }
}
```

Compiling code verifies that **the classes/methods exist on the compile classpath**; it does **not** guarantee runtime loads the exact same JAR. For `SessionAdvisors`, create a separate compile test only on a 2.1.x module; do not use it as an import source for 1.1/2.0 projects.

### 16.2. Testing the Conversation ID Contract

With `ChatClient` and `MessageChatMemoryAdvisor` on Spring AI 2.0+, a simple test using a mocked `ChatModel`:

```java
package com.example.versionchecks;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.prompt.Prompt;

class ConversationIdContractTest {

    @Test
    void requiresConversationIdOnEachCall() {
        ChatModel model = mock(ChatModel.class);
        when(model.call(any(Prompt.class))).thenReturn(
                ChatResponse.builder()
                        .generations(List.of(
                                new Generation(new AssistantMessage("OK"))))
                        .build());

        ChatMemory memory = MessageWindowChatMemory.builder().build();
        ChatClient client = ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();

        assertThrows(IllegalArgumentException.class, () ->
                client.prompt().user("Hello").call().content());
    }
}
```

**Scope:** This test uses APIs from 2.0.x onward and does not apply retroactively to all 1.1.x versions. It tests the mandatory precondition; you should add a positive test passing a valid `ChatMemory.CONVERSATION_ID` and a test ensuring two conversation keys do not mix history.

### 16.3. Testing Behavior with Tools, Databases, and Streaming

After basic compilation/unit tests, run product-relevant tests:

- Single turn without tools → repository contains the exact user/final assistant messages.
- Single turn with tools → verify **how many model rounds** occur and **which message types are actually saved** given the advisor order.
- JDBC schema upgraded from 1.x to 2.0 → `sequence_id` exists, role ordering is correct, and timestamp metadata does not unexpectedly break equality assertions.
- Two conversation IDs belonging to two different users → zero cross-tenant leaks.
- `.stream()` completion, error, or cancellation → never claim the final assistant response was persisted without verifying it.
- With 2.1 Session Memory → inspect active messages, event log, tool replay, and repository version; test real data migration.

**Do not use stochastic LLM replies as your sole assertion.** Capture the prompt sent to the model, read back from the repository, and count model invocations; behavior tests should remain reproducible when switching providers.

## 17. Zero-Data-Loss Version Upgrade Workflow

### Hypothetical Scenario

An application currently runs:

```text
Spring Boot 3.5.x
Spring AI 1.1.x
ChatMemory + MessageChatMemoryAdvisor
JdbcChatMemoryRepository (storing multiple conversation IDs)
```

The team wants to upgrade to Spring AI 2.1.x with Session Memory and Spring Boot 4.2.x.

Do not treat this as a single "bump the version number in POM" action; break it into stages:

1. **Capture baseline:** Record resolved dependencies, schema/indexes, message/conversation counts, and role/window/tool behavior tests.
2. **Read 1.1 → 2.0 upgrade notes:** Look for removed `PromptChatMemoryAdvisor`, mandatory `conversationId`, `ToolCallingAdvisor`, and `sequence_id`.
3. **Read 2.0 → 2.1 upgrade notes:** Look for Session Memory, deprecations, `MessagePart`, builders/properties, and Spring Boot 4.2.
4. **Build a dependency matrix:** Spring AI BOM, Boot parent/plugin, model providers, vector starters, JDBC drivers, and test dependencies must align.
5. **Run compile/unit tests on the upgrade branch:** Update imports and builder methods according to the exact version's Javadoc.
6. **Execute schema and data migration:** JDBC Chat Memory → Session JDBC do not share tables. Run on a clone, verify order/role/tool types, and keep backups/rollback ready.
7. **Run combined behavioral tests:** tool loop, streaming, concurrency, cross-tenant isolation, retention, and token budgets.
8. **Canary:** Compare read/write latency, error rate, prompt tokens, correctness, and dropped/duplicated turns.
9. **Controlled cutover:** Only roll out to production after both new data and new APIs are verified.

A short diagram:

```mermaid
flowchart LR
    A["1.1.x + Boot 3.5"] --> B["Read 2.0 upgrade: API + sequence_id"]
    B --> C["2.0.x + Boot 4.1: run tests"]
    C --> D["Read 2.1 upgrade: Session + MessagePart"]
    D --> E["2.1.x + Boot 4.2: migration"]
    E --> F["Contract tests + canary"]
    F --> G["Cutover / rollback-ready"]
```

**Consideration:** You do not necessarily have to **deploy an intermediate 2.0 release to production** if the team can test and migrate sequentially on an upgrade branch, but you must read and address **both sets of breaking changes**. Jumping straight from 1.1 → 2.1 with just a single BOM bump easily misses latent bugs.

## 18. Quick Lookup Matrix for Hands-On Practice

| ID | Question / Error | First Page to Read | Next Evidence |
| --- | --- | --- | --- |
| V01 | Is `ChatMemory.CONVERSATION_ID` required? | Branch-matching Chat Memory Reference | 2.0 Upgrade Notes and missing-ID test |
| V02 | `conversationId(...)` fails to compile | Patch-matching Builder Javadoc | Dependency tree, removed APIs |
| V03 | Where is `PromptChatMemoryAdvisor`? | 2.0 Upgrade Notes | 1.x Javadoc and replacement |
| V04 | `SessionAdvisors` not found | 2.1 Javadoc, Session Reference | BOM, `spring-ai-session-advisor` dependency |
| V05 | Unsure between `.order` and `.advisorOrder` | Exact Builder Javadoc | `javap` on the resolved JAR |
| V06 | Tool calls saved differently | Version-specific Tool Calling Loop | Prompt capture, repository/tool tests |
| V07 | JDBC reports missing `sequence_id` | 2.0 Upgrade Notes | Schema migration + SQL catalog |
| V08 | MongoDB history is reversed | 2.0 Upgrade Notes | Repository round-trip test |
| V09 | `VectorStoreChatMemoryAdvisor` missing template method | vectorstore Builder Javadoc | Module version / required placeholders |
| V10 | `getText()` is no longer sufficient for messages | 2.1 MessagePart Upgrade Notes | Ordered parts/media/tool tests |
| V11 | `NoSuchMethodError` in production | Dependency tree + runtime classpath | Loaded code source, `javap` |
| V12 | `NoClassDefFoundError` after upgrading starter | Modules/Starters Reference | Runtime classpath / auto-config report |
| V13 | History disappeared after switching to Session JDBC | Migrating to Session Memory | Inspect old/new tables and data migration |
| V14 | Memory context is too long | Version-matching Chat Memory/Session Memory | Window/compaction, token usage |
| V15 | Two users share the same conversation ID | Memory API + authorization architecture | ACL tests before calling memory/model |
| V16 | Snapshot or Javadoc differs from blog | Patch Javadoc / release tag | API contract test and discrepancy log |

### Exercise 1 — Identify Versions from the Build

In a sample Maven/Gradle project, record the Spring Boot version, Spring AI BOM version, actual version of `spring-ai-model`, and advisor module version. Record the exact commands/evidence, distinguishing **declared** vs. **resolved** versions.

### Exercise 2 — Compare Two Javadocs

Open the `MessageChatMemoryAdvisor.Builder` Javadoc for 1.1.x and 2.1.x. Record the version header, package, method summary, `order(int)` method, and presence/absence of `conversationId(String)` on the currently published patches. Cross-check 2.0 Upgrade Notes and explain why **you should not draw conclusions solely from a URL containing "x"**.

### Exercise 3 — Write a Missing Conversation ID Test

On Spring AI 2.0.x/2.1.0, use a mocked `ChatModel`, `MessageChatMemoryAdvisor`, and `ChatClient`. Test that a request missing `ChatMemory.CONVERSATION_ID` throws an error; test that a request with an authorized key succeeds.

### Exercise 4 — Spot Behavioral Changes

Read the upgrade notes on JDBC `sequence_id` and MongoDB ordering. Create a fixture with multiple user/assistant messages and verify roles/order after reloading. Explain why "the code compiles" is not enough to confirm a successful migration.

### Exercise 5 — Distinguish Chat Memory Snapshots from Session Event Logs

On Spring AI 2.1.0, wire `SessionAdvisors` into a sample app and record a turn with a read-only tool call. Compare the event log/active view with the legacy `MessageWindowChatMemory`. Demonstrate that data migration and separate ACL checks are required, not just swapping classes.

## 19. Final Checklist and Reference Links

### 10-Point Checklist Before Copying an Example

- [ ] Identified **declared, resolved, and runtime Spring AI versions**.
- [ ] Identified **Spring Boot version**, compatibility mapping, and dependency management.
- [ ] Opened Reference for the right branch and **read the header**, not just the URL.
- [ ] Distinguished GA/RC/Milestone/SNAPSHOT and `current`/`x` aliases.
- [ ] Opened Javadoc for the relevant **class, nested Builder, interface, and package**.
- [ ] Compared method signatures/overloads/`Since`/`Deprecated` against the JAR in use.
- [ ] Read upgrade notes for **every intermediate version step**.
- [ ] Checked advisor order, repository capabilities, conversation ID, and tool loop.
- [ ] Tested compilation, request preconditions, history isolation, DB schema, and runtime.
- [ ] Recorded **source + version + check date + test results** so others can reproduce.

### Official Documentation to Continue

1. [Spring AI Reference — current](https://docs.spring.io/spring-ai/reference/): pick the right release in the version selector; **read the header** before using.
2. [Spring AI Reference — 1.1](https://docs.spring.io/spring-ai/reference/1.1/index.html): API examples on the 1.1 branch and corresponding documentation.
3. [Spring AI Reference — 2.0](https://docs.spring.io/spring-ai/reference/2.0/index.html): note that branch URLs may display an RC banner; cross-check Javadoc/patch.
4. [Spring AI — Getting Started and BOM](https://docs.spring.io/spring-ai/reference/getting-started.html): dependency management and repositories for GA/snapshot.
5. [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): breaking changes for `conversationId`, advisors, tool loop, Mongo/JDBC, Session.
6. [Spring AI — Upgrading to 2.1.0](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/spring-ai-2-1.html): Spring Boot 4.2, `MessagePart`, deprecations, and Session Memory; check the banner to avoid confusing snapshot with GA.
7. [Spring AI — Migrating to Session Memory](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/session-memory.html): old/new API mapping and note on separate tables.
8. [Javadoc `MessageChatMemoryAdvisor` — 1.1.x](https://docs.spring.io/spring-ai/docs/1.1.x/api/org/springframework/ai/chat/client/advisor/MessageChatMemoryAdvisor.html): class and Builder signatures per patch.
9. [Javadoc `MessageChatMemoryAdvisor.Builder` — 2.1.x](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/advisor/MessageChatMemoryAdvisor.Builder.html): `order(int)`, `scheduler(Scheduler)`, `build()`.
10. [Javadoc `VectorStoreChatMemoryAdvisor.Builder` — 2.1.x](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/advisor/vectorstore/VectorStoreChatMemoryAdvisor.Builder.html): `systemPromptTemplate(PromptTemplate)` and `defaultTopK(int)`.
11. [Javadoc `SessionAdvisors` — 2.1.x](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/session/advisor/SessionAdvisors.html): class with `Since: 2.1.0` and session configuration.
12. [Spring AI GitHub — Tags](https://github.com/spring-projects/spring-ai/tags): inspect source at release tags; do not use the `main` branch as sole proof for older releases.

**Conclusion:** Learning Spring AI Memory Advisors sustainably requires reading the exact **version of your build and binaries**, not just the version of a guide page. Only when Reference, Javadoc, upgrade notes, and the dependency tree all point to the same release do you have solid grounds for deciding API names, packages, advisor configuration, repository contracts, and upgrade strategies. Finish with **behavioral testing**, because changes such as the tool loop, message ordering, and database schema cannot be detected through Java signatures alone.
