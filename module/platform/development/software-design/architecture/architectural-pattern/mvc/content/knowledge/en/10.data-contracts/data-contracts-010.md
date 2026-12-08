# Preventing Internal Details from Leaking Through Responses

In the **MODEL_VIEW_CONTROLLER** module, the Controller receives requests, invokes the application layer or Model, and chooses the response and data for the client. Returned data is a public contract: it defines what information the client is authorized to see and what structure it can rely on. If the Controller returns entities or internal objects directly, the application can accidentally disclose sensitive data, storage structure, or technical details not meant for users.

To prevent leakage, define clearly what data is permitted in responses, transform that data into dedicated output DTOs, and test the actual serialized content. Hiding a field in the UI does not protect data if that field is still included in the JSON or HTML sent to the browser.

## 1. What Is Internal Detail Leakage?

Leakage occurs when a response contains information beyond the client's needs or discloses details the application must keep private. Data can leak via HTML, JSON, XML, headers, error messages, URLs, or accompanying metadata.

A user entity might contain:

~~~java
public class UserEntity {
    private Long id;
    private String displayName;
    private String email;
    private String passwordHash;
    private boolean enabled;
    private String resetToken;
    private Instant lastLoginAt;
    private String internalNote;
    private Instant createdAt;
    // getters and setters
}
~~~

A profile page might only need display name and email. If the Controller returns the entire **UserEntity**, the response risks exposing the password hash, reset token, internal notes, or unnecessary fields. Even if the current template does not display those fields, an API serializer may automatically include them in JSON.

Leakage is not limited to passwords or tokens. Other examples include:

- Internal cost prices, profit margins, operational notes, or moderation states.
- External system IDs, table names, column names, or entity relationships.
- Email addresses, phone numbers, or personal data not required by the feature.
- Stack traces, SQL statements, file paths, hostnames, or configuration details.
- Record counts, internal error codes, or metadata aiding system structure enumeration.

Information does not have to be an absolute secret to warrant withholding if the client has no valid reason to receive it.

## 2. Why Is Returning Entities Directly Risky?

Entities are typically designed to manage business domain state and relationships or mirror the database. Responses require a stable structure serving clients. Those two goals differ.

When serializing entities directly, common risks include:

1. **Unintended field exposure:** adding a new attribute to an entity may automatically surface it in responses.
2. **Coupling to storage structure:** renaming columns, relations, or ORM types can alter the API.
3. **Internal relation leakage:** serializers may traverse nested relations and return far more data than expected.
4. **Serialization cycles:** two entities referencing each other can trigger errors or overly deep JSON trees.
5. **Unintended queries:** accessing lazy relations during rendering or serialization can trigger extra queries and slow down responses.
6. **Weak permission control:** the same entity may serve multiple roles while each role is only permitted to see a distinct subset of fields.

For instance, if **OrderEntity** holds customer, shipping address, payment transactions, and operational notes, serializing the whole entity can expose relations and fields unneeded by an order list page.

## 3. Use Response DTOs Following the Allowlist Principle

A response DTO explicitly defines the fields permitted for outbound delivery. This is an **allowlist** approach: declare only data meant to be exposed rather than taking an entire entity and attempting to strip out sensitive fields one by one.

Example public profile DTO:

~~~java
public record UserProfileResponse(
        String displayName,
        String email
) {}
~~~

The Controller or mapper converts the entity to a DTO:

~~~java
public UserProfileResponse toProfileResponse(UserEntity user) {
    return new UserProfileResponse(
            user.getDisplayName(),
            user.getEmail()
    );
}
~~~

The endpoint returns the DTO:

~~~java
@RestController
@RequestMapping("/api/users")
public class UserController {
    private final UserQuery userQuery;
    private final UserResponseMapper mapper;

    public UserController(UserQuery userQuery, UserResponseMapper mapper) {
        this.userQuery = userQuery;
        this.mapper = mapper;
    }

    @GetMapping("/{id}")
    public UserProfileResponse profile(@PathVariable long id) {
        UserEntity user = userQuery.getById(id);
        return mapper.toProfileResponse(user);
    }
}
~~~

The serializer sees only the two fields on **UserProfileResponse**. If **resetToken** or **internalNote** is later added to the entity, the response does not automatically change. The output contract becomes explicit and resilient to internal structural edits.

In server-side MVC, the same principle applies to view models. The Controller passes an object containing only fields needed by the template; the template never receives the full entity and decides for itself which fields to hide.

## 4. Separate Input and Output Contracts

DTOs receiving requests and DTOs returning responses serve distinct purposes. Sharing one class for both directions can let clients submit fields they must not control or cause responses to accidentally expose internal fields.

For example, do not accept a **UserEntity** directly for profile updates:

~~~java
@PutMapping("/{id}")
public UserEntity update(
        @PathVariable long id,
        @RequestBody UserEntity user) {
    // Risk: client can send extra fields they are not allowed to modify
    return userService.update(id, user);
}
~~~

Instead, define a request DTO with only editable fields and a response DTO with only viewable fields:

~~~java
public record UpdateProfileRequest(
        @NotBlank @Size(max = 80) String displayName
) {}

public record UserProfileResponse(
        String displayName,
        String email
) {}
~~~

The Controller translates the request into a business command and converts the result into a response:

~~~java
@PutMapping("/{id}/profile")
public UserProfileResponse updateProfile(
        @PathVariable long id,
        @Valid @RequestBody UpdateProfileRequest request) {
    UserProfile profile = userService.updateDisplayName(
            id,
            request.displayName()
    );
    return new UserProfileResponse(profile.displayName(), profile.email());
}
~~~

Separating the two DTOs prevents **mass assignment**: clients cannot inject extra fields such as **role**, **enabled**, **passwordHash**, or **accountBalance** hoping the framework binds them to the entity. The use case must still enforce permissions and business rules; DTOs simply constrain the input shape.

## 5. Return Different Data by Purpose and Access Permission

Not every user is permitted to see the same dataset. A support agent may need processing status and order number; an order owner can view the shipping address; finance staff may need authorized payment details.

Responses can be designed by use case or role:

| Response | Recipient | Example Fields |
| --- | --- | --- |
| **OrderSummaryResponse** | Order list | Order number, creation date, status, total amount |
| **OrderDetailResponse** | Order owner | Line items, authorized shipping address, total amount |
| **OrderSupportResponse** | Authorized support staff | Order number, processing status, necessary contact info |
| **OrderFinanceResponse** | Authorized finance staff | Total amount, payment status, appropriate transaction IDs |

Do not use one giant DTO holding every field and rely on the View to hide unneeded parts. If a field is not permitted for a client, it must not appear in that client's response body.

Access permissions must be verified before building the response. For example, checking only that a user is logged in is insufficient; the application must also verify the user is allowed to view the exact requested order. This is resource-level authorization, preventing insecure direct object reference (IDOR) vulnerabilities.

## 6. Controlling Nested Data and Relationships

A Response DTO can contain child DTOs, yet each level must be intentionally designed. Never place an entity as a child field inside a response DTO expecting the serializer to figure out data boundaries on its own.

Example:

~~~java
public record OrderSummaryResponse(
        String orderNumber,
        String status,
        List<OrderLineResponse> lines,
        MoneyResponse total
) {}

public record OrderLineResponse(
        String productName,
        int quantity
) {}

public record MoneyResponse(
        long amount,
        String currency
) {}
~~~

Here, **OrderSummaryResponse** contains controlled response types. It does not directly reference **OrderEntity**, **ProductEntity**, or internal payment objects.

When designing nested data, evaluate:

- Structural depth and maximum number of elements returned.
- Which fields are necessary at each level.
- Whether sub-lists require pagination.
- Whether serialization cycles or oversized payloads could occur.
- Whether the user has permission to view each related resource.

Compact responses are easier to maintain and save bandwidth. If clients need detailed data for a related resource, provide a separate endpoint or a well-designed projection.

## 7. Do Not Leak Details Through Errors and Metadata

Responses include error payloads. An exception can contain table names, file paths, query strings, input values, or environment info. Returning raw exception text to clients exposes how the system works internally.

Instead of:

~~~java
@ExceptionHandler(Exception.class)
public ResponseEntity<String> handle(Exception exception) {
    return ResponseEntity.internalServerError()
            .body(exception.getMessage());
}
~~~

Return a public error structure with a stable code and safe message:

~~~java
public record ApiError(
        String code,
        String message,
        String traceId
) {}

@ExceptionHandler(Exception.class)
public ResponseEntity<ApiError> handleUnexpected(
        Exception exception) {
    // Log the full exception server-side with the matching traceId
    ApiError error = new ApiError(
            "INTERNAL_ERROR",
            "An error occurred. Please try again later.",
            currentTraceId()
    );
    return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR)
            .body(error);
}
~~~

The example above illustrates only the structure; how trace IDs are obtained and logged depends on the logging setup. Clients receive an error code and message sufficient for handling. Operations teams use the trace ID to inspect access-controlled logs.

Avoid returning the following unless there is an explicit public justification:

- Stack traces, package names, class names, or library versions.
- SQL, table schemas, hostnames, internal network addresses.
- Tokens, cookies, authentication headers, or session data.
- Raw exception details or sensitive input values.
- Absolute file paths and environment configurations.

Metadata also requires scrutiny. For example, total record counts, pagination info, internal IDs, or debug headers can reveal system scale and structure. Expose only metadata required by the contract.

## 8. Are Field-Hiding Annotations Sufficient?

Some serialization libraries support annotations like **@JsonIgnore** or view configurations to exclude fields from JSON. They help in certain scenarios, but should not be the sole protection for sensitive data.

| Approach | Benefit | Caveats to Watch |
| --- | --- | --- |
| Dedicated Response DTO | Explicit allowlist, contract independent of entity | Requires mappers or projections |
| **@JsonIgnore** | Quick way to omit a field from JSON | Easy to forget when adding endpoints or using another serializer |
| Serialization views | Can select field groups per view | More complex setup, hard to track across many roles |
| Return entity and strip fields before sending | Reusable in short-term code | Easy to miss new fields and hard to prove what is permitted |

For public responses or responses near sensitive data, dedicated DTOs are usually easiest to govern. If using annotations on entities, test responses at the endpoint level and audit every serialization path. Never treat a field's absence from one template as proof it is not being transmitted.

## 9. Stable Response Contracts When the Model Changes

A data contract is part of the interface clients depend on. If responses mirror entities directly, internal edits turn into accidental API changes.

For instance, an entity initially has a **name** field. Later the team renames it to **displayName** or splits it into **firstName** and **lastName**. If the response uses a DTO, the mapper can keep supplying **displayName** to clients. If the entity is serialized directly, JSON structure shifts with internal refactoring.

Guidelines for keeping contracts stable:

- Name fields in client and domain-purpose terms rather than database column names.
- Add new fields only when meaningful and non-breaking for existing clients.
- Never silently change field types or meanings.
- When breaking changes are necessary, use versioning or a time-boxed transition plan.
- Explicitly document nullability, optional fields, date-time formats, and measurement units.
- Avoid exposing unstable internal enums if their names or meanings may change.

For example, responses should explicitly carry currency rather than sending a unitless number. Dates and times should have defined formats and time zones. Such details let clients interpret data without guessing.

## 10. Testing to Catch Leakage

Response tests should assert both required fields that must be present and sensitive fields that must never appear. Checking only status 200 or successful template rendering is not enough.

Scenarios to cover:

- Public profiles include only display name and authorized public email.
- Responses exclude password hash, reset token, internal notes, or internal roles if the client lacks permission to view them.
- Users cannot retrieve another user's resource response by swapping IDs.
- Nested DTOs do not pull in entities or unintended relationships.
- 500 errors contain no stack traces, SQL, or environment info.
- Adding a new field to an entity does not automatically alter public responses.
- Role-specific responses contain only data authorized for that role.

JSON testing example with Spring MockMvc:

~~~java
@WebMvcTest(UserController.class)
class UserControllerTest {
    @Autowired
    MockMvc mvc;

    @MockBean
    UserQuery userQuery;

    @Test
    void profileDoesNotExposeInternalFields() throws Exception {
        given(userQuery.getProfile(7L))
                .willReturn(new UserProfileResponse(
                        "Lan",
                        "lan@example.test"
                ));

        mvc.perform(get("/api/users/7"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.displayName").value("Lan"))
                .andExpect(jsonPath("$.email").value("lan@example.test"))
                .andExpect(jsonPath("$.passwordHash").doesNotExist())
                .andExpect(jsonPath("$.resetToken").doesNotExist())
                .andExpect(jsonPath("$.internalNote").doesNotExist());
    }
}
~~~

This is an illustrative example; adjust return types, routes, and mock setup to match your application. Add contract tests to confirm multiple endpoints or API versions adhere to published response schemas.

## 11. Safe Response Design Process

When building a new endpoint or View, follow this sequence:

1. Identify who will receive the response and how the data will be used.
2. List the fields required to fulfill the feature.
3. Classify public fields, role-restricted fields, and internal fields that must never be sent out.
4. Create an allowlisted response DTO or view model.
5. Transform Model data into the DTO via a controlled mapper or projection.
6. Verify resource access permissions before fetching and returning data.
7. Use a public error structure, keeping technical details in server-side logs.
8. Test actual payloads, including forbidden fields and nested data.
9. Assess compatibility impact whenever contracts change.

For an order detail page, start by asking: what does a buyer need to see to track their order? From there, build **OrderDetailResponse** containing order number, status, line items, and total amount. Operational notes, fraud flags, and internal integration IDs do not belong in the buyer's contract. An internal support screen may need additional fields, yet must use a dedicated response and enforce matching permissions.

## Conclusion

Responses are a public contract between the application and its clients. To prevent internal detail leakage, use allowlisted response DTOs or view models, separate input DTOs from output DTOs, control nested data, verify access permissions, and map errors into safe messages. Testing actual payloads catches unintended fields and keeps Model changes from silently exposing data or breaking MVC application contracts.
