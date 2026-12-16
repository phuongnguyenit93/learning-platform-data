# Mapping Given, When, Then to Executable Test Structure

## Learning Objectives

After this lesson, you will be able to turn business rules into executable Given–When–Then scenarios; identify precondition state, actions, and observable outcomes; organize step definitions, fixtures, test context, and assertions; choose mappings for unit, API, UI, and asynchronous testing; use Scenario Outline, Examples, and Data Tables; and trace from requirements to scenarios, test code, and execution results.

## 1. Given–When–Then as a Bridge from Behavior to Test Code

Given–When–Then (GWT) describes a test situation in three parts:

- **Given**: initial state and required preconditions.
- **When**: the event or action under test.
- **Then**: observable and verifiable outcomes.

GWT is commonly written in Gherkin and executed via frameworks such as Cucumber. Its value lies in helping test authors, developers, and domain experts agree on conditions, actions, and outcomes before choosing an implementation approach.

Example: an eligible customer uses a 10% discount coupon when the cart meets the threshold:

~~~gherkin
Scenario: Apply valid coupon to eligible cart
  Given the customer is a first-time buyer
  And coupon "NEW10" is active with a 10% discount
  And the cart has eligible items totaling 600000 VND
  When the customer applies coupon "NEW10"
  Then the discount amount is 60000 VND
  And the total payable is 540000 VND
  And the order has not been submitted
~~~

The scenario specifies the pre-action state, the triggered behavior, the expected outcome, and a negative condition to protect: applying a coupon does not automatically submit the order.

The same rule can be tested in a unit test, API integration test, or UI end-to-end test. What must remain consistent is the meaning of Given, When, and Then.

## 2. Decomposing a Business Rule into Three Parts

Before writing Gherkin or code, identify the conditions, action, and outcomes.

### 2.1. Given: Initial State

Given describes conditions that must hold true before the action occurs:
- User, role, or access permissions.
- Existing data and object state.
- Configuration or feature flags.
- Time, timezone, or deadline.
- Dependent service state.
- Input data boundary conditions.

Given should describe business state rather than turning into a list of UI clicks.

Good example:

~~~gherkin
Given the customer's account is active
And the customer has an available balance of 100000 VND
~~~

Poor example:

~~~gherkin
Given I open the browser
And I click the account menu
And I enter the balance into the text box
~~~

The second example describes UI preparation steps rather than business conditions. UI steps may be needed in UI tests, but they belong in helpers or page objects when they are not the behavior under test.

### 2.2. When: Triggering Action or Event

When describes the action that transitions the system from the initial state to the state under verification:
- Sending a request.
- Clicking confirm.
- Applying a coupon.
- Transitioning order status.
- Receiving a message.
- Reaching a deadline.
- A dependency returning a result.

A scenario should typically have one primary business action. When multiple independent actions exist, split them into separate scenarios so the cause of an outcome is clear. A sequence of steps belongs in When only when it represents a unified business behavior or a workflow the test needs to check as a single unit.

Example:

~~~gherkin
When the customer applies coupon "NEW10"
~~~

This states the action in business language. How the HTTP request is sent or which button is clicked belongs in the step definition implementation layer.

### 2.3. Then: Observable Outcomes

Then describes what a user, API client, or related system can observe:
- Return values.
- Displayed state.
- Created or updated records.
- Emitted events.
- Forbidden side effects.
- Contractual errors or messages.

Then must state specific expectations. "The system works properly" or "processing succeeds" is insufficient for assertions.

~~~gherkin
Then the discount amount is 60000 VND
And the total payable is 540000 VND
And the order has not been submitted
~~~

These assertions check business outcomes without depending on how internal code computes discounts.

## 3. Workflow for Mapping Requirements to Executable Tests

A workflow can be organized as follows:

~~~mermaid
flowchart TD
    A["Requirements and business rules"] --> B["Identify Given conditions"]
    B --> C["Identify When action"]
    C --> D["Identify Then outcomes"]
    D --> E["Write Gherkin scenario"]
    E --> F["Map to step definitions"]
    F --> G["Prepare fixtures and test context"]
    G --> H["Execute via appropriate interface"]
    H --> I["Assertions and reporting"]
    I --> J["Trace to requirements"]
~~~

Steps:

1. **Clarify the rule:** identify conditions, exceptions, boundary values, and relevant states.
2. **Choose scenarios:** write one scenario per meaningful business outcome.
3. **Write GWT:** keep language understandable and free of implementation details.
4. **Create mappings:** each Gherkin phrase links to a step definition with clear responsibility.
5. **Prepare data:** use fixtures or builders to create the Given state.
6. **Execute the action:** invoke the public API, application service, or actual UI appropriate to the test layer.
7. **Verify outcomes:** Then checks outcomes and relevant invariants.
8. **Record traceability:** link scenario, test ID, requirement, and run results.

Do not start by writing many step definitions and then hunting for business rules to fill them in. Define expectations first so tests do not merely check that code was called.

## 4. Mapping GWT to Arrange–Act–Assert

Arrange–Act–Assert (AAA) is a common structure for automated tests:

| GWT | AAA | Responsibility |
|---|---|---|
| Given | Arrange | Prepare state, data, and dependencies |
| When | Act | Execute the behavior under test |
| Then | Assert | Verify outcomes and invariants |

Unit test example for the same coupon rule:

~~~java
@Test
void appliesTenPercentDiscountToEligibleFirstOrder() {
    // Arrange / Given
    Customer customer = Customer.firstTimeCustomer();
    Cart cart = Cart.withEligibleSubtotal(new BigDecimal("600000"));
    Coupon coupon = Coupon.activePercentage("NEW10", 10);

    // Act / When
    CheckoutResult result = checkout.applyCoupon(customer, cart, coupon);

    // Assert / Then
    assertEquals(
        0,
        new BigDecimal("60000").compareTo(result.discountAmount())
    );
    assertEquals(
        0,
        new BigDecimal("540000").compareTo(result.totalPayable())
    );
    assertFalse(result.orderSubmitted());
}
~~~

AAA fits unit tests well because no intermediate Gherkin description layer is needed. GWT is useful when expressing behavior in a shared language or sharing scenarios across stakeholders. The two approaches complement each other: GWT forms the outer specification layer, while step definitions invoke helpers structured with AAA.

### 4.1. One Then May Require Multiple Assertions

One behavior can produce multiple postconditions. For example, on a refund:
- Payment status transitions to `REFUNDED`.
- A refund record is linked to the original payment.
- Refund amount does not exceed captured amount.
- A refund event is written to the outbox.
- No additional capture is created.

Multiple `Then`/`And` steps can express independent postconditions. Assertions should check the same business outcome and avoid unrelated details.

### 4.2. Given May Have Multiple Conditions

A scenario often has multiple Given clauses because initial state consists of several factors. Each condition should have independent meaning and be reusable. Do not cram unrelated conditions into one long sentence; separate steps help pinpoint which fixture failed during setup.

## 5. Organizing Features, Scenarios, and Step Definitions

In Cucumber, `.feature` files contain Feature, Rule, Background, Scenario, Scenario Outline, Examples, and Gherkin steps. Glue code contains step definitions matching step phrases.

Example directory layout:

~~~text
src/test/
  resources/
    features/
      checkout/
        coupon.feature
  java/
    steps/
      checkout/
        CouponSteps.java
    support/
      CheckoutWorld.java
      CheckoutFixtures.java
    clients/
      CheckoutApiClient.java
    assertions/
      CheckoutAssertions.java
~~~

Directory names are just one way to organize. Projects can adopt other structures as long as responsibilities are clear and step definitions are discovered by the framework.

### 5.1. Feature Files

Features should be named after the capability or rule delivered to users:

~~~gherkin
Feature: Apply coupon at checkout

  Rule: Coupon applies only to eligible customers and carts

    Scenario: Apply valid coupon to eligible cart
      Given the customer is a first-time buyer
      And coupon "NEW10" is active with a 10% discount
      And the cart has eligible items totaling 600000 VND
      When the customer applies coupon "NEW10"
      Then the discount amount is 60000 VND
      And the total payable is 540000 VND
      And the order has not been submitted
~~~

Feature describes a capability; Rule describes a rule; Scenario describes a concrete example. Omit `Rule` if the feature only covers a single simple rule.

### 5.2. Step Definitions

Step definitions accept parameters from Gherkin phrases, call fixtures or system actions, and store results needed by subsequent steps.

Java example with Cucumber:

~~~java
public final class CouponSteps {
    private final CheckoutWorld world;

    public CouponSteps(CheckoutWorld world) {
        this.world = world;
    }

    @Given("the customer is a first-time buyer")
    public void firstTimeCustomer() {
        world.customer = world.fixtures.createFirstTimeCustomer();
    }

    @Given("coupon {string} is active with a {int}% discount")
    public void activeCoupon(String code, int percentage) {
        world.fixtures.createActivePercentageCoupon(code, percentage);
    }

    @Given("the cart has eligible items totaling {int} VND")
    public void eligibleCart(int amount) {
        world.cart = world.fixtures.createEligibleCart(
            world.customer,
            BigDecimal.valueOf(amount)
        );
    }

    @When("the customer applies coupon {string}")
    public void applyCoupon(String code) {
        world.result = world.checkout.applyCoupon(
            world.customer.id(),
            world.cart.id(),
            code
        );
    }

    @Then("the discount amount is {int} VND")
    public void discountIs(int expectedAmount) {
        assertEquals(
            0,
            BigDecimal.valueOf(expectedAmount)
                .compareTo(world.result.discountAmount())
        );
    }

    @Then("the total payable is {int} VND")
    public void totalPayableIs(int expectedAmount) {
        assertEquals(
            0,
            BigDecimal.valueOf(expectedAmount)
                .compareTo(world.result.totalPayable())
        );
    }

    @Then("the order has not been submitted")
    public void orderHasNotBeenSubmitted() {
        assertFalse(world.orders.existsForCart(world.cart.id()));
    }
}
~~~

This code assumes fixtures and the application service are configured in the test container. `CheckoutWorld` holds state for one scenario, while `CheckoutFixtures` creates data. Dependencies are constructor-injected.

### 5.3. Scenario-Scoped Context

Steps in the same scenario often need to share data: customer ID, cart ID, response, or event ID. A context object instantiated fresh per scenario can be used.

~~~java
public final class CheckoutWorld {
    Customer customer;
    Cart cart;
    CheckoutResult result;

    final CheckoutFixtures fixtures;
    final CheckoutService checkout;
    final OrderRepository orders;

    public CheckoutWorld(
        CheckoutFixtures fixtures,
        CheckoutService checkout,
        OrderRepository orders
    ) {
        this.fixtures = fixtures;
        this.checkout = checkout;
        this.orders = orders;
    }
}
~~~

With Cucumber PicoContainer, objects are injected per scenario lifecycle. Verify your project's actual DI setup; never use a static mutable context shared across all scenarios.

Benefits of scenario-scoped context:
- No data leakage between scenarios.
- One place to store When outcomes.
- Short, focused step definitions.
- Scenarios can run in parallel when dependencies and fixtures are isolated.

Do not cram every helper and the entire application state into one giant world object. Keep only data that steps genuinely need to share.

## 6. Separating Responsibilities Across Layers

| Component | Responsibility | Should avoid |
|---|---|---|
| Feature/Scenario | Express business behavior | Containing CSS selectors or SQL |
| Step definition | Translate Gherkin phrase to helper calls | Containing full business logic |
| Scenario context | Hold data for the current scenario | Storing shared state across tests |
| Fixture/Builder | Create initial data and state | Performing the behavior under test |
| API client/Page object | Communicate with interface under test | Deciding expected business results |
| Assertion helper | Check results against contracts | Creating hidden data or mutating state |
| Hook | Initialize and clean up lifecycle resources | Replacing visible business steps |

### 6.1. Step Definitions Should Be Thin

A good step definition typically:
1. Accepts parameters.
2. Calls a fixture, client, or application service.
3. Stores the result in context if needed.
4. Leaves assertions in `Then` or assertion helpers.

Avoid writing complex SQL queries, recomputing discount rules, or driving multiple UI pages directly inside a single step method.

### 6.2. Fixtures Must Not Perform the Behavior Under Test

Suppose a test verifies coupon application. A fixture can create the customer, cart, and coupon in their initial state. The fixture must not calculate the discount itself and write the discounted total to the database. Doing so makes the test verify setup data rather than the coupon application behavior.

Fixtures must create **preconditions**, while `When` must invoke the exact behavior under test.

### 6.3. Page Objects and API Clients

If `When` is a UI interaction, the step definition can call a page object:

~~~java
@When("the customer applies coupon {string}")
public void applyCouponOnPage(String code) {
    world.checkoutPage.applyCoupon(code);
}
~~~

The page object manages selectors, interactions, and page state. The step definition keeps business language.

If `When` is an API request:

~~~java
@When("the client applies coupon {string} to the cart")
public void applyCouponThroughApi(String code) {
    world.response = world.checkoutApi.applyCoupon(
        world.cart.id(),
        code
    );
}
~~~

The API client manages HTTP methods, headers, serialization, and responses. `Then` checks status, response body, and appropriate business effects.

The UI and API snippets above are step variants. In implementation, the page object or API client must be injected directly or declared in the corresponding scenario context.

## 7. Mapping GWT Across Test Layers

Not every GWT scenario needs to run through a browser. Choose the lowest interface capable of proving the rule under test, unless higher-layer behavior itself is the goal.

| Test layer | Given | When | Then |
|---|---|---|---|
| Unit | Create objects and fake dependencies | Call method or domain service | Check result and invariants |
| Component | Initialize component with controlled dependencies | Call component interface | Check response, events, or state |
| API integration | Seed data via fixtures/APIs | Send HTTP request | Check status, body, and persistence |
| UI end-to-end | Prepare user, data, and page state | Perform user interaction | Check UI and business outcomes |
| Contract | Set provider state or mock contract | Send request per contract | Check schema and response semantics |
| Async/event | Prepare consumer and message | Publish event or trigger job | Wait for condition and check side effects |

### 7.1. Given in Unit Tests

Create data directly via builders or constructors. Gherkin is unnecessary if a scenario only serves to test a single method.

### 7.2. Given in API Tests

Use fixtures or test-support endpoints to create initial state. Avoid calling multiple public APIs just for setup if doing so makes tests slow and dependent on out-of-scope workflows.

### 7.3. Given in UI Tests

Users and data can be created via APIs or database fixtures before opening the page under test. If registration or order creation itself is the behavior under test, perform it through the UI rather than bypassing it with fixtures.

### 7.4. Then in UI Tests

Verify what users can observe, such as messages, amounts, button states, or order lists. For critical invariants like "only one order was created," you can additionally check via a read-only API or database query after the action.

Do not let UI tests depend on internal class names or DOM structure when stable roles, labels, or accessible names can be used.

## 8. Background, Hooks, and Shared Data

### 8.1. Background

`Background` holds `Given` steps genuinely shared across every scenario in the same `Rule` or `Feature`.

~~~gherkin
Feature: Cart management

  Background:
    Given the customer is logged in
    And the cart is open

  Scenario: Add item to cart
    When the customer adds product "SKU-01"
    Then the cart contains product "SKU-01"

  Scenario: Remove item from cart
    Given the cart contains product "SKU-01"
    When the customer removes product "SKU-01"
    Then the cart no longer contains product "SKU-01"
~~~

Use `Background` when shared conditions help readers understand context. If `Background` grows long or includes conditions unneeded by individual scenarios, move parts into fixtures or split the Feature.

### 8.2. Hooks

Hooks like `Before` and `After` serve technical lifecycles:
- Creating context.
- Initializing browsers or API clients.
- Allocating isolated data namespaces.
- Capturing screenshots on failure.
- Cleaning up temporary resources.
- Closing connections or browsers.

Do not hide critical business conditions inside hooks. If a scenario needs a VIP customer or an expired coupon, express that condition in `Given` so readers understand the test.

### 8.3. Cleanup

Cleanup must remain safe even when a scenario fails midway. Use unique per-scenario IDs so only that test's data is cleaned up. Do not delete data shared by other tests.

With external side effects, cleanup may not be completely reversible. Use provider sandboxes, fake dependencies, or dedicated test accounts; record and handle residual effects per policy.

## 9. Scenario Outline and Examples

When the same behavior needs testing across multiple datasets, use `Scenario Outline` and `Examples`.

~~~gherkin
Scenario Outline: Reject ineligible coupon
  Given the customer is a first-time buyer
  And coupon "<code>" has status "<status>"
  And the cart has eligible items totaling <subtotal> VND
  When the customer applies coupon "<code>"
  Then the coupon is rejected with reason "<reason>"
  And the total payable remains <subtotal> VND

  Examples:
    | code     | status   | subtotal | reason          |
    | EXPIRED  | expired  | 600000   | coupon_expired  |
    | DISABLED | inactive | 600000   | coupon_inactive |
    | MIN500   | active   | 499999   | minimum_not_met |
~~~

The framework executes the scenario once per row in `Examples`. This works well for cases sharing structure while differing in data.

Notes:
- Column names must convey meaning.
- Each row should represent a case with a clear expected result.
- Do not cram unrelated variables into a single Outline.
- If expected results differ significantly or setup flows diverge, split scenarios.
- Choose data representing equivalence classes and boundary values; avoid huge tables merely to inflate row count.

### 9.1. Using Scenario Outline for Boundary Values

If the rule states subtotal must be greater than or equal to 500000 VND, test:
- 499999: below threshold.
- 500000: at threshold.
- 500001: above threshold.

~~~gherkin
Scenario Outline: Verify coupon minimum threshold
  Given coupon "MIN500" is active
  And the cart has subtotal <subtotal> VND
  When the customer applies coupon "MIN500"
  Then the coupon application result is "<result>"

  Examples:
    | subtotal | result   |
    | 499999   | rejected |
    | 500000   | accepted |
    | 500001   | accepted |
~~~

Test results tie directly to the boundary rule, helping catch mistakes like using greater-than instead of greater-than-or-equal.

## 10. Data Tables and Doc Strings

Use a Data Table when a `Given` needs a structured list of data, such as cart line items:

~~~gherkin
Given the cart contains items:
  | sku    | quantity | unitPrice |
  | SKU-01 | 2        | 100000    |
  | SKU-02 | 1        | 300000    |
~~~

The step definition receives the data table and converts it into fixture input:

~~~java
@Given("the cart contains items:")
public void cartContainsItems(DataTable table) {
    List<CartLineInput> lines = table.asMaps(String.class, String.class)
        .stream()
        .map(row -> new CartLineInput(
            row.get("sku"),
            Integer.parseInt(row.get("quantity")),
            new BigDecimal(row.get("unitPrice"))
        ))
        .collect(Collectors.toList());
    world.cart = world.fixtures.createCart(world.customer, lines);
}
~~~

How `DataTable` is mapped depends on the library and Cucumber version in use. For multi-column tables, converting maps explicitly into typed objects gives control over numeric types and column names; import `BigDecimal`, `Collectors`, and corresponding types.

Doc Strings suit payloads or long text:

~~~gherkin
Given the API receives payload:
  """
  {
    "couponCode": "NEW10",
    "cartId": "CART-100"
  }
  """
~~~

Do not use Data Tables or Doc Strings to hide a complex business rule. Name the step so readers understand what that data represents.

## 11. Writing Stable and Reusable Step Definitions

A step should describe a meaningful action or condition. These phrases depend too heavily on implementation:

~~~gherkin
When I click the button with id "apply-coupon"
Then element ".discount-value" displays "60000"
~~~

They break easily when the UI changes and cannot be reused for API or unit tests.

Instead, write:

~~~gherkin
When the customer applies coupon "NEW10"
Then the discount amount is 60000 VND
~~~

In a page object, selector details stay in one place. In an API client, the action executes through an endpoint. The scenario still describes the same business behavior.

### 11.1. Avoid Overly Generic Steps

~~~gherkin
When the user performs the action
Then the result succeeds
~~~

Overly generic steps prevent readers from knowing what the test is checking. Step names should specify the concrete subject and action.

### 11.2. Avoid Overly Specific Steps

There is no need to create a separate step for every ID or number when cases share semantics. Parameterize:

~~~gherkin
Given the account has a balance of <balance> VND
~~~

instead of creating separate phrases per balance. However, do not parameterize to the point that step phrases become unreadable or permit meaningless data combinations.

### 11.3. Avoid Ambiguous Step Definitions

If multiple step definitions match the same Gherkin phrase, the framework may report an ambiguous step error. Use consistent vocabulary, clear expressions, and search existing steps before adding new ones.

A shared step library needs naming conventions and ownership to prevent different teams from creating near-duplicate variants.

## 12. Assertions in Then: Checking Business Outcomes

`Then` should verify expected values and important invariants.

In the coupon example:
- Discount amount is accurate.
- Total payable is accurate.
- Coupon is recorded as applied.
- Order is not submitted if the action is preview-only.
- No out-of-scope side effects occurred.

Do not merely assert that HTTP status is 200 or that a button changed color. Status 200 can accompany wrong business outcomes; a UI update might not be persisted.

### 12.1. Checking Both Positive and Negative Outcomes

Positive outcome: valid coupon is applied.

Negative outcome: invalid coupon is rejected without changing payable amounts.

~~~gherkin
Then the coupon is rejected with reason "coupon_expired"
And the total payable remains 600000 VND
And no coupon is recorded on the order
~~~

The "no effect" condition is often just as important as the success outcome.

### 12.2. Avoid Duplicate Assertions

There is no need to check the exact same value at every layer within one scenario if that assertion adds no new evidence. Split responsibilities:
- Unit tests verify calculation rules.
- API tests verify request/response contracts and persistence.
- UI tests verify user flows and displayed state.

### 12.3. Do Not Assert Unstable Internal Details

Avoid checking:
- Private method names.
- Call order of internal helpers outside the contract.
- Call count of a pure function if not a performance or synchronization requirement.
- Internal object structures that can change without affecting behavior.

Assert via public contracts or observable behavior.

## 13. Asynchronous Testing in GWT

With queues, events, callbacks, or background jobs, `When` may only emit a signal while the result arrives later. `Then` needs to wait on a condition with a finite timeout.

~~~gherkin
When the system receives event "OrderPaid"
Then the order transitions to status "READY_TO_SHIP"
And one shipment request is created
~~~

In implementation, use condition-based polling:

~~~java
await()
    .atMost(Duration.ofSeconds(5))
    .untilAsserted(() -> {
        assertEquals(
            OrderStatus.READY_TO_SHIP,
            orderRepository.findById(orderId).status()
        );
    });
~~~

This example uses the Awaitility library. Equivalent waiting mechanisms can be used in other frameworks.

Do not use fixed `Thread.sleep` and assume the work is done. Condition-based polling finishes tests as soon as the outcome is reached and fails clearly when the timeout expires.

For test stability:
- Use unique correlation IDs or message IDs.
- Wait on the exact object belonging to the scenario.
- Provide timeouts and helpful error messages.
- Clean up queues or namespaces after the test.
- Never use a broad condition that could be satisfied by another scenario's data.

## 14. Data, Time, and Isolation

### 14.1. Scenario-Independent Data

Each scenario should have its own data:
- Separate customer ID.
- Separate cart ID.
- Separate coupon code or namespace.
- Separate correlation ID.
- Separate external reference.

Do not rely on test execution order. Scenario B must not require Scenario A to run first to create data.

### 14.2. Clocks and Time

For expired coupons, subscriptions, or deadlines, do not depend on the test runner's real wall clock. Inject a clock or fix the timestamp in fixtures.

Example:
- Given the current time is `2026-12-10T10:00:00Z`.
- Given the coupon expired at `09:59:59Z`.
- When applying the coupon.
- Then the coupon is rejected as expired.

Standardize timezones and time formats. Test exact boundary instants if the rule uses `expiresAt >= now` versus `expiresAt > now`.

### 14.3. Data Cleanup and Transaction Rollback

Transaction rollback can help for tests running inside a single database transaction. However, it does not automatically clean up:
- Published messages.
- Sent emails.
- Requests sent to external providers.
- Jobs running in another process.
- Data in another database.

Use sandboxes, fake servers, test namespaces, or tagged cleanup. Do not assume local rollback undoes every side effect.

## 15. Tracing from Requirements to Scenarios and Test Code

A scenario delivers value when reviewers can tell which rule it verifies and where the evidence lives.

You can track:
- Requirement ID or rule ID.
- Feature file and scenario name.
- Test ID in the reporting system.
- Step definitions or test methods.
- Test layer and environment.
- Fixture data or datasets.
- Execution results and corresponding build/commit.
- Related defects if the test fails.

Example traceability table:

| Requirement | Scenario/Test ID | Layer | Result to prove |
|---|---|---|---|
| REQ-COUPON-01: valid coupon gives 10% off | CP-01 | API integration | Accurate discount and total |
| REQ-COUPON-02: expired coupon is rejected | CP-02 | API integration | Coupon is not applied |
| REQ-COUPON-03: minimum subtotal 500000 | CP-03 to CP-05 | Unit/API | Correct below, at, and above boundary |
| REQ-COUPON-04: preview does not submit order | CP-06 | UI/API | No order is created |

If the system supports tags, tag by requirement, layer, or run group:

~~~gherkin
@REQ-COUPON-01 @api @smoke
Scenario: Apply valid coupon to eligible cart
  ...
~~~

Tags should follow clear conventions and be used in pipelines or reports. Do not invent ad-hoc tags without an owner.

## 16. Classifying Tests and Organizing Scenario Suites

Not every scenario should run on every build.

Suites can be divided into:
- **Smoke:** core behaviors, short runtime.
- **Regression:** stable business rules and previously encountered bugs.
- **Boundary:** boundary values and equivalence classes.
- **Integration:** verifying database, queue, or provider sandbox interactions.
- **End-to-end:** a small number of critical user flows from start to finish.
- **Negative/security:** access permissions, malformed data, and forbidden behaviors.

Use tags or test suites to select run groups. Do not put hundreds of slow UI scenarios into a huge Feature if many rules can be verified at the unit or API layer.

## 17. Extended Example: Valid and Invalid Coupons

Assume the rules:
- Coupon must be active and not expired.
- Customer must be a first-time buyer.
- Cart must contain eligible items.
- Subtotal must be at least 500000 VND.
- Coupon discounts 10%, not exceeding any maximum cap if applicable.
- Applying a coupon only updates the preview; the order is not yet submitted.

A scenario suite can look like:

~~~gherkin
Feature: Apply coupon at checkout

  Rule: Coupon applies only when customer and cart are eligible

    Scenario: Apply valid coupon
      Given the customer is a first-time buyer
      And coupon "NEW10" is active with a 10% discount
      And the cart has eligible items totaling 600000 VND
      When the customer applies coupon "NEW10"
      Then the discount amount is 60000 VND
      And the total payable is 540000 VND
      And the order has not been submitted

    Scenario: Reject coupon when customer has purchased before
      Given the customer already has a completed order
      And coupon "NEW10" is active
      And the cart has eligible items totaling 600000 VND
      When the customer applies coupon "NEW10"
      Then the coupon is rejected with reason "first_order_only"
      And the total payable remains 600000 VND

    Scenario Outline: Verify minimum threshold
      Given the customer is a first-time buyer
      And coupon "MIN500" is active
      And the cart has subtotal <subtotal> VND
      When the customer applies coupon "MIN500"
      Then the coupon application result is "<result>"

      Examples:
        | subtotal | result   |
        | 499999   | rejected |
        | 500000   | accepted |
        | 500001   | accepted |
~~~

The first scenario tests the happy path. The second tests the customer condition. The Outline tests boundary values. Each scenario has a clear reason to exist and can be linked to its corresponding requirement.

## 18. Common Design Mistakes

- **Given contains the action under test:** the fixture performs the business operation itself. When `When` runs, the test no longer checks the behavior. Keep `Given` as precondition state.
- **When contains multiple independent actions:** impossible to tell which action caused a failure. Split into separate scenarios or model an intentional workflow.
- **Then is too vague:** "succeeds" does not state expectations. Assert concrete values, states, or side effects.
- **Step definitions contain all logic:** hard to reuse and hard to locate failure causes. Split into fixtures, clients, page objects, and assertion helpers.
- **Steps depend on UI selectors:** DOM changes break scenarios even when business rules have not changed. Keep selectors in page objects.
- **Shared static context:** scenarios running in parallel can overwrite each other's data. Use scenario-scoped context.
- **Overly long Background:** readers struggle to see per-scenario conditions. Keep only genuinely necessary shared setup.
- **Hooks hide business conditions:** readers cannot tell where initial state came from. Express key conditions in `Given`.
- **Overly broad Scenario Outline:** invalid data combinations make tests hard to understand. Split by rule groups sharing expected behavior.
- **Using sleep for async:** tests become flaky and slow. Wait on conditions with timeouts.
- **Assertions check only HTTP 200:** success status does not prove business correctness. Check body, persistence, and invariants.
- **Testing only the happy path:** errors and invalid conditions get missed. Add negative and boundary scenarios.
- **Data depends on execution order:** tests are not isolated. Create dedicated fixtures and unique IDs.
- **Incomplete cleanup:** queues or providers still hold side effects from previous runs. Use sandboxes and namespace-scoped cleanup.
- **Missing traceability:** impossible to tell which requirement a scenario protects. Link requirement IDs to test IDs and reports.

## 19. Checklist for Mapping GWT to Executable Tests

### Before Writing Scenarios
- Business rules and sources of expected results are clear.
- Given describes initial state.
- When identifies a single primary action or event.
- Then describes observable outcomes.
- Negative cases and boundary values are included where appropriate.
- Scenarios can be linked to requirement IDs.

### When Writing Gherkin
- Features and Scenarios are named after behavior.
- Steps use clear business language.
- Free of selectors, SQL, or code details.
- Background holds only shared conditions.
- Scenario Outlines group only structurally identical cases.
- Data Tables/Doc Strings use proper data types.

### During Implementation
- Step definitions are thin and unambiguous.
- Context is scoped to the scenario lifecycle.
- Fixtures prepare preconditions only.
- When invokes the interface matching the test layer.
- Then checks outcomes and invariants.
- Async waits have timeouts.
- Clocks, randoms, and external dependencies are controlled when needed.
- Cleanup is safe and does not affect other tests.

### During Execution and Handover
- Scenarios run independently and in parallel if designed to.
- Reports pinpoint failed scenarios and steps.
- Test IDs link to requirements.
- Build/commit and environment needed for reproduction are recorded.
- No data or side effects leak between runs.

## 20. Practical Principles

Start from business rules and identify initial state, triggering action, and outcomes to observe. Write GWT so readers understand the situation before looking at code. Then map each step to fixtures, application services, API clients, or page objects appropriate for the test layer.

Keep step definitions thin, context independent per scenario, and assertions focused on observable contracts. Use Scenario Outlines for datasets sharing structure, Data Tables for tabular data, and condition-based waits for asynchronous work. Finally, link scenarios to requirements and test reports so the team knows which rules are protected and where execution evidence resides.

GWT only delivers value when its three parts accurately reflect the same rule: Given creates the right preconditions, When triggers the right behavior, and Then proves the outcome along with critical invariants.
