# A Test Case Is a Focused Verification with a Clear Objective

A good test case does more than record a few steps for a tester to follow. It defines **a specific verification objective**, the required conditions, the data to use, the actions to perform, and the evidence/results that indicate whether the system meets or fails to meet the criterion. When the objective is unclear, the person executing it may follow the exact steps and still not know what they have just proven.

For example, the statement "log in and check that it works" does not specify which account, which state, which behavior needs to be verified, or what the expected result is. A case with a clearer objective is: **"Verify that an active account logs in successfully when provided with valid credentials."** This case can specify the test account, initial state, data, login steps, and expected result: a login session is created, the user reaches the appropriate page, and the identity/role is recognized accurately.

This lesson belongs to the **Test Cases and Suites** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. The content focuses on the meaning of a test case, how to define an objective, the boundaries between a test case and related concepts, the structure of a verification case, quality criteria, repeatability, independence, traceability, and how to maintain test cases across multiple changes.

## 1. Learning Outcomes

After this lesson, you can:

1. Explain why a test case is a verification with a clear objective.
2. Distinguish a test case from a test condition, test scenario, test procedure, test script, and test execution.
3. Write a test case objective that clearly expresses the behavior, attribute, or risk to be verified.
4. Identify preconditions, data, execution steps, expected results, postconditions, and evidence.
5. Evaluate a test case on clarity, focus, repeatability, independence, traceability, and diagnosability.
6. Choose an appropriate level of detail for manual or automated test cases.
7. Distinguish a test case specification from the result of a single execution.
8. Review, update, and organize test cases so that the suite retains its value as the product changes.

## 2. A Test Case Is a Focused Verification

A **test case** is a set of conditions, data, actions, and expected results defined to verify a specific objective for a product or system. A good test case clearly states:

- **What needs to be verified?** A behavior, rule, state, attribute, or risk.
- **Under what conditions?** Version, environment, role, initial state, and preconditions.
- **Using what data?** Input values, reference data, and related data.
- **How is it executed?** The steps, actions, or requests to send.
- **What is the right result?** An expected result that is grounded and observable.
- **What evidence is kept?** Actual result, response, state, logs, screenshots, or measurements.

A specific objective helps the tester focus on an answerable question. For example:

| Unclear Objective | Verifiable Objective |
|---|---|
| Test login | Verify that a user with an active account can log in with the correct password |
| Test shopping cart | Verify that the item quantity in the cart updates after the customer changes the quantity |
| Test authorization | Verify that customer A cannot view resources belonging to customer B |
| Test payment | Verify that a repeated success callback does not create an additional logical transaction |
| Test search | Verify that results only contain trips matching the entered origin station, destination station, and date |

A test case does not need to test the entire product. It needs to verify the exact objective defined within its scope.

### 2.1. Why Must the Objective Be Clear?

A clear objective helps to:

1. **Choose the right data:** data is created to expose the behavior under test.
2. **Choose the right expected result:** the executor knows which result to compare against.
3. **Avoid unnecessary assertions:** avoid checking details unrelated to the objective.
4. **Diagnose more easily:** when it fails, the team knows which condition the deviation is tied to.
5. **Trace effectively:** the test case can be linked to a requirement, acceptance criteria, or risk.
6. **Maintain easily:** when requirements change, the team can identify which cases need updates.
7. **Share knowledge:** others understand why the case exists and when it should be run.

If a test name only says "test screen A" or "test feature B", the reader does not yet know the verification objective. Name it after the behavior or rule being protected.

### 2.2. A Test Case Can Have Multiple Assertions

One main objective may require multiple related expected results. For example, the objective "verify successful login" may check:

- The API returns a success status according to the contract.
- A login session is created.
- The user identity is correct.
- The role is loaded accurately.
- The user is redirected to the appropriate page.

These assertions together prove one main objective. However, if the test case also starts checking password changes, account locking, profile updates, and logging out, it may have bundled multiple independent objectives and become difficult to diagnose.

A useful rule of thumb is **one primary verification objective per test case**, not a single assertion per test case.

## 3. Distinguishing Test Cases from Related Concepts

These terms often appear together but represent different levels of information.

| Concept | Question Answered | Example |
|---|---|---|
| **Test basis** | Which document/rule is testing based on? | Login requirements, API contract, account lockout policy |
| **Test condition** | Which aspect needs to be checked? | A locked account must not be allowed to log in |
| **Test scenario** | Which situation or usage flow is being considered? | A user logs in after multiple incorrect password attempts |
| **Test case** | What are the specific conditions, data, steps, and expected results? | LOCKED account, enter correct password, expected to be rejected |
| **Test procedure** | What is the sequence for executing one or more test cases? | Create account, set state, call API, check result |
| **Test script** | How are the steps/checks described or automated via code/tools? | Script sends a login request and asserts the response |
| **Test data** | What data is used for setup and execution? | User ID, account state, test password |
| **Test oracle** | What is the basis for knowing the right result? | Approved requirements and account lockout policy |
| **Test execution/run** | Under what conditions does a specific run take place? | Run TC-AUTH-004 on build 2.5.1 in staging |
| **Actual result** | What did the system actually return/achieve? | API returns 200 and creates a session |
| **Test result/status** | How is the run evaluated? | PASS, FAIL, BLOCKED, NOT RUN |

### 3.1. From Test Condition to Test Case

A test condition is usually at a general level. One condition may require multiple test cases to check different values or states.

Example condition: **"A locked account cannot log in."**

The following test cases can be designed:

- Account is locked, correct password entered.
- Account is locked, incorrect password entered.
- Account is locked, but an old token still exists.
- Account is unlocked, logging in again according to policy.

These cases do not necessarily need to be combined into a single test case because they check different conditions and risks.

### 3.2. A Test Scenario Is Not a Test Case

A scenario describes a flow at a high level, such as "Customer buys a ticket from searching trips to receiving the ticket." To turn it into an executable test case, it is necessary to specify:

- Account and permissions.
- Train trip, seat, departure date, and price.
- Initial seat state.
- Payment method.
- Execution steps.
- Expected results across booking, payment, and ticket.

One scenario can be expanded into multiple test cases for success, rejection, timeout, cancellation, and retry.

### 3.3. A Test Case and a Test Execution Are Two Different Things

A test case is the specification of the objective and verification method; a test execution is a specific run. The same test case can be executed multiple times across different builds or environments.

For example:

| Attribute | Test Case Specification | Run 1 | Run 2 |
|---|---|---|---|
| Test ID | TC-AUTH-001 | TC-AUTH-001 | TC-AUTH-001 |
| Build | Not fixed in specification | 2.5.0 | 2.5.1 |
| Environment | Appropriate environment | Staging-A | Staging-B |
| Expected | Login succeeds, session created for correct user | Unchanged | Unchanged |
| Actual | None before running | Correct | API returns wrong role |
| Status | Not executed | PASS | FAIL |

Do not overwrite the actual result of a previous run when re-running. Execution history helps track which build introduced a defect, in which environment, and whether a fix has been confirmed.

## 4. Structure of a Test Case

Test case templates may vary across tools and organizations. The fields below are usually sufficient to describe an executable and evaluable case.

| Field | Purpose | Example |
|---|---|---|
| **Test ID** | Unique, stable identifier | TC-AUTH-001 |
| **Title** | States the behavior to be verified | Successful login with an active account |
| **Objective** | Explains the primary goal | Verify valid credentials create a session for the right user |
| **Requirement/Risk ID** | Traces back to test basis | REQ-AUTH-01, RISK-AUTH-02 |
| **Priority** | Determines ordering by risk | High |
| **Preconditions** | Required state before running | Account is ACTIVE, not locked |
| **Environment/build** | Technical conditions | Build 2.5.1, staging, API v2 |
| **Test data** | Specific input values | Test username, test password |
| **Steps/actions** | Actions or requests | Send login request |
| **Expected result** | Result to achieve | Success response, session belongs to the right user |
| **Postconditions/cleanup** | Post-run state and data cleanup | Revoke test session |
| **Evidence** | Evidence to retain | Request/response, timestamp, secret-masked logs |
| **Automation/manual** | Intended execution method if management is needed | API automation |
| **Owner/tag** | Maintainer person/team and categorization | Authentication team, smoke |

Not every project needs every field for every test. An exploratory case may use a session charter instead of fixed step-by-step instructions; an automated unit test may inherit the environment from the pipeline. However, the objective, expected result, and traceability still need to be clear.

### 4.1. Test ID and Test Case Name

A Test ID should be stable and independent of the test's position in a reorderable list. A structure like this can be used:

~~~text
TC-<DOMAIN>-<SEQUENCE>

TC-AUTH-001
TC-ORDER-014
TC-PAY-008
~~~

The test name should state **the condition and behavior**, for example:

- "ACTIVE account logs in successfully with correct password."
- "LOCKED account is rejected even when password is correct."
- "Retry with same idempotency key does not create a second transaction."

Avoid vague names like "Login test 1", "New test case", or "Check screen".

### 4.2. Preconditions

Preconditions describe the state that must exist before executing the case:

- Account and role have been created.
- Business data is in a specific state.
- Dependent services are available.
- Build/configuration is correct.
- Time, locale, or feature flags have been set.

Preconditions need to be **verifiable and reproducible**. If you write "valid data" without describing the data or how to create it, others cannot tell whether the state is right.

Do not pre-stage the very outcome the test needs to prove. If the objective is to check that a locked account rejects login, the precondition can set the LOCKED state; the expected result is what checks the rejection behavior. You cannot simply observe an already locked state before the test and conclude that login functionality has been verified.

### 4.3. Test Data

Test data needs to:

- Align with the objective.
- Have specific values or clear generation rules.
- Include valid/invalid equivalence classes and boundaries when relevant.
- Be reproducible or able to be seeded/reset.
- Avoid using real personal/secret data outside allowed policy.
- Be isolated when tests run in parallel.

For example, to verify that customer A cannot view customer B's orders, two independent accounts, two orders with distinct IDs, and corresponding tokens are needed. Using only a single admin account is not enough to test permission boundaries between customers.

### 4.4. Steps/Actions

Steps should describe actions specifically enough for someone else to execute:

1. Set up the initial state.
2. Perform the action or send the request.
3. Observe the response.
4. Check related state/impacts.
5. Clean up data if needed.

For APIs, specify method, endpoint, important headers, body, or data references. For UI, state the screen, fields, actions, and observation points. Avoid writing too many irrelevant details that make the test hard to maintain, while not omitting information that affects the outcome.

### 4.5. Expected Result

The expected result must answer precisely what the system needs to do:

- Which status code and schema?
- Which values, units, and formats?
- Which state is created or preserved?
- What message does the user see?
- Which side effects must occur or must not occur?
- Are there any time limits or tolerances?

Do not write "works normally", "displays correctly", or "no errors" without defining what correct means. Expected results must be based on a reliable test oracle such as approved requirements, API contracts, business rules, invariants, or independent calculations.

### 4.6. Postconditions and Cleanup

Postconditions describe the state after the case completes. Cleanup describes how to clean up data or return the environment to a reusable state.

For example:

- Test session is revoked.
- Sandbox booking is cancelled or marked as test.
- Temporary data is deleted according to procedure.
- No real transactions or notifications to real users are left behind.

Cleanup must not destroy evidence needed for investigation. If data needs to be preserved after a test fails, save the ID and state before cleaning up according to policy.

## 5. Defining the Verification Objective

A good objective usually describes **condition → action → behavior/attribute to confirm**. Objectives can originate from requirements, acceptance criteria, defects, risks, standards, or a domain invariant.

### 5.1. Objective Structure

You can use the template:

> Verify that **[subject/system]**, when **[condition or data]**, performs **[action]** and produces **[expected result/behavior]**.

For example:

- Verify that a locked account does not create a new login session even if the user enters the correct password.
- Verify that a paid order is not charged a second time when the callback is sent repeatedly.
- Verify that a quantity field from 1 to 99 is accepted, while values outside the range are rejected per contract.
- Verify that when the notification service is temporarily unavailable, a confirmed booking retains its valid state and the notification is handled according to policy.

### 5.2. Objectives Must Tie to the Test Basis

Objectives should not originate solely from the tester's assumptions. Record the source:

| Source | How to Form the Objective |
|---|---|
| Requirement | Verify the described behavior |
| Acceptance criteria | Check specific acceptance conditions |
| Business rule | Check calculation/permission/state rules |
| Risk | Check situations with significant consequences |
| Defect/incident | Prevent a previously encountered bug from recurring |
| API contract | Check structure, status, schema, and semantics |
| Quality attribute | Measure or observe quality characteristics |

If sources conflict or are unclear, log questions and clarify before finalizing expected results. Do not pick a rule that seems reasonable and use it as the oracle on your own.

### 5.3. Overly Broad vs. Overly Narrow Objectives

**Too broad:** "Test the entire checkout." This objective could encompass login, address, promo codes, inventory, payment, refunds, and notifications. Such a test makes it difficult to determine scope and root cause when it fails.

**Too narrow:** "Check if the green button is displayed." If the actual requirement is that the customer can complete payment, only checking the button color provides no evidence for the business objective.

Scope each case around one meaningful behavior or attribute. A case may contain multiple steps and related assertions, but it should not bundle independent objectives just because they appear on the same screen.

## 6. Characteristics of a Quality Test Case

### 6.1. Clear

Executors understand the objective, data, steps, and expected results without having to guess. Names and descriptions are unambiguous.

### 6.2. Grounded

The test case links to an authoritative test basis or risk. The expected result has a defined oracle, not personal opinion.

### 6.3. Focused

The case has one primary objective. Assertions relate to that objective and do not check unrelated behaviors.

### 6.4. Repeatable

When re-run under equivalent conditions, the test yields explainable results and does not depend on leftover data or unintended execution order.

### 6.5. Independent

The test does not depend on the outcome of another test, unless a state sequence is an intentional part of a scenario. Setup and cleanup are controlled.

### 6.6. Observable and Diagnosable

The test has sufficient observation points to determine pass/fail and support investigation: responses, state, logs, traces, messages, or measurements.

### 6.7. Maintainable

The test does not depend excessively on volatile details outside the objective. When requirements change, affected cases can be identified via traceability.

### 6.8. Traceable

The test links to requirements, risks, defects, features, or quality criteria. Readers know why the case exists and what part is protected.

### 6.9. Effective

The data and assertions are capable of distinguishing correct behavior from plausible faulty implementations. The test does not just exercise the happy path.

## 7. One Objective – Multiple Observation Angles

To verify an objective, you must identify observations that genuinely prove the behavior.

Example objective: **"Customer A cannot view customer B's orders."**

Related expected results:

- A request using A's token to B's resource is rejected per contract.
- The response does not contain B's sensitive data.
- No data modifications or side effects occur.
- An audit event is logged as required if specified by the system.

Checking only that the UI does not display B's order is insufficient; the backend might still return the data if the API is called directly. Conversely, checking only that the API rejects the call does not evaluate whether the UI accidentally displays cached data if that is an in-scope risk.

### 7.1. Distinguishing Mandatory Assertions from Supporting Information

**Mandatory assertions** are the conditions that decide whether the objective passes or fails. **Supporting information** aids investigation or provides context, but is not necessarily a pass condition.

For example:

| Observation | Role |
|---|---|
| API returns 403 per contract | Primary assertion |
| Response does not contain B's email/address | Security assertion |
| Correlation ID is written to logs | Evidence/observation per logging requirements |
| Request timestamp | Run metadata |
| Execution time | Assertion if performance criteria exist; otherwise metadata |

Do not turn every piece of metadata into an assertion. If a test fails solely because of a timestamp or an unspecified display order, the test may generate false failures.

### 7.2. Checking Both What Must Happen and What Must Not Happen

A test case may need to check:

- **Positive outcome:** a session is created for the right user.
- **Negative outcome:** no session is created when the account is locked.
- **No side effect:** no unintended transactions or data changes are created.

"Must not happen" conditions are critical in permissions, payments, data deletion, and transactions. Reliable observation mechanisms are needed to prove them, such as checking transaction counts or data state after the action.

## 8. Writing Test Cases in Common Formats

### 8.1. Manual Step-by-Step Test Case

Suitable when specific actions need to be described or executed by a human:

| Step | Action | Expected result |
|---:|---|---|
| 1 | Open the login page | Login page is displayed |
| 2 | Enter username/password of the ACTIVE account | Data is entered into the respective fields |
| 3 | Select Log in | Request is sent |
| 4 | Observe the result | User is logged in, session belongs to the right account |

### 8.2. Given–When–Then

This format describes context, action, and outcome in business-oriented language:

~~~gherkin
Feature: Login

  Scenario: Active account logs in successfully
    Given the test account has status ACTIVE
    And credentials are valid
    When the user submits a login request
    Then the system authenticates successfully
    And creates a session for the right account
    And returns user information per contract
~~~

Given–When–Then does not replace specifying data, environment, and oracle. It is a clear way to express a test case/scenario, especially useful when product, BA, developer, and tester review together.

### 8.3. Parameterized Data-Driven Test Case

When the same objective is checked with multiple datasets, a table can be used:

| Account state | Credential | Expected |
|---|---|---|
| ACTIVE | Correct | Login succeeds |
| ACTIVE | Wrong | Rejected per contract |
| LOCKED | Correct | Rejected |
| DISABLED | Correct | Rejected |

Each row can become a separate execution or a data row in a parameterized test. If expected results differ in messages, states, or side effects, document them fully rather than just using a pass/fail label.

### 8.4. Exploratory Test Charter

Not every verification can be pre-written into fixed steps. For exploratory testing, a charter can be used:

~~~text
Objective: Explore how checkout behaves under unstable network connections.
Scope: From order confirmation until receiving payment results.
Risks: Timeout, retry, duplicate callbacks, inconsistent state.
Duration: 45 minutes.
Evidence: Steps, data, timestamps, observations, and hypotheses.
~~~

A charter still has an objective and scope. It differs from a detailed manual test case in that the tester has the freedom to adapt the exploration path based on observations.

## 9. Complete Example: Verifying a Locked Account

Assume an approved requirement:

**REQ-AUTH-07:** An account with status LOCKED must not create a new login session, even when the user enters the correct password. The API returns a business error per contract and does not disclose authentication details.

### 9.1. Defining the Objective

**Objective:** Verify that the system refuses to create a new session for a LOCKED account when credentials are correct.

**Risk:** A locked account can still access protected data.

**Test condition:** LOCKED state + correct password.

**Oracle:** REQ-AUTH-07 and approved API contract.

### 9.2. Test Case

| Field | Content |
|---|---|
| Test ID | TC-AUTH-007 |
| Title | Reject login when account is LOCKED despite correct password |
| Objective | Verify a LOCKED account does not create a session |
| Requirement/Risk | REQ-AUTH-07 / RISK-AUTH-03 |
| Priority | High |
| Preconditions | Test account exists, status LOCKED; no valid session yet; auth API available |
| Environment | Specified build, staging, recorded API version |
| Test data | Test username; correct password stored securely in test secrets |
| Steps | 1. Verify account has status LOCKED. 2. Send login request with correct credentials. 3. Check response and session state. |
| Expected | API returns error per contract; no access/refresh token issued; no new session created; response does not disclose password or secret data |
| Postconditions | Account remains LOCKED; no new session; fixture reset if needed |
| Evidence | Secret-masked request/response, test account ID, timestamp, correlation ID, and session state |

### 9.3. Why Is This a Test Case with a Clear Objective?

- Tests only one primary rule: a LOCKED account cannot log in.
- Data has specific conditions: LOCKED state and correct password.
- Expected result is derived from the requirement and contract.
- Both the response and the session side effect can be observed.
- Reproducible via a fixture with a known state.
- Has requirement/risk links to show why the case needs to exist.

Cases for wrong password, DISABLED account, old tokens, or unlocking are complementary test cases; there is no need to cram them all into TC-AUTH-007.

## 10. Examples of Poor Test Cases and How to Improve Them

### 10.1. Overly Vague Case

**Original version:**

> Test login. Enter info and see if it works.

Problems:

- Account and state are unspecified.
- Unclear whether credentials are valid or invalid.
- No specific steps or expected results.
- Unknown basis for determining pass.
- Cannot be reproduced if results vary.

**Improved version:**

> Verify an ACTIVE account logs in successfully with valid credentials; expected result is a success response per contract, a session created for the right user, and the role recognized accurately.

### 10.2. Case with Multiple Unrelated Objectives

**Original version:**

> Log in, change password, update email, book ticket, pay, cancel ticket, and log out.

Problem: when it fails, it is unclear which step and objective went wrong; data and state depend on many operations; execution and maintenance costs are high.

**How to improve:** split into separate test cases for the objectives of login, password change, email update, ticket booking, payment, cancellation, and logout. An E2E scenario can be kept for the overall journey if the objective is to test the cross-system flow.

### 10.3. Non-Evaluative Expected Result

**Original version:**

> Total amount displays accurately.

**Improvement:**

> With goods total 800,000 VND, shipping fee 30,000 VND, and promo code SAVE10 rule giving 10% off goods total up to 100,000 VND, expected discount is 80,000 VND and total is 750,000 VND.

The numbers must match the approved test basis. Explicit values help the executor know which fields and values to compare.

### 10.4. Order-Dependent Test

**Original version:**

> Run create order test first, then run cancel order test. No instructions on how to set up the order.

If the create order test is skipped or fails, the cancel order test may lack data to run. The outcome depends unintentionally on execution order.

**Improvement:** each test sets up its own required fixtures or explicitly declares dependencies in an intentional scenario. If the cancel case needs an existing order, setup can create the order via a dedicated API/fixture instead of relying on another test having run.

## 11. Size and Boundaries of a Test Case

A test case that is too large is hard to diagnose; a test case that is too small can produce massive counts without adding value.

### 11.1. When to Split?

Split when:

- Branches have significantly different expected results.
- Conditions can fail independently.
- Each branch protects a different risk or requirement.
- One case has too many preconditions and side effects.
- On failure, it is difficult to isolate which step/condition caused the deviation.

For example, "payment succeeds" and "payment rejected" should be separate cases because their final states and side effects differ.

### 11.2. When to Keep Together?

Can keep together when:

- Multiple assertions serve the same objective.
- Steps form an indivisible transaction/flow with a single meaning.
- End-to-end state across a scenario needs checking.
- Splitting would lose context or complicate setup without improving diagnosability.

For example, a duplicate payment callback test needs to send the same event twice and then check the final transaction count and ticket count. This is one idempotency objective, despite having multiple steps.

### 11.3. Primary Objective and Related Assertions

You can apply the rule:

- One test case has one primary objective.
- Every assertion must help prove the objective or check direct side effects.
- If an assertion can fail independently due to a different requirement, consider splitting.
- If an auxiliary step merely provides data to reach the objective, there is no need to make it a separate objective.

## 12. Independence, Repeatability, and Determinism

### 12.1. Independence from Other Tests

A test should be able to run on its own:

- Creates or prepares its own data.
- Does not rely on a prior test leaving state behind.
- Does not delete another test's data.
- Has clear cleanup or isolated fixtures.
- Can run in parallel if data and resources do not conflict.

A test with explicit dependencies can still be valid if it is a multi-step scenario. In that case, describe the dependencies and how to run it as a unit.

### 12.2. Repeatability

A case is repeatable when:

- Version and environment are specified.
- Data and initial state can be recreated.
- Time, randomness, and dependencies are controlled when relevant.
- Expected results do not change arbitrarily.
- Evidence from each run is stored separately.

Not every test requires byte-for-byte identical actual results. For probabilistic or measurement-based outcomes, expected results can be ranges, invariants, or approved statistical thresholds.

### 12.3. Determinism and Flaky Tests

A test may be flaky due to timing, shared data, environment, network, or overly strict assertions. When results are unstable:

1. Record run history, builds, and environments.
2. Identify conditions causing results to change.
3. Check setup/cleanup, data, clock, and dependencies.
4. Fix the root cause in the test or product.
5. Re-run under equivalent conditions and confirm stability.

Do not add infinite retries to mask unstable results. If temporary quarantine is needed, there must be an owner, reason, review deadline, and documented masked risk.

## 13. Choosing Data So the Objective Is Truly Verified

Good data is not merely valid; it must be capable of exposing differences between correct behavior and faulty implementations.

### 13.1. Representative Data

Representative data helps verify typical behavior. For example, for an address change feature, use a valid address with all fields according to contract.

### 13.2. Boundary Data

Boundary data tests limits and operators. If valid quantities are 1 to 99, choose values 0, 1, 2, 98, 99, and 100 according to the objective.

### 13.3. Discriminating Data

Choose data such that correct and faulty implementations yield different results.

For example, if the objective is to verify that shipping fees are not discounted, use a positive shipping fee. If the shipping fee is 0, the right formula and a wrong formula may return the same result, causing the test to miss the defect.

### 13.4. State and Permission Data

For authorization tests, data must have at least two distinct actors and resources. For state transitions, the initial state must be verified. For retry/idempotency, a stable key and a way to observe the logical transaction count are needed.

### 13.5. Protecting Data

- Use test accounts and synthetic/anonymized data.
- Do not record passwords, tokens, or secrets in test cases/reports.
- Do not use real cards or transactions outside allowed environments and policies.
- Clean up data per procedure while retaining evidence needed for investigation.

## 14. Manual vs. Automated Test Cases

A test case can be executed manually or automatically. The objective and oracle must remain clear regardless of execution method.

### 14.1. When Manual Testing Is Appropriate

- Need to observe usability, comprehension, and user feedback.
- New features with many unknowns.
- Exploratory testing where the tester adapts direction.
- Environment/data is not yet stable enough for reliable automation.
- Results require expert evaluation against qualitative criteria.

### 14.2. When Automation Is Appropriate

- Tests repeated frequently in CI/CD.
- Expected results are clear and assertable.
- Data/environment can be set up and reset.
- Behavior is stable with high regression value.
- Cost of automation and maintenance is lower than long-term benefits.

### 14.3. Not Every Test Case Needs a Script

A test case can be stored in descriptive form and executed manually. If automated, the script is the execution mechanism of the test case, not the verification objective itself.

Example:

~~~python
def test_locked_account_cannot_create_session(client, locked_account):
    response = client.post(
        "/api/login",
        json={
            "username": locked_account.username,
            "password": locked_account.test_password,
        },
    )

    assert response.status_code == 403
    assert "access_token" not in response.json()
    assert not session_exists_for(locked_account.id)
~~~

This is an illustrative example; actual status codes and contracts must follow the system specification. The `locked_account` fixture must create the LOCKED state and a safe test password; the final assertion must use a reliable observation point.

## 15. Test Case Traceability and Suite Organization

Test cases need to be linked to why they exist and the scope they protect.

### 15.1. Bidirectional Traceability

Example matrix:

| Requirement/Risk | Test ID | Objective | Execution |
|---|---|---|---|
| REQ-AUTH-01 | TC-AUTH-001 | ACTIVE account logs in successfully | Not run |
| REQ-AUTH-07 | TC-AUTH-007 | LOCKED account does not create session | Not run |
| RISK-AUTH-03 | TC-AUTH-009 | Customer A cannot view B's resources | Not run |

**Forward traceability:** from a requirement/risk, locate the corresponding test cases. **Backward traceability:** from a test case, identify which requirement/risk it protects.

A requirement having a linked test does not mean it is verified. You need to know which build the test ran on, the result, and whether conditions were valid.

### 15.2. Test Case Management Attributes

Test cases can be organized and filtered by:

- Module/feature.
- Test level: component, integration, system, acceptance.
- Test type: functional, performance, security, usability...
- Priority/risk.
- Manual/automated.
- Smoke, sanity, regression, critical.
- Owner, status, and expected execution duration.
- Related requirement, defect, or release.

Tags should reflect actual objectives. Do not tag every test as smoke just because you want them to run in the first pipeline stage.

### 15.3. Distinguishing Test Case Status from Execution Status

**Test case specification status** may be Draft, In Review, Approved, Deprecated. **Single execution status** may be PASS, FAIL, BLOCKED, NOT RUN, or INCONCLUSIVE.

Do not change specification status to "PASS" after running. A test case can be Approved while the current run is FAIL; or a test case remains valid even if not yet executed on a new build.

## 16. Reviewing Test Case Quality

Before placing a test case into a suite, review it against these criteria:

| Criterion | Question |
|---|---|
| Objective | Does it clearly state what needs to be proven? |
| Basis | Does it include requirement/risk/test basis and version? |
| Scope | Does it have one primary objective and reasonable boundaries? |
| Preconditions | Can the initial state be set up and verified? |
| Data | Is it specific, safe, representative, and able to discriminate behavior? |
| Steps | Can someone else execute them without guessing? |
| Expected | Are values/states/tolerances clear with a reliable oracle? |
| Observation | Are there enough check points to determine the result? |
| Postconditions | Are side effects and cleanup described? |
| Repeatability | Does it depend on timing, randomness, or shared data? |
| Diagnosability | On failure, can the failing step and deviation be identified? |
| Maintainability | When requirements change, is it clear which tests need updating? |

### 16.1. Signs a Test Case Needs Rewriting

- The name fails to state the objective.
- Expected results use "correct", "normal", "as expected" without explanation.
- Missing preconditions or specific data.
- One test contains multiple independent objectives.
- The test depends on another test without declaring it.
- Expected results copy actual behavior or product logic.
- Missing requirement/risk links.
- Insufficient evidence to reproduce.
- Assertions check unspecified, frequently changing details.

### 16.2. Reviewing Does Not Mean Making Tests Longer

The goal is sufficient information to execute and evaluate, not recording every mouse click or every technical detail. For experienced practitioners, an API case can be concise if contracts, fixtures, and helpers are well defined. For business users, steps need to be described closer to task language.

## 17. Maintaining Test Cases as the Product Changes

Test cases need updating when the test basis, UI, data, contracts, or risks change.

### 17.1. When to Update?

- Requirements/acceptance criteria change.
- API or schema changes.
- Roles, permissions, or business states change.
- UI changes render execution steps inaccurate.
- Defects/incidents show the test lacked detection power.
- Environment, platform, or dependencies change.
- Expected result/oracle is no longer the right version.
- Tests become flaky or hard to reproduce.

### 17.2. Maintenance Decisions

| Decision | When to Use |
|---|---|
| Keep | Objective and basis remain valid, test is stable |
| Update | Objective remains valid, but data, steps, expected result, or environment changed |
| Add | New requirements/risks/branches are not yet covered |
| Split | A case contains multiple independent objectives |
| Merge | Cases share duplicate objectives and provide no distinct coverage value |
| Retire | Feature or requirement is no longer active, test no longer adds value |
| Quarantine | Flaky test under investigation, with owner and resolution deadline |

Do not delete a test simply because it fails after a change. First verify expected results and the test basis, then classify whether it is a product defect, outdated test, faulty script, or invalid environment.

### 17.3. Example When Rules Change

Old requirement: account is locked after 5 wrong login attempts. New requirement: lockout threshold varies by security policy and account type.

Tasks required:

1. Confirm the new rules and account groups.
2. Update the test basis and expected results.
3. Review tests for attempts N-1, N, and N+1.
4. Check lock state, messages, and unlocking mechanisms.
5. Update fixtures and test automation.
6. Run appropriate confirmation/regression suites and record separate executions.

Do not merely change the number in one test while ignoring tests for state, messages, audit, and permissions.

## 18. Practice Exercises

### Exercise 1 – Writing Clear Objectives

Rewrite the objective "Test ticket booking feature" into three separate verification objectives.

**Hint:** verify a customer can hold an available seat; verify only one booking can confirm the same seat/trip; verify successful payment creates exactly one ticket for the right customer.

### Exercise 2 – Distinguishing Scenario and Test Case

Is "User changes password" a scenario or a test case? List the information needed to create a test case for the case where the current password is wrong.

**Hint:** This is a high-level scenario. You need account state, session, wrong current password data, policy-compliant new password, steps to send the request, and expected result: rejected, credentials unchanged, message per contract.

### Exercise 3 – Evaluating Boundaries

A test case has the objective "payment succeeds" but also includes refunds, updating email, and changing password. How should this be handled?

**Answer:** Split independent objectives into separate test cases; an E2E purchase scenario can be kept to check the overall journey if that is a separate objective.

### Exercise 4 – Spotting Vague Expected Results

A test records the expected result "system handles correctly when account is locked." Write a more specific expected result.

**Hint:** API returns error per contract; no access/refresh token issued; no session created; account stays LOCKED; response does not disclose credentials. The exact error code must come from the approved contract.

### Exercise 5 – Choosing Discriminating Data

The objective is to verify that shipping fees are not discounted by promo code SAVE10. Why should a positive shipping fee be chosen instead of 0?

**Answer:** When the fee is 0, the right formula (discounting goods only) and a wrong formula (discounting goods plus shipping) can yield the same result. A positive fee distinguishes the two implementations.

### Exercise 6 – Independence and Repeatability

The cancel order test only runs after the create order test. State two ways to organize this to reduce unintended dependencies.

**Hint:** Have the cancel test create its own order fixture in the required state; or explicitly declare a multi-step scenario executed as a single unit with controlled setup and cleanup.

### Exercise 7 – Distinguishing Test Case and Execution

An Approved test case passed on build 2.5.0 but failed on build 2.5.1. Should a new test case be created?

**Answer:** Not necessarily. Keep the same test case if the objective and test basis have not changed; create a separate execution record for build 2.5.1, record actual results, evidence, and log a defect if the deviation belongs to the product.

### Exercise 8 – Reviewing a Test Case

Test:

> Open account page, check information is right.

Identify at least five pieces of missing information.

**Hint:** account/role, initial state, specific data fields, expected source, execution steps, build/environment, access permissions, actual/evidence, and primary objective (e.g., displaying the verified email accurately).

## 19. Checklist for Creating a Focused Test Case

- [ ] Test name describes the behavior or attribute to verify.
- [ ] Primary objective can be stated in one specific sentence.
- [ ] Requirement/risk/test basis and applicable version are present.
- [ ] Scope and assertions relate to the same objective.
- [ ] Preconditions can be set up and verified.
- [ ] Data is specific, safe, and sufficient to discriminate behavior.
- [ ] Execution steps are clear, not relying on hidden assumptions.
- [ ] Expected result has clear values/states/tolerances and a reliable oracle.
- [ ] Observation points exist for results and important side effects.
- [ ] Postconditions and cleanup are described when needed.
- [ ] Can run independently or dependencies are explicitly declared.
- [ ] Repeatable under equivalent conditions.
- [ ] Evidence is available to diagnose failures.
- [ ] Appropriate owner/tags and execution management exist.
- [ ] Reviewed for clarity, focus, traceability, and maintainability.

## 20. Key Takeaways

**A test case is a verification with a clear objective.** It defines what needs to be proven, initial conditions, data, actions, expected results, and evidence. A test case is not merely a list of clicks, a high-level scenario, or a single run.

A quality test case needs to be clear, grounded, focused, independent, repeatable, observable, diagnosable, and traceable. One primary objective may require multiple related assertions; if a case holds multiple independent objectives, consider splitting it for clarity and maintainability.

Write expected results from a reliable test oracle, choose data capable of distinguishing right/wrong behavior, and keep the test case specification separate from execution history. When the product changes, review the test basis, data, steps, expected results, and risks to decide whether to keep, update, add, split, merge, or retire. A valuable test suite is one that verifies the right objectives and produces explainable evidence.
