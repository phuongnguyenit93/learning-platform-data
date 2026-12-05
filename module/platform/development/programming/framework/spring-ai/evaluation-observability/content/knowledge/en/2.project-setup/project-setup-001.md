# Choosing Compatible Java, Spring Boot, and Spring AI Versions

> **Chapter:** Project Setup
>
> **Scope:** Spring AI Evaluation & Observability — preparing the environment to evaluate relevance, fact checking, RAG/tool calling flows, and collect metrics, traces, token usage, cost, and latency per prompt/model/pipeline version.
> **Version reference point:** November 27, 2026. When starting a project after this date, cross-check the official release documentation.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why **Java, Spring Boot, and Spring AI must be selected as a combined stack**, even when the project compiles successfully.
2. Choose an appropriate version combination for a new project, a project currently on Spring Boot 4.1, and a project maintained on Spring Boot 3.5.
3. Manage versions using **Spring Boot dependency management** and **Spring AI BOM**, while understanding the responsibility boundaries of each.
4. Set up Maven or Gradle, a model starter, Actuator, Micrometer, and tracing to build a foundation for observing AI requests.
5. Verify **build, startup, model calls, and observability signals**, and record the versions as a baseline for quality evaluations.

### Running Scenario

A team is building a chatbot that answers questions based on internal documents. The team wants to compare two prompts, two models, and two RAG retrieval approaches. Each run needs to measure context-based accuracy, relevance, token counts, latency, and tool calling errors. If today's build uses one set of dependencies and tomorrow's automatically pulls another, the team can easily mistake compatibility issues or instrumentation changes for model quality improvements or regressions.

Therefore, **selecting and locking the version stack is the first step of a reproducible experiment**.

## 2. Three Compatibility Layers to Control

| Layer | Function | What to Verify | Symptoms When Chosen Incorrectly |
|---|---|---|---|
| **Java/JDK** | Compiler, JVM, and language/runtime APIs | Minimum JDK version of Spring Boot/Spring AI, actual runtime JDK, Maven/Gradle toolchain | **UnsupportedClassVersionError**, toolchain or bytecode errors |
| **Spring Boot** | Spring Framework, bean auto-configuration, starters, lifecycle, Actuator, dependency management | Spring Boot line supported by Spring AI; compatibility with Gradle/Maven; starters compatible with Boot 4 | **NoSuchMethodError**, **ClassNotFoundException**, auto-configuration failures |
| **Spring AI** | ChatClient, model/vector-store adapters, advisors, evaluation, tool calling, and AI observations | Spring AI line corresponding to Boot; BOM and modules all on the same line; API changes across major/minor releases | Unable to create ChatModel, runtime errors in advisor/tool, missing or changed metrics/spans |

Compatibility has multiple levels:

- **Compilable**: source code and dependencies resolve successfully.
- **Bootable**: Spring context creates all required beans without auto-configuration conflicts.
- **Functionally working**: able to call the model, retrieve data, and execute tools; tests confirm the results.
- **Observable**: metrics/traces reflect the key steps of a request without leaking sensitive data.
- **Reproducible**: rerunning with the same source code, configuration, dependencies, dataset, and model yields reliable comparisons.

You should not rely on a single successful **mvn package** or **gradle build** run as the sole proof for all five levels above.

## 3. Choosing the Version Matrix

As of November 27, 2026, the stable Spring AI lines and corresponding Spring Boot versions can be selected as follows:

| Scenario | Recommended Java | Spring Boot | Spring AI | Decision |
|---|---|---|---|---|
| **New project for evaluation/observability** | **21 LTS** | **4.2.0** | **2.1.0** | **Primary reference stack for this lesson** |
| Project currently on Boot 4.1 line | 17 or 21; prefer 21 if environment permits | **4.1.x**, such as **4.1.3** | **2.0.x**, such as **2.0.3** | Stay on the same line or upgrade Boot 4.2 + AI 2.1 together |
| Existing project on Boot 3.5 line | 17 or 21 | **3.5.x**, such as **3.5.16** | **1.1.x** | Maintain to minimize changes; upgrading to Boot 4/AI 2 requires a migration plan |

**Why choose Java 21?** Spring AI 2.1 and Spring Boot 4.2 require **Java 17 or higher**; Java 21 is a convenient LTS choice for many teams and operational tools. Java 17 remains valid as a baseline. Newer JDKs may be supported by Boot, but you must also check third-party libraries, plugins, and the deployment environment; do not assume "newer JDK means more compatible."

**Important constraints:**

- **Spring AI 2.1.x** uses **Spring Boot 4.2.x**. Do not pair Spring AI 2.1 with Boot 4.1 simply because both share major version 4.
- **Spring AI 2.0.x** belongs to the **Spring Boot 4.1.x** line according to the project's current matrix; some older documentation pages may describe Boot 4.0.x support. When information differs, prioritize the release matrix for the exact branch and release notes you are using.
- **Spring AI 1.1.x** uses **Spring Boot 3.5.x**. Do not backport Boot 4 guide snippets (for example, starter names or certain tracing properties) to this branch without verifying them.
- **SNAPSHOT**, **M** (milestone), and **RC** (release candidate) builds are meant for testing features. For a reproducible baseline, prefer **GA** releases and explicitly pinned patch versions.

Spring AI documentation also states that Spring AI 2.1.0 was released on **November 20, 2026** on top of **Spring Boot 4.2**; Spring Boot 4.2.0 was released on **November 19, 2026**. Thus, the stack in the first row is a well-founded choice at the time of writing.

### Decision Flow

~~~mermaid
flowchart TD
    A["Start AI project"] --> B{"Maintaining Boot 3.5?"}
    B -->|Yes| C["Choose Spring AI 1.1.x<br/>Keep Boot 3.5.x"]
    B -->|No| D{"Pinned to Boot 4.1?"}
    D -->|Yes| E["Choose Spring AI 2.0.x<br/>Keep Boot 4.1.x"]
    D -->|No| F["Choose Boot 4.2.x<br/>Spring AI 2.1.x"]
    C --> G["Choose supported JDK"]
    E --> G
    F --> G
    G --> H["Lock BOM, plugins, toolchain"]
    H --> I["Build + start + verify metrics/traces"]
    I --> J["Record baseline for evaluation"]
~~~

It is not necessary to upgrade every legacy application immediately. A major Spring Boot/Spring AI upgrade can bring changes across Spring Framework, Jakarta/Jackson, auto-configuration, memory APIs, or tool calling. Separating platform upgrades from prompt/model changes into **two separately measured changes** will help attribute root causes accurately.

## 4. Spring Boot Dependency Management and Spring AI BOM

A **BOM (Bill of Materials)** is a version management set for a group of dependencies. Instead of specifying an explicit version on every Spring AI starter, a project declares one BOM and lets the dependency resolver pick module versions that have been tested together.

The two management levels have distinct roles:

| Component | Manages | Do Not Expect It To |
|---|---|---|
| Spring Boot parent POM or **spring-boot-dependencies** BOM | Core Spring dependencies, Micrometer, Jackson, testing, and many infrastructure libraries | Automatically select the right Spring AI release for your application |
| **org.springframework.ai:spring-ai-bom** | Versions of modules/starters within the Spring AI ecosystem | Automatically upgrade Spring Boot from 4.1 to 4.2, or change your JDK/Gradle |
| Java toolchain and Maven/Gradle plugins | Compiler JDK version, packaging/build execution process | Guarantee runtime compatibility across all third-party integrations |

Within a single project branch, keep **one consistent Spring AI BOM version**. Do not hardcode 2.0.x for a model starter while using 2.1.x for a vector-store starter without a specific reason and thorough testing. Some failures arise not in source code compilation, but in bytecode method calls or bean structure changes between two release lines.

**A practical rule:** set the **Spring Boot** version in the Spring Boot parent/plugin, the **Spring AI** version in the BOM, and the JDK in the toolchain. Let starter versions be managed automatically, and only override them when truly necessary and after verifying the impact.

## 5. Sample Setup with Maven

The following example uses **Java 21 + Spring Boot 4.2.0 + Spring AI 2.1.0**, adding a simple web endpoint and the dependencies needed to observe AI calls. The sample uses OpenAI as the provider to illustrate dependencies; you can swap in Ollama or another suitable provider without changing the version matrix principles.

**pom.xml**

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>ai-evaluation-lab</artifactId>
    <version>0.0.1-SNAPSHOT</version>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>4.2.0</version>
        <relativePath/>
    </parent>

    <properties>
        <java.version>21</java.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.springframework.ai</groupId>
                <artifactId>spring-ai-bom</artifactId>
                <version>2.1.0</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <dependencies>
        <!-- Test REST endpoint -->
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-webmvc</artifactId>
        </dependency>

        <!-- AI model starter; replace according to your chosen provider -->
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-starter-model-openai</artifactId>
        </dependency>

        <!-- Health, metrics, observations -->
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-actuator</artifactId>
        </dependency>

        <!-- Export Prometheus metrics -->
        <dependency>
            <groupId>io.micrometer</groupId>
            <artifactId>micrometer-registry-prometheus</artifactId>
        </dependency>

        <!-- Traces via OpenTelemetry/OTLP; requires a collector to receive data -->
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-opentelemetry</artifactId>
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

**Configuration breakdown:**

1. **spring-boot-starter-parent:4.2.0** pins the Spring Boot line for the Maven build, plugins, and Boot dependency management.
2. **java.version = 21** standardizes the compilation Java level; the runtime JDK still needs to be verified in CI/containers.
3. **spring-ai-bom:2.1.0** sets the versions for Spring AI modules; do not add a standalone version to **spring-ai-starter-model-openai**.
4. **spring-boot-starter-actuator** provides the metrics/health infrastructure. **micrometer-registry-prometheus** allows exporting metrics via the Prometheus endpoint when exposed.
5. **spring-boot-starter-opentelemetry** enables tracing based on Micrometer Tracing/OpenTelemetry and Spring Boot 4's OTLP export configuration. To view spans, you need a tracing collection backend (OpenTelemetry Collector/Jaeger/Tempo or an equivalent service).

Spring AI can emit observations for ChatClient, ChatModel, Advisors, tool calling, and VectorStore when the corresponding component is actually invoked. **Adding Actuator does not mean observable traces are already being generated in a backend**: you need a tracer, export configuration, sampling, and actual running requests.

### Why use a different starter in Spring Boot 4?

Spring Boot 4 reorganizes several modules/starters. For Spring MVC, the example above uses **spring-boot-starter-webmvc**. When porting an old configuration snippet from Boot 3 to Boot 4, check the current starter names rather than just changing the version number in the parent.

### When are RAG or evaluation modules needed?

This lesson only selects a **runnable and measurable dependency foundation**. When studying retrieval, add the corresponding vector store starter (e.g., PostgreSQL/PGvector, Redis, Qdrant, etc.) according to the Spring AI 2.1 documentation. When studying relevance or fact checking, use the evaluation API and test dependencies suited for the locked release. There is no need to put every provider or vector store on the classpath during the version selection step; each added integration introduces beans and its own conflict risks.

## 6. Equivalent Setup with Gradle

With Gradle, use a **Java toolchain** so developer machines and CI do not depend on whatever random JDK an IDE happens to point to. The **build.gradle** example below uses **Gradle native platform** to import both the Spring Boot BOM and the Spring AI BOM:

~~~groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '4.2.0'
}

group = 'com.example'
version = '0.0.1-SNAPSHOT'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

repositories {
    mavenCentral()
}

dependencies {
    implementation platform('org.springframework.boot:spring-boot-dependencies:4.2.0')
    implementation platform('org.springframework.ai:spring-ai-bom:2.1.0')

    implementation 'org.springframework.boot:spring-boot-starter-webmvc'
    implementation 'org.springframework.ai:spring-ai-starter-model-openai'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    implementation 'org.springframework.boot:spring-boot-starter-opentelemetry'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}

tasks.named('test') {
    useJUnitPlatform()
}
~~~

Notes:

- Spring Boot 4.2 supports **Gradle 8.14+ in the 8.x line** and **Gradle 9.x** according to system requirements documentation; use the **Gradle Wrapper** so the project and CI run the same Gradle version.
- This is one way to import BOMs using **Gradle native platform**. If the project uses the **io.spring.dependency-management** plugin, choose one clear dependency management strategy and check **dependencyInsight** to avoid hard-to-spot overrides.
- **implementation platform(...)** applies version constraints across the dependency graph. When splitting into Gradle subprojects, you must declare BOMs/constraints for those modules or configure proper inheritance; a BOM in project A does not automatically manage project B.

### Maven or Gradle?

Choose the tool your team already uses reliably with a wrapper and a clear CI workflow. For AI quality evaluation, the most important factor is not the name of the build tool, but the ability to **reproduce the exact dependency graph, JDK, tests, and instrumentation** across runs.

## 7. Minimal Runtime Configuration for AI Observability

The following **src/main/resources/application.yml** example works with the Spring Boot 4.2/Spring AI 2.1 stack. Specify the API key via an environment variable; the sample model can be changed based on your account/provider.

~~~yaml
spring:
  application:
    name: ai-evaluation-lab
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL:gpt-4.1-mini}
    chat:
      client:
        observations:
          log-prompt: false
          log-completion: false

management:
  endpoints:
    web:
      exposure:
        include: "health,info,metrics,prometheus"
  tracing:
    sampling:
      probability: 1.0   # Only recommended for test environments
  opentelemetry:
    tracing:
      export:
        otlp:
          endpoint: ${OTEL_TRACES_URL:http://localhost:4318/v1/traces}
~~~

**Key points to understand:**

- **spring.ai.openai.api-key** is a secret; store it in environment variables or a secrets manager, and never commit real values into tests, source code, or logs.
- **sampling.probability: 1.0** ensures all traces are captured in a low-traffic lab environment. Production environments must tune sampling based on volume and cost; by default, Spring Boot does not necessarily sample at 100%.
- **OTEL_TRACES_URL** is the OTLP HTTP endpoint of an actual collector/backend. If no collector is running yet, metrics may work while traces do not appear on the dashboard, and the exporter may log connection errors.
- **log-prompt/log-completion: false** prevents proactively adding full chat contents into observations. Beyond Spring AI settings, you must control logging in provider SDKs, gateways, and observability tools.
- **exposure** should only be opened in development environments or on appropriate administrative networks. The metrics/prometheus endpoints can expose operational information.

### Minimal Test Endpoint

~~~java
package com.example.aievaluationlab;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@SpringBootApplication
public class AiEvaluationLabApplication {
    public static void main(String[] args) {
        SpringApplication.run(AiEvaluationLabApplication.class, args);
    }
}

record QuestionRequest(String question) {}

@RestController
@RequestMapping("/api")
class QuestionController {
    private final ChatClient chatClient;

    QuestionController(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    @PostMapping("/ask")
    String ask(@RequestBody QuestionRequest request) {
        return chatClient.prompt()
                .user(request.question())
                .call()
                .content();
    }
}
~~~

In this example, **ChatClient.Builder** is auto-configured when a suitable **ChatModel** from a starter is present. With multiple ChatModels registered, you must explicitly select the bean according to your project configuration; errors here may be unrelated to version compatibility.

This endpoint is for **verifying infrastructure**, not yet for measuring accuracy or testing RAG. To score relevance/factuality, you need a question dataset, reference contexts, scoring criteria, and the corresponding retrieval/tool pipeline.

## 8. Verifying the Stack: From JDK to Traces

Run these steps sequentially on a development machine and at least one clean CI environment.

### Step 1 — Check the tools actually running

~~~bash
java -version
./mvnw -version
# If using Gradle:
./gradlew --version
~~~

In PowerShell on Windows, you can use **mvnw.cmd** or **gradlew.bat** instead of the Unix scripts. Verify that the output shows **Java 21**, the expected Maven/Gradle Wrapper, and the correct JVM path. The **java -version** command in a terminal may differ from the Java SDK used by your IDE.

### Step 2 — Confirm the dependency graph and BOM

~~~bash
./mvnw dependency:tree
./mvnw help:effective-pom

# Or with Gradle:
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-ai --configuration runtimeClasspath
~~~

When reading the output, cross-check:

- Spring Boot artifacts belong to the **4.2.x** line.
- Spring AI starters/modules belong to the **2.1.x** line (in this lesson's example, **2.1.0**).
- No unintended Spring AI **1.x/2.0.x** modules are pulled in transitively.
- No Spring Framework/Jackson/Micrometer versions are manually overridden unintentionally.
- The project does not merely build from a local cache while CI fails to fetch artifacts from Maven Central.

Maven's **help:effective-pom** and Gradle's **dependencies/dependencyInsight** are tools for inspecting dependency resolution; they do not replace running the application.

### Step 3 — Build and run minimal tests

~~~bash
./mvnw clean verify
./mvnw spring-boot:run

# Or Gradle:
./gradlew clean test bootRun
~~~

In a real project, run **test** and **bootRun** as separate commands to see clearly which errors occur during build versus startup. Without a valid API key, the OpenAI call will not succeed; provider authentication errors should be distinguished from Spring context or dependency errors.

### Step 4 — Check health, a real request, and metrics

~~~bash
curl http://localhost:8080/actuator/health

curl -X POST http://localhost:8080/api/ask \
  -H "Content-Type: application/json" \
  -d '{"question":"Please answer briefly: what is RAG?"}'

curl http://localhost:8080/actuator/metrics
curl http://localhost:8080/actuator/prometheus
~~~

If the model returns a successful response, inspect the metrics after the request finishes. Spring AI observation names may include:

| Component | Representative Observation/Metric | Purpose |
|---|---|---|
| ChatClient | **spring.ai.chat.client** / **gen_ai_chat_client_operation_...** series | Time spent passing through the client/advisor pipeline |
| ChatModel | **gen_ai.client.operation** | Model provider call duration, provider/model tags |
| Token usage | **gen_ai.client.token.usage** | Input/output/total tokens reported by the provider |
| Tool calling | **spring.ai.tool** | Which tool was called, success/error status, and duration |
| VectorStore | **db.vector.client.operation** | Vector store query/add/upsert/delete latency |

**Reading tip:** observation names in code/Actuator may differ from time series names after Prometheus normalization (for example, dots become underscores, with suffixes like **_seconds_count**). Metrics only appear when the corresponding flow actually executes; sending a plain chat request will not produce vector query or tool calling metrics.

### Step 5 — View the end-to-end trace

When the OTLP collector/backend is running, send a **/api/ask** request and inspect its trace along with its correlation ID:

~~~text
HTTP POST /api/ask
  └─ ChatClient request
      ├─ Advisor(s), if any
      ├─ VectorStore query, if running RAG
      ├─ ChatModel invocation
      └─ Tool execution, if the model requests a tool call
~~~

This diagram illustrates the **target flow**; the actual span tree depends on the API used, synchronous/asynchronous execution, provider, starter, and instrumentation version. If child spans are missing, check sampling, context propagation, exporter configuration, and whether that code branch actually ran.

With tracing, the key question is not merely "do we have a trace?" but "can we attribute time to the exact step?" This is the basis for distinguishing slowness caused by retrieval, the model, tools, or internal overhead.

## 9. How Does the Version Stack Affect Evaluation and Observability?

Spring AI Evaluation & Observability involves two distinct groups of signals:

**Output quality (evaluation):**

- **Relevance**: is the answer relevant to the question and retrieved context?
- **Fact checking / groundedness**: are the claims supported by the source documents?
- **RAG flow correctness**: are the right documents retrieved, are metadata/filters accurate, and is sufficient information extracted?
- **Tool calling correctness**: is the right tool invoked with valid arguments, proper error handling, and permission boundaries?

**Operations (observability):**

- **Latency**: end-to-end and per-step duration; **p50/p95/p99** distributions with sufficient sample size.
- **Tokens/cost**: input/output tokens, cached tokens if reported by the provider, unit pricing per model and timestamp.
- **Reliability**: error rates, timeouts, retries, vector DB and external tool failures.
- **Traces**: linking the request with advisors, retriever, model, tools, and related services.

The version stack can affect **both**:

| Change | Potential Impact | How to Control |
|---|---|---|
| Upgrading Spring AI 2.0 → 2.1 | APIs/sessions/tool calling, instrumentation, or response metadata may change | Read upgrade notes; rerun regression on the same dataset, prompt, and model |
| Upgrading Spring Boot | Changes to auto-configuration, Micrometer/tracing/exporters | Inspect dependency graph, endpoints, spans, and dashboards |
| Changing JDK | Garbage collection, runtime performance, thread scheduling may change | Record actual JDK; compare latency in equivalent environments |
| Changing model or generation settings | Quality, token usage, and latency change | Pin model ID/version when possible, along with temperature and token limits |
| Changing embedding/vector store | Retrieval quality, top-k results, and latency change | Pin embedding model, dimensions, corpus/chunking, and index version |

**In particular:** a "200 OK" response does not prove the answer is correct. Metrics and traces show the execution path and performance; an **evaluation dataset and scoring criteria** are what measure quality. Conversely, good relevance results do not prove the pipeline meets latency/cost targets.

### Baseline Record Template for a Run

| Information Group | Example Record |
|---|---|
 Platform | JDK **21**, Spring Boot **4.2.0**, Spring AI **2.1.0**, Maven/Gradle Wrapper version |
 Source | Git commit, build configuration version, and artifact/container digest |
 Experiment | Dataset version, evaluator/rubric version, prompt template revision |
 Model | Provider, model ID, generation parameters, run date, API configuration |
 RAG/tool | Embedding model, vector index/corpus snapshot, top-k, filters, tool schema revision |
 Observability | Sampling rate, collector/backend version, metric names, and retention |
 Results | Relevance, fact-check pass rate, tool success rate, latency p50/p95, tokens/request, estimated cost |

Do not attach **user IDs, sensitive questions, or full prompt text** to low-cardinality metric labels. If traces/logs contain context or model content, access permissions and retention must be controlled. Token usage is the **token count returned by the provider or supported measurement**; cost requires an additional calculation using per-model pricing and cannot be inferred automatically from latency alone.

## 10. Common Errors and Troubleshooting

| Symptom | Likely Cause | Resolution |
|---|---|---|
 **UnsupportedClassVersionError** | Runtime JVM has a lower bytecode level than the build target | Check **java -version** in IDE, CI, Docker, and runtime; standardize JDK/toolchain |
 **NoSuchMethodError** or **NoClassDefFoundError** | Runtime mixes versions of Spring Framework, Boot, AI, or transitive libraries | Inspect Maven dependency tree/Gradle dependencyInsight; remove unintended overrides |
 Missing **ChatClient.Builder** or ChatModel bean | Missing starter, misconfigured provider, or multiple model beans present | Verify the exact starter, auto-configuration conditions, and API settings |
 Legacy starter code fails to start | Guide snippet written for Spring AI 1.0/Boot 3 | Cross-check current starter names; e.g., **spring-ai-starter-model-openai** |
 **/actuator/prometheus** returns 404 | Missing registry or endpoint not exposed | Check Actuator, **micrometer-registry-prometheus**, and exposure configuration |
 Metrics exist but no traces appear | Missing tracing starter/collector, sampling, or wrong OTLP endpoint | Check **spring-boot-starter-opentelemetry**, exporter, and collector |
 Missing token, tool, or vector metrics | Provider does not return usage or code never hit that branch | Trigger a qualifying request; check model integration and documentation version |
 Metrics spike unexpectedly after upgrade | Instrumentation, meter names, or units/tags changed | Compare semantic conventions, dashboards, and before/after numbers on the same workload |
 Unusual shift in quality results | Prompt/model/corpus changed alongside dependencies | Check baseline manifest; isolate each factor and rerun the standard dataset |

### A Diagnostic Example

Suppose a team replaces Spring AI 2.0.3 with 2.1.0 while keeping Boot 4.1.3. Maven may still resolve dependencies, yet bean or method errors appear at startup. The right approach is to **consult the compatibility matrix and upgrade Boot to 4.2.x in sync with AI 2.1.x**, then re-verify the dependency graph and a real request. You should not conclude that a new prompt "made the chatbot slow" while the infrastructure is on an unsupported combination.

## 11. Selection Workflow for Real Projects

1. **Define goals:** greenfield or maintenance; whether you need RAG, evaluation, tool calling, tracing, Prometheus, or just prototyping.
2. **Choose the Spring AI line based on Boot:** use the official table for the exact release; if keeping Boot 3.5, choose AI 1.1.x; for new projects, use AI 2.1/Boot 4.2 as of this writing.
3. **Lock JDK/toolchain:** prefer Java 21 for labs; verify the CI/container JDK and supported build tool versions.
4. **Declare BOM and starters:** import Boot dependency management alongside the Spring AI BOM; add only the models, stores, Actuator, and tracing actually needed.
5. **Verify:** compile, test, startup, one model call, Actuator metrics, OTLP trace; if using RAG/tools, test each branch separately.
6. **Save baseline:** record versions, dataset, model, prompt, index, and observability configuration; measure latency/cost/quality under consistent conditions.
7. **Upgrade in a controlled manner:** read release/upgrade notes, change one variable group at a time, and run regression tests before comparing against the baseline.

### Self-Check Checklist

- [ ] I know the exact **runtime JDK** version, not just the source compatibility setting.
- [ ] Spring AI and Spring Boot are on **two officially compatible lines**.
- [ ] I use a BOM and do not accidentally mix multiple Spring AI versions.
- [ ] The model starter, vector-store starter (if any), and APIs match the release.
- [ ] One AI call succeeds and at least the relevant metrics appear after the request.
- [ ] When tracing is needed, the collector is running and traces correlate with requests.
- [ ] I have a **baseline** to separate framework changes from prompt/model/pipeline changes.

## 12. Self-Study Questions

1. A project runs Spring Boot **3.5.x** with no migration plan yet. Which Spring AI line do you choose? Why not simply bump AI to 2.1?
2. Which part of the dependency graph does the Spring AI BOM resolve? Does it automatically change the Spring Boot parent version?
3. Why might **db.vector.client.operation** still be missing after a successful chatbot endpoint call?
4. A team reports "after upgrading, p95 increased by 25% while relevance rose by 4 points." What information should you gather before attributing this to the model?
5. List three independent checks that prove a project not only compiles, but is also ready for **evaluation and observability**.

**Reference hints:** (1) AI 1.1.x for Boot 3.5.x; (2) the BOM manages AI modules, while Boot is managed by its own dependency management; (3) no vector query executed or appropriate instrumentation is missing; (4) keep dataset, prompt, model, index, and workload constant and inspect dependencies/instrumentation; (5) dependency graph + real request + metrics/traces + baseline.

## Official References

- [Spring AI — Project Setup, version 2.1](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/get-started/project-setup.html): Java/Boot requirements and BOM usage (standard content for the 2.1 line; in actual use, pick the GA version page).
- [Spring AI — Releases and compatibility matrix in the official repository](https://github.com/spring-projects/spring-ai): compatibility table for Spring AI 2.1.x ↔ Boot 4.2.x, 2.0.x ↔ Boot 4.1.x, and 1.1.x ↔ Boot 3.5.x.
- [Spring AI 2.1.0 GA — announcement on November 20, 2026](https://spring.io/blog/2026/11/20/spring-ai-2-1-0-GA-available-now/): Spring Boot 4.2 baseline and upgrade notes.
- [Spring Boot 4.2 — System Requirements](https://docs.spring.io/spring-boot/system-requirements.html): supported JDK, Maven, and Gradle versions.
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/): metrics/spans for ChatClient, ChatModel, Advisor, tool calling, and VectorStore.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html) and [Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): Actuator, Prometheus, Micrometer Tracing, and OTLP.
- [Spring AI — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html): concepts of RelevancyEvaluator and FactCheckingEvaluator; check the exact API for your release before writing code.

> **Lesson Takeaway:** Lock **Java + Spring Boot + Spring AI + BOM + instrumentation** as a single versioned unit. Only begin comparing relevance, fact checking, RAG/tool calling, tokens, cost, and latency after that unit has been verified and recorded as a baseline.
