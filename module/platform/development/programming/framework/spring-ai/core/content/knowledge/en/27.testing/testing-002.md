# Unit Testing the Service Layer with a Mocked ChatModel

A service layer using Spring AI typically receives requests from a controller, builds a `Prompt`, calls `ChatModel` or `ChatClient`, and then validates and converts the result into business data. In unit testing, there is no need to call a real provider for each test case. You can mock `ChatModel` with Mockito to control responses, verify that prompts are built correctly, and check how the service handles errors.

Unit testing focuses on the service's logic and the contract between the service and the model. It does not measure the answer quality of a real model, does not verify credentials or network connectivity to the provider, and does not replace integration tests. Separating these goals keeps tests fast, deterministic, and free of API costs.

## 1. Why Mock ChatModel?

A real model call can vary depending on the prompt, model version, sampling, provider state, and input data. It also requires credentials, network access, and quota. Using a real model in every unit test easily leads to unstable results and makes tests hard to repeat reliably.

Mocking `ChatModel` enables the service to be tested under deterministic scenarios:

- The model returns the expected content.
- The model returns an empty or incomplete response.
- The model throws an exception due to timeout, rate limit, or provider failure.
- The service creates the right system message and user message.
- The service calls the model the expected number of times.
- The service validates input before calling the model.

`ChatModel` is an abstraction that the service can depend on via its constructor. During testing, pass a mock in place of the provider-connected implementation.

## 2. Designing Services for Testability

Prefer constructor injection. The service only needs to know about `ChatModel` and its own business rules; it does not need to instantiate a provider itself or read credentials from the environment.

Example of a content summarization service:

```java
package example.ai;

import java.util.List;

import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.stereotype.Service;

@Service
public class SummaryService {

    private final ChatModel chatModel;

    public SummaryService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public String summarize(String sourceText) {
        if (sourceText == null || sourceText.isBlank()) {
            throw new IllegalArgumentException("Content to summarize must not be blank.");
        }

        Prompt prompt = new Prompt(List.of(
                new SystemMessage("Summarize concisely, keeping important facts and conclusions."),
                new UserMessage(sourceText)
        ));

        final ChatResponse response;
        try {
            response = chatModel.call(prompt);
        } catch (RuntimeException ex) {
            throw new AiServiceException("Unable to generate summary at this time.", ex);
        }

        if (response == null
                || response.getResult() == null
                || response.getResult().getOutput() == null) {
            throw new AiServiceException("Model did not return any content.");
        }

        String summary = response.getResult().getOutput().getText();
        if (summary == null || summary.isBlank()) {
            throw new AiServiceException("Summary is empty.");
        }

        return summary;
    }
}
```

Application-defined business exception:

```java
package example.ai;

public class AiServiceException extends RuntimeException {

    public AiServiceException(String message) {
        super(message);
    }

    public AiServiceException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

The service validates input before calling the model, constructs an explicit `Prompt`, and validates the response before returning the result. Wrapping exceptions helps the controller layer handle AI failures according to the application contract while preserving the root cause for internal diagnostics.

In a real project, replace the `example.ai` package with your application's package. If the service also has a repository, moderation component, or validator, inject them via constructor and mock each dependency in the corresponding tests.

## 3. Setting Up JUnit 5 and Mockito

In a Spring Boot project, the `spring-boot-starter-test` dependency typically provides JUnit Jupiter, Mockito, and the necessary assertion libraries. If the project does not use this starter, declare the corresponding test dependencies according to your BOM and version in use.

Unit tests do not need to start the entire Spring context. Use the Mockito extension to create mocks:

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import java.util.List;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.prompt.Prompt;

@ExtendWith(MockitoExtension.class)
class SummaryServiceTest {

    @Mock
    private ChatModel chatModel;

    private SummaryService summaryService;

    @BeforeEach
    void setUp() {
        summaryService = new SummaryService(chatModel);
    }

    private ChatResponse responseWith(String text) {
        return new ChatResponse(List.of(
                new Generation(new AssistantMessage(text))
        ));
    }
}
```

`@Mock` creates a fake `ChatModel`. `SummaryService` is instantiated directly with the mock, so the test does not need `@SpringBootTest`, does not start a web server, and does not connect to a provider.

## 4. Creating a Mock ChatResponse

`ChatModel.call(Prompt)` returns a `ChatResponse`. A simple response can be constructed from a list of `Generation` objects, each containing an `AssistantMessage`:

```java
ChatResponse response = new ChatResponse(List.of(
        new Generation(new AssistantMessage("Sample summary."))
));
```

The `responseWith(...)` helper in the test allows reusing fixtures. When the service only needs the first generation, a single-generation fixture is sufficient. If the service contains logic for handling multiple candidates, create a response with multiple generations and test the corresponding selection policy.

A mock response is test-controlled data. There is no need to simulate the entire HTTP payload or provider internals if the goal is merely to verify that the service reads content from `ChatResponse`.

## 5. Testing the Success Path

Use Mockito to specify that the model returns a specific response, then verify that the service returns the expected content:

```java
@Test
void returnsSummaryWhenModelResponds() {
    when(chatModel.call(any(Prompt.class)))
            .thenReturn(responseWith("Spring AI helps integrate models into Spring Boot."));

    String result = summaryService.summarize("Long source content to summarize.");

    assertEquals("Spring AI helps integrate models into Spring Boot.", result);
    verify(chatModel, times(1)).call(any(Prompt.class));
    verifyNoMoreInteractions(chatModel);
}
```

This test checks the happy path and the number of model invocations. `verifyNoMoreInteractions` is useful when the service is expected to call the model only once; if the service legitimately has multiple interactions in the future, adjust the test to avoid unnecessarily locking down implementation details.

## 6. Verifying That the Prompt Is Built Correctly

Do not check only the returned result. You should verify that the service sends the right content and roles to the model. Use `ArgumentCaptor<Prompt>` to capture the actual object passed to the mock:

```java
@Test
void sendsSystemAndUserMessagesToModel() {
    String source = "Customer needs to reschedule delivery.";
    when(chatModel.call(any(Prompt.class)))
            .thenReturn(responseWith("Customer wants to reschedule delivery."));

    summaryService.summarize(source);

    ArgumentCaptor<Prompt> promptCaptor = ArgumentCaptor.forClass(Prompt.class);
    verify(chatModel).call(promptCaptor.capture());

    List<org.springframework.ai.chat.messages.Message> messages =
            promptCaptor.getValue().getInstructions();

    assertEquals(2, messages.size());
    assertEquals(
            "Summarize concisely, keeping important facts and conclusions.",
            messages.get(0).getText());
    assertEquals(source, messages.get(1).getText());
}
```

Checking the prompt helps catch bugs such as missing system instructions, passing the wrong input, or reversing message order. If the service uses templates, options, or tool definitions, you can capture the `Prompt` and inspect the corresponding components according to your Spring AI version's API.

Do not verify prompts by comparing an arbitrarily serialized string when what matters are roles, message order, or options. Inspecting structure makes tests less coupled to internal formatting details.

## 7. Testing Invalid Input

Blank or null input must be rejected before calling the model:

```java
@Test
void rejectsBlankInputWithoutCallingModel() {
    assertThrows(
            IllegalArgumentException.class,
            () -> summaryService.summarize("   ")
    );

    verifyNoInteractions(chatModel);
}

@Test
void rejectsNullInputWithoutCallingModel() {
    assertThrows(
            IllegalArgumentException.class,
            () -> summaryService.summarize(null)
    );

    verifyNoInteractions(chatModel);
}
```

`verifyNoInteractions` proves the service stops before crossing the model boundary. You can add checks for maximum length, data type, access permissions, or moderation if those are responsibilities of the service under test.

## 8. Testing Empty or Invalid Responses

A provider or adapter may return a response without the content expected by the application. Mock these scenarios to ensure the service does not return null strings or persist empty results:

```java
@Test
void rejectsNullResponse() {
    when(chatModel.call(any(Prompt.class))).thenReturn(null);

    assertThrows(
            AiServiceException.class,
            () -> summaryService.summarize("Source content")
    );
}

@Test
void rejectsBlankModelOutput() {
    when(chatModel.call(any(Prompt.class))).thenReturn(responseWith("  "));

    assertThrows(
            AiServiceException.class,
            () -> summaryService.summarize("Source content")
    );
}
```

If the service handles structured output, add tests for unparseable JSON, missing fields, wrong types, out-of-range values, and validation failures. Do not only test that the converter produces a DTO; verify business rules after conversion as well.

## 9. Testing Errors from ChatModel

The mock can throw an exception to test how the service translates provider failures into business exceptions:

```java
@Test
void wrapsModelFailureAndPreservesCause() {
    RuntimeException providerFailure = new RuntimeException("simulated provider failure");
    when(chatModel.call(any(Prompt.class))).thenThrow(providerFailure);

    AiServiceException thrown = assertThrows(
            AiServiceException.class,
            () -> summaryService.summarize("Source content")
    );

    assertEquals("Unable to generate summary at this time.", thrown.getMessage());
    assertSame(providerFailure, thrown.getCause());
    verify(chatModel, times(1)).call(any(Prompt.class));
}
```

This is a simulated failure, not a provider-specific exception. If the service has a retry policy, separately test the invocation count and the types of errors that are retried. Do not retry validation errors or misconfigured requests as if they were transient network errors.

## 10. Complete Sample Test Class

The previous tests can be placed inside the same `SummaryServiceTest`. Below is a concise version focusing on the core behaviors:

```java
@ExtendWith(MockitoExtension.class)
class SummaryServiceTest {

    @Mock
    ChatModel chatModel;

    SummaryService service;

    @BeforeEach
    void setUp() {
        service = new SummaryService(chatModel);
    }

    @Test
    void returnsSummary() {
        when(chatModel.call(any(Prompt.class)))
                .thenReturn(responseWith("Summary text."));

        assertEquals("Summary text.", service.summarize("Source content."));
        verify(chatModel).call(any(Prompt.class));
    }

    @Test
    void doesNotCallModelForBlankInput() {
        assertThrows(IllegalArgumentException.class,
                () -> service.summarize(" "));
        verifyNoInteractions(chatModel);
    }

    @Test
    void rejectsEmptyOutput() {
        when(chatModel.call(any(Prompt.class)))
                .thenReturn(responseWith(""));

        assertThrows(AiServiceException.class,
                () -> service.summarize("Source content."));
    }

    @Test
    void wrapsProviderFailure() {
        when(chatModel.call(any(Prompt.class)))
                .thenThrow(new RuntimeException("provider unavailable"));

        assertThrows(AiServiceException.class,
                () -> service.summarize("Source content."));
    }

    private ChatResponse responseWith(String text) {
        return new ChatResponse(List.of(
                new Generation(new AssistantMessage(text))));
    }
}
```

The concise version still requires the same imports as the earlier example and must live in the corresponding test package. Do not declare two `SummaryServiceTest` classes simultaneously in the same project; combine all methods into a single class.

## 11. When the Service Uses ChatClient Instead of ChatModel

A service may depend on `ChatClient` to leverage its fluent API, advisors, memory, or tool callbacks. In that case, you can mock `ChatClient` and fluent objects like `ChatClient.ChatClientRequestSpec` and `ChatClient.CallResponseSpec`, though the multi-step builder chain tends to couple tests tightly to the implementation.

If the logic under test is primarily prompt construction and model invocation, you can extract a small adapter that depends on `ChatModel` or an application interface such as `SummaryGenerator`. The service is tested against that interface, while the separate adapter owns the Spring AI integration. If you need to verify `ChatClient` configuration, write a separate configuration or integration test.

Avoid deeply mocking an entire fluent chain if it adds no real value. Mocking at a stable boundary usually keeps tests readable and reduces churn during refactoring.

## 12. Distinguishing Unit Tests, Spring Context Tests, and Integration Tests

| Test Type | Real Components | Mocked Components | Goal |
| --- | --- | --- | --- |
| Service unit test | Service logic | `ChatModel`, repositories, or external dependencies | Verify prompts, logic branches, and error handling |
| Spring context test | Bean wiring and Spring configuration | Provider/model can be mocked | Verify beans, qualifiers, and application config |
| Integration test with HTTP mock | Adapter/provider client and serialization | HTTP server/provider endpoint | Verify request/response mapping, headers, and HTTP errors |
| Real provider integration test | Real provider and model | Usually do not mock the model | Evaluate real integration capability and output quality |

Unit tests do not require `@SpringBootTest`. If the goal is to verify that two `ChatModel` beans are configured properly and injected via `@Qualifier`, use a context test. If you need to verify the HTTP requests generated by a provider integration, use a mock HTTP server or appropriate integration test. Only call a real model when there is a clear reason and budget.

## 13. Testing Non-Determinism Without Relying on Fixed Answers

In unit tests, responses are mocked so results are deterministic. For integration tests using a real model, do not require the output to match an exact sample sentence across every run.

Instead, verify stable conditions:

- The response is non-empty and within length limits.
- Structured output parses cleanly and passes schema/domain validation.
- The answer contains the required fields or points specified in the rubric.
- Content stays grounded in the source and does not introduce facts outside allowed data.
- Tools are invoked properly when needed and do not exceed permissions.
- Finish reason, usage, and error states are handled properly.

If using an evaluation dataset, run multiple iterations and measure the criteria pass rate. Record the model/version, prompt version, options, and timestamp to explain variations.

## 14. Common Mistakes When Mocking ChatModel

| Mistake | Cause | Fix |
| --- | --- | --- |
| Test calls real API | Service instantiates provider directly or pulls bean from static/global context | Inject `ChatModel` via constructor |
| Mockito does not match invocation | Stubbed a specific `Prompt` instance while the service creates a different object | Use `any(Prompt.class)` then capture to inspect contents |
| Overly complex response fixture | Test simulates HTTP/provider internals when only text is needed | Build a minimal `ChatResponse` from `Generation` and `AssistantMessage` |
| Test only checks output | Fails to detect missing system message or wrong input in prompt | Capture `Prompt` and check messages/roles/order |
| Flaky tests | Uses real provider or arbitrary sleep/wait times | Mock the model for unit tests; use intentional timeouts in integration tests |
| Mocking too many layers | Test depends on fluent chain details | Create a small adapter/interface at the model boundary |
| Not checking invocation count | Service accidentally calls the model multiple times | Use `verify` and inspect retry policy |
| Not checking cause | Service hides the original error | Preserve the cause in the business exception and verify with `assertSame` |

## 15. Self-Check

1. Why does mocking `ChatModel` keep unit tests stable and free from provider credentials?
2. What data types does `ChatModel.call(Prompt)` accept and return?
3. Why should constructor injection be used in services?
4. What does `ArgumentCaptor<Prompt>` help verify beyond the returned content?
5. When should `verifyNoInteractions(chatModel)` be used?
6. Why can a response fixture be constructed from `Generation` and `AssistantMessage`?
7. How do service unit tests differ from real provider integration tests?
8. How do you test stable behavior when a real model produces non-deterministic output?

Mocking `ChatModel` allows testing service logic quickly and deterministically: the service builds the right prompt, calls the model the expected number of times, handles empty responses, and maps errors appropriately. Keep unit tests focused on the service contract, while verifying Spring configuration and provider behavior in separate integration test layers.
