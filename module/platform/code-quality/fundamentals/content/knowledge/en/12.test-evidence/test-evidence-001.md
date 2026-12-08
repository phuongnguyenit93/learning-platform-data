# Unit, Integration, Contract, and System Testing

A development team can have hundreds of passing unit tests while users still cannot place an order because the application connects to the wrong database, returns JSON that breaks the contract, or fails when multiple components run together. Conversely, a passing UI test scenario still does not prove that every boundary case of the fee calculation algorithm is correct.

In the **Test Evidence** chapter of `CODE_QUALITY_FUNDAMENTALS`, we distinguish **unit testing**, **integration testing**, **contract testing**, and **system/end-to-end testing**. The goal is to understand what evidence each type produces to evaluate whether source code is **reliable, understandable, and easy to change**, rather than merely counting the number of tests.

After this lesson, you will be able to identify the boundary of a test, choose the type suited to the risk, build Java/JUnit 5 examples, and explain why a passing test suite still leaves things unverified.

## 1. What does “test evidence” mean?

**Testing** is the activity of executing or evaluating a system under defined conditions and expectations, then comparing actual results against expected results. A meaningful test case typically must answer:

1. **What target is being checked?** A method, an adapter, an API, or the entire order placement flow?
2. **What are the input conditions and environment?** Sample data, initial state, configuration, dependency versions?
3. **What is the expected behavior?** Return value, error, persisted data, or observable side effects?
4. **How is it observed and verified?** Assertions, state queries, HTTP responses, or event traces?
5. **What remains out of scope?** Components replaced by fakes, network effects, performance under heavy load, distributed failures?

For example, a test confirming `ShippingFeePolicy.calculate(300_000, false)` returns `0` is **evidence for the rule at a specific threshold**. It does not yet tell us whether an HTTP request passes the right subtotal into that method, whether the order data is saved, or whether a confirmation email reaches the customer.

> **A test case only proves what was observed under the established conditions.** Testing helps detect defects and increase confidence, but it does not by itself prove that the entire system is defect-free.

### Four testing scopes

| Type | Boundary typically checked | Real or substituted dependencies? | Primary evidence value |
| --- | --- | --- | --- |
| **Unit** | A small unit of behavior, usually a method/class | Infrastructure is typically isolated; fakes/stubs may be used when needed | Specific logic behaves correctly for chosen inputs |
| **Integration** | The connection between at least two components or with real infrastructure | Runs the components under test together | Communication, data mapping, configuration, and side effects at the boundary are correct |
| **Contract** | Interface and semantics agreed upon by two independent parties | May use a mock server and separate verification on the provider side | Consumer and provider share a consistent understanding of an API/contract |
| **System / E2E** | Business flow from entry point to observable outcome | Many components assembled as in a real environment; sandboxes may be used for external parties | Chain of components collaborates to complete the chosen scenario |

This is a **classification by purpose and boundary**, not an absolute naming rule. A test of one class that connects to a real database may be considered an integration test; a test of multiple pure in-memory classes may still be considered a component/unit test by team convention.

```mermaid
flowchart TD
    U["Unit: fee calculation rules"] --> I["Integration: repository ↔ storage system"]
    I --> C["Contract: Checkout ↔ Order API"]
    C --> E["System/E2E: customer places order successfully"]
```

The diagram represents **complementary questions**, not a requirement that every test run sequentially through four steps. Contract testing can run independently of integration testing and be placed in a separate CI pipeline.

## 2. An illustrative system for comparison

Suppose an ordering application has these requirements:

- VIP customers receive free shipping.
- Regular customers with a merchandise subtotal of **300,000 VND** or more receive free shipping.
- Regular customers with a subtotal below the threshold pay **30,000 VND**.
- Valid orders are persisted and users can view order details later.
- The confirmation service is called after the order result has been recorded according to the designed workflow.

A simplified structure:

```mermaid
flowchart LR
    UI["Order UI"] --> API["Checkout API"]
    API --> POLICY["ShippingFeePolicy"]
    API --> REPO["OrderRepository"]
    REPO --> DB[("Database")]
    API --> NOTIFY["Notification adapter"]
    NOTIFY --> OUT["Notification service"]
```

Different types of tests observe different parts of the diagram:

- **Unit** tests ask: is the fee calculation according to the three rules correct?
- **Integration** tests ask: does `OrderRepository` actually write and read orders correctly in the chosen storage system?
- **Contract** tests ask: does the API return fields and error codes matching what the client expects and the server commits to?
- **System** tests ask: can a user submit an order from the UI and view the result across the entire processing chain?

A “correct” answer to one question cannot be taken as default evidence for the other three questions.

## 3. Unit testing: confirming rules at a small scope

**Unit tests** focus on a single unit of behavior and try to minimize the influence of unrelated components. Because the scope is small, unit tests usually run fast, are repeatable, and help locate defects close to where they originate.

### 3.1. Java 17 example: shipping fee policy

```java
final class ShippingFeePolicy {
    private static final long FREE_THRESHOLD_VND = 300_000L;
    private static final long STANDARD_FEE_VND = 30_000L;

    long calculate(long subtotalVnd, boolean isVip) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException("Subtotal must be nonnegative");
        }

        if (isVip || subtotalVnd >= FREE_THRESHOLD_VND) {
            return 0L;
        }

        return STANDARD_FEE_VND;
    }
}
```

Business-meaningful cases can be checked with JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class ShippingFeePolicyTest {
    private final ShippingFeePolicy policy = new ShippingFeePolicy();

    @Test
    void appliesStandardFeeJustBelowThreshold() {
        assertEquals(30_000L, policy.calculate(299_999L, false));
    }

    @Test
    void givesFreeShippingAtThreshold() {
        assertEquals(0L, policy.calculate(300_000L, false));
    }

    @Test
    void givesVipFreeShippingBelowThreshold() {
        assertEquals(0L, policy.calculate(20_000L, true));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(IllegalArgumentException.class,
                () -> policy.calculate(-1L, false));
    }
}
```

This test suite provides evidence regarding:

- **Boundary values:** distinguishing `299_999` from `300_000`, helping catch mistakes between `>` and `>=`.
- **Business branches:** the VIP condition takes effect even when the order has not reached the threshold.
- **Input preconditions:** negative numbers are explicitly rejected.

The code uses `long` with VND units to keep the example simple; it does not fully solve multi-currency money problems or division with rounding. If the system supports multiple currencies, an appropriate monetary model and rounding rule are needed.

**This test suite does not yet verify** data in HTTP requests, database state, deployment configuration, outbound notifications, multithreaded behavior, or future policy changes.

### 3.2. The role of test doubles

If a class needs to call an external dependency, a unit test can replace the dependency with a **test double**. Common terms:

| Type | Role | Example |
| --- | --- | --- |
| **Stub** | Provides predetermined return values | A fake inventory returning “5 items in stock” |
| **Fake** | Has a simplified working implementation for testing | A repository storing data in a `Map` |
| **Mock** | Allows setting expectations and verifying calls/interactions | Verifying `sendReceipt` was called exactly once |
| **Spy** | Records calls on an object for observation | Recording the call order of `save` and `send` |
| **Dummy** | Only fills parameters and is not used in the test case | A placeholder object in an unrelated branch |

Terminology may vary across libraries and teams. What matters is distinguishing **test-controlled inputs** from the **real behavior the test is verifying**.

For example, a test using an in-memory `FakeOrderRepository` can verify that `CheckoutService` calls `save` with the right data. However, it **does not prove** that the JDBC repository class creates the table, executes SQL, or commits transactions properly in a real database.

### 3.3. Avoid locking tests tightly to implementation details

Suppose code is refactored from two `if` statements into a single logical expression, without changing external behavior. Tests that only check outcomes stay green. Tests asserting exact call counts of private helpers may fail even though users observe no difference.

Prefer checking the **observable contract**: outputs, errors, required side effects, and invariants. Verify internal interactions only when **call count or call ordering is truly part of the contract**, such as avoiding sending a payment twice.

## 4. Integration testing: confirming real parts work together

**Integration tests** check the boundaries between components, such as repository with database, adapter with filesystem, HTTP client with server, or encoder/decoder with real data.

A common mistake is calling a test “integration” while replacing **every** failure-prone component with a mock. In that case, the test may only verify that the mock receives the expected calls, while the real connection remains unverified.

### 4.1. Example: repository working with a real filesystem

To create a self-contained and easily observable example, we use a repository that saves each order into a text file. This is an **example of filesystem integration**, not a production order-storage design: it does not yet support multi-step transactions, atomic writes, or concurrent updates across processes.

Illustrative Java 17 code:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Objects;
import java.util.Optional;

record Order(String id, long totalVnd) {
    Order {
        Objects.requireNonNull(id, "id");
        if (!id.matches("[A-Za-z0-9-]+") || totalVnd < 0) {
            throw new IllegalArgumentException("Invalid order");
        }
    }
}

interface OrderRepository {
    void save(Order order) throws IOException;
    Optional<Order> findById(String id) throws IOException;
}

final class FileOrderRepository implements OrderRepository {
    private final Path directory;

    FileOrderRepository(Path directory) {
        this.directory = Objects.requireNonNull(directory);
    }

    @Override
    public void save(Order order) throws IOException {
        Objects.requireNonNull(order, "order");
        Files.createDirectories(directory);

        Files.writeString(
                fileFor(order.id()),
                Long.toString(order.totalVnd()),
                StandardCharsets.UTF_8,
                StandardOpenOption.CREATE_NEW);
    }

    @Override
    public Optional<Order> findById(String id) throws IOException {
        Path file = fileFor(id);
        if (Files.notExists(file)) {
            return Optional.empty();
        }

        long total = Long.parseLong(
                Files.readString(file, StandardCharsets.UTF_8));
        return Optional.of(new Order(id, total));
    }

    private Path fileFor(String id) {
        Objects.requireNonNull(id, "id");
        if (!id.matches("[A-Za-z0-9-]+")) {
            throw new IllegalArgumentException("Invalid order ID");
        }

        return directory.resolve(id + ".txt");
    }
}
```

`record` requires Java 16 or later. The example restricts the order ID format to avoid accepting arbitrary paths from callers. `CREATE_NEW` throws an error if the file already exists; this is the storage behavior chosen for the lesson, not automatically a rule for every repository.

The integration test uses a real temporary directory managed by JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.nio.file.FileAlreadyExistsException;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class FileOrderRepositoryIntegrationTest {
    @TempDir
    Path tempDirectory;

    @Test
    void savesAndReadsOrderUsingRealFiles() throws Exception {
        FileOrderRepository repository =
                new FileOrderRepository(tempDirectory);
        Order expected = new Order("ORD-101", 330_000L);

        repository.save(expected);

        assertEquals(expected, repository.findById("ORD-101").orElseThrow());
    }

    @Test
    void rejectsDuplicateOrderId() throws Exception {
        FileOrderRepository repository =
                new FileOrderRepository(tempDirectory);
        repository.save(new Order("ORD-101", 330_000L));

        assertThrows(FileAlreadyExistsException.class,
                () -> repository.save(new Order("ORD-101", 500_000L)));

        assertEquals(330_000L,
                repository.findById("ORD-101").orElseThrow().totalVnd());
    }
}
```

In this test, **`FileOrderRepository`, Java NIO, and the real filesystem actually interact**. If a fake repository backed by a `HashMap` were used, defects like missing file write permissions, invalid paths, or data encoding issues would go undetected.

The test still has limits: a temporary directory on the test runner does not necessarily have the same filesystem, permissions, capacity, failure behavior, or load as the production environment. Depending on risk, additional tests for I/O errors, malformed data reads, performance, or recoverability are needed.

### 4.2. If the system uses a database

For applications using PostgreSQL, MySQL, or another database, key integration tests need to run against **a real storage system with matching version/configuration**, not merely replace `OrderRepository` with a fake. Things that should be verified include:

- SQL statements execute properly, including dialect-specific syntax.
- `UNIQUE`, `NOT NULL`, and foreign key constraints are enforced.
- Data type conversions, time zones, monetary precision, and result mapping work properly.
- Transaction boundaries, rollbacks, isolation levels, or contention behave as required.
- Schema migrations work with supported data states.

An embedded database can make tests fast, but it **does not always reproduce production semantics**. For risks that depend on database-specific features, running an instance of the same database type in the test environment usually yields stronger evidence.

### 4.3. Setting up and cleaning up integration tests

Integration tests are easily affected by the environment. Create repeatable input data, isolate data between tests, and clean up resources properly. If test A only passes after test B runs first, the evidence of each test is unreliable.

For the filesystem repository above, `@TempDir` provides a separate directory per test. For databases, transaction rollback, isolated schemas, or explicitly initialized containers can be used. Choose the mechanism based on real application behavior: if a test verifies commits or post-commit triggers, rolling back the whole test by default can mask issues.

## 5. Contract testing: do both sides agree on communication semantics?

**Contract tests** verify what a **provider** commits to and what a **consumer** relies on. This level is especially useful when teams or services develop and deploy independently.

Suppose `Checkout API` exposes an endpoint:

```http
GET /orders/ORD-101
Accept: application/json
```

An illustrative success response in the contract:

```json
{
  "id": "ORD-101",
  "totalVnd": 330000,
  "currency": "VND",
  "status": "CREATED"
}
```

A contract needs to clarify more than whether JSON is parseable:

| Component | Verifiable rule |
| --- | --- |
| **Path/method** | `GET /orders/{id}` retrieves an existing order |
| **HTTP status** | `200` when found, `404` when not found (within allowed access scope) |
| **Field names and types** | `id` is a string, `totalVnd` is a non-negative integer |
| **Data semantics** | What charges are included in `totalVnd`? Is the unit VND, and is there rounding? |
| **Status** | Which values can `status` take and what are the state transition semantics? |
| **Compatibility** | Which fields are required, which are optional; can fields be added without breaking clients? |
| **Errors** | How are public error codes, error JSON formats, and access permissions handled? |

### 5.1. Consumer tests and provider verification

A **consumer-driven contract testing** workflow typically has two sides:

1. **The consumer defines the expectations it actually uses.** For instance, the client needs `id`, `totalVnd`, and `status`, and expects a `200` response with the right data types. The consumer runs tests against a mock server following this contract.
2. **The provider verifies the same contract against the real API implementation.** The provider sets up input data/state, executes the requests, and asserts that responses adhere to expectations. Tools like Pact can help share and verify contracts between both sides.
3. **Version and release management.** Development teams determine whether a provider version is compatible with active consumers before deploying breaking changes.

```mermaid
flowchart LR
    CONS["Consumer test"] --> CONTRACT["Published contract"]
    CONTRACT --> VERIFY["Provider verification"]
    VERIFY --> PROVIDER["Real provider API"]
```

**Running only consumer tests against a mock server does not prove the real provider fulfills the contract.** Conversely, checking only that the provider returns sample JSON does not prove the consumer handles the fields it needs correctly. The value of contract testing is that **both sides verify the same expectation**.

An **API schema** (such as OpenAPI/JSON Schema) helps define formats and data types. However, a valid format does not by itself prove business semantics. An API returning `totalVnd: 330000` can satisfy the schema while still being wrong if the number excludes shipping fees required by the contract.

### 5.2. Is contract testing different from integration testing?

Both can go over HTTP, so the category is not determined solely by the test runner tool.

- A test sending requests from a real client to a real server in an integration environment to verify the entire communication path can be viewed as an **integration test**.
- A test verifying stable expectations that consumer and provider use to coordinate releases is a **contract test**.
- A single test case can provide evidence for **both**, if its scope is designed appropriately.

Contract tests usually **do not verify the full business workflow**, whether data is committed properly in all scenarios, or whether the system handles heavy load. They verify an intentional set of communication conditions.

### 5.3. Compatible changes versus contract-breaking changes

A change that looks minor on the provider side can cause major failures on the consumer side:

- Renaming `totalVnd` to `amount` while clients still expect the old field.
- Changing an integer into a string with a currency symbol.
- Removing a status value that the client currently handles.
- Changing the meaning of `200` from “saved successfully” to “queued”.
- Changing error semantics, such as returning `500` for a business conflict that previously returned `409`.

Adding an optional field is usually easier to keep compatible, but it depends on how consumers parse responses: a client that rejects unknown fields can break. **Compatibility must be verified against actual consumer behavior**, not merely guessed from API versioning.

## 6. System and end-to-end testing: does the flow truly complete?

**System testing** evaluates the assembled system as a whole against stated requirements. **End-to-end (E2E) testing** typically runs from an entry point close to the user or integrating system through to the final outcome across multiple components.

The two terms are often used closely together, though they are not identical. A system test may verify a feature through the API without opening a UI. An E2E test may go from a browser, through the backend and database, to the confirmation display page.

Illustrative business scenario:

```gherkin
Feature: Order placement with shipping fee

  Scenario: Regular customer places an order at the free-shipping threshold
    Given the customer is logged in
    And the cart has a merchandise subtotal of 300000 VND
    When the customer confirms the order
    Then the system displays a shipping fee of 0 VND
    And the order total reflects the published rules
    And the order is recorded and viewable in history
```

This is an **illustrative behavior specification in Gherkin syntax**. To run automatically, the project must implement the step definitions and set up the corresponding environment. A scenario written in Gherkin does not automatically become evidence until it is executed.

If the test environment uses a fake email service or a payment gateway sandbox, this must be stated explicitly. Running the entire application in a test environment with a sandbox can provide good evidence for the **application flow**, but it does not prove that real transactions and production configurations of external providers have been verified.

### 6.1. What does E2E catch that unit tests miss?

Suppose an API change causes the frontend to send `subtotal` instead of `subtotalVnd`. `ShippingFeePolicyTest` stays green because it calls the fee calculation method directly; E2E can catch that data fails to pass from the UI to the backend.

An E2E flow can also uncover:

- Misconfigured service addresses, routing, or access permissions.
- Unapplied data migrations or incompatible schemas.
- UI displaying the wrong currency unit or message.
- Individual components being correct while the workflow wiring them together is wrong.
- Bugs tied to sessions, authentication, environment, or realistic user-journey data.

### 6.2. Why not write every test as E2E?

E2E tests usually take time to set up, depend heavily on the environment, and make root-cause diagnosis harder when they fail. If a scenario fails because the browser could not load the page, we do not immediately know whether the fault lies in the UI, API, database, or network.

An E2E suite covering every combination of fee calculation values would be slow and noisy, whereas many cases can be checked by unit tests in a few milliseconds. E2E should focus on **critical journeys, risky integration paths, and defects that only appear when the system is assembled**.

When verifying an outcome through the UI, write assertions based on user-observable results rather than coupling tests to fragile selectors or timing. Wait for a **specific completion condition** instead of sleeping for a fixed duration.

## 7. Choosing test types based on the defects you want to detect

Ask: **“If this goes wrong, which type of test provides direct evidence at a reasonable cost?”**

| Risk | Primary evidence to have | Supplementary evidence when needed |
| --- | --- | --- |
| Mixing up `>` and `>=` at free-shipping threshold | Unit tests on boundary values | One representative E2E journey |
| SQL saves monetary value in wrong column or precision | Integration test with matching database | System test via API |
| Renaming JSON field breaks mobile app parsing | Contract tests for both consumer and provider | E2E/API integration |
| Checkout flow sends confirmation before persisting | Unit/component test for business-meaningful orchestration order | Integration or E2E with real dependencies |
| User places an order but does not see it in history | System/E2E test | Repository and API integration tests |
| Two concurrent requests both reserve the last item | Concurrency/integration test where inventory is owned | System-level transaction and load testing |
| Client payment retry causes duplicate charge | Contract + integration tests on idempotency and error states | E2E with sandbox or suitable verification environment |
| New version fails to connect to external service | Integration test with representative configuration/dependency | Post-deployment smoke test |

A major risk often requires **multiple levels of evidence**. For instance, getting the payment formula right is not enough; you also need to verify transaction recording, persistence, and external error handling.

### 7.1. The “test pyramid” is a guideline, not a quota

The test pyramid model generally recommends many fast unit tests, fewer integration tests, and a selective set of E2E tests. The idea is to get early feedback, reduce execution cost, and locate defects easily.

However, **no rigid ratio** applies to every project. An algorithmic library may need lots of unit tests and few E2E tests; an application whose main job is wiring multiple services together may need more integration and contract tests. Choose the mix based on risk, architecture, environment controllability, and test maintenance cost.

```mermaid
flowchart TB
    E["Few selective E2E: critical journeys"]
    I["Integration + Contract: boundaries requiring trust"]
    U["Many Unit: rules and boundary cases"]
    E --- I
    I --- U
```

The diagram illustrates a **test economics guideline**, not a mandatory percentage target.

## 8. Strong evidence requires reliable tests

A passing test is only useful if it genuinely observes the behavior of interest and can be run repeatedly under controlled conditions.

### 8.1. Check outcomes instead of just calling “to see it run”

Weak example:

```java
@Test
void checkoutDoesNotThrow() {
    service.checkout(request);
}
```

If the contract requires recording the right total, saving the order, and returning a status, “not throwing an exception” is insufficient. The test must assert the outcome or observable side effects related to the requirement. Of course, an API **designed specifically only not to throw errors** can be tested this way, but that must be intentional.

### 8.2. Avoid non-deterministic (flaky) tests

A test that fails intermittently due to clocks, test ordering, network, or thread scheduling makes it hard for teams to distinguish real product bugs from test environment failures.

Ways to reduce non-determinism include:

- **Control time:** pass a `Clock` into time-dependent logic instead of calling `Instant.now()` in uncontrolled places.
- **Control data:** use explicit fixtures and do not rely on leftover data from previous runs.
- **Wait for real events:** use `CountDownLatch`, futures, or proper wait conditions instead of arbitrary `Thread.sleep` guesses.
- **Isolate resources:** use separate directories, schemas, or datasets for tests running in parallel.
- **Limit network dependencies:** substitute external dependencies in unit tests; keep network-dependent integration tests in controllable environments.

Do not resolve flaky tests merely by retrying them indefinitely. Retrying can help triage transient incidents, but the test must be investigated to understand the root cause.

### 8.3. Coverage does not equal quality

**Code coverage** measures which parts of the code were executed during testing according to criteria like lines or branches. It helps reveal untouched areas, but it does not directly measure assertion quality.

For example:

```java
@Test
void touchesShippingPolicy() {
    policy.calculate(300_000L, false);
}
```

This test can increase coverage without checking the result. Meanwhile, a boundary test with proper assertions usually has much higher value even if it executes few lines.

**Mutation testing** can help evaluate test strength: the tool intentionally introduces small changes in the code, such as changing `>=` to `>`, and checks whether the test suite detects the change. It also has limits: results depend on mutant types, test execution capability, runtime cost, and selected code quality. No single metric should be used as the sole measure of overall reliability.

### 8.4. Test results must be tied to version and execution conditions

A report saying “150 passing tests” lacks information if we do not know which tests ran, on which commit, in which environment, and which components were substituted.

A useful report should show:

| Information | Why it is needed |
| --- | --- |
| Commit/build tested | Ties results to a specific version |
| List of tests/suites and pass/fail/skip counts | Shows which verifications ran and what was skipped |
| Environment and dependency versions | Enables reproduction when bugs appear only under specific configurations |
| Test data and scope | Clarifies how representative the evidence is |
| Flaky warnings or disabled tests | Prevents confusing a green run with complete verification |
| Links to logs/artifacts on failure | Supports diagnosis and remediation |

Not every test requires recording all this manually; CI, test reporting tools, and environment configuration can collect it automatically.

## 9. Workflow for building a test strategy for a change

Suppose the development team changes the rule “orders from 300,000 VND get free shipping” to “orders from 350,000 VND get free shipping”.

A reasonable sequence:

1. **Clarify the business contract.** Does the threshold apply before or after discounts? Do VIPs still get free shipping? When does it take effect?
2. **Write unit tests for the new rule.** Use `349_999`, `350_000`, `350_001`; check VIP and invalid inputs.
3. **Identify affected boundaries.** If the API or database stores fees and totals, select integration tests checking proper mapping and persistence.
4. **Review client/provider contracts.** If field names or response semantics change, update and verify contract tests on both sides. If only the threshold changes while API structure remains intact, format contract tests may not change; the rule still needs verification at an appropriate level.
5. **Run a critical journey.** Place an order at the new threshold and confirm the displayed/saved amount matches. There is no need to multiply the entire boundary table into E2E tests.
6. **Review risks outside the happy path.** Check rounding, concurrency conflicts, in-flight orders, or deployment conditions according to real requirements.
7. **Record execution evidence.** Tie test results to the change version; note which dependencies were mocked and which parts remain unverified.

These steps help the team **select appropriate evidence for the right risk level**, rather than defaulting to “add more tests” as the only answer.

### Signs that your strategy needs review

- Many unit tests exist, yet defects still concentrate in the database or deployment configuration: strengthen integration evidence where failures occur.
- Every API change requires multi-team meetings and bugs are only discovered after release: consider contract testing along with compatibility management processes.
- E2E tests are very slow and hard to diagnose: push rule checks down to unit/component tests and keep high-value system journeys.
- Tests fail frequently due to shared environment data: fix fixture isolation rather than merely increasing timeouts.
- Performance or security risks exist: add dedicated performance/security testing; the four test types above **do not automatically cover** every quality attribute.

## 10. Misconceptions to avoid

| Misconception | Accurate understanding |
| --- | --- |
| “Passing unit tests mean the feature will definitely work in production.” | Unit tests usually isolate infrastructure and only check chosen conditions. |
| “Using a mock database is an integration test.” | If all communication is mocked, the adapter has not been verified against a real database. |
| “Contract testing is testing the whole API flow.” | Contract testing focuses on communication expectations; it does not guarantee business workflows or full deployment environments. |
| “Passing E2E means unit tests are unnecessary.” | E2E can miss many boundary values and makes root-cause diagnosis harder when failing. |
| “100% coverage means zero bugs.” | Coverage only measures executed code; assertions and representativeness determine evidence value. |
| “Every project must have the same unit/integration/E2E ratio.” | Test composition depends on architecture, risk, and execution/maintenance cost. |
| “Integration tests must call every real external service.” | You can choose which boundaries must be real and use sandboxes/stubs elsewhere; document what was verified. |
| “A test passing locally proves CI will pass.” | Environments, dependency versions, and data may differ; results on the target verification system are needed. |

## 11. Self-check exercises

**Question 1.** A test calls `ShippingFeePolicy.calculate` directly with `subtotalVnd = 300_000` and asserts it returns `0`. What type of test is this? What does it not verify?

*Hint:* It is a unit test for the fee rule. It does not check how the API passes data, how the repository saves orders, or the UI flow.

**Question 2.** A test configures a mock `OrderRepository` to return a successful save result, then verifies `CheckoutService` called `save`. Can we conclude the production database writes properly?

*Hint:* No. The test proves interaction between the caller code and the mock. Checking queries, mapping, and transactions requires testing against suitable storage infrastructure.

**Question 3.** Consumer tests expect the `totalVnd` field in JSON, but the provider renames it to `amount`. Which type of testing catches this issue before independent deployment?

*Hint:* Contract testing verified on both provider and consumer sides; it shows that the change breaks communication expectations.

**Question 4.** An E2E test from the checkout screen succeeds with a subtotal of 350,000 VND. Are unit tests for 299,999, 300,000, and VIP still needed?

*Hint:* Depending on requirements, unit tests should be used for important boundary cases because a single E2E journey does not prove the entire rule set. Check against the active policy thresholds.

**Question 5.** Why is a test that saves and reads an order using `@TempDir` considered filesystem integration, while a test using a `HashMap` fake repository does not provide the same evidence?

*Hint:* `@TempDir` causes the save/read code to actually use filesystem paths and APIs. A `HashMap` fake bypasses risks like files, write permissions, encoding, and I/O operations.

**Question 6.** A test suite has 100% line coverage, but tests contain no assertions. What can happen?

*Hint:* Code executes without wrong results being detected. Assertions matching the contract and test data capable of distinguishing right from wrong behavior are required.

**Question 7.** When a multi-user system occasionally oversells inventory, what type of evidence should be added?

*Hint:* Concurrency and integration testing against the real inventory-owning mechanism (e.g., database transactions/locking), potentially supplemented by load and E2E testing. Unit testing fee calculation alone does not touch this risk.

**Question 8.** Can a contract test pass when both consumer and provider agree `totalVnd` is a number, yet the actual total is calculated incorrectly?

*Hint:* Yes. Correct field type and name do not prove the business formula is right. Unit/component tests for the rule and integration/system tests checking amounts across the appropriate flow are needed.

## Key takeaways

**Unit, integration, contract, and system tests answer different questions.** Unit tests clarify small-scope logic; integration tests verify boundaries with real components; contract tests protect agreements between parties; system/E2E tests observe assembled journeys. One type does not automatically replace the others completely.

The value of testing lies in **verified contracts, representative data and environments, meaningful assertions, and reproducible results**. To make source code reliable, understandable, and easy to change, start from the risks you want to detect and choose the appropriate level of evidence; always explicitly state **what has been verified and what remains unverified**.
