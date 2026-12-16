# Writing Reproducible Bug Reports and Verifying Fixes

> **Chapter:** Comprehensive Practice  
> **Module:** VALIDATION_TESTING_FUNDAMENTALS — Builds software testing fundamentals from distinguishing error, defect, and failure to verification, validation, testing levels, and testing types. Learners learn how to design test cases, prepare data and environments, choose manual or automated testing, log defects, and evaluate risk-based coverage.

## 1. From a failed test to actionable evidence

A tester discovers a discount code fails when the cart reaches the exact minimum amount. The ticket reads only: “Coupon broken, fix ASAP.” The developer asks back: which code, which version, which items, what amount, what rule, and is it reproducible? The tester does not remember the exact data; several retries give inconsistent results. Investigation drags on while the campaign launch date approaches.

A complete bug report records: UI and service builds, QA environment, test account, a cart with subtotal exactly 500,000 VND, code `SAVE10` granting 10% off starting at 500,000 VND, step-by-step actions, expected/actual results, API response, 10/10 reproducibility rate, screenshots, and a sanitized correlation ID.

Even after the developer says “fixed”, the work is not done: the tester must rerun the failing scenario **on the exact build containing the fix**, compare actual results against rules, verify required side effects, and assess regression impact. A defect report is closed only when agreed exit criteria are met; a message saying “fixed” is not enough.

A **reproducible bug report** is a record enabling someone else to recreate the exact conditions, actions, and erroneous output for independent verification. **Fix verification (retest/confirmation testing)** is re-executing the failing scenario on the fixed version to confirm the original discrepancy is resolved. **Regression testing** checks other behaviors potentially affected by the change.

### Learning Objectives

After completing this lesson, learners will be able to:

- Distinguish observed failures, hypothesized defects, and defect-tracking bug reports.
- Pin down exact environment, build/commit, configuration, and baseline data.
- Write minimal, unambiguous, properly ordered preconditions and reproduction steps.
- Document sourced expected results and evidenced actual results.
- Measure reproduction frequency, distinguishing consistent from intermittent bugs.
- Collect useful, safe screenshots, logs, requests/responses, and traces.
- Assess severity separately from priority and participate in evidence-based triage.
- Verify fixes on deployed builds and define risk-based regression scope.
- Distinguish PASS, FAIL, BLOCKED, INCONCLUSIVE, and decide when to reopen or close.
- Produce a handoff-ready bug report and retest record for the team.

## 2. Distinguishing error, defect, failure, test failure, and bug report

| Concept | Meaning | Coupon example |
|---|---|---|
| **Error** | Human action or mistake that can introduce a flaw into the product. | Misinterpreting “from 500,000” as “greater than 500,000”. |
| **Defect/Fault** | Flaw residing in code, configuration, data, documentation, or design. | Boundary condition coded wrongly. |
| **Failure** | System behavior failing to meet requirements during execution. | Cart of 500,000 VND receives no discount despite qualifying. |
| **Test failure** | Test reports FAIL because actual differs from expected or due to execution issues. | Assertion `discount === 50000` fails. |
| **Defect report** | Record describing observations and tracking investigation/fixing/verification. | Ticket BUG-204, linked to request ID and rule. |

A failing test does not automatically prove a product defect: test data might be wrong, environment versions might mismatch, the oracle might misread the rule, or the script might be buggy. Conversely, failing to reproduce once does not prove a defect does not exist. Reporters should separate three information layers:

1. **Verified observation:** e.g., API response returned `discount: 0`.
2. **Justified expectation:** business rule specifies a 10% discount starting at 500,000 VND.
3. **Cause hypothesis:** `>` may have been used instead of `>=`; mark strictly as a hypothesis until verified in code.

Bug titles should normally describe the failure, never assert an unverified root cause.

## 3. Preparation: establish the test basis before reporting

A good bug report starts with: “What source defines the right behavior?”

Test basis sources can include:
- Approved requirements and acceptance criteria.
- Business rules, product policies, or business-approved calculation sheets.
- API contracts, schemas, and state transitions.
- Agreed user stories, mockups, and UI behavior.
- In-scope security, access-control, accessibility, or performance standards.
- Independently verified reference behavior where permitted by requirements.

### 3.1. Do not let the current implementation define expected results

If the API currently returns 500,000 VND, you cannot treat that number as expected while ignoring the discount rule. The test oracle must be independent enough to spot deviations.

Illustrative rule **BR-PROMO-17, revision 3**:
- Code `SAVE10` is valid for eligible items.
- 10% discount on eligible merchandise subtotal.
- Subtotal **500,000 VND or higher**, inclusive of exactly 500,000.
- Maximum discount cap of 80,000 VND.
- Simplified example: no taxes, shipping fees, special rounding rules, or stacked promotions.

With a 500,000 VND subtotal, expected discount is 50,000 VND and payable is 450,000 VND. Calculation assumptions must be stated explicitly; do not extrapolate calculation rules from other products.

### 3.2. When requirements are unclear

Ask questions or link clarifications:
- Does “from 500,000” apply before or after tax/fees?
- Does total include ineligible items?
- Is rounding per line item or on the order total?
- Does the code apply once or multiple times?

You can log an investigation issue while awaiting confirmation, provided uncertainty is stated clearly. Never assign severe priority based solely on an unagreed expectation.

## 4. Locking down environment and build identity

“I tested on QA” is far too vague. Environments can change multiple times a day.

A bug report should capture:

| Field | Sample value | Meaning |
|---|---|---|
| Environment | `qa-booking-02` | Where the issue occurred. |
| UI build | `web-3.4.0-rc.2` | Frontend version executed. |
| Service build | `pricing-3.4.0-rc.2` | Business logic version. |
| Commit/digest | `7bc91a4` or image digest | Pinpoints exact source/artifact. |
| Feature flags | `coupon-v2=ON` | Config affecting behavior. |
| Browser/OS | Chromium on Windows, version logged in run | UI compatibility conditions. |
| Locale/timezone | `vi-VN`, `Asia/Ho_Chi_Minh` | Number/time formatting effects. |
| Dependencies | Simulated payment sandbox, DB schema 042 | Integration discrepancy sources. |
| Test run ID | `RUN-784` | Links to evidence. |

These identifiers are simulated examples, not data from a live system.

### 4.1. Build and test must match

To confirm a fix:
- Identify the commit or PR containing the fix.
- Verify a build was produced from that commit.
- Verify the target environment is actually running that artifact.
- Tie test reports/screenshots to that build and run ID.
- If the environment redeploys mid-testing, log the event and re-evaluate results.

A test passing on `main` does not prove a release branch or production image passes. Branch names and tags move; commit SHAs and artifact digests give concrete proof.

### 4.2. Capture enough detail without leaking secrets

Never paste tokens, cookies, passwords, API keys, card data, or real customer PII into bug reports. Account aliases, masked references, and synthetic data usually suffice to reproduce.

## 5. Preconditions: clarify state before testing

Preconditions are requirements that must hold before step one; they are not accidental test steps.

Coupon example:
- QA environment has target build deployed.
- Synthetic account `QA-CUSTOMER-27` logged in with purchasing permissions.
- Cart reset to remove stale items or coupons.
- Two eligible products, priced at 250,000 VND each.
- Coupon `SAVE10` active with remaining quota; feature flag `coupon-v2` enabled.
- No taxes, shipping fees, or other coupons per scenario.
- Subtotal equals exactly 500,000 VND prior to applying code.

If the cart already holds fees or ineligible items, the test no longer isolates the rule under investigation.

### 5.1. Preconditions must be reproducible

- Use factories/fixtures or test data with explicit seeding steps.
- Record IDs, test run namespaces, and reset instructions.
- Avoid shared orders or accounts modified by concurrent tests.
- For time-dependent states, pin the clock or record timestamps/expirations.
- For async processing, record task/event IDs and observation points.
- Document cleanup so tests rerun safely.

### 5.2. Separate setup from steps to reproduce

Setup may add products or reset carts via API; steps to reproduce should list only the minimal actions triggering the failure. If the primary goal is testing the UI add-to-cart flow, do not bypass it with API setup and claim the UI flow was verified.

## 6. Writing minimal, precise reproduction steps

**Minimal reproducible steps** are the shortest action sequence still triggering the failure under the stated conditions, stripped of noise.

Good example:

1. Log in to `qa-booking-02` as `QA-CUSTOMER-27`.
2. Reset cart, add two eligible items at 250,000 VND each.
3. Open checkout, confirm subtotal is 500,000 VND.
4. Enter `SAVE10` in the “Promo code” box and click “Apply”.
5. Observe discount, payable total, UI message, and quote API response.

Poor examples:
- “Open app, buy stuff, enter coupon, broken.”
- “Do the usual flow.”
- “Refresh a few times.”
- “Retry until it breaks.”

### 6.1. How to minimize steps so others reproduce faster

Start from the observed failure, then:
- Drop cosmetic steps that do not alter state.
- Separate data preparation from the triggering action.
- Preserve action order whenever order matters.
- Record exact inputs, roles, and states.
- Rerun minimal steps in a fresh session/fixture.
- Record the reproduction rate after minimization.

A bug report need not recount your entire workday; it needs enough precision for someone else to observe the exact same deviation.

### 6.2. Concurrency or timing issues

If a defect happens only when two requests overlap:
- Document how to synchronize them (barrier or harness).
- Record the timing window.
- Record request IDs, event IDs, and observed order.
- Record attempt counts and frequency.
- Avoid “send almost at the same time” as the sole instruction if a deterministic barrier is feasible.

## 7. Expected result and actual result: keep them separate

**Expected result** is the outcome per test basis, including outputs, states, and side effects. **Actual result** is what was observed on the specific build.

| Item | Example with `SAVE10` |
|---|---|
| Test basis | BR-PROMO-17 rev.3: eligible subtotal >= 500,000 VND gets 10% off, capped at 80,000 VND. |
| Expected UI | Shows valid code; discount 50,000 VND; payable 450,000 VND. |
| Expected API | `eligible=true`, `discount=50000`, `payable=450000`. |
| Actual UI | Shows “Cart below minimum order value”; discount 0; payable 500,000 VND. |
| Actual API | `eligible=false`, `reason=MIN_ORDER_NOT_MET`, `discount=0`. |
| Side effects | No payment submitted or order created in this scenario. |

Clarify currency units and rounding rules. Avoid “wrong price” when exact values can be stated. Avoid “API error” when HTTP status is 200 and the issue is inside the business response.

### 7.1. Observation does not equal root cause

You may suspect `>` instead of `>=` in the boundary check. That is a **hypothesis**, not fact. Developers must inspect code, config, data, and logs before confirming root cause. Initial bug reports only need proven expected and actual results.

## 8. Reproduction frequency and conditions

**Reproducibility** describes whether the failure recurs when repeating identical conditions. Record exact counts:

| Label | Example |
|---|---|
| Always | 10/10 times with subtotal exactly 500,000. |
| Frequent | 8/10 times when callback delays by 2 seconds. |
| Intermittent | 3/20 times across two concurrent browser sessions. |
| Once | 1 occurrence with trace, not yet reproduced since. |
| Not reproduced | 0/10 times on another build; do not conclude bug is gone. |

Never write “random” or “sometimes” when you can record denominators, conditions, load, timing, and environment.

### 8.1. Intermittent bugs can still be severe

A race bug that double-charges 1/100 times carries high risk despite low frequency. In such cases:
- Preserve original evidence.
- Record request IDs, correlation IDs, and timestamps.
- Compare passing vs. failing runs.
- Inspect clocks, concurrency, caches, queues, retries, versions, and data states.
- Document conditions already tried without reproducing.
- Assess impact independently of frequency.

Never auto-close a defect merely because one rerun passed.

## 9. Diagnostic yet safe evidence

Evidence can include:
- Screenshots or videos annotated with build, viewport, and timestamp.
- Requests/responses stripped of auth tokens and personal data.
- Correlation IDs, request IDs, event IDs, and traces.
- Logs scoped by component, timestamp, and level.
- Before/after state records obtained via permitted test interfaces.
- Test runner output, assertion failures, and CI run IDs.
- Fixture/seed scripts and minimal data.
- Links to requirements and original test cases.

### 9.1. Evidence must explain what it proves

Examples:
- `ui-threshold-500k.png`: shows incorrect subtotal, coupon, and discount display.
- `quote-response-sanitized.json`: response shows `MIN_ORDER_NOT_MET` at subtotal 500,000 VND.
- `trace-RUN-784.txt`: traces request through the pricing service.
- `BR-PROMO-17-rev3`: basis for expected result.

Never attach unnamed screenshots expecting readers to guess. Link every artifact to a defect ID, execution ID, or request ID.

### 9.2. Sanitize and scope data

- Mask cookies, bearer tokens, secrets, passwords, and card details.
- Replace real customer data with synthetic data.
- Never upload screenshots holding PII to public tickets.
- Never attach entire database dumps when one record suffices.
- Enforce access controls and retention policies on artifacts.
- Use approved channels if sensitive data is strictly needed for investigation.

### 9.3. Avoid bloating reports with raw noise

A 200 MB unfiltered log dump is harder to investigate than one exact request ID and relevant trace snippet. Favor concise, linked, verifiable evidence.

## 10. Severity differs from priority

**Severity** measures the impact when a defect occurs. **Priority** measures urgency or remediation order decided by the team. They relate yet are distinct.

| Scenario | Illustrative severity | Possible priority |
|---|---|---|
| Cross-tenant data leak | Critical | P0: blocks release |
| Wrong total on qualifying coupon | Major | P1 if campaign launches soon |
| Missing accent mark on rarely used internal button | Minor | P3 |
| Cosmetic typo on banner launching tomorrow | Minor | P1/P2 per campaign |
| Intermittent timeout in refund flow | High/Critical depending on impact | P0/P1 per risk |

Labels like `Critical/Major/Minor` and `P0/P1/P2/P3` are illustrative scales. Always use your organization's definitions.

### 10.1. Factors for choosing severity

- Does it cause financial loss, data corruption, data leaks, or permission violations?
- Are core functions blocked?
- How many users/tenants are affected?
- Is there irreversible data loss or side effects?
- Is there a safe, practical workaround?
- What is the frequency and blast radius?
- Are there legal, security, or safety risks?

### 10.2. Factors for choosing priority

- Release or campaign deadlines.
- Number of users exposed in the current phase.
- Cost of delay versus competing work.
- Workarounds and mitigation feasibility.
- Dependencies on other features/tests.
- Uncertainty level and investigation urgency.

In the coupon example, you might propose severity **Major (S2)** because qualifying customers lose valid discounts, and priority **P1** due to an upcoming campaign; triage sets the official levels. Never downgrade severity merely because a fix is deferred.

## 11. What fields belong in a complete bug report?

| Group | Fields | Purpose |
|---|---|---|
| Identity | Bug ID, title, reporter, date | Locate and track. |
| Basis | Requirement/contract/test case | Establish expected behavior. |
| Version | Build, commit, environment, config | Reproduce on exact software. |
| Data | Precondition, role, fixture, payload | Recreate identical state. |
| Reproduction | Numbered steps, reproducibility | Repeat failure. |
| Outcome | Expected, actual, side effects | Quantify exact discrepancy. |
| Risk | Impact, severity, priority, workaround | Triage and scheduling. |
| Evidence | Screenshots, requests, traces, run ID | Independent investigation. |
| Tracking | Owner, status, fix link, retest | Lifecycle management. |
| Links | Duplicates, related defects, regressions | Preserve context. |

Titles should follow: **[Area] [Condition] — [Observed incorrect behavior]**.

Good examples:
- `[Checkout] Subtotal of exactly 500,000 VND rejects SAVE10 coupon`.
- `[Auth] Tenant A user can read tenant B bookings`.
- `[Payment] Callback with duplicate event ID creates two tickets`.

Insufficient examples:
- `Coupon bug`.
- `Urgent error!`.
- `Button broken`.

## 12. Complete example: BUG-204 — coupon fails at exact threshold

This is an **illustrative bug report using synthetic data**. Builds, IDs, accounts, and paths do not represent a live system.

### 12.1. Ticket metadata

| Field | Content |
|---|---|
| ID | `BUG-204` |
| Title | `[Checkout] Subtotal of exactly 500,000 VND fails to apply SAVE10` |
| Reporter | QA — test run `RUN-784` |
| Created | 2026-12-14, timestamped with timezone in tracker |
| Environment | `qa-booking-02` |
| UI build | `web-3.4.0-rc.2` |
| Pricing service | `pricing-3.4.0-rc.2`, commit `7bc91a4` |
| Config | `coupon-v2=ON`, locale `vi-VN` |
| Test basis | `BR-PROMO-17 rev.3`, `AC-COUPON-04` |
| Test case | `TC-COUPON-014` |
| Proposed severity | `Major/S2` |
| Proposed priority | `P1` ahead of campaign, pending triage confirmation |
| Reproducibility | `10/10` runs with reset fixture |
| Impact | Eligible customers fail to receive discounts; risk of overcharging relative to advertised offer. |
| Workaround | No verified safe workaround; do not advise customers to add extra items to clear threshold. |

### 12.2. Preconditions

- Synthetic account `QA-CUSTOMER-27`, role `customer`.
- Cart empty prior to test.
- Two eligible items, 250,000 VND each.
- Coupon `SAVE10` active, quota remaining.
- BR-PROMO-17 rev.3: 10% off when eligible subtotal **>= 500,000 VND**, cap 80,000 VND.
- No shipping fees, taxes, or other discounts in fixture.
- Builds and feature flags match the ticket metadata table.

### 12.3. Steps to reproduce

1. Log in as `QA-CUSTOMER-27` on QA checkout.
2. Reset cart, add two eligible items at 250,000 VND each.
3. Confirm pre-discount subtotal is 500,000 VND.
4. Enter `SAVE10` and click **Apply**.
5. Observe message, discount, and payable total. Record the quote API request ID.

### 12.4. Expected result

Per `BR-PROMO-17 rev.3`:
- Coupon is valid at the exact 500,000 VND lower boundary.
- Discount = 500,000 × 10% = **50,000 VND**.
- Payable total = 500,000 − 50,000 = **450,000 VND**.
- Quote response has `eligible=true` and matching discount.
- No payment/order side effects occur from preview alone.

### 12.5. Actual result

- UI displays “Cart below minimum order value”.
- Discount displays **0 VND**, payable total **500,000 VND**.
- Quote API returns `eligible=false`, `reason=MIN_ORDER_NOT_MET`.
- No payment submitted or order created in this scenario.

Sanitized response (auth details stripped):

~~~json
{
  "cartId": "TEST-CART-784",
  "promoCode": "SAVE10",
  "subtotal": 500000,
  "currency": "VND",
  "eligible": false,
  "reason": "MIN_ORDER_NOT_MET",
  "discount": 0,
  "payable": 500000
}
~~~

### 12.6. Evidence

- `RUN-784/ui-threshold-500k.png` — UI screenshot after Apply.
- `RUN-784/quote-sanitized.json` — masked request/response.
- `RUN-784/trace-quote.txt` — trace with correlation ID `TRACE-784-A`.
- `BR-PROMO-17 rev.3` and `TC-COUPON-014` — expected/test basis.
- Start/end timestamps and attempt counts logged in test execution record.

### 12.7. Investigation notes

> Hypothesis to verify: threshold comparison may exclude the exact 500,000 equality case. Root cause not yet confirmed in code.

Do not replace observations with this hypothesis. If source inspection later shows a bug in an eligibility filter, the developer updates root cause separately.

## 13. Using APIs to aid reproduction and isolate UI vs. backend bugs

A UI flow can display wrong values due to frontend mapping, backend rules, data, or caching. You can query the API directly in a permitted environment using identical fixtures and builds.

Illustrative request:

~~~http
POST /api/checkout/quote
Content-Type: application/json
X-Test-Run: RUN-784

{
  "cartId": "TEST-CART-784",
  "promoCode": "SAVE10"
}
~~~

If the API response already returns `discount=0` when rules require 50,000, evidence points toward server logic/state or contract/data, though investigation is still needed. If the API returns 50,000 while the UI displays 0, inspect frontend mapping/rendering/state. If both succeed on retry, check build, fixture, feature flags, and timing.

### 13.1. Do not silently change the test scope

Supplementary API tests help localize issues; they do not prove the UI flow works. When retesting a UI bug, you must still execute the original UI scenario. Never substitute API setup for the target action under test.

### 13.2. Be careful with asynchronous responses

If an endpoint returns HTTP 202 or a task ID, acceptance does not prove the workflow finished. Track terminal state and side effects per contract using bounded waits. Never mark PASS solely because a queue accepted a message.

## 14. Triage: reviewing, classifying, and deciding next steps

**Triage** is the activity of assessing completeness, validity, impact, priority, and ownership for an issue.

During triage, participants ask:
1. Does the report contain build, data, steps, expected/actual, and evidence?
2. Do requirements/contracts confirm the expected behavior?
3. Is it reproducible on relevant builds and environments?
4. Is this a product defect, test issue, environment issue, or change request?
5. Are there existing tickets sharing the same root cause/behavior?
6. What are the real impact and frequency?
7. Are proposed severity/priority appropriate?
8. Is there a workaround/mitigation, owner, and target date?
9. Are additional logs, tests, reproductions, or product clarifications needed?

### 14.1. Common triage outcomes

| Outcome | Action required |
|---|---|
| **Accepted** | Confirm defect, owner, and priority. |
| **Need information** | Specify missing data/evidence while keeping the ticket traceable. |
| **Duplicate** | Link to original ticket, preserving any valuable new evidence. |
| **Not a defect** | Cite requirement/contract basis and record the decision. |
| **Environment issue** | Assign to environment owner; do not leave as an unverified product defect. |
| **Test issue** | Fix fixture, oracle, script, or harness. |
| **Enhancement** | Log as a change request outside approved behavior. |
| **Deferred** | Record risk owner, rationale, target date, and acceptance/deferral decision if applicable. |

Do not immediately delete tickets upon spotting duplicates. Two tickets with similar symptoms yet distinct causes may need to stay separate and linked.

### 14.2. When not reproducible

Record:
- Which build and data were tried.
- Attempt counts and outcomes.
- Differences from the original failing run.
- Whether traces/screenshots exist from the initial failure.
- Remaining unresolved risks.

Never use a single PASS run as the sole basis to close a serious issue.

## 15. Bug lifecycle: statuses must reflect evidence

Reference workflow:

~~~mermaid
flowchart TD
  A["Detected"] --> B["New / Reported"]
  B --> C["Triage"]
  C -->|Needs info| D["Need Information"]
  D --> C
  C -->|Accepted| E["Assigned"]
  C -->|Duplicate / reclassified| F["Linked / Reclassified"]
  C -->|Deferred with decision| G["Deferred"]
  E --> H["In Progress"]
  H --> I["Resolved / Ready for Retest"]
  I --> J["Retest on build with fix"]
  J -->|Pass and meets exit criteria| K["Closed"]
  J -->|Same bug persists| L["Reopened"]
  L --> H
  G --> C
~~~

Exact status names and closing authority vary by process. Core principles:
- **Resolved/Fixed** usually means dev merged a change into a build.
- **Ready for Retest** means QA can verify it on a deployed build.
- **Closed** requires satisfying agreed exit criteria and evidence.
- **Reopened** is used when the same defect persists within the fixed scope.

### 15.1. Responsibilities by role

| Role | Contribution |
|---|---|
| Reporter/Tester | Initial evidence, preconditions, expected/actual, retest. |
| QA lead/Test lead | Evaluates adequacy of test evidence, regression scope, and risk. |
| Developer | Root cause, fix, commit/PR, unit tests, build notification. |
| Product owner | Business rules, impact, priority, and acceptance clarification. |
| Release owner | Release/risk acceptance decisions within authority. |
| Security/Operations | Support when defects affect security, data, or operations. |

QA reporting PASS on a retest does not automatically grant authority to accept all remaining release risks.

## 16. Developer handoff: info needed before retest

A message saying “Fixed” is insufficient. Before retesting, identify:
- Fix commit or PR ID.
- Build/tag and artifact digest if available.
- Deployment/environment holding the fix.
- Related behavior changes.
- Confirmed root cause or fix scope.
- Migrations, seeds, flags, or configs to apply.
- Data preconditions needing reset.
- Developer/unit/contract tests already run.
- Areas potentially impacted by the change.

Illustrative handoff:
- `BUG-204` fixed in commit `d92e5a1`, build `pricing-3.4.0-rc.3`.
- Eligibility rule now accepts subtotals equal to the threshold.
- Added boundary unit tests below/at/above threshold.
- Deployment to `qa-booking-02` completed; `coupon-v2=ON`.
- No migration; reset quote cache before testing.

Testers should verify the build is actually deployed, not rely solely on a merged PR.

## 17. Retest: confirming the fix of the original failure

**Retest** answers a narrow question: “Does the failure logged in BUG-204 still occur on the fixed build under the exact triggering conditions?”

Workflow:

1. Verify the build/deployment/flags include the fix.
2. Re-read the report, test basis, expected/actual, and original evidence.
3. Recreate exact preconditions; reset caches and state if required.
4. Execute the minimal steps that originally caused the failure.
5. Compare actual against expected.
6. Verify contracted states and side effects.
7. Save new screenshots, request/correlation IDs, build info, and execution record.
8. Record PASS/FAIL/BLOCKED/INCONCLUSIVE with rationale.
9. If PASS, run risk-based regression before proposing closure.

### 17.1. Retest is not picking a random “similar” path

If the bug occurred at subtotal 500,000 VND, testing 600,000 VND is insufficient. If it occurred with two concurrent requests, running sequentially is insufficient. If it occurred only on a specific role or browser, switching roles/browsers can mask the failure.

### 17.2. Retest does not prove the defect is gone under every condition

One passing run on the exact scenario proves only that condition on that build. Confidence rises when:
- Automated tests guard the rule.
- Negative/boundary cases exist.
- Integration tests cover related dependencies.
- Regression scope reflects the change.
- Evidence documents version and fixtures.

Never claim “the whole system works” after one retest.

## 18. Complete retest record for BUG-204

Suppose the new build includes the fix and actual results now match.

| Field | Illustrative record |
|---|---|
| Defect ID | `BUG-204` |
| Fix commit | `d92e5a1` |
| Build under test | `web-3.4.0-rc.3`, `pricing-3.4.0-rc.3` |
| Environment | `qa-booking-02`, `coupon-v2=ON` |
| Test run | `RUN-826` |
| Preconditions | Cart reset, two eligible items × 250,000 VND, `SAVE10` active |
| Steps | Repeated the 5 steps from BUG-204 |
| Expected | Discount 50,000 VND, payable 450,000 VND |
| Actual | Both UI and quote API report 50,000 VND discount, 450,000 VND payable |
| Side effects | Preview creates no payment/order; verified via test interface |
| Result | **PASS — original scenario** |
| Evidence | `RUN-826/ui.png`, `quote.json`, `TRACE-826-B` |
| Regression | Boundary/eligibility/cap/API/UI; see table below |
| Remaining risk | Coupon combined with shipping fees unassessed if out of scope |
| Next action | Attach regression results; review closure criteria |

If actual fails expected, record FAIL and evidence; never bend actuals to match expectations.

### 18.1. If the build lacks the fix

Record BLOCKED or “wrong build” per workflow, citing the deployment ID; do not mark the fix FAIL before actually testing the fix. Hand back to the owner to fix deployment or supply the right build.

### 18.2. If the error disappears without recreating preconditions

For example, the coupon expired before retest, so the test displays “Coupon expired.” That is not a PASS for BUG-204. Fix the fixture/conditions or log BLOCKED/INCONCLUSIVE.

## 19. Retest vs. regression testing

| Aspect | Retest / confirmation | Regression |
|---|---|---|
| Question | Was the original failure fixed? | Did the change break other behaviors? |
| Basis | Original bug report and expected result. | Requirements, dependency map, risk, and change diff. |
| Scope | Original failing conditions. | Neighboring cases, other branches, and related integrations. |
| Timing | Once the fix lands on a build. | After changes, per strategy/risk. |
| Evidence | Result reproducing exact original state. | Test results across related behaviors. |

The same test can contribute evidence to both activities, yet reports must state each objective clearly. A passing retest does not automatically mean regression passed.

## 20. Selecting regression scope by fix impact

For BUG-204, the fix might touch threshold comparisons, eligibility rules, quote services, UI mappings, and caches. Select tests by risk, not just rerunning the happy path.

### 20.1. Illustrative regression matrix

| ID | Data/condition | Expected per illustrative rule | Goal |
|---|---|---|---|
| REG-01 | Subtotal 490,000 VND, `SAVE10` | Ineligible; no discount | Just below boundary. |
| REG-02 | Subtotal 500,000 VND, `SAVE10` | 50,000 off, payable 450,000 | Exact boundary, original retest. |
| REG-03 | Subtotal 510,000 VND, `SAVE10` | 51,000 off, payable 459,000 | Just above boundary. |
| REG-04 | Subtotal 800,000 VND, `SAVE10` | 80,000 off, payable 720,000 | Hits discount cap. |
| REG-05 | Subtotal 900,000 VND, `SAVE10` | 80,000 off, payable 820,000 | Does not exceed cap. |
| REG-06 | Expired coupon | Not applied, proper error | Time rule. |
| REG-07 | Ineligible item | Eligible subtotal computed accurately | Eligibility. |
| REG-08 | Exhausted coupon quota | Not applied, no side effects | Quota rule. |
| REG-09 | Two repeated quote requests | No order/payment created from preview | Idempotency/side effects. |
| REG-10 | Supported browser and locale | Amounts and messages render properly | UI mapping/formatting. |

Table values follow illustrative rules; do not extrapolate tax/fee/rounding logic of real products.

### 20.2. Test layers to consider

- **Unit/service:** threshold rules, caps, discount arithmetic, eligible subtotal.
- **API/contract:** quote requests/responses and error semantics.
- **Integration:** rule configs, caches, database/promotion stores.
- **UI:** coupon form, messages, totals, loading/error states.
- **E2E:** a checkout journey with coupon across critical paths.
- **Security:** coupon permissions per account/tenant when risky.

Do not test every combination in the UI. Keep most rule variations at lower layers capable of proving them; reserve E2E for high-consequence journeys.

### 20.3. Reporting scope and limits

For each related test, record:
- Whether it ran.
- Status: PASS/FAIL/BLOCKED.
- Build and environment.
- Test data.
- Selection rationale.
- Untested parts and residual risks.

Regression passing within the executed scope does not prove all unrelated behaviors are safe.

## 21. PASS, FAIL, BLOCKED, INCONCLUSIVE, and NOT RUN

| Status | When to use | Example |
|---|---|---|
| **PASS** | Ran under valid conditions, observations match expected. | Quote applies 50,000 discount at exact threshold on fixed build. |
| **FAIL** | Ran and observed discrepancy. | Quote still rejects `SAVE10` at 500,000. |
| **BLOCKED** | Cannot run/confirm because external prerequisites failed. | Fixed build undeployed or fixture unavailable. |
| **INCONCLUSIVE** | Executed yet evidence is insufficient to conclude. | Trace lacks side-effect details, or data mutated mid-run. |
| **NOT RUN** | Not yet executed. | Mobile regression unexecuted. |

Never merge BLOCKED, NOT RUN, or INCONCLUSIVE into PASS. If CI retries a flaky test and passes, preserve the first attempt and investigate the instability.

### 21.1. Can a test FAIL due to the test script itself?

Yes. When assertions misstate requirements, fixtures are wrong, or brittle selectors miss UI elements, failures can be test defects. Triage classifies by evidence, then fixes and reruns the test. Never assume the product is wrong solely because a runner turned red.

## 22. When to reopen vs. file a new defect?

**Reopen original defect** when:
- Same failure still happens on the build claiming to hold the fix.
- Original rule/behavior still fails within committed scope.
- Fix only partially resolved it, leaving the core discrepancy.
- New evidence directly links to the unresolved defect.

**File a new linked defect** when:
- Fix resolved the original failure yet broke another behavior.
- A distinct root cause or requirement needs separate tracking.
- New regression needs its own severity/owner/scope.
- Another bug surfaced concurrently that is not a recurrence of the original failure.

Examples:
- Original: 500,000 subtotal gave no discount; after fix still gives no discount → reopen BUG-204.
- Original now discounts 50,000 properly, yet expired coupons apply → open BUG-219, link regression to fix.
- Original discounts properly, yet mobile page loses Apply button → open new UI defect, link PR.

Triage decides unclear boundaries; always preserve history and evidence rather than merging arbitrarily.

## 23. Defect closure criteria

No single “Fixed” status suffices for every workflow. Before proposing Closed, verify:

1. Fix is deployed on an identified build.
2. Retest of exact original scenario PASSED.
3. New expected/actual and side effects are recorded.
4. Fresh evidence ties to build, run, environment, and fixture.
5. Related regression tests ran and results were evaluated.
6. BLOCKED/NOT RUN tests and residual risks are disclosed.
7. Any new defects found are filed and linked.
8. Authorized role per workflow reviewed closure.
9. No special security/compliance/release policy gates block it.
10. Closure decision and timestamp are traceable.

### 23.1. Closing a defect differs from approving a release

A defect can close after fix verification while a release remains blocked by another defect. Conversely, an organization may accept an unfixed defect within authorized risk limits to release. Risk acceptance is not proof the defect was fixed; never mark a ticket Fixed merely to pass a release gate.

## 24. Bug report checklist: sufficient for others to reproduce

- [ ] Does the title include area, condition, and concrete discrepancy?
- [ ] Is there a test basis/requirement/contract for expected behavior?
- [ ] Are build, commit, config, and environment identified?
- [ ] Are role/account and fixtures safe test data?
- [ ] Can preconditions be recreated?
- [ ] Are steps short, sequential, and deterministic?
- [ ] Are expected and actual separated?
- [ ] Do numbers include units and clear calculation rules?
- [ ] Is reproducibility recorded with attempt counts?
- [ ] Does evidence link to exact requests/traces/test runs?
- [ ] Are screenshots/logs/responses scrubbed of secrets and PII?
- [ ] Are severity and priority evaluated independently?
- [ ] Are impact, workaround, and linked tickets included?
- [ ] Are unknown root causes clearly labeled as hypotheses?

## 25. Fix verification and closure checklist

- [ ] Was the fix commit/PR provided?
- [ ] Was the build holding the fix deployed and verified?
- [ ] Was initial data properly reset?
- [ ] Was the exact failing scenario rerun?
- [ ] Were new expected/actual recorded?
- [ ] Were state and side effects verified per contract?
- [ ] Is PASS/FAIL/BLOCKED/INCONCLUSIVE justified?
- [ ] Are before/after evidence and attempt histories preserved?
- [ ] Was regression scope selected by change/risk?
- [ ] Do regression tests have recorded results and evidence?
- [ ] Are unexecuted tests and residual risks disclosed?
- [ ] Is a persisting defect reopened and a new defect linked?
- [ ] Did an authorized person confirm closure criteria?

## 26. Copyable template: defect report

Use this template, replacing placeholders with details of the system under test. Never leave key fields blank and label it “reproducible”.

~~~text
DEFECT ID:
TITLE:
REPORTED BY / DATE:
RELATED TEST CASE:
TEST BASIS / REQUIREMENT:

ENVIRONMENT:
- Environment / base URL:
- UI build:
- Service build:
- Commit / artifact digest:
- Browser / OS / locale / timezone:
- Feature flags / configuration:
- Relevant dependencies:

PRECONDITIONS:
- Account alias / role:
- Test data / fixture:
- Initial state:
- Setup / reset procedure:

STEPS TO REPRODUCE:
1.
2.
3.

EXPECTED RESULT:
- Expected behavior:
- Source of expectation:
- Expected state / side effect:

ACTUAL RESULT:
- Observed behavior:
- Error / response details:
- Actual state / side effect:

REPRODUCIBILITY:
- Attempts / failures:
- Conditions / timing:
- Different cases already tried:

IMPACT / SCOPE:
SEVERITY (proposed):
PRIORITY (proposed):
WORKAROUND (verified?):

EVIDENCE:
- Screenshot/video:
- Sanitized request/response:
- Request/correlation/event ID:
- Logs/trace:
- Test run ID:

TRIAGE:
- Classification:
- Owner:
- Related/duplicate issues:
- Root-cause hypothesis (if any, marked as hypothesis):
- Next action:
~~~

### 26.1. Fix handoff and retest template

~~~text
DEFECT ID:
FIX PR / COMMIT:
FIX BUILD / ARTIFACT:
DEPLOYMENT / ENVIRONMENT:
RETEST EXECUTION ID:
TESTER / DATE:

ORIGINAL PRECONDITIONS:
STEPS EXECUTED:
EXPECTED:
ACTUAL:
STATE / SIDE EFFECT CHECK:
RESULT: PASS / FAIL / BLOCKED / INCONCLUSIVE

EVIDENCE (NEW):
- Build/deployment confirmation:
- Screenshot/response/trace:
- Test run link:

REGRESSION SCOPE:
- Tests run and outcomes:
- Tests blocked/not run:
- Risks/limitations:

DISPOSITION:
- Close / Reopen / New linked defect / Needs information
- Decision owner:
- Next action / due date:
~~~

## 27. Practice exercise: from vague message to verifiable bug report

### Scenario

In a QA environment, a tester writes:

> “Coupon broken at checkout. Worked yesterday, broken today. Dev fix quick because release is soon.”

The development team provides additional facts:
- Rule `SAVE10` gives 10% off if eligible subtotal >= 500,000 VND; cap 80,000 VND.
- UI build `web-3.4.0-rc.2`, pricing service `pricing-3.4.0-rc.2`.
- Synthetic account has cart of exactly 500,000 VND, no fees.
- Quote response returns `eligible=false` and `discount=0`.
- Tester tried 10 times, all 10 failed.
- Fix will land in `pricing-3.4.0-rc.3`.
- Two other tests exist: one at 490,000 VND, one at 800,000 VND.

### Tasks

1. Rewrite the title following area + condition + actual pattern.
2. List missing environment/build fields needing verification.
3. Write preconditions and 5 minimal reproduction steps.
4. Calculate expected discount/payable at subtotal 500,000 VND.
5. Write actual result without guessing root cause.
6. Choose proposed severity and priority, explaining rationale.
7. Select safe, useful evidence.
8. Describe triage possibilities if outcomes differ on another build.
9. Write a retest plan for `pricing-3.4.0-rc.3`.
10. Add at least 5 regression cases, including below/at/above boundary and cap.
11. Decide when to reopen, file a new defect, or close.
12. Write a short retest record if the new build returns the proper 50,000 VND discount.

### 27.1. Suggested answer

- Title: `[Checkout] Cart of exactly 500,000 VND rejects SAVE10 coupon`.
- Verify environment ID, commit/digest, deployment, feature flags, browser/locale, fixture, and test run ID.
- Preconditions: valid account, two eligible items totaling 500,000, active coupon, no other fees/discounts.
- Steps: reset cart → add items → open checkout → enter code → Apply and inspect UI/API.
- Expected discount 50,000; payable 450,000. Actual discount 0; payable 500,000; `eligible=false`.
- Severity may be Major/S2 due to lost valid discount; priority P1 if campaign launches soon. Triage decides per official scale.
- Evidence: screenshot, sanitized quote response, correlation ID, build, BR-PROMO-17, and 10/10 attempts.
- If seen only on old build and gone on new build, verify fix, config, and change history; never auto-close before retesting.
- Retest: confirm `rc.3` deployment, reset fixture, run exact 5 steps, compare expected/actual, and save new response.
- Regression: 490,000, 500,000, 510,000, 800,000, 900,000, expired coupon, ineligible items, API/UI consistency.
- If same failure persists: reopen. If fix introduces a cap bug at 900,000: open linked defect. If retest PASSES and regression/risk evidence meets criteria: propose close.
- Mark retest PASS strictly for the executed scenario; untested scope must still be stated.

## 28. Key takeaways and project application

**Reproducible bug reports turn an observation into a repeatable check.** Record exact build and environment, set clear preconditions, write minimal steps, state expected per rule, and document actual with numbers/evidence. Frequency and severity quantify risk, while priority is set in business context. Keep observations separate from cause hypotheses.

**Fix verification is real testing.** Rerun the failure trigger on the build containing the fix, verify state/side effects, store fresh evidence, and pick regression scope around the change. Never close purely on a merged PR or “Fixed” comment; never treat BLOCKED/NOT RUN as PASS. Reopening, filing linked defects, closing, or accepting risks must follow proper workflow and authority.

Before sending or closing a bug report, ask yourself: **“Could someone uninvolved in the initial test recreate the discrepancy on the exact build, verify the fix, and see clearly which behaviors remain untested?”**
