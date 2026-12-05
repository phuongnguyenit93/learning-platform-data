# Handling Braces in JSON, Source Code, and Template Text

Spring AI uses templates to inject dynamic data into prompts. With the default renderer, curly brace pairs { and } are used to identify variables. This convention works well for templates like "Hello {name}", but it can conflict with JSON, Java code, expressions, or technical documents that use those same braces as literal characters.

For example, a prompt asking the model to return JSON might contain { "status": "ok" }. If this text is sent verbatim through PromptTemplate with the default renderer, the template engine may treat the content inside curly braces as a template expression rather than JSON to preserve. Appropriate solutions include choosing different variable delimiters, passing complex text blocks as data values, or disabling rendering when a prompt is already complete.

## 1. Why Do Curly Braces Cause Conflicts?

PromptTemplate uses a TemplateRenderer to substitute variables in a template. Spring AI's default renderer is StTemplateRenderer, based on StringTemplate. Under the default configuration, variables are written with { and }:

~~~java
PromptTemplate template = new PromptTemplate(
    "Hello {name}. Please explain {topic} in Vietnamese."
);

String prompt = template.render(Map.of(
    "name", "Lan",
    "topic", "dependency injection"
));
~~~

The rendered output:

~~~text
Hello Lan. Please explain dependency injection in Vietnamese.
~~~

This syntax is easy to read when template content is mostly natural text. However, JSON and many programming languages also use {}:

~~~text
Please respond using this JSON structure:
{
  "name": "string",
  "active": true,
  "roles": ["admin", "editor"]
}
~~~

When the default renderer parses this block, JSON braces may be interpreted as template expression delimiters. Depending on the content, rendering may throw a template syntax error or treat property names as variables that need to be supplied. Using Java text blocks, multi-line strings, or reading prompts from files does not automatically avoid this conflict: the renderer still parses the template content.

## 2. Approach 1: Changing StTemplateRenderer Delimiters

This approach is suitable when a template must contain significant JSON, source code, or text with curly braces. Spring AI lets you configure the start and end characters for variables through StTemplateRenderer.Builder.

Example using « and » as delimiters:

~~~java
StTemplateRenderer renderer = StTemplateRenderer.builder()
    .startDelimiterToken('«')
    .endDelimiterToken('»')
    .build();

PromptTemplate template = PromptTemplate.builder()
    .renderer(renderer)
    .template("""
        You are a data extraction assistant.
        Read the request and respond with a JSON object matching this structure:
        {
          "customerName": "string",
          "orderId": "string",
          "isUrgent": true
        }

        Request to process:
        «request»
        """)
    .build();

String prompt = template.render(Map.of(
    "request", "Customer An Nguyen is asking about order ORD-2048."
));
~~~

After rendering, the JSON portion retains its curly braces intact, while «request» is replaced with the input content. Choose delimiters that rarely appear in JSON, source code, and business text. The characters « and » are an example; a project can choose another character pair as long as the two characters are distinct and do not appear unintentionally in the template.

If a template contains Java code with generics such as Map<String, Integer>, the pair < and > can also cause conflicts if chosen as delimiters. When prompts contain multiple languages or nested syntax, pick uncommon delimiters like « and » instead of < and >.

### 2.1. Configuring Delimiters on ChatClient

When building prompts via ChatClient's fluent API, you can configure a renderer for a single request:

~~~java
StTemplateRenderer renderer = StTemplateRenderer.builder()
    .startDelimiterToken('«')
    .endDelimiterToken('»')
    .build();

String answer = chatClient.prompt()
    .user(user -> user
        .text("""
            Analyze the following JSON snippet and list the important fields:
            {
              "orderId": "ORD-2048",
              "status": "SHIPPED"
            }

            Question: «question»
            """)
        .param("question", "What is the current status of this order?"))
    .templateRenderer(renderer)
    .call()
    .content();
~~~

If every prompt on a client follows the same convention, you can set a default renderer on the builder:

~~~java
ChatClient jsonChatClient = ChatClient.builder(chatModel)
    .defaultTemplateRenderer(
        StTemplateRenderer.builder()
            .startDelimiterToken('«')
            .endDelimiterToken('»')
            .build()
    )
    .build();
~~~

A renderer configured directly on a request or client applies to system/user content produced by the ChatClient call chain. Internal templates inside Advisors, such as QuestionAnswerAdvisor's template, have their own configuration mechanisms. Changing delimiters on ChatClient does not automatically change delimiters inside an Advisor's template.

## 3. Approach 2: Passing JSON or Code Blocks as a Variable

If there are only a few JSON or code blocks that need to stay intact, you can store them in a variable and insert that variable into the template. The main template keeps the default {variable} syntax, while braces inside the passed value are treated simply as inserted data.

~~~java
String jsonExample = """
    {
      "id": "string",
      "createdAt": "ISO-8601 timestamp",
      "items": []
    }
    """;

PromptTemplate template = new PromptTemplate("""
    Explain the meaning of each field in the following JSON:
    {jsonExample}

    Question: {question}
    """);

String prompt = template.render(Map.of(
    "jsonExample", jsonExample,
    "question", "What kind of data should the items field hold?"
));
~~~

The renderer parses the base template and substitutes the variable's value into the corresponding position. This approach separates complex static content from template structure. It can also be applied to source code:

~~~java
String sourceCode = """
    public Map<String, Integer> countWords(String text) {
        Map<String, Integer> counts = new HashMap<>();
        for (String word : text.split("\\\\s+")) {
            counts.merge(word, 1, Integer::sum);
        }
        return counts;
    }
    """;

PromptTemplate template = new PromptTemplate("""
    Please explain the following Java snippet step by step:
    {sourceCode}

    Focus area to explain: {focus}
    """);

String prompt = template.render(Map.of(
    "sourceCode", sourceCode,
    "focus", "How Map.merge updates occurrence counts"
));
~~~

This is often a good option when code or JSON is generated from application data, stored in a separate file, or read from another source. Never concatenate user input directly into the template string before rendering; pass data via a map or ChatClient parameters to preserve the boundary between template and values.

## 4. Approach 3: Using NoOpTemplateRenderer When No Substitution Is Needed

If a prompt is already complete and has no template variables, you can use NoOpTemplateRenderer. This renderer returns the template string verbatim without parsing delimiters:

~~~java
String promptText = """
    Please read the following JSON structure:
    {
      "service": "spring-ai",
      "enabled": true
    }

    Explain the role of each property.
    """;

PromptTemplate template = PromptTemplate.builder()
    .renderer(new NoOpTemplateRenderer())
    .template(promptText)
    .build();

String prompt = template.render();
~~~

No-op means no variable substitution is performed. If the template contains {question} or custom delimiters expecting replacement values, this renderer leaves those placeholders untouched. Therefore, only use it when the content is completely static or the application has already performed controlled substitution beforehand.

With ChatClient, you can also pass new NoOpTemplateRenderer() via templateRenderer(...) or defaultTemplateRenderer(...) if the entire request content is already complete and needs no interpolation.

## 5. Handling Source Code with Multiple Bracket Types

Source code often contains multiple characters that simultaneously carry meaning for a template engine:

| Syntax in Code | Example | Risk When Using Default {} Delimiters |
| --- | --- | --- |
| Code block | if (valid) { ... } | Block braces may be parsed as a template expression |
| Class or record | record User(String name) {} | Empty brace pair may render the template invalid |
| Java generics | Map<String, List<Integer>> | Does not conflict with {}, but conflicts if < and > are chosen as delimiters |
| JSON object | {"id": 10} | Curly braces conflict directly with default delimiters |
| Actual placeholder | {className} | Must be rendered into a value |

Example template requesting an explanation of a Java class containing both generics and blocks:

~~~java
String codeTemplate = """
    Please explain the following Java class:

    public class Repository<T, ID> {
        private final Map<ID, T> records = new HashMap<>();

        public Optional<T> findById(ID id) {
            return Optional.ofNullable(records.get(id));
        }
    }

    Class name to focus on: «className»
    """;

PromptTemplate template = PromptTemplate.builder()
    .renderer(StTemplateRenderer.builder()
        .startDelimiterToken('«')
        .endDelimiterToken('»')
        .build())
    .template(codeTemplate)
    .build();

String prompt = template.render(Map.of("className", "Repository"));
~~~

Changing delimiters preserves both block curly braces and generic < > angle brackets intact. For long prompts spanning multiple languages, choose one consistent delimiter pair across the template suite and document the convention clearly in project documentation.

## 6. Using Custom Delimiters with ChatClient and PromptTemplate

Both APIs can share the same renderer:

| API | Configuration Method | When Appropriate |
| --- | --- | --- |
| PromptTemplate | PromptTemplate.builder().renderer(renderer) | Creating prompts or messages at a low level, storing templates as separate objects |
| ChatClient per request | .templateRenderer(renderer) | A specific request contains special JSON/code |
| ChatClient.Builder | .defaultTemplateRenderer(renderer) | All direct prompts on the client use the same delimiters |
| No rendering | new NoOpTemplateRenderer() | Prompt is complete with no variables to substitute |

Example using a shared renderer:

~~~java
private static final StTemplateRenderer TECHNICAL_RENDERER =
    StTemplateRenderer.builder()
        .startDelimiterToken('«')
        .endDelimiterToken('»')
        .build();

PromptTemplate promptTemplate = PromptTemplate.builder()
    .renderer(TECHNICAL_RENDERER)
    .template("""
        Analyze this configuration snippet:
        {
          "spring": {
            "application": {
              "name": "«applicationName»"
            }
          }
        }
        """)
    .build();

Prompt prompt = promptTemplate.create(Map.of(
    "applicationName", "learning-platform"
));
~~~

When sharing a renderer, ensure all templates are rendered using the matching delimiter convention. A template written with {name} will not be interpolated if its renderer has switched to «name».

## 7. Detecting Missing Variables and Misnamed Variables

StTemplateRenderer checks variables in a template according to ValidationMode. The default is THROW: if the template references a variable that is not supplied, the renderer throws an exception. The other two modes are:

| Mode | Behavior | Recommendation |
| --- | --- | --- |
| THROW | Throws an exception when missing or mismatched variables are detected | Recommended to catch template errors early |
| WARN | Logs a warning and continues rendering | Use only with clear justification; unsuitable as a production default |
| NONE | Skips variable validation | Use only when the application fully controls data integrity |

Example configuring the default validation mode:

~~~java
StTemplateRenderer renderer = StTemplateRenderer.builder()
    .validationMode(ValidationMode.THROW)
    .build();
~~~

For templates using custom delimiters, verify exact variable names under those delimiters. For example, «request» expects a map key named request. If misspelled as «requset», the error surfaces at render time rather than silently sending a prompt with missing data.

Certain names like first, rest, or length can also be recognized as StringTemplate built-in function names. If a template actually uses built-in functions, you can call validateStFunctions() on the builder so validation does not treat those function names as mandatory input variables.

## 8. Storing Templates in Resources or Separate Files

Long prompts with JSON Schemas, code examples, or multi-line instructions are often easier to manage when placed in resource files. Spring AI supports Resource for templates:

~~~java
@Value("classpath:/prompts/review-code.st")
private Resource reviewCodeResource;

PromptTemplate promptTemplate = new PromptTemplate(reviewCodeResource);
~~~

If the file uses default delimiters, JSON or source-code braces in the file still risk conflicting. Pick a delimiter convention for file contents and ensure the renderer uses that exact convention. When a custom renderer is needed, construct PromptTemplate via the builder and attach the corresponding renderer before rendering.

Treat prompts as part of source code: use meaningful filenames, store sample inputs, validate required variables, and version changes that may alter model behavior.

## 9. Distinguishing Template Errors from Output JSON Errors

These two kinds of errors happen at different stages:

| Stage | Error Example | Resolution |
| --- | --- | --- |
| Template rendering | JSON literal treated as a variable or template expression | Change delimiters, pass JSON via a variable, or use NoOp renderer |
| Variable validation | Missing question, misspelled customerId | Cross-check placeholder names against the parameter map |
| Model generation | Model returns introductory prose before JSON | Improve the prompt or use structured output if supported by the provider |
| JSON parsing | Missing comma, wrong data type, incomplete JSON | Parse, validate schema, and handle output errors |

Successful rendering only proves the template was assembled into a string. It does not prove the model will return valid JSON. If the application requires machine-readable data, parse the result, validate its schema and value domains before using it. Where appropriate, prefer structured output or provider-side schema constraints rather than relying solely on natural-language instructions.

## 10. Testing Templates Containing Braces

You do not need to call a real model to verify rendering. You can write unit tests against the rendered string:

~~~java
class PromptTemplateTest {

    @Test
    void keepsJsonBracesAndRendersOnlyTheQuestion() {
        PromptTemplate template = PromptTemplate.builder()
            .renderer(StTemplateRenderer.builder()
                .startDelimiterToken('«')
                .endDelimiterToken('»')
                .build())
            .template("""
                Return JSON with this shape:
                {
                  "answer": "string",
                  "ok": true
                }
                Question: «question»
                """)
            .build();

        String rendered = template.render(Map.of(
            "question", "Explain ChatClient"
        ));

        assertThat(rendered).contains("{", "}", "\"answer\"", "\"ok\"");
        assertThat(rendered).contains("Question: Explain ChatClient");
        assertThat(rendered).doesNotContain("«question»");
    }
}
~~~

Additional test cases to cover:

- Templates containing nested JSON objects and arrays.
- Templates containing Java classes, blocks, annotations, and generics.
- Input values containing curly braces, double quotes, or multiple lines.
- Missing required variables and misspelled variable names.
- Ensuring templates do not accidentally use the chosen delimiter in ordinary prose.
- Ensuring the NoOp renderer preserves all content verbatim, including unrendered placeholders.
- Ensuring templates loaded from a Resource still use the chosen renderer.

In tests, assert both that braces are preserved intact and that placeholders are substituted properly. Checking only that no exception occurred is insufficient because the prompt could still lose part of its JSON or source code.

## 11. Common Pitfalls and Fixes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Template with JSON errors on render | {} treated as variable syntax | Change delimiters to another character pair |
| Java code errors when using < > delimiters | Generic List<String> treated as a placeholder | Pick uncommon delimiters such as « » |
| Outgoing prompt still has literal {question} | Using NoOp renderer or mismatched delimiters | Choose a template-processing renderer and pass the right map |
| Missing-variable error | Placeholder and map key names do not match | Use ValidationMode.THROW and verify variable names |
| Changed ChatClient renderer but RAG template still fails | Advisor has its own template | Configure the renderer in the Advisor's template |
| Prompt renders fine but returned JSON is invalid | Model did not follow requested formatting | Parse and validate, consider structured output |
| User content breaks template | Concatenating input directly into the template string | Pass input as variable values |

Avoid doubling braces like {{ and }} out of habit from other template engines without verifying StringTemplate's behavior. Spring AI provides explicit delimiter configuration; using the right renderer is cleaner to read and easier to test.

## 12. Workflow for Choosing an Approach

When a prompt contains JSON, source code, or heavily braced text, decide in this order:

1. Identify which parts are true variables to substitute and which content must remain literal.
2. If the template contains many literal {} characters, change StTemplateRenderer delimiters.
3. If only one complex JSON/code block is needed, consider passing that block as a data variable.
4. If there are no variables at all, use NoOpTemplateRenderer or build messages directly.
5. If using ChatClient with an Advisor, check the Advisor's own renderer separately.
6. Render and unit-test the final string before sending it to the model.
7. Parse and validate output if the application requires exact JSON or structured data.

## 13. References

- [Spring AI Reference — Prompt API](https://docs.spring.io/spring-ai/reference/api/prompt.html): PromptTemplate, TemplateRenderer, StTemplateRenderer, custom delimiters, and variable validation.
- [Spring AI Reference — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): template variables, templateRenderer(), and defaultTemplateRenderer().
- [Spring AI API — StTemplateRenderer.Builder](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/template/st/StTemplateRenderer.Builder.html): delimiter configuration and validation.
- [Spring AI API — ValidationMode](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/template/ValidationMode.html): THROW, WARN, and NONE modes.
- [StringTemplate 4 — Templates](https://github.com/antlr/stringtemplate4/blob/master/doc/templates.md): StringTemplate template syntax and delimiter escaping.

API examples in this lesson are based on Spring AI 2.1.0 documentation. For other versions, verify the corresponding packages and methods before applying.
