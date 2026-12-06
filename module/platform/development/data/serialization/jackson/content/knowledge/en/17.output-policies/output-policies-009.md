# Hiding Sensitive Data Under an Explicit Policy

When Jackson converts a Java object into JSON, any property that the serializer can detect can potentially appear in the output unless restricted by configuration. This is especially important for sensitive data such as passwords, tokens, API keys, document numbers, payment details, personal data, or internal attributes meant only for server-side processing.

Hiding sensitive data should not be an ad-hoc step wherever `writeValueAsString()` is called. An application needs an explicit policy: which data is permitted in each output type, which data is accepted on input only, which data must be removed completely, and which data may only be shown in a partially masked form.

Jackson offers multiple mechanisms to enforce that policy: `@JsonIgnore`, `@JsonProperty(access = ...)`, `@JsonIgnoreProperties`, JSON Views, property filters, and custom serializers. For public APIs, the safest and easiest-to-control approach is usually creating output DTOs that contain only fields permitted for publication. Annotations and filters are complementary tools for well-scoped cases.

The examples in this guide use Jackson 2.x with package `com.fasterxml.jackson`. Apply policies at the right output boundaries and test both serialization and deserialization.

## 1. Defining the Policy Before Configuring Jackson

Before selecting annotations or filters, classify properties by intended use:

| Data Category | Examples | Typically Appropriate Policy |
|---|---|---|
| Strictly secret | Password, password hash, private key, refresh token | Do not include in responses; avoid logging; restrict access at all layers |
| Client-input only | New password, verification code, login credentials | Allow deserialization when needed; never serialize back out |
| Server-managed | Assigned ID, approval status, server-determined permissions | Can be serialized to output; ignore or reject client-supplied values on input |
| Restricted personal data | Email, phone number, address, date of birth | Return only per permissions and purpose; consider DTOs or masking |
| Internal data | Operational notes, debug flags, internal audit info | Exclude from public output; include only in authorized internal output |
| Public data | Display name, public product code, display status | Can be included in responses per API contract |

A good policy answers these questions:

1. Can the field be accepted from clients?
2. Can the field be sent back to clients?
3. Can the field appear in logs, export files, message queues, or caches?
4. Should the value be partially masked or removed completely?
5. Who is permitted to receive the full data and at which layer is that permission decided?

No single annotation replaces authorization. Jackson determines how data is represented; authorization must be enforced before the application selects data to return.

## 2. Why You Should Not Directly Serialize Entities Containing Secrets

Suppose an entity stores account information:

```java
public class UserAccount {
    private Long id;
    private String username;
    private String passwordHash;
    private String refreshToken;
    private String email;
    private boolean admin;

    // getters and setters
}
```

If you call:

```java
String json = mapper.writeValueAsString(userAccount);
```

Jackson can write every property it detects. `passwordHash`, `refreshToken`, or `admin` can be exposed even when the API only intended to return basic information.

The problem grows worse as the entity evolves over time. A developer adds `recoveryCode` or `internalNotes`; if the controller still serializes the entity directly, the new field can automatically appear in responses without an explicit publication decision.

For sensitive data, follow the allowlist principle: only explicitly chosen fields are placed into output. Dedicated DTOs turn that principle into readable and reviewable code structure.

## 3. Preferred Approach: Creating Output DTOs with Only Permitted Fields

Instead of returning an entity directly, create a response DTO:

```java
public record UserProfileResponse(
        Long id,
        String username,
        String displayName,
        String emailMasked) {
}
```

The application service or mapper converts the entity to the DTO after verifying access permissions:

```java
public UserProfileResponse toPublicResponse(UserAccount account) {
    return new UserProfileResponse(
            account.getId(),
            account.getUsername(),
            account.getDisplayName(),
            maskEmail(account.getEmail())
    );
}
```

Serialize the DTO:

```java
String json = mapper.writeValueAsString(toPublicResponse(account));
```

Because the DTO lacks `passwordHash`, `refreshToken`, or `admin`, those fields cannot accidentally appear through default serialization of the DTO.

### 3.1. Separating DTOs by Output Purpose

A system may need multiple output formats:

```java
public record PublicUserResponse(
        Long id,
        String displayName) {
}

public record AdminUserResponse(
        Long id,
        String username,
        String email,
        boolean admin,
        String accountStatus) {
}
```

The service creates `AdminUserResponse` only after verifying the caller has administrative permissions. Never choose a DTO based on an arbitrary query parameter without checking permissions.

Allowlist DTOs are especially useful for:

- Public REST responses.
- Messages sent to partner systems.
- Export files for users.
- Events published over a message broker.
- Logs or audit records with restricted fields.

If the same entity serves multiple recipient groups, separate DTOs make the data contract clear for each group.

## 4. Hiding a Property Completely with `@JsonIgnore`

`@JsonIgnore` marks a property as excluded from standard JSON binding. This annotation typically removes the property from both serialization and deserialization.

```java
import com.fasterxml.jackson.annotation.JsonIgnore;

public class UserAccount {
    private Long id;
    private String username;

    @JsonIgnore
    private String passwordHash;

    // getters and setters
}
```

When serializing, `passwordHash` does not appear. When deserializing, Jackson also ignores that property under standard annotation rules.

`@JsonIgnore` fits data that must never cross JSON in either direction, such as an internally stored password hash or secret key. However, if the same class needs to accept a new password from a request while strictly never returning that password in a response, `@JsonIgnore` may be too strong; use access direction or a dedicated DTO instead.

### 4.1. Placing Annotations on Fields, Getters, or Setters

Jackson aggregates properties from fields, getters, setters, and constructor parameters according to introspection rules. Annotations can be placed on one of these members, but keep metadata consistent.

Example:

```java
public class InternalProfile {
    private String apiSecret;

    @JsonIgnore
    public String getApiSecret() {
        return apiSecret;
    }

    public void setApiSecret(String apiSecret) {
        this.apiSecret = apiSecret;
    }
}
```

For properties with multiple accessors, check the final metadata Jackson discovers. Avoid placing conflicting annotations on fields and getters/setters because property merging can be confusing to code readers.

## 5. Controlling Read and Write Directions Separately with `@JsonProperty(access = ...)`

Not every property needs to be hidden in both directions. Jackson lets you declare a property's access direction using `JsonProperty.Access`.

| Access | Deserialize JSON to Java | Serialize Java to JSON |
|---|---|---|
| `AUTO` | Follows default rules | Follows default rules |
| `READ_ONLY` | Does not accept value from JSON | Can appear in JSON |
| `WRITE_ONLY` | Can accept value from JSON | Does not appear in JSON |
| `READ_WRITE` | Reads/writes per standard rules | Reads/writes per standard rules |

The names `READ_ONLY` and `WRITE_ONLY` are understood from the perspective of the Java property during data binding: `READ_ONLY` can be read by Jackson from the object to serialize; `WRITE_ONLY` can be written into the object during deserialization.

### 5.1. Password Accepted Only in Requests, Never Returned in Responses

```java
import com.fasterxml.jackson.annotation.JsonProperty;

public class RegistrationRequest {
    private String username;

    @JsonProperty(access = JsonProperty.Access.WRITE_ONLY)
    private String password;

    public String getUsername() {
        return username;
    }

    public void setUsername(String username) {
        this.username = username;
    }

    public String getPassword() {
        return password;
    }

    public void setPassword(String password) {
        this.password = password;
    }
}
```

When deserializing:

```json
{
  "username": "an",
  "password": "client-supplied-secret"
}
```

Jackson can assign the password into the object for the service to process. When serializing that object back, the `password` field is excluded from output.

This is useful for simple request models, though separate request and response DTOs are still usually clearer. In particular, do not keep plaintext passwords longer than necessary or log request objects just because the password is marked `WRITE_ONLY`.

### 5.2. Server-Assigned ID: Returned Outward, Ignored on Client Input

```java
public class CreatedUserResponse {
    @JsonProperty(access = JsonProperty.Access.READ_ONLY)
    private Long id;

    private String username;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getUsername() {
        return username;
    }

    public void setUsername(String username) {
        this.username = username;
    }
}
```

When serializing, `id` can be returned. When deserializing, an `id` value sent by the client is not used to set this property. This helps prevent certain mass assignment scenarios, though authorization and entity creation flows must still be protected in the service/database.

### 5.3. Do Not Use `WRITE_ONLY` as an Authorization Mechanism

`WRITE_ONLY` only decides whether a field appears in JSON output. It does not check who is allowed to send that value, does not validate passwords, and does not protect data in memory, databases, or logs. If a field may only be updated by an administrator, the service must still verify permissions before applying the value.

## 6. Ignoring a Group of Properties with `@JsonIgnoreProperties`

`@JsonIgnoreProperties` can ignore one or more property names at the class level:

```java
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;

@JsonIgnoreProperties({"passwordHash", "refreshToken", "internalNotes"})
public class UserAccount {
    private Long id;
    private String username;
    private String passwordHash;
    private String refreshToken;
    private String internalNotes;

    // getters and setters
}
```

The listed properties are ignored by default in both serialization and deserialization.

### 6.1. `allowGetters` and `allowSetters`

These two attributes adjust exceptions by access direction:

- `allowGetters = true`: listed properties are not ignored when serializing via getters, while still ignored during deserialization.
- `allowSetters = true`: listed properties are not ignored when deserializing via setters, while still ignored during serialization.

Example for a server-managed ID that should be serialized but ignore client input:

```java
@JsonIgnoreProperties(value = {"id"}, allowGetters = true)
public class UserRecord {
    private Long id;
    private String username;

    // getters and setters
}
```

In this case, the getter can still put `id` in output; the setter is not used to read `id` from JSON. For a single property, `@JsonProperty(access = READ_ONLY)` usually expresses intent more directly.

### 6.2. `ignoreUnknown` Is Not Data Hiding

Example:

```java
@JsonIgnoreProperties(ignoreUnknown = true)
public class PartnerRequest {
    private String name;
}
```

`ignoreUnknown = true` ignores unrecognized properties during deserialization. It is not a mechanism for hiding sensitive fields during serialization. Do not confuse this input compatibility feature with an output policy.

## 7. Using JSON Views for Multiple Visibility Tiers

JSON Views let you mark properties as belonging to one or more visibility tiers. When serializing, the application chooses the view matching the output purpose.

Declaring views:

```java
public class UserViews {
    public interface Public {}
    public interface Internal extends Public {}
}
```

Marking properties:

```java
import com.fasterxml.jackson.annotation.JsonView;

public class UserProfile {
    @JsonView(UserViews.Public.class)
    private Long id;

    @JsonView(UserViews.Public.class)
    private String displayName;

    @JsonView(UserViews.Internal.class)
    private String email;

    @JsonView(UserViews.Internal.class)
    private String internalNote;

    // getters and setters
}
```

Writing the public view:

```java
String publicJson = mapper.writerWithView(UserViews.Public.class)
        .writeValueAsString(profile);
```

Writing the internal view:

```java
String internalJson = mapper.writerWithView(UserViews.Internal.class)
        .writeValueAsString(profile);
```

Because `Internal` extends `Public`, the internal view can include properties belonging to the public view along with properties marked `Internal`.

### 7.1. Controlling Properties Without `@JsonView`

In Jackson 2.x, `MapperFeature.DEFAULT_VIEW_INCLUSION` is typically enabled by default: properties without `@JsonView` can still be included in the selected view. This can make views less strict than intended.

If only explicitly marked properties should appear in views, configure:

```java
import com.fasterxml.jackson.databind.MapperFeature;

ObjectMapper mapper = new ObjectMapper();
mapper.disable(MapperFeature.DEFAULT_VIEW_INCLUSION);
```

Verify output after changing this feature, as it can cause existing fields to disappear from responses. This setting must also be reviewed for other views using the same mapper.

### 7.2. Views Do Not Check Permissions Automatically

`writerWithView(Public.class)` is a technical choice in server code. Do not let clients pick view classes or view names and serialize sensitive data without permission checks. The service must verify the recipient and their permissions before selecting a view.

For public/admin responses, two separate DTOs are usually easier to review than a single DTO with complex views. JSON Views are helpful when multiple output groups genuinely share the same model and relatively stable visibility rules.

## 8. Using Property Filters When Selecting Fields per Write

Jackson provides a filter mechanism for choosing properties at serialization time. Mark the class with `@JsonFilter`:

```java
import com.fasterxml.jackson.annotation.JsonFilter;

@JsonFilter("userOutput")
public class UserProfile {
    private Long id;
    private String username;
    private String email;
    private String phone;
    private String internalNote;

    // getters and setters
}
```

Create a filter allowing only published fields:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.ser.FilterProvider;
import com.fasterxml.jackson.databind.ser.impl.SimpleBeanPropertyFilter;
import com.fasterxml.jackson.databind.ser.impl.SimpleFilterProvider;

FilterProvider filters = new SimpleFilterProvider()
        .addFilter(
                "userOutput",
                SimpleBeanPropertyFilter.filterOutAllExcept(
                        "id", "username", "email"
                )
        );

String json = mapper.writer(filters).writeValueAsString(profile);
```

`filterOutAllExcept()` uses an allowlist: only listed properties appear. This is generally safer than `serializeAllExcept()` when sensitive data may be added to the model in the future.

### 8.1. Filtering per Context

Different `ObjectWriter` instances can be created from the same mapper:

```java
FilterProvider publicFilter = new SimpleFilterProvider()
        .addFilter("userOutput",
                SimpleBeanPropertyFilter.filterOutAllExcept("id", "username"));

FilterProvider supportFilter = new SimpleFilterProvider()
        .addFilter("userOutput",
                SimpleBeanPropertyFilter.filterOutAllExcept(
                        "id", "username", "email", "phone"));

ObjectWriter publicWriter = mapper.writer(publicFilter);
ObjectWriter supportWriter = mapper.writer(supportFilter);
```

Select `supportWriter` only after checking support staff permissions. `ObjectWriter` is an immutable configuration object, suitable for creation and reuse per output type.

### 8.2. Do Not Assume Filters Apply to Every Kind of JSON

`SimpleBeanPropertyFilter` filters properties of beans annotated with `@JsonFilter`. It does not automatically apply the same policy to every `Map`, `JsonNode`, raw JSON, or pre-built JSON string.

If output contains `Map<String, Object>` or a `JsonNode` tree, filter keys/nodes using dedicated allowlist logic before serializing. Never assume a POJO filter protects every data path.

## 9. Masking: Partially Obscuring Values When Permitted by Business Rules

Sometimes the recipient needs to recognize data without knowing the full value, such as displaying a masked email or phone number. Masking produces a transformed representation, which is different from omitting a property.

Email example:

```text
an.nguyen@example.com  ->  a***@example.com
```

Generate the masked value in the output DTO:

```java
public record ContactResponse(
        String displayName,
        String maskedEmail) {
}
```

```java
public ContactResponse toResponse(UserAccount account) {
    return new ContactResponse(
            account.getDisplayName(),
            maskEmail(account.getEmail())
    );
}
```

This makes it explicit that the response contains only the masked string; the original entity retains the full value for authorized operations.

### 9.1. Custom Serializer for Masking

If multiple DTOs share the same display rule, you can write a custom serializer and attach it to the property:

```java
import com.fasterxml.jackson.core.JsonGenerator;
import com.fasterxml.jackson.databind.JsonSerializer;
import com.fasterxml.jackson.databind.SerializerProvider;
import com.fasterxml.jackson.databind.ser.std.StdScalarSerializer;

import java.io.IOException;

public class MaskedEmailSerializer extends StdScalarSerializer<String> {
    public MaskedEmailSerializer() {
        super(String.class);
    }

    @Override
    public void serialize(String value,
                          JsonGenerator generator,
                          SerializerProvider provider) throws IOException {
        if (value == null) {
            generator.writeNull();
            return;
        }

        int at = value.indexOf('@');
        if (at <= 0) {
            generator.writeString("***");
            return;
        }

        String localPart = value.substring(0, at);
        String domain = value.substring(at);
        String visible = localPart.substring(0, 1);
        generator.writeString(visible + "***" + domain);
    }
}
```

Attach the serializer:

```java
import com.fasterxml.jackson.databind.annotation.JsonSerialize;

public class ContactResponse {
    @JsonSerialize(using = MaskedEmailSerializer.class)
    private String email;

    // getter and setter
}
```

This is an illustrative rule; real masking must be defined according to data type and security requirements. Do not reuse the same serializer for emails, card numbers, and phone numbers if their masking rules differ.

### 9.2. Masking Does Not Replace Removing Secrets

Do not return passwords, password hashes, private keys, or bearer tokens as masked strings. For such secrets, output should remove them completely. Masking is only appropriate when recipients have a business reason to see part of the data and disclosing that part is authorized.

Masking in a serializer also affects only the configured serialization path. It does not modify values in the object, does not obscure data in logs produced via `toString()`, and does not stop another service from reading the original field.

## 10. Filtering Dynamic JSON Trees Before Returning

When data is already a `JsonNode` or comes from a dynamic JSON source, create a new object containing only allowed fields:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;

public ObjectNode publicProjection(ObjectNode source) {
    ObjectNode result = source.objectNode();

    copyIfPresent(source, result, "id");
    copyIfPresent(source, result, "displayName");
    copyIfPresent(source, result, "publicStatus");

    return result;
}

private void copyIfPresent(ObjectNode source,
                           ObjectNode target,
                           String fieldName) {
    JsonNode value = source.get(fieldName);
    if (value != null) {
        target.set(fieldName, value.deepCopy());
    }
}
```

The result contains only fields listed in the allowlist. Using `deepCopy()` gives the output projection an independent subtree if modified later.

For nested objects, apply allowlists recursively per node type. Never copy an entire child object if it contains secret fields. For instance, if `profile` contains `displayName`, `email`, and `internalNote`, build a projection of `profile` with only the allowed fields.

## 11. Using Mix-Ins When Source Classes Cannot Be Modified

When classes come from external libraries or generated code, Jackson Mix-ins can add annotations without modifying the original class.

Third-party class:

```java
public class ExternalAccount {
    public String username;
    public String accessToken;
}
```

Mix-in:

```java
import com.fasterxml.jackson.annotation.JsonIgnore;

abstract class ExternalAccountMixin {
    @JsonIgnore
    public String accessToken;
}
```

Registration:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.addMixIn(ExternalAccount.class, ExternalAccountMixin.class);
```

Mix-ins are appropriate when you need to control JSON mapping for types whose source code you do not own. Test the mapping after registering because annotations in mix-ins are merged with metadata on the original class according to Jackson rules.

## 12. `@JsonInclude` Is Not a Security Mechanism

`@JsonInclude` controls when a property is included in output based on value or state, such as omitting null:

```java
@JsonInclude(JsonInclude.Include.NON_NULL)
public class UserResponse {
    private String displayName;
    private String email;
}
```

If `email` is non-null, it is still serialized. Thus, `NON_NULL` does not mean "hide sensitive data". Similarly, `NON_EMPTY` only omits empty values according to inclusion rules; it does not classify secrets.

Do not set a password or token to null and rely on `NON_NULL` to hide it. The field still exists in the model, can be logged, serialized by another mapper, or appear if inclusion settings change. Remove fields with DTOs, access policies, or explicit ignore rules.

## 13. Do Not Rely on `transient`, Field Names, or Default Visibility

The following are not explicit output policies:

- Naming fields starting with `_` or `internal` and expecting Jackson to skip them automatically.
- Assuming private fields will not be serialized under every configuration.
- Using `transient` without checking `MapperFeature.PROPAGATE_TRANSIENT_MARKER` and actual visibility settings.
- Hiding a getter while leaving another field of the same property detectable.
- Assuming that because a property did not appear in a simple test, every mapper/framework skips it.

Jackson can be configured to inspect fields, getters, setters, or creators according to visibility rules. Frameworks can also supply mappers configured differently from mappers created in unit tests. For sensitive data, use explicit annotations or DTOs and test on the mapper actually used by the application.

## 14. Output Policies Do Not Protect Logs and Other Data Paths

A property excluded by `@JsonIgnore` from JSON responses can still be leaked through:

- `toString()` generated by Lombok or an IDE.
- Full request/response body logging in HTTP filters.
- Exception messages containing raw input.
- Audit events or message queues using a different DTO.
- Cache/debug snapshots or export files.
- SQL logs, tracing spans, or telemetry attributes.

Therefore, maintain dedicated policies for logs and observability:

1. Never log passwords, access tokens, refresh tokens, private keys, or secret headers.
2. Prefer logging identifiers, action types, statuses, and correlation IDs instead of full payloads.
3. If part of personal data must be logged, use approved masking.
4. Avoid putting raw request bodies into exceptions or metric labels.
5. Sanitize control characters when logging user-supplied data to prevent log injection.
6. Restrict access permissions and retention periods for logs containing sensitive data.

Jackson annotations control only one specific data-binding path. Do not treat them as protection across the entire data lifecycle.

## 15. Comprehensive Example: Request and Response with Different Policies

Suppose account registration needs to accept a password, while the response returns only public info.

Request DTO:

```java
public record RegisterUserRequest(
        String username,
        String password,
        String displayName) {
}
```

Response DTO:

```java
public record RegisterUserResponse(
        Long id,
        String username,
        String displayName) {
}
```

Service:

```java
public RegisterUserResponse register(RegisterUserRequest request) {
    validate(request);

    String passwordHash = passwordEncoder.encode(request.password());
    UserAccount saved = repository.save(
            new UserAccount(request.username(), passwordHash, request.displayName())
    );

    return new RegisterUserResponse(
            saved.getId(),
            saved.getUsername(),
            saved.getDisplayName()
    );
}
```

Jackson reads the request into `RegisterUserRequest`; the service processes the password and stores only the hash. The response is built using `RegisterUserResponse`, containing neither the password nor the hash. This is a type-level allowlist, easier to review than serializing an entity and trying to strip individual fields.

In practice, `validate()` should verify password policies, usernames, and registration rules. Never store plaintext passwords in entities or logs after processing.

## 16. Testing Data Hiding Policies

Every policy needs tests against actual JSON output. Example with `WRITE_ONLY`:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertEquals;

class RegistrationRequestJsonTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void acceptsPasswordOnInputButDoesNotWriteItBack() throws Exception {
        String input = """
                {"username":"an","password":"secret-value"}
                """;

        RegistrationRequest request = mapper.readValue(
                input,
                RegistrationRequest.class
        );

        assertEquals("secret-value", request.getPassword());

        String output = mapper.writeValueAsString(request);
        assertFalse(output.contains("password"));
        assertFalse(output.contains("secret-value"));
    }
}
```

For output DTOs, test both that allowed fields are present and forbidden fields do not appear:

```java
String json = mapper.writeValueAsString(publicResponse);
JsonNode node = mapper.readTree(json);

assertTrue(node.has("displayName"));
assertFalse(node.has("passwordHash"));
assertFalse(node.has("refreshToken"));
```

Test suites should cover:

- Serializing public output and verifying no secrets appear.
- Deserializing requests and verifying input-only fields are handled properly.
- Sending server-managed fields in input and confirming they do not overwrite server state.
- Checking nested objects, collections, and maps containing sensitive fields.
- Checking each JSON View or filter in use.
- Checking null/empty values to ensure `@JsonInclude` does not expose unexpected fields.
- Checking log/error paths do not contain secrets.

Do not test only a simple flat object. Sensitive data can sit deep inside nested objects or array elements.

## 17. Which Mechanism to Choose?

| Need | Mechanism to Consider | Notes |
|---|---|---|
| Never read/write property via JSON | `@JsonIgnore` | Good for internal secrets |
| Accept only on input, never return in output | `@JsonProperty(access = WRITE_ONLY)` | e.g., request passwords; still avoid logging |
| Return only in output, never accept on input | `@JsonProperty(access = READ_ONLY)` | e.g., server-managed IDs/statuses |
| Ignore a group of properties by name | `@JsonIgnoreProperties` | Can be tuned with `allowGetters`/`allowSetters` |
| Multiple visibility tiers on one model | `@JsonView` | Control default view inclusion and view selection permissions |
| Select fields per serialization call | `@JsonFilter` + allowlist filter | Good for dynamic output; filters do not automatically apply to all Maps/JsonNodes |
| Partially obscure data | DTO masking or custom serializer | Do not use for secrets that must be removed completely |
| Do not own source class | Mix-in | Verify merged metadata |
| Public/admin data with different contracts | Separate DTOs | Usually clearest and safest |

## 18. Data Protection Principles When Using Jackson

- Design output using allowlists: publish only fields the recipient needs and is permitted to receive.
- Separate request DTOs, response DTOs, and domain entities when purposes or access permissions differ.
- Use `WRITE_ONLY` for input-only data; `READ_ONLY` for server-returned data; `@JsonIgnore` for properties that never cross JSON.
- Only use masking when recipients have a business reason to see part of a value.
- Select `@JsonView` or filters per context, and determine the view/filter server-side after checking permissions.
- Do not confuse `@JsonInclude(NON_NULL)` or `ignoreUnknown` with data protection.
- Inspect nested objects, maps, trees, logs, and exports; annotations on one POJO do not automatically protect other data paths.
- Do not serialize entities directly to public APIs if the entity contains internal or secret fields.
- Test output to confirm allowed fields appear and forbidden fields do not.

## 19. Conclusion

Hiding sensitive data in Jackson requires an explicit output policy. `@JsonIgnore` removes properties from JSON; `@JsonProperty(access = WRITE_ONLY/READ_ONLY)` controls input and output directions separately; `@JsonIgnoreProperties` ignores groups of fields; JSON Views and property filters serve multiple visibility levels; custom serializers can mask data when permitted by business rules. For public APIs or across trust boundaries, allowlist output DTOs are usually the easiest option to control.

Never treat serialization annotations as authorization mechanisms or protection for the entire data lifecycle. Services must still enforce permissions, logs must have their own policies, and tests must verify that sensitive fields do not appear in any unintended output.
