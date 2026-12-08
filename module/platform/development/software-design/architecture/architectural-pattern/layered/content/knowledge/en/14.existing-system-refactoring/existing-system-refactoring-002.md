# Using Characterization Tests to Protect Behavior Before Refactoring

When improving a long-running system, the main difficulty is not only understanding the source code. Many important behaviors may not be fully described in documentation: how the system rounds currency, the order in which discounts are applied, rules for handling missing data, returned error codes, or side effects produced when an operation finishes. A change that appears merely to clean up structure can unintentionally alter behaviors that users or other systems depend on.

**Characterization tests** help record the actual behavior of a system before changing its structure. Instead of starting with the assumption that legacy code does what the documentation claims, you provide controlled inputs, observe the current outputs and side effects, and turn those important observations into repeatable tests. These tests create a safety net for step-by-step refactoring.

This lesson belongs to the SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED module, with the goal of learning software organization using layered architecture. In this context, characterization tests help clarify contracts between presentation, application, domain, and data access layers even when boundaries in the legacy system are still blurry. The immediate objective is to protect existing behavior that is important enough to keep; whether that behavior should be improved is a separate decision requiring justification.

## 1. What do characterization tests record?

A typical test usually starts from a known requirement or design: given input X, the system must return output Y. A characterization test starts from a different question: given input X, what does the current system actually do?

For example, a legacy shipping fee calculation system might have poorly documented rules:

- Are fees rounded per line item or only on the final total?
- Is an unrecognized zone code rejected, or does it fall back to a default fee?
- Is an order with weight equal to a threshold placed in the lower or higher bracket?
- Is the fee calculated before or after applying promotions?
- When the configuration table cannot be queried, does the system return an error or use cached configuration?

Characterization tests construct representative input cases, run them on the current version, and record the observed results. Those results may include:

- Return values, status codes, and response structures.
- Data written, updated, or deleted.
- Events, messages, emails, or calls to external systems.
- Order of operations meaningful to callers.
- Exceptions, error codes, and edge-case data handling.

Remember that characterization test results describe current behavior—they do not prove that behavior is business-correct. If the current system has a known bug, the test may record that bug so refactoring does not accidentally alter it before the team decides how to fix it. When fixing a bug, change the expectation deliberately and clearly document the reason.

## 2. Differences between characterization tests and specification-based tests

The two types of tests may look identical syntactically, but they differ in where expectations come from:

| Criterion | Specification-based test | Characterization test |
|---|---|---|
| Where do expectations come from? | Confirmed requirements, contracts, or business decisions | Observed behavior of the current version |
| Primary question | Does the system do what was defined? | What is the system currently doing in this case? |
| Detecting legacy bugs | Can detect them if the specification covered that case | Can record both correct behavior and existing quirks/bugs |
| Pre-refactoring goal | Verify the system satisfies the intended contract | Reduce the risk of accidentally altering poorly understood behavior |
| When expectations change | When the specification is updated or a bug is confirmed | When the team decides old behavior should change and accepts the impact |

A characterization test can become a regression test once the behavior is understood and accepted as the contract. Conversely, do not turn every accidental output of a legacy system into a long-term commitment. Distinguish what users depend on, what integrated systems rely on, and internal details that do not need protection.

## 3. Selecting high-risk flows before writing tests

You do not need to record the entire legacy system upfront. Start with flows that carry high change risk or severe consequences if broken:

- Flows involving revenue, payments, balances, inventory, or data that cannot be easily restored.
- Flows shared by multiple controllers, background jobs, or other systems.
- Components with many conditional branches, multiple queries, or multiple side effects.
- Codebases with few tests, sparse documentation, or dependencies on legacy libraries/services.
- Areas soon to undergo layer separation, framework changes, persistence changes, or API contract changes.

A practical approach is to map the flow from its entry point to where effects occur:

~~~mermaid
flowchart LR
    IN["HTTP / Job / Message"] --> P["Presentation adapter"]
    P --> A["Application orchestration"]
    A --> D["Business rules"]
    D --> R["Repository / external port"]
    R --> DB["Database / external system"]
    A --> OUT["Response / event"]
~~~

For each flow, record inputs, critical data read, business decisions, data changes, and side effects. This map does not need to mirror the ideal package structure; it only needs to be sufficient to select valuable observation points before refactoring.

## 4. Starting with observation from the outside

When legacy code is hard to understand, prioritize testing through the interface that users or other components already use: HTTP endpoints, public service methods, command handlers, batch jobs, or message consumers. This approach reduces dependence on internal class names and structures that may change during refactoring.

For example, testing a shipping fee endpoint can verify the current response:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class LegacyShippingEndpointCharacterizationTest {

    @Autowired
    MockMvc mvc;

    @Test
    void recordsCurrentShippingQuoteResponse() throws Exception {
        mvc.perform(post("/legacy/shipping/quote")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {
                      "zone": "INNER",
                      "weightKg": 4.5,
                      "declaredValue": 250000
                    }
                    """))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.currency").value("VND"))
            .andExpect(jsonPath("$.fee").isNumber())
            .andExpect(jsonPath("$.serviceCode").isNotEmpty());
    }
}
~~~

This test illustrates recording an HTTP contract. When running it for the first time against the current system, observe the actual `fee` and `serviceCode` values and decide whether to lock down those exact values. Do not merely assert that a field exists if the exact value is what clients or integrated systems depend on. Conversely, do not assert every dynamic header, timestamp, or request ID if they change on every run and are not behavior that needs protection.

If a response contains unstable fields, normalize or ignore just those fields in the comparison while keeping meaningful fields. Normalization must not erase important differences such as line order, monetary values, or status codes.

## 5. Using controlled test data

A characterization test is reliable only when inputs and the environment are stable enough for repeatable results. Control:

- **Time:** pass a `Clock` or fix the instant if the system may depend on date, time, time zone, or expiration.
- **ID/random generation:** use a replaceable ID or random source in tests if those values affect results.
- **Database data:** create isolated fixtures per test, clearly define initial state, and clean up data afterward.
- **External services:** use stubs or fakes at the network boundary to avoid depending on live service state while recording application behavior.
- **Configuration:** pin feature flags, tax rates, fees, locales, and time zones that influence results.

Do not replace every dependency with a mock. If the goal is to record how a legacy SQL query behaves, an appropriate test database is needed. If the goal is to record how the application reacts when the payment gateway returns an error, a fake payment gateway is sufficient and keeps the test stable.

A fixture should describe meaningful data rather than relying on accidental environment IDs. For example, create an `ACTIVE` customer, a product with a defined SKU, and an order with two line items. Then the test focuses on behavior when executing the use case on that fixture.

## 6. Creating seams to observe hard-to-test systems

Legacy code sometimes opens connections directly, reads the system clock, accesses static singletons, or calls external services inside logic. These dependencies make tests hard to control.

A **seam** is a point in a program where you can alter called behavior without rewriting all the logic. You can create seams by:

- Extracting an interface around a network call or data access.
- Passing `Clock`, a UUID generator, or configuration via constructor.
- Wrapping a static API or legacy library in a small adapter.
- Separating pure calculation from data reading/writing.
- Using a factory to control implementation creation.

For example, instead of reading time directly inside a service:

~~~java
public class SubscriptionService {
    public boolean isExpired(Subscription subscription) {
        return subscription.getExpiresAt().isBefore(Instant.now());
    }
}
~~~

you can inject a `Clock`:

~~~java
public class SubscriptionService {
    private final Clock clock;

    public SubscriptionService(Clock clock) {
        this.clock = clock;
    }

    public boolean isExpired(Subscription subscription) {
        return subscription.getExpiresAt().isBefore(Instant.now(clock));
    }
}
~~~

The test can use a fixed clock:

~~~java
@Test
void recordsExpirationBoundary() {
    Clock clock = Clock.fixed(
        Instant.parse("2025-05-01T00:00:00Z"),
        ZoneOffset.UTC
    );
    SubscriptionService service = new SubscriptionService(clock);

    Subscription subscription = subscriptionExpiringAt(
        Instant.parse("2025-05-01T00:00:00Z")
    );

    assertFalse(service.isExpired(subscription));
}
~~~

This example records the current comparison rule: an expiration timestamp equal to the current timestamp is not yet considered expired because the comparison uses `isBefore`. If the business expects different behavior, confirm it before changing the expectation. Seams make tests accurately repeatable without depending on the real clock.

You do not need to create a large abstraction for every static call. Create the smallest seam needed to control one source of instability or observe one important effect.

## 7. Recording side effects, not just return values

A method may return the same response yet produce different side effects. For example, confirming an order might:

- Update the order status.
- Deduct inventory.
- Create a payment record.
- Write an audit log.
- Emit an event or send a message.

Characterization tests must determine which effects are part of the behavior other systems rely on. You can observe them by reading the database after the operation, inspecting fake collaborators, or checking messages written to an outbox.

For example, a service sending notifications through a port:

~~~java
public interface OrderNotifier {
    void orderConfirmed(UUID orderId);
}
~~~

The test uses a fake to record calls:

~~~java
class RecordingOrderNotifier implements OrderNotifier {
    private final List<UUID> confirmedOrders = new ArrayList<>();

    @Override
    public void orderConfirmed(UUID orderId) {
        confirmedOrders.add(orderId);
    }

    List<UUID> confirmedOrders() {
        return List.copyOf(confirmedOrders);
    }
}
~~~

After calling the use case, the test can verify that the notification was emitted once with the exact order ID. If the notification is sent after commit or via an outbox, the test should verify that exact boundary. Do not use mock invocation-count verification to claim an email was actually delivered or a message was acknowledged by the broker.

## 8. Golden master and snapshots: when output is hard to describe

For a system generating reports, export files, or large JSON structures, writing individual assertions can be tedious. A **golden master** (or snapshot test) stores an observed and accepted reference output, then compares subsequent runs against it.

Golden masters are useful when:

- Output has a large structure or many interdependent fields.
- Output generation rules are not yet fully understood, yet unexpected changes must be detected.
- Timestamps, random IDs, or unstable ordering can be normalized without losing meaning.

Do not use snapshots blindly. A snapshot may contain personal data, tokens, timestamps, or environment information; sensitive data must be stripped or replaced. Oversized snapshots are also hard to review, and bulk snapshot updates can hide regressions.

Safe workflow:

1. Run the current system with a fixed fixture.
2. Inspect and understand the actual output.
3. Normalize unstable fields.
4. Save the reviewed output as the golden master.
5. When a test fails, inspect the diff and determine whether the change was intentional or accidental.
6. Update the snapshot only after understanding and accepting the change.

Snapshots should supplement meaningful assertions, not replace them. For prices, statuses, error codes, or totals, write explicit assertions so readers understand what is being protected.

## 9. From characterization tests to safe refactoring

An effective workflow can proceed as follows:

~~~mermaid
flowchart TD
    A["Select high-risk flow"] --> B["Create fixture and control environment"]
    B --> C["Run current version"]
    C --> D["Observe outputs and side effects"]
    D --> E["Write characterization tests"]
    E --> F["Run tests and establish baseline"]
    F --> G["Perform one small refactor"]
    G --> H{"Do tests still pass?"}
    H -->|Yes| I["Review diff and continue"]
    H -->|No| J["Investigate difference"]
    J --> K{"Was change intentional?"}
    K -->|No| L["Fix refactor to preserve behavior"]
    K -->|Yes| M["Confirm decision, update test"]
    L --> G
    M --> I
~~~

Practical sequence:

1. **Choose a small yet important flow.** Avoid starting by snapshotting the entire application.
2. **Establish a baseline.** Prepare repeatable data and configuration; run the legacy version to record behavior.
3. **Write tests at the right boundary.** Prefer API or public service contracts; add deeper tests when a specific rule or side effect needs checking.
4. **Verify tests reflect the current state.** If tests fail on the original version, they cannot yet serve as a refactoring safety net.
5. **Make one small structural change.** For instance, extract a data access class, extract a pure function, or inject a dependency through the constructor.
6. **Re-run tests and read the diff.** When differences appear, determine whether they are a regression, test flakiness, or old behavior that should change.
7. **Repeat.** Expand scope only when the current flow is protected and the new structure remains easy to understand.

If a test uncovers behavior that appears wrong, do not adjust expectations just to make the test pass. First verify requirements, real data, and clients depending on that behavior. When deciding to fix it, create or update specification-based tests for the desired behavior and record the change as a separate behavioral change.

## 10. When the system lacks seams or cannot be tested easily

Some systems depend on environments that are hard to stand up: databases accessible only on internal networks, third-party services, hardware devices, or large production datasets. You can start with small steps:

- Pick a flow that can run in an available test environment.
- Capture sanitized request/response payloads to use as fixtures.
- Use adapters or fakes for external services when the goal is not to test those services themselves.
- Write characterization tests at the public API before splitting internal classes.
- For data queries, use a compatible test database when SQL semantics, transactions, or locking must be verified.
- If execution can only be manual, document input data, environment, execution steps, and observed results; then gradually automate the repeatable parts.

Do not build a test suite that depends on live production data or triggers real side effects on every run. Copy sanitized data and use sandboxes or stubs at external boundaries.

## 11. Avoiding common pitfalls

- **Equating current behavior with correct behavior:** characterization tests may record bugs. Distinguish the baseline from business decisions.
- **Testing too many internal details:** asserting private helper call order or package structure makes renaming break tests. Prioritize contracts and observable effects.
- **Unstable fixtures:** time, IDs, time zones, locales, or shared data cause flaky tests. Control these sources.
- **Checking only return output:** ignoring database writes, messages, audits, or external calls can drop part of the behavior.
- **Overly broad snapshots:** unrelated changes or sensitive data leak into golden masters. Normalize and review snapshots.
- **Mocking too deeply:** mocking every repository and collaborator cannot prove real queries, transactions, or mappings work.
- **Rushing to update expected output:** a failing test after refactoring does not automatically mean the old expectation was wrong. Investigate before updating.
- **Refactoring too much at once:** when tests fail, it is hard to pinpoint which change caused a regression. Take small steps and keep diffs reviewable.
- **Ignoring external system instability:** tests relying on live APIs, real time, or flaky services cannot serve as a reliable baseline.

## 12. Checklist before starting refactoring

For each flow about to change, answer:

1. Which behaviors do users or other systems observe?
2. Which boundary inputs, error branches, and data rules carry high risk?
3. Which records, messages, or side effects must be preserved?
4. Can tests run repeatably with stable fixtures and environment?
5. Can behavior be observed via public APIs, or where is a small seam needed on a dependency?
6. Which outcomes are the current baseline, and which are already confirmed as the desired contract?
7. If a test fails, can the team distinguish a regression from an approved change?
8. Is the next refactoring step small enough to isolate the cause if an error occurs?

Characterization tests do not replace understanding the business domain or writing specifications. They provide evidence of current behavior in areas where documentation is missing, enabling teams to change structure while immediately detecting when an important behavior changes. Combined with specification-based tests, stable fixtures, and small refactoring steps, they make improving existing systems safe and verifiable.
