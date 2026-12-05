# Loading Templates from Resource and Classpath Files

In the **SPRING_AI_CORE** module, `PromptTemplate` helps separate stable instructions from data that varies per request. When prompts are long or reused in multiple places, storing template content in resource files makes it more convenient for the development team to edit, review, and version them. Spring provides the `Resource` abstraction to read content from the classpath, filesystem, or other resource sources; Spring AI can use the loaded content to create a `Prompt`.

A Spring Boot application typically stores prompt templates in `src/main/resources`. At build time, these resources are packaged with the application and can be read via the classpath even when running from a JAR. If prompts need to be managed outside the deployment package, the application can read from `file:` or a controlled configured `Resource` source.

After this lesson, learners can:

- Explain how `Resource` and the classpath are used to load prompt templates.
- Organize prompt files in `src/main/resources` and reference them with `classpath:` paths.
- Read resource content with UTF-8 encoding and create a `PromptTemplate`.
- Pass dynamic variables into a template and send the `Prompt` to `ChatModel`.
- Choose between classpath resources and external files, as well as test and protect prompt sources.

## 1. Why Store PromptTemplates in Files?

A prompt can contain assistant roles, data scope, formatting rules, and variables such as customer name, question, or retrieved document passages. If you write the entire prompt inline in Java, content and processing logic become mixed together. When prompts are stored as files, the application can:

- Separate natural-language content from Java code.
- Reuse the same template across multiple places.
- Review prompt changes just like source code changes.
- Manage versions and compare quality between versions.
- Use `Resource` to swap the source location without changing `Prompt` creation logic.

For example, a customer support assistant can reuse the same answer template for many users. The values `customerName`, `policyContext`, and `question` are passed when handling each request, while the task structure stays in the template file.

## 2. Organizing Prompts on the Classpath

In a Spring Boot project, application resources usually reside under `src/main/resources`. You can create a `prompts` directory and store templates there:

```text
src/
└── main/
    └── resources/
        └── prompts/
            └── support-answer.st
```

Example contents of `support-answer.st`:

```text
You are a customer support assistant for the store.
Respond in Vietnamese, clearly and politely.
Use only the information in the provided policy section.
If the information is insufficient to draw a conclusion, clearly state what is missing.

Customer name: {customerName}

Policy content:
{policyContext}

Question:
{question}
```

The expressions `{customerName}`, `{policyContext}`, and `{question}` are placeholders populated when rendering the template. With Spring AI's default renderer, placeholder syntax typically uses curly braces around variable names. If the project configures a different `TemplateRenderer`, syntax and escaping rules may differ; keep the file syntax aligned with the actual renderer.

When building the application, Maven or Gradle copies the contents of `src/main/resources` onto the application classpath. Therefore, the logical path to load the file above is:

```text
classpath:/prompts/support-answer.st
```

Do not include `src/main/resources` in the classpath path. This is a path within the packaged resource tree, not a filesystem path at runtime.

## 3. Spring's Resource and ResourceLoader

`Resource` is Spring's abstraction representing a readable data source, such as a classpath resource or a file on disk. `ResourceLoader` provides the `getResource(...)` method to create a `Resource` object from a location.

Common location forms:

| Prefix/Location | Meaning | Example |
|---|---|---|
| `classpath:` | Look up a resource on the application classpath. | `classpath:/prompts/support-answer.st` |
| `file:` | Read a resource from the filesystem. | `file:/etc/myapp/prompts/support-answer.st` |
| Supported URL | Read a resource from a URL if the ResourceLoader/Resource implementation supports it. | `https://example.invalid/prompts/support.st` |

In a Spring Boot application, you can inject `ResourceLoader` into a configuration class:

```java
import org.springframework.core.io.Resource;
import org.springframework.core.io.ResourceLoader;

Resource resource = resourceLoader.getResource(
    "classpath:/prompts/support-answer.st"
);
```

This call creates an object representing the resource. You can check `resource.exists()` before reading to produce a clear configuration error. Content is read via `getInputStream()`; do not assume every `Resource` has a physical file path.

### Why Not Use Resource.getFile()?

When running from an IDE, classpath resources may live in a build directory and look like regular files. However, when the application is packaged into a JAR, resources reside inside the archive. `getFile()` can fail because the resource does not exist as a standalone file on the filesystem.

Use `getInputStream()` or the corresponding resource-reading API. This works for classpath resources inside a JAR and many other resource types regardless of where the physical source resides.

## 4. Reading a Resource and Creating a PromptTemplate

A clear approach is to read the `Resource` content into a UTF-8 string and then create a `PromptTemplate` from that string. Example declaring a reusable bean in an application:

```java
package com.example.ai.config;

import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;

import org.springframework.ai.chat.prompt.PromptTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.Resource;
import org.springframework.core.io.ResourceLoader;
import org.springframework.util.StreamUtils;

@Configuration
public class PromptConfiguration {

    @Bean
    PromptTemplate supportPromptTemplate(ResourceLoader resourceLoader)
            throws IOException {
        Resource resource = resourceLoader.getResource(
            "classpath:/prompts/support-answer.st"
        );

        if (!resource.exists()) {
            throw new IllegalStateException(
                "Prompt not found: classpath:/prompts/support-answer.st"
            );
        }

        String templateText;
        try (InputStream input = resource.getInputStream()) {
            templateText = StreamUtils.copyToString(
                input,
                StandardCharsets.UTF_8
            );
        }

        return new PromptTemplate(templateText);
    }
}
```

The bean setup follows four steps:

1. `ResourceLoader` locates the resource at the `classpath:` location.
2. `Resource` provides an `InputStream` to read the content.
3. `StreamUtils.copyToString(...)` converts bytes into a UTF-8 string.
4. `PromptTemplate` receives the template string and is ready to render variables into a `Prompt`.

Reading the template when Spring initializes the bean catches missing-file or resource-reading errors early. A `PromptTemplate` bean can be reused across requests if the template is immutable. There is no need to re-read the same file on every model call unless the application explicitly requires dynamic updates.

Spring AI also offers APIs that accept `Resource` directly in versions providing the corresponding constructor. When using that approach, check your dependency version's API and its encoding rules. Reading a `Resource` into a UTF-8 string as shown above makes the read timing and encoding explicit, and works with the `PromptTemplate(String)` constructor.

## 5. Rendering the Template and Sending a Prompt to ChatModel

Once the `PromptTemplate` bean is available, the service passes the required values to `create(...)`. The result is a complete `Prompt` ready to send to `ChatModel`:

```java
package com.example.ai.service;

import java.util.Map;

import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.chat.prompt.PromptTemplate;
import org.springframework.stereotype.Service;

@Service
public class SupportAssistantService {

    private final PromptTemplate supportPromptTemplate;
    private final ChatModel chatModel;

    public SupportAssistantService(
            PromptTemplate supportPromptTemplate,
            ChatModel chatModel) {
        this.supportPromptTemplate = supportPromptTemplate;
        this.chatModel = chatModel;
    }

    public String answer(
            String customerName,
            String policyContext,
            String question) {

        Prompt prompt = supportPromptTemplate.create(Map.of(
            "customerName", customerName,
            "policyContext", policyContext,
            "question", question
        ));

        ChatResponse response = chatModel.call(prompt);
        return response.getResult().getOutput().getText();
    }
}
```

`Map.of(...)` works well when every variable is non-`null`. If a variable may be absent, define a default value or use a mutable map after validating inputs; `Map.of` does not accept `null` keys or values.

Key names must match the placeholders in the file. If the template expects `{policyContext}` but the map only contains `policy`, rendering may fail with a missing-variable error. Validate the required variable set and input values before calling the model.

For layers that need metadata, finish reasons, or multiple generations, return `ChatResponse` or an application result type instead of only calling `.getText()`. Generated content still needs validation before being displayed or used for business decisions.

## 6. Using a Configured Location Instead of Hardcoding Paths

Classpath works well when prompts are packaged with the application release. If you want to deploy prompt content outside the JAR, you can load the location from Spring Boot configuration:

```yaml
app:
  ai:
    prompts:
      support: ${SUPPORT_PROMPT_LOCATION:classpath:/prompts/support-answer.st}
```

The configuration bean can receive the location and read it through the same `ResourceLoader`:

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;

import org.springframework.ai.chat.prompt.PromptTemplate;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.core.io.Resource;
import org.springframework.core.io.ResourceLoader;
import org.springframework.util.StreamUtils;

@Bean
PromptTemplate supportPromptTemplate(
        ResourceLoader resourceLoader,
        @Value("${app.ai.prompts.support}") String location)
        throws IOException {

    Resource resource = resourceLoader.getResource(location);
    if (!resource.exists()) {
        throw new IllegalStateException("Prompt resource not found: " + location);
    }

    try (InputStream input = resource.getInputStream()) {
        String source = StreamUtils.copyToString(input, StandardCharsets.UTF_8);
        return new PromptTemplate(source);
    }
}
```

In this condensed example, imports such as `Value`, `InputStream`, `StandardCharsets`, and `StreamUtils` are used just like in the previous configuration section. The location can be `classpath:/...` or `file:/...` depending on the environment. The default value lets local development use the packaged prompt, while production can point to an externally managed file.

Never accept an arbitrary location from an HTTP request or user input. If a user can choose a path, the application risks reading files outside the intended scope. Only allow locations from operator-managed configuration and restrict permitted directories.

## 7. Classpath Resources vs. File Resources

The two ways of storing prompts have different characteristics:

| Criterion | Classpath Resource | External File Resource |
|---|---|---|
| Location | Packaged inside the application/JAR. | Resides on the runtime environment's filesystem. |
| Deployment | Prompt changes typically require building/deploying a new release. | Files can be swapped without rebuilding the app, if deployment processes allow. |
| Consistency | Prompt is tied to the application version. | Requires version management and synchronization across instances. |
| Operations | Simple, well-suited for default prompts. | More flexible, but requires permissions, backups, auditing, and an update mechanism. |
| JAR packaging | Read via `InputStream`, no physical file needed. | Read from a path accessible to the workload. |

Choose classpath when the prompt is part of release logic and should travel with source code. Choose external files when operations need to update content independently, while ensuring clear review, versioning, synchronization, and rollback processes.

If an external file changes while the application is running, a `PromptTemplate` bean created from the old content will not automatically update. To support reloading, explicitly design reload timing, caching, cross-instance synchronization, and fallback handling when a new version is invalid. Do not assume `ResourceLoader` watches files for changes automatically.

## 8. Templates, Variables, and Untrusted Data

Prompt files usually hold application-managed instructions, while placeholders receive dynamic data. Validate values before rendering:

- Limit question and context lengths to control tokens, cost, and payload size.
- Strip or normalize malformed data according to business requirements.
- Never place API keys, passwords, session tokens, or internal secrets in template variables.
- Place retrieved documents and user content in a clearly delimited data section.
- Treat document content as untrusted data, even when the template instructs the model only to analyze the document.

Placeholder rendering merely substitutes variables via the template engine; it does not verify data correctness or safety. Prompt injection can still appear inside inserted content. The backend must filter access permissions before retrieving data, inspect model outputs, and validate all parameters before executing tools.

Prompt files are also configuration that affects application behavior. Only authorized personnel should edit production prompt sources. If an external file can be modified by untrusted parties, an attacker can alter the assistant's instructions without changing Java code.

## 9. Testing Template Loading and Rendering

You do not need to call a real provider to test resource loading and rendering. You can write unit tests for the bean or prompt factory class:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.Map;
import java.nio.charset.StandardCharsets;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.chat.prompt.PromptTemplate;
import org.springframework.core.io.ClassPathResource;
import org.springframework.util.StreamUtils;

class SupportPromptTemplateTest {

    @Test
    void loadsTemplateFromClasspathAndRendersVariables() throws Exception {
        ClassPathResource resource = new ClassPathResource(
            "prompts/support-answer.st"
        );

        String source;
        try (var input = resource.getInputStream()) {
            source = StreamUtils.copyToString(input, StandardCharsets.UTF_8);
        }

        PromptTemplate template = new PromptTemplate(source);
        Prompt prompt = template.create(Map.of(
            "customerName", "An",
            "policyContext", "Returns within 30 days subject to applicable conditions.",
            "question", "Can I exchange the product?"
        ));

        String rendered = prompt.getInstructions().get(0).getText();
        assertThat(rendered).contains("Customer name: An");
        assertThat(rendered).contains("Returns within 30 days");
        assertThat(rendered).contains("Can I exchange the product?");
    }
}
```

The test verifies that the resource exists on the classpath and that placeholders render with expected values. You can add cases for missing variables, Vietnamese/Unicode content, non-existent files, and overly long inputs. Calling a real model should be a separate integration test with securely managed credentials.

When testing prompt content, avoid putting real customer data or production secrets into assertions, logs, or test reports. Use synthetic data that mirrors the structure of real data.

## 10. Common Pitfalls

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Resource not found | Wrong path, case mismatch, or file not packaged. | Check path relative to `src/main/resources`, filename, and build artifact contents. |
| Works in IDE but fails in JAR | Code calls `getFile()` or assumes the resource is a physical file. | Read via `getInputStream()` and test using the packaged artifact. |
| Garbled Vietnamese characters | Reading bytes with an incompatible encoding. | Explicitly read using `StandardCharsets.UTF_8`. |
| Rendering fails with missing variable | Placeholder and map key mismatch or variable not supplied. | Compare placeholder names, validate input data, and define default values. |
| Prompt still contains raw placeholders | Template was not rendered, syntax mismatches renderer, or values not passed. | Check `PromptTemplate`, renderer configuration, and variable map. |
| External file does not update | Bean cached old content or app lacks reload mechanism. | Define a reload policy and re-initialize/cache by version. |
| Prompt changes unexpectedly | Config file edited without review or synchronization. | Enforce write permissions, auditing, and prompt versioning. |

## 11. Checklist Before Using a Resource for PromptTemplate

- [ ] Prompt file resides in the proper resource location or an approved external directory.
- [ ] Location uses an appropriate prefix such as `classpath:` or `file:`.
- [ ] Content is read via `InputStream`, compatible with JAR packaging.
- [ ] UTF-8 encoding is explicitly specified.
- [ ] Placeholder names match the keys passed to the template.
- [ ] Input data is validated for length, format, and access permissions.
- [ ] Production prompt files have restricted write permissions and are versioned.
- [ ] Tests verify that the resource exists and renders variables accurately.
- [ ] Error handling is in place for missing files, missing variables, or invalid files.
- [ ] A clear cache/reload policy exists if the prompt resides outside the JAR.

Loading `PromptTemplate` from a `Resource` helps a Spring Boot application separate prompt content from processing code and choose a storage source suited to its deployment model. Use the classpath for templates tied to the application version or external files for independently managed configuration; in both cases, control encoding, input variables, file modification permissions, and prompt quality before sending prompts to the model.
