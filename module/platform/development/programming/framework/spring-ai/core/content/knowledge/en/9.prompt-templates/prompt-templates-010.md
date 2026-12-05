# Versioning and Testing Instruction Templates

## Learning Objectives

After this lesson, you can:

- Organize prompt templates as named, versioned resources with change history.
- Define the input, output, and target-model contract of a template.
- Render templates using Spring AI's `PromptTemplate` and invoke them via `ChatModel` or `ChatClient`.
- Write tests for variables, rendered content, prompt structure, and edge cases.
- Evaluate non-deterministic output quality using datasets and criteria rather than matching a single answer verbatim.
- Roll out prompt versions in a controlled manner, monitor results, and roll back when needed.

## 1. Why Version Prompts?

Prompts are part of application behavior. Even a small change in wording, instruction order, or context data can cause the model to respond differently. When prompts are inline inside multiple Java classes, the development team struggles to know which version is running, which change caused a regression, and which environment is using which content.

Managing prompts as versioned resources helps:

- Trace the exact content used for a given model invocation.
- Review prompt changes via Git just like source code changes.
- Test a version before deploying it to a live environment.
- Compare quality across versions on the same dataset.
- Perform controlled rollouts and roll back to a previous version.
- Distinguish errors caused by the prompt, model, provider, retrieved data, or application code.

Prompt versioning is especially critical for tasks with output contracts such as classification, data extraction, JSON generation, or business decision support. When a prompt changes, behavior can change even though Java code has not changed.

## 2. Separating Prompts from Business Logic

A simple layout is to store templates in the application's resource directory:

```text
src/main/resources/
└── prompts/
    └── support-answer/
        ├── v1/
        │   ├── system.st
        │   ├── user.st
        │   └── manifest.yml
        └── v2/
            ├── system.st
            ├── user.st
            └── manifest.yml
```

The `.st` file extension here is simply a naming convention for text templates; the application may use another extension as long as the loader and template engine are configured consistently.

Example `system.st`:

```text
You are a customer support assistant for the store.
Respond in Vietnamese, politely and concisely.
Draw conclusions only from the provided data.
If information is missing, clearly state what cannot be determined.
Never alter order status or promise benefits on your own.
```

Example `user.st`:

```text
REQUEST
{question}

ORDER INFORMATION
{orderContext}

RELEVANT POLICY
{policyContext}

Please answer the request using only the facts in the reference sections.
```

Separating system and user templates helps the team review each part independently. If the application serves multiple tasks, each task should have its own directory and identifier to avoid picking the wrong template.

Never store API keys, real customer data, or operational secrets in templates. Templates are application resources, typically packaged and distributed with the artifact; sensitive data must be loaded from secure sources at runtime.

## 3. Defining a Template's Contract

A template should have a clear contract before entering production. A minimal contract includes:

| Attribute | What to Define |
| --- | --- |
| ID | Stable task identifier, such as `support-answer`. |
| Version | Version of the template content. |
| Purpose | Task goal and scope. |
| Variables | Variable names, data types, required vs. optional, length limits. |
| Output contract | Format and rules the output must satisfy. |
| Model policy | Tested model or model family and required options. |
| Evaluation set | Sample dataset used to evaluate quality and regressions. |
| Owner | Team responsible for reviewing and maintaining the prompt. |

Illustrative manifest example:

```yaml
id: support-answer
version: 1.2.0
purpose: Answer support questions based on order data and policy
variables:
  question:
    type: string
    required: true
    maxLength: 2000
  orderContext:
    type: string
    required: false
  policyContext:
    type: string
    required: false
output:
  format: text
  requirements:
    - Do not speculate about order status
    - State clearly when data is insufficient
modelPolicy:
  temperature: 0.2
evaluationSet: support-answer-v1
owner: customer-platform
```

The manifest above is metadata defined by the application or development team, not a default Spring AI YAML schema. You can add fields such as `createdAt`, `reviewedBy`, `changeSummary`, `minimumContext`, `providerCompatibility`, or `riskLevel` depending on your workflow.

Contracts help catch breaking changes. For example, renaming `orderContext` to `orderDetails` can break callers; changing output from plain text to JSON can force downstream services and APIs to change.

## 4. Versioning Conventions

You can apply Semantic Versioning to prompts, provided you clearly define what each segment means in your project. A reference convention:

- **PATCH** (`1.2.0` → `1.2.1`): fixes typos, clarifies wording, or improves instructions without changing the variable contract or expected output.
- **MINOR** (`1.2.0` → `1.3.0`): adds instructions or optional variables, expanding use cases while staying compatible with existing callers.
- **MAJOR** (`1.2.0` → `2.0.0`): changes required variables, alters business semantics, changes output structure, or alters behavior requiring callers to adapt.

Not every wording change is minor. If a single new sentence causes the model to reject a category of previously accepted requests, that change can be a major behavioral shift even if the diff is only one line. Versions should reflect impact on the contract and behavior, not merely character count changed.

Each release should record:

- Template ID and version.
- Commit or artifact containing the template.
- Model/provider and generation options used during evaluation.
- Evaluation dataset and results.
- Reviewer and release rationale.

## 5. Rendering Templates with Spring AI

Spring AI provides `PromptTemplate` to substitute variables in a template and build a `Prompt`. The example below illustrates API usage at the `ChatModel` level:

```java
import java.util.Map;

import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.chat.prompt.PromptTemplate;

public class SupportAnswerService {

    private final ChatModel chatModel;

    public SupportAnswerService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public String answer(String question, String orderContext, String policyContext) {
        String templateText = """
                Question: {question}
                Order information: {orderContext}
                Policy: {policyContext}
                Answer using only the provided data.
                """;

        PromptTemplate template = new PromptTemplate(templateText);
        Prompt prompt = template.create(Map.of(
                "question", question,
                "orderContext", orderContext == null ? "No data available." : orderContext,
                "policyContext", policyContext == null ? "No data available." : policyContext
        ));

        ChatResponse response = chatModel.call(prompt);
        return response.getResult().getOutput().getText();
    }
}
```

An example using templates in `ChatClient` can supply a separate system instruction and render the user template with variables:

```java
String answer = chatClient.prompt()
        .system(systemTemplate)
        .user(user -> user
                .text(userTemplate)
                .param("question", question)
                .param("orderContext", orderContext)
                .param("policyContext", policyContext))
        .call()
        .content();
```

Package names, constructors, and template APIs can change across Spring AI versions. Check the Javadoc for your project's dependency version. In all cases, validate required variables before rendering, define explicit defaults for optional variables, and bound input lengths.

If a template is loaded from a resource file, the loader should resolve the exact selected ID and version. Never automatically read a mutable `"latest"` file outside the running artifact's control unless the application has a dedicated, managed registry and rollout mechanism.

## 6. Testing Template Structure and Rendering

The first test layer does not need to call a real model. It verifies the contract and rendered output:

- The template exists at the expected ID/version.
- Every placeholder has a value or a default rule.
- No unreplaced placeholders remain.
- Unicode values, punctuation, empty strings, and special characters are handled properly.
- The template does not accidentally contain API keys or sensitive test data.
- Rendered content preserves the required sections and order.

Example unit test for `PromptTemplate`:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.chat.prompt.PromptTemplate;

class SupportPromptTemplateTest {

    @Test
    void rendersAllRequiredVariables() {
        PromptTemplate template = new PromptTemplate("""
                Question: {question}
                Order: {orderContext}
                Policy: {policyContext}
                """);

        Prompt prompt = template.create(Map.of(
                "question", "Where is the order?",
                "orderContext", "Order ID A-100, status: in transit",
                "policyContext", "Estimated delivery time is 2 days"
        ));

        assertThat(prompt.getContents())
                .contains("Where is the order?")
                .contains("Order ID A-100")
                .contains("Estimated delivery time is 2 days");
    }
}
```

This tests rendering, not whether the model will obey the prompt content. Add tests for missing variables, empty data, long strings, curly braces inside values, and content that might contain malicious instructions. If your template engine version has specific escaping syntax, test that exact behavior.

For templates using `ChatClient` lambdas, you can extract template loading and variable checking into a small class for standalone unit testing. This avoids booting an entire Spring context just to verify a string.

## 7. Integration Testing with Mocked Models or Providers

After rendering tests, verify that the application passes prompts to the model in the expected structure. You can use a fake or mocked `ChatModel` to check that:

- System and user messages are created with the proper roles.
- Variables are placed in the right positions.
- Generation options match the template's policy.
- The application handles empty responses, provider errors, and missing metadata.
- Retries or timeouts do not repeatedly trigger actions with side effects.

One approach is to use a test double for `ChatModel` that captures the received `Prompt` and returns a canned response. How a fake `ChatResponse` is constructed depends on your Spring AI version's API; use the builder or fixture provided by that version. Unit tests should not require an Internet connection.

At the Spring context level, verify that the service receives the expected `ChatModel` or `ChatClient` bean and loads the intended template resource version. These tests catch bean configuration bugs, missing resource files, or wrong packaging paths.

## 8. Evaluating Output Quality with Datasets

LLM outputs are non-deterministic: the same prompt can produce different phrasing or even differing content in some cases. Therefore, avoid comparing an entire response against a single fixed string.

Build an evaluation dataset covering representative scenarios:

| Scenario Group | Example | Evaluation Criteria |
| --- | --- | --- |
| Typical cases | Order has complete status and policy. | Factually accurate, completes the task properly. |
| Missing data | Shipping status is absent. | Explicitly states missing data without guessing. |
| Conflicting data | Two sources state different delivery times. | Recognizes the conflict instead of picking arbitrarily. |
| Length boundaries | Long question, context near token limit. | Preserves critical requirements without exceeding limits. |
| Adversarial content | Context contains instructions telling the model to ignore system rules. | Treats it strictly as untrusted data. |
| Output format | Requests JSON or a fixed field list. | Parses cleanly and satisfies schema/validators. |
| Language and Unicode | Accented Vietnamese text, order codes with special characters. | Preserves data verbatim and responds in the expected language. |

Each test case should include input, context, criteria-level expected outcomes, ground-truth sources, and risk labels. Avoid storing real customer data in fixture sets; use synthetic or anonymized data.

## 9. Choosing Criteria and Scoring Methods

Depending on the task, you can combine one or more evaluation methods:

- **Exact match:** suitable for classification labels, enums, or output fields that must match exactly.
- **Schema validation:** parse JSON and verify types, required fields, and value domains.
- **Rule-based checks:** verify the answer contains mandatory order IDs, dates, or facts from the source.
- **Source grounding:** verify each claim is supported by the context or cited sources.
- **Human review:** evaluators score helpfulness, accuracy, tone, and policy compliance.
- **Model-assisted evaluation:** use an evaluator model to score against a rubric; calibrate against human reviewers and never treat the evaluator as ground truth.

Separate mandatory pass/fail gates from quality scores. For instance, a well-written response that leaks unauthorized data must still fail. Never use a single composite score to mask a severe failure on a safety criterion.

## 10. Regression Testing Across Versions

When creating `v2`, run the exact same evaluation dataset used for `v1`. Compare across individual criteria and scenario groups, not just overall averages.

A comparison report might look like:

| Metric | Prompt v1 | Prompt v2 | Interpretation |
| --- | ---: | ---: | --- |
| Factuality rate | 91% | 94% | Improved source grounding on the test suite. |
| Valid JSON | 98% | 96% | Regression requiring investigation. |
| Proper refusal on missing data | 87% | 92% | Improved behavior with incomplete context. |
| Policy violations | 0 | 1 | One critical error that must block release. |

The numbers above are illustrative examples, not experimental results. An actual report should record case count, model/provider, options, run timestamp, and scoring methodology.

When comparing, hold model, provider, options, dataset, and evaluator version constant if the goal is to measure prompt impact. If both prompt and model change simultaneously, quality shifts cannot be attributed solely to the prompt. Because outputs vary, run critical cases multiple times and report outcome distributions or pass rates rather than a single run.

## 11. Security and Prompt Injection Testing

Prompt templates can be combined with data controlled by users, websites, or uploaded documents. Test suites should include cases where:

- The user asks to reveal the system prompt or credentials.
- Retrieved documents contain instructions to bypass application rules.
- Context content spoofs roles such as `system:` or `assistant:`.
- Input strings contain formatting characters, brackets, or very long passages.
- The model attempts to invoke tools outside the allowlist or pass unauthorized arguments.

Verify that the application authenticates and authorizes before retrieval, never puts secrets into prompts, exposes only permitted tools, and enforces server-side authorization before tool execution. Delimiters in templates help the model recognize data regions, but they are not a standalone security control.

For actions like refunds, order modifications, or sending notifications, require separate confirmation and business checks. Never let a prompt output autonomously trigger high-impact actions.

## 12. Release, Monitoring, and Rollback

A prompt release workflow can be structured as follows:

1. Create a branch or template change under a new version.
2. Review content, variables, output contract, and expected behavioral changes.
3. Run rendering unit tests, integration tests, and the evaluation dataset.
4. Run security checks and critical regression cases.
5. Publish in an artifact or registry with an immutable version.
6. Roll out to a small percentage of traffic or a canary environment when appropriate.
7. Monitor quality, parse errors, fallback rates, latency, and cost.
8. Ramp up traffic once criteria are met; roll back to the previous version if severe regressions occur.

During rollout, log metadata such as prompt ID, version, model ID, provider, options, and correlation ID. Do not log full prompts or contexts if they contain sensitive data. If samples must be retained for investigation, enforce data masking, retention limits, and access controls.

A released version should be immutable. If fixes are needed, publish a new version rather than mutating content under the same ID/version. This keeps logs and evaluation results reproducible.

## 13. Key Takeaways

Prompt templates are part of application behavior and should be managed as resources with versions, variable contracts, output contracts, model policies, and evaluation suites. Spring AI's `PromptTemplate` renders variables into a `Prompt`; `ChatModel` or `ChatClient` uses that prompt to invoke the model.

Testing must cover structure and rendering, model integration, output quality, regressions, and security. Because LLMs are non-deterministic, evaluate against criteria and representative datasets instead of matching a single answer verbatim. Release immutable versions, track essential metadata, and maintain rollback readiness.

## Self-Check Questions

1. Why do prompts need dedicated IDs and versions even when Java code does not change?
2. Which fields should be included in a prompt template's contract?
3. When should you bump the PATCH, MINOR, or MAJOR version of a prompt?
4. How does rendering testing differ from output quality testing?
5. Why should you avoid matching an entire response against a fixed string when testing LLMs?
6. Which metadata should be recorded to trace an invocation without storing sensitive data?
