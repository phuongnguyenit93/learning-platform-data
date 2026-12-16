# Setting Test Objectives and Naming Tests to Express the Behavior to Protect

In **VALIDATION_TESTING_TEST_DESIGN**, a test case needs to clearly tell readers which behavior is being verified, why that behavior matters, and what outcome proves the system meets the requirement. The test objective and test name are the first two elements that communicate this information. If the objective is vague or the name merely reads "test function," the team struggles to assess coverage scope, struggles to locate related tests when defects occur, and easily misses important behaviors.

A good test name describes the behavior to protect under a meaningful condition. The test objective explains the reason for testing and the scope to verify. Both parts must align with requirements, business rules, risks, and expected results. They serve as the foundation for building test cases with clear inputs, expected outcomes, and traceability.

After this lesson, learners will be able to:

- Write specific test objectives that can be linked to requirements or risks.
- Name tests to reflect the subject, condition, and expected behavior.
- Distinguish between test name, objective, execution steps, and expected result.
- Choose an appropriate level of granularity so each test case has a single clear objective.
- Apply consistent naming conventions for manual and automated testing.
- Identify and improve generic, duplicate, or implementation-coupled test names.

## 1. What Is a Test Case Objective Used For?

A test case objective is a concise statement of the behavior, rule, or risk that a test case must verify. It answers the question: **What does this test exist to protect?**

Examples:

- Verify that a Gold customer receives an exact 10% discount on merchandise value, excluding shipping fees and without exceeding the cap.
- Verify that an order is not confirmed when the payment provider returns a declined result.
- Verify that duplicate payment notifications do not create an additional successful transaction.
- Verify that an unauthorized user cannot approve a refund request.

These objectives clearly state the behavior to protect. They help readers understand why the test exists even before looking at the data and execution steps.

### How the Test Objective Differs from Other Sections

| Component | Question Answered | Example |
|---|---|---|
| Test name | Which behavior is tested under which condition? | Payment - Do not record a duplicate when receiving a repeated success notification |
| Objective | Why must this behavior be tested? | Ensure handling repeated notifications does not create duplicate charges or transactions. |
| Preconditions | What must be true before execution? | Order is confirmed and transaction GD-100 has already been recorded. |
| Input data | Which specific data is used? | Order ID DH-100, transaction ID GD-100. |
| Execution steps | What does the tester or system do? | Resend the success notification with the same transaction ID. |
| Expected result | What must be true after execution? | Only one successful record exists and the order remains in Confirmed status. |

The test name and objective do not replace the remaining sections. A clear name does not mean the test case already has sufficient data or expected results. Conversely, detailed steps cannot compensate for an objective that fails to identify the behavior to protect.

## 2. Structure of a Good Test Objective

A useful objective typically expresses three elements:

1. **Subject or rule:** the feature, data, state, role, or workflow to verify.
2. **Condition or scenario:** the context that triggers the behavior.
3. **Behavior to protect:** the outcome or boundary the system must adhere to.

You can use the sentence template:

**Verify that [subject/rule] [expected behavior] when [condition].**

Example:

"Verify that the order remains in Awaiting Payment status when the provider declines the transaction."

Or:

"Verify that the system records only one transaction when receiving a repeated success notification with the same identifier."

Not every objective needs all three elements in a single sentence. However, readers must be able to identify the scope and primary behavior targeted by the test.

### Objectives Must Be Verifiable

Avoid generic phrases without specific criteria:

- "Verify the feature works well."
- "Ensure system stability."
- "Test the ordering flow."
- "Verify data accuracy."

Replace them with statements that include a subject and condition:

- "Verify that the order total equals merchandise value plus shipping fee minus valid discount."
- "Verify that the system rejects an expired promo code and keeps the total unchanged."
- "Verify that two concurrent requests to reserve a single unit of stock cannot both confirm beyond available inventory."

An objective does not necessarily have to contain exact expected numbers. However, it needs to be specific enough for the team to determine the required data, execution steps, and checks.

### Linking Objectives to Requirements or Risks

An objective should link to at least one authoritative source:

- Requirement ID or acceptance criterion.
- Confirmed business rule.
- State rule or integration contract.
- Risk ID and mitigation control.
- Discovered defect requiring regression testing.

Examples:

| Source | Test Objective |
|---|---|
| REQ-ORDER-04 | Verify that an order is confirmed only when payment succeeds. |
| BR-DISCOUNT-02 | Verify that shipping fees are excluded from the member discount calculation base. |
| R-PAY-07 | Verify that a timeout after the provider records a transaction does not create a duplicate charge. |
| BUG-218 | Verify that fixing the total calculation bug does not alter results for orders without a promo code. |

When a source changes, the team can locate impacted test cases through this link.

## 3. Naming Tests to Express the Behavior to Protect

A test name is a short label used to identify a case in lists, reports, test suites, or automation history. A good name helps readers distinguish one test from another without opening the full content.

An easy-to-apply structure:

**[Subject or Workflow] - [Expected Behavior] when [Key Condition]**

Examples:

- Login - Reject incorrect password when account is active.
- Order - Do not confirm order when payment is declined.
- Promotion - Keep discount unchanged when only shipping fee changes.
- Refund - Reject request when staff lacks permission.
- Inventory - Confirm only one request when two customers simultaneously buy the last unit.

Names can be shortened when the subject is already clear from the group or Feature. However, do not shorten them to the point of losing the distinguishing condition or the behavior to protect.

### Elements That Should Appear in a Name

Depending on the situation, a test name may contain:

- **Subject:** order, transaction, promo code, account, inventory.
- **Behavior:** accept, reject, calculate, keep unchanged, update, do not create, emit only once.
- **Distinguishing condition:** when code is expired, when role lacks permission, when receiving repeated notification.
- **Key outcome:** state remains unchanged, no new transaction is created, total reaches the cap.

You do not need to put every concrete piece of data into the name. Order IDs, amounts, emails, execution dates, and variable data generally belong in the test data section. The name should describe the type of behavior, while concrete data resides in the test case or Examples.

### Test Names Should Be Readable in Reports

Names should be:

- Short enough to scan quickly in a list.
- Phrased using business terminology familiar to the team.
- Consistently worded across tests of the same kind.
- Independent of button labels, screen positions, or internal function names unless that is the verification target.
- Free of sensitive information or real personal data.
- Free of transient environment states such as "test on machine A today" as part of the permanent name.

## 4. Distinguishing Test Names from Feature Names

A feature name indicates a product area, such as "Payment" or "Order Management." A test name must specify a concrete behavior within that area.

| Generic Name | Behavior-Expressing Name |
|---|---|
| Test login | Login - Reject incorrect password and keep session unauthenticated |
| Test payment | Payment - Do not create a second charge when re-receiving a request with the same transaction ID |
| Check discount | Promotion - Apply maximum discount cap when 10% of merchandise value exceeds limit |
| Test refund | Refund - Reject request when transaction has not been paid |
| Test inventory | Inventory - Do not confirm beyond available quantity under concurrent requests |
| Test API | Order API - Return authentication error when valid token is missing |

A name like "Test payment" may fit a test group or Feature name, but it is insufficient to identify individual test cases. Within a single group, there may be tests for success, decline, timeout, duplicate delivery, amount mismatch, and refund.

## 5. Choosing the Right Granularity for a Test Case

A test case should have one primary objective. This helps pinpoint the root cause when a test fails and identify exactly which requirement is impacted.

However, one objective may require multiple related checks. For example, the objective "Do not record a duplicate when receiving a repeated payment notification" may verify the order status, transaction record count, and event emission count simultaneously. These are multiple assertions protecting a single business behavior.

### When to Split Test Cases

- Cases have different objectives or business rules.
- Conditions lead to independent processing branches.
- Each case has significantly different expected results.
- A failure at one step prevents subsequent steps from yielding a clear conclusion.
- Individual risks need separate prioritization, re-execution, or reporting.

For example, "Payment succeeds," "Payment is declined," and "Timeout after transaction is recorded" should be separate test cases because they verify different outcomes.

### When to Keep Checks in the Same Test Case

- Multiple assertions verify different facets of a single business outcome.
- Steps form one cohesive end-to-end behavior with no other independent objective.
- A Scenario Outline shares the exact same behavioral structure and varies only data.

For instance, after a successful payment, checking that the order moves to Confirmed and that only one payment record exists are two complementary checks of the same order-confirmation behavior.

### Avoiding Oversized Test Cases

A single test case covering login, customer creation, product creation, inventory update, ordering, payment, refund, and account deletion can fail at many points. When a failure occurs, it is hard to know which behavior needs investigation. Split by objective and use setup data or fixtures to establish the context.

## 6. Examples of Turning Vague Names and Objectives into Clear Ones

### Example 1: Member Discount

Initial description: "Test Gold discount."

Business information:

- Gold customers receive a 10% discount on merchandise value.
- Shipping fees are excluded from the calculation base.
- Maximum discount is 100,000 VND.

This can be split into the following test cases:

| Test ID | Test Name | Objective |
|---|---|---|
| TC-DIS-01 | Promotion - Calculate 10% discount on merchandise value for Gold customers | Verify the calculation base and discount rate follow the rule. |
| TC-DIS-02 | Promotion - Keep discount unchanged when shipping fee changes | Verify that shipping fees do not enter the calculation base. |
| TC-DIS-03 | Promotion - Cap discount at 100,000 VND | Verify the system applies the cap when the raw discount exceeds the limit. |

All three tests may belong to the "Member Promotion" Feature, yet each test protects a distinct part of the rule that could fail independently.

### Example 2: Refund Permissions

Poor name: "Test admin permission."

Clearer names:

- Refund - Allow staff with permission to refund a paid transaction.
- Refund - Reject staff without refund permission.
- Refund - Keep status unchanged when transaction has not been paid.

These names clarify the subject, behavior, and condition. They also help reports indicate which permission branch has not been tested.

### Example 3: Handling Duplicate Notifications

Poor name: "Check callback."

Clearer name: "Payment - Do not create a new transaction when receiving a repeated success callback with the same identifier."

Objective: Protect transaction uniqueness and order state when the provider resends a notification after failing to receive an earlier acknowledgment.

Expected results may include:

- Order remains in Confirmed status.
- Only one successful transaction record exists for the identifier.
- No additional order-confirmed event is emitted.

The test name describes the behavior to protect; verification details reside in the expected result.

## 7. Naming Conventions for Manual and Automated Testing

A project may use multiple test management tools, languages, and automation frameworks. Conventions should remain stable across tools so readers recognize the same behavior.

### Separating Identifiers from Descriptive Names

An identifier (Test ID) provides stable referencing in reports, defects, and traceability matrices. The descriptive name helps readers understand the behavior. Do not use the name as the identifier if the name might change when business wording is refined.

Examples:

| Test ID | Descriptive Name |
|---|---|
| TC-PAY-001 | Payment - Confirm order after receiving success notification |
| TC-PAY-002 | Payment - Do not record duplicate when re-receiving success notification |
| TC-PAY-003 | Payment - Keep order in Awaiting Payment status when transaction is declined |

If the name is updated for clarity, the Test ID can remain unchanged according to project management rules. If the test objective changes completely, the team should evaluate whether it is a new test or a revised version of the old one.

### Conventions for Automated Test Function Names

Automated test function names can follow language and framework conventions. Common patterns include:

~~~text
should_<expected_behavior>_when_<condition>
<action>_<condition>_returns_<expected_result>
test_<business_behavior>_<scenario>
~~~

Examples:

~~~text
should_not_create_duplicate_payment_when_callback_is_replayed
should_reject_refund_when_user_lacks_permission
test_gold_discount_excludes_shipping_fee
~~~

Display names in reports can use English or the team's standardized language. What matters is applying the same rule consistently and excluding volatile details like line numbers or button coordinates from the name.

### Using Groups, Tags, and Metadata

A test name does not need to carry all classification information. Use additional metadata when tools support it:

- Feature or module: Order, Payment, Promotion.
- Test type: functional, regression, integration, security, performance.
- Priority or Risk ID.
- Platform or applicability scope.
- Source requirement and version.

For example, the name "Payment - Do not record duplicate when re-receiving success notification" can be tagged with "integration," "regression," and Risk ID "R-PAY-07." This keeps the name concise while giving reports full filtering capabilities.

## 8. Linking Test Objectives to Priority and Risk

Test names and objectives should reflect the behavior to protect, while priority indicates when the test needs to run. The two are related but not synonymous.

Examples:

| Test | Protected Behavior | Related Risk | Suggested Priority |
|---|---|---|---|
| TC-ORD-001 | Create valid order and calculate total accurately | Incorrect total affects many orders | High |
| TC-PAY-002 | Do not create duplicate transaction when callback is replayed | Double charging | Very High |
| TC-SEC-004 | Reject refund when user lacks permission | Unauthorized refund | Very High |
| TC-UI-011 | Display help message in the correct position | Minor UI inconvenience | Low or Medium depending on scope |

Do not hardcode priority scores into permanent names if priorities may shift across releases. Store priority in a dedicated field for easier adjustment and reporting.

When a new defect emerges, the regression test objective should state the faulty behavior and reproduction condition clearly. The test name should be distinct enough for the team to find it quickly in the suite.

## 9. Test Case Structure Template

A compact yet traceable template:

| Field | Content to Record |
|---|---|
| Test ID | Stable, unique identifier |
| Test name | Subject + behavior + distinguishing condition |
| Objective | Behavior or risk to protect and reason for testing |
| Source | Requirement ID, Rule ID, Risk ID, or related defect |
| Priority | Priority level and rationale |
| Preconditions | Initial state, role, configuration, and baseline data |
| Data | Concrete values, units, and data source |
| Execution steps | Sequential actions |
| Expected result | Outcomes, states, and side effects to verify |
| Postconditions | Required state after the test or cleanup procedure |
| Tags | Group, test type, platform, or version |

### Complete Example

~~~text
Test ID: TC-PAY-002
Test name: Payment - Do not record duplicate when receiving a repeated success notification

Objective:
Protect transaction uniqueness and order state when the provider
resends a success notification with the same identifier.

Source:
PAY-02, R-PAY-07

Preconditions:
- Order DH-100 is in Confirmed status.
- Transaction GD-100 has been recorded as successful.
- No refund or other related transactions exist.

Data:
- Order ID: DH-100
- Transaction ID: GD-100
- Callback payload: success status

Execution steps:
1. Resend the success callback for GD-100.
2. Wait for the system to process the callback.
3. Query the order status and related transaction records.

Expected result:
- Order DH-100 remains in Confirmed status.
- Only one successful transaction record exists for GD-100.
- No additional order confirmation event is emitted.
~~~

The test name states the primary behavior. The objective explains the risk. The remaining fields supply the data and evidence needed for execution, evaluation, and traceability.

## 10. Common Mistakes When Writing Test Objectives and Names

| Mistake | Impact | How to Improve |
|---|---|---|
| Name only says "Test feature X" | Fails to distinguish behaviors within the feature | Add the behavior and key condition |
| Objective only says "ensure quality" | Unclear which rule is being protected | Write objective with subject, condition, and behavior |
| Name describes individual UI clicks | Easily becomes outdated when UI changes | Use business behavior unless UI itself is under test |
| Name only states expected outcome like "Success" | Lacks condition and scope | State subject, behavior, and condition |
| One test has multiple independent objectives | Hard to analyze failures and report coverage | Split by rule or path |
| Splitting every assertion into a separate test | Inflates test count and loses shared context | Keep assertions sharing one objective in one test |
| Using Test ID as the only name | Readers must open the test to understand it | Keep ID separate and add a descriptive name |
| Putting execution date or environment in permanent name | Creates duplicate names and maintenance overhead | Store environment and run info in metadata |
| Missing source link | Unclear which requirement the test protects | Attach Requirement ID, Rule ID, or Risk ID |
| Identical names testing different behaviors | Easy to run the wrong test or miss coverage | Add distinguishing conditions to the names |

## 11. Review Workflow for Test Objectives and Names

Before approving a test case, review it in order:

1. **Read the name:** can someone else infer the primary behavior and condition?
2. **Read the objective:** is it clear why the test exists and which rule is protected?
3. **Check the source:** does the objective link to a confirmed requirement or risk?
4. **Check scope:** does the test have one primary objective or bundle multiple independent behaviors?
5. **Check expected result:** do the expected outcomes prove the objective?
6. **Check distinction:** is the name distinct enough from neighboring tests for searching and reporting?
7. **Check maintainability:** does the name depend on implementation details or volatile data?

A reviewer should be able to answer: what behavior the test protects, under what condition, which source requires that behavior, and what evidence determines pass or fail.

## 12. Checklist Before Finalizing a Test Case

- [ ] Test ID is unique and stable per project conventions.
- [ ] Test name states the subject, behavior, and distinguishing condition.
- [ ] Name is short, clear, consistent, and searchable.
- [ ] Objective explains the behavior or risk to protect.
- [ ] Objective links to a requirement, rule, or Risk ID.
- [ ] Test case has one primary objective, even if it includes multiple related assertions.
- [ ] Preconditions and data are sufficient to reproduce the scenario.
- [ ] Expected result directly verifies the objective.
- [ ] Name does not depend on unnecessary UI or implementation details.
- [ ] Priority, test type, and environment are stored in appropriate metadata.
- [ ] Tests covering different behaviors have sufficiently distinct names.
- [ ] Reviewers can understand why the test exists without guessing.

## Conclusion

The test objective explains which behavior needs protection and why; the test name helps quickly identify that behavior within the test suite. When the name expresses the subject, condition, and expected outcome, and the objective links to a requirement or risk, the test case becomes easy to read, search, review, and maintain. This forms the foundation for evaluating meaningful coverage in **VALIDATION_TESTING_TEST_DESIGN**.
