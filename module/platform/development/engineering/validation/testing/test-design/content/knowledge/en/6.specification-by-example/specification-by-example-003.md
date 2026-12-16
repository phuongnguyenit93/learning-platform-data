# Given, When, Then and the Role of Each Part

In **VALIDATION_TESTING_TEST_DESIGN**, Specification by Example turns business rules into concrete situations that business, development, and testing stakeholders can read and confirm together. The **Given, When, Then** structure organizes an example around three questions: what is the initial context, what event or action occurs, and what observable outcome must follow.

When used well, this structure clarifies preconditions, triggering actions, and expected results. It also helps produce test data traceable back to requirements. When misused, scenarios easily degrade into lists of UI clicks, repeat implementation details, or state vague outcomes like "success".

After this lesson, learners will be able to:

- Explain the distinct roles of Given, When, and Then.
- Write scenarios focused on business behavior and observable outcomes.
- Use And, But, Background, and Scenario Outline for their intended purposes.
- Translate business rules into examples covering main flows, alternative branches, and exceptions.
- Spot scenarios that are hard to understand, overly coupled to the UI, or lacking verifiable expected results.
- Maintain links across examples, requirements, test cases, and execution results.

## 1. What Is Given, When, Then?

Given, When, Then is a way to structure an example around conditions and outcomes:

| Part | Role | Question |
|---|---|---|
| **Given** | Describes context, initial state, and required preconditions | What state is the system in before the action occurs? |
| **When** | Describes the event or action that triggers the behavior under test | What happens to make the system execute the rule? |
| **Then** | Describes the observable, verifiable outcome after the action | What must be true after the action completes? |

A scenario typically looks like:

~~~gherkin
Scenario: Gold customer receives member discount
  Given the customer has Gold tier
  And the cart item value is 650000 VND
  When the customer views the order total
  Then the member discount is 65000 VND
  And shipping fee is excluded from the discount calculation
~~~

An example has value only when the numbers and rules have been confirmed. In the data above, 10% of 650,000 VND is 65,000 VND. The scenario explicitly states conditions, action, and outcome instead of merely saying the customer receives a discount.

Given, When, and Then are not decorative labels. Each part serves a logical role. Placing information in the wrong part makes it hard for readers to tell which conditions are prerequisites, which event is being tested, and what outcome must be verified.

## 2. Given: Setting Context and Preconditions

Given describes what must be true before the action in When takes place. It may include:

- Initial state of an entity, such as an order in Pending Payment status.
- Role or permissions of the actor, such as a user having approval authority.
- Existing data, such as a cart containing two items with sufficient inventory.
- Configuration or business conditions, such as an active promo code.
- A prior completed event, such as a transaction recorded by the payment provider.

Given should include only the facts needed to understand and reproduce the situation. Avoid details that do not influence the behavior under test, as they lengthen scenarios and make maintenance harder.

### Given Must Be Sufficient to Reproduce

If a scenario depends on order status, state that status explicitly. If it depends on permissions, state the assigned role or permission. Avoid writing "Given the user is logged in" if the outcome also depends on whether the user has refund permission.

Insufficient example:

~~~gherkin
Scenario: Staff processes a refund
  Given the staff member is logged in
  When the staff member requests a refund
  Then the request is processed
~~~

Clearer example:

~~~gherkin
Scenario: Authorized staff refunds a paid transaction
  Given the staff member has refund permission
  And the transaction is in Paid status
  And the transaction has not been refunded
  When the staff member submits a full refund request
  Then the transaction transitions to Refunded status
~~~

The second scenario identifies the conditions directly affecting the system's decision. Additional details such as refund amount, refund record, and emitted events should also be included in the outcome if they are within test scope.

### Do Not Turn Given into Another Scenario

Given may mention the result of an earlier event, but should not contain an entire unrelated workflow. If complex data setup is needed, use fixtures, setup steps, or test-environment helper APIs. The scenario itself should still convey the business state readers need to know.

## 3. When: Identifying the Triggering Action or Event

When describes the action or event the scenario aims to test. It marks the transition from initial context to the behavior under observation.

Examples:

- The customer submits the order.
- The staff member approves the request.
- The payment service sends a payment-succeeded notification.
- The promotion expiration time is reached.
- The system receives an order cancellation request.

When should focus on a single primary action or event. If a scenario contains multiple unrelated When steps, readers struggle to see what caused the outcome in Then. For multi-step processes, consider splitting into separate scenarios or describing one meaningful business action clearly.

### Business-Level Actions

Prefer describing what the user or system does in business language:

~~~gherkin
When the customer submits the order
~~~

Instead of describing individual technical interactions:

~~~gherkin
When the customer clicks the green button at the bottom right
And waits for the screen to load
And clicks the third row in the table
~~~

UI details may belong in dedicated UI tests, but should not dominate business behavior specifications. A layout change should not force the team to rewrite every example when the business rule has not changed.

### Distinguishing Actions from Preconditions

If the user is already signed in before the test begins, that belongs in Given. If signing in itself is the behavior under test, it belongs in When. Likewise, an already-paid order belongs in Given when testing refunds; submitting a payment request belongs in When when testing payment processing.

## 4. Then: Describing Verifiable Outcomes

Then defines the criteria for judging whether behavior is right or wrong. Outcomes should be concrete, observable, and grounded in confirmed requirements.

A Then clause may verify:

- Returned values or data.
- Business state after the operation.
- Records created, updated, or not created.
- Count of emitted events or messages.
- Allowed or denied permissions.
- Required or prohibited side effects.
- Completion time within a specified threshold.

Weak Then:

~~~gherkin
Then the order is processed successfully
~~~

Verifiable Then:

~~~gherkin
Then the order status is Confirmed
And the total payable amount is 615000 VND
And the system creates exactly one order record
~~~

Expected results should name the specific target and value. If requirements state that a failed operation must not alter data, Then should explicitly assert that the data remains unchanged. If an event must be emitted only once, check the emission count rather than merely checking that an event exists.

### Then Should Not Prescribe Implementation

Business specifications should state required outcomes without dictating internal mechanisms unless specified by requirements:

- Write: "Then available balance decreases by 100,000 VND."
- Avoid: "Then the system calls updateBalance() with parameter 100000."

If an integration contract or protocol is the object under test, endpoint names, response codes, and message payloads may legitimately be checked. Include such details only when they are part of the component's specified requirements.

## 5. And and But: Connecting Conditions and Outcomes

And and But attach additional conditions or outcomes to the nearest Given, When, or Then section. They avoid repeating keywords and keep scenarios readable.

~~~gherkin
Scenario: Reject an expired promo code
  Given the customer has a valid cart
  And the promo code is expired
  When the customer applies the promo code
  Then the system rejects the code
  And the order total remains unchanged
  But the cart items are preserved
~~~

In this example:

- And after Given adds a fact about the code.
- And after Then adds an outcome to verify.
- But highlights an important negative invariant: the cart is not cleared or altered.

And and But do not introduce new logical categories. They inherit the role of the section they extend. Do not use But purely for stylistic emphasis; its content must still be a verifiable condition or outcome.

## 6. Background: Sharing Context Across Scenarios

Background defines common conditions applied to every Scenario in the same Feature. It is helpful when multiple examples share the same setup, such as a signed-in customer with an open cart.

~~~gherkin
Feature: Apply member benefits

  Background:
    Given the customer is signed in
    And the cart item value is 500000 VND

  Scenario: Gold customer receives discount
    Given the customer has Gold tier
    When the customer views the total
    Then the member discount is 50000 VND

  Scenario: Silver customer does not receive Gold discount
    Given the customer has Silver tier
    When the customer views the total
    Then the member discount is 0 VND
~~~

Background should be short and contain only truly shared context. If each Scenario needs a different setup or Background grows too long, move scenario-specific data into each Scenario's Given so each example can be read and understood independently.

Do not use Background to hide critical preconditions. Readers must still be able to see the factors that determine the outcome of each case.

## 7. Scenario Outline and Examples: Testing Multiple Datasets

Scenario Outline expresses one behavior template and runs it across multiple data rows in Examples. This fits when the structure of conditions and outcomes stays identical and only data varies.

~~~gherkin
Feature: Calculate member discount

  Scenario Outline: Calculate discount by tier and item value
    Given the customer has "<tier>" tier
    And the item value is <value> VND
    When the system calculates the member discount
    Then the discount is <discount> VND

    Examples:
      | tier   | value   | discount |
      | Gold   | 500000  | 50000    |
      | Gold   | 1200000 | 100000   |
      | Silver | 500000  | 0        |
~~~

Each Examples row represents one execution with the corresponding values. Ensure every row has a confirmed expected value according to the rules.

### When to Use Scenario Outline?

- Multiple cases share the exact same behavioral structure.
- Inputs and expected values vary according to a clear rule.
- All cases test the same objective.

### When to Split Scenarios?

- Paths involve meaningfully different actions or outcomes.
- One case requires complex custom preconditions.
- Branches handle exceptions differently.
- The Examples table becomes hard to read or accumulates loosely related columns.

Do not use Scenario Outline to cram every data combination into a giant table. When many conditions interact, a decision table is often better for analysis before selecting representative examples.

## 8. From Business Rules to Given, When, Then Examples

To write grounded scenarios, start from confirmed rules:

1. Break the rule into conditions, actions, and outcomes.
2. Identify the data, state, and roles required before the action.
3. Choose a single primary event or action.
4. Identify observable outcomes and unwanted side effects to prevent.
5. Write one concrete example for each important path.
6. Cross-check against source requirements and verify data consistency.

### Example: Payment Rules

Suppose requirements confirm:

- Orders start in Pending Payment status.
- When the provider confirms payment succeeded, the order transitions to Confirmed.
- A transaction can be recorded as successful only once.
- If the same success notification is sent again, the system creates no extra transaction or order.

Scenario for the first success notification:

~~~gherkin
Feature: Order payment confirmation

  Scenario: Confirm order upon successful payment
    Given order DH-100 is in Pending Payment status
    And no successful payment transaction exists for the order
    When the provider sends a payment success notification for transaction GD-100
    Then order DH-100 transitions to Confirmed status
    And the system records transaction GD-100 exactly once
~~~

Scenario for duplicate notification:

~~~gherkin
  Scenario: Do not record duplicate when payment notification is resent
    Given order DH-100 is already in Confirmed status
    And transaction GD-100 has already been recorded as successful
    When the provider resends the success notification for transaction GD-100
    Then order DH-100 remains in Confirmed status
    And the system still has only one success record for transaction GD-100
~~~

Both scenarios involve the same business entity but test different situations. The second scenario does not merely check for a success response; it verifies idempotency of notification handling per the stated rule.

### Example: Rejected Branch

~~~gherkin
Scenario: Do not confirm order when payment is declined
  Given order DH-200 is in Pending Payment status
  And no successful payment transaction exists
  When the provider notifies that the transaction was declined
  Then the order does not transition to Confirmed status
  And there is no successful payment record for the transaction
~~~

The expected result in Then captures both what must remain unchanged and what effect is prohibited. If requirements also specify releasing reserved inventory or notifying the customer, add those outcomes as well.

## 9. Writing Clear and Maintainable Scenarios

A well-written Given, When, Then scenario typically has these qualities:

- **Focused on one behavior:** the scenario has a clear business goal.
- **Concrete data:** values and states are sufficient to reproduce the case.
- **Meaningful conditions:** Given contains only relevant preconditions.
- **Clear trigger:** When states the action or triggering event.
- **Observable outcome:** Then avoids vague words like "correct", "good", or "successful" without specifics.
- **Business language:** business stakeholders can understand it without reading code.
- **Traceable:** the Scenario or Feature links to requirements, rules, or acceptance criteria.

### Avoiding Common Anti-Patterns

| Poor Practice | Problem | Improvement |
|---|---|---|
| Given the user is on the home page | Lacks business data and state | State the relevant role, state, and data |
| When clicking the green button | Coupled to UI layout | Describe the business action; keep UI mechanics in UI tests |
| When entering data, saving, logging out, and logging back in | Too many actions in one step | Split by objective or clearly model the required event sequence |
| Then processing succeeds | No pass/fail criterion | State concrete states, values, and effects |
| Given the system works properly | Precondition assumes the conclusion under test | Set up a verifiable initial state |
| Background contains an entire workflow | Hides conditions and obscures individual Scenarios | Keep only genuinely shared facts |
| Scenario Outline mixes unrelated combinations | Hard to read and trace | Group by behavior or use a decision table |
| Then calls an internal function name | Couples business spec to implementation | Describe external outcomes; reserve internals for technical contract tests |

### Avoiding Overly Long Scenarios

If a Scenario has many Given steps, multiple When actions, and a long list of Then assertions for different objectives, consider splitting it. Each Scenario should read smoothly as one clear example from context to outcome.

Do not split every Then mechanically into separate Scenarios. Multiple outcomes can belong to a single behavior—such as order status, transaction record, and confirmation notice after a single payment. Keep them together when they are parts of the same acceptance criterion.

## 10. Linking Examples to Test Cases and Traceability

Specifications by Example can drive automated test generation or serve as alignment documents across roles. Whether executed automatically or manually, every Scenario should trace back to requirements and test results.

A traceability table may include:

| Feature / Scenario | Requirement or Rule | Data | Key Expected Result |
|---|---|---|---|
| Confirm payment / First success | PAY-01 | Pending Payment order, succeeded transaction | Confirmed order, one transaction recorded |
| Confirm payment / Duplicate notification | PAY-02 | Recorded transaction, resent notification | No duplicate record created |
| Confirm payment / Declined | PAY-03 | Pending Payment order, declined transaction | Order unconfirmed, no successful payment |

When a rule changes:

1. Identify affected Features and Scenarios.
2. Check whether Given, When, and Then still accurately reflect the rule.
3. Update Examples data and expected results if impacted.
4. Re-run affected Scenarios and record results.
5. Update source version and change log.

Never alter a Scenario solely to make an automated test pass. Any change to expected results must be justified by a requirement or confirmed business decision.

## 11. Organizing Gherkin Scenarios in a Project

Gherkin is a plain-text specification language with keywords such as Feature, Rule, Background, Scenario, Scenario Outline, and Examples. BDD tools parse Gherkin files and map each step to executable code.

A file can be structured as follows:

~~~gherkin
Feature: Manage member benefits
  Rule: Only Gold customers receive a 10% discount on item value

  Background:
    Given the customer is signed in

  Scenario: Gold customer receives benefit
    Given the customer has Gold tier
    And the item value is 500000 VND
    When the customer views the order total
    Then the member discount is 50000 VND

  Scenario: Silver customer does not receive Gold benefit
    Given the customer has Silver tier
    And the item value is 500000 VND
    When the customer views the order total
    Then the member discount is 0 VND
~~~

In this structure:

- **Feature** names the business capability being described.
- **Rule** states the business rule governing the examples.
- **Background** establishes shared context.
- **Scenario** describes a concrete example.
- **Given, When, Then** separate context, action, and outcome.

Gherkin steps must map cleanly to step definitions. Reuse a step definition when the business meaning is identical, not merely when wording happens to match. Avoid overly generic steps packed with hidden branching logic that obscures what the scenario actually does.

Specifications by Example do not have to be automated. Teams can use this structure to review requirements, prepare data, and execute manual tests. When automating, manage data, environments, and initial states carefully so scenarios run reliably.

## 12. Pre-Approval Checklist for a Scenario

- [ ] Scenario title describes the behavior and outcome under test.
- [ ] Given specifies sufficient initial state, role, and data.
- [ ] When identifies a clear triggering action or event.
- [ ] Then states observable outcomes and pass/fail criteria.
- [ ] And and But extend the exact logical section intended.
- [ ] Background contains only truly shared context.
- [ ] Scenario Outline and Examples are used only when cases share the same behavioral structure.
- [ ] Scenario focuses on business behavior without unnecessary UI coupling.
- [ ] Expected results come from confirmed rules or oracles.
- [ ] Important side effects and prohibited effects are described.
- [ ] Scenario links to requirements, rules, and test cases.
- [ ] Ambiguities are clarified rather than guessed.

## Conclusion

Given, When, Then provides a readable structure for describing the context, action, and outcome of a business example. Given sets preconditions, When states the triggering event, and Then defines the evidence to observe. Combined properly with And, But, Background, Scenario Outline, and Examples, teams can discuss requirements clearly, create test cases with concrete expectations, and maintain traceability throughout product changes.
