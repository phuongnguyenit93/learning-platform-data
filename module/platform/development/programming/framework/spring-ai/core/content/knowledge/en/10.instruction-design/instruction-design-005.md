# Providing Examples and Distinguishing Zero-Shot from Few-Shot

When calling a model through Spring AI, an application can either describe the task to perform alone or additionally provide several examples consisting of inputs and expected outputs. The first approach is commonly called *zero-shot prompting*; the second is *few-shot prompting*. Examples help the model recognize the format, classification logic, or transformation rules the application expects right within the context of the current call.

Spring AI represents a request using `Prompt`, messages such as `SystemMessage`, `UserMessage`, `AssistantMessage`, and `ChatOptions`. You can use `ChatModel` to build an explicit list of messages or use `ChatClient` and `PromptTemplate` to construct content flexibly. This lesson explains when to use zero-shot, one-shot, or few-shot prompting, how to choose examples, and how to evaluate effectiveness without making prompts overly long or leaking data.

## Learning Objectives

After this lesson, you can:

- Distinguish between zero-shot, one-shot, and few-shot prompting.
- Explain how examples guide a model within a single request's context.
- Select representative, consistent, and task-appropriate examples.
- Build few-shot prompts using role-based messages or templates in Spring AI.
- Balance the number of examples against token budget, latency, and cost.
- Avoid data leakage, mislabeled examples, and prompt injection through example content.
- Compare zero-shot and few-shot approaches using an independent evaluation dataset.

## 1. What Are Zero-Shot, One-Shot, and Few-Shot?

### Zero-shot prompting

Zero-shot prompting asks the model to perform a task without providing illustrative input/output examples. The prompt only states the role, instructions, data to process, and output format.

Example support request classification:

```text
You are a support request classifier.
Choose exactly one label: BILLING, DELIVERY, or ACCOUNT.
Return only the label name, with no explanation.

Content: I have not received my order even though the app says it was delivered.
```

The model must infer the meaning of the labels from the prompt description and its prior knowledge. Zero-shot works well when the task is familiar, instructions are clear enough, and the output format is simple.

### One-shot prompting

One-shot prompting provides a single input/output example pair before the real request. That single example lets the model see one complete pattern of how to apply the instructions.

```text
Task: Classify the support request into BILLING, DELIVERY, or ACCOUNT.

Example:
Content: I was charged twice for the same order.
Label: BILLING

Request to classify:
Content: I have not received my order even though the app says it was delivered.
Label:
```

One-shot can help clarify presentation, but one example cannot fully represent every case. If the example is overly specific, the model may imitate surface traits of the example instead of applying the rule properly.

### Few-shot prompting

Few-shot prompting provides a small number of examples before the real request. Each example typically includes an input and an output conforming to the task contract.

```text
Task: Classify the support request into BILLING, DELIVERY, or ACCOUNT.

Example 1:
Content: I was charged twice for the same order.
Label: BILLING

Example 2:
Content: My order still has not arrived even though it is past the expected delivery date.
Label: DELIVERY

Example 3:
Content: I cannot log in after resetting my password.
Label: ACCOUNT

Request to classify:
Content: I have not received my order even though the app says it was delivered.
Label:
```

Three examples show the boundaries between labels more clearly. However, examples do not alter model weights or retrain the model. They are only supplied within the context of that request; subsequent requests must resend the examples if you want to keep using them.

### Quick Comparison

| Prompting Approach | Illustrative Examples | Strengths | Limitations |
|---|---:|---|---|
| Zero-shot | 0 | Short prompt, fewer tokens, easy to maintain | Model may interpret differently than expected if instructions are vague |
| One-shot | 1 | Illustrates one concrete output pattern | One example may not generalize to other cases |
| Few-shot | A few examples | Clarifies rules, formats, and boundaries between cases | Consumes tokens, requires selecting and maintaining quality examples |

There is no fixed number of examples suitable for every model and task. Start with zero-shot, add one example if needed to clarify format, and only increase the number of examples when evaluation shows tangible benefit.

## 2. How Do Examples Work?

The model reads examples as part of the current context and recognizes patterns relating inputs, instructions, and outputs. In classification tasks, examples demonstrate how to map a description to a label. In extraction tasks, examples show how to transform text into JSON. In rewriting tasks, examples demonstrate the desired style or level of detail.

Examples are not rules enforced by code. The model can still predict incorrectly, especially when examples conflict, lack representativeness, or fail to cover new cases. The application must validate outputs against schemas and business rules.

### Example for an Extraction Task

Suppose an application needs to extract order IDs and delivery dates from sentences. A few-shot prompt can provide:

| Sample Input | Expected Output |
|---|---|
| "Order DH-1023 is scheduled for delivery on 12/06/2026." | `{"orderId":"DH-1023","deliveryDate":"2026-06-12"}` |
| "Order code DH-2044 will arrive on July 3, 2026." | `{"orderId":"DH-2044","deliveryDate":"2026-07-03"}` |

The examples show the model the order ID format and date normalization rules. The prompt should explicitly specify timezone or date rules if business data requires them. The backend must still parse JSON, check date formatting, and verify that the order ID exists.

### Example for a Rewriting Task

If you want the model to rewrite customer support content in a polite tone, examples can show how to preserve meaning while changing phrasing. Choose examples with varied lengths and nuances so the model grasps the overall style rather than copying one canned response for every situation.

## 3. Selecting Quality Few-Shot Examples

Example quality matters more than quantity. A good example set should have the following traits:

1. **Aligned with the goal**: each example accurately demonstrates the rule the model must apply.
2. **Representative**: covers common input types and important labels.
3. **Sufficiently diverse**: does not merely repeat nearly identical examples.
4. **Consistent**: the same kind of input must follow the same output rule.
5. **Clear**: inputs and outputs are clearly separated.
6. **Safe**: contains no secrets, real personal data, or content disallowed from being sent to the provider.

### Covering Important Cases

For classification tasks, select examples for every label. If there is a rare but important label, include at least one appropriate example. If the model must distinguish two closely related groups, select examples that clarify the boundary between them.

Example request classifications:

- "I want to change my login phone number." → `ACCOUNT`
- "I want to see this month's invoice." → `BILLING`
- "The driver hasn't arrived to pick up the package." → `DELIVERY`

If you only supply examples for `BILLING`, the model may bias toward that label. Balancing the number of examples is a useful starting point, though the final count should reflect the distribution and importance of cases in real data.

### Using Examples Close to Real Data

Examples should reflect the language, abbreviations, typos, date formats, and length variations the application typically encounters. If the system processes Vietnamese, do not use only English examples. If users frequently enter order codes or symbols, examples should contain similar data shapes.

You do not need to copy production data. You can synthesize data that preserves the necessary structure and characteristics without containing real identifying information.

### Adding Edge-Case Examples

Edge-case examples clarify how to handle missing, ambiguous, or out-of-category data. For example, if a label cannot be determined, the output may be `OTHER` or `NEED_REVIEW` per the application contract.

Do not add edge-case examples before defining the handling rule. First, business logic must decide the desired behavior; then examples illustrate that rule.

### Avoiding Conflicting Examples

If two examples have nearly identical inputs yet different outputs without explaining the difference, the model receives inconsistent signals. Review the labels, format, and instructions for each example. If two cases genuinely differ due to a business condition, express that condition clearly in the data or instructions.

## 4. Using Message Roles to Represent Few-Shot in Spring AI

A clear approach is representing each example as a `UserMessage` and `AssistantMessage` pair, then appending a final user message containing the data to process. This preserves conversational structure and separates sample inputs from sample outputs.

Example ticket classification:

```java
List<Message> messages = List.of(
    new SystemMessage("""
        Classify the support request into exactly one label:
        BILLING, DELIVERY, or ACCOUNT.
        Return only the label name, with no explanation.
        """),

    new UserMessage("Content: I was charged twice for an order."),
    new AssistantMessage("BILLING"),

    new UserMessage("Content: The order hasn't arrived even though it's past the delivery date."),
    new AssistantMessage("DELIVERY"),

    new UserMessage("Content: I cannot log into my account."),
    new AssistantMessage("ACCOUNT"),

    new UserMessage("Content: The app says delivered, but I haven't received the goods.")
);

Prompt prompt = new Prompt(messages);
ChatResponse response = chatModel.call(prompt);
String predictedLabel = response.getResult().getOutput().getText();
```

The first message supplies instructions; subsequent user/assistant pairs serve as examples; the final user message is the actual request. When using this API, import the message types along with `Prompt`, `ChatModel`, and `ChatResponse` corresponding to your project's Spring AI version.

After receiving the result, the backend should normalize and validate the label:

```java
Set<String> allowedLabels = Set.of("BILLING", "DELIVERY", "ACCOUNT");
String label = predictedLabel == null ? "" : predictedLabel.trim();

if (!allowedLabels.contains(label)) {
    throw new InvalidModelOutputException("Model returned an unsupported label");
}
```

This validation snippet illustrates output verification. Never use content returned by the model directly as a table name, SQL query, access permission, or executable command.

## 5. Using `ChatClient` and Templates to Insert Examples

If examples are stored as a block of text, you can insert them into the user template alongside the data to process. This is convenient when the example list is selected dynamically or stored in resources.

```java
private static final String USER_TEMPLATE = """
    Classify the content using the exact labels stated in the instructions.

    Examples:
    {examples}

    Content to classify:
    {input}

    Return only the label name.
    """;

String examples = """
    Example 1
    Content: I was charged twice for an order.
    Label: BILLING

    Example 2
    Content: The order hasn't arrived even though it's past the delivery date.
    Label: DELIVERY

    Example 3
    Content: I cannot log into my account.
    Label: ACCOUNT
    """;

ChatResponse response = chatClient.prompt()
    .system("""
        You are a support request classifier.
        Valid labels are BILLING, DELIVERY, and ACCOUNT.
        If information is insufficient, return NEED_REVIEW.
        """)
    .user(user -> user.text(USER_TEMPLATE)
        .param("examples", examples)
        .param("input", validatedInput))
    .call()
    .chatResponse();
```

In this example, the sample pairs reside inside the user message content. This is still few-shot prompting because the model receives input/output examples before the actual request. If you want separate roles for each example, use a `List<Message>` as shown in the previous section.

With parameterized templates, validate parameters before rendering. Do not insert verbatim examples from users or unvetted sources into the prompt merely because they share the same format as sample examples.

## 6. Static vs. Dynamic Example Selection

### Static example sets

Static example sets are defined alongside the application or stored in reviewed resources. This works well when:

- The task has a stable scope.
- The number of important cases is not too large.
- You want reproducible results across requests.
- You need to review and version examples alongside source code.

The advantage is easy control and testing. The drawback is that the same set of examples is sent on every request, even when some examples are irrelevant.

### Dynamic example selection

With a large example library, the application can pick a subset of examples matching the current input. For instance, a multi-domain classifier can find examples close to the new question by request type or semantic similarity.

A dynamic selection pipeline can include:

1. Normalize the input and identify the task type.
2. Search candidate examples from an approved repository.
3. Filter by policy version, language, label, and usage permissions.
4. Rank by relevance and select a bounded count.
5. Check for duplicates, label balance, and token budget.
6. Insert selected examples into the prompt and record the example set version/ID.

Dynamic selection can increase relevance, but adds system complexity. Both the example selector and the final prompt must be tested. If examples come from user data or external documents, you must verify permissions, strip sensitive data, and treat content as untrusted.

## 7. Choosing Example Count and Managing the Token Budget

Every example increases input token count. A few-shot prompt may contain system instructions, example pairs, the real question, conversation history, RAG data, and tool definitions. Including too many examples can exceed the context window or shrink the room left for real data and the answer.

Consider:

- Task complexity and how many cases need illustration.
- Length of each example.
- Relevance between the examples and the current input.
- Model context window and input limits.
- Budget reserved for output and safety margin.
- Cost and latency when requests are sent frequently.

A practical strategy is starting with 2–4 short examples, measuring quality on an evaluation set, and then trying to increase or decrease the count. That range is only a starting point, not a universal rule. If 2 examples clarify the task well enough, adding 10 more will not necessarily improve results.

Prioritize removing duplicate or less relevant examples first. You can trim unnecessary descriptions while keeping key input/output signals intact. Never truncate an example mid-way arbitrarily, as that can drop the label or make the sample pair ambiguous.

## 8. When to Use Zero-Shot vs. Few-Shot?

| Scenario | Starting Approach | Rationale |
|---|---|---|
| General-knowledge Q&A, clear instructions | Zero-shot | No examples needed to describe the task |
| Output needs a specific but simple format | Zero-shot or one-shot | One example can clarify the format |
| Classification with internal labels | Few-shot | Examples demonstrate domain-specific label boundaries |
| Extraction into a custom schema | One-shot / few-shot | Examples demonstrate data normalization rules |
| Rewriting in a brand style | Few-shot | Examples convey tone and level of detail |
| Task with many edge cases | Selective few-shot | Important boundaries need illustration |
| Prompt already long or context near limit | Zero-shot or fewer examples | Preserve budget for real data |

Do not choose few-shot just because it sounds more advanced. If zero-shot already meets quality and stability targets, keeping prompts short reduces cost, latency, and maintenance effort.

## 9. Risks of Using Examples

### Wrong examples send wrong signals

Models can learn from incorrect patterns. Before deploying examples to production, review expected outputs and verify business rules. Never adopt examples just because a model generated them; auto-generated content must be inspected.

### Unrepresentative examples cause bias

If all examples belong to one label, one language, or one input pattern, the model may perform poorly on the remaining groups. Monitor quality per data class instead of looking only at overall scores.

### Examples containing sensitive data

Do not embed real personal information, payment details, API keys, or confidential data in example sets. Use synthetic or de-identified data. If examples are drawn from production logs, enforce an approval and sanitization process before use.

### Examples may contain prompt injection

An example sourced from documents or users may contain malicious instructions. Use only vetted sources, treat example content as data, keep system policy separate, and restrict tool permissions. Examples must never be allowed to alter application policies.

### Evaluation data leakage

Never use the same record both as an in-prompt example and in the final evaluation dataset. If the test set leaks into the prompt, evaluation scores no longer reflect performance on unseen inputs. Keep prompt examples, development sets, and independent evaluation sets separate.

## 10. Evaluating Zero-Shot vs. Few-Shot

To know whether few-shot genuinely improves results, compare both approaches on the same dataset using the same criteria.

Evaluation process:

1. Prepare a representative input set with verified labels or ground-truth outputs.
2. Create a zero-shot version with fixed instructions and output format.
3. Create one or more few-shot versions with selected, clearly versioned example sets.
4. Call the same model/provider with equivalent configuration where possible.
5. Measure accuracy, precision/recall, or task-appropriate metrics.
6. Measure valid output rate, token usage, latency, and cost.
7. Analyze errors by class, language, and edge cases.
8. Keep few-shot only if the gain justifies the added token cost and complexity.

With non-deterministic outputs, run multiple times on a subset of the dataset or use an evaluation-appropriate sampling configuration. Do not compare only a single response. For structured output, verify schema and business values; for classification, check labels; for rewriting, use a rubric to evaluate content and style.

## 11. Testing in Spring AI Applications

### Unit tests for the example set

Verify that the example set covers required labels, follows the right format, and contains no prohibited data. If dynamically selected, verify that the selector returns examples matching the right language, version, and task scope.

### Testing prompt structure

When building a prompt with `List<Message>`, verify:

- System instruction is at the beginning of the list.
- Each example has a user/assistant pair in the proper order.
- The real request appears after the examples.
- Sample output content matches the task contract.
- No messages from other conversations or other users are present.

### Budget testing

Estimate tokens for system instructions, examples, input, and output budget. Test with long inputs, multiple examples, and multilingual data. Do not rely purely on character counts because model tokenizers can differ.

### Integration tests

Use a real provider in controlled tests to verify the model understands examples, returns the right format, and does not error near prompt limits. Cap costs, use synthetic data, and do not assert character-for-character exact matches when the task is non-deterministic.

## 12. Workflow for Building a Few-Shot Prompt

When adding examples to a Spring AI feature, follow this sequence:

1. Define the task and target output criteria.
2. Write a clear zero-shot version as a baseline.
3. Identify cases that zero-shot handles incorrectly or inconsistently.
4. Select accurate, representative examples that clarify those cases.
5. Add examples to the prompt as message pairs or a dedicated template section.
6. Bound the example count and recalculate the token budget.
7. Verify example provenance, usage permissions, and sensitive data removal.
8. Evaluate zero-shot and few-shot on the same independent test set.
9. Monitor quality, usage, and example-set version post-deployment.
10. Remove or update examples when business rules change.

## Conclusion

Zero-shot asks the model to perform a task using instructions alone; one-shot provides a single example; few-shot provides several input/output examples to illustrate the pattern to follow. In Spring AI, examples can be represented using `UserMessage`/`AssistantMessage` pairs in a `Prompt`, or by inserting a formatted examples block into a template when calling `ChatClient`.

Start with zero-shot, add examples when they solve a concrete issue, pick accurate and representative samples, and evaluate on an independent dataset. Few-shot is worthwhile only when quality improvements outweigh extra tokens, cost, latency, and example maintenance effort. Outputs must still be validated by application code.
