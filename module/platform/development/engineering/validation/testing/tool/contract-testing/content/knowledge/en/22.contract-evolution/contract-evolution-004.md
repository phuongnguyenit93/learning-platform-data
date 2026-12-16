# Changing Field Requiredness, Default Values, or Nullability

A small change in JSON structure can break integration between two services even if the endpoint keeps the same URL and HTTP status. Changing a field from required to optional, adding a default value, or allowing `null` all affect how consumers send data, how providers interpret requests, and how consumers read responses.

When evolving a contract, separate three questions:

1. **Is the field required to be present?** Is omitting the property from JSON accepted?
2. **If the field is absent, what value is applied?** Is there a default on the consumer, provider, or both?
3. **If the field is present with `null`, how does the system handle it?** Is null accepted, rejected, or treated as omitted?

The three states—**has a value**, **absent**, and **present with null**—cannot be assumed equivalent by default. This lesson belongs to the **Contract Evolution** chapter in the practical Java/Spring contract testing module using Pact, Pact Broker, and Spring Cloud Contract. The goal is to evolve schemas in a controlled way, write contracts reflecting true behavior, and detect breaking changes before independently deploying services.

## 1. Three States of a JSON Field

Consider an order creation request:

```json
{
  "customerId": "cus-42",
  "quantity": 2,
  "deliveryNote": "Deliver during business hours"
}
```

Suppose `deliveryNote` is a field that may not be needed. There are at least three ways to represent it:

**Field has a value**

```json
{
  "deliveryNote": "Deliver during business hours"
}
```

**Field is absent**

```json
{}
```

**Field is present as null**

```json
{
  "deliveryNote": null
}
```

Applications can interpret these three cases differently:

| JSON form | Possible meaning | Question to settle in the contract |
|---|---|---|
| String present | Consumer provides specific instructions | Is an empty string valid? Is there a length limit? |
| Field omitted | Consumer does not provide instructions | Does the provider apply a default, ignore, or reject? |
| Null present | Consumer explicitly indicates no value, or serializer emitted null | Is null equivalent to omitting the field? |
| Explicit default value | Consumer sends a specific value such as empty string | Does it differ from the provider applying its own default? |

Do not use the word "optional" without clarifying what it means. In API documentation, "optional" typically refers to **whether the field can be absent**; "nullable" refers to **whether the field can be present with value null**. A field can be optional yet non-nullable, or required yet nullable.

## 2. Requiredness and Nullability Are Two Independent Dimensions

A field has two properties to examine:

- **Presence:** must the JSON object contain that key?
- **Nullability:** if the key appears, is its value allowed to be null?

Four combinations can be expressed:

| Presence | Nullable | Typical payloads | Interpretation |
|---|---|---|---|
| Required | No | `{"name":"Lan"}` | Key must exist with a non-null value |
| Required | Yes | `{"name":null}` or `{"name":"Lan"}` | Key must exist; null is an allowed value |
| Optional | No | `{}` or `{"name":"Lan"}` | Key may be omitted; if sent, value must be non-null |
| Optional | Yes | `{}`, `{"name":null}`, or `{"name":"Lan"}` | Key may be omitted or sent as null |

A clear schema must describe both dimensions, rather than just stating "field optional."

### JSON Schema Example

In JSON Schema, the `required` list controls presence; the data type controls null values.

```json
{
  "type": "object",
  "properties": {
    "customerId": {
      "type": "string"
    },
    "deliveryNote": {
      "type": ["string", "null"]
    }
  },
  "required": ["customerId"]
}
```

Here `customerId` is required and non-nullable. `deliveryNote` is not in `required`, so it may be absent; its type permits string or null.

In OpenAPI 3.0, nullability is typically expressed with `nullable: true` alongside `required` at the object level. OpenAPI 3.1 is based on newer JSON Schema, allowing union types like `type: ["string", "null"]`. Use the syntax appropriate for the OpenAPI version your project publishes.

**Note:** the `default` keyword in JSON Schema/OpenAPI is usually metadata describing a default value. Do not assume every validator or Jackson automatically populates that value into objects. Actual behavior must be implemented and tested in the application.

## 3. Where Do Default Values Belong?

"A field has a default" can describe several different behaviors:

1. **Consumer populates default before sending:** the JSON always contains the field, even when the user enters nothing.
2. **Provider applies default when request omits the field:** old consumers do not need to know the default value.
3. **Schema documents a default:** documentation states a suggested value, yet runtime does not automatically apply it.
4. **Database has a default:** takes effect only when the INSERT omits the column appropriately; sending SQL NULL may not trigger the default.
5. **Business layer normalizes:** the provider converts an absent field into an internal value before processing.

These locations are not equivalent. If both consumer and provider apply defaults with different values, the same request can yield two different business outcomes.

### Example: Delivery Method

Suppose a new request has a `deliveryMethod` field, and the provider wants to default it to `STANDARD` if the consumer omits it.

```json
{
  "customerId": "cus-42",
  "quantity": 2
}
```

The provider normalizes the request to:

```json
{
  "customerId": "cus-42",
  "quantity": 2,
  "deliveryMethod": "STANDARD"
}
```

If the consumer explicitly sends `deliveryMethod: "EXPRESS"`, the provider must preserve that choice. If the consumer sends `deliveryMethod: null`, decide separately: treat null like omitted, reject it, or keep null in the domain model.

A default is meaningful only when its **trigger condition** is clearly defined: absent field, null field, empty string, or all of them.

## 4. How Can Changes Be Compatible or Breaking?

There is no simple rule that "adding a field is always safe" or "optional is always backward compatible." Impact depends on communication direction and actual consumer/provider behavior.

| Change | Typical impact | What to check |
|---|---|---|
| Response: drop a required field read by consumer | Breaking change | Does the consumer require that field in Pact? |
| Request: provider starts requiring a field omitted by old consumer | Breaking change | Do old Pacts have payloads missing the field? |
| Request: provider allows omitting a previously required field | Usually widens accepted input, yet may change business behavior via default | Is the default safe and consistent? |
| Response: provider adds a new field | Usually compatible if consumer ignores unknown fields | Does the consumer have a strict parser or strict schema validation? |
| Field from non-nullable to nullable in response | Can break consumers not handling null | Do consumer DTOs, validation, and logic accept null? |
| Field from nullable to non-null in response | Can be a safe data change, yet check contracts/matchers and business meaning | Does the consumer rely on null to signify a state? |
| Default changes | Can alter behavior even though schema is unchanged | Do consumers omitting the field get different outcomes? |
| Null treated as absent | Can change request meaning | Does the consumer intentionally send null to clear a value? |
| Absent treated as null | Can alter update logic or validation | Does the API distinguish "no change" from "delete"? |

### Request and Response Directions Differ

- For **requests**, the consumer is the data sender. If the provider switches from accepting an omitted field to requiring it, old consumers may omit it and fail.
- For **responses**, the provider is the data sender. If the provider drops a field the consumer depends on, the consumer may fail parsing or get missing values.
- If the provider begins returning null on a field that previously always had a value, consumers must be checked for null handling.
- If the provider adds a response field, tolerant consumers can usually ignore it, yet strict parsers or schema validators can reject it.

Determine **who owns the change and who needs backward compatibility** before choosing a fix.

## 5. Spring Boot Example: DTOs Can Lose the Distinction Between Absent and Null

In Java, a simple DTO:

```java
public record CreateOrderRequest(
    String customerId,
    Integer quantity,
    String deliveryNote
) {}
```

With common default Jackson databind settings, if JSON omits `deliveryNote`, the record receives null. If JSON has `"deliveryNote": null`, the value is also null. Thus, this DTO can no longer distinguish the two states.

For `quantity`, using `Integer` instead of `int` allows representing the no-value state at the object level. If primitive `int` is used, Java's default is `0`, which can cause code to confuse an omitted field with the user sending `0`.

### When Do You Need to Distinguish Absent from Null?

In a profile update API:

- Omit `phoneNumber`: keep the current phone number unchanged.
- Send `"phoneNumber": null`: delete the phone number.
- Send a string: replace the phone number with the new value.

If the DTO only has `String phoneNumber`, both absent and explicit null become null; the handler cannot tell whether to keep or delete the data.

When this distinction matters, you can use `JsonNode`, a presence-tracking wrapper, a custom deserializer, or a dedicated command model. Example wrapper:

```java
public record FieldValue<T>(
    boolean present,
    T value
) {}
```

The adapter/deserializer must set `present=false` when the key is absent, and `present=true` when the key is present; if the key is present with value null, keep `present=true, value=null`. Do not merely create the wrapper in tests without integrating it into production deserialization.

## 6. Implementing Explicit Defaults in Java

A safe approach is normalizing requests at a clearly named boundary rather than relying on implicit primitive or database defaults.

```java
public record CreateOrderRequest(
    String customerId,
    Integer quantity,
    String deliveryMethod
) {
    public CreateOrderRequest normalized() {
        String method = deliveryMethod == null
            ? "STANDARD"
            : deliveryMethod;

        return new CreateOrderRequest(
            customerId,
            quantity,
            method
        );
    }
}
```

The code above treats both absent and explicit null identically if Jackson maps both to null. If the contract requires distinguishing the two states, use a presence-aware representation before calling normalization.

A service might invoke:

```java
public Order create(CreateOrderRequest request) {
    CreateOrderRequest normalized = request.normalized();

    if (normalized.customerId() == null
            || normalized.customerId().isBlank()) {
        throw new IllegalArgumentException("customerId is required");
    }

    if (normalized.quantity() == null
            || normalized.quantity() <= 0) {
        throw new IllegalArgumentException("quantity must be positive");
    }

    return orderRepository.save(
        Order.create(
            normalized.customerId(),
            normalized.quantity(),
            normalized.deliveryMethod()
        )
    );
}
```

In a real application, validation can use Jakarta Bean Validation with consistent exception mapping. The key point is that defaults reside in a testable layer with clear business meaning.

### Do Not Rely on JsonProperty defaultValue as a Runtime Mechanism

`@JsonProperty(defaultValue=...)` can provide metadata for certain tools or schema generation; Jackson databind does not by default use this attribute to populate all values during deserialization. If you need runtime defaults, implement them explicitly in constructors, factories, custom deserializers, or business normalization and write tests for them.

## 7. Validation: Requiredness Is More Than Data Type

A field typed `String` does not automatically mean it is required. A field typed `Integer` does not automatically mean it must be greater than `0`.

For example:

```java
public record CreateOrderRequest(
    @NotBlank String customerId,
    @NotNull @Positive Integer quantity,
    String deliveryNote
) {}
```

The controller must trigger validation:

```java
@PostMapping("/orders")
ResponseEntity<OrderResponse> create(
        @Valid @RequestBody CreateOrderRequest request) {
    return ResponseEntity.ok(orderService.create(request));
}
```

`@NotNull` and `@NotBlank` take effect only when Bean Validation is activated at the right boundary. Declaring annotations on a DTO without `@Valid` or without a validator in the application does not guarantee requests will be rejected.

Additionally, post-deserialization validation may not distinguish absent from null if both were mapped to the same value. If the contract requires "key must be present yet allowed to be null," check presence at the appropriate parse/validation step rather than relying solely on `@NotNull`.

### Three Layers of Control

| Layer | Responsibility | Example |
|---|---|---|
| Schema/contract | Describes communication for consumer and provider | `quantity` required, integer |
| Deserialization | Converts JSON to objects and handles null/missing per config | Jackson mapping |
| Business validation | Checks business rules | `quantity > 0`, supported currency |

One layer does not completely replace the other two. A contract can state a field is an integer, yet cannot prove inventory arithmetic is correct.

## 8. Response Serialization: Are Nulls Omitted from JSON?

On the response side, how Jackson serializes can alter the contract even when the Java DTO does not change.

For example:

```java
public record CustomerResponse(
    String customerId,
    String middleName
) {}
```

If `middleName` is null, default config or `@JsonInclude` can decide whether JSON contains:

```json
{
  "customerId": "cus-42",
  "middleName": null
}
```

or omits the key completely:

```json
{
  "customerId": "cus-42"
}
```

Configuration:

```java
@JsonInclude(JsonInclude.Include.NON_NULL)
public record CustomerResponse(
    String customerId,
    String middleName
) {}
```

can remove null fields from output. This is a change in **serialization**; it does not mean the input API also starts accepting or rejecting null.

Consumers can distinguish two responses:

- Null field: the server knows the field but it has no value.
- Absent field: the server does not provide the field, or the field is inapplicable/unserialized.

If a consumer uses JSON Merge Patch or a similar convention to distinguish "keep unchanged" from "delete," this difference can be critical.

## 9. How to Express These States in Pact

Pact is a consumer-driven contract: consumer tests express the data a consumer sends or expects to receive; provider verification checks that the implementation satisfies those interactions.

With HTTP Pact, suppose a consumer needs the response:

```json
{
  "customerId": "cus-42",
  "middleName": null
}
```

If the Pact body expects `middleName` to be null, a provider returning a missing key may not match expectations. If the Pact expects the key with a string, a null response is not equivalent either. Similarly, a request Pact omitting `deliveryNote` tests that the provider handles a payload missing that field with the expected behavior.

### Contract for a Required Field

Example payload:

```json
{
  "customerId": "cus-42",
  "quantity": 2
}
```

The consumer contract test must reflect that the consumer actually sends `quantity`. Provider verification then checks whether the implementation handles this interaction.

If the consumer always sends `quantity`, that test does not prove the provider handles requests missing `quantity` properly. If the provider must support the missing case, create an appropriate interaction or test provider validation separately.

### Contract for an Optional Field

A consumer may omit an optional field:

```json
{
  "customerId": "cus-42",
  "quantity": 2
}
```

This test checks behavior when the key is absent. It does not prove explicit null is accepted. If the consumer can send both forms, both supported scenarios must be represented and tested.

### Contract for Explicit Null

Payload:

```json
{
  "customerId": "cus-42",
  "quantity": 2,
  "deliveryNote": null
}
```

This is a different input from a payload lacking `deliveryNote`. If the provider rejects null yet accepts absent, the contract must express that accurately; do not replace null by dropping the key in fixtures and consider it tested.

### Matching Rules Do Not Replace Semantics

Pact matchers allow values to vary within suitable bounds, such as any string or integer. Matchers do not automatically decide business semantics like "absent means apply default" or "null means delete." Those semantics must be expressed through specific interactions, provider states, and application assertions/behavior.

For responses, Pact generally checks the fields expected by the consumer; a provider adding fields can be compatible with tolerant consumers. Yet dropping a field the consumer needs, changing data types, or altering nullability can fail verification. Inspect matching rules and actual Pact contents rather than inferring solely from documentation schemas.

## 10. Consumer/Provider Pact Example for a Default Change

Suppose a consumer sends a shipment creation request without providing `deliveryMethod`. The provider must default to `STANDARD`.

The consumer Pact interaction can use a payload omitting the field:

```json
{
  "description": "create shipment without a delivery method",
  "request": {
    "method": "POST",
    "path": "/shipments",
    "headers": {
      "Content-Type": "application/json"
    },
    "body": {
      "orderId": "ord-501"
    }
  },
  "response": {
    "status": 201,
    "body": {
      "shipmentId": "shp-100",
      "deliveryMethod": "STANDARD"
    }
  }
}
```

This is an illustrative fragment; an actual Pact file contains consumer/provider metadata and complete interaction structures.

Provider verification must put the provider into the appropriate state, send the request without `deliveryMethod`, and verify the response or observable effect demonstrating the default. If the provider only sets the default in a consumer SDK, the request Pact might always contain `STANDARD`, and provider-side tests would fail to prove the server applies the default itself.

If the API needs to distinguish explicit null:

- Interaction A: no `deliveryMethod` → provider uses `STANDARD`.
- Interaction B: `deliveryMethod: null` → provider returns a validation error or applies an agreed behavior.
- Interaction C: `deliveryMethod: "EXPRESS"` → provider keeps the specific choice.

Do not merge three interactions into one broad matcher that erases the distinction.

## 11. Spring Cloud Contract Example for Required and Nullable Fields

Spring Cloud Contract allows describing request/response contracts, generating provider tests, and producing stubs so consumers can test independently. DSL syntax depends on version; the Groovy example below illustrates body and type matchers, while absent/null conditions must be represented accurately via payloads and application validation.

```groovy
Contract.make {
    name "create order with required fields"

    request {
        method POST()
        url "/orders"
        headers {
            contentType(applicationJson())
        }
        body(
            customerId: "cus-42",
            quantity: 2
        )
    }

    response {
        status CREATED()
        headers {
            contentType(applicationJson())
        }
        body(
            orderId: "ord-501",
            status: "ACCEPTED"
        )
    }
}
```

This contract represents a request with `customerId` and `quantity` in the sample payload. Generated provider tests exercise the endpoint with matching data according to how Spring Cloud Contract is configured.

If you want to test omitting an optional field, create a separate contract whose body lacks that key and define the expected response. If you want to test explicit null, create a payload with the key and value null. You cannot take one sample payload with a value and conclude the provider supports both absent and null.

### What Must Contracts and Generated Tests Verify?

- The contract defines a communication example the provider must satisfy.
- Generated tests call the provider implementation according to Spring Cloud Contract configuration.
- Stubs generated for consumers reflect agreed behavior.
- Default/null business logic must be verified by actual outcomes, not just by the DSL having a default field or the schema having metadata.

Spring Cloud Contract does not automatically convert null to absent or fill in defaults if the application does not implement that behavior.

## 12. Changing Required to Optional: Safe Workflow

Suppose the provider previously required `deliveryNote`, yet wants to allow consumers to omit the field.

### Step 1 — Define the Meaning of Omitting the Field

Pick one behavior explicitly:

- Apply a default value.
- Skip the related operation.
- Read the value from configuration/account settings.
- Return a validation error (in which case the field is not truly optional).

### Step 2 — Modify the Provider Additively

The new provider accepts both old requests containing the field and new requests without the field. Avoid changing responses or side effects in ways that mislead old consumers.

### Step 3 — Write a Contract for the Absent Case

Consumer Pacts must reflect actual requests the new consumer will send. Provider verification must pull that Pact from the Broker. Add a provider test for the absent case if no corresponding consumer contract exists yet.

### Step 4 — Keep Old Contracts During Transition

Already-deployed consumer versions may still send the field. The new provider must continue processing old payloads properly.

### Step 5 — Deploy Provider First If the Additive Change Is Compatible

Once Pact Broker has appropriate verification results for relevant consumer versions, `can-i-deploy` evaluates the provider candidate against the target environment. Deploy only the verified artifact.

### Step 6 — Consumers Drop the Field as Planned

New consumers can stop sending the field. Monitor deployed versions and ensure no clients still need the old behavior before removing related logic.

**Making a field optional on the provider is typically an input-widening change**, yet the applied default must be safe and produce no unexpected side effects.

## 13. Changing Optional to Required: Usually a Breaking Change

Suppose old consumers could omit `deliveryNote`, yet the new provider requires it.

Old consumer sends:

```json
{
  "customerId": "cus-42",
  "quantity": 2
}
```

The new provider returns a validation error due to missing `deliveryNote`. Old consumer contracts already showed requests without the field; provider verification detects the mismatch if response status/body differs from expectations.

### Multi-Phase Transition Approach

1. **Provider accepts both:** if the field is missing, use a compatible default.
2. **Consumers add the field:** publish new Pacts showing explicit values.
3. **Verify both forms:** Pacts of old and new consumers must be satisfied by the provider during transition.
4. **Deploy consumers:** monitor active versions in the environment.
5. **Only after dropping support for old consumers:** consider making the field required in a new API version or per published compatibility policy.

If business logic cannot provide a safe default, making a field required may demand a new API version or coordinated release. Never silently cause old consumers to receive 400/422 after a provider deployment.

## 14. Changing Nullability: Check Both Inbound and Outbound Directions

A field transitioning from non-null to nullable can expose consumers to values their code does not handle.

For example, previously the response always had:

```json
{
  "customerId": "cus-42",
  "middleName": "An"
}
```

New provider may return:

```json
{
  "customerId": "cus-42",
  "middleName": null
}
```

Java consumer:

```java
String displayName =
    response.middleName().trim();
```

may throw `NullPointerException`. If the consumer only uses `middleName` as an optional display field, it can handle it:

```java
String displayName =
    response.middleName() == null
        ? ""
        : response.middleName().trim();
```

However, replacing null with an empty string is right only if that is the agreed semantics. Never blindly treat every null as an empty string.

On the request side, a provider starting to accept null widens accepted inputs; yet if null means deleting data in an update API, consumers must understand the exact impact. Conversely, a provider moving from nullable to non-null can reject old requests sending null.

### Nullability Check Table

| Change | Risk | Required tests |
|---|---|---|
| Response non-null → nullable | Consumer fails to handle null | Null response Pact and consumer handler test |
| Response nullable → non-null | May be parse-safe yet alters semantics | Pacts of consumers relying on null/absence |
| Request non-null → nullable | Widens input; null impact must be defined | Provider verification with explicit null |
| Request nullable → non-null | Old consumers may send null | Null request Pact and provider validation test |
| Response absent → explicit null | Consumers may distinguish the two forms | Pacts for both absent and null |
| Request absent → explicit null | Can turn "no change" into "delete" | Contract and business tests for PATCH/update semantics |

## 15. API Defaults Differ from Database Defaults

A common misconception is thinking a database column with `DEFAULT` causes the API to apply the default automatically when JSON omits the field.

SQL example:

```sql
CREATE TABLE shipments (
    id BIGSERIAL PRIMARY KEY,
    delivery_method VARCHAR(30) DEFAULT 'STANDARD'
);
```

Database defaults apply when an `INSERT` statement **omits the column** in a way that lets the database use its default. If an ORM sends the column with value `NULL`, the database may store null or reject per constraint; it does not necessarily apply the default.

At the API layer:

- An absent JSON field may map to null or an initializer value.
- An explicit JSON null may map to null.
- The business layer may normalize the default before calling the repository.
- The ORM may generate different SQL depending on mappings and entity state.

Therefore, if the contract requires a default at the API boundary, verify the response or observable side effects after sending a request lacking the field. Do not merely assert that the database schema has `DEFAULT`.

## 16. Versioning and Independent Deployment with Pact Broker

Pact Broker helps determine which consumer versions are affected by a field change.

A controlled flow can look like:

1. Consumer runs Pact tests and publishes the Pact with consumer version and branch.
2. Provider CI fetches Pacts of `main` and deployed/released consumer versions needing support.
3. Provider verification runs against the new implementation with requests having the field, missing the field, and null where contracts require.
4. Results are published under an immutable provider version.
5. `can-i-deploy` checks the provider candidate against the target environment.
6. Provider deploys first if the widening change is compatible and the gate permits.
7. Consumer deploys changes using the new field or omitting fields as planned.
8. Only after old versions are no longer supported, consider removing old defaults/fields.

### Do Not Verify Only the Latest Pact

If the provider removes `availableQuantity` while verifying only the `main` Pact of a new consumer that already switched to `remainingQuantity`, the build can turn green while old production consumers still need the old field.

Selectors should protect:

- Consumer versions on the `main` branch.
- Deployed/released consumer versions.
- Matching feature branches when two teams coordinate.
- WIP/Pending Pacts per development policy, while inspecting detailed results.

A Pending Pact does not turn a mismatch into evidence of compatibility. When a consumer is about to deploy, the provider must have a passing verification result for that consumer version's Pact.

## 17. Isolating Data for Reproducible Default and Null Testing

Provider states and fixtures must establish clear data state before each interaction.

For example:

- State A: customer has no delivery preference → API applies `STANDARD`.
- State B: customer has preference `EXPRESS` → API keeps `EXPRESS`.
- State C: explicit null request → API rejects or deletes preference per semantics.
- State D: update request omits field → preserves current value.

States must be prepared independently. If provider tests use a database, fixtures must commit before the verifier sends HTTP requests to the Spring server on another thread. Never assume the test thread's transaction is automatically shared with the request server.

Best practices:

- Create isolated test records per interaction.
- Use reproducible setup/cleanup helpers.
- Do not share mutable entities across parallel interactions.
- Assert both responses and side effects, not just that the provider state callback executed.
- Inspect logs/mismatches to distinguish fixture errors from contract errors.

In consumer tests, you can fake repositories or external clients while keeping real converters and handlers if the goal is testing absent/null semantics flowing through the consumer.

## 18. Minimum Test Suite for an Evolving Field

For a field like `deliveryNote`, you can build a test matrix:

| Case | Payload | Expected behavior | Appropriate test layer |
|---|---|---|---|
| Valid value | `"deliveryNote":"Deliver in the morning"` | Preserves exact value | Pact + provider verification |
| Omitted field | Key absent | Applies default or preserves current per API | Pact interaction + provider test |
| Explicit null | `"deliveryNote":null` | Explicitly specified behavior | Pact interaction + provider test |
| Empty string | `"deliveryNote":""` | Accepted or validation error | Business/validation test and contract if consumer depends on it |
| Wrong type | `"deliveryNote":42` | Rejected or coerced per defined config | Deserialization/validation test |
| Value too long | String exceeds limit | Validation error | Business/API test |
| Default changes | Field omitted but default changes | Do new responses/side effects match expectations? | Contract + business regression test |
| Old consumer | Old payload still includes field | Old behavior preserved | Pact from old consumer version |

Not every case needs to be a Pact interaction. Pacts should focus on interactions consumers actually use; business tests can inspect deeper data boundaries without coupling the contract to every internal detail.

## 19. Common Pitfalls When Changing Required/Default/Null

| Symptom | Possible cause | Resolution |
|---|---|---|
| Consumer gets null even though field is absent from JSON | DTO wrapper maps absent to null | Use presence-aware representation when distinction is needed |
| Provider rejects old request | Optional field changed to required | Verify Pacts of old consumer versions; roll out in phases |
| Response missing key after changing `@JsonInclude` | Null field omitted | Check whether Pact expects absent or explicit null |
| Default not applied | Schema default is metadata-only or runtime fails to normalize | Implement default at application boundary and test |
| Null sent yet database skips default | SQL/ORM sends explicit NULL | Normalize before persistence or configure explicitly |
| Consumer hits NPE after release | Provider began returning null | Inspect DTOs, handlers, and null response Pacts |
| Pact PASSES without testing missing-field request | Consumer Pact always sends the field | Add interaction/test covering the absent case |
| Pact null mismatch | Contract expects string/absent yet provider returns null | Align semantics and adjust implementation/contract safely |
| Main Pact PASSES yet production fails | Verified only `main`/latest, skipped old consumers | Select deployed/released Pacts and inspect Matrix |
| Spring validation does not run | Missing `@Valid` or validator | Enable Bean Validation at boundary |
| Tests are order-dependent | Provider states share data | Isolate fixtures and reset state |
| Build green yet Broker lacks evidence | Verification result not published under proper provider version | Check publishing, credentials, and immutable versions |

## 20. Safe Schema Change Rollout Workflow

When changing a field's requiredness, default, or nullability, follow this sequence:

1. **Write down clear semantics before editing code:** what do absent, null, empty, and explicit default mean?
2. **Identify communication direction:** request or response; does the consumer or provider own the change?
3. **Inspect supported Pacts:** `main`, deployed/released, and relevant feature Pacts.
4. **Write tests for new states:** value present, absent, and null if the application must distinguish them.
5. **Implement provider compatibly:** accept old and new forms, apply defaults in a controlled manner.
6. **Run provider verification:** verify old and new Pacts with proper fixtures.
7. **Publish results:** attach to an immutable provider version.
8. **Check `can-i-deploy`:** query the exact target environment and artifact ready for deployment.
9. **Deploy consumers as planned:** monitor actually deployed versions.
10. **Remove old behavior only after no dependent consumers remain:** use environment data and support policy as evidence.

If both forms cannot coexist within one API, consider versioning the endpoint or using a clear migration phase. An intentional breaking change still requires coordinated releases; labeling it "breaking" does not make old consumers compatible automatically.

## 21. Checklist Before Merging a Field Change

| Question | Acceptance signal |
|---|---|
| Is the field required to be present? | Presence explicitly described in contract/schema |
| Is the field nullable? | Nullability described separately, not inferred from optional |
| Do absent and explicit null differ? | Semantics and tests clearly reflect the difference |
| Which layer owns the default? | Consumer, provider, business layer, or database identified |
| Is the default applied at runtime? | Executable code and tests exist, not just schema metadata |
| Does the DTO lose presence? | If distinction is needed, appropriate representation/deserializer exists |
| Does Bean Validation actually execute? | Controller/adapter activates validation |
| Does Jackson serialization omit null? | Response contract matches actual output |
| Does Pact test the relevant cases? | Interactions cover value, absent/null as appropriate |
| Does provider verification run old Pacts? | `main` and deployed/released versions selected |
| Does Broker have results for the exact provider version? | Verification results published |
| Does the deployment gate pass? | `can-i-deploy` PASSES for target environment |
| Are old consumers handled? | No supported version is broken |
| Are business semantics tested separately? | Defaults, validation, update/delete, and side effects tested |

## 22. Key Takeaways

When evolving a field in a contract, always separate three questions: **must it be present, can it be null, and if no value is given, what default applies**. They are three parts of communication semantics, not three spellings of the same state.

In Java/Spring, DTOs, Jackson, Bean Validation, business normalization, and database mappings can erase or alter the difference between absent and null. Pact and Spring Cloud Contract help express the interactions requiring support, yet they only provide value when tests pass real payloads through real implementations and provider verification checks all still-relevant consumer versions.

A safe change generally follows **expand first, migrate consumers next, remove old behavior last**. Combining contract tests, provider verification, Pact Broker version selection, and `can-i-deploy` catches breaking changes before rollout, preserves compatibility across services, and prevents small schema changes from becoming production outages.
