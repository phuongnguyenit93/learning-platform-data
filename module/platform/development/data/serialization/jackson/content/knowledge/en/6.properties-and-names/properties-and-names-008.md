# Distinguishing Read-Only and Write-Only Properties

## 1. Jackson's two conversion directions

Jackson converts data in two directions. To properly understand read-only and write-only properties, you must first determine whose perspective "read" and "write" refer to:

- **Serialization:** Jackson reads the state of a Java object and writes it out to JSON. For example: `ObjectMapper.writeValueAsString(account)`.
- **Deserialization:** Jackson reads JSON and writes the values into a Java object. For example: `ObjectMapper.readValue(json, Account.class)`.

In this documentation, a "read-only property" means Jackson only reads the property from the object to generate JSON; Jackson does not accept input JSON values to assign to that property. A "write-only property" means Jackson is allowed to write values from JSON into the object, but does not read that property to include in the output JSON.

This is a per-direction access rule in Jackson. It is not a file read/write permission concept, a user access permission, or a comprehensive application security mechanism.

## 2. `@JsonProperty.Access` expresses directional access

Jackson provides the `JsonProperty.Access` enum to describe which direction a property is allowed to participate in:

| Value | POJO → JSON (serialization) | JSON → POJO (deserialization) |
|---|---|---|
| `AUTO` | Follows standard property detection rules and configuration | Follows standard property detection rules and configuration |
| `READ_ONLY` | Included in output JSON | Does not accept values from JSON |
| `WRITE_ONLY` | Not included in output JSON | Accepts values from JSON |
| `READ_WRITE` | Included in output JSON | Accepts values from JSON |

By default, if `access` is not specified, Jackson applies standard property detection and mapping. `AUTO` represents that default behavior. `READ_WRITE` explicitly states that both directions are allowed.

The names `READ_ONLY` and `WRITE_ONLY` can be misleading if you read "read" or "write" without tying them to Jackson's operations. Remember these two sentences:

- `READ_ONLY`: Jackson **reads from the POJO to write JSON**; it does not write input JSON values into the property.
- `WRITE_ONLY`: Jackson **writes input JSON values into the POJO**; it does not read the property to emit it to JSON.

Common declarations:

```java
@JsonProperty(access = JsonProperty.Access.READ_ONLY)
private Long id;

@JsonProperty(access = JsonProperty.Access.WRITE_ONLY)
private String password;
```

`@JsonProperty` can also specify the external JSON name via `value`, for example `@JsonProperty(value = "account_id", access = JsonProperty.Access.READ_ONLY)`. The property name in JSON is then `account_id`, while the Java field name can be `id`.

## 3. Common use cases

### Read-only properties: system-generated or system-managed data

Some values should appear in responses for clients to observe, but should not be set directly by clients in requests that create or update resources. For example:

- IDs allocated by the database or system.
- Record creation timestamps (`createdAt`).
- Statuses decided by server-side workflows (`approvalStatus`).
- Processing counts or audit information managed by the server.

For these fields, `READ_ONLY` prevents Jackson from accepting values from input JSON while still allowing the field to appear in output JSON.

### Write-only properties: input data that must not be echoed back

Some values need to be received from clients for processing, yet should never appear in JSON responses. For example:

- Passwords or new passwords.
- One-time verification codes.
- Secret tokens sent in a request body.
- A verification field used only during input processing.

For these fields, `WRITE_ONLY` allows Jackson to populate the value into the object when reading a request, while excluding the field from JSON generated from the object.

## 4. Complete example: read-only `id` and write-only `password`

Consider an `Account` class used as an example for account data. `id` is managed by the server, so it appears only in output JSON. `password` is sent in requests for processing, but must not be included in output JSON.

```java
import com.fasterxml.jackson.annotation.JsonProperty;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

public class AccessDirectionDemo {

    public static void main(String[] args) throws Exception {
        ObjectMapper mapper = new ObjectMapper();

        // Object already has a system-assigned ID and holds secret data in memory.
        Account responseAccount = new Account();
        responseAccount.setId(42L);
        responseAccount.setDisplayName("Mai");
        responseAccount.setPassword("internal-secret");

        // POJO -> JSON: id is emitted, password is excluded from JSON.
        String responseJson = mapper.writeValueAsString(responseAccount);
        JsonNode responseTree = mapper.readTree(responseJson);

        if (!responseTree.has("id")) {
            throw new IllegalStateException("READ_ONLY id should be serialized");
        }
        if (responseTree.has("password")) {
            throw new IllegalStateException("WRITE_ONLY password must not be serialized");
        }

        System.out.println("Response JSON: " + responseJson);

        // JSON -> POJO: client-supplied id is not applied;
        // password is accepted into the object for subsequent processing layers.
        String requestJson = """
                {
                  "id": 999,
                  "displayName": "Mai Nguyen",
                  "password": "client-supplied-password"
                }
                """;

        Account requestAccount = mapper.readValue(requestJson, Account.class);

        if (requestAccount.getId() != null) {
            throw new IllegalStateException("READ_ONLY id must not be populated from JSON");
        }
        if (!"client-supplied-password".equals(requestAccount.getPassword())) {
            throw new IllegalStateException("WRITE_ONLY password should be deserialized");
        }
        if (!"Mai Nguyen".equals(requestAccount.getDisplayName())) {
            throw new IllegalStateException("Normal property was not deserialized");
        }

        System.out.println("Request mapping: PASS");
    }

    public static class Account {
        @JsonProperty(access = JsonProperty.Access.READ_ONLY)
        private Long id;

        @JsonProperty(access = JsonProperty.Access.WRITE_ONLY)
        private String password;

        private String displayName;

        public Account() {
        }

        public Long getId() {
            return id;
        }

        public void setId(Long id) {
            this.id = id;
        }

        public String getPassword() {
            return password;
        }

        public void setPassword(String password) {
            this.password = password;
        }

        public String getDisplayName() {
            return displayName;
        }

        public void setDisplayName(String displayName) {
            this.displayName = displayName;
        }
    }
}
```

The response output looks like:

```json
{"id":42,"displayName":"Mai"}
```

Property order can depend on mapper configuration and property detection; what matters is that the JSON includes `id` and excludes `password`.

In the opposite direction, the request JSON contains both `id` and `password`. `id` is not assigned from the request because the property is marked `READ_ONLY`; `password` is assigned because the property is marked `WRITE_ONLY`. `displayName` does not specify access, so it operates under standard rules in both directions.

## 5. Tracking each direction with a behavior table

For the `Account` class in the example, the outcomes can be predicted as follows:

| Property | Access | When writing POJO to JSON | When reading JSON to POJO |
|---|---|---|---|
| `id` | `READ_ONLY` | Can emit the object's current value | Value sent from JSON is not applied |
| `password` | `WRITE_ONLY` | Does not emit the property | Accepts the value from JSON |
| `displayName` | `AUTO` | Emits under standard rules | Accepts the value under standard rules |

Treat `READ_ONLY` and `WRITE_ONLY` as policies for a property already recognized by Jackson. They do not create a property on their own if the property is not detected by Jackson due to visibility, naming strategies, or other settings. In the example, public getters/setters and annotated fields help Jackson recognize the properties clearly.

## 6. Place annotations on field, getter, or setter?

Jackson builds a logical property from the members it discovers, such as fields, getters, setters, or constructor parameters. These members can be merged into the same property by logical name.

In the example, the annotation is placed on the field:

```java
@JsonProperty(access = JsonProperty.Access.WRITE_ONLY)
private String password;
```

This is often easy to read because the access policy sits next to the property's data. The annotation can also be placed on the corresponding accessor:

```java
@JsonProperty(access = JsonProperty.Access.WRITE_ONLY)
public void setPassword(String password) {
    this.password = password;
}
```

When choosing where to place annotations, keep in mind:

- The field and accessors must be seen by Jackson as the same property. If field, getter, and setter names do not match, naming strategies or renaming annotations can split them into separate properties.
- Avoid declaring conflicting annotations across field, getter, and setter. Place the access policy in one clear location and keep property names consistent.
- With Lombok, verify generated accessors and where annotations are actually applied. Do not assume an annotation on one member will automatically take effect if visibility settings or code generation rules change.
- For third-party library classes that cannot be edited directly, Jackson Mix-ins can supply additional annotations without modifying the original class source.

## 7. Distinguishing from `@JsonIgnore` and other mechanisms

`@JsonIgnore` is commonly used to ignore a property during mapping. If a property should participate in only one direction, `@JsonProperty(access = ...)` expresses that intent more directly:

| Mechanism | Common Purpose |
|---|---|
| `@JsonIgnore` | Ignores a property during JSON mapping in standard fashion across both directions |
| `@JsonProperty(access = READ_ONLY)` | Allows serialization, does not accept values during deserialization |
| `@JsonProperty(access = WRITE_ONLY)` | Accepts values during deserialization, does not emit during serialization |
| `@JsonView` | Selects a group of properties to expose based on the active view |
| Separate DTOs for request/response | Defines input and output data models independently |

`@JsonIgnoreProperties` provides `allowGetters` and `allowSetters` options for certain legacy-compatible designs: `allowGetters` lets getters provide values while the property is ignored in the other direction; `allowSetters` lets setters accept values. For a specific property needing a one-way policy, `JsonProperty.Access` is usually easier to understand.

Do not mechanically apply `@JsonIgnore` to a password field if the API needs to receive the password from requests. Ignoring both directions prevents Jackson from populating the password into the object during deserialization.

## 8. READ_ONLY does not replace data validation and business authorization

Marking `id` as `READ_ONLY` prevents Jackson from applying an `id` value from JSON under the property's configuration. However, that does not mean no other path in the application can change the ID. Other Java code can still call the setter, a repository can assign the ID, or another mapper can use a different configuration.

For server-managed data, the business layer still must decide who is allowed to create, update, or transition states. Do not rely solely on annotations to enforce authorization.

Similarly, `WRITE_ONLY` only controls whether Jackson includes the property in output JSON. It does not encrypt the value, hash passwords, or erase secrets from memory. Once `password` is read into the object, the value remains in memory until processed or garbage-collected according to object lifecycle.

For passwords, the workflow typically requires:

1. Accepting the password via an input property marked `WRITE_ONLY`.
2. Checking length, password policy, and business rules.
3. Hashing with a dedicated password hashing algorithm such as Argon2id, bcrypt, or scrypt via a trusted library.
4. Storing only the hash; never storing plaintext passwords.
5. Never including passwords or sensitive hashes in logs, error messages, or responses.

If a domain model contains many sensitive fields or has differing lifecycles between request and response, separate DTOs are usually easier to govern than one class shared across all directions.

## 9. Impact of deserialization configuration

Other mapper features can affect how access-restricted properties are handled. For example, Jackson has `DeserializationFeature.FAIL_ON_IGNORED_PROPERTIES`. When enabled, supplying a property in JSON that configuration marks as ignored in the deserialization direction can become an error instead of being silently ignored.

Configuration example:

```java
ObjectMapper strictMapper = JsonMapper.builder()
        .enable(DeserializationFeature.FAIL_ON_IGNORED_PROPERTIES)
        .build();
```

Therefore, if an API receives an `id` field even though `id` is `READ_ONLY`, define the desired policy clearly:

- Ignore the client-sent value and continue processing the request; or
- Reject the request because the client sent a read-only field.

The second policy can be useful when you want to catch clients sending fields by mistake or attempting to write server-managed fields. Test against the application's actual mapper configuration, since enabling this feature can change behavior for other ignored properties.

Additionally, `FAIL_ON_UNKNOWN_PROPERTIES` and `FAIL_ON_IGNORED_PROPERTIES` handle two different scenarios. Unknown properties are properties Jackson does not recognize; ignored properties are properties Jackson recognizes, yet are configured to be ignored in the current context. Do not treat these two features as equivalent.

## 10. When to separate request and response DTOs?

`READ_ONLY` and `WRITE_ONLY` are convenient when a model shares most properties and only a few fields need directional limits. However, a single class can become hard to follow when requests and responses differ significantly.

For example, an account API can use:

```java
public class CreateAccountRequest {
    private String displayName;
    private String password;
    // getters/setters
}

public class AccountResponse {
    private Long id;
    private String displayName;
    // getters/setters
}
```

With this design, the request has no `id` field, and the response has no `password` field. The Java type model itself expresses what data is allowed in and out. That reduces the risk of accidentally exposing an internal field in responses when the domain class expands.

You can choose the design based on scale:

- Use `JsonProperty.Access` when properties naturally share one class yet have clear JSON directions.
- Use separate DTOs when requests and responses have markedly different purposes, validation rules, or field sets.
- Use `JsonView` when several serialization perspectives are needed on the same model and view groups are well-managed.

## 11. Summary of how to read access names

When encountering `@JsonProperty(access = ...)`, map it directly to the two conversions:

```text
POJO  -------------------->  JSON
       serialization
       Jackson reads property
       READ_ONLY: allowed
       WRITE_ONLY: hidden

JSON  -------------------->  POJO
       deserialization
       Jackson writes property
       READ_ONLY: not accepted
       WRITE_ONLY: allowed
```

`READ_ONLY` fits IDs or metadata managed by the system that still need to appear in responses. `WRITE_ONLY` fits passwords or input data that must not be echoed back. When using them, test both directions with concrete JSON examples, understand error configurations for ignored properties, and keep validation, authorization, and secret protection in the appropriate application layers.
