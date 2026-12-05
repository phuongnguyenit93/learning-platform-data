# Integration Testing with Real Providers or Local Models

Unit tests with a mocked `ChatModel` verify service logic quickly and deterministically. However, mocks cannot prove that the application properly configured the provider, credentials, model ID, HTTP client, or request format. To verify those parts, you need integration tests connecting to a real provider or a locally running model.

In Spring AI, integration tests typically boot a Spring context with the appropriate provider starter, inject `ChatModel` or `ChatClient`, send a small prompt, and check the response against stable criteria. You can use an external service such as an approved AI provider, or run a local model via Ollama to reduce reliance on external credentials and networks.

Integration tests carry cost, runtime latency, and non-deterministic results. Therefore, separate them from default unit tests, bound request counts, manage secrets safely, and evaluate content against a rubric rather than requiring responses to match a fixed string identically.

## 1. What Do Integration Tests Verify?

A test connected to a real model can verify multiple layers together:

- Spring Boot loads the right provider starter and auto-configuration.
- Credentials, endpoints, model/deployment names, and options are read properly from configuration.
- `ChatModel` or `ChatClient` produces requests accepted by the provider.
- Network connectivity, TLS, timeouts, and response mapping work end-to-end.
- The model returns readable content satisfying the task's minimum rubric.
- Metadata such as usage or finish reason is mapped when supported by the provider.

Integration tests should not replace unit tests. If a test fails, the root cause could be credentials, quota, network, provider, model, or application logic. Separate unit tests for each layer help narrow down the failure scope.

## 2. Choosing a Real Provider or a Local Model?

Both options serve different goals:

| Criterion | Real Provider | Local Model |
| --- | --- | --- |
| Goal | Verify integration with the service used in deployment | Verify the AI pipeline without sending requests to an external provider |
| Credentials | Usually requires an API key or token | Usually requires no provider credentials, depending on local server setup |
| Network | Requires connectivity to an external or private endpoint | Can run on a developer machine or within the same CI network |
| Cost | May charge per token/request | No per-token API fee, but consumes CPU/GPU, RAM, and runtime |
| Stability | Depends on quota, network, service changes, and model aliases | Depends on hardware, downloaded model, and runtime configuration |
| Representativeness | Suitable for verifying the production provider | Does not prove the production provider behaves identically |
| Privacy | Must comply with data-sharing policies for the provider | Can keep data inside a controlled environment if deployed properly |

Use both where appropriate: local models for fast development loops and frequent pipeline checks; real providers for targeted tests verifying production-like configuration, run under control in CI or pre-release.

## 3. Preparing Spring AI Dependencies and Configuration

Add the corresponding provider starter and use the Spring AI BOM to manage aligned versions. For example, a project can use the starter for OpenAI or Ollama:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-openai</artifactId>
</dependency>

<!-- Or the Ollama starter in the appropriate build configuration -->
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-ollama</artifactId>
</dependency>
```

These are artifacts from recent Spring AI lines; starter names may differ in older versions. Use the BOM and documentation matching your project version. If both starters are present in the same test runtime, multiple `ChatModel` beans or auto-configuration conflicts may occur. In that case, disambiguate beans/providers explicitly with qualifiers or separate test runtimes/profiles per provider.

Never put API keys directly into `application.yml`, source code, or committed test files. Use environment variables or the test runner's secret manager.

## 4. Configuring a Profile for a Real Provider

The example below uses the OpenAI integration with the model passed via an environment variable:

```yaml
# application-ai-provider-test.yml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
```

`OPENAI_API_KEY` and `OPENAI_CHAT_MODEL` must be supplied from the test environment. The model ID must be one that the actual account and endpoint are permitted to use. Never assume a specific model ID exists in every account, region, or point in time.

Run tests with the corresponding profile and provide secrets before starting the JVM. If credentials or model ID are missing, tests should fail fast at configuration time with a clear message; never silently switch to another model and report success.

## 5. Configuring a Local Model with Ollama

Ollama provides a local HTTP server to run downloaded models. Before running tests, install Ollama, start the server, and pull a model suited to your hardware:

```bash
ollama serve
```

In another terminal, pull the chosen model:

```bash
ollama pull llama3.2
```

Spring AI configuration example:

```yaml
# application-ollama-integration.yml
spring:
  ai:
    ollama:
      base-url: ${OLLAMA_BASE_URL:http://localhost:11434}
      chat:
        options:
          model: ${OLLAMA_CHAT_MODEL:llama3.2}
```

The `llama3.2` tag is just an example. The model must be pulled beforehand, and the runtime needs sufficient RAM/VRAM. You can substitute another local model, but you must re-evaluate Vietnamese language capability, context window, tool calling, and structured output. A local model does not necessarily match the quality or API behavior of a real cloud provider.

## 6. Writing an Integration Test with SpringBootTest

`@SpringBootTest` initializes the application context so provider auto-configuration creates a `ChatModel`. The test can inject the model and build a `ChatClient`:

```java
package example.ai;

import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.beans.factory.annotation.Autowired;

@SpringBootTest
@ActiveProfiles("ai-provider-test")
@Tag("ai-integration")
class ProviderChatIntegrationTest {

    @Autowired
    ChatModel chatModel;

    @Test
    void sendsPromptToConfiguredProvider() {
        ChatClient chatClient = ChatClient.builder(chatModel).build();

        ChatResponse response = chatClient.prompt()
                .system("Answer concisely in English.")
                .user("What is 17 + 25? State only the result.")
                .call()
                .chatResponse();

        assertNotNull(response);
        assertNotNull(response.getResult());

        String answer = response.getResult().getOutput().getText();
        assertNotNull(answer);
        assertFalse(answer.isBlank());
        assertTrue(answer.contains("42"),
                () -> "Response does not contain expected result: " + answer);
    }
}
```

This test verifies the real path from the Spring context through `ChatModel` to the provider. Simple arithmetic gives a relatively stable business assertion. However, do not extrapolate from this test that the model is always accurate across all tasks. For real workloads, use an appropriate rubric and a representative test set.

If the application has multiple `ChatModel` beans, inject the target bean using `@Qualifier`. Do not rely on a default bean or auto-configuration ordering.

## 7. Running the Same Style of Test with Ollama

You can create a similar test class, changing only the profile and tag:

```java
@SpringBootTest
@ActiveProfiles("ollama-integration")
@Tag("ai-integration")
class OllamaChatIntegrationTest {

    @Autowired
    ChatModel chatModel;

    @Test
    void localModelRespondsToPrompt() {
        ChatClient chatClient = ChatClient.builder(chatModel).build();

        String answer = chatClient.prompt()
                .system("Answer concisely in English.")
                .user("State one benefit of using dependency injection.")
                .call()
                .content();

        assertNotNull(answer);
        assertFalse(answer.isBlank());
        assertTrue(answer.length() < 2000);
    }
}
```

The local test verifies that the application can connect to Ollama and receive content. The length limit is merely a guardrail for this test, not a complete quality evaluation. You can add rubric-based assertions—such as checking that the answer mentions reducing coupling or making dependencies easier to swap—while avoiding verbatim matching of the entire answer.

If you want to run the same test source against both a real provider and Ollama, separate profiles/test classes or use dedicated test configurations. Avoid letting a test depend on whichever profile happens to be implicitly active on a developer's machine.

## 8. Separating Integration Tests from Default Unit Tests

Integration tests against real models are usually slow and may incur charges. Do not run them during every default developer `test` run. Apply JUnit tags and register a separate task.

Example using Gradle Kotlin DSL:

```kotlin
tasks.test {
    useJUnitPlatform {
        excludeTags("ai-integration")
    }
}

tasks.register<Test>("aiIntegrationTest") {
    description = "Runs integration tests against a configured AI provider or local model"
    group = "verification"
    testClassesDirs = sourceSets["test"].output.classesDirs
    classpath = sourceSets["test"].runtimeClasspath
    useJUnitPlatform {
        includeTags("ai-integration")
    }
    shouldRunAfter(tasks.test)
}
```

Developers can then run unit tests frequently and run the AI integration group only when the environment is ready:

```bash
./gradlew test
./gradlew aiIntegrationTest
```

With Maven, you can use JUnit tags and Surefire/Failsafe profiles or isolate integration tests into Failsafe to control execution phases separately. Plugin configuration must match your project's Maven and JUnit Platform versions.

## 9. Managing Secrets and Execution Conditions in CI

CI should run real-provider tests only when secrets are configured in the pipeline's secret store. Key principles:

- Use a dedicated API key for testing, with minimal quota and permissions.
- Never print environment variable values or `Authorization` request headers to logs.
- Never pass keys on command lines that could be recorded in process listings or build logs.
- Restrict access to jobs and artifacts that may contain logs.
- Enforce job timeouts and request count limits.
- Separate local-model jobs from real-provider jobs when dependencies and resources differ.
- Run real-provider tests on a schedule, before releases, or after configuration changes; they do not necessarily need to run on every commit.

If credentials are missing, the pipeline should mark the tests as skipped with a reason or leave the job un-triggered; never report the entire suite as passing. Distinguish `skipped`, `not configured`, and `failed` states for accurate reporting.

## 10. Writing Assertions Suited to Non-Deterministic Models

A model can express the same answer in many ways. Full-string exact assertions often make tests flaky.

Prefer verifiable criteria:

- Response is non-null, non-empty, and within length bounds.
- Results contain required facts for questions with deterministic answers.
- Structured output parses cleanly, matches the schema, and passes domain validation.
- Answers cover required points per the rubric without demanding fixed wording.
- Citations reference real sources and content is genuinely supported by those sources.
- The model does not invoke tools outside its granted scope.
- Responses include a valid finish reason when the provider returns that metadata.

For open-ended tasks such as summarization or explanation, evaluate against a dataset with scoring criteria. Human review or an LLM judge can assist, but calibrate them and never use a judge as the sole source of truth. Measure rubric pass rates across multiple runs to understand variance.

## 11. Bounding Cost, Time, and Load

An integration test suite should have an explicit budget:

1. Use short prompts and appropriate output token limits.
2. Do not run large loops or generate multiple images/audio clips in smoke tests.
3. Configure connect, read, and overall timeouts.
4. Limit retry counts; avoid retrying configuration errors or invalid requests.
5. Run concurrency tests only in dedicated benchmark jobs.
6. Monitor token usage and cost when provided by the provider.
7. Use economical models for smoke tests if they still satisfy integration verification goals.

Do not use isolated integration tests to measure production performance. Benchmarks require controlling concurrency, warm-up, prompts, model version, region, and iteration count; measure p50/p95/p99 rather than relying on a single run.

## 12. Verifying Metadata and Streaming When Supported by the Provider

Beyond text content, you can check that `ChatResponse` contains a generation and expected metadata:

```java
ChatResponse response = ChatClient.builder(chatModel)
        .build()
        .prompt()
        .user("Answer in one short sentence: What is Spring AI?")
        .call()
        .chatResponse();

assertNotNull(response.getResult());
assertNotNull(response.getResult().getOutput());
```

Fields such as usage, model name, response ID, or finish reason depend on the provider and integration version. Tests should check only the fields guaranteed by the active configuration; do not assume every provider returns the same metadata.

When testing streaming, confirm that the model/provider and transport in use support streaming. You can collect chunks from `.stream().content()`, concatenate them in order, and verify non-empty content. Do not assert fixed chunk boundaries or compare chunk counts across runs.

## 13. Diagnosing Integration Failures

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| Spring context fails to start | Missing credentials, missing model property, ambiguous multiple beans, or auto-configuration conflict | Check profiles, starter dependencies, property binding, and qualifiers |
| HTTP 401/403 | Invalid, expired, or unauthorized credentials for the model | Check secrets and account permissions in the secret store |
| HTTP 404 or model not found | Nonexistent model ID/deployment or wrong endpoint | Verify model ID, region, and endpoint |
| HTTP 429 | Rate limit or quota exhaustion | Reduce frequency, check quota and `Retry-After` |
| Timeout | Network latency, heavy provider load, or slow local model cold start | Measure connect/read times, warm up, and set proper timeouts |
| Empty response | Model/provider returned unexpected structure or mapping failed | Inspect `ChatResponse`, generation, and metadata |
| Different results across runs | Sampling and non-deterministic nature | Use rubric-based assertions and record model/options/version |
| Ollama fails to connect | Server not running, wrong base URL, or model not pulled yet | Check service at `OLLAMA_BASE_URL` and the local model list |

Never log API keys, `Authorization` headers, sensitive full prompts, or responses containing personal data while investigating. Use correlation IDs, error codes, and sanitized metadata.

## 14. Recommended Testing Matrix

A Spring AI pipeline can organize testing across these layers:

| Layer | Model | Frequency | Goal |
| --- | --- | --- | --- |
| Unit tests | Mocked `ChatModel` | Every build | Service logic, prompts, validation, and error handling |
| Context/config tests | Real beans, mocked model or no API calls | Every build | Wiring, qualifiers, profiles, and property binding |
| Local-model integration | Ollama or local runtime | Developer/CI as appropriate | Model connectivity, serialization, and basic pipeline |
| Provider integration | Real provider | Scheduled or pre-release | Credentials, endpoints, model IDs, real request/response |
| Evaluation/benchmark | Real model on datasets | On model/prompt changes and periodically | Quality, latency, cost, and stability |

Each layer has its own purpose. A passing real-provider test does not prove all business logic is correct; a passing unit test does not prove the provider is actually working.

## 15. Self-Check

1. Which layers does an integration test with a real provider verify that mocks cannot?
2. When should you choose Ollama or a local model instead of an external provider?
3. Why should `ai-integration` tests be separated from default unit tests?
4. What principles should govern how credentials are supplied to local tests and CI?
5. Why should you avoid comparing the full response string from a real model?
6. What assertions are suitable for non-deterministic outputs?
7. How do you distinguish configuration errors, credential errors, quota errors, and network errors?
8. Why do integration tests not replace benchmarks or evaluation sets?

Integration tests with real providers or local models verify the actual path from Spring Boot configuration to model responses. Separate slow, cost-incurring tests from unit tests, manage secrets properly, enforce budgets, and evaluate outputs against a rubric. Combining unit tests, context tests, local-model tests, and provider tests provides a complete picture of a Spring AI application's reliability.
