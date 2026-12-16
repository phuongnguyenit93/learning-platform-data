# Backward and Forward Compatibility by Communication Direction

When an API or message schema changes, the question "is this change backward compatible?" is often not specific enough. A system has at least two roles: a **data writer/sender** and a **data reader/receiver**. A change may be safe in the new writer → old reader direction, yet unsafe in the old writer → new reader direction. It can also be safe for an HTTP response while breaking an HTTP request, or compatible with one consumer while incompatible with another.

For example, `pricing-service` adds a `discountAmount` field to its response. An old consumer can ignore the new field and continue working. However, a new consumer written to require reading this field may not work with an old provider that does not return it yet. The same change can be **forward compatible with the old consumer** while **not backward compatible with the new consumer**.

This lesson belongs to the **Contract Evolution** chapter in the `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING` module. The context is Java/Spring contract testing using Pact, Pact Broker, and Spring Cloud Contract; the goal is to evaluate changes along the exact communication direction, design consumer/provider tests, manage versions, and deploy safely through CI/CD.

**First rule:** always specify "who is the writer, who is the reader, which version writes, and which version reads." Only then attach backward/forward labels. Do not use these two terms as absolute labels for a field or an API without specifying the data direction.

## 1. Definitions by Writer and Reader

In schema evolution, a common convention is:

- **Backward compatible:** a new reader can read data produced by an old writer. In other words, the new reader version still understands the old format.
- **Forward compatible:** an old reader can read data produced by a new writer. The old reader version tolerates the new format.
- **Full compatible:** both conditions above hold true.
- **Breaking/incompatible:** at least one direction that must be supported fails to work.
- **Unknown/not verified:** there is not yet enough evidence to conclude; this is neither PASS nor a verified mismatch.

```mermaid
flowchart TD
    W1[Old writer version] --> D1[Old format data]
    D1 --> R2[New reader version]
    W2[New writer version] --> D2[New format data]
    D2 --> R1[Old reader version]
    D1 --> R1[Old reader version]
    D2 --> R2[New reader version]
    R2 --> B[Backward: new reader reads old data]
    R1 --> F[Forward: old reader reads new data]
```

This convention is especially common when discussing event/message schema evolution. However, in API design, some teams use "backward compatible API change" from the provider or consumer perspective without specifying reader/writer. To avoid ambiguity, this lesson uses the **writer/reader definition** and always states the exact version pair.

### 1.1. Two-Way Matrix

| Writer | Reader | Question | If readable |
|---|---|---|---|
| Old | New | Does the new reader understand the old payload? | Backward compatible |
| New | Old | Does the old reader understand the new payload? | Forward compatible |
| Old | Old | Does the current baseline work? | Baseline |
| New | New | Do the new versions work together? | Current-version compatibility |

Testing only the new/new pair does not prove rollout readiness. In rolling or blue-green deployments, old and new versions can run simultaneously; cross pairs that can occur in practice must be tested.

## 2. Why Analyze Each Communication Direction?

A Spring application can simultaneously send HTTP requests, receive HTTP responses, publish Kafka messages, and consume RabbitMQ messages. Writer/reader roles differ on each path:

| Communication path | Writer | Reader |
|---|---|---|
| HTTP request | Consumer/client | Provider/server |
| HTTP response | Provider/server | Consumer/client |
| Service-emitted event | Producer | Subscriber/consumer |
| Command sent over queue | Sender | Command-handling receiver |
| Message response/reply | Reply-emitting service | Reply-receiving client |
| Database event/outbox | Event-writing service | Relay/broker/consumer |

For example, `checkout-service` is a consumer of `pricing-service` on an HTTP request, yet it is a provider of an API called by `mobile-app`. The same service can play both roles across different interactions.

**Do not conclude "pricing-service is backward compatible" without identifying which data it is writing or reading.** Changing how a provider reads a request differs from changing how it writes a response.

## 3. HTTP Request: Consumer Writes, Provider Reads

For an HTTP request:

- The consumer creates the request (writer).
- The provider parses and processes the request (reader).

Suppose the old request is:

```http
POST /v1/quotes
Content-Type: application/json

{
  "sku": "SKU-42",
  "quantity": 2
}
```

The new consumer version adds an optional field:

```json
{
  "sku": "SKU-42",
  "quantity": 2,
  "channel": "WEB"
}
```

Evaluating both directions:

- **New provider reads old request:** if `channel` is optional and the provider has a valid default, the new provider can continue handling the old payload. This is backward compatibility in the new reader/provider ← old writer/consumer direction.
- **Old provider reads new request:** if the old provider ignores unknown fields, the new request can work. If the old provider uses a strict schema and rejects unknown fields, forward compatibility is broken.

### 3.1. Is Adding a Request Field Always Safe?

No. You must check:

1. Does the old provider reject unknown fields?
2. Is the new field truly optional?
3. How does the new provider handle the field when it is absent?
4. Does the default value preserve the old semantics?
5. Is there validation, signing, or canonicalization that depends on the entire body?
6. Is there a gateway, WAF, or schema validator in front of the provider?

If the new `channel` changes pricing, yet the old provider ignores it, the request may be accepted while the business result is wrong. "No parse error" is not enough to prove business compatibility.

### 3.2. Adding a Required Field to a Request

If the new provider requires `channel` to be present, an old consumer will still send a body without that field. The new provider cannot read the old request, so the change is **not backward compatible** with the old consumer.

A safe rollout sequence is usually:

1. Deploy the provider first, accepting both old and new requests.
2. Have consumers start sending the new field.
3. Observe consumer versions that have migrated.
4. Only after no supported old consumers remain, consider requiring the field in the next version/API.

Do not release a new provider requiring a field that old consumers cannot send yet.

## 4. HTTP Response: Provider Writes, Consumer Reads

For an HTTP response:

- The provider creates the response (writer).
- The consumer parses and uses the response (reader).

Old response:

```json
{
  "quoteId": "Q-100",
  "amount": 250000,
  "currency": "VND"
}
```

New provider adds a field:

```json
{
  "quoteId": "Q-100",
  "amount": 250000,
  "currency": "VND",
  "expiresAt": "2026-12-12T04:00:00Z"
}
```

Both directions:

- **New consumer reads old response:** if the new consumer treats `expiresAt` as optional or has a default, it can still read the old payload. This is backward compatibility in the new reader/consumer ← old writer/provider direction.
- **Old consumer reads new response:** if the old consumer ignores unknown fields, it can continue working. This is forward compatibility in the old reader/consumer ← new writer/provider direction.

### 4.1. Adding a Response Field Is Often Forward Compatible

Many JSON consumers ignore unknown fields, so adding a response field is often low-risk for old consumers. However, do not assume it by default:

- Some deserializers enable fail-on-unknown-properties.
- A consumer may use a strict JSON schema.
- A generated client may have validation or a custom mapper.
- The response may be signed/canonicalized and its checksum may depend on the content.
- The new field may collide with a field name already used in another version.

You must test with the **actual consumer parser/config**. For instance, Jackson can be configured differently between the application and tests; do not rely on the defaults of a manually instantiated mapper in a unit test.

### 4.2. New Consumer Requires the New Field

If the new consumer calls `response.expiresAt()` without handling null/absent, an old provider still returning the old response will not satisfy it. This is a lack of backward compatibility in the old provider → new consumer direction.

You can use:

- An optional field with a sensible fallback.
- An explicit default with the same semantics.
- Deploying the provider first so it returns the new field.
- A new API version if no safe default exists.

Do not make a field nominally optional if the business logic cannot function without it.

## 5. Reading the Request and Response Matrices Separately

An HTTP interaction has both a request and a response. A change can be compatible on the request side while breaking the response side.

| Change | Request consumer → provider | Response provider → consumer | Primary risk |
|---|---|---|---|
| Add optional request field | New provider must accept old body; old provider may need to ignore new field | Not directly involved | Strict request validation |
| Add optional response field | Not directly involved | Old consumer must tolerate unknown field; new consumer must tolerate old response missing field | Strict deserialization / null |
| Remove request field | New provider may stop reading old field; old consumer still sends it | Not directly involved | Old consumer and new provider |
| Remove response field | Not directly involved | Old consumer may still need the field | Runtime null/missing |
| Change type | Both old and new readers must understand new/old types | Consumer parser must understand both | Usually breaking |
| Change path/method | Old and new providers must have corresponding routes | Response is never sent if routing fails | Routing/404/405 |
| Change status code | Request may still be accepted | Consumer may only handle the old status | Error handling |

An API can be called "backward compatible" on a response direction yet be incompatible with old requests. Therefore, when reviewing a contract change, separate each direction instead of applying one label to the whole endpoint.

## 6. Message/Event: Schema Compatibility Depends on Who Writes and Who Reads

In an event-driven architecture:

- The producer emits events (writer).
- The consumer subscription receives and deserializes events (reader).

Suppose the old event is:

```json
{
  "eventType": "order.created",
  "schemaVersion": 1,
  "orderId": "ORD-42",
  "total": 250000
}
```

The new producer adds a `currency` field:

```json
{
  "eventType": "order.created",
  "schemaVersion": 2,
  "orderId": "ORD-42",
  "total": 250000,
  "currency": "VND"
}
```

By the writer/reader convention:

- **Backward:** the new consumer can read the old event, having a valid default/fallback when `currency` is absent.
- **Forward:** the old consumer can read the new event, i.e., ignore the unknown `currency` field.
- **Full:** both directions work.

An important point: Schema Registry may use the terms backward/forward/full based on whether a **new schema can read data written with an old schema** and vice versa. You must read the exact compatibility mode and format (Avro, Protobuf, JSON Schema), because the specific rules are not identical across all formats.

### 6.1. Adding a Field in an Event

A new field may require:

- A default value in the new reader schema.
- Old consumer rules to ignore unknown fields.
- Defined nullable/optional semantics.
- Updating the event schema version if required by policy.
- Testing both old and new payloads through the production serializer/deserializer.

If the new field is required to understand the event, an old consumer that ignores it may misprocess business logic even if deserialization succeeds. **Being parseable does not mean being understood correctly.**

### 6.2. Event Consumers Can Run Multiple Versions Concurrently

A Kafka consumer group rolling deployment can have old and new instances coexisting for a period; RabbitMQ can also have multiple consumer instances on different versions. A producer should not emit a new schema that old readers cannot process if they still receive messages.

This is why you must test **new producer → old consumer** (forward) during rollout, not just test the new consumer with the new event.

## 7. Types of Schema Changes and Risk Levels

| Change | Backward (new reader reads old writer) | Forward (old reader reads new writer) | Notes |
|---|---|---|---|
| Add optional field with default | Usually possible | Usually possible if old reader ignores unknown | Must test parser/config |
| Add required field | New reader may fail on old payload missing field | Old reader may ignore new field | Usually not full |
| Remove optional field | New reader can accept old field being dropped | Old reader may need field from new writer | Depends on consumer |
| Remove required field | New reader may not need old field | Old reader may fail due to missing field | High risk |
| Rename field | Can support alias/default | Old reader usually does not understand new name | Usually breaking without dual-write |
| Change type string ↔ number | May require coercion | Old parser may fail | Do not rely on implicit coercion |
| Add enum value | New reader usually understands old values | Old reader may reject new enum | A common pitfall |
| Change/remove enum value | New reader can support alias | Old reader may fail | Requires migration |
| Change unit/meaning of field | Type stays right but semantics are wrong | Type stays right but semantics are wrong | Breaking at business layer |
| Change timestamp/timezone format | New parser can support multiple formats | Old parser may fail to parse | Test timezone and precision |

This table is a guideline, not an automatic rule for every schema registry. A change is considered compatible only when the **actual reader and the semantics the consumer needs** accept it.

## 8. Optional, Nullable, and Default Are Not the Same

These three concepts are frequently conflated:

- **Absent/optional:** the field may be omitted from the payload.
- **Nullable:** the field is present with JSON value `null`, or the schema allows null.
- **Default:** the reader/schema applies a value when data is missing according to a defined rule.

For example:

```json
{"quoteId":"Q-100"}
```

is different from:

```json
{"quoteId":"Q-100","expiresAt":null}
```

and different from:

```json
{"quoteId":"Q-100","expiresAt":"2026-12-12T04:00:00Z"}
```

If a new consumer uses `expiresAt` to calculate remaining time, it must decide:

- Does an absent field mean the quote never expires, or that the old provider does not know the field yet?
- Does null mean there is no expiry, or that the data has not been computed yet?
- Is the default applied in the consumer or in the schema decoder?
- Must the timestamp have a UTC offset, or is local time allowed?

A wrong default can let data parse successfully while producing wrong business logic. For example, defaulting `expiresAt` to "one hour from now" can turn a non-expiring quote into a self-expiring quote.

### 8.1. Illustrative Java DTO

```java
public record QuoteResponse(
    String quoteId,
    BigDecimal amount,
    String currency,
    Instant expiresAt
) {}
```

If the old provider does not send `expiresAt`, Jackson may supply null for the record depending on configuration/constructor handling. The consumer must handle null/absent according to agreed semantics; do not assume a non-null Java type guarantees the wire field is always present.

If you need to distinguish absent from explicit null, a plain DTO may not suffice; you must use a custom deserializer/JSON tree or a wrapper representing presence. This is a domain-specific choice.

## 9. Enums and New Values: Small Changes That Can Break Consumers

The provider adds a status:

```json
{"status":"PENDING"}
```

While the old consumer only has:

```java
enum QuoteStatus {
    CREATED,
    ACCEPTED,
    EXPIRED
}
```

If the consumer uses `Enum.valueOf` or Jackson strict enum handling, the value `PENDING` may throw an exception. Structurally in JSON, the field is still a string; yet the old reader does not understand the new value.

Ways to handle this:

- Consumer uses an unknown/default enum value when business logic permits.
- Add the enum value and deploy the consumer before the provider emits the new value.
- Provider emits the new value only when it knows the corresponding consumer supports it.
- Separate the API/event version if semantics change significantly.
- Contract tests must cover unknown enum behavior if the consumer needs to handle it.

**Do not** force every unknown enum to `CREATED` or a wrong default state just to make parsing succeed. The fallback must be business-safe.

## 10. Field Renaming and Dual-Read/Dual-Write Strategy

Renaming `orderId` to `id` looks simple in code:

```json
{"orderId":"ORD-42"}
```

to:

```json
{"id":"ORD-42"}
```

However, an old consumer reading `orderId` may fail. A controlled evolution approach:

**Phase 1 — provider dual-write:** return both fields.

```json
{
  "orderId":"ORD-42",
  "id":"ORD-42"
}
```

**Phase 2 — consumer dual-read:** the new consumer prefers `id` but still reads `orderId`.

**Phase 3 — track adoption:** confirm consumers have switched to `id`.

**Phase 4 — remove the old field:** only when no supported consumer needs `orderId` anymore, and contract/deployment evidence proves it.

For event streams, dual-write can increase payload size and requires defining which field is canonical. If the two fields have conflicting values, the consumer will not know which one to trust. The provider must guarantee they stay consistent during the transition period and test this invariant.

## 11. Changing Endpoints, Headers, and Status Codes Is Also Schema Evolution

Compatibility does not reside solely in the JSON body.

### 11.1. Changing HTTP Path

Old consumer calls `/v1/quotes`, new provider only has `/v2/quotes`. The new provider no longer has the old route, so it is not backward compatible with the old consumer.

Strategy:

1. Add route `/v2/quotes` while keeping `/v1/quotes`.
2. New consumers switch to V2.
3. Verify consumer versions using V1/V2.
4. Collect usage/deployment evidence.
5. Deprecate and only then remove V1.

### 11.2. Adding a Request Header

New consumer sends `X-Market: VN`. New provider can accept old requests missing the header using a default; old provider may ignore the new header. If the header determines pricing/tax, ignoring it can produce wrong results even though the request does not error.

### 11.3. Status Codes and Error Bodies

A consumer might handle `404` but not `410`; changing the status can break error-handling flows. Similarly, changing `code=SKU_NOT_FOUND` to `ITEM_MISSING` can break a consumer switch statement even though the response is still JSON.

Contracts should describe the error codes/statuses the consumer actually depends on. Adding a new error code also requires checking whether the consumer handles unknown codes safely.

## 12. Evaluating Compatibility by Direction in Rolling Deployments

Suppose both provider `pricing-service` and consumer `checkout-service` deploy multiple replicas.

During rollout, the following can exist concurrently:

- Old provider P1 and new provider P2.
- Old consumer C1 and new consumer C2.

If the load balancer or service discovery allows any replica to communicate with any other, these pairs can occur:

| Consumer | Provider | Can occur during rollout? |
|---|---|---|
| C1 | P1 | Yes, baseline |
| C1 | P2 | Yes, old consumer calls new provider |
| C2 | P1 | Yes, new consumer calls old provider |
| C2 | P2 | Yes, new versions synchronized |

For a safe rollout, C2/P2 passing is not enough. You need to know whether **C1/P2 and C2/P1** are supported, or design the rollout to prevent those pairs.

```mermaid
flowchart TD
    C1[Old Consumer C1] --> P1[Old Provider P1]
    C1 --> P2[New Provider P2]
    C2[New Consumer C2] --> P1
    C2 --> P2
    P1 --> X[Compatibility matrix]
    P2 --> X
```

### 12.1. Expand-Contract Deployment

A common sequence:

1. **Expand provider:** new provider accepts old and new requests, returns old response plus new fields if needed.
2. Deploy provider P2.
3. **Expand consumer:** consumer C2 can read old and new responses; begins using new fields if available.
4. Deploy consumer C2.
5. Confirm no C1/old consumers still need the old behavior.
6. **Contract:** remove old route/field/logic in a subsequent provider release.

This is a safe strategy when temporary compatibility can be maintained. Not every change allows dual support; in such cases, separate endpoint/topic versioning and coordinated rollouts are needed.

## 13. Pact: Checking Interactions Based on Consumer Needs

A Pact consumer-driven contract focuses on **the interactions a consumer actually uses**, not the entire provider schema. Consumer tests generate the pact; the provider verifier takes the pact and checks the real response.

Example Pact consumer interaction for a quote:

```java
@Pact(consumer = "checkout-service")
RequestResponsePact createQuote(PactDslWithProvider p) {
    return p
        .given("SKU-42 is available")
        .uponReceiving("checkout requests a quote")
        .path("/v1/quotes")
        .method("POST")
        .headers(Map.of(
            "Content-Type", "application/json"
        ))
        .body(new PactDslJsonBody()
            .stringValue("sku", "SKU-42")
            .integerType("quantity", 2))
        .willRespondWith()
        .status(201)
        .body(new PactDslJsonBody()
            .stringType("quoteId", "Q-100")
            .numberType("amount", 250000)
            .stringValue("currency", "VND"))
        .toPact();
}
```

This is an illustrative DSL example; matcher overloads, imports, and the Pact specification must match your Pact JVM version. `integerType` checks the numeric type without locking the exact value. If the consumer depends on `currency=VND`, an exact matcher is appropriate; if it handles multiple currencies, a broader matcher may fit better.

### 13.1. What Can Pact Detect?

- New provider removes a field the consumer needs: provider verification fails.
- Provider changes type: matcher/type check fails.
- Provider changes status/path/header: interaction mismatch.
- New consumer adds an interaction: provider must prove it satisfies that interaction.

### 13.2. Pact Does Not Automatically Check Every Schema Direction

If an old consumer can read a new response yet the old pact has no interaction representing the added field, provider verification may fail to detect that the old consumer has a strict deserializer. You need **consumer parser compatibility tests** or to run the old consumer against the new payload generated by the new provider.

Similarly, a new provider reading an old request may need direct testing with old payloads, especially if the new contract only describes requests from the new consumer.

## 14. Spring Cloud Contract and Generated Provider Tests

Spring Cloud Contract can describe requests/responses and generate provider tests along with stubs. Groovy DSL example:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Checkout creates a quote"

    request {
        method POST()
        url "/v1/quotes"
        headers {
            contentType(applicationJson())
        }
        body(
            sku: "SKU-42",
            quantity: 2
        )
    }

    response {
        status CREATED()
        headers {
            contentType(applicationJson())
        }
        body(
            quoteId: "Q-100",
            amount: 250000,
            currency: "VND"
        )
    }
}
```

Contract sources can live in the producer repo; generated provider tests execute requests and assert responses. Stub Runner lets consumer tests use stubs generated from the same contract.

To check backward/forward compatibility, beyond current/current contracts, you must prepare **fixtures or contracts representing old versions**. SCC generated tests from a single new contract do not automatically verify all old/new payloads in both directions unless those cases are defined.

### 14.1. Consumer Contracts Do Not Replace Schema Evolution Tests

If the new `checkout-service` also reads `expiresAt`, a new contract can verify the provider returns that field. But to know whether the new checkout can still read old responses, you must run the decoder/consumer against old payloads. To know whether the old checkout can read new responses, you must run the old consumer version or old decoder against new payloads.

These are distinct checks, which can use a fixture compatibility suite or versioned contract artifacts.

## 15. Testing the Version Matrix with Payload Fixtures

A useful fixture set stores payloads by schema/version:

```text
src/test/resources/compatibility/
  quote-response-v1.json
  quote-response-v2.json
  quote-request-v1.json
  quote-request-v2.json
```

The new consumer can run its parser on the v1 response payload to prove backward compatibility. The old consumer or old version parser can run on the v2 response payload to prove forward compatibility.

Consumer parser example:

```java
class QuoteResponseCompatibilityTest {

    private final ObjectMapper mapper =
        applicationObjectMapper();

    @Test
    void newReaderAcceptsOldResponse() throws Exception {
        QuoteResponseV2 value = mapper.readValue(
            fixture("quote-response-v1.json"),
            QuoteResponseV2.class
        );

        assertEquals("Q-100", value.quoteId());
        assertNull(value.expiresAt());
    }
}
```

`applicationObjectMapper()` and `fixture(...)` are project helpers, not framework APIs. The test is valid only if the mapper/configuration matches consumer production. If null does not mean "never expires", the assertion must follow a different domain rule.

### 15.1. Testing Forward Compatibility with an Old Reader

One approach is keeping the old consumer version's DTO/parser in a compatibility test module or using the old consumer artifact as a decoder. Test the old reader against payloads produced by the new provider. You do not need to deploy the entire old consumer to production to check this, but you must use the exact old parser/behavior.

### 15.2. Do Not Keep Untraceable Fixtures

Every fixture needs metadata about:

- The schema/API version that generated it.
- The producer application version or commit that created the payload.
- The consumer/parser version used to read it.
- The compatibility target (backward/forward).
- Important fields/semantics.

Do not edit old fixtures to match a new schema and lose evidence of the old payload.

## 16. Schema Registry: Backward, Forward, Full, and Transitive

In the Kafka ecosystem, a schema registry typically supports compatibility modes such as:

- **BACKWARD:** a new schema can read data written with the previous schema.
- **FORWARD:** the previous schema can read data written according to the new schema.
- **FULL:** both backward and forward.
- **Transitive variants:** compare against multiple/all previous schema versions instead of just the immediately preceding version, depending on the registry and configuration.

This is a common model, but **detailed rules depend on Avro, Protobuf, JSON Schema formats, and the registry implementation**. For example, default/optional fields and enum evolution have different rules across schema formats.

### 16.1. Non-Transitive vs. Transitive

Suppose schemas are:

- V1: has `orderId` and `total`.
- V2: adds optional `currency`.
- V3: removes `orderId`.

V3 may be compatible with V2 under a given check, yet fail to read V1 payloads if V1 still exists in topic retention. Transitive mode helps catch compatibility breaks with older historical schemas, not just the immediately prior schema.

However, the registry only evaluates **schema compatibility according to configured rules**; it does not prove that consumer business logic understands currency units or order state rules correctly.

## 17. Simultaneous Expand-Contract for Database and Event/API

A change can span the database, provider API, and message events. For example, renaming `customerId` to `buyerId`:

1. Database adds a new column or new mapping while keeping the old column.
2. Provider reads both or synchronizes both columns during the transition period.
3. Provider response temporarily returns both `customerId` and `buyerId`.
4. New consumer switches to `buyerId` while falling back to `customerId`.
5. Confirm old consumers are no longer running.
6. Stop emitting the old field, and only then drop the old database column.

Do not perform a direct rename and deploy all services at once unless the system supports coordinated downtime.

### 17.1. Database Migration Is Another Direction

API schema backward/forward compatibility does not guarantee safe database migration. An old application cannot run against a new DB schema if a migration drops a column it needs. You must test:

- Old app with new DB schema.
- New app with old DB schema if rollout order can produce it.
- Expand-first, contract-later migrations.
- Rolling back the application after the schema has migrated.

This is compatibility between **application version and persistence schema**, which must be evaluated separately.

## 18. Commonly Mislabeled Situations

### 18.1. Adding a Response Field When the Old Consumer Is Strict

New provider adds `expiresAt`. The team concludes "just adding a field, so it is backward compatible." Old consumer enables strict unknown property handling and fails parsing. This is **forward incompatibility** in the old reader ← new writer direction.

Fix: test the old consumer with the new response; if the parser cannot be relaxed, keep the old response version or create a new endpoint/version.

### 18.2. New Consumer Requires a Field Not Yet Returned by Old Provider

Consumer C2 uses `expiresAt` as required; provider P1 only returns the old payload. This is **backward incompatibility** in the new reader ← old writer direction.

Fix: expand the provider first or have the consumer support a fallback when the field is missing.

### 18.3. Adding an Enum Value

Provider emits `status=PAUSED`; old consumer only knows ACTIVE/CLOSED and throws an exception. JSON still parses at the string layer, but domain mapping fails. This is forward incompatibility.

### 18.4. Changing Type When Jackson Coercion Hides the Mismatch

Provider changes `amount` from number to string. One mapper may coerce it into BigDecimal, while another is strict. Do not rely on implicit behavior; keep contract types explicit and test the production mapper.

### 18.5. Contract Passes Yet Business Meaning Changes

`amount` is still a number, but switched from VND (đồng) to minor units (xu). Pact number matcher still passes; the consumer displays values off by 100x. This is a semantic breaking change that a structural contract does not fully describe. Unit/currency specifications and business tests are required.

### 18.6. Testing Only Current/Current

Consumer C2 and provider P2 pass, yet C1/P2 fails in a rolling deployment. You must test cross pairs or design a rollout sequence ensuring C1 has stopped before P2 drops old behavior.

### 18.7. No Evidence Does Not Mean Compatible

Not having run C1/P2 does not mean C1/P2 passes. In a deployment gate, this status is **unknown/insufficient evidence**; you must test or prove that the pair cannot coexist during rollout.

## 19. Direction-Based Contract Change Review Process

When a pull request changes a contract, reviewers should walk through these questions:

1. Which writer creates the new payload?
2. Which running readers can receive that payload?
3. Can the new reader read old payloads?
4. Can the old reader read new payloads?
5. Is the change in the request, response, message header, or body?
6. Do added fields have clear optional/default rules?
7. Are any consumers still using deleted/renamed fields?
8. Do enum/type/format/units change semantics?
9. Do old and new versions coexist during rolling deployment?
10. Are there tests for cross pairs that must be supported?
11. Which Pact/SCC contracts need updating?
12. Is there an expand-contract plan and a timeline for removing old behavior?

A decision table can be attached to the PR:

| Direction | Version pair | Evidence | Conclusion |
|---|---|---|---|
| Backward | New reader ← old writer | Fixture/API contract test | PASS/FAIL/UNKNOWN |
| Forward | Old reader ← new writer | Old consumer/parser test | PASS/FAIL/UNKNOWN |
| Current | New reader ← new writer | Current contract verification | PASS/FAIL/UNKNOWN |
| Rollout | C1/P2 and C2/P1 | Version matrix / rollout design | PASS/FAIL/NOT APPLICABLE |

If a pair cannot occur due to controlled rollout, clearly document the mechanism guaranteeing it (e.g., provider deploys first and consumer traffic is not yet enabled). Do not skip a pair just because you "hope the deploy is fast."

## 20. Exercise: Evolving the Quote API Across Three Versions

API version V1:

```json
{
  "quoteId": "Q-100",
  "amount": 250000,
  "currency": "VND",
  "status": "CREATED"
}
```

V2 adds:

```json
{
  "quoteId": "Q-100",
  "amount": 250000,
  "currency": "VND",
  "status": "CREATED",
  "expiresAt": "2026-12-12T04:00:00Z"
}
```

V3 replaces `status` with `state`, drops `currency`, and switches `amount` to minor units:

```json
{
  "quoteId": "Q-100",
  "amountMinor": 25000000,
  "state": "PENDING",
  "expiresAt": "2026-12-12T04:00:00Z"
}
```

There are three consumers:

- C1 reads only `quoteId` and `status`, strict on unknown fields.
- C2 reads `quoteId`, `amount`, `currency`, and tolerates unknown fields.
- C3 requires `expiresAt` and uses `state`.

### 20.1. Questions

1. Is Provider V2 forward compatible with C1?
2. Is the new Consumer C2 version backward compatible with the V1 response if `expiresAt` is added as optional?
3. Can C3 use Provider V1?
4. Is Provider V3 compatible with C2?
5. If C2 changes its mapper to ignore unknown fields, does that solve the missing `currency` in V3?
6. Why can changing `amount` to minor units keep it as a JSON number and still be breaking?
7. Should V3 be deployed immediately once C3 passes V3 if C1/C2 are still running?
8. What rollout sequence is needed for V3 to replace V2?
9. Which fields should C2's Pact interaction lock down?
10. What fixtures/versioned parser tests are needed to prove both directions?

### 20.2. Solution Guide

| Pair | Classification by writer/reader | Reason |
|---|---|---|
| V2 writer → C1 reader | Forward **incompatible** if C1 is strict on unknown fields | New `expiresAt` causes parsing to fail |
| V1 writer → new C2 reader | Backward compatible if `expiresAt` is optional with clear default semantics | C2 still reads the old payload |
| V1 writer → C3 reader | Not backward compatible | C3 requires `expiresAt`/`state` |
| V3 writer → C2 reader | Incompatible | Missing `currency`, renamed `status`, and changed `amount` semantics |
| V3 writer → C1 reader | Likely fails due to unknown/removed fields and enum | Must test with actual parser |
| V3 writer → C3 reader | Current-version compatibility requires provider verification | Must check types, units, timestamp, and state |

Relaxing unknown-field handling for C2 does not solve the removed `currency` field. Changing `amount` to minor units is a semantic change even though the type remains a number. V3 needs a phased migration: the provider can temporarily return both old/new fields; consumers upgrade parsers; versions are tracked; old fields are removed only after old consumers no longer need them.

## 21. Checklist Before Calling a Contract Change Backward/Forward Compatible

- [ ] Writer and reader have been identified in the correct communication direction.
- [ ] The writer and reader versions under consideration have been specified.
- [ ] Backward is understood as new reader reading old writer data per this lesson's convention.
- [ ] Forward is understood as old reader reading new writer data per this lesson's convention.
- [ ] Request and response are analyzed separately.
- [ ] Message producer and subscriber are analyzed separately.
- [ ] Optional, required, absent, null, and default fields have been checked.
- [ ] Unknown fields have been checked with the production deserializer/config.
- [ ] Enum values, types, formats, timezones, and units have been checked.
- [ ] Semantics have been checked, not just JSON structure.
- [ ] Old and new consumer/provider versions coexisting in rolling deployments have been considered.
- [ ] Tests exist for backward, forward, and current-version pairs that must be supported.
- [ ] Pact consumer tests describe actual dependencies; provider verification runs the real implementation within appropriate scope.
- [ ] SCC generated provider tests and Stub Runner artifacts use the same explicit contract source/version.
- [ ] Schema Registry compatibility mode is configured according to the format and actual requirements.
- [ ] Old/new payload fixtures exist to test parsers and decoders.
- [ ] An expand-contract plan exists for fields/routes/schemas that require transition.
- [ ] Old fields/routes are not removed before supported consumer versions are retired.
- [ ] Verification PASS is distinguished from FAIL and UNKNOWN.
- [ ] One consumer PASS is not used to infer that all consumers are compatible.
- [ ] Deployment/version evidence exists for pairs that can actually run together.
- [ ] If a version pair cannot occur, rollout controls are documented explicitly.
- [ ] Rollback plans and database migration compatibility exist when applicable.

**Backward compatibility and forward compatibility are not generic labels for an API.** They describe two distinct directions between writer and reader: whether a new reader can read old data, and whether an old reader can read new data. HTTP requests, HTTP responses, and event messages have different writers and readers, so each path must be analyzed separately. By combining Pact/Spring Cloud Contract with versioned fixtures, compatibility matrices, and an expand-contract strategy, teams can release changes step by step while keeping both old and new consumers working properly during the transition period.
