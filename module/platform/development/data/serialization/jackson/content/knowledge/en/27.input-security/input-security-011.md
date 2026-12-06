# Preventing Secret Leaks Through Auto-Detected Properties and Error Logs

Jackson can emit data into JSON via properties discovered automatically from getters, is-getters, fields, or annotations. Beyond application-declared properties, JSON can also carry metadata added by Jackson to identify subtypes or object identities. If these properties expose internal class names, database IDs, tokens, or sensitive structural details, responses can disclose information the API never intended to publish.

Deserialization errors can also leak data. Exceptions, stack traces, parser locations, request logging, or APM tools can include field names, input values, or fragments of payloads. Returning raw error messages or logging entire request bodies spreads sensitive data into systems with different access controls and retention periods.

Both paths must be governed: **serialize only properties explicitly permitted for publication** and **log only curated error details**. Jackson annotations help tune behavior, while response DTOs with field allowlists and a centralized logging policy provide the clearest line of defense.

## 1. Properties Auto-Detected by Jackson

Jackson Databind typically constructs properties from JavaBean conventions:

- Public getters such as getEmail().
- Boolean getters such as isEnabled().
- Fields matching configured visibility.
- Setters/constructor parameters on deserialization.
- Properties explicitly declared via annotations like JsonProperty.

Example:

~~~java
public class Account {
    private String username;
    private String passwordHash;
    private String resetToken;

    public String getUsername() {
        return username;
    }

    public String getPasswordHash() {
        return passwordHash;
    }

    public String getResetToken() {
        return resetToken;
    }
}
~~~

Even though passwordHash and resetToken are private fields, their public getters cause Jackson to recognize them as serializable properties.

If code returns the entity directly:

~~~java
return mapper.writeValueAsString(account);
~~~

The resulting JSON can expose internal values:

~~~json
{
  "username": "an",
  "passwordHash": "$argon2id$...",
  "resetToken": "secret-token-value"
}
~~~

This is a common response design flaw: a developer adds getters for internal code, and those getters accidentally widen the JSON contract.

Never rely on private field modifiers to protect data from serialization. Define explicitly which properties may appear in every response.

## 2. Use Response DTOs with Field Allowlists

The easiest approach to govern is creating a dedicated response type containing only data permitted for publication.

~~~java
public record AccountResponse(
    String username,
    String displayName
) {
    public static AccountResponse from(Account account) {
        return new AccountResponse(
            account.getUsername(),
            account.getDisplayName()
        );
    }
}
~~~

Serialization:

~~~java
AccountResponse response = AccountResponse.from(account);
String json = mapper.writeValueAsString(response);
~~~

JSON contains only:

~~~json
{
  "username": "an",
  "displayName": "An Nguyen"
}
~~~

passwordHash, resetToken, internal database columns, and newly added entity fields never appear automatically in the response DTO.

Allowlisted DTOs are especially valuable when:

- Entities hold credentials, tokens, payment details, or internal notes.
- Different endpoints have permission to expose different field sets.
- Entities evolve frequently while the API contract must remain stable.
- Clear auditing is needed of what data leaves the system.

Do not use persistence entities as response models merely because Jackson can serialize them conveniently.

## 3. Hide Properties with @JsonIgnore

If a property must never be serialized and never deserialized via JSON, use JsonIgnore:

~~~java
import com.fasterxml.jackson.annotation.JsonIgnore;

public class Account {
    private String username;

    @JsonIgnore
    private String passwordHash;

    // Getter/setter
}
~~~

Jackson excludes the annotated property during standard data binding. The annotation can be placed on the field, getter, or property depending on how Jackson merges matching accessors.

Verify the resulting metadata if the same property carries annotations in multiple places. An annotation on a getter can affect the property merged from a field and setter.

JsonIgnore fits internal data that should never cross JSON boundaries. If the server must accept a value in a request yet never return it in responses, use an explicit access direction as shown next.

## 4. Use WRITE_ONLY for Secrets Accepted Only in Requests

Certain data must be accepted during creation or updates, yet never emitted when serializing responses—for example, a new password or client-supplied secret.

~~~java
import com.fasterxml.jackson.annotation.JsonProperty;

public class ChangePasswordRequest {
    private String username;

    @JsonProperty(access = JsonProperty.Access.WRITE_ONLY)
    private String newPassword;

    public String getUsername() {
        return username;
    }

    public String getNewPassword() {
        return newPassword;
    }

    public void setUsername(String username) {
        this.username = username;
    }

    public void setNewPassword(String newPassword) {
        this.newPassword = newPassword;
    }
}
~~~

WRITE_ONLY means the property participates in deserialization (reading JSON into Java) and is omitted during serialization.

Conversely, READ_ONLY is for server-returned values that clients must not supply via input JSON:

~~~java
@JsonProperty(access = JsonProperty.Access.READ_ONLY)
private String accountStatus;
~~~

Do not confuse WRITE_ONLY with JsonIgnore: JsonIgnore typically excludes the property in both directions, while access modes specify explicitly which direction is permitted.

Even when using WRITE_ONLY, still avoid logging ChangePasswordRequest, calling toString() on the object, or capturing the request in tracing. Annotations control JSON serialization; they do not mask data in logs, debuggers, heap dumps, or business exceptions.

## 5. Restrict Auto-Detection with @JsonAutoDetect

For particularly sensitive models, disable getter/field auto-detection and expose only explicitly annotated properties.

~~~java
import com.fasterxml.jackson.annotation.JsonAutoDetect;
import com.fasterxml.jackson.annotation.JsonProperty;

@JsonAutoDetect(
    fieldVisibility = JsonAutoDetect.Visibility.NONE,
    getterVisibility = JsonAutoDetect.Visibility.NONE,
    isGetterVisibility = JsonAutoDetect.Visibility.NONE
)
public class AccountResponse {
    private final String username;
    private final String displayName;
    private final String internalNote;

    public AccountResponse(
            String username,
            String displayName,
            String internalNote) {
        this.username = username;
        this.displayName = displayName;
        this.internalNote = internalNote;
    }

    @JsonProperty("username")
    public String username() {
        return username;
    }

    @JsonProperty("displayName")
    public String displayName() {
        return displayName;
    }
}
~~~

With this configuration, only the two annotated accessors become JSON properties. internalNote is not emitted.

This example illustrates locking down auto-detection on a single class. If the same class is used for deserialization, declare suitable creator and property metadata; do not disable creator visibility and expect Jackson to pick an unannotated constructor automatically.

Visibility can also be configured mapper-wide, though the impact is broader:

~~~java
mapper.setVisibility(
    PropertyAccessor.ALL,
    JsonAutoDetect.Visibility.NONE
);
~~~

Afterward, the application must annotate every property to serialize/deserialize explicitly. Apply this global policy only when the mapper is dedicated to that contract style; if the mapper is shared with libraries or other DTOs, global visibility changes can unexpectedly break data binding.

## 6. Avoid Leaking Details Through Type Metadata

Polymorphic serialization can insert a property containing a type identifier. Example:

~~~java
@JsonTypeInfo(
    use = JsonTypeInfo.Id.CLASS,
    include = JsonTypeInfo.As.PROPERTY,
    property = "@class"
)
private Object payload;
~~~

JSON may contain:

~~~json
{
  "@class": "com.company.internal.payment.InternalCardPayment",
  "cardToken": "..."
}
~~~

Fully qualified class names can disclose package structures, internal architecture, module names, or underlying technologies. If type metadata reaches public APIs, clients can also become coupled to implementation details the server wants to refactor.

For polymorphic contracts, prefer explicitly registered logical type names:

~~~java
@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "kind"
)
@JsonSubTypes({
    @JsonSubTypes.Type(value = CardPayment.class, name = "card"),
    @JsonSubTypes.Type(value = BankTransfer.class, name = "bank-transfer")
})
public interface PaymentMethod {
}
~~~

JSON:

~~~json
{
  "kind": "card",
  "cardToken": "..."
}
~~~

kind is a discriminator belonging to the API contract. It exposes no Java class names. The subtype list must still act as an allowlist, and input type IDs must still be validated.

Do not use Id.CLASS or Id.MINIMAL_CLASS merely for automatic class identification convenience. Besides widening the polymorphic deserialization surface, they leak class names in output.

### 6.1. visible Type IDs Are Not a Data-Hiding Mechanism

The visible = true attribute on JsonTypeInfo controls whether the type ID is also passed to the deserializer as a normal property. It is neither a flag to hide metadata nor a redaction feature.

If a discriminator is public information, use a stable logical name such as kind. If a discriminator carries class names, packages, or internal details, fix the type ID design rather than trying to hide it with visible = false.

### 6.2. Type IDs and Unknown Subtypes

If an unregistered type ID arrives, reject it per mapping policy. Do not log the entire payload or untrusted type ID in error logs. When diagnostics are needed, log a fixed error code, base type name, and request correlation ID; log the discriminator value only after confirming it cannot contain sensitive data.

## 7. Control Object Identity Metadata

Jackson can also emit object identity properties when using JsonIdentityInfo.

~~~java
@JsonIdentityInfo(
    generator = ObjectIdGenerators.PropertyGenerator.class,
    property = "id"
)
public class Department {
    private Long id;
    private String name;
    // ...
}
~~~

This metadata lets Jackson represent object references and cycles across object graphs. However, if id is an internal database key, serialization can disclose identifiers the API did not mean to expose.

Distinguish:

- Object identity used for referencing objects inside JSON.
- Public resource identifiers belonging to the API contract.
- Database primary keys used for internal persistence.

If public JSON requires identity references, consider using a dedicated opaque public ID instead of a database key, or map entities to DTOs exposing only approved identifiers.

Do not attach identity annotations directly onto entities merely to break cycles while overlooking the security implications of emitting that ID property.

## 8. @JsonView and @JsonFilter Do Not Replace DTO Allowlists

JsonView selects property subsets by view:

~~~java
public class Views {
    public static class Public {}
    public static class Admin extends Public {}
}

public class User {
    @JsonView(Views.Public.class)
    public String username;

    @JsonView(Views.Admin.class)
    public String internalNote;
}
~~~

Serializing with a view:

~~~java
String json = mapper
    .writerWithView(Views.Public.class)
    .writeValueAsString(user);
~~~

JsonFilter can also filter properties by name at runtime via FilterProvider.

These mechanisms help when multiple responses expose different field sets, yet misconfiguration can accidentally emit sensitive fields. In particular, how unannotated properties behave depends on MapperFeature.DEFAULT_VIEW_INCLUSION.

When using views/filters to segregate data access, configure inclusion explicitly and test every endpoint. Never treat a view name as an authorization check; callers must never choose an admin view unless the server has authorized them.

Dedicated DTOs for public versus admin responses are usually much easier to audit than a single large entity annotated with multiple views.

## 9. Avoid Secret Leaks Through toString() and Object Logging

Jackson annotations govern only object-to-JSON conversion. They do not govern how Java builds strings in toString().

Dangerous example:

~~~java
log.debug("Incoming password request: {}", request);
log.info("Account object: {}", account);
~~~

If Lombok @Data, records, or IDE-generated toString() methods include sensitive fields, logs can expose passwords, tokens, or hashes even when Jackson uses WRITE_ONLY.

Never log directly:

- Request DTOs containing passwords, tokens, or API keys.
- Entities containing password hashes, reset tokens, or secrets.
- Maps holding headers, cookies, or raw claims.
- JsonNode instances representing entire requests.
- JsonParser/JsonLocation objects if your application formatter prints source references.
- Unaudited exception objects.

Instead, build an allowlisted log event:

~~~java
log.info(
    "Password change requested requestId={} accountId={}",
    requestId,
    publicAccountId
);
~~~

Record only values genuinely needed for operations. To log status, use normalized event codes and outcomes.

## 10. Why Can Jackson Exceptions Leak Data?

Jackson exceptions carry rich diagnostic details:

- JsonParseException can report syntax errors and parser positions.
- JsonMappingException can include the path to the failing property/index.
- InvalidFormatException can include the unconvertible value and target type.
- UnrecognizedPropertyException can include the unrecognized property name.

This information helps developers debug, yet is rarely safe to return to clients or log into widely accessible log stores.

Example input:

~~~json
{
  "password": "SuperSecret123",
  "age": "not-a-number"
}
~~~

A mapping error can mention the age property, target type, and offending value. If the application logs the raw exception message or full request body, logs can capture password even though the error happened on a different field.

Treat exceptions raised on untrusted input as potentially containing sensitive data. Select safe fields to record rather than logging everything by default.

## 11. Selective Error Logging

For request parse/mapping errors, minimal safe logs typically include:

- Server-generated correlation ID or request ID.
- Stable internal error code.
- Exception type (simple class name).
- Line/column if available and useful.
- Curated path if it contains no sensitive field names.
- Normalized endpoint or message type.

Example:

~~~java
try {
    return mapper.readValue(body, CreateAccountRequest.class);
} catch (JsonProcessingException ex) {
    JsonLocation location = ex.getLocation();

    Integer line = location == null ? null : location.getLineNr();
    Integer column = location == null ? null : location.getColumnNr();

    log.warn(
        "Rejected JSON request requestId={} errorCode={} exceptionType={} line={} column={}",
        requestId,
        "INVALID_JSON",
        ex.getClass().getSimpleName(),
        line,
        column
    );

    throw new InvalidRequestException("Request body is invalid");
}
~~~

This example does not pass ex as the final argument to the logger, avoiding automatically printing stack traces or messages that might hold input data. The exception is translated into a generic API error; technical details can go to a sanitized internal channel if genuinely needed.

### 11.1. Path References Also Require Review

JsonMappingException.getPathReference() helps pinpoint where a failure occurred. However, property names can contain client-controlled text or reveal internal structure.

Log paths only after filtering:

~~~java
if (ex instanceof JsonMappingException mappingException) {
    String safePath = sanitizePath(mappingException.getPath());
    log.warn("Invalid JSON mapping requestId={} path={}", requestId, safePath);
}
~~~

sanitizePath is application logic: retain only allowlisted property names or replace sensitive names with labels such as [REDACTED_FIELD]. Never assume a path is automatically safe just because it omits values.

### 11.2. Never Log Raw Parser Sources

JsonLocation provides line/column numbers and may carry a source reference. Depending on the parser/factory, the source reference can be the input object or source description.

When logging location, extract only chosen fields such as line and column. Avoid calling toString() on the full location or logging getSourceRef() unless you are certain it cannot hold the payload.

In Jackson Core versions supporting StreamReadFeature.INCLUDE_SOURCE_IN_LOCATION, you can disable embedding source references in locations:

~~~java
JsonFactory factory = JsonFactory.builder()
    .disable(StreamReadFeature.INCLUDE_SOURCE_IN_LOCATION)
    .build();
~~~

Verify feature names and APIs against your exact Jackson Core version. Even with this feature disabled, the application must still prevent filters, interceptors, or observability agents from logging raw bodies.

## 12. Return Safe Errors to Clients

Clients only need to know that a request was rejected and how to fix it. They do not need internal Java class names, stack traces, packages, file paths, SQL, or raw input echoes.

Example error response:

~~~json
{
  "code": "INVALID_JSON",
  "message": "Request body is invalid.",
  "requestId": "req-8f31"
}
~~~

Never return:

~~~json
{
  "error": "Cannot deserialize value of type com.company.internal.AccountEntity from String \"SuperSecret123\" at line 1, column 28",
  "stackTrace": "..."
}
~~~

Public error responses should:

- Use stable error codes.
- Use generic descriptions without echoing raw values.
- Omit stack traces, internal class names, or file paths.
- Include a request ID so support can inspect internal logs.
- Avoid distinguishing authentication states in overly fine detail that aids probing accounts or secrets.

Technical details belong in sanitized internal logs, never in response bodies.

## 13. Do Not Log Full Request Bodies in Middleware

Leaks often happen before Jackson even runs. HTTP filters, reverse proxies, API gateways, tracing agents, or APMs can capture request/response bodies automatically.

Audit these locations:

- Access logs and request logging filters.
- HTTP client/server interceptors.
- Framework debug logging.
- APM agents and distributed tracing.
- Message broker dead-letter queues and retry logs.
- Audit events and exception reporters.

For request observability, prefer metadata like content length, media type, request ID, and endpoint. If logging a body is unavoidable for investigation, produce a schema-redacted copy, bound its size, and restrict access and retention.

Do not rely on simple regexes to redact arbitrary JSON. Nested objects, escaped strings, duplicate keys, and mixed-case field names can let secrets slip past regexes. When structural filtering is required, parse into a tree and construct the log event solely from an allowlist of known fields. If the payload fails to parse, never fall back to logging the raw body.

## 14. Redaction by Allowlist and Schema

A strong strategy is logging only permitted fields, rather than logging everything and trying to scrub secrets afterward.

Example:

~~~java
public record SafeRequestLog(
    String requestId,
    String username,
    String operation
) {
    static SafeRequestLog from(
            String requestId,
            ChangePasswordRequest request) {
        return new SafeRequestLog(
            requestId,
            request.getUsername(),
            "CHANGE_PASSWORD"
        );
    }
}
~~~

Log:

~~~java
log.info("Request received: {}", safeRequestLog);
~~~

Exclude newPassword from the log DTO. This reduces risk if secret fields are later added to the request model.

If you must redact a JSON tree, define exact sensitive paths such as /password, /accessToken, /refreshToken, /credentials/*. Whenever the schema changes, update redaction tests accordingly. Replacing values with "***" is insufficient if remaining fields still carry PII or secrets.

## 15. Bound Data Size and Depth When Reading Input

Security is not only masking output. Oversized or overly deep payloads can spike memory, CPU, and log volume.

On Jackson Core versions supporting StreamReadConstraints, configure suitable bounds:

~~~java
JsonFactory factory = JsonFactory.builder()
    .streamReadConstraints(
        StreamReadConstraints.builder()
            .maxNestingDepth(100)
            .maxStringLength(1_000_000)
            .maxNumberLength(1_000)
            .build()
    )
    .build();
~~~

Numbers are illustrative only; pick bounds based on realistic requests. Add body limits at HTTP servers/gateways, timeouts, field/record caps, and log quotas.

When constraints are violated, exceptions can mention location or limit details. Still enforce sanitized logging; never dump the raw body merely because failure occurred before DTO construction.

## 16. Testing That Sensitive Properties Do Not Leak

Serialization tests should prove sensitive fields never appear in JSON output.

~~~java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

class AccountSerializationTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void responseDoesNotExposeSecrets() throws Exception {
        Account account = new Account(
            "an",
            "hash-value",
            "reset-token-value"
        );

        AccountResponse response = AccountResponse.from(account);
        JsonNode json = mapper.readTree(
            mapper.writeValueAsString(response)
        );

        assertTrue(json.has("username"));
        assertFalse(json.has("passwordHash"));
        assertFalse(json.has("resetToken"));
        assertFalse(json.toString().contains("hash-value"));
        assertFalse(json.toString().contains("reset-token-value"));
    }
}
~~~

For polymorphic type metadata, verify output contains no internal class/package names:

~~~java
String json = mapper.writeValueAsString(paymentRequest);

assertFalse(json.contains("com.company.internal"));
assertTrue(json.contains("\"kind\":\"card\""));
~~~

For error logs, use a test logger/appender to confirm logged messages contain no passwords, tokens, raw payloads, or source references. Checking only response bodies is insufficient because middleware may still dump request bodies into logs.

## 17. Checklist for Protecting Secrets in a Jackson Pipeline

Before releasing an endpoint that accepts or returns JSON, confirm:

1. Do responses use allowlisted DTOs or serialize entities directly?
2. Could new getters/fields appear in JSON automatically?
3. Are passwords, tokens, hashes, cookies, and internal notes excluded from output?
4. Are WRITE_ONLY, READ_ONLY, and JsonIgnore applied in the right directions?
5. Does type metadata disclose internal class/package names?
6. Does object identity emit internal database IDs?
7. Are views/filters configured with safe defaults and tested per role?
8. Are request DTOs, entities, Maps, or JsonNodes logged directly anywhere?
9. Could exception messages, stack traces, paths, or source references leak input?
10. Are HTTP filters, gateways, APMs, or brokers logging raw bodies/headers?
11. Do error responses echo raw values or internal class names?
12. Is log redaction tested against nested JSON, escaped values, and malformed payloads?
13. Are body size, nesting depth, and token lengths bounded?
14. Do logs carry request IDs alongside appropriate retention and access controls?

## 18. Key Takeaways

- Jackson automatically detects public getters/is-getters and annotated properties; private fields with public getters can still be serialized.
- Allowlisted response DTOs are the clearest way to avoid accidentally exposing entity secrets.
- JsonIgnore removes properties from standard data binding; JsonProperty(WRITE_ONLY) allows reading input while suppressing serialization.
- JsonAutoDetect can restrict auto-detection; mapper-wide visibility settings must be applied deliberately.
- Avoid Id.CLASS/Id.MINIMAL_CLASS in public JSON; use registered logical type IDs such as kind.
- JsonIdentityInfo emits object IDs; do not let internal database keys become public identities unintentionally.
- JsonView and JsonFilter need explicit configuration, authorization, and tests; they do not automatically replace DTO allowlists.
- Jackson annotations do not hide data from toString(), loggers, APMs, debuggers, or heap dumps.
- Never log raw request bodies, secret-bearing DTOs, unfiltered exception messages, or JsonLocation source references.
- Log request IDs, error codes, exception types, and curated locations; return generic messages with correlation IDs to clients.
- Schema/allowlist-based redaction is more reliable than generic regexes on arbitrary JSON.
- Test both JSON responses and log outputs to verify secrets never leak along any path.
