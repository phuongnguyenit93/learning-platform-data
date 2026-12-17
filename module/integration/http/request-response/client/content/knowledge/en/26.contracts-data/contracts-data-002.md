# JSON Field Naming, Unknown Fields, Missing Fields, and Null

## 1. Context: A Successful HTTP Status Does Not Guarantee Contract-Compliant Data

This lesson belongs to the **Contracts and Data** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. The module focuses on designing reliable HTTP clients, covering URIs, headers, methods, and responses through authentication, timeouts, retries, connection management, and network failure testing. For APIs exchanging JSON, beyond connection availability, the client must accurately handle **field names, unknown fields, missing fields, and null values**.

A partner REST API might return HTTP 200 while renaming `customerId` to `customer_id`, dropping `creditLimit`, or adding `riskScore`. If a DTO decodes improperly, the application might silently receive `null`, zero, or a default value and make incorrect business decisions. Conversely, a client that rejects every new field can break when the server deploys a backward-compatible additive change.

Consider this response:

```json
{
  "customer_id": "cus-17",
  "display_name": "An",
  "credit_limit_minor": null,
  "segment": "STANDARD",
  "risk_score": 37
}
```

You need to be able to answer:

- Which Java property should `customer_id` map into?
- Should `risk_score`, which is not yet in the DTO, be ignored, preserved, or treated as an error?
- Does `credit_limit_minor: null` mean "unknown", "not applicable", "clear value", or an invalid response?
- If `credit_limit_minor` is **completely absent**, can it be treated the same as `null`?
- When PATCHing a customer, are omitting `display_name` and sending `"display_name": null` two different actions?
- If a required field is missing, yet the JSON parser still constructs a DTO with `null`, should the request be considered successful?

**Goal:** Understand JSON data states at the HTTP boundary and turn them into contract validation rules, rather than just slapping on annotations to "make deserialization work".

After this lesson, you will be able to:

1. Accurately map camelCase, snake_case, and custom field names using Jackson.
2. Use `@JsonProperty`, `@JsonNaming`, and `@JsonAlias` in their proper roles to limit breaking changes during renames.
3. Choose strict or tolerant handling for **unknown fields** based on each API and risk level.
4. Distinguish **missing**, **explicit null**, **empty value**, and **default value**.
5. Understand why Java records, primitives, and `Optional` sometimes lose presence information.
6. Design CREATE/PUT/PATCH—especially JSON Merge Patch—without updating the wrong data.
7. Combine Jackson with Spring RestClient, WebClient, and JDK HttpClient with clear status, size, and error handling.
8. Write contract tests for schema changes, nulls, and unknown properties.

**Scope:** Java 17+, Spring Framework 6.x/Spring Boot 3.x, and Jackson 2.x are used in examples. Codec configuration and default behaviors can vary by Spring/Jackson version or project-specific custom configuration; verify your exact dependency/BOM setup. Code snippets focus on contract semantics and do not replace HTTP API authentication and authorization.

## 2. JSON Field Naming Is Part of the Public Contract

A JSON object contains **field name → value** pairs; field names are strings and case-sensitive. `"customerId"`, `"customer_id"`, and `"CustomerId"` are three distinct names in JSON syntax. A backend may configure its mapper flexibly, but you must not assume they are automatically equivalent.

For example:

```json
{
  "customerId": "cus-17",
  "createdAt": "2026-12-10T08:00:00Z",
  "accountStatus": "ACTIVE"
}
```

and:

```json
{
  "customer_id": "cus-17",
  "created_at": "2026-12-10T08:00:00Z",
  "account_status": "ACTIVE"
}
```

Both payloads convey similar meaning, yet they are **not the same JSON contract** unless the client and server have agreed on aliases or a naming policy.

### 2.1. Common naming styles

| Style | Example fields | Notes |
|---|---|---|
| camelCase | `customerId`, `createdAt` | Common in JavaScript and many JSON APIs |
| snake_case | `customer_id`, `created_at` | Common in many REST APIs |
| PascalCase | `CustomerId`, `CreatedAt` | Found in certain ecosystems/legacy APIs |
| kebab-case | `customer-id`, `created-at` | Requires explicit mapping; not a valid Java identifier |
| Special published names | `@type`, `X-Request-ID` | Usually requires `@JsonProperty` or custom configuration |

**Do not treat field names derived from internal variable names as a long-term API commitment.** If a Java property is renamed during refactoring, default serialization can accidentally change the JSON contract. For long-lived data exchange, maintain dedicated API DTOs and golden fixtures or schema tests protecting the wire format.

### 2.2. Default Java property vs. JSON property

Consider a Java record:

```java
public record CustomerDto(
        String customerId,
        String displayName,
        Long creditLimitMinor
) {}
```

If the mapper uses default naming matching the property names, the JSON expects `customerId`, `displayName`, and `creditLimitMinor`. When upstream returns `customer_id`, the mapper does not necessarily know it corresponds to `customerId`. Depending on unknown-field handling, the data may be ignored or trigger an error, and the target field may become `null`.

**A mis-mapped field silently becoming null** is dangerous: a contract error has been disguised as "absent data". Required DTO fields must therefore be validated after deserialization rather than relying solely on the parser.

## 3. Jackson: `@JsonProperty`, `@JsonNaming`, and `@JsonAlias`

Jackson lets you decouple Java property names from JSON field names.

### 3.1. `@JsonProperty`: explicit wire-format name

```java
import com.fasterxml.jackson.annotation.JsonProperty;

public record CustomerDto(
        @JsonProperty("customer_id") String customerId,
        @JsonProperty("display_name") String displayName,
        @JsonProperty("credit_limit_minor") Long creditLimitMinor
) {}
```

The following payload maps cleanly into the record:

```json
{
  "customer_id": "cus-17",
  "display_name": "An",
  "credit_limit_minor": 250000
}
```

When serializing back out, Jackson also generally uses the names declared via `@JsonProperty`. This is helpful when the external contract differs from Java naming conventions.

**When to use:** APIs with a few special fields, names that do not follow a uniform convention, or when you need to lock public wire names so Java refactors do not alter the wire format.

### 3.2. `@JsonNaming`: applying a rule across the entire DTO

If an API consistently uses snake_case, you do not need to annotate every field:

```java
import com.fasterxml.jackson.databind.PropertyNamingStrategies;
import com.fasterxml.jackson.databind.annotation.JsonNaming;

@JsonNaming(PropertyNamingStrategies.SnakeCaseStrategy.class)
public record CustomerDto(
        String customerId,
        String displayName,
        Long creditLimitMinor
) {}
```

With this setup, the corresponding JSON names are `customer_id`, `display_name`, and `credit_limit_minor`.

**Watch out for edge cases:** API fields like `eTag`, `URLValue`, or irregular names that do not strictly follow expected snake_case rules must be tested against real JSON; a naming strategy does not replace a contract specification. If a property carries an explicit `@JsonProperty("legacyCode")`, that annotation acts as a specific published name and is not necessarily transformed by the naming strategy as the author might assume.

### 3.3. `@JsonAlias`: accepting legacy names when *reading*

Suppose upstream migrates from `displayName` to `display_name`, and during the transition period may send either style.

```java
import com.fasterxml.jackson.annotation.JsonAlias;
import com.fasterxml.jackson.annotation.JsonProperty;

public record CustomerDto(
        @JsonProperty("customer_id") String customerId,
        @JsonProperty("display_name")
        @JsonAlias({"displayName", "name"})
        String displayName
) {}
```

Here:

- When **deserializing**, `display_name`, `displayName`, or `name` can all populate the `displayName` property.
- When **serializing**, the canonical published name is `display_name`. `@JsonAlias` does not emit multiple names into JSON.
- `@JsonAlias` assists migrations, but it does not automatically verify whether two present aliases conflict.

If a payload simultaneously contains:

```json
{
  "display_name": "An",
  "displayName": "Binh"
}
```

the client **must not rely on "last field wins"** to determine business truth. A sound contract forbids simultaneous aliases or verifies that they carry identical values. For objects affecting permissions or money, reject conflicting payloads rather than guessing.

### 3.4. Comparing the annotations

| Annotation | Primary role | Notes when evolving APIs |
|---|---|---|
| `@JsonProperty("wire_name")` | Locks published property name | Can affect both reading and writing |
| `@JsonNaming(...)` | Sets naming strategy for the DTO | Works well for contracts following a uniform convention |
| `@JsonAlias({...})` | Accepts alternate names on read | Useful for migrations; does not rename during serialization |
| `@JsonIgnoreProperties(ignoreUnknown = true)` | Allows skipping fields not declared on the DTO | Enable only when the contract permits additive extension |

Avoid overusing global aliases and "case-insensitive" mode to paper over schema discrepancies: they can mask misnamed fields and introduce ambiguity. Prefer canonical names and bounded compatibility windows.

## 4. Unknown Fields: Known to Server, Unknown to Client

An **unknown field** is a field name present in JSON that the consumer's DTO/schema does not recognize. For instance, an older client understands:

```json
{
  "customer_id": "cus-17",
  "display_name": "An"
}
```

A newer server adds `risk_score`:

```json
{
  "customer_id": "cus-17",
  "display_name": "An",
  "risk_score": 37
}
```

This can be a **compatible additive change** if the client is allowed to ignore the new field and the existing two fields keep their meaning. However, if the server renames `display_name` to `full_name` and drops the old name, ignoring unknown fields can result in `displayName == null`—which is **not compatible**.

### 4.1. Tolerant reader for extensible responses

Jackson example:

```java
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonProperty;

@JsonIgnoreProperties(ignoreUnknown = true)
public record CustomerResponse(
        @JsonProperty("customer_id") String customerId,
        @JsonProperty("display_name") String displayName
) {}
```

`risk_score` will be ignored by this DTO. This is a common choice when:

- The API documents that new fields may be added without affecting existing fields.
- The client only consumes defined and validated fields.
- Unknown fields do not signal missing permissions or critical semantic changes.

**Do not use `ignoreUnknown=true` to ignore all data errors.** If a required field is renamed and becomes `null`, DTO/domain-layer validation must catch it.

### 4.2. Strict reader for closed contracts or sensitive inputs

Jackson provides `DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES`. You can enable it for a specific `ObjectReader`:

```java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.ObjectReader;

ObjectMapper mapper = new ObjectMapper();

// Illustrative DTO for a strict reader that does NOT ignore unknown properties.
record StrictCustomer(String customerId) {}

ObjectReader strictReader = mapper
        .readerFor(StrictCustomer.class)
        .with(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

// Throws UnrecognizedPropertyException because futureField is not on the DTO.
strictReader.readValue("{\"customerId\":\"cus-17\",\"futureField\":1}");
```

**Note:** If a DTO is annotated with `@JsonIgnoreProperties(ignoreUnknown = true)`, that annotation permits skipping unknown fields and the reader setting above will not override the DTO into strict mode. To enforce true strictness, use a DTO **without** the ignoreUnknown annotation and test that an unknown field causes an error.

When to choose strict:

- Fits internal service-to-service communication with closed contracts, safety-sensitive data, or where early drift detection is required.
- Can break the client if the server adds a harmless field without coordination.
- Does not replace schema validation, input allowlisting, or authorization.

Neither tolerant nor strict is **a universally right default for every API**. Choose at the boundary and codify the decision in contract tests.

### 4.3. Be careful when modifying the global ObjectMapper

In Spring Boot, `ObjectMapper` and HTTP message converters/codecs may already be configured by the framework or application. Do not blindly assume the default value of `FAIL_ON_UNKNOWN_PROPERTIES` in a customized system.

A global change can:

- Unexpectedly make an upstream client strict.
- Unintentionally make a user-facing input API permissive.
- Alter enum, datetime, `Optional`, and null mapping across every endpoint.

If upstreams have differing policies, create per-integration `ObjectReader`/`ObjectMapper` instances or configure separate codecs deliberately. An `ObjectMapper` should be completely configured **before sharing**—never toggle features on a singleton while requests are in flight. `ObjectReader` provides an immutable, reusable choice per operation/type.

### 4.4. Unknown fields in nested objects

Payload:

```json
{
  "customer_id": "cus-17",
  "billing_address": {
    "city": "Da Nang",
    "country_code": "VN",
    "new_delivery_zone": "ZONE-3"
  }
}
```

If the unknown field appears inside `billing_address`, strict/tolerant behavior also depends on how the nested DTO is declared. An annotation on the parent DTO does not automatically make all nested types permissive in the way you might expect. Test every business-relevant nested object, not just root-level unknown fields.

### 4.5. Unknown fields are completely different from "permission to write a field"

Especially for inbound JSON sent to an API owned by your server, letting the parser accept extra fields and copy them straight into an entity (mass assignment) can allow callers to set `role`, `tenant_id`, `balance`, or `is_admin` illegitimately.

- Use a request DTO listing only writable fields.
- Validate data types and authorization scopes properly.
- Never bind raw input directly into a database entity holding sensitive fields.
- Unknown fields should be rejected or ignored **by explicit policy**, never acting as a backdoor to mutate internal attributes.
- Never base authentication/authorization on a self-reported `tenant_id` or `user_id` from the JSON payload.

## 5. Missing, Explicit Null, and Normal Values Are Three Distinct States

The same field `nickname` can appear in three forms:

```json
{}
```

```json
{"nickname": null}
```

```json
{"nickname": "An"}
```

At the JSON object level:

| State | JSON | Possible contract meanings |
|---|---|---|
| **Missing** | `{}` | Client did not supply the field; server did not publish a value; or field did not exist in an older API version |
| **Explicit null** | `{"nickname": null}` | Intentionally states "no value", "clear/delete", "unknown", or error if the field is non-nullable/required |
| **Present value** | `{"nickname": "An"}` | Concrete value requiring type/constraint checks |

There are also **non-null** values that are easily confused:

```json
{"nickname": ""}
{"tags": []}
{"active": false}
{"quantity": 0}
{"settings": {}}
```

An empty string, empty array, boolean false, number 0, and empty object are **present values**. Never treat them as missing or null unless the contract explicitly defines a conversion rule.

### 5.1. Why do Java DTOs often lose the distinction?

```java
public record CustomerInput(
        String nickname,
        Integer quantity
) {}
```

When Jackson deserializes `{}` and `{"nickname": null}` into this record, `nickname` typically ends up as `null` in both cases under default settings. Looking at the resulting object, you **can no longer tell whether the field was sent**.

If you change `quantity` to `int`:

```java
public record CustomerInput(String nickname, int quantity) {}
```

a **missing** numeric field may receive the default `0`; explicit null might also be coerced to the primitive default depending on Jackson settings. Null handling on primitives can be hardened with `FAIL_ON_NULL_FOR_PRIMITIVES`, yet the missing-field problem still requires presence/required validation.

**Never use a primitive or default value to prove a client actually sent a field.** If `quantity` is required, use a DTO and validation/JSON Schema that explicitly enforces presence.

### 5.2. Behavior matrix to distinguish

| Input JSON | Java field typically receives | What is lost if you only inspect the DTO |
|---|---|---|
| `{}` with `String nickname` | `null` | Cannot tell missing from explicit null |
| `{"nickname":null}` | `null` | Cannot tell the caller intentionally sent null |
| `{"nickname":""}` | `""` | Field is present, though possibly invalid in the domain |
| `{}` with `int quantity` | `0` | Cannot tell missing from actually equal to 0 |
| `{"quantity":0}` | `0` | Valid or invalid value depending on business rules |
| `{"tags":[]}` | Empty list | Intentionally zero elements, distinct from missing |
| `{"tags":null}` | `null` | If nullable, still distinct from an empty list |
| `{"enabled":false}` | `false` / `Boolean.FALSE` | Not missing |

Jackson modules, constructors, builders, field initializers, custom deserializers, and annotations can all alter actual deserialized values. **Do not infer the contract from "what the current DTO deserializes to".** Define semantics first, then choose the appropriate mapping.

## 6. `JsonNode`: Observing Presence Directly Before Mapping to a DTO

When you must distinguish missing from explicit null, the Jackson tree model is a straightforward and transparent choice:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper mapper = new ObjectMapper();

JsonNode a = mapper.readTree("{}");
JsonNode b = mapper.readTree("{\"nickname\":null}");
JsonNode c = mapper.readTree("{\"nickname\":\"An\"}");

System.out.println(a.has("nickname"));           // false
System.out.println(b.has("nickname"));           // true
System.out.println(b.hasNonNull("nickname"));    // false
System.out.println(b.get("nickname").isNull());  // true
System.out.println(c.get("nickname").asText());  // An
```

Methods to understand:

- `node.has("x")`: true if the object has property x, **even if its value is JSON null**.
- `node.hasNonNull("x")`: true if the property exists and is not JSON null.
- `node.get("x")`: returns Java `null` when the field does not exist; returns `NullNode` when the JSON field exists with value `null`.
- `node.path("x")`: returns `MissingNode` if the field does not exist; avoid calling `isNull()` on `MissingNode` and mistaking it for explicit null.
- `node.isNull()` checks only if the node is JSON null.
- `node.isMissingNode()` checks if the node represents an absent field.

**Check the type before converting.** Accessors like `asText()` or `asInt()` include conversion logic and default values that can hide wrong-type data. For strict contracts, check `isTextual()`, `isNumber()`, `canConvertToLong()`, etc. before extracting values.

### 6.1. Reading a three-state field for PATCH

The following snippet explicitly models all three states:

```java
import com.fasterxml.jackson.databind.JsonNode;

public final class PatchFields {

public record FieldChange<T>(boolean present, T value) {}

public static FieldChange<String> nicknameChange(JsonNode patch) {
    if (patch == null || !patch.isObject()) {
        throw new IllegalArgumentException("PATCH body must be an object");
    }

    JsonNode node = patch.get("nickname");

    if (node == null) {
        // Missing: no change requested for nickname.
        return new FieldChange<>(false, null);
    }
    if (node.isNull()) {
        // Explicit null: caller requests clearing nickname.
        return new FieldChange<>(true, null);
    }
    if (!node.isTextual()) {
        throw new IllegalArgumentException(
                "nickname must be a string or null");
    }
    return new FieldChange<>(true, node.textValue());
}
}
```

Results:

| Payload | `present` | `value` | Illustrative action |
|---|---|---|---|
| `{}` | false | null | Keep nickname unchanged |
| `{"nickname":null}` | true | null | Clear nickname if permissions/contract allow |
| `{"nickname":"An"}` | true | "An" | Update nickname |

If business rules forbid clearing nickname, the explicit-null branch must return a validation error (e.g., 422 per API contract) **rather than silently ignoring null**.

### 6.2. Missing in nested objects

```json
{"profile":{}}
```

differs from:

```json
{"profile":{"nickname":null}}
```

and:

```json
{"profile":null}
```

Do not simply inspect `root.path("profile").path("nickname")` and assume every `MissingNode` carries the same meaning. For nested patches, distinguish **parent object absent**, **parent null**, and **child field absent**. In JSON Merge Patch, a null parent removes the entire `profile` member; a null child `nickname` only removes `nickname`.

## 7. Required Field Does Not Mean Non-Null or Non-Empty

A field can be required to appear yet still allow null:

```json
{
  "type": "object",
  "properties": {
    "nickname": {
      "type": ["string", "null"]
    },
    "quantity": {
      "type": "integer",
      "minimum": 0
    }
  },
  "required": ["quantity"]
}
```

In JSON Schema, `required` checks **whether the property is present in the object**. `"type": "integer"` rejects null. Conversely, `nickname` above is not required, but when present may be a string or null.

| Rule | Example payload | Valid? |
|---|---|---|
| `quantity` required, type integer | `{}` | No: missing |
| `quantity` required, type integer | `{"quantity":null}` | No: wrong type |
| `quantity` required, type integer | `{"quantity":0}` | Yes: 0 is a value |
| `nickname` optional, string/null | `{}` | Yes |
| `nickname` optional, string/null | `{"nickname":null}` | Yes |
| `nickname` optional, string/null | `{"nickname":7}` | No |

**Note when using Jackson:** `@JsonProperty(required = true)` and creator-property features do not by themselves act as a full JSON Schema + business validation system. On certain creators/records, the annotation may prompt Jackson to reject missing fields; on other property kinds, behavior varies by version and configuration. Even when a field is **present**, this annotation does not guarantee a non-null value or a non-empty string.

### 7.1. Related Jackson flags and annotations

| Tool | Role | Limitation |
|---|---|---|
| `FAIL_ON_MISSING_CREATOR_PROPERTIES` | Fails on missing creator arguments per configuration | Does not cover every property on every DTO |
| `FAIL_ON_NULL_CREATOR_PROPERTIES` | Fails on null creator arguments per configuration | Does not replace business validation |
| `FAIL_ON_NULL_FOR_PRIMITIVES` | Prevents silently mapping JSON null to primitive defaults | Does not guarantee a primitive field was not missing |
| `@JsonSetter(nulls = Nulls.FAIL)` | Rejects explicit null on eligible setters/properties | Does not automatically detect missing fields |
| `@JsonSetter(nulls = Nulls.SKIP)` | Skips setter when encountering null | Can intentionally or accidentally equate null with missing |
| `@JsonInclude(NON_NULL)` | Omits Java-null properties on serialization | Affects **output**, not required input |
| `@NotNull` / `@NotBlank` | Bean Validation constraints | Requires explicitly invoking/integrating validation |

Do not set `Nulls.SKIP` for PATCH if null must mean "clear". It will cause `{"nickname":null}` to be skipped and prevent users from deleting data.

### 7.2. Deserialization does not automatically run Bean Validation

Example:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.PositiveOrZero;

public record CreateCustomerRequest(
        @NotBlank String displayName,
        @NotNull @PositiveOrZero Long creditLimitMinor
) {}
```

These annotations take effect only when Bean Validation is invoked—such as via `@Valid` in a Spring MVC controller with a configured validation provider, or when the client explicitly calls `Validator.validate(dto)`. Calling `ObjectMapper.readValue(...)` alone **does not automatically trigger** Bean Validation.

For outbound HTTP clients, after deserializing the response, check the invariants the business requires: non-empty customer ID, valid currency code, non-negative amount, valid enum, and consistent tenant/audience. If the response is invalid, treat it as a **contract/data error** to be logged and metered separately, not a default value to continue the transaction.

## 8. CREATE, PUT, and PATCH Require Different Semantics

The same DTO rarely fits every HTTP method.

| Operation | Typical data semantics | Missing/null must be defined |
|---|---|---|
| POST create | Creates a resource with input fields | Missing required rejected; null accepted only if nullable |
| PUT replace | Replaces representation per contract | Missing may mean absent/reset in the new representation; never assume "keep unchanged" |
| PATCH partial | Applies specific changes | Missing usually leaves unchanged; explicit null may clear the member depending on patch format |
| GET response | Returns server-published representation | Missing may indicate optional field/older version; null is a distinct contract state |
| Event payload | Emits event/version data | Missing required field must be distinguished from present-but-null |

**Never adopt "PATCH = deserialize a nullable DTO and update only non-null fields" as a universal rule.** Under that pattern, callers cannot express "clear nickname". If clearing is disallowed, document that null is rejected; if clearing is supported, presence must be preserved.

### 8.1. JSON Merge Patch: missing keeps, null removes member

JSON Merge Patch (`application/merge-patch+json`, RFC 7396) has specific semantics. Suppose the initial representation is:

```json
{
  "display_name": "An",
  "nickname": "Annie",
  "address": {
    "city": "Ha Noi",
    "postal_code": "100000"
  },
  "tags": ["retail", "priority"]
}
```

Request:

```http
PATCH /customers/cus-17 HTTP/1.1
Host: api.example.com
Content-Type: application/merge-patch+json
If-Match: "customer-v7"

{
  "nickname": null,
  "address": {
    "city": "Da Nang"
  },
  "tags": []
}
```

Structural Merge Patch result:

```json
{
  "display_name": "An",
  "address": {
    "city": "Da Nang",
    "postal_code": "100000"
  },
  "tags": []
}
```

Here:

- `display_name` is **missing** in the patch, so it remains unchanged.
- `nickname: null` requests **removing the `nickname` member**, not storing JSON null in that member per Merge Patch semantics.
- `address.city` changes; `address.postal_code` remains unchanged.
- `tags: []` replaces the entire array with an empty array; Merge Patch **does not merge array elements individually**.
- `If-Match` can guard against concurrent updates if the server supports ETag/preconditions. If the resource changed, the server can return 412 rather than overwriting.

**Depending on the domain, "removing a member" in the JSON representation may map to null in the database**, which is an application decision. If a required field cannot be cleared, the server must validate and return an error; Merge Patch's "remove" rule never overrides business invariants.

### 8.2. JSON Patch is a different format

JSON Patch (`application/json-patch+json`, RFC 6902) expresses operations such as `add`, `remove`, and `replace`:

```json
[
  {"op": "remove", "path": "/nickname"},
  {"op": "replace", "path": "/tags", "value": []}
]
```

Do not confuse Merge Patch `{"nickname": null}` with JSON Patch `{"op":"replace","path":"/nickname","value":null}`: one removes the member, whereas the other may set the value to JSON null if the schema allows it. Always follow `Content-Type` and the endpoint contract.

### 8.3. `Optional` is not always a three-state container

`Optional<String>` represents presence or absence of a value, not automatically all three states **missing / explicit null / value**. When Jackson uses Jdk8Module or similar libraries, both missing and explicit null can collapse into `Optional.empty()` depending on configuration.

For PATCH requiring three states, consider:

- `JsonNode`/`ObjectNode` to inspect presence;
- a dedicated `FieldChange<T>`/`PatchField<T>` type carrying missing/null/value states with a matching deserializer;
- a nullable wrapper from generated OpenAPI clients once its semantics are verified;
- a domain command object with explicit operations instead of null-overloading.

Never choose a type merely because its name includes "Nullable" without writing tests for both missing and explicit null.

## 9. When Serializing JSON, Omission Is Also a Contract Decision

Suppose a response DTO has `nickname == null`. Jackson can be configured to:

- Emit `"nickname": null`.
- Omit `nickname` completely via `@JsonInclude(JsonInclude.Include.NON_NULL)`.
- Apply other inclusion rules such as `NON_ABSENT` for `Optional` or appropriate reference types.

```java
import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.annotation.JsonProperty;

@JsonInclude(JsonInclude.Include.NON_NULL)
public record CustomerResponse(
        @JsonProperty("customer_id") String customerId,
        @JsonProperty("nickname") String nickname
) {}
```

Serializing `new CustomerResponse("cus-17", null)` can yield:

```json
{"customer_id":"cus-17"}
```

This is a different JSON contract from:

```json
{"customer_id":"cus-17","nickname":null}
```

For a GET API, omitting optional fields may be fine. However, if a DTO is reused as a PATCH payload, `NON_NULL` can strip the ability to send explicit null to clear a member.

**Separate DTOs by usage direction:** response representations, create requests, full replace requests, and patch commands generally have different required/nullable semantics. Do not force one heavily annotated record to serve every role.


## 10. HTTP Status, Body, and JSON Null Are Different Signals

JSON mapping begins **after the HTTP response has been classified**. You cannot deduce "no value" simply because a deserializer returns `null` for a DTO.

| HTTP response | Body | Correct interpretation |
|---|---|---|
| `200 OK` | `{"customer_id":"cus-17"}` | JSON object present; validate schema and needed fields |
| `200 OK` | `{}` | Empty JSON object; required fields may be missing |
| `200 OK` | `null` | JSON literal null; invalid if the contract requires an object |
| `200 OK` | `""` | Empty JSON string, not an object |
| `200 OK` | Empty byte stream | No JSON value; error if the endpoint must always return a DTO |
| `204 No Content` | No body | Valid HTTP outcome with no representation |
| `404 Not Found` | Possible JSON error | Do not map an error body into a Customer DTO |
| `422 Unprocessable Content` | JSON validation error | Request has contract/semantic errors |
| `500/503` | JSON, HTML, or text | Classify as HTTP server error, never treat as a success DTO |

**Do not equate HTTP 204, an empty body, and JSON literal `null`.** Some decoders represent an empty body and JSON literal null identically at the object layer. When distinction is required, inspect status and the raw JSON node before mapping.

### 10.1. A Java null does not reveal the original JSON

A Java getter returning `null` could result from a missing field, explicit null, skipped unknown field, misnamed property, custom default, or an absent response body. Combine **status, presence, schema, and validation** before admitting data into business logic.

## 11. Spring RestClient: Decoding DTOs and Protecting the Contract

With Spring RestClient, a common pattern is:

```java
CustomerResponse customer = restClient.get()
        .uri("/customers/{id}", customerId)
        .retrieve()
        .body(CustomerResponse.class);
```

This is sufficient only when the DTO, converters, error handling, and response limits are properly configured. `body(CustomerResponse.class)` succeeding does not prove required fields were present. After decoding, verify invariants:

```java
static CustomerResponse requireValid(CustomerResponse dto) {
    if (dto == null) {
        throw new ContractViolationException("Customer body is absent");
    }
    if (dto.customerId() == null || dto.customerId().isBlank()) {
        throw new ContractViolationException(
                "customer_id missing or blank");
    }
    return dto;
}
```

`ContractViolationException` is an application-defined domain/contract exception. Money, currency, tenant, permissions, or business statuses require additional checks per the contract.

### 11.1. Inspecting raw JSON presence before deserializing

When you need to distinguish missing from null or reject oversized bodies, use `exchange` to handle HTTP status and body directly. Example:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.InputStream;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

public final class BoundedCustomerGateway {
    private static final int MAX_JSON_BYTES = 64 * 1024;

    private final RestClient client;
    private final ObjectMapper mapper;

    public BoundedCustomerGateway(
            RestClient client, ObjectMapper mapper) {
        this.client = client;
        this.mapper = mapper;
    }

    public CustomerResponse getCustomer(String customerId) {
        return client.get()
                .uri("/customers/{id}", customerId)
                .exchange((request, response) -> {
                    int status = response.getStatusCode().value();

                    if (status == 204) {
                        throw new ContractViolationException(
                                "Customer endpoint returned 204");
                    }
                    if (!response.getStatusCode().is2xxSuccessful()) {
                        throw new PartnerStatusException(status);
                    }

                    MediaType mediaType =
                            response.getHeaders().getContentType();

                    if (mediaType == null ||
                            !(MediaType.APPLICATION_JSON
                                    .isCompatibleWith(mediaType)
                              || mediaType.getSubtype().endsWith("+json"))) {
                        throw new ContractViolationException(
                                "Unexpected response Content-Type");
                    }

                    byte[] bytes;
                    try (InputStream input = response.getBody()) {
                        bytes = input.readNBytes(MAX_JSON_BYTES + 1);
                    }

                    if (bytes.length > MAX_JSON_BYTES) {
                        throw new ContractViolationException(
                                "JSON response exceeds byte limit");
                    }

                    JsonNode root = mapper.readTree(bytes);
                    if (root == null || !root.isObject()) {
                        throw new ContractViolationException(
                                "Expected a JSON object");
                    }

                    JsonNode id = root.get("customer_id");
                    if (id == null || !id.isTextual()
                            || id.textValue().isBlank()) {
                        throw new ContractViolationException(
                                "Required customer_id missing or invalid");
                    }

                    CustomerResponse dto =
                            mapper.treeToValue(root, CustomerResponse.class);
                    return requireValid(dto);
                });
    }

    private static CustomerResponse requireValid(CustomerResponse dto) {
        if (dto == null || dto.customerId() == null
                || dto.customerId().isBlank()) {
            throw new ContractViolationException("Invalid customer ID");
        }
        return dto;
    }
}
```

Here `CustomerResponse`, `ContractViolationException`, and `PartnerStatusException` are types required in the application. `readNBytes` enforces an explicit size cap at the point of reading; if the transport already decompressed the response, the cap applies to bytes after that transformation.

**Key points:**

- `exchange` puts status handling in the application's hands; do not assume `retrieve()`'s default status handlers still apply.
- The body is consumed and closed inside the callback; never return `InputStream` outside the response lifecycle.
- `customer_id` is checked on `JsonNode` so missing, null, or name mismatches cannot turn into a default ID.
- Never log raw bodies, access tokens, or customer identifiers when reporting contract failures.
- This byte limit does not replace limits at the proxy/HTTP parser layer, JSON nesting depth, or item counts.
- The mapper must be fully configured before sharing across threads.
- Vendor JSON media types with `+json` suffixes may need acceptance per contract.
- For response `Content-Encoding`, verify at which layer the actual connector handles decompression and enforces limits.

### 11.2. Strict/tolerant policy per upstream

Suppose Partner A guarantees extensible JSON responses, while Partner B has a closed schema. Use the corresponding type and `ObjectReader`:

```java
ObjectReader tolerantReader = mapper.readerFor(
        ExtensiblePartnerResponse.class);

ObjectReader strictReader = mapper
        .readerFor(StrictPartnerResponse.class)
        .with(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
```

`ExtensiblePartnerResponse` can carry `@JsonIgnoreProperties(ignoreUnknown=true)`; `StrictPartnerResponse` must not ignore unknown properties if strictness is required. Do not mutate configuration on a shared `ObjectMapper` per request. Spring Boot, RestClient, WebClient, Feign, and SDKs may each use **different mappers/codecs**; verify the policy on every integration.

## 12. WebClient: Empty Responses, Missing Fields, and Decoder Errors

Reactive client example:

```java
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class CustomerReactiveGateway {
    private final WebClient client;

    public CustomerReactiveGateway(WebClient client) {
        this.client = client;
    }

    public Mono<CustomerResponse> getCustomer(String id) {
        return client.get()
                .uri("/customers/{id}", id)
                .retrieve()
                .bodyToMono(CustomerResponse.class)
                .switchIfEmpty(Mono.error(
                        new ContractViolationException(
                                "Customer response has no body")))
                .map(dto -> {
                    if (dto.customerId() == null
                            || dto.customerId().isBlank()) {
                        throw new ContractViolationException(
                                "Invalid customer ID");
                    }
                    return dto;
                });
    }
}
```

`switchIfEmpty` handles a publisher emitting no value, commonly caused by an empty body or 204. When you must distinguish **204 from JSON literal null**, use `exchangeToMono` to inspect status and decode JSON under an explicit policy. HTTP status errors under `retrieve()` are typically emitted as `WebClientResponseException`; network errors follow a separate branch.

### 12.1. JSON decoder memory limits

`bodyToMono(CustomerResponse.class)` typically aggregates the JSON document into an object. For large pages or blob fields, cap memory usage:

```java
WebClient partnerClient = injectedWebClientBuilder
        .baseUrl("https://partner.example.com")
        .codecs(configurer -> configurer
                .defaultCodecs()
                .maxInMemorySize(256 * 1024))
        .build();
```

`injectedWebClientBuilder` is a Spring builder preconfigured with appropriate TLS/transport/observability settings. 256 KiB is purely illustrative; real limits must reflect payload expectations. When streaming files or NDJSON, choose a streaming decoder with appropriate byte/time limits.

`DataBufferLimitException` or decoding errors from oversized responses should not trigger infinite retries with the same configuration.

### 12.2. Decoder errors differ from network errors

In WebClient/Reactor, distinguish:

- `WebClientResponseException`: HTTP status error under `retrieve()`.
- `WebClientRequestException`: I/O or transport error before receiving a complete response.
- `DecodingException` or Jackson mapping error: HTTP succeeded, but the body violates the JSON contract.
- `ContractViolationException`: JSON parsed, but a required field or invariant failed.

Field naming or nullability errors **do not disappear on immediate retry**. For POSTs with side effects, a schema error in the response does not prove the server failed to process the request; do not retry without idempotency or explicit status lookup.

## 13. JDK HttpClient: HTTP Transport Does Not Map JSON Automatically

JDK `HttpClient` does not convert JSON into DTOs automatically. The caller selects a body handler and then invokes Jackson:

```java
import com.fasterxml.jackson.databind.JsonNode;
import java.io.InputStream;
import java.net.http.HttpResponse;

HttpResponse<InputStream> response = httpClient.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream input = response.body()) {
    int status = response.statusCode();
    if (status != 200) {
        throw new PartnerStatusException(status);
    }

    byte[] bytes = input.readNBytes(MAX_JSON_BYTES + 1);
    if (bytes.length > MAX_JSON_BYTES) {
        throw new ContractViolationException("Response too large");
    }

    JsonNode root = objectMapper.readTree(bytes);
    if (root == null || !root.isObject()) {
        throw new ContractViolationException("Expected JSON object");
    }

    JsonNode id = root.get("customer_id");
    if (id == null || !id.isTextual()) {
        throw new ContractViolationException(
                "Missing/invalid customer_id");
    }

    CustomerResponse customer =
            objectMapper.treeToValue(root, CustomerResponse.class);
}
```

This snippet assumes `httpClient`, `request`, `objectMapper`, and `MAX_JSON_BYTES` are configured at the application layer. Try-with-resources closes the body on both mapping failures and success. If using `BodyHandlers.ofString()`, the entire response may already reside on the heap before size is checked; for large or untrusted bodies, read from a bounded stream. `InputStream.available()` does not report total remaining bytes or whether the body is complete.

## 14. Schema Changes Easily Confused with Unknown Fields

| Server-side change | Impact on older consumer | Appropriate policy |
|---|---|---|
| Add optional field | Unknown field | Tolerant reader may ignore per contract |
| Remove required field | DTO null/default or validation failure | Breaking change, requires migration |
| Rename `customerId` to `customer_id` | Old name missing, new name unknown | Alias during compatibility window |
| Change string to number | Mapping/coercion error or silent cast | Type/schema validation |
| Non-null field becomes nullable | Can cause NPE/domain error | Breaking change for consumers not handling null |
| Add enum `PENDING_REVIEW` | Enum decoder fail/null/UNKNOWN | New-enum policy; never treat UNKNOWN as approved |
| Change money unit while keeping number | Jackson parses cleanly, but business logic is wrong | Breaking semantic change, requires version/unit |
| Change timestamp timezone or precision | Sorting, checkpoints, expiry can break | Contract tests for timestamps |
| Change absent to empty array | Business "unknown" turns into "zero items" | Define explicit semantics |
| Change root from object to array | Decode failure | Versioned API/migration |

**Correct JSON type does not mean correct business semantics.** `{"amount":100}` could be 100 VND or 100 cents; Jackson parses it cleanly either way, yet the financial result is wrong.

### 14.1. Unknown enum values are not unknown fields

A `status` field can carry a new value. `@JsonIgnoreProperties(ignoreUnknown=true)` does not make a new enum value valid.

```java
import com.fasterxml.jackson.annotation.JsonEnumDefaultValue;

public enum CustomerStatus {
    ACTIVE,
    SUSPENDED,
    CLOSED,
    @JsonEnumDefaultValue UNKNOWN
}
```

Depending on your Jackson version, you can enable `READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE` to map new statuses to `UNKNOWN`. If you take this route, the UI might show "Unsupported status", yet **must never treat UNKNOWN as ACTIVE or grant access**. The `READ_UNKNOWN_ENUM_VALUES_AS_NULL` feature can mask unknown enums as null, making them indistinguishable from missing or explicit null.

### 14.2. Numbers and type coercion

```json
{"quantity":12}
{"quantity":"12"}
{"quantity":null}
{"quantity":0}
{"enabled":false}
{"enabled":"false"}
```

Jackson can be configured to allow or reject string → number/boolean coercion. Coercion can accommodate legacy APIs, but it also hides breaking changes. For money, prefer bounded minor-unit integers or `BigDecimal` with clear scale and currency; guard against overflow and precision loss, and never use `double` to represent critical money.

### 14.3. Duplicate property names and alias conflicts

Payload with repeated field names:

```json
{
  "role": "USER",
  "role": "ADMIN"
}
```

Some parsers take the last value or behave differently across layers. For sensitive data, detect duplicates rather than letting a gateway, validator, and application interpret the same payload differently. Jackson supports strict duplicate detection:

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

JsonFactory factory = JsonFactory.builder()
        .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
        .build();

ObjectMapper strictMapper = new ObjectMapper(factory);
```

This illustrates a Jackson 2.x factory setup; in Spring Boot, you must preserve the primary mapper's modules, naming settings, and features. Do not replace a full production mapper with `new ObjectMapper(factory)` and accidentally drop JavaTime/Jdk8 modules.

Two differently named aliases mapping to the same Java property **are not duplicate raw JSON keys**, so duplicate detection alone is insufficient. If a payload includes both `display_name` and `displayName` with differing values, contract-layer policy must detect and reject it rather than depending on field order.


## 15. OpenAPI/JSON Schema: Contracts Must Describe Required and Nullable Independently

"Field may be omitted" and "field may take JSON null" are **two independent axes**:

| | Null disallowed if present | Null allowed if present |
|---|---|---|
| **Required** | Must exist with a non-null value of the right type | Field must exist, though its value may be null |
| **Optional** | May be missing; if present, must be non-null | Missing, null, or a typed value are all valid |

Between OpenAPI 3.0 and 3.1, nullable representation differs (e.g., `nullable` vs. JSON Schema type unions). Verify the **OpenAPI version and dialect** used by the provider. Do not copy 3.1 syntax into 3.0 assuming every code generator interprets it identically.

A solid schema for each field should specify:

- Canonical name, aliases/deprecations, and case-sensitivity rules.
- Type, format, enum, range, precision, measurement unit, and encoding.
- Required vs. optional.
- Nullable vs. non-null.
- Meaning of missing/null/empty/default across GET, CREATE, PUT, and PATCH.
- Whether defaults are **actively applied by the server** or displayed by the client, and whether defaults count as business data.
- Whether unknown fields are allowed or rejected, including nested objects.
- How the field evolves across API versions and what error codes apply on violation.

### 15.1. Renaming a field without breaking older consumers

Suppose `displayName` is migrating to `display_name`:

1. Define the new name as canonical and the old name as a transitional alias.
2. Add consumer tests for both old and new forms.
3. Update clients to read both while rejecting conflicting values on sensitive data.
4. During the transition window, the server retains the old response or serves versioned representations so un-upgraded consumers do not lose a required field.
5. Roll out consumers first or coordinate via API versioning.
6. Monitor clients still hitting the old version, then deprecate on schedule.

**Never use `ignoreUnknown=true` in place of migration.** It can silently drop the new name while the old name disappears, leaving the client reading null undetected.

### 15.2. Contract fixtures should cover more than one "happy path" payload

A logical fixture suite might include:

```text
customer-normal-snake-case
customer-legacy-camel-case
customer-additional-optional-field
customer-required-field-missing
customer-required-field-explicit-null
customer-optional-field-explicit-null
customer-empty-string
customer-zero-and-false
customer-wrong-type
customer-unknown-enum
customer-conflicting-aliases
customer-duplicate-property-name
customer-nested-unknown-field
customer-malformed-json
```

Every fixture must have an **expected DTO or expected error category**. For fields with business semantics, assert the post-mapping data rather than merely asserting the parser did not throw.

## 16. Error Classification: Contract Errors Differ from Network Errors

A resilient client does not lump every failure into a generic `IOException` or `"retryable"`.

```mermaid
flowchart TD
    A[HTTP outbound call] --> B{Complete response received?}
    B -->|No| C[Transport timeout / reset / TLS]
    B -->|Yes| D{Valid HTTP status?}
    D -->|No| E[HTTP error 4xx/5xx]
    D -->|Yes| F{Valid JSON syntax?}
    F -->|No| G[Malformed JSON / decoding]
    F -->|Yes| H{Valid schema and presence/nullability?}
    H -->|No| I[Contract violation]
    H -->|Yes| J{Valid domain invariants?}
    J -->|No| K[Business data violation]
    J -->|Yes| L[Usable result]
```

| Error class | Example | Automatic retry? |
|---|---|---|
| Transport | Read timeout, DNS/connection reset | Conditional on method/idempotency and deadline |
| HTTP rate-limit | 429/503 | Backoff+jitter, Retry-After, and retry budget |
| Authentication/authorization | 401/403 | OAuth refresh per flow or fix permissions; no blind retries |
| Malformed JSON | Bad braces, truncated response | Distinguish truncated body vs. server serialization bug |
| Missing required field | `customer_id` absent | Do not retry hoping for "different JSON" when provider schema is broken |
| Forbidden explicit null | `amount_minor:null` | Contract violation |
| Wrong type/unknown enum | `quantity:"abc"`, `status:"NEW"` | Fix contract/version; do not substitute sensitive defaults |
| Domain invariant | Negative amount, wrong tenant | Fail closed, quarantine/reconcile per business |

A POST may **have already caused side effects** even when the response JSON violates the schema. Do not automatically re-POST merely because Jackson failed to deserialize: use operation IDs, idempotency keys, and status lookup/reconciliation when needed.

### 16.1. Anti-pattern: default fallback on every error

```java
// DO NOT DO THIS: swallows all errors and creates a fake customer.
try {
    return fetchCustomer();
} catch (Exception ignored) {
    return new CustomerResponse("unknown", null);
}
```

This code conflates timeouts, 401, 503, invalid JSON, and missing IDs. If downstream uses the customer for authorization or billing, fabricated data causes serious defects. Return distinct outcomes such as `SUCCESS`, `NOT_FOUND`, `AUTH_ERROR`, `TRANSIENT_FAILURE`, `CONTRACT_VIOLATION` and handle each per business rules.

## 17. Security When Mapping Untrusted JSON

A JSON deserializer is not an authorization engine. Safeguards to uphold:

1. **Allowlist input fields:** request DTOs expose only caller-writable fields; never bind directly into persistence entities holding `role`, `balance`, or `tenantId`.
2. **Fail closed on identity:** missing or null `tenant_id`, `user_id`, or `permissions` must never fall back to a broad default tenant or principal.
3. **Verify response scope:** an HTTP 200 with valid JSON must still belong to the exact tenant/principal the request was authorized to read.
4. **Check duplicate keys/aliases:** prevent two components from interpreting the same payload oppositely.
5. **Do not enable unrestricted polymorphic default typing:** use subtype allowlists if the contract requires polymorphism.
6. **Block oversized or overly deep bodies:** bound bytes, nesting depth, item counts, string lengths, and total processing budget.
7. **Redact logs:** never log Authorization, cookies, refresh tokens, PII, or sensitive raw JSON on mapping errors.
8. **Enforce target host/audience:** valid JSON never replaces TLS, SSRF guards, or redirect policies.
9. **Unknown fields holding sensitive data:** a field unused by your DTO may still carry secrets; never dump raw responses just for debugging.
10. **Do not relax syntax unconditionally:** comments, trailing commas, and duplicate field names require explicit policy if a provider emits non-standard JSON.

### 17.1. Business defaults differ from authentication defaults

When `nickname` is missing, the UI can display "Unset". Yet a missing `tenantId` cannot default to "first tenant" or "public" if doing so alters access control. **Defaults must be decided per field semantics**, never via a blanket `null -> default` rule across the DTO.

## 18. Testing Each State Explicitly, Not Just Error-Free Deserialization

### 18.1. Unit test: missing vs. explicit null

```java
import static org.junit.jupiter.api.Assertions.*;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

class JsonPresenceTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void distinguishesMissingFromExplicitNull() throws Exception {
        JsonNode missing = mapper.readTree("{}");
        JsonNode explicitNull =
                mapper.readTree("{\"nickname\":null}");
        JsonNode value =
                mapper.readTree("{\"nickname\":\"An\"}");

        assertFalse(missing.has("nickname"));
        assertNull(missing.get("nickname"));

        assertTrue(explicitNull.has("nickname"));
        assertTrue(explicitNull.get("nickname").isNull());
        assertFalse(explicitNull.hasNonNull("nickname"));

        assertTrue(value.hasNonNull("nickname"));
        assertEquals("An", value.get("nickname").textValue());
    }
}
```

### 18.2. Unit test: tolerant vs. strict unknown fields

```java
import static org.junit.jupiter.api.Assertions.*;
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.exc.UnrecognizedPropertyException;
import org.junit.jupiter.api.Test;

class UnknownFieldTest {

    @JsonIgnoreProperties(ignoreUnknown = true)
    record TolerantCustomer(String customerId) {}

    record StrictCustomer(String customerId) {}

    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void tolerantReaderAcceptsNewField() throws Exception {
        TolerantCustomer c = mapper.readValue(
                "{\"customerId\":\"cus-17\",\"futureField\":1}",
                TolerantCustomer.class);
        assertEquals("cus-17", c.customerId());
    }

    @Test
    void strictReaderRejectsNewField() {
        var reader = mapper.readerFor(StrictCustomer.class)
                .with(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

        assertThrows(UnrecognizedPropertyException.class, () ->
                reader.readValue(
                        "{\"customerId\":\"cus-17\",\"futureField\":1}"));
    }
}
```

This test creates a strict reader explicitly rather than guessing the defaults of a Spring Boot production ObjectMapper. If an API guarantees optional extensibility, do not force all clients to reject new fields without a business justification.

### 18.3. Testing alias migration and canonical serialization

Legacy payload:

```json
{"customer_id":"cus-17","displayName":"An"}
```

Assert:

- The DTO receives the display name via `@JsonAlias`.
- On serialization, the canonical name is `display_name`, not the legacy alias.
- If both `display_name` and `displayName` appear with differing values, the custom conflict policy rejects the payload rather than relying on last-wins.
- When the server drops required `customer_id` and sends only `customer_key`, validation detects the missing ID.

### 18.4. Testing JSON Merge Patch

| Patch | Prior state | Expected outcome |
|---|---|---|
| `{}` | nickname = "Annie" | Unchanged |
| `{"nickname":null}` | nickname = "Annie" | Remove member if policy permits |
| `{"nickname":"An"}` | nickname = "Annie" | Change to "An" |
| `{"nickname":""}` | nickname = "Annie" | Empty string is a present value; may be rejected by domain |
| `{"tags":[]}` | tags = ["vip"] | Replace with empty array |
| `{"address":{"city":"Hue"}}` | address has city and postal | Change only city, keep postal |
| `{"address":null}` | address is an object | Remove address if allowed |
| `{"limit":null}` | limit required/non-null | Validation error |
| `{"tenant_id":"other"}` | Caller belongs to current tenant | Reject unauthorized field update |
| `{"nickname":false}` | nickname type string | Type error; do not silently coerce |

Assert database state, version/ETag, audit trail, and return values. HTTP 200 alone does not prove the server applied PATCH with the right semantics.

### 18.5. Integration tests through a real HTTP client

Use WireMock, MockWebServer, or a controllable local test server, and exercise your **actual configured RestClient/WebClient**:

1. HTTP 200 + snake_case JSON: fields populate the DTO accurately.
2. Additional unknown optional field: tolerant/strict behavior matches policy.
3. Missing required `customer_id`: contract violation.
4. `customer_id: null`: rejected distinctly from missing when differentiation is needed.
5. `customer_id` is a number/array: type error rather than silent cast.
6. HTTP 204, HTTP 200 empty body, and HTTP 200 JSON literal null: handled as three distinct cases.
7. HTTP 404 with error JSON: not mapped as a success DTO.
8. Response exceeding byte cap or truncated JSON: body/connection cleaned up, no OOM.
9. HTTP 429/503 followed by recovery: retried within deadline; never retried on unknown fields.
10. Two clients or tenants with different mapper policies: no shared mutable global config mutated across threads.
11. Redirect to wrong host: Authorization never leaked; JSON parsing never substitutes for SSRF policy.
12. New enum/record version: unknown enum state handled fail-safely.

### 18.6. Quick test matrix

| Scenario | What to verify |
|---|---|
| camelCase vs. snake_case | Correct mapping or clear error |
| `ID` vs. `id` | Not equated when contract is case-sensitive |
| Unknown root/nested field | Tolerant ignore or strict reject in exact scope |
| Required field missing | No silent default |
| Required field explicit null | No silent acceptance if non-null |
| Optional field missing/null | Distinguished when business requires |
| Empty string/list, zero, false | Not confused with missing |
| Old and new aliases both present | Conflict detected if policy demands |
| Unknown enum value | Controlled UNKNOWN default or rejection |
| Duplicate member name | Rejected if security-sensitive |
| Oversized number, string for number | No precision loss/overflow |
| HTTP 204 vs. literal null body | Classified per contract |
| Nested/array PATCH | Matches media type/RFC/domain |
| Truncated body/invalid JSON | Error + cleanup, never returns partial DTO |
| Multi-tenant response | Never picks a broad default tenant |

## 19. Hands-On Lab: Customer API Changes Naming and Nullability

**Context:** Order Service calls Customer API via Spring RestClient and WebClient. API v1 uses camelCase; API v2 uses snake_case and adds `risk_score`. `customer_id` is required and non-null; `nickname` is optional and clearable via JSON Merge Patch. `credit_limit_minor` is a non-negative integer. During rolling deployments, responses from either version may arrive.

**Requirements:**

1. Build a contract table: canonical name, alias, type, required, nullable, range, and missing/null semantics in GET/POST/PATCH.
2. Create `CustomerResponse` with `@JsonProperty` or `@JsonNaming` and `@JsonAlias` for old names without masking missing required fields.
3. Choose an unknown-field policy: responses allow extensions if specified by contract; inbound inputs enforce allowlists/validation.
4. Use `JsonNode` to check `customer_id` presence, type, and non-blankness before converting to a domain object.
5. Design a PATCH command distinguishing `nickname` missing/null/string, and `tags:[]` vs. null.
6. Validate `credit_limit_minor >= 0`, enum states, currency, and tenant where applicable.
7. Classify HTTP 200 object, 200 null, 204, 404, 422, 429, 503, and malformed JSON.
8. Configure RestClient/WebClient with TLS, proper token audience, deadlines, response byte cap, and locked codecs/mappers.
9. Avoid logging PII/tokens in raw JSON; emit contract-violation metrics with low-cardinality labels.
10. Write contract tests for old/new naming, aliases, unknowns, missing/null, new enums, and truncated bodies.
11. For PATCH, use ETag/If-Match or resource versions to avoid overwriting concurrent updates when upstream supports it.
12. Rehearse rollout: server adds fields, client adds aliases, then deprecate old names via versioning.

**Acceptance criteria:** Client never confuses missing with explicit null; required fields never silently turn into defaults; alias migration is tested; unknown-field policy is explicit; HTTP and JSON contract errors are classified; no data corruption or duplicate side effects on retry.

## 20. Common Mistakes

- **"JSON field naming is just style."** False: wire property names are part of the API contract.
- **"Java camelCase automatically reads snake_case."** Only when mappers/annotations/aliases are configured.
- **"Putting ignoreUnknown on every DTO makes the API forward-compatible."** It can mask a renamed required field.
- **"FAIL_ON_UNKNOWN_PROPERTIES is always good."** It can break compatibility when the server adds permitted optional fields.
- **"@JsonAlias outputs both old and new names on serialization."** False: aliases apply to deserialization.
- **"With conflicting aliases, the mapper picks the right one."** There is no such guarantee.
- **"A Java null String proves JSON had explicit null."** The field may have been missing or mis-mapped.
- **"quantity=0 means the field was not sent."** 0 is a present value.
- **"Empty string, empty array, and null are the same."** They differ syntactically and semantically.
- **"Optional<String> always captures missing/null/value."** It can collapse missing and explicit null.
- **"@JsonProperty(required=true) replaces JSON Schema."** Separate validation is still needed.
- **"@NotNull runs automatically inside ObjectMapper.readValue."** False: Bean Validation integration is required.
- **"@JsonSetter(nulls=SKIP) is always safe for PATCH."** Wrong when null means remove/clear.
- **"Both PATCH and PUT ignore omitted fields."** You must follow the media type and contract.
- **"JSON Merge Patch null stores JSON null."** Under Merge Patch, null requests removing the member.
- **"204 is the same as 200 with null body."** Status and representation differ.
- **"An unknown enum value is an unknown field."** The field name is known; the value is new.
- **"Coercing string to number means the contract did not change."** It can mask a breaking change.
- **"If response JSON fails to decode, retry the POST."** The server may already have executed side effects.
- **"Mutate the global ObjectMapper at runtime per request."** Shared configuration mutation causes races.
- **"If tenant_id is null, pick the default tenant."** Can cause data leaks and privilege escalation.
- **"Testing HTTP 200 is enough."** Assert naming, types, requiredness, nullability, values, and domain invariants.

## 21. Summary and Self-Check Questions

A JSON contract is more than DTO structure. It requires **canonical field names**, policies for new fields, required/optional rules, nullable/non-null rules, and clear semantics for missing/null/empty/default across every HTTP operation.

Jackson supports `@JsonProperty`, `@JsonNaming`, `@JsonAlias`, `JsonNode`, and deserialization features. Yet annotations do not replace schema validation, business authorization, or response status checks. With RestClient, WebClient, and JDK HttpClient, bound response bodies, classify errors, and validate data before using it.

**Self-check questions:**

1. Why are `customerId` and `customer_id` two distinct JSON property names? When should you use `@JsonProperty` instead of `@JsonNaming`?
2. How does `@JsonAlias` support field renames? What happens if both old and new names appear with different values?
3. Why can `@JsonIgnoreProperties(ignoreUnknown=true)` both aid compatibility and hide breaking changes?
4. What does `JsonNode.has("nickname")` return when the body contains `"nickname":null`? How do `get` and `path` differ?
5. Why can JSON `{}` and `{"nickname":null}` produce the same record with `nickname == null`?
6. How do `@NotNull` and `@JsonProperty(required=true)` differ? When is Bean Validation triggered?
7. In Merge Patch, how does `{"nickname":null}` differ from `{}` and `{"tags":[]}`?
8. How do HTTP 204, HTTP 200 empty body, and HTTP 200 literal null differ?
9. Are new enum values handled by ignoreUnknown? If mapped to UNKNOWN, may it be treated as ACTIVE?
10. If a POST succeeds on the server yet returns invalid schema JSON, why should it not be retried automatically?
11. Does Jackson detect when `amount_minor` switches from cents to VND while remaining a JSON number?
12. Which fields must reject missing/null rather than applying a business default for security reasons?
