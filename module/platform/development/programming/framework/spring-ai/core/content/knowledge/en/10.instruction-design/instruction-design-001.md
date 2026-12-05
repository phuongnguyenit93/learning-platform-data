# Defining Tasks, Target Audience, and Output Criteria

## Lesson Objectives

After this lesson, you can:

- Describe an AI task with clear goals, inputs, scope, and limits.
- Identify the target audience along with their background knowledge, language, and needs.
- Turn general requirements into testable output criteria.
- Organize those components into system messages, user messages, and prompt templates in Spring AI.
- Evaluate prompts using representative cases and adjust them when outputs do not meet requirements.

## Why Design Instructions Before Calling a Model?

A request like "Analyze this ticket" does not tell the model what to analyze, who will use the result, what scope is allowed for conclusions, or what shape the output needs to have. The model might write a long paragraph when the application only needs a classification label and a short reason. A Java beginner might need a step-by-step explanation, whereas an experienced engineer might only need the key technical points.

Instruction design begins by defining three things: **the task to be completed**, **the audience that will use the result**, and **the criteria to know whether the output meets requirements**. These three elements keep the prompt focused on the goal, reduce ambiguous interpretations, and provide a basis for testing model behavior.

In Spring AI, instructions can be placed in the system message, while request-specific data is typically passed via the user message or a prompt template. `ChatClient` and `PromptTemplate` help organize how those instructions are sent; the quality of the requirements is still determined by the designer.

## Defining the Task: What Must the Model Do?

A good task should describe a concrete action using observable verbs, such as:

- Classify a request into one of the provided groups.
- Summarize a document into main points.
- Extract names, dates, and reference codes from content.
- Explain a concept to a beginner.
- Draft a response based on the provided policy.
- Compare two options against defined criteria.

Avoid only using broad verbs like "handle", "analyze", or "improve" without specifying the output to produce. If the task has multiple steps, specify the order and the required intermediate outputs.

### Stating Goals and Inputs

For each task, define:

| Component | Question to Answer | Example: Ticket Classification |
|---|---|---|
| Goal | What output must the model produce? | Assign a support group to the ticket. |
| Input | What data does the model receive? | Ticket content and list of valid groups. |
| Scope | What sources is the model allowed to base conclusions on? | Only based on the provided ticket content. |
| Limits | What must the model not do? | Do not invent new groups or speculate on customer details. |
| Next outcome | How will the application use the output? | Route the ticket into a queue for staff review. |

Inputs should have clear boundaries. If the model needs to use a policy, document, or list of values, provide the exact version selected by the application. Do not ask the model to guess business data that the server can retrieve and verify.

### Limiting Scope and Permissions

The prompt should clearly state whether the model only generates a suggestion or is allowed to perform an action via a tool. For example, "suggest a handling group" differs from "transfer the ticket to the handling group". In the second case, the application must check permissions, verify data, and execute the action in the backend.

Natural-language instructions do not grant permissions to the model. Critical restrictions such as access rights, allowed tool lists, quotas, and approval conditions must be enforced in application code.

## Identifying the Target Audience

Output is only useful when it fits the reader. The same topic may require different explanations depending on background knowledge and intended use.

Identify at least the following factors:

| Factor | Example Choices | Impact on Output |
|---|---|---|
| Role | Learner, support agent, manager, engineer | Determines terminology and perspective to use. |
| Background knowledge | Beginner, intermediate, advanced | Determines level of explanation and assumed knowledge. |
| Purpose | Learning, decision-making, task execution, reference | Determines which information to prioritize. |
| Language | Vietnamese, English, or bilingual | Determines the language and terminology style. |
| Level of detail | Summary, step-by-step guide, in-depth analysis | Determines length and structure. |

You do not need to include every attribute in the prompt for every task. Only select factors that significantly change how content is presented or what content must be provided.

### Example: Same Task for Two Audiences

Core request: explain dependency injection in Spring.

For beginners:

```text
Audience: Beginners learning Java and Spring.
Background knowledge: Familiar with classes, objects, and constructors; unfamiliar with IoC.
Request: Explain in simple language, introduce terminology first,
provide a short Java example, and describe how Spring provides dependencies.
```

For experienced Spring engineers:

```text
Audience: Java engineers who have used Spring Boot in production projects.
Background knowledge: Familiar with IoC container, bean lifecycle, and constructor injection.
Request: Focus on trade-offs between constructor, setter, and field injection,
testability, and common design pitfalls.
```

Both prompts ask to explain the same concept, but depth, terminology, and examples differ because readers have different needs.

## Defining Output Criteria

Output criteria describe what constitutes a satisfactory result. Useful criteria must be specific enough for a reviewer or a program to verify.

Example criteria for a ticket summarization task:

- Retain the main issue described by the customer.
- Do not add causes without evidence in the ticket.
- Include `summary`, `category`, and `urgency` fields.
- `category` must belong to the list `BILLING`, `LOGIN`, or `DELIVERY`.
- `urgency` must belong to `LOW`, `MEDIUM`, or `HIGH`.
- `summary` must not exceed 60 words.
- If information is insufficient for classification, set a needs-review status instead of guessing.

The clearer the criteria, the easier they are to evaluate. Phrases like "answer well", "complete", or "concise" need to be turned into concrete indicators: word limits, item counts, required fields, allowed value sets, or facts that must be preserved.

### Choosing the Output Format

The output should match the consuming component:

| Where Used | Appropriate Output Format |
|---|---|
| Displayed directly to users | Text with headings, short paragraphs, or lists. |
| Passed into a workflow | JSON or an object with clear fields. |
| Generating reports | Structured sections, tables, or conclusion blocks. |
| Classification and routing | One label from an allowed value set, with a short reason. |
| Grounded answers | Answer accompanied by retrieved sources or reference passages. |

If the output is processed by code, prefer a structure with a schema and validation instead of parsing free-form prose. Structured output can help convert results into Java types, but the application must still validate values and business rules.

## Instruction Design Template

A practical template can include the following sections:

1. **Role:** What kind of work is the model assisting with?
2. **Task:** What specific action needs to be performed?
3. **Audience:** Who will use the result and what background knowledge do they have?
4. **Context and sources:** What data is allowed to be used?
5. **Constraints:** What must or must not be done?
6. **Format:** What structure must the output follow?
7. **Acceptance criteria:** What conditions must hold true?
8. **Handling missing information:** Should it ask follow-up questions, mark insufficient data, or return another status?

Not every prompt needs eight separate sections. For simple tasks, they can be combined into a few sentences. For tasks affecting workflows or data, writing each section explicitly makes review easier.

## Example: Designing a Ticket Classification Prompt

Vague initial request:

```text
Read the ticket and classify it.
```

A more clearly designed prompt:

```text
Role: You are a customer support request classification assistant.

Task: Choose exactly one category and one urgency level for the ticket.

Target audience: Support queue triage staff.

Data sources: Use only the ticket content and the provided category list.

Constraints:
- Do not create categories outside the list.
- Do not speculate on facts not present in the ticket.
- If there is not enough information, set needsReview=true.

Output:
- category: one of BILLING, LOGIN, DELIVERY, OTHER.
- urgency: one of LOW, MEDIUM, HIGH.
- needsReview: boolean.
- reason: maximum 30 words, stating evidence from the ticket.
```

The user message can contain the actual data:

```text
Ticket:
"I have already paid, but the order still shows as unpaid."
```

Evaluation criteria:

- `category` belongs to the allowed value set.
- `urgency` belongs to the allowed value set.
- `needsReview` is a valid boolean.
- `reason` cites indicators from the ticket without asserting transaction status if the system has not been queried.
- No extra fields or content outside the output contract if the application requires a strict schema.

The prompt is designed to classify available information. If actual payment verification is needed, the application must query the payment system using an authorized service.

## Bringing the Design into Spring AI

Keep stable instructions in the system message and place request-specific data in the user message. Example using `ChatClient`:

```java
String promptText = """
    Ticket:
    {ticketText}

    Valid category list:
    {categories}
    """;

String result = chatClient.prompt()
    .system("""
        You are a support request classification assistant.
        Choose exactly one category from the provided list.
        Do not speculate on facts outside the ticket.
        If information is insufficient, mark it as needing review.
        Respond following the agreed structure.
        """)
    .user(user -> user
        .text(promptText)
        .param("ticketText", ticketText)
        .param("categories", String.join(", ", allowedCategories)))
    .call()
    .content();
```

In the example, `allowedCategories` must be created from server-side configuration or business logic. Do not take an arbitrary category set from the client and use it as the allowed list. If the application needs to parse the result, use the appropriate structured output API and validate the fields after conversion.

You can use `PromptTemplate` if you want to manage templates independently:

```java
PromptTemplate template = new PromptTemplate("""
    You are a ticket classification assistant.
    Choose one category from {categories}.
    Do not speculate on facts outside the following content:
    {ticketText}
    If information is missing, explicitly note that review is needed.
    """);

Prompt prompt = template.create(Map.of(
    "categories", String.join(", ", allowedCategories),
    "ticketText", ticketText
));

ChatResponse response = chatModel.call(prompt);
```

This example illustrates turning design decisions into template variables. You need to add the application's imports and data types, and check the `PromptTemplate` API for the Spring AI version you are using.

## Turning Output Criteria into Java Types

When the result needs to enter a workflow, you can define a record describing the contract:

```java
public record TicketClassification(
    String category,
    String urgency,
    boolean needsReview,
    String reason
) {}
```

With `ChatClient`, Spring AI supports converting output to Java types using the entity API in corresponding versions:

```java
TicketClassification classification = chatClient.prompt()
    .system("""
        Classify the ticket with fields category, urgency, needsReview, and reason.
        Only use category BILLING, LOGIN, DELIVERY, or OTHER.
        Only use urgency LOW, MEDIUM, or HIGH.
        If facts are missing, set needsReview=true.
        """)
    .user("I have already paid, but the order still shows as unpaid.")
    .call()
    .entity(TicketClassification.class);
```

Converting to a record only defines the Java shape. It does not automatically guarantee that `category` or `urgency` is valid. Use Bean Validation, enums, or domain validation logic before saving or routing the ticket.

Example validation after receiving the result:

```java
Set<String> allowedCategories = Set.of("BILLING", "LOGIN", "DELIVERY", "OTHER");
Set<String> allowedUrgencies = Set.of("LOW", "MEDIUM", "HIGH");

if (!allowedCategories.contains(classification.category())) {
    throw new InvalidAiOutputException("Invalid category");
}

if (!allowedUrgencies.contains(classification.urgency())) {
    throw new InvalidAiOutputException("Invalid urgency");
}
```

In real applications, you can represent fields with enums and combine them with validation during deserialization. Whichever approach you use, you must handle missing fields, nulls, wrong types, or unconvertible outputs.

## Handling Missing Information and Uncertainty

Not every request has enough data for the model to complete the task. The prompt should specify the expected behavior when information is missing:

- Ask the user for additional facts if this is an interactive conversation.
- Return a `NEEDS_REVIEW` status if the output enters a workflow.
- Explicitly note which parts are unverified if generating a summary or report.
- Do not fill in default values that could distort business logic.

Distinguish between "no data provided", "data not found", and "conflicting data". These three states may require different handling. If the application needs reliable results, represent this state as a dedicated field rather than only asking the model to phrase it in a sentence.

## Testing Output Criteria

Prompts should be evaluated on a representative set of scenarios, not just one happy-path example. For a ticket classification task, the test suite should include:

- Tickets clearly belonging to each category.
- Tickets that could belong to multiple categories.
- Tickets missing important information.
- Tickets containing conflicting data.
- Tickets containing content that attempts to alter the model's instructions.
- Very long tickets or tickets with special Unicode characters.

Metrics that can be used:

| Criterion | How to Check |
|---|---|
| Structural validity | Output can be parsed into the desired data type. |
| Domain validity | Labels and values fall within the allowlist. |
| Task accuracy | Chosen label matches labeled data or expert review. |
| Groundedness | Reason is based on input content without adding unsupported facts. |
| Missing-data handling | Ambiguous cases are flagged or request follow-up details. |
| Stability | Results meet criteria across multiple runs and model/prompt versions. |

Model outputs are non-deterministic. You should not simply compare the response string against a fixed answer. Check structure, required fields, value sets, groundedness, and quality across the entire scenario set. When changing the model, prompt, or parameters, rerun the evaluation suite.

## Common Instruction Design Mistakes

| Mistake | Impact | How to Improve |
|---|---|---|
| Task too broad | Model chooses arbitrary approach and level of detail. | Use concrete verbs and state the output to produce. |
| Undefined reader | Content is too basic or too advanced. | State the role and assumed background knowledge. |
| Vague criteria | Hard to tell if output meets expectations. | Set required fields, length limits, and value sets. |
| Putting unrelated goals in one prompt | Model may miss or mix requirements. | Split into smaller tasks or specify priority order. |
| Not specifying missing-data handling | Model may speculate. | Define missing-information state and next behavior. |
| Using prompts to grant permissions | Risk of unauthorized access or actions. | Enforce authorization checks in the backend. |
| No evaluation suite | Prompt changes may degrade quality undetected. | Maintain a scenario set and run regression/evaluation. |

## Checklist Before Using a Prompt in an Application

- [ ] Task is described with specific actions and outputs.
- [ ] Inputs and data sources are clearly defined.
- [ ] Target audience and background knowledge are appropriate.
- [ ] Model constraints and limits are clearly stated.
- [ ] Output format matches the consuming component.
- [ ] Acceptance criteria can be verified by code or review.
- [ ] Deterministic behavior is defined when data is missing or output is invalid.
- [ ] Untrusted data is separated from fixed instructions.
- [ ] Access rights and actions are controlled in the backend.
- [ ] Prompt has a test scenario suite and managed versioning.

## Key Takeaways

- A clear instruction defines the task, inputs, scope, target audience, and required output.
- The target audience determines background level, terminology, language, and level of detail.
- Output criteria should be measurable: required fields, value sets, length limits, groundedness, and missing-data handling.
- Spring AI helps place instructions into system/user messages, `PromptTemplate`, and `ChatClient`; it does not define business requirements on behalf of the developer.
- Structured output defines data shape; the application must still validate structure and domain rules.
- Evaluate prompts across multiple representative cases and rerun evaluations when changing models, templates, or configuration.
