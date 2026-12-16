# Verifying Expected Exceptions and Observable Error Content

**Chapter:** Assertions and Observation  
**Module:** VALIDATION_TESTING_FUNDAMENTALS

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish expected business exceptions from unexpected technical errors and understand why a valid rejection response can still be a PASS test result.
2. Identify necessary assertions for error codes, exception types, business states, data, side effects, and displayed messages.
3. Write exception checks for synchronous functions, asynchronous code, and APIs.
4. Evaluate error content for accuracy, clarity, actionability, consistency, and language.
5. Observe evidence across multiple layers: UI, API, persisted state, events, logs, metrics, and traces.
6. Avoid assertions that are too broad, too brittle, or merely check that "an error occurred."
7. Verify that error information does not leak secrets, personal data, or unauthorized internal details.
8. Record results and observation limits so others can reproduce, diagnose, and assess risks.

## 1. A Displayed Error Is Not Necessarily a Failed Test

Consider the login feature. A user enters an incorrect password. The system returns the message "Invalid login credentials" and does not create a session. If the test objective is verifying how an incorrect password is handled, this is the exact expected result. The test must PASS.

Conversely, if the user enters the right password and the system returns the same rejection message, the test must FAIL. The same HTTP status code or error screen can be the right outcome in one scenario and a defect in another.

Therefore, do not judge a test solely by whether the response contains the word "error," returns a 4xx/5xx status code, or throws an exception. Compare the actual behavior against the expected result for the scenario under test.

An **expected exception** is a rejection or interruption specified for a concrete condition. Examples: invalid data, unauthorized user, depleted resource, expired promo code, or a transaction declined by a provider.

An **unexpected exception** is a situation outside specified behavior or indicating a handling defect, such as a `NullReference`, unhandled connection error, data conversion failure, or an exception leaking onto the UI.

A good test verifies both sides:

- Under invalid conditions, the system rejects appropriately and preserves safe state.
- Under valid conditions, the system does not falsely reject or mask real errors.

## 2. Distinguishing Result and Error Types

Not every unsuccessful outcome carries the same meaning.

| Type | Meaning | Example | Possible Test Result |
|---|---|---|---|
| Expected business rejection | Business rule prohibits the action | Insufficient balance, shipped order cannot be cancelled | PASS if rejected properly |
| Validation error | Input missing or violates rules | Invalid email format, quantity equals 0 | PASS if message and state are right |
| Authorization error | User lacks permission | Buyer views another account's order | PASS if denied without leaking data |
| Conflict | Action conflicts with current state | Updating stale version, idempotency key conflict | PASS if handled per contract |
| Dependency error | External service rejects or is unavailable | Gateway 429 or timeout | PASS if app handles per policy |
| Unexpected technical exception | Unforeseen technical bug | Null reference, mapping error | Usually FAIL and requires investigation |
| Test infrastructure error | Test environment unresponsive | Test database fails to start | BLOCKED or INCONCLUSIVE |

### 2.1. Distinguishing Business Errors from System Errors

A withdrawal request rejected due to insufficient balance can be a correct business outcome. A valid withdrawal request failing because the database cannot connect is a technical error. Both prevent the operation from completing, yet their reporting, priority, and handling differ.

### 2.2. HTTP Codes Do Not Replace Expected Results

Common HTTP status codes:

| Status | Common Meaning | What to Verify |
|---|---|---|
| 400 | Invalid request | Which field failed, whether error structure is stable |
| 401 | Unauthenticated or invalid credentials | No valid session/token exists after the request |
| 403 | Authenticated but unauthorized | No forbidden resource data leaked |
| 404 | Resource or route not found | Does not reveal existence if policy requires hiding it |
| 409 | State or data conflict | Error code and continuation path |
| 422 | Syntactically valid content violating rules | Field-level or rule-level validation errors |
| 429 | Rate limit exceeded | `Retry-After`, quota, and retry behavior |
| 500 | Internal error | No stack trace or sensitive details leaked |
| 502/503/504 | Gateway or dependency issue | Timeout, fallback, and recoverability |

Exact meanings must follow the system's API contract. Do not apply a single generic rule across all endpoints based solely on status numbers.

## 3. Start from Conditions and Expectations

Before writing assertions, determine what triggers the exception and what the system must preserve afterward.

### 3.1. Identify Trigger Conditions

For example, with an order cancellation operation:

- Is the requester the order owner?
- What state is the order in?
- Has the order shipped yet?
- Has the cancellation deadline passed?
- Is there a refund transaction in progress?

Each condition can lead to a different outcome. Avoid using one test case for all of them if expected results or observed states differ.

### 3.2. Identify Layers of Expectations

An exception can carry multiple simultaneous expectations:

1. **Direct result:** API returns the appropriate status and error code.
2. **Message:** user understands what happened and what they can do next.
3. **Business state:** object does not transition into an erroneous success state.
4. **Data:** no records or updates violating rules occur.
5. **Side effects:** no charging, sending emails, emitting events, or releasing resources erroneously.
6. **Operational observability:** logs/traces suffice for investigation without containing secrets.

For example, when a payment is declined, expectations might include:

- API returns error code `PAYMENT_DECLINED` per contract.
- Order does not transition to `PAID`.
- No successful capture transaction is created.
- User is guided to choose another method.
- An appropriate audit event is recorded if policy requires.
- Logs include a correlation ID and normalized provider error category.

### 3.3. Write Verifiable Expectations

Avoid vague statements like "display an appropriate error." State:

- Expected error code or error type.
- Triggering field or condition.
- State and data that must remain intact.
- Effects that must not occur.
- Message or localization key to display.
- Evidence confirming the error was properly recorded.

## 4. Assertions for Exceptions in Code

At the unit or component level, frameworks typically provide assertions to verify that an action throws an exception.

### 4.1. Checking Exception Type

TypeScript/Jest example:

~~~typescript
it("rejects zero quantity", () => {
  expect(() => validateQuantity(0))
    .toThrow(InvalidQuantityError);
});
~~~

This assertion verifies the exception type. Checking only that "any exception was thrown" lets an unrelated `TypeError` pass the test and hide a defect.

### 4.2. Checking Error Codes or Stable Properties

~~~typescript
it("returns error code on invalid quantity", () => {
  try {
    validateQuantity(0);
    throw new Error("Expected validation error was not thrown");
  } catch (error) {
    expect(error).toBeInstanceOf(InvalidQuantityError);
    expect(error.code).toBe("INVALID_QUANTITY");
    expect(error.field).toBe("quantity");
  }
});
~~~

In practice, use framework-specific matchers if available to avoid confusing an error thrown by the assertion itself with an error from the action under test. The example above illustrates the properties to verify; exact syntax depends on the framework.

### 4.3. Do Not Accidentally Catch Setup Exceptions

Scope the assertion strictly around the target action. If setup, invocation, and verification all sit inside one broad `catch` block, the test may catch an error from fixtures or assertions by mistake.

Prepare data first, then wrap only the call under test. This guarantees the exception came from the target action.

### 4.4. Checking Asynchronous Exceptions

For Promises, await the rejection:

~~~typescript
await expect(createOrder(invalidInput))
  .rejects
  .toMatchObject({
    code: "INVALID_ORDER_INPUT"
  });
~~~

Forgetting `await` or failing to return the Promise allows the test runner to finish before the rejection happens. The test may false-PASS or cause an unhandled rejection later.

### 4.5. Verify No Exception on Valid Input

Exception tests need a positive control for valid cases. If a validator always throws an exception, tests checking only invalid inputs will still PASS.

~~~typescript
it("accepts valid quantity", () => {
  expect(() => validateQuantity(2)).not.toThrow();
});
~~~

This control detects false positives caused by overly broad rejection logic.

## 5. Assertions for APIs and Error Contracts

APIs must return errors with a stable structure for clients to handle. Testers should verify both protocol and response content.

### 5.1. Example Structured Error Response

~~~json
{
  "code": "INVALID_QUANTITY",
  "message": "Quantity must be greater than 0.",
  "fieldErrors": [
    {
      "field": "quantity",
      "code": "MIN_VALUE",
      "message": "Minimum value is 1."
    }
  ],
  "correlationId": "test-run-001"
}
~~~

This is an illustrative structure. Real APIs must conform to their published schemas.

### 5.2. Properties to Verify

- HTTP status matches the contract.
- Error code is stable and reflects the exact cause.
- JSON structure or response schema is valid.
- Field errors pinpoint the relevant field if supported by the API.
- Messages contain no stack traces, SQL, secrets, or personal data.
- Correlation/request ID has an appropriate format and traceability.
- Response contains no forbidden business data.
- No success payload contradicts the error state.

### 5.3. Check Content Instead of Status Alone

If a test verifies only status 400, the system could mistakenly return `INVALID_ADDRESS` instead of `INVALID_QUANTITY` and still pass. When error codes are part of the contract, assert the error code and relevant fields.

Conversely, comparing the entire JSON response against a fixed string can cause unnecessary failures when property order changes or benign fields are added. Verify meaningful fields per contract and compatibility rules.

### 5.4. Check Errors Per Endpoint

Do not assume every API uses the same status for the same situation. For example, an API may return 404 when a resource does not exist or when a user is not allowed to know it exists. This depends on security policy and contracts. Tests must follow the approved design.

## 6. Verifying User-Facing Error Messages

Error messages are part of product behavior. A good message helps users understand the situation and know the next step without revealing internal details.

### 6.1. Criteria for Good Messages

- **Accurate:** describes the condition that occurred.
- **Clear:** uses terminology suited to target users.
- **Actionable:** guides how to fix or what to do next when possible.
- **Non-blaming:** avoids judgmental language toward users.
- **Consistent:** uses uniform phrasing and internal codes for the same error.
- **Accessible:** detectable by screen readers and assistive technologies.
- **Correctly localized:** displayed in the user's locale and language choice.
- **Safe:** reveals no account details, tokens, stack traces, or other users' data.

### 6.2. Examples of Poor and Improved Messages

| Poor | Issue | Better Phrasing |
|---|---|---|
| Error 500 | Does not tell the user what to do | Could not complete your request right now. Please try again later. |
| Invalid input | Too generic | Quantity must be greater than 0. |
| User does not exist | Can reveal account existence | If policy requires, use a generic message that does not confirm whether an account exists |
| Payment failed | Does not distinguish decline from uncertain state | Payment has not been confirmed. Please check status before trying again. |
| NullReferenceException | Leaks technical details | Unable to process your request right now. Reference ID: ... |

Final wording must follow product, security, and approved content decisions. These examples only illustrate the reasoning.

### 6.3. Avoid Brittle Text Assertions

Display copy can be edited, localized, or repunctuated. If the goal is verifying the error type, check stable error codes or localization keys, then verify content against appropriate criteria.

Examples:

- Business assertion: code `INVALID_QUANTITY`.
- UI assertion: message key `quantity.minValue` is rendered.
- Content assertion: displayed text contains minimum-value guidance in the active locale.

Do not compare entire paragraphs character-for-character if wording may change without affecting behavior. However, if exact wording is a legal or contractual requirement, exact comparison may be mandatory.

### 6.4. Localization and Formatting

Verify:

- Language matches current locale.
- Diacritics, Unicode characters, and line wrapping.
- Number, date, currency, and timezone formatting.
- Placeholders replaced with appropriate values.
- Raw translation keys such as `error.payment.declined` are not displayed.
- No unintended language mixing outside design.

### 6.5. Accessibility

An error message may be visible yet undetectable to assistive technology. Verify:

- Error elements associate with the corresponding input.
- Screen readers announce the error when it appears.
- Errors are not conveyed by color alone.
- Focus moves appropriately when needed.
- Content is readable and unclipped on assistive screens.

## 7. Verifying State and Side Effects After Exceptions

A right error message does not prove data is safe. After an exception occurs, verify what must stay unchanged and which effects are prohibited.

### 7.1. Checking Before and After State

For example, a user tries to cancel an already shipped order and the system rejects it:

- Order status remains `SHIPPED`.
- No refund request is created.
- Reservations already handed off to fulfillment are not released.
- No `OrderCancelled` event is emitted.
- Audit records the denied request if policy requires.

### 7.2. Negative Assertions

Negative assertions verify prohibited effects:

- No session created after wrong login.
- No order persisted when validation fails.
- No charge when an account lacks permission.
- No success email sent when an address is invalid.
- No data from another tenant modified.
- No logs containing passwords or access tokens.

For asynchronous tasks, define an observation window. Not seeing an event immediately does not prove it will not be emitted later.

### 7.3. Checking Atomicity and Partial State

If an operation spans multiple steps, an exception may occur after some steps completed. Tests must check rollback or compensation per design:

- Is data rolled back?
- Are orphaned records left behind?
- Do background jobs proceed erroneously?
- Is a `PENDING` or `RECONCILING` state valid?
- Can a retry proceed safely?

Do not assume every exception must roll back everything. Expectations must follow transaction boundaries and business rules.

## 8. Observing Errors Across Multiple Layers

An error scenario often produces evidence in multiple places. Each observation point answers a different question.

| Observation Layer | Question | Example Evidence |
|---|---|---|
| UI | What do users see and understand? | Message, field state, guidance |
| API | Which error contract do clients receive? | HTTP status, error code, body |
| Domain state | What state is the object in? | Order status, account status |
| Database | What data changed? | Records, transactions, constraints |
| Event/message | What did the system emit or receive? | Event ID, type, payload, delivery |
| Log | How did the app record the error? | Error category, controlled stack, correlation ID |
| Metric | Is the issue trending? | Error rate, timeout count, latency |
| Trace | At which step did the failure occur? | Spans, dependency calls, timing, and outcome |

### 8.1. UI Does Not Replace API Assertions

A UI may display a generic message even when the API returns the wrong error code. If clients rely on distinguishing errors to guide users, test the API contract separately.

### 8.2. API Does Not Replace State Checks

A 403 response does not prove data wasn't altered prior to denial. For sensitive actions, verify state and side effects.

### 8.3. Logs Do Not Replace Business Expectations

An `ERROR` log entry does not prove the system handled the error properly. Conversely, an expected validation error might be logged at `INFO` or `WARN` rather than `ERROR`. Tests should check log content and severity against observability policies rather than assuming every exception must be logged as `ERROR`.

## 9. Checking Logs, Metrics, and Traces

### 9.1. Structured Logs

A useful log typically contains:

- Timestamp.
- Appropriate severity.
- Service/component.
- Error code or category.
- Correlation ID/trace ID.
- Controlled request or entity reference.
- Dependency and attempt details if applicable.
- Enough context for investigation without sensitive data.

Illustrative log example:

~~~json
{
  "level": "WARN",
  "service": "checkout-api",
  "event": "payment_declined",
  "errorCode": "PAYMENT_DECLINED",
  "correlationId": "test-run-001",
  "orderRef": "order-test-001",
  "providerCategory": "CARD_DECLINED"
}
~~~

Never log full card numbers, CVVs, passwords, tokens, secrets, or unnecessary personal content. Use test IDs or masked values per policy.

### 9.2. Severity and Error Types

Log levels should reflect impact and handling:

- `DEBUG`: development detail, usually not enabled broadly in production.
- `INFO`: normal events or notable business states worth tracking.
- `WARN`: unusual condition that is handled or recoverable.
- `ERROR`: failed operation requiring investigation or intervention.
- `FATAL/CRITICAL`: system or component unable to continue within operational thresholds.

Actual conventions depend on the platform. A single wrong password entered by a user is not necessarily an `ERROR`, whereas an internal bug causing all logins to fail may require high-level alerting.

### 9.3. Metrics

Metrics help reveal trends:

- Validation error rate by endpoint.
- Authorization denied count.
- Dependency timeout rate.
- Exception counts by type.
- Error rate by version.
- Rate of retried requests or open circuit breakers.

Do not label metrics with high-cardinality values such as personal emails or user IDs. Use controlled dimensions to avoid cardinality explosions and data leaks.

### 9.4. Traces

Traces link a request across multiple services. When an exception occurs, identify which span failed, which dependencies were called, latency, and whether the request continued to subsequent steps.

In integration tests, traces can be queried by correlation ID. In unit tests, you do not need to spin up full tracing infrastructure when the goal is solely testing a function's exception.

## 10. Security in Error Messages and Error Evidence

Error information can become a data-leakage channel if left uncontrolled.

### 10.1. Information That Must Not Leak to Users

- Stack traces or internal file paths.
- Table names, SQL statements, or database schemas.
- Secrets, API keys, access tokens, refresh tokens.
- Passwords or authentication credentials.
- Internal network addresses and sensitive infrastructure config.
- Another user's personal data.
- Details enabling account or permission enumeration when policy requires generic messages.

### 10.2. Checking for Information Leakage

On error branches, scan for sensitive strings or patterns in:

- Response bodies.
- UI notifications.
- URLs and query strings.
- Logs and traces.
- Screenshots, test reports, and CI artifacts.

Do not put real secrets into tests to verify they do not leak. Use recognizable dummy markers in the test environment and verify those markers do not appear in forbidden places.

### 10.3. Do Not Hide Errors So Much That Investigation Becomes Impossible

User-facing messages can be brief and safe while the system still records appropriate operational evidence. You can show "Unable to complete request. Reference ID: ABC123" and use the correlation ID so operations teams can look up controlled details.

## 11. Meaningful Assertions and Avoiding False Positives

### 11.1. Overly Broad Assertions

Example:

~~~typescript
expect(() => submitPayment(input)).toThrow();
~~~

The test will PASS for any exception, including a `TypeError` caused by buggy code. Verify the expected exception type or error code.

### 11.2. Overly Narrow Assertions

Comparing full stack traces, timestamps, or wording that shifts across environments makes tests fail even when behavior is unchanged. Choose stable properties suited to the objective.

### 11.3. Assertions That Omit Postconditions

Verifying that an API returns 422 without checking the database can miss a record created before validation failed. Add assertions for key state and side effects.

### 11.4. Assertions That Ignore Success Cases

A validator that rejects every input can pass tests that check only invalid inputs. Include positive tests verifying valid data is accepted.

### 11.5. Tests That Catch Exceptions and Still PASS

If a test catches all errors without asserting, the runner may treat the test as successful. Let unexpected exceptions fail the test, or verify specific type, code, and state.

## 12. Exception-Verification Test Case Template

### 12.1. General Template

| Field | Content |
|---|---|
| ID/name | Identifier and exception-triggering condition |
| Objective | Rule to verify |
| Basis | Requirement, policy, or API contract |
| Preconditions | State, permissions, data, and dependencies |
| Action | Triggering request or operation |
| Direct expected | Status, exception type, or error code |
| Expected message | Message/translation key per locale |
| Postconditions | State and data that must stay intact or transition |
| Negative assertions | Effects that must not occur |
| Observability | Required logs, metrics, traces, or audits |
| Evidence | Response, redacted screenshot, IDs, and trace |

### 12.2. Example: Unauthorized User Attempts to Cancel an Order

| Property | Content |
|---|---|
| ID | `ORD-CANCEL-AUTH-04` |
| Preconditions | Order belongs to user A; user B is logged in without permission |
| Action | User B submits a cancel-order request |
| Expected API | Contract response, e.g., 403 or 404 |
| Expected UI | Message indicating the action cannot be performed |
| Postconditions | Order retains its initial state |
| Negative assertions | No cancellation record, refund, or `OrderCancelled` event created |
| Security assertions | No order details leaked |
| Observability | Authorization denial logged with correlation ID, no tokens |

### 12.3. Example: Invalid Quantity

| Property | Content |
|---|---|
| ID | `CART-QTY-VAL-02` |
| Preconditions | User has a valid shopping cart |
| Action | Submit quantity 0 |
| Expected API | Validation response with code `INVALID_QUANTITY` |
| Expected UI | Quantity field displays a clear error |
| Postconditions | Saved quantity remains unchanged |
| Negative assertions | No order created, no inventory reserved, no payment call |
| Observability | Error category and correlation ID if required |

## 13. Practical Example: Testing Incorrect Login

### 13.1. Objective

Verify that login with an incorrect password is safely rejected, the user receives an appropriate message, and the system creates no session.

### 13.2. Data

- Active test account.
- Valid password managed in a secure fixture.
- Synthetic invalid password.
- Defined locale.
- Rate-limit and account-lockout policies configured for testing.

### 13.3. Execution Steps

1. Record initial session state.
2. Submit login credentials with the wrong password.
3. Observe the API response.
4. Observe the UI message.
5. Inspect session/token and account status.
6. Inspect audit/logs per policy.

### 13.4. Expected

- API returns rejection per contract.
- Error code falls under invalid credentials.
- Message reveals no password or sensitive information.
- No new session or access token exists.
- Account permissions remain unchanged.
- If rate-limiting policy applies, counter updates appropriately.
- Logs do not record passwords or tokens.
- Correlation ID allows locating the corresponding event.

### 13.5. Distinguishing PASS and FAIL

- PASS: properly rejected, no session created, no data leaked, and recorded per policy.
- FAIL: login succeeds, session created, unauthorized account info revealed, or required limit not enforced.
- BLOCKED: identity provider or test environment unavailable.
- INCONCLUSIVE: response received, yet session state or required evidence cannot be verified.

## 14. Testing Error Messages Across Locales and Devices

Messages can vary by locale, screen size, and assistive technology. Do not test only on one browser or one language if the product supports multiple configurations.

### 14.1. Test Matrix

| Dimension | Example Variants | What to Verify |
|---|---|---|
| Locale | `vi-VN`, `en-US` | Correct language and wording |
| Formatting | Comma/period, date/month | Values and guidance do not mislead |
| Viewport | Mobile, tablet, desktop | Messages are not clipped or obscured |
| Accessibility | Keyboard, screen reader | Errors are announced and properly associated |
| UI state | Inline, toast, modal | Consistent content and next action |
| Slow network | Delayed response | Stale errors are not shown after later success |

### 14.2. Avoiding Stale Error Messages

For example, a user submits a form, receives a validation error, corrects the data, and resubmits successfully. The old error message must clear or update accurately. Tests should inspect UI state after the subsequent submit, not just the first.

### 14.3. Preserving User Input on Errors

If the server rejects one field, should other valid fields be preserved? This must be defined in UX and requirements. Tests should verify entered data is not unintentionally wiped, especially in long forms.

## 15. Classifying and Reporting Test Results

An error report must separate trigger condition, expected result, actual result, and evidence.

### 15.1. Report Contents

- Test ID and build version.
- Environment, locale, and configuration.
- Preconditions and data used.
- Reproduction steps.
- Expected result.
- Actual result.
- Error code/status and message.
- Before/after data state.
- Correlation ID/trace ID.
- Redacted screenshots or logs.
- Reproduction frequency and observation limits.

### 15.2. Do Not Equate Test Status with Defect Severity

Test PASS/FAIL indicates whether criteria were met. Severity indicates defect impact. A test can FAIL due to a minor display bug or a critical payment bug. A test can PASS when the system rejects an ineligible transaction.

### 15.3. When to Report INCONCLUSIVE

Examples:

- API returns an error, yet the environment prohibits verifying persisted state.
- Logs are inaccessible and no alternative evidence exists.
- Provider times out, making it impossible to determine whether the transaction processed.
- UI does not render because the test runner disconnected.

Never force PASS or FAIL when evidence is insufficient. State clearly what remains unknown and the steps needed to conclude.

## 16. Anti-Patterns in Verifying Exceptions

| Anti-Pattern | Consequence | How to Improve |
|---|---|---|
| Checking only that an exception occurred | Catches unrelated technical errors | Verify expected type and code |
| Checking only HTTP 4xx | Unknown specific error or data state | Assert status, code, body, and postconditions |
| Character-by-character full message checks | Tests break on copy edits/localization | Verify code/key and semantic criteria |
| Catching any exception and ignoring it | False-PASS tests | Catch only expected types and assert clearly |
| Skipping valid-input tests | Always-rejecting logic can still PASS | Add positive tests |
| Looking only at UI | Misses wrong API or data state | Observe layers per risk |
| Logging all errors at ERROR | Alert noise hides real incidents | Assign severity by type and policy |
| Logging full requests/responses | Leaks PII, tokens, or secrets | Mask and log only needed fields |
| Ignoring side effects | Errors may still create transactions or records | Use negative assertions and state checks |
| Ignoring asynchrony | Misses delayed events or states | Wait on conditions with deadlines |
| Using one generic message for all errors | Users do not know how to proceed | Stable error codes and tailored guidance |
| Reporting errors without correlation IDs | Hard to trace across services | Link requests, logs, and traces |

## 17. Checklist for Designing Assertions and Observations

### Before Writing the Test

- [ ] Expected exception and trigger condition are identified.
- [ ] Expected result is grounded in requirements, policies, or contracts.
- [ ] Business rejections are distinguished from technical exceptions.
- [ ] Status, error code, and exception type to verify are identified.
- [ ] State and side effects that must remain unchanged are identified.
- [ ] Messages and locales to observe are identified.

### During Execution

- [ ] Assertions wrap only the target action.
- [ ] Async exceptions are properly awaited/returned.
- [ ] Specific types/codes are verified; overly broad catches are avoided.
- [ ] Valid-input cases are also verified.
- [ ] Responses and key postconditions are verified.
- [ ] Messages are verified to be clear and free of leaked info.
- [ ] Logs/traces carry correlation IDs without secrets.
- [ ] Negative assertions use an appropriate observation window.

### When Reporting

- [ ] PASS/FAIL/BLOCKED/INCONCLUSIVE classified accurately by evidence.
- [ ] Expected and actual recorded clearly.
- [ ] Redacted responses, states, and artifacts saved.
- [ ] No sensitive data written to reports.
- [ ] Limitations noted if any layer could not be observed.

## 18. Practice Exercises

### Exercise 1 — Failed Login, Yet Does the Test PASS?

**Scenario:** API returns 401 on wrong password. UI shows a generic message. No new session is created.

List the assertions required to conclude the wrong-password login test PASSES.

**Suggested Answer:**

- Status and error code match contract.
- Message matches locale without leaking account info or sensitive data.
- No new session or access token created.
- Account status conforms to policy.
- Logs/audits include correlation ID without logging password.
- No login-success side effects occurred.

### Exercise 2 — Overly Broad Exception Assertion

**Scenario:** A test asserts "the function must throw any exception" when quantity is 0. After a code edit, the function throws a `TypeError` from accessing an `undefined` property, and the test still PASSES.

Explain the problem and propose a better assertion.

**Suggested Answer:**

An overly broad assertion fails to distinguish an expected validation error from a technical defect. Assert `InvalidQuantityError` or error code `INVALID_QUANTITY` and field `quantity`, and add a test confirming valid quantity throws no exception.

### Exercise 3 — Checking Messages and Security

**Scenario:** During password reset, the system returns "Email does not exist" for unregistered addresses.

What risks should be considered? How can this be tested?

**Suggested Answer:**

The message may enable account enumeration. Confirm security policy regarding generic messages, verify response content does not distinguish existing vs. non-existing accounts if policy requires, and verify no unauthorized tokens or emails are sent and logs contain no sensitive data.

### Exercise 4 — API Error, Yet Data Changed

**Scenario:** A profile-update API returns 422 because `phone` is invalid, yet `address` was saved.

Identify the clarifying question and assertions needed.

**Suggested Answer:**

Determine whether the API requires atomic updates or permits partial updates. If the contract mandates atomicity, expected is that no fields change. Tests should compare before/after snapshots, status, error code, field errors, and audit records. If partial updates are allowed, verify exactly which fields updated and that the response describes that outcome.

## 19. Self-Check Questions

**Question 1.** Does an API returning 400 always make a test FAIL?  
**Answer:** No. If the test is verifying rejection of an invalid request and all expectations are met, the test can PASS.

**Question 2.** Why must you check exception type or error code?  
**Answer:** To distinguish expected exceptions from unrelated technical errors and avoid false positives.

**Question 3.** When should the entire exact wording of a message be checked?  
**Answer:** When exact phrasing is an approved requirement, such as legal or contractual copy; otherwise prefer stable codes/keys and semantic criteria.

**Question 4.** Does an `ERROR` log prove the system handled an error properly?  
**Answer:** No. You must verify business expectations, state, and evidence; severity reflects logging conventions only.

**Question 5.** Why are negative assertions needed after exceptions?  
**Answer:** To prove no erroneous side effects occurred, such as creating orders, charging, creating sessions, or making unauthorized data changes.

**Question 6.** What information can error messages leak?  
**Answer:** Stack traces, SQL, secrets, tokens, personal data, or account/resource existence when policy requires concealing it.

**Question 7.** When persisted state after an error cannot be observed, what should the verdict be?  
**Answer:** `INCONCLUSIVE` or `BLOCKED` depending on cause; state clearly which evidence layer is missing rather than claiming PASS.

## Key Takeaways

Expected exceptions are part of the behavior under test. When users enter invalid data, lack permissions, hit conflicts, or encounter dependency rejections, tests can PASS if the system returns the right error type, displays appropriate messages, maintains safe state, and creates no rule-breaking side effects.

Write targeted assertions: exception types, error codes, statuses, response structures, localized content, postconditions, and negative assertions. Observe UI, API, data, events, logs, metrics, and traces according to risk. Do not catch all exceptions, do not check only status codes, and do not let messages or logs leak secrets. When evidence is insufficient, report `INCONCLUSIVE` or `BLOCKED` and state limitations clearly. A trustworthy test result explains **which error was expected, how the system reacted, and which evidence confirms it**.
