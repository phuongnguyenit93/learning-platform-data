# Synchronous Request-Response Messages in Pact Specification V4

## Lesson Objectives

In distributed systems, not every **request → response** interaction uses HTTP/JSON. A Java/Spring application may call gRPC, RPC over a queue, or another messaging mechanism: the caller sends a **request message** and awaits one or more **response messages** within the same logical transaction. **Pact Specification V4** adds an interaction type specifically for this pattern: **synchronous messages**.

This lesson helps you:

- Distinguish three key interaction types in Pact V4: `Synchronous/HTTP`, `Asynchronous/Messages`, and `Synchronous/Messages`.
- Understand request messages, response messages, metadata, matchers, and the role of transports/plugins in synchronous contracts.
- Outline consumer tests and provider verification for a Java/Spring service using RPC (such as gRPC).
- Set up provider states, keep test data deterministic, describe success and error responses, and avoid mistakenly testing mock-generated data.
- Recognize what Pact verifies vs what requires supplementary testing: timeouts, retries, correlation IDs, brokers, streaming, schemas, and business correctness.
- Connect verification results with Pact Broker, consumer/provider versions, and CI/CD gates.

## 1. Why Is a New Interaction Type Needed in V4?

Suppose Checkout calls the Pricing service to request a quote:

~~~text
Checkout (consumer)                         Pricing (provider)
        |                                           |
        |  GetQuote(sku="sku-42", quantity=2)       |
        |------------------------------------------>|
        |                                           | compute price
        |  Quote(sku="sku-42", totalMinor=398000)    |
        |<------------------------------------------|
        |                                           |
~~~

This is a synchronous interaction from the application's viewpoint: Checkout sends a request and relies on the returned result to finish its operation. Yet the data may travel as **Protobuf over gRPC**, rather than an HTTP request with path/status/body in the REST sense.

**Pact primarily describes behavioral contracts between two applications.** To test this interaction style properly, contracts need a way to express **both the request message and response message(s)**. Pact V4 adds an interaction type for this case, rather than forcing teams to simulate request/reply as two disconnected asynchronous messages.

Problems solved include:

1. The consumer wants to describe **what content it sends** to the provider.
2. The consumer wants to describe **what reply it expects** when that request is handled.
3. Provider verification needs to prove the implementation accepts matching requests and produces matching responses.
4. Both sides need to preserve the **pairing context between request and response** inside a single interaction.

**The word "synchronous" refers to the request/reply exchange style at the contract layer**, not a promise that the network always responds instantly or that the underlying transport is strictly synchronous TCP. Request/reply over a broker can be synchronous for a business flow even when the broker delivers messages asynchronously.

## 2. Comparing Three Interaction Types in Pact V4

| Property | `Synchronous/HTTP` | `Asynchronous/Messages` | `Synchronous/Messages` |
| --- | --- | --- | --- |
| Model | HTTP request and HTTP response | A message/event emitted by provider for consumer to receive later | A request message paired with response message(s) in one interaction |
| Consumer states expectations on | URL/method/headers/body and HTTP status/response | Payload/metadata of received message | Payload/metadata of sent request **and** received reply |
| Example | `GET /api/v1/prices/sku-42` | `OrderCreated` emitted to Kafka | gRPC `GetQuote(QuoteRequest) → QuoteReply` |
| Response representation | HTTP response | No synchronous reply paired in the interaction | Response message or list of response messages in V4 model |
| Characteristic fields | Method/path/status and body | Contents, metadata of event | Contents, metadata of request **and** reply |
| Transport concerns | Built-in HTTP semantics | Separate broker/consumer handling | Needs appropriate RPC/transport mechanism or plugin |
| Not guaranteed automatically | Production network, business rules outside Pact | Message reliably received/processed on time | Timeouts, retries, correlation/streaming/flow control in production |

**Three notes:**

- HTTP also uses synchronous request/reply, yet for standard HTTP APIs choose `Synchronous/HTTP`. Do not switch to `Synchronous/Messages` just because "HTTP is synchronous too".
- An `OrderCreated` event emitted to a topic and processed later is not a synchronous reply. The right type is typically `Asynchronous/Messages`.
- A **request/reply over a message transport** can fit `Synchronous/Messages`, provided the framework version, transport, and plugin support mocking and verification properly. The specification expresses intent; **it does not implement transport itself**.

## 3. Conceptual Structure of a Synchronous Message Interaction

A synchronous interaction in V4 contains these logical parts:

- **Type**: interaction classified as `Synchronous/Messages`.
- **Description**: business scenario description, e.g., "checkout requests a quote for two products".
- **Provider state**: condition enabling the provider to produce the result, e.g., SKU priced at 199000 VND.
- **Request message**: content and metadata the consumer will send.
- **Response message(s)**: content and metadata the consumer expects to receive.
- **Matching rules and generators**: specifying which fields must match exactly, which match by type/format, and which values are generated dynamically.
- **Transport/plugin metadata (when needed)**: how bytes are represented, encoded/decoded, how RPC is invoked, and how responses are collected.

### 3.1. Model Sketch, Not a Complete Pact File

The snippet below **illustrates the conceptual shape** of a V4 interaction. Do not use it verbatim as an importable Pact JSON: real Pact files also depend on schema, content encoding, matching rules, metadata, and the chosen plugin.

~~~json
{
  "type": "Synchronous/Messages",
  "description": "checkout asks for a quote",
  "providerStates": [
    { "name": "sku-42 has a price of 199000 VND" }
  ],
  "request": {
    "contents": {
      "sku": "sku-42",
      "quantity": 2
    },
    "metadata": {
      "contentType": "application/json"
    }
  },
  "response": [
    {
      "contents": {
        "sku": "sku-42",
        "unitPriceMinor": 199000,
        "totalMinor": 398000,
        "currency": "VND"
      },
      "metadata": {
        "contentType": "application/json"
      }
    }
  ]
}
~~~

**The lesson here is the request → response pairing inside one interaction.** With gRPC/Protobuf, `contents` may represent binary-encoded contents and plugin-managed metadata, **not necessarily a JSON object as in the conceptual illustration**. Never hand-edit generated Pact JSON to "turn JSON into gRPC"; declare interactions using a compatible DSL/plugin and generate artifacts properly.

### 3.2. Why Is Response a List?

V4's synchronous messages model can express **one or more response messages** tied to a request. This creates room to represent transport reply styles, including streaming cases supported by plugins.

However:

- **Unary RPC** normally has one request and one response: the expected list holds one reply.
- For **streaming RPC**, verify exact plugin support for the streaming pattern, response counts, ordering, and metadata.
- The specification's ability to represent multiple responses **does not mean** every Pact JVM DSL, plugin, and verifier supports all forms of gRPC streaming.
- Payload contracts do not verify **backpressure**, flow control, arrival timing, mid-stream disconnects, or retry counts.

Never arbitrarily split a request/reply into two asynchronous interactions—"request event" and "reply event"—and treat them as a synchronous interaction. Separating them loses the explicit pairing between input and output.

## 4. Business Example: Pricing Quote over RPC

Use one consistent example throughout:

- **Consumer:** Checkout.
- **Provider:** Pricing.
- **Operation:** `GetQuote`.
- **Request:** SKU and desired quantity.
- **Response:** unit price, total amount, and currency.
- **Provider state:** SKU `sku-42` exists with unit price 199000 VND.
- **Pricing rule in example:** `totalMinor = unitPriceMinor × quantity`.

~~~text
Request:
  sku = "sku-42"
  quantity = 2

Provider state:
  sku-42 exists
  unitPriceMinor = 199000
  currency = "VND"

Response:
  sku = "sku-42"
  unitPriceMinor = 199000
  totalMinor = 398000
  currency = "VND"
~~~

Choosing integer `minor units` over floating-point numbers reduces rounding errors when exchanging money. Yet Pact still knows only what you declare: using an "any integer" matcher for `totalMinor` lets 198000 or 398000 pass **by type**, even if pricing calculation logic is wrong.

### 4.1. Defining the Interface with Protobuf

Example `quote.proto` (educational sample; real package and service conventions depend on the project):

~~~proto
syntax = "proto3";
package pricing.v1;

option java_multiple_files = true;
option java_package = "com.example.pricing.rpc";

service QuoteService {
  rpc GetQuote(QuoteRequest) returns (QuoteReply);
}

message QuoteRequest {
  string sku = 1;
  uint32 quantity = 2;
}

message QuoteReply {
  string sku = 1;
  int64 unit_price_minor = 2;
  int64 total_minor = 3;
  string currency = 4;
}
~~~

This is a **gRPC unary method**: one request, one reply. If the service defines `returns (stream QuoteReply)`, that is server-streaming and requires a corresponding contract/testing strategy; never assume this unary example tests streaming.

Protobuf supplies wire-level structure like field numbers and types. Pact can add **per-interaction expectations**: which values the consumer requires, which provider state yields that response, and which matchers accept variation. Using schemas does not replace provider verification, and provider verification does not replace Protobuf schema compatibility governance.

### 4.2. Real Handler in Java/Spring

In Spring Boot, a gRPC adapter can call the real business service. The abbreviated snippet below illustrates the main flow; gRPC endpoint registration annotations depend on the gRPC starter/framework used by the project:

~~~java
final class QuoteGrpcEndpoint
        extends QuoteServiceGrpc.QuoteServiceImplBase {

    private final PricingService pricingService;

    QuoteGrpcEndpoint(PricingService pricingService) {
        this.pricingService = pricingService;
    }

    @Override
    public void getQuote(
            QuoteRequest request,
            StreamObserver<QuoteReply> observer) {
        try {
            Price price = pricingService.findPrice(request.getSku());

            long total = Math.multiplyExact(
                price.unitPriceMinor(),
                Integer.toUnsignedLong(request.getQuantity())
            );

            QuoteReply reply = QuoteReply.newBuilder()
                .setSku(request.getSku())
                .setUnitPriceMinor(price.unitPriceMinor())
                .setTotalMinor(total)
                .setCurrency(price.currency())
                .build();

            observer.onNext(reply);
            observer.onCompleted();
        } catch (PriceNotFoundException error) {
            observer.onError(
                Status.NOT_FOUND
                    .withDescription("SKU not found")
                    .asRuntimeException()
            );
        }
    }
}
~~~

The code preserves **the translation layer from RPC request to business logic and RPC response**. Running in a real project requires imports, gRPC/Protobuf dependencies, adapter registration, quantity validation, and overflow handling. This is an illustration, **not a standalone-compilable Java file**.

Provider verification is meaningful when it passes through the real handler/serializer or a truly equivalent test boundary. Replacing `QuoteGrpcEndpoint` itself with a mock returning the expected `QuoteReply` makes the contract pass without testing Pricing.

## 5. Designing Consumer Pact Tests for Synchronous Messages

### 5.1. Consumer Expectations Should Be Exercised by the Real Client

An ideal consumer test exercising **Checkout's real RPC client** can:

1. Construct `QuoteRequest(sku="sku-42", quantity=2)` per the defined interface.
2. Send the request through the endpoint/mock transport spun up by the Pact plugin.
3. Receive the reply supplied by the Pact mock.
4. Decode `QuoteReply`, map it to Checkout's model, and consume the needed fields.
5. Output a Pact V4 file storing exact request/reply interactions and matching rules.

Example Java client invocation inside a test harness configured with Pact mock transport:

~~~java
// Snippet invoking the real client, NOT a complete Pact DSL.
// QuoteClient wraps Checkout's generated gRPC stub.
QuoteRequest request = QuoteRequest.newBuilder()
    .setSku("sku-42")
    .setQuantity(2)
    .build();

CheckoutQuote quote = checkoutQuoteClient.getQuote(request);

assertEquals("sku-42", quote.sku());
assertEquals(398000L, quote.totalMinor());
assertEquals("VND", quote.currency());
~~~

**The critical part not shown in the snippet** is setting up the synchronous message Pact interaction and pointing `checkoutQuoteClient` at the matching mock server/transport. With gRPC, this usually requires a Pact plugin/driver and configuring proto files, service/method, content type, or transport per toolchain capabilities. Never write a consumer test that just instantiates `QuoteReply.newBuilder()...` itself and claims the RPC client was tested.

### 5.2. Declaration Flow, Independent of DSL Version

The steps below are a **pseudo-workflow**, not official Pact JVM API method names:

~~~text
Given provider state:
  "sku-42 has a price of 199000 VND"

Define synchronous message interaction:
  description: "checkout gets a quote for two units"
  request type: pricing.v1.QuoteRequest
  request payload: sku="sku-42", quantity=2
  expected response type: pricing.v1.QuoteReply
  response payload:
      sku="sku-42"
      unit_price_minor=199000
      total_minor=398000
      currency="VND"
  matching rules:
      quantity: exact value 2 when needed
      sku: exact "sku-42" or documented SKU format
      currency: "VND" when this case requires VND
      total_minor: exact 398000 for this fixture, if price
                   calculation is part of consumer expectation

Run Checkout's RPC client against Pact mock transport.
Assert Checkout handles the reply.
Generate and publish the resulting Pact V4 artifact.
~~~

Do not guess API names from HTTP or asynchronous-message DSL examples. **Pact JVM version, plugin support, and Pact Specification version** must align. If your current library does not support synchronous messages for the target transport, upgrade or pick suitable tooling; hand-editing JSON or falling back to Pact V3 message tests will not provide equivalent protection.

### 5.3. Matchers Must Be Tight Enough Without Locking Random Data

| Field | Example | Suggested matching | Reason |
| --- | --- | --- | --- |
| Request `sku` | `sku-42` | Exact or valid regex matching client behavior | Protects the request Checkout actually sends |
| Request `quantity` | `2` | Exact if this scenario is "two units" | Preserves relationship to checked total |
| Reply `sku` | `sku-42` | Exact if consumer relies on echoing right SKU | Prevents provider returning another SKU's price |
| Reply `unit_price_minor` | `199000` | Exact in calculation fixture or number matcher if consumer ignores fixed price | Makes test intent clear |
| Reply `total_minor` | `398000` | Exact in this case + provider business unit tests | Type-only matcher does not verify multiplication |
| Reply `currency` | `VND` | Exact or supported set | Client may depend on currency unit |

Rules such as `total_minor = unit_price_minor × quantity` or "currency must be permitted in this market" usually need **additional unit/business tests**. Pact matching rules do not automatically cross-check different fields via business formulas.

## 6. Verifying the Provider: Not Just Reading One Event from a Queue

For asynchronous-message Pacts, provider verification typically checks the ability to generate one message when placed in a state. For **synchronous messages**, the verifier must check the **request → response** relationship via a supported transport/driver mechanism.

General flow:

~~~mermaid
sequenceDiagram
    participant C as Checkout CI
    participant B as Pact Broker
    participant V as Pact V4 verifier
    participant P as Pricing RPC server
    participant D as Test database / dependency stub
    C->>C: Run consumer test through Pact mock transport
    C->>B: Publish Pact V4 + Checkout version
    V->>B: Fetch synchronous message Pact
    V->>D: Set up provider state
    V->>P: Send request message over appropriate transport
    P->>D: Read fixture and run PricingService
    P-->>V: Return reply message
    V->>V: Match content + metadata + response count
    V->>B: Publish verification + provider version
~~~

Actual execution depends on the Pact verifier/plugin. With some transports, the plugin may communicate through a verifier adapter or callback rather than calling an RPC server over the network directly. Regardless of implementation, know **which component actually receives requests and produces replies**, instead of merely reading a PASS log.

### 6.1. Provider State: Create Conditions, Do Not Fake Results

Illustrative state setup on Pricing's side:

~~~java
@State("sku-42 has a price of 199000 VND")
void priceAvailable() {
    priceRepository.deleteBySku("sku-42");
    priceRepository.save(
        new PriceEntity("sku-42", 199000L, "VND")
    );
}
~~~

This is a Java/JUnit callback illustrating data setup; exact Pact V4 synchronous-message verifier configuration depends on framework/plugin. Keep `PricingService` and `QuoteGrpcEndpoint` real so the provider generates the response. If Pricing calls an external exchange-rate or inventory service, stub at the exact **outbound boundary** while keeping dedicated tests for that adapter.

**Do not mock the handler itself to return `QuoteReply`** and verify against that response. Doing so only proves the test returned the exact data it declared.

### 6.2. Isolating Data Between Interactions

Two interactions may set conflicting states:

- `sku-42 exists`: provider finds a price.
- `sku-42 does not exist`: provider must return the matching error.

If fixtures from a prior interaction linger in the database/cache, the next interaction may fail or, worse, PASS on leftover data. Ensure:

1. Dedicated test database/schema per suite or CI runner.
2. Identified fixtures, created and cleaned up per interaction.
3. Mock/stub scenarios and caches reset on state changes.
4. Idempotent cleanup that runs even after test failures.
5. Never rely on JUnit transaction rollback to undo changes committed by an RPC server on a different thread/transaction.
6. Avoid running two invocations sharing a fixed SKU in parallel against the same database.

For internally asynchronous RPC servers, ensure prior requests complete and side effects are cleaned up via proper synchronization before the next interaction; do not merely add a fixed `Thread.sleep`.

### 6.3. What Does a Passing Verification Protect?

**Can prove**, within configured test scope:

- The provider accepts requests with payload/metadata matching the description.
- The provider produces replies whose content and metadata the verifier matches.
- Required matching rules and provider states were applied.
- The verified implementation version can execute the interaction in the test environment.

**Does not prove on its own**:

- Production gRPC/Kafka/RabbitMQ infrastructure is properly configured and reachable.
- Production network timeouts, retries, TLS, service discovery, and authentication work.
- All running consumer versions/branches are compatible.
- Streaming RPC works under backpressure, cancellation, and ordering across all cases.
- Business rules outside matching rules always hold.
- Mocked outbound adapters are truly compatible with downstream providers.

Unchecked areas must have corresponding tests: protocol/adapter integration, unit/business, resilience, security, message-broker integration, or end-to-end smoke tests.

## 7. Metadata, Transport, Encoding, and Schemas

In synchronous messages, both **contents** and **metadata** matter. Consumers may depend on content type, schema/message types, correlation metadata, or transport details interpreted by plugins.

### 7.1. JSON and Protobuf Cannot Be Swapped Arbitrarily

Two messages with identical business meaning yet different wire formats:

~~~json
{
  "sku": "sku-42",
  "quantity": 2
}
~~~

Compared to a Protobuf `QuoteRequest` encoded into bytes per schema. Having both SKU and quantity does not ensure compatibility if one side actually sends JSON while the other expects Protobuf.

**When using a Protobuf/gRPC plugin**, specify the exact proto schema, message type/service method, and transport per plugin-supported configuration. Metadata like `contentType` or plugin info may be needed to decode contents.

Do not take an illustrative JSON snippet from documentation and claim it is a valid gRPC Pact without going through DSL/plugin generation and schema validation.

### 7.2. Wire-Level Protobuf Compatibility Is Not Application Compatibility

Changes that routinely require review:

| Change | Risk | How to verify |
| --- | --- | --- |
| Change field number | Receiver mis-decodes or ignores field | Never reuse numbers; enforce schema compatibility |
| Incompatible field type change | Parse failure or wrong semantic value | Schema checks and key Pact interactions |
| Add optional field | Old consumers may ignore it, yet logic needs review | Test behavior with relevant consumer versions |
| Change meaning of an enum value | Still decodes yet mis-processes | Consumer tests and contract cases for enums |
| Remove field still used by consumer | Client loses data, may see defaults | Pact/provider verification on deployed consumers |
| Rename service/method | Client fails to invoke RPC | Transport-level integration and contract/plugin |
| Change authentication requirement | Works locally, fails with `PERMISSION_DENIED` | Security integration and contract if consumer depends on it |

Protobuf proto3 has **default values** for many scalar fields; absence and default values can be hard to distinguish without proper presence tracking. Test design must therefore know which fields are genuinely required at the business layer, rather than relying only on decoding succeeding.

## 8. Error Behavior: Reply Message or Transport Error?

In HTTP Pact, codes like 404 or 503 sit in the HTTP response. In gRPC, errors like `NOT_FOUND`, `INVALID_ARGUMENT`, or `UNAVAILABLE` are usually reported via **gRPC status**, not always as a `QuoteReply` payload.

Suppose Pricing cannot find the SKU:

~~~text
GetQuote(sku="unknown", quantity=2)
  -> gRPC status: NOT_FOUND
  -> description: "SKU not found"
  -> no successful QuoteReply
~~~

Do not assume adding `{"error":"NOT_FOUND"}` to the response message list makes Pact verify a gRPC status. **Support for expressing and verifying transport-level errors depends on the plugin/runner**; dedicated configuration features or adapter integration tests may be required.

If the application chooses to express business errors inside a **reply payload** (e.g., a message with `outcome` and `error_code` fields), response matchers can check that payload as a synchronous message. Distinguish:

- **Business error payload:** a normal response message carrying an error status.
- **Transport/protocol error:** status/trailers or exceptions sent by the RPC framework, potentially outside the message body.

### 8.1. Matrix of Scenarios to Consider

| Scenario | Consumer expectation | Appropriate test |
| --- | --- | --- |
| Valid SKU, quantity=2 | Valid price reply | Synchronous-message Pact |
| Valid SKU, quantity=1 | Reply matching one unit | Separate interaction if consumer branches on it |
| Non-existent SKU | Error per RPC interface | Pact if plugin supports; otherwise RPC integration test |
| `quantity=0` | Validation error | Domain/unit + RPC adapter test |
| Pricing slower than deadline | Client handles timeout | Resilience test with real deadline |
| Service unavailable | Retry/circuit breaker/fallback | Transport/network integration test |
| Wrong-type JSON/Protobuf reply | Client fails to parse or verifier mismatches | Pact matchers + schema/codec tests |
| Request/reply mismatched | Client uses reply from another request | Correlation/broker integration test, not just payload matchers |

Do not turn every internal operational error into a Pact interaction. Include in contracts only what consumers truly rely on and what tooling can reliably test, protecting the rest with the right test layer.

## 9. Request–Reply Over a Broker: Correlation and Timeouts

An application may send a command to a queue and await a reply on a reply queue. The pattern remains request/reply at the application layer:

~~~mermaid
sequenceDiagram
    participant C as Checkout
    participant Q as Request topic / queue
    participant P as Pricing worker
    participant R as Reply topic / queue
    C->>Q: Command + correlationId=req-42
    Q->>P: Deliver command
    P->>R: QuoteReply + correlationId=req-42
    R->>C: Deliver matching reply
    C->>C: Complete request logic or timeout
~~~

When designing synchronous message Pacts for this scenario, split two groups of conditions:

**Payload contract:** request has SKU and quantity; reply has price and currency; metadata matches format.

**Transport/integration contract:** replies go to the right reply destination, carry matching correlation IDs, consumers locate replies, deadlines are reasonable, and messages are acked/retried per policy.

A Pact matcher on `correlationId` can guard **example shape/value** in a message, yet does not prove the queue system pairs each reply with the right request when multiple requests run concurrently. To prove correlation, write integration tests with concurrent requests, out-of-order replies, timeouts, and duplicate deliveries.

With Kafka/RabbitMQ, confirm **transport driver/plugin support for synchronous-message interactions** for your workflow. Do not assume sharing a topic and adding `correlationId` causes Pact JVM to build broker request–reply machinery automatically.

## 10. CI/CD and Pact Broker for Synchronous Messages

Typical workflow:

~~~mermaid
flowchart TD
    A["Checkout: consumer Pact V4 test"] --> B["Generate Pact synchronous-message interaction"]
    B --> C["Publish Pact + Checkout commit/branch"]
    C --> D["Pact Broker"]
    D --> E["Pricing CI selects Pacts to verify"]
    E --> F["Set provider state, run Pricing RPC implementation"]
    F --> G["Verify request/reply contents + metadata"]
    G --> H["Publish verification + Pricing version"]
    H --> I["Check compatibility for target environment"]
    I --> J{"Sufficient evidence for relevant versions?"}
    J -- "No" --> K["Block deploy / add verification"]
    J -- "Yes" --> L["Allow release candidate"]
~~~

### 10.1. Which Versions Must Appear in Results?

Example:

~~~text
Checkout commit C501
  -> Pact V4: Checkout(C501) / Pricing
  -> interaction: GetQuote sku-42, quantity=2

Pricing commit P703
  -> verify Pact of Checkout C501
  -> publish verification: Pricing(P703) verified Checkout(C501)

Deployment gate:
  -> evaluate Pricing P703 against Checkout versions
     currently deployed/slated for target environment
~~~

A passing result for Pricing P702 against Checkout C499 **does not prove** pair P703/C501 is compatible. Record exact provider builds, consumer Pact versions, branches, and target environment deployment/release records per your Pact Broker model.

### 10.2. Do Not Publish Results with Wrong Scope

If the verifier only calls a test-built **mock handler** or a callback returning a fixed reply, the result does not prove the Pricing implementation works. Pact Broker cannot see which beans were mocked internally.

Practical rules:

- Verify against the **provider implementation to be released** or an adapter containing real response-building logic.
- Only mock dependencies **behind the provider** when isolation reasons are clear.
- Use dedicated fixtures, reset states, and never bleed data across interactions.
- Run separate adapter/transport, schema, and security tests for areas outside Pact verification.
- Only publish verification results used as deployment gates when the pipeline upholds the agreed scope standard.

### 10.3. Relation to Spring Cloud Contract

**Spring Cloud Contract** can help describe contracts and generate provider tests and stubs in workflows it supports, especially popular for HTTP and message contracts in Java/Spring systems. **Pact** provides a consumer-driven model with Pact Broker and V4 interaction types.

Whichever tool you use, distinguish:

- Which **payload/metadata** does the message contract represent?
- Does it model a **paired request/reply** or a single asynchronous event?
- Do generated stubs support the real transport?
- Which provider build verified that contract and stub?
- Are consumers testing against the right artifact/Pact version?

There is no basis for treating every stub generated by Spring Cloud Contract as a V4 `Synchronous/Messages` Pact, or treating asynchronous message Pacts as synchronous RPC tests simply because two messages exist.

## 11. Important Limitations to Understand Before Adopting

| Misconception | Why it is inaccurate | Better practice |
| --- | --- | --- |
| "V4 synchronous message is just HTTP request/response" | HTTP has its own interaction type | Pick interaction type matching the real boundary |
| "Creating two async Pacts tests request–reply" | Loses request/reply pairing inside one interaction | Use `Synchronous/Messages` if transport supports it |
| "V4 spec support means every SDK supports it" | Specification, DSL, plugins, and verifiers have distinct support lifecycles | Lock compatibility matrix before rollout |
| "Illustrative JSON can serve as a gRPC Pact" | Binary codecs and plugin config may be required | Generate Pacts via transport-appropriate DSL/plugins |
| "One response sample proves streaming" | Does not automatically check message count, timing, or flow control | Check plugin support and add streaming integration tests |
| "Numeric matcher proves total price is right" | Type matchers do not check multiplication | Exact expectations where appropriate + business tests |
| "Provider test PASS proves network is healthy" | Verification may run via callbacks or local mock transports | Add network/adapter smoke and resilience tests |
| "Pact Broker knows if tests mocked too deeply" | Broker stores results, not internal execution paths | Enforce test scope in CI |
| "Reply having correlation ID means request matching works" | A valid field does not test multi-request routing | Test broker with concurrent requests |
| "gRPC NOT_FOUND error is a JSON error reply" | gRPC status lives at the protocol layer | Use supported plugin features or RPC integration tests |

## 12. Diagnostic Process When Verification Fails

When a synchronous message interaction fails to PASS, identify the **failure layer** before relaxing matchers:

1. **Specification type:** is the Pact truly V4 `Synchronous/Messages`, or another type?
2. **Toolchain:** are Pact JVM, Pact verifier, and plugin/transport compatible? Does the file have required metadata/plugin configs?
3. **Request content:** do serialization, content type, message type, field numbers, and metadata match?
4. **Provider state:** was the SKU fixture created and committed properly? Did a cache return stale data?
5. **Response content:** which field has the wrong type/value? Is the matcher exact, regex, type, or format?
6. **Response cardinality:** did unary return exactly one message? If multiple replies, which stream type does the verifier/plugin handle?
7. **Protocol error:** did the request reach the provider, or fail at TLS, method registration, deadline, or authorization?
8. **Versions:** which Checkout commit produced the Pact, which Pricing build verified? Are stale verification results being used?
9. **Mock scope:** does the test call the real Pricing implementation or a reply from a test double?
10. **Transport-specific proof:** which unproven aspects must move to adapter/integration tests?

Never automatically switch an exact matcher to a type matcher just to turn tests green. If business rules or interfaces validly changed, update the contract with review and verify impact on active consumer versions.

## 13. Applied Exercise

Design the contract between Checkout (consumer) and Pricing (provider) for RPC `GetQuote` with:

~~~text
QuoteRequest:
  sku = "sku-42"
  quantity = 2

QuoteReply:
  sku = "sku-42"
  unit_price_minor = 199000
  total_minor = 398000
  currency = "VND"
~~~

### Part A — Interaction Design

1. Distinguish why this is a synchronous message rather than an asynchronous event or HTTP interaction.
2. Sketch request contents, response contents, metadata, provider state, and matching rules in **one** V4 interaction.
3. Explain why the unary case has one reply, and why you cannot infer streaming support in the plugin.
4. Explain which fields should be exact, which can be type/regex, and why `total_minor` needs extra business tests if matchers only check type.

### Part B — Java/Spring Execution

5. Use proto to define `GetQuote`. Write a Pricing handler calling a real service with a test database or repeatable fixture.
6. In the consumer test, configure mock transport compatible with Pact JVM/plugin and invoke **Checkout's real RPC client**.
7. Create provider state "sku-42 has a price of 199000 VND" without mocking the whole Pricing handler.
8. Deliberately change currency to USD, omit a required field, or return the wrong total. Identify which matcher catches each bug and which business tests are needed.
9. Design an additional non-existent SKU error case; identify whether it is a reply payload or gRPC status and check plugin support.

### Part C — Operations

10. Run consumer CI to publish Pact V4 with Checkout version; run provider CI to verify the exact Pricing candidate.
11. Add adapter/transport tests for TLS, deadlines, connection errors, or correlation IDs (if over a broker).
12. Write a table "What Pact PASS proves / does not prove"; apply that exact scope when creating deployment gates on Pact Broker.

**Completion criteria:** a request/reply interaction with clear provenance, matchers aligned with consumer needs, isolated provider states, provider verification executing the real reply-creation path, and explicit identification of protocol/transport concerns tested outside Pact.

## Summary

**Pact Specification V4 synchronous messages** allow describing **request messages and response message(s) inside a single interaction**—distinct from HTTP interactions and asynchronous events. This provides the foundation for contract testing RPC and request–reply workflows when the Pact JVM ecosystem, verifier, and plugins support the target transport. In Java/Spring, test real clients on the consumer side, keep real reply-building implementations on the provider, manage metadata/codecs and matchers per consumer needs, isolate provider states, and attach verification results to exact version pairs on Pact Broker. Never mistake a verified payload contract for guarantees on timeouts, networks, streaming, or business rules outside matching rules.
