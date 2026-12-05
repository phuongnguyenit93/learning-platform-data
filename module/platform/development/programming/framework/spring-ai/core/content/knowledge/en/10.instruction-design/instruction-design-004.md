# Specifying Response Length, Language, and Format

A prompt can ask a model to answer on the right topic, yet the result is still hard to use if it is too long, in the wrong language, or not in the format the application expects. When designing instructions for Spring AI, clearly specify three properties of the output: **length**, **language**, and **format**. They should be expressed as concrete, testable rules rather than vague words like "concise", "easy to understand", or "nicely formatted".

In `SPRING_AI_CORE`, instructions are typically placed in the system message or prompt template, while the user's specific request goes into the user message. The application can use `ChatClient` to assemble messages, limit output tokens according to provider capabilities, and convert responses into structured data types. Still, natural-language instructions are not a hard validator: the application must still validate outputs before displaying or processing them further.

## 1. Three Properties to Define Upfront

Before writing the prompt, determine how the answer will be used.

| Property | Question to Answer | Example of a Clear Requirement |
|---|---|---|
| Length | How much information does the reader need? Are there display or token limits? | "Write 3–5 sentences, maximum 80 words." |
| Language | Which language, tone, and terminology should be used? | "Answer in Vietnamese; keep API and Java class names unchanged." |
| Format | Who or which component will read the output? | "Return exactly one JSON object matching the given schema, without adding Markdown." |

The three properties are interrelated. A JSON response may restrict field counts and individual string lengths; an end-user answer may need headings and bullets; a summary for a mobile UI may require a fixed sentence count. Choose the output contract based on actual usage.

## 2. Measurable Length Requirements

Words like "short", "sufficient", or "detailed" are interpreted differently depending on the model and context. Turn them into observable criteria:

- Sentence count: "Maximum 4 sentences."
- Word count: "Approximately 80–120 words."
- Bullet count: "Provide exactly 3 bullet points."
- Item count: "Include only the fields `summary`, `status`, `nextStep`."
- Field length: "Each `summary` value must not exceed 200 characters."

Use one primary limit and add secondary limits only when required by the UI or business logic. For example, requiring "3–5 sentences, maximum 80 words" can be a tight constraint for terminology-heavy content; test on representative inputs to confirm the model can satisfy it.

### 2.1. Distinguishing Words, Characters, and Tokens

Text length and token limits are two different concepts:

- **Characters** are units of string length as chosen by the application, which may be counted in UTF-16 code units, code points, or graphemes.
- **Words** depend on the tokenization/word-segmentation rules of the language. Vietnamese can have spaces between syllables in a compound word, so a simple whitespace-based word counter does not always reflect the linguistic word count.
- **Tokens** are the units used by the model's tokenizer. A single word can consist of multiple tokens; the same string may be tokenized differently across models.

If the API supports an output token limit, configure that limit through the options supported by the provider. This is a resource and generation-token limit; it does not guarantee an answer has an exact word or sentence count. Conversely, a "no more than 100 words" requirement in the prompt is a content target that the model tries to follow, not a hard limit at the API layer.

### 2.2. Limiting Length at Two Layers

Combine two mechanisms:

1. **Content instruction:** instruct the model to write within an appropriate length range, e.g., "Maximum 5 sentences, prioritizing the most useful information."
2. **Generation limit:** configure `maxTokens` or the provider's equivalent option to control output token volume and cost.

If the token limit is set too low, the answer may be cut off mid-sentence or produce incomplete JSON. If set too high, the prompt can still request a short answer, but the system lacks a tight resource cap. Measure on real data and monitor the finish reason if provided by the provider.

## 3. Specifying Language and Terminology Usage

Do not merely write "answer in an appropriate language". State the output language and necessary exceptions explicitly:

```text
Output language: Vietnamese.
Tone: clear, polite, suitable for general users.
Keep class, method, package, annotation names, and error messages in English.
If technical terms must be used, explain them briefly on first mention.
Do not translate API names or JSON field names.
```

For multilingual applications, the language can be a per-request variable. The backend should validate that value against an allowed list instead of inserting an arbitrary string into the system message. For example, the application can allow `vi`, `en`, and `ja`, then map the language code to its full name.

Do not assume the model always follows the requested language in every situation. If the response may include quoted content, proper nouns, source code, or user-provided data, specify which parts are preserved as-is and which parts should be translated or paraphrased. For multilingual content, also test cases where inputs and reference documents use a different language from the output.

## 4. Choosing an Appropriate Output Format

The format should match where the result is consumed.

| Format | Suitable When | Sample Instruction |
|---|---|---|
| Plain text | Quick display in simple interfaces | "Answer in a single paragraph only, without Markdown." |
| Markdown | Headings, lists, tables, or code snippets are needed for readers | "Use one heading and at most 4 bullets; do not create tables." |
| JSON | Output is parsed by the backend or sent to another service | "Return valid JSON matching the exact schema; do not add code fences." |
| Java data types | The application wants to receive converted objects | Use structured output via a converter or `.entity(...)` |

Formatting instructions must avoid conflicting requirements. For instance, "return JSON only" should not be paired with "explain in a paragraph before the JSON". If both a user-facing explanation and machine-readable data are needed, explicitly define two fields in the schema or two separate sections per contract.

## 5. Writing Instructions in System Messages and User Messages

The system message is well-suited for stable application rules: role, default language, length, format, and constraints. The user message passes the specific task and request data.

Example with `ChatClient`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class ProductSummaryService {

    private final ChatClient chatClient;

    public ProductSummaryService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String summarize(String productFacts, String language) {
        return chatClient.prompt()
            .system(system -> system.text("""
                You are a store product copywriting assistant.

                Output rules:
                - Language: {language}.
                - Length: 3 to 5 sentences, up to about 90 words.
                - Tone: clear, friendly, without exaggeration.
                - Format: a single plain-text paragraph, no headings, no bullets.
                - Do not add specifications or guarantees not present in the facts.
                """)
                .param("language", language))
            .user(user -> user.text("""
                Write a product introduction based on the following facts:
                <product_facts>
                {facts}
                </product_facts>
                """)
                .param("facts", productFacts))
            .call()
            .content();
    }
}
```

In a real application, `language` must be validated and mapped from supported choices. `productFacts` must come from data sources the user is authorized to view. Delimiters in the prompt help the model recognize the data region, but they are not a security mechanism or a guarantee against prompt injection.

## 6. Defining a Clear JSON Contract

When the backend needs to read the result, describe a concrete schema rather than just asking to "return JSON". The contract should state:

- Field names and data types.
- Required fields and nullable fields.
- Allowed enum values.
- Rules for string lengths and list item counts.
- How to represent fields with missing data.
- No extra fields if the application disallows them.

Example JSON request for a support request summary:

```text
Return exactly one JSON object with the structure:
{
  "language": "vi",
  "summary": "string",
  "category": "BILLING | DELIVERY | PRODUCT | OTHER",
  "priority": "LOW | NORMAL | HIGH",
  "nextStep": "string"
}

Rules:
- Use Vietnamese in summary and nextStep.
- summary must not exceed 240 characters.
- nextStep must not exceed 160 characters.
- category and priority must take only one value from the list.
- Do not add Markdown, code fences, or text outside the JSON.
- If facts are insufficient, choose OTHER and describe the missing information.
```

Describing the schema improves the likelihood of parseable results, though a prompt alone does not guarantee always-valid JSON. If the provider supports JSON mode or constrained output/schema, use that capability and still validate the output in the backend.

## 7. Converting Structured Output to Java Types

Spring AI `ChatClient` supports converting model content into a Java type via `.entity(Class<T>)`. Example record definition:

```java
public record SupportSummary(
    String language,
    String summary,
    Category category,
    Priority priority,
    String nextStep
) {
    public enum Category {
        BILLING, DELIVERY, PRODUCT, OTHER
    }

    public enum Priority {
        LOW, NORMAL, HIGH
    }
}
```

Service requesting output in that type:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class SupportClassificationService {

    private final ChatClient chatClient;

    public SupportClassificationService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public SupportSummary classify(String customerMessage) {
        return chatClient.prompt()
            .system("""
                Classify the customer support request.
                Write summary and nextStep in Vietnamese.
                summary maximum 240 characters; nextStep maximum 160 characters.
                Only choose enums from the provided schema.
                If evidence is missing, use category OTHER.
                """)
            .user(customerMessage)
            .call()
            .entity(SupportSummary.class);
    }
}
```

Spring AI uses a structured output conversion mechanism to guide the model and convert the result into an object. The exact mechanism depends on the converter, provider, and library version. `.entity(...)` does not replace business validation: the application still needs to check for nulls, string lengths, enums, cross-field relationships, and important conditions before using the data.

If strict schema control is required, consider JSON Schema or structured output supported by the provider. Check the provider documentation for limits on nested objects, enums, optional fields, and supported data types.

## 8. Combining Instructions with Generation Options

Natural-language instructions control content and presentation. Model options partly control generation behavior and resources. These two layers complement each other:

| Configuration | Primary Effect | Not Guaranteed |
|---|---|---|
| Temperature | Sampling randomness on supporting providers | Does not guarantee a correct answer or exact word count |
| Max output tokens | Caps the volume of output tokens | Does not guarantee complete sentences or valid JSON when set too low |
| Stop sequences | Can halt generation upon encountering specified strings if supported by provider | Does not replace parsers or validation |
| System/user instruction | Guides content, language, and format | Not a hard validator |
| Structured output / JSON schema | Constrains output structure at provider/converter level where supported | Does not guarantee business-correct content |

Do not use temperature to control length. To limit length, set clear instructions and configure an appropriate token limit. To enforce JSON formatting, use schemas or JSON mode when possible and validate after parsing.

## 9. Handling Cases Where Requirements Cannot Be Met

A prompt may contain conflicting requirements or insufficient data. For example: asking to fully explain a complex policy in a single sentence, or requiring a JSON with a mandatory field for which the source has no data.

Instruct how to handle these cases:

- If data is insufficient, clearly state what information is missing or use the status value defined in the schema.
- If multiple length requirements conflict, prioritize the limit defined for the use case and omit less critical details.
- If a valid format cannot be produced, do not fabricate data to fill required fields; return an error status or ask for clarification per the contract.
- If content exceeds limits, summarize the most important points and indicate what was omitted when necessary.

For JSON, define a `status` or `needsMoreInformation` field to represent missing-fact cases instead of forcing the model to fill in speculative content.

## 10. Validating Outputs in the Backend

After receiving a response, the application should validate conditions that can be checked in code:

1. Is the output empty or null?
2. Can the JSON be parsed or converted into the Java type?
3. Are required fields present and of the right type?
4. Do strings exceed character limits or lists exceed item limits?
5. Do enums belong to the allowed value sets?
6. Does the content contain disallowed data disclosures or dangerous instructions?
7. Does the result have enough evidence to proceed to the next business step?

Example validation after conversion to an object:

```java
public SupportSummary validate(SupportSummary result) {
    if (result == null) {
        throw new IllegalStateException("Model returned no structured result");
    }

    if (result.summary() == null || result.summary().isBlank()) {
        throw new IllegalStateException("summary must not be blank");
    }

    if (result.summary().length() > 240) {
        throw new IllegalStateException("summary exceeds 240 characters");
    }

    if (result.nextStep() != null && result.nextStep().length() > 160) {
        throw new IllegalStateException("nextStep exceeds 160 characters");
    }

    return result;
}
```

This is structural and length validation; it does not evaluate classification correctness. Important decisions still need verification against business data and user permissions. If the output is invalid, you may attempt bounded format repair or request regeneration, but there must be a maximum retry count and no infinite loop.

## 11. Testing Length, Language, and Format

Do not test a prompt with only a single fixed question. Prepare a representative dataset including short questions, long questions, missing information, multilingual text, special characters, and content likely to push the prompt past limits.

| Property | How to Test |
|---|---|
| Length | Count characters or words per application rules; check bullet counts, field counts, and truncated-output cases |
| Language | Verify the primary language of content; check that API names, source code, and proper nouns stay intact |
| Format | Parse JSON, validate schemas, check Markdown or regex for text contracts |
| Consistency | Run multiple times with the same input; measure constraint compliance rate rather than demanding identical strings |
| Missing data | Verify the model states missing information or returns the defined status without inventing facts |

With non-deterministic outputs, evaluate compliance rate and variance across multiple runs. A separate evaluator can be used to assess language quality, usefulness, and instruction adherence. Do not rely solely on an exact string match as the criterion for free-form generated text.

## 12. Reusable Instruction Template

A short template can serve as a starting point for many use cases:

```text
ROLE
You are the application's {role} assistant.

LANGUAGE
Answer in {language}. Keep API names, class names, and identifiers unchanged.

LENGTH
Write {minSentences} to {maxSentences} sentences, maximum {maxWords} words.
Prioritize the most important information; do not repeat the question.

FORMAT
{formatInstruction}

SOURCES AND LIMITS
Use only the provided data. If evidence is missing, clearly state what is missing.
Do not invent numbers, policies, or commitments.

SPECIFIC REQUEST
{task}
```

When using this template, the application must check `role`, `language`, limits, and `formatInstruction` against an allowed list. End users should not be allowed to set system instructions themselves or override the application's security rules.

## 13. Output Instruction Design Process

1. Identify the person or system that will consume the output.
2. Choose the format: plain text, Markdown, JSON, or Java types.
3. Specify language, tone, and terminology handling.
4. Set length limits in appropriate units; distinguish word/character counts from tokens.
5. Place stable instructions in the system message and the specific task in the user message.
6. Configure token limits and appropriate provider options.
7. Parse, validate, and verify business rules in the backend before using the result.
8. Evaluate on a representative dataset and track compliance rate across multiple runs.

A good instruction turns the wish for an "easy-to-use answer" into an observable, testable output contract. Spring AI provides the means to assemble messages, pass parameters, and convert structured output; the application remains responsible for validating data and ensuring results meet product requirements.
