# Triggering Messages by Label via Stub Runner

In event-driven systems, consumers often need to verify how they handle a message without starting the real provider or waiting for an entire workflow across multiple services. Spring Cloud Contract Stub Runner supports this scenario by running message stubs generated from contracts. A consumer test can ask the stub to emit a contract-defined message via a **label**.

A label is an identifier name the test uses to select which message to trigger. Instead of publishing a hand-crafted payload in the test, the consumer calls a trigger matching the label; Stub Runner locates the stub message carrying that label and delivers the message through the configured test messaging infrastructure. The consumer then verifies how its listener, handler, or processing flow handles the message.

**Triggering by label tests the consumer against a message contract with a stable identifier.** It does not run the provider's business logic and does not prove the real provider actually emitted that message. For proof that the provider genuinely publishes the right event, run provider-side contract verification against the provider implementation.

This lesson belongs to the **Spring Messaging** chapter, within the scope of automating contract testing using Java/Spring, Spring Cloud Contract, Stub Runner, Pact, and CI/CD. It focuses on labels, `StubTrigger`, message destinations, payload/header matching, asynchronous assertions, test isolation, and the boundary between message stubs and provider verification.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why consumer tests need to trigger message stubs by label.
2. Distinguish label, message destination, event type, and payload.
3. Describe how messaging contracts define a triggerable message.
4. Use Stub Runner APIs such as `StubTrigger` to trigger messages by label.
5. Verify that messages emit through the messaging adapter and reach the right consumer.
6. Write assertions for payloads, headers, content type, and correlation metadata.
7. Handle asynchrony using bounded wait mechanisms instead of arbitrary sleeps.
8. Isolate destinations, consumer groups, queues, fixtures, and message state across tests.
9. Diagnose errors when labels do not exist, triggers fail to emit messages, or listeners receive nothing.
10. Distinguish consumer stub tests from provider message verification.
11. Manage stub artifact versions and test results in CI/CD.
12. Avoid using labels to hide contracts lacking message semantics or unverified providers.

## 2. What Problem Does a Label Solve?

Suppose `order-service` needs to process the `OrderConfirmed` event from `order-provider`. The consumer has a listener that updates order status, sends notifications, and logs history. The test needs an inbound message matching the contract.

If a test crafts an arbitrary JSON payload and publishes it straight to Kafka, it can exercise the listener, yet it no longer uses the agreed message contract artifact shared by provider and consumer. Hand-crafted payloads can drift on field names, headers, schema versions, or destinations.

Spring Cloud Contract allows describing message interactions and generating stubs. Consumer tests can trigger messages by label to reuse that exact contract.

~~~mermaid
flowchart TD
    A["Messaging contract"]
    B["Generated stub artifact"]
    C["Stub Runner"]
    D["Label trigger"]
    E["Message adapter / broker test"]
    F["Consumer listener"]
    G["Assertions"]

    A --> B --> C
    D --> C
    C --> E --> F --> G
~~~

This flow brings two benefits:
- Consumer tests use messages specified and versioned in contracts.
- Tests avoid crafting standalone payloads that risk drifting from contracts.

Still, this test uses a **stub message**. It does not prove the producer/provider code emitted the event at the right time, under the right business rules, or across the right transaction boundary.

## 3. Label, Destination, Event Type, and Payload Are Four Distinct Concepts

A message contract typically comprises multiple parts:

~~~text
label: order-confirmed
destination: orders.confirmed
headers:
  contentType: application/json
  eventVersion: "1"
body:
  orderId: O-901
  status: CONFIRMED
~~~

| Component | Example | Role |
|---|---|---|
| Label | `order-confirmed` | Name used by tests to ask Stub Runner to trigger the message |
| Destination | `orders.confirmed` | Topic, queue, channel, or adapter-specific destination |
| Event type | `OrderConfirmed` | Business kind of the event |
| Payload/body | `orderId`, `status` | Message data |
| Headers | `contentType`, `eventVersion` | Metadata traveling with the message |
| Correlation ID | trace/request ID | Links the message to a workflow or request |

Labels do not have to match destinations or event types. A team can have multiple contract labels emitting to the same destination, for example:
- `order-confirmed`: order confirmation event.
- `order-cancelled`: order cancellation event.
- `order-refunded`: refund event.

All three can land on topic `orders.events`, yet consumer tests select each scenario with its own label. Conversely, two different labels can describe payloads on one destination when consumers need to distinguish behaviors.

**A label is the test control key; destination and payload describe the emitted message.**

## 4. Message Contracts in Spring Cloud Contract

Spring Cloud Contract supports describing message producers/consumers via its DSL. Exact syntax varies by version and adapter type. An illustrative contract:

~~~groovy
Contract.make {
    label 'order-confirmed'

    outputMessage {
        sentTo 'orders.confirmed'

        headers {
            header('contentType', 'application/json')
            header('eventVersion', '1')
        }

        body(
            eventId: 'EV-901',
            orderId: 'O-901',
            status: 'CONFIRMED'
        )
    }
}
~~~

In the example:
- `label` is `order-confirmed`.
- `sentTo` specifies the destination the message is sent to.
- `headers` describes metadata.
- `body` describes the payload.

Helper names, header/body syntax, and how labels are packaged into generated stubs depend on the Spring Cloud Contract release. Follow the exact DSL supported by your project's plugin version; the example here conveys structure and meaning.

### A Contract Can Describe Input or Output

In messaging contracts, distinguish:
- Messages **emitted by the provider**: the provider is the producer, and the consumer receives them.
- Messages **sent into the provider**: the provider receives input and may process/emit output.
- An interaction may include a trigger/provider state to produce an output message.

For this lesson, label triggers in Stub Runner are used to **ask the stub to emit an output message** for consumer tests to process. Do not confuse this action with calling a business method on the real provider.

## 5. Stub Runner and StubTrigger

Stub Runner is the Spring Cloud Contract component that resolves stub artifacts and runs stubs inside tests. For messaging, consumer tests can use a trigger API to trigger a message by label.

A common usage is injecting the **`StubTrigger`** interface:

~~~java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:order-service:2.7.1:stubs",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class OrderEventConsumerTest {

    @Autowired
    StubTrigger stubTrigger;

    @Test
    void handlesConfirmedOrder() {
        boolean triggered = stubTrigger.trigger("order-confirmed");

        assertTrue(triggered);
        // Wait and verify consumer processed the message.
    }
}
~~~

This illustrates the typical Stub Runner API; imports, annotation packages, test context, and return types must match your active release. Some versions/APIs expose overloads or alternative trigger hooks. Verify the API against your exact dependency rather than copying verbatim from another release.

Meaning:
1. The Spring test context starts Stub Runner.
2. The stub artifact is resolved using the configured coordinates and mode.
3. Stub Runner locates the message stub carrying the requested label.
4. The message is emitted through the configured messaging integration.
5. The consumer listener receives the message if destination/binding match.
6. The test verifies processing outcomes.

### A Successful Trigger Does Not Mean the Listener Succeeded

When the API returns a boolean, `true` generally means the trigger label was found and dispatched per the API's contract. It does not substitute for asserting that the listener actually received the right message and completed expected behavior.

Tests need two assertion groups:
- Trigger selection/dispatch: the label exists and the trigger ran.
- Consumer behavior: the message was received, parsed, and processed properly.

## 6. Configuring Stub Artifacts for Messaging Tests

Consumers need the Stub Runner test dependency and a stub artifact containing message mappings. Example build dependency:

~~~kotlin
dependencies {
    testImplementation(
        "org.springframework.cloud:spring-cloud-starter-contract-stub-runner"
    )
}
~~~

Stub artifact coordinates can be configured on the annotation:

~~~java
@AutoConfigureStubRunner(
    ids = "com.example:order-service:2.7.1:stubs",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
~~~

Or via test properties:

~~~yaml
stubrunner:
  ids:
    - "com.example:order-service:2.7.1:stubs"
  stubs-mode: REMOTE
~~~

Versions and coordinates here are examples. Pick a Spring Cloud Contract release compatible with your Spring Boot/JDK/build tool. For regression/release tests, pin exact stub versions so the same consumer commit receives the same contract inputs.

### The Stub Artifact Must Contain the Messaging Contract

If the artifact contains only HTTP mappings or was published from an older build, the label trigger may fail to find it. When investigating:
- Confirm `groupId`/`artifactId`/`version`/`classifier`.
- Confirm the stub artifact was built from the target provider contract sources.
- Confirm the contract defines `label`.
- Confirm the artifact was published and resolved in the right mode.
- Inspect Stub Runner logs or metadata to see which stubs loaded.

Never verify merely that Stub Runner is on the classpath and assume message stubs loaded.

## 7. Choosing the Right Resolution Mode

Stub Runner can fetch stub mappings from multiple sources:

| Mode | Source | When to use |
|---|---|---|
| `CLASSPATH` | Stub mappings already on the test runtime classpath | Tests bundling stub dependencies alongside the app |
| `LOCAL` | Local Maven repository | Developer verifying an artifact just published locally |
| `REMOTE` | Remote artifact repository | CI using shared, versioned artifacts |

With `CLASSPATH`, ensure the exact stub artifact version is on the classpath. With `LOCAL`, watch out for stale stubs lingering in the local Maven repository. With `REMOTE`, repository metadata, credentials, and caches affect resolution.

Release tests should never depend on local artifacts on a developer's machine. Use remote immutable artifacts with exact versions and record the resolved coordinates.

## 8. Triggering a Message and Verifying the Consumer

Example consumer processing `OrderConfirmed`:

~~~java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:order-service:2.7.1:stubs",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class OrderConfirmedListenerTest {

    @Autowired
    StubTrigger stubTrigger;

    @Autowired
    OrderProjectionRepository projectionRepository;

    @Test
    void projectsConfirmedOrder() {
        boolean triggered = stubTrigger.trigger("order-confirmed");

        assertTrue(triggered);

        // Wait until the consumer listener updates the projection.
        // Then verify order O-901 has status CONFIRMED.
    }
}
~~~

This test can verify:
- Label `order-confirmed` exists in the stub.
- The message is emitted through the test messaging adapter.
- The listener is subscribed to the matching destination.
- The payload is deserialized.
- The handler updates the projection or calls the application service.
- Business outcomes are persisted as expected.

Do not simply assert the trigger returned `true` and finish. If the consumer listener never runs due to a wrong binding, the test would miss the bug. Assertions on the consumer side are required.

### Checking Consumer-Owned Side Effects

If the listener updates a database, check the record via consumer-owned repositories/services. If the listener emits another message, observe it via an isolated output test channel/queue. If the listener calls another API, stub that dependency and verify the expected request.

Keep test scope at the consumer boundary. Do not access the provider's internal database to confirm the provider emitted the message; that belongs to provider verification or other integration tests.

## 9. Verifying Message Payloads

A message contract should protect fields the consumer actually uses. Example:

~~~json
{
  "eventId": "EV-901",
  "orderId": "O-901",
  "status": "CONFIRMED",
  "confirmedAt": "2026-12-01T10:15:30Z"
}
~~~

Aspects to verify:

| Field | Type/semantics | Risk if changed |
|---|---|---|
| `eventId` | string/identifier | Consumer deduplication may break |
| `orderId` | string | Rename/type change breaks mapping |
| `status` | enum/string | Consumer fails to recognize new enum |
| `confirmedAt` | timestamp/ISO-8601 | Parser/timezone/precision mismatch |
| `optionalNote` | nullable/absent | Null and missing may carry different semantics |
| `items` | array | Shape or order changes can affect logic |

Stub Runner emits messages per the packaged contract. Consumer tests should verify the consumer processes messages conforming to that schema. If the listener receives the payload yet maps fields incorrectly, the test must fail at the consumer behavior assertion.

### Do Not Over-Constrain Every Field Mechanically

Contracts should protect fields consumers depend on. If the consumer ignores a metadata field that evolves independently, you do not need to lock it in every assertion. Conversely, never use overly loose matchers for fields governing routing, authorization, tenancy, or business state.

## 10. Message Headers and Content Type

Message headers can carry:
- Content type.
- Event version.
- Correlation ID.
- Partition key.
- Tenant identifier.
- Routing metadata.
- Delivery semantics or tracing context.

Example:

~~~text
contentType = application/json
eventVersion = 1
correlationId = corr-901
tenantId = tenant-17
~~~

Consumers may depend on content type to pick a deserializer, event version to pick a schema, and correlation ID to link workflows. Therefore, tests should verify the headers consumers actually rely upon.

Never hardcode credentials or sensitive data into contracts. When message headers carry auth metadata, use safe fixtures and dedicated security policy tests.

### Headers Differ from Body Fields

A `tenantId` field in the body is not automatically equivalent to a `tenantId` header. Broker routing, consumer interceptors, or security filters may inspect headers before deserializing the body. Contracts must specify the exact wire location of data.

## 11. Destination and Binding

Stubs can emit messages to a destination, such as topic `orders.confirmed`. Consumers must subscribe to the matching destination via Spring Cloud Stream bindings, Spring Integration channels, Kafka listeners, or the corresponding adapter.

Common pitfalls:
- Contract sends to `orders.confirmed`, listener subscribes to `order.confirmed`.
- Binding is configured under a different profile.
- Test context fails to start the binder.
- Destination is renamed in application properties.
- Stub Runner's messaging adapter and the consumer's messaging stack are incompatible.
- Tests use a real broker while the stub emits to a different in-memory channel.

Destination is part of the integration boundary whenever consumers depend on that channel/topic/queue name. Never alter it in tests just to "find the message" if production configuration stays different.

### Explicitly Verifying Destinations

Tests must confirm the listener actually receives messages through the configured adapter. You can use a test binder, channel adapter, or broker test container depending on architecture. Never call the listener method directly if the goal is to verify messaging bindings.

Calling a listener method directly helps unit-test handler logic, yet it skips destination, serialization, headers, and broker integration.

## 12. Asynchronous Assertions: Waiting Properly for Messages

Messaging is typically asynchronous. `trigger()` can return before the listener finishes processing. Immediate assertions may therefore query the database before the consumer writes data.

An anti-pattern:

~~~java
stubTrigger.trigger("order-confirmed");
Thread.sleep(1000);
assertEquals("CONFIRMED", repository.findStatus("O-901"));
~~~

Fixed sleeps:
- Waste time when the system processes quickly.
- Fall short when CI or the broker runs slowly.
- Do not express the actual completion condition.
- Breed flaky tests.

Await an explicit condition with a clear timeout, for example using Awaitility:

~~~java
stubTrigger.trigger("order-confirmed");

await()
    .atMost(Duration.ofSeconds(5))
    .untilAsserted(() -> {
        assertEquals(
            "CONFIRMED",
            projectionRepository.findStatus("O-901")
        );
    });
~~~

This example requires the matching Awaitility dependency and imports. Timeouts should reflect a reasonable test SLA, never extend endlessly. If listeners can retry, assertions should verify the expected final state and avoid races from reading records mid-update.

### Trigger Result vs. Processing Result

There are three distinct moments:
1. Stub Runner locates the label.
2. The adapter emits the message.
3. The consumer receives and finishes processing.

A boolean from `trigger` does not prove all three occurred. Use observable consumer-side assertions and correlation IDs when identifying specific messages.

## 13. Avoiding Cross-Test Message Mix-Ups

If multiple tests share destination `orders.confirmed`, one listener test can pick up a message from another test. Under parallel execution, this gets worse.

Isolation approaches:
- Per-test or per-class destinations/topics when supported by the adapter.
- Dedicated consumer groups.
- Unique correlation IDs.
- Distinct payload identifiers per test.
- Isolated queue/channel test contexts.
- Scoped cleanup of message journals/offsets.
- Resource locks if tests must share a global destination.

Do not merely reset a listener mock in `@BeforeEach` and assume broker state is clean. Broker offsets, queue backlogs, and in-memory channels have their own lifecycles.

### Consumer Groups and Kafka

In Kafka, consumers in the same group split partitions and messages. If multiple tests share a group ID, one test can consume the message another test awaits. Use distinct groups or topic namespaces. If tests reuse a fixed topic, manage offsets and cleanup explicitly.

### RabbitMQ

Durable queues can retain messages across test runs. Fresh tests can pick up stale messages. Use dedicated queues or delete queues owned by the test upon completion. Never purge a shared queue while other tests are running.

## 14. Why Can a Label Trigger Fail?

| Symptom | Possible cause | How to investigate |
|---|---|---|
| `trigger` returns `false` | Label missing or stub not loaded | Check label and resolved stub artifact |
| `StubTrigger` bean not found | Missing Stub Runner auto-config/test setup | Check dependencies, annotations, and context |
| Trigger succeeds but no message arrives | Messaging adapter/binder unconfigured or wrong destination | Inspect adapter, channels, and bindings |
| Listener misses message | Consumer subscribed to wrong destination/group | Check bindings, topics/queues, and groups |
| Listener receives but fails to parse | Content type/headers/schema mismatch | Inspect message headers and body |
| Consumer processes twice | Retry/redelivery or duplicate test trigger | Check delivery semantics and idempotency |
| Flaky pass/fail | Async race or shared destination | Use Awaitility and isolate test resources |
| Passes locally, fails in CI | Different stub version, profile, or binder | Log resolved coordinates and active config |
| Old message processed | Stale queue/offset/backlog from prior run | Per-test cleanup/namespacing |
| Right payload, wrong side effect | Bug in handler/business logic | Inspect consumer service and transactions |

### Debugging Sequence

1. Confirm stub artifact and version.
2. Confirm label exists in the published contract.
3. Confirm Stub Runner resolved the right artifact/mode.
4. Confirm the trigger API bean is injected.
5. Confirm the messaging adapter is active.
6. Confirm destination and consumer binding match.
7. Inspect message headers and body.
8. Confirm the listener receives the message.
9. Await side effects with an explicit timeout.
10. Check duplicates, retries, offsets, and cleanup.

Never hand-edit payloads in generated stub artifacts. Edit contract sources, regenerate, and publish a new version.

## 15. Provider-Side Message Verification Differs from Consumer Trigger Tests

This is a critical boundary.

**Consumer trigger test:**
- Stub Runner emits a message from the stub.
- Consumer listener receives the message.
- Test checks consumer parsing and processing.
- Does not run the provider's producer implementation.

**Provider message verification:**
- Real provider implementation starts in the test.
- Provider state or trigger methods establish conditions to emit the message.
- Test verifies the provider emits a contract-compliant message.
- Can inspect destination, headers, and payload of the real message.

In Spring Cloud Contract, provider-side message contracts can use trigger methods via `triggeredBy(...)` or the DSL/version-appropriate mechanism. Conceptual example:

~~~groovy
Contract.make {
    label 'order-confirmed'

    input {
        triggeredBy('confirmOrder()')
    }

    outputMessage {
        sentTo 'orders.confirmed'
        body(
            orderId: 'O-901',
            status: 'CONFIRMED'
        )
    }
}
~~~

This illustrates the idea of a provider test invoking a trigger method and verifying the output message; exact syntax/adapters must match your Spring Cloud Contract version. Trigger methods in provider verification are provider-owned test hooks—not the consumer calling `StubTrigger.trigger(label)` to ask a stub to emit a message.

| Characteristic | Consumer Stub Runner trigger | Provider message verification |
|---|---|---|
| Message source | Stub artifact | Provider implementation |
| API/trigger | `StubTrigger` by label | Provider trigger method/state per contract |
| Goal | Verify consumer handles message | Verify provider emits message |
| Producer business logic | Does not run | Runs via trigger method/implementation |
| Evidence | Consumer compatibility with stub | Provider behavior in test environment |
| Interchangeable? | No | No |

A trustworthy pipeline needs both if the organization wants proof on both producer and consumer sides.

## 16. Do Not Confuse Label with Provider State

Provider state describes data preconditions required before an interaction, such as:
- Order `O-901` has been paid.
- Customer `C-17` exists.
- Stock for `KB-42` has two units available.

A label is an identifier letting a consumer test ask a stub to emit a message. Provider state is typically used in provider verification to prepare the real implementation. A label does not create database fixtures or run provider business logic on its own.

When a consumer triggers label `order-confirmed`, Stub Runner has no idea whether order `O-901` actually exists in the provider's database. The payload is already baked into the stub. This benefits consumer isolation, yet it is not proof the producer can generate the event from real data.

## 17. Versioning Message Contracts and Stub Artifacts

Message labels live inside contract sources and stub artifacts. Whenever payloads or destinations change, publish a new versioned stub artifact through your workflow.

Example:

| Provider stub version | Label | Destination | Payload |
|---|---|---|---|
| 2.7.0 | `order-confirmed` | `orders.confirmed` | `orderId`, `status` |
| 2.8.0 | `order-confirmed` | `orders.confirmed` | adds `confirmedAt` |
| 3.0.0 | `order-confirmed` | `order.events.v2` | schema v2 |

Consumer regression suites should pin exact stub versions so the same commit always gets the same message contracts. Using dynamic `latest` can silently change listener test inputs between runs.

If destinations or required fields change, plan compatibility and migration:
- Add optional fields before consumers require them.
- Keep older event versions alive during rollout.
- Let consumers support both schemas when necessary.
- Do not delete old labels while deployed consumer versions still use them.
- Record which contract version a provider build verified.

## 18. Labels Should Be Stable and Meaningful

Labels are test-facing identifiers. They should be:
- Concise and descriptive of the event/scenario.
- Unique within the stub artifact if lookups must be unambiguous.
- Decoupled from internal provider method names.
- Free of secrets or environment-specific data.
- Consistent across test runs.
- Named under a unified convention.

Examples:
- `order-confirmed`
- `order-cancelled`
- `payment-authorized`
- `payment-declined`
- `inventory-reserved`

Avoid generic labels like `message1`, `test`, `event`, or file-path-dependent labels. If multiple contracts share the same label, Stub Runner may fail to disambiguate or trigger unpredictably; enforce uniqueness within artifact/provider scope per your API version.

### A Label Is Not a Version

Do not name a label `order-confirmed-v2.8.1` merely to encode the stub version. Version already belongs in artifact coordinates. Labels represent message scenarios; versions represent artifacts/provenance. When schema version is a business header field, put it in message headers rather than overloading labels.

## 19. Multiple Labels and Multiple Messages

A consumer may need to test several event scenarios:
- An order-confirmed message.
- An order-cancelled message.
- An order-refunded message.

Tests can trigger each label in separate test cases:

~~~java
@Test
void handlesConfirmedOrder() {
    assertTrue(stubTrigger.trigger("order-confirmed"));
    await().untilAsserted(() ->
        assertEquals("CONFIRMED", projection.status("O-901"))
    );
}

@Test
void handlesCancelledOrder() {
    assertTrue(stubTrigger.trigger("order-cancelled"));
    await().untilAsserted(() ->
        assertEquals("CANCELLED", projection.status("O-902"))
    );
}
~~~

Each test needs distinct fixture IDs so they do not overwrite the same order record. When triggering multiple labels in one test to exercise a workflow, specify ordering and correlation explicitly. Never rely on test runner method execution order; express sequence directly inside the test scenario if business rules require it.

### Can One Label Emit Multiple Messages?

A contract or stub setup may describe multiple related messages/outputs, yet trigger semantics and message counts depend on the DSL, stub format, and adapter. Never assume one trigger call always emits exactly one message if contracts define multiple outputs. Verify counts and order with appropriate tests, inspecting contract/generated stub metadata and test reports.

## 20. Testing Ordering and Duplicate Delivery

Message brokers usually do not provide application-level exactly-once processing as easily as developers expect. Consumers can receive duplicates from retries/redelivery, rebalances, or handler crashes after committing side effects.

A simple stub trigger normally emits once per stub behavior. It does not simulate all delivery semantics of production brokers. If consumers depend on idempotency:
- Write dedicated tests sending the same message multiple times.
- Verify event IDs / deduplication keys.
- Verify handlers never produce duplicate side effects.
- Verify transaction boundaries between database writes and acknowledgements.
- Use broker integration tests when proving real delivery semantics.

If consumers require ordering between `OrderCreated` and `OrderConfirmed`, triggering two labels sequentially in a test checks sequential handling logic, yet does not prove production brokers preserve ordering under concurrency/partitioning. Match test adapters and broker integration tests to the exact claims you want to protect.

## 21. Retries and Asynchronous Processing

A consumer listener may:
- Deserialize messages.
- Validate schemas.
- Call application services.
- Write to databases.
- Acknowledge messages.
- Retry on transient errors.
- Dead-letter messages after exhausting retry policies.

A simple stub trigger does not automatically exercise all of these mechanisms. Layer tests appropriately:
- Consumer contract tests: schemas, headers, destinations, and consumer logic.
- Handler unit tests: validation, branching, and idempotency.
- Broker integration tests: acknowledgements, retries, dead-lettering, and ordering.
- Provider verification: producer emits messages per contract.

Do not drag every broker behavior into contract stub tests when outside the claim being tested; likewise, never use stub triggers to claim production retry policies are verified.

## 22. Test Fixtures and Data Isolation

Message bodies often hold fixed order IDs like `O-901`. When parallel tests share the same ID, one test can observe side effects from another.

Principles:
- Use distinct entity IDs or namespaces per test.
- Use distinct correlation IDs when consumers track workflows.
- Clean up only records owned by the test.
- Never reset an entire shared database.
- Never share uncontrolled queue/topic state.
- Isolate consumer groups/offsets when adapters require it.
- Wait for processing to finish before cleanup.
- Ensure fixtures are visible to listener threads.

If listeners execute on another thread, uncommitted test transactions can hide fixtures. Use proper fixture setup and safe cleanup rather than adding sleeps to paper over races.

## 23. Observability: Tracing Labels to Messages and Side Effects

When tests fail, logs should reveal:
- Stub artifact group/artifact/version.
- Triggered label.
- Destination.
- Test event ID and correlation ID.
- Consumer group or binding if applicable.
- Trigger result.
- Listener received timestamp.
- Handler outcome/failure.
- Side-effect/assertion outcome.

Never log tokens, secrets, or full sensitive payloads. With test data, synthetic IDs suffice for traceability.

An illustrative report:

~~~text
stub=order-service:2.7.1:stubs
label=order-confirmed
destination=orders.confirmed
eventId=EV-901
correlationId=ct-run-184
triggered=true
consumerReceived=true
projectionStatus=CONFIRMED
result=PASS
~~~

This is a project-defined logging format, not a mandatory default output of Stub Runner.

## 24. CI/CD for Message Stub Tests

Consumer pipelines can:
1. Check out consumer commit.
2. Resolve exact provider stub artifact.
3. Start Stub Runner and the messaging test adapter.
4. Run consumer tests by labels.
5. Collect reports, resolved stub coordinates, and test results.
6. Publish consumer test results.
7. Run compatibility/release gates against deployed or candidate provider versions.

Provider pipelines can:
1. Check out provider commit.
2. Generate provider tests and message stubs from contract sources.
3. Run provider-side message verification against the real implementation.
4. Collect PASS/FAIL/skipped/in-progress counts.
5. Publish immutable stub artifacts with provenance.
6. Record provider versions and deployment metadata per environment.

~~~mermaid
flowchart TD
    A["Provider contract + implementation"]
    B["Generate message stubs and provider tests"]
    C["Run provider message verification"]
    D["Publish versioned stub artifact"]
    E["Consumer resolves pinned stub"]
    F["Trigger label"]
    G["Consumer listener assertions"]
    H["Compatibility/release gate"]

    A --> B --> C --> D --> E --> F --> G --> H
~~~

Never publish a stub artifact as provider-verified if provider tests were not generated/executed. In-progress contracts may yield stubs without generating corresponding provider tests; release pipelines must respect that state.

### Never Use Latest as Sole Release Evidence

Consumers may run a candidate lane using dynamic versions for early feedback, yet regression/release tests should pin exact stub artifact versions. Reports must record the actual resolved versions.

## 25. Distinguishing Stub Runner Label Triggers from Pact Messaging

Pact supports message-based contracts and provider verification for message producers, though its mechanisms differ from the Spring Cloud Contract Stub Runner label API.

| Criterion | Spring Cloud Contract Stub Runner | Pact messaging |
|---|---|---|
| Contract source | SCC Groovy/YAML DSL | Pact consumer message tests |
| Consumer message test | Trigger stubs by label | Consumer test builds/verifies message interactions via Pact API |
| Stub artifact | Can be packaged in Maven artifacts | Distinct Pact document / Broker workflow |
| Provider verification | SCC generated provider tests | Pact provider message verifier/handlers |
| Version selection | Stub artifact coordinates | Pacticipant versions and Broker selectors |
| Trigger API | `StubTrigger` by label | Does not use SCC `StubTrigger` |

Never use `StubTrigger` to trigger Pact Broker messages. If a system uses both tools, reports must clearly separate tool, contract source, artifact version, and evidence.

## 26. Common Design Pitfalls

| Anti-pattern | Consequence | Fix |
|---|---|---|
| Duplicate labels | Ambiguous or non-deterministic triggers | Keep labels unique under clear conventions |
| Using destination as label unintentionally | Multiple scenarios on one destination become indistinguishable | Label by event/scenario |
| Asserting only trigger returned `true` | Unclear whether consumer listener processed anything | Await/assert side effects |
| Calling listener method directly | Skips bindings, serialization, headers | Use test messaging adapters where needed |
| Hand-crafting payloads outside contracts | Consumer tests drift from stubs/providers | Trigger messages from versioned stubs |
| Hardcoding stub version `latest` | Non-reproducible tests | Pin exact versions for regression/release |
| Sharing one queue/group across all tests | Cross-consumed messages, offset races | Dedicated namespaces/groups or locks |
| Fixed sleeps | Flaky and slow | Awaitility with bounded timeouts |
| Treating stub triggers as provider tests | False confidence | Dedicated provider-side verification |
| Hand-editing generated stub mappings | Lost on regeneration | Edit contract sources and republish |
| Omitting label/artifact versions in logs | Hard to triage | Log provenance and trigger metadata |
| Assuming one trigger equals exactly-once | Misses duplicates/retries | Test idempotency and broker semantics separately |

## 27. Review Checklist for Label-Triggered Message Tests

- [ ] Stub artifact `groupId` and `artifactId` are right.
- [ ] Resolution mode (`CLASSPATH`/`LOCAL`/`REMOTE`) is explicit.
- [ ] Stub version is pinned for regression/release.
- [ ] Contract defines a label and names it stably.
- [ ] Label is not confused with destination or event type.
- [ ] Destination matches consumer binding.
- [ ] Message body and headers match the schema consumers need.
- [ ] Content type and event version are checked when depended upon.
- [ ] `StubTrigger` is injected from the Stub Runner test context.
- [ ] Trigger is called once per scenario as intended.
- [ ] Tests verify trigger selection/dispatch.
- [ ] Tests await consumer processing with bounded timeouts.
- [ ] Assertions observe consumer-owned behavior.
- [ ] No fixed sleeps are used for synchronization.
- [ ] Queues/topics/groups/offsets are isolated.
- [ ] Fixtures and correlation IDs are isolated per test.
- [ ] Cleanup never disrupts other tests.
- [ ] Consumer stub tests are never mistaken for provider verification.
- [ ] Provider message tests run against real implementations when producer proof is needed.
- [ ] CI reports record labels, stub coordinates, and results.
- [ ] Provisional stubs are never published as verified artifacts.
- [ ] Pact messaging workflows are not confused with SCC `StubTrigger`.

## 28. Scenario Exercises

### Scenario A — Trigger Returns True but Consumer State Unchanged

The test calls `StubTrigger.trigger` with label `order-confirmed` and receives `true`, yet the order projection stays `PENDING`.

**Analysis:** The label was found and triggered, yet the listener may not have received the message, binding may be wrong, deserialization may have failed, or async processing has not completed. Check destination, adapter, listener logs, and await side effects with a timeout.

### Scenario B — Label Not Found

Stub Runner started, yet triggering label `payment-authorized` returns `false`.

**Analysis:** The artifact may lack that label, the wrong version resolved, contracts were not generated/published, or lookup IDs mismatch. Check exact stub coordinates, labels in contract sources, and artifact provenance.

### Scenario C — Consumer Receives Message from Another Test

Two tests share `orders.confirmed`; one waits for `O-901` yet receives `O-902`.

**Analysis:** Destination or consumer group/shared queue is shared. Use unique event/correlation IDs, topic/queue/group namespaces, or serialize access to shared resources.

### Scenario D — Test Passes Before Provider Implements Producer

The consumer triggers the label and handles the message successfully, even though production provider code cannot emit `OrderConfirmed` yet.

**Analysis:** This is a consumer stub test. It does not run the provider's producer implementation. Provider message verification and rollout evidence are required before declaring integration complete.

### Scenario E — Right Body, Listener Fails to Deserialize

The stub sends the right JSON body yet omits `Content-Type` or the event version header the listener needs.

**Analysis:** Message contracts must describe header dependencies. Inspect adapter header propagation, serializer/deserializer, and binding config; never compare JSON bodies alone.

### Scenario F — Message Processed Twice

A test triggers one label, yet the projection updates twice or side effects duplicate.

**Analysis:** Check listener retry/redelivery, adapter behavior, duplicate triggers, event IDs, and idempotency. Trigger tests do not prove exactly-once delivery.

### Scenario G — Passes Locally, Fails in CI

Local runs pick up a freshly published stub artifact, while CI resolves an older version lacking the new label.

**Analysis:** Log exact resolved coordinates, repository mode, cache, and provider build provenance. Pin approved versions and publish shared artifacts.

### Scenario H — One Destination, Multiple Event Labels

A team uses label `orders.events` for `OrderCreated`, `OrderConfirmed`, and `OrderCancelled`; tests trigger and receive the wrong scenario.

**Analysis:** Destination and label have distinct purposes. Share the destination if architecture requires it, yet assign a distinct label to each message contract.

### Scenario I — Using StubTrigger in a Pact Messaging Test

A developer tries to inject `StubTrigger` in a project using only Pact Broker.

**Analysis:** `StubTrigger` belongs to Spring Cloud Contract Stub Runner. Pact messaging has its own consumer/provider APIs. Use the tool matching your contract source.

### Scenario J — Trigger Followed by Two-Second Sleep

Tests usually pass but occasionally flake on slow CI runners.

**Analysis:** Sleeps do not synchronize with actual processing completion. Use Awaitility or bounded latches/futures, correlation IDs, and side-effect assertions.

## Conclusion

Triggering messages by label via Spring Cloud Contract Stub Runner lets consumer tests pick a versioned message contract, emit messages through a test messaging adapter, and verify listeners handle them properly. Labels identify triggers; destinations specify where messages go; headers and bodies describe data consumers receive.

**Stub triggers test only the consumer against simulated messages—they do not prove the real provider emitted the event.** For two-sided evidence, combine consumer Stub Runner tests with provider-side message verification on the real implementation, manage artifact versions explicitly, isolate messaging resources, and use bounded asynchronous assertions. When labels, destinations, payloads, and provenance are controlled, message tests become reproducible and provide meaningful contract evidence for CI/CD.
