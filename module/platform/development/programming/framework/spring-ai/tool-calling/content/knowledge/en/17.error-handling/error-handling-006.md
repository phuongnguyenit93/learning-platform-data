# Asking for Missing Details Instead of Guessing Arguments

When the model prepares to invoke a tool, it must construct arguments matching the JSON Schema published by the application. If the user has not supplied a necessary piece of information, the model can ask before calling the tool. However, if the schema marks that field as required while the model has no basis to know its value, the model may fabricate a plausible-looking value. Spring AI explicitly warns about this risk: a `required` field forces the model to supply a value; if it has no way to determine one, it may invent it.

Therefore, the application needs to coordinate three layers: tool descriptions and conversational instructions telling the model to ask when details are missing; a JSON Schema accurately reflecting whether fields may be omitted; and callback/service validation before executing business logic. Never treat a syntactically valid argument as proof that the user supplied or confirmed that value.

This lesson belongs to the Error Handling chapter of the Spring AI Tool Calling module. The focus is on recognizing missing or ambiguous information, asking the user to supply it, and only then executing the tool with grounded arguments.

After this lesson, you will be able to:

- Distinguish missing details, ambiguous details, and malformed details.
- Understand the effect of `required` in JSON Schema and `@ToolParam`.
- Write instructions so the model asks rather than filling in values on its own.
- Use a `NEEDS_CLARIFICATION` business result so the callback blocks execution when details are missing.
- Distinguish clarification requests from technical failures requiring `ToolExecutionException`.
- Write tests ensuring tools cause no side effects when arguments are incomplete or unconfirmed.

## 1. Why Might the Model Guess a Missing Argument?

Suppose the user says: "Schedule a meeting with Linh next Tuesday." The meeting creation tool requires the attendee's email and a start timestamp with a timezone. The current prompt does not give Linh's email and may not specify a meeting time. If the tool schema marks both fields as required, the model must generate values for both to form the tool call.

A model-generated value can look plausible yet be completely ungrounded:

- The model might guess an email from the attendee's name.
- The model might pick 9:00 AM even though the user never mentioned a time.
- The model might interpret "next Tuesday" in a different week or timezone than the user intended.
- The model might pick an address or customer ID resembling sample data it saw earlier.

If the tool uses those values to send invitations, book calendar slots, or update records, a guess becomes a real business action. Never let the model fill gaps with guesses merely to satisfy a schema.

## 2. Distinguishing Missing, Ambiguous, and Malformed Details

These three cases require different handling:

| Case | Example | Appropriate action |
| --- | --- | --- |
| Missing detail | "Schedule a meeting with Linh" without an email or time | Ask the user to provide the missing field. |
| Ambiguous | "Next Friday" when it could mean the upcoming Friday or the Friday of the following week | Ask to confirm the exact date. |
| Malformed | User provides time `25:90` or an invalid email | Explain that the data is invalid and ask them to re-enter it. |
| Sufficiently grounded | Email was explicitly given by the user and time is specified with timezone | Safe to invoke the tool after checking remaining conditions. |

Do not re-ask for information already clearly stated in the conversation history or retrievable from a trusted source the application is authorized to access. At the same time, do not infer a value simply because it is common or looks reasonable. If multiple interpretations affect the outcome, ask the user to choose.

## 3. JSON Schema `required` Is Not a Mechanism for Asking the User

Spring AI generates JSON Schema from method parameters or function input types. By default, tool parameters are required. You can make a parameter optional with `@ToolParam(required = false)` or `@Nullable`.

Example:

```java
class MeetingTools {

    @Tool(description = "Create a meeting using the attendee's email and start time")
    public MeetingResult createMeeting(
            @ToolParam(description = "Exact email address of the attendee", required = false)
            String attendeeEmail,
            @ToolParam(
                    description = "ISO-8601 start timestamp with offset, e.g. 2026-12-08T09:00:00+07:00",
                    required = false)
            String startAt) {
        // Validate before calling the calendar service.
        return createOnlyWhenComplete(attendeeEmail, startAt);
    }
}
```

In this example, `attendeeEmail` and `startAt` are optional at the JSON Schema level. That only allows the model to omit a field when no value is available yet. Both details remain mandatory from a business standpoint to create a meeting; the callback must refuse to create the meeting when either is missing.

Here is the distinction to keep in mind:

- **Required in schema:** the model is required to send that field when invoking the tool.
- **Optional in schema:** the model may omit the field if it does not yet have a value.
- **Required in business logic:** the service must not perform the action if essential details are missing.

A field can be optional in the schema while still mandatory in business logic. This allows the application to detect omitted fields, return a clarification request, and avoid performing the action.

Do not mark every field optional. Use this approach only for details that may be missing or undetermined when the model decides to call the tool. Fields that can reliably be derived from user input or trusted sources can still be declared required. Either way, the callback must always validate at runtime.

## 4. Writing Tool Descriptions That Instruct the Model to Ask

Tool descriptions should state invocation preconditions and values that must never be guessed. Short, concrete descriptions are usually more effective than broad generic instructions.

```java
@Tool(
    name = "create_meeting",
    description = "Create a meeting once you have the attendee's exact email "
            + "and an explicit start timestamp with timezone. "
            + "Do not guess the email, time, or timezone. If anything is missing or ambiguous, "
            + "ask the user first and do not call the tool yet."
)
public MeetingResult createMeeting(
        @ToolParam(description = "Email supplied by the user or verified from contacts", required = false)
        String attendeeEmail,
        @ToolParam(description = "ISO-8601 timestamp with UTC offset; do not choose a time yourself", required = false)
        String startAt) {
    // Validation and execution are shown below.
}
```

Parameter descriptions should also specify acceptable data sources:

- Email must be explicitly stated by the user or retrieved from a directory the application is authorized to query.
- Time must include an explicit date, time of day, and timezone.
- If the user provides only part of the information, do not fill in the rest automatically.
- Do not apply hidden defaults for details that alter the action.

Tool descriptions are guidance for the model, not a security control. The callback must still validate and verify everything before calling the service.

## 5. Setting Clarification Rules in the System Prompt

To help the model follow conversational rules, place clear instructions in the system message. Example:

```java
ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultSystem("""
                You are a meeting scheduling assistant.

                Before calling create_meeting, verify the attendee's email
                and the start timestamp with timezone from the current request or
                user-confirmed conversation history.

                If any detail is missing or ambiguous, ask the user a brief
                question to clarify. Do not invent an email, meeting time, date,
                or timezone. Do not call the tool until all details are available.

                Use only information explicitly provided by the user or data
                verified by the application from a trusted source.
                """)
        .build();
```

The system prompt encourages the model to ask before calling the tool. However, prompts do not guarantee strict compliance. Model providers can still return missing, invalid, or fabricated arguments. Never treat the prompt as the final validation layer.

## 6. Conversation Example: Asking Before Calling the Tool

User:

> Schedule a meeting with Linh next Tuesday.

The assistant should recognize that details are missing and ask:

> Could you share Linh's email address and the meeting start time? I can use Vietnam time (+07:00) if you confirm.

User:

> Her email is linh@example.com, December 1 at 9 AM Vietnam time.

Once the date, time, and timezone are clear, the assistant constructs complete arguments, for example:

```json
{
  "attendeeEmail": "linh@example.com",
  "startAt": "2026-12-01T09:00:00+07:00"
}
```

The example date is illustrative only. In real applications, resolve dates from an explicit reference timestamp and timezone; never copy example dates into live requests.

## 7. Defensive Callback: Do Not Call the Service When Details Are Missing

Even when the model is instructed to ask, the callback must still check arguments. If details are missing, return a business result with status `NEEDS_CLARIFICATION`. This result goes back to the model so it can ask the user in the next turn.

```java
public record MeetingResult(
        String status,
        List<String> missingFields,
        String clarificationQuestion,
        String meetingId) {
}
```

The tool method can validate before executing:

```java
@Component
public class MeetingTools {

    private final CalendarService calendarService;
    private final EmailPolicy emailPolicy;

    public MeetingTools(CalendarService calendarService, EmailPolicy emailPolicy) {
        this.calendarService = calendarService;
        this.emailPolicy = emailPolicy;
    }

    @Tool(
        name = "create_meeting",
        description = "Create a meeting when exact email and clear start time are known. "
                + "Do not guess missing values; if missing, return status NEEDS_CLARIFICATION."
    )
    public MeetingResult createMeeting(
            @ToolParam(description = "Attendee email provided by the user", required = false)
            String attendeeEmail,
            @ToolParam(description = "ISO-8601 timestamp with UTC offset", required = false)
            String startAt) {

        List<String> missing = new ArrayList<>();

        if (attendeeEmail == null || attendeeEmail.isBlank()) {
            missing.add("attendeeEmail");
        }
        if (startAt == null || startAt.isBlank()) {
            missing.add("startAt");
        }

        if (!missing.isEmpty()) {
            return new MeetingResult(
                    "NEEDS_CLARIFICATION",
                    missing,
                    "Please provide the attendee's email address and a start time "
                            + "with an explicit date, time, and timezone.",
                    null);
        }

        OffsetDateTime meetingStart;
        try {
            meetingStart = OffsetDateTime.parse(startAt);
        }
        catch (DateTimeParseException exception) {
            return new MeetingResult(
                    "NEEDS_CLARIFICATION",
                    List.of("startAt"),
                    "Unrecognized timestamp format. Please provide date, time, "
                            + "and UTC offset in ISO-8601 format.",
                    null);
        }

        if (!emailPolicy.isValid(attendeeEmail)) {
            return new MeetingResult(
                    "NEEDS_CLARIFICATION",
                    List.of("attendeeEmail"),
                    "Invalid email address. Please confirm the email address.",
                    null);
        }

        MeetingConfirmation created =
                calendarService.createMeeting(attendeeEmail, meetingStart);

        return new MeetingResult(
                "CREATED",
                List.of(),
                null,
                created.meetingId());
    }
}
```

In this example, `EmailPolicy` is an application-injected domain validator. Crucially, every missing or malformed branch returns before calling `calendarService.createMeeting(...)`. Consequently, no meeting is ever scheduled with incomplete facts.

When the callback returns `NEEDS_CLARIFICATION`, `ToolCallingAdvisor` sends the result back to the model. The model can read `status`, `missingFields`, and `clarificationQuestion`, then prompt the user. Once the user replies, the next turn can proceed with the added details.

With this pattern, keep `returnDirect = false` (default) so `NEEDS_CLARIFICATION` returns to the model and the model asks the question. If `returnDirect = true` is enabled, the result goes straight to the caller; the application itself must then inspect the status and display the clarification question because the model never receives the tool result.

## 8. Do Not Use Exceptions for Routine Missing Conversational Details

Missing information needed to complete a task is typically an expected business state, not a technical error. Return a structured result so the model can ask follow-up questions.

| Scenario | Handling approach |
| --- | --- |
| Missing attendee email | Return `NEEDS_CLARIFICATION`, listing the missing field. |
| Ambiguous date or time | Return `NEEDS_CLARIFICATION`, requesting an explicit date/time. |
| Malformed date/time | Return `NEEDS_CLARIFICATION` or `INVALID_ARGUMENT` with formatting guidance. |
| User lacks permission to create meeting | Deny per authorization policy; do not ask for extra data to bypass permissions. |
| Calendar service timeout | Handle as an execution failure; apply an appropriate exception processor and retry policy. |
| Connection or programming error | Record as a technical error; do not disguise it as missing details. |

If a callback throws `IllegalArgumentException`, Spring AI may convert that runtime exception into a message sent back to the model depending on `ToolExecutionExceptionProcessor` configuration. That works for some argument errors, but is less explicit than a structured business result for a Q&A clarification flow. Avoid sending stack traces, SQL, or internal details to the model.

## 9. When Should a Field Be Required vs. Optional?

Decide based on the actual data source and desired behavior:

| Field category | Example | Schema | Runtime check |
| --- | --- | --- | --- |
| Always determinable from request or trusted context | Order ID just stated explicitly by the user | Can be `required` | Verify existence and access rights. |
| May not yet be supplied by the user | Attendee email | `required = false` if allowing callback-driven clarification | Return `NEEDS_CLARIFICATION` if missing. |
| Derivable from server configuration, not the model | Tenant ID, actor ID | Omit from schema | Read from security context / `ToolContext`. |
| Has a safe, well-documented default | Account's default display unit | Can be optional | Apply default from trusted configuration. |
| Ambiguous and affects the outcome | "Next Friday", "in the morning" | Optional until clarified | Ask user to select a specific value. |

Never use defaults to fill in action-defining details such as recipient, target account, monetary amount, delivery date, or address. Defaults are appropriate only when they reflect an explicit, explainable product policy accepted by the user.

## 10. Syntactically Valid Values Can Still Be Guesses

A callback can check that an email is well-formed or a timestamp parses cleanly, but those checks do not prove the user provided the value. For example, `linh@example.com` is syntactically valid; that does not prove it belongs to the Linh mentioned in the request.

For critical details, the application must verify provenance:

- If retrieved from a directory, verify the lookup matches the named person and lies within authorized scope.
- If taken from conversation history, require that the user explicitly stated or confirmed the value in a prior turn.
- If provenance cannot be verified, ask the user to confirm the value before executing.
- For impactful operations, display the exact arguments to be used and require confirmation through an application-managed mechanism.

Do not add a `userConfirmed: true` field to the JSON Schema for the model to populate itself. The model cannot self-attest user confirmation. Confirmation state must be stored or created by the application, such as in conversation/session state or a server-side approval record.

`@Tool(requiresConfirmation = true)` can pause the tool calling loop so the application can collect a decision on the tool call. Confirmation is suitable for approving concrete values and actions before execution; it does not replace clarifying questions when arguments are missing or ambiguous.

## 11. Ask Only for What Is Missing, Not Everything Again

When a few fields are missing, ask concisely and list only the fields needed. Do not force the user to re-enter information already supplied.

Examples:

| Known details | Missing detail | Appropriate question |
| --- | --- | --- |
| Attendee, meeting date | Start time | "What time would you like to meet?" |
| Email, time | Specific date | "Which calendar date would you like to choose?" |
| Date and time | Unclear timezone | "Is that time in Vietnam time or another timezone?" |
| Order | Delivery address missing street number | "Could you add the street number and street name?" |
| Product | Quantity | "How many units would you like to order?" |

If multiple fields are missing, ask for them in a single question to reduce back-and-forth turns. Do not ask for details the application can safely resolve from authenticated context.

## 12. Do Not Confuse Missing Details with Access Permissions

A tool may lack business details or the user may lack permissions. These two cases must not be handled the same way:

- **Missing details:** ask the user to provide them, e.g., recipient email not yet supplied.
- **Insufficient permissions:** deny per policy, e.g., user is not allowed to view another user's account.
- **Non-existent data:** return a business status like `NOT_FOUND`; do not substitute another ID.
- **Ambiguous data:** ask to clarify; do not silently pick a similar object.

Never ask the user for `actorId`, `tenantId`, roles, or access tokens. Those belong to server-managed authentication and `ToolContext`. The model supplies only business arguments declared in the schema.

## 13. Avoid Partial Execution in Multi-Tool-Call Batches

A single model response can request multiple tool calls at once. If one tool in the batch detects missing details, it can return `NEEDS_CLARIFICATION`, while other tools may already have executed successfully. For operations with side effects, design to prevent unintended partial state.

Useful principles:

- Do not let the model bundle dependent operations into parallel tool calls if a later step relies on an earlier step's result.
- For workflows needing complete details upfront, create a sequential orchestrating business tool or validate everything before triggering side effects.
- Use idempotency keys for operations that might be re-invoked after the user supplies additional details.
- Do not treat one tool returning `NEEDS_CLARIFICATION` in a batch as automatic rollback for other tools that already ran.
- If confirmation is needed before sensitive actions, use tool confirmation mechanisms; confirmation does not replace asking for missing details.

## 14. Testing to Prove the Model Does Not Guess

Tests must not only check that the model asks in a single example. They must verify the callback produces no side effects when inputs are missing, invalid, or unconfirmed.

| Scenario | Expected outcome |
| --- | --- |
| User has not provided email | Model asks for email; tool is not called or callback returns `NEEDS_CLARIFICATION`; calendar service is never invoked. |
| User has not specified meeting time | Does not pick 9 AM automatically; asks user. |
| Relative date is ambiguous | Asks for specific date before creating meeting. |
| Arguments omit optional field | Callback receives null/missing field and returns clarification status. |
| Arguments contain malformed email or date/time | Returns correction guidance; service is not called. |
| Model sends ungrounded yet syntactically valid value | Syntax validity is not treated as confirmation; verify data provenance or ask user to confirm. |
| Arguments complete and valid | Service is called exactly once. |
| User supplies info in next turn | Tool executes only after details are confirmed. |
| Service timeout | Handled as technical failure, not by asking user to re-enter valid fields. |
| Two tool calls in one batch | Verify per-tool side effects and partial state per design. |

Example unit test for the missing-details branch:

```java
@Test
void asksForMissingEmailAndDoesNotCreateMeeting() {
    MeetingResult result = meetingTools.createMeeting(
            null,
            "2026-12-01T09:00:00+07:00");

    assertThat(result.status()).isEqualTo("NEEDS_CLARIFICATION");
    assertThat(result.missingFields()).containsExactly("attendeeEmail");
    assertThat(result.clarificationQuestion()).contains("email");

    verifyNoInteractions(calendarService);
}
```

This test invokes the method directly to verify the execution boundary. Integration tests with a mock chat model can confirm that the system prompt and tool result cause the assistant to generate a clarifying question. Tests against a live model/provider should supplement to observe real behavior, not replace validation unit tests.

## 15. Safe Tool Call Processing Workflow

When receiving a user request, follow this sequence:

1. Identify the required tool and list the minimum business arguments.
2. Read the current request and conversation history to identify explicitly supplied details.
3. Use trusted application sources if details can and may be looked up.
4. If anything is missing or ambiguous, ask the user before calling the tool.
5. Publish schemas and parameter descriptions accurately reflecting required/optional; never force the model to fill unknowable values.
6. Inside the callback, validate nulls, blanks, formats, value ranges, and consistency.
7. If details are missing, return `NEEDS_CLARIFICATION` without invoking the business service.
8. Execute business logic only after arguments are valid and grounded.
9. Enforce authorization, auditing, and idempotency before impactful operations.
10. Test both the clarification branch and the successful execution branch.

## Key Takeaways

- JSON Schema guides argument generation; it does not prevent the model from guessing.
- Spring AI treats tool parameters as required by default. `@ToolParam(required = false)` or `@Nullable` allows omitting a field.
- Spring AI documentation warns: if a field is required and the model has no basis to determine it, it may fabricate a value.
- Optional in schema does not mean optional in business logic. The callback can return `NEEDS_CLARIFICATION` and stop before calling the service.
- Use tool descriptions and the system prompt to instruct asking when details are missing or ambiguous; always re-verify at runtime.
- Missing details are a conversational/business state; infrastructure or execution failures require separate exception handling.
- Syntactic validity does not prove provenance; for impactful operations, verify data provenance or require application-managed confirmation.
- Never execute side effects when arguments are missing, invalid, or unconfirmed.

## References

- [Spring AI 2.1.0 Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/2.1/api/tools.html)
- [Spring AI 2.1.0 Reference — JSON Schema and Required/Optional Parameters](https://docs.spring.io/spring-ai/reference/2.1/api/tools.html#_json_schema)
- [Spring AI 2.1.0 Reference — Exception Handling](https://docs.spring.io/spring-ai/reference/2.1/api/tools.html#_exception_handling)
- [Spring AI API — ToolParam](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/annotation/ToolParam.html)
- [Spring AI Reference — ChatClient](https://docs.spring.io/spring-ai/reference/2.1/api/chatclient.html)

Examples are based on Spring AI 2.1.0. Argument generation behavior also depends on the model and provider; test against your actual deployment endpoint, while always keeping application-side validation as the final boundary before calling business services.
