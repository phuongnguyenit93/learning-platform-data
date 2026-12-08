# Reading Input and Converting It into Typed Data

In MVC, the Controller is the boundary that receives interactions from outside the application. In web applications, data usually arrives as strings in URLs, query strings, headers, or forms; JSON payloads can contain numbers, strings, booleans, arrays, and objects. The Model and business services need to receive data with clear types and meanings, such as `long taskId`, `LocalDate dueDate`, or a `CreateTaskCommand`.

Therefore, the Controller must read input, convert external representations into types the application understands, validate the data, and only then invoke business logic. Proper conversion keeps handling code readable, catches errors early, and prevents domain rules from having to deal with untrusted raw strings.

## Where Does Controller Input Come From?

An HTTP request can carry data in multiple locations. Each location has its own purpose and decoding rules:

| Input source | Example | Typical target type |
|---|---|---|
| Path variable | `/tasks/42` | `TaskId`, `long`, `UUID` |
| Query parameter | `/tasks?page=2&active=true` | `int`, `boolean`, enum, filter |
| Form field | `title=Write documentation` | Form object or command |
| JSON body | `{"title":"Write documentation"}` | DTO/request object |
| Header | `If-Match`, `Accept-Language` | String parsed per header contract |
| Cookie or session | session ID, UI preferences | Session data type or verified value |
| Multipart upload | files and metadata | `MultipartFile`, typed metadata |

The Controller needs to know which data is required, which can be absent, which formats are accepted, and what size limits apply. Never assume every value sent by the browser is valid or trustworthy. Clients can send requests directly without using the UI provided by the application.

## From External Representation to Typed Data

HTTP input is usually a text or byte representation. For instance, the path `/tasks/42` contains the string `"42"`; to invoke business logic, the application must convert that string into an integer or an identifier type `TaskId`. Similarly, `"2026-12-01"` needs to be parsed into `LocalDate` if the contract specifies ISO date format.

An input processing flow usually consists of these steps:

1. **Receive:** read path variables, query parameters, form fields, headers, or body.
2. **Decode:** convert bytes according to charset and content type; parse JSON or form data.
3. **Intentional normalization:** trim whitespace on text fields if the contract permits, normalize formatting or casing when appropriate.
4. **Type conversion:** parse numbers, dates, booleans, enums, UUIDs, or construct a request object.
5. **Data validation:** check required fields, length, value ranges, formats, and cross-field relationships.
6. **Context and permission checks:** identify the current user, authorization to act, and conditions depending on current state.
7. **Build business command:** convert accepted data into a meaningful command or parameters to invoke the Model/service.

```mermaid
flowchart TD
    A[HTTP request] --> B[Read path, query, form, header, or body]
    B --> C[Decode and parse structure]
    C --> D{Type conversion succeeded?}
    D -- No --> E[Return input error]
    D -- Yes --> F[Validate data constraints]
    F --> G{Data valid?}
    G -- No --> E
    G -- Yes --> H[Check context and authorization]
    H --> I[Build typed command]
    I --> J[Call Model or business service]
```

These steps can be automated by the framework via argument resolvers, data binders, JSON deserializers, and validation frameworks. Whether automated or written explicitly, the application still needs to define the contract and error handling.

## Distinguishing Conversion, Validation, and Business Rules

These three kinds of checks are related but not identical:

| Stage | Question to answer | Example |
|---|---|---|
| Type conversion | Can the value be represented by the target type? | Can `"42"` be converted to `long`? |
| Input validation | Does the value meet request constraints? | Is `page` greater than 0 and within limits? |
| Business check | Is the action valid in the current context? | Is the user allowed to edit this task and is the task locked? |

For example, the string `"-5"` converts to `int` successfully, yet may be invalid for a `page` field. The date `"2026-02-30"` cannot convert to `LocalDate` because it does not exist on the calendar. A valid date can still violate a business rule if the deadline must fall within the project's active window.

Do not cram everything into a single parse statement or a single annotation. Separating the steps helps the application return accurate messages for the root cause and place rules where they belong.

## Designing Typed Input Data

### Integers and decimals

Use `int` or `long` for counts, quantities, and numeric identifiers when the value range fits. Check for overflow and business bounds. Do not parse an overly large number into a smaller type and let failures surface deep inside business logic.

For currency or decimal values requiring exact precision, Java typically uses `BigDecimal` instead of `float` or `double`. Binary floating-point types can represent familiar decimal numbers only approximately, causing rounding errors in financial calculations.

```java
import java.math.BigDecimal;

int quantity = Integer.parseInt("12");
long taskId = Long.parseLong("42");
BigDecimal amount = new BigDecimal("125000.50");
```

Construct `BigDecimal` from format-checked input strings; avoid constructing it from a `double` that already carries precision error. Rounding rules, decimal places, and currency units must be clearly specified in business logic.

### Dates, times, and time zones

Choose temporal types according to data semantics:

- `LocalDate` for calendar dates not tied to a specific instant, such as due dates.
- `LocalTime` for time of day without a date or time zone.
- `LocalDateTime` for local date-time when the contract truly carries no time-zone info; be cautious when using it for global events.
- `Instant` for an absolute point on the timeline.
- `OffsetDateTime` or `ZonedDateTime` when an offset or time-zone region must be preserved.

For example, `2026-12-01` fits `LocalDate`. An instant such as `2026-12-01T09:30:00+07:00` includes an offset and can be parsed into `OffsetDateTime`. Never assume every incoming timestamp belongs to the server's time zone.

### Booleans and default values

Booleans in query strings can be sent in various forms depending on the contract. Publish accepted formats—for example, allowing only `true` and `false`—instead of silently interpreting strings like `"yes"`, `"1"`, or `"on"` unless the API specifies them.

In particular, distinguish a missing field from a field with value `false`. In update forms, an unchecked checkbox is not sent; if you use a primitive `boolean`, the application may not tell apart "the user sent false" from "the field was absent". You can use the wrapper `Boolean`, a request object tracking field presence, or explicit conventions per operation type.

Do not silently apply default values if doing so changes the request's meaning. For example, a query missing `page` can default to the first page per contract; however, a missing `approved` field should not automatically become `false` or `true` if business logic needs to know whether the user intentionally submitted it.

### Enums and allowed value sets

For fields accepting only a finite set of values, enums eliminate arbitrary strings:

```java
public enum TaskPriority {
    LOW,
    NORMAL,
    HIGH
}
```

When receiving `priority=HIGH`, the Controller or binder can convert it to `TaskPriority.HIGH`. If it receives `URGENT` which the enum does not support, the request must be rejected with a clear error. Do not call `Enum.valueOf` without catching and mapping errors properly, and do not silently accept near-matches unless the contract permits it.

### Identifiers and domain types

A numeric value might be a quantity, a page number, or an identifier. Using the same `long` type for all of them makes it easy to pass parameters in the wrong order. For large business domains, creating dedicated identifier types such as `TaskId` or `UserId` improves clarity and prevents mix-ups.

```java
public record TaskId(long value) {
    public TaskId {
        if (value <= 0) {
            throw new IllegalArgumentException("TaskId must be greater than 0");
        }
    }
}
```

Parsing a string into `TaskId` can live in a converter or dedicated conversion function. That way, business methods receive a meaningful identifier type rather than an arbitrary number.

### Lists, sets, and repeated values

Query strings can hold multiple values, such as `?status=OPEN&status=IN_PROGRESS`. Specify whether an endpoint accepts one value or multiple values, whether duplicates are allowed, whether order matters, and what the maximum element count is.

Never accept unbounded lists. A request with tens of thousands of IDs or filters can exhaust memory and spike query costs. Cap the number of elements, validate each element, and consider URL/body length limits.

## Using Form Objects or Request DTOs

Avoid passing a collection of loose parameters into every Controller method when they form a single meaningful request. A form object or request DTO groups related fields, describes the input contract, and provides a place to declare validation.

Example of a task creation form:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import org.springframework.format.annotation.DateTimeFormat;

import java.time.LocalDate;

public class CreateTaskForm {
    @NotBlank
    @Size(max = 120)
    private String title;

    @DateTimeFormat(iso = DateTimeFormat.ISO.DATE)
    private LocalDate dueDate;

    private TaskPriority priority = TaskPriority.NORMAL;

    public String getTitle() {
        return title;
    }

    public void setTitle(String title) {
        this.title = title;
    }

    public LocalDate getDueDate() {
        return dueDate;
    }

    public void setDueDate(LocalDate dueDate) {
        this.dueDate = dueDate;
    }

    public TaskPriority getPriority() {
        return priority;
    }

    public void setPriority(TaskPriority priority) {
        this.priority = priority;
    }
}
```

The Controller receives the form object and checks binding/validation errors:

```java
@PostMapping("/tasks")
public String create(
        @Valid @ModelAttribute("form") CreateTaskForm form,
        BindingResult errors) {

    if (errors.hasErrors()) {
        return "tasks/new";
    }

    CreateTaskCommand command = new CreateTaskCommand(
            form.getTitle().trim(),
            form.getDueDate(),
            form.getPriority());

    taskService.create(command);
    return "redirect:/tasks";
}
```

In Spring MVC, the data binder converts request values into typed properties. `@DateTimeFormat` specifies the date format for the field; `@Valid` triggers Bean Validation constraint checks. `BindingResult` must immediately follow the validated parameter so the Controller can inspect errors and return the form. If a string cannot be converted to `LocalDate`, the binder records a type mismatch error; if the date converts successfully yet violates a constraint, validation records the corresponding error.

This snippet is illustrative. The application must define `CreateTaskCommand`, `taskService`, and the corresponding Spring and validation dependencies. When the data is valid, the Controller translates it into a business-meaningful command; the Model does not need to know what field names the HTML form used.

## Controlled Binding Configuration in Spring MVC

Data binding is convenient, but you need to restrict which fields may be bound. If the binder automatically writes every property with a setter onto an object, clients might try sending extra fields like `ownerId`, `approved`, or `role`. This is a form of mass assignment risk.

You can restrict allowed fields for binding:

```java
@InitBinder("form")
void configureTaskFormBinder(WebDataBinder binder) {
    binder.setAllowedFields("title", "dueDate", "priority");
}
```

The name in `@InitBinder` must match the model attribute name. Allow only fields the form actually supports. Even with dedicated request DTOs and small field lists, designing DTOs with restricted fields remains an important layer of defense; do not rely solely on binder configuration.

## Receiving and Converting a JSON Body

For API endpoints, data typically resides in a JSON body. The framework uses a message converter to decode JSON into a request DTO. For example:

```java
public record CreateTaskRequest(
        @NotBlank @Size(max = 120) String title,
        TaskPriority priority) {
}
```

```java
@PostMapping(
        path = "/api/tasks",
        consumes = MediaType.APPLICATION_JSON_VALUE)
public ResponseEntity<TaskResponse> create(
        @Valid @RequestBody CreateTaskRequest request) {

    TaskResponse created = taskService.create(
            new CreateTaskCommand(request.title(), request.priority()));
    return ResponseEntity.status(HttpStatus.CREATED).body(created);
}
```

Malformed JSON or unmappable types can be rejected before the Controller method even runs. Syntactically valid JSON still needs validation and business checks. Agree on `Content-Type`, date formats, field naming conventions, handling of unknown fields, and error response structure between server and client.

## Custom Type Conversion

Domain types such as `TaskId`, `EmailAddress`, or `OrderNumber` may need custom converters so the framework converts strings into the corresponding type. A converter should have a clear responsibility: parse format, construct the target type, and report an error if the value is invalid.

Example with Spring:

```java
import org.springframework.core.convert.converter.Converter;

public class StringToTaskIdConverter implements Converter<String, TaskId> {
    @Override
    public TaskId convert(String source) {
        try {
            return new TaskId(Long.parseLong(source));
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException("Task ID must be an integer", ex);
        }
    }
}
```

In a real application, the converter must be registered with Spring's conversion system. Conversion errors should be mapped to an appropriate input error message without leaking internal exceptions in the response. If `TaskId` has range rules, its constructor or factory continues to guard conditions such as requiring the value to be greater than 0.

Do not create a custom converter for every plain string. Only create domain types and converters when they clarify meaning, enable rule reuse, or prevent passing wrong data.

## Normalizing Data Without Losing Meaning

Normalization helps keep data consistent, but never alter input arbitrarily:

- You may `trim()` leading/trailing whitespace on name or title fields if business rules specify it.
- Do not strip internal whitespace inside text if it carries meaning.
- Do not alter case on passwords, tokens, or case-sensitive codes.
- Do not swap commas for periods in decimal numbers unless the API contract specifies that locale.
- Do not fix invalid dates or nonexistent enum values to "guess" user intent.
- For emails or identifiers, normalization must follow a chosen rule applied consistently at every entry point.

Machine-to-machine APIs should prefer stable, locale-independent formats such as ISO-8601 dates and JSON numeric conventions. Human-facing forms can support local formats, but conversion rules must be explicitly declared to avoid confusing whether `1,234` means one thousand two hundred thirty-four or one point two three four.

## Returning Input Error Feedback

Input errors should specify which field has an issue and how to fix it, without disclosing internal details. They can be categorized as:

| Error type | Example | Common response approach |
|---|---|---|
| Missing required field | Omitted `title` | Field-bound error or 400 response |
| Invalid format | `dueDate=tomorrow` | Invalid date format message |
| Wrong type or overflow | `page=abc`, number exceeding `long` bounds | Conversion error, do not call business logic |
| Constraint violation | Title longer than limit | Validation message |
| Domain rule violation | Due date outside project schedule | Separately mapped business error |

For HTML forms, the Controller typically returns the View with the entered values and per-field errors so the user can fix them. For APIs, use a stable error structure with error codes and field info when appropriate. Some APIs use `400` for unparseable or invalid requests, `401/403` for authentication and permission issues, `404` for nonexistent resources; `422` may be used for syntactically valid payloads that fail semantic processing conditions if the API contract defines it. What matters is consistent usage.

Never return stack traces, internal class names, SQL statements, or sensitive data. Log them on the server side with a correlation ID so you can investigate without exposing those details to the client.

## Security When Reading and Converting Input

Type conversion and validation are part of input defense, but they do not replace other security measures:

- **Size limits:** enforce limits on request bodies, string lengths, list element counts, and uploaded file sizes.
- **Mass assignment prevention:** accept only permitted fields via DTOs/form objects; do not bind requests directly onto entities with sensitive properties.
- **Server-side authorization:** do not trust `userId`, `ownerId`, `isAdmin`, or `approved` sent by the client. Obtain identity from the verified authentication context and check permissions on the resource.
- **Safe queries:** use parameter binding or parameterized query APIs; do not concatenate input strings into SQL.
- **File paths and names:** do not use client-supplied file names or paths directly to access the filesystem; sanitize and constrain storage locations.
- **Output encoding:** input validation does not eliminate the need to encode data when rendering HTML. Valid data can still contain special characters.
- **Protect state-changing requests:** for applications using sessions/cookies, apply proper CSRF protection; this is a request protection responsibility, not a type-parsing step.

The goal is to produce typed, reliable data within the defined contract while keeping authorization decisions and domain rules on the server side.

## Testing the Input Conversion Process

Test both valid cases and malformed data at the Controller boundary:

1. **Conversion tests:** valid numeric strings, non-numeric strings, negative numbers, overflow numbers; valid dates and nonexistent calendar dates; supported and unsupported enums.
2. **Validation tests:** missing required fields, blank strings, excessive lengths, out-of-range values, and overly long lists.
3. **Binding tests:** allowed fields map properly; disallowed fields cannot overwrite sensitive data.
4. **Error response tests:** errors attach to the right fields, status codes match the contract, and responses do not leak internal info.
5. **Integration tests:** send real requests through the framework to verify content types, message converters, data binders, and validation behave as expected.

Example test matrix for a task creation form:

| Input | Expected result |
|---|---|
| `title=Write documentation`, `priority=HIGH` | Conversion succeeds and service is called |
| `title` contains only whitespace | Validation error, service is not called |
| `dueDate=2026-12-01` | Converts to `LocalDate` |
| `dueDate=2026-02-30` | Date conversion error |
| `priority=URGENT` | Enum conversion error |
| Extra `ownerId=1` sent | Not bound onto privileged field |

These tests catch issues right at the request boundary rather than letting type errors surface deep inside the Model or database.

## Self-Review Questions

When designing an endpoint or form, ask yourself:

1. Does the data come from path, query, form, header, or body?
2. Are the target data types and external formats clearly specified?
3. Is a missing field different from an empty or `false` value?
4. Are type conversion, validation, and business rules distinguished?
5. Are there any fields clients should not be allowed to send or edit?
6. Have size limits, element counts, and numeric bounds been enforced?
7. Are conversion errors returned clearly and safely?
8. Can malformed-format cases be tested without running all business logic?

The Controller serves as the bridge between external representations and typed application data. When input contracts are clear, conversions are controlled, and errors are handled right at the boundary, the Model can focus on state and business rules while the View focuses on presentation and user guidance.
