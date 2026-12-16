# Matching Rules for Message Metadata

In contract testing for event-driven systems, a message does not consist solely of its **body (payload)**. A consumer may also need **metadata** to know which event a message belongs to, which format to decode with, which schema version applies, which transaction it correlates with, or how to route processing. Even if the JSON payload remains valid, changing metadata `eventType` from `PaymentCaptured` to `PaymentCancelled` can cause the consumer to take the wrong branch. Conversely, if the contract hard-codes a random `correlationId`, provider verification can fail repeatedly even when messages remain compatible.

**Pact message matching** allows describing expectations on a message; in supporting Pact versions, **matching rules** can be applied to **metadata** rather than comparing only sample values. This lesson belongs to the **Pact Matching Rules** chapter of the Java/Spring contract testing module using Pact, Pact Broker, and Spring Cloud Contract. The focus is identifying which metadata truly belongs to the consumer interface, distinguishing **examples** from **matchers**, designing sufficiently strict rules, and connecting them to provider verification and CI/CD.

> **Guiding principle:** Metadata is part of the message interface **when the consumer genuinely depends on it**. Pact can verify specified expectations, yet does not automatically understand every detail of Kafka, RabbitMQ, or any middleware without appropriate adapters, plugins, and integration tests.

## 1. Running scenario: payment-captured event

Suppose `payment-service` emits an event after payment completes. `notification-service` consumes the event to send a receipt email.

The message is described at a logical level:

```json
{
  "metadata": {
    "contentType": "application/json",
    "eventType": "PaymentCaptured",
    "schemaVersion": "1",
    "correlationId": "corr-7f92a6",
    "tenantId": "TEN-42"
  },
  "contents": {
    "paymentId": "PAY-42",
    "orderId": "ORD-42",
    "amount": 125000,
    "currency": "VND"
  }
}
```

The block above is an **explanatory representation** of a message envelope, not a claim that every broker or Pact file stores this exact JSON structure. In a real Kafka system, `metadata` may map to Kafka headers, record properties, or an application-defined envelope. `contents` is the body decoded by the application. Exact mapping details must be agreed upon by both sides' adapters and protocols.

In this example, the consumer needs:

- `contentType` to know the body uses JSON.
- `eventType` to recognize the payment-captured event.
- `schemaVersion` to pick the right deserialization rules.
- `correlationId` to link logs and processing chains; value varies per message.
- `tenantId` to partition user context; may need valid format or relation to business data.

Deciding which expectations must be **exact**, which should be **type/regex**, and which fields do not belong in the contract are design decisions more important than copying a sample message verbatim.

## 2. How does metadata differ from body?

The body carries **business data of the event**: payment ID, order ID, amount, currency. Metadata typically carries **information aiding transport, decoding, classification, or tracing**: content type, event name, schema version, correlation ID, and message attributes.

Still, the boundary is not absolute. One system puts `eventType` in the body; another puts it in a Kafka header or CloudEvents envelope. Contract tests must describe the **actual interface observed by the consumer**, without forcing a single technical convention on every system.

| Attribute | Possible Location | Consumer's Question |
|---|---|---|
| `paymentId` | JSON body | Which exact payment am I processing? |
| `contentType` | Pact metadata, transport header, or serializer config | How do I decode the body? |
| `eventType` | Metadata, header, or body field | Is this an event my handler processes? |
| `schemaVersion` | Metadata or body | Which schema version do I use? |
| `correlationId` | Header/metadata | Which trace do I link this message to? |
| Kafka partition/offset | Broker record metadata | Which partition and position am I reading from? |
| RabbitMQ routing key | Broker routing attribute | Which queue is the message routed to? |

**Kafka partition/offset and RabbitMQ routing keys do not automatically become metadata in a Pact message.** If the consumer depends on those attributes, check how tools/plugins map them and add broker-level tests as needed.

## 3. Two sides of a declaration: example and matching rule

Metadata in a contract may carry an **example value**, such as:

```json
{
  "eventType": "PaymentCaptured",
  "correlationId": "corr-7f92a6"
}
```

Without a flexible matcher at the corresponding location, matching usually relies on the concrete value or default rules of the Pact version and interaction type. That makes sense for `eventType`, yet not for `correlationId` if an ID is regenerated per event.

We want to express:

| Field | Example | Real Expectation |
|---|---|---|
| `eventType` | `PaymentCaptured` | **Exact:** only this event |
| `contentType` | `application/json` | **Exact** or accepted media-type rule |
| `schemaVersion` | `1` | **Exact** if consumer understands only v1 |
| `correlationId` | `corr-7f92a6` | **Regex:** format `^corr-[a-z0-9-]+$` |
| `tenantId` | `TEN-42` | **Regex** or exact per business needs |

When a regex matcher is applied, the provider can publish `corr-98e4bf` instead of `corr-7f92a6` and remain compatible, provided format satisfies the rule. The mock server supplying a sample ID **does not mean the real provider must reuse that ID**.

Similarly, if the consumer requires schema version 1, changing the matcher from exact to "any string" can mask a breaking change even though the sample metadata in the Pact file still reads `"1"`.

## 4. Matcher types well-suited to metadata

Familiar Pact options include **exact/equality**, **type**, and **regex**. Applicability to concrete metadata locations depends on Pact specification, Pact JVM DSL, and plugins used.

| Kind | Example Expectation | Usually Suitable For | Risk If Misused |
|---|---|---|---|
| Exact | `eventType = PaymentCaptured` | Fixed event names/enums | Locking values that must be dynamic |
| Exact | `schemaVersion = 1` | Consumer understands only one version | Missing new versions consumer does not yet support |
| Type/string | `correlationId` is string | Consumer accepts any string | Accepting empty or malformed strings |
| Regex | `^corr-[a-z0-9-]+$` | IDs with syntax conventions | Regex too broad or too narrow |
| Regex | `^TEN-[0-9]+$` | Tenant IDs following convention | Does not verify valid authorization |
| Number/boolean type | Numeric/boolean metadata values | When actual protocol preserves those types | Broker may transmit headers as bytes/strings |
| Format/time | ISO-8601 timestamps | Consumer needs to parse timestamp | Does not prove ordering, freshness, or absence of clock skew |

Note that **broker metadata does not necessarily have JSON types**. Kafka headers are typically `byte[]`, AMQP properties have their own type system, and Spring MessageHeaders can hold `MimeType`, `String`, or other objects. A numeric matcher in Pact is meaningful only if the adapter actually maps that property into the matching numeric type when constructing messages for the verifier.

### One matcher does not guarantee every business property

A regex on `tenantId` checks **shape**, not whether the sender has permission for that tenant. A regex on `correlationId` does not prove traces propagate cleanly across the system. Exact `schemaVersion = 1` does not automatically verify the payload obeys schema 1. Each concern requires additional tests.

## 5. Declaring message metadata in Pact JVM

Pact JVM provides DSLs to describe **asynchronous message pacts**; basic metadata declarations often use `MessagePactBuilder` and `withMetadata(...)`. The sample below illustrates one interaction; add imports, dependencies, and message consumer test runners matching your project's Pact JVM version.

```java
@Pact(consumer = "notification-service", provider = "payment-service")
MessagePact paymentCaptured(MessagePactBuilder builder) {
    PactDslJsonBody body = new PactDslJsonBody()
        .stringMatcher("paymentId", "^PAY-[0-9]+$", "PAY-42")
        .stringValue("orderId", "ORD-42")
        .integerType("amount", 125000L)
        .stringValue("currency", "VND");

    Map<String, String> metadata = Map.of(
        "contentType", "application/json",
        "eventType", "PaymentCaptured",
        "schemaVersion", "1",
        "correlationId", "corr-7f92a6"
    );

    return builder
        .given("payment PAY-42 has been captured")
        .expectsToReceive("a payment was captured")
        .withMetadata(metadata)
        .withContent(body)
        .toPact();
}
```

In this sample:

1. `given(...)` describes the state to prepare when provider verification emits the message.
2. `expectsToReceive(...)` identifies the message interaction.
3. `withContent(body)` describes the **sample body and body matchers**.
4. `withMetadata(metadata)` supplies **example metadata values** to the message contract.
5. `toPact()` builds the consumer's message contract.

**Crucial note:** `withMetadata(Map.of(...))` proves only that **metadata values were declared**; do not conclude from this snippet that `correlationId` has a regex matcher attached. To match metadata dynamically, use **metadata matching rule APIs or corresponding plugins/DSLs** supported by the running Pact version, and inspect the generated Pact file.

Likewise, do not call JSON body helpers like `stringMatcher("correlationId", ...)` and assume it checks **metadata**. When called on `PactDslJsonBody`, the path targets the **body**, not message headers/properties.

### Versions and message pact modes

The example uses the `MessagePactBuilder` style common in Pact JVM for asynchronous messages. Pact V4 APIs or plugins may use different interaction/builder types and represent metadata/matching rules differently. Avoid mixing classes across API generations without checking dependencies and the chosen Pact spec. When testing metadata matchers, prefer patterns compatible with your actual Pact JVM version and inspect the generated pact JSON output.

## 6. Where do metadata matchers live in a Pact file?

Pact files typically store **metadata values** and **matching rules** in separate sections. Below is a sketch **omitting file-level metadata and other required fields**, solely to explain the concept; **it is not a complete Pact file or runnable DSL config**:

```json
{
  "description": "a payment was captured",
  "metadata": {
    "contentType": "application/json",
    "eventType": "PaymentCaptured",
    "schemaVersion": "1",
    "correlationId": "corr-7f92a6"
  },
  "matchingRules": {
    "metadata": {
      "$.correlationId": {
        "combine": "AND",
        "matchers": [
          {
            "match": "regex",
            "regex": "^corr-[a-z0-9-]+$"
          }
        ]
      }
    }
  }
}
```

Concept:

- `metadata.correlationId` is the **example**.
- `matchingRules.metadata` belongs to the **metadata rule category**, not `matchingRules.body`.
- `$.correlationId` represents the target attribute's path, in the common notation of Pact specifications supporting this matching rule kind.
- The regex defines the **compatible value set**, so `corr-98e4bf` can pass despite differing from the example.
- `eventType` and `schemaVersion` may be required exact, depending on default matchers and matching mechanics in the Pact version used.

Exact structure of `matchingRules`, paths, field names, and matchers depends on **Pact specification version and implementation**. Do not copy this sketch as a publishable artifact. In real projects, generate Pacts via supported DSLs/plugins and inspect JSON output, confirming rules appear under the right **metadata category**.

### Verification procedure for metadata matchers

Before considering a matcher active, check:

1. Does the DSL/metadata rule code compile against the right Pact JVM dependency?
2. Does the generated Pact have **example metadata** with exact names and values?
3. Does the generated Pact contain **metadata matching rules** rather than body-only rules?
4. Does provider verification with a new, **valid-format** correlation ID pass?
5. Does provider verification with a **malformed** correlation ID fail?
6. If `eventType` is dropped or `schemaVersion` changes, does verification fail as intended?

Only those positive/negative experiments prove the contract protects the interface; seeing a method named "matcher" in code is not enough.

## 7. Exact matching for event-identifying metadata

`eventType` typically determines which consumer handler gets invoked. For a consumer handling only `PaymentCaptured`, a sound expectation is:

```text
metadata.eventType == "PaymentCaptured"
```

When the provider changes it to `PaymentAuthorized` or `PaymentCancelled`, this is not merely a different string name: the consumer can trigger the wrong business flow or drop the event.

Fields that may need exact matching:

- **Event type:** `PaymentCaptured`, `InvoiceIssued`.
- **Schema version:** `1` if consumer understands schema 1 only.
- **Content type:** `application/json` if consumer supports JSON only under that convention.
- **Fixed business/routing enum:** `operation=CAPTURE` if truly part of the interface.
- **Fixture-protecting value:** `tenantId=TEN-42` if the test interaction must bind to a specific prepared tenant.

Avoid applying exact matching habitually to `messageId`, `correlationId`, or per-publish timestamps. Those values are usually better checked by format, type, or presence alone, depending on consumer needs.

### Renaming a key differs from changing a value

If the producer still sends `PaymentCaptured` yet renames the metadata key from `eventType` to `type`, a consumer reading `eventType` stops working. The contract must protect the **key's presence** at the exact location, not just the regex on its value once found.

Key casing changes must also be evaluated per broker and adapter. Do not assume Kafka headers, HTTP headers, and Java Maps share identical case-insensitivity rules.

## 8. Regex matching for dynamic metadata

Suppose every event carries a correlation ID:

```text
corr-7f92a6
corr-0a9b-42
corr-15fdcc
```

The consumer expects a code starting with `corr-` composed of lowercase letters, digits, and hyphens. Illustrative expression:

```regex
^corr-[a-z0-9-]+$
```

In a Java string literal, this string can be used directly as it has no `\` needing escaping:

```java
String regex = "^corr-[a-z0-9-]+$";
String example = "corr-7f92a6";
```

If strict UUIDs are desired, pick a stricter pattern or UUID validator instead of an overly broad regex. However, do not require UUIDs when the real protocol uses a different opaque ID.

### Matching table

| Actual Metadata | With Exact `corr-7f92a6` | With Regex `^corr-[a-z0-9-]+$` |
|---|---:|---:|
| `corr-7f92a6` | Pass | Pass |
| `corr-98e4bf` | Fail | Pass |
| `corr-0a9b-42` | Fail | Pass |
| `REQ-98e4bf` | Fail | Fail |
| `corr-` | Fail | Fail |
| `null` | Fail | Fail |
| Missing key | Fail if key required | Fail if key required |

A well-formatted regex **does not** prove the code is unique, matches the originating request, or exists in the tracing system. Those properties belong at business/integration layers.

### Watch out for overly broad regexes

- `.*` can accept an empty string.
- `.+` ensures only at least one character, without checking format.
- `corr-.*` can accept `corr-###` lacking character constraints.
- Regexes with `^` and `$` anchors state intent clearly, though exact full-match/search behavior must be verified in the running runtime.

For dynamic metadata, use a **type matcher** only when the consumer genuinely requires no format. If code parses correlation IDs by pattern, matchers must protect that pattern.

## 9. Content type: metadata used to interpret the body

A common metadata key in Pact messages is `contentType`, e.g., `application/json`. It can guide how the body is handled or interpreted by tooling/consumers depending on version.

Distinguish:

1. **Pact message metadata `contentType`:** a property inside the message contract.
2. **Broker header:** Kafka header, RabbitMQ property, or Spring header whose name is set by adapters/conventions.
3. **HTTP Content-Type:** HTTP request/response header; does not automatically exist in non-HTTP messaging.
4. **CloudEvents `datacontenttype`:** attribute of CloudEvents envelopes; mapping to Pact metadata is an adapter choice.

`contentType` and `content-type` must not be treated as equivalent without a tested mapping rule. In Pact files, key names must fit the tool used; in Kafka headers, key names must fit the application protocol.

For instance, if the consumer has only a JSON deserializer, changing content type to `application/avro` can leave the consumer unable to decode. A `stringType` matcher on content type is too broad; exact `application/json` is usually preferable for this interaction.

### Charset and media type parameters

`application/json` and `application/json; charset=UTF-8` may be treated equivalently or differently depending on the consumer library. Agree on the policy:

- Exact string (when consumer demands exact match).
- Compatible media type per parser (when consumer accepts valid parameters).
- Set of accepted media types (if multiple formats are supported).

Do not use regex `application/.*` to "resolve" differences if the client actually decodes JSON only.

## 10. Schema version is a compatibility contract, not just a number

Suppose metadata `schemaVersion = "1"`. There are two designs:

**Design 1: consumer supports schema 1 only.** The contract should require exact version 1. Provider bumping to schema 2 before the consumer updates can be a breaking change, even if the JSON body still looks mostly similar.

**Design 2: consumer supports schemas 1 and 2.** Create two corresponding interactions/tests or an intentional acceptance rule. Do not switch to an "any string" matcher and pretend unlimited versions are supported.

For schema versions, a `"1"` stored as a **string** differs from numeric `1`. Broker transports may carry only bytes/strings; consumer and producer must agree on representation.

| Metadata | Consumer A (v1 only) | Consumer B (v1/v2) |
|---|---|---|
| `"schemaVersion": "1"` | Valid | Valid |
| `"schemaVersion": "2"` | Potentially breaking | Valid if v2 body is handled |
| `"schemaVersion": "3"` | Breaking/unsupported | Unproven |
| Key missing | Potentially breaking | Depends on agreed fallback |

A flexible matcher on version **does not** replace testing the body for each schema. A consumer can read metadata `2` properly yet still deserialize the payload wrong.

## 11. Time, tracing, and varying metadata fields

Common fields:

- `messageId`: identifier for a single publication.
- `correlationId`: links interaction chains or workflows.
- `traceparent`: carries distributed trace context per adopted standard.
- `occurredAt` or `eventTime`: event timestamp.
- `producerVersion`: producer version, if used by consumer for branching.
- `tenantId`: tenant context.

Do not lock exact timestamps like `2026-12-12T10:00:00Z` if the goal is accepting valid instants. Instead, choose a format/time rule if supported by DSL, or add time-parsing tests.

Still, "valid timestamp format" does not guarantee the timestamp lies in a sensible range, increases monotonically, or is free of clock skew. Similarly, a matcher on `traceparent` does not prove trace context reaches every service.

### Security and sensitive data notes

Do not place real access tokens, real customer emails, or secrets into example metadata recorded in Pact files/Broker. Pact files may be published and accessible across multiple pipelines/teams. If a message carries an authentication header, check format or use a **dummy test token**, never production credentials.

Additionally, metadata used for routing/authorization may need separate security tests; a syntax matcher does not prove the system enforces access controls properly.

## 12. Distinguishing Pact message metadata from Kafka headers

In Kafka, a record has components such as:

```text
topic      = payments.captured
key        = PAY-42
value      = JSON body
headers    = {
  eventType: bytes("PaymentCaptured"),
  schemaVersion: bytes("1"),
  correlationId: bytes("corr-7f92a6")
}
partition  = 3
offset     = 871
timestamp  = ...
```

This is an explanatory example, not Pact JSON structure. These components serve different roles:

| Kafka Component | Automatically Becomes Pact Message Metadata? | How to Protect |
|---|---|---|
| Header `eventType` | **Not automatically** | Mapping adapter and contract matcher if supported |
| Header `correlationId` | **Not automatically** | Header-to-metadata mapping test and regex matcher |
| Record `key` | Not by default | Test producer record/key and partition logic if consumer relies on it |
| `topic` | Not by default | Check publisher/subscriber config, broker integration test |
| `partition`/`offset` | Not by default | Broker/integration test when required; normally not locked in Pact |
| Record `value` | Usually body after proper conversion | Body matching rules |

Kafka header values at the client API level are byte arrays; when application code sends strings, the adapter must encode/decode with the right charset and preserve exact key names. Pact metadata may hold string `"PaymentCaptured"`, yet it carries real meaning for Kafka only when tests verify that translation.

**Common bug:** Pact message verification passes because the provider method returns the right `Map<String,String>`, while `KafkaTemplate` code actually uses header name `event_type`. The message contract generated from the method passed, yet the real transport path differs. Add an integration test for the producer adapter or header mapping test.

## 13. RabbitMQ/AMQP and Spring Messaging

With RabbitMQ, concepts may include:

- Exchange and routing key.
- AMQP properties such as `contentType`, `messageId`, `correlationId`.
- Headers table carrying custom properties.
- Body as byte payload.

In Spring Messaging, `Message<T>` has `getPayload()` and `getHeaders()`. This is a useful abstraction, yet does not mean every header survives verbatim across RabbitMQ/Kafka.

Comparison table:

| Logical Concept | Spring Message | Kafka | RabbitMQ |
|---|---|---|---|
| Body | `getPayload()` | Record value | AMQP body |
| Content type | Header or converter config | App header or serializer convention | Content type property |
| Correlation ID | Message header/adapter | Byte header | Correlation ID property or header |
| Event type | Header or body | Header or body | Header or body |
| Routing destination | Channel/binding config | Topic | Exchange/routing key |

For any broker, **contract test inputs must reflect the message the consumer actually receives**, not merely an object manually assembled by a provider test bypassing the mapping layer. When metadata is critical, test both contract and serialization/transport integration.

## 14. Designing test adapters without distorting metadata semantics

A maintainable organization gives the application an explicit **envelope logic** for events:

```java
public record EventEnvelope(
    byte[] payload,
    Map<String, String> metadata
) {}
```

The producer adapter builds the logical envelope from business events and writes to Kafka/RabbitMQ. The consumer adapter decodes broker headers/properties into the same model the handler understands.

Benefits:

1. Message contract tests can check **logical payload and metadata**.
2. Adapter tests verify mapping from `metadata["correlationId"]` to real broker headers.
3. Consumer handlers can be tested with simulated envelopes to check dispatch/deserialization.
4. Routing, partitioning, delivery, and retries are tested in a dedicated integration layer.

Avoid creating a test-only adapter differing from production just to pass Pact. **Provider message verification should exercise the same message-creation path used by the production publisher** to a reasonable extent; consumer tests should run the consumer's decoding and handling logic.

### Example checking consumer logic with JUnit

Suppose the consumer has a `handle(EventEnvelope)` method; with sample data:

```java
@Test
void handlesCapturedPaymentUsingMetadata() {
    byte[] payload = """
        {"paymentId":"PAY-42","orderId":"ORD-42",
         "amount":125000,"currency":"VND"}
        """.getBytes(StandardCharsets.UTF_8);

    EventEnvelope message = new EventEnvelope(
        payload,
        Map.of(
            "contentType", "application/json",
            "eventType", "PaymentCaptured",
            "schemaVersion", "1",
            "correlationId", "corr-7f92a6"
        )
    );

    notificationHandler.handle(message);

    assertThat(notificationRepository.sentReceiptFor("PAY-42"))
        .isTrue();
}
```

`notificationHandler` and `notificationRepository` are illustrative project-written APIs. This test shows the consumer using metadata to process the message, **yet is not a complete consumer Pact test** and does not verify the provider. To generate a Pact contract, use the message consumer testing API of your Pact JVM version and ensure generated interactions contain intended metadata expectations/matchers.

## 15. Provider verification must produce both payload and metadata

For asynchronous message Pacts, provider verification typically requires the provider to generate a **message matching the description**, after which the verifier checks both provided content and metadata. In Pact JVM, this can be done via a provider method, plugin, or message target depending on version.

Conceptually, the returned structure is:

```text
Provider state:
  "payment PAY-42 has been captured"

Provider-generated message:
  contents:
    paymentId = "PAY-42"
    orderId = "ORD-42"
    amount = 125000
    currency = "VND"

  metadata:
    contentType = "application/json"
    eventType = "PaymentCaptured"
    schemaVersion = "1"
    correlationId = "corr-a13f99"
```

If the contract requires exact `eventType` and `schemaVersion`, those two values must stay identical. If a regex matcher on `correlationId` is actually declared and applied, `corr-a13f99` can pass despite differing from example `corr-7f92a6`.

### Distinguish three separate tasks

- **Producing the event object:** provider business code creates the right payload.
- **Representing the message contract:** provider verification reads body and metadata in a form supported by the Pact verifier.
- **Putting the message onto the real broker:** Kafka/RabbitMQ adapter encodes, sets key, headers, topic/exchange, and publishes.

Provider verification via message pacts does not automatically prove real broker publication occurred. When a contract only verifies a provider method returning `MessageAndMetadata` (or the Pact version's equivalent), adapter tests are still needed whenever real headers, routing, or serialization are uncovered.

## 16. Negative tests: how to know matchers are not too broad?

Running a single valid message does not prove metadata rules protect the interface. Build an expectation matrix:

| Provider Message | Expected Result | Reason |
|---|---|---|
| `eventType=PaymentCaptured`, `schemaVersion=1`, valid correlation ID | **Pass** | Matches message consumer supports |
| New correlation ID still matching regex | **Pass** | Dynamic metadata not locked to example |
| `eventType=PaymentCancelled` | **Fail** | Consumer is verifying captured event |
| `schemaVersion=2` | **Fail** if consumer supports v1 only | Breaks deserialization agreement |
| Missing `contentType` | **Fail** if required | Consumer does not know how to decode |
| `correlationId=???` | **Fail** if regex requires `corr-...` | Wrong format |
| Missing `correlationId` | Depends on contract | May be optional if consumer does not need it |
| Valid JSON body yet mis-encoded Kafka headers | **Fail** in adapter integration test | Pact message matcher may not see this bug |

Expectations in the table are **test-design targets**, not a claim that every Pact DSL/version produces those failures out of the box. When implementing, verify that rules actually appear in the Pact file and are enforced by the verifier.

If tests with a new correlation ID still fail, the matching rule may not be attached under the metadata category and the verifier is doing exact example comparison. If a wrong event type passes, inspect key names, matcher paths, and whether matchers were over-relaxed.

## 17. Missing keys, empty values, null, and extra values

Common scenarios:

```json
{"eventType":"PaymentCaptured"}
```

```json
{"eventType":""}
```

```json
{"eventType":null}
```

```json
{}
```

Do not treat these cases as identical:

- Key with valid string: satisfies exact example if other conditions pass.
- Key with empty string: still a string, yet likely business-invalid.
- Key with `null`: not a string and may not even be representable as a normal broker header.
- Missing key: consumer may fail to route the message.

A string type matcher does not automatically clarify a "non-empty content required" constraint. Optional/null metadata must be confirmed against your Pact version's mechanism and transport model. Do not carelessly omit keys from Pact and assume `null` and missing are always compatible.

### Extra metadata

The provider might add `producerBuild` or `traceFlags`. If the consumer ignores unknown keys, the change is usually non-breaking. Yet if the message adapter rejects unrecognized headers or the consumer uses a closed schema for metadata, the result may differ. Test actual consumer behavior rather than relying on the assumption that "adding metadata is always safe".

## 18. Matching metadata by type or by format?

For the same `correlationId` attribute, there are three levels:

1. **Exact**: only `corr-7f92a6` is accepted.
2. **Type**: any string is accepted.
3. **Regex/format**: strings matching the identifier pattern are accepted.

If the consumer merely logs the correlation ID without parsing it, a type matcher may suffice. If trace collectors or parsers require a pattern, stronger formatting is needed. If a test uses a fixture requiring correlation IDs to match between request and response, exact or a relational check may fit.

For `timestamp`, ISO-8601 parsing checks may be needed instead of exact; for `retryCount`, non-negative integer; for `contentType`, exact or compatible media type.

**Metadata data structures must be agreed upon upfront.** If the broker delivers `retryCount` as bytes of string `"2"` while the Pact matcher expects JSON integer 2, the verifier can match accurately only if adapters map to the same contract-defined type. Inconsistent implicit conversions in adapters can cause CI false positives or missed bugs.

## 19. Case sensitivity, encoding, and binary data

**Key names:** Some HTTP libraries handle header names case-insensitively; Java `Map` and Kafka header keys can be case-sensitive. Do not assume `EventType`, `eventType`, and `eventtype` are identical across all transport channels.

**Values:** `PaymentCaptured` is usually a case-sensitive enum; `paymentcaptured` is not automatically equivalent if the consumer dispatches by exact string.

**Encoding:** Kafka header values are bytes. If both sides agree on UTF-8, tests must protect adapters converting `corr-...` to and from bytes with the right charset. A message contract at the Java String level might miss charset bugs when writing to the broker.

**Binary metadata:** Some AMQP/Kafka properties have byte or numeric types not directly represented as JSON strings. With Pact, verify metadata representation capabilities and corresponding matchers, or write dedicated integration tests for byte/serialization handling.

**Duplicate headers:** Kafka can contain multiple headers with the same key depending on API, whereas `Map<String,String>` cannot represent multiple values. If the consumer relies on duplicates or header ordering, avoid simple Maps and assuming the contract protects information that was dropped.

## 20. CloudEvents and Pact metadata are not the same

CloudEvents defines standard attributes such as `id`, `source`, `type`, `specversion`, and `datacontenttype`. A producer can emit CloudEvents over Kafka or HTTP.

Illustrative CloudEvents JSON example:

```json
{
  "specversion": "1.0",
  "id": "evt-42",
  "source": "/payments",
  "type": "com.example.payment.captured",
  "datacontenttype": "application/json",
  "data": {
    "paymentId": "PAY-42",
    "amount": 125000
  }
}
```

These fields may sit inside the **body envelope** (structured mode) or be mapped to transport headers (binary mode). Thus, **matcher paths** depend on format:

- If `type` sits inside the CloudEvents body, body matchers check `$.type`.
- If an adapter maps `type` into Pact metadata, metadata matchers must check the mapped key.
- If the consumer receives CloudEvents via Kafka headers, integration tests must verify the actual mapping.

One business concept can live in multiple places. **You cannot put a matcher into `matchingRules.metadata` simply because a field name "sounds like metadata"** if the consumer actually reads it from the body.

## 21. Multiple consumers may need different metadata

Suppose `payment-service` serves two consumers:

- `notification-service` needs `eventType` and `schemaVersion` to pick a handler and deserialize.
- `analytics-service` needs `eventType` and `occurredAt` to record event time.
- `fraud-service` needs `tenantId` and `correlationId` to correlate transactions and check rules.

The same event may need **different consumer-driven contracts**. Provider verification should run against contracts for active consumer versions, rather than letting one consumer represent all of them.

If the provider drops `occurredAt`, verification with `notification-service` may still pass because that consumer does not require the field. Yet `analytics-service` breaks. Hence, publishing Pacts per consumer version and verifying the right set of relevant consumers is critical.

Do not try to turn one message Pact into "a full diagram of every consumer's headers" when the goal is protecting **each consumer's observed needs**. A shared event schema can exist outside Pact, while consumer-driven contracts still clarify what each consumer relies on.

## 22. Handling metadata changes: compatible vs. breaking changes

Common scenarios:

| Provider Change | Risk to Consumer | How to Handle |
|---|---|---|
| `eventType` renamed from `PaymentCaptured` to `CapturedPayment` | Breaking for consumers dispatching on old name | Coordinate versioning/migration, keep old name while needed |
| `schemaVersion` bumped from `1` to `2` | Potentially breaking | Consumer upgrades support first or parallel support strategy |
| `correlationId` changes value while keeping format | Usually compatible | Use sensible regex/type matcher |
| `correlationId` changes format when parser relies on pattern | Potentially breaking | Negotiate format and update contract |
| Adding metadata unused by consumer | Usually compatible | Verify parser/adapter accepts extra keys |
| Removing required metadata | Breaking | Provider keeps it or consumer intentionally transitions |
| Key `contentType` renamed to `content-type` | Potentially breaking | Standardize mapping or version adapters |
| Media type switches from JSON to Avro | Breaking for JSON-only consumers | Upgrade serializers/deserializers and contracts purposefully |
| `schemaVersion` changed from string to number | Potentially breaking by type | Check contract alongside transport encoding |

**Do not judge compatibility solely by whether the JSON payload changed.** A metadata-only change can still break communication even if the message body does not change by a single byte.

### Safe migration strategy

To change `eventType` from `PaymentCaptured` to `PaymentSettled`:

1. Find consumer versions currently depending on the old name.
2. Agree on migration steps: e.g., consumers support both event types during a compatibility window.
3. Consumers update tests and corresponding Pacts, publishing new versions.
4. Provider verifies relevant contracts and does not remove the old name while consumers still need it.
5. Track deployed environments, use verification results, and deprecate based on actually running versions.

Changing an exact matcher to regex `.*` to pass tests **is not a compatibility strategy** if consumers do not yet support the new name.

## 23. Pact Broker, versioning, and CI/CD for message contracts

A common workflow:

```mermaid
flowchart TD
    A["Consumer message test"] --> B["Generate Pact with body + metadata expectations"]
    B --> C["Publish Pact with consumer version"]
    C --> D["Pact Broker"]
    E["Provider build + state setup"] --> F["Message provider verification"]
    D --> F
    F --> G["Publish verification with provider version"]
    G --> D
    D --> H["Check deployability"]
    H --> I{"Compatibility evidence present?"}
    I -->|Yes| J["Proceed with release"]
    I -->|No or missing| K["Investigate and re-verify"]
```

**Consumer tests** simulate messages to check the consumer's real handler/deserializer and produce expectations. **Provider verification** asks the provider to produce messages per state and compares against the Pact, including supported metadata matchers. **Pact Broker** manages artifacts and version-tagged results; it does not emit Kafka records itself and does not verify broker headers on its own.

In CI, ensure:

- Consumer tests generate Pacts with expected **metadata and matching rules**.
- Provider verification actually runs, not merely connects to the Broker.
- Provider results are published with the right **provider version**.
- `can-i-deploy` or equivalent deployment gates check the consumer/provider versions that will coexist in the environment.
- Kafka/RabbitMQ adapters have dedicated tests if header names, encoding/decoding, routing, or partitioning are system requirements.

Never treat a passing provider verification from an older build as evidence for a new build that has not run.

## 24. Coordinating with Spring Cloud Contract

Spring Cloud Contract can also specify and verify message contracts in Spring ecosystems, generating tests and using stubs per appropriate version/configuration. However, SCC's DSL **differs from Pact JVM**: metadata/header expectations, matchers, and messaging configuration require SCC's own syntax.

Responsibility comparison:

| Need | Pact Message | Spring Cloud Contract |
|---|---|---|
| Consumer describes expected message | Message Pact, body and metadata expectations | Contract DSL per agreed workflow |
| Matcher for dynamic metadata | Metadata matching rule if Pact spec/JVM supports | Appropriate matcher in SCC DSL/version |
| Provider generates real message to verify | Pact message provider verification | Generated provider test or SCC messaging test mechanism |
| Consumer uses sample message | Message consumer test and mock message per Pact API | Stub/message testing via SCC mechanism |
| Compatibility management | Pact Broker + versioned verification | Versioned contracts/stubs, provider tests, and project CI policy |

Do not assume Pact's `contentType` metadata automatically equates to Spring Cloud Stream's `contentType` header across every binding and converter. When needed, write adapter tests proving that mapping.

## 25. Practice exercise: choosing fitting metadata matchers

`notification-service` receives an event with message body:

```json
{
  "paymentId": "PAY-101",
  "amount": 350000,
  "currency": "VND"
}
```

Metadata:

```json
{
  "contentType": "application/json",
  "eventType": "PaymentCaptured",
  "schemaVersion": "1",
  "correlationId": "corr-22ac19",
  "tenantId": "TEN-18",
  "occurredAt": "2026-12-12T10:00:00Z"
}
```

Assumptions:

- Consumer handles **only** `PaymentCaptured`, schema v1, JSON.
- Consumer logs correlation IDs following rule `corr-...`.
- Consumer uses `tenantId` to look up tenant config; IDs have form `TEN-<digits>`.
- Consumer parses `occurredAt` into a time instant, without requiring one fixed timestamp.
- Consumer does not use build names or producer instances.

**Suggested classification:**

| Metadata | Suitable Rule | Why |
|---|---|---|
| `contentType` | Exact `application/json` | Consumer decodes JSON only |
| `eventType` | Exact `PaymentCaptured` | Handler routing |
| `schemaVersion` | Exact `"1"` | Understands schema v1 only |
| `correlationId` | Regex `^corr-[a-z0-9-]+$` | Dynamic yet needs format |
| `tenantId` | Regex `^TEN-[0-9]+$` | Has ID rule; still needs separate authorization checks |
| `occurredAt` | Time-format matcher or parser test | Value varies; must be parseable |
| `producerInstance` | Optional to omit from contract if unused | Avoid unnecessary constraints |

### Testing change scenarios

1. Provider returns `corr-73a420` instead of `corr-22ac19`. **Should pass**, if regex matcher was properly applied and other fields are valid.
2. Provider returns `eventType = PaymentFailed`. **Should fail**, because consumer handles captured only.
3. Provider returns `schemaVersion = "2"`. **Should fail** in the scenario where consumer understands v1 only.
4. Provider drops `tenantId`. **Should fail** if consumer needs it to handle the right tenant.
5. Producer adds `producerInstance = "node-5"`. **Usually compatible** if consumer ignores unknown metadata.
6. Kafka producer uses header `tenant_id` instead of `tenantId`. **Adapter integration tests must catch it** if consumer requires the old key, even though Pact message metadata generated from a provider method might still pass.

### Self-check questions

- **Why is `withMetadata(Map.of(...))` alone not enough to prove a regex matcher exists?** Because it may record only example values; check actual matching rules under the metadata category.
- **Why not place the `correlationId` matcher into `PactDslJsonBody` if the consumer reads headers?** Because that is a body matcher, targeting the wrong location.
- **Why does string `schemaVersion` differ from numeric type?** Because consumer/broker adapters can process data types differently; agree on representation.
- **Does the Broker automatically understand Kafka partition/offset?** No; Pact Broker stores contracts and verifications, not replacing broker tests.
- **What if provider verification passes yet the Kafka adapter encodes headers wrong?** Adapter/integration tests are needed to catch what lies outside verifier scope.
- **Can exact `eventType` be relaxed to regex `.*` to keep CI green?** No, if that drops the consumer's real routing requirement.

## 26. Common errors and how to resolve them

| Symptom | Possible Cause | Remedy |
|---|---|---|
| Provider changes valid `correlationId` yet verify fails | Metadata matched by exact example | Add metadata matcher under right category and re-verify |
| Wrong event type yet verification passes | Type matcher used instead of exact | Lock event name if consumer needs it |
| Metadata regex in code yet missing from Pact JSON | DSL/plugin/version unsupported or placed wrong | Inspect Pact file and APIs in use |
| Kafka header change undetected by Pact | Contract checks logical envelope, not transport | Test adapter/broker mapping |
| Using `contentType` in Pact yet consumer expects `content-type` | Unaligned key naming convention | Standardize mapping and test |
| Header looks like string yet fails deserialization | Wrong charset or byte type | Test real serialization/deserialization |
| Missing field still accepted | Matcher does not protect presence or interaction omits key | Add expectation and negative test |
| New timestamp breaks test | Locked exact timestamp | Use format matcher or controlled data/clock |
| `schemaVersion` 1 → 2 raises no error | Overly broad version matcher | Constrain exact versions consumer supports |
| Consumer test passes yet provider differs in schema | Corresponding provider verification not run | Verify and publish exact provider version |
| Provider verify passes yet messages do not reach consumer | Topic/routing/binding untested | Add broker integration and operational tests |
| Flaky pass/fail tests | Uncontrolled fixture/state or dynamic values | Isolate provider state, stabilize generators/adapters |

## 27. Checklist when reviewing Pact message metadata

- [ ] Listed metadata keys the consumer **actually reads and depends on**.
- [ ] Distinguished Pact metadata from body, broker headers, Kafka key/offset/partition, and RabbitMQ routing properties.
- [ ] Chose exact matchers for event name, schema version, and content type when fixed commitments.
- [ ] Chose regex/type/format matchers for dynamic IDs or timestamps per real needs, without locking example values.
- [ ] Checked key names, casing, data types, charset, nullability, and presence.
- [ ] Ensured examples are valid against matchers; put no real tokens or sensitive data in Pacts.
- [ ] Verified Pact JSON has **matchingRules.metadata** or spec/version-equivalent structure, not just sample values.
- [ ] Ran positive/negative verification to prove matchers truly accept and reject as intended.
- [ ] Verified consumer handlers/deserializers process messages per metadata just like production.
- [ ] Provider states produce deterministic, isolated, repeatable data.
- [ ] Tested Kafka/RabbitMQ/Spring Mapping adapters if transport properties fall outside Pact message verifier coverage.
- [ ] Published Pacts with consumer versions, verifications with provider versions, and checked version combinations before deploy.
- [ ] Reviewed matcher changes as contract changes capable of widening or narrowing the accepted value set.

**Conclusion:** **Example metadata values** give Pact a concrete message to simulate and test consumer code, whereas **metadata matchers** determine which values the provider is permitted to emit. The right rules protect the routing, formatting, and version details the consumer truly needs, while letting valid IDs or timestamps vary. At the same time, Pact message metadata does not automatically cover every broker header and property: coordinate message contracts, provider verification, adapter tests, and version evidence in Pact Broker/CI/CD to protect the entire integration boundary.
