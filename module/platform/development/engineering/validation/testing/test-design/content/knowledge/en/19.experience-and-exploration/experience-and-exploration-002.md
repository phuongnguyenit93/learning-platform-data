# Checklists to Remember Risk Categories Without Replacing Design Thinking

## Objectives

When designing tests, testers must consider many sources of risk: input data, business rules, states, access permissions, integrations, timing, partial failures, concurrency, resilience, and user experience. A good checklist helps recall categories of scenarios that are easily forgotten, especially when analyzing a large feature or reviewing tests before release. However, a checklist is only a prompting tool. It cannot understand product context on its own, identify every risk, or decide which tests have value.

Within the scope of `VALIDATION_TESTING_TEST_DESIGN`, a checklist should support designers in turning risks into traceable test conditions, data, actions, expected results, and evidence. Testers must select applicable items, tailor them to requirements, and record reasons when an item does not apply or lacks sufficient information. Checking off every box on a list does not equal meaningful coverage.

This lesson presents how to use a checklist as a thinking map, common risk categories, how to turn questions into executable tests, how to prioritize by impact and likelihood, how to manage unclear or non-applicable items, and an example of reviewing an ordering journey. The goal is to increase gap detection while keeping design decisions grounded in evidence and actual context.

## 1. A checklist is a memory aid, not a specification

A checklist is a list of questions or points to consider so practitioners do not overlook a risk category. It can be used when reading requirements, designing tests, reviewing test cases, preparing exploratory testing, or evaluating scope before release.

A checklist does not fully describe on its own:

- Which conditions actually exist in the product.
- Which values or states are valid.
- What behavior is required when an error occurs.
- The severity of each risk.
- Which data produces the scenario to be tested.
- Which result proves a test passes or fails.

That information must come from requirements, business rules, contracts, architecture, operational data, defect history, and discussions with authorized stakeholders.

### 1.1. Distinguishing checklist, test condition, and test case

| Component | Purpose | Example |
|---|---|---|
| Checklist prompt | Reminds testers to ask questions | "What happens when a dependency times out?" |
| Risk / test condition | Describes a scenario or potential failure mode | "Provider recorded the payment, but the response was lost" |
| Test scenario | Describes an objective or flow to verify | "Look up payment result before retrying the same request" |
| Test case | Specifies preconditions, data, steps, and concrete results | Send the same idempotency key after timeout; verify only one transaction exists |
| Evidence | Proof collected during execution | Transaction ID, order status, and correlation ID |

Do not convert every checklist row into a separate test case. A prompt may not apply, may lead to multiple test conditions, or may already be covered by an existing test.

### 1.2. A checklist does not prove coverage

Marking an item "reviewed" only indicates the team asked a question or evaluated an item. It does not prove tests were designed, executed, or passed.

Distinguish these statuses:

- **Reviewed:** examined in the context of the feature.
- **Applicable:** item is relevant to the product or scope.
- **Test designed:** corresponding scenario or test case exists.
- **Executed:** test ran in a defined environment.
- **Passed / Failed:** assertion result of the run.
- **Blocked:** cannot be executed or concluded yet.
- **Not applicable:** evaluated with a clear reason for exclusion.
- **Needs clarification:** insufficient information to determine expected behavior.

A checklist with every item marked, yet lacking tests, expected results, or evidence, still does not prove the system has been tested.

## 2. Using a checklist in context

A checklist is valuable when used to expand thinking from concrete requirements. Before checking off items, testers need to understand the objectives, scope, and how the product operates.

### 2.1. Start from business goals

Identify:

- Who uses the feature and what outcome do they want to achieve?
- Which systems or components are in scope?
- Which data and states participate?
- Which rules govern acceptance, rejection, or pending processing?
- Which outcomes matter to users and business operations?
- What consequences could occur if behavior is wrong?

Only then use the checklist to find branches, conditions, and risks not described in the main flow.

### 2.2. Ask questions instead of checking boxes mechanically

For each prompt, ask "can this happen in the feature under consideration?", "if it happens, what is the impact?", and "what evidence verifies how it is handled?". For example, a checklist has an item "multiple users acting concurrently." For a static content page, this item may be less relevant; for booking the last available slot or updating a balance, it can be a critical risk.

### 2.3. Separate known facts, assumptions, and open questions

Do not turn a guess into an expected result. Record separately:

- **Confirmed:** supported by a requirement or contract source.
- **Provisional assumption:** used to continue analysis but requires confirmation from an authorized person.
- **Unknown:** insufficient information to conclude.
- **Contradiction:** two sources describe different behaviors.

For assumptions or unknowns affecting a test, record who needs to confirm and what decision is needed. A test may be blocked until the oracle is clarified.

### 2.4. Choose depth based on risk

Not every prompt needs the same depth. For viewing a minor label, checking basic data and display may suffice. For payments, access permissions, or personal data, examine multiple branches, states, retries, side effects, and recovery.

### 2.5. Keep links to sources

Each test condition created from a checklist should link to a use case, user story, acceptance criteria, business rule, contract, or recorded risk. If no source exists, explain whether it is a test based on technical risk or an exploratory hypothesis.

## 3. Input and data risk categories

Inputs are not only user-entered values. They also include stored data, data from APIs, imported files, external events, and data passed between components.

### 3.1. Valid and invalid values

- Are required fields missing?
- Do empty values, whitespace-only strings, and `null` have different meanings?
- Do data types match the schema?
- Do strings contain special characters, Unicode, or delimiters?
- Are values outside the domain or limits?
- Is there duplicate or inconsistent data across fields?

Turn questions into tests using equivalence partitioning, boundary value analysis, and schema checks. For example, a quantity field requiring positive integers needs valid, 0, negative, decimal, missing field, and out-of-bounds classes.

### 3.2. Boundary values and rounding rules

- At which thresholds does behavior change?
- How are values immediately below, exactly at, and immediately above the threshold handled?
- Are units of measure, precision, and rounding methods clear?
- Can overflow or precision loss occur during type conversion?
- Do month-end dates, leap years, or expiration timestamps have special rules?

For a 200,000 VND threshold, choose 199,999, 200,000, and 200,001 if the smallest unit is VND. Expected results must follow the approved rule, such as "at or above threshold" versus "greater than threshold."

### 3.3. Missing, extra, and unknown data

- Do missing optional fields use default values?
- Are unknown fields ignored, preserved, or rejected?
- How are duplicate fields handled?
- Does the data include new fields from a future version?
- Is legacy data converted safely?

These questions are often critical for APIs, parsers, import/export, and version compatibility.

### 3.4. Data quality and consistency

- Are identifiers unique and do they preserve formatting?
- Do foreign references point to existing objects?
- Are totals, quantities, or states consistent across tables and services?
- Is there stale, orphaned, or soft-deleted data?
- Do update operations accidentally overwrite unrelated fields?

### 3.5. Sensitive data and test data

- Is real data used unnecessarily in test environments?
- Do logs or messages expose tokens, personal information, or payment data?
- Are fixtures reproducible and isolated across tests?
- Can data be deleted or reset after tests?

Use only synthetic or anonymized data per policy. Expected results should also avoid containing secrets or unnecessary personal data.

## 4. Business rule and decision risk categories

Rules are often scattered across descriptions, acceptance criteria, price tables, policies, and contracts. Checklists help spot unanalyzed conditions.

### 4.1. Acceptance and rejection conditions

- Have all mandatory conditions been identified?
- When one condition fails, does the system reject or allow an alternative flow?
- If multiple conditions fail together, which reason takes priority?
- Are there exceptions or override permissions?
- Does the outcome depend on role, region, service tier, or configuration?

Use decision tables or MCC/MC/DC depending on interaction complexity and required criteria. Do not test only the case where all conditions are true.

### 4.2. Calculations and allocation

- Does the formula have a clear order of application?
- Are discounts applied before or after fees and taxes?
- Are there rounding rules, caps, or maximum limits?
- Does allocating a total across multiple line items cause discrepancies?
- How are partial or multiple refunds calculated?

Expected values should be calculated independently from approved rules or verified reference examples. Avoid reusing the SUT's own calculation function as the oracle.

### 4.3. Rule exceptions

- Are certain customers, roles, or transaction types exempt from conditions?
- Do exceptions have time limits or usage count caps?
- Is there a precedence order between general rules and specific rules?
- Can an exception be applied concurrently with another promotion?

### 4.4. Unclear or conflicting rules

- Do terms like "fast," "valid," or "maximum" have measurable definitions?
- Does documentation specify timezone, units, and decision timestamp?
- Do acceptance criteria conflict with API contracts?
- When two sources differ, which source is authoritative?

Do not invent arbitrary expected results to fill gaps. Record questions and link them to tests awaiting clarification.

## 5. State and lifecycle risk categories

An action may be valid in one state yet prohibited in another. State checklists help catch tests that only follow a single path.

### 5.1. Initial and final states

- Can the initial state be created stably?
- Are preconditions verified?
- Are success postconditions clear?
- On failure, must data remain unchanged or transition to which state?
- Are there transient states such as `PENDING`, `UNKNOWN`, or `RETRYING`?

### 5.2. Valid and invalid state transitions

- Are all critical transitions tested?
- Are any actions prohibited in the current state?
- Can transitions go backward or skip steps?
- How are out-of-order events handled?
- Does a final state allow subsequent actions like returns or support operations?

Use state transition tables or model-based testing if states and events are complex enough.

### 5.3. Repetition and completed states

- Does resending an already successful operation create duplicate effects?
- Does canceling twice return a consistent result?
- Can a late event roll back a state?
- Can a closed or deleted object be modified again?

### 5.4. Separating states of related objects

Orders, payments, inventory, shipping, and notifications may have separate lifecycles. One object succeeding does not mean all related objects are complete. Tests must verify relationships and synchronization timing per contract.

## 6. Access control and data protection risk categories

Permissions do not only govern which buttons are shown. They must be enforced at the authoritative boundary, usually server-side or service-side.

### 6.1. Identity and roles

- Is the user authenticated or unauthenticated?
- Does the role have the right permission for the action?
- Can permissions be revoked while a session is active?
- Can a locked or disabled account still perform operations?
- Are administrative roles scoped by organization, region, or object?

### 6.2. Object-level permissions

- Is the user the data owner?
- Which tenant or organization does the user belong to?
- Can a valid ID belonging to another account be accessed?
- Does data sharing have clear scope and expiration?
- Are permissions re-checked when object state changes?

### 6.3. Verifying safe denial

- Are unauthorized requests rejected per contract?
- Do state and data remain intact?
- Are there side effects such as creating transactions or emitting events?
- Does the response leak the existence or content of out-of-scope data?
- Do logs record enough for investigation without exposing secrets?

Authorization tests should use at least two identities and objects from different scopes. Checking only that the UI hides a button is insufficient.

## 7. Integration and system boundary risk categories

Every time data or control crosses a system boundary, contract errors, lost connections, bad data, or unsynchronized states can occur.

### 7.1. Request/response contracts

- Are schemas, types, required fields, and enums accurate?
- Are technical error codes and business error codes distinguished?
- Does the API handle unknown fields or newer versions?
- Are timeouts, retries, and rate limits specified?
- Does returned data have the correct units and timezone?

### 7.2. Unavailable dependencies

- What if a dependency times out before performing an effect?
- What if a dependency performed an effect, but the response was lost?
- Does the dependency return transient or permanent errors?
- How are slow responses or responses arriving after a user retry handled?
- Are there circuit breakers, queues, or fallback mechanisms?

### 7.3. Events and messages

- Can events arrive duplicated or out of order?
- Do consumers process idempotently?
- Do payloads match schema and signatures?
- How are invalid events rejected or sent to a dead-letter queue?
- Can the same business flow be traced via a correlation ID?

### 7.4. Data synchronization across systems

- Is there an acceptable eventual consistency delay?
- Which system is the authoritative source for each field?
- When data conflicts, what is the resolution rule?
- Can reconciliation run repeatedly safely?
- When one step succeeds and the next fails, how is the intermediate state persisted?

## 8. Failure, interruption, and recovery risk categories

Tests should not only verify how the system behaves when all dependencies are healthy. Failures at each impactful boundary and how the system returns to a consistent state must be examined.

### 8.1. Failures before, during, and after impact

- If an error occurs before persisting data, which state is kept?
- If an error occurs after a dependency performed an effect, how is the result determined?
- If part of a transaction completed, is there compensation or continuation?
- Can orphaned records or duplicate effects be created?

### 8.2. Retries and idempotency

- Do retries use the same request ID or idempotency key?
- How is the same key with a different payload handled?
- Does retrying after a successful effect create a new transaction?
- Are there retry limits or backoff policies?
- After exhausting retries, which state does the system enter?

### 8.3. Recovery

- Can users look up the outcome after losing connection?
- Does the system resume from a saved step?
- Are there reconciliation processes or compensating actions?
- Can a dead-letter queue be replayed safely?
- Does the final state converge properly after recovery?

### 8.4. Integrity upon rejection or failure

For each failure test, specify what data must remain unchanged, what effects are allowed, what effects are prohibited, and how to verify them. Do not conclude error handling is correct just because the UI shows a message.

## 9. Timing, concurrency, and ordering risk categories

Timing and event order can alter the validity of an operation.

### 9.1. Deadlines and boundary timestamps

- What are the outcomes immediately before, exactly at, and immediately after a deadline?
- Is the timestamp measured when the client sends, server receives, or processing finishes?
- Are timezone and timestamp precision clear?
- Are leap years, month-ends, day rollovers, or daylight saving time involved?
- Can clocks drift across systems?

### 9.2. Concurrent operations

- Can two users edit or book the last unit of a resource simultaneously?
- Is there a risk of lost updates or data overwrites?
- Do two identical requests arriving nearly simultaneously create duplicate effects?
- Does processing order affect the outcome?
- Are invariants on balance, inventory, or reserved quantities maintained?

### 9.3. Race conditions and late events

- Can an old event arriving after a newer event roll back state?
- Is a callback arriving before a synchronous response handled?
- If a user cancels at the exact moment a dependency finishes, which outcome is authoritative?
- Do two processes handling the same record have locks or coordination mechanisms?

### 9.4. Reproducibility

Use fake clocks, fixtures, and synchronization mechanisms when possible. Avoid relying on fixed `sleep` calls if you can wait for a specific condition or event. Record timestamps, timezone, event order, and initial data so defects can be reproduced.

## 10. Configuration, compatibility, and environment risk categories

Behavior can vary by configuration, version, device, browser, locale, or deployment environment.

### 10.1. Configuration

- Are default configurations safe and correct?
- Is missing or invalid configuration detected early?
- Do two interacting feature flags create unintended states?
- Do config changes apply immediately or only to new sessions?
- Do config differences between test and production affect outcomes?

### 10.2. Version compatibility

- Are older clients calling newer APIs supported?
- Is old data readable after migrations?
- Do new fields have appropriate default values?
- Do event schema changes break older consumers?
- Does rolling back a version preserve readability of newly written data?

### 10.3. Platform and locale

- Do browser, device, or OS differences affect behavior?
- Do date, number, currency, and language formats match the locale?
- Is Unicode displayed and stored accurately?
- Do small screens, keyboards, or assistive technologies prevent users from completing tasks?

Expand the environment matrix only according to user base, support commitments, and risk. Do not test every combination of browser, device, and config without justification.

## 11. Experience and observability risk categories

Technically correct behavior can still leave users unaware of what happened or unable to proceed.

### 11.1. Feedback and UI states

- Do users know whether a request is processing, succeeded, rejected, or indeterminate?
- Do messages indicate next steps when needed?
- Can action buttons submit duplicate requests when clicked repeatedly?
- On empty data or error, does the UI have an appropriate state?
- Is error content helpful without leaking sensitive information?

### 11.2. Continuation and recovery from the user's perspective

- Can users retrieve results after closing or reloading the page?
- Is entered data preserved according to policy?
- Can users go back to a previous step without losing critical data?
- Can users distinguish a completed transaction from one still under verification?

### 11.3. Observability and diagnostics

- Is there a correlation ID or reference code linking steps?
- Do logs record sufficient state and cause without containing secrets?
- Can user errors, business errors, and dependency errors be distinguished?
- Are there metrics to detect frequently occurring errors?

Test design can verify observable codes or events per contract. Evaluating dashboards, alerts, and operational runbooks may require separate testing at an appropriate scope.

## 12. Usability and accessibility risk categories

Not every experience issue can be concluded through technical assertions. Checklists help identify where usability testing or accessibility testing is needed.

- Do users understand labels, instructions, and messages?
- Can tasks be completed using only a keyboard?
- Do components have accessible names and logical focus order?
- Is color the sole signal conveying state?
- Do input errors clearly identify the field and how to fix it?
- Does content work at supported zoom levels or screen sizes?
- Are there data-destructive actions lacking confirmation or recovery?

These prompts may lead to automated tests, manual checks, usability sessions, or accessibility standards evaluations. Do not mark "easy to use" simply because a UI test passed.

## 13. Turning a checklist item into an executable test

A prompt becomes a test only after defining the scenario, data, actions, oracle, and evidence.

### 13.1. Transformation chain

`Checklist prompt → Context → Risk → Test condition → Scenario → Data → Action → Expected result → Assertion → Evidence`

Example prompt: "Can a dependency time out after performing its effect?"

1. **Context:** the system calls a payment provider.
2. **Risk:** the provider charges the user, but the SUT receives no response; the user retries and gets charged twice.
3. **Test condition:** transaction succeeded at the provider, response to SUT was lost.
4. **Scenario:** look up or retry the same request after timeout.
5. **Data:** defined transaction ID, order ID, and idempotency key.
6. **Action:** send request, drop response, then resend with the same key.
7. **Expected result:** system recognizes the already-processed transaction and does not create a second charge.
8. **Assertion:** successful transaction count is one; order links to the right transaction; final state is consistent.
9. **Evidence:** transaction ID, correlation ID, order status, and processing record.

### 13.2. Complete test case example

**TC-RISK-PAY-07 — No double charge when initial response is lost**

- **Source:** payment rules, idempotency contract, and timeout scenario.
- **Objective:** verify retrying after a dependency has performed its effect does not create duplicate transactions.
- **Preconditions:** valid cart; payment sandbox can record a successful transaction while dropping the response to the SUT.
- **Data:** one order with a fixed total; same request ID and idempotency key for the retry.
- **Actions:** send payment request; confirm provider recorded success; block response; resend same request per product mechanism.
- **Expected result:** SUT queries or retrieves the processed result per contract; no second charge occurs; order status updates consistently.
- **Assertions:** only one successful payment transaction exists; transaction links to the correct order; no duplicate order; retry response follows contract.
- **Evidence:** transaction ID, correlation ID, payment and order status, related record counts.
- **Limitation:** if the contract does not support reusing keys or querying transactions, confirm the actual rule before finalizing expected results.

### 13.3. One prompt can produce multiple tests

The prompt "invalid data" can generate tests for wrong types, boundary values, missing fields, Unicode strings, and duplicate data. Select classes based on contract and risk; do not create tests for every imaginable value.

Conversely, one test can cover multiple prompts if a single action and dataset produce reliable evidence for those risks. State objectives clearly to avoid double-counting coverage.

## 14. Example checklist review for an ordering journey

Suppose the journey includes viewing cart, confirming address, paying, creating an order, and tracking delivery. Use the checklist to expand beyond the happy path.

### 14.1. Review by category

| Category | Applicable question | Identified risk | Test direction |
|---|---|---|---|
| Data | Can quantity exceed stock? | Ordering beyond available inventory | BVA and inventory assertion |
| Business | Does changing address change fees? | Stale total used after address change | Decision table and recalculation check |
| State | Can order be canceled after handover? | Allowing invalid state transition | State transition test |
| Permissions | Can someone else view the order? | Order data leakage | API authorization test |
| Integration | What if payment times out after charging? | Duplicate charge | Integration and idempotency test |
| Recovery | What if the app closes right after order creation? | User recreates the order | Resume/lookup test |
| Concurrency | What if two people buy the last stock unit? | Overselling | Concurrency test |
| Timing | What if a discount code expires at confirmation? | Inconsistent decision at boundary | Clock-controlled BVA |
| Configuration | What if a delivery method is disabled mid-session? | Selecting an unsupported method | Config/state transition test |
| Experience | Does the user know payment is verifying? | Resending due to unclear status | UI state and recovery test |

### 14.2. Categorizing decisions

| Item | Assessment status | Reason / action |
|---|---|---|
| Quantity exceeds stock | Applicable | Design test with available stock and requested quantity exceeding stock |
| Permission to view order | Applicable | Use two accounts and verify no data exposure |
| Timeout after charge | Applicable | Requires sandbox capable of simulating effect before dropping response |
| Full offline support | Not applicable for this flow | Product does not commit to offline ordering; record scope rationale |
| Cancel policy after handover | Needs clarification | No clear rule on cancellation versus return |
| Two people buying last unit | Applicable, high risk | Requires concurrent environment and inventory invariant assertion |

The example shows a checklist can yield three kinds of outcomes: designed tests, non-applicable items with rationale, and questions needing clarification. Not every prompt must become a test case.

### 14.3. Do not conclude from simply completing the journey

A successful end-to-end test proves that path works under the chosen conditions. It does not automatically cover out-of-stock, wrong permissions, timeouts, retries, invalid states, or concurrency. Use checklists to uncover these branches, then choose the appropriate testing level. Do not run every variant through the UI if API, component, or integration tests can verify it more accurately.

## 15. Prioritizing risks found from the checklist

After review, do not treat every item as equal priority. Rank by impact and likelihood, while considering detectability and recoverability.

### 15.1. Assessing impact

Consider consequences if the defect occurs:

- Financial loss or duplicate transactions.
- Data exposure or authorization bypass.
- Data loss or unrecoverable data.
- Users unable to complete primary goals.
- Inconsistent state across systems.
- Violation of service commitments or legal requirements.
- Affecting many users or operational workflows.

### 15.2. Assessing likelihood

Useful information includes defect history, logic complexity, execution frequency, recency of change, number of dependencies, and environmental conditions. Do not rely solely on a gut feeling of "rare" or "common."

### 15.3. Considering detectability and recoverability

A defect that is hard to detect or hard to recover from may need higher priority than one with equal impact that is easy to spot and self-recovers. Consider logs, alerts, reconciliation, compensating actions, and users' ability to look up outcomes.

### 15.4. Illustrative priority matrix

| Risk | Impact | Likelihood | Reference priority | Required evidence |
|---|---|---|---|---|
| Duplicate charge after timeout | Very high | Medium | Very high | One transaction, consistent order status |
| Someone else views order | Very high | Low to medium | Very high | Rejection and no data leakage |
| Overselling on concurrent orders | High | Medium | High | Inventory invariant after contention |
| Wrong shipping fee after address change | Medium to high | Medium | High | Fee and total recalculated |
| Delayed delivery notification | Medium | Medium | Medium | Status and update timestamp |
| Wrong secondary icon | Low | Medium | Low | Displays per design |

Levels are illustrative only. Teams must use project risk scales and acceptance criteria. Do not turn scores into automated decisions without policy.

## 16. Reusable checklist template

The template below is for reviewing a feature. Tailor questions to product type, risk level, and scope. For each row, record status, source, decision, and evidence.

| Category | Review prompt | Status | Notes / test ID |
|---|---|---|---|
| Goal | Are user goals and success postconditions clear? |  |  |
| Goal | Are actors, roles, and system boundaries defined? |  |  |
| Data | Have missing, empty, null, wrong-type, and out-of-range inputs been considered? |  |  |
| Data | Are boundary values, units, precision, and rounding clear? |  |  |
| Data | Are Unicode, encoding, duplicates, and referential integrity relevant? |  |  |
| Business | Have acceptance, rejection, and exception conditions been identified? |  |  |
| Business | When multiple conditions fail together, is there a priority order? |  |  |
| Business | Do formulas and side effects have an independent oracle? |  |  |
| State | Are initial, final, and transient states clear? |  |  |
| State | Have valid transitions, invalid transitions, and duplicate events been considered? |  |  |
| Permissions | Have roles, ownership, tenants, and revoked permissions been checked? |  |  |
| Permissions | Does rejection preserve data and avoid leaking information? |  |  |
| Integration | Are schemas, errors, timeouts, rate limits, and dependency versions clear? |  |  |
| Integration | Are duplicate, out-of-order, or malformed event payloads handled? |  |  |
| Recovery | Have failures before/after impact and partial failures been considered? |  |  |
| Recovery | Are retries, idempotency, reconciliation, and compensating actions clear? |  |  |
| Concurrency | Have resource contention, lost updates, and invariants been considered? |  |  |
| Timing | Are expiration, timezone, clock skew, and boundary timestamps relevant? |  |  |
| Config | Do default configs, feature flags, and config changes have impact? |  |  |
| Compatibility | Are old clients, new schemas, migrations, and rollbacks relevant? |  |  |
| Experience | Do users understand states, errors, and next steps? |  |  |
| Observability | Are there correlation IDs, safe logs, and diagnostic evidence? |  |  |
| Traceability | Is each test linked to a source requirement, rule, or risk? |  |  |
| Execution | Are data, resets, environments, and dependencies reproducible? |  |  |

### 16.1. Status conventions for the template

The following values can be used:

- `APPLICABLE`: relevant and needs further analysis.
- `TEST_DESIGNED`: test condition or test case exists.
- `EXECUTED`: executed.
- `PASSED` / `FAILED`: execution outcome.
- `BLOCKED`: cannot execute or conclude yet.
- `N/A`: not applicable, must include reason.
- `CLARIFY`: needs requirement or oracle confirmation.

Do not use `N/A` to hide a scenario that is hard to create data for or hard to test. If it can occur but lacks an environment, use `BLOCKED` and record a resolution plan.

### 16.2. Information fields for each item

For critical items, additionally record:

- Checklist ID and version.
- Feature or use case under review.
- Requirement / rule / risk ID.
- Applicability status.
- Reason for inclusion or exclusion.
- Related test scenarios and test cases.
- Person confirming assumptions or decisions.
- Result, evidence, and review date.

## 17. Using checklists in exploratory testing

Checklists can also serve as inspiration for exploratory testing. Instead of running a fixed list of steps, testers use prompts to explore an area within a timebox, recording actions, observations, and arising questions.

### 17.1. Creating an exploration charter

A charter should include:

- Exploration objective.
- In-scope area or flow.
- Prioritized risk categories.
- Data and environment needed.
- Session duration or boundaries.
- Evidence to record.

Example:

> Explore the coupon application journey to find defects at thresholds, when codes expire, when the cart changes, and when actions are resent. Record data, before/after states, and any differences from confirmed rules.

### 17.2. Recording structured exploration

During the session, record:

- Actions or action sequences.
- Initial data and state.
- Observed results.
- Violated rules or expectations.
- Evidence and reproduction steps.
- Newly discovered questions or risks.

A finding should be turned into a regression test once conditions and expected results are determined. If correct behavior is unknown, create an issue or clarification question instead of writing an assertion yourself.

### 17.3. Checklists do not restrict exploration

In exploratory testing, testers can follow newly discovered signals. Checklists prevent forgetting risk categories, but should not stop pursuing a valuable anomalous behavior. After the session, update the checklist or test suite if new risks are found.

## 18. Evaluating checklist quality

Checklists must be maintained as living assets. An overly long, redundant, or out-of-context list can lead users to check boxes mechanically.

### 18.1. Are questions specific and actionable?

A prompt like "check security" is too broad. It can be made specific as "can user A read orders belonging to user B via the API by changing the ID?". Good prompts help testers identify data and next actions.

### 18.2. Are universal and context-dependent items distinguished?

Some questions are generally useful across many products, such as invalid data or access permissions. Others apply only when payments, synchronization, or deadlines exist. Tag items by product category or applicability condition to prevent checklists from bloating.

### 18.3. Are there duplicates or contradictions?

Merge prompts with the same goal, but keep distinctions that produce different behaviors. For example, "timeout before effect" and "timeout after dependency has performed effect" should not be merged into one generic question because expected results and risks differ.

### 18.4. Are they linked to real defects?

After an incident or production defect, check whether any checklist prompt could have caught it early. Add sufficiently specific questions and link them to regression tests. Do not add an overly narrow line just to describe one exact bug if it does not help recognize a recurring risk category.

### 18.5. Are there criteria for retiring obsolete items?

When architecture or products change, some prompts no longer apply. Review periodically, recording version and owner. Remove or adjust obsolete items according to checklist governance.

## 19. Common mistakes when using checklists

| Mistake | Consequence | How to fix |
|---|---|---|
| Treating a checklist as a specification | Inventing unfounded expected results | Confirm rules from authoritative sources |
| Marking all items checked after reading | Confusing review with test coverage | Distinguish reviewed, designed, executed, and passed |
| Turning every prompt into a test | Long, redundant, unfocused suite | Group by goal, rule, and risk |
| Skipping items because data is hard to create | Hiding environment gaps | Mark blocked and plan fixture creation |
| Using the same checklist for every product | Many irrelevant items, mechanical checking | Tailor to feature type and system boundaries |
| Using only happy paths | Missing rejection, interruption, and recovery branches | Use prompts to find decision points and failures |
| Not recording N/A reasons | Cannot review exclusion decisions | Record scope and rationale for non-applicability |
| Prioritizing only by frequency | Missing rare defects with severe consequences | Combine impact, likelihood, and recoverability |
| Not updating after incidents | Checklist fails to learn from past defects | Add substantiated prompts and regression tests |
| Not linking to sources | Hard to prove why a test exists | Attach requirement, rule, or risk ID |
| Treating a completed checklist as safe to release | Ignoring test results and residual risks | Evaluate evidence, defects, and release criteria separately |

## 20. Final checklist for test designers

Before finishing analysis of a feature, ask yourself:

- [ ] Have I understood user goals, scope, and postconditions?
- [ ] Have I distinguished confirmed requirements, assumptions, and unclear points?
- [ ] Have I considered valid, invalid, missing, extra, and boundary data?
- [ ] Have I identified acceptance, rejection, exception rules, and condition interactions?
- [ ] Have I considered states, valid transitions, and invalid transitions?
- [ ] Have I considered roles, object-level permissions, and sensitive data?
- [ ] Have I considered dependency failures, timeouts before/after effect, and partial failures?
- [ ] Have I considered retries, idempotency, duplicate events, and recovery?
- [ ] Have I considered timing, concurrency, and event ordering where relevant?
- [ ] Have I considered configuration, compatibility, and environment differences per supported scope?
- [ ] Have I considered UI states, continuability, and diagnostic information?
- [ ] Has each key risk been turned into test conditions, data, and oracles?
- [ ] Do expected results have independent sources and assertions able to distinguish pass/fail?
- [ ] Does each test link to a requirement, rule, or risk?
- [ ] Do non-applicable, blocked, or clarification items have reasons and owners?
- [ ] Have residual risks been reported for appropriate decisions?

Checklists help remember important questions in test design, but quality comes from how testers understand the answers and turn them into evidence. Use lists to broaden analysis, exclude irrelevant items with clear reasons, dig deeper into high-risk areas, and keep traceability from sources to tests. A completed checklist does not by itself prove a product is safe; test cases with strong oracles, reliable execution results, and an honest view of residual risks form the basis for judgment.
