# Probabilistic Nature and Limits of Reproducibility

A large language model (LLM) does not look up a fixed, pre-stored answer for each question. When generating content, the model computes a probability distribution for the next token based on the prompt and the tokens already generated, and the decoder then selects a token according to the configured strategy. Consequently, the exact same request can yield multiple different answers even when all of them are reasonable.

This characteristic directly shapes how you build Spring Boot applications with Spring AI. Calling `ChatClient` or `ChatModel` is asking a model to generate an output; it is not a pure function that always returns the exact same value for the same input. To control quality, the application needs to define what must stay stable, measure outputs across multiple runs, and validate business constraints after receiving the response.

## 1. Why Do LLMs Generate Probabilistic Outputs?

LLMs typically generate text token by token. A token can be a word, part of a word, punctuation, or another text unit depending on the tokenizer. At step \(t\), the model estimates the probability of the next token given the prompt and the existing token sequence:

\[
P(x_t \mid x_1, x_2, \ldots, x_{t-1}, prompt)
\]

The model does not necessarily pick the highest-probability token. The decoder can sample from the probability distribution to introduce diversity. Once a token is selected, the system appends it to the context and computes the distribution for the next step. A single choice early in a sentence can change the entire text that follows.

For example, given the prompt "Suggest a name for a library management application", the model might propose "OpenBook", "Digital Library", or "BookNest". Different outputs can still satisfy the goal. For a request to extract an order ID or return a status field under strict rules, similar variation can cause a business failure.

Therefore, two properties must be distinguished:

- **Probabilistic nature:** the model represents multiple possible continuations and decoding can take different branches.
- **Correctness:** whether the result satisfies the facts, format, and rules of the task.

A varied output is not automatically wrong; a fluent output is not automatically right either. Fluency of an answer is not proof of accuracy.

## 2. Parameters That Influence Variability

Decoding parameters govern how tokens are selected. Exact names and supported ranges can vary across providers or models; check the documentation of the implementation in use.

### Temperature

Temperature adjusts how concentrated the probability distribution is before sampling. You can picture the common transformation as:

\[
P_T(i) = \frac{\exp(z_i/T)}{\sum_j \exp(z_j/T)}
\]

Where \(z_i\) is the score (logit) of token \(i\), and \(T\) is a positive temperature. As \(T\) decreases, differences between tokens with different scores are amplified and the distribution becomes sharper. As \(T\) increases, probabilities flatten out, giving less common choices a higher chance of appearing.

In practice:

- Low temperature is generally better suited for tasks needing consistent answers, such as classification or template-based extraction.
- High temperature is generally useful when you want diverse ideas or creative phrasing.
- Low temperature does not prove an answer is accurate, nor does it guarantee two calls will be identical.

Some APIs use a special value such as `0` to select greedy decoding or a minimal-randomness mode. The exact interpretation of this value depends on the provider and model; do not assume every platform guarantees determinism when temperature is set to 0.

### Top-p and Top-k

`top-p` (nucleus sampling) restricts the candidate token set to the smallest group whose cumulative probability reaches a threshold \(p\), then samples from that group. A lower threshold generally narrows the choices; a higher threshold retains more candidates.

`top-k` restricts selection to the \(k\) highest-scoring tokens. When a provider supports both, they can jointly shape the candidate set. Not every API supports `top-k`, and some providers recommend tuning only one sampling parameter at a time so its impact is easier to evaluate.

### Other Parameters

Output token limits, repetition penalties, stop sequences, and JSON mode can influence output length or form. They do not verify facts on their own. For instance, a low output limit can truncate an answer; requesting JSON can help produce a parseable structure, yet it does not guarantee the values inside are valid for the business domain.

In Spring AI, options are represented through abstractions such as `ChatOptions` or provider-specific option classes. Verify that the active model supports each parameter and that the provider actually honors it. Default values can differ across providers.

## 3. Why Can the Same Configuration Still Produce Different Results?

Even when the prompt and decoding parameters are identical, results can still vary due to multiple layers of causes.

| Source of variation | Example | How to control |
| --- | --- | --- |
| Token sampling | Multiple tokens carry significant probability at a step | Choose a decoding strategy and parameters aligned with the goal |
| Model or deployment changes | A model alias points to a newer version or the provider updates the model | Record the model/deployment identifier and version if exposed by the provider; manage changes deliberately |
| Inference infrastructure | Floating-point arithmetic differences, hardware, batching, or serving configuration | Use controlled environments and deployments when high reproducibility is required; still measure outputs |
| Changing input context | Different conversation history, retrieved data, current time, or system prompt | Version prompts and log necessary context traces; freeze test fixtures |
| Tools and external systems | Search results, business APIs, or tool calls return different data | Record tool versions and relevant returned payloads; use fixtures in tests |
| Request orchestration | Retries, parallel execution, streaming truncation, or differing result order | Define clear policies for retries, timeouts, stream cancellation, and result merging |

An often-overlooked point is that a prompt is not just the user's question. It can include the system message, conversation history, retrieved content, template-interpolated data, tool descriptions, and related metadata. If any part of that changes, two requests are no longer truly identical.

Aliased model names may represent models updated over time. If a provider does not offer pinned snapshots, the application may not be able to recreate the exact prior inference environment. Furthermore, distributed model serving systems can exhibit minor numerical differences; in token-by-token generation, a tiny early difference can lead down a different token branch.

## 4. Understanding Reproducibility Properly

"Reproducibility" has multiple levels. Before defining test criteria, specify clearly what needs to be reproduced:

1. **Request reproducibility:** recreating the exact same message content, prompt template, context, model, and options.
2. **Environment reproducibility:** using the same provider, model or snapshot, API version, configuration, and auxiliary tools.
3. **Exact output reproducibility:** receiving the exact same token sequence or character-for-character content.
4. **Behavioral reproducibility:** outputs may be phrased differently while still complying with the schema, facts, constraints, and business goals.

The first two levels can be substantially improved by managing configuration and input data. The third level is often difficult to guarantee with provider-managed LLM services. The fourth level is usually the more practical criterion for applications: the system must operate accurately within an acceptable envelope rather than demanding identical wording every time.

### Does a Seed Solve the Problem?

Some APIs expose a `seed` parameter to help produce more consistent outputs when other conditions stay the same. However:

- A provider or model may not support `seed`.
- `seed` is usually a best-effort hint to the sampling process, not a promise of absolute determinism.
- Model updates, serving stack changes, hardware, or configuration differences can still alter results.
- Two requests with different prompts, history, retrieved data, or options cannot be treated as the same trial merely because they share a seed.

Therefore, treat `seed` as metadata that aids investigation and comparison, not a mechanism guaranteeing fixed outputs. If a provider does not support `seed`, do not assume Spring AI can synthesize that guarantee at the abstraction layer.

## 5. Designing Spring AI Applications Around Non-Deterministic Outputs

Applications should treat a model response as untrusted data that must be validated before use. You can structure the processing flow as follows:

```mermaid
flowchart TD
    A[Receive business request] --> B[Validate permissions and input data]
    B --> C[Build versioned prompt and context]
    C --> D[Call ChatClient or ChatModel]
    D --> E[Receive response]
    E --> F[Validate structure and constraints]
    F -->|Valid| G[Apply business rules]
    F -->|Invalid| H[Handle error or bounded regeneration]
    G --> I[Return result and log safe metadata]
    H --> I
```

A service can invoke `ChatClient` like this:

```java
String answer = chatClient.prompt()
        .system("You are a support assistant. Use only the provided facts; state clearly when information is missing.")
        .user(question)
        .call()
        .content();
```

The call above only retrieves the text content. It does not confirm that the answer is grounded or compliant with policy. After receiving the output, the application layer needs to perform checks suited to the task, such as:

- Check that content is non-empty and within length bounds.
- For structured output, parse the data and validate schema, types, required fields, and value ranges.
- For document-grounded answers, verify source citations and confirm key facts.
- For proposed actions or tool calls, verify user permissions, arguments, blast radius, and idempotency before execution.
- When evidence is insufficient, return a status requesting more information or escalate to an accountable person rather than guessing.

Clear prompts, versioned templates, format examples, and output constraints reduce errors. Still, a prompt only guides the model; it does not replace validation at the application layer.

## 6. Testing When Rigid String Comparison Fails

A unit test verifying business logic should not depend on a real model call. Replace `ChatModel` or the integration layer with a mock or fake that returns deterministic responses, then test how the application handles those responses. This lets you verify branches such as empty content, malformed JSON, missing fields, refusals, timeouts, or provider errors without interference from generation variability.

For integration testing, distinguish several categories of criteria:

| Test category | What to verify | Appropriate evaluation method |
| --- | --- | --- |
| Contract check | API is configured properly, requests reach the right provider/model, response is readable | Verify status, data types, metadata, and parseability |
| Schema check | Output follows the requested format | Parse JSON/DTO and validate schema, required fields, value ranges |
| Constraint check | Content does not violate critical conditions | Verify rules, limits, source citations, and business invariants |
| Quality evaluation | Answer is helpful, accurate, and appropriate | Evaluation datasets, rubrics, multi-run scoring, and human review |
| Regression testing | Whether quality degraded after changing prompt/model/provider | Compare metrics on a sample suite against acceptance thresholds |

### Avoid Overly Rigid Golden Tests

Golden tests store one sample answer and require subsequent runs to match character for character. That works well for deterministic functions or fake fixtures, but causes false failures with LLMs. Instead, assert invariants:

- All required fields are present with valid data types.
- Item counts and lengths do not exceed limits.
- Only values from the allowed label set are chosen.
- Citations accompany claims that require sources.
- No unauthorized actions or unconfirmed state changes are proposed.
- Quality thresholds are met across a representative example set.

If content comparison is still needed, use semantic criteria or a calibrated rubric while allowing equivalent phrasing. Using an LLM to judge another LLM can also vary and exhibit bias; calibrate it against human judgment and monitor drift.

### Evaluating Across Multiple Runs

For tasks with variability, run the same dataset multiple times and measure the pass rate against your criteria. If there are \(n\) runs and \(s\) passes, the observed rate is:

\[
\hat{p} = \frac{s}{n}
\]

For example, if 46 out of 50 runs satisfy all conditions, the observed pass rate is 92%. This number describes the trials actually executed; it does not prove the system will always achieve 92% on every dataset or environment. Choose sample sizes based on risk and cost, use representative datasets, track confidence intervals when comparing rates, and supplement with qualitative review for severe failures.

## 7. Capturing Enough Information to Investigate and Reproduce Requests

When you need to understand why two calls differed, saving only the final prompt is rarely enough. Subject to data policy, log metadata that helps reconstruct the request:

- Provider, model/deployment identifier, and API version if available.
- Prompt template version, system instruction version, and application version.
- Decoding parameters: temperature, top-p, top-k, token limits, seed if supported, and related options.
- Conversation context, dataset or retrieval index version, and identifiers of invoked tools.
- Timestamp, correlation ID, duration, status, retry count, and token usage if returned by the provider.
- Schema validation or rubric check outcomes, along with evaluator version.

Do not log entire prompts, responses, or retrieved documents by default if they may contain personal data, trade secrets, or credentials. Use IDs, versions, hashes, or redacted records to correlate runs. Enforce access controls, retention periods, and deletion mechanisms per system policy.

In a Spring AI application, `ChatResponse` and its metadata can supply part of the generation details depending on the provider. The rest—such as template versions, retrieved data IDs, and correlation IDs—is the application's responsibility. Not every provider returns the same level of detail.

## 8. Retries, Streaming, and Operational Implications

Retrying a generation request can produce a different answer. Distinguish transport errors from generated outputs that fail requirements:

- For transient errors such as timeouts or rate limits, retry with backoff, capped attempts, and a time budget.
- For outputs failing schema checks or missing facts, regenerate only when you have a clear prompt-repair strategy and a strict attempt cap. Log the attempt and reason.
- For side-effecting operations such as creating orders, issuing refunds, or sending notifications, do not re-execute merely because the model returned a different output. Require idempotency keys, state checks, and confirmation according to business workflows.

Streaming also has distinct traits: the application receives partial content before knowing the final outcome. Never treat an in-flight text fragment as a validated answer. If full JSON, permissions, or policies must be checked before display or execution, accumulate the stream, confirm clean completion, parse, and validate before acting on it. If rendering incrementally to users, the UI should show an in-progress state and clearly handle mid-stream cancellations or errors.

## 9. Choosing the Right Stability Level for the Task

Not every task requires the same level of control:

| Task | Design direction |
| --- | --- |
| Brainstorming names or ideas | Allow high diversity; evaluate usefulness and fit |
| Summarizing documents | Keep context and sources stable; verify coverage, facts, and citations |
| Classification against a fixed label set | Constrain allowed values, choose low-variance settings, and validate the output label |
| Extracting data fields | Use an explicit schema, validate types and values; handle missing or uncertain fields |
| Decisions affecting entitlements or finances | Use deterministic rules for core decision logic; require verification and proper approval |

If an outcome must be strictly consistent with deterministic rules, implement that decision in business code, database queries, or a verifiable rules engine. You can use an LLM to explain, summarize, or propose; the final outcome must still pass deterministic checks.

## 10. Self-Check

1. Why can a change in the very first token make the rest of the answer diverge?
2. Does a low temperature guarantee accurate and identical outputs across calls? Explain.
3. Distinguish request reproducibility, environment reproducibility, exact output reproducibility, and behavioral reproducibility.
4. Why is `seed` not a guarantee of strict reproducibility?
5. For a Spring AI service returning JSON, what checks should be run before using that JSON in business logic?
6. Why should unit tests use mock/fake models, whereas quality evaluation needs a dataset and multiple runs?

When designing a Spring AI application, set success criteria appropriate to the task: keep requests and environments traceable, measure quality across multiple runs, validate outputs, and protect business rules with deterministic checks. That is the practical way to work with a probabilistic content-generation system.
