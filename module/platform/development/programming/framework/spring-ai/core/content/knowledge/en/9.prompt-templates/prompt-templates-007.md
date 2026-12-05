# TemplateRenderer and Choosing Variable Delimiters

In Spring AI, `PromptTemplate` holds the template content and placeholders to be replaced with data at runtime. **`TemplateRenderer` decides how those placeholders are recognized and substituted**. Choosing appropriate delimiters is critical when prompts contain JSON, source code, expressions, or content with many curly braces.

By default, Spring AI uses `StTemplateRenderer` with `{variable}` syntax. This syntax is easy to read in plain-text prompts, but it can conflict with curly braces that naturally appear in JSON or code. You can configure different delimiters, use a renderer that performs no substitution, or implement your own `TemplateRenderer` when a custom mechanism is needed.

The examples below are based on Spring AI 2.1.0. Verify the API against your project's release train if you are using an older version.

## 1. Where Does TemplateRenderer Fit?

`PromptTemplate` does not dictate variable substitution rules itself. It delegates that job to a `TemplateRenderer` object. The renderer accepts the template string and a value map, then returns the rendered string.

You can visualize the processing flow:

```mermaid
flowchart LR
    A[Template text] --> C[PromptTemplate]
    B[Runtime variable map] --> C
    C --> D[TemplateRenderer]
    D --> E[Rendered text]
    E --> F[Message / Prompt]
    F --> G[ChatModel]
```

Key components:

| Component | Responsibility |
|---|---|
| `PromptTemplate` | Holds the template and provides `render`, `create`, and `createMessage` APIs |
| `TemplateRenderer` | Contract for replacing template placeholders with values from a map |
| `StTemplateRenderer` | Default renderer, based on StringTemplate v4 |
| `NoOpTemplateRenderer` | Returns the template as-is without performing substitution |
| Custom renderer | Enables using different rules or another template engine |

`TemplateRenderer` is a functional interface extending `BiFunction`. Excerpt of the contract:

```java
public interface TemplateRenderer
        extends BiFunction<String, Map<String, Object>, String> {

    String apply(String template, Map<String, Object> variables);
}
```

The first parameter is the template content; the second parameter is a map containing variable names and corresponding values. The result is the string after the renderer processes it.

## 2. Default Syntax of StTemplateRenderer

Spring AI uses `StTemplateRenderer` as the default renderer for `PromptTemplate`. Variables are recognized using curly braces `{` and `}`.

For example:

```java
import java.util.Map;
import org.springframework.ai.chat.prompt.PromptTemplate;

PromptTemplate template = new PromptTemplate(
    "Explain {topic} for beginners in {language}."
);

String rendered = template.render(Map.of(
    "topic", "dependency injection",
    "language", "Vietnamese"
));
```

The rendered string looks like:

```text
Explain dependency injection for beginners in Vietnamese.
```

Variable names in the template must match the keys in the map. By default, the renderer validates required variables; if a variable is missing, it throws an `IllegalStateException`. This strict check helps catch configuration errors early, before sending a prompt to the model.

Beyond simple variable replacement, `StTemplateRenderer` is based on StringTemplate and therefore can support the engine's expression and function syntax. If you only need simple placeholders, keep templates readable and avoid advanced syntax when unnecessary.

## 3. Why Can Curly Braces Cause Conflicts?

JSON uses `{` and `}` to enclose objects. Meanwhile, the default renderer also uses these same two characters to recognize variables. When a prompt contains sample JSON, the renderer may parse the JSON braces as a template expression and report missing variables or render incorrectly.

Example template with a JSON literal:

```java
String templateText = """
    Classify the request and return JSON in this structure:
    {
      "category": "support",
      "priority": "high"
    }
    Request to classify: {question}
    """;
```

In this example, the JSON object needs to remain intact as instructional content, while `{question}` is the variable to replace. With the default renderer, both purposes share the same delimiter pair, making it hard for the template to distinguish literal text from placeholders.

Similar situations arise in prompts containing:

- JSON objects or JSON Schemas.
- JavaScript, Java, Python, or configuration snippets using `{}`.
- CSS rules or code blocks illustrating block syntax.
- Instructional content with many curly-brace pairs that must stay intact.

A common solution is to pick dedicated delimiters for placeholders so curly braces in content remain plain text.

## 4. Changing Delimiters with StTemplateRenderer

`StTemplateRenderer.Builder` lets you choose opening and closing characters via `startDelimiterToken(...)` and `endDelimiterToken(...)`. Spring AI's official examples use `<` and `>`.

```java
import java.util.Map;
import org.springframework.ai.chat.prompt.PromptTemplate;
import org.springframework.ai.template.st.StTemplateRenderer;

PromptTemplate template = PromptTemplate.builder()
    .renderer(StTemplateRenderer.builder()
        .startDelimiterToken('<')
        .endDelimiterToken('>')
        .build())
    .template("""
        Classify the request and return JSON in this structure:
        {
          "category": "<category>",
          "priority": "<priority>",
          "summary": "<summary>"
        }
        """)
    .build();

String rendered = template.render(Map.of(
    "category", "support",
    "priority", "high",
    "summary", "User cannot log in"
));
```

The result preserves the JSON curly braces and quotes intact; only `<category>`, `<priority>`, and `<summary>` are replaced with data. Thus, the JSON literal structure is no longer mistaken for placeholders.

Keep in mind that `startDelimiterToken` and `endDelimiterToken` accept a single `char`, not a multi-character string. Pick a clear character pair and use it consistently throughout the template.

## 5. Choosing Appropriate Delimiters

There is no single optimal delimiter pair for every prompt. Consider the characters already appearing in static content, the embedded data types, and how your team maintains templates.

| Delimiters | When Suitable | Things to Watch Out For |
|---|---|---|
| `{` and `}` | Plain-text prompts without heavy JSON/code literals | Default syntax, easy to read; may conflict with objects or code blocks |
| `<` and `>` | Prompts containing JSON or JSON Schema | Easy to distinguish from `{}`; avoid if the template has heavy HTML/XML or `<tag>` markers |
| `[` and `]` | Content with JSON but minimal square-bracket syntax | Check arrays, Markdown links, and index notation in the template |

A delimiter selection workflow can look like this:

1. Write the complete static content first, including JSON, code blocks, examples, and special symbols.
2. List the characters that appear frequently in that content.
3. Pick a character pair that rarely appears in literal content while remaining easy to spot when reading the template.
4. Use the same renderer configuration both when rendering and when building prompts.
5. Write tests confirming literal parts stay intact and placeholders are replaced properly.

For example, if a prompt contains many JSON objects, `<` and `>` are usually an intuitive choice. If a prompt contains HTML/XML instead, consider `[` and `]` or another pair suited to the actual content.

Do not pick a delimiter just because it is short or exotic. A rare delimiter that is hard to read can make templates harder to maintain than the problem it solves.

## 6. Configuring a Renderer for ChatClient

`ChatClient` also uses a `TemplateRenderer` to process system and user content declared directly in the fluent API. You can configure a dedicated renderer for a single call:

```java
import org.springframework.ai.template.st.StTemplateRenderer;

var renderer = StTemplateRenderer.builder()
    .startDelimiterToken('<')
    .endDelimiterToken('>')
    .build();

String answer = chatClient.prompt()
    .user(user -> user
        .text("""
            Analyze the following JSON and explain the <field> field:
            {
              "field": "<field>",
              "value": "<value>"
            }
            """)
        .param("field", "status")
        .param("value", "pending"))
    .templateRenderer(renderer)
    .call()
    .content();
```

In this case, the template renderer configured on the `ChatClient` request processes prompt content declared directly in the fluent API chain, such as `.user(...)` and `.system(...)`. That configuration does not automatically change the renderer of internal templates used by Advisors. For example, `QuestionAnswerAdvisor` has its own template customization mechanism; configure it according to the corresponding Advisor's documentation.

If many calls in the application use the same delimiters, you can configure a default renderer on `ChatClient.Builder` rather than repeating it on every request. Consider the scope of impact to avoid applying new delimiters to templates not written with that syntax.

## 7. Controlling Missing Variables with ValidationMode

`StTemplateRenderer` checks variables appearing in a template. By default, `ValidationMode.THROW` throws an `IllegalStateException` if the map does not supply a required variable.

Three modes are supported:

| Mode | Behavior | When to Use |
|---|---|---|
| `THROW` | Throws an exception when a variable is missing; this is the default | Recommended in most cases to catch errors early |
| `WARN` | Logs a warning and continues rendering | Use temporarily during template migrations or to observe missing data |
| `NONE` | Skips missing-variable validation | Use only when the application intentionally accepts skipping validation |

Example configuring warning mode:

```java
import org.springframework.ai.template.ValidationMode;
import org.springframework.ai.template.st.StTemplateRenderer;

var renderer = StTemplateRenderer.builder()
    .validationMode(ValidationMode.WARN)
    .build();
```

`WARN` or `NONE` modes do not replace supplying complete data. If an important variable is missing, the rendered prompt may lose its intended business meaning. For mandatory data such as order IDs, statuses, or access permissions, validate inputs before rendering.

StringTemplate provides built-in functions such as `first`, `rest`, or `length`. In some templates, function names might be counted as input variables during validation. You can call `validateStFunctions()` on the builder to exclude known function names from the required-variable list.

## 8. When to Use NoOpTemplateRenderer or a Custom Renderer?

### 8.1. NoOpTemplateRenderer for Variable-Free Content

If a string is already complete and needs no placeholder substitution, you can use `NoOpTemplateRenderer`. This renderer returns the template verbatim without parsing delimiters.

```java
import org.springframework.ai.chat.prompt.PromptTemplate;
import org.springframework.ai.template.NoOpTemplateRenderer;

PromptTemplate template = PromptTemplate.builder()
    .renderer(new NoOpTemplateRenderer())
    .template("""
        Please explain the following JSON structure:
        {
          "enabled": true,
          "maxAttempts": 3
        }
        """)
    .build();

String rendered = template.render();
```

This suits static prompts with JSON or code literals that have no dynamic data to substitute. If a template contains dynamic placeholders, `NoOpTemplateRenderer` will not replace them.

### 8.2. Implementing a Custom TemplateRenderer

If a project requires a different syntax, integrates another template engine, or applies custom rendering rules, you can implement the `TemplateRenderer` interface and pass the implementation to `PromptTemplate.builder().renderer(...)` or configure it on `ChatClient`.

A custom implementation should clearly specify:

- Placeholder syntax and how escape characters are handled.
- Behavior when a variable is missing or its value is `null`.
- How values containing the delimiter itself are handled.
- Type handling and string conversion rules.
- Thread safety when multiple requests share the renderer concurrently.

Avoid writing naive `String.replace()` substitutions for complex templates without accounting for overlapping variable names, delimiters inside values, or special characters in data. If you only need to change the delimiter pair, configuring `StTemplateRenderer` is usually simpler and more consistent.

## 9. Storing Templates as Resources

For long prompts or prompts that need to be edited independently of Java code, store templates in application resources—such as `src/main/resources/prompts/classify-request.st`—and load them via `Resource`.

Example template file:

```text
Classify the request based on the following data:
{requestText}
Return a group from {categorySet} and provide a brief explanation.
```

Spring AI supports creating `SystemPromptTemplate` directly from a `Resource`. For `PromptTemplate`, the application can also read the resource content into a string and pass that string to the constructor or builder. When using default delimiters, literal sections in the file must still follow `{...}` rules. If the file has substantial JSON/code literals, configure a custom renderer or design the resource template around consistent delimiters.

Extracting templates to resources makes prompt content easier to review and version. Even so, resource files still need checks for placeholders, runtime data, and access permissions just like templates written directly in Java.

## 10. Testing TemplateRenderer

You should test rendered output before integrating with a model. Key cases include:

- Supplied placeholders are substituted accurately.
- Missing placeholders raise errors under `ValidationMode.THROW`.
- JSON literals or code blocks remain intact when using custom delimiters.
- Input values containing delimiters or special characters do not corrupt prompt structure.
- `ChatClient`'s renderer is not confused with an Advisor's own renderer.

Example test for JSON rendering:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.prompt.PromptTemplate;
import org.springframework.ai.template.st.StTemplateRenderer;

class TemplateRendererTest {

    @Test
    void keepsJsonBracesAndReplacesOnlyVariables() {
        PromptTemplate template = PromptTemplate.builder()
            .renderer(StTemplateRenderer.builder()
                .startDelimiterToken('<')
                .endDelimiterToken('>')
                .build())
            .template("""
                {
                  "category": "<category>",
                  "priority": "<priority>"
                }
                """)
            .build();

        String result = template.render(Map.of(
            "category", "support",
            "priority", "high"
        ));

        assertTrue(result.contains("{\n"));
        assertTrue(result.contains("\"category\": \"support\""));
        assertTrue(result.contains("\"priority\": \"high\""));
        assertTrue(result.contains("\n}"));
    }
}
```

This unit test checks the renderer's behavior, not the quality of AI-generated answers. Evaluating a model requires a separate evaluation suite with appropriate content criteria.

## 11. Common Pitfalls

| Symptom | Cause | Resolution |
|---|---|---|
| `IllegalStateException` on render | Missing map key matching a placeholder | Compare placeholder names and map keys; keep `THROW` to catch errors early |
| JSON treated as a template expression | Using default `{}` inside JSON literal content | Change delimiters or use `NoOpTemplateRenderer` if the template is completely static |
| Placeholder is not replaced | Template uses `<name>` while renderer still uses `{}` | Configure `startDelimiterToken` and `endDelimiterToken` properly |
| HTML tags replaced by mistake | Choosing `<` and `>` in templates heavy with HTML/XML | Choose another delimiter pair that rarely occurs in the content |
| ChatClient renders right but Advisor doesn't change | Renderer on ChatClient applies only to directly declared content | Configure the Advisor's own template separately |
| Template works in one environment but fails in another | Calls use different renderers or delimiters | Standardize configuration, share the same renderer, and test in the pipeline |

## 12. Knowledge Self-Check

1. What is `TemplateRenderer` responsible for during prompt construction?
2. Why can the default `StTemplateRenderer` conflict with JSON literals?
3. What behavior does configuring `startDelimiterToken('<')` and `endDelimiterToken('>')` change?
4. When should you use `NoOpTemplateRenderer` instead of `StTemplateRenderer`?
5. Distinguish `ValidationMode.THROW`, `WARN`, and `NONE`.
6. Why doesn't a renderer configured on `ChatClient` automatically apply to an Advisor's internal template?
7. In what scenarios do you need to write a custom `TemplateRenderer` implementation?

## Conclusion

`TemplateRenderer` is the placeholder substitution strategy used by `PromptTemplate`. Spring AI defaults to `StTemplateRenderer` with `{variable}` and checks missing variables in `THROW` mode. When templates contain JSON or code with many curly braces, choose different delimiters like `<variable>` and configure them consistently wherever prompts are built. For static templates, `NoOpTemplateRenderer` preserves content verbatim; for specialized requirements, you can implement a custom renderer. Choosing delimiters based on literal content, validating variables, and writing unit tests keep templates readable, stable, and less error-prone at runtime.

## References

- [Spring AI 2.1.0 – Prompts and TemplateRenderer](https://docs.spring.io/spring-ai/reference/api/prompt.html)
- [Spring AI 2.1.0 – ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI API – StTemplateRenderer.Builder](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/template/st/StTemplateRenderer.Builder.html)
- [Spring AI API – TemplateRenderer](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/template/TemplateRenderer.html)
- [Spring AI API – ValidationMode](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/template/ValidationMode.html)
