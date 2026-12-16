# Bug Report Titles Describe Observed Behavior

## Learning Objectives

After this lesson, learners can:

1. Explain the role of a defect title in searching, triaging, prioritizing, and coordinating bug resolution.
2. Write concise titles with enough context for readers to recognize the incorrect behavior.
3. Distinguish observed behavior from root-cause hypotheses and proposed solutions.
4. State key conditions, objects, or actions in the title without turning it into full reproduction steps.
5. Select an appropriate level of detail based on bug type, platform, role, data, and impact scope.
6. Identify titles that are vague, overly long, judgmental, duplicate, or contain sensitive information.
7. Improve defect titles by moving from generic descriptions to specific, searchable, and verifiable ones.

## 1. Why Are Defect Titles Important?

The title is the first thing readers see in defect lists, search results, notifications, or work tracking boards. Recipients often use the title to decide whether to open the report, which area the issue belongs to, whether it duplicates a known issue, or which team to route it to.

A good title helps readers quickly understand:

- What behavior is occurring?
- Which object or feature is affected?
- Which key condition causes the bug to appear?
- How does the observed result differ from expectations?

Examples:

- Vague: "Ordering fails".
- Better: "Placing an order with sufficient stock returns OUT_OF_STOCK error".

The second title states the action, condition, and observed result. Readers can immediately tell which area to examine without opening the entire report.

A title does not need to recount every reproduction step, explain the entire cause, or propose a fix. Those details belong in dedicated fields of the defect report. The title must do one job well: briefly identify the observed incorrect behavior.

## 2. Titles Describe Observations, Not Cause Speculation

When discovering a defect, testers often have a hypothesis about the cause. However, what was observed and the root cause are two different kinds of information.

For example, a test sends an order creation request and receives HTTP 500. The tester may suspect a database timeout, but without logs or traces proving it, the title should not claim the database caused the failure.

| Information Type | Example | Where Should It Go? |
| --- | --- | --- |
| Observed behavior | Order creation API returns HTTP 500 when stock is sufficient | Title and Actual Result |
| Expectation | API must create the order and return HTTP 201 | Expected Result |
| Reproduction conditions | Product ACTIVE, stock 5, order quantity 2 | Preconditions and Steps |
| Hypothesis | Error may occur when querying Inventory Service | Investigation notes, with confidence level |
| Confirmed cause | Inventory query uses wrong field name after migration | Root Cause after evidence |
| Solution | Fix field mapping and add migration test | Fix plan or implementation notes |

### 2.1. Do Not Turn Hypotheses into Facts

A title like "Database fails during order creation" can be wrong if the actual cause is gateway misrouting. If the title simply states "Order creation API returns HTTP 500 when stock is sufficient", it remains accurate even if the cause is later identified in the database, gateway, or application logic.

A helpful rule:

**The title states what was seen; investigation states what is suspected; root cause is recorded only once backed by evidence.**

### 2.2. Avoid Blaming an Individual or Team

Do not use titles such as:

- "Developer built the API wrong".
- "QA misconfigured the environment".
- "Backend team broke checkout flow".

These statements are accusatory and do not help reproduce the issue. Describe behavior, conditions, and results instead.

## 3. Structure of an Understandable Defect Title

No single template fits every organization. A commonly useful structure is:

**[Object or condition] + [action] + [observed result]**

Examples:

- "VIEWER account can access administrative report".
- "Paid order still transitions to CANCELLED status".
- "Searching accented keywords returns an empty list".
- "Login session remains valid after expiration time".

You can also use the form:

**When [condition], [object] [actual behavior] instead of [key expectation].**

Example:

"When stock equals 0, the ordering API still creates an order instead of rejecting the request."

This title is helpful because it describes the condition, incorrect behavior, and key comparison. However, if the title becomes long, shorten the expectation part and leave details in Expected Result.

### 3.1. Elements That Can Be Included

| Element | When Needed | Example |
| --- | --- | --- |
| Object | When there are multiple roles or resource types | VIEWER account, paid order |
| Condition | When the bug appears only in a specific state | When stock equals 0 |
| Action | So readers recognize the operation | Log in, place order, download report |
| Observed result | The most important element | Returns HTTP 500, creates duplicate order, allows access |
| Platform or context | When the bug occurs only on one environment/device | On Safari in private browsing mode |
| Data scope | When it distinguishes affected data types | With addresses containing Vietnamese characters |

Do not include every element in every title. Keep only details that distinguish this bug from similar ones.

## 4. From Generic Titles to Valuable Titles

### 4.1. Examples: Functional Bugs

| Weak Title | Problem | Better Title |
| --- | --- | --- |
| "Ordering error" | Unclear condition and result | "Placing order with sufficient stock returns OUT_OF_STOCK error" |
| "Cannot cancel" | Unclear object and status | "PENDING_PAYMENT order does not transition to CANCELLED when customer confirms cancel" |
| "Wrong total" | No context | "Order with two items calculates total 20,000 VND higher than expected" |
| "Search broken" | Does not describe result | "Searching SKU-100 returns empty list even though product is ACTIVE" |

### 4.2. Examples: Authorization and Security

| Weak Title | Better Title |
| --- | --- |
| "User permission bug" | "VIEWER account can access admin report API" |
| "Security bug" | "Unauthorized request can download another customer's invoice file" |
| "Admin page error" | "EDITOR account receives HTTP 200 when calling ADMIN-only endpoint" |

For security bugs, avoid putting tokens, passwords, personal data, or secrets in the title. State only the role, resource, and incorrect behavior at an identifiable level.

### 4.3. Examples: UI and Usability

| Weak Title | Better Title |
| --- | --- |
| "Button broken" | "Confirm button stays disabled after user edits shipping address" |
| "UI misaligned" | "Total label overlaps checkout button at 320 px screen width" |
| "Blank screen" | "Order detail page renders blank after opening email link in Safari" |

### 4.4. Examples: Performance and Reliability

| Weak Title | Better Title |
| --- | --- |
| "App slow" | "Order lookup API p95 exceeds 3 seconds at 200 requests/second load" |
| "Memory leak" | "Process memory grows continuously during 30-minute load run" |
| "Service down" | "Order Service remains unavailable after Inventory Service recovers" |

If measurements are insufficient to conclude "memory leak", describe the phenomenon of continuously growing memory. "Memory leak" is a technical hypothesis until confirmed.

### 4.5. Examples: Data and Integration

| Weak Title | Better Title |
| --- | --- |
| "Import failed" | "CSV import rejects rows with Vietnamese characters in address column" |
| "Webhook wrong" | "OrderPaid webhook is sent twice for the same orderId" |
| "Wrong email" | "Order confirmation email displays wrong total when coupon is applied" |

## 5. Choosing the Right Level of Detail

Titles that are too short often lack context. Titles that are too long are hard to scan in lists and duplicate description content.

### 5.1. Which Details Are Worth Keeping?

Keep a detail if it helps:

- Distinguish the bug from others in the same feature.
- Identify a mandatory condition to reproduce.
- Identify the right role, platform, or data type.
- Immediately understand the observed impact.
- Search for the defect using stable keywords.

For example, if the bug only occurs with a VIEWER account, that role is a crucial detail. If the bug happens on every browser with no platform difference, do not list all browsers in the title.

### 5.2. When Are Platform or Version Needed?

Add the platform when that difference is an important condition:

- "On iOS, Confirm button becomes unresponsive after opening keyboard".
- "On Safari, login session is not preserved after page reload".

Do not add build numbers or runner names to titles if they serve only for traceability. Those belong in Environment and Build/Version fields. An exception is when a specific version is a key distinguishing condition and the team routinely searches by version.

### 5.3. Do Not Cram Every Detail into the Title

Titles should not contain:

- All reproduction steps.
- Long JSON payloads.
- Stack traces.
- Request IDs, tokens, or personal data.
- Lists of multiple unrelated devices.
- Unconfirmed cause hypotheses.
- Detailed fix instructions.

Place those details in the description, evidence, or investigation notes.

## 6. Distinguishing Title from Expected Result and Actual Result

The title summarizes the discrepancy. Expected and Actual describe detailed evidence.

Example:

**Title:** VIEWER account can access the admin report API.

**Expected Result:**

- API returns HTTP 403 per authorization matrix.
- Response contains no report data.
- No successful access is logged.

**Actual Result:**

- API returns HTTP 200.
- Response body contains report list.
- Request is logged as successful in access logs.

**Steps to Reproduce:**

1. Create or use an account with the VIEWER role.
2. Log in and obtain a test access token.
3. Send a GET request to the admin report endpoint.
4. Record HTTP status, sanitized response body, and trace ID.

The title does not need to repeat all expected, actual, and steps. Each field has its own purpose:

| Field | Question |
| --- | --- |
| Title | Which incorrect behavior needs to be identified? |
| Preconditions | What is the initial state? |
| Steps | How to reproduce? |
| Expected | What should the system do? |
| Actual | What did the system do? |
| Evidence | What evidence supports the conclusion? |

## 7. Writing Titles for Conditional or Intermittent Bugs

Some defects only appear under combinations of conditions, timing, or specific data.

### 7.1. Data-Dependent Bugs

Examples:

- "CSV import fails when address field contains a comma inside quotes".
- "Shipping fee miscalculates when distance is exactly at the 10 km threshold".
- "Search fails to find customer names containing Vietnamese characters".

State the data type or boundary value if it helps distinguish the scenario.

### 7.2. State-Dependent Bugs

Examples:

- "Revoked session still allows downloading profile data".
- "Refunded order still displays PAID status".
- "Locked account can still obtain a new access token".

Initial state is often the most important detail.

### 7.3. Time-Dependent Bugs

Examples:

- "Login session remains valid at expiration timestamp".
- "Reconciliation job fails to run after 00:00 UTC schedule".
- "Payment reminder notification is sent past configured deadline".

If time is the primary condition, state the threshold or point in time. Detailed sections must record timezone, clock source, and reproduction method.

### 7.4. Unstable or Hard-to-Reproduce Bugs

Examples:

- "Checkout occasionally creates two orders when two requests are sent concurrently".
- "Order lookup API times out during some high-load runs".
- "Profile page fails to load after session refresh fails".

Do not use "randomly broken" or "works sometimes" if you can describe frequency and conditions. Reproduction rates like 3/20 attempts belong in Reproducibility, though "occasionally" may be included in the title if it is a key identifying characteristic.

## 8. Distinguishing Bugs, Change Requests, and Questions

Not everything a user dislikes is a defect. The title must reflect the verified issue type.

| Issue Type | Nature | Example Title |
| --- | --- | --- |
| Defect | Actual behavior violates requirements or contract | "VIEWER account can access admin report" |
| Change request | Proposal to change behavior or add capability | "Allow exporting reports in XLSX format" |
| Question/Clarification | Request to clarify an undefined rule | "Should EDITOR role be allowed to view revenue reports?" |
| Environment issue | Environment or dependency does not meet conditions | "Integration environment cannot connect to Inventory Service" |
| Test issue | Test, data, or oracle has an issue | "Test AUTH-08 uses outdated expected status after API contract changed" |

If requirements do not clearly state expected behavior, do not unilaterally turn an assumption into a defect. Log a clarification question, confirm the test basis, and then conclude.

## 9. Avoiding Duplicate Titles and Supporting Search

A good title helps the team find similar defects. Use consistent terminology:

- Feature or component name as agreed by the team.
- Meaningful error codes or business statuses.
- Role or resource type.
- Action and observed result.

### 9.1. Search Before Creating a New Defect

Before creating a defect:

1. Search by feature name or endpoint.
2. Search by observed error code or status.
3. Search by key conditions such as role or data type.
4. Read similar defects to determine whether it is the same issue.
5. If duplicate, append evidence or reproduction cases to the existing defect per workflow.

Do not create different titles for the same issue just because reporters used different words. Conversely, do not merge bugs that share similar symptoms yet have different causes, conditions, or impact scopes if merging loses tracking visibility.

### 9.2. Avoid Cryptic Internal Codes

Do not use an abbreviation understood only by a small group, such as "ORD-ERR-17", as the entire title. You may append a test ID or error code after the description if it aids lookup:

"Placing order with sufficient stock returns OUT_OF_STOCK error (TC-ORD-17)".

Readers still understand the behavior even if they do not know the code.

## 10. Defect Titles in Different Contexts

### 10.1. APIs and Services

State the endpoint or action along with the incorrect response:

- "POST /orders creates duplicate orders when resending the same idempotency key".
- "GET /invoices returns HTTP 200 for unauthorized account".
- "Address update API drops postalCode field in response".

Do not put tokens, secrets, or full URLs containing sensitive data in the title.

### 10.2. User Interface

State the page, component, action, and symptom:

- "Save button is obscured when keyboard opens on small screens".
- "Order detail page displays old total after applying coupon".
- "Date filter does not update list after selecting end date".

### 10.3. Data and Reporting

State the data type, transformation, or wrong result:

- "Revenue report does not exclude refunded orders from total revenue".
- "CSV import parses DD/MM/YYYY date strings into the wrong month".
- "Customer record is duplicated when importing with the same externalId".

### 10.4. Performance and Reliability

State the metric, load, or condition:

- "Search API p95 exceeds 2 seconds at 150 requests/second load".
- "Worker fails to resume processing messages after queue connection recovers".
- "Process memory grows continuously during 30-minute load run".

Use only thresholds defined in requirements or the test plan. If no threshold exists, record the measured phenomenon and ask to clarify criteria.

## 11. Title and Severity Are Not the Same

The title describes behavior. Severity assesses impact. Priority indicates handling urgency. Do not use a word like "Critical" in place of a bug description.

Example:

- "VIEWER account can access admin report" describes the behavior.
- Severity may be high because it involves authorization.
- Priority is determined by security policy, exposure, and release timing.

A title containing the word "Critical" without describing behavior will not help readers understand the issue. Record severity and priority in separate fields according to the team's scale.

## 12. Process for Writing and Reviewing Titles

You can follow this short process:

1. **Write observed behavior:** state what the system actually did.
2. **Identify the object:** user, role, order, API, screen, or data.
3. **Add distinguishing conditions:** state, input, platform, or timing if needed.
4. **Remove unconfirmed hypotheses:** do not assert causes without evidence.
5. **Trim:** remove reproduction steps, logs, solutions, and unnecessary details.
6. **Check against expected:** ensure the title does not contradict Expected/Actual.
7. **Search for similar defects:** check for duplicates and terminology.
8. **Check privacy:** remove tokens, passwords, personal data, and secrets.

### 12.1. Quick Review Checklist Questions

Read the title and ask yourself:

- Will someone who has not opened the defect understand which feature is affected?
- Can they tell what incorrect behavior was observed?
- Are necessary distinguishing conditions included?
- Does any phrase guess a cause or assign blame?
- Can it be shortened without losing meaning?
- Does it contain any sensitive data?

If most answers are positive, the title is usually good enough.

## 13. Common Mistakes When Writing Titles

| Mistake | Why It Is Poor | How to Fix |
| --- | --- | --- |
| Too vague: "Does not work" | Unknown feature or outcome | State specific action and symptom. |
| Screen name only: "Orders page" | Does not describe a bug | State the state or action causing the bug. |
| Guessing cause: "Database error" | May be wrong and mislead investigation | Describe observed response or behavior. |
| Stating solution: "Add cache to API" | Solution is unconfirmed | Describe slow API under measured conditions. |
| Assigning blame: "Backend broke checkout" | Accusatory | State incorrect checkout behavior. |
| Paragraph-long title | Hard to scan in lists | Keep primary object, condition, and outcome. |
| Missing distinguishing condition | Hard to search and reproduce | Add key role, state, or data type. |
| Contains real token or email | Exposes sensitive information | Use roles or anonymized test data. |
| Vague wording: "fails sometimes" | Does not indicate symptom | State specific condition and symptom; put frequency in Reproducibility. |
| Stuffing severity into title | Mixes two types of information | Use separate Severity/Priority fields. |

## 14. Defect Title Quality Checklist

### Content

- [ ] Describes actual observed behavior.
- [ ] Accurately names affected object or feature.
- [ ] Includes key condition if bug depends on state or data.
- [ ] Uses consistent business/technical terminology.
- [ ] Does not assert unconfirmed causes.
- [ ] Does not turn the title into a proposed solution.

### Readability and Searchability

- [ ] Concise and understandable standalone in a list.
- [ ] Does not repeat full reproduction steps or stack traces.
- [ ] Includes keywords distinguishing it from similar defects.
- [ ] Does not use cryptic internal codes as the sole content.

### Security and Accuracy

- [ ] Contains no tokens, passwords, secrets, or personal data.
- [ ] Consistent with Expected Result and Actual Result.
- [ ] Does not blame individuals or teams.
- [ ] Severity/Priority recorded in separate fields.
- [ ] Searched for similar defects before creating a new one.

## 15. Practice Exercises

### Exercise 1 — Rewriting a Generic Title

Current title: "Checkout error". Evidence shows when a customer uses a valid coupon, the API returns the pre-discount total. Write a new title.

**Self-check hint:** "Checkout returns pre-discount total when a valid coupon is applied". The title states behavior and condition; coupon code, input, and amounts belong in reproduction details.

### Exercise 2 — Removing a Cause Hypothesis

Current title: "Redis failure prevents profile page from loading". Current observations show only that the profile page returns HTTP 500, with no trace confirming Redis. Revise the title.

**Self-check hint:** "Profile page returns HTTP 500 when loading account information". The Redis hypothesis can be recorded in investigation notes as unconfirmed.

### Exercise 3 — Adding a Distinguishing Condition

Current title: "Cannot log in". The bug occurs only for locked accounts; the system still issues a new access token. Write the title.

**Self-check hint:** "Locked account still receives a new access token on login". The conditional role and incorrect behavior are clear.

### Exercise 4 — Shortening an Overly Long Title

Current title: "When the user opens the orders list page on the latest Safari browser, logs in with a VIEWER account, selects the start date filter as the first day of the month and end date as the last day of the month, and clicks Apply, the API returns an incorrect list and the page displays last month's data". Shorten it.

**Self-check hint:** "Date filter on Safari displays previous month's orders". If the VIEWER role is a mandatory condition to reproduce, add "for VIEWER accounts". Detailed steps and browser version belong in Environment/Steps.

### Exercise 5 — Distinguishing Defect from Change Request

A user suggests adding an XLSX export button, whereas current requirements only support CSV. Is this a defect? How should the title be written?

**Self-check hint:** This is a change request if the product meets current requirements. A title could be "Add option to export report in XLSX format". If documentation already required XLSX yet the system only exports CSV, then it is a defect with a title describing the missing behavior.

## Takeaways to Apply

A good defect title tells readers what incorrect behavior was observed and under what conditions. State the object, action, and result; add platform or data only when they help distinguish the bug. Keep cause hypotheses, solutions, reproduction steps, and evidence in separate fields.

Before submitting a defect, read the title like someone unfamiliar with the incident: can they understand the problem without guessing? If the answer is yes, the title will support searching, triaging, routing, and fix verification effectively.
