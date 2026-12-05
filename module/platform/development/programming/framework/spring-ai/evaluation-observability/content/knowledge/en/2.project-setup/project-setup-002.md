# Managing Versions and Dependencies with Spring AI BOM

> **Chapter:** Project Setup
>
> **Module:** SPRING_AI_EVALUATION_OBSERVABILITY — learn to evaluate relevance, fact checking, test RAG/tool calling, and observe metrics, traces, token usage, cost, and latency across prompt, model, and pipeline versions.
>
> **Reference version point:** November 27, 2026. Uses Java 21, Spring Boot 4.2.0, Spring AI 2.1.0. When building a project at another time, check the compatibility matrix in the release documentation again.

## 1. Learning Objectives and Real-World Problem

After this lesson, you will be able to:

1. Explain **BOM (Bill of Materials)**, **dependency management**, **direct dependency**, and **transitive dependency**.
2. Distinguish the roles of the **Spring AI BOM**, **Spring Boot BOM/parent**, build plugins, and Java toolchain.
3. Import the Spring AI BOM in **Maven** and **Gradle**, and add model/vector-store/test dependencies without declaring individual versions.
4. Determine the actually resolved dependency versions, and detect conflicts between the BOM, direct declarations, and third-party libraries.
5. Set up an upgrade workflow, lock the dependency graph, and save a baseline for reliable comparisons of RAG quality, tool calling, metrics, and traces.

**Context:** a team developing a RAG assistant measures relevance and fact checking on a standard 100-question dataset. In run A, the application uses Spring AI 2.1.0; in run B, one module accidentally pulls Spring AI 2.0.x. Results may differ due to APIs, tool handling, SDKs, or instrumentation, yet the team mistakenly blames the prompt. A unified BOM reduces this risk and clarifies **exactly which versions the code ran with**.

## 2. What Is the Spring AI BOM?

The **Spring AI BOM** is a Maven POM with coordinates:

~~~text
org.springframework.ai:spring-ai-bom:2.1.0
~~~

The BOM contains **version constraints/managed versions** for modules in the Spring AI ecosystem. When a project imports the BOM, it can declare:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-openai</artifactId>
</dependency>
~~~

The build tool takes the starter's version from the BOM instead of forcing you to write `<version>2.1.0</version>` on every dependency. The same applies to vector store or test modules managed by the BOM.

### What Does the BOM Do and Not Do?

| Component | Function | Automatically Added to Classpath? |
|---|---|---|
| **Spring AI BOM** | Manages versions published by Spring AI | **No**; importing the BOM alone does not provide a ChatModel/VectorStore |
| **Spring Boot parent/BOM** | Manages versions of Spring Boot, Spring Framework, and Boot-supported infrastructure libraries | **No** if only importing the BOM; the parent also includes plugin/build defaults |
| **Spring AI starter** | Pulls functional modules and auto-configuration related to a provider/integration | **Yes**, when declared in dependencies |
| **Spring AI module** | Provides APIs/implementations, which may require manual bean configuration | **Yes**, when declared directly or through another dependency |
| **Spring Boot Maven/Gradle plugin** | Packages/runs the application and integrates with the build | Does not replace the Spring AI BOM |
| **JDK/toolchain** | Specifies the Java version used to compile/run | Not selected by the Spring AI BOM |

**Key takeaway:** the Spring AI BOM is **BOM-only**. According to official documentation, this BOM only carries version management information, does not declare plugins, and does not directly reference Spring/Spring Boot. Therefore, using Spring AI BOM 2.1.0 **does not automatically upgrade** Spring Boot 4.1 to 4.2.

### Dependency Graph Before and After Importing the BOM

~~~mermaid
flowchart TD
  P["AI Application"] --> B["Spring Boot dependency management<br/>4.2.0"]
  P --> A["Spring AI BOM<br/>2.1.0"]
  A -.-> M["Manages version:<br/>spring-ai-starter-model-openai"]
  A -.-> V["Manages version:<br/>spring-ai-starter-vector-store-pgvector"]
  A -.-> T["Manages version:<br/>spring-ai-test"]
  B -.-> O["Manages version:<br/>Spring Boot Actuator / Micrometer"]
  P --> D["Direct dependencies chosen by the app"]
  D --> M
  D --> O
  D -.-> V
  D -.-> T
~~~

Dashed lines represent **version management**. A library is only actually present in the dependency graph when the project or another dependency requires it. For instance, importing the BOM does not install PGvector, create a database connection, or enable metrics/traces.

## 3. Choosing the Right BOM Line for Spring Boot

As of November 27, 2026, the official Spring AI compatibility matrix is:

| Spring AI BOM | Spring Boot | Minimum Java | When to Use |
|---|---|---|---|
| **2.1.x** (e.g., 2.1.0) | **4.2.x** (e.g., 4.2.0) | **17** | New projects on the 2.1 line |
| **2.0.x** | **4.1.x** | Check requirements of the respective release | Projects maintained on Boot 4.1 |
| **1.1.x** | **3.5.x** | Check requirements of the respective release | Existing projects not yet migrated to Boot 4 |

Java 21 LTS is the practical choice in this lesson, while the minimum requirement for Spring AI **2.1.x is Java 17**. Choose the same release line for the **BOM, starters, APIs used, and test utilities**; do not use 2.1 APIs while forcing a starter back to 2.0.x.

**Release note:** in this lesson, `2.1.0` is a **GA/stable release**, whereas `2.1.1-SNAPSHOT` is an in-development version. Spring AI GA releases are available on **Maven Central** and generally require no extra repository. Only configure snapshot/milestone repositories if you are intentionally testing that branch; do not use snapshots as a long-term evaluation baseline without a dedicated reproducibility process.

Example of a mismatched setup:

~~~text
Spring Boot: 4.1.x
Spring AI BOM: 2.1.0
spring-ai-starter-model-openai: 2.1.0
~~~

The BOM only aligns **the two AI dependencies** with each other; it does not turn the Boot 4.1 + AI 2.1 combination into a supported stack. Upgrade Boot to **4.2.x** or keep Spring AI on the line compatible with Boot 4.1.

## 4. Maven: Using the Spring Boot Parent and Importing the Spring AI BOM

This is the concise, clear approach for a Spring Boot application using Maven.

**pom.xml**

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>ai-quality-lab</artifactId>
    <version>1.0.0-SNAPSHOT</version>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>4.2.0</version>
        <relativePath/>
    </parent>

    <properties>
        <java.version>21</java.version>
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
        <!-- AI provider, version managed by Spring AI BOM -->
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-starter-model-openai</artifactId>
        </dependency>

        <!-- Support for AI application tests -->
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-test</artifactId>
            <scope>test</scope>
        </dependency>

        <!-- Spring Boot metrics infrastructure -->
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-actuator</artifactId>
        </dependency>
        <dependency>
            <groupId>io.micrometer</groupId>
            <artifactId>micrometer-registry-prometheus</artifactId>
            <scope>runtime</scope>
        </dependency>

        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-test</artifactId>
            <scope>test</scope>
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

**How to read the POM:**

1. `<parent>` inherits the dependency and plugin management configuration from **Spring Boot 4.2.0**.
2. `<spring-ai.version>2.1.0</spring-ai.version>` serves as a **single point to change the Spring AI version** for the entire project.
3. `<dependencyManagement>` imports the Spring AI BOM using `<type>pom</type>` and `<scope>import</scope>`; these two elements only have this meaning **inside dependencyManagement**.
4. `<dependencies>` selects the starters, test modules, and infrastructure actually used. Do not write `<version>` on dependencies already managed by the BOM.
5. `spring-ai-test` is in `test` scope so test utilities are not pulled into runtime; Actuator and Prometheus have their versions managed by Spring Boot.

This is a **dependency/build definition**, not an immediately runnable application: calling a model requires adding code that invokes `ChatClient`, the `OPENAI_API_KEY` environment variable, network access, and provider credentials. Getting traces requires adding a tracing starter, exporter, and suitable backend; Actuator/Prometheus alone is not enough.

### Adding PGvector for a RAG Flow

When practice expands to retrieval, add the starter managed by the same BOM:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-vector-store-pgvector</artifactId>
</dependency>
~~~

Adding PGvector also requires **PostgreSQL with the vector extension enabled**, connection configuration, a suitable `EmbeddingModel`, and corresponding schema/index setup. The BOM **does not create the database**, does not guarantee embedding dimensions match the vector column, and does not verify relevance for you.

### Adding Tracing to Observe RAG/Tool Calling

With Spring Boot 4.2, you can add:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-opentelemetry</artifactId>
</dependency>
~~~

Then configure the OTLP exporter, collector/backend, and sampling according to the Spring Boot documentation. The tracing starter version belongs to **Spring Boot management**, not the Spring AI BOM; metrics/spans only appear for operations that are instrumented and actually executed.

## 5. Maven When a Company Has Its Own Parent POM

Maven allows **only one direct parent**. If an application must inherit from an internal corporate parent POM, it cannot also declare `spring-boot-starter-parent` as a second parent. Instead, import **the two appropriate BOMs**:

~~~xml
<!-- Partial example in a POM with a corporate parent -->
<properties>
    <spring-boot.version>4.2.0</spring-boot.version>
    <spring-ai.version>2.1.0</spring-ai.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-dependencies</artifactId>
            <version>${spring-boot.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>${spring-ai.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

In this case, you **do not inherit the build/plugin configuration** of `spring-boot-starter-parent`. You must check compiler, test runner, packaging, and **spring-boot-maven-plugin** versions in the corporate parent or the project's `pluginManagement`. A BOM dependency does not control build plugin versions.

### Maven Multi-Module: Parent vs. Aggregator

Suppose a team has modules `api`, `rag-core`, and `eval-tests`:

~~~text
ai-quality-platform/               (pom; shared parent)
├── pom.xml                         (dependencyManagement imports BOM)
├── api/pom.xml                      (selects model starter)
├── rag-core/pom.xml                 (selects vector store starter)
└── eval-tests/pom.xml               (selects spring-ai-test)
~~~

Submodules only inherit `dependencyManagement` if they **explicitly declare the corresponding parent POM**. Being listed in `<modules>` of an aggregator is **not sufficient to automatically inherit** the BOM.

Example child POM:

~~~xml
<parent>
    <groupId>com.example</groupId>
    <artifactId>ai-quality-platform</artifactId>
    <version>1.0.0-SNAPSHOT</version>
</parent>

<artifactId>rag-core</artifactId>

<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-vector-store-pgvector</artifactId>
    </dependency>
</dependencies>
~~~

When the BOM is properly declared in the parent, child modules do not need to repeat the Spring AI BOM. Avoid having one child module override a Spring AI starter down to 2.0 while other modules use 2.1.

## 6. Gradle: Importing the Spring AI BOM via Native Platform

Gradle has **native BOM support**. In a Spring Boot 4.2 application using the Groovy DSL, you can import both the Boot BOM and Spring AI BOM:

**build.gradle**

~~~groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '4.2.0'
}

group = 'com.example'
version = '1.0.0-SNAPSHOT'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

repositories {
    mavenCentral()
}

def springAiVersion = '2.1.0'

dependencies {
    // Native BOM support: manages Boot and Spring AI dependencies
    implementation platform('org.springframework.boot:spring-boot-dependencies:4.2.0')
    implementation platform("org.springframework.ai:spring-ai-bom:${springAiVersion}")

    implementation 'org.springframework.ai:spring-ai-starter-model-openai'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'

    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
    testImplementation 'org.springframework.ai:spring-ai-test'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}

tasks.named('test') {
    useJUnitPlatform()
}
~~~

**Explanation:**

- The `org.springframework.boot` plugin provides Boot build/packaging tasks; in the **native platform** strategy, declare the **Boot BOM** explicitly to manage dependencies.
- `implementation platform(...)` feeds version recommendations into Gradle dependency resolution; starters remain versionless.
- `testImplementation` brings in dependencies used only for compiling/running tests. Under standard Java plugin configuration, the test classpath inherits `implementation` dependencies.
- `java.toolchain` locks the Java compiler/runtime toolchain needed for the build; use the **Gradle Wrapper** and verify that the Gradle version is compatible with your Boot line.

### Alternative: io.spring.dependency-management

Spring Boot also supports the `io.spring.dependency-management` Gradle plugin. When applied alongside the Spring Boot Gradle plugin, it can automatically import the **Spring Boot BOM** matching the Boot plugin version; you then import the Spring AI BOM inside `dependencyManagement`:

~~~groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '4.2.0'
    id 'io.spring.dependency-management' version '1.1.7'
}

dependencyManagement {
    imports {
        mavenBom 'org.springframework.ai:spring-ai-bom:2.1.0'
    }
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.springframework.ai:spring-ai-starter-model-openai'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
}
~~~

These two examples illustrate **two valid strategies**; within a single module, choose one clear strategy and inspect `dependencyInsight`. Do not combine both approaches into one build and assume every BOM follows the same precedence rules.

### How Do `platform` and `enforcedPlatform` Differ?

| Gradle notation | Meaning | Consequence |
|---|---|---|
| `platform("...:spring-ai-bom:2.1.0")` | Introduces managed versions as **constraints/recommendations** | Another version may be selected due to conflicts or stronger constraints |
| `enforcedPlatform("...:spring-ai-bom:2.1.0")` | Enforces BOM versions more tightly using **strict constraints** | Restricts resolving other versions, can trigger conflicts, and propagates constraints to consumers |

For typical applications, start with **platform** and inspect the resolved graph. `enforcedPlatform` should not be blindly added to a **published library**, because its strict constraints can affect dependency resolution in consuming applications.

**BOM vs. version catalog/lockfile:** a version catalog centralizes dependency coordinates; a BOM participates in version management and resolution; dependency locking records **resolved versions** per configuration. These three mechanisms complement one another rather than replacing each other.

## 7. Actually Selected Versions Live in the Dependency Graph

A project can declare `spring-ai-bom:2.1.0` and still resolve a different library version than expected. Therefore, distinguish between the **requested version** and the **actual resolved version**.

### Direct Dependency vs. Transitive Dependency

~~~text
ai-quality-lab
├── spring-ai-starter-model-openai          (direct)
│   ├── spring-ai-openai                   (transitive)
│   └── ... OpenAI SDK / Spring AI modules (transitive)
├── spring-boot-starter-actuator            (direct)
│   └── ... Micrometer / Boot modules      (transitive)
└── spring-ai-test                          (direct; test scope)
~~~

This is a **conceptual diagram**, not actual `dependency:tree` output. Specific module lists and dependency paths change across releases. `spring-ai-bom` appears in version management, not as a runtime JAR.

### With Maven

~~~bash
# View the entire dependency tree
./mvnw dependency:tree

# Focus only on Spring AI artifacts
./mvnw dependency:tree -Dincludes=org.springframework.ai

# View the effective POM after parent inheritance and BOM imports
./mvnw help:effective-pom -Doutput=target/effective-pom.xml
~~~

When using PowerShell, if the shell parses `-D...` arguments unexpectedly, wrap those arguments in quotes. What matters is **reading the output** and verifying the exact group/artifact/version, rather than relying solely on `BUILD SUCCESS`.

### With Gradle

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-ai-starter-model-openai --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-ai --configuration runtimeClasspath

# Inspect test classpath when needed
./gradlew dependencies --configuration testRuntimeClasspath
~~~

`dependencyInsight` explains **why** Gradle selected a version, including constraint sources, conflict resolution, and requested versions. Save a summary of the resolved graph in CI artifacts alongside the commit/build ID.

### An Example of a Conflict

Suppose a project imports Spring AI BOM **2.1.0** but declares directly:

~~~xml
<!-- Configuration to avoid in controlled experiments -->
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-openai</artifactId>
    <version>2.0.3</version>
</dependency>
~~~

In Maven, a version written directly on a dependency can win over the managed version, causing the project to use starter 2.0.3 alongside other 2.1.x AI modules. This is an example of **dependency drift**: the BOM is present, yet it no longer guarantees all modules are on the same line.

With Gradle `platform`, constraints are recommendations; Gradle can select a different version when the graph contains conflicting versions or constraints. Therefore, **do not extrapolate Maven rules to Gradle**; always inspect the resolved graph with the appropriate tool.

### Multiple BOMs Managing the Same Artifact

When importing multiple BOMs—such as Boot, AI, cloud SDKs, or internal corporate BOMs—you must check **which version wins**. In Maven, among **peer BOM imports managing the same artifact** when the current POM does not override it directly, **the BOM declared first wins**. Managed dependencies declared directly in the current POM have their own precedence. In Gradle, resolution relies on constraints and conflict rules rather than simply letting the first-declared BOM win.

Error-prevention rule: only override when there is a clear compatibility or security requirement, put overrides through review and testing, and never add a manual version to "quick-fix" a dependency error without understanding the root cause.

## 8. Selecting Dependencies by Evaluation/Observability Goal

Not every application needs every starter. Each added adapter can pull in its own SDK, beans, and configuration.

| Need | Selected Dependency/Group | Primary Version Manager | External Requirements |
|---|---|---|---|
| Call OpenAI LLMs | `spring-ai-starter-model-openai` | Spring AI BOM | API key and actual model |
| Use local Ollama | `spring-ai-starter-model-ollama` (substitute/choose intentionally) | Spring AI BOM | Ollama server and downloaded model |
| Retrieve from PGvector | `spring-ai-starter-vector-store-pgvector` | Spring AI BOM | Postgres, extension, embedding/index |
| Write tests/evaluators | `spring-ai-test` in test scope | Spring AI BOM | Dataset, rubric, expected outcome |
| Health and metrics | `spring-boot-starter-actuator` | Spring Boot BOM/parent | Enable appropriate endpoints/export |
| Export Prometheus | `micrometer-registry-prometheus` | Spring Boot BOM/parent | Scrape endpoint and access protection |
| OTLP tracing | `spring-boot-starter-opentelemetry` (Boot 4.2) | Spring Boot BOM/parent | Tracer, sampling, collector/backend |

For **relevance/fact checking**, the BOM only keeps evaluator/test support APIs on the expected release line; measurement quality still depends on the **dataset, scoring criteria, retrieved context, reference answers, and evaluator model**. Do not expect a BOM to make answers more accurate right away.

For **RAG**, aligned dependencies prevent advisor/vector store API mismatches, but do not control embedding quality, chunking, top-k, filters, or index versions. For **tool calling**, the BOM unifies runtime APIs/tool integration, while correctness still requires verifying **input schemas, execution permissions, tool arguments, and failure handling**.

For **observability**, the framework version can alter the **names/semantics of observations, spans, or metrics**, especially when Micrometer, Spring AI, or provider SDKs are upgraded. Token counts may be missing if the provider does not return usage; **cost** requires a per-model pricing table over time and additional calculation. If a dashboard suddenly loses a metric after an upgrade, check dependencies and instrumentation before concluding the AI pipeline stopped working.

## 9. Locking the Environment for Reproducible Experiments

**A BOM is a starting point, not sole proof of reproducibility.** There can be dependencies outside the BOM's scope, transitive upgrades, build plugins, JDKs, native libraries, or external services that do not change in lockstep with the BOM.

### What to Record with Each Evaluation Run

| Group | Fields to Record |
|---|---|
| Source/build | Git commit, runtime JDK, Maven/Gradle Wrapper version, build timestamp/artifact digest |
| Dependency | Spring Boot version, Spring AI BOM version, resolved dependency graph/lockfile |
| Data | Dataset snapshot, ground truth labels, evaluator/rubric version |
| Prompt/model | Prompt template revision, model/provider ID, generation parameters |
| RAG/tool | Embedding model, chunking, vector index/corpus, top-k/filters, tool schemas |
| Observability | Metrics/span conventions, sampling, collector/backend, timeout/retry config |
| Results | Relevance/factuality, tool success, input/output tokens, latency p50/p95, estimated cost |

**Maven:** use the wrapper, pinned release versions, archive the effective POM/dependency tree in CI, and use Maven Enforcer or an equivalent check when dependency convergence control is needed. A `pom.xml` with a BOM can still resolve unexpected dependencies due to overrides or transitive dependencies.

**Gradle:** in addition to the wrapper and BOM, you can enable **dependency locking** when you need reproducible resolved versions:

~~~groovy
// In build.gradle; add intentionally according to team policy
dependencyLocking {
    lockAllConfigurations()
}
~~~

Then generate/update lock state in a version-controlled workflow, for example:

~~~bash
./gradlew dependencies --write-locks
~~~

Commit generated lockfiles to version control, inspect diffs, and do not update lockfiles in the same commit as prompt changes unless that is the experiment's explicit intent. When adding a new Gradle module, ensure that module's configurations have the corresponding BOM/constraints and locking policy.

### CI Verifying Dependencies and Quality

~~~mermaid
flowchart LR
    A["Checkout commit"] --> B["JDK + Wrapper"]
    B --> C["Resolve BOM + dependency graph"]
    C --> D{"Versions valid?"}
    D -->|No| E["Fail build / investigate conflict"]
    D -->|Yes| F["Build + unit/integration tests"]
    F --> G["Run evaluation dataset"]
    G --> H["Collect metrics/traces"]
    H --> I["Save baseline + compare regression"]
~~~

To verify real runtime behavior, you need appropriate integration tests and related services (mock providers, local models, testcontainers, or managed environments). Evaluators that call LLMs are non-deterministic and incur cost; separate **deterministic tests** run on every commit from **costly evaluations** run on a schedule, quota, or dedicated gate.

## 10. Upgrading the Spring AI BOM Safely

Suppose a team upgrades from Spring AI **2.0.x** on Spring Boot **4.1.x** to AI **2.1.0** on Boot **4.2.0**:

1. **Save the pre-upgrade baseline:** dependency graph, dataset, prompt revision, model, vector index, and key metrics.
2. **Read release notes/migration guides:** identify API breaking changes, auto-configuration, memory/tool calling, SDK, and instrumentation changes.
3. **Update the stack in sync:** Boot 4.2.x, Spring AI BOM 2.1.0, supported JDK, and build plugins.
4. **Verify dependency resolution:** ensure no 2.0.x modules remain forced directly; analyze every override.
5. **Verify functionality:** context startup, ChatModel/provider, RAG retrieval, tool invocation, exceptions/retries.
6. **Verify observability:** metrics endpoints, expected meters/spans, sampling, token usage, and export path.
7. **Rerun the dataset** under identical conditions and record results; clearly mark if prompt/model/corpus also changed.

Do not conclude "upgrading the BOM improved relevance" from a single run where multiple variables changed. Controlled comparisons are required to separate platform effects from model/evaluator stochasticity.

### Single-Primary-Variable Change Rule

Suppose you want to evaluate prompt P1 versus P2:

~~~text
Baseline A: Boot 4.2.0 + AI BOM 2.1.0 + model M + corpus C + prompt P1
Compare  B: Boot 4.2.0 + AI BOM 2.1.0 + model M + corpus C + prompt P2
~~~

Change only the prompt so impact can be attributed cleanly. If you also want to upgrade Spring AI, run a separate platform experiment with a changelog first, then test the prompt.

## 11. Common Issues and How to Handle Them

| Symptom | Possible Cause | Check/Resolution |
|---|---|---|
 Imported BOM but missing `ChatModel` | BOM does not create starters; missing model starter or provider config | Check `dependencies`, auto-configuration conditions, credentials |
 Maven reports missing version for artifact | Artifact not managed by any BOM, wrong import scope/type, or parent/child not inheriting | Inspect effective POM; confirm `<type>pom</type>` + `<scope>import</scope>` |
 `NoSuchMethodError`, `ClassNotFoundException` | Mixed incompatible Spring AI/Boot SDK module versions | Run dependency tree/insight, remove off-line version overrides |
 Boot 4.1 + AI BOM 2.1 | Compatibility matrix mismatch between two releases | Choose Boot 4.2.x with AI 2.1 or Boot 4.1.x with AI 2.0.x |
 Gradle resolves differently from BOM expectation | `platform` is only a recommendation; stronger constraint/version exists | Run `dependencyInsight`, check resolution strategy and constraints |
 Corporate Maven parent causes plugin errors | Importing Boot BOM does not manage build plugins | Pin compiler/test/Boot Maven plugin in `pluginManagement` |
 Works in IDE but fails in CI | Different Java runtime/Wrapper/repository | Check JDK path, Wrapper, proxy/mirror, and resolved graph |
 Actuator works but no traces appear | Missing tracing exporter/collector, sampling, or matching request | Verify tracing starter, backend, exporter logs, and spans |
 Metric disappears after upgrade | Instrumentation/semantic convention changed or branch never ran | Compare actual metrics, release notes, sampling, and dashboard mapping |
 RAG quality drops after BOM upgrade | API, index, prompt, model, or data may have changed concurrently | Lock variables, compare baseline, and trace step by step |

### Do Not Fix by Adding Random `version` Tags

If dependency resolution fails, slapping `<version>...</version>` onto each starter or forcing `strictly` in Gradle can mask the root cause. Check first: **Which BOM version is active? Which Boot version? What dependency overrides exist? Which artifact version was actually selected?** Only after identifying the cause should you update the parent/BOM, add exclusions, or apply a controlled override.

## 12. Guided Hands-On Lab

**Objective:** create two valid dependency configurations and one observable conflict scenario.

### Part A — Standard Configuration

1. Create a Maven or Gradle project with Java 21, Boot 4.2.0, and AI BOM 2.1.0 as shown in the examples.
2. Add `spring-ai-starter-model-openai`, Actuator, and `spring-ai-test` (test scope).
3. Run `dependency:tree` or `dependencyInsight`; record Spring AI module versions and key runtime dependencies.
4. Write at least one test that starts the Spring context with suitable provider config; for offline testing, use mocks/test doubles matching the release API.
5. Save the dependency graph check output alongside the commit hash as a baseline.

**Completion criteria:** all Spring AI modules in use belong to the expected 2.1.x line; no older versions are forced unintentionally; build/tests pass in the configured environment.

### Part B — Creating an Intentional Conflict

On a **temporary experiment branch**, add version `2.0.3` directly to `spring-ai-starter-model-openai` in Maven (or an equivalent conflicting explicit version/constraint in Gradle). Check:

- Which BOM version do POM/Gradle still import?
- How do the actual resolved versions of the starter and AI modules change?
- When removing the override, does the dependency graph return to the baseline?
- Why is a standalone `compile` result insufficient to prove compatibility?

**Restore the standard configuration after the exercise** and do not keep an intentionally version-skewed branch in the application baseline.

### Part C — Tying to a Quality Experiment

Create a short manifest alongside evaluation results:

~~~yaml
experiment_id: rag-baseline-v1
java: "21"
spring_boot: "4.2.0"
spring_ai_bom: "2.1.0"
build_tool: "maven-wrapper"
dataset_revision: "qa-set-01"
prompt_revision: "prompt-01"
model_id: "provider-model-version"
embedding_model: "embedding-model-version"
index_revision: "corpus-snapshot-01"
metrics:
  - relevance
  - fact_check_pass_rate
  - tool_success_rate
  - latency_p95
  - input_output_tokens
~~~

The values for `model_id`, `dataset_revision`, and `index_revision` in the manifest are **placeholders for real data**, not verified model names. On a new run, keep fields outside the scope of the change constant and record the differences.

### Self-Check Questions

1. Why is importing `spring-ai-bom` alone not enough to auto-create a `ChatModel`?
2. Why does Spring AI BOM 2.1.0 not guarantee safe execution with Boot 4.1?
3. In Maven, what is the difference between `<dependencyManagement>` and `<dependencies>`?
4. Why can the version declared in Gradle `platform` differ from the final resolved version?
5. If a submodule is listed in `<modules>` without inheriting the parent BOM, what consequence can occur?
6. To compare p95 and fact checking across two upgrades, what conditions besides the BOM must be locked?

**Reference answers:** (1) the BOM manages versions, it does not add dependencies; (2) the matrix requires Boot 4.2; (3) version management differs from declaring actual used dependencies; (4) other conflicts/constraints may exist; (5) the submodule must manage versions itself or inherit the proper parent; (6) lock JDK, provider/model, prompt, dataset, corpus/index, workload, instrumentation, and environment.

## 13. Pre-Adoption Checklist

- [ ] The **Spring AI BOM** version is an intentional release compatible with **Spring Boot**.
- [ ] The BOM is properly imported in Maven `dependencyManagement` or Gradle `platform`/dependency-management plugin.
- [ ] Only necessary starters/modules are declared, letting the BOM manage their default versions.
- [ ] All submodules follow the same version policy; 2.0.x and 2.1.x APIs are not mixed unintentionally.
- [ ] Build plugin versions, JDK, and wrapper are pinned separately.
- [ ] The **resolved dependency graph** is inspected after every BOM/parent change.
- [ ] Test scope, runtime scope, and provider/vector store integrations are clearly separated.
- [ ] Metrics, traces, evaluator datasets, and model configurations are recorded alongside the baseline.
- [ ] Every override and upgrade decision has a documented rationale, review, and regression verification.

## References

1. [Spring AI — Project Setup, 2.1 branch](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/get-started/project-setup.html): Java/Boot requirements, Maven Central, and Spring AI BOM syntax; the snapshot branch page links to the stable **2.1.0** release.
2. [Spring AI — Releases/Compatibility Matrix](https://github.com/spring-projects/spring-ai): matrix for Spring AI 2.1.x ↔ Spring Boot 4.2.x, 2.0.x ↔ 4.1.x, 1.1.x ↔ 3.5.x.
3. [Spring AI — Modules and Starters](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/reference/modules.html): list of Spring AI artifacts in the 2.1 line.
4. [Spring AI — PGvector](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/integrations/vector-stores/pgvector.html): `spring-ai-starter-vector-store-pgvector` starter and prerequisites.
5. [Spring Boot — Managing Dependencies (Gradle)](https://docs.spring.io/spring-boot/gradle-plugin/managing-dependencies.html): importing Boot BOM, `platform`, `enforcedPlatform`, and the dependency-management plugin.
6. [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): BOM imports, dependency mediation, transitive dependencies, and managed version precedence.
7. [Gradle — Platforms](https://docs.gradle.org/current/userguide/platforms.html) and [Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html): native BOM constraints, `platform`/`enforcedPlatform`, and lockfiles.
8. [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/), [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html), [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): verifying metrics/trace signals after adding dependencies.

> **Remember:** The Spring AI BOM **aligns versions across Spring AI modules**. To make evaluations of relevance, fact checking, RAG/tool calling, latency, and cost reproducible, pair the BOM with the **right Spring Boot line, an inspected dependency graph, pinned JDK/build tools, and a complete experiment baseline**.
