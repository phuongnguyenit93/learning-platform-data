# Distinguishing Absent Fields from Null Values

In contract testing, the two JSON payloads below **do not share the same structural meaning**:

```json
{"userId":"U-17"}
```

```json
{"userId":"U-17","displayName":null}
```

In the first JSON, the key `displayName` **does not exist** (*absent/missing*). In the second JSON, that key **exists** yet its value is JSON `null` (*explicit null*). A third case is also distinct: `"displayName": ""` is an empty string, neither a missing field nor `null`.

This difference can determine how a Java/Spring consumer handles data: keep the existing value, clear the value, render an "unspecified" label, or treat the response as a contract violation. If the producer or provider service changes serialization behavior while tests only compare values mapped into Java, integration bugs can pass through the pipeline even with green tests on both services.

In the contract testing module using Pact, Pact Broker, and Spring Cloud Contract, this lesson focuses on **Pact matching rules for absent vs. explicit null**, how to observe them at the JSON/HTTP layer, limits of response comparison, and how to combine provider/consumer tests to catch incompatible changes.

## 1. Understanding the three states of a JSON field

Consider the `displayName` property in the response to `GET /api/users/U-17`:

| State | Example JSON | JSON Interpretation |
|---|---|---|
| **Absent** | `{"userId":"U-17"}` | Object has no `displayName` key |
| **Present and null (explicit null)** | `{"userId":"U-17","displayName":null}` | Object has `displayName` key; its value is JSON `null` |
| **Present with value** | `{"userId":"U-17","displayName":"An"}` | Object has key; value is string `"An"` |

An empty string `""` is a **valid string value**, just as `0` is a number, `false` is a boolean, `[]` is an empty array, and `{}` is an empty object. These values should not be equated with `null` or absent.

Some systems adopt conventions:

- Absent: no information or field not provided.
- Null: field provided, yet value is unset or cleared.
- Actual value: definite information present.

**This is only an example business convention, not a default rule of JSON.** JSON itself only represents structure and values. The API contract must explain the exact meaning of absent and null in each scenario.

### Why do the two states easily get collapsed?

In Java, both a missing JSON field and a JSON field carrying `null` often become `null` after deserializing into a POJO with a reference-type property. For example:

```java
public record UserResponse(String userId, String displayName) {}
```

Depending on Jackson settings, both JSON payloads below can produce a `UserResponse` with `displayName() == null`:

```json
{"userId":"U-17"}
```

```json
{"userId":"U-17","displayName":null}
```

If the consumer tests only the deserialized record, it cannot observe the difference on the wire. **Contract testing must place critical expectations on the actual wire format**, before serializers/deserializers discard information.

## 2. Four requirement combinations for presence and nullability

Two questions must be answered **independently**:

1. **Is the field required to appear in the object?** (*required/presence*)
2. When the field appears, **is it allowed to be null?** (*nullable*)

Combining the two axes yields four designs:

| Presence | Nullability | Valid | Invalid |
|---|---|---|---|
| Required | Non-null | `{"name":"An"}` | `{}` or `{"name":null}` |
| Required | Nullable | `{"name":"An"}` or `{"name":null}` | `{}` |
| Optional | Non-null when present | `{}` or `{"name":"An"}` | `{"name":null}` |
| Optional | Nullable | `{}`, `{"name":null}`, or `{"name":"An"}` | Cannot fail solely due to presence/nullability |

The terms **optional** and **nullable** are not synonyms: *optional* concerns permission to omit the key; *nullable* concerns permission to assign null when the key is present.

Example JSON Schema expressing a `name` field that is **required and nullable**:

```json
{
  "type": "object",
  "properties": {
    "name": {
      "type": ["string", "null"]
    }
  },
  "required": ["name"]
}
```

Removing `name` from the `required` array makes the field optional; keeping `required` while allowing only `"type": "string"` makes it required and non-nullable. This illustrates **two independent axes**; Pact has its own matching mechanisms and does not automatically infer full JSON Schema semantics from this example.

## 3. A very real integration-breaking scenario

`profile-service` exposes:

```http
GET /api/users/U-17 HTTP/1.1
Accept: application/json
```

Initially it always returns the `displayName` key. When no display name is set yet, the response is:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "userId": "U-17",
  "displayName": null
}
```

`portal-service` (consumer) relies on the key's presence to know the provider returned the display-name check result; when the value is `null`, it renders "Display name not set".

A developer on profile-service adds a Jackson setting to omit `null` properties during serialization. After the change, the response becomes:

```json
{"userId":"U-17"}
```

Both responses may deserialize into the exact same `UserResponse` in certain Java setups. Even so, **portal-service's contract can break** because the consumer distinguishes "field missing" from "field present but unset".

The reverse direction is also dangerous. If the consumer requires a **field to be absent** (for instance, to indicate lack of permission to view a property), the provider accidentally sending `"internalNote": null` can still violate the communication rule, even when the value contains no secret data.

The key is determining **which state the consumer needs** and selecting tests capable of observing that exact state.

## 4. How Pact matches an explicit null value

Pact for HTTP describes an interaction between consumer and provider, including request and response. For JSON responses, **putting a null-valued field into a Pact example** is a different requirement from omitting that field.

Suppose portal-service truly requires a response with `displayName: null` when a user has not set a name. With Pact JVM DSL, we can describe the interaction (condensed example):

```java
@Pact(consumer = "portal-service", provider = "profile-service")
public RequestResponsePact unknownDisplayName(
        PactDslWithProvider builder) {

    return builder
        .given("user U-17 exists without a display name")
        .uponReceiving("read profile for U-17")
        .path("/api/users/U-17")
        .method("GET")
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("userId", "U-17")
            .nullValue("displayName"))
        .toPact();
}
```

This snippet illustrates **declaring an interaction**; a full consumer test needs the Pact JUnit extension, mock server, and calling the application's real HTTP client against the mock server. Exact API/annotation details vary by the Pact JVM version in use.

The meaning of `nullValue("displayName")` is an example body containing **property `displayName` with JSON null**. It is neither a "match any value" matcher nor a way to write an "optional field". In standard JSON response checking, it sets an explicit expectation: the field is present with value `null`.

Consequences:

| Real Provider Response | Pact Expectation Having `"displayName": null` | Field Conclusion |
|---|---|---|
| `{"userId":"U-17","displayName":null}` | Key present, value null | Matches null condition |
| `{"userId":"U-17"}` | Key missing | Does not match |
| `{"userId":"U-17","displayName":"An"}` | Has string | Does not match |
| `{"userId":"U-17","displayName":""}` | Has empty string | Does not match |

These conclusions apply specifically to `displayName`; a full interaction must also satisfy request, status, headers, other fields, and corresponding matching rules.

### When requiring a string instead of null

If the business case requires display name to have a string value, a string-type matcher can be used such as:

```java
new PactDslJsonBody()
    .stringValue("userId", "U-17")
    .stringType("displayName", "An");
```

`stringType` checks that the field conforms to string type; it **does not** mean accepting JSON `null`. If the consumer only supports a specific set of values or requires a non-empty string, a type matcher alone may be insufficient; specific rules or business tests are needed.

### What if both string and null must be accepted?

Do not assume every Pact DSL has an "optional field" option behaving identically across every version and interaction kind. **Matcher composition and optional/null representation capabilities depend on the Pact specification and library in use.**

A clear design describes the **states the provider is allowed to return** in the API contract and corresponding tests, verifying each branch the consumer actually handles. If using a matcher supporting multiple types or optionality in a specific Pact version, confirm that matcher's behavior in both consumer tests and provider verification. Do not substitute `stringType` and assume `null` will be accepted.

## 5. Most common misconception: omitting a field in a Pact response does not mean "must be absent"

Suppose we write an interaction with body:

```java
.body(new PactDslJsonBody()
    .stringValue("userId", "U-17"))
```

The contract's example body does not contain `displayName`. That **does not automatically state**: "the provider is forbidden from returning property `displayName`".

Under Pact's usual principle for **response** checking, the consumer only constrains the parts it declares it needs; extra fields on the provider side are generally accepted. This is intentional so providers can add data without breaking consumers that do not use it. Hence, a provider returning:

```json
{
  "userId": "U-17",
  "displayName": null
}
```

can still **pass** an interaction expecting only `userId`, depending on matching rules and version/configuration. Keep this in mind:

> **Not declaring a field in a Pact response usually means the consumer places no requirement on that field; it is not a negative assertion that "the field must not exist".**

Pact treats request and response matching asymmetrically: requests from the consumer are usually verified more strictly because the provider needs to know what the consumer will send; responses are usually tolerant of extra fields. Do not extrapolate the behavior of a request matcher to a response or vice versa. In any concrete case, rely on the matching rules of the Pact version in use.

### When absence is a real requirement

For example, the API specifies: in responses for role `viewer`, property `sensitiveComment` **must not be present** even if its value is null. Simply omitting this field in the Pact response is not an adequate guardrail.

In that case, add a **provider-side test** checking the real serialized JSON via a *key does not exist* check. Contract tests still check fields the consumer needs; the provider-side test adds the negative rule not strictly expressed by standard Pact response matching.

A Spring MockMvc + Jackson example:

```java
@Test
void viewerResponseMustOmitSensitiveComment() throws Exception {
    MvcResult result = mockMvc.perform(
            get("/api/users/U-17")
                .accept(MediaType.APPLICATION_JSON)
                .with(user("viewer-17").roles("VIEWER")))
        .andExpect(status().isOk())
        .andReturn();

    JsonNode body = objectMapper.readTree(
        result.getResponse().getContentAsString());

    assertFalse(body.has("sensitiveComment"));
}
```

This example assumes the project has configured Spring Security test support, `MockMvc`, `ObjectMapper`, and static imports. The purpose is illustrating a check after Spring serializes JSON. `assertFalse(body.has("sensitiveComment"))` fails if the property appears with **any value**, including JSON null.

Do not replace the assertion with `body.get("sensitiveComment") == null` without understanding Jackson's distinction: calling `get` returns Java `null` when **the key is missing**, yet returns `NullNode` when **the key exists with JSON null**.

## 6. Distinguishing precisely with Jackson in Java/Spring

Jackson provides methods to observe presence at the JSON tree layer before data is mapped into POJOs.

```java
ObjectMapper mapper = new ObjectMapper();

JsonNode missing = mapper.readTree(
    "{\"userId\":\"U-17\"}");

JsonNode explicitNull = mapper.readTree(
    "{\"userId\":\"U-17\",\"displayName\":null}");

JsonNode actualValue = mapper.readTree(
    "{\"userId\":\"U-17\",\"displayName\":\"An\"}");

assertFalse(missing.has("displayName"));
assertTrue(explicitNull.has("displayName"));
assertTrue(explicitNull.get("displayName").isNull());
assertTrue(actualValue.hasNonNull("displayName"));
assertTrue(actualValue.get("displayName").isTextual());
```

Easily confused methods:

| Expression | Missing Key | Key = null | Key = `"An"` |
|---|---:|---:|---:|
| `node.has("displayName")` | `false` | `true` | `true` |
| `node.hasNonNull("displayName")` | `false` | `false` | `true` |
| `node.get("displayName") == null` | `true` | `false` | `false` |
| `node.path("displayName").isMissingNode()` | `true` | `false` | `false` |
| `node.path("displayName").isNull()` | `false` | `true` | `false` |

Notes:

- `hasNonNull` does not distinguish absent from explicit null because both return `false`.
- `path` avoids returning Java `null` for missing keys, returning `MissingNode` instead.
- `get` and `path` inspect the **node at the current position**; when checking nested paths, distinguish absent parent, null parent, and absent leaf.
- With `Map<String,Object>`, `map.get("displayName") == null` also fails to distinguish a missing key from a null-valued key; use `map.containsKey("displayName")`.

### Nested object example

The following two JSON payloads differ:

```json
{"profile":null}
```

```json
{"profile":{}}
```

In the first example, property `profile` is present with value null; in the second, `profile` is an empty object. For path `/profile/displayName`, both lack a leaf value, yet for different reasons. If the contract requires `profile` to be an object, tests must check the parent before checking the leaf.

## 7. Serialization can turn null into absent

This is a common source of bugs when using Jackson in Spring Boot.

```java
@JsonInclude(JsonInclude.Include.NON_NULL)
public record UserResponse(
    String userId,
    String displayName
) {}
```

For a record with `displayName == null`, `NON_NULL` typically causes Jackson to **omit key `displayName`** from JSON. Without null-exclusion mode, another serializer configuration may output the field with `null`. Actual output depends on field/class annotations, global ObjectMapper configuration, and custom serializers.

Two wire outputs:

```json
{"userId":"U-17"}
```

```json
{"userId":"U-17","displayName":null}
```

The difference lies in the **actual JSON**, and cannot be reliably deduced from the Java object alone.

Settings to watch:

- `JsonInclude.Include.NON_NULL`: can omit properties holding Java `null` from output.
- `JsonInclude.Include.NON_ABSENT`: also affects wrappers/absent representations such as `Optional.empty()` when the corresponding module is configured.
- `JsonInclude.Include.NON_EMPTY`: can additionally omit "empty" values depending on data type and configuration.
- Jackson modules, naming strategies, getter/field annotations, and custom serializers: can alter the actual output shape.

Do not alter the global `ObjectMapper` just to turn one contract test green without checking impacts on other APIs. If the wire contract mandates explicit null presence, adjust boundary DTOs/annotations or appropriate serialization policies; provider tests must verify actual output.

### Provider test example

If the API requires field `displayName` to be **present and null** when the user has not set a name:

```java
@Test
void missingDisplayNameIsRepresentedAsExplicitNull() throws Exception {
    MvcResult result = mockMvc.perform(
            get("/api/users/U-17")
                .accept(MediaType.APPLICATION_JSON))
        .andExpect(status().isOk())
        .andReturn();

    JsonNode body = objectMapper.readTree(
        result.getResponse().getContentAsString());

    assertTrue(body.has("displayName"));
    assertTrue(body.get("displayName").isNull());
}
```

Writing only `assertNull(dto.displayName())` after deserialization can pass for **both** absent and explicit null, failing to protect the presence contract.

## 8. On requests, absent and null can be two distinct commands

For partial-update APIs, the difference can directly affect data.

Consider a display-name update endpoint following **JSON Merge Patch** (RFC 7396), with `Content-Type: application/merge-patch+json`:

**Property omitted: keep existing value.**

```http
PATCH /api/users/U-17 HTTP/1.1
Content-Type: application/merge-patch+json

{}
```

**Property sent as JSON null: delete corresponding property per merge patch semantics.**

```http
PATCH /api/users/U-17 HTTP/1.1
Content-Type: application/merge-patch+json

{"displayName":null}
```

**String sent: update to new value.**

```http
PATCH /api/users/U-17 HTTP/1.1
Content-Type: application/merge-patch+json

{"displayName":"An"}
```

This is the **JSON Merge Patch convention**: `null` in a patch deletes the target member per JSON Merge Patch structure; it is not a universal command for every `PATCH` endpoint or every JSON-accepting API. If an API uses `application/json` with its own definition, the meaning of absent/null must be documented in that API's contract. JSON Patch (RFC 6902) uses operations like `add`/`remove`/`replace` and has different semantics.

### Common Java pitfall

Suppose the DTO is:

```java
public record UpdateUserRequest(String displayName) {}
```

If the JSON request is `{}` or `{"displayName":null}`, `displayName()` may be Java `null` in both cases. A handler checking only the record cannot tell whether the client wants to *keep* or *delete*.

To preserve all three states, handle them at the `JsonNode` layer:

```java
public void applyDisplayNamePatch(JsonNode patch, User user) {
    if (!patch.has("displayName")) {
        return; // key missing: keep as is
    }

    JsonNode value = patch.get("displayName");
    if (value.isNull()) {
        user.clearDisplayName(); // null: clear
    } else if (value.isTextual()) {
        user.setDisplayName(value.asText()); // string: set new value
    } else {
        throw new IllegalArgumentException(
            "displayName must be a string or null");
    }
}
```

This illustrates handling one field under a specified patch policy; real endpoints also need authentication, validation, error mapping, persistence, and access control. For large DTOs, three-state wrappers (such as `JsonNullable` when the appropriate library is configured) can preserve the difference between *undefined* and *explicit null*, provided serialization/deserialization of that wrapper is tested in the specific system.

### What should contract tests cover?

If the consumer uses all three branches, create separate interactions/tests:

| Request Sent by Consumer | Expected Meaning | What to Verify |
|---|---|---|
| `{}` | Do not update name | Wire request does not contain `displayName` |
| `{"displayName":null}` | Delete name | Wire request has key and JSON null |
| `{"displayName":"An"}` | Set name `An` | Wire request has string |

In consumer Pact tests, the real client is invoked against the mock server and the request is checked against the interaction. Request matching can be stricter than response matching, yet **do not assume a matcher with body `{}` guarantees all business details of "no update"**: provider-side tests must still verify the handler preserves data when the key is missing and clears it when the key is null.

## 9. Pact scenarios prone to false confidence

### 9.1. Using a data type in place of present/nullable conditions

An interaction expecting:

```java
new PactDslJsonBody().stringType("displayName", "An")
```

states that the response has a field matching string type; it does not test the null-field branch at all. Conversely, an interaction using `nullValue` tests explicit null, not the string case. If the API allows both branches depending on state, design enough meaningful scenarios rather than hoping one example protects everything.

### 9.2. Treating null as a wildcard

A common mistake is writing an example body with `"displayName": null` thinking it permits any type, including omitting the key. Null is a concrete JSON value. Pact's default matchers and null representation must be understood accurately: **null does not automatically become "anything"**.

### 9.3. Assuming "omitted from pact" tests absence

For Pact responses, fields outside the contract are typically accepted. Hence, omitting a key from the expected body is not a reliable negative assertion. When **a key must strictly not exist**, check presence on the real serialized provider JSON response or use an appropriate validator/schema while keeping Pact to verify consumer interactions.

### 9.4. Checking DB null and concluding response contains JSON null

Database state, in-memory objects, and wire JSON are three separate layers. A DB column equal to SQL NULL does not prove the HTTP response will carry `"field": null`; Jackson may drop the key. In Pact provider verification, let tests pass through the real serialization path or build responses closely matching runtime to catch bugs.

### 9.5. Loosening matchers just to turn tests green

If the contract genuinely requires `displayName` null yet the provider omits the key, editing the contract to remove the field can make provider verification green due to flexible response matching. That **changes the constraint** rather than fixing provider behavior. Remove the requirement only when the consumer truly no longer depends on presence and the change is agreed upon.

## 10. Message contracts also have absent and null

This issue is not HTTP-only. With Kafka events, for instance:

```json
{
  "eventType": "UserUpdated",
  "userId": "U-17",
  "changes": {}
}
```

differs from:

```json
{
  "eventType": "UserUpdated",
  "userId": "U-17",
  "changes": {
    "displayName": null
  }
}
```

If the consumer interprets `changes` as the set of modified fields, the absence of `displayName` can mean "no name change"; `null` can mean "name was cleared". This is an **event schema** convention that must be explicitly published and verified. Producer tests checking only that "a message was published" are not enough.

With Pact message contracts:

- The consumer declares payload/metadata elements it needs from the producer.
- Producer/provider verification must verify the actually produced message satisfies the contract.
- For **explicit null** requirements, declare null explicitly in the expected payload.
- For **strictly absent field** requirements, do not assume omitting the field from the Pact payload suffices for negative testing; add producer tests inspecting real JSON and event conditions.
- Testing against a real broker remains necessary when topics, keys, headers, partitions, retries, or delivery ordering are part of system behavior.

If the system uses Avro, Protobuf, or JSON Schema, rules for "optional field", "nullable", defaults, and missing values differ across schema formats. Do not impose raw JSON rules onto every wire encoding. When producers/consumers run different versions concurrently, verify both schema compatibility **and** event business semantics.

## 11. Designing isolated provider states and test cases

For `GET /api/users/{id}`, define states reflecting real data:

| Provider State | JSON Provider Must Emit | Consumer Expectation |
|---|---|---|
| `user exists with a display name` | `"displayName":"An"` | Render real name |
| `user exists with an unknown display name` | `"displayName":null` | Render "Name not set" |
| `viewer must not receive sensitiveComment` | No `sensitiveComment` key | No leaked field; checked by separate provider test |

Provider tests should prepare data for each state and verify the **real HTTP response**. Avoid pre-existing unstable fixtures or test-execution-order dependencies, because a null value dropped by Jackson might only surface in the no-name state.

Separation of responsibilities:

```mermaid
flowchart TD
  A["Consumer Pact test: expresses meaningful requirements"]
  B["Pact file / Pact Broker"]
  C["Provider verification: status, body, and matching rules"]
  D["Supplementary provider test: key must truly be absent"]
  E["CI/CD: evaluates results by version"]
  A --> B --> C --> E
  D --> E
```

In Pact Broker, pacts are published with consumer versions; verification results are tied to provider versions. Deployment checks (e.g., `can-i-deploy`) are valid only when both sides record exact versions and deployed states. Supplementary provider tests for absence must be wired into the provider's quality pipeline so passing Pact checks do not obscure negative rules.

## 12. Checklist before finalizing a matching rule

When encountering a field that may be missing or null, ask in order:

1. **Is the field required to appear?** Do not confuse this with whether the field must be non-null.
2. **If present, is null valid?** Does it differ from empty string, empty array, 0, or false?
3. **How does the consumer use this state?** Display, update, delete, keep unchanged, or error?
4. **Do Pact matchers express the exact needed condition?** `nullValue` expresses explicit null; `stringType` expresses string type; omission in responses does not by default express mandatory absence.
5. **Have you inspected wire JSON?** Read the JSON tree/HTTP payload instead of only the deserialized DTO.
6. **Does Jackson have settings omitting null/empty?** Check annotations and serializers on the provider.
7. **Is there a scenario needing a negative check?** Use provider tests ensuring the key does not exist if that is mandatory.
8. **Are provider states designed for each branch?** Data must be isolated and repeatable.
9. **Does an absent ↔ null change affect old consumers?** If so, treat it as a potential breaking change and verify contracts across active versions.
10. **Did the pipeline run and record verification by version?** A Pact file existing without provider verification does not prove compatibility.

## 13. Practice exercise

Suppose `profile-service`'s API specifies:

- For user `U-17` without a name: response must contain `"displayName": null`.
- For user `U-18` with a name: response contains a string.
- When user `viewer` accesses, `privateComment` must never appear in the response.

You receive three responses:

**A**

```json
{"userId":"U-17"}
```

**B**

```json
{"userId":"U-18","displayName":"An"}
```

**C**

```json
{"userId":"U-17","displayName":null,"privateComment":null}
```

**Question 1.** Does Response A satisfy U-17's contract?

No. The API requires `displayName` to be **present** with value null, whereas A lacks the key. A Java DTO might still yield `displayName == null`, so check real JSON or a Pact interaction requiring null.

**Question 2.** Which Pact matcher should Response B use for `displayName`?

If only string type is needed, `stringType` with a sample value can be used. If empty strings are invalid or format rules exist, add supplementary checks; a plain type matcher does not fully express those constraints.

**Question 3.** Does Response C violate the viewer requirement? If the Pact response contract simply omits `privateComment`, will Pact definitely catch it?

C violates it because the `privateComment` key still exists, even though its value is null. Standard Pact response matching usually accepts extra fields, so do not rely on omitting the key from the expected body. A provider test checking `!root.has("privateComment")` on real JSON is needed.

**Question 4.** Someone proposes adding global `@JsonInclude(NON_NULL)` to solve C. Is that safe?

Insufficient grounds. That setting may remove null `privateComment`, but it will also turn U-17's null `displayName` into **absent**, creating a new bug against U-17's mandatory requirement. Design DTOs/serializers according to each field's contract, test authorization without relying solely on null values, and test all three states.

## Conclusion

**Absent means no key; explicit null means the key exists with JSON null value.** These are two distinct conditions and sometimes carry completely different business meanings. In Pact, declaring a null field protects explicit null requirements. However, **omitting a field from the expected response body is usually not an assertion that the provider cannot return that field**, because Pact response matching typically accepts extra data.

For reliable compatibility evidence, combine Pact consumer/provider verification with post-serialization JSON checks via Jackson or appropriate provider tests when absence is mandatory. Manage interactions by provider state, tie contracts and verification results to versions in Pact Broker, and treat absent ↔ null changes as potentially integration-breaking whenever consumers depend on the distinction.
