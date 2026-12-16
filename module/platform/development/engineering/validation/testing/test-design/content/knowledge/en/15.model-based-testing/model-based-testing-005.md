# Mapping Abstract Actions to Executable Operations

In **VALIDATION_TESTING_TEST_DESIGN**, model-based testing describes system behavior using states, conditions, and actions at a conceptual level. A model may say "add item to cart," "place order," "confirm payment," or "cancel order." However, the test suite must interact with the real product via UI, API, integration protocols, or a supported control channel. Therefore, a step is needed to map abstract actions to concrete operations that the test environment can execute.

Good mapping preserves the model's meaning while handling execution details such as endpoints, UI locators, identifying data, authentication, asynchronous waits, and ways to observe outcomes. If mapping is wrong, the model may generate an action sequence that executes cleanly yet no longer verifies the right business rules. If mapping is overly tied to a single UI or environment, tests become hard to maintain and hard to reuse.

## 1. Abstract Actions and Concrete Operations

An **abstract action** describes a meaningful action in the model, independent of how the product is implemented. It typically includes:

- An action name expressing business meaning.
- Parameters at the data-domain level.
- Guards or preconditions allowing the action.
- Expected effect on model state.
- Observable outcome or event.

A **concrete operation** is an actual interaction step with the system to perform or trigger the abstract action. It can be:

- Calling an API with method, path, headers, and payload.
- Entering data, clicking a button, or selecting an item in the UI.
- Sending a message or event via a broker or test harness.
- Running a command or calling a protocol on the component under test.
- Creating data or state via an allowed setup mechanism.

Example:

| Abstraction Level | Example |
|---|---|
| Abstract action | Place an order with the current cart |
| Concrete operation via API | Send an order creation request with cart ID and idempotency info |
| Concrete operation via UI | Open cart, confirm address, select payment, and click Place Order |
| Observation | Query the order and verify state and line items |

The model should describe "place order" rather than button details, CSS selectors, or URLs of a particular UI version. Those details belong to the execution layer.

## 2. Why Is a Mapping Layer Needed?

The mapping layer connects the model to the product. It keeps the same business meaning while letting interaction mechanisms vary by test level or environment.

One abstract action can be executed in multiple ways:

- Unit/integration tests call internal functions or APIs appropriate for the scope.
- API tests send requests through the public contract.
- UI tests operate like a user.
- Integration tests emit an event via a test gateway or provider simulator.

Conversely, one abstract action may require multiple concrete operations. For example, "place order" via UI may include opening the cart, selecting an address, accepting terms, and clicking submit. These steps are execution details of the same business action if the model does not need to observe each sub-step.

Do not merge distinct business actions into one vague concrete operation if doing so loses the ability to test ordering, intermediate states, or action-specific failures.

## 3. Overall Architecture: Model, Mapping, and Observation

A design typically has three parts:

1. **Model:** defines states, parameters, guards, abstract actions, and expected effects.
2. **Adapter or mapping layer:** translates abstract actions into commands interacting with the system; translates actual outcomes into information the test can observe.
3. **System under test (SUT):** the product being tested.

Diagram:

~~~mermaid
flowchart TD
    A[Test generator / model runner] --> B[Abstract model]
    B --> C[Abstract action + parameters]
    C --> D[Mapping / adapter]
    D --> E[Concrete operation]
    E --> F[System under test]
    F --> G[Actual response / events / state]
    G --> H[Observation adapter]
    H --> I[Compare actual with model oracle]
    I --> J[Pass, fail or mapping error]
~~~

An adapter can contain these parts:

- **Action adapter:** executes actions.
- **Data adapter:** converts model data into actual IDs, payloads, or fixtures.
- **Authentication adapter:** supplies test sessions, tokens, or credentials.
- **Observation adapter:** reads state, events, and side effects via supported channels.
- **Clock/wait adapter:** controls time or waits on asynchronous conditions when the environment supports it.

Creating multiple separate layers or software modules is not mandatory. For small suites, these functions can live in a single adapter. What matters is keeping clear boundaries of responsibility and preventing UI details from leaking into the model's business rules.

## 4. Designing Mappable Abstract Actions

An abstract action should specify enough information to know when it is called, which parameters it takes, and how model state changes.

Conceptual definition example:

~~~text
Action: AddItem
Parameters:
  product: Product
  quantity: PositiveInteger
Guard:
  cart.status == OPEN
  product.isSellable == true
  quantity <= product.maxOrderQuantity
Model effect:
  cart.items[product] += quantity
Observable result:
  cart contains the product with the expected quantity
~~~

This definition contains no endpoints, selectors, or database table names. It describes the conditions and effects the model cares about.

A good abstract action should:

- Have an unambiguous name and meaning.
- Have parameters with clear types and value domains.
- Have guards reflecting specified conditions.
- Have deterministic model effects.
- Link to one or more requirements.
- Have an observation mechanism to compare actual state against model state.

If an action has no guard, determine whether it is always allowed or its guard is checked elsewhere. Do not drop guards merely to let the generator create more sequences.

## 5. Writing a Mapping Contract for Each Action

A mapping contract describes how to execute an abstract action and verify it. You can use this structure:

| Component | Question to Answer |
|---|---|
| Abstract action | Which business action is the model requesting? |
| Guard | Does current state allow the action? |
| Input binding | How are model parameters converted into concrete data? |
| Concrete operation | Which API call, UI action, or event emission runs? |
| Execution precondition | Which session, data, environment, and services must be ready? |
| Expected effect | How is model state expected to change? |
| Observation | Where are actual results read from? |
| Error mapping | How are execution errors classified? |
| Cleanup | Which data or resources must be cleaned up after the test? |

Example mapping contract for `AddItem`:

~~~text
Abstract action: AddItem(product, quantity)

Input binding:
  product.modelKey -> fixture SKU / product ID
  quantity -> request quantity

Concrete operation:
  POST /carts/{cartId}/items
  Body: { productId, quantity }

Execution precondition:
  - Test user access token is available.
  - Cart belongs to user and is OPEN.
  - Product is sellable in the test environment.

Observation:
  - Read cart via a supported read API.
  - Verify matching productId and quantity.

Model effect:
  cart.items[product] += quantity
~~~

Endpoint names and payload structures in this example are illustrative. Real projects must use the actual API contract.

## 6. Mapping Model Parameters to Concrete Data

Models often use abstract values so generators can produce many cases. The adapter must translate those values into data the SUT understands.

Example:

| Model Value | Execution Data | Notes |
|---|---|---|
| Product A | SKU, product ID, or fixture ID | Must map to the right product and state |
| Customer | Account ID, session, or token | Permissions and ownership must match |
| Money(100000, VND) | Amount and currency code in payload | Do not lose units or precision |
| Quantity(2) | API quantity field or count of UI interactions | Check limits and units |
| CurrentTime | Controlled clock or contract-compliant timestamp | Do not use arbitrary machine time |
| NewOrder | ID returned in response or correlation ID | Store for tracing subsequent actions |

### Static Binding and Dynamic Binding

**Static binding** uses fixed fixtures or identifiers in an isolated environment. This is readable and reproducible, though it requires resets or namespaces to prevent conflicts.

**Dynamic binding** creates new data at runtime, such as creating a dedicated user or cart. The adapter must store actual IDs in context so later abstract actions act on the right object.

Example:

~~~text
CreateCart(user)
  -> call create-cart API
  -> store actual cartId in model context

AddItem(cart, product, quantity)
  -> look up cartId from context
  -> look up productId from fixture mapping
  -> send add-item operation
~~~

Do not let tests depend on a randomly generated ID that is never logged. Record bound data in safe logs or artifacts so failures can be reproduced.

### Model Data and Test Data

The model can use a small domain such as Product A, Product B, or Customer Active. The adapter is responsible for mapping them to concrete fixtures. Do not embed database seed details inside the model, as that couples the model to data-preparation mechanics.

Conversely, do not let the adapter silently alter data semantics. If the model requires a sellable product yet the fixture mapping points to a discontinued product, raise a setup/mapping error instead of silently picking a different product.

## 7. Mapping the Same Action via API and UI

One model can serve multiple adapters if each adapter fulfills the same business contract.

### Via API

The abstract action `PlaceOrder` can be mapped to:

1. Retrieve cart ID and token from context.
2. Send the create-order request per contract.
3. Save order ID and correlation ID from the response.
4. Query the order via the read API.
5. Verify state and line items.

API adapters are usually fast and allow detailed data checks. However, they do not prove that the UI displays or navigates properly.

### Via UI

The same abstract action `PlaceOrder` can be mapped to:

1. Open the test user's cart page.
2. Verify the cart shows the right products and quantities.
3. Select shipping address and payment method per scenario.
4. Click the confirm-order button.
5. Wait for the confirmation page or message per condition.
6. Capture order code and verify state via UI or a permitted observation channel.

UI adapters reflect the user journey but are more sensitive to UI changes, loading times, locators, and browser state.

### Keeping the Right Test Scope

If the goal is verifying business logic, an API adapter reduces UI noise. If the goal is verifying the user journey, in-scope UI steps must be executed. Do not use APIs to bypass UI steps that the test is meant to verify.

A shared model does not mean every adapter achieves identical coverage. Document which part of the requirements each adapter verifies.

## 8. Mapping Multi-Step Actions and Atomic Actions

An abstract action can correspond to:

- **One concrete operation:** one API request or one protocol call.
- **Multiple concrete operations:** a sequence of UI steps or an integration workflow.
- **One concrete operation with multiple effects:** an order-creation command that simultaneously creates a record, reserves stock, and emits an event per contract.

When mapping an action into multiple steps, decide which steps belong to the action itself versus setup or observation.

Example:

| Step | Role |
|---|---|
| Log in with test account | Setup if test does not verify login |
| Open cart | UI navigation |
| Select address | Concrete step in order flow if required |
| Click Place Order | Trigger point of the abstract action |
| Query order status | Observation |

Do not merge distinct abstract actions like `ReserveStock` and `ChargePayment` into one `PlaceOrder` if the model needs to check ordering, failures, or intermediate states of each action. Higher-level abstract actions that invoke sub-actions can be defined while keeping key transitions observable.

## 9. Model Guards and Execution Preconditions

These two conditions must be distinguished:

- **Model guard:** a business condition deciding whether an abstract action is valid in the current model state.
- **Execution precondition:** a technical condition enabling the adapter to execute the operation in the test environment.

Example for `PayOrder`:

| Type | Condition |
|---|---|
| Model guard | Order is in `PENDING_PAYMENT` and not expired |
| Execution precondition | Valid token available, sandbox payment gateway ready, test card data provisioned |

If the model guard fails, the generator should not select that action as a valid transition. If the model guard passes yet the execution precondition fails, that is likely a setup or environment error, not a business defect in the SUT.

If tests must verify invalid actions, model negative actions explicitly or issue forbidden operations to verify the SUT rejects properly. Do not ignore guards in the generator and treat them as valid transitions.

## 10. Observation and Oracles After Execution

Sending a command successfully does not prove the business action completed. The adapter must observe actual state and compare it with model effects.

Observation channels can include:

- Synchronous API responses.
- State-reading APIs or resource queries.
- User interface.
- Events emitted or received in the test environment.
- Results from sandbox external services.
- Audit logs or balances/resources via supported channels.

Do not use the same non-independent source to both compute the expected result and verify the actual result. For example, do not take a price calculation from the SUT's own function as an oracle and compare it to that same function's output.

### Comparing Model State with Actual State

After each abstract action:

1. The model applies the expected effect.
2. The adapter executes the concrete operation.
3. The observation adapter reads actual results.
4. The comparator verifies in-scope properties.
5. On discrepancy, save action, parameters, before/after states, responses, and evidence.

You can observe after every action or after a group of actions. Frequent observation pinpoints the exact failing step; batched observation reduces cost but makes bug localization harder. For high-risk financial actions, states, or side effects, observe at key boundaries.

## 11. Synchronization and Asynchronous Handling

An abstract action may trigger background processing. The adapter must distinguish:

- The system has accepted the request.
- The action has completed.
- Final state has been updated.
- Side effects have been emitted or confirmed.

For example, `PlaceOrder` may return an order code immediately while stock reservation or event emission runs asynchronously. The mapping contract must specify wait conditions and time limits per requirements.

Wait on conditions rather than fixed delays:

~~~text
result = execute(PlaceOrder)
orderId = result.orderId

waitUntil(
  condition = orderStatus(orderId) == PENDING_PAYMENT,
  timeout = requirementDefinedTimeout
)

assert orderLines(orderId) == modelExpectedLines
~~~

This is illustrative pseudocode. In real tests, use waiting mechanisms suited to the framework and environment. When a timeout occurs, record it clearly as an observation timeout; do not conclude the business transaction failed if external state remains undetermined.

## 12. Classifying Mapping Errors and Product Defects

Not every failed run is a product defect. Classify at least:

| Outcome Type | Example | Handling |
|---|---|---|
| Invalid model action | Guard unmet | Do not generate as valid action; for negative tests, verify rejection response |
| Mapping error | Fixture not found for Product A | Fix mapping config or report setup failure |
| Execution error | Missing token, missing locator, environment unreachable | Investigate setup, adapter, or environment |
| Product failure | Valid concrete operation sent, yet SUT violates contract | Log product defect with evidence |
| Observation failure | Unable to read state or event to verify | Separate observation-channel error from business outcome |
| Model / oracle defect | Expected effect disagrees with requirements | Verify model and fix per authoritative source |

Do not automatically turn all exceptions into PASS, SKIP, or product failures. The runner must preserve failure-category metadata for meaningful reporting.

### Mapping Failures Must Not Be Masked

If an abstract action requires a sellable product yet the adapter finds no matching fixture, the test has not actually tested ordering behavior. Record `SETUP_FAILED` or an equivalent status, along with binding name and cause. Do not substitute an arbitrary product to keep the test running.

## 13. Managing State and Data Across Multiple Actions

In a model-based test sequence, later actions often depend on IDs and results from earlier actions. The adapter needs structured context:

~~~text
Execution context:
  userId
  accessToken
  cartId
  orderId
  paymentReference
  correlationId
  fixtureBindings
~~~

The context should:

- Be created fresh or reset for each test sequence.
- Store IDs returned by the SUT rather than guessing them upfront.
- Avoid sharing mutable state across parallel tests without isolation.
- Log data needed to reproduce failures.
- Avoid storing real secrets or writing sensitive tokens into logs.

If an action creates a new object, the model effect and execution context must reference that same object. If the API returns one order ID yet the model updates a different order, subsequent steps may proceed against the wrong object without immediate detection.

## 14. Example Mapping of an Ordering Action Sequence

Suppose the order model has these abstract actions:

- `CreateCart(user)`
- `AddItem(cart, product, quantity)`
- `PlaceOrder(cart)`
- `ConfirmPayment(order, payment)`
- `CancelOrder(order)`

Illustrative mapping table:

| Abstract Action | Concrete Operation via API | Observation |
|---|---|---|
| `CreateCart` | Call create-cart API | Save cart ID; read cart and verify owner |
| `AddItem` | Call add-line-item API | Read cart and check product/quantity |
| `PlaceOrder` | Call create-order API | Save order ID; check state and line items |
| `ConfirmPayment` | Send confirmation via sandbox or supported test gateway | Read payment and order states |
| `CancelOrder` | Call cancel-request API | Read cancelled state and verify side effects |

### Sample Execution Sequence

~~~text
1. Model selects CreateCart(userA).
2. Adapter creates cart via API and saves cartId.
3. Observation verifies cart belongs to userA.
4. Model selects AddItem(cart, productA, 2).
5. Adapter maps productA to fixture SKU-A and adds 2 units.
6. Observation verifies quantity in cart.
7. Model selects PlaceOrder(cart).
8. Adapter sends create-order request, saves orderId.
9. Observation verifies order is PENDING_PAYMENT.
10. Model selects ConfirmPayment(order, validPayment).
11. Adapter submits transaction via supported sandbox.
12. Observation waits for PAID state and verifies only one transaction exists.
~~~

If the test objective is verifying UI, actions can map to browser operations. If the objective is verifying payment integration, payment confirmation must pass through an integration mechanism aligned with scope. Do not mock a webhook directly if doing so bypasses the component under test.

## 15. Pseudocode Example for an Adapter

An adapter can expose a method to execute abstract actions:

~~~js
class OrderAdapter {
  constructor(apiClient, fixtures, observer) {
    this.api = apiClient;
    this.fixtures = fixtures;
    this.observer = observer;
  }

  async execute(action, context) {
    switch (action.type) {
      case "AddItem": {
        const productId = this.fixtures.productId(action.product);
        if (!productId) {
          throw new MappingError("Missing product binding");
        }

        await this.api.addCartItem(context.cartId, {
          productId,
          quantity: action.quantity
        });

        const cart = await this.observer.getCart(context.cartId);
        return this.assertCartEffect(cart, action);
      }

      case "PlaceOrder": {
        const response = await this.api.createOrder(context.cartId);
        context.orderId = response.orderId;

        const order = await this.observer.waitForOrder(
          context.orderId,
          "PENDING_PAYMENT"
        );
        return order;
      }

      default:
        throw new MappingError("Unsupported abstract action");
    }
  }
}
~~~

This is an illustrative structure, not an API for a specific framework. In real implementations, define timeouts, error-response handling, data types, cleanup, and evidence logging. The adapter should not make business-rule decisions in place of the model.

## 16. Verifying Mapping Quality

Mappings must be verified independently before relying on them to evaluate the SUT. A faulty adapter can cause tests to report false failures or miss real bugs.

Checks should include:

- Every in-scope abstract action has a mapping or is explicitly marked unsupported.
- Model parameters bind with correct types, units, and identifiers.
- Guards and preconditions are checked at the proper layer.
- Concrete operations execute the exact action specified by contracts.
- Mappings do not skip in-scope test steps.
- Observation reads the exact object created or updated.
- Mapping errors and SUT defects are separated.
- The adapter can rerun and clean up data safely.
- Logs record actions, sanitized parameters, correlation IDs, and outcomes.

### Verifying Mappings with Known Reference Scenarios

For each abstract action, prepare at least one known mapping scenario:

1. Input state satisfies the guard.
2. Binding points to a valid fixture.
3. Concrete operation is invoked properly.
4. Actual effect matches model effect.
5. Observation detects a deliberately injected wrong result.

If an adapter supports multiple execution channels such as API and UI, verify each adapter within its own scope. Never assume one correct adapter implies another is also correct.

## 17. Generating Action Sequences and Controlling Executability

Model-based testing can generate many action sequences. Not every model-valid sequence is immediately executable in the environment.

Control:

- **Guards:** select only actions valid for the model state.
- **Fixture availability:** required data exists or can be created.
- **Environment capability:** adapter supports both action and observation channel.
- **Sequence length:** bound length to avoid huge or hard-to-diagnose sequences.
- **Reset strategy:** reinitialize the SUT or isolate namespaces between sequences.
- **Reproducibility:** store seeds, action sequences, and actual bindings if generation uses randomness.

If an action is model-valid yet unsupported by the adapter, exclude it from that adapter's generation config or explicitly document the limitation. Do not silently substitute another action, as that alters test meaning.

## 18. Coverage and Traceability from Model to Concrete Operations

Track at least three types of coverage:

| Coverage Type | Question |
|---|---|
| Model coverage | Which model states, actions, guards, and transitions were generated? |
| Mapping coverage | Which abstract actions have mappings and which mappings have executed? |
| SUT observation coverage | Which actual outcomes were observed and compared? |

An action with a mapping that has never executed does not count as tested. An action that executed without sufficiently strong observation has not proved the model effect either.

Traceability chain:

**Requirement → Model state/transition → Abstract action → Mapping rule → Concrete operation → Observation → Evidence**

Example:

| Requirement | Transition | Abstract Action | Mapping | Evidence |
|---|---|---|---|---|
| `REQ-CART-01` | Cart OPEN holds line items | `AddItem` | API add line item | Cart read-back shows right SKU and quantity |
| `REQ-ORDER-02` | Cart OPEN creates order pending payment | `PlaceOrder` | API/UI create order | Order queried in required state |
| `REQ-PAY-03` | `PENDING_PAYMENT` to `PAID` | `ConfirmPayment` | Payment sandbox | Transaction ID and `PAID` state |
| `REQ-CANCEL-04` | Order eligible for cancellation | `CancelOrder` | API/UI request cancel | State and related resources match |

When requirements change, you can identify which abstract actions, mappings, and tests need updating rather than manually editing every execution step.

## 19. Common Mapping Mistakes

1. **Putting UI/API details into the model.** Model becomes coupled to endpoints or selectors, reducing reusability.
2. **Mapping loses business meaning.** One abstract action is replaced by another simply because it is easier to call.
3. **Bypassing guards.** Generator builds invalid sequences or adapter forces state so commands succeed.
4. **Wrong data bindings.** Product A maps to a fixture in the wrong state or a user who does not own the cart.
5. **Using response alone as evidence.** A success response does not prove state and side effects completed.
6. **Merging actions with distinct meanings.** Impossible to pinpoint which transition caused a defect.
7. **Confusing setup with action.** Tests accidentally skip the very behavior under test.
8. **Ignoring asynchrony.** Tests read state too early or use fixed waits, causing flakiness.
9. **Failing to store context.** Actual IDs are lost, causing later actions to act on the wrong object.
10. **Swallowing mapping errors.** Tests continue with fallback data and draw false conclusions.
11. **Sharing data across runs.** Parallel tests mutate each other's state.
12. **Not testing adapters independently.** Mapping bugs are mistaken for product defects or vice versa.

## 20. Checklist Before Running Model-Based Tests

- [ ] Abstract actions describe business meaning without unnecessary implementation details.
- [ ] Parameters have clear types, value domains, and bindings.
- [ ] Guards accurately reflect model transition conditions.
- [ ] Execution preconditions are separated from model guards.
- [ ] Each abstract action has a mapping or declared support limitation.
- [ ] Concrete operations match the test level and requirement scope.
- [ ] Setup does not skip behaviors the test needs to verify.
- [ ] Observation verifies in-scope states, data, and side effects.
- [ ] Asynchronous handling has justified wait conditions and timeouts.
- [ ] Mapping, execution, observation, and product errors are classified separately.
- [ ] Context stores IDs and data required for subsequent actions.
- [ ] Reset, isolation, and cleanup strategies exist.
- [ ] Action sequences, seeds, and bindings can be reproduced when needed.
- [ ] Requirements, transitions, actions, mappings, and evidence are traceably linked.

## 21. Practice Exercise

A ticketing application has an abstract model with the following actions:

- `SearchTrip(origin, destination, date)`
- `SelectTrip(trip)`
- `EnterPassenger(passenger)`
- `PayBooking(booking, paymentMethod)`
- `CancelBooking(booking)`

Complete the following:

1. Write guards and model effects for each abstract action.
2. Choose one action to map via API and one action to map via UI; explain your choices based on test objectives.
3. Define how to map `Trip`, `Passenger`, `Booking`, and `PaymentMethod` to fixtures or concrete data.
4. Write a mapping contract for `PayBooking` including preconditions, concrete operation, observation, and timeout handling.
5. Identify which IDs must be stored in execution context so subsequent actions continue on the right booking.
6. Specify how to classify unmet model guards, missing fixtures, API timeouts, and wrong payment states.
7. Propose an adapter verification test proving that the mapping preserves the abstract action's meaning.
8. Create a traceability matrix from requirements to transitions, abstract actions, concrete operations, and evidence.

**Self-assessment criteria:** Model is free of implementation details; mappings execute the action's true meaning; data and IDs bind accurately; setup and observation are clear; mapping errors are not misreported as product bugs; test sequences are reproducible and traceable.

Mapping abstract actions to executable operations is the bridge enabling a test model to exercise the real product. When abstract actions, guards, bindings, concrete operations, and observations have clear contracts, teams can swap interaction channels by test level while preserving business meaning and generating reliable evidence for every transition.
