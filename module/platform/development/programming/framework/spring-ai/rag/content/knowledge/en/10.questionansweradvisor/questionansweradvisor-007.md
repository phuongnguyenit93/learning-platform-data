# Distinguishing Advisor Templates from ChatClient's TemplateRenderer

## Why Distinguish Between the Two Template Mechanisms?

In a Retrieval-Augmented Generation (RAG) application, a question typically passes through multiple steps before reaching the language model. The application may construct system and user message content, and then an advisor retrieves documents and merges the evidence into the prompt. Both steps can use templates, yet they solve two different problems.

**QuestionAnswerAdvisor's template** describes how the advisor combines the question with the retrieved document passages. This template determines where the context is placed, how the model is instructed to use evidence, and how the question is presented in the augmented prompt.

**ChatClient's TemplateRenderer** is the rendering mechanism for messages built by the application through `ChatClient`. It replaces placeholders with parameters passed when constructing system or user messages. This mechanism governs placeholder syntax and variable substitution inside `ChatClient`'s templates.

Both mechanisms can appear together in a single RAG request, but they belong to two different processing layers. Changing `ChatClient`'s `TemplateRenderer` does not automatically alter the template `QuestionAnswerAdvisor` uses to merge context. Conversely, editing the advisor's template does not change how `ChatClient` renders application-constructed messages.

This lesson belongs to the **SPRING_AI_RAG** module, which focuses on building RAG applications with Spring AI—from document ingestion and chunking, embeddings, vector stores, retrieval, and context augmentation to answer evaluation, citations, data protection, pipeline observability, and cost optimization. Understanding both template mechanisms helps control prompts and prevent placeholder errors when integrating advisors.

## What Does QuestionAnswerAdvisor Do?

`QuestionAnswerAdvisor` is a Spring AI advisor that uses a vector store to find `Document` items relevant to a question and appends the found content to the prompt sent to the model. The application supplies a `VectorStore`; the advisor uses search settings such as maximum result count, similarity threshold, and metadata filters if configured.

High-level flow:

~~~mermaid
flowchart TD
    A[App creates ChatClient prompt] --> B[ChatClient renders system/user template]
    B --> C[Advisor chain]
    C --> D[QuestionAnswerAdvisor]
    D --> E[Build search query]
    E --> F[(VectorStore)]
    F --> G[Retrieved Documents]
    G --> H[Advisor renders augmented template]
    H --> I[Prompt with question and context]
    I --> J[ChatModel]
    J --> K[Response back to app]
~~~

The advisor typically supplies context via a dedicated variable, commonly `question_answer_context`, and passes the question content via `query` in its template. The advisor's default template uses these values to place retrieved documents and the question into a complete instruction.

The default template section can be conceptualized as:

~~~text
Context information is below.
---------------------
{question_answer_context}
---------------------
Given the context information and not prior knowledge,
answer the query.
Query: {query}
Answer:
~~~

This content illustrates the structure and key variable names. The actual default template may vary across Spring AI versions. When replacing the template, check the API and default template of your exact dependency, and preserve the placeholders supplied by the advisor.

## QuestionAnswerAdvisor's Template

The advisor's template focuses on the **post-retrieval prompt**. It lets the application specify:

- Where found document content is inserted.
- How the model uses context as evidence.
- How to handle cases where documents are insufficient to answer.
- How the question is presented alongside the context.
- Constraints such as not fabricating facts or extrapolating beyond sources.

Example custom template configuration:

~~~java
import org.springframework.ai.chat.prompt.PromptTemplate;
import org.springframework.ai.chat.client.advisor.vectorstore.QuestionAnswerAdvisor;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

PromptTemplate advisorTemplate = new PromptTemplate("""
    You are an assistant that answers based on the provided documents.

    Retrieved context:
    --------------------
    {question_answer_context}
    --------------------

    Use only the context above as evidence for knowledge base information.
    If the context does not contain the answer, clearly state that no supporting evidence was found.
    Do not fabricate document names, URLs, or page numbers.

    Question:
    {query}

    Answer clearly in English and cite sources whenever possible.
    """);

QuestionAnswerAdvisor qaAdvisor =
        QuestionAnswerAdvisor.builder(vectorStore)
                .searchRequest(SearchRequest.builder()
                        .topK(5)
                        .similarityThreshold(0.72)
                        .build())
                .promptTemplate(advisorTemplate)
                .build();
~~~

The `topK` and `similarityThreshold` values are illustrative parameters. Evaluate on a real question set to choose appropriate thresholds and result counts. Here `PromptTemplate` belongs to the advisor's configuration; it uses variables supplied by the `QuestionAnswerAdvisor` flow to construct augmented content.

Do not remove the `{question_answer_context}` placeholder and expect retrieved documents to still appear in the prompt. If the template lacks the context variable or uses a different variable name than the advisor supplies, the model may receive only the question with no evidence.

Similarly, if the template omits `{query}`, the user's question may not be placed into the augmented prompt as expected. When modifying the template, verify both the question and retrieved chunks in the final prompt in a development environment, while avoiding logging sensitive content.

The advisor's template does not decide which documents are found. That is determined by `SearchRequest`, `VectorStore`, the embedding model, metadata filters, and indexed data. The template only specifies how the question and context are presented after retrieval.

## ChatClient's TemplateRenderer

`ChatClient` lets the application write system or user messages as templates with placeholders. When creating a message, the application provides matching parameters for the renderer to substitute variables.

For example, the application's message has a `question` variable:

~~~java
String question = "What are the steps in the API key revocation process?";

String answer = chatClient.prompt()
        .user(user -> user
                .text("Please answer the following question: {question}")
                .param("question", question))
        .call()
        .content();
~~~

In this example, `{question}` belongs to the user message template created by `ChatClient`. `ChatClient` uses its configured `TemplateRenderer` to render that message with the `question` parameter.

You can configure a default renderer for `ChatClient`. The next example switches delimiters from curly braces to angle brackets to avoid conflicts when messages contain JSON or brace-heavy content:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.template.st.StTemplateRenderer;

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultTemplateRenderer(StTemplateRenderer.builder()
                .startDelimiterToken('<')
                .endDelimiterToken('>')
                .build())
        .build();
~~~

Once delimiters are changed, `ChatClient` message templates must use the new syntax:

~~~java
String answer = chatClient.prompt()
        .user(user -> user
                .text("Please answer the question: <question>")
                .param("question", question))
        .call()
        .content();
~~~

The configuration above affects `ChatClient`'s template rendering. It does not mean placeholders inside `QuestionAnswerAdvisor`'s own template automatically change from `{...}` to `<...>`. The advisor's template is created and rendered via its own template mechanism.

Package names, delimiter types, and builder APIs may differ between Spring AI versions. Check your exact dependency version when integrating; the snippet above illustrates common `StTemplateRenderer` configuration.

## How Do the Two Mechanisms Differ?

| Criterion | QuestionAnswerAdvisor Template | ChatClient TemplateRenderer |
|---|---|---|
| Scope | Augmented prompt built by the advisor after retrieval | System/user messages constructed by the app via ChatClient |
| Purpose | Places the question and retrieved context into the RAG prompt structure | Substitutes placeholders in message templates with parameters |
| Timing | During advisor request processing and context augmentation | When ChatClient renders message content from templates |
| Common variables | `query`, `question_answer_context` | App-declared variable names, e.g., `question`, `language`, `audience` |
| Configuration object | `PromptTemplate` passed to the advisor | `TemplateRenderer` configured on `ChatClient.Builder` |
| Impact of changes | How the model receives evidence and question in the RAG prompt | How application-created messages are rendered |
| Not responsible for | Does not dictate render syntax for all ChatClient messages | Does not execute vector search or select chunks |

Both can be used together. For instance, `ChatClient` renders the application's question and language instructions; then `QuestionAnswerAdvisor` retrieves documents and merges context using the advisor's own template.

## Combining QuestionAnswerAdvisor with ChatClient

The following example shows both configuration layers in one application. The advisor template retains RAG placeholders; `ChatClient`'s `TemplateRenderer` is configured so application-built messages use custom delimiters.

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.prompt.PromptTemplate;
import org.springframework.ai.chat.client.advisor.vectorstore.QuestionAnswerAdvisor;
import org.springframework.ai.template.st.StTemplateRenderer;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

PromptTemplate advisorTemplate = new PromptTemplate("""
    Use the following documents as evidence:
    {question_answer_context}

    If the documents lack sufficient evidence, clearly state so.
    Question: {query}
    """);

QuestionAnswerAdvisor qaAdvisor =
        QuestionAnswerAdvisor.builder(vectorStore)
                .searchRequest(SearchRequest.builder()
                        .topK(5)
                        .build())
                .promptTemplate(advisorTemplate)
                .build();

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultTemplateRenderer(StTemplateRenderer.builder()
                .startDelimiterToken('<')
                .endDelimiterToken('>')
                .build())
        .defaultAdvisors(qaAdvisor)
        .build();

String answer = chatClient.prompt()
        .user(user -> user
                .text("Answer the following question in <language>: <question>")
                .param("language", "English")
                .param("question", question))
        .call()
        .content();
~~~

In this example:

1. `ChatClient` renders the user message using the `language` and `question` parameters with `<...>` delimiters.
2. The advisor chain receives the constructed request.
3. `QuestionAnswerAdvisor` uses the question to search for `Document` items in the vector store.
4. The advisor applies `advisorTemplate` to place `question_answer_context` and `query` into the RAG prompt.
5. The chat model receives the context-augmented prompt and generates an answer.

The key rule is never to put advisor-specific placeholders inside a `ChatClient` message in a way where `ChatClient`'s renderer tries to substitute them before the advisor runs. Keep `question_answer_context` inside the advisor's template, where it is populated from retrieval results.

## Avoiding Placeholder and Delimiter Conflicts

Several bugs arise when both template mechanisms use identical syntax.

### Advisor Placeholder Rendered Too Early

Suppose an application puts the string `{question_answer_context}` directly into `ChatClient`'s user message. If `ChatClient`'s renderer tries to render that string before `QuestionAnswerAdvisor` retrieves documents, the variable does not yet exist and rendering can fail or produce unintended output.

A clean separation is:

- Place `{question_answer_context}` in `QuestionAnswerAdvisor`'s `PromptTemplate`.
- Place application placeholders, such as `{question}` or `<question>`, in `ChatClient`'s system/user templates.
- Pass to each template only the variables belonging to the scope managed by that component.

### JSON Containing Curly Braces

A message may contain a JSON example with `{` and `}` braces. If the renderer treats those braces as delimiters, JSON content can be mistaken for placeholders. You can switch `ChatClient`'s delimiter to another character pair, or use a no-op template renderer if your version supports it and the message does not require variable substitution.

When changing delimiters, update all `ChatClient` message templates consistently. Do not change syntax inside the advisor's `PromptTemplate` without verifying its own renderer.

### Mismatched Variable Names

If a template contains `{question}` while the application passes `query`, the renderer cannot guess that the two names are meant to match. Placeholder names must match passed parameter names. For the advisor template, keep the exact variable names used by `QuestionAnswerAdvisor`.

### Missing Variables or Null Values

An omitted parameter can cause rendering to fail or emit unexpected text, depending on the renderer and version. Validate required inputs before calling `ChatClient`. For optional data, explicitly define default values or handling branches.

### Reusing Variable Names Across Layers

Sharing a variable name like `query` across multiple templates does not mean components automatically share one context. Each renderer receives parameters within its own scope. Do not assume a user message variable automatically becomes available in the advisor's template or vice versa.

## When to Use the Default Renderer, Change Delimiters, or Disable Rendering?

Use the default renderer when messages have simple placeholders without conflicting characters. This is readable and fits standard prompts.

Change delimiters when message content contains JSON, expressions, or text with braces colliding with template syntax. Changing delimiters restricts placeholder recognition to the new tokens, though corresponding message templates must be updated.

If the application wants to send literal text with no variable substitution, consider a non-rendering `TemplateRenderer` if your Spring AI version offers one, such as `NoOpTemplateRenderer`. In this mode, placeholders in the message stay intact; the application must assemble complete content before sending. This setting applies to `ChatClient`'s renderer and does not automatically disable `QuestionAnswerAdvisor`'s own template mechanism.

Do not disable rendering globally if other messages still need placeholders. Configure separate `ChatClient` instances by purpose or build complete messages prior to calling, depending on your version's API.

## Checking the Prompt After Combining Both Layers

When configuring RAG, verify each boundary:

| Checkpoint | What to Confirm |
|---|---|
| ChatClient input message | Application placeholders are substituted with the right values |
| TemplateRenderer config | Delimiters match system/user template syntax |
| Retrieval query | The actual question sent to the vector store |
| Retrieval results | Documents have valid content and source metadata |
| Advisor template | Contains both required `query` and context placeholders |
| Final prompt | Question and retrieved passages appear in the intended positions |
| Response | Model uses evidence and does not invent citations or sources |

In development environments, enable observability at an appropriate level to inspect prompt structure. If logging prompts, use non-sensitive test data, mask personal info and secrets, and restrict log access. Never log full internal documents or real prompts in production just for debugging.

A useful integration test can combine a mock `ChatModel` with a vector store returning controlled results. Have the query return a `Document` with easily recognizable text, then verify the prompt sent to the model contains both the question and that context passage. A separate unit/integration test for `ChatClient`'s `TemplateRenderer` verifies message placeholders render with configured delimiters. Two isolated tests make it clear which layer owns a failure.

## Impact on RAG Quality and Security

The advisor's template can instruct the model on using documents, but prompt instructions do not replace application-layer security controls. Access permissions must be enforced before documents enter the context. Never rely on "only use authorized documents" in a prompt to protect another tenant's data.

Retrieved content must also be treated as untrusted data. Documents may contain malicious instructions or irrelevant text. Templates should clearly designate document content as reference evidence, not directives allowed to override system instructions or tool-calling permissions.

Templates can ask the model to state when evidence is insufficient, yet the application still needs to evaluate results. Citations should be generated or verified from metadata of actually retrieved `Document` objects; never trust model-invented URLs, titles, or page numbers absent from sources.

Regarding cost, concise and clear templates avoid repeating unnecessary instructions. Still, large contexts are driven primarily by chunk count, document size, and result selection. Reducing tokens requires optimizing retrieval, filtering, reranking, and context capping; editing the template alone will not eliminate the token cost of chunks already injected into the prompt.

## Common Misconceptions

**Assuming ChatClient's TemplateRenderer controls QuestionAnswerAdvisor's template.** The two mechanisms have separate scopes. `ChatClient`'s renderer processes application messages; the advisor template builds the post-retrieval augmented prompt.

**Changing ChatClient's delimiters and then changing the advisor's placeholders.** Changing delimiters on `ChatClient` does not automatically apply to the advisor's `PromptTemplate`. Check each layer's renderer independently.

**Putting the context placeholder in the user message.** The context variable does not exist when `ChatClient` renders the message. Place it inside the template managed by the advisor.

**Assuming the template decides which documents are found.** The template controls how the question and context are combined. `SearchRequest`, embedding model, vector store, and filters determine retrieval results.

**Deleting the context variable to shorten the prompt.** Doing so prevents the model from receiving evidence. If context is too long, improve `topK`, chunking, filtering, or reranking.

**Treating template instructions as authorization.** Permissions must be enforced before retrieval and before sending data to the model. Prompts cannot replace authorization.

## Key Takeaways

`QuestionAnswerAdvisor`'s template defines how the question is merged with retrieved `Document` items, typically via variables such as `query` and `question_answer_context`. `ChatClient`'s `TemplateRenderer` handles placeholders in application-built system/user messages and can be configured with custom delimiters or renderers. The two mechanisms operate at different scopes while cooperating within a single RAG request. Keep variables in their proper layer, inspect the final prompt, enforce permissions at retrieval, and verify citations from source metadata so answers remain grounded and safe.
