# Expanding Enums and How Consumers Handle Unknown Values

An API often represents states or business types using an **enum**: `CREATED`, `PAID`, `CANCELLED`, `REFUNDED`. Enums let producers and consumers share a meaningful set of values, yet they also create a compatibility risk: **the provider may start sending a new value while old consumers do not recognize that value yet**.

For example, `order-service` adds a `PARTIALLY_REFUNDED` status after supporting partial refunds. The new provider can serialize this value into a valid JSON string. However, an old `checkout-app` using a closed Java enum and Jackson without tolerant configuration may throw an error during deserialization. A change that merely adds one value on the provider side can therefore still break integration.

This lesson belongs to the **Contract Evolution** chapter in the Java/Spring contract testing module with Pact, Pact Broker, and Spring Cloud Contract. The focus is distinguishing enums in requests and responses, understanding backward/forward compatibility, designing consumers that tolerate unknown values, selecting appropriate Pact matchers, testing Jackson, and planning rollouts so providers emit new values only when relevant consumers are ready.

## 1. Enums on the Wire Are Contract Data

In Java code, an enum may be declared as:

```java
public enum OrderStatus {
    CREATED,
    PAID,
    FULFILLED,
    CANCELLED,
    REFUNDED
}
```

When an API returns JSON, the value is typically serialized as a string:

```json
{
  "orderId": "O-700",
  "status": "PAID"
}
```

To a consumer, the string `PAID` is not just any arbitrary value. Code may use it to:

- Display status labels and colors.
- Allow or disallow subsequent actions.
- Compute payment status.
- Send notifications or navigate screens.
- Decide whether cancellation, refund, or delivery is permitted.

Therefore, changing an enum must be treated as a **data contract change**, not just editing one line in a Java enum. The contract must describe the values the consumer relies on and the policy for handling values outside the known set.

## 2. Two Different Enum Directions: Provider-Sent vs. Consumer-Sent

Before evaluating compatibility, determine which direction the enum travels:

| Enum location | Example | Risk when adding a value |
|---|---|---|
| **Provider response** | `order-service` returns `PARTIALLY_REFUNDED` to `checkout-app` | Old consumers may fail to deserialize or handle the new value |
| **Consumer request** | `checkout-app` sends `paymentMethod = BANK_TRANSFER` to provider | Old provider may reject the unsupported value |
| **Producer-emitted message/event** | `OrderStatusChanged` carries `status = ON_HOLD` | Old event consumers may error or mis-skip the event |
| **Consumer-sent message/event** | Consumer sends command `action = REOPEN` | Old producer/handler may not understand the new command |

**Response enums and request enums do not share the same extension strategy.**

- For **responses**, consumers should typically be able to read a new value and fall back to safe display/handling.
- For **requests**, the provider must explicitly determine whether it accepts the new value. Consumers must not send a value the current provider does not support yet.
- For **events**, producers may publish to multiple coexisting consumer versions; old consumer tolerance is especially critical.

Do not reuse the same domain enum for every purpose if parties have different responsibilities. For instance, an internal state like `RECONCILIATION_PENDING` does not necessarily belong in the public API if consumers take no action on it.

## 3. Why Can Adding an Enum Value Be a Breaking Change?

Consider the initial contract:

```json
{
  "orderId": "O-700",
  "status": "CREATED"
}
```

The provider adds the partial refund state:

```json
{
  "orderId": "O-700",
  "status": "PARTIALLY_REFUNDED"
}
```

The JSON remains valid; `status` is still a string. However, the old consumer may deserialize into an enum:

```java
public enum OrderStatus {
    CREATED,
    PAID,
    FULFILLED,
    CANCELLED,
    REFUNDED
}

public record OrderResponse(String orderId, OrderStatus status) {}
```

If Jackson is not configured to handle unknown values, `PARTIALLY_REFUNDED` can cause response reading to fail. When that happens:

1. The provider returns HTTP 200 and valid JSON body.
2. The HTTP client receives the response successfully at the transport layer.
3. The JSON deserializer fails to map the string to the enum.
4. The consumer throws an exception before business code can display the status.

**A new enum value can break consumers even though the JSON schema keeps the string type.** This is why contract testing must look at both matching rules and how the consumer actually deserializes/processes data.

### Backward and Forward Compatibility

| Change | New consumer with old provider | Old consumer with new provider |
|---|---|---|
| Provider adds response enum value | Usually unaffected if new consumer still supports old values | May error if old consumer uses closed enum or switch without fallback |
| Consumer adds handling for new enum | Still reads old values if mappings are preserved | Not applicable if old provider does not emit new value |
| Provider removes old enum value | New consumer may still expect that value | Old consumer may still need the removed value |
| Provider renames/respells enum | New consumer must update mapping | Old consumer may fail to recognize value |
| Provider adds enum to request contract | Old consumer does not necessarily send new value | New consumer sending new value may be rejected by old provider |

Compatibility depends on **change direction, enum location, and consumer/provider code**; you cannot conclude compatibility merely from a rule like "adding a value is backward-compatible."

## 4. Closed Enums and Open Enums

### Closed Enum

A closed enum declares the set of valid values as a fixed list. For example, OpenAPI/JSON Schema might list:

```yaml
type: string
enum:
  - CREATED
  - PAID
  - FULFILLED
  - CANCELLED
  - REFUNDED
```

Validators may reject any value outside the list. This is an appropriate choice if the value set is genuinely fixed and consumers must handle every specific value. However, if the provider expects to expand states over time, a closed schema can make **every new enum value an incompatible change**.

### Open/Extensible Enum

An open enum treats the wire value as an extensible string. The consumer knows some common values while retaining the ability to accept new ones:

```text
Known:
  CREATED
  PAID
  FULFILLED
  CANCELLED
  REFUNDED

Unknown:
  PARTIALLY_REFUNDED
  ON_HOLD
  DISPUTED
```

An open enum does not mean any arbitrary string carries valid business meaning. The provider remains responsible for emitting only defined values; the consumer is responsible for **not crashing on new values**, while not assigning dangerous meanings to them.

One way to phrase this in API documentation is: `status` is a string with a known set of values that may expand in future releases; consumers must handle unrecognized values. If the schema mandates a closed `enum`, define a clear versioning/migration strategy before adding values.

## 5. How Java/Spring Consumers Can Tolerate Unknown Values

There are several options, from simple defaults to preserving the raw value. Choose based on what the consumer must do upon encountering a new state.

### Approach A: Jackson Default Value for Unrecognized Enums

Jackson can map unknown values to an enum constant annotated with `@JsonEnumDefaultValue` when `READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE` is enabled:

```java
import com.fasterxml.jackson.annotation.JsonEnumDefaultValue;

public enum OrderStatus {
    CREATED,
    PAID,
    FULFILLED,
    CANCELLED,
    REFUNDED,

    @JsonEnumDefaultValue
    UNKNOWN
}
```

The `ObjectMapper` must enable the feature:

```java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper mapper = new ObjectMapper()
    .enable(
        DeserializationFeature.READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE
    );
```

In a Spring Boot application, the `ObjectMapper` configuration must apply to the exact HTTP message converter/WebClient codec deserializing responses. Creating a standalone `ObjectMapper` in a unit test does not prove the production `ObjectMapper` has the feature enabled.

**Effect:** when the provider sends `PARTIALLY_REFUNDED`, the consumer receives `OrderStatus.UNKNOWN` instead of throwing a deserialization error. Business code must handle `UNKNOWN` safely.

### Approach B: Map Unknown Values to Null

Jackson has the feature `READ_UNKNOWN_ENUM_VALUES_AS_NULL`:

```java
ObjectMapper mapper = new ObjectMapper()
    .enable(
        DeserializationFeature.READ_UNKNOWN_ENUM_VALUES_AS_NULL
    );
```

With this approach, the field can become `null`. It is simple yet loses the distinction between:

- Field has a value the consumer does not recognize yet.
- Field has JSON value `null`.
- Field is missing.

If business logic needs to distinguish those three cases, `null` is not a good fallback. Moreover, null can slip into code not designed for it and trigger errors later.

### Approach C: Preserve the Raw Wire String

If the consumer needs to display, log, or forward the new value, use a wrapper type instead of deserializing directly into a Java enum:

```java
public record OrderStatusValue(String value) {

    public KnownOrderStatus knownStatus() {
        try {
            return KnownOrderStatus.valueOf(value);
        } catch (IllegalArgumentException ex) {
            return null;
        }
    }

    public boolean isKnown() {
        return knownStatus() != null;
    }
}

public enum KnownOrderStatus {
    CREATED,
    PAID,
    FULFILLED,
    CANCELLED,
    REFUNDED
}
```

The wrapper can be extended with safer methods instead of returning null. Its advantage is keeping `PARTIALLY_REFUNDED` intact; its trade-off is that the consumer must define explicit mapping, validation, and serialization.

### Approach D: Custom Deserializer or Factory

If you need case normalization, legacy aliases, or tracking unrecognized values, use `@JsonCreator`:

```java
public enum OrderStatus {
    CREATED,
    PAID,
    FULFILLED,
    CANCELLED,
    REFUNDED,
    UNKNOWN;

    @JsonCreator
    public static OrderStatus fromWire(String raw) {
        if (raw == null) {
            return null;
        }

        try {
            return OrderStatus.valueOf(raw);
        } catch (IllegalArgumentException ex) {
            return UNKNOWN;
        }
    }
}
```

This is a simple example; if you need to retain the raw value, use a wrapper instead of returning only `UNKNOWN`. Custom creators must be designed carefully so typos or malformed values are not silently turned into valid business states.

### Which Approach to Choose?

| Approach | Preserves raw value? | Distinguishes unknown from null/missing? | Best suited when |
|---|---|---|---|
| `@JsonEnumDefaultValue` + default | No | Can distinguish if field presence is handled separately | Consumer only needs a generic fallback |
| `READ_UNKNOWN_ENUM_VALUES_AS_NULL` | No | No, easily ambiguous | Null already has an accepted fallback meaning |
| String-holding wrapper | Yes | Yes, if model represents it explicitly | Need to log, display, or forward unknown values |
| Custom deserializer | Depends on design | Possible | Need aliases, normalization, and custom telemetry |

Never pick `UNKNOWN` and treat it as equivalent to `CANCELLED`, `PAID`, or a financially impactful state. **Unknown must remain unknown**, never converted into a known value with dangerous behavior.

## 6. Writing Business Logic with Safe Fallbacks

After deserialization, the consumer must handle unrecognized states. For example:

```java
String labelFor(OrderStatus status) {
    return switch (status) {
        case CREATED -> "Pending confirmation";
        case PAID -> "Paid";
        case FULFILLED -> "Completed";
        case CANCELLED -> "Cancelled";
        case REFUNDED -> "Refunded";
        case UNKNOWN -> "New order status";
    };
}
```

Exhaustive switch expressions cannot always stay simple when enums are updated. Keep explicit fallback branches in behavior-controlling code:

```java
boolean canCancel(OrderStatus status) {
    return switch (status) {
        case CREATED -> true;
        case PAID, FULFILLED, CANCELLED, REFUNDED -> false;
        case UNKNOWN -> false;
    };
}
```

In this example, an unknown status is **not allowed to cancel the order** because the consumer lacks sufficient information to confirm the action is safe. This is a fail-safe fallback. For display features, a generic label can be shown; for financial calculations, permissions, or irreversible actions, you must typically disallow the action or prompt to refresh/update the app.

Do not use the same fallback for every business function. Answer:

- Can the user continue reading the data?
- Which operations must be blocked when status is unknown?
- Should the raw value be displayed, or just a generic label?
- Should a notice indicate the application needs an update?
- Should an event be retained for later processing, or safely ignored?

## 7. Unknown, Null, Missing, and Malformed Are Four Distinct Cases

Consumers should not collapse every anomalous input into `UNKNOWN`:

| Input JSON | Meaning | Policy to define |
|---|---|---|
| `"status": "PARTIALLY_REFUNDED"` | String present but unknown to consumer | Fallback to unknown; optionally retain raw value |
| `"status": null` | Provider explicitly sent null | Define whether null is allowed |
| Missing `status` field | Provider omitted field or old schema lacked it | Define required/optional field rules |
| `"status": 42` | Wrong data type | Usually a schema/deserialization error |
| `"status": "PARTIAL REFUND"` | String violates wire-value convention | Handle as malformed/unknown per policy |
| `"status": ""` | Empty string | Do not treat automatically as a business value |

For example, if a field is required and the provider sends null, that may be a contract violation. If the consumer turns both null and new enums into `UNKNOWN`, provider bugs can be masked. Keep observability and root-cause classification clear.

## 8. Pact Consumer Contracts: Exact Enum or Open Matcher?

Pact verifies data at the consumer–provider boundary through interactions and matching rules. For an enum field, matcher choice depends on whether the consumer needs a specific value.

### Locking Exact Value When Consumer Relies on Specific Semantics

Example where the consumer needs a dedicated branch for `PAID`:

```java
@Pact(consumer = "checkout-app", provider = "order-service")
RequestResponsePact paidOrder(PactDslWithProvider pact) {
    return pact
        .given("order O-700 is paid")
        .uponReceiving("read a paid order")
            .method("GET")
            .path("/orders/O-700")
        .willRespondWith()
            .status(200)
            .body(new PactDslJsonBody()
                .stringValue("orderId", "O-700")
                .stringValue("status", "PAID"))
        .toPact();
}
```

`stringValue("status", "PAID")` specifies the exact value. If the provider changes this scenario's response to `PARTIALLY_REFUNDED`, verification fails. That is right if the interaction name and state assert the order is **paid**.

### Using a String Type Matcher When Consumer Accepts an Open Enum

If the consumer merely displays the status and is designed to handle unknown values:

```java
@Pact(consumer = "checkout-app", provider = "order-service")
RequestResponsePact orderWithExtensibleStatus(PactDslWithProvider pact) {
    return pact
        .given("an order exists")
        .uponReceiving("read an order with an extensible status")
            .method("GET")
            .path("/orders/O-700")
        .willRespondWith()
            .status(200)
            .body(new PactDslJsonBody()
                .stringValue("orderId", "O-700")
                .stringType("status", "CREATED"))
        .toPact();
}
```

`stringType` requires the field to be a string while allowing values different from the example. This lets provider verification accept a new enum value on **this interaction** if other conditions match. However:

- A string type matcher **does not prove the consumer handles unknown values properly**.
- If the consumer actually distinguishes `PAID` from `CANCELLED`, using an overly broad matcher can hide a semantic change the consumer needs to know about.
- Example value `CREATED` must still represent a valid case; fallback behavior must be tested separately with an unknown value.

**Choose matchers based on how the consumer uses the data, not out of a desire to make provider verification pass.**

### One Consumer May Need Both Interaction Types

For example, a consumer:

1. Needs exact `PAID` to enable the view-invoice button.
2. Accepts an open status string on an overview screen.

Two interactions should express those two needs clearly. Do not loosen matchers across all Pacts just because one screen can display unknown; doing so weakens detection of meaningful changes in other business flows.

## 9. Consumer Tests Must Prove Fallback Actually Works

A Pact matcher is a rule for matching messages/responses in provider verification. It does not automatically execute all consumer handling branches. You must add tests using the **real client/deserializer/mapper** with an unrecognized value:

```java
@Test
void mapsUnknownWireStatusWithoutFailingDeserialization() throws Exception {
    String json = """
        {
          "orderId": "O-700",
          "status": "PARTIALLY_REFUNDED"
        }
        """;

    OrderResponse response =
        productionObjectMapper.readValue(json, OrderResponse.class);

    assertEquals(OrderStatus.UNKNOWN, response.status());
    assertEquals(
        "New order status",
        orderStatusPresenter.labelFor(response.status()));
}
```

This is an illustrative JUnit example. `productionObjectMapper` must be the `ObjectMapper` actually configured by Spring for the HTTP client; do not create a separate feature-enabled mapper only in tests and conclude production is tolerant. If the application uses a dedicated `WebClient` codec, `RestClient` converter, or Feign decoder, tests must run through that exact configuration.

Include at least these cases:

- Every known enum value the consumer needs to handle.
- A future value unknown to the consumer.
- Null field if allowed by the API.
- Missing field if specified by the API.
- Malformed string or wrong type if error behavior must be verified.

**Fallback tests must assert both deserialization and subsequent behavior.** Merely asserting no exception is thrown is insufficient if downstream code accidentally permits unsafe actions.

## 10. Provider Tests Must Verify New Values Are Emitted at the Right Time

When the provider adds `PARTIALLY_REFUNDED`, determine:

- In which responses does this value appear?
- Which consumer versions are ready?
- Is emitting the new value to all users immediately permitted?
- Should the state be stored in the database yet withheld from the API?
- If an old consumer does not support it yet, can feature flags, route versions, or controlled rollouts be used?

A provider contract test can verify that when a fixture creates a partially refunded order, the API returns the expected string:

```text
Provider state:
  order O-700 has a partial refund

Request:
  GET /orders/O-700

Expected response:
  HTTP 200
  status = PARTIALLY_REFUNDED
```

If consumer contracts require a specific different value, provider verification must FAIL—unless the consumer contract is already designed as open and consumer tests prove fallback. **Do not alter matchers to hide a provider emitting a new value before consumers are ready.**

## 11. Safe Rollout Sequence: Tolerant Consumers First, New Provider Values Later

A common strategy:

```mermaid
flowchart TD
    A[Current consumer uses closed enum]
    B[Upgrade consumer: unknown fallback + tests]
    C[Publish Pact/matchers reflecting open enum]
    D[Provider verification with relevant consumer versions]
    E[Deploy/release tolerant consumer]
    F[Provider implements support for new state]
    G[Enable emission of PARTIALLY_REFUNDED]
    H[Monitor unknown-value metrics]
    A --> B --> C --> D --> E --> F --> G --> H
```

The exact sequence depends on independent deployability and production data, yet the principle is:

1. **Consumers must be ready to read the new value first** before the provider starts emitting it to those consumers.
2. Consumers test fallbacks with unknown values and run Pact tests for known values.
3. Provider tests verify the new state and control where it is emitted.
4. Deploy/release tolerant consumers everywhere protection is needed.
5. Only after confirming active consumers support it, turn on provider emission for the new value.
6. Monitor unknown-value telemetry to detect old clients or unexpected data.

If all consumers cannot upgrade simultaneously, you may need **API versioning, capability negotiation, feature flags, or cohort-based rollouts**. Do not assume every mobile app updates immediately.

## 12. Old Consumer Versions Still Running: Pact Broker and Compatibility Matrix

Suppose `order-service` wants to emit `PARTIALLY_REFUNDED`. The Broker records:

| Consumer version | Status | Unknown handling capability | Impact when provider emits new value |
|---|---|---|---|
| `checkout-web C24` | Deployed production | No fallback, closed enum | Risk of error |
| `checkout-web C25` | Deployed staging | Has fallback and tests | Can handle it |
| `checkout-mobile M14` | Released, still supported | Closed enum | Risk of error |
| `checkout-mobile M15` | Released, still supported | Has fallback | Can handle it |
| `admin-console A8` | Main, not yet deployed | Has fallback | Evidence for future direction, does not replace production consumers |

The new provider must account for **C24 and M14** if they remain validly deployed/released. C25/M15 being tolerant does not automatically make C24/M14 safe.

Pact Broker helps select Pacts associated with consumer versions recorded as deployed/released, and can include `main` branch Pacts per policy. However:

- **Pact selection** picks only contracts that were published with accurate lifecycle metadata.
- **Verification results** must be published under the exact provider version.
- **can-i-deploy** evaluates the candidate version against the target environment based on Broker data.
- If a consumer lacks a Pact or has inaccurate deployment/release records, a version can be missed.

Therefore, before emitting a new enum, inspect the actual version matrix rather than just the latest consumer's Pact.

## 13. Request Enums: Should the Provider Reject or Accept New Values?

Suppose a consumer sends:

```http
POST /orders/O-700/actions HTTP/1.1
Content-Type: application/json

{
  "action": "REOPEN"
}
```

The old provider supports only `CANCEL` and `REFUND`. If a new consumer sends `REOPEN`, the old provider should respond per a clear contract, such as `400` or `422` with error code `UNSUPPORTED_ACTION`. Never silently treat `REOPEN` as `CANCEL` or ignore the command.

For request enums, **consumers must not rely on an open enum to send arbitrary values**. A new value should be sent only after:

1. A compatible provider version is deployed or capability negotiation exists.
2. The contract clearly describes the new request value and related response/error.
3. Provider verification confirms the implementation accepts the new value.
4. Consumer rollout is controlled so commands are not sent to old unsupported providers.

If a provider wants to accept unknown values without erroring, it must define that meaning explicitly. For commands with side effects, explicit rejection is usually safer than guessing.

## 14. Spring Cloud Contract: Describing and Testing Open Enums

Spring Cloud Contract can describe responses containing specific enum values and generate provider tests/stubs from the contract. Groovy DSL example:

```groovy
Contract.make {
    description "Return partially refunded status"

    request {
        method GET()
        urlPath("/orders/1001")
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body([
            orderId: 1001,
            status : "PARTIALLY_REFUNDED"
        ])
    }
}
```

This contract describes **one concrete response** with the new value. Generated provider tests verify the provider returns the exact value when fixtures put the system into the corresponding state. Stub artifacts from the contract give consumers an example new response for client testing.

If consumers need to accept **any valid future status string**, contracts/matchers must be designed using the DSL capabilities of your SCC version while clearly documenting the known value list in API docs. Do not turn matchers into arbitrary strings if consumers can only handle a specific set of states.

Like Pact, SCC generated provider tests do not prove old consumers can deserialize the new value. Consumers still need tests against stubs containing the new enum running real deserializer/handler code.

## 15. Common Design Mistakes When Expanding Enums

| Mistake | Consequence | Fix |
|---|---|---|
| Adding enum constant on provider and deploying immediately | Old consumers may fail deserialization | Upgrade tolerant consumers first, inspect active versions |
| Consumer uses closed enum without fallback | New value causes request processing to fail | Use unknown sentinel/wrapper and test fallback |
| Mapping unknown to a known state | May accidentally enable dangerous operations | Keep unknown separate, fail-safe per business rules |
| Using null for all unknown values | Loses unknown/null/missing distinction | Explicitly represent unrecognized state |
| Overly broad string matcher on all interactions | Hides important semantic changes | Use exact matchers where consumers need specific values |
| Pact uses exact matcher yet provider assumes freedom to expand | Provider verification FAILS on new value | Explicitly decide open vs. closed enum in contract |
| Testing only a fresh ObjectMapper in unit tests | Production HTTP client may use a different mapper | Test through real Spring beans/codecs/converters |
| Adding request values before provider support | Old providers reject commands | Roll out provider/capability before consumers send value |
| Removing old enum value too early | Still-active consumer versions fail to understand responses | Track deployed/released versions and support windows |
| Not logging unknown values | Hard to detect old consumers or producer bugs | Add controlled metrics/logs, avoiding sensitive payloads |

## 16. Observing and Managing Unknown Values in Production

Having a fallback does not mean ignoring every new value silently. Consumers can emit metrics:

- Enum field name (e.g., `order.status`).
- Consumer version/app build name.
- Normalized unknown value or hash if values could contain sensitive data.
- Frequency and provider version if trace/context allows.
- Applied fallback behavior.

Never log full payloads or personal data just to investigate enums. Bound metric cardinality: do not create a new time series for every arbitrary external string.

A dashboard can show whether `PARTIALLY_REFUNDED` appears in consumer M14 or only M15. If new values reach an unsupported consumer version, teams can toggle feature flags, adjust routing, or prompt upgrades. **Telemetry complements contract testing**, without replacing provider/consumer verification.

## 17. Checklist Before Expanding an Enum

- [ ] Identify whether the enum is in a **provider response**, **consumer request**, or **message/event**.
- [ ] Determine whether the enum is closed or extensible; API documentation states the unknown-value policy.
- [ ] Check deployed/released consumer versions, especially still-supported mobile versions.
- [ ] Java/Spring consumers have safe unknown deserialization (`@JsonEnumDefaultValue`, wrapper, or custom deserializer) if the enum is open.
- [ ] Unknown is never mapped to a known state with dangerous side effects.
- [ ] Null, missing, unknown, and malformed are distinguished per contract.
- [ ] Consumer tests use the production `ObjectMapper`/HTTP codec to read new values and verify business fallback.
- [ ] Pact matchers are exact where consumers depend on specific values; string-type matchers are used only when consumers truly accept open enums.
- [ ] Provider tests verify new states serialize properly in the appropriate scenarios.
- [ ] Contracts/stubs are updated and published via the Pact Broker or Spring Cloud Contract versioning workflow.
- [ ] Provider does not emit new values to unready old consumers; rollout, feature flags, or capability policies are in place.
- [ ] For request enums, consumers send new values only once target providers support them.
- [ ] Fail-safe fallbacks exist for critical actions and metrics observe unknown values.
- [ ] Safety is not inferred solely from Pact provider verification PASSing against the latest consumer Pact.
- [ ] After dropping support for old consumers, enum value removal is governed by clear version/lifecycle policies.

**Key takeaway:** adding an enum value can be a contract-breaking change because old consumers often assume a closed value set. If an API is meant to allow extension, **design tolerant consumers first**, distinguish unknown from null/missing, test fallbacks with real clients/deserializers, and apply Pact/SCC matchers matching the consumer's semantic dependency. Providers should emit new values only after genuinely active consumer versions are ready; this allows contract evolution to proceed step by step without breaking applications currently consuming the API.
