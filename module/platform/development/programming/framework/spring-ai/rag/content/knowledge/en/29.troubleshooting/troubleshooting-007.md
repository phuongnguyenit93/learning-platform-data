# Prompt Missing Placeholder or Advisor Template Not Applied

A RAG request may successfully retrieve documents while the model still answers as if no context were present. Another case is calling `ChatClient` and hitting a prompt-rendering exception due to a missing variable, or finding that the final prompt still contains literal `{query}`, `{context}`, or a business placeholder. These symptoms usually stem from confusing template scopes, passing parameters in the wrong place, failing to attach an advisor configuration to the request, or using variable names that differ from what the template expects.

In Spring AI, a prompt can be constructed from a system/user message template, a standalone `PromptTemplate`, or a template used by an advisor to combine the query and context. These templates can have distinct renderers and variable sources. Passing `.param("name", value)` on the user message does not automatically supply a variable of the same name to a separate template inside a RAG advisor. Similarly, declaring an advisor bean does not mean every `ChatClient` request automatically runs that advisor.

This lesson belongs to the **Troubleshooting** chapter of the **SPRING_AI_RAG** module. The module teaches how to build Retrieval-Augmented Generation applications with Spring AI, combining document loading and splitting, embeddings, vector stores, retrieval, and context augmentation for language models. The content emphasizes answer quality evaluation, citations, data protection, pipeline observability, and cost optimization.

After this lesson, learners will be able to:

- Distinguish system/user message templates from templates used by advisors.
- Identify which placeholder is missing and which variable source must supply it.
- Use `.param(...)`, `.params(...)`, and `PromptTemplate` in the right scope.
- Handle JSON literals or curly braces inside prompt templates.
- Verify whether `ContextualQueryAugmenter` receives the right `query` and `context`.
- Verify that `RetrievalAugmentationAdvisor` is attached to the right `ChatClient` request.
- Diagnose skipped advisors caused by configuration, ordering, or the wrong client bean.
- Write unit/integration tests to verify rendered prompts and confirm context actually reaches the model.
- Protect prompts, context, and sensitive data in logs/traces.

## 1. Recognizing Symptoms

Common manifestations:

| Symptom | Observed Sign | Common Cause |
|---|---|---|
| Request fails before calling model | Exception while creating/rendering prompt | Template has a variable that was not supplied |
| Prompt still contains `{query}` or `{context}` | Model sees literal placeholders | Renderer did not run, delimiter mismatch, or variable unresolved |
| Model answers as if no documents exist | RAG advisor did not run or context is empty | Advisor not attached to request, retriever returned empty, or query augmenter received no context |
| User message has variables, system message lacks them | Only part of the prompt was rendered | `.param(...)` was attached to the wrong message/template |
| JSON prompt breaks or loses braces | `{...}` interpreted as placeholders | JSON literals collide with template delimiters |
| Custom template has no effect | Prompt still uses default text | Custom augmenter/template was not wired into the active advisor |
| `call()` has context, `stream()` behaves differently | Divergence between the two execution paths | Different client/advisor, advisor does not support the call mode, or instrumentation wraps only one branch |
| Advisor runs yet context is missing | Retrieval returned results, yet final prompt lacks them | Wrong template variable, context key, or advisor ordering |

Before fixing anything, inspect what content the final prompt sent to the model actually contains. Do not conclude an advisor did not run solely from the model's answer; the advisor may have run while retrieval returned empty or the template failed to render context.

## 2. Distinguishing the Three Template Scopes

In a Spring AI RAG application, there are typically at least three scopes:

| Scope | Example | Variable Source |
|---|---|---|
| `ChatClient` message template | System message or user message containing `{question}` | `.param(...)`, `.params(...)`, or data passed to the message spec |
| Standalone `PromptTemplate` | Template rendered in a service before constructing `Prompt` | Variable map passed to `PromptTemplate` |
| Advisor template | Template combining query and retrieved context in a RAG advisor | Values supplied by the advisor/augmenter, such as `query` and `context` |

Identical placeholder names do not mean scopes automatically share data. For example, `.user(u -> u.text("{question}").param("question", question))` renders the user message. It does not automatically provide a `question` variable to another `PromptTemplate` inside a service or advisor.

Document each template along with its required variable list and the component responsible for supplying each variable. This is the fastest way to catch "param passed yet placeholder still missing" bugs.

## 3. Passing Variables to System and User Messages

With `ChatClient`, parameters can be attached directly inside the message spec:

```java
String answer = chatClient.prompt()
    .system(system -> system
        .text("You are an assistant for {organization}. Answer in {language}.")
        .param("organization", "Human Resources Department")
        .param("language", "English"))
    .user(user -> user
        .text("What does the {policyName} policy specify about {topic}?")
        .param("policyName", "annual leave")
        .param("topic", "request lead time"))
    .call()
    .content();
```

Each `.param(...)` belongs to the message spec currently being configured. If a placeholder sits in the system message, supply the variable on the system message; if it sits in the user message, supply it on the user message. Do not assume a variable declared on one message is always shared with another message.

When there are multiple variables, pass a map:

```java
Map<String, Object> userParams = Map.of(
    "policyName", "annual leave",
    "topic", "request lead time"
);

String answer = chatClient.prompt()
    .user(user -> user
        .text("What does the {policyName} policy specify about {topic}?")
        .params(userParams))
    .call()
    .content();
```

Check exact key names, including letter case. `{policyName}` and `{policyname}` are two different names. If a variable is `null`, empty, or wrongly typed, define the desired behavior explicitly rather than assuming the renderer handles it properly.

## 4. Using a Standalone `PromptTemplate`

When a service renders a prompt itself before calling the model, render the template with an explicit variable map:

```java
import java.util.Map;

import org.springframework.ai.chat.prompt.PromptTemplate;

PromptTemplate template = new PromptTemplate("""
    You are an assistant for looking up {domain}.
    Question: {question}
    Please answer in {language}.
    """);

String rendered = template.render(Map.of(
    "domain", "HR policies",
    "question", "How far in advance must an employee submit a leave request?",
    "language", "English"
));

String answer = chatClient.prompt()
    .user(rendered)
    .call()
    .content();
```

Here, `PromptTemplate` is rendered before `ChatClient` receives the content. `ChatClient`'s `.param(...)` cannot fix a separately rendered template if the service failed to pass variables into `template.render(...)`.

When debugging, distinguish whether the error happens at `PromptTemplate.render(...)` or at `ChatClient.prompt()`. Those two points can use different template renderers and variable sources.

## 5. Checking Placeholder Names and Parameter Maps

A template requires variables that match the supplied keys. Example:

```text
Template:
Document {documentName} is effective from {effectiveDate}.

Params:
document_name = "Leave Policy"
effectiveDate = "2026-11-01"
```

The template expects `documentName`, while the map only has `document_name`. These are two different keys. The fix is to standardize naming conventions and validate keys at the service boundary:

```java
Map<String, Object> params = new HashMap<>();
params.put("documentName", documentName);
params.put("effectiveDate", effectiveDate);

String rendered = template.render(params);
```

Common mistakes:

- Mismatched letter case.
- Template variable name differs from DTO field name.
- Variable sits inside a nested map while the template accesses it as a top-level variable.
- Passing `.param("query", ...)` on the user template while the advisor template expects variables supplied by the augmenter.
- Renaming a placeholder in the template without updating tests and callers.
- Passing an empty map because code built the map in another branch or forgot to attach it to the request.

Keep constants or DTOs for important keys if templates are reused across multiple places. Avoid scattering arbitrary variable name strings across classes.

## 6. Distinguishing Missing Variables from Empty Values

These two cases must be handled differently:

- **Missing variable:** the key does not exist in the parameter map.
- **Empty value:** the key exists, yet its value is `null`, `""`, or whitespace only.

Missing variables usually raise an error when the renderer requires a value. Empty values may render as an empty string or be handled differently depending on the renderer/version. Therefore, do not check only whether rendering succeeded; validate business requirements before rendering.

Example:

```java
static void requireNonBlank(Map<String, Object> params, String key) {
    Object value = params.get(key);
    if (!(value instanceof String text) || text.isBlank()) {
        throw new IllegalArgumentException(
            "Missing valid value for prompt parameter: " + key);
    }
}
```

Validate only mandatory variables. For optional variables, supply explicit defaults or use a separate template branch. Never let the model guess a mandatory value when the backend lacks data.

## 7. Curly Braces in JSON and Literal Content

Spring AI's default template renderer typically uses `{` and `}` as placeholder delimiters. If a prompt contains literal JSON, for example:

```json
{
  "status": "ANSWERED",
  "claims": [],
  "citations": []
}
```

the renderer may interpret parts inside curly braces as variable names. Symptoms can include missing-variable errors, substituted content, or templates failing to render as expected.

There are two ways to handle this:

1. Use different delimiters for the template, such as `<` and `>`, or a distinct token pair that does not appear in JSON.
2. Separate the JSON schema into a literal segment appended after rendering the template, if the architecture permits.

Example changing delimiters on the `ChatClient` builder:

```java
import org.springframework.ai.template.st.StTemplateRenderer;

var templateRenderer = StTemplateRenderer.builder()
    .startDelimiterToken('<')
    .endDelimiterToken('>')
    .build();

ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultTemplateRenderer(templateRenderer)
    .build();
```

The template then uses `<question>` instead of `{question}`. JSON literals keep `{` and `}` intact:

```text
Answer the question: <question>

Output JSON:
{
  "status": "ANSWERED",
  "claims": []
}
```

The renderer configured on the `ChatClient` builder affects only templates rendered through that configuration. A standalone `PromptTemplate` or an advisor with its own renderer may not inherit this setting. Inspect the renderer on the exact component generating the prompt.

## 8. The Advisor Template Is a Separate Scope

In RAG, an advisor can augment requests with data or rewrite message content before calling the model. `RetrievalAugmentationAdvisor` coordinates document retrieval and combines the query with context via a query augmenter. The augmenter's template requires the variables supplied by the augmenter itself.

A RAG template typically contains:

- The user's current query.
- Context constructed from retrieved documents.
- Instructions to answer based on context and how to handle empty context.

Exact variable names must match `ContextualQueryAugmenter`'s template contract in your Spring AI version. In common configurations, the template uses `{query}` and `{context}`. Do not rename them to `{question}` or `{documents}` if the augmenter does not supply those keys.

Example configuring an augmenter with a custom template:

```java
import org.springframework.ai.chat.prompt.PromptTemplate;
import org.springframework.ai.rag.generation.augmentation.ContextualQueryAugmenter;
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;

PromptTemplate ragPromptTemplate = new PromptTemplate("""
    You are an assistant that answers based on documents.

    Question:
    {query}

    Reference documents:
    {context}

    Only state claims supported by the documents.
    If the documents are insufficient, clearly state what cannot be confirmed.
    """);

var queryAugmenter = ContextualQueryAugmenter.builder()
    .promptTemplate(ragPromptTemplate)
    .allowEmptyContext(false)
    .build();

var ragAdvisor = RetrievalAugmentationAdvisor.builder()
    .documentRetriever(documentRetriever)
    .queryAugmenter(queryAugmenter)
    .build();
```

This configuration follows common Spring AI RAG APIs; packages and builder options must match your project's actual BOM. `documentRetriever` is a pre-configured application component. When customizing the template, keep the variables supplied by the augmenter and verify `allowEmptyContext` behavior for your version.

### 8.1. Do Not Confuse `query` with `context`

`query` is the question to be processed; `context` is the document content produced by retrieval. If the template contains only `{query}` without `{context}`, the advisor may run retrieval yet omit the evidence from the prompt. If the template contains `{context}` while the augmenter produces no context due to empty or filtered retrieval, handle the empty-context state per policy.

Do not rename `{context}` to `{documents}` just because the name sounds clearer. The template and augmenter must obey the exact same contract.

## 9. Ensuring the Custom Advisor Is Actually Attached to `ChatClient`

Declaring a bean does not automatically attach an advisor to every client. There are two standard approaches:

**Attach by default when building the client:**

```java
ChatClient ragChatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(ragAdvisor)
    .build();
```

**Attach for a specific request:**

```java
String answer = ragChatClient.prompt()
    .user(question)
    .call()
    .content();
```

Or if the client does not have default advisors:

```java
String answer = chatClient.prompt()
    .user(question)
    .advisors(ragAdvisor)
    .call()
    .content();
```

A common mistake is defining a `ragAdvisor` bean while the service injects a different `ChatClient` lacking `.defaultAdvisors(ragAdvisor)`, or creating two similarly named beans and injecting the wrong one. Check constructor injection, `@Qualifier`, `ChatClient.Builder` setup, and where the client is built.

Do not rely on a variable name like `ragChatClient` to conclude the advisor is attached. Inspect the actual configuration or write a test verifying the retriever is invoked when a request runs.

## 10. Distinguishing `.advisors(...)` from `.params(...)`

The two APIs serve different roles:

| API | Role |
|---|---|
| `.param(...)` / `.params(...)` in message spec | Supplies variables for the message template being rendered |
| `.advisors(...)` | Attaches advisors to the request or configures request advisors |
| `.defaultAdvisors(...)` | Registers default advisors on the `ChatClient` builder |
| `.advisors(spec -> spec.param(...))` | Passes advisor parameters via the advisor mechanism, not message template variables |
| `.toolContext(...)` | Passes context for tool execution; not prompt template parameters |

If an advisor requires custom configuration, consult that exact advisor's API. Do not pass `query` or `context` into the user message's `.param(...)` and assume `ContextualQueryAugmenter` will read them.

## 11. Checking Advisor Order and Interaction with Memory

When a request has multiple advisors, ordering affects what data is read or added before/after another advisor. For example, a RAG advisor and a memory advisor may both modify prompt content or conversation context.

When the final prompt lacks history or context:

1. List the advisors actually attached to the client/request.
2. Check `getOrder()` or order configuration per the release API.
3. Inspect which parts of the request each advisor reads and writes.
4. Verify query/context/history at the entry and exit of each advisor.
5. Temporarily test each advisor in isolation to narrow down interactions.

Do not shuffle order randomly "to see if it works". Explicitly state the intended ordering and test the final prompt's behavior. If one advisor requires context produced by an earlier advisor, the order must reflect that dependency.

## 12. Verifying Retrieval Returns Data Before Changing Templates

If the model answers as if lacking context, verify whether retrieval actually returns documents:

- Call the retriever standalone with the same query and filters.
- Inspect candidate count, source IDs, and metadata.
- Check tenant/ACL/version filters.
- Verify documents have non-empty text.
- Check whether a post-processor or reranker dropped all candidates.
- Verify the context augmenter receives the right document list.

If retrieval returns empty, changing the template will not conjure up evidence. Diagnose the vector store, query, filters, and corpus first. If retrieval returns documents yet the context template receives none, inspect the adapter/augmenter and template variables.

## 13. Distinguishing an Unapplied Template from Empty Context Policy

`ContextualQueryAugmenter` can be configured for cases where no documents are found. Depending on the version and settings, the augmenter may refuse to build the prompt when context is empty or use a dedicated template for that case.

If a request has no context:

- Check whether the retriever returned any results.
- Check `allowEmptyContext` and the release's default behavior.
- Check whether a custom prompt template was applied to the empty-context branch.
- Verify the response carries an appropriate insufficient-evidence state.

Do not use a fallback template to pretend documents exist. When context is empty, the prompt must instruct the model to abstain or state that no evidence was found within authorized scope.

## 14. Comparing Prompts Before and After the Advisor

To determine whether an advisor applied its template, observe the request at appropriate checkpoints:

| Checkpoint | What to Verify |
|---|---|
| Before advisor | User question and advisor list/order |
| After retriever | Document count, IDs, and required metadata |
| After query augmenter | Whether query/context were rendered into messages |
| Before chat model | Whether final prompt has context and any leftover placeholders |
| After model | Output status, claims, and citation IDs |

The Spring AI advisor API may not provide an identical public hook across every version to inspect the prompt after each advisor. You can instrument a custom advisor or use a test spy at the retriever/model boundary. Avoid writing full prompts containing sensitive data to production logs.

A useful signal is counting retrieved documents, evidence items placed into context, and prompt token count. If `retrieval.result_count > 0` while `context.evidence_count = 0`, the fault likely lies between the retriever and the augmenter.

## 15. Testing Templates with Unit Tests

Unit tests can verify that templates render all variables without calling a real model:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.prompt.PromptTemplate;

class RagPromptTemplateTest {

    @Test
    void rendersQuestionAndContext() {
        PromptTemplate template = new PromptTemplate("""
            Question: {query}
            Documents: {context}
            """);

        String rendered = template.render(Map.of(
            "query", "What is the lead time for submitting a leave request?",
            "context", "Requests must be submitted at least three business days in advance."
        ));

        assertThat(rendered)
            .contains("lead time for submitting a leave request")
            .contains("three business days")
            .doesNotContain("{query}", "{context}");
    }
}
```

This test verifies basic rendering. Add tests for missing variables, empty values, JSON literals, and custom delimiters matching the renderer your application actually uses. If exception behavior differs across versions, tests should assert your application's contract outcomes rather than depending on verbatim library error messages.

## 16. Verifying Advisor Execution with Integration Tests

You can mock the retriever and chat model or use spies to verify requests pass through the RAG advisor. The goal is to prove:

1. `DocumentRetriever.retrieve(...)` is called with the expected query.
2. Mocked documents are passed into the query augmenter.
3. The prompt sent to the model contains those documents' content.
4. The request does not hit a different `ChatClient` bypassing the advisor.

Example verifying the service calls the right advisor-equipped client:

```java
@Test
void requestUsesRagChatClient() {
    when(documentRetriever.retrieve(any(Query.class)))
        .thenReturn(List.of(new Document("Evidence test")));

    ragService.answer("Test question");

    verify(documentRetriever).retrieve(any(Query.class));
}
```

This illustrates test wiring; exact constructors and mocks depend on how your application structures services. To verify the final prompt, mock at the `ChatModel`/`ChatClient` boundary or test the advisor directly, then inspect the received `Prompt`/messages. Do not merely assert that the service returns a string, as a mock model can return a fixed string even when the advisor never ran.

## 17. Testing Fragile Template Edge Cases

Add tests for:

- Correct and complete placeholders.
- Missing a mandatory variable.
- Key letter-case mismatch.
- Null, empty string, and whitespace values.
- JSON object literals in the prompt.
- Document content containing curly braces.
- Templates with custom delimiters.
- Both `query` and `context` appearing together in the advisor template.
- Empty context and `allowEmptyContext`.
- Custom augmenter configured instead of the default.
- Advisor missing on a different `ChatClient` bean.
- Two advisors with order dependencies.
- Both `call()` and `stream()` if the application supports both.

## 18. Common Errors and Fixes

| Symptom | Possible Cause | Fix |
|---|---|---|
| Missing `{question}` during rendering | Key omitted or key name mismatch | Compare placeholders and params; validate before rendering |
| `.param()` called yet variable still missing | Param supplied to a different message or template | Pass variable to the right message/template owner |
| JSON prompt causes placeholder error | `{` and `}` treated as delimiters by renderer | Change delimiters or separate JSON literals from template |
| Model does not see retrieved context | Advisor unattached or context template fails to render | Check client wiring, augmenter, and final prompt |
| Custom template is ignored | Advisor uses default augmenter | Inject custom augmenter into the right advisor instance |
| Query exists yet context is empty | Retriever/filter returned empty or document lacks text | Check retrieval and empty-context policy |
| Context exists yet claims lack sources | Prompt lacks grounding instructions or evidence truncated | Check final context, claim-level citations, and token budget |
| Only one endpoint fails | Endpoint injects the wrong `ChatClient` bean | Check `@Qualifier`, bean config, and constructors |
| `call()` differs from `stream()` | Different client/advisor or uninstrumented branch | Compare configs and test both execution paths |
| Delimiter changed on template, advisor still errors | Advisor uses its own renderer | Configure renderer on the exact template owner |
| Output contains literal placeholder | Renderer did not run or delimiter tokens mismatch | Check render stage and template contract |
| Context empty yet model answers confidently | Empty-context policy/prompt does not enforce abstention | Configure insufficient-evidence behavior and validate status |

## 19. Step-by-Step Diagnostic Order

When encountering a prompt/advisor error, proceed in order:

1. Record request ID, pipeline version, `ChatClient` bean, and advisor list.
2. Identify which template is failing: system, user, standalone `PromptTemplate`, or advisor.
3. List all placeholders in that template.
4. Identify the component responsible for supplying each variable.
5. Compare actual keys, types, and values (without logging secrets or sensitive data).
6. Inspect the renderer and delimiters of that exact template owner.
7. Check whether JSON literals or document contents contain delimiter characters.
8. Verify the advisor is attached to the right request/client in the right order.
9. Inspect retriever output and context augmenter input/output.
10. Inspect the final prompt at a test boundary before the chat model.
11. Fix one root cause, add a reproduction test, and run regressions.

If the final prompt already contains the full query and context yet the model still fabricates facts, it is no longer a placeholder bug. Shift to diagnosing grounding, claim support, and generation; do not keep tweaking templates without evidence.

## 20. Observability and Safe Logging

Useful metrics:

| Metric | Meaning |
|---|---|
| `rag.prompt.render.failure` | Number of template rendering failures |
| `rag.prompt.missing_parameter` | Missing-variable errors by controlled template name |
| `rag.advisor.invocation` | Number of requests where the advisor actually ran |
| `rag.retrieval.result_count` | Number of documents returned by the retriever |
| `rag.context.evidence_count` | Number of evidence items included in final prompt |
| `rag.context.token_count` | Context tokens after rendering |
| `rag.prompt.unresolved_placeholder` | Prompts still containing unresolved placeholders |
| `rag.answer.empty_context` | Requests entering generation with empty context |

Traces should correlate the request with the advisor, retriever, augmenter, and chat model. You can attach `pipelineVersion`, `promptVersion`, `advisorName`, and `templateVersion` as controlled attributes.

Do not log API keys, access tokens, raw conversation history, or full retrieved documents. In production, logging the missing placeholder name and template version is usually enough to diagnose; retain full rendered prompts only in test fixtures or approved incidents with strict access controls.

## 21. Security When Rendering Prompts

Placeholder values can originate from users or retrieved documents. Treat them as untrusted data:

- Never interpolate secrets or credentials into prompts.
- Never allow document content to override system/developer instructions.
- Clearly separate instructions from context data.
- Cap value sizes to prevent prompt bloat.
- Validate and sanitize data for its purpose without stripping negations or business conditions.
- Never use template substitution as an authorization mechanism.
- Apply ACL/tenant filters before inserting documents into context.

A template renderer only performs string substitution. It does not escape HTML, verify sources, or defend against prompt injection on behalf of your security architecture.

## 22. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| `.param()` on user message supplies variables to every template | Params belong to the scope of the message/template being configured |
| Defining an advisor bean means every `ChatClient` runs it | Advisors must be attached via builder or request |
| `{context}` always appears automatically in the prompt | Augmenter must supply context and the template must render the right key |
| Renaming `{query}` to `{question}` has no effect | Template must match the augmenter's variable contract |
| `ChatClient`'s template renderer applies to every `PromptTemplate` | Standalone templates or advisors may use separate renderers |
| JSON literals do not affect templates | Curly braces can be parsed as placeholder delimiters |
| Retrieval returning results means the model saw context | Context may be filtered/truncated or augmenter failed to render |
| Prompt rendering succeeded means content is right | Still verify empty values, scope, ACLs, and grounding |
| Advisor did not run because the model answered wrong | Advisor may have run while retrieval was empty or context was omitted |

## 23. Implementation Checklist

- [ ] Identified the exact template owner: system, user, `PromptTemplate`, or advisor.
- [ ] Listed every placeholder and the provider of each variable.
- [ ] Key names match exact letter casing.
- [ ] Distinguished missing variables from empty/null values.
- [ ] `.param(...)` or `.params(...)` is attached to the right message/template.
- [ ] JSON literals and curly braces are handled with suitable delimiters.
- [ ] `ContextualQueryAugmenter` receives the right query and context.
- [ ] Custom augmenter/template is wired into the right `RetrievalAugmentationAdvisor`.
- [ ] Advisor is attached to the right `ChatClient` builder or request.
- [ ] Verified `ChatClient` bean and advisor ordering.
- [ ] Retrieval output and final context are verified independently.
- [ ] Empty context has an explicit policy and does not produce confident ungrounded answers.
- [ ] Unit tests cover rendering, missing params, JSON literals, and custom delimiters.
- [ ] Integration tests confirm retriever/advisor invocation and context in final prompt.
- [ ] Tested both `call()` and `stream()` if the application supports both modes.
- [ ] Metrics/traces never expose secrets, history, or sensitive documents.
- [ ] APIs and packages have been verified against the project's Spring AI BOM.

When a prompt lacks a placeholder or an advisor template is not applied, first identify the component owning the template and the source supplying the variables. System/user message parameters, standalone `PromptTemplate`s, and `ContextualQueryAugmenter` do not share variables automatically. Check key names, renderers, delimiters, `ChatClient` beans, and advisor wiring; then verify retrieval output and the final prompt before the model. Unit tests for rendering paired with integration tests for advisors catch configuration mistakes early and prevent confusing template bugs with retrieval or grounding bugs.
