# Building a Sample Application with Success, Wrong Answer, and Technical Error Outcomes

> **Chapter:** Project Setup
>
> **Module:** SPRING_AI_EVALUATION_OBSERVABILITY — practicing quality evaluation using datasets, relevance, fact checking, and RAG/tool calling flows; combining metrics, traces, token usage, cost, and latency to detect regressions across prompt, model, and pipeline versions.
> **Technology baseline:** Java 21, Spring Boot 4.2.0, Spring AI 2.1.0. Examples use synthetic data with no real user information.

## 1. Objectives of the Sample Application

An AI observability system cannot be thoroughly tested with successful requests alone. We need to reproduce **three fundamentally different outcomes**:

1. **Success and correct:** pipeline completes and returns evidence-supported content.
2. **Completed but wrong:** HTTP/model call succeeds and produces an answer, yet that answer violates ground truth or the rubric.
3. **Technical error:** pipeline cannot complete due to timeouts, provider errors, misconfiguration, infrastructure failures, or tool errors; there is no valid answer to score.

After this lesson, you will know how to:

- Build an offline Spring Boot sample application with three endpoints/cases producing **deterministic** outcomes.
- Separate **execution outcome** from **quality outcome** in models, APIs, metrics, and reports.
- Write tests proving that both right and wrong answers can return HTTP **200**, while upstream errors return **503** under the demo policy.
- Attach Micrometer `Counter` and `Timer` meters to observe all three branches.
- Add `ChatClient` and Spring AI Evaluators for live runs without breaking the offline baseline mechanism.
- Extend to datasets covering RAG, tool calling, missing context, and judge errors.

**Why start with offline fixtures?** A live LLM call can return different answers across runs; timeouts or provider errors cannot be triggered reliably on cue. With fixtures, we deliberately generate valid, wrong, and technical-error cases to test instrumentation and state transitions **before** assessing real model reliability.

## 2. Separating Two Status Axes: Technical and Quality

The most common mistake is treating every HTTP 200 as a correct answer or treating every judge `FAIL` as an HTTP error.

| Scenario | HTTP | Execution Outcome | Quality Outcome | Has Content to Score? |
|---|---:|---|---|---|
| Answer passes rubric | 200 | `COMPLETED` | `PASS` | Yes |
| Answer fails fact checking | 200 | `COMPLETED` | `FAIL` | Yes |
| Provider/LLM timeout | 503 (demo policy) | `TECHNICAL_ERROR` | `NOT_EVALUATED` | No |
| Invalid question | 400 | `INVALID_REQUEST` | `NOT_EVALUATED` | No |
| Non-existent case ID | 404 | `INVALID_REQUEST` | `NOT_EVALUATED` | No |
| Judge times out after generator answered | May still be 200 in user API | `COMPLETED` for generator | `EVALUATION_ERROR` for scoring step | Yes, but not validly scored |

**HTTP 503 is this sample API's choice for upstream failures**, not a mandatory status code for every AI error. If an application catches the exception and returns a fallback answer, HTTP may remain 200; in that case, also record `fallback_used`, degraded mode, and failure cause.

### Decision Flow

~~~mermaid
flowchart TD
    A["Receive request / select case"] --> B{"Valid case?"}
    B -->|No| C["400 / 404 - INVALID_REQUEST"]
    B -->|Yes| D["Call AnswerGenerator"]
    D --> E{"Technical error?"}
    E -->|Yes| F["503 - TECHNICAL_ERROR, NOT_EVALUATED"]
    E -->|No| G["Answer produced"]
    G --> H["Quality scorer / evaluator"]
    H --> I{"Passes rubric?"}
    I -->|Yes| J["200 - COMPLETED, PASS"]
    I -->|No| K["200 - COMPLETED, FAIL"]
~~~

This diagram uses a **deterministic scorer** to simulate content grading. When using a real LLM-as-a-Judge, add branches for `EVALUATION_ERROR`, `SKIPPED`, `NO_CONTEXT`, and policy-defined rubrics/thresholds.

## 3. Business Scenario and Three Fixed Cases

A Q&A application based on a synthetic policy rule:

> **Source:** `policy-monthly-v1` — "Monthly reports must be submitted before the 5th of the following month."

| Case ID | Question | Mock Generator Output | Expectation |
|---|---|---|---|
| `success` | "What is the deadline for submitting the monthly report?" | "Monthly reports must be submitted before the 5th of the following month." | `COMPLETED + PASS` |
| `wrong` | Same question and context | "Monthly reports must be submitted before the 15th of the following month." | `COMPLETED + FAIL` |
| `technical` | Same question and context | Generator simulates provider timeout, **returns no answer** | `TECHNICAL_ERROR + NOT_EVALUATED` |

The difference between `success` and `wrong` **does not lie in the question or source**, but in the generated answer text. This prevents scoring differences caused by reading two different pieces of evidence.

**Important limitation:** these are three **deliberate** fixtures, not proof that any real model achieves a specific accuracy. Do not use a 2/3 ratio from three synthetic cases to evaluate production quality.

## 4. Project Structure

~~~text
ai-outcome-lab/
├── pom.xml
├── src/
│   ├── main/
│   │   ├── java/com/example/aioutcomes/
│   │   │   ├── AiOutcomeLabApplication.java
│   │   │   ├── DemoCase.java
│   │   │   ├── CaseCatalog.java
│   │   │   ├── AnswerGenerator.java
│   │   │   ├── FixtureAnswerGenerator.java
│   │   │   ├── LiveAnswerGenerator.java
│   │   │   ├── DemoUpstreamException.java
│   │   │   ├── ReferenceScorer.java
│   │   │   ├── DemoResponse.java
│   │   │   ├── DemoService.java
│   │   │   ├── DemoController.java
│   │   │   └── DemoExceptionHandler.java
│   │   └── resources/
│   │       ├── application.yml
│   │       └── application-live.yml
│   └── test/
│       ├── java/com/example/aioutcomes/
│       │   ├── ReferenceScorerTest.java
│       │   └── DemoHttpTest.java
│       └── resources/evaluation/
│           └── smoke-cases.jsonl
└── reports/                     # Experiment results, contains no secrets
~~~

These files are **sample paths for learners to create in a hands-on project**. In this documentation task, only the lesson Markdown file and YAML `status` are edited; no other Java code or build project is created in the workspace.

To keep responsibilities clear:

- `CaseCatalog` only defines **inputs, evidence, and reference answers**.
- `AnswerGenerator` only produces answers or raises technical errors.
- `ReferenceScorer` only scores content **when an answer exists**, never deciding HTTP status.
- `DemoService` orchestrates execution and records metrics.
- `DemoController` turns results into HTTP responses; `DemoExceptionHandler` maps exceptions to safe error codes.
- `LiveAnswerGenerator` is an optional adapter for real providers, **not** used to deterministically produce wrong answers or timeouts.

## 5. Maven Configuration: Spring Boot and Spring AI

**pom.xml**

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>ai-outcome-lab</artifactId>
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
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-webmvc</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-actuator</artifactId>
        </dependency>
        <dependency>
            <groupId>io.micrometer</groupId>
            <artifactId>micrometer-registry-prometheus</artifactId>
        </dependency>

        <!-- Ready for live adapter; fixture mode disables model auto-config -->
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-starter-model-openai</artifactId>
        </dependency>

        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-test</artifactId>
            <scope>test</scope>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-webmvc-test</artifactId>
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

**Why include the Spring AI starter when running offline?** This lesson provides an adapter using a real `ChatClient`. When running in fixture mode, we explicitly set `spring.ai.model.chat=none` and `spring.ai.model.embedding=none`, so no OpenAI key or embedding connection is required. Maven still downloads the dependency to compile, yet **makes zero network provider calls in fixture mode**.

**Version note:** Spring AI 2.1.x is compatible with Spring Boot 4.2.x; the Spring AI BOM manages AI modules, while the Spring Boot parent manages Boot, Micrometer, Actuator, and test starters. Spring Boot 4.2 includes `spring-boot-starter-webmvc-test` for MVC testing; do not copy Boot 3.x test annotation package paths verbatim.

## 6. application.yml: Deterministic Defaults, No API Key Required

**src/main/resources/application.yml**

~~~yaml
spring:
  application:
    name: ai-outcome-lab
  ai:
    model:
      chat: none
      embedding: none
    chat:
      client:
        observations:
          log-prompt: false
          log-completion: false
      observations:
        log-prompt: false
        log-completion: false

app:
  demo:
    backend: fixture

management:
  endpoints:
    web:
      exposure:
        include: "health,info,metrics,prometheus"
~~~

In this configuration:

- `app.demo.backend: fixture` is a **custom application-defined property** read by `@ConditionalOnProperty`; it is not a built-in Spring AI configuration name.
- `spring.ai.model.chat: none` disables auto-creating a chat provider offline; `embedding: none` prevents accidentally initializing an embedding provider.
- There is no `OPENAI_API_KEY` in this YAML.
- Actuator and Prometheus support smoke testing. If exposing `/actuator/prometheus` in production, enforce network controls and authentication.

**src/main/resources/application-live.yml** — use only when authorized to call the provider:

~~~yaml
spring:
  ai:
    model:
      chat: openai
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        model: ${GENERATOR_MODEL:gpt-4o-mini}

app:
  demo:
    backend: live
~~~

When activating the `live` profile, properties are overridden from the profile-specific file. The model ID is an **example**; verify account access and provider limits. Never put real credentials into Git files, logs, fixtures, or grading runs.

## 7. Initializing the Spring Boot Application

**AiOutcomeLabApplication.java**

~~~java
package com.example.aioutcomes;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class AiOutcomeLabApplication {
    public static void main(String[] args) {
        SpringApplication.run(AiOutcomeLabApplication.class, args);
    }
}
~~~

Because `@SpringBootApplication` sits in the root package alongside the remaining classes, Spring scans the controller, service, generator beans, and controller advice.

## 8. CaseCatalog: Locking Inputs and Ground Truth

**DemoCase.java**

~~~java
package com.example.aioutcomes;

public record DemoCase(
        String id,
        String question,
        String sourceId,
        String evidence,
        String referenceAnswer) {}
~~~

**CaseCatalog.java**

~~~java
package com.example.aioutcomes;

import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ResponseStatusException;

@Component
public class CaseCatalog {
    private static final String QUESTION =
        "What is the deadline for submitting the monthly report?";
    private static final String SOURCE =
        "Monthly reports must be submitted before the 5th of the following month.";

    private final Map<String, DemoCase> cases = Map.of(
        "success", new DemoCase("success", QUESTION,
            "policy-monthly-v1", SOURCE, SOURCE),
        "wrong", new DemoCase("wrong", QUESTION,
            "policy-monthly-v1", SOURCE, SOURCE),
        "technical", new DemoCase("technical", QUESTION,
            "policy-monthly-v1", SOURCE, SOURCE)
    );

    public DemoCase require(String id) {
        DemoCase found = cases.get(id);
        if (found == null) {
            throw new ResponseStatusException(
                HttpStatus.NOT_FOUND, "Case ID does not exist");
        }
        return found;
    }
}
~~~

All three cases share **the same source and question**. `referenceAnswer` is used in the **offline scorer**, never sent to the real generator; a production system should separate reference datasets from inference APIs to avoid leaking test labels.

**Do not change `referenceAnswer` to match model output.** Ground truth must be reviewed and versioned before running evaluation. For multiple valid answers or open-ended questions, an exact reference string is insufficient: use rubrics, multiple expected claims, or human raters.

## 9. AnswerGenerator and Two Implementations

An interface decoupled from HTTP, Micrometer, and evaluators:

**AnswerGenerator.java**

~~~java
package com.example.aioutcomes;

public interface AnswerGenerator {
    String generate(DemoCase scenario);
}
~~~

### 9.1. FixtureAnswerGenerator: Testing Three Deterministic Branches

**FixtureAnswerGenerator.java**

~~~java
package com.example.aioutcomes;

import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.stereotype.Component;

@Component
@ConditionalOnProperty(
    prefix = "app.demo",
    name = "backend",
    havingValue = "fixture",
    matchIfMissing = true
)
public class FixtureAnswerGenerator implements AnswerGenerator {

    @Override
    public String generate(DemoCase scenario) {
        return switch (scenario.id()) {
            case "success" -> scenario.referenceAnswer();
            case "wrong" ->
                "Monthly reports must be submitted before the 15th of the following month.";
            case "technical" ->
                throw new DemoUpstreamException(
                    "FIXTURE_UPSTREAM_TIMEOUT");
            default -> throw new IllegalArgumentException(
                    "Unsupported fixture");
        };
    }
}
~~~

**A technical error is an exception**, not `"Error"` text, `"TIMEOUT"`, or an empty string scored as `FAIL`. Deliberate fault injection is restricted to fixture mode and registered cases—never allow production users to trigger it arbitrarily.

**DemoUpstreamException.java**

~~~java
package com.example.aioutcomes;

public class DemoUpstreamException extends RuntimeException {
    public DemoUpstreamException(String code) {
        super(code);
    }

    public DemoUpstreamException(String code, Throwable cause) {
        super(code, cause);
    }
}
~~~

A real system needs **finer error classification**: 429/rate limits, timeouts, invalid API keys, provider 5xx errors, tool timeouts, parse failures, and open circuit breakers. Do not map every HTTP/Java exception to `503` when the cause is client validation or an internal bug.

### 9.2. LiveAnswerGenerator: Swapping in ChatClient When Needed

**LiveAnswerGenerator.java**

~~~java
package com.example.aioutcomes;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.stereotype.Component;

@Component
@ConditionalOnProperty(
    prefix = "app.demo",
    name = "backend",
    havingValue = "live"
)
public class LiveAnswerGenerator implements AnswerGenerator {
    private final ChatClient client;

    public LiveAnswerGenerator(ChatClient.Builder builder) {
        this.client = builder.build();
    }

    @Override
    public String generate(DemoCase scenario) {
        try {
            return client.prompt()
                .system("""
                    Answer in English. Rely only on the provided
                    documents; if evidence is missing, say you do not know.
                    """)
                .user(u -> u.text("""
                        Documents:
                        {context}

                        Question:
                        {question}
                        """)
                    .param("context", scenario.evidence())
                    .param("question", scenario.question()))
                .call()
                .content();
        } catch (RuntimeException cause) {
            throw new DemoUpstreamException(
                "PROVIDER_CALL_FAILED", cause);
        }
    }
}
~~~

The `live` path **does not guarantee** that `success` always passes, `wrong` always fails, or `technical` always errors: all three cases now hit **one real model** on the same evidence, so outcomes depend on the model/provider. Use **fixture** to test the three deterministic branches; use **live** to measure real quality. In provider-error integration tests, mock the provider, use a fault-injection proxy, or use a dedicated test double.

This example uses the Boot/Spring AI auto-configured `ChatClient.Builder` to preserve customizers and observation settings. With multiple `ChatModel` beans, explicitly pick the right builder/model rather than assuming dependency injection knows which one is the generator.

## 10. ReferenceScorer: Grading Content Once Execution Finishes

To verify the three branches reliably without needing a judge model, we use a scorer **intended only for this demo case**:

**ReferenceScorer.java**

~~~java
package com.example.aioutcomes;

import org.springframework.stereotype.Component;

@Component
public class ReferenceScorer {

    public boolean matchesReference(
            DemoCase scenario, String generatedAnswer) {

        return generatedAnswer != null
            && generatedAnswer.trim()
                 .equals(scenario.referenceAnswer());
    }
}
~~~

`matchesReference` only checks for an **exact reference match** (ignoring leading/trailing whitespace). This is a **smoke oracle**, completely **not equivalent** to measuring semantic relevance, fact checking, or LLM accuracy. A correct answer paraphrased differently will be scored `FAIL`; subtle factual errors also cannot be analyzed via string equality.

In real applications, replace/pair this scorer with:

- **Deterministic assertions** for retrieved document IDs, tool names/arguments, response schemas, and business rules.
- **RelevancyEvaluator** to check whether the answer addresses the question/context.
- **FactCheckingEvaluator** to verify claims are supported by source documents.
- **Rubrics and human-labeled calibration** to measure judge false-pass/false-fail rates.

**Ordering:** begin quality evaluation only after a valid answer exists. If the generator throws an exception or returns null/blank, assign **technical error** first rather than scoring fact checking as fail.

## 11. DemoService: Separating Execution, Quality, and Telemetry

**DemoResponse.java**

~~~java
package com.example.aioutcomes;

public record DemoResponse(
        String caseId,
        String question,
        String answer,
        String executionStatus,
        String qualityStatus,
        String sourceId) {}
~~~

**DemoService.java**

~~~java
package com.example.aioutcomes;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Service;

@Service
public class DemoService {
    private final CaseCatalog catalog;
    private final AnswerGenerator generator;
    private final ReferenceScorer scorer;
    private final MeterRegistry registry;

    public DemoService(
            CaseCatalog catalog,
            AnswerGenerator generator,
            ReferenceScorer scorer,
            MeterRegistry registry) {
        this.catalog = catalog;
        this.generator = generator;
        this.scorer = scorer;
        this.registry = registry;
    }

    public DemoResponse run(String caseId) {
        // 404 happens before recording model outcomes.
        DemoCase scenario = catalog.require(caseId);

        Timer.Sample sample = Timer.start(registry);
        String execution = "technical_error";
        String quality = "not_evaluated";

        try {
            String answer = generator.generate(scenario);
            if (answer == null || answer.isBlank()) {
                throw new DemoUpstreamException("EMPTY_MODEL_RESPONSE");
            }

            execution = "completed";
            quality = scorer.matchesReference(scenario, answer)
                    ? "pass" : "fail";

            return new DemoResponse(
                scenario.id(),
                scenario.question(),
                answer,
                execution.toUpperCase(),
                quality.toUpperCase(),
                scenario.sourceId());

        } finally {
            Counter.builder("app.ai.demo.requests")
                .tag("execution", execution)
                .tag("quality", quality)
                .register(registry)
                .increment();

            sample.stop(Timer.builder("app.ai.demo.duration")
                .tag("execution", execution)
                .tag("quality", quality)
                .register(registry));
        }
    }
}
~~~

**Points to note:**

- `catalog.require()` runs **before** the timer starts. A missing case ID is an input error, not counted as a provider/model technical failure.
- `execution` defaults to `technical_error` and `quality` defaults to `not_evaluated` so unexpected exceptions during generation are still recorded in telemetry.
- Only when `generate()` returns an answer does `execution=completed` get set and the scorer run.
- `finally` always records both counter and timer even on exception paths.
- Metric labels **come exclusively from a closed value set** in code, never using `caseId`, `question`, or answer content as labels.

`String` values are used here for readability. In production code, use `enum ExecutionStatus` and `enum QualityStatus`, explicit policies for `EVALUATION_ERROR`, `SKIPPED`, and `NO_CONTEXT`, and **never** use `execution=completed` to imply `quality=pass`.

### When an Error Happens Inside the Scorer

This demo defines a pure in-memory scorer with no network calls or expected exceptions. When using a real LLM judge, an exception thrown by the judge **after the generator completed** must be classified as `EVALUATION_ERROR`, not merged into `GENERATION_ERROR`. Therefore, production systems should separate them explicitly:

~~~text
generation.execute() -> ExecutionResult(COMPLETED, answer)
evaluation.assess(answer) -> Assessment(PASS | FAIL | EVALUATION_ERROR)
~~~

Do not wrap both generator and evaluator in one `try/catch` and return `UPSTREAM_UNAVAILABLE` on a judge timeout if the system's contract is to still return the answer to the user.

## 12. HTTP API and Mapping Technical Errors

**DemoController.java**

~~~java
package com.example.aioutcomes;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/demo")
public class DemoController {
    private final DemoService service;

    public DemoController(DemoService service) {
        this.service = service;
    }

    @GetMapping("/{caseId}")
    public DemoResponse run(@PathVariable String caseId) {
        return service.run(caseId);
    }
}
~~~

**DemoExceptionHandler.java**

~~~java
package com.example.aioutcomes;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class DemoExceptionHandler {

    @ExceptionHandler(DemoUpstreamException.class)
    public ResponseEntity<DemoError> handleUpstream(
            DemoUpstreamException exception) {

        return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE)
            .body(new DemoError(
                "UPSTREAM_UNAVAILABLE",
                "Unable to complete the request at this time"));
    }

    public record DemoError(String code, String message) {}
}
~~~

The handler **never leaks exception details or causes in the HTTP body**, avoiding exposure of API keys, internal endpoints, or provider metadata. Exceptions can still be logged to authorized sinks per policy, without dumping sensitive prompts or secrets.

The app returns `404` for non-existent cases via `ResponseStatusException`. The `wrong` case throws no exception and returns `200` normally even though `qualityStatus=FAIL`.

### Why Deliberately Use GET for the Demo?

`GET /api/demo/{caseId}` only selects **a pre-existing fixture**, creates no side effects, and accepts no arbitrary prompt—making it convenient to test. Real answer-generation APIs should normally use **POST**, with input validation, authorization, quotas, timeouts, and auditing rules. Never expose a public switch on a production HTTP endpoint that forces provider errors or invokes mutating tools.

## 13. Running the Application and Observing Three Outcomes

In your hands-on project, run:

~~~bash
java -version
./mvnw -version
./mvnw clean test
./mvnw spring-boot:run
~~~

If the project lacks a Maven Wrapper, generate one using your team's build workflow or use a compatible Maven installation. These commands are for **learners practicing**, not tests executed during this authoring task.

In another terminal:

~~~bash
curl -i http://localhost:8080/api/demo/success
curl -i http://localhost:8080/api/demo/wrong
curl -i http://localhost:8080/api/demo/technical
curl -i http://localhost:8080/api/demo/unknown
~~~

### 13.1. Success and Correct

<escape>Example response:</escape>

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"caseId":"success","question":"What is the deadline for submitting the monthly report?","answer":"Monthly reports must be submitted before the 5th of the following month.","executionStatus":"COMPLETED","qualityStatus":"PASS","sourceId":"policy-monthly-v1"}
~~~

### 13.2. Technical Success but Wrong Content

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"caseId":"wrong","question":"What is the deadline for submitting the monthly report?","answer":"Monthly reports must be submitted before the 15th of the following month.","executionStatus":"COMPLETED","qualityStatus":"FAIL","sourceId":"policy-monthly-v1"}
~~~

**HTTP 200 is right here:** the server processed the request and returned an answer. Factual inaccuracy belongs in quality signals and evaluation reports, rather than turning wrong answers into HTTP 500s.

### 13.3. Technical Error

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json

{"code":"UPSTREAM_UNAVAILABLE","message":"Unable to complete the request at this time"}
~~~

On this branch there is no `answer` and no `qualityStatus=FAIL`. In the evaluation reporting layer, map it to `execution=TECHNICAL_ERROR` and `quality=NOT_EVALUATED`. The HTTP body carries only a safe client error; **telemetry records** keep the separately classified error code.

Calling an unknown case ID returns `404`. That is an **invalid request**, not an answer-generation error.

### Results Table After Calling Each Case Once

| Case | HTTP Status | Execution | Quality | Expected Observation |
|---|---:|---|---|---|
| `success` | 200 | COMPLETED | PASS | Correct answer present |
| `wrong` | 200 | COMPLETED | FAIL | Wrong answer present, request completed |
| `technical` | 503 | TECHNICAL_ERROR | NOT_EVALUATED | No valid answer |
| `unknown` | 404 | INVALID_REQUEST | NOT_EVALUATED | Not counted as provider error |

## 14. Unit Tests and HTTP Integration Tests

### Testing the Scorer Without Network Access

**ReferenceScorerTest.java**

~~~java
package com.example.aioutcomes;

import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class ReferenceScorerTest {
    private final ReferenceScorer scorer = new ReferenceScorer();

    private final DemoCase scenario = new DemoCase(
        "test",
        "Monthly report deadline?",
        "policy-monthly-v1",
        "Due before the 5th.",
        "Due before the 5th.");

    @Test
    void passesExactReferenceAnswer() {
        assertTrue(scorer.matchesReference(
            scenario, "Due before the 5th."));
    }

    @Test
    void rejectsIncorrectAnswer() {
        assertFalse(scorer.matchesReference(
            scenario, "Due before the 15th."));
    }

    @Test
    void rejectsMissingAnswer() {
        assertFalse(scorer.matchesReference(scenario, null));
    }
}
~~~

### Testing HTTP with MockMvc (Spring Boot 4)

**DemoHttpTest.java**

~~~java
package com.example.aioutcomes;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest(properties = "app.demo.backend=fixture")
@AutoConfigureMockMvc
class DemoHttpTest {
    @Autowired
    private MockMvc mvc;

    @Test
    void successReturns200AndQualityPass() throws Exception {
        mvc.perform(get("/api/demo/success"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.executionStatus").value("COMPLETED"))
            .andExpect(jsonPath("$.qualityStatus").value("PASS"));
    }

    @Test
    void wrongStillReturns200ButQualityFail() throws Exception {
        mvc.perform(get("/api/demo/wrong"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.executionStatus").value("COMPLETED"))
            .andExpect(jsonPath("$.qualityStatus").value("FAIL"));
    }

    @Test
    void technicalErrorReturns503() throws Exception {
        mvc.perform(get("/api/demo/technical"))
            .andExpect(status().isServiceUnavailable())
            .andExpect(jsonPath("$.code").value("UPSTREAM_UNAVAILABLE"));
    }

    @Test
    void unknownCaseReturns404() throws Exception {
        mvc.perform(get("/api/demo/unknown"))
            .andExpect(status().isNotFound());
    }
}
~~~

This test requires the `spring-boot-starter-webmvc-test` test dependency matching Boot 4.2. In systems with Spring Security or custom filters, tests also need appropriate mocked identities/permissions. Passing `@SpringBootTest` does not prove a real provider works; in **fixture mode**, zero model calls happen.

### Tests Should Not Rely on Random Model Outputs

Replacing fixtures with a live model makes `wrongReturns200AndFail` non-deterministic. Separate tests into:

- **Offline unit/component tests:** fixtures/fakes, run on every commit.
- **Live smoke tests:** test provider credentials, verify integration, API/traces/usage.
- **Dataset regression tests:** sufficient case counts and calibrated judge, quota-bounded, allowing statistical variance.
- **Fault-injection tests:** simulate timeouts, 429/5xx, and tool failures without relying on real outages.

## 15. Using Metrics to See All Three Branches

`DemoService` records two logical meters:

| Meter | Type | Purpose |
|---|---|---|
| `app.ai.demo.requests` | Counter | Counts executed cases by `execution` and `quality` |
| `app.ai.demo.duration` | Timer | Measures time from entering `DemoService` until return/throw |

Run all three cases first, then inspect:

~~~bash
curl http://localhost:8080/actuator/metrics
curl http://localhost:8080/actuator/metrics/app.ai.demo.requests
curl http://localhost:8080/actuator/metrics/app.ai.demo.duration
curl http://localhost:8080/actuator/prometheus
~~~

With the Prometheus registry active, the counter exports under normalized name `app_ai_demo_requests_total`, and the timer under `app_ai_demo_duration_seconds_count` / `..._seconds_sum` with tags like `execution="completed"`, `quality="fail"`.

**These are custom demo metrics**, not built-in Spring AI metrics. Fixture runs **do not** emit `gen_ai.client.operation` or `gen_ai.client.token.usage`, because no real ChatModel call runs. Enabling the live adapter allows Spring AI to emit those observations/metrics.

### PromQL Checking Wrong Answers Without Technical Errors

~~~promql
sum(increase(app_ai_demo_requests_total{
  execution="completed",quality="fail"
}[30m]))
~~~

### PromQL Checking Technical Errors

~~~promql
sum(increase(app_ai_demo_requests_total{
  execution="technical_error"
}[30m]))
~~~

If each case is called once, the ideal result is **one completed+pass**, **one completed+fail**, and **one technical_error+not_evaluated**, excluding other test calls or traffic. Prometheus `increase` over sparse scrapes, short-lived counters, or undersampled windows can extrapolate non-integer values; also inspect raw meters/labels during smoke tests.

### Calculating Pass Rate Must Disclose the Denominator

Suppose there are 100 cases: 70 pass, 20 fail, 10 technical errors:

\[
\text{pass rate on scored cases}
= \frac{70}{70+20} \approx 77.8\%
\]

\[
\text{coverage}
= \frac{70+20}{100} = 90\%
\]

\[
\text{technical error rate}
= \frac{10}{100} = 10\%
\]

**77.8% is not the pass rate across all 100 cases.** Dropping 10 error cases from the denominator without reporting coverage can mask a severe infrastructure outage.

## 16. Using Spring AI Evaluators Instead of the Mock Scorer

Once the three operational branches are solid, run a context-backed RAG suite with a dedicated judge model to measure real quality.

### EvaluationRequest Needs the Exact Evidence Source

Spring AI 2.1 provides:

~~~java
import java.util.List;
import org.springframework.ai.document.Document;
import org.springframework.ai.evaluation.EvaluationRequest;

EvaluationRequest request = new EvaluationRequest(
    originalQuestion,
    List.of(new Document(retrievedContext)),
    generatedAnswer);
~~~

**When switching to real RAG:** `retrievedContext` must be the **documents actually passed to the generator** after filtering, reranking, and truncation—never re-fetch a different source for the judge.

### Configuring Evaluators with the Judge Model

Example bean configuration fragment (enable only in environments with a real ChatModel and judge credentials):

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.evaluation.FactCheckingEvaluator;
import org.springframework.ai.chat.evaluation.RelevancyEvaluator;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class JudgeConfiguration {
    @Bean
    RelevancyEvaluator relevanceEvaluator(ChatClient.Builder builder) {
        return new RelevancyEvaluator(builder);
    }

    @Bean
    FactCheckingEvaluator factCheckingEvaluator(
            ChatClient.Builder builder) {
        return FactCheckingEvaluator.builder(builder).build();
    }
}
~~~

This is an **illustrative fragment**—do not drop it straight into fixture mode without conditional gating: in fixture mode `spring.ai.model.chat=none`, no model-backed `ChatClient.Builder` exists. To configure different models or API keys for generator and judge, build **the right builder/model per role** using `@Qualifier`, conditional configuration, or a separate evaluation worker. Two `ChatClient` beans sharing an auto-configured `ChatModel` may still share provider credentials.

In Spring AI 2.1, `RelevancyEvaluator` and `FactCheckingEvaluator` return `EvaluationResponse` with `isPass()`. Usage example:

~~~java
var relevanceResult = relevanceEvaluator.evaluate(request);
var factualityResult = factCheckingEvaluator.evaluate(request);

boolean relevancePass = relevanceResult.isPass();
boolean factCheckPass = factualityResult.isPass();
~~~

Scoring **relevance** differs from **fact checking**:

- The answer "report due before the 15th" is still **relevant** to the deadline question, so relevance may pass.
- Yet that statement **contradicts** the source "before the 5th," so fact checking/groundedness must fail under this lesson's rubric.
- A judge timeout after the generator returned an answer must be recorded as `EVALUATION_ERROR`; never mark the answer `FAIL` because scoring infrastructure failed.

Do not assume every judge always produces expected verdicts; use a human-labeled dataset and calibrate judge accuracy.

## 17. Extending to RAG and Tool Calling

The three outcomes in this example apply equally to retrieval and tools:

| Step | Success | Quality/Behavior Failure | Technical Error |
|---|---|---|---|
| Retriever | Right document found, recall@k met | Wrong/missing source returned, yet call succeeded | Vector DB unreachable, timeout |
| ChatModel | Answer grounded in evidence | Fabricated or inaccurate facts, request completed | 429, 503, timeout, invalid response |
| Tool calling | Right tool, right arguments, output used properly | Wrong tool or arguments with no exception | Tool returns 5xx/timeout, schema parse failure |
| Evaluator | Scores accurately, consistent rubric | Judge produces false pass/false fail | Judge timeout/429/verdict parse failure |

### Reproducible Case Data

`src/test/resources/evaluation/smoke-cases.jsonl` (schema sample):

~~~jsonl
{"id":"success","scenario":"rag","question":"What is the deadline for submitting the monthly report?","sourceIds":["policy-monthly-v1"],"expectedClaim":"before the 5th of the following month","expectedExecution":"COMPLETED","expectedQuality":"PASS"}
{"id":"wrong","scenario":"rag","question":"What is the deadline for submitting the monthly report?","sourceIds":["policy-monthly-v1"],"expectedClaim":"before the 5th of the following month","expectedExecution":"COMPLETED","expectedQuality":"FAIL"}
{"id":"technical","scenario":"rag","question":"What is the deadline for submitting the monthly report?","sourceIds":["policy-monthly-v1"],"expectedClaim":"before the 5th of the following month","expectedExecution":"TECHNICAL_ERROR","expectedQuality":"NOT_EVALUATED"}
~~~

**Important:** this JSONL file is reference data for a test harness, **not automatically loaded by the example's `CaseCatalog`**. A natural next step is writing a `CaseRepository` to load and validate JSONL, track `dataset_revision`/hashes, and feed cases into the generator/test runner.

### Tool Calling Example

Suppose an order fixture:

~~~json
{
  "question": "What status is order TEST-104 in?",
  "expectedTool": {
    "name": "getOrderStatus",
    "arguments": {"orderId": "TEST-104"}
  },
  "toolFixture": {"status": "IN_TRANSIT"},
  "expectedAnswerClaim": "In transit"
}
~~~

**Quality/behavior failure:** the tool runs and returns HTTP 200, yet the assistant calls `getOrderStatus` with the wrong ID or concludes "delivered" when the tool returned `IN_TRANSIT`. Check **tool name/arguments with deterministic assertions** before using a judge on prose. **Technical error:** tool times out or returns 5xx; record `TECHNICAL_ERROR` separately. Run tests for state-changing tools only against sandboxes/mocks.

## 18. Adding Traces and Separating Costs

To trace real application flows, add the Boot 4.2 dependency:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-opentelemetry</artifactId>
</dependency>
~~~

When an OTLP collector and export permissions are ready, configure:

~~~yaml
management:
  tracing:
    sampling:
      probability: 1.0           # Low-traffic labs only
  opentelemetry:
    tracing:
      export:
        otlp:
          endpoint: ${OTLP_TRACES_ENDPOINT:http://localhost:4318/v1/traces}
~~~

Representative spans/observations during real AI execution include `spring.ai.chat.client`, `gen_ai.client.operation`, `spring.ai.tool`, and `db.vector.client.operation`; the logical token metric `gen_ai.client.token.usage` **only increments when the provider returns usage**. With fixtures in this lesson, only **custom demo metrics** and HTTP/JVM metrics appear; never fabricate AI model metrics and interpret them as provider usage.

### Two Types of Latency

- **User-facing latency:** request arrival at the API until returning an answer or error.
- **Evaluation latency:** time spent running generator, retrieval, relevance judge, fact-check judge, and writing reports; can run offline.

Never add parent and child span durations as independent costs. With tracing, inspect the request's critical path, retries, and propagation across async tasks.

### Two Types of Cost

\[
C_{\text{model}} =
\frac{T_{\mathrm{input}}}{10^6}P_{\mathrm{input}}
+ \frac{T_{\mathrm{output}}}{10^6}P_{\mathrm{output}}
\]

\[
C_{\text{case}} =
C_{\text{generator}} +
C_{\text{judge,relevance}} +
C_{\text{judge,fact}} +
C_{\text{retrieval/tool}}
\]

Price per million tokens must come from the provider/model at runtime and can vary for cached/reasoning tokens. **The Spring AI BOM contains no pricing tables**. When usage is missing, record `usage_status=MISSING` rather than defaulting cost to 0.

## 19. Single-Run Report: What to Save?

A meaningful report must pair **statuses, context, rubric, and config versions**.

~~~json
{
  "runId": "demo-fixture-001",
  "environment": "test",
  "mode": "fixture",
  "generatorModel": "none",
  "judgeModel": "none",
  "datasetRevision": "smoke-v1",
  "promptRevision": "fixture-v1",
  "rubricRevision": "reference-exact-v1",
  "cases": [
    {
      "caseId": "success",
      "execution": "COMPLETED",
      "quality": "PASS",
      "httpStatus": 200
    },
    {
      "caseId": "wrong",
      "execution": "COMPLETED",
      "quality": "FAIL",
      "httpStatus": 200
    },
    {
      "caseId": "technical",
      "execution": "TECHNICAL_ERROR",
      "quality": "NOT_EVALUATED",
      "httpStatus": 503
    }
  ]
}
~~~

This is an **output template** for learners building a report writer, not a file generated automatically by `DemoService`. When re-running with live models, add `generator_model`, `judge_model`, `dataset/corpus/index revision`, `prompt/rubric version`, commit, latency, token usage, cost, and error codes.

### Statuses to Add as You Expand

| Status | Meaning |
|---|---|
| `NO_CONTEXT` | Retriever lacked sufficient evidence to answer; may require abstention scoring |
| `EVALUATION_ERROR` | Judge model or verdict parser failed |
| `GENERATION_ERROR` | ChatModel returned an error or invalid response |
| `TOOL_ERROR` | Tool unavailable or returned an error |
| `SKIPPED` | Case skipped due to quota/policy/data conditions |

Define **share of cases with valid verdicts** separately from **operational error rate**. Never treat missing results as PASS, and never drag down generator quality scores simply because the judge backend failed.

## 20. Distinguishing AI Mistakes from Infrastructure Errors During Debugging

| Symptom | Initial Classification | Evidence to Inspect |
|---|---|---|
| HTTP 200, answer says "the 15th" | Quality failure | Evidence "the 5th", expected claims, fact-check verdict |
| HTTP 200, right answer, judge returns 429 | Generator completed; scoring error | Judge trace, quota/retries, `EVALUATION_ERROR` |
| HTTP 503, provider timeout | Technical error | Provider/HTTP spans, timeout, retries, circuit breaker |
| HTTP 200, wrong tool name called | Application behavior failure | Tool recorder, tool schema, and expected arguments |
| HTTP 500, Java null pointer | Code technical error | Exception class, code path, tests—do not blame model |
| HTTP 200, retrieval misses document | Likely retrieval/quality failure | `recall@k`, top-k, vector query trace |
| HTTP 200, model properly abstains when source missing | Quality per dedicated policy | `expectAbstention`, context, rubric |
| HTTP 200, token usage absent | Insufficient cost data | Response metadata/provider support, never log 0 |

**"Model is wrong"** is a business/quality conclusion. **"Request failed"** is an operational conclusion. Both can occur in the same run, yet must never be conflated.

## 21. Extended Hands-On Lab

### Exercise A — Confirm Three Unambiguous Outcomes

1. Run fixture mode with no API key.
2. Call all three registered endpoints.
3. Record HTTP status codes plus `executionStatus` and `qualityStatus`.
4. Inspect counter and timer metrics.
5. Run MockMvc tests; deliberately change `wrong` to expect `qualityStatus=PASS` to watch the test fail.

**Completion criteria:** all three deterministic outcomes match the table; an intentional misclassification is caught by tests.

### Exercise B — Test "Right Meaning, Different Wording"

Keep evidence "before the 5th," and change the fixture answer to: "Submit prior to the 5th of next month." `ReferenceScorer`'s exact string check will return FAIL even though the meaning is right.

**Task:** explain why exact match does not capture semantic quality; add a scoring branch using expected claims/rules or a real evaluator, and calibrate against human labels. Never treat a single YES from a judge as absolute proof of correctness.

### Exercise C — Isolate Judge Errors

Simulate the generator returning a valid answer while the evaluator throws a timeout. Report:

~~~text
generator.execution = COMPLETED
generator.answer = available
evaluation.status = EVALUATION_ERROR
evaluation.quality = NOT_EVALUATED
http.user_response = 200 (if running the judge offline)
~~~

Verify that `evaluation_coverage` and `evaluation_error_rate` change, while `generator_error_rate` does not rise.

### Exercise D — Switch to a Real ChatClient

1. Create an authorized synthetic RAG dataset, using the `live` profile and a **test provider key**.
2. Run 5–10 cases with source IDs and ground truth.
3. Record the exact context supplied to the generator, answer, model, prompt version, and token usage.
4. Run relevance/fact checking with an explicitly versioned judge/rubric.
5. Correlate `PASS/FAIL/ERROR` with HTTP/model/tool/VectorStore spans and counters.

**Note:** live calls cost money and vary across runs; enforce quotas, timeouts, retry caps, cost alerts, and data authorization.

### Self-Check Questions

1. Why is returning HTTP 200 for the `wrong` case reasonable?
2. When must `qualityStatus` be `NOT_EVALUATED` instead of `FAIL`?
3. Which valid answers does exact reference matching miss?
4. Why should `success` and `wrong` share the exact same question and evidence during comparison?
5. Why does `FixtureAnswerGenerator` not emit `gen_ai.client.token.usage`?
6. What is the difference between a generator `TECHNICAL_ERROR` and a judge `EVALUATION_ERROR`?
7. Why should a case ID not be a Prometheus metric label?
8. Which fields must be recorded to diagnose a regression after changing prompt or model?

**Hints:** (1) HTTP reflects request handling, not answer correctness; (2) no answer exists or the judge failed to score validly; (3) valid paraphrases; (4) isolates the changed variable; (5) no provider call occurs; (6) failures occur in two distinct stages; (7) high cardinality; (8) dataset, corpus/index, model, prompt, rubric, judge, framework, dependencies, telemetry, and timestamps.

## 22. Checklist Before Considering the Demo Ready

- [ ] Application starts in fixture mode **without a provider API key**.
- [ ] `success` returns HTTP 200, `COMPLETED`, and `PASS`.
- [ ] `wrong` returns HTTP 200, `COMPLETED`, and `FAIL`.
- [ ] `technical` returns HTTP 503, no answer, and is not scored as quality FAIL.
- [ ] Unknown case returns 404 and is not recorded as a model technical failure.
- [ ] Unit tests and MockMvc tests verify all branches deterministically.
- [ ] Counters and timers use bounded value sets for execution/quality labels.
- [ ] Metric reports separate **coverage, pass rate, and technical error rate**.
- [ ] Exact-match scorer is clearly documented as a **smoke oracle**, not an LLM factuality evaluator.
- [ ] When enabling a live model, separate ChatClient/credentials/quotas are configured; fixture outcomes are not assumed fixed.
- [ ] `EvaluationRequest` receives the exact question, answer, and context seen by the generator.
- [ ] Judge failures stay `EVALUATION_ERROR` and are never blamed on the generator.
- [ ] Prompts, secrets, PII, and high-cardinality case IDs are never emitted into metrics.
- [ ] A run manifest records dataset, prompt, model, rubric, index, and code versions.

## Official References

1. [Spring AI 2.1 — Project Setup](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/get-started/project-setup.html): Spring AI BOM, compatible Spring Boot 4.2 and Java versions.
2. [Spring AI 2.1 — OpenAI Chat](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/integrations/models/openai/chat.html): `spring.ai.model.chat=none`, `ChatClient`, and provider configuration.
3. [Spring AI 2.1 — Evaluators](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/evaluation/evaluators.html): `EvaluationRequest`, `RelevancyEvaluator`, `FactCheckingEvaluator`, pass/fail verdicts.
4. [Spring AI 2.1 — Metrics Reference](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/observability/metrics.html): `gen_ai.client.operation`, token usage, tool/vector operation metrics.
5. [Spring Boot 4.2 — Testing Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html): `@SpringBootTest`, `@AutoConfigureMockMvc`, and Boot 4 MVC test modules.
6. [Spring Boot — Build Systems](https://docs.spring.io/spring-boot/reference/using/build-systems.html): `spring-boot-starter-webmvc` and `spring-boot-starter-webmvc-test`.
7. [Spring Boot — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer `MeterRegistry`, counters/timers, and metrics endpoint.
8. [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): OpenTelemetry tracing starter, sampling, and trace propagation.
9. [Micrometer — Concepts](https://docs.micrometer.io/micrometer/reference/concepts.html): counters, timers, tags, and measurement data.

> **Remember:** **Technical success does not mean content correctness.** Build three reproducible cases—correct, wrong, and technical error—and measure **execution, quality, and observability** independently. When moving from fixtures to live Spring AI, keep that separation intact so provider or judge failures never turn into false conclusions about relevance and fact checking.
