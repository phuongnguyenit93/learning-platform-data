# Removing, Renaming, or Changing the Type of a Field

## 1. Purpose and Context

An API or event may run stably for months before needing a change: removing an unused field, renaming a field for clarity, or changing a data type for more accurate representation. Such changes are often small in source code yet can break integrations between independently deployed services. Old consumers may still be running in production, partners may not have upgraded yet, and multiple message versions may coexist in a queue.

In **contract testing**, the question is not merely whether the new code compiles or the JSON is valid. You must determine:

- Which consumers are reading or sending that field?
- Is the field in the request, response, or message event?
- Does the consumer depend on the field's name, type, value, or requiredness?
- Can the provider support both the old and new representations simultaneously during the transition period?
- Which pact versions must be verified before dropping the old contract?

This lesson belongs to the **Contract Evolution** chapter of the **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING** module. The module practices automating contract testing in Java/Spring with Pact, Pact Broker, and Spring Cloud Contract, from consumer interactions to provider verification and stub generation, while managing test data, contract versions, breaking changes, and CI/CD. This lesson focuses on three high-risk operations: **removing a field, renaming a field, and changing a field's type**.

After this lesson, you will be able to:

1. Analyze the impact of a field change across request, response, and message directions.
2. Distinguish compatible changes from breaking changes based on consumer needs.
3. Use Pact to describe the fields, data types, values, and matchers a consumer depends on.
4. Design an expand-migrate-contract workflow to transition fields safely.
5. Handle field renames with aliases, dual-read/dual-write, and precedence rules.
6. Handle type changes with new fields, adapters, or new schema/API versions.
7. Use provider verification, consumer version selectors, and Pact Broker to check consumer versions still supported.
8. Know when to update contracts in Spring Cloud Contract and regenerate stubs/generated tests.

## 2. One Field Can Belong to Multiple Different Contracts

For example, `inventory-service` returns stock levels:

~~~http
GET /api/stocks/SKU-123 HTTP/1.1
Accept: application/json
~~~

Current response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-123",
  "available": 7,
  "legacyStockLabel": "In stock"
}
~~~

`checkout-service` only needs `sku` and `available`; `warehouse-ui` still displays `legacyStockLabel`. The inventory team wants to drop the old field and change `available` from integer to string to align with a legacy system.

A change can affect consumers in different ways:

| Change | Consumer at risk |
| --- | --- |
| Remove `legacyStockLabel` | Warehouse UI fails if the field is treated as required or used for display. |
| Rename `available` to `quantityAvailable` | Old consumers cannot find JSON path `available`. |
| Change `available` from integer to string | Java DTOs may fail deserialization or arithmetic logic changes. |
| Change optional field to always null | Consumers distinguishing null from absent fields may change behavior. |
| Change nullable field to never null | May be safe for some consumers, but not automatically safe for all. |

**A field change can only be evaluated when consumer contracts and behavior are known.** You cannot generalize "adding a field is always safe" or "renaming is just a refactor" across every system.

## 3. Analysis by Request and Response Direction

Before modifying a field, identify who emits and who consumes the data.

### Provider Response

~~~text
Consumer -- request --> Provider
Consumer <-- response -- Provider
~~~

The provider builds the response. If the provider removes or renames a field that a consumer reads, the consumer may fail. This is a classic issue when upgrading response DTOs.

### Consumer Request

The consumer builds the request body. If the consumer renames or drops a field the provider requires, the provider may fail to process the request. Conversely, if the consumer adds a new field the old provider does not know, compatibility depends on how the provider handles unknown fields and schema validation.

### Asynchronous Message

For an `OrderPlaced` event:

~~~text
order-service (producer/provider)
       |
       v
OrderPlaced message
       |
       v
fulfillment-service (consumer)
~~~

If the producer removes or changes the type of a field, it can break old subscribers. When there are multiple subscribers, each subscriber may depend on different fields.

| Field location | Party to check | Question |
| --- | --- | --- |
| HTTP response | Consumer/provider pair | Does the consumer read the field or assume a specific type? |
| HTTP request | Consumer/provider pair | Does the provider require that field or deserialize it using the old type? |
| Event payload | Message provider/consumer | Which subscribers still need the field and which schema version? |
| Message metadata | Producer/consumer adapter | Does the consumer use headers, content type, or discriminators? |

Pacts reflect the interactions declared by consumers. Provider verification runs against real provider code to check those interactions. Therefore, you must publish pacts from relevant consumer versions, not just check the latest consumer.

## 4. Rules for Evaluating a Field Change

A change should be examined across at least six dimensions:

1. **Name:** does the JSON path or property name change?
2. **Type:** does string, integer, decimal, boolean, object, or array change?
3. **Presence:** is the field required, optional, nullable, or defaulted?
4. **Semantics:** do values preserve the same unit, definition, and business meaning?
5. **Consumer scope:** which versions still use the field?
6. **Migration:** can a transition period support both representations side by side?

For example, changing integer VND to string VND keeps the same digits yet changes the JSON type:

~~~json
{"available": 7}
~~~

~~~json
{"available": "7"}
~~~

JSON parsers may reject or coerce depending on configuration. Even if the parser accepts it, comparisons, calculations, and validation in the application may still differ. **Data type is part of the contract**, not an internal detail.

## 5. Compatible Changes vs. Breaking Changes

| Change | Usually compatible? | Conditions |
| --- | --- | --- |
| Add optional response field | Usually yes | Consumers ignore unknown fields; decoders are not strict on unknown fields. |
| Add optional request field | Depends | Provider accepts the field and does not require every client to send it. |
| Remove response field | Usually breaking | Old consumers may still read the field. |
| Remove request field | Depends | Provider may still require the field or validation may reject missing fields. |
| Rename response field | Usually breaking | Consumers still read the old name. |
| Rename request field | Usually breaking | Provider still expects the old name or old consumers send the old name. |
| Change string to integer | Usually breaking | JSON type and deserialization change. |
| Change integer to decimal/object | Usually breaking | Schema and data semantics change. |
| Required field to optional | Can be compatible at provider, but check consumers | Consumers may not handle the absent case. |
| Optional field to required | Usually breaking | Old requests may omit the field. |
| Change null to absent | Depends | Consumers may distinguish the two states. |

The words "usually" and "can" are deliberate. Compatibility depends on serializers, deserializers, validation, matching rules, and real consumer versions. Use pacts to test these assumptions rather than relying on intuition.

## 6. Removing a Field from a Response: Why Does It Easily Break Consumers?

Old response:

~~~json
{
  "sku": "SKU-123",
  "available": 7,
  "legacyStockLabel": "In stock"
}
~~~

New response:

~~~json
{
  "sku": "SKU-123",
  "available": 7
}
~~~

`checkout-service` may only read `available` and remain unaffected. `warehouse-ui` may be reading `legacyStockLabel` for display. If the provider only verifies `checkout`'s pact, the build can stay green even though `warehouse-ui` will fail.

### Types of Consumers That Can Be Affected

- DTOs with required fields or validation requiring the field.
- Java code calling the getter for `legacyStockLabel` and using the value.
- UI rendering the field without a fallback.
- Mappers converting responses to domain objects and requiring non-null values.
- Consumers with logic comparing the old value to select business branches.

### Not Every Field Is Required in Pact

If a consumer does not use a field, do not include it in the pact just to copy the full sample response. A Pact is a contract about **what the consumer needs**, not a snapshot of the entire provider DTO.

Conversely, if the consumer needs the field, the interaction must describe it with an appropriate matcher. When the provider removes the field, provider verification of that consumer's pact will catch the missing field.

## 7. Removing a Field from a Request: Analyzing the Reverse Direction

Suppose the consumer sends:

~~~http
POST /api/reservations HTTP/1.1
Content-Type: application/json

{
  "sku": "SKU-123",
  "quantity": 2,
  "requestedBy": "checkout-service"
}
~~~

The provider wants to drop `requestedBy` because it is no longer used. If the provider stops requiring this field and still accepts old requests, old consumers sending extra `requestedBy` are usually unaffected. However, if the new consumer drops the field while the old provider still validates it as required, the new request may get a 400.

Two changes must be separated:

- **Provider stops depending on the request field:** usually backward-compatible with old consumers, provided the provider still accepts the extra field.
- **Consumer stops sending the request field:** safe only once the provider accepts the absent field or has a fallback/replacement logic.

For requests, the provider ignoring a field does not mean consumers can rename the field unilaterally without a transition phase.

## 8. Renaming a Field: Two-Name Migration

Renaming a field can typically be rolled out via the **expand-migrate-contract** strategy:

1. **Expand:** the provider begins supporting the new name while keeping the old name.
2. **Migrate:** consumers gradually move to the new name and publish new pacts.
3. **Verify:** the provider verifies pacts of both old and new consumers.
4. **Observe:** monitor deployed/released versions and consumers still sending/reading the old name.
5. **Contract:** drop the old name once no dependent consumers remain and support policies allow.

Example: renaming response field `available` to `availableQuantity`.

### Phase 1: Provider Returns Both Names

~~~json
{
  "sku": "SKU-123",
  "available": 7,
  "availableQuantity": 7
}
~~~

Old consumers continue reading `available`; new consumers can read `availableQuantity`. The provider must keep both values synonymous and prevent them from diverging.

### Phase 2: Consumer Migrates

New consumer:

~~~java
int quantity = response.availableQuantity();
~~~

Old consumer still reads:

~~~java
int quantity = response.available();
~~~

Provider CI must verify pacts of both supported consumer versions. New consumers publish pacts reflecting the new field; old pacts continue protecting the old field.

### Phase 3: Drop the Old Field

Only after old consumers have stopped running, reached end-of-support, or migrated:

~~~json
{
  "sku": "SKU-123",
  "availableQuantity": 7
}
~~~

If an old consumer is still within its support window, removing `available` is a breaking change. Do not infer from `main` switching to the new name that every released version has switched too.

## 9. Dual-Read and Dual-Write: Avoiding Two Conflicting Data Sources

During transition, sometimes the provider or consumer must understand both old and new names. There are two directions:

### Dual-Read on the Consumer

The consumer prefers the new field and falls back to the old field:

~~~java
Integer available = response.availableQuantity();
if (available == null) {
    available = response.available();
}
if (available == null) {
    throw new IllegalStateException("Missing stock quantity");
}
~~~

This snippet only illustrates the fallback rule. The actual DTO must allow deserializing both fields; you must clearly define how to handle cases where both appear with different values.

### Dual-Write on the Provider

The provider computes a single domain value and serializes it into both names:

~~~java
int quantity = stock.availableQuantity();
return new StockResponse(
    stock.sku(),
    quantity,
    quantity
);
~~~

Do not maintain two independent variables updated separately, because that can produce contradictory responses:

~~~json
{
  "available": 7,
  "availableQuantity": 5
}
~~~

If both names can appear together, the precedence rule must be documented clearly. Best practice is **a single domain value source**, with multiple names serving merely as temporary compatibility representations.

## 10. Changing a Field Type: Do Not Reuse the Same Name If Semantics Change

For example:

~~~json
{"totalAmount": 125000}
~~~

changed to:

~~~json
{"totalAmount": "125000"}
~~~

Or changed to:

~~~json
{
  "totalAmount": {
    "value": 125000,
    "currency": "VND"
  }
}
~~~

This is a potential breaking change because:

- Jackson may fail to deserialize into the old Java type.
- Consumers may apply arithmetic operators to integer/long.
- Validation may require a number.
- Strings can allow invalid formats like `12O` or commas.
- A new object changes structure and unit semantics.

**Do not change the type at the same JSON path and expect all consumers to adapt automatically.** When type or meaning changes, consider a new field or a new schema/API version.

### Safe Option: New Field with New Type

~~~json
{
  "totalAmount": 125000,
  "amount": {
    "value": 125000,
    "currency": "VND"
  }
}
~~~

New consumers use the `amount` object; old consumers continue using `totalAmount`. The provider keeps both during the transition period, ensuring both represent the same domain value.

### When Is a New Version Needed?

If two types have semantics that cannot coexist safely, for example:

- units change from VND to minor units,
- timestamp changes from local time to UTC instant,
- integer changes to decimal with scale,
- a string status changes to an object containing code and reason,
- an enum is replaced by a structure with new semantics,

then a new field or new API/event version is usually clearer than reusing the same name with a new type.

## 11. Null, Missing, Empty, and Default Are Distinct States

Changing a field can also mean changing how absence is represented:

~~~json
{"discountCode": null}
~~~

~~~json
{}
~~~

~~~json
{"discountCode": ""}
~~~

~~~json
{"discountCode": "NONE"}
~~~

These four cases are not equivalent by default:

| Representation | Possible meaning |
| --- | --- |
| null | Field exists but has no value. |
| Field omitted | Producer did not supply the property. |
| Empty string | String exists with empty content. |
| Sentinel value | A special code defined by the contract. |

Java consumers can behave differently across `String`, `Optional`, primitives, wrapper types, Jackson inclusion, and deserialization settings. Never replace `null` with missing or `0` without checking behavior.

In Pact, accurately describe the state the consumer depends on. If a consumer accepts both absent and null fields, tests must express that; if a consumer requires a non-empty string, a matcher must guard that requirement.

## 12. Nested Objects and Arrays Also Have Field Contracts

Fields can reside inside nested objects:

~~~json
{
  "stock": {
    "quantity": 7,
    "unit": "piece"
  }
}
~~~

Renaming `stock.quantity` to `stock.availableQuantity` is still a rename, even though the top-level response does not change. Deleting `stock.unit` or changing `stock` from an object to an array is also a schema change.

For arrays:

~~~json
{
  "items": [
    {"sku": "SKU-123", "quantity": 2}
  ]
}
~~~

If a consumer needs `items[].quantity`, renaming it to `count` can break mapping for every element. Pact matchers should reflect the elements and fields the consumer actually uses; avoid locking down an entire data list if element count or ordering is not a commitment.

## 13. How Do Pact Consumer Tests Protect Fields?

The consumer declares an interaction for the needed response:

~~~java
import au.com.dius.pact.consumer.Pact;
import au.com.dius.pact.consumer.dsl.PactDslJsonBody;
import au.com.dius.pact.consumer.dsl.PactDslWithProvider;
import au.com.dius.pact.core.model.RequestResponsePact;
import java.util.Map;

@Pact(consumer = "warehouse-ui", provider = "inventory-service")
RequestResponsePact stockResponsePact(PactDslWithProvider builder) {
    return builder
        .given("SKU-123 exists in stock")
        .uponReceiving("Fetch stock information for display")
        .path("/api/stocks/SKU-123")
        .method("GET")
        .headers(Map.of("Accept", "application/json"))
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("sku", "SKU-123")
            .integerType("available", 7)
            .stringType("legacyStockLabel", "In stock"))
        .toPact();
}
~~~

The Pact DSL above illustrates that the consumer needs a string field `legacyStockLabel`. The example value is `In stock`; the type matcher allows the provider to return different string content if the consumer does not depend on exact wording.

**Do not include a field in a pact if the consumer does not use or depend on it.** If `checkout-service` only needs `available`, `checkout`'s pact can describe only `sku` and `available`. `warehouse-ui` is the consumer needing `legacyStockLabel`. That way, provider verification for `warehouse-ui` detects field removal.

### Consumer Tests Must Use the Real Mapper

If the consumer has a DTO and a strict Jackson mapper, run the sample message/response through the actual decoder or adapter in use. Simply asserting JSON bodies with matchers does not guarantee every application deserialization setting is protected.

Example DTO:

~~~java
public record StockView(
    String sku,
    int available,
    String legacyStockLabel
) {}
~~~

If the provider drops `legacyStockLabel` and the consumer mapper requires the field to be non-null, consumer/provider interaction tests can detect the missing field via matchers or behavioral assertions depending on test design. Clearly distinguish which tests protect **schema fields** and which protect **application logic**.

## 14. Provider Verification Detects Removed/Renamed Fields

When Pact Broker provides `warehouse-ui`'s pact, provider verification sends the request against the real `inventory-service`:

~~~text
Pact:
  GET /api/stocks/SKU-123
  expected response includes:
    sku
    available (integer)
    legacyStockLabel (string)

Provider 7.2:
  response includes:
    sku
    available (integer)

Verification:
  FAIL - missing $.legacyStockLabel
~~~

If the provider renames `legacyStockLabel` to `stockLabel` without returning the old alias, the old pact fails because the old JSON path is gone. This is a valuable pre-deployment signal.

### Conditions for Detection

- The consumer ran Pact tests and published the pact under the proper version.
- The pact includes the fields the consumer genuinely needs.
- Provider CI selects pacts of consumer versions still under support.
- Provider verification runs against the real implementation/serializer.
- Results are published linked to the exact provider version.

If any condition is missing, CI may miss the change even with Pact installed in the project.

## 15. Matching Rules and Optional Fields

Pact matching rules distinguish example values from real requirements. For example:

~~~java
.body(new PactDslJsonBody()
    .stringValue("status", "AVAILABLE")
    .integerType("available", 7)
    .stringType("sku", "SKU-123"))
~~~

- **stringValue:** checks a specific value, suitable for a discriminator/status the consumer relies on.
- **integerType:** checks the integer type, allowing actual values to vary.
- **stringType:** checks the string type without locking example wording.

When a field is optional, do not assume using a matcher in the body means the field can disappear. If the consumer truly accepts an absent field, the contract and consumer tests must describe that branch according to the capabilities of your Pact DSL/specification version.

### Objects with Additional Fields

In many cases, Pact matching for JSON objects checks expected keys and permits the provider to include extra keys. This supports additive response evolution. However, if a consumer uses a strict deserializer or JSON schema validation rejecting unknown properties, the consumer can still fail when the provider adds a field.

**Pact provider verification does not automatically run all consumer deserializers.** Consumer tests must verify the actual mapper/decoder to check tolerance to new fields.

## 16. Complete Expand-Migrate-Contract Workflow

~~~mermaid
flowchart TD
    A["Old contract: legacy field"] --> B["Expand: provider supports both old and new"]
    B --> C["New consumer moves to new field"]
    C --> D["Consumer publishes new pact"]
    D --> E["Provider verifies old and new pacts"]
    E --> F["Monitor deployed/released versions"]
    F --> G{"Supported consumer still uses old field?"}
    G -->|Yes| F
    G -->|No| H["Announce deprecation and end of support"]
    H --> I["Contract: remove old field"]
    I --> J["Verify all relevant consumer versions"]
~~~

### Phase 1 — Expand

The provider adds the new field or new alias while keeping the old field. Old consumers keep working. Do not change the type of the old field at the same path.

### Phase 2 — Migrate

New consumers switch to the new field, updating DTOs, validation, and business logic. Consumer tests publish new pacts reflecting the new field.

### Phase 3 — Verify and Observe

Provider CI verifies pacts of deployed/released consumer versions, `main` branch, and required branches. Teams monitor real migration progress rather than looking at a single green consumer build.

### Phase 4 — Deprecate

Announce that the old field will be removed, providing a deadline and upgrade instructions. If external partners exist, align schedules and support windows.

### Phase 5 — Contract

Remove the old field only once consumers needing it have migrated or passed end-of-support. After the change, run provider verification against the required pact set and run `can-i-deploy` for the target environment.

## 17. Java/Spring Structures Supporting Field Migration

A transition-period DTO can retain both fields:

~~~java
public record StockResponse(
    String sku,
    Integer available,
    Integer availableQuantity
) {}
~~~

Service mapping uses a single domain value:

~~~java
int quantity = stock.getAvailableQuantity();

return new StockResponse(
    stock.getSku(),
    quantity,
    quantity
);
~~~

Do not let controllers and serializers compute two separate values. A single domain value serving as the source for both old and new names prevents drift.

For requests, a DTO can accept both fields and normalize at the boundary:

~~~java
public record ReserveRequest(
    String sku,
    Integer quantity,
    Integer requestedQuantity
) {
    public int normalizedQuantity() {
        if (quantity != null && requestedQuantity != null
                && !quantity.equals(requestedQuantity)) {
            throw new IllegalArgumentException(
                "Conflicting quantity fields");
        }
        Integer value = requestedQuantity != null
            ? requestedQuantity : quantity;
        if (value == null || value <= 0) {
            throw new IllegalArgumentException(
                "A positive quantity is required");
        }
        return value;
    }
}
~~~

This is an example normalization rule; custom Jackson deserializers or separate validation may be needed depending on the API. **If both old and new fields are sent with different values, there must be a clear rule**: reject, prefer the new field, or apply another compatibility policy. Silently picking one value can mask client bugs.

## 18. Changing Data Types: Strategies by Magnitude of Change

### Changing Serialization Only While Preserving Semantics

For example, changing integer `available` to decimal `7.0`. Even though both values represent the same count, JSON type and scale semantics differ. If consumers expect an integer, this can still be a breaking change. You can retain the old integer and add a new field or version the schema.

### Changing Units

For example, duration from seconds to milliseconds:

~~~json
{"duration": 30}
~~~

~~~json
{"duration": 30000}
~~~

The type remains integer, yet semantics change by 1000x. A type matcher will not detect it. You need unit-explicit field names (`durationSeconds`, `durationMillis`) or explicit schema versioning and migration.

### Changing String Date to Epoch Number

~~~json
{"occurredAt": "2026-12-12T10:15:30Z"}
~~~

~~~json
{"occurredAt": 1797070530}
~~~

Old consumers may deserialize strings into `Instant`/`OffsetDateTime`, yet fail to parse epoch numbers with the same mapper. Adding a new field like `occurredAtEpochSeconds` is usually easier to transition.

### Changing Enum/String to Object

~~~json
{"status": "REJECTED"}
~~~

~~~json
{
  "status": {
    "code": "REJECTED",
    "reason": "INSUFFICIENT_STOCK"
  }
}
~~~

This changes both structure and semantics. Use a new field like `statusDetail` or a new API/event version; do not reuse `status` and hope Jackson figures it out.

## 19. When Is a New API Version or Event Schema Version Needed?

Not every change needs a new version. A pragmatic guideline:

| Change | Can use additive migration? | Consider a new version when |
| --- | --- | --- |
| Add optional field | Usually yes | Old consumers enforce strict schemas or semantics change. |
| Rename field | Usually yes via alias/dual field | Cannot maintain two names or semantic conflict exists. |
| Remove field | Can deprecate first | Field must be dropped immediately and old consumers cannot stay compatible. |
| Change JSON type | Usually better to add a new field | Old and new types cannot coexist safely. |
| Change unit/meaning | Should use new field/version | Values share the same type but have incompatible meanings. |
| Change message envelope | Usually requires new schema/event version | Old decoders cannot distinguish or process safely. |

A new version can be an endpoint version, media type, event `schemaVersion`, new event type, or a contract revision per organizational policy. Choose a mechanism that makes parsing clear for consumers and lets producers support both in parallel during transition.

## 20. Spring Cloud Contract: Updating Contracts When Fields Change

Spring Cloud Contract (SCC) also describes request/response contracts and generates provider tests/stubs from the contract DSL. When a field changes, you must update the **contract source** and regenerate artifacts via the SCC pipeline.

Example Groovy DSL for the old response:

~~~groovy
Contract.make {
    description "Get stock with legacy label compatibility"
    request {
        method GET()
        urlPath("/api/stocks/SKU-123")
    }
    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            sku: "SKU-123",
            available: 7,
            legacyStockLabel: "In stock"
        )
    }
}
~~~

During the expand phase, a new contract can describe both fields:

~~~groovy
Contract.make {
    description "Stock response supporting new field name"
    request {
        method GET()
        urlPath("/api/stocks/SKU-123")
    }
    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            sku: "SKU-123",
            available: 7,
            availableQuantity: 7,
            legacyStockLabel: "In stock"
        )
    }
}
~~~

These examples are illustrative contract DSLs; exact consumer/producer matcher syntax must match your Spring Cloud Contract version. With SCC, determine who owns contract sources, how artifacts are versioned, and how generated provider tests are updated. **Editing a local stub without updating the contract source** causes the next generation run to overwrite your change.

### Pact and SCC Distribute Contracts Differently

| Topic | Pact | Spring Cloud Contract |
| --- | --- | --- |
| Contract | Consumer-generated pacts per consumer/provider pair. | Contract DSL managed in a repository/artifact. |
| When field changes | Consumer updates interaction and publishes new pact. | Contract owner updates DSL and rebuilds generated tests/stubs. |
| Provider check | Pact verifier fetches pacts of selected consumer versions. | Generated provider tests verify implementation against DSL. |
| Stub distribution | Pact mock server or corresponding tooling. | Stub artifact/Stub Runner per SCC workflow. |

Do not confuse SCC-generated stubs with Pact Broker pact versions; if a project uses both, manage each via its own workflow.

## 21. Pact Broker and the Set of Consumer Versions to Protect

When a provider intends to drop an old field, it must identify all relevant consumer versions. A typical policy uses selectors:

- **mainBranch:** pacts of consumer versions on the main branch.
- **deployedOrReleased:** pacts of versions recorded by the Broker as deployed or released.
- **matchingBranch:** pacts of a consumer branch matching the provider branch during coordinated development.

Multiple selectors typically combine as a union of selected version sets. The goal is to prevent the provider from verifying only the `main` branch while old consumers remain running in production.

For example:

~~~text
warehouse-ui W1: deployed production, uses legacyStockLabel
warehouse-ui W2: main branch, moved to stockLabel
checkout C4: deployed production, does not use legacyStockLabel

inventory provider 7.2:
  mainBranch + deployedOrReleased
~~~

If the provider removes `legacyStockLabel`, pact W1 must be selected and verification must fail until the consumer migrates or reaches end-of-support. Pact W2 and checkout C4 may pass, yet they cannot stand in for W1.

### Pending/WIP Is Not a Way to Bypass Old Consumers

Pending pacts and WIP pacts help manage new contracts under development per Broker policy. They do not turn a mismatch on a supported consumer version into a PASS. Do not use pending to ignore old pacts that may still be in production.

## 22. CI/CD Sequence When Removing or Changing Fields

~~~mermaid
flowchart TD
    A["Identify field and dependent consumers"] --> B["Current consumer tests/pacts"]
    B --> C["Provider adds new field or alias"]
    C --> D["Publish pacts of new consumer versions"]
    D --> E["Provider verifies old + new pacts"]
    E --> F["Monitor deployed/released versions"]
    F --> G{"Supported consumer still uses old field?"}
    G -->|Yes| F
    G -->|No| H["Announce deprecation / end of support"]
    H --> I["Provider removes old field"]
    I --> J["Re-verify supported pact set"]
    J --> K["can-i-deploy to target environment"]
    K --> L["Deploy and record version"]
~~~

Responsibilities should be divided:

**Consumer team**

1. Identify where the field is used across DTOs, mappers, and business logic.
2. Add tests for both old/new fields if transition is needed.
3. Publish the pact with an immutable consumer version.
4. Release/deploy the new consumer per workflow.

**Provider team**

1. Keep the old field and add the new field or support aliases.
2. Run provider verification against pacts of both old and new versions.
3. Publish verification results attached to the provider version.
4. Track migration, support windows, and deployment/release records.
5. Remove the old field only once policy permits.

**Release/Platform pipeline**

1. Use selectors reflecting the consumer versions that must be protected.
2. Run `can-i-deploy` for the target version/environment.
3. Record deployment after rollout succeeds.
4. Never mark a build PASS if pacts fail to download or zero interactions are verified within the required scope.

## 23. Common Migration Mistakes

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Old consumer fails after provider deploy | Provider removed a field still in use | Restore alias/old field, check old version's pact. |
| New Pact PASSES yet production fails | Verified only `main` pact, skipped deployed consumer | Add deployed/released selectors and lifecycle records. |
| Renamed field has different values in old and new fields | Two data sources computed separately | Produce one domain value and serialize into both names. |
| Consumer reads wrong value after type change | Jackson coercion/defaults differ by environment | Use explicit types, test with production ObjectMapper. |
| `0` in response treated as no data | Primitive/wrapper/null/default semantics confused | Distinguish `0`, `null`, missing, and empty. |
| New field fails deserialization in old consumer | Strict unknown-property validation | Test actual decoder; consider versioning/negotiation if needed. |
| New request gets 400 | Old provider still requires removed field | Deploy provider supporting optional/alias before migrating consumer. |
| SCC generated tests still check old schema | Contract source not updated or stale artifact | Update contract source, rebuild, and publish proper stub version. |
| Pact fails to detect rename | Consumer pact does not contain that field | Ensure pact reflects fields the consumer actually uses. |
| Provider CI green even though old consumer fails | Selector missed version or pact not published | Check selected pact set and Broker records. |
| Both field names sent with different values | No precedence rule | Reject conflicts or define normalization rule. |

## 24. Case Study Exercise

`inventory-service` returns:

~~~json
{
  "sku": "SKU-123",
  "available": 7,
  "legacyStockLabel": "In stock"
}
~~~

Three consumers:

| Consumer version | Dependency |
| --- | --- |
| `checkout 4.7` | Reads `available` as integer. |
| `warehouse-ui 2.3` | Reads `legacyStockLabel` for display. |
| `checkout 4.8` | Reads `available` as integer and starts using `availableQuantity` if present. |

Provider wants to:

1. Remove `legacyStockLabel`.
2. Rename `available` to `availableQuantity`.
3. Change `availableQuantity` from integer to object `{ value, unit }`.

### Task A — Classification

- Removing `legacyStockLabel` can break `warehouse-ui 2.3`.
- Renaming `available` can break `checkout 4.7`.
- Changing integer to object can break all checkout versions still reading integer.

These are changes requiring migration; do not bundle them into a single deployment without a compatibility phase.

### Task B — Propose Expand

Provider temporarily returns:

~~~json
{
  "sku": "SKU-123",
  "available": 7,
  "availableQuantity": 7,
  "availableAmount": {
    "value": 7,
    "unit": "piece"
  },
  "legacyStockLabel": "In stock"
}
~~~

Only use new fields with clearly defined semantics. A single domain quantity source produces both old and new values.

### Task C — Verify

1. `checkout 4.7` pact protects integer `available`.
2. `warehouse-ui 2.3` pact protects string `legacyStockLabel`.
3. `checkout 4.8` pact protects `availableQuantity` or the new structure it uses.
4. Provider CI selects deployed/released versions and the `main` branch.
5. Provider verification must run against real code, not mocked controller responses.

### Task D — Contract

Only remove `available` and `legacyStockLabel` after relevant consumers have migrated or reached end-of-support, and provider verification plus deployment gates have sufficient evidence. If rollback to `checkout 4.7` may be needed, retain old fields during the rollback window.

### Self-Check Questions

1. Is adding a new response field always safe for old consumers?
2. Is changing `available` from integer to string while keeping the same name a breaking change?
3. Is it safe for a consumer to remove a request field if the provider still validates that field as required?
4. Does a PASSing pact for `checkout 4.8` prove `warehouse-ui 2.3` is unaffected?
5. If old and new fields coexist, why is a single domain value source required?

**Answers:** (1) No, strict deserializers/schema validation can reject unknown fields. (2) It can be breaking because the JSON type changes. (3) No. (4) No, `warehouse-ui`'s pact is needed. (5) To avoid two conflicting values.

## 25. Checklist Before Removing, Renaming, or Changing a Field Type

- [ ] Identify whether the field is in a request, response, event payload, or metadata.
- [ ] Find deployed/released and still-supported consumer versions.
- [ ] Identify which consumers actually read/write the field, not just looking at the provider DTO.
- [ ] Identify current JSON type, nullability, required/optional status, and semantics.
- [ ] Check relevant unit, integration, and contract tests.
- [ ] Consumer pacts protect the fields/types the consumer actually needs.
- [ ] Provider verification selects pacts of still-supported consumer versions.
- [ ] If renaming, include a phase supporting both alias/old name and new name.
- [ ] If changing type, consider a new field or a new schema/API version.
- [ ] If dual-reading, define fallback and handling when the two fields conflict.
- [ ] If dual-writing, use a single domain value for both representations.
- [ ] Distinguish `null`, missing, empty, `0`, and default.
- [ ] Use production mappers/serializers in appropriate consumer/provider tests.
- [ ] Update Spring Cloud Contract sources and generated artifacts when the project uses SCC.
- [ ] Publish traceable pact versions and verification results.
- [ ] Use `mainBranch`/`deployedOrReleased`/`matchingBranch` according to policy.
- [ ] Provide deprecation notices and support windows.
- [ ] Account for rolling/canary/rollback and partner/mobile versions.
- [ ] Run `can-i-deploy` for the target provider version/environment.
- [ ] Remove the old field only after no dependent consumers remain and migration evidence exists.

## 26. Summary

**Removing, renaming, or changing a field's type is a contract change at the boundary between services.** Safety depends on who produces the field, who uses it, data types, and which consumer versions remain supported.

Common transition strategy:

~~~text
Old contract
    -> Expand: add new field/alias, keep old field
    -> Migrate: consumers update DTOs and logic
    -> Publish new pact per consumer version
    -> Provider verifies old + new pacts
    -> Observe deployments/releases and support windows
    -> Deprecate old field
    -> Contract: remove old field after no dependencies remain
    -> can-i-deploy and rollout
~~~

Three principles to remember:

1. **Do not rename or change type at the same field path without migration.** Old consumers may still require the original name and type.
2. **Do not treat the `main` branch as the entire consumer population.** Pacts of deployed/released and supported versions must be selected for provider verification.
3. **Do not drop an old field just because new consumers have switched.** Use expand-migrate-contract, deprecation, provider verification, and `can-i-deploy` to confirm when it is safe.

When managing field evolution with Pact/Pact Broker or Spring Cloud Contract, Java/Spring teams can catch breaking changes before deployment, support multiple consumer versions during transitions, and retire old contracts through an evidence-based process.
