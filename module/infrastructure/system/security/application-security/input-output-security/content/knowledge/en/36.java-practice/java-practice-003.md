# Spring MVC binding and unknown fields

Within the `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY` module, Spring MVC binding is the boundary where request data is converted into Java objects. Field names, data types, property paths, and values can all be controlled by the client. If a request is bound directly to a JPA entity or domain object, a client can send extra fields not displayed in the UI, such as `role`, `ownerId`, `tenantId`, `status`, `approved`, or `passwordHash`. This class of vulnerabilities is commonly known as mass assignment or over-posting.

Secure design must clearly define which object is allowed to receive data for each operation, which fields are bound, how unknown and disallowed fields are handled, limits on nested binding, and how validated DTOs are mapped to domain commands. In Spring MVC, form/query binding via `WebDataBinder` must be distinguished from JSON body deserialization performed by an `HttpMessageConverter` such as Jackson. These two paths handle unknown fields differently; configuring `WebDataBinder` does not automatically control unknown JSON properties.

This lesson focuses on `@ModelAttribute`, `WebDataBinder`, `@InitBinder`, `BindingResult`, `@RequestBody`, Jackson, DTO allowlists, validation, and testing. The goal is to ensure clients can modify only the exact data permitted by the endpoint, cannot overwrite server-managed state, and cannot cause binding to consume excessive resources.

## 1. Binding is a trust boundary

Spring MVC receives data from multiple sources: form fields, query parameters, path variables, multipart metadata, and JSON bodies. After parsing, the framework can assign values to Java object properties via setters, constructor binding, or deserializers.

An object produced after binding must not be treated as trustworthy merely because the framework managed to instantiate it. Binding only proves the data could be mapped under the configured mechanism; it does not prove:

- That the caller is authenticated.
- That the caller has permission to modify the resource or individual fields.
- That the values satisfy business invariants.
- That extra fields were not sent beyond what the UI shows.
- That values contain no dangerous content when displayed or passed to another sink.
- That the request does not cause resource exhaustion via collection indices, nested paths, or large payloads.

A mass assignment example:

```java
public class UserEntity {
    private String displayName;
    private String email;
    private String role;
    private boolean enabled;
    private String tenantId;

    // getters/setters
}
```

If a controller binds a request directly into this entity, a client can attempt to send `role=ADMIN`, `enabled=true`, or another `tenantId`. The fact that a field does not appear in an HTML form does not prevent a client from sending it in a crafted HTTP request.

Create an operation-specific request DTO containing only the fields the client is allowed to supply. Then validate the DTO, verify authorization, and map explicitly to a command/domain model.

## 2. Distinguishing binding paths in Spring MVC

Not all requests travel through the same binder.

| Ingestion method | Primary mechanism | Unknown field control |
|---|---|---|
| `@ModelAttribute` | `WebDataBinder` binds request values to model object | `allowedFields`, `disallowedFields`, suppressed fields, and binder policy |
| `@RequestParam` | Resolves individual parameter and converts to target type | Explicitly declare name, type, and cardinality |
| `@PathVariable` | Resolves route variable and converts | Parse ID/slug per contract; separate authorization |
| `@RequestBody` JSON | `HttpMessageConverter` reads body; typically Jackson | JSON deserialization/`ObjectMapper` config and request DTO |
| `@RequestPart` | Multipart converter/binding per part | Schema for metadata and separate pipeline for files |
| `@RequestHeader` | Resolves declared header | Header allowlist, parsing, and length limits |

`@InitBinder` configures `WebDataBinder` for corresponding binding targets. For JSON bodies, Jackson or another converter performs deserialization before passing the object to the controller; `@InitBinder` is not a general mechanism for rejecting unknown JSON properties.

Therefore, protecting `@ModelAttribute` with `setAllowedFields` does not mean JSON requests receive equivalent protection. Each ingestion path must be configured and tested independently.

## 3. Using request DTOs instead of entities

A request DTO should represent the exact write permissions of an operation, not the full state of a resource.

For example, a profile update feature that only lets the client edit display name and bio:

```java
public class ProfileUpdateForm {
    @NotBlank
    @Size(max = 80)
    private String displayName;

    @Size(max = 2000)
    private String bio;

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public String getBio() {
        return bio;
    }

    public void setBio(String bio) {
        this.bio = bio;
    }
}
```

This DTO has no `role`, `ownerId`, `tenantId`, `enabled`, `createdAt`, or `passwordHash`, because the client is not authorized to decide them in this operation.

After binding and validation succeed, the controller/application service constructs a command using only allowed fields:

```java
ProfileUpdateCommand command = new ProfileUpdateCommand(
    authenticatedUser.id(),
    form.getDisplayName(),
    form.getBio()
);

profileService.update(command);
```

`authenticatedUser.id()` comes from the verified security context, not from a hidden input or request parameter. The domain service proceeds to check permissions and business invariants.

Do not use DTOs containing `Map<String, Object>` or arbitrary objects just to conveniently accept "any field"; if business needs genuinely require extensible metadata, define a separate schema, cap key/value sizes, and allowlist permitted namespaces.

## 4. @ModelAttribute and WebDataBinder

`@ModelAttribute` is commonly used to bind request parameters to a model object, especially with HTML forms. Spring creates or retrieves the model attribute and uses `WebDataBinder` to map request values onto properties.

Basic example:

```java
@PostMapping("/profile")
public String updateProfile(
        @Valid @ModelAttribute("profileUpdateForm") ProfileUpdateForm form,
        BindingResult bindingResult,
        Principal principal) {

    if (bindingResult.hasErrors()) {
        return "profile/edit";
    }

    profileService.update(
        principal.getName(),
        form.getDisplayName(),
        form.getBio()
    );

    return "redirect:/profile";
}
```

`BindingResult` must be placed immediately after the corresponding model attribute parameter so Spring attaches binding/validation errors to the right object. Without a properly placed `BindingResult`, binding or validation errors may be thrown and handled by an exception handler.

Do not pass an entity fetched from a repository directly into `@ModelAttribute` and let the binder write onto that entity. Use a separate form DTO and then map specific fields.

## 5. @InitBinder and field allowlists

For property binding, `WebDataBinder.setAllowedFields` specifies which properties are permitted to be bound. Fields outside the allowlist are suppressed instead of being written to the object.

Example:

```java
@Controller
public class ProfileController {

    @InitBinder("profileUpdateForm")
    void configureProfileBinding(WebDataBinder binder) {
        binder.setAllowedFields("displayName", "bio");
        binder.setAutoGrowNestedPaths(false);
    }

    @PostMapping("/profile")
    public String update(
            @Valid @ModelAttribute("profileUpdateForm") ProfileUpdateForm form,
            BindingResult result,
            Principal principal) {

        if (result.getSuppressedFields().length > 0) {
            result.reject("request.disallowedField");
        }

        if (result.hasErrors()) {
            return "profile/edit";
        }

        profileService.update(
            principal.getName(),
            form.getDisplayName(),
            form.getBio()
        );

        return "redirect:/profile";
    }
}
```

Key points:

- The name in `@InitBinder("profileUpdateForm")` must match the model attribute name.
- The allowlist should name specific fields; avoid broad wildcards when unnecessary.
- Check `getSuppressedFields()` to detect blocked fields and decide whether to reject the request per contract.
- `setAutoGrowNestedPaths(false)` is appropriate when the form does not require the binder to instantiate nested objects; if nested binding is needed, design the DTO/paths explicitly and constrain them separately.
- Do not allow a controller to proceed with updating an object when sensitive fields were submitted without an explicit handling policy.

`setAllowedFields` protects property binding, not authorization. Even if a user is allowed to edit `displayName`, you must still verify that the user has permission on that specific profile.

## 6. Unknown fields and suppressed fields are not the same

Two situations must be distinguished:

- **Unknown/unmapped field:** the request sends a property for which the target object has no matching property.
- **Disallowed/suppressed field:** the property may exist, but binder policy prohibits writing to it in the current operation.

In `WebDataBinder`, `ignoreUnknownFields` by default often allows missing properties to be ignored; exact behavior also depends on the target object and binder configuration. When `allowedFields` is used, disallowed fields can appear in `BindingResult.getSuppressedFields()`.

For example, an entity has `role` while the form only allows editing `displayName`. A request sending `role=ADMIN` is a disallowed field and should be detected via suppressed fields. If a request sends a misspelled `displayNmae` and the target lacks that property, it may be treated as unknown and ignored under binder policy.

For sensitive endpoints, explicitly choose one of these approaches:

1. Reject any field not in the contract.
2. Ignore unknown fields, while strictly never binding or forwarding them into domain/persistence.
3. Support extension fields through a dedicated metadata section with a schema and limits.

Do not silently ignore unknown fields and return success if a client could mistakenly believe the field was saved. In particular, if the server uses `setAllowedFields`, check suppressed fields and map them to a stable public error such as `UNKNOWN_OR_DISALLOWED_FIELD`.

If distinguishing unknown fields from disallowed fields is necessary, base it on the contract/schema and binder configuration; do not reflect raw field names sent in the request back to the client.

## 7. setDisallowedFields is a supplementary layer, not a foundation

`setDisallowedFields` lets you list properties that must not be bound. However, this is a denylist: when an entity gains a new field, that field is not automatically blocked unless the list is updated.

Example of an easily outdated denylist:

```java
@InitBinder
void configure(WebDataBinder binder) {
    binder.setDisallowedFields(
        "role",
        "enabled",
        "tenantId"
    );
}
```

If the entity later adds `accountLocked`, `billingPlan`, or `ownerId`, the old denylist may fail to cover them. For write requests, prefer small DTOs and per-operation `setAllowedFields`. Denylists should only serve as a supplementary defense-in-depth layer.

Do not treat adding a few fields to `setDisallowedFields` as a substitute for request DTOs, authorization, or domain command mapping.

## 8. Constructor binding and property binding

Spring MVC can bind model attributes via constructors or via property/setter binding, depending on the object type, Spring version, and configuration. The two approaches expose different surfaces:

- **Constructor binding:** values are passed into constructor parameters; well suited for immutable request objects with explicit constructors.
- **Property binding:** the binder calls setters or accesses properties after object instantiation; can extend into nested paths and collections.

Immutable constructor DTOs restrict the states that can be constructed, but they do not replace schema validation, authorization, or parameter controls. Explicitly determine which constructor is used and declare only fields the client is allowed to send.

In Spring versions that support declarative binding, configuration can prefer constructor binding and restrict property binding to allowlisted fields. Verify exact behavior on the deployed Spring version rather than relying on assumptions from another version.

Whichever approach is chosen, never bind directly into entities with broad constructors or setters. Create separate request types and map explicitly to commands.

## 9. Nested property paths and collection auto-growth

Property binding can resolve nested paths such as `address.city`, `items[0].quantity`, or map keys. This is convenient for forms, yet it expands both the data surface and resource exposure.

Risks include:

- Clients writing to unexpected sensitive nested properties.
- The binder automatically instantiating nested objects.
- Large collection indices forcing the framework to expand collections or consume memory.
- Complex paths increasing bind/validation cost.
- Arbitrary map keys turning into metadata or internal structures.
- Setters having side effects if binding invokes methods on domain objects.

Mitigations:

- Prefer flat DTOs when the operation is simple.
- If nested DTOs are needed, explicitly define each level and its allowed fields.
- Allowlist the exact nested property paths required for binding.
- Cap collection expansion using `setAutoGrowCollectionLimit`.
- Disable auto-grow nested paths when unnecessary.
- Bound body size, parameter count, key length, and element count.
- Never bind free-form maps directly into entities or configuration objects.
- Never use setters with side effects to perform business logic or persistence writes.

Example capping a collection when a form genuinely has a list of items:

```java
@InitBinder("orderForm")
void configureOrderBinding(WebDataBinder binder) {
    binder.setAllowedFields(
        "items[0].productCode",
        "items[0].quantity",
        "items[1].productCode",
        "items[1].quantity"
    );
    binder.setAutoGrowCollectionLimit(2);
}
```

This example only illustrates a form with at most two fixed items. For variable item counts, define corresponding business limits, schemas, and binder policies; do not create overly broad allowlists merely for convenience.

## 10. Binding and validation are two distinct steps

Binding transfers request values into object properties. Validation checks the bound object against constraints. A value can bind successfully and still be invalid.

Examples:

- The string `"abc"` binds into a `String` field but may violate `@Email`.
- The number `-4` parses as an integer but violates `@Positive`.
- A date parses as a `LocalDate` but fails a business condition.
- `displayName` satisfies `@Size`, yet the user lacks permission to modify that profile.

Use Jakarta Bean Validation on DTOs:

```java
public class TransferForm {
    @NotBlank
    @Size(max = 34)
    private String destinationAccount;

    @NotNull
    @Positive
    @Max(1000000)
    private BigDecimal amount;

    // getters/setters
}
```

`@Valid` triggers validation; `@NotBlank`, `@Size`, `@Positive`, and `@Max` are DTO-level constraints. Invariants that depend on current state, such as account balance, account status, or transfer permissions, must be checked in the domain/application service inside an appropriate transaction.

Do not treat Bean Validation as sanitization or output encoding. Do not HTML-encode values before storing them merely because they passed form validation.

## 11. Handling BindingResult properly

`BindingResult` can hold field errors, object errors, rejected values, and the list of suppressed fields. This is internal information for form handling; never serialize this entire object to the client.

Example:

```java
@PostMapping("/profile")
public ResponseEntity<?> update(
        @Valid @ModelAttribute("profileUpdateForm") ProfileUpdateForm form,
        BindingResult result,
        Principal principal) {

    if (result.getSuppressedFields().length > 0) {
        return ResponseEntity.badRequest()
            .body(PublicErrors.invalidRequest());
    }

    if (result.hasErrors()) {
        return ResponseEntity.unprocessableEntity()
            .body(PublicErrors.validationFailed());
    }

    profileService.update(
        principal.getName(),
        form.getDisplayName(),
        form.getBio()
    );

    return ResponseEntity.noContent().build();
}
```

The example response uses a public error factory; do not return `result.toString()`, `FieldError.getRejectedValue()`, or raw property paths. If an HTML view needs to display per-field errors, map field names through an allowlist and message catalog, then render using an auto-escaping template.

Note parameter ordering: `BindingResult` must immediately follow the model attribute parameter it handles. If misplaced, Spring may fail to attach errors to the expected parameter.

## 12. RequestBody JSON and Jackson unknown properties

For JSON APIs:

```java
@PostMapping(
    path = "/api/profile",
    consumes = MediaType.APPLICATION_JSON_VALUE
)
public ResponseEntity<?> updateJson(
        @Valid @RequestBody ProfileUpdateRequest request,
        BindingResult result,
        Principal principal) {
    // handle errors and map DTO per contract
}
```

Spring uses an `HttpMessageConverter` to read the body. With Jackson, the object is deserialized according to `ObjectMapper` settings and DTO annotations. `WebDataBinder` `@InitBinder` does not automatically control whether Jackson rejects or ignores unknown JSON properties.

Choose an explicit policy:

- **Strict:** reject unknown JSON properties so clients detect contract mismatches.
- **Permissive:** ignore unknown properties when the API needs forward compatibility, while strictly never binding or forwarding unknown fields into the domain.
- **Extensible:** allow only a dedicated metadata section with a schema, size limits, and a key allowlist.

Jackson provides `DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES`; actual behavior depends on the `ObjectMapper`, Spring Boot auto-configuration, converters, and annotations. Do not assume environment defaults are always identical. If an API requires strict mode, configure it explicitly in the mapper/reader or converter applied to the relevant endpoints/versions and verify with integration tests.

`@JsonIgnoreProperties(ignoreUnknown = true)` is an explicit opt-in to ignore unknown properties on the annotated type. Use it only when that is an intentional contract. Avoid broadly enabling `ignoreUnknown = true` across sensitive DTOs without evaluating the impact.

If a specific strict unknown-field policy is needed for certain endpoints, consider an `ObjectReader`/`ObjectMapper` or `HttpMessageConverter` configured per media type/route; do not alter a global mapper in a way that breaks older clients without versioning and compatibility review.

## 13. JSON DTOs must not contain server-managed fields

JSON request example:

```json
{
  "displayName": "Lan Nguyen",
  "bio": "Software Engineer"
}
```

The DTO contains only fields the client is allowed to send. Do not include `role`, `tenantId`, `ownerId`, `enabled`, `createdAt`, `approved`, `storageKey`, or `passwordHash` and hope clients will omit them.

Do not rely on `@JsonProperty(access = READ_ONLY)` or `@JsonIgnore` as the sole protection across every operation. Annotations help describe serialization/deserialization, but authorization and DTO projections must still be designed explicitly. A field might be read-only in one response yet writable by a separate admin operation; use distinct DTOs per operation.

If an API allows administrative roles to update sensitive fields, create a dedicated endpoint/command, verify specific permissions, and audit the action. Do not share one DTO between regular users and admins while relying on the frontend to hide fields.

## 14. Unknown JSON properties: reject, ignore, or capture

The unknown-field policy affects both API compatibility and data safety.

| Policy | Behavior | When appropriate | Risks to control |
|---|---|---|---|
| Reject | JSON containing undeclared properties is rejected | Strict contracts, sensitive endpoints | Older clients sending extra fields may be affected |
| Ignore | Unknown properties are skipped | Clients needing forward compatibility | Clients may mistakenly assume the field took effect |
| Capture | Collects unknown fields into a map/extension object | APIs with a defined extension area | Can introduce mass assignment or oversized data |

Never capture all unknown fields into an entity or `Map<String, Object>` and persist them verbatim. If an extension map exists, define allowed namespaces, data types, key counts, nesting depth, key/value lengths, and which fields can be consumed. Never let extension keys overwrite internal property names or security settings.

With strict rejection, responses should use a code like `UNKNOWN_FIELD` or `INVALID_REQUEST` without echoing the raw property name if that name could cause leakage or XSS. Truncated/encoded field names can be logged under policy for developer diagnostics.

## 15. RequestParam, PathVariable, and cardinality

Single parameters should be declared explicitly rather than binding the entire request into a broad object.

Example:

```java
@GetMapping("/api/files/{fileId}")
public ResponseEntity<?> getFile(
        @PathVariable("fileId") UUID fileId,
        @RequestParam(name = "view", required = false) String view) {
    // parse/allowlist view; authorize fileId
}
```

`UUID` lets Spring convert the path value into a `UUID` type; malformed strings produce a type mismatch. That does not prove the caller has permission on the file. `view` still needs an allowlist, such as `inline` or `download`, before influencing the response.

For repeated query parameters such as `?sort=name&sort=createdAt`, specify whether the endpoint accepts a single value or a list. Use `List<String>` when multiple values are part of the contract; if only a single value is expected, test how the framework handles duplicate parameters and reject ambiguity per policy. Do not let the proxy, framework, and application pick different values.

Do not take `sortField` and concatenate it directly into a SQL/JPQL order expression. Map sort keys onto a fixed server-managed list of columns/fields.

## 16. Type conversion is not canonicalization or sanitization

Spring's `ConversionService` and `PropertyEditor` convert request data to Java types. They do not make content safe for every sink.

For instance, converting `"2026-12-12"` into `LocalDate` only parses a date; it does not verify that the date is permitted by business rules. Converting `"123"` into `UUID` fails on invalid format, but it does not verify that the corresponding resource belongs to the caller.

Do not use custom converters to strip suspicious characters from every string. Silently mutating data can collapse two distinct representations into one, corrupt audit trails, or enable bypasses if another layer inspects the raw value.

Rules:

- Parse according to the target grammar and type.
- Reject ambiguous or partially parsed input.
- Canonicalize only fields with an explicit policy.
- Validate domain invariants after conversion.
- Store the domain representation, not HTML/URL-encoded values.
- Encode at the final output sink.

Do not normalize passwords, tokens, signatures, or opaque IDs unless required by protocol.

## 17. Field markers, checkboxes, and hidden inputs

HTML forms can use hidden fields or markers to represent checkbox states, empty values, or omitted fields. These mechanisms assist UI binding, but they do not establish trust.

- Hidden inputs remain client-controlled and modifiable.
- `readonly` or `disabled` attributes in HTML are not authorization.
- Unchecked checkboxes may omit parameters; form binding can use marker parameters to represent `false`.
- If a field must not be modified by the client, exclude it from the form DTO and allowlist.
- For editable fields, define clear semantics when the parameter is absent, empty, or null.
- Never take `owner`/`tenant`/`role` from a hidden input just because the server rendered it.

If a resource ID must be kept in a form, use the ID to look up the resource and check permissions against the authenticated principal; never trust the ID as proof of ownership.

## 18. File uploads and multipart binding

Multipart requests carry both text fields and file bytes. `MultipartFile` is merely a wrapper around received data, not proof that the file is safe.

- Cap total request size and individual file size at both ingress and application.
- Cap number of files/parts, field names, and metadata.
- Never bind the original filename into a storage path.
- Treat client-supplied content types as untrusted data.
- Detect file type using an appropriate signature/parser and a business allowlist.
- Scan for malware and cap processing resources.
- Generate storage keys server-side.
- Do not place unverified files into the webroot or serve them publicly.
- Store metadata using an explicit DTO/command; do not bind file metadata into a broad entity.

Filenames and validation messages must be encoded for HTML/header/log contexts. Never reflect raw filenames into error pages or `Content-Disposition`.

## 19. CSRF, authentication, and authorization are independent of binding

Binding allowlists do not protect endpoints from forged browser requests. For session/cookie authentication, apply CSRF protection per framework and application policy.

Separate the questions:

- Authentication: which principal does the request belong to?
- CSRF: could the browser be tricked into sending an unintended request?
- Binding policy: which fields is the client permitted to supply?
- Authorization: does the principal have permission to act on the resource/field?
- Domain validation: is the resulting state valid?

An allowlisted form DTO still requires a CSRF token for state-changing requests using cookie sessions. A strict JSON DTO still requires authorization before reading or writing a resource. Do not disable CSRF simply because an endpoint accepts JSON if it can be invoked with credentials automatically sent by the browser.

## 20. Validation errors and rejected values must not be echoed

`BindingResult` and `FieldError` can contain rejected values sent by the client. These values may contain script markers, control characters, passwords, tokens, or huge strings.

Do not:

- Serialize `BindingResult` directly.
- Return `FieldError.getRejectedValue()` to the client.
- Concatenate raw field names or rejected values into messages.
- Log the entire binding error object.
- Put raw values into HTML forms without auto-escaping.

Instead, map errors to public codes and a message catalog:

```java
public record PublicFieldError(String field, String code, String message) {}

public record PublicValidationError(
    String code,
    String message,
    List<PublicFieldError> errors
) {}
```

Field names come from the public form field list; messages are server-managed text. If non-sensitive values must be redisplayed, use only bounded DTO fields with template auto-escaping. Never retain passwords, tokens, or file contents to re-render error forms.

## 21. Exception handling for binding errors

Different binding errors can be mapped into a single public error contract:

| Situation | Common Spring exception | Public handling |
|---|---|---|
| Form conversion/binding failure | `BindException` or `BindingResult` errors | `INVALID_REQUEST` / `VALIDATION_FAILED` |
| Unparseable/undeserializable JSON body | `HttpMessageNotReadableException` | `INVALID_REQUEST` |
| Bean Validation failure on `@RequestBody` | `MethodArgumentNotValidException` if not handled via `BindingResult` | `VALIDATION_FAILED` |
| Query/path parameter type mismatch | `MethodArgumentTypeMismatchException` | `INVALID_PARAMETER` |
| Unknown JSON property in strict mode | Often wrapped in `HttpMessageNotReadableException` | `UNKNOWN_FIELD` or `INVALID_REQUEST` per contract |

Exception names and wrapping may vary by Spring version, converter, and whether the controller declares `BindingResult`. Error handlers should map known error types to stable statuses/codes and fall back to 500 for unrecognized exceptions.

Never return exception messages from Jackson or Spring to clients; they can leak class names, property paths, raw values, or parser internals.

## 22. ControllerAdvice example producing public errors

A centralized handler can construct public error responses without exposing exceptions:

```java
@RestControllerAdvice
public class ApiBindingErrorHandler {

    @ExceptionHandler(HttpMessageNotReadableException.class)
    ResponseEntity<PublicError> unreadableBody() {
        return ResponseEntity.badRequest().body(
            new PublicError(
                "INVALID_REQUEST",
                "Request is not in a supported format."
            )
        );
    }

    @ExceptionHandler(MethodArgumentNotValidException.class)
    ResponseEntity<PublicError> validationFailed() {
        return ResponseEntity.unprocessableEntity().body(
            new PublicError(
                "VALIDATION_FAILED",
                "One or more fields are invalid."
            )
        );
    }

    @ExceptionHandler(MethodArgumentTypeMismatchException.class)
    ResponseEntity<PublicError> invalidParameter() {
        return ResponseEntity.badRequest().body(
            new PublicError(
                "INVALID_PARAMETER",
                "A request parameter is invalid."
            )
        );
    }
}
```

This is a condensed example; `PublicError` should be a dedicated DTO with standard serialization and a correlation ID per policy. If returning field errors, map each error to an allowlisted field and public code; never pass raw `FieldError` or exception objects.

If a controller declares `BindingResult`, it can handle errors itself instead of letting them reach the exception handler. Apply both approaches consistently so status codes and bodies do not vary unpredictably across endpoints.

## 23. HTML forms and JSON APIs may have different unknown-field policies

Browser forms and API clients have different compatibility requirements. An internal HTML form may reject every non-allowlisted parameter; a public versioned API may choose to ignore unknown JSON fields to support older clients. Either way, the policy must be documented and tested.

| Topic | HTML form with `@ModelAttribute` | JSON with `@RequestBody` |
|---|---|---|
| Binder/deserializer | `WebDataBinder` | `HttpMessageConverter`/Jackson |
| Allowlist | `setAllowedFields` | DTO schema and deserializer config |
| Unknown field | Binder ignores/suppresses per configuration | Jackson rejects/ignores per `ObjectMapper`/annotation |
| Disallowed field | Inspect suppressed fields | Not declared on DTO; strict mode rejects or permissive mode ignores |
| Validation | `@Valid` and `BindingResult` | `@Valid`, `BindingResult`, or exception handler |
| Error output | Template auto-escaping | JSON serializer; client renders text safely |

Do not assume a single global configuration substitutes for per-endpoint policy. Test every binding path and media type actually supported.

## 24. Testing Spring MVC binding

Tests should call endpoints via `MockMvc` or equivalent integration tests to verify real framework, converter, and binder behavior.

### Allowlist and mass assignment

- Send valid fields and verify only those fields are updated.
- Send `role`, `enabled`, `tenantId`, `ownerId`, `approved`, or `passwordHash`; verify they are rejected/suppressed and do not alter domain state.
- Verify `BindingResult.getSuppressedFields()` is handled per policy.
- Send a field recently added to the entity that is absent from the DTO; verify mass assignment is impossible.
- Verify the authenticated principal is the source of owner/tenant, not the request.

### Unknown fields

- Send a misspelled property to `@ModelAttribute`; verify reject/ignore behavior matches the contract.
- Send a real property that is not allowlisted; verify it is suppressed and not updated.
- Send JSON with unknown properties; verify strict or permissive policy matches configuration.
- Verify `@JsonIgnoreProperties(ignoreUnknown = true)` applies only to intended DTOs.
- Verify legacy API versions and client compatibility.

### Nested binding and resource limits

- Send unauthorized nested properties.
- Send very large collection indices and element counts beyond limits.
- Send unexpected map keys or deep paths.
- Verify body size, parameter count, and field length are capped.
- Verify the binder does not instantiate objects/collections outside policy.

### Conversion and validation

- Test type mismatches, out-of-range numbers, malformed dates, empty/null values, and duplicate query parameters.
- Verify Bean Validation and domain validation separately.
- Verify conversion does not silently strip or normalize data outside policy.
- Verify `BindingResult` is placed correctly and errors map to the right public statuses/codes.

### Output and disclosure

- Error messages do not contain rejected values, tokens, passwords, or exception details.
- Field names and messages render as text in HTML.
- JSON responses use a serializer; the frontend does not pass messages into `innerHTML`.
- Logs do not record raw requests or unneutralized control characters.

Tests must assert both the HTTP response and database/domain side effects. A `400` response is insufficient if a sensitive field was already written before the error was returned.

## 25. Common design mistakes

- Binding requests directly into JPA entities or domain objects.
- Assuming that because a field is absent from an HTML form, a client cannot send it.
- Using only a `setDisallowedFields` denylist for an entity with many fields.
- Configuring `@InitBinder` and assuming it controls unknown JSON/Jackson properties.
- Failing to inspect suppressed fields and returning success anyway.
- Leaving unknown fields ignored when clients do not know the contract.
- Allowing unbounded nested property paths and collection auto-growth.
- Using broad `Map` types or `@JsonAnySetter` and persisting directly.
- Trusting hidden inputs, `readonly`, or `disabled` as authorization controls.
- Sharing one DTO between regular users and admins with sensitive fields.
- Serializing `BindingResult`, `FieldError`, or rejected values into responses.
- Using conversion/sanitization to silently alter all inputs.
- Skipping CSRF because a form already has a binding allowlist.
- Failing to test behavior against the exact Spring/Jackson version and real `ObjectMapper`.

## 26. Implementation checklist

- [ ] Each operation has its own request DTO containing only client-permitted fields.
- [ ] JPA entities, domain aggregates, or objects with server-managed fields are never bound directly.
- [ ] `@ModelAttribute` has an appropriate `WebDataBinder` policy and `@InitBinder` is scoped to the exact model attribute.
- [ ] Property binding uses explicit `setAllowedFields`; suppressed fields are detected and handled.
- [ ] Unknown field policy is explicitly defined: reject, ignore, or bounded extension schema.
- [ ] `@RequestBody` JSON has its own unknown-property policy in Jackson/`HttpMessageConverter`.
- [ ] `@InitBinder` is never assumed to protect JSON deserialization.
- [ ] Nested paths, collection auto-growth, parameter counts, and body sizes are bounded.
- [ ] Constructor/property binding behavior is verified for the Spring version and DTO design.
- [ ] `@Valid`/Bean Validation is separated from domain validation and authorization.
- [ ] Owner/tenant/role/status come from authenticated context or server policy, never from the request.
- [ ] `BindingResult` immediately follows its corresponding model attribute parameter.
- [ ] Rejected values, raw field paths, and exception details are not arbitrarily echoed/logged.
- [ ] JSON uses a standard serializer; HTML forms use auto-escaping.
- [ ] CSRF is protected separately for session-authenticated browser requests.
- [ ] File uploads have their own validation/storage pipeline.
- [ ] MockMvc/integration tests cover mass assignment, unknown fields, nested binding, JSON/Jackson, and side effects.
- [ ] Strict/permissive policies are versioned and checked for backward compatibility.

Spring MVC binding must be designed as a trust boundary. Use per-operation DTOs, allowlist fields for property binding, detect suppressed fields, and configure unknown JSON properties separately for Jackson. Limit nested paths/collections, validate data with Bean Validation, and check domain rules and authorization before writing. Map only permitted fields to commands; never serialize rejected values or exception details to clients. Test with real requests through the actual Spring MVC/Jackson versions to ensure out-of-contract fields cannot alter server state.
